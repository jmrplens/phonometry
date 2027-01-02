#  Copyright (c) 2026. Jose Manuel Requena Plens
r"""Auditorium measures derived from impulse responses (ISO 3382-1:2009, Annex A).

Annex A is **informative**. Nothing about the sound strength is normative in
ISO 3382-1:2009: not Equations (A.1) to (A.9), not the 1 dB just-noticeable
difference of Table A.1, not the typical range. What the annex fixes is the
definition everyone quotes, and that is what this module implements.

Reverberation time says what the room does to energy over time and nothing
about how loud the room is. Sound strength, G, is the quantity that does:
the energy of the measured impulse response against the energy the same
source puts out at 10 m in a free field (A.2.1, Equation (A.1)). It is one
of the two measures in Table A.1 that need a calibrated source, the other
being the late lateral sound level of A.2.5, which is referred to the same
place; and it is the reason the annex spends four equations on how to obtain
that free-field reference when there is no anechoic room 10 m across to
measure it in.

The three printed routes to the reference are all here, and they are
routes to the same number:

- measure at a distance ``d >= 3 m`` and correct by the inverse square law,
  Equations (A.4) and (A.8);
- measure the source in a reverberation room of known absorption area,
  Equation (A.5);
- take the source's sound power level and subtract the free-field spread,
  Equation (A.9).

The last two carry printed integers, 37 dB and 31 dB, and both are the
correctly rounded value of a closed form: :math:`10\lg(1600\pi)` is
37.0127 dB and :math:`10\lg(400\pi)` is 30.9921 dB. Rounded to whole
decibels they land 6 dB apart, where the exact offsets are
:math:`10\lg 4 = 6.0206` dB apart, so the reverberation-room route and
the sound-power route cannot agree to better than 0.0206 dB. That is
2 % of the 1 dB just-noticeable difference Table A.1 prints for G, and
this module reproduces the standard's integers rather than the closed
forms: a library that quietly used 30.9921 dB would disagree with every
hand calculation done from the printed page.

Both closed forms hold at a characteristic impedance of exactly
:math:`400~\text{N s/m}^3`, which is the value that makes the three reference
quantities consistent: :math:`p_0^2 S_0 / \rho c = (20\ \mu\mathrm{Pa})^2
/ 400 = 1` pW, the reference sound power. Neither equation prints that
caveat. Air at 20 degrees and 101.325 kPa is nearer :math:`413~\text{N s/m}^3`,
worth 0.14 dB, an order of magnitude more than either rounding: the offsets
are a convention of the decibel scales, not a property of the air in the
hall, and this module does not make them follow the weather.
"""

from __future__ import annotations

import functools
import math
from dataclasses import KW_ONLY, dataclass, field, replace
from types import MappingProxyType
from typing import (
    TYPE_CHECKING,
    Any,
    ClassVar,
    Final,
    Literal,
    NamedTuple,
    Self,
    cast,
    overload,
)

import numpy as np

from .._internal.boundary import settled
from .._internal.display import RichDisplay
from .._internal.frozen import OwnsArrays, read_only
from .._internal.resolve import resolve_fs
from .._internal.types import as_float_if_reduced, as_float_or_array
from .._internal.validation import (
    real_array,
    require_choice,
    require_finite_array,
    require_scalar,
)
from .._internal.warnings import PhonometryWarning, advisories_held, warn_caller
from ..metrology import REFERENCE_VALUES
from . import _decay
from ._cut_decay import CutDecay
from ._impulse_response import ImpulseResponseResult
from ._offset import moved_by_an_offset, offset_text
from ._shared import NOISE_TAIL_FRACTION, BandBank, given_onset, validate_ir
from ._silence import MOVES_THE_RATIOS, BandsBeforeSilence, of_its_samples
from ._window_cuts import (
    Cut,
    WindowCuts,
    is_of_its_cuts,
    leading_cuts,
    withheld_text,
)

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from matplotlib.axes import Axes
    from numpy.typing import NDArray

    from .._i18n import Language
    from .._internal.signal import Signal
    from .._internal.types import NumericArrayLike, RealScalar, RealValues, TwoPanels

Symbol = Literal["G", "EDT", "C80", "D50", "Ts", "J_LF", "J_LFC", "L_J"]
#: The symbol a row of Table A.1 is keyed by: every :data:`Symbol` but
#: ``"J_LFC"``, which shares the row of ``"J_LF"``.
RowSymbol = Literal["G", "EDT", "C80", "D50", "Ts", "J_LF", "L_J"]
#: An angular weighting of the early lateral energy fraction.
LateralWeighting = Literal["squared", "cosine"]

__all__ = [
    "DIFFUSE_FIELD_REFERENCE_OFFSET_DB",
    "DIRECTIVITY_ARC_DEG",
    "DIRECTIVITY_STEP_DEG",
    "DIRECTIVITY_SURVEY_DISTANCE_M",
    "EARLY_ENERGY_LIMIT_S",
    "EARLY_LATERAL_WINDOW_S",
    "EARLY_SUPPORT_WINDOW_S",
    "IACC_EARLY_WINDOW_S",
    "IACC_JND",
    "IACC_LATE_START_S",
    "IACC_SEARCH_S",
    "LATERAL_WEIGHTINGS",
    "LATE_LATERAL_AVERAGE_BANDS_HZ",
    "LATE_LATERAL_START_S",
    "LATE_SUPPORT_WINDOW_S",
    "MAX_SOURCE_DIRECTIVITY_DEVIATION_DB",
    "MID_FREQUENCY_OCTAVES_HZ",
    "MID_FREQUENCY_THIRD_OCTAVES_HZ",
    "OCTAVE_PAIRS_HZ",
    "REFERENCE_DISTANCE_M",
    "SOUND_STRENGTH_POWER_OFFSET_DB",
    "STAGE_DIRECT_WINDOW_S",
    "STAGE_SUPPORT_BANDS_HZ",
    "STAGE_SUPPORT_DISTANCE_M",
    "STAGE_SUPPORT_HEIGHTS_M",
    "STAGE_SUPPORT_POSITIONS",
    "STAGE_SUPPORT_SINGLE_NUMBER_STANDARD_DEVIATION_DB",
    "STAGE_SUPPORT_STANDARD_DEVIATION_DB",
    "TABLE_A1",
    "TEST_REPORT_ITEMS",
    "AuditoriumQuantity",
    "AuditoriumWarning",
    "InterauralCorrelationResult",
    "LateLateralResult",
    "LateralEnergyResult",
    "PerceptibleDifference",
    "SoundStrengthResult",
    "StageSupportResult",
    "assess_perceptible_difference",
    "directivity_energy_average",
    "early_lateral_energy_fraction",
    "free_field_reference_level",
    "gliding_directivity_deviation",
    "interaural_cross_correlation",
    "late_lateral_average",
    "late_lateral_sound_level",
    "min_receiver_positions",
    "octave_pair_averages",
    "reverberation_room_reference_level",
    "single_number_average",
    "sound_pressure_exposure_level",
    "sound_strength",
    "sound_strength_from_power",
    "source_directivity_limit",
    "stage_support",
    "MIN_REFERENCE_DISTANCE_M",
    "MAX_DIRECTIVITY_STEP_DEG",
]

#: Reference sound pressure, 20 uPa (ISO 3382-1:2009, A.2.1), the value of
#: ISO 1683:2015 Table 1.
_P0 = REFERENCE_VALUES["gas"]["sound_pressure"].value

#: Reference time, 1 s, of the sound pressure exposure level
#: (ISO 3382-1:2009, Equations (A.2) and (A.3)).
_T0 = 1.0

#: Default octave-band analysis range (ISO 3382-1:2009, 5.1).
_DEFAULT_BANDS = (125.0, 4000.0)

#: Free-field distance the sound strength is referenced to, in metres
#: (ISO 3382-1:2009, A.2.1).
REFERENCE_DISTANCE_M = 10.0

#: Shortest source-to-microphone distance the inverse-square correction of
#: Equations (A.4) and (A.8) is printed for, in metres: both are given for
#: "a point which is d (>= 3 m) from the source".
MIN_REFERENCE_DISTANCE_M = 3.0

#: Coarsest angular step the note under Equation (A.4) allows when averaging
#: the source's directivity out of a free-field measurement, in degrees.
#: The note prints "every 12,5 degrees", which does not divide a full turn:
#: see :func:`directivity_energy_average`.
MAX_DIRECTIVITY_STEP_DEG = 12.5

#: The integral of Equations (A.2) and (A.3) runs to a time "greater than or
#: equal to the point at which the decay curve has decreased by 30 dB"
#: (ISO 3382-1:2009, A.2.1). A room response that meets its background noise,
#: or ends on its last sample, before it has decayed this far was cut short
#: of that point. A record that digital silence follows without having met a
#: noise floor ended because the response did, and one made of separate
#: arrivals has no decay curve to follow down: neither is held to it.
#:
#: The clause speaks of the room response. The free-field response is a
#: direct arrival with no reverberant decay behind it, and what it needs is
#: the same distance over its own background: a band of it that stands less
#: than this above its noise cannot be told from the noise it is integrated
#: with, and this library holds it to the same figure.
_MINIMUM_DECAY_RANGE_DB = 30.0

#: Offset of Equation (A.9), in decibels: the free-field spread from a sound
#: power level to the sound pressure level at 10 m. The closed form is
#: 10 lg(4 pi * 100) = 30.9921 dB; the standard prints the rounded integer
#: and so does this module.
SOUND_STRENGTH_POWER_OFFSET_DB = 31.0

#: Offset of Equation (A.5), in decibels, for the reverberation-room route to
#: the free-field reference level. The closed form is 10 lg(1600 pi) =
#: 37.0127 dB; the standard prints the rounded integer and so does this
#: module. See the module docstring for why the two integers cannot close
#: to better than 0.0206 dB.
DIFFUSE_FIELD_REFERENCE_OFFSET_DB = 37.0


class AuditoriumWarning(PhonometryWarning):
    """A measurement outside the conditions ISO 3382-1:2009 prints for it."""


@dataclass(frozen=True)
class _Response:
    """A response accepted for its bands, and where its direct sound starts.

    :ivar x: The record as it was given.
    :ivar given: The record up to its last sample that is not zero, for what
        follows is digital silence, which holds no background noise; timed from
        the start of the direct sound. It answers what is asked of it as a whole
        once for all its bands (:class:`phonometry.room._decay.GivenRecord`).
    :ivar offset: The constant offset the record ends on
        (:func:`phonometry.room._decay.background_offset`), its background
        read up to the direct sound of ``onset``.
    :ivar centred: The record as it was given with ``offset`` taken from its
        live samples: what every energy is measured on. The digital silence
        after them stays zero.
    :ivar verdict: What its broadband response says of its decay, timed from
        ``onset`` (:func:`phonometry.room._decay.record_verdict`), so that
        its bands are integrated as :func:`phonometry.room.room_parameters`
        integrates them.
    :ivar covered: Samples of ``live`` read as a whole: all of them, or, for
        a response deconvolved from a recording, those up to the lag at which
        the recording still holds all of its reference
        (:class:`phonometry.room._decay.Reading`).
    :ivar source: For a response deconvolved from a recording
        (:class:`phonometry.room.ImpulseResponseResult` with its reference),
        the reference and the samples of the recording, which say how far
        each band of it is read (:func:`phonometry.room._decay.recorded_stops`);
        ``None`` for a response read whole.
    :ivar cut_from: For a record cut from another one (:meth:`cut_at`), whether
        digital silence followed that one
        (:func:`phonometry.room._decay.analyse_band`); empty for one as given.
    """

    x: NDArray[np.float64]
    given: _decay.GivenRecord
    offset: float
    centred: NDArray[np.float64]
    verdict: _decay.Verdict
    covered: int
    source: tuple[NDArray[np.float64], int] | None = None
    cut_from: _decay.CutFrom = ""
    _stops: dict[int | None, tuple[BandBank | None, tuple[int, ...]]] = field(
        default_factory=dict, compare=False, repr=False
    )

    @property
    def live(self) -> NDArray[np.float64]:
        """The samples of the record up to its last one that is not zero."""
        return self.given.x

    @property
    def measured(self) -> _decay.CentredRecord:
        """Those samples with ``offset`` taken off, and the increments of their bands."""
        return self.given.centred(self.offset)

    @property
    def onset(self) -> _decay.Onset:
        """The start of the direct sound, and of the integrals, 1 ms earlier.

        Found on the broadband response (ISO 3382-1:2009, A.3.4).
        """
        return self.given.onset

    @property
    def part(self) -> _decay.GivenRecord:
        """The live samples read as a whole (``covered``)."""
        return self.given.cut_at(self.covered)

    def cut_at(
        self, stop: int, verdict: _decay.Verdict, *, of_one_band: bool = False
    ) -> Self:
        """The same record up to a sample.

        :param stop: One past the last sample kept.
        :param verdict: What its broadband response says of that part.
        :param of_one_band: Whether one band alone is to be read on it
            (:meth:`phonometry.room._decay.GivenRecord.cut_at`).
        """
        live = _decay.live_length(self.x[:stop])
        given = self.given.cut_at(live, of_one_band=of_one_band)
        return replace(
            self,
            x=self.x[:stop],
            given=given,
            centred=self.centred[:stop],
            verdict=verdict,
            covered=min(self.covered, given.x.size),
            cut_from=self.cut_from or ("silence" if self.complete else "record"),
        )

    def stop(self, bank: BandBank | None, index: int) -> int | None:
        """One past the last sample a band is read to; ``None`` for the whole record.

        Where the recording stops holding the band (:meth:`recorded_to`)
        before the last sample that is not zero.
        """
        lag = self.recorded_to(bank, index)
        return None if lag is None or lag >= self.live.size else lag

    def recorded_to(self, bank: BandBank | None, index: int) -> int | None:
        """The lag up to which the record holds a band; ``None`` for all of it.

        For a response deconvolved from a recording, the lag up to which the
        recording holds what the reference played in the band
        (:func:`phonometry.room._decay.recorded_stops`), filtered with the
        time-reversal technique as the bands are. It can lie in the digital
        silence after the last sample that is not zero, which is then no
        silence of the room past that lag.
        """
        if self.source is None:
            return None
        key = None if bank is None else id(bank)
        if key not in self._stops:
            reference, n_recorded = self.source
            _, lags = _decay.recorded_stops(
                reference, n_recorded, bank, time_reversed=True
            )
            self._stops[key] = (bank, lags)
        return max(self._stops[key][1][index], self.onset.index + 1)

    def sample(self, seconds: float, fs: float) -> int:
        """Sample of the record that lies ``seconds`` after the direct sound."""
        return self.onset.index + round(seconds * fs)

    @property
    def complete(self) -> bool:
        """Whether digital silence follows the record: it was recorded whole.

        Told by the zeros after its last sample that is not zero
        (:func:`phonometry.room._decay.followed_by_silence`).
        """
        return _decay.followed_by_silence(self.x.size, self.live.size)

    @property
    def ends_in_arrivals(self) -> bool:
        """Whether the record ends in separate arrivals and not in noise.

        True when most samples of its last tenth, the stretch the noise of a
        band is estimated from, counted from the direct sound to the last
        sample that is not zero, are exact zeros and the others are not the
        one-step scatter of a noise quantised on the grid of an integer
        record (:func:`phonometry.room._decay.digital_silence`). Such a
        record holds digital silence between its last arrivals: there is no
        background noise in it to estimate, and no decay a line could
        follow. What a band filter shows there is its own ringing around
        each arrival. Asked of the part read as a whole (``covered``).
        """
        return self.part.ends_in_arrivals


def _with_onset(response: _Response, onset: _decay.Onset, fs: float) -> _Response:
    """The same record timed from the direct sound of another one.

    Its offset is found again up to that direct sound: what comes before
    it is the background of the event both records hold. A lateral
    microphone turns its null to the source, and the direct sound it
    finds on its own record can be a late reflection, with sound before
    it: a lateral record of random sign and magnitude 0.05 from 150 ms
    to 1 s, a peak at 1 s and 0.02 after it, read against its own peak,
    ends in that sound and gave an offset of 0.02, which made J_LF with
    the cosine weighting of an omnidirectional peak at 50 ms 0.195 where
    it is 0.00001, and IACC 0.71 where it is 5e-7. Its verdict is read
    again from the new start.
    """
    return _timed(response.x, response.live, onset, fs, response.source)


def _timed(
    x: NDArray[np.float64],
    live: NDArray[np.float64],
    onset: _decay.Onset,
    fs: float,
    source: tuple[NDArray[np.float64], int] | None = None,
) -> _Response:
    """A record timed from a direct sound, with the offset it ends in.

    A record that ends under the background its decay met takes the offset
    of the record read to that end (:func:`phonometry.room._decay.read_offset`).
    A response deconvolved from a recording (``source``) is read as a whole
    as far as the recording holds all of its reference
    (:func:`phonometry.room._decay.recorded_reading`).
    """
    covered = None
    if source is not None:
        covered, _ = _decay.recorded_stops(*source, None, time_reversed=True)
    given = _decay.GivenRecord(live, fs, onset)
    reading = _decay.recorded_reading(given, covered)
    centred = given.centred(reading.offset).x
    if live.size < x.size:
        centred = np.concatenate((centred, np.zeros(x.size - live.size)))
    return _Response(
        x=x,
        given=given,
        offset=reading.offset,
        centred=centred,
        verdict=reading.verdict,
        covered=reading.covered,
        source=source,
    )


def _response(
    ir: Signal | NumericArrayLike, fs: float, onset_time_s: float | None = None
) -> _Response:
    """Accept a response, with the start of its direct sound and its offset.

    The start is the one the caller gave, refused as
    :func:`phonometry.room.room_parameters` refuses it, or the one found on
    the broadband response.
    """
    x = validate_ir(ir, fs)
    live = x[: _decay.live_length(x)]
    index = given_onset(onset_time_s, fs, live)
    source = None
    if isinstance(ir, ImpulseResponseResult) and ir.n_recorded_samples is not None:
        reference = cast("NDArray[np.float64]", ir.reference)
        source = (reference, ir.n_recorded_samples)
    onset = _decay.broadband_onset(live, fs, index=index)
    return _timed(x, live, onset, fs, source)


def _bands(
    fs: float, limits: tuple[float, float] | None, fraction: int | np.integer[Any]
) -> BandBank | None:
    """The bands of an analysis, or ``None`` for the broadband response."""
    return None if limits is None else BandBank(fs, limits, fraction)


def _n_bands(bank: BandBank | None) -> int:
    """How many values an analysis returns: one per band, or one broadband."""
    return 1 if bank is None else bank.n_bands


def _frequencies(bank: BandBank | None) -> NDArray[np.float64] | None:
    """The exact mid-band frequencies of an analysis, in Hz."""
    return None if bank is None else bank.frequencies


def _filtered(
    windows: NDArray[np.float64], bank: BandBank | None, index: int
) -> NDArray[np.float64]:
    """Windows cut from broadband responses, each filtered alone by one band.

    ISO 3382-1:2009, A.3.4: "The best approach for avoiding the filter delay
    problems is to time-window the broadband impulse response before any
    filtering", after which the parts "are filtered separately, and the
    integration periods [...] are increased to include the energy delayed by
    the filters". Each row is filtered between zeros and comes back whole,
    with what the filter rang before and after it.

    :param windows: The windows, one per row, on a shared time axis.
    :param bank: The bands of the analysis, or ``None`` for the broadband
        response, whose windows come back as they are.
    :param index: Which band.
    :return: The band signals, one per row, longer than the windows by the
        zeros the band was given to ring into.
    """
    if bank is None:
        return windows
    return bank.filter(
        index, windows, lead=bank.pad(index), trail=_decay.ring_down(bank, index)
    )


def _energy(signal: NDArray[np.float64], fs: float) -> float:
    """Energy of a band signal: the sum of its squared samples over ``fs``."""
    return _decay.sum_of_products(signal, signal) / fs


def _window_energy(
    window: NDArray[np.float64], kernel: NDArray[np.float64] | None
) -> float:
    """What a band filter delivers of a window cut before it is filtered.

    The sum of the squared samples of the window :func:`_filtered` gives, read from
    the increments of its early curve
    (:func:`phonometry.room._decay.early_increments`).

    :param window: The samples of the window; it can hold none.
    :param kernel: The kernel of the band
        (:func:`phonometry.room._decay.band_kernel`), or ``None`` for the broadband
        response.
    """
    if not window.size:
        return 0.0
    return float(np.sum(_decay.early_increments(window, kernel)))


def _level(energy: float, reference: float = 1.0) -> float:
    """Level of an energy over a reference in dB; ``-inf`` for none."""
    return 10.0 * math.log10(energy / reference) if energy > 0.0 else -math.inf


def _refuse_short(response: _Response, fs: float, stop: float) -> None:
    """Refuse a record that ends before a closed window does.

    A closed window that runs past the end of the response raises rather
    than shortening: an 80 ms early energy taken over the 48 ms that were
    recorded is not the printed quantity, and the part that was never
    recorded is missing from every integral that reaches into it, so the
    ratio it would give is off by an amount with no fixed sign.
    """
    held = response.x.size - response.onset.index
    if response.sample(stop, fs) > response.x.size:
        msg = (
            f"The response holds {held / fs:.4g} s after its direct "
            f"sound, and ISO 3382-1:2009 integrates to {stop:g} s; "
            "shortening the window would not give the printed quantity."
        )
        raise ValueError(msg)


def _unrecorded(
    responses: tuple[_Response, ...], bank: BandBank | None, index: int, closes: int
) -> bool:
    """Whether a closed window runs past where a band of a record is read to.

    A band of a response deconvolved from a recording is read only as far as
    the recording holds what the reference played in it
    (:meth:`_Response.recorded_to`); a measure that reads two records reads
    the band to the earlier of the two, and a record read whole has none.

    :param responses: The records the window is cut from.
    :param bank: The bands of the analysis, or ``None`` for the broadband
        response.
    :param index: Which band.
    :param closes: One past the last sample of the window.
    """
    lags = [response.recorded_to(bank, index) for response in responses]
    return any(lag is not None and closes > lag for lag in lags)


def _warn_unrecorded(
    names: str,
    bank: BandBank | None,
    bands: list[int],
    seconds: float,
    edge: Literal["closes", "opens"] = "closes",
) -> None:
    """Warn that a window was not read in some bands (NaN there).

    :param names: The records, as the caller named them.
    :param bank: The bands of the analysis, or ``None`` for the broadband
        response.
    :param bands: The bands not read.
    :param seconds: Where the window closes, from the direct sound, or where
        an open one opens.
    :param edge: Which of the two ``seconds`` is.
    """
    if not bands:
        return
    if bank is None:
        where = "the broadband response"
    else:
        labels = ", ".join(f"{bank.labels[index]} Hz" for index in bands)
        where = f"the {labels} band{'s' if len(bands) > 1 else ''}"
    warn_caller(
        f"{names} was deconvolved from a recording that stops holding what its "
        f"reference played in {where} before the window that {edge} "
        f"{seconds:g} s after the direct sound: past that lag a linear "
        "deconvolution holds the response to a part of the reference only "
        "(ISO 18233:2006, B.2 and B.5). The window is not read there (NaN); "
        "record longer after the reference.",
        AuditoriumWarning,
    )


def _warn_other_sound(
    names: str,
    bank: BandBank | None,
    bands: Sequence[int],
    seconds: float,
    read: str,
) -> None:
    """Warn of a sound beside the decay that a window which closes holds.

    :param names: The records it is held in, as the caller named them.
    :param bank: The bands of the analysis.
    :param bands: The bands it is held in (:class:`_OtherSound`).
    :param seconds: Where the window closes, from the direct sound.
    :param read: What that sound does to the window and how the window is read, as
        the warning ends.
    """
    if not bands or bank is None:
        return
    labels = ", ".join(f"{bank.labels[index]} Hz" for index in bands)
    warn_caller(
        f"{names} holds, in the {labels} band{'s' if len(bands) > 1 else ''}, a sound "
        "that is not the decay of the response inside the window that closes "
        f"{seconds:g} s after the direct sound: the band is read as the record cut "
        "before that sound reads it, or its decay met its background before a sound "
        f"the record ends in, and what the window holds of the band after that point {read}",
        AuditoriumWarning,
    )


def _warn_unsettled_windows(
    name: str, bank: BandBank | None, bands: Sequence[int], seconds: float
) -> None:
    """Warn of a level that bands with no decay end at, and a closed window holds.

    :param name: The record it is held in, as the caller named it.
    :param bank: The bands of the analysis, or ``None`` for the broadband response.
    :param bands: The bands it is held in (:func:`_unsettled_in_a_window`).
    :param seconds: Where the window closes, from the direct sound.
    """
    if not bands:
        return
    warn_caller(
        f"{name} shows no decay to fit in the {_labels(bank, bands)}, and the record ends over the "
        "background it holds before its direct sound, so it does not show the final "
        "background level there (ISO 3382-1:2009, 4.2.2.3): the level it ends at is "
        "the response still decaying, a later sound or a louder background, and the "
        "record cannot tell which. Over the length of the window that closes "
        f"{seconds:g} s after the direct sound, that level would move the level of the "
        "window by more than 1 dB. The window is read whole, with what it holds of it.",
        AuditoriumWarning,
    )


def _crossing(response: _Response, integration: _decay.Integration) -> int:
    """Sample of the record at which a band meets its background noise."""
    return max(integration.stop - integration.record_start, response.onset.start)


def _band_decay(
    response: _Response, bank: BandBank | None, index: int
) -> _decay.BandDecay:
    """Decay analysis of one band of a response, its backward integral alone.

    A band of a response deconvolved from a recording is read as far as the
    recording holds what the reference played in it (:meth:`_Response.stop`).
    """
    stop = response.stop(bank, index)
    return _decay.analyse_band(
        response.given,
        bank,
        index,
        early=False,
        offset=response.offset,
        complete=response.complete and stop is None,
        verdict=response.verdict,
        stop=stop,
        cut_from=response.cut_from,
    )


def _analysed(
    response: _Response, bank: BandBank | None, index: int
) -> _decay.BandDecay | None:
    """The analysis of one band; ``None`` where the record ends in arrivals.

    Such a record holds no noise and no decay (:attr:`_Response.ends_in_arrivals`).
    """
    return None if response.ends_in_arrivals else _band_decay(response, bank, index)


def _cuts_of(
    response: _Response,
    kernel: NDArray[np.float64] | None,
    ends: int,
) -> WindowCuts | None:
    """What the cuts of the windows of a response deliver into one of its bands.

    :param response: The record.
    :param kernel: The kernel of the band, or ``None`` for the broadband
        response.
    :param ends: One past the last sample the band is read to.
    :return: The cuts; ``None`` for the broadband response, which no filter
        spreads a cut in.
    """
    if kernel is None:
        return None
    return response.measured.band(kernel).cuts(ends)


def _band_cuts(
    responses: Sequence[_Response],
    bank: BandBank | None,
    index: int,
    analyses: Sequence[_decay.BandDecay | None],
) -> list[WindowCuts | None]:
    """The cuts of one band of each response, for windows cut from its samples.

    A window that closes reads the samples of the record between its limits
    whatever the band is read to hold, so what a cut delivers is asked of every
    sample of the record, past where the band is read to end and past a later sound
    it is read without as well. What it is held against is what the band holds of
    the response as :func:`phonometry.room.room_parameters` reads it: up to that
    end, and of the record cut before that sound.

    :param responses: The records measured together, in the same bands.
    :param bank: The bands of the analysis, or ``None`` for the broadband
        response.
    :param index: Which band.
    :param analyses: The analysis of the band in each (:func:`_analysed`).
    :return: The cuts of each (:func:`_cuts_of`).
    """
    if bank is None:
        return [None] * len(responses)
    kernel = _decay.band_kernel(bank, index)
    cuts: list[WindowCuts | None] = []
    for response, analysis in zip(responses, analyses, strict=True):
        band = response.measured.band(kernel)
        increments, delivered = band.early, band.cuts()
        ends = response.stop(bank, index)
        if analysis is not None and analysis.ends is not None:
            ends = analysis.ends
        if analysis is not None and analysis.later is not None:
            later = analysis.later
            alone = later.cut_for_it_alone
            part = response.given.cut_at(later.cut, of_one_band=alone)
            increments = part.centred(response.offset).band(kernel).early
        held = np.cumsum(increments[response.onset.start : ends][::-1])[::-1]
        cuts.append(delivered.beside(np.asarray(held, dtype=np.float64)))
    return cuts


class _CutWindow(NamedTuple):
    """A window cut from a response, for one of its bands.

    :ivar name: How the caller named the response.
    :ivar cuts: The cuts that bound the window.
    """

    name: str
    cuts: tuple[Cut, ...]

    @classmethod
    def between(
        cls,
        response: _Response,
        name: str,
        cuts: WindowCuts | None,
        fs: float,
        *limits: float,
    ) -> Self:
        """The window between some limits.

        :param response: The response it is cut from.
        :param name: How the caller named it.
        :param cuts: The cuts of the band (:func:`_band_cuts`).
        :param fs: Sample rate in Hz.
        :param limits: Its limits in seconds from the direct sound, zero for the
            start of the integrals. A window with no end has one.
        """
        bounds = []
        for limit in limits:
            opens = round(limit * fs) == 0
            sample = response.onset.start if opens else response.sample(limit, fs)
            share = math.nan if cuts is None else cuts.share(sample)
            bounds.append(Cut(0.0 if opens else limit, share))
        return cls(name, tuple(bounds))


@dataclass(frozen=True)
class _OtherSound:
    """What a band holds from where it is not shown to be the decay of its response.

    :ivar start: The sample it starts at
        (:func:`phonometry.room._decay.another_sound_from`).
    :ivar x: The record, cut at its live length, its background offset taken off.
    :ivar kernel: The kernel of the band
        (:func:`phonometry.room._decay.band_kernel`).
    :ivar before: The mean power of the band over the tenth before it, counted
        from the direct sound.
    """

    start: int
    x: NDArray[np.float64]
    kernel: NDArray[np.float64]
    before: float

    @classmethod
    def of(
        cls,
        response: _Response,
        fs: float,
        bank: BandBank | None,
        index: int,
        analysis: _decay.BandDecay | None,
        closes: int,
    ) -> Self | None:
        """The sound a band of a response holds, where a window can hold it.

        :param response: The record.
        :param fs: Sample rate in Hz.
        :param bank: The bands of the analysis, or ``None`` for the broadband
            response.
        :param index: Which band.
        :param analysis: The analysis of the band (:func:`_analysed`).
        :param closes: One past the last sample of the last window.
        :return: The sound; ``None`` for a band that holds none, or none before
            that window closes.
        """
        if bank is None or analysis is None:
            return None
        start = _decay.another_sound_from(
            response.given,
            bank,
            index,
            offset=response.offset,
            analysis=analysis,
        )
        if start is None or closes <= start:
            return None
        x = response.measured.x
        kernel = _decay.band_kernel(bank, index)
        tenth = _decay.samples_of_a_tenth(start - response.onset.start)
        before = _window_energy(x[start - tenth : start], kernel) / tenth
        return cls(start, x, kernel, before)

    def moves(self, opens: int, closes: int) -> bool:
        """Whether it moves the level of a window by more than the JND of G.

        The energy of the window, less that of the same window closed where the
        sound starts and less the power the band held just before it
        (:func:`_moves_the_level`). Each is the energy of a window cut and then
        filtered, as the window is read, with what its own ends deliver into the
        band. Part of the integral of the whole record is no energy beside a louder
        sound of another band: its increments are signed, and those of a tenth of
        it can sum to less than nothing.

        :param opens: First sample of the window.
        :param closes: One past its last sample.
        """
        first = max(self.start, opens)
        if closes <= first:
            return False
        whole = _window_energy(self.x[opens:closes], self.kernel)
        held = whole - _window_energy(self.x[opens:first], self.kernel)
        return _moves_the_level(held - self.before * (closes - first), whole)


