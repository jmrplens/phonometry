#  Copyright (c) 2026. Jose Manuel Requena Plens
r"""Structure-borne sound power of building equipment (UNE-EN 15657:2018; ISO 9611).

Building service equipment (pumps, fans, boilers, sanitary appliances) injects
**structure-borne sound power** into the building structure it is fixed to.
EN 15657 measures it with the **reception-plate method**: the source is
mounted on a plate of known mass per unit area ``m`` and area ``S`` whose
structural loss factor ``eta`` is known, and the spatial-average vibratory
velocity level of the plate is measured.

The power a resonant plate dissipates equals
:math:`P = \omega\, \eta\, (m S)\, \langle v^2 \rangle`, so the power
**injected into that reception plate** is, in one-third-octave bands
(Formula 14):

.. math::

   L_\mathrm{Ws} = 10 \log_{10}\frac{2 \pi f \eta\, m S}{f_0 m_0 S_0} + L_\mathrm{v} - 60
   \qquad \text{dB re 1 pW}

with the references :math:`f_0 = 1` Hz, :math:`m_0 = 1` kg (printed as 1 kg;
the quantity it normalises is a mass per unit area, so the reference is
1 kg/m², see ``docs/ERRATA.md``), :math:`S_0 = 1` m²;
the fixed ``-60 dB`` term is
:math:`10 \log_{10}(v_0^2 / P_0)` for the EN 15657 velocity reference
:math:`v_0 = 10^{-9}` m/s and :math:`P_0 = 1` pW. The spatial mean velocity
level is the energetic average over the ``N`` plate positions (Formula 12):

.. math::

   L_\mathrm{v} = 10 \log_{10}\!\left( \frac{1}{N} \sum 10^{L_{\mathrm{v},i}/10} \right)

and the plate loss factor follows from its structural reverberation time ``Ts``
(Formula 13, identical to the ISO 10848 total loss factor):

.. math::

   \eta = \frac{2.2}{f\, T_\mathrm{s}}

**Formula (14) is plate-specific, not a source descriptor.** The same source
injects a different power into a different receiver; feeding ``L_Ws`` directly
into EN 12354-5 as a characteristic level mis-states the receiving-room level
by up to ~20 dB. EN 15657 derives the plate-independent source quantities from
two test plates: a *low-mobility* plate (its point mobility and loss factor
are unchanged by the source) and a *high-mobility* plate (loaded by the
source):

- the **equivalent blocked force level** (Formula 15, dB re
  :math:`F_0 = 10^{-6}` N):
  :math:`L_\mathrm{Fb,eq} = L_\mathrm{Ws,low}
  - 10 \log_{10}( \operatorname{Re}\{Y_\mathrm{R,low,eq}\} / Y_0 )`
  with the measured low-mobility-plate mobility and :math:`Y_0 = 1`
  m/(N.s);
- the **characteristic reception-plate power level** used by EN 12354-5
  (Formula 17), referred to the standard 10 cm concrete plate of
  characteristic mobility :math:`Y_{\mathrm{R},\infty,\mathrm{low}} = 5 \cdot 10^{-6}`
  m/(N.s) (clause 7.2.4):
  :math:`L_\mathrm{Wsn} = L_\mathrm{Fb,eq} + 10 \log_{10}( Y_{\mathrm{R},\infty,\mathrm{low}} / Y_0 )`;
- the **equivalent free velocity level** (Formula 18, dB re ``1e-9 m/s``)
  from the high-mobility plate, and the **source mobility** from both
  (Formula 19). ``L_Wsn`` plus the mobility corrections of EN 12354-5
  Annex I (see :mod:`phonometry.building.prediction.installed_structure_borne`) close
  the EN 15657 -> EN 12354-5 chain.

The source-side free velocity of ISO 9611:1996 is the direct-measurement
counterpart: velocity levels re :math:`v_0 = 5 \cdot 10^{-8}` m/s
(clause 7), averaged over
positions with the energy mean of its equation (9), implemented by
:func:`mean_free_velocity_level`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, overload

import numpy as np

from ..._internal.types import as_float_or_array

if TYPE_CHECKING:
    import os

    from matplotlib.axes import Axes
    from numpy.typing import NDArray

    from ..._i18n import Language
    from ..._internal.types import (
        ComplexScalar,
        ComplexValues,
        NumericArrayLike,
        RealScalar,
        RealValues,
        ReportEngine,
    )
    from ..._report.metadata import ReportMetadata


from ..._internal.frozen import OwnsArrays
from ..._internal.validation import (
    check_engine,
    complex_array,
    real_array,
    require_finite_array,
    require_per_band,
    require_positive,
    require_ranks,
    require_same_length,
)
from ..._internal.warnings import advisories_held
from ...metrology import REFERENCE_VALUES
from .flanking_transmission import _advised_loss_factor

__all__ = [
    "StructureBornePowerResult",
    "characteristic_reception_plate_power",
    "equivalent_blocked_force_level",
    "equivalent_free_velocity_level",
    "mean_free_velocity_level",
    "plate_loss_factor",
    "reception_plate_power",
    "source_mobility_from_levels",
    "spatial_mean_velocity_level",
    "structure_borne_power_level",
]

#: EN 15657 vibratory velocity reference ``v0`` (= ISO 1683 10^-9 m/s), m/s.
_REFERENCE_VELOCITY: float = REFERENCE_VALUES["solid"]["velocity"].value
#: Reference structure-borne sound power ``P0``, W: the 10⁻¹² W UNE-EN 15657:2018
#: clause 7.1 counts the power level ``L_Ws`` from. ISO 1683 lists no
#: structure-borne power; the number is the airborne 1 pW of its Table 1, and
#: it is read from there.
_REFERENCE_SOUND_POWER: float = REFERENCE_VALUES["gas"]["sound_power"].value
#: Reference mobility ``Y0`` of EN 15657 Formulae (15)/(17)/(18), m/(N.s).
_REFERENCE_MOBILITY: float = 1.0
#: Reference force ``F0`` of the equivalent blocked force level (EN 15657), N:
#: the 1 µN of ISO 1683:2015 Table 3.
_REFERENCE_FORCE: float = REFERENCE_VALUES["solid"]["force"].value
#: Characteristic mobility ``Y_R,inf,low`` of the standard 10 cm concrete
#: reception plate (UNE-EN 15657:2018, clause 7.2.4), m/(N.s).
_CHARACTERISTIC_PLATE_MOBILITY: float = 5.0e-6
#: ISO 9611:1996 free-velocity reference ``v0`` (clause 7), m/s: the 50 nm/s
#: ISO 1683:2015 keeps for structure-borne sound in note b of Table 3.
_FREE_VELOCITY_REFERENCE: float = 5.0e-8
#: The constant of Formula 19, ``(v0 / F0)^2`` in (m/(N.s))^2: 1e-6 for the
#: 1 nm/s and 1 µN references the two levels are counted from.
_MOBILITY_LEVEL_CONSTANT = (_REFERENCE_VELOCITY / _REFERENCE_FORCE) ** 2


def spatial_mean_velocity_level(levels: NumericArrayLike) -> float:
    r"""Spatial-average velocity level over the plate (EN 15657, Formula 12).

    :math:`L_\mathrm{v} = 10 \log_{10}\left( \frac{1}{N} \sum 10^{L_{\mathrm{v},i}/10} \right)`,
    the energetic average of the
    per-position velocity levels.

    :param levels: Velocity levels ``L_v,i`` at the ``N`` positions, in dB.
    :return: The spatial mean velocity level, in dB.
    :raises ValueError: for an empty, multi-dimensional or non-finite input.
    :raises TypeError: if ``levels`` holds a text or a value that is not a real number.
    """
    lv = require_finite_array(levels, "levels")
    return float(10.0 * np.log10(np.mean(10.0 ** (0.1 * lv))))


@overload
def plate_loss_factor[S: RealScalar](
    reverberation_time: NumericArrayLike,
    *,
    frequency: S,
) -> float: ...


@overload
def plate_loss_factor[V: RealValues](
    reverberation_time: NumericArrayLike,
    *,
    frequency: V,
) -> NDArray[np.float64]: ...


@overload
def plate_loss_factor[A: NumericArrayLike](
    reverberation_time: NumericArrayLike,
    *,
    frequency: A,
) -> float | NDArray[np.float64]: ...


def plate_loss_factor(
    reverberation_time: NumericArrayLike, *, frequency: NumericArrayLike
) -> float | NDArray[np.float64]:
    r"""Plate loss factor :math:`\eta = 2.2 / (f\, T_\mathrm{s})` (EN 15657, Formula 13).

    Estimated from the plate's structural reverberation time; identical to the
    ISO 10848 total loss factor. Clause 7.1 has the time measured in
    accordance with EN ISO 10848-1, whose 7.3.5 bounds how short it can be in
    a one-third-octave band (see
    :func:`~phonometry.building.total_loss_factor`).

    :param frequency: Band centre frequency ``f``, in hertz (scalar or per band).
    :param reverberation_time: Structural reverberation time ``Ts``, in s.
    :return: The loss factor ``eta`` (dimensionless) per band. A ``float`` for a number,
        an array for a sequence or an array, a zero-dimensional one included.
    :raises TypeError: if ``frequency`` or ``reverberation_time`` holds a text or a
        value that is not a real number.
    :warns ReverberationTimeWarning: when ``reverberation_time`` is not above
        ``70/(4 f)`` in a band (ISO 10848-1:2017, 7.3.5).
    """
    f = real_array(frequency, "frequency")
    ts = real_array(reverberation_time, "reverberation_time")
    return as_float_or_array(
        _advised_loss_factor(ts, f, argument="reverberation_time"),
        like=(frequency,),
    )


@overload
def structure_borne_power_level[S1: RealScalar, S2: RealScalar, S3: RealScalar](
    velocity_level: S1,
    mass_per_area: float,
    area: float,
    loss_factor: S2,
    *,
    frequency: S3,
    reference_velocity: float = ...,
) -> float: ...


@overload
def structure_borne_power_level[
    V: RealValues,
    A2: NumericArrayLike,
    A3: NumericArrayLike,
](
    velocity_level: V,
    mass_per_area: float,
    area: float,
    loss_factor: A2,
    *,
    frequency: A3,
    reference_velocity: float = ...,
) -> NDArray[np.float64]: ...


@overload
def structure_borne_power_level[S1: RealScalar, V: RealValues, A3: NumericArrayLike](
    velocity_level: S1,
    mass_per_area: float,
    area: float,
    loss_factor: V,
    *,
    frequency: A3,
    reference_velocity: float = ...,
) -> NDArray[np.float64]: ...


@overload
def structure_borne_power_level[S1: RealScalar, S2: RealScalar, V: RealValues](
    velocity_level: S1,
    mass_per_area: float,
    area: float,
    loss_factor: S2,
    *,
    frequency: V,
    reference_velocity: float = ...,
) -> NDArray[np.float64]: ...


@overload
def structure_borne_power_level[
    A1: NumericArrayLike,
    A2: NumericArrayLike,
    A3: NumericArrayLike,
](
    velocity_level: A1,
    mass_per_area: float,
    area: float,
    loss_factor: A2,
    *,
    frequency: A3,
    reference_velocity: float = ...,
) -> float | NDArray[np.float64]: ...


def structure_borne_power_level(
    velocity_level: NumericArrayLike,
    mass_per_area: float,
    area: float,
    loss_factor: NumericArrayLike,
    *,
    frequency: NumericArrayLike,
    reference_velocity: float = _REFERENCE_VELOCITY,
) -> float | NDArray[np.float64]:
    r"""Structure-borne power injected into the reception plate (EN 15657, Formula 14).

    The power a resonant reception plate dissipates, expressed as a level re
    1 pW:

    .. math::

       L_\mathrm{Ws} = 10 \log_{10}\frac{2 \pi f \eta\, m S}{f_0 m_0 S_0} + L_\mathrm{v}
       + 10 \log_{10}\frac{v_0^2}{P_0}

    With the EN 15657 reference :math:`v_0 = 10^{-9}` m/s the last term is
    -60 dB.

    .. note::
        This is the power injected into *this particular plate*, not a source
        descriptor: do **not** feed it into EN 12354-5 as the characteristic
        level ``L_Ws,c``. Convert it first via
        :func:`equivalent_blocked_force_level` (Formula 15) and
        :func:`characteristic_reception_plate_power` (Formula 17), then apply
        the EN 12354-5 Annex I mobility correction
        (:func:`phonometry.building.installed_power_from_reception_plate`).

    :param velocity_level: Spatial mean plate velocity level ``L_v`` (scalar or
        per band), in dB re ``v0``.
    :param frequency: Band centre frequency ``f``, in hertz (scalar or array).
    :param mass_per_area: Plate mass per unit area ``m``, in kg/m^2 (> 0).
    :param area: Plate area ``S``, in m^2 (> 0).
    :param loss_factor: Plate loss factor ``eta`` (scalar or per band, > 0).
    :param reference_velocity: Velocity reference ``v0`` (Default: 1e-9 m/s).
    :return: The structure-borne sound power level ``L_Ws``, in dB re 1 pW. A ``float``
        when ``velocity_level``, ``loss_factor`` and ``frequency`` are all numbers, an
        array when one of them is a sequence or an array, a zero-dimensional one
        included.
    :raises ValueError: for a non-positive mass, area or reference, a
        frequency or loss factor that is not positive and finite, a
        non-finite velocity level, or per-band inputs whose shapes do not
        broadcast together.
    :raises TypeError: if ``area``, ``mass_per_area`` or ``reference_velocity`` is not a
        single number, or ``frequency``, ``loss_factor`` or ``velocity_level`` holds a
        text or a value that is not a real number.
    """
    mass_per_area = require_positive(mass_per_area, "mass_per_area")
    area = require_positive(area, "area")
    reference_velocity = require_positive(reference_velocity, "reference_velocity")
    f = real_array(frequency, "frequency")
    if not np.all(np.isfinite(f)) or np.any(f <= 0.0):
        msg = "'frequency' must contain positive, finite values."
        raise ValueError(msg)
    lv = real_array(velocity_level, "velocity_level")
    if not np.all(np.isfinite(lv)):
        msg = "'velocity_level' must contain only finite values."
        raise ValueError(msg)
    eta = real_array(loss_factor, "loss_factor")
    if not np.all(np.isfinite(eta)) or np.any(eta <= 0.0):
        msg = "'loss_factor' must contain positive, finite values."
        raise ValueError(msg)
    try:
        np.broadcast_shapes(lv.shape, f.shape, eta.shape)
    except ValueError:
        msg = (
            "'velocity_level', 'frequency' and 'loss_factor' must broadcast "
            f"together; got shapes {lv.shape}, {f.shape} and {eta.shape}."
        )
        raise ValueError(msg) from None
    offset = 10.0 * np.log10(reference_velocity**2 / _REFERENCE_SOUND_POWER)
    lw = 10.0 * np.log10(2.0 * np.pi * f * eta * mass_per_area * area) + lv + offset
    return as_float_or_array(lw, like=(velocity_level, loss_factor, frequency))


@dataclass(frozen=True)
class StructureBornePowerResult(OwnsArrays):
    """Structure-borne sound power injected into a reception plate (EN 15657).

    The power level is specific to the measured plate; derive the
    plate-independent source quantities with
    :func:`equivalent_blocked_force_level` and
    :func:`characteristic_reception_plate_power` before using EN 12354-5.

    :ivar frequencies: Band centre frequencies, in hertz, or ``None``.
    :ivar power_level: Reception-plate injected power level ``L_Ws`` per band,
        in dB re 1 pW (Formula 14).
    :ivar velocity_level: Spatial mean plate velocity level ``L_v`` per band, dB.
    :ivar loss_factor: Plate loss factor ``eta`` per band.
    :ivar mass_per_area: Plate mass per unit area ``m``, in kg/m^2.
    :ivar area: Plate area ``S``, in m^2.
    """

    power_level: NDArray[np.float64]
    velocity_level: NDArray[np.float64]
    loss_factor: NDArray[np.float64]
    mass_per_area: float
    area: float
    frequencies: NDArray[np.float64] | None = None

    def __post_init__(self) -> None:
        """Reject a plate result whose per-band quantities disagree.

        The EN 15657 fiche prints ``Lv``, ``eta`` and ``L_Ws`` as columns of
        one band table whose row count comes from ``L_Ws`` alone, and reads
        every other column at those same row indices. A companion array one
        entry longer is therefore not refused: whatever sits past the last row
        is dropped, and a surplus entry ahead of the others carries the whole
        column one band out of step with the labels beside it, so each printed
        value belongs to its neighbour's band. ``frequencies`` decides more
        than its own column: the band fraction is read off its first two
        entries and settles whether the sheet calls its rows octave or
        one-third-octave bands and rules them off in octave triplets, so a
        surplus entry at the head of it regroups every band the sheet shows.

        The two plate scalars are held positive and finite beside the length
        checks: every producer already refuses anything else
        (:func:`reception_plate_power` routes ``mass_per_area`` and ``area``
        through :func:`structure_borne_power_level`, which validates both), so
        a NaN here can only be planted by hand, and the fiche would print it
        verbatim in the accredited extended-result line
        (``Plate mass per area m = nan kg/m2``) without a word.

        :raises ValueError: if any per-band quantity disagrees with the rest,
            or ``mass_per_area`` or ``area`` is not positive and finite.
        :raises TypeError: if ``area`` or ``mass_per_area`` is not a single number.
        """
        require_ranks(
            self,
            power_level=1,
            velocity_level=1,
            loss_factor=1,
            frequencies=1,
        )
        require_same_length(
            self, "power_level", "velocity_level", "loss_factor", "frequencies"
        )
        require_positive(self.mass_per_area, "mass_per_area")
        require_positive(self.area, "area")

    @property
    def total_level(self) -> float:
        r"""Band-summed power level :math:`10 \log_{10}(\sum 10^{0.1 L_\mathrm{Ws}})`,
        in dB.
        """
        lw = np.asarray(self.power_level, dtype=np.float64)
        return float(10.0 * np.log10(np.sum(10.0 ** (0.1 * lw))))

    def plot(
        self, ax: Axes | None = None, *, language: Language = "en", **kwargs: Any
    ) -> Axes:
        """Plot the characteristic structure-borne power level per band.

        Requires matplotlib (the ``[plot]`` extra); returns the
        :class:`~matplotlib.axes.Axes`.

        :param language: The language of the labels: ``"en"`` or ``"es"``.
        """
        from ..._i18n import check_language
        from ..._plot.building import plot_structure_borne_power

        check_language(language)
        return plot_structure_borne_power(self, ax=ax, language=language, **kwargs)

    def report(
        self,
        path: str | os.PathLike[str],
        *,
        metadata: ReportMetadata | None = None,
        engine: ReportEngine = "reportlab",
        verbose: bool = False,
        language: Language = "en",
    ) -> str:
        """Render an EN 15657 structure-borne sound power fiche to ``path``.

        Writes a one-page reception-plate characterization sheet: the
        standard-basis line naming the UNE-EN 15657:2018 reception-plate method
        (Formula 14), an optional metadata header (client, source equipment,
        test environment, instrumentation, climate, date), a per-band table
        (nominal octave/one-third-octave frequency, the spatial mean plate
        velocity level ``Lv`` and the injected structure-borne sound power
        level ``L_Ws``), the ``L_Ws(f)`` spectrum with a nominal band axis, the
        boxed band-summed total ``L_Ws`` (dB re 1 pW) with the plate mass per
        area ``m`` and area ``S``, an optional verdict row against a declared
        limit, and a basis strip stating Formula 14 and the conversion to the
        plate-independent source quantities (Formulae 15/17) required before
        EN 12354-5.

        :param path: Destination path of the PDF file.
        :param metadata: Optional :class:`~phonometry.ReportMetadata` supplying
            the header (``client``, ``specimen`` the source equipment,
            ``test_room`` the test environment, ``instrumentation``,
            ``temperature_c``, ``relative_humidity_percent``, ``pressure``,
            ``test_date``), the footer identity (``laboratory``, ``operator``,
            ``report_id``, ``notes``) and, via ``requirement``, a declared
            upper limit on the total ``L_Ws`` (lower is better). The plate mass
            and area come from the result itself.
        :param engine: Rendering back end; only ``"reportlab"`` is supported.
        :param verbose: When ``True`` the per-band table adds the plate loss
            factor ``eta`` column.
        :param language: Fiche language: ``"en"`` (default) or ``"es"``.
        :return: The written ``path`` as a :class:`str`.
        :raises ValueError: If ``engine`` is not ``"reportlab"`` or ``language``
            is unknown.
        :raises ImportError: If reportlab (or, for the figure, matplotlib) is
            not installed (the ``[report]`` extra).
        """
        from ..._i18n import check_language

        check_language(language)
        check_engine(engine)
        from ..._report.en15657 import render_structure_borne_power_report

        return render_structure_borne_power_report(
            self, path, metadata=metadata, verbose=verbose, language=language
        )


def reception_plate_power(
    velocity_level: NumericArrayLike,
    mass_per_area: float,
    area: float,
    *,
    frequency: NumericArrayLike,
    loss_factor: NumericArrayLike | None = None,
    reverberation_time: NumericArrayLike | None = None,
) -> StructureBornePowerResult:
    r"""Reception-plate injected structure-borne sound power (EN 15657, clause 7).

    Provide the plate loss factor directly, or its structural reverberation
    time ``Ts`` (from which :math:`\eta = 2.2/(f\, T_\mathrm{s})` is computed,
    Formula 13).
    The result is the power injected into *this* plate (Formula 14); see the
    module docstring for the conversion chain to the EN 12354-5 source
    quantities.

    :param velocity_level: Spatial mean plate velocity level ``L_v`` (per band),
        in dB re 1e-9 m/s (see :func:`spatial_mean_velocity_level`).
    :param frequency: Band centre frequency ``f``, in hertz (scalar or per band).
    :param mass_per_area: Plate mass per unit area ``m``, in kg/m^2 (> 0).
    :param area: Plate area ``S``, in m^2 (> 0).
    :param loss_factor: Plate loss factor ``eta`` (per band), or ``None`` to
        derive it from ``reverberation_time``.
    :param reverberation_time: Structural reverberation time ``Ts``, in s, used
        when ``loss_factor`` is ``None``.
    :return: The :class:`StructureBornePowerResult`.
    :raises ValueError: if neither ``loss_factor`` nor ``reverberation_time``
        is given, or if ``velocity_level`` or ``loss_factor`` is neither a
        scalar nor one value per band.
    :raises TypeError: if ``frequency``, ``loss_factor`` or ``velocity_level`` holds a
        text or a value that is not a real number.
    :warns ReverberationTimeWarning: when ``reverberation_time`` is not above
        ``70/(4 f)`` in a band (ISO 10848-1:2017, 7.3.5; see
        :func:`plate_loss_factor`).
    """
    freq = np.atleast_1d(real_array(frequency, "frequency"))
    lv = require_per_band(velocity_level, "velocity_level", freq, "frequency")
    # The advisory on the plate's reverberation time waits for the level: a
    # refusal reached after it is still what the caller meets under -W error.
    with advisories_held():
        if loss_factor is not None:
            eta = require_per_band(loss_factor, "loss_factor", freq, "frequency")
        elif reverberation_time is not None:
            eta = np.asarray(
                plate_loss_factor(
                    frequency=freq, reverberation_time=reverberation_time
                ),
                dtype=np.float64,
            )
        else:
            msg = "provide either 'loss_factor' or 'reverberation_time'."
            raise ValueError(msg)
        lw = structure_borne_power_level(
            lv, frequency=freq, mass_per_area=mass_per_area, area=area, loss_factor=eta
        )
    return StructureBornePowerResult(
        power_level=np.asarray(lw, dtype=np.float64),
        velocity_level=lv,
        loss_factor=eta,
        mass_per_area=float(mass_per_area),
        area=float(area),
        frequencies=freq,
    )


@overload
def equivalent_blocked_force_level[S1: RealScalar, S2: ComplexScalar](
    power_level: S1,
    plate_mobility: S2,
) -> float: ...


@overload
def equivalent_blocked_force_level[V: RealValues, A2: NumericArrayLike](
    power_level: V,
    plate_mobility: A2,
) -> NDArray[np.float64]: ...


@overload
def equivalent_blocked_force_level[S1: RealScalar, V: ComplexValues](
    power_level: S1,
    plate_mobility: V,
) -> NDArray[np.float64]: ...


@overload
def equivalent_blocked_force_level[A1: NumericArrayLike, A2: NumericArrayLike](
    power_level: A1,
    plate_mobility: A2,
) -> float | NDArray[np.float64]: ...


def equivalent_blocked_force_level(
    power_level: NumericArrayLike,
    plate_mobility: NumericArrayLike,
) -> float | NDArray[np.float64]:
    r"""Equivalent blocked force level, squared (UNE-EN 15657:2018, Formula 15).

    :math:`L_\mathrm{Fb,eq} = L_\mathrm{Ws,low}
    - 10 \log_{10}(\operatorname{Re}\{Y_\mathrm{R,low,eq}\}/Y_0)`
    in dB re :math:`F_0 = 10^{-6}` N,
    from the power injected into the *low-mobility* reception plate
    (Formula 14) and the equivalent point mobility of that plate (the
    arithmetic mean of Re{Y} over the contact points, Formula 16).

    :param power_level: Injected power level ``L_Ws,low`` (per band), in dB re
        1 pW (see :func:`structure_borne_power_level`).
    :param plate_mobility: Equivalent plate mobility ``Y_R,low,eq`` (per
        band), in m/(N.s); complex values use their real part (Formula 16).
    :return: The equivalent blocked force level ``L_Fb,eq``, in dB re 1e-6 N. A
        ``float`` when ``power_level`` and ``plate_mobility`` are both numbers, an array
        when either is a sequence or an array, a zero-dimensional one included.
    :raises ValueError: if ``power_level`` is not finite,
        ``Re{plate_mobility}`` is not positive and finite, or the two shapes
        do not broadcast together.
    :raises TypeError: if ``power_level`` holds a text or a value that is not a real
        number, or ``plate_mobility`` holds a text or a value that is not a number.
    """
    lw = real_array(power_level, "power_level")
    if not np.all(np.isfinite(lw)):
        msg = "'power_level' must contain only finite values."
        raise ValueError(msg)
    y = complex_array(plate_mobility, "plate_mobility")
    y_re = np.real(y)
    if (
        not np.all(np.isfinite(y.real))
        or not np.all(np.isfinite(y.imag))
        or np.any(y_re <= 0.0)
    ):
        msg = "'plate_mobility' must be finite with a positive real part."
        raise ValueError(msg)
    try:
        np.broadcast_shapes(lw.shape, y.shape)
    except ValueError:
        msg = (
            "'power_level' and 'plate_mobility' must broadcast together; "
            f"got shapes {lw.shape} and {y.shape}."
        )
        raise ValueError(msg) from None
    return as_float_or_array(
        lw - 10.0 * np.log10(y_re / _REFERENCE_MOBILITY),
        like=(power_level, plate_mobility),
    )


@overload
def characteristic_reception_plate_power[S: RealScalar](
    blocked_force_level: S,
    *,
    characteristic_mobility: float = ...,
) -> float: ...


@overload
def characteristic_reception_plate_power[V: RealValues](
    blocked_force_level: V,
    *,
    characteristic_mobility: float = ...,
) -> NDArray[np.float64]: ...


@overload
def characteristic_reception_plate_power[A: NumericArrayLike](
    blocked_force_level: A,
    *,
    characteristic_mobility: float = ...,
) -> float | NDArray[np.float64]: ...


def characteristic_reception_plate_power(
    blocked_force_level: NumericArrayLike,
    *,
    characteristic_mobility: float = _CHARACTERISTIC_PLATE_MOBILITY,
) -> float | NDArray[np.float64]:
    r"""Characteristic reception-plate power level (UNE-EN 15657:2018, Formula 17).

    :math:`L_\mathrm{Wsn} = L_\mathrm{Fb,eq} + 10 \log_{10}(|Y_{\mathrm{R},\infty,\mathrm{low}}|/Y_0)`
    with the characteristic mobility of the standard 10 cm concrete reception
    plate :math:`Y_{\mathrm{R},\infty,\mathrm{low}} = 5 \cdot 10^{-6}` m/(N.s) (clause 7.2.4) and
    :math:`Y_0 = 1` m/(N.s). This is the plate-independent source power level
    ``L_Ws,n`` that EN 12354-5 consumes (its Annex I mobility correction
    :func:`phonometry.building.installed_power_from_reception_plate` then
    refers it to the actual receiver).

    :param blocked_force_level: Equivalent blocked force level ``L_Fb,eq``
        (per band), in dB re 1e-6 N (see
        :func:`equivalent_blocked_force_level`).
    :param characteristic_mobility: ``Y_R,inf,low``, in m/(N.s)
        (Default: 5e-6, clause 7.2.4).
    :return: The characteristic power level ``L_Wsn``, in dB re 1 pW. A ``float`` for a
        number, an array for a sequence or an array, a zero-dimensional one included.
    :raises ValueError: for a non-positive characteristic mobility.
    :raises TypeError: if ``characteristic_mobility`` is not a single number, or
        ``blocked_force_level`` holds a text or a value that is not a real number.
    """
    characteristic_mobility = require_positive(
        characteristic_mobility, "characteristic_mobility"
    )
    lf = real_array(blocked_force_level, "blocked_force_level")
    return as_float_or_array(
        lf + 10.0 * np.log10(characteristic_mobility / _REFERENCE_MOBILITY),
        like=(blocked_force_level,),
    )


@overload
def equivalent_free_velocity_level[S1: RealScalar, S2: ComplexScalar](
    power_level: S1,
    plate_mobility: S2,
) -> float: ...


@overload
def equivalent_free_velocity_level[V: RealValues, A2: NumericArrayLike](
    power_level: V,
    plate_mobility: A2,
) -> NDArray[np.float64]: ...


@overload
def equivalent_free_velocity_level[S1: RealScalar, V: ComplexValues](
    power_level: S1,
    plate_mobility: V,
) -> NDArray[np.float64]: ...


@overload
def equivalent_free_velocity_level[A1: NumericArrayLike, A2: NumericArrayLike](
    power_level: A1,
    plate_mobility: A2,
) -> float | NDArray[np.float64]: ...


def equivalent_free_velocity_level(
    power_level: NumericArrayLike,
    plate_mobility: NumericArrayLike,
) -> float | NDArray[np.float64]:
    r"""Equivalent free velocity level of the source (UNE-EN 15657:2018, Formula 18).

    :math:`L_\mathrm{vf,eq} = L_\mathrm{Ws,high} + 10 \log_{10}\left( |Y_\mathrm{R,high,eq}|^2 /
    (\operatorname{Re}\{Y_\mathrm{R,high,eq}\}\, Y_0) \right) + 60~\text{dB}`
    in dB re 1e-9 m/s, from the power injected into the
    *high-mobility* reception plate and its equivalent (complex) point
    mobility. The plus sign follows the printed formula and the physics
    (:math:`v_\mathrm{f}^2 = P |Y|^2 / \operatorname{Re}\{Y\}`); it is what makes
    Formulae (15) and (18)
    combine through Formula (19) into :math:`|Y_\mathrm{S,eq}| = v_\mathrm{f} / F_\mathrm{b}`.

    :param power_level: Injected power level ``L_Ws,high`` (per band), in dB
        re 1 pW.
    :param plate_mobility: Equivalent plate mobility ``Y_R,high,eq`` (per
        band, complex), in m/(N.s).
    :return: The equivalent free velocity level ``L_vf,eq``, in dB re 1e-9 m/s. A
        ``float`` when ``power_level`` and ``plate_mobility`` are both numbers, an array
        when either is a sequence or an array, a zero-dimensional one included.
    :raises ValueError: if ``power_level`` is not finite,
        ``Re{plate_mobility}`` is not positive and finite, or the two shapes
        do not broadcast together.
    :raises TypeError: if ``power_level`` holds a text or a value that is not a real
        number, or ``plate_mobility`` holds a text or a value that is not a number.
    """
    lw = real_array(power_level, "power_level")
    if not np.all(np.isfinite(lw)):
        msg = "'power_level' must contain only finite values."
        raise ValueError(msg)
    y = complex_array(plate_mobility, "plate_mobility")
    y_re = np.real(y)
    if (
        not np.all(np.isfinite(y.real))
        or not np.all(np.isfinite(y.imag))
        or np.any(y_re <= 0.0)
    ):
        msg = "'plate_mobility' must be finite with a positive real part."
        raise ValueError(msg)
    try:
        np.broadcast_shapes(lw.shape, y.shape)
    except ValueError:
        msg = (
            "'power_level' and 'plate_mobility' must broadcast together; "
            f"got shapes {lw.shape} and {y.shape}."
        )
        raise ValueError(msg) from None
    term = np.abs(y) ** 2 / (y_re * _REFERENCE_MOBILITY)
    return as_float_or_array(
        lw + 10.0 * np.log10(term) + 60.0, like=(power_level, plate_mobility)
    )


@overload
def source_mobility_from_levels[S1: RealScalar, S2: RealScalar](
    free_velocity_level: S1,
    blocked_force_level: S2,
) -> float: ...


@overload
def source_mobility_from_levels[V: RealValues, A2: NumericArrayLike](
    free_velocity_level: V,
    blocked_force_level: A2,
) -> NDArray[np.float64]: ...


@overload
def source_mobility_from_levels[S1: RealScalar, V: RealValues](
    free_velocity_level: S1,
    blocked_force_level: V,
) -> NDArray[np.float64]: ...


@overload
def source_mobility_from_levels[A1: NumericArrayLike, A2: NumericArrayLike](
    free_velocity_level: A1,
    blocked_force_level: A2,
) -> float | NDArray[np.float64]: ...


def source_mobility_from_levels(
    free_velocity_level: NumericArrayLike,
    blocked_force_level: NumericArrayLike,
) -> float | NDArray[np.float64]:
    r"""Equivalent source mobility magnitude (UNE-EN 15657:2018, Formula 19).

    :math:`|Y_\mathrm{S,eq}|^2 / Y_0^2 = 10^{(L_\mathrm{vf,eq} - L_\mathrm{Fb,eq})/10} \cdot
    10^{-6}`, the ratio
    of the free-velocity (re 1e-9 m/s) and blocked-force (re 1e-6 N)
    references makes the constant
    :math:`(10^{-9}/10^{-6})^2 = 10^{-6}`.

    :param free_velocity_level: Equivalent free velocity level ``L_vf,eq``
        (per band), in dB re 1e-9 m/s (Formula 10 or 18).
    :param blocked_force_level: Equivalent blocked force level ``L_Fb,eq``
        (per band), in dB re 1e-6 N (Formula 15).
    :return: The source mobility magnitude ``|Y_S,eq|``, in m/(N.s). A ``float`` when
        ``free_velocity_level`` and ``blocked_force_level`` are both numbers, an array
        when either is a sequence or an array, a zero-dimensional one included.
    :raises ValueError: for a non-finite level, or two shapes that do not
        broadcast together.
    :raises TypeError: if ``blocked_force_level`` or ``free_velocity_level`` holds a
        text or a value that is not a real number.
    """
    lv = real_array(free_velocity_level, "free_velocity_level")
    lf = real_array(blocked_force_level, "blocked_force_level")
    if not np.all(np.isfinite(lv)):
        msg = "'free_velocity_level' must contain only finite values."
        raise ValueError(msg)
    if not np.all(np.isfinite(lf)):
        msg = "'blocked_force_level' must contain only finite values."
        raise ValueError(msg)
    try:
        np.broadcast_shapes(lv.shape, lf.shape)
    except ValueError:
        msg = (
            "'free_velocity_level' and 'blocked_force_level' must broadcast "
            f"together; got shapes {lv.shape} and {lf.shape}."
        )
        raise ValueError(msg) from None
    return as_float_or_array(
        _REFERENCE_MOBILITY
        * np.sqrt(10.0 ** ((lv - lf) / 10.0) * _MOBILITY_LEVEL_CONSTANT),
        like=(free_velocity_level, blocked_force_level),
    )


def mean_free_velocity_level(levels: NumericArrayLike) -> float:
    r"""Mean free velocity level over positions (ISO 9611:1996, equation (9)).

    :math:`\overline{L}_{vx} = 10 \log_{10}\left[ \frac{1}{N} \sum 10^{L_{vxi}/10}
    \right]`, the energy mean of the
    free-velocity levels measured at the ``N`` contact/attachment points of
    one direction ``x``, each in dB re the ISO 9611 free-velocity reference
    :math:`v_0 = 5 \cdot 10^{-8}` m/s (clause 7). The arithmetic is the
    energetic average
    (identical to EN 15657 Formula 12, :func:`spatial_mean_velocity_level`);
    only the reference differs.

    :param levels: Free velocity levels ``Lvxi`` at the ``N`` positions, in
        dB re 5e-8 m/s.
    :return: The mean free velocity level, in dB re 5e-8 m/s.
    :raises ValueError: for an empty, multi-dimensional or non-finite input.
    """
    return spatial_mean_velocity_level(levels)
