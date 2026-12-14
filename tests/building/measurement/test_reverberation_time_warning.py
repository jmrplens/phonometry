#  Copyright (c) 2026. Jose Manuel Requena Plens
"""A reverberation time too short for its band filter, in every function that takes one.

The limits are the printed ones and are computed here from the clauses, not
from the library: ``B T > 4`` with ``B = 0.23 fc`` for a one-third-octave
filter and ``B = 0.71 fc`` for an octave one (ISO 3382-2:2008, 7.1 and the
NOTE to 7.3), and ``Ts > 70/(4 f)`` for a structural reverberation time in a
one-third-octave band (ISO 10848-1:2017, 7.3.5). Each function is called
once under the limit, where it warns once at this file, and once above it,
where the configuration's error filter would raise on any warning.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np
import pytest
import reference_data as ref
from reference_data import service_equipment as service_ref

from phonometry import building
from phonometry.building import ReverberationTimeWarning

if TYPE_CHECKING:
    from collections.abc import Callable

_THIRDS = np.array(
    [50.0, 63.0, 80.0, 100.0, 125.0, 160.0, 200.0, 250.0, 315.0, 400.0, 500.0]
)
_OCTAVES = np.array([125.0, 250.0, 500.0, 1000.0, 2000.0])
_N = _THIRDS.size
_L1 = np.full(_N, 90.0)
_L2 = np.full(_N, 50.0)

#: T at B T = 4 in the 100 Hz one-third-octave band: 4 / (0.23 * 100) s.
_ROOM_LIMIT_100 = 4.0 / (0.23 * 100.0)
#: Ts at 70/(4 f) in the 100 Hz band, in s.
_STRUCTURE_LIMIT_100 = 70.0 / (4.0 * 100.0)
_BAND_100 = int(np.flatnonzero(_THIRDS == 100.0)[0])

_I1_BANDS = np.asarray([row[0] for row in ref.ISO10140_5_TABLE_I1])
_I1_ETA_REF = 10.0 ** (np.asarray([row[1] for row in ref.ISO10140_5_TABLE_I1]) / 10.0)
_I1_LEVEL = np.asarray([row[2] for row in ref.ISO10140_5_TABLE_I1])

_SERVICE_THIRDS = np.array([row[0] for row in service_ref.ISO16032_TABLE_A1_THIRD])


def _room_times(at_100_hz: float) -> np.ndarray:
    """Half a second in every band, and ``at_100_hz`` in the 100 Hz one."""
    times = np.full(_N, 0.5)
    times[_BAND_100] = at_100_hz
    return times


def _structure_times(at_100_hz: float) -> np.ndarray:
    """The same for a structure: 0.5 s clears 70/(4 f) from 50 Hz up."""
    return _room_times(at_100_hz)


def _corners() -> np.ndarray:
    return np.array(
        [
            [56.0, 58.0, 54.0],
            [55.0, 60.0, 53.0],
            [54.0, 57.0, 56.0],
            [53.0, 56.0, 55.0],
        ]
    )


# --- The room: B T > 4 (ISO 3382-2:2008, 7.3, NOTE) ---------------------------


def _airborne(times: np.ndarray) -> object:
    return building.airborne_insulation(
        _L1, _L2, times, area=10.0, volume=50.0, frequencies=_THIRDS
    )


def _impact(times: np.ndarray) -> object:
    return building.impact_insulation(_L2, times, volume=50.0, frequencies=_THIRDS)


def _facade(times: np.ndarray) -> object:
    return building.facade_insulation(_L1, _L2, times, volume=50.0, frequencies=_THIRDS)


def _heavy_impact(times: np.ndarray) -> object:
    return building.standardized_max_impact_level(_L2, 50.0, times, frequencies=_THIRDS)


def _rain(times: np.ndarray) -> object:
    return building.rainfall_sound(
        _L2, times, frequencies=_THIRDS, volume=60.0, excited_area_m2=1.875
    )


_ROOM_CALLS = {
    "airborne_insulation": (_airborne, "t2"),
    "impact_insulation": (_impact, "t2"),
    "facade_insulation": (_facade, "t2"),
    "standardized_max_impact_level": (_heavy_impact, "reverberation_time"),
    "rainfall_sound": (_rain, "reverberation_time"),
}


@pytest.mark.parametrize("function", sorted(_ROOM_CALLS))
def test_a_room_time_under_b_t_of_4_warns_once_at_the_caller(function: str) -> None:
    call, argument = _ROOM_CALLS[function]
    pattern = (
        rf"^'{argument}' in the 100 Hz one-third-octave band is 0\.173 s.*B T = 3\.98 "
    )
    times = _room_times(0.995 * _ROOM_LIMIT_100)
    with pytest.warns(ReverberationTimeWarning, match=pattern) as caught:
        call(times)
    assert len(caught) == 1
    assert caught[0].filename == __file__


@pytest.mark.parametrize("function", sorted(_ROOM_CALLS))
def test_a_room_time_above_b_t_of_4_is_not_advised_on(function: str) -> None:
    call, _ = _ROOM_CALLS[function]
    call(_room_times(1.005 * _ROOM_LIMIT_100))


def test_a_typical_room_under_the_forward_limit_is_not_advised_on() -> None:
    """T = 0.5 s at 100 Hz is B T = 11.5: under 16, reliable with time reversal."""
    assert 0.23 * 100.0 * 0.5 < 16.0
    _airborne(np.full(_N, 0.5))


def test_without_the_band_centres_there_is_no_bandwidth_to_judge() -> None:
    building.airborne_insulation(_L1, _L2, np.full(_N, 0.01), area=10.0, volume=50.0)
    building.standardized_max_impact_level(_L2, 50.0, np.full(_N, 0.01))


def test_octave_bands_are_judged_with_the_octave_bandwidth() -> None:
    """0.1 s at 125 Hz: B T = 8.9 in an octave, 2.9 in a third of one."""
    levels = np.full(_OCTAVES.size, 50.0)
    times = np.full(_OCTAVES.size, 0.1)
    building.impact_insulation(levels, times, volume=50.0, frequencies=_OCTAVES)
    limit = 4.0 / (0.71 * 125.0)
    times[0] = 0.99 * limit
    with pytest.warns(
        ReverberationTimeWarning, match=r"in the 125 Hz octave band.*B = 0\.71 f"
    ):
        building.impact_insulation(levels, times, volume=50.0, frequencies=_OCTAVES)


def test_the_bands_the_low_frequency_procedure_answered_are_not_judged_again() -> None:
    """The 50 Hz, 63 Hz and 80 Hz entries hold the 63 Hz octave time there."""
    procedure = building.LowFrequencyProcedure(
        volume=18.0, corner_levels=_corners(), reverberation_63_octave=0.2
    )
    # 0.2 s is B T = 8.9 through the 63 Hz octave filter, and would be
    # B T = 2.3 through the 50 Hz one-third-octave one.
    assert 0.71 * 63.0 * 0.2 > 4.0 > 0.23 * 50.0 * 0.2
    res = building.impact_insulation(
        _L2,
        np.full(_N, 0.5),
        volume=18.0,
        frequencies=_THIRDS,
        low_frequency=procedure,
    )
    assert res.low_frequency is not None
    assert res.low_frequency.reverberation_time is not None
    np.testing.assert_array_equal(res.low_frequency.reverberation_time[:3], 0.2)


def test_the_63_hz_octave_time_is_judged_with_its_own_bandwidth() -> None:
    limit = 4.0 / (0.71 * 63.0)
    procedure = building.LowFrequencyProcedure(
        volume=18.0, corner_levels=_corners(), reverberation_63_octave=0.99 * limit
    )
    pattern = r"^'reverberation_63_octave' in the 63 Hz octave band is 0\.0885 s"
    with pytest.warns(ReverberationTimeWarning, match=pattern) as caught:
        building.apply_low_frequency_procedure(
            _L2,
            frequencies=_THIRDS,
            procedure=procedure,
            reverberation_time=np.full(_N, 0.5),
        )
    assert len(caught) == 1
    assert caught[0].filename == __file__
    above = building.LowFrequencyProcedure(
        volume=18.0, corner_levels=_corners(), reverberation_63_octave=1.01 * limit
    )
    building.apply_low_frequency_procedure(
        _L2, frequencies=_THIRDS, procedure=above, reverberation_time=np.full(_N, 0.5)
    )


def _airborne_low(
    times: np.ndarray, procedure: building.LowFrequencyProcedure
) -> object:
    return building.airborne_insulation(
        _L1,
        _L2,
        times,
        area=10.0,
        volume=18.0,
        frequencies=_THIRDS,
        receiver_low_frequency=procedure,
    )


def _impact_low(times: np.ndarray, procedure: building.LowFrequencyProcedure) -> object:
    return building.impact_insulation(
        _L2, times, volume=18.0, frequencies=_THIRDS, low_frequency=procedure
    )


def _facade_low(times: np.ndarray, procedure: building.LowFrequencyProcedure) -> object:
    return building.facade_insulation(
        _L1, _L2, times, volume=18.0, frequencies=_THIRDS, low_frequency=procedure
    )


_LOW_FREQUENCY_CALLS = {
    "airborne_insulation": _airborne_low,
    "impact_insulation": _impact_low,
    "facade_insulation": _facade_low,
}


@pytest.mark.parametrize("function", sorted(_LOW_FREQUENCY_CALLS))
def test_a_short_63_hz_octave_time_reaches_the_caller_of_the_insulation(
    function: str,
) -> None:
    limit = 4.0 / (0.71 * 63.0)
    # The clause's limit, to the three decimals the docstrings give it with.
    assert round(limit, 3) == 0.089
    procedure = building.LowFrequencyProcedure(
        volume=18.0, corner_levels=_corners(), reverberation_63_octave=0.99 * limit
    )
    pattern = (
        r"^'reverberation_63_octave' in the 63 Hz octave band is 0\.0885 s, so "
        r"B T = 3\.96 with B = 0\.71 f [^']*$"
    )
    times = np.full(_N, 0.5)
    with pytest.warns(ReverberationTimeWarning, match=pattern) as caught:
        _LOW_FREQUENCY_CALLS[function](times, procedure)
    assert len(caught) == 1
    assert caught[0].filename == __file__
    above = building.LowFrequencyProcedure(
        volume=18.0, corner_levels=_corners(), reverberation_63_octave=1.01 * limit
    )
    _LOW_FREQUENCY_CALLS[function](times, above)


@pytest.mark.parametrize("function", sorted(_LOW_FREQUENCY_CALLS))
def test_the_octave_time_and_a_third_octave_time_are_one_warning(
    function: str,
) -> None:
    """Both too short in one call: one warning, the 63 Hz octave time first."""
    procedure = building.LowFrequencyProcedure(
        volume=18.0,
        corner_levels=_corners(),
        reverberation_63_octave=0.99 * 4.0 / (0.71 * 63.0),
    )
    pattern = (
        r"^'reverberation_63_octave' in the 63 Hz octave band is 0\.0885 s.* "
        r"'t2' in the 100 Hz one-third-octave band is 0\.173 s, so B T = 3\.98 "
    )
    times = _room_times(0.995 * _ROOM_LIMIT_100)
    with pytest.warns(ReverberationTimeWarning, match=pattern) as caught:
        _LOW_FREQUENCY_CALLS[function](times, procedure)
    assert len(caught) == 1
    assert caught[0].filename == __file__


_THIRDS_WITHOUT_200_HZ = np.array([100.0, 125.0, 160.0, 250.0, 315.0, 400.0])
_OCTAVES_WITHOUT_500_HZ = np.array([125.0, 250.0, 1000.0, 2000.0])


def _gapped_airborne(frequencies: np.ndarray, times: np.ndarray) -> object:
    levels = np.full(frequencies.size, 50.0)
    return building.airborne_insulation(
        levels + 40.0, levels, times, area=10.0, volume=50.0, frequencies=frequencies
    )


def _gapped_impact(frequencies: np.ndarray, times: np.ndarray) -> object:
    return building.impact_insulation(
        np.full(frequencies.size, 50.0), times, volume=50.0, frequencies=frequencies
    )


def _gapped_facade(frequencies: np.ndarray, times: np.ndarray) -> object:
    levels = np.full(frequencies.size, 50.0)
    return building.facade_insulation(
        levels + 40.0, levels, times, volume=50.0, frequencies=frequencies
    )


def _gapped_heavy_impact(frequencies: np.ndarray, times: np.ndarray) -> object:
    return building.standardized_max_impact_level(
        np.full(frequencies.size, 50.0), 50.0, times, frequencies=frequencies
    )


_GAPPED_CALLS = {
    "airborne_insulation": (_gapped_airborne, "t2"),
    "impact_insulation": (_gapped_impact, "t2"),
    "facade_insulation": (_gapped_facade, "t2"),
    "standardized_max_impact_level": (_gapped_heavy_impact, "reverberation_time"),
}


@pytest.mark.parametrize("function", sorted(_GAPPED_CALLS))
def test_a_series_with_a_band_missing_is_still_judged(function: str) -> None:
    call, argument = _GAPPED_CALLS[function]
    times = np.full(_THIRDS_WITHOUT_200_HZ.size, 0.5)
    times[0] = 0.995 * _ROOM_LIMIT_100
    pattern = (
        rf"^'{argument}' in the 100 Hz one-third-octave band is 0\.173 s.*"
        r"B T = 3\.98 with B = 0\.23 f "
    )
    with pytest.warns(ReverberationTimeWarning, match=pattern) as caught:
        call(_THIRDS_WITHOUT_200_HZ, times)
    assert len(caught) == 1
    times[0] = 1.005 * _ROOM_LIMIT_100
    call(_THIRDS_WITHOUT_200_HZ, times)

    # 0.1 s at 125 Hz is B T = 8.9 in an octave: an octave set stays one
    # with a band missing, and is judged with B = 0.71 f.
    octave_times = np.full(_OCTAVES_WITHOUT_500_HZ.size, 0.1)
    call(_OCTAVES_WITHOUT_500_HZ, octave_times)
    octave_times[0] = 0.99 * 4.0 / (0.71 * 125.0)
    with pytest.warns(
        ReverberationTimeWarning, match=r"in the 125 Hz octave band.*B = 0\.71 f"
    ):
        call(_OCTAVES_WITHOUT_500_HZ, octave_times)


@pytest.mark.parametrize("function", sorted(_GAPPED_CALLS))
@pytest.mark.parametrize(
    "frequencies",
    [
        np.array([100.0]),
        np.array([100.0, 200.0, 300.0, 400.0, 500.0]),
        100.0 * 2.0 ** (np.arange(6) / 6.0),
    ],
    ids=["one band", "a constant step in hertz", "sixths of an octave"],
)
def test_frequencies_of_neither_series_have_no_bandwidth_to_judge(
    function: str, frequencies: np.ndarray
) -> None:
    call, _ = _GAPPED_CALLS[function]
    call(frequencies, np.full(frequencies.size, 0.01))


def _service(times: np.ndarray) -> object:
    return building.service_equipment_level(
        np.full(_SERVICE_THIRDS.size, 40.0),
        frequencies=_SERVICE_THIRDS,
        quantity="eq",
        reverberation_time=times,
    )


def test_service_equipment_judges_the_bands_it_standardizes_in() -> None:
    limit_50 = 4.0 / (0.23 * 50.0)
    times = np.full(_SERVICE_THIRDS.size, 0.5)
    # Outside 50 Hz to 5 000 Hz the time is not read, so it is not judged.
    times[_SERVICE_THIRDS < 50.0] = np.nan
    times[_SERVICE_THIRDS > 5000.0] = 1e-6
    _service(times)
    times[_SERVICE_THIRDS == 50.0] = 0.99 * limit_50
    pattern = r"^'reverberation_time' in the 50 Hz one-third-octave band is 0\.344 s"
    with pytest.warns(ReverberationTimeWarning, match=pattern) as caught:
        _service(times)
    assert len(caught) == 1
    assert caught[0].filename == __file__


# --- The structure: Ts > 70/(4 f) (ISO 10848-1:2017, 7.3.5) -------------------


def _loss_factor(times: np.ndarray) -> object:
    return building.total_loss_factor(times, frequencies=_THIRDS)


def _absorption_length(times: np.ndarray) -> object:
    return building.equivalent_absorption_length(12.0, times, frequencies=_THIRDS)


def _plate_loss_factor(times: np.ndarray) -> object:
    return building.plate_loss_factor(times, frequency=_THIRDS)


def _plate_power(times: np.ndarray) -> object:
    return building.reception_plate_power(
        np.full(_N, 80.0),
        25.0,
        1.2,
        frequency=_THIRDS,
        reverberation_time=times,
    )


_STRUCTURE_CALLS = {
    "total_loss_factor": (_loss_factor, "structural_reverberation_time"),
    "equivalent_absorption_length": (
        _absorption_length,
        "structural_reverberation_time",
    ),
    "plate_loss_factor": (_plate_loss_factor, "reverberation_time"),
    "reception_plate_power": (_plate_power, "reverberation_time"),
}


@pytest.mark.parametrize("function", sorted(_STRUCTURE_CALLS))
def test_a_structural_time_under_70_over_4_f_warns_once_at_the_caller(
    function: str,
) -> None:
    call, argument = _STRUCTURE_CALLS[function]
    pattern = (
        rf"^'{argument}' in the 100 Hz one-third-octave band is 0\.174 s: "
        r"not above the 70/\(4 f\) = 0\.175 s that ISO 10848-1:2017, 7\.3\.5"
    )
    times = _structure_times(0.995 * _STRUCTURE_LIMIT_100)
    with pytest.warns(ReverberationTimeWarning, match=pattern) as caught:
        call(times)
    assert len(caught) == 1
    assert caught[0].filename == __file__


@pytest.mark.parametrize("function", sorted(_STRUCTURE_CALLS))
def test_a_structural_time_above_70_over_4_f_is_not_advised_on(function: str) -> None:
    call, _ = _STRUCTURE_CALLS[function]
    call(_structure_times(1.005 * _STRUCTURE_LIMIT_100))


def test_a_time_under_formula_20_alone_is_not_advised_on() -> None:
    """Ts = 30/f fails Ts > 70/f and is reliable with the time-reversal technique."""
    eta = building.total_loss_factor(30.0 / _THIRDS, frequencies=_THIRDS)
    np.testing.assert_allclose(eta, 2.2 / 30.0)


def test_the_vibration_reduction_index_warns_once_for_its_two_times() -> None:
    short = _structure_times(0.5 * _STRUCTURE_LIMIT_100)
    with pytest.warns(
        ReverberationTimeWarning,
        match=(
            r"^'structural_reverberation_time_i' in the 100 Hz.* "
            r"'structural_reverberation_time_j' in the 100 Hz"
        ),
    ) as caught:
        building.vibration_reduction_index(
            np.full(_N, 12.0),
            4.0,
            10.0,
            12.0,
            frequencies=_THIRDS,
            structural_reverberation_time_i=short,
            structural_reverberation_time_j=short,
        )
    assert len(caught) == 1
    assert caught[0].filename == __file__
    building.vibration_reduction_index(
        np.full(_N, 12.0),
        4.0,
        10.0,
        12.0,
        frequencies=_THIRDS,
        structural_reverberation_time_i=np.full(_N, 0.5),
        structural_reverberation_time_j=np.full(_N, 0.5),
    )


def test_the_reference_pane_of_table_i1_is_not_advised_on() -> None:
    """The pane ISO 10140-5 prints sits between the two limits of 7.3.5.

    Its loss factors give f Ts from 22 at 100 Hz to 220 at 5 kHz: at or under
    the 70 of the forward analysis in ten of the eighteen bands, and above
    the 17.5 of the time-reversal technique in all of them.
    """
    t_s = 2.2 / (_I1_BANDS * _I1_ETA_REF)
    product = _I1_BANDS * t_s
    assert np.count_nonzero(np.round(product, 9) <= 70.0) == 10
    assert product.min() == pytest.approx(22.0)
    assert np.all(product > 70.0 / 4.0)
    res = building.rainfall_reference_correction(_I1_LEVEL, t_s)
    np.testing.assert_allclose(res.correction, 0.0, atol=1e-12)


def test_a_pane_twice_as_lossy_as_the_reference_is_advised_on() -> None:
    """Half the reference time: f Ts = 11 at 100 Hz, under 17.5 up to 200 Hz."""
    t_s = 2.2 / (_I1_BANDS * 2.0 * _I1_ETA_REF)
    pattern = (
        r"^'structural_reverberation_time' in the 100 Hz one-third-octave band "
        r"is 0\.11 s.*The same holds in 3 other bands\.$"
    )
    with pytest.warns(ReverberationTimeWarning, match=pattern) as caught:
        building.rainfall_reference_correction(_I1_LEVEL, t_s)
    assert len(caught) == 1
    assert caught[0].filename == __file__


def test_a_predicted_time_went_through_no_filter() -> None:
    """ISO 12354-1 computes Ts,situ; the limit is about a measured decay."""
    length = building.in_situ_equivalent_absorption_length(
        frequencies=_THIRDS, area=12.0, situ_reverberation_time=np.full(_N, 1e-3)
    )
    measured = 2.2 * np.pi**2 * 12.0 / (1e-3 * 340.0) * np.sqrt(1000.0 / _THIRDS)
    np.testing.assert_allclose(length, measured)


# --- A refusal comes first -----------------------------------------------------

_SHORT_ROOM = _room_times(0.5 * _ROOM_LIMIT_100)
_SHORT_STRUCTURE = _structure_times(0.5 * _STRUCTURE_LIMIT_100)


def _refused_reduction_index() -> None:
    building.vibration_reduction_index(
        np.full(_N, 12.0),
        4.0,
        10.0,
        12.0,
        frequencies=_THIRDS,
        structural_reverberation_time_i=_SHORT_STRUCTURE,
        structural_reverberation_time_j=_SHORT_STRUCTURE,
        modal_overlap=np.full(_N, -1.0),
    )


def _refused_plate_power() -> None:
    building.reception_plate_power(
        np.full(_N, 80.0),
        25.0,
        -1.2,
        frequency=_THIRDS,
        reverberation_time=_SHORT_STRUCTURE,
    )


def _refused_heavy_impact() -> None:
    building.standardized_max_impact_level(
        _L2, 50.0, _SHORT_ROOM, frequencies=_THIRDS, reference_time=-0.5
    )


def _refused_rain() -> None:
    building.rainfall_sound(
        _L2,
        _SHORT_ROOM,
        frequencies=_THIRDS,
        volume=60.0,
        excited_area_m2=1.875,
        reference_correction=np.zeros(3),
    )


def _refused_service_equipment() -> None:
    times = np.full(_SERVICE_THIRDS.size, 0.01)
    building.service_equipment_level(
        np.full(_SERVICE_THIRDS.size, 40.0),
        frequencies=_SERVICE_THIRDS,
        quantity="eq",
        reverberation_time=times,
        volume=-50.0,
    )


def _refused_facade() -> None:
    building.facade_insulation(
        _L1, _L2, _SHORT_ROOM, volume=50.0, area=-1.0, frequencies=_THIRDS
    )


@pytest.mark.parametrize(
    ("call", "refusal"),
    [
        (_refused_reduction_index, r"^'modal_overlap' must contain positive values"),
        (_refused_plate_power, r"^'area' must be positive"),
        (_refused_heavy_impact, r"^'reference_time' must be positive"),
        (_refused_rain, r"^rainfall_sound: 'frequencies' \(11,\), 'reference_corr"),
        (_refused_service_equipment, r"^'volume' must be positive"),
        (_refused_facade, r"^'area' must be positive"),
    ],
)
def test_a_refusal_is_met_before_the_advisory(
    call: Callable[[], None], refusal: str
) -> None:
    """Every warning is an error here, so an advisory raised first would be met."""
    with pytest.raises(ValueError, match=refusal):
        call()