class _CutBand(NamedTuple):
    """A band with a value withheld because its windows hold mostly their cuts.

    :ivar band: Which band.
    :ivar name: The response those windows are cut from, as the caller named it.
    :ivar readings: The values withheld, as the warning names them.
    :ivar cuts: Where the cuts that take them lie, in seconds from the direct
        sound.
    """

    band: int
    name: str
    readings: list[str]
    cuts: list[float]


def _withheld(
    cut: list[_CutBand], index: int, readings: Mapping[str, Sequence[_CutWindow]]
) -> list[str]:
    """The values of a band that rest on a window its cuts deliver most of.

    A value read from several windows is withheld where one of them is so
    (:func:`phonometry.room._window_cuts.is_of_its_cuts`): the share is taken
    over what the band holds of the whole response the window is cut from, from
    the start of the integrals on, as :func:`phonometry.room.room_parameters`
    takes it.

    :param cut: The bands with a value withheld, to which this one is added if
        it has one.
    :param index: Which band.
    :param readings: The windows each value is read from, by the name the
        warning gives the value.
    :return: The names of the values withheld, none for a band that keeps all.
    """
    over = {
        reading: [window for window in windows if is_of_its_cuts(window.cuts)]
        for reading, windows in readings.items()
    }
    lost = [reading for reading, windows in over.items() if windows]
    if lost:
        name = over[lost[0]][0].name
        windows = (window for each in lost for window in over[each])
        leading = leading_cuts(each.cuts for each in windows if each.name == name)
        cut.append(_CutBand(index, name, lost, leading))
    return lost


def _warn_window_cuts(bank: BandBank | None, cut: Sequence[_CutBand]) -> None:
    """The lowest band with a value withheld for the cuts of its windows.

    :param bank: The bands of the analysis.
    :param cut: Every such band, the lowest first.
    """
    if not cut:
        return
    first, *others = cut
    warn_caller(
        withheld_text(
            f"{_label(bank, first.band)} of '{first.name}'",
            first.readings,
            first.cuts,
            len(others),
        ),
        AuditoriumWarning,
    )


@dataclass(frozen=True)
class _OpenIntegral:
    """What one band holds of a response from each sample to the end of its decay.

    :ivar energy: Energy the band holds of the response from each sample on,
        from ``start`` to ``stop``, the tail past ``stop`` included.
    :ivar start: First sample, the start of the integrals from t = 0.
    :ivar stop: One past the last sample integrated: where the band meets
        its background noise, or the end of the record.
    :ivar noise_met: Whether the band met its background noise inside the
        record, so that the noise power was taken from each sample and the
        integral stopped there.
    :ivar cut_short: Whether the integral was closed before the band had
        decayed the 30 dB that ISO 3382-1:2009, A.2.1 asks it to reach
        (:func:`_falls_short`), a tail added to it or not.
    :ivar buried: Whether the band shows no decay to fit over a background
        that runs through the record, or a line so flat that it met none within
        the record, so that the noise power was taken from every sample up to the end
        of the record and nothing was added.
    :ivar whole: Whether every sample was read as the record holds it, with
        no noise and no decay to close the integral with.
    :ivar own_power: For a band with no decay to fit, or such a flat line, that is
        shown to end in a sound of its own (:func:`_without_what_it_ends_at`), the
        power it ends at, which was not taken from any sample; zero otherwise.
    :ivar unsettled: For a band with no decay to fit that had nothing taken off,
        of a record that ends over the background it holds before its direct
        sound (:attr:`phonometry.room._decay.GivenRecord.ends_over_its_background`), the
        mean power of its last tenth; zero otherwise.
    :ivar left_out: For a band read up to where the record sounds again,
        shown to hold that sound (:attr:`phonometry.room._decay.BandDecay.later`)
        or to end over the background before the direct sound
        (:func:`_up_to_the_later_sound`), the energy it holds from there to
        its end, left out; ``None`` for every other band.
    :ivar later: The later sound left out of a band shown to hold it, with
        what shows it; ``None`` for every other band.
    :ivar cuts: What the cuts of the windows of the record deliver into the band
        (:func:`_cuts_of`), on the record it was read of; ``None`` for the
        broadband response.
    :ivar silence: What a record that digital silence follows does not tell of the
        end of the band (:attr:`phonometry.room._decay.BandDecay.silence`).
    :ivar past: Energy it holds after a background it met inside such a record, and
        that is left out of it; zero for a band that met none.
    """

    energy: NDArray[np.float64]
    start: int
    stop: int
    noise_met: bool
    cut_short: bool
    buried: bool = False
    whole: bool = False
    own_power: float = 0.0
    unsettled: float = 0.0
    left_out: float | None = None
    later: _decay.LaterSound | None = None
    cuts: WindowCuts | None = None
    silence: _decay.BeforeSilence | None = None
    past: float = 0.0

    def leaving_out(
        self, energy: float, later: _decay.LaterSound | None = None
    ) -> Self:
        """The same integral, with the energy a later sound holds left out of it.

        :param energy: That energy.
        :param later: What shows the later sound in the band, where it is
            :func:`phonometry.room._decay.analyse_band` that shows it.
        """
        return replace(self, left_out=energy, later=later)

    def bounded_by(self, cuts: WindowCuts | None) -> Self:
        """The same integral, with what the cuts of its windows deliver into it.

        :param cuts: The cuts; ``None`` for the broadband response.
        """
        return replace(self, cuts=cuts)


def _before_it_sounds_again(response: _Response, fs: float) -> _Response | None:
    """A record that sounds again, cut where it does.

    The cut record keeps the direct sound and the offset it was read with,
    and the verdict the record already has of it
    (:attr:`phonometry.room._decay.Verdict.before`).

    :return: The cut record; ``None`` where the record does not sound again,
        or where what comes before the later sound is not one decay.
    """
    verdict = response.verdict
    if (
        response.ends_in_arrivals
        or verdict.kind != "resounds"
        or verdict.before is None
        or verdict.before.kind != "decay"
    ):
        return None
    stop = response.sample(verdict.time, fs)
    if not response.onset.start < stop < response.live.size:
        return None
    return response.cut_at(stop, verdict.before)


def _up_to_the_later_sound(
    cut: _Response,
    fs: float,
    bank: BandBank | None,
    index: int,
    increments: NDArray[np.float64],
) -> _OpenIntegral | None:
    """The integral of a band that ends over its background, up to the later sound.

    Asked of a band with no decay line, in a record that sounds again and ends
    in its background, that is shown to end over what it holds before the
    direct sound (:func:`phonometry.room._decay.stands_over_its_background`)
    and not to hold the later sound (:func:`phonometry.room._decay.analyse_band`).
    It is read as the record that ends where it sounds again reads it: with
    the line, the t1 and the C that record gives it (ISO 3382-1:2009, 5.3.3),
    or with its noise taken from every sample where it gives none.

    The background before the direct sound can be the quieter of the two
    because the noise of the record is louder after it, and the band then
    ends over it with no later sound in it. The record cut before its later
    sound then finds the band buried in its noise as well
    (:attr:`_OpenIntegral.buried`), and such a band is not shortened. One
    with no decay line that the cut record does not find buried is: that
    record ends over its background, so what the band ends at there is not
    known to be noise.

    :func:`phonometry.room.room_parameters` reads such a band on the whole
    record: its ratios move by less than 0.1 dB with the cut, and the cut
    record gives fewer decay times.

    :param cut: The record cut where it sounds again.
    :param fs: Sample rate in Hz.
    :param bank: The bands of the analysis, or ``None`` for the broadband
        response.
    :param index: Which band.
    :param increments: The increments of the band on the whole record, up to
        where it is read to end.
    :return: The integral; ``None`` where the cut record finds the band
        buried.
    """
    before = _open_integral(cut, fs, bank, index)
    if before.buried:
        return None
    return before.leaving_out(float(np.sum(increments[cut.x.size :])) / fs)


def _unsettled_level(
    response: _Response,
    analysis: _decay.BandDecay,
    increments: NDArray[np.float64],
) -> float:
    """The level a band ends at that its record does not show to be its background.

    Asked of a band with no decay to fit whose noise was not taken off, in a
    record that ends over the background it holds before its direct sound: by
    ISO 3382-1:2009, 4.2.2.3 such a record does not show the final background
    level, and what the band ends at is the response still decaying, a later
    sound or a louder background.

    :param response: The record.
    :param analysis: The analysis of the band.
    :param increments: Its increments, up to where the band is read to end.
    :return: The mean power of the last tenth of what the band holds from the
        start of its integrals; zero for any other band.
    """
    if (
        analysis.buried
        or analysis.integration.seen
        or not response.part.ends_over_its_background
    ):
        return 0.0
    held = increments[response.onset.start :]
    tenth = max(int(NOISE_TAIL_FRACTION * held.size), 1)
    return float(np.mean(held[-tenth:]))


def _unsettled_in_a_window(
    response: _Response,
    bank: BandBank | None,
    index: int,
    analysis: _decay.BandDecay | None,
    window: tuple[int, int],
) -> bool:
    """Whether the level a band ends at would move a window that closes.

    By more than the just noticeable difference of G (:func:`_moves_the_level`), of
    a band with no decay line: :func:`_unsettled_level`, over the length of the
    window. One with a line is asked what it holds beside its decay instead
    (:class:`_OtherSound`), as is every band read as the record cut before a sound.

    :param response: The record.
    :param bank: The bands of the analysis, or ``None`` for the broadband response.
    :param index: Which band.
    :param analysis: The analysis of the band (:func:`_analysed`).
    :param window: First sample of the window and one past its last.
    """
    if analysis is None or math.isfinite(analysis.integration.decay_constant):
        return False
    kernel = None if bank is None else _decay.band_kernel(bank, index)
    measured = response.measured
    read = measured.band(kernel).early[: response.stop(bank, index)]
    level = _unsettled_level(response, analysis, read[: analysis.ends])
    opens, closes = window
    return level > 0.0 and _moves_the_level(
        level * (closes - opens), _window_energy(measured.x[opens:closes], kernel)
    )


def _without_what_it_ends_at(
    response: _Response,
    fs: float,
    bank: BandBank | None,
    index: int,
    analysis: _decay.BandDecay,
    increments: NDArray[np.float64],
) -> _OpenIntegral | None:
    """The integral of a band with no decay to fit, less the level it ends at.

    Asked in a record that ends in its background, of a band not shown to
    hold a later sound: one with no line, or with one so flat that it met no noise
    within the record and is truncated less than 15 dB under the energy of the band
    (:func:`phonometry.room._decay.tail_outweighs`). One that ends over the
    background before the direct sound in a record that sounds again is read up to
    where it does (:func:`_up_to_the_later_sound`); every other band has the level it
    ends at taken from every sample, and nothing added.

    :param response: The record.
    :param fs: Sample rate in Hz.
    :param bank: The bands of the analysis, or ``None`` for the broadband
        response.
    :param index: Which band.
    :param analysis: The analysis of the band.
    :param increments: Its increments, up to where the band is read to end.
    :return: The integral; ``None`` where the level the band ends at is a
        sound of its own, not to be taken from it: shown to stand over what
        the band holds before the direct sound
        (:func:`phonometry.room._decay.stands_over_its_background`), in a
        record that is one decay and a band that holds more than that level
        and is shown to decay to it
        (:func:`phonometry.room._decay.decays_to_its_end`).
    """
    onset, integration = response.onset, analysis.integration
    held = increments[onset.start :] - integration.noise
    if not analysis.buried:
        over = _decay.stands_over_its_background(
            response.given,
            bank,
            index,
            offset=response.offset,
            analysis=analysis,
        )
        cut = _before_it_sounds_again(response, fs)
        if cut is not None and cut.x.size < increments.size:
            shorter = (
                _up_to_the_later_sound(cut, fs, bank, index, increments)
                if over
                else None
            )
            if shorter is not None:
                return shorter
        elif (
            over
            and response.verdict.kind == "decay"
            and not _decay.holds_no_energy(float(np.sum(held)) / fs)
            and _decay.decays_to_its_end(increments, fs, onset, analysis)
        ):
            return None
    energy = np.asarray(np.cumsum(held[::-1])[::-1] / fs, dtype=np.float64)
    return _OpenIntegral(
        energy=energy if energy.size else np.zeros(1),
        start=onset.start,
        stop=max(increments.size, onset.start),
        noise_met=True,
        cut_short=bool(settled(integration.dynamic_range) < _MINIMUM_DECAY_RANGE_DB),
        buried=True,
    )


def _every_sample(
    increments: NDArray[np.float64],
    fs: float,
    onset: _decay.Onset,
    analysis: _decay.BandDecay | None,
    unsettled: float = 0.0,
) -> _OpenIntegral:
    """The integral of a band as its record holds it, nothing taken or added.

    :param increments: The increments of the band, up to where it is read to
        end.
    :param fs: Sample rate in Hz.
    :param onset: Where the direct sound starts.
    :param analysis: The analysis of the band; ``None`` for a record that
        ends in separate arrivals.
    :param unsettled: The level its broadband response ends at, where the record
        does not show it to be its background (:func:`_unsettled_level`).
    """
    held = increments[onset.start :]
    energy = np.asarray(np.cumsum(held[::-1])[::-1] / fs, dtype=np.float64)
    return _OpenIntegral(
        energy=energy if energy.size else np.zeros(1),
        start=onset.start,
        stop=max(increments.size, onset.start),
        noise_met=False,
        cut_short=bool(
            analysis is not None
            and analysis.recorded
            and analysis.integration.seen
            and settled(analysis.integration.truncation_level)
            > -_MINIMUM_DECAY_RANGE_DB
        ),
        whole=True,
        silence=None if analysis is None else analysis.silence,
        unsettled=unsettled,
    )


def _open_integral(
    response: _Response, fs: float, bank: BandBank | None, index: int
) -> _OpenIntegral:
    """Integral of one band of a response from each sample to infinity.

    The curve of the response windowed before it is filtered
    (ISO 3382-1:2009, A.3.5), closed the way 5.3.3 closes a backward
    integral: it stops where the line fitted to the squared band response
    crosses the background noise, the noise power is taken from each sample
    up to there, and the part cut off is added as the constant C of
    Equation (3). A record that ends while it still decays is continued
    along that line from its last sample. A band read as one decay and
    truncated less than 15 dB under its energy is given no tail, which would outweigh what it holds
    (:func:`phonometry.room._decay.tail_outweighs`).

    Neither is done where the record itself says there is nothing to
    estimate or to continue:

    - A record made of separate arrivals with digital silence between them
      holds no background noise and no decay (:func:`_band_noise`).
    - A record that digital silence follows was recorded whole. Where its
      band never meets a noise floor, or meets the level of the end of a
      window laid over its decay and not its background
      (:class:`phonometry.room._decay.BandDecay`), nothing lies past its
      last sample.

    Both are integrated whole: every sample counts, nothing is taken from
    it and nothing is added. The integral is cut short of the 30 dB of A.2.1
    when its tail lies less than 30 dB under the whole energy, added or not, when
    the tail past such a window would have, or when a record that ends on
    its last sample holds too little of a decay (:func:`_falls_short`).

    A band that shows no decay to fit, in a record that ends at the level of
    the noise before its direct sound, is a band its background buries, and so is
    one whose line is truncated less than 15 dB under its energy and met no noise
    within that record: the free-field response of a source in its low bands, where
    the short arrival stands 20 dB over the noise and the smoothing that finds a decay
    runs over it. Nothing can be truncated there, and integrated whole the
    band would hold the noise of the whole record, more of it the longer the
    record. The noise power is taken from every sample up to the end of the
    record instead and nothing is added, which leaves the energy right in
    the mean and scattered by decibels from one record to the next; the
    energy can come out at or under zero, and the band then has no level.
    That rule reads the record as a whole, its end against what precedes its
    direct sound, and it decides wherever the band cannot be asked. Where it
    can, the band is asked first whether what it ends at is its background,
    and two answers keep that level from being taken from every sample:

    - In a record that sounds again after its decay, a band with no decay to
      fit that is shown to end over what it holds before the direct sound is
      read up to where the record sounds again
      (:func:`_up_to_the_later_sound`).
    - In a record of one decay, a band shown to end over what it holds
      before the direct sound
      (:func:`phonometry.room._decay.stands_over_its_background`), and to
      decay all the way to that end
      (:func:`phonometry.room._decay.decays_to_its_end`), ends in a sound of
      its own: nothing is taken from it and nothing is added. A band that
      holds no more than the level it ends at has none of its own and stays
      buried, and so does one that keeps a level, goes flat or comes up,
      which ends in a background louder than the one before the direct
      sound and not in its decay.

    Before any of this, a band shown to hold a later sound of its record,
    with a decay line or not, is read as the record cut at its first later
    sound reads it, as :func:`phonometry.room.room_parameters` reads it
    (:attr:`phonometry.room._decay.BandDecay.later`): the integral is that of
    the cut record. A band that rises to the level a record ends at over its
    background is read the same way (witness ``"rises"``).

    A band :func:`phonometry.room.room_parameters` reads as lying in its
    noise (:attr:`phonometry.room._decay.BandDecay.buried`) has already
    shown what it ends at, and is not asked. That band rule was set on the
    ratios C, D and Ts, read up to where the band meets its noise, and is
    not applied to an integral that runs to infinity.

    In a record that ends under the background its decay met, faded out or
    gated, each of these ends where the band is read to end, before that fall
    (:attr:`phonometry.room._decay.BandDecay.ends`), and so does each band of
    a response deconvolved from a recording, where the recording stops
    holding what the reference played in it (:meth:`_Response.stop`). Its
    increments are those of the whole record, read up to there.

    A filtered band whose background stands after its decay and falls at once
    while the record runs ends at that fall too, and the level it held is the
    noise taken from it (:func:`phonometry.room._decay._background_falls`). So does
    one that does not show the fall, where the other bands of the analysis show it
    together (:class:`phonometry.room._decay._BandsTogether`).

    :param response: The response, timed from the direct sound the integral
        counts from.
    :param fs: Sample rate in Hz.
    :param bank: The bands of the analysis, or ``None`` for the broadband
        response.
    :param index: Which band.
    :return: The integral from each sample on.
    """
    kernel = None if bank is None else _decay.band_kernel(bank, index)
    increments = response.measured.band(kernel).early
    increments = increments[: response.stop(bank, index)]
    analysis = None
    if not response.ends_in_arrivals:
        analysis = _band_decay(response, bank, index)
        later = analysis.later
        if later is not None:
            left_out = float(np.sum(increments[later.cut :])) / fs
            alone = later.cut_for_it_alone
            cut = response.cut_at(later.cut, later.verdict, of_one_band=alone)
            return _open_integral(cut, fs, bank, index).leaving_out(left_out, later)
        # Up to where the band is read to end, for a record edited past it.
        increments = increments[: analysis.ends]
    integral = _closed_integral(response, fs, bank, index, analysis, increments)
    if integral.left_out is not None:
        # Read of the record cut before its later sound, with the cuts of that.
        return integral
    return integral.bounded_by(_cuts_of(response, kernel, increments.size))


def _closed_integral(
    response: _Response,
    fs: float,
    bank: BandBank | None,
    index: int,
    analysis: _decay.BandDecay | None,
    increments: NDArray[np.float64],
) -> _OpenIntegral:
    """The integral of :func:`_open_integral`, closed as the record says.

    :param response: The response.
    :param fs: Sample rate in Hz.
    :param bank: The bands of the analysis, or ``None`` for the broadband
        response.
    :param index: Which band.
    :param analysis: The analysis of the band, not shown to hold a later sound;
        ``None`` for a record that ends in separate arrivals.
    :param increments: The increments of the band, up to where it is read to
        end.
    """
    onset = response.onset
    if analysis is None or analysis.integration.whole:
        return _every_sample(increments, fs, onset, analysis)
    if analysis.recorded:
        no_line = not math.isfinite(analysis.integration.decay_constant)
        # A filtered band is asked whether it rises to the level it ends at, and
        # the broadband response is not.
        asked = no_line and bank is None
        level = _unsettled_level(response, analysis, increments) if asked else 0.0
        return _every_sample(increments, fs, onset, analysis, level)
    return _line_integral(response, fs, bank, index, analysis, increments)


def _left_out_of_its_decay(
    response: _Response,
    analysis: _decay.BandDecay,
    past: NDArray[np.float64],
    fs: float,
) -> bool:
    """Whether what a band holds past the level its line met is more of its decay.

    A decay that met its background goes on at one level, and one whose direct sound
    met the level the record ends at goes on falling. The mean powers of the two
    halves of that part are compared on their scatter
    (:func:`phonometry.room._decay.shown_over`), by what the record says of its end:

    - One that ends over the background it holds before its direct sound ends in its
      decay or in a louder background. It is the latter where the second half is
      shown to have fallen by less than the just noticeable difference of G.
    - One that holds nothing before its direct sound says nothing of its end, and
      the first half has to be shown to stand over the second.
    - One that ends in the background it holds before its direct sound has met it.

    The spectrum of the broadband response is not flat and says no degrees of
    freedom: there the second half has to lie under the first by more than that
    just noticeable difference, on the two mean powers as they are.

    :param response: The record.
    :param analysis: The analysis of the band.
    :param past: Its increments from that point to where the band is read to end.
    :param fs: Sample rate in Hz.
    """
    half = (past.size + 1) // 2
    over = response.part.ends_over_its_background
    if half < 1 or (response.part.ends_in_its_background and not over):
        return False
    first, second = float(np.mean(past[:half])), float(np.mean(past[-half:]))
    if math.isinf(analysis.bandwidth):
        return _moves_the_level(first - second, first)
    dof = 2.0 * analysis.bandwidth * half / fs
    if over:
        jnd = cast("float", TABLE_A1["G"].just_noticeable_difference)
        level = 10.0 ** (-jnd / 10.0)
        return not _decay.shown_over(second, dof, first, dof, times=level)
    return _decay.shown_over(first, dof, second, dof, times=1.0)


def _where_it_sounds_again(response: _Response, fs: float, ends: int) -> int:
    """The sample a record first sounds again at, or where it ends.

    :param response: The record.
    :param fs: Sample rate in Hz.
    :param ends: Where the record is read to end.
    """
    later = _decay.first_later_sound(response.verdict)
    if later is None:
        return ends
    return min(ends, response.onset.index + round(later.time * fs))


def _falls_short(
    response: _Response,
    analysis: _decay.BandDecay,
    early: _decay.EarlyCurve,
    increments: NDArray[np.float64],
    fs: float,
    unsettled: float,
) -> bool:
    """Whether a band ends before it has decayed the 30 dB of ISO 3382-1:2009, A.2.1.

    Shown by a tail less than 30 dB under its energy. A band with no decay line has
    none, and the level a line meets can be the decay itself, met by the few
    milliseconds of the direct sound. A band with no line, and any band of a record
    that ends over the background it holds before its direct sound, is asked for a
    maximum 30 dB over the level it ends at; and since the direct sound can stand so
    far over a decay that has not fallen 10 dB, for a level that moves by no more than
    the just noticeable difference of G with that level kept, or with the part of its
    decay left out past the point it was met at (:func:`_left_out_of_its_decay`).
    A later sound is no part of that decay. A band shown to hold one is read on the
    record cut before it, and the broadband response is asked up to it.

    :param response: The record.
    :param analysis: The analysis of the band.
    :param early: Its early curve, with the tail of its decay line.
    :param increments: Its increments, up to where the band is read to end.
    :param fs: Sample rate in Hz.
    :param unsettled: What :func:`_unsettled_level` says of a band with no line.
    """
    integration = analysis.integration
    if settled(early.truncation_level) > -_MINIMUM_DECAY_RANGE_DB:
        return True
    no_line = not math.isfinite(integration.decay_constant)
    asked = no_line or response.part.ends_over_its_background
    if asked and settled(integration.dynamic_range) < _MINIMUM_DECAY_RANGE_DB:
        return True
    kept = float(early.energy[0])
    if no_line:
        level = unsettled
        if not response.part.holds_background_before and _decay.decays_to_its_end(
            increments, fs, response.onset, analysis
        ):
            level = integration.noise
        return _moves_the_level(level * (early.stop - early.start) / fs, kept)
    ends = increments.size
    if math.isinf(analysis.bandwidth):
        ends = _where_it_sounds_again(response, fs, ends)
    past = increments[early.stop : ends]
    left_out = float(np.sum(past)) / fs
    return _moves_the_level(left_out, kept + left_out) and _left_out_of_its_decay(
        response, analysis, past, fs
    )


def _line_integral(
    response: _Response,
    fs: float,
    bank: BandBank | None,
    index: int,
    analysis: _decay.BandDecay,
    increments: NDArray[np.float64],
) -> _OpenIntegral:
    """The integral of a band closed at its noise or at the end of its record.

    Where its decay line has a tail that outweighs what the band holds
    (:func:`phonometry.room._decay.tail_outweighs`), that tail is left out, as
    :func:`phonometry.room.room_parameters` leaves it out of C50, C80, D50 and Ts.
    A line that met no noise either is no more of a decay than none: in a record that
    ends in its background both have the level the band ends at taken from every sample,
    unless the band is shown to decay to that level over its background
    (:func:`_without_what_it_ends_at`). It then keeps its samples as they are.

    The parameters are those of :func:`_closed_integral`, of a band neither integrated
    whole nor read as recorded.
    """
    onset, integration = response.onset, analysis.integration
    no_line = not math.isfinite(integration.decay_constant)
    early = _decay.early_curve(increments, fs, onset, integration, centre=None)
    outweighed = _decay.tail_outweighs(
        early,
        integration,
        analysis.kind,
        stopped_short=response.stop(bank, index) is not None,
    )
    own_power = 0.0
    if (
        (no_line or (outweighed and not integration.seen))
        and integration.noise > 0.0
        and response.part.ends_in_its_background
    ):
        closed = _without_what_it_ends_at(
            response, fs, bank, index, analysis, increments
        )
        if closed is not None:
            return closed
        own_power = integration.noise
    unsettled = _unsettled_level(response, analysis, increments) if no_line else 0.0
    # Asked of the curve with its tail: one given none would lack nothing.
    cut_short = _falls_short(response, analysis, early, increments, fs, unsettled)
    if outweighed:
        early = _decay.early_curve(
            increments, fs, onset, integration, centre=None, tail=False
        )
    past = None if analysis.silence is None else analysis.silence.past
    return _OpenIntegral(
        energy=early.energy,
        start=early.start,
        stop=early.stop,
        noise_met=integration.seen,
        cut_short=cut_short,
        own_power=own_power,
        unsettled=unsettled,
        silence=analysis.silence,
        past=0.0 if past is None else float(np.sum(increments[early.stop :])) / fs,
    )


#: What a warning of an open integral says of a band: the later sound of its
#: record was left out of it, because it ends over its background
#: (``"left out"``) or is shown to hold that sound, ending in it (``"ends"``, or
#: ``"unmet"`` where the record cut before it shows no background its decay
#: meets) or with no decay line for it (``"holds"``); or what it holds after a
#: lower stretch was, because it rises from there to the level its record ends at
#: over its background (``"rises"``); or that sound was kept in it, or it
#: was read whole, its end a sound of its own (``"own"``) or a level its record
#: does not show to be its background (``"unsettled"``, or ``"unsettled cut"`` for
#: a band read of the record cut before a later sound).
OpenNote = Literal[
    "left out",
    "ends",
    "unmet",
    "holds",
    "rises",
    "later",
    "own",
    "unsettled",
    "unsettled cut",
]
_LEFT_OUT: Final = "left out"
_UNSETTLED_CUT: Final = "unsettled cut"


def _moves_the_level(part: float, whole: float) -> bool:
    """Whether a part of an energy moves its level by more than the JND of G.

    Taken out of the whole, against the just noticeable difference of the
    sound strength (ISO 3382-1:2009, Table A.1).

    :param part: The part.
    :param whole: The energy it is a part of.
    """
    jnd = cast("float", TABLE_A1["G"].just_noticeable_difference)
    if whole <= 0.0:
        return part > 0.0
    if part >= whole:
        return True
    return bool(settled(-10.0 * math.log10(1.0 - part / whole)) > jnd)


def _held_note(later: _decay.LaterSound) -> OpenNote:
    """What a warning says of a later sound a band is shown to hold."""
    if later.met or later.witness == "rises":
        return later.witness
    return "unmet"


def _end_notes(integral: _OpenIntegral, seconds: float, kept: float) -> list[OpenNote]:
    """What there is to say of the level a band ends at, where it was not taken off.

    :param integral: The open integral of the band.
    :param seconds: How long it runs from the sample its level is read from.
    :param kept: The energy it holds from there on.
    """
    unsettled: OpenNote = "unsettled" if integral.left_out is None else _UNSETTLED_CUT
    levels: dict[OpenNote, float] = {
        "own": integral.own_power,
        unsettled: integral.unsettled,
    }
    return [
        note
        for note, power in levels.items()
        if power > 0.0 and _moves_the_level(power * seconds, kept)
    ]


def _open_notes(
    response: _Response, integral: _OpenIntegral, fs: float, first: int
) -> list[OpenNote]:
    """What there is to say of the level a band has from a sample on.

    :param response: The record.
    :param integral: The open integral of the band.
    :param fs: Sample rate in Hz.
    :param first: Sample of the record the level is read from.
    :return: Each note that applies: a later sound left out, a later sound
        kept, or a level the band ends at that was not taken from it, where
        it moves the level by more than the just noticeable difference of G
        (:func:`_moves_the_level`).
    """
    if first >= integral.stop:
        return []
    kept = float(integral.energy[first - integral.start])
    notes: list[OpenNote] = []
    if integral.left_out is not None:
        if _moves_the_level(integral.left_out, kept + integral.left_out):
            later = integral.later
            notes.append(_LEFT_OUT if later is None else _held_note(later))
    elif (
        not integral.whole
        and not response.ends_in_arrivals
        and response.verdict.kind == "resounds"
        and not _decay.holds_no_energy(kept)
    ):
        again = max(response.sample(response.verdict.time, fs), first)
        if again < integral.stop and _moves_the_level(
            float(integral.energy[again - integral.start]), kept
        ):
            notes.append("later")
    return [*notes, *_end_notes(integral, (integral.stop - first) / fs, kept)]


