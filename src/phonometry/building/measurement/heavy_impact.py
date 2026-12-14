#  Copyright (c) 2026. Jose Manuel Requena Plens
r"""Heavy and soft impact sources: rubber ball, bang machine (ISO 16283-2:2020
Annex A, ISO 10140-5:2021 Annex F, JIS A 1418-2:2019, ISO 717-2:2020 Annex D).

The ISO tapping machine is a *light* impact source: five 500 g hammers dropped
from 40 mm produce a short, hard, quasi-stationary excitation whose spectrum
peaks well above 100 Hz. Real heavy impacts in a dwelling, a child jumping off
a chair or an adult walking barefoot, are slow, soft and low-frequency, and the
tapping machine says almost nothing about them. The **standard heavy impact
sources** were introduced for exactly that: a hollow silicone **rubber ball**
dropped from 1 m, and the **bang machine**, a car tyre dropped from 85 cm. Both
excite the floor with a single-peak force pulse about 20 ms long that puts most
of its energy below 125 Hz, and both are rated by a **maximum** (Fast
time-weighted) sound pressure level rather than by an energy average.

**Impact force exposure level (ISO 16283-2 Formula (A.1) = JIS A 1418-2
Formula (1)).** A heavy source is specified not by its geometry but by the
octave-band energy of its force pulse:

.. math::

   L_{F\mathrm{E}} = 10 \log_{10}\!\left[ \frac{1}{T_\mathrm{ref}}
   \int_{t_1}^{t_2} \frac{F(t)^{2}}{F_0^{2}} \,dt \right]
   \qquad \text{dB re 1 N}

with :math:`F_0 = 1` N, :math:`T_\mathrm{ref} = 1` s and
:math:`t_2 - t_1` the duration of the impact
force. The specification is stated **per octave band**, so the force record is
band-filtered before the integral (JIS A 1418-2:2019 Annex C puts the filter
between the force transducer and the analyser).
:func:`impact_force_exposure_level` evaluates the integral over whatever record
it is given, i.e. one band at a time;
:func:`heavy_impact_source_limits` returns the printed octave-band tolerance
table and :func:`check_heavy_impact_source` verifies the five band results
against it.

The two source specifications are printed identically in ISO 16283-2:2020
Table A.1 and ISO 10140-5:2021 Table F.1 (rubber ball), and in
JIS A 1418-2:2019 Tables A.2 (rubber ball, *impact force characteristic 2*) and
A.1 (bang machine, *impact force characteristic 1*):

===========  ====================  =====================
Octave (Hz)  Rubber ball LFE (dB)  Bang machine LFE (dB)
===========  ====================  =====================
31.5         39.0 +/- 1.0          47.0 +/- 1.0
63           31.0 +/- 1.5          40.0 +/- 1.5
125          23.0 +/- 1.5          22.0 +/- 1.5
250          17.0 +/- 2.0          11.5 +/- 2.0
500          12.5 +/- 2.0          5.5 +/- 2.0
===========  ====================  =====================

**Standardized maximum impact sound pressure level (ISO 16283-2 Formulae (4),
(5) and (6)).** Because the rated quantity is a *maximum* of a Fast-weighted
level and not an energy average, the receiving room cannot be corrected with
the usual :math:`10 \log_{10}(T/T_0)`: the Fast detector only ever sees the first
``1.7275 s`` worth of decay. The standard therefore uses:

.. math::

   L'_{\mathrm{i,Fmax},V,T} = L_\mathrm{i,Fmax} + 10 \log_{10}(V/V_0)
   - 10 \log_{10}\!\left[ \frac{g(C)}{g(C_0)} \right]

   C_0 = \frac{T_0}{1.7275} \tag{5}

   C = \frac{T}{1.7275} \tag{6}

with :math:`T_0 = 0.5` s, :math:`V_0 = 50` m³ and, writing Formula (4) in
the compact form used here,

.. math::

   g(C) = \frac{C^{1/(1-C)} - C^{-1/(1-1/C)}}{1 - 1/C}

``g`` is the peak of the Fast-weighted response to an exponentially decaying
burst; for :math:`T = T_0` the bracket collapses to 1 and the correction
reduces to the pure volume term :math:`10 \log_{10}(V/V_0)`, as it must. See
:func:`standardized_max_impact_level` and
:func:`fast_reverberation_correction`.

**A-weighted rating (ISO 717-2:2020 Annex D, normative).** The single number is
not a shifted reference curve but an A-weighted sum (Formula (D.1)):

.. math::

   X_\mathrm{iA,Fmax} = 10 \log_{10}\!\left( \sum_j
   10^{(X_{\mathrm{i,Fmax},j} + A_j)/10} \right)

over the one-third-octave bands 50 Hz to 630 Hz **or** the octave bands 63 Hz to
500 Hz, with the Table D.3 A-weighting corrections, rounded half-up to an
integer. One-third-octave measurements are rated in one-third octaves, never by
first summing them into octaves. See
:func:`a_weighted_max_impact_level`; :func:`heavy_impact_octave_levels`
implements the separate octave-band conversion of ISO 16283-2 Formula (20),
used when the *measurement* is reported in octaves.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, ClassVar, Literal, overload

import numpy as np

from ..._internal.decay_limits import (
    reverberation_time_advisory,
    spacing_fraction,
    warn_unresolved_decay,
)
from ..._internal.display import RichDisplay
from ..._internal.frozen import OwnsArrays
from ..._internal.resolve import SignalInput, resolve_fs, resolve_samples
from ..._internal.types import as_float_or_array
from ..._internal.validation import (
    real_array,
    require_band_fraction,
    require_choice,
    require_equal_shapes,
    require_finite_array,
    require_positive,
    require_ranks,
    require_same_length,
)
from .flanking_transmission import ReverberationTimeWarning

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from matplotlib.axes import Axes
    from numpy.typing import NDArray

    from ..._i18n import Language
    from ..._internal.types import (
        BandFraction,
        NumericArrayLike,
        RealScalar,
        RealValues,
    )

Source = Literal["rubber_ball", "bang_machine"]

__all__ = [
    "HEAVY_IMPACT_A_WEIGHTING",
    "HEAVY_IMPACT_OCTAVE_BANDS_HZ",
    "HEAVY_IMPACT_SOURCES",
    "AWeightedMaxImpactResult",
    "HeavyImpactSourceCheck",
    "HeavyImpactSourceSpec",
    "StandardizedMaxImpactResult",
    "a_weighted_max_impact_level",
    "check_heavy_impact_source",
    "fast_reverberation_correction",
    "heavy_impact_octave_levels",
    "heavy_impact_source_limits",
    "HeavyImpactSourceLimits",
    "heavy_impact_source_specification",
    "impact_force_exposure_level",
    "standardized_max_impact_level",
]

#: Octave-band centre frequencies of the heavy-impact source specification
#: (ISO 16283-2:2020 Table A.1; JIS A 1418-2:2019 Tables A.1 and A.2), in Hz.
HEAVY_IMPACT_OCTAVE_BANDS_HZ: tuple[float, ...] = (31.5, 63.0, 125.0, 250.0, 500.0)

#: Impact force exposure level ``LFE`` and its tolerance per octave band, in
#: dB re 1 N, transcribed digit-for-digit from the primary texts. The rubber
#: ball is printed identically in **ISO 16283-2:2020 Table A.1** (printed p. 23),
#: **ISO 10140-5:2021 Table F.1** (PDF page 35, printed p. 29, unchanged from the
#: 2010 edition) and **JIS A 1418-2:2019 Table A.2** (impact force
#: characteristic 2); the bang machine only in **JIS A 1418-2:2019
#: Table A.1** (impact force characteristic 1, printed p. 6). Keyed by source
#: name, each value is the tuple of ``(LFE, tolerance)`` pairs ordered as
#: :data:`HEAVY_IMPACT_OCTAVE_BANDS_HZ`.
HEAVY_IMPACT_SOURCES: Mapping[Source, tuple[tuple[float, float], ...]] = (
    MappingProxyType(
        {
            "rubber_ball": (
                (39.0, 1.0),
                (31.0, 1.5),
                (23.0, 1.5),
                (17.0, 2.0),
                (12.5, 2.0),
            ),
            "bang_machine": (
                (47.0, 1.0),
                (40.0, 1.5),
                (22.0, 1.5),
                (11.5, 2.0),
                (5.5, 2.0),
            ),
        }
    )
)

#: A-weighting correction ``Aj`` for the one-third-octave bands 50 Hz to 630 Hz
#: and the octave bands 63 Hz to 500 Hz, transcribed from **ISO 717-2:2020
#: Table D.3** (printed p. 21). Keyed by band set, the ``fraction`` of
#: :func:`a_weighted_max_impact_level` (3 for one-third octaves, 1 for
#: octaves), each value maps the band centre frequency in Hz to ``Aj`` in dB.
HEAVY_IMPACT_A_WEIGHTING: Mapping[int, Mapping[float, float]] = MappingProxyType(
    {
        3: MappingProxyType(
            {
                50.0: -30.3,
                63.0: -26.2,
                80.0: -22.4,
                100.0: -19.1,
                125.0: -16.2,
                160.0: -13.2,
                200.0: -10.8,
                250.0: -8.7,
                315.0: -6.6,
                400.0: -4.8,
                500.0: -3.2,
                630.0: -1.9,
            }
        ),
        1: MappingProxyType({63.0: -26.2, 125.0: -16.2, 250.0: -8.7, 500.0: -3.2}),
    }
)

#: The band set of an Annex D spectrum, read from how many levels it holds.
_FRACTION_BY_COUNT: Mapping[int, BandFraction] = MappingProxyType({12: 3, 4: 1})

#: Reference force ``F0`` of ISO 16283-2:2020 Formula (A.1), in newtons: 1 N,
#: not the 1 µN of ISO 1683.
_FORCE_REFERENCE = 1.0
#: Reference time interval ``Tref`` of Formula (A.1), in seconds.
_TIME_REFERENCE = 1.0
#: Minimum force-record length, in samples, for the trapezoidal rule that
#: evaluates the Formula (A.1) integral: two samples define the first time
#: interval.
_MIN_TRAPEZOID_SAMPLES = 2
#: Reference reverberation time ``T0`` of Formula (5), in seconds.
_T0 = 0.5
#: Reference receiving-room volume ``V0`` of Formula (4), in m3 (dwellings).
_V0 = 50.0
#: Fast time-weighting factor of Formulae (5) and (6): ``C = T / 1,7275``.
_FAST_FACTOR = 1.7275
#: Half-width around ``C = 1`` where ``g(C)`` is replaced by its limit ``1/e``
#: (the closed form is 0/0 there and loses precision nearby).
_G_SINGULARITY = 1e-6


@dataclass(frozen=True)
class HeavyImpactSourceSpec(RichDisplay):
    """Printed specification of a standard heavy and soft impact source.

    Annex A is normative in both standards, and the drop height belongs to its
    requirements clause (ISO 16283-2 A.2.1: dropped in free fall from
    ``(100 +/- 1) cm`` measured from the bottom of the ball), as do the force
    exposure levels and the ``20 +/- 2 ms`` single-peak impact duration
    (JIS A 1418-2 A.2 b)). The remaining mechanical figures, the effective mass,
    the coefficient of restitution and the ball geometry, come from the
    *example of construction* clauses, which are informative
    (ISO 16283-2 A.2.2, JIS A 1418-2 Annex B): a source that meets the printed
    spectrum by other means still conforms.

    :ivar name: ``"rubber_ball"`` or ``"bang_machine"``.
    :ivar frequencies: Octave-band centre frequencies, in Hz.
    :ivar force_exposure_level: Nominal ``LFE`` per band, in dB re 1 N.
    :ivar tolerance_db: Tolerance on ``LFE`` per band, in dB.
    :ivar drop_height_m: Free-fall drop height, in m.
    :ivar drop_height_tolerance_m: Tolerance on the drop height, in m.
    :ivar effective_mass: Effective (equivalent) mass of the source, in kg.
    :ivar effective_mass_tolerance: Tolerance on the effective mass, in kg.
    :ivar restitution: Coefficient of restitution.
    :ivar restitution_tolerance: Tolerance on the coefficient of restitution.
    :ivar contact_time: Nominal duration of the single-peak force pulse, in s
        (JIS A 1418-2:2019 A.2 b): ``20 +/- 2 ms`` for both characteristics).
    :ivar contact_time_tolerance: Tolerance on the contact time, in s.
    :ivar description: One-line description of the source.
    """

    name: Source
    frequencies: tuple[float, ...]
    force_exposure_level: tuple[float, ...]
    tolerance_db: tuple[float, ...]
    drop_height_m: float
    drop_height_tolerance_m: float
    effective_mass: float
    effective_mass_tolerance: float
    restitution: float
    restitution_tolerance: float
    contact_time: float
    contact_time_tolerance: float
    description: str


#: The two source specifications, assembled from the printed clauses. The
#: rubber-ball geometry is ISO 16283-2:2020 A.2.2 (hollow 180 mm ball, 30 mm
#: wall) = JIS A 1418-2:2019 B.3; the bang-machine geometry is JIS A 1418-2:2019
#: B.2 (tyre at (2.4 +/- 0.2) x 10^5 Pa, dropped from 85 cm), absent from ISO.
_SPECS: dict[str, HeavyImpactSourceSpec] = {
    "rubber_ball": HeavyImpactSourceSpec(
        name="rubber_ball",
        frequencies=HEAVY_IMPACT_OCTAVE_BANDS_HZ,
        force_exposure_level=tuple(v for v, _ in HEAVY_IMPACT_SOURCES["rubber_ball"]),
        tolerance_db=tuple(t for _, t in HEAVY_IMPACT_SOURCES["rubber_ball"]),
        drop_height_m=1.00,
        drop_height_tolerance_m=0.01,
        effective_mass=2.5,
        effective_mass_tolerance=0.1,
        restitution=0.8,
        restitution_tolerance=0.1,
        contact_time=0.020,
        contact_time_tolerance=0.002,
        description=(
            "Hollow silicone-rubber ball, 180 mm outer diameter, 30 mm wall, "
            "dropped in free fall from 100 cm (impact force characteristic 2)"
        ),
    ),
    "bang_machine": HeavyImpactSourceSpec(
        name="bang_machine",
        frequencies=HEAVY_IMPACT_OCTAVE_BANDS_HZ,
        force_exposure_level=tuple(v for v, _ in HEAVY_IMPACT_SOURCES["bang_machine"]),
        tolerance_db=tuple(t for _, t in HEAVY_IMPACT_SOURCES["bang_machine"]),
        drop_height_m=0.85,
        drop_height_tolerance_m=0.0,
        effective_mass=7.3,
        effective_mass_tolerance=0.2,
        restitution=0.8,
        restitution_tolerance=0.1,
        contact_time=0.020,
        contact_time_tolerance=0.002,
        description=(
            "Car tyre inflated to (2.4 +/- 0.2) x 10^5 Pa, dropped in free "
            "fall from 85 cm (impact force characteristic 1)"
        ),
    ),
}


def heavy_impact_source_specification(
    source: Source = "rubber_ball",
) -> HeavyImpactSourceSpec:
    """Printed specification of a standard heavy and soft impact source.

    :param source: ``"rubber_ball"`` (ISO 16283-2 Annex A.2, ISO 10140-5
        Annex F.2, JIS A 1418-2 impact force characteristic 2) or
        ``"bang_machine"`` (JIS A 1418-2 impact force characteristic 1).
    :return: The :class:`HeavyImpactSourceSpec`.
    :raises ValueError: for an unknown source name.
    :raises TypeError: if ``source`` is not a text.
    """
    key = require_choice(source, "source", tuple(_SPECS))
    return _SPECS[key]


@dataclass(frozen=True)
class HeavyImpactSourceLimits(OwnsArrays):
    """The octave-band ``LFE`` tolerance band of a heavy impact source.

    What :func:`heavy_impact_source_limits` returns: the bands and the two
    limits, named, lower first, where a ``(frequencies, lower, upper)`` tuple
    used to be unpacked by position.

    :ivar frequencies: The five octave-band centre frequencies, in Hz.
    :ivar lower: The lower limit of the force exposure level ``LFE`` in each
        band, in dB re 1 N.
    :ivar upper: The upper limit, in dB re 1 N.
    """

    _display_units: ClassVar[Mapping[str, str]] = MappingProxyType(
        {"lower": "dB", "upper": "dB"}
    )

    frequencies: NDArray[np.float64]
    lower: NDArray[np.float64]
    upper: NDArray[np.float64]


def heavy_impact_source_limits(
    source: Source = "rubber_ball",
) -> HeavyImpactSourceLimits:
    """Octave-band ``LFE`` tolerance band of a heavy impact source.

    :param source: ``"rubber_ball"`` or ``"bang_machine"``.
    :return: The five octave-band centre frequencies in Hz and the ``LFE``
        tolerance limits in dB re 1 N, lower first, as a
        :class:`HeavyImpactSourceLimits`.
    :raises ValueError: for an unknown source name.
    :raises TypeError: if ``source`` is not a text.
    """
    spec = heavy_impact_source_specification(source)
    nominal = np.asarray(spec.force_exposure_level, dtype=np.float64)
    tol = np.asarray(spec.tolerance_db, dtype=np.float64)
    return HeavyImpactSourceLimits(
        frequencies=np.asarray(spec.frequencies, dtype=np.float64),
        lower=nominal - tol,
        upper=nominal + tol,
    )


def impact_force_exposure_level(
    force_n: SignalInput,
    fs: float | None = None,
    *,
    reference_force: float = _FORCE_REFERENCE,
    reference_time: float = _TIME_REFERENCE,
) -> float:
    r"""Impact force exposure level ``LFE`` of a force pulse (Formula (A.1)).

    :math:`L_{F\mathrm{E}} = 10 \log_{10}[(1/T_\mathrm{ref}) \int F(t)^2 / F_0^2\,dt]` dB re 1 N
    (ISO 16283-2:2020 Formula (A.1) = ISO 10140-5:2021 Formula (F.2) =
    JIS A 1418-2:2019 Formula (1)). The integral is taken over the whole
    supplied record with the trapezoidal rule, so pass one isolated impact.

    .. important::

       The specification tables are **per octave band**: JIS A 1418-2:2019
       Annex C measures the force with a band filter between the force
       transducer and the analyser, and ISO 16283-2 Table A.1 tabulates one
       ``LFE`` for each of the five octaves. This function integrates whatever
       record it is given, so feeding it an unfiltered pulse returns the
       *broadband* level, which is several decibels above any single band value
       and must not be compared with the table. Band-filter the force record
       first (for example with
       :class:`~phonometry.filters.core.OctaveFilterBank`) and call this once
       per band, then hand the five results to
       :func:`check_heavy_impact_source`. A bank that carries no calibration
       of its own filters a :class:`~phonometry.io.Signal` in pascals, its
       samples multiplied by the calibration factor it carries, which this
       function leaves off. Hand the bank the samples in newtons,
       ``np.asarray(force_n)``, and this function each band it hands back
       with the rate, ``fs``: through the Signal, a force record that
       carries a factor of 2 reads every band 6.02 dB high. A band filter
       rings on after the
       impact, the 31.5 Hz octave for some tenths of a second, so the record
       must run on past the impact until the filters have died away. Filter
       it forward (``zero_phase=False``, the default), as a filter between
       the transducer and the analyser does: a zero-phase filter rings before
       the impact as well and reads the bands lower. Keep its mean
       (``detrend=False``), the impact's own, and take off instead the offset
       the transducer reads at rest, the mean of the samples before the
       impact. In the octave bands of
       :class:`~phonometry.filters.core.OctaveFilterBank` (``fraction=1``),
       filtered forward with ``detrend=False``, a 20 ms half-sine sampled at
       48 kHz and cut at its end reads 41 dB low at 31.5 Hz against the same
       pulse followed by a second of silence.

    :param force_n: Sampled instantaneous force ``F(t)``, in newtons (1-D).
        Accepts a :class:`phonometry.io.Signal` for its rate; a calibration
        factor it carries is deliberately not applied, because this record
        is a force in newtons and not a pressure.
    :param fs: Sampling rate of *force_n*, in hertz (> 0). Required
        for a bare array; a :class:`~phonometry.io.Signal` brings its own,
        and an explicit value that disagrees with it raises instead of
        silently winning.
    :param reference_force: Reference force ``F0``, in newtons (Default: 1 N).
    :param reference_time: Reference time interval ``Tref``, in seconds
        (Default: 1 s).
    :return: The impact force exposure level ``LFE``, in dB re 1 N.
    :raises ValueError: for a malformed record or a non-positive parameter.
    :raises TypeError: if ``reference_force`` or ``reference_time`` is not a single
        number.
    """
    rate = resolve_fs(force_n, fs, name="force_n")
    # calibrate=False: a Signal may carry a digital-to-pascal factor and
    # this record is a force in newtons. See phonometry._internal.resolve.
    f = require_finite_array(
        resolve_samples(force_n, calibrate=False, name="force_n"), "force_n"
    )
    if f.size < _MIN_TRAPEZOID_SAMPLES:
        msg = "'force_n' must be a 1-D record of at least two samples."
        raise ValueError(msg)
    fs = require_positive(rate, "fs")
    f0 = require_positive(reference_force, "reference_force")
    tref = require_positive(reference_time, "reference_time")
    energy = float(np.trapezoid((f / f0) ** 2, dx=1.0 / fs))
    if energy <= 0.0:
        msg = "'force_n' must carry non-zero energy."
        raise ValueError(msg)
    return float(10.0 * np.log10(energy / tref))


@dataclass(frozen=True)
class HeavyImpactSourceCheck(OwnsArrays):
    """Conformance of a measured heavy impact source to its printed spectrum.

    Only the source and the measurement are fields. The printed spectrum, its
    tolerance and the verdict are read from the source's specification
    (:func:`heavy_impact_source_specification`), so a check cannot be built
    against another tolerance band.

    :ivar source: ``"rubber_ball"`` or ``"bang_machine"``.
    :ivar measured: Measured impact force exposure level ``LFE`` in the five
        octave bands 31.5 Hz to 500 Hz, in dB re 1 N.
    """

    source: Source
    measured: NDArray[np.float64]

    def __post_init__(self) -> None:
        """Reject an unknown source or a measurement of another length.

        ``source`` is pinned to the two standard sources: the conformance
        figure titles itself by looking the name up in a label table after
        everything is drawn, so a check rewritten by hand would otherwise die
        mid-render with a bare ``KeyError``. The five octaves are fixed by the
        standard, so the measurement reads as a band count.

        :raises ValueError: if ``source`` is not a standard source name, or
            ``measured`` does not hold one finite level per printed band.
        :raises TypeError: if ``source`` is not a text.
        """
        require_choice(self.source, "source", tuple(_SPECS))
        n = len(_SPECS[self.source].frequencies)
        measured = real_array(self.measured, "measured")
        if measured.shape != (n,) or not np.all(np.isfinite(measured)):
            msg = (
                f"HeavyImpactSourceCheck: 'measured' must hold {n} finite "
                "octave-band values (31.5 Hz to 500 Hz)."
            )
            raise ValueError(msg)

    @property
    def frequencies(self) -> NDArray[np.float64]:
        """Octave-band centre frequencies, in Hz."""
        return np.asarray(_SPECS[self.source].frequencies, dtype=np.float64)

    @property
    def nominal(self) -> NDArray[np.float64]:
        """Printed nominal ``LFE`` per band, in dB re 1 N."""
        return np.asarray(_SPECS[self.source].force_exposure_level, dtype=np.float64)

    @property
    def tolerance_db(self) -> NDArray[np.float64]:
        """Printed tolerance per band, in dB."""
        return np.asarray(_SPECS[self.source].tolerance_db, dtype=np.float64)

    @property
    def deviation(self) -> NDArray[np.float64]:
        """``measured - nominal`` per band, in dB."""
        return np.asarray(
            np.asarray(self.measured, dtype=np.float64) - self.nominal,
            dtype=np.float64,
        )

    @property
    def within_tolerance(self) -> NDArray[np.bool_]:
        """Per-band boolean mask of conforming bands."""
        return np.asarray(np.abs(self.deviation) <= self.tolerance_db, dtype=bool)

    @property
    def passes(self) -> bool:
        """``True`` when every band conforms."""
        return bool(np.all(self.within_tolerance))

    def __bool__(self) -> bool:
        """Refuse to stand in for the verdict it carries.

        :raises TypeError: Always; the verdict is :attr:`passes`.
        """
        msg = (
            "a HeavyImpactSourceCheck has no truth value; read its '.passes' "
            "for the verdict"
        )
        raise TypeError(msg)

    def plot(
        self, ax: Axes | None = None, *, language: Language = "en", **kwargs: Any
    ) -> Axes:
        """Plot the measured ``LFE`` against the printed tolerance band.

        Requires matplotlib (the ``[plot]`` extra); returns the
        :class:`~matplotlib.axes.Axes`.

        :param language: The language of the labels: ``"en"`` or ``"es"``.
        """
        from ..._i18n import check_language
        from ..._plot.building import plot_heavy_impact_source

        check_language(language)
        return plot_heavy_impact_source(self, ax=ax, language=language, **kwargs)


def check_heavy_impact_source(
    force_exposure_level: NumericArrayLike, source: Source = "rubber_ball"
) -> HeavyImpactSourceCheck:
    """Check a measured heavy impact source against its printed spectrum.

    Compares the five measured octave-band impact force exposure levels with
    the tolerance band of ISO 16283-2:2020 Table A.1 / ISO 10140-5:2021
    Table F.1 / JIS A 1418-2:2019 Table A.2 (rubber ball) or JIS A 1418-2:2019
    Table A.1 (bang machine).

    :param force_exposure_level: Measured ``LFE`` in the five octave bands
        31.5 Hz to 500 Hz, in dB re 1 N.
    :param source: ``"rubber_ball"`` or ``"bang_machine"``.
    :return: A :class:`HeavyImpactSourceCheck`.
    :raises ValueError: for an unknown source or a wrong number of bands.
    :raises TypeError: if ``force_exposure_level`` holds a text or a value that is not a
        real number, or ``source`` is not a text.
    """
    spec = heavy_impact_source_specification(source)
    measured = require_finite_array(force_exposure_level, "force_exposure_level")
    n = len(spec.frequencies)
    if measured.shape != (n,):
        msg = (
            f"'force_exposure_level' must hold {n} octave-band values "
            f"(31.5 Hz to 500 Hz)."
        )
        raise ValueError(msg)
    return HeavyImpactSourceCheck(source=spec.name, measured=measured)


def _fast_peak_factor(c: NDArray[np.float64]) -> NDArray[np.float64]:
    r"""``g(C)``: peak of the Fast-weighted response of a decaying burst.

    The bracket of ISO 16283-2:2020 Formula (4) is ``g(C)/g(C0)`` with
    :math:`g(C) = (C^{1/(1-C)} - C^{-1/(1-1/C)}) / (1 - 1/C)`. ``g`` has a
    removable singularity at :math:`C = 1` where its limit is ``1/e``.
    """
    out = np.empty_like(c)
    near = np.abs(c - 1.0) <= _G_SINGULARITY
    out[near] = 1.0 / np.e
    far = ~near
    cf = c[far]
    out[far] = (cf ** (1.0 / (1.0 - cf)) - cf ** (-1.0 / (1.0 - 1.0 / cf))) / (
        1.0 - 1.0 / cf
    )
    return out


@overload
def fast_reverberation_correction[S: RealScalar](
    reverberation_time: S,
    *,
    reference_time: float = ...,
) -> float: ...


@overload
def fast_reverberation_correction[V: RealValues](
    reverberation_time: V,
    *,
    reference_time: float = ...,
) -> NDArray[np.float64]: ...


@overload
def fast_reverberation_correction[A: NumericArrayLike](
    reverberation_time: A,
    *,
    reference_time: float = ...,
) -> float | NDArray[np.float64]: ...


def fast_reverberation_correction(
    reverberation_time: NumericArrayLike, *, reference_time: float = _T0
) -> float | NDArray[np.float64]:
    r"""Fast time-weighting reverberation correction (Formulae (4), (5), (6)).

    The term :math:`10 \log_{10}[g(C)/g(C_0)]` subtracted in ISO 16283-2:2020
    Formula (4),
    with :math:`C = T/1.7275` (Formula (6)) and :math:`C_0 = T_0/1.7275`
    (Formula (5)).
    It is the *maximum-level* counterpart of the energy-average
    :math:`10 \log_{10}(T/T_0)`:
    a Fast detector never integrates more than about 1.7 s of decay, so the
    correction saturates instead of growing without bound. It is exactly 0 dB
    when :math:`T = T_0`.

    :param reverberation_time: Receiving-room reverberation time ``T`` per
        band, in seconds (> 0).
    :param reference_time: Reference reverberation time ``T0``, in seconds
        (Default: 0.5 s).
    :return: The correction per band, in dB. A ``float`` for a number, an array for a
        sequence or an array, a zero-dimensional one included.
    :raises ValueError: for a non-positive reverberation time.
    :raises TypeError: if ``reference_time`` is not a single number, or
        ``reverberation_time`` holds a text or a value that is not a real number.
    """
    t = require_finite_array(reverberation_time, "reverberation_time")
    if np.any(t <= 0.0):
        msg = "'reverberation_time' must be positive and finite."
        raise ValueError(msg)
    t0 = require_positive(reference_time, "reference_time")
    c = t / _FAST_FACTOR
    c0 = np.full_like(c, t0 / _FAST_FACTOR)
    return as_float_or_array(
        10.0 * np.log10(_fast_peak_factor(c) / _fast_peak_factor(c0)),
        like=(reverberation_time,),
    )


@dataclass(frozen=True)
class StandardizedMaxImpactResult(OwnsArrays):
    r"""Standardized maximum impact sound pressure level (ISO 16283-2 3.16).

    :ivar frequencies: Band centre frequencies, in Hz, or ``None``.
    :ivar measured: Energy-averaged maximum level ``Li,Fmax`` per band, in dB.
    :ivar standardized: ``L'i,Fmax,V,T`` per band, in dB.
    :ivar volume_term: The volume correction :math:`10 \log_{10}(V/V_0)`, in
        dB (scalar).
    :ivar reverberation_correction: The :math:`10 \log_{10}[g(C)/g(C_0)]`
        term subtracted per band, in dB.
    :ivar volume: Receiving-room volume ``V``, in m3.
    :ivar reverberation_time: Receiving-room reverberation time ``T`` per band,
        in seconds.
    """

    frequencies: NDArray[np.float64] | None
    measured: NDArray[np.float64]
    standardized: NDArray[np.float64]
    volume_term: float
    reverberation_correction: NDArray[np.float64]
    volume: float
    reverberation_time: NDArray[np.float64]

    def __post_init__(self) -> None:
        """Reject a standardization whose per-band columns disagree.

        The figure draws ``measured`` and ``standardized`` against one band
        axis and shades the standardization correction as the gap between
        them. Those three columns are loud on their own: any other length
        stops the plot with a shape complaint that names neither the field nor
        the type, in both directions and with ``frequencies`` absent too.

        The silent pair is the one carried alongside rather than recomputed.
        ``reverberation_correction`` and the ``reverberation_time`` it came
        from are never drawn and have no other reader, so a column a band out
        there travels unremarked into the report that quotes it to justify the
        shift.

        :raises ValueError: if any per-band column disagrees with the rest.
        """
        require_ranks(
            self,
            frequencies=1,
            measured=1,
            standardized=1,
            reverberation_correction=1,
            reverberation_time=1,
        )
        require_same_length(
            self,
            "frequencies",
            "measured",
            "standardized",
            "reverberation_correction",
            "reverberation_time",
        )

    def plot(
        self, ax: Axes | None = None, *, language: Language = "en", **kwargs: Any
    ) -> Axes:
        """Plot ``Li,Fmax`` and ``L'i,Fmax,V,T`` per band.

        Requires matplotlib (the ``[plot]`` extra); returns the
        :class:`~matplotlib.axes.Axes`.

        :param language: The language of the labels: ``"en"`` or ``"es"``.
        """
        from ..._i18n import check_language
        from ..._plot.building import plot_standardized_maximum_impact

        check_language(language)
        return plot_standardized_maximum_impact(
            self, ax=ax, language=language, **kwargs
        )


def standardized_max_impact_level(
    levels: NumericArrayLike,
    volume: float,
    reverberation_time: NumericArrayLike,
    *,
    frequencies: NumericArrayLike | None = None,
    reference_time: float = _T0,
    reference_volume: float = _V0,
) -> StandardizedMaxImpactResult:
    r"""Standardized maximum impact level ``L'i,Fmax,V,T`` (Formulae (4)-(6)).

    :math:`L'_{\mathrm{i,Fmax},V,T} = L_\mathrm{i,Fmax} + 10 \log_{10}(V/V_0) - 10 \log_{10}[g(C)/g(C_0)]`
    (ISO 16283-2:2020, definition 3.16), the field quantity used to rate a
    floor excited by the rubber ball. The reverberation term is
    :func:`fast_reverberation_correction`.

    :param levels: Energy-averaged maximum impact sound pressure level
        ``Li,Fmax`` per band, in dB.
    :param volume: Receiving-room volume ``V``, in m3 (> 0).
    :param reverberation_time: Receiving-room reverberation time ``T`` per
        band, in seconds (> 0); a scalar is broadcast over the bands. Clause
        10.1 measures it as ISO 3382-2 describes, from 5 dB below the initial
        level over a preferred range of 20 dB, and Clause 5.2 with the
        rubber ball in one-third-octave bands, those from 50 Hz to 630 Hz
        at least, or in octave bands:
        ``phonometry.room.decay_time(..., fraction=3, limits=(50.0, 630.0))``
        or ``fraction=1, limits=(63.0, 500.0)``, whose default evaluation
        range is that T20.
    :param frequencies: Optional band centre frequencies, in Hz.
    :param reference_time: Reference reverberation time ``T0``, in seconds
        (Default: 0.5 s).
    :param reference_volume: Reference volume ``V0``, in m3 (Default: 50 m3
        for dwellings).
    :return: A :class:`StandardizedMaxImpactResult`.
    :raises ValueError: for mismatched shapes or non-positive inputs.
    :raises TypeError: if ``reference_volume`` or ``volume`` is not a single number, or
        ``frequencies``, ``levels`` or ``reverberation_time`` holds a text or a value
        that is not a real number.
    :warns ReverberationTimeWarning: when ``frequencies`` is given and
        ``reverberation_time`` times the bandwidth of its band filter is not
        above 4 in a band (ISO 3382-2:2008, 7.3, NOTE). The bandwidth is
        read from the spacing of ``frequencies``, a one-third-octave or an
        octave series with or without bands missing; one band alone, and
        frequencies of neither series, are not judged.
    """
    li = require_finite_array(levels, "levels")
    v = require_positive(volume, "volume")
    v0 = require_positive(reference_volume, "reference_volume")
    t = require_finite_array(reverberation_time, "reverberation_time")
    if t.size == 1:
        t = np.full(li.shape, float(t[0]))
    if t.shape != li.shape:
        msg = "'reverberation_time' must be a scalar or match 'levels'."
        raise ValueError(msg)
    freqs: NDArray[np.float64] | None = None
    if frequencies is not None:
        freqs = require_finite_array(frequencies, "frequencies")
        require_equal_shapes(
            "standardized_max_impact_level",
            {"levels": li.shape, "frequencies": freqs.shape},
            "band",
        )
    correction = fast_reverberation_correction(t, reference_time=reference_time)
    volume_term = float(10.0 * np.log10(v / v0))
    if freqs is not None:
        warn_unresolved_decay(
            ReverberationTimeWarning,
            reverberation_time_advisory(
                t,
                freqs,
                fraction=spacing_fraction(freqs),
                name="reverberation_time",
            ),
        )
    return StandardizedMaxImpactResult(
        frequencies=freqs,
        measured=li,
        standardized=np.asarray(li + volume_term - correction, dtype=np.float64),
        volume_term=volume_term,
        reverberation_correction=correction,
        volume=v,
        reverberation_time=t,
    )


def heavy_impact_octave_levels(levels: NumericArrayLike) -> NDArray[np.float64]:
    r"""Combine one-third-octave maximum levels into octaves (Formula (20)).

    .. math::

       L'_{\mathrm{i,Fmax},V,T,\mathrm{oct}} =
       10 \log_{10}\left( \sum_{n=1}^{3} 10^{L'_{\mathrm{i,Fmax},V,T,\mathrm{1/3oct},n} / 10} \right)

    (ISO 16283-2:2020, printed p. 19). The input length must be a multiple of
    three and the bands must be in ascending order, three per octave.

    Note that ISO 717-2:2020 Annex D forbids using this conversion as a route
    to the single number: a one-third-octave measurement is rated in one-third
    octaves with :func:`a_weighted_max_impact_level`.

    :param levels: One-third-octave levels in ascending order, in dB.
    :return: The octave-band levels, in dB.
    :raises ValueError: when the length is not a positive multiple of three.
    :raises TypeError: if ``levels`` holds a text or a value that is not a real number.
    """
    x = require_finite_array(levels, "levels")
    if x.size % 3 != 0:
        msg = "'levels' must be a 1-D array whose length is a multiple of 3."
        raise ValueError(msg)
    return np.asarray(
        10.0 * np.log10(np.sum(10.0 ** (x.reshape(-1, 3) / 10.0), axis=1)),
        dtype=np.float64,
    )


@dataclass(frozen=True)
class AWeightedMaxImpactResult(OwnsArrays):
    """A-weighted maximum impact sound pressure level (ISO 717-2 Annex D).

    :ivar frequencies: Band centre frequencies, in Hz.
    :ivar fraction: The band set, 3 for one-third octaves (50-630 Hz) or 1
        for octaves (63-500 Hz). One of ``1`` or ``3``.
    :ivar levels: Input maximum levels ``Xi,Fmax,j`` per band, in dB.
    :ivar a_weighting: Table D.3 correction ``Aj`` per band, in dB.
    :ivar corrected: ``Xi,Fmax,j + Aj`` per band, in dB.
    :ivar unrounded: The Formula (D.1) sum before rounding, in dB.
    :ivar rating: The single-number quantity ``XiA,Fmax``, rounded half-up to
        an integer, in dB.
    """

    frequencies: NDArray[np.float64]
    fraction: BandFraction
    levels: NDArray[np.float64]
    a_weighting: NDArray[np.float64]
    corrected: NDArray[np.float64]
    unrounded: float
    rating: int

    def __post_init__(self) -> None:
        """Reject a rating whose bands and weightings do not line up.

        The figure bars ``corrected`` over the band axis with the unweighted
        ``levels`` drawn above it and the single number as a horizontal line.
        Each of those three columns stops the plot at any other length, in
        both directions, so no contribution is ever drawn over a band other
        than its own.

        ``a_weighting`` is the silent one. The Table D.3 correction is not
        drawn, and this figure is the only reader the type has, so a column
        one band out leaves ``corrected`` and ``rating`` standing beside a
        weighting that no longer accounts for them, off by as much as the
        nearly 30 dB the table falls across the rating range.

        ``fraction`` is pinned to the two Annex D band sets because the figure
        titles itself by looking the band set up in a label table after the
        bars are drawn: :func:`a_weighted_max_impact_level` validates it
        at the call, but a result rewritten by hand reaches the lookup
        unchecked and dies mid-render with a bare ``KeyError`` naming the
        value alone.

        :raises ValueError: if any per-band column disagrees with the rest,
            or ``fraction`` is not 1 or 3.
        :raises TypeError: if ``fraction`` is not an integer (a word, a flag or a
            float).
        """
        object.__setattr__(
            self, "fraction", require_band_fraction(self.fraction, "fraction")
        )
        require_ranks(self, frequencies=1, levels=1, a_weighting=1, corrected=1)
        require_same_length(self, "frequencies", "levels", "a_weighting", "corrected")

    def plot(
        self, ax: Axes | None = None, *, language: Language = "en", **kwargs: Any
    ) -> Axes:
        """Plot the band levels, their A-weighted contributions and the rating.

        Requires matplotlib (the ``[plot]`` extra); returns the
        :class:`~matplotlib.axes.Axes`.

        :param language: The language of the labels: ``"en"`` or ``"es"``.
        """
        from ..._i18n import check_language
        from ..._plot.building import plot_a_weighted_maximum_impact

        check_language(language)
        return plot_a_weighted_maximum_impact(self, ax=ax, language=language, **kwargs)


def _round_half_up(value: float) -> int:
    """Round to an integer, halves upward (ISO 717-2:2020 Annex D note a).

    The note reads "XX,YZZ Z ... is rounded to XX if Y is less than 5 and to
    XX + 1 if Y is greater than or equal to 5", i.e. half-up toward positive
    infinity rather than half-away-from-zero (they differ only for a negative
    half, e.g. -0.5 rounds to 0) and never half-to-even, which Python's own
    ``round`` would apply.
    """
    return int(np.floor(value + 0.5))


def a_weighted_max_impact_level(
    levels: NumericArrayLike,
    *,
    frequencies: NumericArrayLike | Sequence[float] | None = None,
    fraction: BandFraction | np.integer[Any] | None = None,
) -> AWeightedMaxImpactResult:
    r"""A-weighted maximum impact level ``XiA,Fmax`` (ISO 717-2:2020, (D.1)).

    :math:`X_\mathrm{iA,Fmax} = 10 \log_{10}( \sum_j 10^{(X_{\mathrm{i,Fmax},j} + A_j)/10} )`,
    rounded half-up to
    an integer, over the one-third-octave bands 50 Hz to 630 Hz (12 values) or
    the octave bands 63 Hz to 500 Hz (4 values), with the A-weighting
    corrections of Table D.3. The same formula rates ``LiA,Fmax``,
    ``LiA,Fmax,V,T``, ``L'iA,Fmax`` and ``L'iA,Fmax,V,T``.

    :param levels: Maximum impact sound pressure levels ``Xi,Fmax,j``, in dB,
        in ascending band order.
    :param frequencies: Optional band centre frequencies, in Hz. When given they
        must be exactly the rating bands of the chosen band set.
    :param fraction: The band set, 3 for one-third octaves or 1 for octaves;
        inferred from the number of values (12 one-third octaves, 4 octaves)
        when omitted. One of ``1`` or ``3``.
    :return: An :class:`AWeightedMaxImpactResult`.
    :raises ValueError: for a wrong number of values or mismatched bands.
    :raises TypeError: if ``fraction`` is not an integer (a word, a flag or a float), or
        ``frequencies`` or ``levels`` holds a text or a value that is not a real number.
    """
    x = require_finite_array(levels, "levels")
    if fraction is None:
        inferred = _FRACTION_BY_COUNT.get(x.size)
        if inferred is None:
            msg = (
                "'levels' must hold 12 one-third-octave values (50-630 Hz) or "
                "4 octave values (63-500 Hz); pass 'fraction' to disambiguate."
            )
            raise ValueError(msg)
        fraction = inferred
    chosen = require_band_fraction(fraction, "fraction")
    table = HEAVY_IMPACT_A_WEIGHTING[chosen]
    bands = np.asarray(sorted(table), dtype=np.float64)
    if x.shape != bands.shape:
        msg = (
            f"'levels' must hold {bands.size} values for fraction={chosen} "
            f"({bands[0]:g} Hz to {bands[-1]:g} Hz)."
        )
        raise ValueError(msg)
    if frequencies is not None:
        given = require_finite_array(frequencies, "frequencies")
        if given.shape != bands.shape or not np.allclose(given, bands):
            msg = (
                f"'frequencies' must be the ISO 717-2 Annex D rating bands for "
                f"fraction={chosen}: {[float(b) for b in bands]}."
            )
            raise ValueError(msg)
    a_weighting = np.asarray([table[float(b)] for b in bands], dtype=np.float64)
    corrected = x + a_weighting
    unrounded = float(10.0 * np.log10(np.sum(10.0 ** (corrected / 10.0))))
    return AWeightedMaxImpactResult(
        frequencies=bands,
        fraction=chosen,
        levels=x,
        a_weighting=a_weighting,
        corrected=corrected,
        unrounded=unrounded,
        rating=_round_half_up(unrounded),
    )