def _warn_open(
    response: _Response,
    name: str,
    bank: BandBank | None,
    lowest: Mapping[OpenNote, int],
) -> None:
    """Warn of the bands whose level rests on what the record ends in.

    One warning a note, each naming its lowest band.

    :param response: The record.
    :param name: How the caller named it.
    :param bank: The bands of the analysis, or ``None`` for the broadband
        response.
    :param lowest: The lowest band of each note (:func:`_open_notes`).
    """
    jnd = TABLE_A1["G"].just_noticeable_difference
    seconds = response.verdict.time
    if _LEFT_OUT in lowest:
        warn_caller(
            f"The {_label(bank, lowest[_LEFT_OUT])} of '{name}' shows no decay to "
            "fit over the level it ends at, and that level stands over its "
            "background, read before the direct sound, in a record that sounds "
            f"again {seconds:.3f} s after it: the band ends in a later sound and "
            "not in the background its decay met. It was read up to where the "
            "record sounds again, as ISO 3382-1:2009, 5.3.3 reads a band up to its "
            f"t1, and the later sound, which would add more than {jnd:g} dB to its "
            "level, was left out: the record cannot tell whether it belongs to the "
            "response.",
            AuditoriumWarning,
        )
    _warn_held_later_sound(
        response,
        name,
        bank,
        lowest,
        f"the later sound, which would add more than {jnd:g} dB to its level, was "
        "left out",
    )
    if "later" in lowest:
        warn_caller(
            f"'{name}' sounds again {seconds:.3f} s after its direct sound: after "
            "its decay has met its background or digital silence "
            "(ISO 3382-1:2009, 5.3.3), or more than its own reverberation time "
            f"after the sound before it. The {_label(bank, lowest['later'])} was "
            f"integrated past that sound, which holds more than {jnd:g} dB of its "
            "level, and the record cannot tell whether it belongs to the response. "
            "A band whose decay line meets its background before that sound is "
            "read up to its t1 and leaves it out, and a band shown to hold that "
            "sound is read as the record cut before it; this band is neither.",
            AuditoriumWarning,
        )
    if "own" in lowest:
        warn_caller(
            f"The {_label(bank, lowest['own'])} of '{name}' shows no decay to fit, "
            "and the level it ends at stands over the background it holds before "
            "the direct sound: over twice that power, with 99 % confidence where "
            "both stretches hold the same noise. In a record that ends in its "
            "background that level was taken for the band's own sound and not for "
            "background noise (ISO 3382-1:2009, 5.3.3): nothing was taken from the "
            "band and nothing was added, where taking that level from every sample "
            f"would move the level of the band by more than {jnd:g} dB. A decay "
            "that meets a background louder than the one before the direct sound "
            "can read the same.",
            AuditoriumWarning,
        )
    _warn_unsettled(name, bank, lowest)


def _warn_unsettled(
    name: str, bank: BandBank | None, lowest: Mapping[OpenNote, int]
) -> None:
    """Warn of the bands that end at a level not shown to be their background.

    One warning for the bands read of the whole record and one for those read
    of the record cut before a later sound, each naming its lowest band
    (:func:`_unsettled_level`).

    :param name: How the caller named the record.
    :param bank: The bands of the analysis, or ``None`` for the broadband
        response.
    :param lowest: The lowest band of each note (:func:`_open_notes`).
    """
    jnd = TABLE_A1["G"].just_noticeable_difference
    read: dict[OpenNote, str] = {
        "unsettled": "the record",
        _UNSETTLED_CUT: "the record it is read of, cut where it sounds again,",
    }
    for note, record in read.items():
        if note not in lowest:
            continue
        warn_caller(
            f"The {_label(bank, lowest[note])} of '{name}' shows no decay to fit, "
            f"and {record} ends over the background it holds before its direct "
            "sound, so it does not show the final background level of the band "
            "(ISO 3382-1:2009, 4.2.2.3): the level the band ends at is the response "
            "still decaying, a later sound or a louder background, and the record "
            "cannot tell which. Nothing was taken from the band and nothing was "
            "added: its level lacks the rest of the decay if the response still "
            "decays, and if it does not it holds that level, which taken from every "
            f"sample would move it by more than {jnd:g} dB.",
            AuditoriumWarning,
        )


def _warn_held_later_sound(
    response: _Response,
    name: str,
    bank: BandBank | None,
    lowest: Mapping[OpenNote, int],
    done: str,
) -> None:
    """Warn of the bands read as the record cut before a later sound they hold.

    One warning for each thing that shows it
    (:attr:`phonometry.room._decay.LaterSound.witness`), and one for the bands
    that end in it and meet no background before it, each naming its lowest
    band. A band that rises to the level it ends at has one of its own, which
    needs no later sound of the whole record.

    :param response: The record.
    :param name: How the caller named it.
    :param bank: The bands of the analysis, or ``None`` for the broadband
        response.
    :param lowest: The lowest band of each note (:func:`_held_note`).
    :param done: What was done with the later sound, as the warning says it.
    """
    if "rises" in lowest:
        warn_caller(
            f"The {_label(bank, lowest['rises'])} of '{name}' rises to the level it "
            "ends at from a stretch it holds lower, in a record that ends over the "
            "background it holds before its direct sound and so does not show the "
            "final background level of the band (ISO 3382-1:2009, 4.2.2.3). It was "
            "read as the record cut at that stretch reads it, and "
            f"{done}: the record cannot tell whether it belongs to the response.",
            AuditoriumWarning,
        )
    first = _decay.first_later_sound(response.verdict)
    if first is None:
        return
    seconds = f"{first.time:.3f} s after its direct sound"
    met = (
        "as ISO 3382-1:2009, 5.3.3 reads a band up to where its decay meets its "
        "background"
    )
    shown: dict[OpenNote, tuple[str, str]] = {
        "ends": (
            f"the level it ends at stands over all that the record cut {seconds}, "
            "where it first sounds again, holds after its decay",
            met,
        ),
        "unmet": (
            f"the level it ends at stands over all that the record cut {seconds}, "
            "where it first sounds again, holds over its last fifth",
            "which shows no point where the decay of the band meets its background "
            "(ISO 3382-1:2009, 5.3.3)",
        ),
        "holds": (
            "it shows no decay over the whole record, and what it holds from "
            f"{seconds}, where the record first sounds again, stands over the "
            "background its decay meets before that",
            met,
        ),
    }
    for note, (reason, reading) in shown.items():
        if note not in lowest:
            continue
        warn_caller(
            f"The {_label(bank, lowest[note])} of '{name}' holds a later sound: "
            f"{reason}. It was read as the record cut there reads it, {reading}, "
            f"and {done}: the record cannot tell whether it belongs to the "
            "response.",
            AuditoriumWarning,
        )


def _warn_cut_short(name: str, bank: BandBank | None, thin: Sequence[int]) -> None:
    """Warn about a room response with bands that never reach 30 dB of decay.

    :param name: How the caller named it.
    :param bank: The bands of the analysis, or ``None`` for the broadband
        response.
    :param thin: Those bands, the lowest first.
    """
    if not thin:
        return
    more = f", the lowest of {len(thin)} such bands" if len(thin) > 1 else ""
    warn_caller(
        f"'{name}' has a band that decays less than "
        f"{_MINIMUM_DECAY_RANGE_DB:g} dB before it meets its noise floor or "
        "the record ends, so the room response was cut short of the point "
        f"ISO 3382-1:2009, A.2.1 asks the integral to reach: the "
        f"{_label(bank, thin[0])}{more}.",
        AuditoriumWarning,
    )


def _warn_onset(response: _Response, name: str, *, reference: bool = False) -> None:
    """Warn that the start of the direct sound cannot be trusted.

    Every window of an auditorium measure is counted from the start of the
    direct sound, found on the broadband response (ISO 3382-1:2009, A.3.4).
    With the maximum less than 35 dB over the noise before it the search
    lands on the noise, earlier than the sound by any amount, and the 5 ms,
    10 ms, 20 ms and 80 ms limits fall where it put them. A start the caller
    gave was not searched for, and nothing is said of it.

    The text ends with the way to give the start: ``onset_time_s``, or, for
    a free-field ``reference``, which that argument does not time, the level
    :func:`sound_pressure_exposure_level` reads of it from a given start.
    """
    snr = response.onset.snr
    if math.isnan(snr) or settled(snr) >= _decay.ONSET_MIN_SNR_DB:
        return
    remedy = (
        "measure its level with sound_pressure_exposure_level, which takes "
        "onset_time_s, over the limits and fraction of this call, and pass it as "
        "reference_level"
        if reference
        else "pass onset_time_s"
    )
    warn_caller(
        f"The start of the direct sound of '{name}' could not be told from "
        f"the background: the peak is {snr:.0f} dB above the noise before it, "
        "and this library finds the start by the rule of "
        "ISO 3382-1:2009, A.3.4 only when the peak is "
        f"{_decay.ONSET_MIN_SNR_DB:.0f} dB above that noise. Every time "
        f"limit of this measure is counted from that start: {remedy}.",
        AuditoriumWarning,
    )


def _warn_offset(
    response: _Response, name: str, bank: BandBank | None, fs: float
) -> None:
    """Warn of an offset taken off a record with nothing before its direct sound.

    Only where it would move what a band holds, the integral its exposure level is
    read from (:func:`_open_integral`), by more than 0.5 dB
    (:func:`phonometry.room._offset.moved_by_an_offset`). An offset read against the
    background before the direct sound is taken off with nothing said.
    """
    if response.given.holds_background_before or abs(response.offset) <= 0.0:
        return

    def energy_of(read: _Response, index: int) -> float:
        return float(_open_integral(read, fs, bank, index).energy[0])

    left_in = replace(response, offset=0.0, centred=response.x)
    moved = moved_by_an_offset(
        range(_n_bands(bank)),
        functools.partial(energy_of, response),
        functools.partial(energy_of, left_in),
    )
    if moved is not None:
        band = _label(bank, moved.band)
        text = offset_text(f"'{name}'", response.x, response.offset, band, moved.shift)
        warn_caller(text, AuditoriumWarning)


def _warn_edited_end(response: _Response, name: str) -> None:
    """Warn that a record was read before an end under its background.

    A record faded out or gated at its end holds in its last tenth no
    "final background level following the decay" (ISO 3382-1:2009,
    4.2.2.3): every band of it is read as the record that ends before the
    fall (:attr:`phonometry.room._decay.Verdict.faded`), and every integral
    of this measure ends there.
    """
    faded = response.verdict.faded
    if math.isnan(faded):
        return
    warn_caller(
        f"'{name}' ends under the background its decay met: its broadband "
        "response holds a level and then falls 10 dB or more under it, as a "
        "record faded out or gated at its end does, so its last tenth is not "
        "the final background level following the decay (ISO 3382-1:2009, "
        f"4.2.2.3). Every band is read as the record that ends {faded:.3f} s "
        "after its direct sound, before that fall, and a band whose own level "
        "falls that way earlier ends there.",
        AuditoriumWarning,
    )


#: What the part of a band left out of a level after a background would move.
_MOVES_THE_LEVEL: Final = "its level by more than 1 dB"


def _note_silence(
    silence: BandsBeforeSilence,
    bank: BandBank | None,
    index: int,
    analyses: Mapping[str, _decay.BandDecay | None],
    closes: float,
    *,
    closed: bool = True,
) -> None:
    """Note what the end of a band before digital silence does not tell a window.

    A window that closes before the band starts to rise to the level it ends at
    holds nothing of that sound. One that closes is read to its end, and leaves
    nothing out after a background the band met inside the record.

    :param silence: What was noted of the bands so far.
    :param bank: The bands of the analysis, or ``None`` for the broadband
        response.
    :param index: The band.
    :param analyses: Its analysis in each response (:func:`_analysed`), by the name
        of the response.
    :param closes: Seconds from the direct sound at which the window closes.
    :param closed: Whether the window closes, or runs to where the band is read to.
    """
    for name, analysis in analyses.items():
        told = None if analysis is None else analysis.silence
        if told is None:
            continue
        if told.rises is not None and told.rises >= closes:
            told = told._replace(rises=None)
        if closed or (told.past is not None and not told.past.moves):
            told = told._replace(past=None)
        silence.note(index, _label(bank, index), told, name)


def _note_open_silence(
    silence: BandsBeforeSilence,
    bank: BandBank | None,
    index: int,
    integral: _OpenIntegral,
    first: int,
    name: str,
) -> None:
    """The same of an integral that runs to infinity from a sample on.

    What the band holds after a background it met inside the record is said where
    it would move the level by more than the just noticeable difference of G
    (:func:`_moves_the_level`).

    :param silence: What was noted of the bands so far.
    :param bank: As for :func:`_note_silence`.
    :param index: The band.
    :param integral: Its open integral.
    :param first: Sample of the record the level is read from.
    :param name: How the caller named the record.
    """
    told = integral.silence
    if told is None:
        return
    kept = 0.0
    if first < integral.stop:
        kept = float(integral.energy[first - integral.start])
    if not _moves_the_level(integral.past, kept + integral.past):
        told = told._replace(past=None)
    silence.note(index, _label(bank, index), told, name)


def _warn_before_silence(
    silence: BandsBeforeSilence,
    held: str = "level",
    moves: str = _MOVES_THE_LEVEL,
) -> None:
    """Warn of what the end of a band before digital silence does not tell.

    :param silence: What was noted of the bands.
    :param held: What was read of the band.
    :param moves: What the part left out of one after a background would move.
    """
    ends = of_its_samples(f"its {held} holds", f"the {held} of the band holds", moves)
    for text in silence.texts(ends):
        warn_caller(text, AuditoriumWarning)


def _noise_power(response: _Response, analysis: _decay.BandDecay | None) -> float:
    """Noise power a band of a response carries through a closed window.

    The mean noise power of the band where its decay meets the background
    inside the record (ISO 3382-1:2009, 5.3.3), or where it shows no decay
    line and the record shows that it lies in that noise
    (:attr:`phonometry.room._decay.BandDecay.buried`), and zero where it does
    not, or where the record holds no background noise
    (:func:`_band_noise`). It is zero as well for a band of a record
    with no single decay that ends in a sound of its own, whose integral had
    nothing taken off
    (:attr:`phonometry.room._decay.Integration.floor_noise`). A window cut
    from the record and filtered alone holds, in the mean, that power times
    its own length, whatever the filter rings for: the energy the filter
    keeps of each sample of stationary noise does not depend on where the
    window ends.
    """
    return _band_noise(response, analysis)[0]


def _band_noise(
    response: _Response, analysis: _decay.BandDecay | None
) -> tuple[float, float]:
    """The noise power of a band where it is known, and the most it can be.

    The first is :func:`_noise_power`. The second is the same, but for a
    band that shows no decay line and is not shown to lie in its noise: the
    power of its last tenth, the level it ends at, which can be background
    noise or still sound and which the record cannot tell apart. Where it
    can, because the record holds background before its direct sound and ends
    above it (:attr:`phonometry.room._decay.GivenRecord.ends_in_its_background`), that
    level is sound, and the two are the same. A lateral response, with no
    direct sound to fall from, can read as a steady sound over a noise of its
    own: its verdict is not asked.

    The integral of ISO 3382-1:2009, 5.3.3 estimates the background noise
    from the end of the record and fits a line to the decay above it. A
    record made of separate arrivals with digital silence between them has
    neither, and the estimate then reads the ringing of the band filter: a
    reversed filter rings before each arrival, the last tenth of the band
    signal holds the ringing before the last one, and a line through the
    arrivals is not the decay of a room. Both are zero for such a record,
    told by its exact zeros: where the record ends in arrivals
    (:attr:`_Response.ends_in_arrivals`), and where what follows the point
    at which the band is said to meet its noise is mostly digital silence,
    which no noise floor is. They are zero as well for a band of a record
    that digital silence follows, where the band neither ends in its background
    nor met one inside the record
    (``recorded`` of :class:`phonometry.room._decay.BandDecay`): the level it
    ends at is that of its decay at the end of a window, and not a noise.
    The decay analysis of the band reads the energies of all three from
    their samples, and :func:`phonometry.room.room_parameters` gives them so.
    """
    if analysis is None:
        return 0.0, 0.0
    integration = analysis.integration
    if integration.whole or analysis.recorded:
        return 0.0, 0.0
    if analysis.buried:
        return integration.noise, integration.noise
    known = integration.noise_used
    if (
        not math.isfinite(integration.decay_constant)
        and bool(np.isposinf(integration.truncation_level))
        and integration.noise > 0.0
        and (
            not response.part.holds_background_before
            or response.part.ends_in_its_background
        )
    ):
        return known, integration.noise
    return known, known


def _warn_weak_reference(name: str, thin: Sequence[int]) -> None:
    """Warn about a free-field reference a band of which its noise buries.

    :param name: How the caller named it.
    :param thin: Those bands.
    """
    if not thin:
        return
    warn_caller(
        f"'{name}' has a band that stands less than "
        f"{_MINIMUM_DECAY_RANGE_DB:g} dB above its background noise, or "
        "falls less than that before the record ends, so the free-field "
        "level of that band, and every level referred to it, rests on the "
        "estimate of that noise and can be decibels off.",
        AuditoriumWarning,
    )


def _band_exposure_levels(
    ir: Signal | NumericArrayLike,
    fs: float,
    limits: tuple[float, float] | None,
    fraction: int | np.integer[Any],
    name: str,
    silence: BandsBeforeSilence,
    *,
    onset_time_s: float | None = None,
    check_decay: bool = False,
    reference: bool = False,
) -> tuple[NDArray[np.float64] | None, NDArray[np.float64]]:
    """Per-band exposure levels of one response, from its own direct sound.

    The energy of each band is that of the response windowed before it is
    filtered (ISO 3382-1:2009, A.3.4, A.3.5), from 1 ms before the direct
    sound: what the band filter delivers when it is fed the broadband
    response from there on, its own ringing included however short the
    record. The integral is truncated where the fitted decay meets the noise
    floor and the missing tail is compensated with the fitted rate, which is
    the treatment 5.3.3, Equation (3) prints for exactly this integral and
    which :func:`phonometry.room.decay_curve` gives the same response; a band
    read as one decay and truncated less than 15 dB under its energy is given
    no tail.
    Without it the answer would depend on how long the tape ran: A.2.1 puts a
    lower bound on the upper limit and no upper one, and every second of
    noise past the decay adds energy that is not the source's. A response
    made of separate arrivals, and one that digital silence follows before
    it has met a noise floor, are integrated whole, so a synthetic one is
    unaffected (:func:`_open_integral`).

    A band that shows no decay over a background that runs through the
    record has the noise power taken from all of it, and is NaN where
    nothing is left; one shown to hold a later sound is read as the record cut
    before it, one shown to end in a sound of its own keeps every sample
    (:func:`_without_what_it_ends_at`), and so does one of a record that ends
    over the background it holds before its direct sound
    (:func:`_unsettled_level`), each named where it moves the level
    by more than its just noticeable difference (:func:`_open_notes`).
    ``check_decay`` warns of a room response cut short of
    the 30 dB of A.2.1, and ``reference`` of a free-field response with a
    band less than 30 dB over its noise. ``onset_time_s`` is the start of
    the direct sound where the caller gave it. What the record does not tell of
    the bands that digital silence follows is noted in ``silence``, for the caller
    to say once of every response it reads (:func:`_warn_before_silence`).
    """
    response = _response(ir, fs, onset_time_s)
    bank = _bands(fs, limits, fraction)
    levels = np.empty(_n_bands(bank), dtype=np.float64)
    thin: list[int] = []
    lowest: dict[OpenNote, int] = {}
    cut: list[_CutBand] = []
    for index in range(levels.size):
        integral = _open_integral(response, fs, bank, index)
        energy = float(integral.energy[0])
        whole = _CutWindow.between(response, name, integral.cuts, fs, 0.0)
        if _withheld(cut, index, {"its level": [whole]}):
            levels[index] = math.nan
            continue
        if integral.cut_short or integral.buried:
            thin.append(index)
        for note in _open_notes(response, integral, fs, integral.start):
            lowest.setdefault(note, index)
        _note_open_silence(silence, bank, index, integral, integral.start, name)
        if _decay.holds_no_energy(energy):
            if integral.buried:
                levels[index] = math.nan
                continue
            msg = f"Band {index} of '{name}' has no energy."
            raise ValueError(msg)
        levels[index] = _level(energy, _T0 * _P0**2)
    _warn_onset(response, name, reference=reference)
    _warn_offset(response, name, bank, fs)
    _warn_edited_end(response, name)
    _warn_open(response, name, bank, lowest)
    _warn_window_cuts(bank, cut)
    if reference:
        _warn_weak_reference(name, thin)
    elif check_decay:
        _warn_cut_short(name, bank, thin)
    return _frequencies(bank), levels


@overload
def sound_pressure_exposure_level(
    ir: Signal | NumericArrayLike,
    fs: float | None = None,
    *,
    limits: None,
    fraction: int | np.integer[Any] = 1,
    onset_time_s: float | None = None,
) -> float: ...


@overload
def sound_pressure_exposure_level(
    ir: Signal | NumericArrayLike,
    fs: float | None = None,
    *,
    limits: tuple[float, float] = _DEFAULT_BANDS,
    fraction: int | np.integer[Any] = 1,
    onset_time_s: float | None = None,
) -> NDArray[np.float64]: ...


def sound_pressure_exposure_level(
    ir: Signal | NumericArrayLike,
    fs: float | None = None,
    *,
    limits: tuple[float, float] | None = _DEFAULT_BANDS,
    fraction: int | np.integer[Any] = 1,
    onset_time_s: float | None = None,
) -> float | NDArray[np.float64]:
    r"""Sound pressure exposure level of an impulse response, per band.

    ISO 3382-1:2009, Equation (A.2):

    .. math::

       L_{pE} = 10 \lg \left[ \frac{1}{T_0}
                \int_0^{\infty} \frac{p^2(t)}{p_0^2} \mathrm{d}t \right]
                \ \mathrm{dB}

    with :math:`T_0 = 1` s and :math:`p_0 = 20` uPa. Time zero is the start
    of the direct sound (A.2.1), found once on the broadband response
    (A.3.4) or given as ``onset_time_s``, and shared by every band, and the
    integral opens 1 ms before it, so that its edge falls in the background
    and not inside the rise of the direct sound.

    The response is windowed before it is filtered (A.3.4, A.3.5): each band
    holds the energy its filter delivers when it is fed the broadband
    response from that point on, the ringing of the filter included, so a
    record that stops a few milliseconds after its direct sound still gives
    the whole energy of its lowest band. The integral stops where the fitted
    decay of the band meets its background noise, the noise power is
    subtracted up to there, and the tail cut off is added back with the
    fitted rate (5.3.3, Equation (3)). A record that ends on its last sample
    while the band still decays is continued along the fitted decay from
    there. A band read as one decay and truncated less than 15 dB under its
    energy is given no tail, as :func:`phonometry.room.room_parameters` gives none
    to its C50, C80, D50 and Ts: a line drawn through so little of a decay is not a
    rate to continue it at. The level is then that of the samples of the band, low
    by what the record does not hold. A band not read as one decay, as of a record
    whose sound stops, keeps the tail its line gives it. So does one of a response
    deconvolved from a sweep, stopped where the recording stops holding it, and one
    that holds few decibels of its decay before that stop is uncertain by it: with sweeps of 1.5 s to
    6 s stopped 0.05 s to 0.2 s after their end, in rooms of 1.2 s to 5 s, such levels
    lay up to 1.8 dB over the room in octaves and up to 4.7 dB in one-third octaves,
    and nearer to it in the mean than with no tail.

    The cut that opens the window puts a step into every band. In a band that
    holds little beside the rest of the response, as above a source that plays
    no high frequencies, that step is most of what the filter delivers: the
    level is NaN where the cut delivers more than half of what the band holds,
    as :func:`phonometry.room.room_parameters` withholds its readings, and an
    ``AuditoriumWarning`` names the band.

    A record tells by its exact zeros when there is nothing to subtract or
    to continue. One that 16 zeros or more follow was recorded whole: where
    its band meets no noise floor, or meets the level a window laid over its
    decay ended at and not a background that was there before its direct
    sound too, the integral is the energy of its samples and nothing is
    taken out or added. One made of separate arrivals with digital silence
    between them has no background noise and no decay to fit: it is
    integrated whole as well, whether it ends in silence or on its last
    arrival. A record stored on integers whose background noise lies under
    half a step also rounds most of its noise to zero; the rest, a dense
    scatter one step high, is taken for the noise it is.

    A band that shows no decay to fit, in a record that ends at the level of
    the noise before its direct sound, is buried in its background, as the
    low bands of a free-field arrival are when the noise lies 45 dB under
    the peak of the record. Nothing can be truncated there, so the noise
    power is subtracted from every sample to the end of the record and
    nothing is added. A band truncated less than 15 dB under its energy whose line
    met no noise within such a record is read as one that shows no decay, here and
    below. The level is then right in the mean, and one record scatters about it with a
    standard deviation of up to 2 dB and by up to 4 dB, where integrated whole it grew
    with the length of the record. A band left with no energy is NaN.

    A band of a record that sounds again after its decay is read as the record
    cut where it first does so reads it where it is shown to hold that later
    sound, as :func:`phonometry.room.room_parameters` reads it, with a decay
    line or without one: 5.3.3 reads a band up to its t1, and the later sound
    is left out.

    Any other band is asked first whether what it ends at is its background,
    and in two cases keeps what that would take from it. In a record that
    sounds again after its decay, a band with no decay to fit that is shown to
    end over the background before the direct sound is read up to where the
    record sounds again as well. One that the record cut there finds buried in
    its noise is not shortened: that background is louder after the direct
    sound than before it, and the level is taken from every sample up to its
    end. In a record of one
    decay, a band shown to end over what it holds before the direct sound, and
    to decay all the way to that end, ends in a sound of its own, and nothing
    is taken from it or added. One that holds no more than that level, or keeps
    it, goes flat at it or comes up to it, ends in a background louder than the
    one before the direct sound, and has it taken out. Shown to end over its
    background means over twice it, with 99 % confidence on the scatter of two
    mean powers read over stretches of those lengths. A record with nothing
    before its direct sound cannot be asked for the second, nor can the
    broadband response for either. A recording of the background made with the
    same microphone, gain and sample rate, and deconvolved as the response was,
    put in front of it gives it that background:
    ``np.concatenate([background, ir])``, half a second of it. It does not give
    back what the cut took: in a measured chapel cut 0.51 s after its direct
    sound it takes the 125 Hz octave from 2.1 dB to 2.4 dB low to 0.4 dB to
    0.6 dB, and leaves that of 500 Hz 4.0 dB to 4.5 dB low, with nothing said
    of it. That is for an array. An
    :class:`~phonometry.room.ImpulseResponseResult` joined so becomes one, and is
    read on past what its recording holds of each band: in rooms of 5 s whose
    direct sound holds a tenth of the energy of the decay, recorded until 0.05 s
    after a sweep of 3 s, the 4 kHz octave is then 0.8 dB low, with nothing said,
    where the result reads it within 0.3 dB of the room. For a result, start
    recording half a second before the sweep does and join nothing.

    A.2.1 asks the upper limit to lie at or beyond the point where the decay curve has
    fallen 30 dB, and :func:`sound_strength` raises :class:`AuditoriumWarning` with the
    bands of a room response that do not reach it, or when a band of its free-field
    reference stands less than 30 dB over its noise. A ``truncation_level`` of
    :func:`phonometry.room.room_parameters` above -30 dB shows such a band, but one
    under it does not show 30 dB of decay where the direct sound stands that far over a
    decay the record cuts sooner. :func:`sound_strength` counts that band too where what
    the record holds past the direct sound is more of the decay, worth more than 1 dB of
    its level: with nothing before the direct sound, where it is shown to go on falling.
    This function says nothing of either and evaluates whatever it is given, because the
    same equation is (A.3) applied to a free-field response, which has no reverberant
    decay to reach 30 dB of. The response of a chapel cut 0.51 s after its direct sound,
    over noise 46 dB under it, reads 1.4 dB to 4.5 dB low in the octaves 125 Hz to 1 kHz
    with nothing before the direct sound, and 0.4 dB to 4.1 dB low with 0.5 s of the
    noise before it; :func:`sound_strength` of the same record warns and names the band.

    A record that holds a background before its direct sound and ends over it
    does not show the final background level that ISO 3382-1:2009, 4.2.2.3
    asks of it. A band of it that rises to that level is read as the record cut
    before reads it, and one whose decay line met its own decay has nothing
    taken off, as in :func:`phonometry.room.room_parameters`. An
    ``AuditoriumWarning`` names the lowest band cut where what was left out
    would add more than 1 dB to its level; one cut for its C80 or Ts alone is
    read so with nothing said here, and
    :func:`~phonometry.room.room_parameters` warns of it. Any other band that
    shows no decay to fit has nothing taken off and nothing added, and an
    ``AuditoriumWarning`` names the lowest where the level it ends at, taken
    from every sample, would move it by more than 1 dB.
    Where digital silence follows the record it can be a window laid over a
    decay, and its bands are read as :func:`phonometry.room.room_parameters`
    reads them: one that rises is cut only where that leaves a record that ends
    in the background held before the direct sound, and one read as recorded holds
    what it ends at. An ``AuditoriumWarning`` names the lowest band that rises and
    was not cut, another the lowest whose decay line met the level it ends at, and
    a third the lowest read up to a background it met before, where what it holds
    after that would move its level by more than 1 dB.

    This is the quantity Equations (A.3) to (A.5) also operate on: the same
    function applied to the free-field response at 10 m gives
    :math:`L_{pE,10}`.

    :param ir: Measured impulse response (1D). A
        :class:`phonometry.io.Signal` brings its calibration, which is
        applied; a bare array is read as pascals, so its exposure level is
        only referenced to 20 uPa if the samples already are.
        An :class:`~phonometry.room.ImpulseResponseResult` that carries its
        reference is read band by band only as far as its recording holds what
        the reference played in that band (ISO 18233:2006, B.2 and B.5); an
        array is read as any measured response.
    :param fs: Sample rate in Hz. Required for a bare array; a
        :class:`~phonometry.io.Signal` brings its own, and an explicit value
        that disagrees with it raises instead of silently winning.
    :param limits: ``(f_min, f_max)`` band-centre limits in Hz; default the
        octave bands 125 Hz to 4 kHz (ISO 3382-1:2009, 5.1). ``None``
        integrates the broadband response as a single band.
    :param fraction: Bandwidth fraction (1 = octave, 3 = one-third octave).
    :param onset_time_s: Start of the direct sound, in seconds from the first
        sample of ``ir``. ``None`` finds it: the first sample of the
        squared broadband response within 20 dB of its maximum.
    :return: The exposure level in dB, one entry per band, or a
        :class:`float` for a broadband response.
    :raises ValueError: If the response is not one-dimensional or is silent,
        if ``limits`` is malformed, if a band has no energy, or if
        ``onset_time_s`` falls outside the record.
    :raises TypeError: if ``fraction`` or ``onset_time_s`` is not a single
        number.
    :warns AuditoriumWarning: when the start of the direct sound was
        searched for and the maximum of the response is less than 35 dB
        above the noise before it, so that the start of the direct sound
        cannot be told from the background; when the response holds no
        background before its direct sound and an offset was taken off it that
        would move a band by more than 0.5 dB; when the response ends under the
        background its decay met, faded out or gated, so that every band is
        integrated to where it is read to end (ISO 3382-1:2009, 4.2.2.3);
        when a band is read up to a later sound, or before it rises to the
        level its record ends at over its background (4.2.2.3), or keeps the
        level it ends at as a sound of its own, or when a band is integrated past a later
        sound, and that moves its level by more than
        the 1 dB of the just noticeable difference of G (Table A.1); when a
        band with no decay to fit ends over the background the record holds
        before its direct sound, and the level it ends at would move it by as
        much (4.2.2.3); when digital silence follows a record that ends over its
        background, and a band keeps a sound it rises to or the level its decay
        line met, or leaves out what it holds after a background it met before its
        end, each said once of the lowest such band; when
        the level of a band is withheld (NaN) because the cut that opens the
        window delivers more than half of what the band holds of the response
        (A.3.4), said of the lowest such band.
    """
    fs = resolve_fs(ir, fs, name="ir")
    silence = BandsBeforeSilence()
    _, levels = _band_exposure_levels(
        ir, fs, limits, fraction, "ir", silence, onset_time_s=onset_time_s
    )
    _warn_before_silence(silence)
    return float(levels[0]) if limits is None else levels


@overload
def free_field_reference_level[S: RealScalar](level: S, distance: float) -> float: ...


@overload
def free_field_reference_level[V: RealValues](
    level: V, distance: float
) -> NDArray[np.float64]: ...


@overload
def free_field_reference_level[A: NumericArrayLike](
    level: A, distance: float
) -> float | NDArray[np.float64]: ...


def free_field_reference_level(
    level: NumericArrayLike, distance: float
) -> float | NDArray[np.float64]:
    r"""Free-field level at 10 m from one measured at another distance.

    ISO 3382-1:2009, Equations (A.4) and (A.8), which are the same
    inverse-square correction written once for the exposure level and once
    for the stationary-source pressure level:

    .. math::

       L_{pE,10} = L_{pE,d} + 20 \lg (d/10)\ \mathrm{dB}

    Both are printed for a point "d (>= 3 m) from the source", far enough
    for the free field to have taken over; a shorter distance raises
    :class:`AuditoriumWarning`.

    The note under (A.4) adds that the measurement is to be repeated around
    the source and energy-averaged, "at every 12,5 degrees", to average out
    the source's own directivity. Feed this function the averaged level,
    not one bearing; :func:`directivity_energy_average` is that mean, and
    its docstring says what the printed step does and does not determine.

    :param level: The level measured at ``distance``, in dB. Any shape.
    :param distance: Source-to-microphone distance of that measurement, in
        metres.
    :return: The level referred to 10 m, in dB, in the shape of ``level``; a ``float``
        for a number; an array for a sequence or an array, a zero-dimensional one
        included.
    :raises ValueError: If ``distance`` is not a positive, finite length.
    :raises TypeError: if ``distance`` is not a single number, or ``level`` holds a text
        or a value that is not a real number.
    """
    require_scalar(distance, "distance")
    values = real_array(level, "level")
    if not np.isfinite(distance) or distance <= 0.0:
        msg = f"'distance' must be a positive, finite length in m, got {distance!r}."
        raise ValueError(msg)
    if distance < MIN_REFERENCE_DISTANCE_M:
        warn_caller(
            f"ISO 3382-1:2009, Equations (A.4) and (A.8) are printed for a "
            f"distance of at least {MIN_REFERENCE_DISTANCE_M:g} m; "
            f"{distance:g} m is inside that, where the inverse-square law "
            "need not hold.",
            AuditoriumWarning,
        )
    corrected = values + 20.0 * np.log10(distance / REFERENCE_DISTANCE_M)
    return as_float_or_array(corrected, like=(level,))


def directivity_energy_average(
    levels: NumericArrayLike, *, axis: int | np.integer[Any] = -1
) -> float | NDArray[np.float64]:
    r"""Average a free-field measurement over bearings around the source.

    The note under ISO 3382-1:2009, Equation (A.4) asks for the free-field
    reference to be measured all the way round the source and combined as
    an energy mean, so that the source's own directivity does not decide
    the reference level:

    .. math::

       \overline{L} = 10 \lg \left( \frac{1}{N}
                       \sum_{i=1}^{N} 10^{L_i/10} \right)\ \mathrm{dB}

    An arithmetic mean of the decibel values is a different number, and a
    lower one, for any source that is not omnidirectional.

    The note asks for the measurement "at every 12,5 degrees", and 12.5
    degrees does not divide 360: 28 steps stop at 350 degrees and 29
    overshoot to 362.5. There is no set of bearings that follows the
    printed instruction literally, so what this function checks is what
    the instruction can mean, a uniform sampling of the full turn no
    coarser than the printed step: ``N >= 29`` bearings, 360/N degrees
    apart. The 5 degree survey of 4.2.1, which the same standard uses for
    the source directivity of Table 1, does divide 360 exactly, into 72.

    The mean itself is the one
    :func:`phonometry.building.energy_average_level` computes; this
    function adds the bearing count the note constrains, and averages one
    band per row when it is handed a two-dimensional survey.

    :param levels: The levels measured at the bearings, in dB, one per
        bearing, evenly spaced around the source. A two-dimensional array
        averages one band per row (or per column, see ``axis``), which is
        the shape the rest of this module works in.
    :param axis: Axis the bearings run along; the last by default.
    :return: Their energy mean, in dB: a :class:`float` for a single turn,
        an array with ``axis`` removed for several.
    :raises ValueError: If fewer than ``ceil(360 / 12.5) = 29`` bearings lie
        along ``axis``, or the levels are empty or non-finite.
    :raises TypeError: if ``levels`` holds a text or a value that is not a real number,
        or ``axis`` is not a single number.
    """
    require_scalar(axis, "axis")
    values = real_array(levels, "levels")
    if values.size == 0 or not np.all(np.isfinite(values)):
        msg = "'levels' must be a non-empty array of finite decibel values."
        raise ValueError(msg)
    bearings = values.shape[axis] if values.ndim else 0
    minimum = math.ceil(360.0 / MAX_DIRECTIVITY_STEP_DEG)
    if bearings < minimum:
        msg = (
            f"'levels' holds {bearings} bearing(s) along axis {axis}; "
            "averaging the source directivity out of a free-field reference "
            f"needs a full turn sampled no coarser than "
            f"{MAX_DIRECTIVITY_STEP_DEG:g} degrees, so at least "
            f"{minimum}."
        )
        raise ValueError(msg)
    mean = np.asarray(
        10.0 * np.log10(np.mean(10.0 ** (values / 10.0), axis=cast("int", axis))),
        dtype=np.float64,
    )
    return as_float_if_reduced(mean)


@overload
def reverberation_room_reference_level[S1: RealScalar, S2: RealScalar](
    reverberation_room_level: S1, absorption_area: S2
) -> float: ...


@overload
def reverberation_room_reference_level[V: RealValues, A2: NumericArrayLike](
    reverberation_room_level: V, absorption_area: A2
) -> NDArray[np.float64]: ...


@overload
def reverberation_room_reference_level[S1: RealScalar, V: RealValues](
    reverberation_room_level: S1, absorption_area: V
) -> NDArray[np.float64]: ...


@overload
def reverberation_room_reference_level[A1: NumericArrayLike, A2: NumericArrayLike](
    reverberation_room_level: A1, absorption_area: A2
) -> float | NDArray[np.float64]: ...


def reverberation_room_reference_level(
    reverberation_room_level: NumericArrayLike, absorption_area: NumericArrayLike
) -> float | NDArray[np.float64]:
    r"""Free-field reference level at 10 m from a reverberation-room measurement.

    ISO 3382-1:2009, Equation (A.5):

    .. math::

       L_{pE,10} = L_{pE} + 10 \lg (A/S_0) - 37\ \mathrm{dB}

    with :math:`S_0 = 1` m². The route exists because a room 10 m across
    and anechoic is rarer than a reverberation room: the source is measured
    in the diffuse field instead, and the absorption area converts that
    reading into the free-field one. ``A`` follows from the room's
    reverberation time through Sabine's formula, Equation (A.6), which the
    library publishes as
    :func:`phonometry.room.sabine_absorption_area`. Watch the constant when
    reproducing a hand calculation: (A.6) prints :math:`A = 0.16\,V/T`,
    which is :math:`24 \ln 10 / c_0` at :math:`c_0 = 345.4` m/s, while
    that function defaults to 343 m/s and so to 0.1611. The difference moves
    :math:`10\lg(A/S_0)` by 0.030 dB; pass ``speed_of_sound=345.39`` to get
    the printed constant back.

    The printed 37 dB is :math:`10\lg(1600\pi) = 37.0127` dB rounded;
    see the module docstring for what that rounding costs.

    (A.5) also carries no Waterhouse correction, unlike the reverberation-room
    sound power method of ISO 3741 that it otherwise mirrors. The omitted
    :math:`10\lg(1 + S\lambda/8V)` is worth over a decibel in the 125 Hz
    band of a small room, above the 1 dB just-noticeable difference Table A.1
    gives G. That is a property of the printed method, and this function
    reproduces the method rather than quietly improving it.

    :param reverberation_room_level: Spatial-average sound pressure exposure
        level measured in the reverberation room, in dB. The standard calls
        this :math:`L_{pE}` too, which is the same symbol it gave the level
        measured in the hall under test a page earlier; substituting
        (A.5) into (A.1) as printed would cancel the hall out of G
        altogether. The two roles get different names here, and
        ``docs/ERRATA.md`` carries the rest.
    :param absorption_area: Equivalent sound absorption area of that room,
        in m², broadcast against ``reverberation_room_level``.
    :return: The reference exposure level at 10 m, in dB; a ``float`` when the level and
        the absorption area are both numbers; an array of their broadcast shape when one
        is a sequence or an array, a zero-dimensional one included.
    :raises ValueError: If the absorption area is not a positive, finite area.
    :raises TypeError: if ``absorption_area`` or ``reverberation_room_level`` holds a
        text or a value that is not a real number.
    """
    levels = real_array(reverberation_room_level, "reverberation_room_level")
    area = real_array(absorption_area, "absorption_area")
    if not np.all(np.isfinite(area)) or np.any(area <= 0.0):
        msg = "'absorption_area' must be a positive, finite area in m^2."
        raise ValueError(msg)
    reference = np.asarray(
        levels + 10.0 * np.log10(area) - DIFFUSE_FIELD_REFERENCE_OFFSET_DB,
        dtype=np.float64,
    )
    return as_float_or_array(
        reference, like=(reverberation_room_level, absorption_area)
    )


@overload
def sound_strength_from_power[S1: RealScalar, S2: RealScalar](
    pressure_level: S1, power_level: S2
) -> float: ...


@overload
def sound_strength_from_power[V: RealValues, A2: NumericArrayLike](
    pressure_level: V, power_level: A2
) -> NDArray[np.float64]: ...


@overload
def sound_strength_from_power[S1: RealScalar, V: RealValues](
    pressure_level: S1, power_level: V
) -> NDArray[np.float64]: ...


@overload
def sound_strength_from_power[A1: NumericArrayLike, A2: NumericArrayLike](
    pressure_level: A1, power_level: A2
) -> float | NDArray[np.float64]: ...


def sound_strength_from_power(
    pressure_level: NumericArrayLike, power_level: NumericArrayLike
) -> float | NDArray[np.float64]:
    r"""Sound strength from the source's sound power level.

    ISO 3382-1:2009, Equation (A.9):

    .. math::

       G = L_p - L_W + 31\ \mathrm{dB}

    The third route to G, and the only one that needs no free-field
    measurement at all: the 31 dB is the spread of a point source over the
    sphere of radius 10 m, :math:`10\lg(4\pi \cdot 100) = 30.9921` dB,
    rounded. A.2.1 asks for the source's power level to be measured to
    ISO 3741, which the library implements in
    :mod:`phonometry.emission.sound_power`.

    :param pressure_level: Sound pressure level at the measurement point in
        the room under test, in dB.
    :param power_level: Sound power level of the source, in dB, broadcast
        against ``pressure_level``.
    :return: The sound strength G, in dB; a ``float`` when the two levels are numbers;
        an array of their broadcast shape when one is a sequence or an array, a
        zero-dimensional one included.
    :raises TypeError: if ``power_level`` or ``pressure_level`` holds a text or a value
        that is not a real number.
    """
    pressure = real_array(pressure_level, "pressure_level")
    power = real_array(power_level, "power_level")
    strength = np.asarray(
        pressure - power + SOUND_STRENGTH_POWER_OFFSET_DB, dtype=np.float64
    )
    return as_float_or_array(strength, like=(pressure_level, power_level))


def _given_reference(
    reference_level: NumericArrayLike, n_bands: int
) -> NDArray[np.float64]:
    """The free-field reference level a caller gave, one per band.

    :param reference_level: The level, one for all the bands or one per band.
    :param n_bands: How many bands the response is measured in.
    :raises TypeError: if it holds a text or a value that is not a real number.
    :raises ValueError: if it does not broadcast onto the band axis.
    """
    given = real_array(reference_level, "reference_level")
    try:
        return np.broadcast_to(given, (n_bands,)).astype(np.float64)
    except ValueError as exc:
        msg = (
            f"'reference_level' has shape {given.shape}, which does not "
            f"broadcast onto the {n_bands} analysis band(s)."
        )
        raise ValueError(msg) from exc


@dataclass(frozen=True)
class SoundStrengthResult(OwnsArrays):
    """Per-band sound strength G and the two levels it is the difference of.

    ``frequencies`` holds the exact band centre frequencies in Hz, or is
    ``None`` for a broadband measurement, in which case every array has
    length 1. ``strength`` is G in dB (ISO 3382-1:2009, Equation (A.1)),
    ``exposure_level`` the sound pressure exposure level of the response
    measured in the room (Equation (A.2)) and ``reference_level`` that of
    the free-field response at 10 m (Equation (A.3)), however it was
    obtained. All three are in decibels and ``strength`` is exactly
    ``exposure_level - reference_level``.
    """

    #: The units the field names do not say, as the docstring gives them.
    _display_units: ClassVar[Mapping[str, str]] = MappingProxyType({"strength": "dB"})

    frequencies: NDArray[np.float64] | None
    strength: NDArray[np.float64]
    exposure_level: NDArray[np.float64]
    reference_level: NDArray[np.float64]

    @overload
    def plot(
        self, ax: None = None, *, language: Language = "en", **kwargs: Any
    ) -> TwoPanels: ...

    @overload
    def plot(self, ax: Axes, *, language: Language = "en", **kwargs: Any) -> Axes: ...

    def plot(
        self, ax: Axes | None = None, *, language: Language = "en", **kwargs: Any
    ) -> Axes | TwoPanels:
        """Plot the per-band sound strength against the Table A.1 range.

        With ``ax`` given, only the strength panel is drawn on it; otherwise a
        second panel shows the two levels G is the difference of. Requires
        matplotlib (the ``[plot]`` extra); returns the
        :class:`~matplotlib.axes.Axes` it drew on, or the tuple of two without ``ax``.

        :param language: The language of the labels: ``"en"`` or ``"es"``.
        """
        from .._i18n import check_language
        from .._plot.room import plot_sound_strength

        check_language(language)
        return plot_sound_strength(self, ax=ax, language=language, **kwargs)


def sound_strength(
    ir: Signal | NumericArrayLike,
    reference_ir: Signal | NumericArrayLike | None = None,
    fs: float | None = None,
    *,
    reference_level: NumericArrayLike | None = None,
    limits: tuple[float, float] | None = _DEFAULT_BANDS,
    fraction: int | np.integer[Any] = 1,
    onset_time_s: float | None = None,
) -> SoundStrengthResult:
    r"""Sound strength G of a measured impulse response, per band.

    ISO 3382-1:2009, Equation (A.1):

    .. math::

       G = 10 \lg \frac{\int_0^{\infty} p^2(t) \mathrm{d}t}
                         {\int_0^{\infty} p_{10}^2(t) \mathrm{d}t}
         = L_{pE} - L_{pE,10}\ \mathrm{dB}

    Equation (A.7) is the same difference between stationary-source levels
    rather than exposure levels, which is why this function accepts the
    reference either as a second impulse response or as a level already in
    hand: exactly one of ``reference_ir`` and ``reference_level`` is
    required. A level obtained from
    :func:`free_field_reference_level`,
    :func:`reverberation_room_reference_level` or, through
    :func:`sound_strength_from_power`, from the source's power level, goes
    in the second slot.

    Both responses are read in the same bands and each is integrated from
    its own direct sound, as :func:`sound_pressure_exposure_level` does it,
    so a common gain on the pair cancels exactly. ``onset_time_s`` gives
    that of ``ir``; the free-field response is always timed from the start
    found on it. A gain applied to only one of them does not: the two
    recordings must share a calibration, which is the whole reason G needs a
    calibrated source where every other measure in Table A.1 does not.

    **From a first-order Ambisonic (B-format) recording**, the response is
    the pressure, W at unit gain. SN3D and N3D record W at unit gain, and it
    goes in as it is. FuMa records it 3 dB down, at :math:`1/\sqrt{2}` of
    the pressure, and passed as it is W reads G 3.01 dB low, unless the
    reference was taken through the same channel of the same microphone:
    the pressure is :math:`\sqrt{2}\,W`
    (:func:`early_lateral_energy_fraction` gives every convention).

    :param ir: Impulse response measured in the room under test (1D).
        An :class:`~phonometry.room.ImpulseResponseResult` that carries its
        reference is read band by band only as far as its recording holds what
        the reference played in that band (ISO 18233:2006, B.2 and B.5); an
        array is read as any measured response.
    :param reference_ir: Impulse response of the same source at 10 m in a
        free field (1D). Mutually exclusive with ``reference_level``.
    :param fs: Sample rate in Hz. Required for bare arrays; a
        :class:`~phonometry.io.Signal` brings its own.
    :param reference_level: The free-field reference exposure level
        :math:`L_{pE,10}` in dB, as a scalar or one value per band.
        Mutually exclusive with ``reference_ir``.
    :param limits: ``(f_min, f_max)`` band-centre limits in Hz; default the
        octave bands 125 Hz to 4 kHz (ISO 3382-1:2009, 5.1). ``None``
        measures the broadband response as a single band.
    :param fraction: Bandwidth fraction (1 = octave, 3 = one-third octave).
    :param onset_time_s: Start of the direct sound, in seconds from the first
        sample of ``ir``. ``None`` finds it: the first sample of the squared
        broadband response within 20 dB of its maximum. It does not time
        ``reference_ir``, whose start is always the one found on it: for a
        free-field response whose start has to be given, pass
        ``sound_pressure_exposure_level(reference_ir, fs, limits=...,
        fraction=..., onset_time_s=...)`` as ``reference_level``, with the
        ``limits`` and the ``fraction`` of this call: levels of other bands
        are refused only where their number differs. The noise of the
        free-field response is looked at only where it is passed as
        ``reference_ir``, so check there that no band is named for it.
    :return: A :class:`SoundStrengthResult` with one entry per band.
    :raises ValueError: If neither or both reference forms are given, if a
        response is not one-dimensional or is silent, if
        ``reference_level`` does not broadcast onto the band axis, or if
        ``onset_time_s`` falls outside the record.
    :raises TypeError: if ``reference_level`` holds a text or a value that is not a real
        number, or ``fraction`` or ``onset_time_s`` is not a single number.
    :warns AuditoriumWarning: when a band of ``ir`` decays less than 30 dB
        before it meets its noise floor or the record ends (ISO 3382-1:2009,
        A.2.1), with the lowest such band and how many there are; when a band of ``reference_ir`` stands less than 30 dB above
        its background noise, so that its level rests on the estimate of
        that noise; when the start of the direct sound of either response
        was searched for and the maximum of that response is less than 35 dB
        above the noise before it, so that the start cannot be told from the
        background; when either response holds no background before its direct
        sound and an offset was taken off it that would move a band by more
        than 0.5 dB; when either response ends under the background its decay
        met, faded out or gated, so that every band is integrated to where
        it is read to end (ISO 3382-1:2009, 4.2.2.3); in either response,
        when a band is read up to a later sound, or before it rises to the
        level its record ends at over its background (4.2.2.3), or keeps the
        level it ends at as a sound of its own, or when a band is integrated past a later
        sound, and that moves its level by more than
        the 1 dB of the just noticeable difference of G (Table A.1); when a
        band with no decay to fit ends over the background its record holds
        before the direct sound, and the level it ends at would move it by as
        much (4.2.2.3); when digital silence follows a record that ends over its
        background, and a band keeps a sound it rises to or the level its decay
        line met, or leaves out what it holds after a background it met before its
        end, each said once of the lowest such band; and when
        a band is withheld (NaN) because the cut that opens the window of
        either response delivers more than half of what the band holds of it
        (A.3.4), as :func:`sound_pressure_exposure_level` says, of the lowest
        such band.
    """
    # Every advisory waits for the result: a refusal reached after one is
    # still what the caller meets under -W error.
    with advisories_held():
        if (reference_ir is None) == (reference_level is None):
            msg = (
                "Give the free-field reference exactly once: either "
                "'reference_ir', the response measured at 10 m, or "
                "'reference_level', the level already obtained from it."
            )
            raise ValueError(msg)

        fs = resolve_fs(ir, fs, name="ir")
        silence = BandsBeforeSilence()
        frequency, levels = _band_exposure_levels(
            ir,
            fs,
            limits,
            fraction,
            "ir",
            silence,
            onset_time_s=onset_time_s,
            check_decay=True,
        )

        if reference_ir is not None:
            reference_fs = resolve_fs(reference_ir, fs, name="reference_ir")
            _, reference = _band_exposure_levels(
                reference_ir,
                reference_fs,
                limits,
                fraction,
                "reference_ir",
                silence,
                reference=True,
            )
        else:
            reference = _given_reference(
                cast("NumericArrayLike", reference_level), levels.size
            )
        _warn_before_silence(silence)

        return SoundStrengthResult(
            frequencies=frequency,
            strength=levels - reference,
            exposure_level=levels,
            reference_level=reference,
        )


#: Integration window of the numerator of Equations (A.14) and (A.15), in
#: seconds from the direct sound. The 5 ms lower limit exists to keep the
#: direct sound out of the lateral fraction: it is not the 0 the denominator
#: starts at, and both bounds are printed.
EARLY_LATERAL_WINDOW_S = (0.005, 0.080)

#: Upper limit of the denominator of Equations (A.14) and (A.15), in seconds
#: from the direct sound: the total early energy the lateral share is taken of.
EARLY_ENERGY_LIMIT_S = 0.080

#: Lower limit of the numerator of Equation (A.16), in seconds from the direct
#: sound: the late lateral level counts what arrives after the early window.
LATE_LATERAL_START_S = 0.080

#: The four octave bands Equation (A.17) energy-averages, in Hz.
LATE_LATERAL_AVERAGE_BANDS_HZ = (125.0, 250.0, 500.0, 1000.0)

#: Half-width of the search window of Equation (B.2), in seconds: IACC is the
#: largest magnitude the correlation function reaches within one millisecond
#: of coincidence, which is about the interaural delay of a head.
IACC_SEARCH_S = 0.001

#: Time window of the early interaural coefficient, IACC_E (B.4), in seconds.
IACC_EARLY_WINDOW_S = (0.0, 0.080)

#: Start of the late interaural coefficient, IACC_L (B.4), in seconds. B.4
#: leaves its end open, "a time greater than the reverberation time".
IACC_LATE_START_S = 0.080

#: Just-noticeable difference of IACC, assumed by B.4.
IACC_JND = 0.075

#: The two angular weightings Equations (A.14) and (A.15) print for the early
#: lateral energy fraction.
LATERAL_WEIGHTINGS: tuple[LateralWeighting, ...] = ("squared", "cosine")


@dataclass(frozen=True)
class LateralEnergyResult(OwnsArrays):
    r"""Per-band early lateral energy fraction (ISO 3382-1:2009, A.2.4).

    ``frequencies`` holds the exact band centre frequencies in Hz, or is
    ``None`` for a broadband measurement. ``energy_fraction`` is
    :math:`J_\mathrm{LF}` or :math:`J_\mathrm{LFC}` depending on
    ``weighting``, which is ``"squared"`` for Equation (A.14) and
    ``"cosine"`` for Equation (A.15). Both are dimensionless and Table A.1
    gives them a just-noticeable difference of 0.05 and a typical range of
    0.05 to 0.35 over the 125 Hz to 1 kHz octave bands.

    :ivar weighting: One of ``"squared"`` or ``"cosine"``.
    """

    frequencies: NDArray[np.float64] | None
    energy_fraction: NDArray[np.float64]
    weighting: LateralWeighting

    def plot(
        self, ax: Axes | None = None, *, language: Language = "en", **kwargs: Any
    ) -> Axes:
        """Plot the per-band lateral fraction against the Table A.1 range.

        Requires matplotlib (the ``[plot]`` extra); returns the
        :class:`~matplotlib.axes.Axes`.

        :param language: The language of the labels: ``"en"`` or ``"es"``.
        """
        from .._i18n import check_language
        from .._plot.room import plot_lateral_energy

        check_language(language)
        return plot_lateral_energy(self, ax=ax, language=language, **kwargs)


def _less_the_noise_of_both(
    energies: tuple[float, float],
    noises: tuple[float, float],
    lengths: tuple[int, int],
    fs: float,
) -> tuple[float, float]:
    """Two windowed energies of a band less the noise each window carries.

    Out of both windows or of neither: taken from one alone, the noise left in
    the other would tilt their ratio.

    :param energies: The energy of the omnidirectional and of the lateral
        window, in the squared unit of the responses times seconds.
    :param noises: The noise power of the band of each response, zero where it
        is not seen to meet its noise (:func:`_noise_power`).
    :param lengths: Samples of each window.
    :param fs: Sample rate in Hz.
    :return: The two energies, in the order they came.
    """
    if noises[0] > 0.0 and noises[1] > 0.0:
        return (
            energies[0] - noises[0] * lengths[0] / fs,
            energies[1] - noises[1] * lengths[1] / fs,
        )
    return energies


def _lateral_windows(
    omni: _Response,
    lateral: _Response,
    whole: tuple[int, int],
    late: tuple[int, int],
    weighting: LateralWeighting,
) -> NDArray[np.float64]:
    """The windowed pressures of Equations (A.14) and (A.15), one a row.

    On one time axis, from where the denominator opens: the product of (A.15)
    is taken sample by sample.

    :param omni: The omnidirectional response.
    :param lateral: The lateral response, timed from the same direct sound.
    :param whole: First sample and one past the last of the denominator.
    :param late: First sample and one past the last of the numerator.
    :param weighting: The weighting of the fraction.
    :return: The omnidirectional pressure of the denominator, the lateral one
        of the numerator and, for the cosine weighting, the omnidirectional
        one of the numerator.
    """
    opens, closes = whole
    first, last = late
    windows = np.zeros((3, max(last, closes) - opens), dtype=np.float64)
    windows[0, : closes - opens] = omni.centred[opens:closes]
    windows[1, first - opens : last - opens] = lateral.centred[first:last]
    windows[2, first - opens : last - opens] = omni.centred[first:last]
    return windows[:2] if weighting == "squared" else windows


def _noise_moves_fraction(
    energies: tuple[float, float],
    noises: tuple[float, float],
    lengths: tuple[int, int],
    fs: float,
) -> bool:
    """Whether a noise in the two windows moves the lateral fraction past its JND.

    The fraction of the two windowed energies as they are against the same
    with the noise power of each band times the length of each window taken
    off: the band moves where the two differ by more than the just
    noticeable difference of ISO 3382-1:2009, Table A.1 for J_LF, or where
    taking the noise off leaves nothing. A band with no noise in either
    window does not move.

    :param energies: The energy of the omnidirectional and of the lateral
        window.
    :param noises: The noise power of the band of each response.
    :param lengths: Samples of each window.
    :param fs: Sample rate in Hz.
    """
    if noises[0] <= 0.0 and noises[1] <= 0.0:
        return False
    total, lateral = energies
    total_left = total - noises[0] * lengths[0] / fs
    lateral_left = lateral - noises[1] * lengths[1] / fs
    if total_left <= 0.0 or lateral_left < 0.0:
        return True
    jnd = cast("float", TABLE_A1["J_LF"].just_noticeable_difference)
    return bool(settled(abs(lateral / total - lateral_left / total_left)) > jnd)


class _LateralProduct(NamedTuple):
    """What the cosine weighting sums over the lateral window of a band.

    :ivar magnitude: The integral of the magnitude of the product of the two
        pressures, the numerator of ISO 3382-1:2009, Equation (A.15).
    :ivar signed: The integral of their product.
    :ivar omni: The energy of the omnidirectional pressure over that window.
    """

    magnitude: float
    signed: float
    omni: float


def _lateral_product(
    filtered: NDArray[np.float64], fs: float, weighting: LateralWeighting
) -> _LateralProduct | None:
    """The sums of the cosine weighting, ``None`` for the squared one.

    :param filtered: The windows of :func:`_lateral_windows`, filtered.
    :param fs: Sample rate in Hz.
    :param weighting: The weighting of the fraction.
    """
    if weighting == "squared":
        return None
    products = filtered[1] * filtered[2]
    return _LateralProduct(
        magnitude=float(np.sum(np.abs(products))) / fs,
        signed=float(np.sum(products)) / fs,
        omni=_energy(filtered[2], fs),
    )


def _mean_magnitude(correlation: float) -> float:
    r"""Mean magnitude of the product of two normal pressures of unit power.

    Times :math:`\pi / 2`: :math:`\sqrt{1 - r^2} + r \arcsin r`, from 1 with
    no correlation to :math:`\pi / 2` for two pressures in proportion.
    """
    r = min(max(correlation, -1.0), 1.0)
    return math.sqrt(1.0 - r * r) + r * math.asin(r)


def _noise_moves_product(
    energies: tuple[float, float],
    noises: tuple[float, float],
    lengths: tuple[int, int],
    fs: float,
    product: _LateralProduct,
) -> bool:
    """Whether a noise moves the cosine-weighted fraction past the JND of J_LF.

    Noise cannot be taken out of a sum of magnitudes, but what it adds can be
    estimated: independent in the two records, it leaves the signed product
    as it is and adds its energy to each pressure, and the mean magnitude of
    the product of two normal pressures follows from the two energies and
    that product (:func:`_mean_magnitude`). The estimate serves the warning
    only. A signed product cannot exceed the root of what the noise leaves of
    the two energies; where it lies nearer to the root of all they hold, the
    two records share their noise too, as a record and a copy of it do, and
    this says nothing of them. The energies must stand over their noise, as
    :func:`_noise_moves_fraction` asks first.

    :param energies: The energy of the omnidirectional window of the
        denominator and of the lateral window.
    :param noises: The noise power of the band of each response.
    :param lengths: Samples of each window.
    :param fs: Sample rate in Hz.
    :param product: What the weighting sums over the lateral window.
    """
    total, lateral = energies
    if lateral <= 0.0 or product.omni <= 0.0:
        return False
    held = math.sqrt(lateral * product.omni)
    lateral_left = lateral - noises[1] * lengths[1] / fs
    omni_left = product.omni - noises[0] * lengths[1] / fs
    if lateral_left <= 0.0 or omni_left <= 0.0:
        return True
    left = math.sqrt(lateral_left * omni_left)
    if settled(2.0 * abs(product.signed)) > held + left:
        return False
    share = left * _mean_magnitude(product.signed / left)
    share /= held * _mean_magnitude(product.signed / held)
    fraction = product.magnitude / total
    without = share * product.magnitude / (total - noises[0] * lengths[0] / fs)
    jnd = cast("float", TABLE_A1["J_LF"].just_noticeable_difference)
    return bool(settled(abs(fraction - without)) > jnd)


#: What becomes of the noise of a band that moves the early lateral fraction:
#: taken out of both windows, told in one record only and left in both, left
#: in a sum of products that nothing can be taken from, or not told from sound
#: and left in.
LateralNoise = Literal["taken", "one", "product", "untold"]

#: How the warning of a known noise that moves the fraction ends.
_LATERAL_NOISE_ENDINGS: Mapping[LateralNoise, str] = MappingProxyType(
    {
        "taken": (
            "Its power was taken from both windows and the fraction rests on "
            "the estimate of that noise; it is NaN where nothing is left."
        ),
        "one": "It could be told in one of the two records only and was left in both.",
        "product": (
            "The cosine-weighted fraction sums the product of the two "
            "pressures, so it cannot be taken off and is left in."
        ),
    }
)


def _lateral_noise(
    energies: tuple[float, float],
    noises: tuple[tuple[float, float], tuple[float, float]],
    lengths: tuple[int, int],
    fs: float,
    product: _LateralProduct | None,
) -> LateralNoise | None:
    """What becomes of the noise of a band that moves the lateral fraction.

    :param energies: The energy of the omnidirectional and of the lateral
        window.
    :param noises: Of each response, the noise power of the band where it is
        known and the most it can be (:func:`_band_noise`).
    :param lengths: Samples of each window.
    :param fs: Sample rate in Hz.
    :param product: What the cosine weighting sums, ``None`` for the squared
        one.
    :return: The case, or ``None`` where neither the noise that is known nor
        the level the band ends at moves the fraction by more than its just
        noticeable difference: J_LF (:func:`_noise_moves_fraction`) and, for
        the cosine weighting, either that of the same two windows or J_LFC
        (:func:`_noise_moves_product`). The two levels are taken together:
        the two microphones record one event, and where the end of one is
        background noise so is that of the other.
    """

    def moves(level: tuple[float, float]) -> bool:
        if _noise_moves_fraction(energies, level, lengths, fs):
            return True
        return product is not None and _noise_moves_product(
            energies, level, lengths, fs, product
        )

    known = (noises[0][0], noises[1][0])
    bound = (noises[0][1], noises[1][1])
    if moves(known):
        if product is not None:
            return "product"
        return "taken" if min(known) > 0.0 else "one"
    if (bound[0] > known[0] or bound[1] > known[1]) and moves(bound):
        return "untold"
    return None


def _fraction_of_band(
    filtered: NDArray[np.float64],
    noises: tuple[tuple[float, float], tuple[float, float]],
    lengths: tuple[int, int],
    fs: float,
    weighting: LateralWeighting,
) -> tuple[float, LateralNoise | None]:
    """The early lateral energy fraction of one band, less its noise.

    :param filtered: The windows of :func:`_lateral_windows`, filtered; the
        first holds energy.
    :param noises: Of each response, the noise power of the band where it is
        known and the most it can be (:func:`_band_noise`).
    :param lengths: Samples of each window.
    :param fs: Sample rate in Hz.
    :param weighting: The weighting of the fraction.
    :return: The fraction, NaN where nothing is left of a window, and what
        became of a noise that moves it (:func:`_lateral_noise`).
    """
    energies = (_energy(filtered[0], fs), _energy(filtered[1], fs))
    product = _lateral_product(filtered, fs, weighting)
    case = _lateral_noise(energies, noises, lengths, fs, product)
    total, numerator = energies
    if product is None:
        total, numerator = _less_the_noise_of_both(
            energies, (noises[0][0], noises[1][0]), lengths, fs
        )
    else:
        numerator = product.magnitude
    kept = total > 0.0 and numerator >= 0.0
    return (numerator / total if kept else math.nan), case


def _lateral_cuts(
    responses: tuple[_Response, _Response],
    cuts: Sequence[WindowCuts | None],
    fs: float,
    weighting: LateralWeighting,
) -> list[_CutWindow]:
    """The windows an early lateral energy fraction of one band is read from.

    The numerator of ISO 3382-1:2009, Equation (A.14), from the lateral
    response, and the denominator, from the omnidirectional one; and, for the
    product of Equation (A.15), the numerator window of the omnidirectional
    response as well.

    :param responses: The omnidirectional and the lateral response.
    :param cuts: The cuts of the band of each (:func:`_band_cuts`).
    :param fs: Sample rate in Hz.
    :param weighting: The weighting of the fraction.
    """
    (omni, lateral), (of_omni, of_lateral) = responses, cuts
    windows = [
        _CutWindow.between(
            lateral, "lateral_ir", of_lateral, fs, *EARLY_LATERAL_WINDOW_S
        ),
        _CutWindow.between(omni, "ir", of_omni, fs, 0.0, EARLY_ENERGY_LIMIT_S),
    ]
    if weighting == "cosine":
        windows.append(
            _CutWindow.between(omni, "ir", of_omni, fs, *EARLY_LATERAL_WINDOW_S)
        )
    return windows


def _warn_lateral_noise(
    bank: BandBank | None, lowest: Mapping[LateralNoise, int]
) -> None:
    """Warn of the noise that moves the early lateral fraction, case by case.

    One warning a case, each naming its lowest band: a band whose noise was
    taken out says nothing of another whose noise was left in.

    :param bank: The bands of the analysis, or ``None`` for the broadband
        response.
    :param lowest: The lowest band of each case (:func:`_lateral_noise`).
    """
    jnd = TABLE_A1["J_LF"].just_noticeable_difference
    for case, index in lowest.items():
        if case == "untold":
            message = (
                f"The {_label(bank, index)} shows no decay, and the level it ends "
                "at, were it background noise, would move the early lateral energy "
                f"fraction by more than {jnd:g}, the just noticeable difference of "
                "ISO 3382-1:2009, Table A.1. It could not be told from sound and "
                "was left in."
            )
        else:
            message = (
                f"The background noise of the {_label(bank, index)} moves the early "
                f"lateral energy fraction by more than {jnd:g}, the just noticeable "
                "difference of ISO 3382-1:2009, Table A.1. "
                f"{_LATERAL_NOISE_ENDINGS[case]}"
            )
        warn_caller(message, AuditoriumWarning)


def _label(bank: BandBank | None, index: int) -> str:
    """How a warning names a band: by its nominal frequency, or as broadband."""
    return "broadband response" if bank is None else f"{bank.labels[index]} Hz band"


def _labels(bank: BandBank | None, bands: Sequence[int]) -> str:
    """How a warning names one band or more (:func:`_label`)."""
    if bank is None or len(bands) == 1:
        return _label(bank, bands[0])
    return ", ".join(f"{bank.labels[index]} Hz" for index in bands) + " bands"


def early_lateral_energy_fraction(
    ir: Signal | NumericArrayLike,
    lateral_ir: Signal | NumericArrayLike,
    fs: float | None = None,
    *,
    weighting: LateralWeighting = "squared",
    limits: tuple[float, float] | None = _DEFAULT_BANDS,
    fraction: int | np.integer[Any] = 1,
    onset_time_s: float | None = None,
) -> LateralEnergyResult:
    r"""Early lateral energy fraction of a pair of responses, per band.

    ISO 3382-1:2009, Equation (A.14), the share of the first 80 ms that
    arrives from the side:

    .. math::

       J_\mathrm{LF} = \frac{\int_{0.005}^{0.080} p_\mathrm{L}^2(t)\ \mathrm{d}t}
                            {\int_{0}^{0.080} p^2(t)\ \mathrm{d}t}

    and Equation (A.15), the cosine-weighted variant that A.2.4 calls
    subjectively more accurate:

    .. math::

       J_\mathrm{LFC} = \frac{\int_{0.005}^{0.080}
                              \left| p_\mathrm{L}(t) \cdot p(t) \right|\ \mathrm{d}t}
                             {\int_{0}^{0.080} p^2(t)\ \mathrm{d}t}

    The modulus in (A.15) is printed and it matters: the figure-of-eight
    response changes sign with the side a reflection comes from, so without
    it two mirror-image reflections cancel to zero instead of adding.

    The two lower limits differ. The numerator starts at 5 ms because the
    null of the figure-of-eight microphone is pointed at the source and the
    5 ms keeps whatever leaks through it out of the lateral share; the
    denominator starts at 0 because the direct sound belongs to the total.

    **Time zero comes from the omnidirectional response.** A figure-of-eight
    microphone aimed as A.2.4 asks has no direct sound to trigger on, so its
    own onset would land on the first strong reflection and shift both
    limits by that much. Both integrals here are timed from the direct sound
    of ``ir``, found once on the broadband response (A.3.4) for every band or
    given as ``onset_time_s``: the same start
    :func:`phonometry.room.room_parameters` takes of ``ir``, and one start for
    both records. Give it where the first arrival is screened and lies more
    than 20 dB under a later one: the search, which takes the first sample
    within 20 dB of the maximum, then lands later than the first arrival.

    **Each window is cut before it is filtered** (A.3.4). A band filter
    delays and spreads what it is given, by more than the 5 ms of the lower
    limit in the low bands, so a window laid over a filtered response holds
    energy that arrived outside it. Here the 5 ms to 80 ms of the lateral
    response and the first 80 ms of the omnidirectional one are cut from the
    broadband responses, each is filtered alone, and the whole of what the
    filter gives back is integrated. The window of the denominator opens
    1 ms before the direct sound, so that the direct sound falls inside it
    whole. For Equation (A.15) the omnidirectional response is cut to the
    5 ms to 80 ms of the numerator as well, and the product is taken between
    the two filtered windows.

    **A cut delivers something of itself.** It puts a step into every band, and
    in a band that holds little beside the rest of the response that step is
    most of what the filter delivers. The fraction is NaN where the cuts of
    either window, those at 5 ms and 80 ms of the lateral response or those at
    the start and at 80 ms of the omnidirectional one, deliver more than half of
    what the band holds of that response, as
    :func:`phonometry.room.room_parameters` withholds its readings; Equation
    (A.15) also asks it of the 5 ms to 80 ms of the omnidirectional one, although
    its denominator runs from 0 to 80 ms: the product of its numerator,
    :math:`|p_\mathrm{L}(t) \cdot p(t)|`, is taken between two responses cut to that
    window. A pair of responses of T = 1.8 s whose fraction is 0.25 at 500 Hz,
    low-passed at 250 Hz, would read 1.15 there and 14.8 at 1 kHz. Of 31 readings
    of measured pairs withheld for the cuts of that third window alone, 13 were
    over 1; of the 11 of the 31 read again with the band filtered whole and the
    windows cut after, 10 moved by more than the 0.05 of Table A.1.

    **The noise of each window is taken out of Equation (A.14)**, as it is
    out of the early window of the clarity: where a band of both responses
    meets its background noise inside the record, the noise power of that
    band times the length of the window is subtracted from the energy of
    the window, the lateral response with its own noise and the
    omnidirectional one with its own. Where only one of the two is seen to
    meet its noise nothing is subtracted from either, since the noise left
    in one window alone would tilt the ratio. A band that shows no decay
    line has its noise known where its record shows it lies in it, as
    :func:`phonometry.room.room_parameters` reads it. A band left with
    nothing is NaN. The product of Equation (A.15) is not a sum of energies,
    so the noise cannot be taken out of it: the cosine-weighted fraction is
    not compensated for noise. How far the noise moves it is estimated for
    the warning alone, from the two energies and the signed product as if the
    two pressures were normal and the noises of the two records independent.

    **A sound that comes in within the 80 ms is read as the response**, and
    nothing is said of it. No band is shown to hold one that early: in 2268
    readings of synthetic pairs of T = 0.05 s to 0.15 s whose decay is followed by
    another sound, none was found before the 80 ms. A decay of T = 0.1 s with a
    sound under 400 Hz held from 50 ms on, as loud in both responses, reads
    :math:`J_\mathrm{LF}` 0.68 in the 125 Hz octave, for the 0.04 of the decay.
    :func:`phonometry.room.room_parameters` reads its 50 ms and 80 ms limits the
    same way.

    **The two lobes of a real figure-of-eight microphone can differ**, and a
    reflection is then weighted by the side it comes from. With gains of
    :math:`1 + \delta` and :math:`1 - \delta` on its two lobes, a second
    response measured with the microphone turned through 180 degrees, its null
    still on the source, swaps them. Where no sound of one side overlaps in
    time with one of the other, the mean of the two fractions returned holds
    the lateral energy times :math:`1 + \delta^2` in Equation (A.14) and as it
    is in Equation (A.15). With lobes 3.5 dB apart, :math:`\delta = 0.2`, and
    all the lateral energy on one side, :math:`J_\mathrm{LF}` reads 44 % high
    in one orientation, 36 % low in the other and 4 % high in the mean, and
    :math:`J_\mathrm{LFC}` 20 % high, 20 % low and right. Where sounds of the
    two sides overlap, they can cancel in the figure-of-eight, and what the
    unequal lobes add does not cancel with them: the mean of
    :math:`J_\mathrm{LF}` keeps, on top of the lateral energy, :math:`\delta^2`
    times the energy the two sides would give if they added, and the mean of
    :math:`J_\mathrm{LFC}` is its value or more. For two reflections that
    arrive together, one from each side on the axis of its lobe, at 0.50 and
    0.45 of the direct sound, the mean of :math:`J_\mathrm{LFC}` is 0.095 where
    equal lobes read 0.025, and that of :math:`J_\mathrm{LF}` 0.020 where they
    read 0.001. A band filter lengthens every reflection, so in a low band
    those that arrive close together overlap. The mean also leaves in what the
    two lobes share: the gain of the figure-of-eight against the
    omnidirectional microphone, which A.3.2 has calibrated in a free sound
    field, has to be the mean of its two lobes. ISO 3382-1 prints no such mean,
    and nothing here measures the lobes. Turning a response already recorded
    only changes its sign, which neither equation sees.

    **A first-order Ambisonic (B-format) recording** holds both responses,
    at the gains of its convention. This function takes the pressure at
    unit gain and a figure-of-eight of unit gain on its axis, the
    sensitivities A.3.2 calibrates, and the channels are brought to them
    before they are passed:

    - FuMa (Furse-Malham, the ``.amb`` format): W is recorded 3 dB down, at
      :math:`1/\sqrt{2}` of the pressure, and X, Y and Z at unit gain. The
      pressure is :math:`\sqrt{2}\,W`.
    - SN3D (AmbiX, whose channels come in the order W, Y, Z, X): every
      channel is at unit gain and goes in as it is.
    - N3D: W is at unit gain and X, Y and Z at :math:`\sqrt{3}`, which each
      is divided by.

    A gain common to the four channels, a calibration of the whole record,
    leaves these ratios as they are. The lateral response is the
    figure-of-eight in the horizontal plane whose null points at the
    source: with the source at azimuth :math:`\theta`, counted from X
    towards Y, it is :math:`-\sin\theta\,X + \cos\theta\,Y`, which is Y
    alone for a source on the X axis. Y alone picks up the direct sound of
    a source off that axis, with a gain of :math:`\sin\theta`. The
    azimuth can be read from the direct sound itself, as the direction its
    first millisecond arrives from, read from the products of W with X and
    Y, :math:`\theta = \operatorname{atan2}(\sum W Y, \sum W X)` (the
    acoustic intensity points the other way). That millisecond is counted
    from the same start as the windows, the one given as ``onset_time_s``
    when one is given. Passed as they are recorded, W and the lateral
    channel read :math:`J_\mathrm{LF}` twice its value and
    :math:`J_\mathrm{LFC}` :math:`\sqrt{2}` times it in FuMa, three times
    and :math:`\sqrt{3}` times it in N3D, and right in SN3D.

    :param ir: Impulse response measured with the omnidirectional microphone
        at the measurement point (1D).
    :param lateral_ir: Impulse response measured at the same point with a
        figure-of-eight microphone whose null points at the source (1D). It
        shares the time axis of ``ir``: the two are channels of one recording,
        or a second pass aligned to the first before it is passed. Either
        may be an :class:`~phonometry.room.ImpulseResponseResult` that carries
        its reference, read band by band only as far as its recording holds
        what the reference played in that band (ISO 18233:2006, B.2 and B.5).
    :param fs: Sample rate in Hz. Required for bare arrays; a
        :class:`~phonometry.io.Signal` brings its own.
    :param weighting: ``"squared"`` for :math:`J_\mathrm{LF}`,
        Equation (A.14), whose contributions vary as the square of the
        cosine of the angle of incidence; ``"cosine"`` for
        :math:`J_\mathrm{LFC}`, Equation (A.15), whose contributions vary as
        the cosine itself.
    :param limits: ``(f_min, f_max)`` band-centre limits in Hz; default the
        octave bands 125 Hz to 4 kHz. Table A.1 averages this quantity over
        125 Hz to 1 kHz. ``None`` measures the broadband responses.
    :param fraction: Bandwidth fraction (1 = octave, 3 = one-third octave).
    :param onset_time_s: Start of the direct sound, in seconds from the first
        sample of ``ir``: the time zero of both records, the one
        :func:`phonometry.room.room_parameters` takes of ``ir``. ``None``
        finds it: the first sample of the squared broadband response within
        20 dB of its maximum.
    :return: A :class:`LateralEnergyResult` with one entry per band.
    :raises ValueError: If ``weighting`` is not one of
        :data:`LATERAL_WEIGHTINGS`, if a response is not one-dimensional or
        is silent, if the two responses do not split into the same number of
        bands or are of different lengths, if they are too short for the
        80 ms window, or if ``onset_time_s`` falls outside the record.
    :raises TypeError: if ``weighting`` is not a text, or ``onset_time_s`` is
        not a single number.
    :warns AuditoriumWarning: when the start of the direct sound was searched
        for and the maximum of ``ir`` is less than 35 dB above the noise
        before it, so that the start, which the 5 ms and the 80 ms are counted
        from, cannot be told from the background; when either record holds no
        background before its direct sound and an offset was taken off it that
        would move a band by more than 0.5 dB; with the squared weighting,
        when ``ir`` or ``lateral_ir`` ends under the background its decay met,
        faded out or gated, so that its noise is read where it is read to end
        (ISO 3382-1:2009, 4.2.2.3); when the 80 ms window runs past the lag
        up to which the recording either response was deconvolved from holds
        what its reference played in a band, which leaves that band unread
        (NaN) (ISO 18233:2006, B.2); when the noise of a band moves the
        fraction by more than 0.05, the just noticeable difference of
        ISO 3382-1:2009, Table A.1 (with the cosine weighting, either
        J_LFC or the J_LF of the same two windows), with whether it was taken out of both
        windows, could be told in one record only, or, with the cosine
        weighting, could not be taken out; and when a band shows no decay
        line, its record cannot tell the level it ends at from background
        noise, and that level would move the fraction that much were it noise;
        when digital silence follows a record that ends over its background, and
        a band of either response keeps a sound it rises to within the 80 ms or
        the level its decay line met (ISO 3382-1:2009, 4.2.2.3);
        and when the fraction of a band is withheld (NaN) because the cuts of
        a window deliver more than half of what the band holds of the response
        it is cut from (A.3.4).
        Each of these is said apart, of the lowest band it holds for.
    """
    # Every advisory waits for the result: a refusal reached after one is
    # still what the caller meets under -W error.
    with advisories_held():
        require_choice(weighting, "weighting", LATERAL_WEIGHTINGS)
        fs = resolve_fs(ir, fs, name="ir")
        omni = _response(ir, fs, onset_time_s)
        lateral = _response(lateral_ir, resolve_fs(lateral_ir, fs, name="lateral_ir"))
        if omni.x.shape != lateral.x.shape:
            msg = (
                f"'ir' has {omni.x.size} samples and 'lateral_ir' has "
                f"{lateral.x.size}; the two microphones record one event at one "
                "point, so their responses share a time axis."
            )
            raise ValueError(msg)

        bank = _bands(fs, limits, fraction)
        _refuse_short(omni, fs, EARLY_ENERGY_LIMIT_S)
        opens = omni.onset.start
        first = omni.sample(EARLY_LATERAL_WINDOW_S[0], fs)
        last = omni.sample(EARLY_LATERAL_WINDOW_S[1], fs)
        closes = omni.sample(EARLY_ENERGY_LIMIT_S, fs)
        lateral = _with_onset(lateral, omni.onset, fs)
        windows = _lateral_windows(
            omni, lateral, (opens, closes), (first, last), weighting
        )

        fractions = np.empty(_n_bands(bank), dtype=np.float64)
        unread = []
        noisy: dict[LateralNoise, int] = {}
        silence = BandsBeforeSilence()
        cut: list[_CutBand] = []
        lengths = (closes - opens, last - first)
        for index in range(fractions.size):
            if _unrecorded((omni, lateral), bank, index, max(last, closes)):
                fractions[index] = math.nan
                unread.append(index)
                continue
            filtered = _filtered(windows, bank, index)
            if _decay.holds_no_energy(_energy(filtered[0], fs)):
                msg = f"Band {index} of 'ir' has no energy."
                raise ValueError(msg)
            read = (
                _analysed(omni, bank, index),
                _analysed(lateral, bank, index),
            )
            cuts = _band_cuts((omni, lateral), bank, index, read)
            bounds = _lateral_cuts((omni, lateral), cuts, fs, weighting)
            if _withheld(cut, index, {"the early lateral energy fraction": bounds}):
                fractions[index] = math.nan
                continue
            noises = (
                _band_noise(omni, read[0]),
                _band_noise(lateral, read[1]),
            )
            fractions[index], case = _fraction_of_band(
                filtered, noises, lengths, fs, weighting
            )
            if case is not None:
                noisy.setdefault(case, index)
            _note_silence(
                silence,
                bank,
                index,
                {"ir": read[0], "lateral_ir": read[1]},
                EARLY_ENERGY_LIMIT_S,
            )

        _warn_onset(omni, "ir")
        _warn_offset(omni, "ir", bank, fs)
        _warn_offset(lateral, "lateral_ir", bank, fs)
        _warn_window_cuts(bank, cut)
        _warn_lateral_noise(bank, noisy)
        _warn_before_silence(silence)
        _warn_unrecorded("'ir' or 'lateral_ir'", bank, unread, EARLY_ENERGY_LIMIT_S)
        if weighting == "squared":
            _warn_edited_end(omni, "ir")
            _warn_edited_end(lateral, "lateral_ir")
        return LateralEnergyResult(
            frequencies=_frequencies(bank),
            energy_fraction=fractions,
            weighting=weighting,
        )


def _late_level(integral: _OpenIntegral, boundary: int) -> float:
    """Exposure level of what a band holds of a response from ``boundary`` on.

    Read from the curve of the response windowed before it is filtered
    (ISO 3382-1:2009, A.3.5), which stops where the band meets its noise and
    carries the tail from there. A boundary at or past that point leaves
    nothing measured to integrate: the level is NaN where the noise hid it,
    or where the later sound left out of the band lies there, and ``-inf``
    where the record simply holds nothing after it.

    :param integral: The open integral of the band.
    :param boundary: Sample of the record the integral starts at.
    :return: The level in dB re (20 uPa)² s.
    """
    if boundary >= integral.stop:
        hidden = integral.noise_met or integral.left_out is not None
        return math.nan if hidden else -math.inf
    energy = float(integral.energy[boundary - integral.start])
    if integral.noise_met and _decay.holds_no_energy(energy):
        return math.nan
    return _level(energy, _T0 * _P0**2)


@dataclass(frozen=True)
class LateLateralResult(OwnsArrays):
    """Per-band late lateral sound level (ISO 3382-1:2009, A.2.5).

    ``frequencies`` holds the exact band centre frequencies in Hz, or is
    ``None`` for a broadband measurement. ``levels`` is
    :math:`L_J` in dB (Equation (A.16)) and ``reference_level`` the sound
    pressure exposure level of the free-field response at 10 m it is
    referred to, however that was obtained. Table A.1 gives
    :math:`L_J` a typical range of -14 dB to +1 dB over the 125 Hz to 1 kHz
    octave bands and no just-noticeable difference at all: "Not known".
    """

    frequencies: NDArray[np.float64] | None
    levels: NDArray[np.float64]
    reference_level: NDArray[np.float64]

    def plot(
        self, ax: Axes | None = None, *, language: Language = "en", **kwargs: Any
    ) -> Axes:
        """Plot the per-band late lateral level against the Table A.1 range.

        Requires matplotlib (the ``[plot]`` extra); returns the
        :class:`~matplotlib.axes.Axes`.

        :param language: The language of the labels: ``"en"`` or ``"es"``.
        """
        from .._i18n import check_language
        from .._plot.room import plot_late_lateral

        check_language(language)
        return plot_late_lateral(self, ax=ax, language=language, **kwargs)


def late_lateral_sound_level(
    ir: Signal | NumericArrayLike,
    lateral_ir: Signal | NumericArrayLike,
    reference_ir: Signal | NumericArrayLike | None = None,
    fs: float | None = None,
    *,
    reference_level: NumericArrayLike | None = None,
    limits: tuple[float, float] | None = _DEFAULT_BANDS,
    fraction: int | np.integer[Any] = 1,
    onset_time_s: float | None = None,
) -> LateLateralResult:
    r"""Late lateral sound level of a measured response, per band.

    ISO 3382-1:2009, Equation (A.16), the level of the lateral energy that
    arrives after the early window, against the same free-field reference
    the sound strength uses:

    .. math::

       L_J = 10 \lg \frac{\int_{0.080}^{\infty} p_\mathrm{L}^2(t)\ \mathrm{d}t}
                         {\int_{0}^{\infty} p_{10}^2(t)\ \mathrm{d}t}
             \ \mathrm{dB}

    Where :math:`J_\mathrm{LF}` is a fraction and cancels its own
    calibration, :math:`L_J` is a level and does not: it needs the
    calibrated omnidirectional source of A.2.1 and a free-field reference,
    which reaches this function the same two ways it reaches
    :func:`sound_strength`. It also needs the relative sensitivity of the
    two microphones to have been calibrated in a free field (A.3.2).
    Where the two lobes of the figure-of-eight differ, the energies of two
    orientations of it are averaged, not the levels, as
    :func:`early_lateral_energy_fraction` says of the fractions:
    :math:`10 \lg` of the mean of :math:`10^{L_J / 10}`.

    **Time zero comes from the omnidirectional response**, for the reason
    given under :func:`early_lateral_energy_fraction`: a figure-of-eight
    microphone aimed as A.2.5 asks has no direct sound to trigger on, and an
    80 ms boundary placed on its first reflection is not the printed one.
    ``ir`` supplies that time zero, found on its broadband response (A.3.4)
    or given as ``onset_time_s``, and nothing else.

    **The lateral response is cut at 80 ms before it is filtered** (A.3.4,
    A.3.5): each band holds the energy its filter delivers when it is fed
    the broadband lateral response from 80 ms on. The integral is open, so it
    is closed the way the sound strength closes its own: it stops where the
    fitted decay of the band meets the background noise, the noise power is
    subtracted up to there, and the tail cut off is added back with the
    fitted rate (5.3.3, Equation (3)), but for a band read as one decay and
    truncated less than 15 dB under its energy, which is given none. A band that shows no decay is asked
    what it ends at as :func:`sound_pressure_exposure_level` asks it, once
    for the whole response. A band whose lateral response meets
    its noise before the 80 ms boundary has nothing left to measure and
    comes back NaN. A band whose lateral response holds nothing after 80 ms
    has the level of no energy, minus infinity, unless the recording it was
    deconvolved from stops holding that band before then: what the room gave
    after 80 ms was not recorded, and the level is NaN with an advisory. So it
    is in a band where the cut at 80 ms delivers of itself more than half of
    what the band holds of the lateral response, or where the cut that opens
    the reference does of the reference
    (:func:`sound_pressure_exposure_level`).

    Equation (A.16) is read to the end of what the band holds: A.2.5 asks no
    decay range of the lateral response, as A.2.1 asks 30 dB of that of the
    sound strength, so a lateral response cut short is not said to be.

    **From a first-order Ambisonic (B-format) recording**, the lateral
    response is the figure-of-eight steered as
    :func:`early_lateral_energy_fraction` says, with its null at the source
    and unit gain on its axis. ``ir`` gives the time zero alone, so the gain
    of W does not matter here. The lateral channel does: FuMa and SN3D
    record X, Y and Z at unit gain, and N3D at :math:`\sqrt{3}`, which
    passed as it is reads :math:`L_J` 4.77 dB high, :math:`10 \lg 3`.

    :param ir: Impulse response measured with the omnidirectional microphone
        at the measurement point (1D), for its direct sound.
    :param lateral_ir: Impulse response measured at the same point with a
        figure-of-eight microphone whose null points at the source (1D).
        An :class:`~phonometry.room.ImpulseResponseResult` that carries its
        reference is read band by band only as far as its recording holds what
        the reference played in that band (ISO 18233:2006, B.2 and B.5); an
        array is read as any measured response.
    :param reference_ir: Impulse response of the same source at 10 m in a
        free field (1D). Mutually exclusive with ``reference_level``.
    :param fs: Sample rate in Hz. Required for bare arrays; a
        :class:`~phonometry.io.Signal` brings its own.
    :param reference_level: The free-field reference exposure level
        :math:`L_{pE,10}` in dB, as a scalar or one value per band.
        Mutually exclusive with ``reference_ir``.
    :param limits: ``(f_min, f_max)`` band-centre limits in Hz; default the
        octave bands 125 Hz to 4 kHz. Equation (A.17) averages this quantity
        over 125 Hz to 1 kHz. ``None`` measures the broadband responses.
    :param fraction: Bandwidth fraction (1 = octave, 3 = one-third octave).
    :param onset_time_s: Start of the direct sound, in seconds from the first
        sample of ``ir``: the time zero of both hall records, the one
        :func:`phonometry.room.room_parameters` takes of ``ir``. ``None``
        finds it: the first sample of the squared broadband response within
        20 dB of its maximum. It does not time ``reference_ir``, whose start
        is always the one found on it: for a free-field response whose start
        has to be given, pass
        ``sound_pressure_exposure_level(reference_ir, fs, limits=...,
        fraction=..., onset_time_s=...)`` as ``reference_level``, with the
        ``limits`` and the ``fraction`` of this call: levels of other bands
        are refused only where their number differs. The noise of the
        free-field response is looked at only where it is passed as
        ``reference_ir``, so check there that no band is named for it.
    :return: A :class:`LateLateralResult` with one entry per band.
    :raises ValueError: If neither or both reference forms are given, if a
        response is not one-dimensional or is silent, if the two hall
        responses are of different lengths, if they are too short to reach
        the 80 ms boundary, or if ``onset_time_s`` falls outside the record.
    :raises TypeError: if ``reference_level`` holds a text or a value that is not a real
        number, or ``fraction`` or ``onset_time_s`` is not a single number.
    :warns AuditoriumWarning: when a band of ``reference_ir`` stands less
        than 30 dB above its background noise, so that its level rests on
        the estimate of that noise; when the start of the direct sound of
        ``ir`` or of ``reference_ir`` was searched for and the maximum of
        that response is less than 35 dB above the noise before it, so that
        the start, which the 80 ms are counted from, cannot be told from the
        background; when ``lateral_ir`` or ``reference_ir`` holds no background
        before its direct sound and an offset was taken off it that would move
        a band by more than 0.5 dB; when ``lateral_ir`` or ``reference_ir`` ends under the
        background its decay met, faded out or gated, so that every band is
        integrated to where it is read to end (ISO 3382-1:2009, 4.2.2.3); in
        either of those two, when a band is read up to a
        later sound, or before it rises to the level its record ends at over
        its background (4.2.2.3), or keeps the level it ends at as a sound of
        its own, or
        when a band is integrated past a later sound, and that moves its
        level by more than the 1 dB of the just noticeable difference of G
        (Table A.1); in either, when a band with no decay to fit ends over the
        background its record holds before the direct sound, and the level it
        ends at would move it by as much (4.2.2.3); when digital silence
        follows a record that ends over its background, and a band keeps a sound
        it rises to or the level its decay line met, or leaves out what it holds
        after a background it met before its end, each said once of the lowest such
        band; when ``lateral_ir`` was
        deconvolved from a recording
        that stops holding a band before the 80 ms, so that its level is NaN;
        when a level is withheld (NaN) because the cut at 80 ms of
        ``lateral_ir``, or the one that opens ``reference_ir``, delivers more
        than half of what the band holds of that response (A.3.4), said of the
        lowest such band of each.
    """
    # Every advisory waits for the result: a refusal reached after one is
    # still what the caller meets under -W error.
    with advisories_held():
        if (reference_ir is None) == (reference_level is None):
            msg = (
                "Give the free-field reference exactly once: either "
                "'reference_ir', the response measured at 10 m, or "
                "'reference_level', the level already obtained from it."
            )
            raise ValueError(msg)

        fs = resolve_fs(ir, fs, name="ir")
        omni = _response(ir, fs, onset_time_s)
        lateral = _response(lateral_ir, resolve_fs(lateral_ir, fs, name="lateral_ir"))
        if omni.x.shape != lateral.x.shape:
            msg = (
                f"'ir' has {omni.x.size} samples and 'lateral_ir' has "
                f"{lateral.x.size}; the two microphones record one event at one "
                "point, so their responses share a time axis."
            )
            raise ValueError(msg)

        bank = _bands(fs, limits, fraction)
        boundary = omni.sample(LATE_LATERAL_START_S, fs)
        if boundary >= lateral.x.size:
            msg = (
                f"The response is too short for the {LATE_LATERAL_START_S:g} s "
                "to inf s window ISO 3382-1:2009 asks for at "
                f"fs={fs} Hz."
            )
            raise ValueError(msg)

        lateral = _with_onset(lateral, omni.onset, fs)
        levels = np.empty(_n_bands(bank), dtype=np.float64)
        lowest: dict[OpenNote, int] = {}
        silence = BandsBeforeSilence()
        cut: list[_CutBand] = []
        unread = []
        for index in range(levels.size):
            integral = _open_integral(lateral, fs, bank, index)
            levels[index] = _late_level(integral, boundary)
            late = _CutWindow.between(
                lateral, "lateral_ir", integral.cuts, fs, LATE_LATERAL_START_S
            )
            if _withheld(cut, index, {"the late lateral level": [late]}):
                levels[index] = math.nan
                continue
            if math.isinf(levels[index]) and _unrecorded(
                (lateral,), bank, index, boundary + 1
            ):
                levels[index] = math.nan
                unread.append(index)
            for note in _open_notes(lateral, integral, fs, boundary):
                lowest.setdefault(note, index)
            _note_open_silence(silence, bank, index, integral, boundary, "lateral_ir")
        _warn_onset(omni, "ir")
        _warn_offset(lateral, "lateral_ir", bank, fs)
        _warn_unrecorded("'lateral_ir'", bank, unread, LATE_LATERAL_START_S, "opens")
        _warn_edited_end(lateral, "lateral_ir")
        _warn_open(lateral, "lateral_ir", bank, lowest)
        _warn_window_cuts(bank, cut)

        if reference_ir is not None:
            _, reference = _band_exposure_levels(
                reference_ir,
                resolve_fs(reference_ir, fs, name="reference_ir"),
                limits,
                fraction,
                "reference_ir",
                silence,
                reference=True,
            )
            if reference.shape != levels.shape:
                msg = (
                    f"'lateral_ir' splits into {levels.size} band(s) and "
                    f"'reference_ir' into {reference.size}; the two responses "
                    "must be long enough for the same bands."
                )
                raise ValueError(msg)
        else:
            reference = _given_reference(
                cast("NumericArrayLike", reference_level), levels.size
            )
        _warn_before_silence(silence)

        return LateLateralResult(
            frequencies=_frequencies(bank),
            levels=levels - reference,
            reference_level=reference,
        )


def late_lateral_average(levels: NumericArrayLike) -> float:
    r"""Frequency-average the late lateral level over its four octave bands.

    ISO 3382-1:2009, Equation (A.17):

    .. math::

       L_{J,\mathrm{avg}} = 10 \lg \left[ 0.25
                            \sum_{i=1}^{4} 10^{L_{J_i}/10} \right]
                            \ \mathrm{dB}

    The 0.25 is one quarter, so this is an energy **mean** and four equal
    band values return that value unchanged. It is the one exception
    footnote a of Table A.1 makes: every other quantity in that table is
    averaged arithmetically over its bands, and only :math:`L_J` is averaged
    over energy. The four bands are the 125 Hz, 250 Hz, 500 Hz and 1 kHz
    octaves, in that order.

    :param levels: The four octave-band values of :math:`L_J`, in dB, in the
        order of :data:`LATE_LATERAL_AVERAGE_BANDS_HZ`.
    :return: :math:`L_{J,\mathrm{avg}}` in dB.
    :raises ValueError: If four values are not given, or they are not finite.
    :raises TypeError: if ``levels`` holds a text or a value that is not a real number.
    """
    values = require_finite_array(levels, "levels")
    if values.size != len(LATE_LATERAL_AVERAGE_BANDS_HZ):
        msg = (
            f"'levels' holds {values.size} value(s); Equation (A.17) is "
            f"printed for the {len(LATE_LATERAL_AVERAGE_BANDS_HZ)} octave "
            f"bands {LATE_LATERAL_AVERAGE_BANDS_HZ} Hz, and its printed "
            "weight is one quarter of exactly that many."
        )
        raise ValueError(msg)
    weight = 1.0 / len(LATE_LATERAL_AVERAGE_BANDS_HZ)
    return float(10.0 * np.log10(weight * np.sum(10.0 ** (values / 10.0))))


@dataclass(frozen=True)
class InterauralCorrelationResult(OwnsArrays):
    r"""Per-band interaural cross correlation (ISO 3382-1:2009, Annex B).

    ``frequencies`` holds the exact band centre frequencies in Hz, or is
    ``None`` for a broadband measurement. ``coefficient`` is the IACC of
    Equation (B.2), the largest magnitude the normalised correlation
    function reaches inside the +/-1 ms search window, and ``delay`` the lag
    in seconds at which it reaches it: positive when the right ear is the
    later of the two, because (B.1) evaluates the right channel at
    :math:`t + \tau`.

    ``lag`` and ``correlation`` carry the function itself over the search
    window, one row per band, so it can be drawn rather than summarised.
    B.4 assumes a just-noticeable difference of 0.075.
    """

    frequencies: NDArray[np.float64] | None
    coefficient: NDArray[np.float64]
    delay: NDArray[np.float64]
    lag: NDArray[np.float64]
    correlation: NDArray[np.float64]

    def plot(
        self, ax: Axes | None = None, *, language: Language = "en", **kwargs: Any
    ) -> Axes:
        """Plot the correlation function over the search window, per band.

        Requires matplotlib (the ``[plot]`` extra); returns the
        :class:`~matplotlib.axes.Axes`.

        :param language: The language of the labels: ``"en"`` or ``"es"``.
        """
        from .._i18n import check_language
        from .._plot.room import plot_interaural_correlation

        check_language(language)
        return plot_interaural_correlation(self, ax=ax, language=language, **kwargs)


def interaural_cross_correlation(
    left: Signal | NumericArrayLike,
    right: Signal | NumericArrayLike,
    fs: float | None = None,
    *,
    window: tuple[float, float | None] = (0.0, None),
    limits: tuple[float, float] | None = _DEFAULT_BANDS,
    fraction: int | np.integer[Any] = 1,
    onset_time_s: float | None = None,
) -> InterauralCorrelationResult:
    r"""Interaural cross correlation of a binaural response, per band.

    ISO 3382-1:2009, Equation (B.1) defines the normalised function

    .. math::

       \mathrm{IACF}_{t_1,t_2}(\tau) =
           \frac{\int_{t_1}^{t_2} p_\mathrm{l}(t)\, p_\mathrm{r}(t + \tau)\ \mathrm{d}t}
                {\sqrt{\int_{t_1}^{t_2} p_\mathrm{l}^2(t)\ \mathrm{d}t
                       \int_{t_1}^{t_2} p_\mathrm{r}^2(t)\ \mathrm{d}t}}

    and Equation (B.2) takes the coefficient from it:

    .. math::

       \mathrm{IACC}_{t_1,t_2} = \max \left|
           \mathrm{IACF}_{t_1,t_2} \right|
           \quad \text{for } -1\ \mathrm{ms} < \tau < +1\ \mathrm{ms}

    Both the square root and the modulus are printed, and both matter. The
    root is what bounds the function by one; a text layer that drops it
    leaves a quantity that is not a correlation at all. The modulus is what
    makes two anti-phase ears give 1 rather than 0, which is the answer that
    matches what they describe, two signals as dissimilar as they can be
    only in sign.

    B.4 puts three windows to it. The general form runs from the direct
    sound to a time of the order of the reverberation time, which is the
    default here; :data:`IACC_EARLY_WINDOW_S` is the early coefficient and
    :data:`IACC_LATE_START_S` starts the reverberant one. Time zero is the
    direct sound, found on the broadband response of each ear (A.3.4) and
    taken from the ear it reaches first, so that a listener turned away from
    the source does not move it, or given as ``onset_time_s`` for both. A
    window from zero opens 1 ms before it.

    **The window is cut before the responses are filtered** (A.3.4): the two
    ears are cut to the window on the broadband responses, each cut is
    filtered alone, and the correlation is taken over the whole of what the
    band filter gives back. A window laid over filtered responses instead
    holds what the filter delayed into it from before, which in the 125 Hz
    octave band is most of an 80 ms window.

    Each of those cuts puts a step into every band, and in a band that holds
    little beside the rest of the response it is most of what the filter
    delivers. The coefficient is NaN where, in either ear, the cuts at the
    limits of the window deliver more than half of what the band holds of that
    ear, as :func:`phonometry.room.room_parameters` withholds its readings. An
    open window is asked its lower limit alone. Under that level the
    coefficient is given and can be off: two ears of T = 1.8 s low-passed at
    250 Hz read 0.12 at 500 Hz, where they hold 0.08.

    **An open window stops at the background noise.** B.4 prints its upper
    limit as infinity and reads it as "a time of the order of the
    reverberation time"; here it is the point at which the fitted decay of
    the band meets the noise (5.3.3) in the ear that reaches it first, past
    which the two ears hold their own noise and nothing of the room. A band
    that never reaches its noise is correlated to the end of the record.

    **So is a band whose line met its own decay.** In a record cut some tenths of a
    second after the direct sound the line can be that of the direct sound, and the
    level it meets a few milliseconds later the decay itself. A level met in the first
    80 ms is taken for that unless the response is shown to keep a level by then; one
    no more than 10 dB over what the band holds before its direct sound, or met in a
    record that holds nothing there to compare with, only where the response is shown
    to fall over the second half of the record. A level met later is taken for it
    where it stands those 10 dB over and nothing shows that the response has stopped
    falling. Either ear closes the window for both: it runs to the end where neither has
    met its background before.

    A response falls on by its slowest bands, and a band that decays much faster can have
    met its noise by then. Its window closes there where, from the level it met to its last
    sample, it falls less than half as fast as the response and no decay is seen in it.
    Few samples past that level can mislead this either way, with no warning that says so:

    - A band that met its noise can be correlated into it. In 18 synthetic pairs of T = 2 s
      or 3 s under 350 Hz and 0.15 s to 0.4 s from 700 Hz up, cut 0.15 s to 1 s after the
      direct sound over a noise 10 dB to 40 dB under their reverberation, that takes 34 of
      5184 octaves from 1 kHz up more than 0.075 off the pair without noise, by up to
      0.20. From 80 ms on it takes 59, by up to 0.40, and 178 more, by up to 0.81, of
      windows that would be NaN closed at the level.
    - A band that decays more than about twice as slowly as the response can be closed at
      the level it met while it decays, and holds then little but the direct sound. In 160
      synthetic pairs of five rooms whose T is four to seven times as long in one octave
      as in another from 63 Hz to 8 kHz, cut 0.12 s to 0.6 s after the direct sound over a
      noise 50 dB down, that takes 8 of 6720 octaves more than 0.075 off the pair without
      noise, by up to 0.23, and leaves 11 as NaN from 80 ms on.

    A short record is seldom shown to fall: with nothing before its direct
    sound, or cut where its decay stands within those 10 dB, its window can still close
    on the direct sound, with a coefficient near 1, and with no warning unless the
    other ear is shown to decay on.

    The coefficient of a record cut while it decays is that of the samples it holds.
    From the direct sound on it comes out high, for the direct sound and the first
    reflections weigh more in it than in that of the whole response: two ears of
    T = 4 s cut after 0.15 s read about 0.2 over it. From 80 ms on it can come out
    either way. A warning names the bands where the decay that is missing, counted from
    the rate the two ears fall at, can move the coefficient by more than 0.075. It says
    what can be missing and not what is: of the octaves that lie within 0.075 of the
    whole response it names about half in records cut 0.15 s after the direct sound,
    about one in ten in those cut after 0.3 s and few from 0.5 s on. It can also miss
    a band, where strong reflections that come in after the first 40 ms make the
    response fall faster than its decay does: of 73 measured pairs of ears cut from
    0.15 s to 1 s, it names 72 of the 86 octaves that are off from the direct sound on,
    and 81 of the 115 that are off from 80 ms on.

    A band shown to hold a later sound in an ear is read there as the record cut before
    that sound, as :func:`phonometry.room.room_parameters` reads it, so an open
    window closes before it, with a warning.

    **A window that closes is correlated whole**, with any later sound inside it:
    the record cannot tell whether that sound belongs to the response (4.2.2.3).
    Where a band holds such a sound inside the window, as
    :func:`phonometry.room.stage_support` finds it, and the coefficient is more than
    0.075 away from that of the window closed before it, the just noticeable
    difference B.4 assumes, a warning names the band, however little the sound adds to
    the level of an ear. A window that opens after the sound comes in holds nothing to
    compare with, and its band is named where the sound moves its level in an ear by
    more than 1 dB. The coefficient is given, since most of what such a window holds
    can still be the response: two ears of T = 0.4 s, each with a sound of its own
    under 400 Hz from 0.8 s on, read 0.57 up to 1 s in the 250 Hz octave, for the
    0.76 of the two decays. A later sound of a record that goes back to its
    background after it is not told, nor is one inside the 80 ms of the early window,
    nor one so loud that the band shows no decay to fit beside it: 6 dB over the
    first 50 ms of the decay, such sounds leave 0.13 in the 125 Hz octave up to 1 s,
    for the 0.73 of the two decays.

    :param left: Impulse response at the entrance to the left ear canal (1D).
    :param right: Impulse response at the entrance to the right ear canal
        (1D), of the same length. Either ear may be an
        :class:`~phonometry.room.ImpulseResponseResult` that carries its
        reference, read band by band only as far as its recording holds what
        the reference played in that band (ISO 18233:2006, B.2 and B.5).
    :param fs: Sample rate in Hz. Required for bare arrays; a
        :class:`~phonometry.io.Signal` brings its own.
    :param window: ``(t_1, t_2)`` in seconds from the direct sound, with
        ``t_2`` ``None`` for the open end: the point at which the band meets
        its background noise, or the end of the response where it never does or
        the record ends before it has.
    :param limits: ``(f_min, f_max)`` band-centre limits in Hz; default the
        octave bands 125 Hz to 4 kHz, which is the range B.4 names. ``None``
        correlates the broadband responses.
    :param fraction: Bandwidth fraction (1 = octave, 3 = one-third octave).
    :param onset_time_s: Start of the direct sound, in seconds from the first
        sample of both records. ``None`` finds it in each ear, the first sample
        of its squared broadband response within 20 dB of its maximum, and
        takes the earlier of the two.
    :return: An :class:`InterauralCorrelationResult` with one entry per band.
        A band that meets its noise before an open window starts has nothing
        to correlate, and its coefficient, delay and function are NaN.
    :raises ValueError: If a response is not one-dimensional or is silent, if
        the two channels are of different lengths, if the window starts before
        the direct sound or is empty or reversed, if the record ends before
        the window starts, if a band has no energy inside it, or if
        ``onset_time_s`` falls outside either record.
    :raises TypeError: if ``onset_time_s`` is not a single number.
    :warns AuditoriumWarning: when the start of the direct sound was searched
        for and the maximum of the ear it is taken from is less than 35 dB
        above the noise before it, so that the start the window is counted
        from cannot be told from the background; when an ear holds no background
        before its direct sound and an offset was taken off it that would move a
        band by more than 0.5 dB; when the window runs to the
        end and either ear ends under the background its decay met, faded out
        or gated, so that every band is correlated up to where it is read to
        end (ISO 3382-1:2009, 4.2.2.3); when the window runs to the end and a
        band is shown to hold a later sound in either ear, or to rise to the
        level the record ends at over its background, so that the window
        closes before it; when the window runs to the end of a record cut while a
        band decays in either ear, and the decay it lacks can move the coefficient of
        that band by more than 0.075, said once, of every such band; when digital
        silence follows a record that ends over its background, and a band of either
        ear keeps, within the window, a sound it rises to or the level its decay line
        met, or an open window leaves out what the band holds after a background it met
        before its end; when a window that closes runs past the lag up to which the recording
        either ear was deconvolved from holds what its reference played in a band, or
        one that runs to the end opens past it, which leaves that band unread (NaN)
        (ISO 18233:2006, B.2); when a window that closes holds, in either ear, a
        sound that is not the decay of the response and moves the coefficient of a
        band by more than 0.075, or the level of a window that opens after it by
        more than 1 dB, said once, of every such band; and when the
        coefficient of a band is withheld (NaN) because the cuts of the window
        deliver more than half of what the band holds of an ear (A.3.4), said
        of the lowest such band.
    """
    fs = resolve_fs(left, fs, name="left")
    left_ear, right_ear, first_ear = _two_ears(left, right, fs, onset_time_s)
    onset = left_ear.onset
    start, stop = _correlation_window(window)
    bank = _bands(fs, limits, fraction)
    first, last = _correlated_samples(left_ear, start, stop, fs)
    reach = round(IACC_SEARCH_S * fs)
    lags = np.arange(-reach, reach + 1, dtype=np.int64)

    curves = np.empty((_n_bands(bank), lags.size), dtype=np.float64)
    unread = []
    held: dict[str, dict[OpenNote, int]] = {"left": {}, "right": {}}
    silence = BandsBeforeSilence()
    cut: list[_CutBand] = []
    other: list[int] = []
    lacking: list[int] = []
    both = _BothEars((left_ear, right_ear), bank, fs)
    for index in range(curves.shape[0]):
        read = (
            _analysed(left_ear, bank, index),
            _analysed(right_ear, bank, index),
        )
        decays_on = both.end_as_they_decay(index, read, closed=stop is not None)
        closes, recorded, later = _correlation_end(
            (left_ear, right_ear),
            read,
            bank,
            index,
            (first, last),
            closed=stop is not None,
            decays_on=decays_on,
        )
        bounds = _ear_windows(
            (left_ear, right_ear), read, bank, index, fs, (start, stop)
        )
        if not recorded:
            unread.append(index)
        elif _withheld(cut, index, {"the interaural cross correlation": bounds}):
            curves[index] = np.nan
            continue
        for name, sound in later.items():
            held[name].setdefault(_held_note(sound), index)
        _note_silence(
            silence,
            bank,
            index,
            {"left": read[0], "right": read[1]},
            (closes - onset.index) / fs,
            closed=stop is not None,
        )
        curves[index] = _correlation_curve(
            left_ear.centred, right_ear.centred, (first, closes), lags, bank, index
        )
        if both.lack_more_than_is_noticed(
            index,
            (first, closes),
            curves[index],
            decays_on=decays_on,
            late=start >= IACC_LATE_START_S,
        ):
            lacking.append(index)
        if _correlates_another_sound(
            (left_ear, right_ear),
            read,
            bank,
            index,
            fs,
            (first, closes),
            curves[index],
            closed=stop is not None,
        ):
            other.append(index)

    peak = np.argmax(np.abs(curves), axis=1)
    coefficient = np.abs(curves[np.arange(curves.shape[0]), peak])
    # After every refusal: the advisory is for a result that stands.
    _warn_onset(left_ear, first_ear)
    _warn_offset(left_ear, "left", bank, fs)
    _warn_offset(right_ear, "right", bank, fs)
    _warn_window_cuts(bank, cut)
    if stop is not None:
        _warn_unrecorded(_EITHER_EAR, bank, unread, stop)
        _warn_other_sound(_EITHER_EAR, bank, other, stop, _CORRELATED_WHOLE)
    _warn_open_ends(both, start, unread, held, lacking, closed=stop is not None)
    _warn_before_silence(silence, "correlation", MOVES_THE_RATIOS)
    return InterauralCorrelationResult(
        frequencies=_frequencies(bank),
        coefficient=coefficient,
        delay=np.where(np.isnan(coefficient), np.nan, lags[peak] / fs),
        lag=lags / fs,
        correlation=curves,
    )


def _two_ears(
    left: Signal | NumericArrayLike,
    right: Signal | NumericArrayLike,
    fs: float,
    onset_time_s: float | None,
) -> tuple[_Response, _Response, Literal["left", "right"]]:
    """The two ears of a binaural response, on one time axis and from one start.

    :param left: Impulse response of the left ear.
    :param right: Impulse response of the right ear.
    :param fs: Sample rate in Hz.
    :param onset_time_s: Start of the direct sound the caller gave, or ``None``.
    :return: Both, timed from the direct sound of the ear it reaches first, and
        which ear that is.
    :raises ValueError: if the two are of different lengths.
    """
    left_ear = _response(left, fs, onset_time_s)
    right_ear = _response(right, resolve_fs(right, fs, name="right"), onset_time_s)
    if left_ear.x.shape != right_ear.x.shape:
        msg = (
            f"'left' has {left_ear.x.size} samples and 'right' has "
            f"{right_ear.x.size}; the two ears hear one event, so their "
            "responses share a time axis."
        )
        raise ValueError(msg)
    # Time zero from the two channels together: a head turned away from the
    # source hears the direct sound in one ear before the other, and the
    # window must not follow the ear that happens to be farther.
    onset = min(left_ear.onset, right_ear.onset, key=lambda found: found.index)
    return (
        _with_onset(left_ear, onset, fs),
        _with_onset(right_ear, onset, fs),
        "left" if onset is left_ear.onset else "right",
    )


def _warn_ear_ends(
    ear: _Response,
    name: str,
    bank: BandBank | None,
    lowest: Mapping[OpenNote, int],
) -> None:
    """Warn of what an open correlation window leaves out at the end of an ear.

    :param ear: The response of the ear.
    :param name: How the caller named it.
    :param bank: The bands of the analysis, or ``None`` for the broadband
        response.
    :param lowest: The lowest band of each note of a later sound
        (:func:`_held_note`).
    """
    _warn_edited_end(ear, name)
    _warn_held_later_sound(
        ear,
        name,
        bank,
        lowest,
        "the later sound was left out of the open window, which closes before it",
    )


def _warn_open_ends(
    both: _BothEars,
    start: float,
    unread: list[int],
    held: Mapping[str, Mapping[OpenNote, int]],
    lacking: Sequence[int],
    *,
    closed: bool,
) -> None:
    """Warn of what an open window was closed by, or lacks.

    :param both: The two ears.
    :param start: Seconds from the direct sound the window opens at.
    :param unread: The bands the recording stops holding before that.
    :param held: For each ear, what closes its bands and the first of them.
    :param lacking: The bands that lack a part of the decay that would move them.
    :param closed: Whether the window closes, of which there is nothing to say here.
    """
    if closed:
        return
    _warn_unrecorded(_EITHER_EAR, both.bank, unread, start, "opens")
    for name, ear in zip(("left", "right"), both.ears, strict=True):
        _warn_ear_ends(ear, name, both.bank, held[name])
    _warn_lacking_decay(both.bank, lacking)


def _warn_lacking_decay(bank: BandBank | None, bands: Sequence[int]) -> None:
    """Warn of an open window that lacks a part of the decay that would move it.

    :param bank: The bands of the analysis, or ``None`` for the broadband response.
    :param bands: Those bands (:meth:`_BothEars.lack_more_than_is_noticed`).
    """
    if not bands:
        return
    decay = "decays" if len(bands) == 1 else "decay"
    warn_caller(
        f"The {_labels(bank, bands)} still {decay} where 'left' and 'right' are "
        "read to end, or where the first of them meets its background, so the open "
        "window lacks the rest of the decay, and no reading of the samples gives it "
        "back. By the rate the two ears fall at, what is missing can move the "
        f"coefficient by more than {IACC_JND:g}, the just "
        "noticeable difference B.4 of ISO 3382-1:2009 assumes. The value given is "
        "that of the samples there are: record until the decay has met its background "
        "(4.2.2.3).",
        AuditoriumWarning,
    )


def _correlated_samples(
    ear: _Response, start: float, stop: float | None, fs: float
) -> tuple[int, int]:
    """The samples a window of the correlation holds, before the noise closes it.

    :param ear: Either ear, timed from the direct sound of the first.
    :param start: Seconds from the direct sound the window opens at.
    :param stop: Seconds it closes at, or ``None`` for an open one.
    :param fs: Sample rate in Hz.
    :return: The first of them and one past the last.
    :raises ValueError: if it holds none.
    """
    delay = round(start * fs)
    first = ear.onset.index + delay if delay else ear.onset.start
    size = ear.x.size
    last = size if stop is None else min(size, ear.sample(stop, fs))
    if first >= last:
        msg = (
            f"The window {start:g} s to "
            f"{stop if stop is not None else float('inf'):g} s holds no "
            f"samples of the response at fs={fs} Hz."
        )
        raise ValueError(msg)
    return first, last


def _correlation_window(
    window: tuple[float, float | None],
) -> tuple[float, float | None]:
    """The two limits of an interaural correlation window, checked.

    :param window: ``(t_1, t_2)`` in seconds from the direct sound, with
        ``t_2`` ``None`` for the open end.
    :return: The two limits.
    :raises ValueError: if the window starts before the direct sound or at a
        time that is not finite, closes at a time that is not finite, or does
        not run forwards.
    """
    start, stop = window
    if not math.isfinite(start) or start < 0.0:
        msg = (
            "'window' is measured from the direct sound, so it must start "
            f"at a finite time of zero or more; got {window!r}."
        )
        raise ValueError(msg)
    if stop is not None and not math.isfinite(stop):
        msg = (
            "'window' spells the open end B.4 prints as t_2 = infinity with "
            f"None, not with {stop!r}."
        )
        raise ValueError(msg)
    if stop is not None and stop <= start:
        msg = f"'window' must run forwards in time, got {window!r}."
        raise ValueError(msg)
    return start, stop


@dataclass(frozen=True)
class _BothEars:
    """Two ears read together to where their records end, one rate for both.

    :ivar ears: The left-ear and right-ear responses.
    :ivar bank: The bands of the analysis, or ``None`` for the broadband response.
    :ivar fs: Sample rate in Hz.
    """

    ears: tuple[_Response, _Response]
    bank: BandBank | None
    fs: float

    @functools.cached_property
    def _cut(self) -> CutDecay:
        """The broadband decay of the two."""
        left, right = (ear.measured.x[: ear.covered] ** 2 for ear in self.ears)
        return CutDecay((left, right), self.ears[0].onset.index, self.fs)

    def _increments(
        self, index: int
    ) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
        """What each sample adds to the energy of a band, in each ear.

        Up to the last sample both recordings hold it at (:meth:`_last`). The band is
        filtered from the samples up to there alone, for the filter spreads those after
        it to before it.
        """
        kernel = None if self.bank is None else _decay.band_kernel(self.bank, index)
        last = self._last(index)
        left, right = (
            ear.measured.band(kernel).early
            if last >= ear.live.size
            else _decay.early_increments(ear.measured.x[:last], kernel)
            for ear in self.ears
        )
        return left, right

    def end_as_they_decay(
        self,
        index: int,
        analyses: tuple[_decay.BandDecay | None, _decay.BandDecay | None],
        *,
        closed: bool,
    ) -> tuple[bool, bool]:
        """Whether a band ends in each ear before its decay has met its background.

        :param index: Which band.
        :param analyses: The analysis of the band in each ear (:func:`_analysed`).
        :param closed: Whether the window closes, for which nobody asks.
        """
        if closed:
            return False, False
        left, right = (
            analysis is not None
            and _may_end_as_it_decays(ear, analysis)
            and self._decays_past_its_level(index, ear, analysis)
            for ear, analysis in zip(self.ears, analyses, strict=True)
        )
        if self._has_settled(index, analyses, (left, right)):
            return False, False
        return left, right

    def _has_settled(
        self,
        index: int,
        analyses: tuple[_decay.BandDecay | None, _decay.BandDecay | None],
        decays_on: tuple[bool, bool],
    ) -> bool:
        """Whether a band taken to decay on looks by itself to have met its noise.

        Of the samples from the later level the two ears met to where the first of them
        ends (:meth:`phonometry.room._cut_decay.CutDecay.has_settled`).

        :param index: Which band.
        :param analyses: The analysis of the band in each ear.
        :param decays_on: Whether it is taken to decay on in each
            (:meth:`_decays_past_its_level`).
        """
        met, ends, opened = [], [], []
        for ear, analysis, on in zip(self.ears, analyses, decays_on, strict=True):
            if analysis is None:
                continue
            ends.append(_band_end(ear, analysis))
            if analysis.integration.seen:
                met.append(_crossing(ear, analysis.integration))
                opened += met[-1:] if on else []
        if not opened:
            return False
        return self._cut.has_settled(
            self._increments(index),
            (max(met), min(ends)),
            self._bandwidth(index),
            early=min(opened) < self.ears[0].sample(IACC_LATE_START_S, self.fs),
        )

    def _decays_past_its_level(
        self, index: int, ear: _Response, analysis: _decay.BandDecay
    ) -> bool:
        """Whether the level the line of a band met is no end of its decay.

        What is asked of the response, of the two ears together, goes by where the
        line met it:

        - before :data:`IACC_LATE_START_S`, or nowhere, the line is that of the direct
          sound and the first reflections, and so is the rate the response falls at up
          to there. The decay goes on past the level unless the response is shown to
          keep one (:attr:`phonometry.room._cut_decay.CutDecay.keeps_a_level`); past
          one no more than 10 dB over what the band holds before its direct sound, or
          with nothing there to compare with, where it is shown to fall
          (:attr:`phonometry.room._cut_decay.CutDecay.is_shown_to_fall`);
        - after it, where the level stands those 10 dB over, and neither the response
          nor the band falls less than half as fast at the end as the response does
          at the start (:meth:`phonometry.room._cut_decay.CutDecay.goes_on`).

        A band that looks by itself to have met its noise is not taken to decay past it
        in either ear, whatever this says (:meth:`_has_settled`).

        :param index: Which band.
        :param ear: The response of the ear.
        :param analysis: The analysis of the band in it.
        """
        met = analysis.integration
        late = ear.sample(IACC_LATE_START_S, self.fs)
        if met.seen and _crossing(ear, met) >= late:
            return met.can_be_own and self._cut.goes_on(
                self._increments(index),
                _band_end(ear, analysis),
                self._bandwidth(index),
            )
        if met.can_be_own or not met.seen:
            return not self._cut.keeps_a_level
        return self._cut.is_shown_to_fall

    def _bandwidth(self, index: int) -> float:
        """Bandwidth of a band in Hz; infinite for the broadband response."""
        return math.inf if self.bank is None else float(self.bank.bandwidths[index])

    def _last(self, index: int) -> int:
        """One past the last sample of a band the records of both ears hold."""
        stops = (ear.stop(self.bank, index) for ear in self.ears)
        return min(
            ear.x.size if stop is None else stop
            for ear, stop in zip(self.ears, stops, strict=True)
        )

    def lack_more_than_is_noticed(
        self,
        index: int,
        window: tuple[int, int],
        curve: NDArray[np.float64],
        *,
        decays_on: tuple[bool, bool],
        late: bool,
    ) -> bool:
        """Whether the decay a window lacks can move its coefficient noticeably.

        By more than :data:`IACC_JND`, of a window that runs to where the band ends as
        it decays (:meth:`end_as_they_decay`), or to the background one ear meets while
        the band decays on in the other.

        A band that ends as it decays in one ear alone is said to lack nothing where
        the response slows down (:attr:`phonometry.room._cut_decay.CutDecay.slows`): the
        other ear has met its background, and the rate at the end is that of a noise and
        not of a decay. Nor is it where the record does not tell the rate the two fall
        at, unless the other ear closed the window.

        The part that is missing has a coefficient nobody has measured. A window from
        the direct sound is asked for the most it can do, since the direct sound and
        the first reflections say nothing of the reverberation; a window of the
        reverberation alone, for what it does on average
        (:class:`phonometry.room._cut_decay.LostTail`).

        :param index: Which band.
        :param window: First sample of the window and one past its last.
        :param curve: The correlation function of the band over it.
        :param decays_on: Whether the band ends as it decays in each ear.
        :param late: Whether the window holds the reverberation alone.
        """
        first, closes = window
        both = all(decays_on)
        if not any(decays_on) or first >= closes or (not both and self._cut.slows):
            return False
        tail = self._cut.lost(self._increments(index), window, self._bandwidth(index))
        if tail is None:
            return both or closes < self._last(index)
        lags = np.arange(curve.size) - curve.size // 2
        left, right = (ear.centred for ear in self.ears)
        middle = (first + closes) // 2
        # A second half shorter than the lags, or that an ear holds only zeros of, has
        # no coefficient to tell the tail from.
        if closes - middle <= lags[-1] or not (
            np.any(left[middle:closes]) and np.any(right[middle:closes])
        ):
            return True
        half = _correlation_curve(left, right, (middle, closes), lags, self.bank, index)
        whole, second = float(np.max(np.abs(curve))), float(np.max(np.abs(half)))
        moved = tail.expected(whole, second) if late else tail.bound(whole, second)
        return bool(settled(moved) > IACC_JND)


def _may_end_as_it_decays(ear: _Response, analysis: _decay.BandDecay) -> bool:
    """Whether a band of an ear can end before its decay has met its background.

    One whose decay line met a level, which can be its own decay; and one that met
    none, in a record that ends over the background it holds before its direct sound,
    or that holds none there to compare with. A band read as the record cut before a
    later sound has been given an end of its own, one of a record that sounds again
    after its decay has met its background, and one that digital silence follows was
    recorded whole.

    :param ear: The response of the ear.
    :param analysis: The analysis of the band.
    """
    if ear.complete or analysis.later is not None or analysis.kind == "resounds":
        return False
    return (
        analysis.integration.seen
        or ear.part.ends_over_its_background
        or not ear.part.holds_background_before
    )


def _band_end(response: _Response, analysis: _decay.BandDecay) -> int:
    """One past the last sample of the record a band is read to."""
    return response.x.size if analysis.ends is None else analysis.ends


def _noise_crossing(
    response: _Response,
    bank: BandBank | None,
    index: int,
    analysis: _decay.BandDecay | None,
    *,
    decays_on: bool,
) -> tuple[int, _decay.LaterSound | None]:
    """Sample at which a band of a response meets its background noise.

    The truncation point of ISO 3382-1:2009, 5.3.3: where the line fitted to
    the squared band response crosses the noise. A band that never reaches
    its noise inside the record has none, and neither has a record made of
    separate arrivals with digital silence between them
    (:func:`_band_noise`), nor a band with no line to cross it, its
    noise taken off or not, as one of a record that holds no single decay;
    the size of the record is returned, or where the band is read to end in
    a record that ends under the background its decay met, faded out or gated
    (:attr:`phonometry.room._decay.BandDecay.ends`), or in a response
    deconvolved from a recording (:meth:`_Response.stop`). A band shown to
    hold a later sound is that of the record cut before it
    (:attr:`phonometry.room._decay.BandDecay.later`), and meets its noise, or
    ends, there.

    :param response: The response.
    :param bank: The bands of the analysis, or ``None`` for the broadband
        response.
    :param index: Which band.
    :param analysis: The analysis of the band (:func:`_analysed`).
    :param decays_on: Whether the band ends as it decays in this ear
        (:meth:`_BothEars.end_as_they_decay`): the level its line met is its own
        decay, and it runs to where it is read to end.
    :return: That sample, and the later sound the band is shown to hold.
    """
    if analysis is None:
        stop = response.stop(bank, index)
        return (response.x.size if stop is None else stop), None
    integration = analysis.integration
    if (
        decays_on
        or integration.whole
        or analysis.recorded
        or not integration.seen
        or not math.isfinite(integration.decay_constant)
    ):
        return _band_end(response, analysis), analysis.later
    return _crossing(response, integration), analysis.later


def _correlation_end(
    ears: tuple[_Response, _Response],
    analyses: tuple[_decay.BandDecay | None, _decay.BandDecay | None],
    bank: BandBank | None,
    index: int,
    window: tuple[int, int],
    *,
    closed: bool,
    decays_on: tuple[bool, bool],
) -> tuple[int, bool, dict[str, _decay.LaterSound]]:
    """Where a band stops being correlated, and whether the recording held it.

    A window that closes is read whole or not at all: where the recording
    either ear was deconvolved from stops holding the band inside it
    (:func:`_unrecorded`), it closes on its own first sample, which leaves
    nothing to correlate. A window that runs to the end closes where the
    first of the two ears meets its noise (:func:`_noise_crossing`), or where the
    record ends for a band that ends as it decays, and the
    recording did not hold it only where the recording, and not the noise,
    closed it before it opened.

    :param ears: The left-ear and right-ear responses.
    :param analyses: The analysis of the band in each (:func:`_analysed`).
    :param bank: The bands of the analysis, or ``None`` for the broadband
        response.
    :param index: Which band.
    :param window: First sample of the window and one past its last.
    :param closed: Whether the window closes, or runs to the end.
    :param decays_on: Whether the band ends in each ear as it decays
        (:meth:`_BothEars.end_as_they_decay`).
    :return: One past the last sample correlated, whether the recording held
        the window, and, for one that runs to the end, the later sound each ear
        is shown to hold in the band, by the name of the ear.
    """
    first, last = window
    if closed:
        recorded = not _unrecorded(ears, bank, index, last)
        return (last if recorded else first), recorded, {}
    left, right = (
        _noise_crossing(ear, bank, index, analysis, decays_on=on)
        for ear, analysis, on in zip(ears, analyses, decays_on, strict=True)
    )
    closes = min(last, left[0], right[0])
    shut = first >= closes and _unrecorded(ears, bank, index, closes + 1)
    heard = {"left": left[1], "right": right[1]}
    later = {name: sound for name, sound in heard.items() if sound is not None}
    return closes, not shut, later


def _ear_windows(
    ears: tuple[_Response, _Response],
    analyses: tuple[_decay.BandDecay | None, _decay.BandDecay | None],
    bank: BandBank | None,
    index: int,
    fs: float,
    window: tuple[float, float | None],
) -> list[_CutWindow]:
    """The window an interaural correlation is read from, in each ear.

    An open one is asked its start alone: where it closes the band has met its
    noise, or the record ends. One that opens past a later sound the band is read
    without holds nothing to ask it of.

    :param ears: The left-ear and right-ear responses.
    :param analyses: The analysis of the band in each (:func:`_analysed`).
    :param bank: The bands of the analysis, or ``None`` for the broadband
        response.
    :param index: Which band.
    :param fs: Sample rate in Hz.
    :param window: The window, in seconds from the direct sound.
    """
    start, stop = window
    limits = [start] if stop is None else [start, stop]
    if stop is None and any(
        analysis is not None
        and analysis.later is not None
        and ear.sample(start, fs) >= analysis.later.cut
        for ear, analysis in zip(ears, analyses, strict=True)
    ):
        return []
    cuts = _band_cuts(ears, bank, index, analyses)
    return [
        _CutWindow.between(ear, name, of_ear, fs, *limits)
        for ear, name, of_ear in zip(ears, ("left", "right"), cuts, strict=True)
    ]


def _correlation_curve(
    left: NDArray[np.float64],
    right: NDArray[np.float64],
    window: tuple[int, int],
    lags: NDArray[np.int64],
    bank: BandBank | None,
    index: int,
) -> NDArray[np.float64]:
    r"""Equation (B.1) evaluated at every lag of the (B.2) search window.

    The window is cut from the broadband responses before they are filtered
    (ISO 3382-1:2009, A.3.4): both ears are cut to it, and each cut is
    filtered alone. The limits of the integrals of (B.1) are those cuts, and
    the sums run over the whole of what the band filter gives back, the
    numerator at :math:`t + \tau` in the right ear. The energies under the
    root are then those of the two signals the numerator multiplies, which
    is what bounds the function by one at every lag.

    :param left: The left-ear record, its background offset taken off.
    :param right: The right-ear record, of the same length, its background
        offset taken off.
    :param window: First sample of the window and one past its last.
    :param lags: The lags of the search window, in samples.
    :param bank: The bands of the analysis, or ``None`` for the broadband
        response.
    :param index: Which band.
    :return: The correlation function at each lag; NaN throughout for a band
        that met its noise, or that the recording stopped holding, before the
        window opened, and for a closed window the recording did not hold.
    """
    first, last = window
    if first >= last:
        return np.full(lags.size, np.nan)
    cuts = np.stack((left[first:last], right[first:last]))
    left_band, right_band = _filtered(cuts, bank, index)
    energy_left = _decay.sum_of_products(left_band, left_band)
    energy_right = _decay.sum_of_products(right_band, right_band)
    if energy_left <= 0.0 or energy_right <= 0.0:
        msg = (
            f"Band {index} has no energy inside the window, so its "
            "correlation is not defined."
        )
        raise ValueError(msg)

    # p_l(t) p_r(t + tau), summed over the whole of what the filter returned.
    products = np.empty(lags.size, dtype=np.float64)
    length = left_band.size
    for position, lag in enumerate(lags):
        shift = int(lag)
        low = max(0, -shift)
        # A lag as long as the window leaves nothing of the two to multiply.
        high = max(low, min(length, length - shift))
        products[position] = _decay.sum_of_products(
            left_band[low:high], right_band[low + shift : high + shift]
        )
    return np.asarray(products / np.sqrt(energy_left * energy_right))


#: The two ears of a correlation, as the warnings that hold for either name them.
_EITHER_EAR: Final = "'left' or 'right'"

#: How the warning of a correlation that holds another sound ends.
_CORRELATED_WHOLE: Final = (
    f"moves the coefficient by more than {IACC_JND:g}, the just noticeable difference B.4 of "
    "ISO 3382-1:2009 assumes, or is all the window holds. The window is correlated "
    "whole, that sound in it: the record cannot tell whether it belongs to the "
    "response (4.2.2.3)."
)


def _correlates_another_sound(
    ears: tuple[_Response, _Response],
    analyses: tuple[_decay.BandDecay | None, _decay.BandDecay | None],
    bank: BandBank | None,
    index: int,
    fs: float,
    window: tuple[int, int],
    curve: NDArray[np.float64],
    *,
    closed: bool,
) -> bool:
    """Whether a sound that is not the decay moves the coefficient of a window.

    By more than :data:`IACC_JND`, against the window closed where the first of the
    two ears starts to hold it, whatever it adds to the level of the window: a sound
    the two ears do not share moves the coefficient by 0.075 at levels that move an
    ear by 0.3 dB. A window that holds nothing before that point has no coefficient
    to hold it against, and is asked whether the sound moves its level in either ear
    (:meth:`_OtherSound.moves`).

    :param ears: The left-ear and right-ear responses.
    :param analyses: The analysis of the band in each (:func:`_analysed`).
    :param bank: The bands of the analysis, or ``None`` for the broadband response,
        which is not asked.
    :param index: Which band.
    :param fs: Sample rate in Hz.
    :param window: First sample of the window and one past its last.
    :param curve: The correlation function of the band over it.
    :param closed: Whether the window closes; one that runs to the end closes
        before any such sound, and is not asked.
    """
    if not closed:
        return False
    first, closes = window
    asked = (
        _OtherSound.of(ear, fs, bank, index, analysis, closes)
        for ear, analysis in zip(ears, analyses, strict=True)
    )
    sounds = [sound for sound in asked if sound is not None]
    if not sounds:
        return False
    before = min(sound.start for sound in sounds)
    left, right = (ear.centred for ear in ears)
    if not (np.any(left[first:before]) and np.any(right[first:before])):
        return any(sound.moves(*window) for sound in sounds)
    lags = np.arange(curve.size) - curve.size // 2
    alone = _correlation_curve(left, right, (first, before), lags, bank, index)
    moved = abs(float(np.max(np.abs(curve))) - float(np.max(np.abs(alone))))
    return bool(settled(moved) > IACC_JND)


#: The direct-sound window both stage support equations divide by, in
#: seconds from its arrival (ISO 3382-1:2009, Equations (C.1) and (C.2)).
STAGE_DIRECT_WINDOW_S = (0.0, 0.010)

#: Numerator window of the early support, Equation (C.1), in seconds. It
#: starts at 20 ms, not at the 10 ms the direct window ends at: the interval
#: between the two is discarded and the prose of C.2.1 does not say so.
EARLY_SUPPORT_WINDOW_S = (0.020, 0.100)

#: Numerator window of the late support, Equation (C.2), in seconds. Its
#: upper limit is one second, which the prose of C.2.2 also leaves out.
LATE_SUPPORT_WINDOW_S = (0.100, 1.000)

#: Distance from the acoustic centre of the source that C.2.1 and C.2.2 ask
#: the stage support to be measured at, in metres.
STAGE_SUPPORT_DISTANCE_M = 1.0

#: The two heights C.2.3 permits for the source and the microphone together,
#: in metres. They are discrete choices, not the ends of a range.
STAGE_SUPPORT_HEIGHTS_M = (1.0, 1.5)

#: Octave bands C.2.4 averages the stage support over for its single number.
STAGE_SUPPORT_BANDS_HZ = (250.0, 500.0, 1000.0, 2000.0)

#: Positions C.2.3 asks for, and C.2.4 averages over alongside the bands.
STAGE_SUPPORT_POSITIONS = 3

#: Standard deviation C.2.4 estimates for one position in one octave band,
#: in dB.
STAGE_SUPPORT_STANDARD_DEVIATION_DB = 1.0

#: Standard deviation C.2.4 estimates for the frequency- and
#: position-averaged single number, in dB. It is the one above divided by the
#: root of the twelve readings it averages, 1/sqrt(12) = 0.2887, rounded, so
#: it holds for exactly four bands in three positions and for nothing else.
STAGE_SUPPORT_SINGLE_NUMBER_STANDARD_DEVIATION_DB = 0.3


@dataclass(frozen=True)
class StageSupportResult(OwnsArrays):
    r"""Per-band stage support (ISO 3382-1:2009, Annex C).

    ``frequencies`` holds the exact band centre frequencies in Hz, or is
    ``None`` for a broadband measurement. ``early`` is
    :math:`\mathrm{ST}_\mathrm{Early}` in dB (Equation (C.1)) and ``late``
    :math:`\mathrm{ST}_\mathrm{Late}` in dB (Equation (C.2)), both referred to the
    same direct sound. Table C.1 gives their typical ranges as -24 dB to
    -8 dB and -24 dB to -10 dB and prints "Not known" for both
    just-noticeable differences, so this module has none.
    """

    frequencies: NDArray[np.float64] | None
    early: NDArray[np.float64]
    late: NDArray[np.float64]

    def plot(
        self, ax: Axes | None = None, *, language: Language = "en", **kwargs: Any
    ) -> Axes:
        """Plot both supports per band against the Table C.1 ranges.

        Requires matplotlib (the ``[plot]`` extra); returns the
        :class:`~matplotlib.axes.Axes`.

        :param language: The language of the labels: ``"en"`` or ``"es"``.
        """
        from .._i18n import check_language
        from .._plot.room import plot_stage_support

        check_language(language)
        return plot_stage_support(self, ax=ax, language=language, **kwargs)


def _support(energy: float, direct: float, noise: float) -> float:
    """Level of a window over the direct one, in dB, once the noise is out.

    ``-inf`` for a window that holds nothing, as that of a record with no
    noise in it can; NaN where the noise taken from a window, or from the
    direct one, left nothing of it to read.
    """
    if noise > 0.0 and not (energy > 0.0 and direct > 0.0):
        return math.nan
    return _level(energy, direct)


#: The two stage supports, as the warning of a withheld one names them.
_EARLY_SUPPORT = "the early support"
_LATE_SUPPORT = "the late support"


#: How the warning of a support that holds another sound ends.
_SUPPORT_NOT_READ: Final = (
    "would move its level by more than 1 dB. The record cannot tell whether that sound belongs to "
    "the response (ISO 3382-1:2009, 4.2.2.3), and a window cut short would not be the "
    "printed quantity: the window is not read there (NaN)."
)


#: What there is to say of a support window of a band: it closes past what the
#: recording holds of the band (``"unread"``), or it holds a sound beside the decay
#: of the band (``"other"``), and is not read; or it holds a level the record does not
#: show to be a background (``"unsettled"``), and is.
SupportNote = Literal["unread", "other", "unsettled"]


@dataclass(frozen=True)
class _Support:
    """One of the two stage supports, and what there is to say of its bands.

    :ivar window: The limits of its window, in seconds from the direct sound.
    :ivar values: Its value in each band, filled in as the bands are read.
    :ivar noted: The bands of each note.
    :ivar to_its_end: Whether it is asked the level each band ends at
        (:func:`_unsettled_in_a_window`). The late one is. That level says little of
        what a band holds within 0.1 s of the direct sound: of 1800 synthetic
        records it would move an early support in 936 readings of a band, and 806
        of them are within 1 dB of the decay alone.
    """

    window: tuple[float, float]
    values: NDArray[np.float64]
    noted: dict[SupportNote, list[int]]
    to_its_end: bool

    @classmethod
    def over(
        cls, window: tuple[float, float], bands: int, *, to_its_end: bool = False
    ) -> Self:
        """A support of so many bands, none of them read."""
        noted: dict[SupportNote, list[int]] = {
            "unread": [],
            "other": [],
            "unsettled": [],
        }
        return cls(window, np.full(bands, math.nan), noted, to_its_end)

    def ask(
        self,
        response: _Response,
        fs: float,
        bank: BandBank | None,
        index: int,
        analysis: _decay.BandDecay | None,
        sound: _OtherSound | None,
    ) -> None:
        """Note what the window of a band holds beside its decay.

        :param response: The response.
        :param fs: Sample rate in Hz.
        :param bank: The bands of the analysis, or ``None`` for the broadband
            response.
        :param index: Which band.
        :param analysis: The analysis of the band (:func:`_analysed`).
        :param sound: The sound it holds beside its decay (:meth:`_OtherSound.of`).
        """
        opens, closes = (response.sample(limit, fs) for limit in self.window)
        if _unrecorded((response,), bank, index, closes):
            self.noted["unread"].append(index)
            self.values[index] = math.nan
        elif sound is not None and sound.moves(opens, closes):
            self.noted["other"].append(index)
            self.values[index] = math.nan
        elif self.to_its_end and _unsettled_in_a_window(
            response, bank, index, analysis, (opens, closes)
        ):
            self.noted["unsettled"].append(index)

    def warn_unread(self, bank: BandBank | None) -> None:
        """Warn of the bands whose window closes past what the recording holds."""
        _warn_unrecorded("'ir'", bank, self.noted["unread"], self.window[1])

    def warn_held(self, bank: BandBank | None) -> None:
        """Warn of the bands whose window holds what is not shown to be their decay.

        A band not read for another reason holds no level to warn of.
        """
        closes = self.window[1]
        _warn_other_sound("'ir'", bank, self.noted["other"], closes, _SUPPORT_NOT_READ)
        kept = [i for i in self.noted["unsettled"] if not np.isnan(self.values[i])]
        _warn_unsettled_windows("'ir'", bank, kept, closes)


def _support_windows(
    response: _Response, fs: float
) -> tuple[NDArray[np.float64], list[float]]:
    """The windows of the direct sound and of the two supports, one a row.

    On one time axis, from where the direct one opens: 1 ms before the direct
    sound, so that it falls inside whole.

    :param response: The response.
    :param fs: Sample rate in Hz.
    :return: The windows, and how long each is, in seconds.
    """
    opens = response.onset.start
    bounds = [(opens, response.sample(STAGE_DIRECT_WINDOW_S[1], fs))]
    bounds += [
        (response.sample(start, fs), response.sample(stop, fs))
        for start, stop in (EARLY_SUPPORT_WINDOW_S, LATE_SUPPORT_WINDOW_S)
    ]
    windows = np.zeros((len(bounds), bounds[-1][1] - opens), dtype=np.float64)
    for row, (first, last) in enumerate(bounds):
        windows[row, first - opens : last - opens] = response.centred[first:last]
    return windows, [(last - first) / fs for first, last in bounds]


def _support_cuts(
    response: _Response, cuts: WindowCuts | None, fs: float
) -> dict[str, list[_CutWindow]]:
    """The windows each stage support of a band is read from.

    Each is read from its own window and from that of the direct sound, whose
    energy it is referred to.

    :param response: The response.
    :param cuts: The cuts of the band (:func:`_band_cuts`).
    :param fs: Sample rate in Hz.
    """
    direct, early, late = (
        _CutWindow.between(response, "ir", cuts, fs, *limits)
        for limits in (
            STAGE_DIRECT_WINDOW_S,
            EARLY_SUPPORT_WINDOW_S,
            LATE_SUPPORT_WINDOW_S,
        )
    )
    return {_EARLY_SUPPORT: [direct, early], _LATE_SUPPORT: [direct, late]}


def stage_support(
    ir: Signal | NumericArrayLike,
    fs: float | None = None,
    *,
    limits: tuple[float, float] | None = (250.0, 2000.0),
    fraction: int | np.integer[Any] = 1,
    onset_time_s: float | None = None,
) -> StageSupportResult:
    r"""Early and late stage support of a platform response, per band.

    ISO 3382-1:2009, Equations (C.1) and (C.2), the reflected energy a
    musician hears from the platform against the direct sound of their own
    instrument:

    .. math::

       \mathrm{ST}_\mathrm{Early} = 10 \lg
           \frac{\int_{0.020}^{0.100} p^2(t)\ \mathrm{d}t}
                {\int_{0}^{0.010} p^2(t)\ \mathrm{d}t}\ \mathrm{dB},
       \qquad
       \mathrm{ST}_\mathrm{Late} = 10 \lg
           \frac{\int_{0.100}^{1.000} p^2(t)\ \mathrm{d}t}
                {\int_{0}^{0.010} p^2(t)\ \mathrm{d}t}\ \mathrm{dB}

    Both are measured with the source and the microphone 1.0 m apart on the
    platform, at the same height, with nothing reflecting within 2 m
    (C.2.1 and C.2.3). Because they share a denominator, their difference is
    a property of the hall alone and does not depend on how loud the direct
    sound was.

    **Two limits are in the equations and not in the prose.** C.2.1
    describes the early support as "the reflected energy within the first
    0,1 s", but (C.1) starts at 20 ms, discarding the 10 ms to 20 ms
    interval; C.2.2 describes the late support as "the reflected energy
    after the first 0,1 s" with no upper bound, but (C.2) stops at one
    second, which matters in any hall whose reverberation time is longer
    than that. The equations govern, and ``docs/ERRATA.md`` records the rest.

    **Each window is cut before it is filtered** (A.3.4). The direct window
    is 10 ms long, and an octave filter at 250 Hz rings for longer than
    that: laid over a filtered response, the window loses part of the direct
    sound to the gap after it and the early window gains it, which raises
    both supports. Here the three windows are cut from the broadband
    response, timed from its direct sound as it is found or given as
    ``onset_time_s``, each is filtered alone, and the whole of what the
    filter gives back is integrated. The direct window opens 1 ms before the
    direct sound, so that it falls inside whole.

    Each cut puts a step into every band, and in a band that holds little
    beside the rest of the response it is most of what the filter delivers. A
    support is NaN where the cuts of its own window or of the direct one
    deliver more than half of what the band holds of the response, as
    :func:`phonometry.room.room_parameters` withholds its readings. Under that
    level it is given and can be decibels off: a response of T = 1.8 s
    low-passed at 1 kHz reads an early support of 4.4 dB in the 2 kHz octave,
    8.5 dB before the filter.

    The withholding takes some values that lie near those of another analysis.
    In the 63 Hz one-third-octave band of two positions of a chapel, 12.90 m and
    6.85 m from the source, the window from 20 ms to 100 ms, filtered alone, holds
    1.02 and 1.33 times what the band holds of the whole response, and its cuts
    0.63 and 0.61 times: ST_Early is NaN in both, where it would read 12.71 dB and
    9.99 dB. The sheet published with the recordings prints 14.04 dB and 10.48 dB,
    and it too cuts its windows before it filters them: over the 1104
    one-third-octave rows of the 46 positions the two readings lie a median 0.26 dB
    apart. C.2 defines the support in octaves from 250 Hz to 2 kHz at 1 m; these are
    one-third octaves at 12.90 m and 6.85 m.

    **The noise of each window is taken out**, as it is out of the early
    window of the clarity: where a band meets its background noise inside
    the record, the noise power of that band times the length of the window
    is subtracted from the energy of each of the three. The late window is
    0.9 s long and holds the most: with the noise 50 dB under the direct
    sound of a platform response, ST_Late reads 0.8 dB to 1.0 dB high in the
    250 Hz to 2 kHz octaves with the noise left in, and within 0.02 dB in
    the mean of 12 records from 500 Hz with it out. A band whose decay is
    not seen to meet the noise keeps it: the 250 Hz octave of 8 of those 12
    records, 0.6 dB high in the mean. A window left with nothing is NaN.

    **The windows are closed, and hold what the record holds.** The record
    cannot tell whether a sound that comes in after the decay belongs to the
    response (4.2.2.3), and a window cut short before it would not be the printed
    quantity. So a support is NaN, with a warning, where the band holds inside its
    window a sound that is not shown to be its decay, and that sound moves the level
    of the window by more than 1 dB. The band holds it from the sample its record is
    cut at, where :func:`phonometry.room.room_parameters` reads the band as the
    record cut before a later sound; and in a record that ends over the background
    it held before its direct sound, in a band whose decay met a background 10 dB or
    more under the level the band ends at, from the end of the lowest stretch of the
    band, a tenth of the record long. What the band held just before is taken for
    its background there. A decay of T = 0.4 s with a sound under 400 Hz held from
    0.8 s after its direct sound on would read ST_Late 7 dB to 17 dB high in the
    125 Hz, 250 Hz and 500 Hz octaves, and reads none there; its 1 kHz octave, and
    the early support of every octave, are read.

    **A band that shows no decay to fit** cannot say where such a sound starts, and a
    low sound louder than the decay leaves none to fit. Its late support is given
    whole, with a warning, where the record ends over the background it held before
    its direct sound and the level the band ends at, over the length of the window,
    would move it by more than 1 dB. That level can be the response still decaying or
    a louder background as well. A decay of the same T, with such a sound 6 dB over
    its first 50 ms instead of 10 dB under them, reads ST_Late 11.3 dB, 12.0 dB and
    3.9 dB in the three octaves, for about -20 dB.

    Not every other sound is told. Nothing is said, and the sound is in the support:
    in a record that goes back to its background after it, for a band read up to where
    it met that background; in a record that ends less than 10 dB over the background
    it held before its direct sound, a comparison made on the broadband response,
    though the sound stands higher in its own band, or that holds nothing before it,
    unless the band is read as a cut record; in the early support of a band that shows
    no decay to fit; and in a band whose decay line met no level that was taken off
    it. A sound that comes in before the decay of a band has met a background can be
    taken for that background and off the whole window: with a sound under 400 Hz from
    0.4 s on, 20 dB down a decay of T = 1.2 s, the late support of the 125 Hz octave
    reads -20.8 dB for -11.8 dB, or is NaN with nothing said. The broadband
    response is asked only the level it ends at.

    :param ir: Impulse response measured on the platform (1D), 1.0 m from
        the acoustic centre of an omnidirectional source.
        An :class:`~phonometry.room.ImpulseResponseResult` that carries its
        reference is read band by band only as far as its recording holds what
        the reference played in that band (ISO 18233:2006, B.2 and B.5); an
        array is read as any measured response.
    :param fs: Sample rate in Hz. Required for a bare array; a
        :class:`~phonometry.io.Signal` brings its own.
    :param limits: ``(f_min, f_max)`` band-centre limits in Hz; default the
        250 Hz to 2 kHz octave bands C.2.4 averages over. ``None`` measures
        the broadband response.
    :param fraction: Bandwidth fraction (1 = octave, 3 = one-third octave).
        C.2.4 asks for octave bands.
    :param onset_time_s: Start of the direct sound, in seconds from the first
        sample of ``ir``. ``None`` finds it: the first sample of the
        squared broadband response within 20 dB of its maximum.
    :return: A :class:`StageSupportResult` with one entry per band, NaN for a
        support that is not read.
    :raises ValueError: If the response is not one-dimensional or is silent,
        if a band has no energy, if the response is shorter than the one
        second Equation (C.2) integrates to, or if ``onset_time_s`` falls
        outside the record.
    :raises TypeError: if ``onset_time_s`` is not a single number.
    :warns AuditoriumWarning: when the start of the direct sound was searched
        for and the maximum of the response is less than 35 dB above the
        noise before it, so that the start, which the 10 ms, 20 ms and 100 ms
        are counted from, cannot be told from the background; when the response
        holds no background before its direct sound and an offset was taken off
        it that would move a band by more than 0.5 dB; when the
        response ends under the background its decay met, faded out or gated,
        so that its noise is read where it is read to end
        (ISO 3382-1:2009, 4.2.2.3); when the 100 ms or the 1 s window runs
        past the lag up to which the recording the response was deconvolved
        from holds what its reference played in a band, which leaves that
        support unread (NaN) there (ISO 18233:2006, B.2); when digital silence
        follows a record that ends over its background, and a band keeps a sound
        it rises to or the level its decay line met (ISO 3382-1:2009, 4.2.2.3),
        each said of the lowest such band; when a support of a
        band is withheld (NaN) because the cuts of its windows deliver more than
        half of what the band holds of the response (A.3.4), said of the lowest
        such band; when a support is not read (NaN) in the bands that hold
        inside its window a sound that is not the decay of the response, said once a
        support, of every such band; and when the late support is read whole in
        bands that show no decay to fit, in a record that ends over its background,
        and the level they end at would move it by more than 1 dB, said once, of
        every such band.
    """
    # Every advisory waits for the result: a refusal reached after one is
    # still what the caller meets under -W error.
    with advisories_held():
        fs = resolve_fs(ir, fs, name="ir")
        response = _response(ir, fs, onset_time_s)
        bank = _bands(fs, limits, fraction)
        # The first window the record cannot hold is the one the refusal names.
        _refuse_short(response, fs, EARLY_SUPPORT_WINDOW_S[1])
        _refuse_short(response, fs, LATE_SUPPORT_WINDOW_S[1])
        windows, spans = _support_windows(response, fs)
        early = _Support.over(EARLY_SUPPORT_WINDOW_S, _n_bands(bank))
        late = _Support.over(LATE_SUPPORT_WINDOW_S, _n_bands(bank), to_its_end=True)
        cut: list[_CutBand] = []
        silence = BandsBeforeSilence()
        supports = {_EARLY_SUPPORT: early, _LATE_SUPPORT: late}
        for index in range(_n_bands(bank)):
            filtered = _filtered(windows, bank, index)
            direct = _energy(filtered[0], fs)
            if _decay.holds_no_energy(direct):
                msg = f"Band {index} of 'ir' has no energy."
                raise ValueError(msg)
            analysis = _analysed(response, bank, index)
            noise = _noise_power(response, analysis)
            energies = [
                _energy(filtered[row], fs) - noise * spans[row] for row in range(3)
            ]
            closes = response.sample(LATE_SUPPORT_WINDOW_S[1], fs)
            sound = _OtherSound.of(response, fs, bank, index, analysis, closes)
            for support, energy in zip((early, late), energies[1:], strict=True):
                support.values[index] = _support(energy, energies[0], noise)
                support.ask(response, fs, bank, index, analysis, sound)
            (cuts,) = _band_cuts((response,), bank, index, (analysis,))
            bounds = _support_cuts(response, cuts, fs)
            for reading in _withheld(cut, index, bounds):
                supports[reading].values[index] = math.nan
            _note_silence(
                silence, bank, index, {"ir": analysis}, LATE_SUPPORT_WINDOW_S[1]
            )

        _warn_onset(response, "ir")
        _warn_offset(response, "ir", bank, fs)
        for support in (late, early):
            support.warn_unread(bank)
        for support in (early, late):
            support.warn_held(bank)
        _warn_before_silence(silence)
        _warn_window_cuts(bank, cut)
        _warn_edited_end(response, "ir")
        return StageSupportResult(
            frequencies=_frequencies(bank), early=early.values, late=late.values
        )


#: Maximum deviation of source directivity in dB, by octave band centre in
#: Hz (ISO 3382-1:2009, Table 1). The table prints six bands and no more, so
#: a 63 Hz or 8 kHz survey has no printed limit to be held to.
MAX_SOURCE_DIRECTIVITY_DEVIATION_DB = MappingProxyType(
    {
        125.0: 1.0,
        250.0: 1.0,
        500.0: 1.0,
        1000.0: 3.0,
        2000.0: 5.0,
        4000.0: 6.0,
    }
)

#: Arc each gliding average of 4.2.1 covers, in degrees.
DIRECTIVITY_ARC_DEG = 30.0

#: Angular step 4.2.1 asks for when a turntable is not available, in
#: degrees. Unlike the 12.5 of the note under Equation (A.4), it divides a
#: full turn exactly, into 72.
DIRECTIVITY_STEP_DEG = 5.0

#: Shortest source-to-microphone distance 4.2.1 allows during a directivity
#: survey, in metres.
DIRECTIVITY_SURVEY_DISTANCE_M = 1.5

#: Fewest bearings a gliding arc can be averaged over and still be an
#: average of more than one reading.
_MINIMUM_ARC_BEARINGS = 2

#: The octave pairs A.5 offers as a more concise presentation, each averaged
#: arithmetically, in Hz.
OCTAVE_PAIRS_HZ = MappingProxyType(
    {
        "low": (125.0, 250.0),
        "mid": (500.0, 1000.0),
        "high": (2000.0, 4000.0),
    }
)

#: The six one-third-octave bands Clause 9.1 offers as the alternative route
#: to a single-number reverberation time, in Hz.
MID_FREQUENCY_THIRD_OCTAVES_HZ = (400.0, 500.0, 630.0, 800.0, 1000.0, 1250.0)

#: The two octave bands Clause 9.1 averages for T30,mid, in Hz.
MID_FREQUENCY_OCTAVES_HZ = (500.0, 1000.0)

#: The information Clause 9.2 says a test report shall include, in the order
#: it lists them, a) to o). Clause 9 is normative, unlike every annex this
#: module otherwise implements, and this is the only "shall" in it that
#: concerns what is written down rather than what is measured.
TEST_REPORT_ITEMS = (
    "a statement that the measurements were made in conformity with ISO 3382-1",
    "name and place of the room tested",
    "sketch plan of the room, with an indication of the scale",
    "volume of the room, with an explanation of how it is defined if the "
    "room is not completely enclosed",
    "for rooms for speech and music, the number and type of seats, their "
    "upholstery and covering, and which parts of the seat are covered",
    "a description of the shape and material of the walls and the ceiling",
    "state or states of occupancy during measurements, and the number of occupants",
    "condition of any variable equipment, such as curtains, public-address "
    "or electronic reverberation enhancement systems",
    "for theatres, whether the safety curtain or decorative curtains were up or down",
    "description, where appropriate, of the stage furnishing, including any "
    "concert enclosure",
    "temperature and relative humidity in the room during the measurement",
    "description of measuring apparatus, source and microphones, and "
    "whether tape recorders were employed",
    "description of the sound signal used",
    "coverage chosen, including the source and microphone positions and "
    "their heights, preferably shown on a plan",
    "date of measurement and name of the measuring organization",
)


@dataclass(frozen=True)
class AuditoriumQuantity(RichDisplay):
    """One row of ISO 3382-1:2009, Table A.1.

    ``symbol`` is the quantity as the table prints it, ``aspect`` the
    subjective listener aspect it is grouped under, and
    ``averaging_bands_hz`` the octave bands its single number is the average
    over, which is **not** the same set for every row: five quantities
    average two bands and two average four.

    ``just_noticeable_difference`` is ``None`` for the late lateral sound
    level, whose JND the table prints as "Not known"; it is a fraction
    rather than an absolute difference when ``relative_jnd`` is True, which
    is only the early decay time's "Rel. 5 %". ``energy_averaged`` is True
    only for the late lateral level, which footnote a sends to
    Equation (A.17) while every other row is averaged arithmetically.

    ``typical_range`` is the pair the table prints, and footnote b conditions
    it: frequency-averaged values at single positions in unoccupied concert
    and multi-purpose halls up to 25 000 m³. It is not a range for one band,
    for an occupied hall, or for a spatial average.

    :ivar symbol: One of ``"G"``, ``"EDT"``, ``"C80"``, ``"D50"``, ``"Ts"``, ``"J_LF"``
        or ``"L_J"``.
    """

    #: The difference is in the unit of the quantity, decibels for some, seconds or a ratio for others.
    _display_units: ClassVar[Mapping[str, str]] = MappingProxyType(
        {"just_noticeable_difference": ""}
    )

    symbol: RowSymbol
    aspect: str
    averaging_bands_hz: tuple[float, ...]
    just_noticeable_difference: float | None
    _: KW_ONLY
    relative_jnd: bool
    typical_range: tuple[float, float]
    energy_averaged: bool
    unit: str


#: The one listener aspect of Table A.1 that spans more than one quantity:
#: clarity is judged by C80, by D50 and by the centre time together, so the
#: three rows carry the same aspect and the table cannot be keyed by it.
_CLARITY_ASPECT = "Perceived clarity of sound"

#: ISO 3382-1:2009, Table A.1, keyed by the symbol the standard prints.
#: Five listener aspects and seven quantities: "Perceived clarity of sound"
#: carries three of them, and the early lateral energy fraction is one row
#: with two alternative symbols.
TABLE_A1: Mapping[RowSymbol, AuditoriumQuantity] = MappingProxyType(
    {
        "G": AuditoriumQuantity(
            symbol="G",
            aspect="Subjective level of sound",
            averaging_bands_hz=(500.0, 1000.0),
            just_noticeable_difference=1.0,
            relative_jnd=False,
            typical_range=(-2.0, 10.0),
            energy_averaged=False,
            unit="dB",
        ),
        "EDT": AuditoriumQuantity(
            symbol="EDT",
            aspect="Perceived reverberance",
            averaging_bands_hz=(500.0, 1000.0),
            just_noticeable_difference=0.05,
            relative_jnd=True,
            typical_range=(1.0, 3.0),
            energy_averaged=False,
            unit="s",
        ),
        "C80": AuditoriumQuantity(
            symbol="C80",
            aspect=_CLARITY_ASPECT,
            averaging_bands_hz=(500.0, 1000.0),
            just_noticeable_difference=1.0,
            relative_jnd=False,
            typical_range=(-5.0, 5.0),
            energy_averaged=False,
            unit="dB",
        ),
        "D50": AuditoriumQuantity(
            symbol="D50",
            aspect=_CLARITY_ASPECT,
            averaging_bands_hz=(500.0, 1000.0),
            just_noticeable_difference=0.05,
            relative_jnd=False,
            typical_range=(0.3, 0.7),
            energy_averaged=False,
            unit="",
        ),
        "Ts": AuditoriumQuantity(
            symbol="Ts",
            aspect=_CLARITY_ASPECT,
            averaging_bands_hz=(500.0, 1000.0),
            just_noticeable_difference=0.010,
            relative_jnd=False,
            typical_range=(0.060, 0.260),
            energy_averaged=False,
            unit="s",
        ),
        "J_LF": AuditoriumQuantity(
            symbol="J_LF",
            aspect="Apparent source width (ASW)",
            averaging_bands_hz=(125.0, 250.0, 500.0, 1000.0),
            just_noticeable_difference=0.05,
            relative_jnd=False,
            typical_range=(0.05, 0.35),
            energy_averaged=False,
            unit="",
        ),
        "L_J": AuditoriumQuantity(
            symbol="L_J",
            aspect="Listener envelopment (LEV)",
            averaging_bands_hz=(125.0, 250.0, 500.0, 1000.0),
            just_noticeable_difference=None,
            relative_jnd=False,
            typical_range=(-14.0, 1.0),
            energy_averaged=True,
            unit="dB",
        ),
    }
)


#: The row of Table A.1 each symbol is read from. "Early lateral energy
#: fraction, J_LF or J_LFC" is one row, with one band set, one
#: just-noticeable difference and one typical range, so the cosine-weighted
#: variant of Equation (A.15) is looked up through the row of Equation (A.14)
#: rather than being given an eighth row of its own.
_TABLE_A1_ROW: Mapping[Symbol, RowSymbol] = MappingProxyType(
    {
        "G": "G",
        "EDT": "EDT",
        "C80": "C80",
        "D50": "D50",
        "Ts": "Ts",
        "J_LF": "J_LF",
        "J_LFC": "J_LF",
        "L_J": "L_J",
    }
)


def _band_positions(
    frequency: NumericArrayLike, wanted: tuple[float, ...], name: str
) -> list[int]:
    """Where the named nominal bands sit on a measured band axis."""
    centres = real_array(frequency, name)
    if centres.ndim != 1 or centres.size == 0:
        msg = f"'{name}' must be a non-empty one-dimensional band axis in Hz."
        raise ValueError(msg)
    if not np.all(np.isfinite(centres)):
        # A NaN defeats both halves of the lookup below: np.min returns NaN,
        # so the "does not carry the band" comparison is False, and np.argmin
        # then hands back its own index for every band asked for. What comes
        # out is a real reading from an arbitrary band, which is worse than
        # an error because it looks right.
        msg = f"'{name}' must be a band axis of finite centre frequencies in Hz."
        raise ValueError(msg)
    found = []
    for band in wanted:
        distance = np.abs(centres - band)
        if float(np.min(distance)) > 0.06 * band:
            missing = ", ".join(f"{value:g}" for value in wanted)
            msg = (
                f"The result does not carry the {band:g} Hz band; this "
                f"average is printed over {missing} Hz and cannot be taken "
                "over anything else."
            )
            raise ValueError(msg)
        found.append(int(np.argmin(distance)))
    return found


def single_number_average(
    symbol: Symbol, values: NumericArrayLike, *, frequencies: NumericArrayLike
) -> float:
    r"""The Table A.1 single number of one auditorium quantity.

    Footnote a of ISO 3382-1:2009, Table A.1 makes this the arithmetical
    average over the octave bands the table names for that quantity, with
    one exception: the late lateral sound level, which
    :func:`late_lateral_average` energy-averages through Equation (A.17).
    A.5 asks for the index "m" to be applied to the symbol of the result.

    The band set is per quantity and is not always the mid pair. The sound
    strength, early decay time, clarity, definition and centre time average
    the 500 Hz and 1 kHz octaves; the lateral quantities average 125 Hz to
    1 kHz, four bands. A.5 prints both cases as examples for exactly that
    reason, :math:`G_\mathrm{m}` over two bands and :math:`J_\mathrm{LFm}` over
    four, and an accessor that hard-codes the mid pair is wrong for half the
    table.

    :param symbol: The quantity, as :data:`TABLE_A1` keys it. ``"J_LFC"``
        is taken too: Table A.1 prints the early lateral energy fraction as
        one row, "J_LF or J_LFC", so both weightings of
        :func:`early_lateral_energy_fraction` share its four bands, its
        just-noticeable difference and its typical range. One of ``"G"``, ``"EDT"``,
        ``"C80"``, ``"D50"``, ``"Ts"``, ``"J_LF"``, ``"J_LFC"`` or ``"L_J"``.
    :param values: Its per-band values, one per entry of ``frequencies``.
    :param frequencies: The band centre frequencies in Hz, as a result carries
        them.
    :return: The single number, in the quantity's own unit.
    :raises ValueError: If the symbol is not one Table A.1 prints, if the two
        arrays disagree in length, or if the band axis does not carry every
        band the quantity averages.
    :raises TypeError: if ``symbol`` is not a text, or ``frequencies`` or ``values``
        holds a text or a value that is not a real number.
    """
    require_choice(
        symbol, "symbol", ("G", "EDT", "C80", "D50", "Ts", "J_LF", "J_LFC", "L_J")
    )
    quantity = _table_a1_row(symbol)
    readings = real_array(values, "values")
    centres = real_array(frequencies, "frequencies")
    if readings.shape != centres.shape:
        msg = (
            f"'values' has {readings.size} entries and 'frequencies' has "
            f"{centres.size}; they are the two axes of one result."
        )
        raise ValueError(msg)
    picked = _band_positions(centres, quantity.averaging_bands_hz, "frequencies")
    if quantity.energy_averaged:
        return late_lateral_average(readings[picked])
    return float(np.mean(readings[picked]))


def octave_pair_averages(
    values: NumericArrayLike, *, frequencies: NumericArrayLike
) -> dict[str, float]:
    """The low, mid and high pair averages of ISO 3382-1:2009, A.5.

    A more concise presentation than a full band table: the 125 Hz and
    250 Hz results averaged into a low-frequency one, 500 Hz and 1 kHz into
    a mid-frequency one, and 2 kHz and 4 kHz into a high-frequency one, all
    arithmetically.

    This is a different product from the single number of
    :func:`single_number_average`, and the two must not be confused. They
    coincide for the five quantities Table A.1 averages over 500 Hz and
    1 kHz, and they do not for the lateral ones, whose single number spans
    four bands. A.5 also warns that lateral energy fractions in the 4 kHz
    octave are not usually thought to be subjectively important, so the high
    pair means little for them.

    :param values: Per-band values, one per entry of ``frequencies``.
    :param frequencies: The band centre frequencies in Hz.
    :return: ``{"low": ..., "mid": ..., "high": ...}`` in the values' unit.
    :raises ValueError: If the two arrays disagree in length, or if the band
        axis does not carry all six octaves from 125 Hz to 4 kHz.
    :raises TypeError: if ``frequencies`` or ``values`` holds a text or a value that is
        not a real number.
    """
    readings = real_array(values, "values")
    centres = real_array(frequencies, "frequencies")
    if readings.shape != centres.shape:
        msg = (
            f"'values' has {readings.size} entries and 'frequencies' has "
            f"{centres.size}; they are the two axes of one result."
        )
        raise ValueError(msg)
    return {
        label: float(np.mean(readings[_band_positions(centres, pair, "frequencies")]))
        for label, pair in OCTAVE_PAIRS_HZ.items()
    }


@dataclass(frozen=True)
class PerceptibleDifference(OwnsArrays):
    """Two values of a quantity against its just-noticeable difference (Table A.1).

    The comparison is absolute for every quantity but the early decay time,
    whose JND the table prints as "Rel. 5 %", a fraction of the value rather
    than a difference in seconds. The JND and the answer are read from the
    symbol and the two values, so they are not fields: a record cannot be
    built against another JND.

    :ivar symbol: The quantity, as :data:`TABLE_A1` keys it, or ``"J_LFC"``. One of
        ``"G"``, ``"EDT"``, ``"C80"``, ``"D50"``, ``"Ts"``, ``"J_LF"``, ``"J_LFC"`` or
        ``"L_J"``.
    :ivar first: One value, in the quantity's unit.
    :ivar second: The other, of the same shape.
    """

    symbol: Symbol
    first: NDArray[np.float64]
    second: NDArray[np.float64]

    def __post_init__(self) -> None:
        """Reject a quantity Table A.1 gives no JND for, or values that do not pair.

        :raises ValueError: If the symbol is not one Table A.1 prints, if the
            table prints no just-noticeable difference for it, or if the two
            values do not have the same shape.
        :raises TypeError: if ``symbol`` is not a text, or ``first`` or ``second`` holds
            a text or a value that is not a real number.
        """
        quantity = _table_a1_row(self.symbol)
        if quantity.just_noticeable_difference is None:
            msg = (
                f"ISO 3382-1:2009, Table A.1 prints the just-noticeable "
                f"difference of {quantity.symbol} as 'Not known', so two values "
                "of it cannot be compared against one."
            )
            raise ValueError(msg)
        first = real_array(self.first, "first")
        second = real_array(self.second, "second")
        if first.shape != second.shape:
            msg = "'first' and 'second' must have the same shape."
            raise ValueError(msg)
        object.__setattr__(self, "first", read_only(first))
        object.__setattr__(self, "second", read_only(second))

    @property
    def just_noticeable_difference(self) -> float:
        """The JND Table A.1 prints, a fraction of the value when it is relative."""
        jnd = _table_a1_row(self.symbol).just_noticeable_difference
        return float(jnd) if jnd is not None else math.nan

    @property
    def relative(self) -> bool:
        """Whether the JND is a fraction of the value (only EDT, "Rel. 5 %")."""
        return _table_a1_row(self.symbol).relative_jnd

    @property
    def different(self) -> bool:
        """Whether the two differ by at least the JND, everywhere they are given.

        A listener could then be expected to hear it. A relative JND is a
        fraction of the mean of the two, the reading that does not depend on
        which one is called the reference. Judged settled: 1.95 and 2.05 s
        differ by the 0.1 s of a JND in decimal whichever side of it the
        subtraction lands.
        """
        a = np.asarray(self.first, dtype=np.float64)
        b = np.asarray(self.second, dtype=np.float64)
        limit = self.just_noticeable_difference
        if self.relative:
            reference = 0.5 * np.abs(a + b)
            return bool(np.all(settled(np.abs(a - b) - limit * reference) >= 0.0))
        return bool(np.all(settled(np.abs(a - b)) >= limit))

    def __bool__(self) -> bool:
        """Refuse to stand in for the answer it carries.

        :raises TypeError: Always; the answer is :attr:`different`.
        """
        msg = "a PerceptibleDifference has no truth value; read its '.different'"
        raise TypeError(msg)


def assess_perceptible_difference(
    symbol: Symbol, first: NumericArrayLike, second: NumericArrayLike
) -> PerceptibleDifference:
    """Would a listener hear the difference between two values? (Table A.1).

    The late lateral sound level has no JND at all, printed as "Not known",
    and this function refuses to invent one.

    :param symbol: The quantity, as :data:`TABLE_A1` keys it. ``"J_LFC"``
        is taken too: Table A.1 prints the early lateral energy fraction as
        one row, "J_LF or J_LFC", so both weightings of
        :func:`early_lateral_energy_fraction` share its four bands, its
        just-noticeable difference and its typical range. One of ``"G"``, ``"EDT"``,
        ``"C80"``, ``"D50"``, ``"Ts"``, ``"J_LF"``, ``"J_LFC"`` or ``"L_J"``.
    :param first: One value, in the quantity's unit.
    :param second: The other, of the same shape.
    :return: The answer, as a :class:`PerceptibleDifference`; its
        :attr:`~PerceptibleDifference.different` is true when the two differ by
        at least the just-noticeable difference.
    :raises ValueError: If the symbol is not one Table A.1 prints, if the
        table prints no just-noticeable difference for it, or if the two
        values do not have the same shape.
    :raises TypeError: if ``symbol`` is not a text, or ``first`` or ``second`` holds a
        text or a value that is not a real number.
    """
    require_choice(
        symbol, "symbol", ("G", "EDT", "C80", "D50", "Ts", "J_LF", "J_LFC", "L_J")
    )
    return PerceptibleDifference(
        symbol,
        real_array(first, "first"),
        real_array(second, "second"),
    )


def _table_a1_row(symbol: Symbol) -> AuditoriumQuantity:
    """One row of Table A.1, by either symbol the standard prints for it."""
    return TABLE_A1[
        _TABLE_A1_ROW[require_choice(symbol, "symbol", tuple(_TABLE_A1_ROW))]
    ]


@overload
def min_receiver_positions[S: RealScalar](seats: S) -> float: ...


@overload
def min_receiver_positions[V: RealValues](seats: V) -> NDArray[np.float64]: ...


@overload
def min_receiver_positions[A: NumericArrayLike](
    seats: A,
) -> float | NDArray[np.float64]: ...


def min_receiver_positions(seats: NumericArrayLike) -> float | NDArray[np.float64]:
    r"""Fewest microphone positions a hall of a given size wants (Table A.2).

    ISO 3382-1:2009, Table A.2 prints three pairs, 500 seats to 6 positions,
    1 000 to 8 and 2 000 to 10. They lie exactly on a straight line in the
    logarithm of the seat count, two positions per doubling:

    .. math::

       N_\mathrm{min} = 6 + 2 \lg_2 (S / 500)

    which reproduces all three printed integers to the last bit. A.4 caps
    what that line may be used for: it asks for "a minimum of between 6 and
    10 representative microphone positions", so the result is clamped to the
    range the table covers, and this function will not extrapolate a
    5 000-seat arena to thirteen positions on the strength of three rows.

    A.4 also says the positions are to be evenly distributed over all
    audience seating areas, and that a hall broken into separate areas such
    as balconies and under-balcony areas will need more than this.

    :param seats: The number of seats in the hall.
    :return: The minimum number of positions, not rounded, clamped to the 6 to 10 the
        table and A.4 between them authorise; a ``float`` for a number; an array for a
        sequence or an array, a zero-dimensional one included.
    :raises ValueError: If a seat count is not a positive, finite number.
    :raises TypeError: if ``seats`` holds a text or a value that is not a real number.
    """
    count = real_array(seats, "seats")
    if not np.all(np.isfinite(count)) or np.any(count <= 0.0):
        msg = "'seats' must be a positive, finite number of seats."
        raise ValueError(msg)
    line = 6.0 + 2.0 * np.log2(count / 500.0)
    positions = np.asarray(np.clip(line, 6.0, 10.0), dtype=np.float64)
    return as_float_or_array(positions, like=(seats,))


def gliding_directivity_deviation(levels: NumericArrayLike) -> NDArray[np.float64]:
    """Deviation of each gliding arc from the whole-turn reference (4.2.1).

    ISO 3382-1:2009, 4.2.1 qualifies a source by averaging its free-field
    output over "gliding" 30 degree arcs and comparing each of them with the
    reference, which is "a 360 degree energetic average in the measurement
    plane". Where no turntable is available it asks for measurements every
    5 degrees, and for gliding averages "each covering six neighbouring
    points", which is 30 degrees of a 72-point survey.

    Both averages here are energetic, which is what the printed word makes
    of the reference and what the arcs must therefore be for the comparison
    to mean anything. The standard does not say so of the arcs, and it does
    not say whether the six points of a window lead, trail or straddle their
    arc either; the window here starts at each measured bearing and runs
    forwards, and it wraps, so a survey of ``N`` bearings gives ``N``
    deviations.

    :param levels: Sound pressure levels around the source, in dB, one per
        bearing, evenly spaced over a full turn.
    :return: One deviation per bearing, in dB, of the arc that starts there
        against the whole-turn reference.
    :raises ValueError: If the bearings do not divide the arc a whole number
        of times, or there are too few of them to make one.
    :raises TypeError: if ``levels`` holds a text or a value that is not a real number.
    """
    values = require_finite_array(levels, "levels")
    bearings = values.size
    step = 360.0 / bearings
    span = DIRECTIVITY_ARC_DEG / step
    if not float(span).is_integer() or span < _MINIMUM_ARC_BEARINGS:
        msg = (
            f"{bearings} bearings put {step:g} degrees between them, and "
            f"the {DIRECTIVITY_ARC_DEG:g} degree arc of ISO 3382-1:2009, "
            "4.2.1 has to be a whole number of them; the clause's own "
            f"survey uses {round(360.0 / DIRECTIVITY_STEP_DEG)}."
        )
        raise ValueError(msg)
    energies = 10.0 ** (values / 10.0)
    window = int(span)
    wrapped = np.concatenate([energies, energies[: window - 1]])
    arcs = np.convolve(wrapped, np.ones(window) / window, mode="valid")
    return np.asarray(10.0 * np.log10(arcs / float(np.mean(energies))))


def source_directivity_limit(center: float) -> float:
    """The Table 1 limit for one octave band, in dB.

    :param center: Nominal octave band centre frequency in Hz.
    :return: The maximum deviation from omnidirectionality the table prints.
    :raises ValueError: If Table 1 has no row for that band. It prints six,
        125 Hz to 4 kHz, and a survey in the 63 Hz or 8 kHz octave has no
        printed limit to be held to rather than the nearest one.
    :raises TypeError: if ``center`` is not a single number.
    """
    require_scalar(center, "center")
    if center not in MAX_SOURCE_DIRECTIVITY_DEVIATION_DB:
        printed = ", ".join(
            f"{band:g}" for band in sorted(MAX_SOURCE_DIRECTIVITY_DEVIATION_DB)
        )
        msg = (
            f"ISO 3382-1:2009, Table 1 prints a directivity limit for the "
            f"{printed} Hz octave bands and no others; got {center!r} Hz."
        )
        raise ValueError(msg)
    return MAX_SOURCE_DIRECTIVITY_DEVIATION_DB[center]
