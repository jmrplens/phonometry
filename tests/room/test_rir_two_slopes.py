#  Copyright (c) 2026. Jose Manuel Requena Plens
"""What the t1 of a second slope changes in the decay times of measured rooms.

ISO 3382-1:2009, 5.3.3 takes t1 where the noise meets "a sloping line
through a representative part of the squared impulse response". The line of a
decay of two slopes is drawn again through the slower one where the band
holds more than twice what its line holds where the two meet the noise, and
the noise is then read where the slower part has died away under it. Both
move the noise a band is read against up to where the clause puts it, and a
band whose decay stands just under the 35 dB, or the 45 dB for T30, that
5.3.2 asks over its background no longer passes for one just over it.

Over the 2346 measured records of the catalogue, in octaves from 63 Hz to
8 kHz with each filtering of the decay and once in broadband, and over 429 of
them in one-third octaves from 50 Hz to 10 kHz with each filtering, 23 values
flagged valid are read no more, or come without their flag, and :data:`LOST`
holds every one of them, the five broadband ones under both filterings, which
read them the same. The other tests hold what is
not a slower part: a background that stands and steps down while the record
runs, as that of the Ely Lady Chapel does, to which the band is read, and that
of St Paul's Hall in its 63 Hz octave, which falls for seconds and is read as
one. The records are read from
the full sets the folders of ``tests/data/rir`` pin and download, and the
tests skip without them.
"""

from __future__ import annotations

import functools
import warnings
from typing import TYPE_CHECKING, Literal, NamedTuple

import numpy as np
import oracle_data
import pytest
import rir_records

from phonometry import PhonometryWarning, room
from phonometry.room import _decay
from phonometry.room.acoustics import (
    _EDT_RANGE,
    _T20_RANGE,
    _T30_RANGE,
    _decay_range_needed,
)

if TYPE_CHECKING:
    from phonometry.room import DecayFiltering

pytestmark = pytest.mark.xdist_group("rir-local")

_Analysis = Literal["octave", "third", "broadband"]

_ANALYSES: dict[_Analysis, tuple[tuple[float, float] | None, Literal[1, 3]]] = {
    "octave": ((63.0, 8000.0), 1),
    "third": ((50.0, 10000.0), 3),
    "broadband": (None, 1),
}
_RANGES = {"edt": _EDT_RANGE, "t20": _T20_RANGE, "t30": _T30_RANGE}

_OPENAIR = oracle_data.RIR_OPENAIR
_LOCAL = oracle_data.RIR_OPENAIR_LOCAL

#: The records, by the name :data:`LOST` gives them.
_RECORDS: dict[str, tuple[oracle_data.LocalDataset, str]] = {
    "MIT driveway": (
        oracle_data.RIR_MIT,
        "Audio/h088_Outside_SuburbanDriveway_2txts.wav",
    ),
    "MIT restaurant": (oracle_data.RIR_MIT, "Audio/h093_Restaurant_2txts.wav"),
    "MIT street": (oracle_data.RIR_MIT, "Audio/h139_OutsideStreetsOfBoston_1txts.wav"),
    "MIT atrium": (oracle_data.RIR_MIT, "Audio/h267_MITCampus_Atrium_1txts.wav"),
    "ACE lobby 2": (
        oracle_data.RIR_ACE,
        "Single/Building_Lobby/2/Single_EE_lobby_2_RIR.wav",
    ),
    "Detmold wfs S6": (
        oracle_data.RIR_DETMOLD,
        "SetB_LSandWFSOrchestra/Data/OpenArray/wfs_R1/S6.wav",
    ),
    "Ely R02": (
        oracle_data.RIR_ELY,
        "CA-PUB-EC-LC-DataSet-v1.0/CA-MRIR-EC-LC/MRIR_EC_S0_DO_Sw_R02_Bformat.wav",
    ),
    "Ely R05": (
        oracle_data.RIR_ELY,
        "CA-PUB-EC-LC-DataSet-v1.0/CA-MRIR-EC-LC/MRIR_EC_S0_DO_Sw_R05_Bformat.wav",
    ),
    "St Nicholas R19": (
        oracle_data.RIR_STNICHOLAS,
        "Nikolauskapelle_Source1_BRIR/S1-Do_R19.wav",
    ),
    "St Paul's Hall +15 deg rear": (
        oracle_data.RIR_3D_MARCO,
        "3D-MARCo Impulse Responses/06_Speaker_+15deg_4m/+15deg_031_DeccaCuboid_4_RL.wav",
    ),
    "St Paul's Hall +15 deg": (
        oracle_data.RIR_3D_MARCO,
        "3D-MARCo Impulse Responses/06_Speaker_+15deg_4m/"
        "+15deg_035_DeccaCuboid_8_RLh_2m.wav",
    ),
    "St Paul's Hall -30 deg": (
        oracle_data.RIR_3D_MARCO,
        "3D-MARCo Impulse Responses/09_Speaker_-30deg_3m/-30deg_020_2LCube_2_FR.wav",
    ),
    "P/L/001 L2": (
        _OPENAIR,
        "extracted/PL001/PL001-UoY/PL001-UoY/PL001-bformat/"
        "IR_EigenmikePL001L2_processed_Bformat.wav",
    ),
    "Koli site 3": (
        _OPENAIR,
        "extracted/koli-national-park-winter/koli-national-park-winter/"
        "koli-national-park-winter/b-format/koli_snow_site3_4way_bformat.wav",
    ),
    "T2 Hangar": (
        _LOCAL,
        "extracted/air-museum/air-museum/b-format/AR_bformat_S1R1_4.wav",
    ),
    "Alcuin S4 R2": (
        _LOCAL,
        "extracted/alcuin-college-university-york/alcuin-college-university-york/"
        "alcuin-college-university-york/b-format/s4r2_spist_bform.wav",
    ),
    "Railway tunnel": (
        _LOCAL,
        "extracted/innocent-railway-tunnel/innocent-railway-tunnel/"
        "innocent-railway-tunnel/b-format/tunnel_entrance_b_1way_bformat.wav",
    ),
    "St. Margaret's R6": (
        _LOCAL,
        "extracted/st-margarets-church-national-centre-early-music/"
        "st-margarets-church-national-centre-early-music/"
        "st-margarets-church-national-centre-early-music/b-format/"
        "r6_2nd_configuration.wav",
    ),
    "St. Paul's P4T1": (
        _LOCAL,
        "extracted/st-pauls-cathedral/st-pauls-cathedral/b-format/"
        "bformat_P4T1 - S Choir R Choir .wav",
    ),
    "Usina del Arte": (
        _LOCAL,
        "extracted/usina-del-arte-symphony-hall/usina-del-arte-symphony-hall/"
        "usina-del-arte-symphony-hall/mono/ir_posic2-pb.wav",
    ),
    "Wheldrake Wood": (
        _LOCAL,
        "extracted/wheldrake-wood/Forest-in-WheldrakeWood/Forest-in-WheldrakeWood/"
        "IR_M30/S2R1_M30.wav",
    ),
    "Live Room S2 R1": (
        _LOCAL,
        "extracted/LiveRoom_PEEB/B-Format/S2R1_LiveRoom_IR_1.wav",
    ),
}


class _Lost(NamedTuple):
    """A value flagged valid up to the t1 of the first slope, and not up to its own."""

    record: str
    analysis: _Analysis
    decay_filtering: DecayFiltering
    quantity: Literal["edt", "t20", "t30", "c80"]
    #: Nominal mid-band frequency in Hz; 0 for a broadband analysis.
    band: int
    #: The value read up to the t1 of the first slope, in s or dB.
    before: float
    #: The value read now, without its flag, or ``None`` where none is read.
    now: float | None
    #: The level the integral ends at, in dB under its start.
    level: float


LOST = (
    _Lost("MIT driveway", "broadband", "time_reversed", "t30", 0, 0.0808, None, -44.32),
    _Lost("MIT driveway", "broadband", "forward", "t30", 0, 0.0808, None, -44.32),
    _Lost("MIT restaurant", "third", "forward", "c80", 8000, 64.25, None, -122.79),
    _Lost("MIT street", "third", "time_reversed", "c80", 4000, 64.88, None, -125.46),
    _Lost("MIT atrium", "broadband", "time_reversed", "edt", 0, 0.0084, 0.0085, -34.31),
    _Lost("MIT atrium", "broadband", "forward", "edt", 0, 0.0084, 0.0085, -34.31),
    _Lost("MIT atrium", "broadband", "time_reversed", "t20", 0, 0.2177, None, -34.31),
    _Lost("MIT atrium", "broadband", "forward", "t20", 0, 0.2177, None, -34.31),
    _Lost("ACE lobby 2", "octave", "time_reversed", "t30", 125, 0.7850, 0.8213, -46.17),
    _Lost("ACE lobby 2", "third", "forward", "t30", 250, 1.0159, 1.0785, -46.48),
    _Lost(
        "Detmold wfs S6", "octave", "time_reversed", "t20", 63, 1.6827, 1.7232, -39.80
    ),
    _Lost(
        "St Paul's Hall +15 deg", "octave", "forward", "t20", 63, 2.2943, 2.5209, -36.88
    ),
    _Lost(
        "St Paul's Hall -30 deg",
        "octave",
        "time_reversed",
        "t30",
        63,
        2.4206,
        None,
        -44.98,
    ),
    _Lost("P/L/001 L2", "octave", "forward", "t30", 125, 0.9560, None, -43.84),
    _Lost("T2 Hangar", "octave", "time_reversed", "t30", 63, 1.5038, None, -44.52),
    _Lost(
        "Alcuin S4 R2", "broadband", "time_reversed", "edt", 0, 0.4917, 0.4950, -34.82
    ),
    _Lost("Alcuin S4 R2", "broadband", "forward", "edt", 0, 0.4917, 0.4950, -34.82),
    _Lost("Alcuin S4 R2", "broadband", "time_reversed", "t20", 0, 0.8932, None, -34.82),
    _Lost("Alcuin S4 R2", "broadband", "forward", "t20", 0, 0.8932, None, -34.82),
    _Lost(
        "Railway tunnel", "octave", "time_reversed", "t30", 500, 1.2167, None, -43.17
    ),
    _Lost("Railway tunnel", "octave", "forward", "t30", 500, 1.1698, None, -43.03),
    _Lost(
        "Railway tunnel", "octave", "time_reversed", "t30", 1000, 0.8829, None, -44.73
    ),
    _Lost("Railway tunnel", "octave", "forward", "t30", 1000, 0.8937, None, -44.84),
    _Lost(
        "St. Margaret's R6", "octave", "time_reversed", "t20", 63, 2.0028, None, -33.82
    ),
    _Lost("St. Paul's P4T1", "octave", "forward", "t30", 63, 7.5522, None, -43.68),
    _Lost("Usina del Arte", "octave", "forward", "t30", 63, 1.5930, 1.6502, -45.99),
    _Lost(
        "Wheldrake Wood", "octave", "time_reversed", "t30", 4000, 1.1912, None, -44.73
    ),
    _Lost("Wheldrake Wood", "octave", "forward", "t30", 4000, 1.1915, None, -44.73),
)


def test_a_broadband_value_withheld_counts_once() -> None:
    """23 readings: 21 decay times and two C80, five of them broadband.

    A broadband analysis has no band filter to run either way, so the rows of
    its two filterings are one reading and hold the same numbers.
    """
    rows = {
        lost._replace(decay_filtering="time_reversed")
        if lost.analysis == "broadband"
        else lost
        for lost in LOST
    }
    assert len(rows) == 23
    assert sum(lost.quantity == "c80" for lost in rows) == 2
    assert sum(lost.analysis == "broadband" for lost in rows) == 5
    assert len(LOST) == len(rows) + 5


@functools.lru_cache(maxsize=4)
def _analysed(
    record: str, analysis: _Analysis, decay_filtering: DecayFiltering
) -> room.RoomAcousticsResult:
    """One analysis of the first channel of a record."""
    samples, fs = rir_records.read_local(*_RECORDS[record])
    limits, fraction = _ANALYSES[analysis]
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        result = room.room_parameters(
            samples if samples.ndim == 1 else samples[0],
            fs,
            limits=limits,
            fraction=fraction,
            decay_filtering=decay_filtering,
        )
    assert all(issubclass(w.category, PhonometryWarning) for w in caught)
    return result


def _band(result: room.RoomAcousticsResult, nominal: int) -> int:
    """The row of a nominal band in a result; a broadband one has a single row."""
    if result.frequencies is None:
        return 0
    return int(np.argmin(np.abs(result.frequencies / nominal - 1.0)))


@pytest.mark.parametrize(
    "lost",
    [
        pytest.param(
            lost,
            id=f"{lost.record} {lost.analysis} {lost.band} Hz {lost.quantity} "
            f"{lost.decay_filtering}",
        )
        for lost in LOST
    ],
)
def test_a_value_the_t1_of_the_second_slope_withholds(lost: _Lost) -> None:
    """Every value flagged valid up to the t1 of the first slope, and not up to its own.

    ISO 3382-1:2009, 5.3.2 asks "a decay curve starting at least 35 dB above
    the background noise in the corresponding frequency band", and 45 dB
    where T30 is measured. Up to the t1 of their first slope the bands passed
    for that and read ``before``; up to where the line through the slower
    part meets the noise they end ``level`` dB down, and the decay stands
    over its noise by less than their decay time needs. Two C80 of 64 dB are
    withheld with the last of a decay of 126 dB that is not read any more.
    One of these bands has a value published for its record: ACE prints T30
    14.90 s for the 250 Hz one-third octave of the building lobby, whose T20
    is 1.03 s, one of the outliers its oracle leaves out. OpenAIR's tables are
    of a space and name no response.
    """
    result = _analysed(lost.record, lost.analysis, lost.decay_filtering)
    band = _band(result, lost.band)
    assert result.truncation_level is not None
    np.testing.assert_allclose(result.truncation_level[band], lost.level, atol=0.02)
    value = float(np.asarray(getattr(result, lost.quantity))[band])
    if lost.now is None:
        assert np.isnan(value)
    else:
        np.testing.assert_allclose(value, lost.now, rtol=0.01, atol=1e-4)
    if lost.quantity == "c80":
        return
    assert not bool(np.asarray(getattr(result, f"{lost.quantity}_valid"))[band])
    ranges = result.early_decay_range if lost.quantity == "edt" else result.decay_range
    assert ranges is not None
    if np.isfinite(ranges[band]):
        times = np.full(np.shape(ranges), lost.before if lost.now is None else lost.now)
        asked = _decay_range_needed(_RANGES[lost.quantity], result.bandwidth, times)
        assert ranges[band] < asked[band]


def _on_the_first_line(
    record: str, analysis: _Analysis, decay_filtering: DecayFiltering
) -> room.RoomAcousticsResult:
    """The same analysis up to where the line from 5 dB under the peak meets the noise."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(_decay, "_representative_line", lambda line, *_, **__: line)
        return _analysed.__wrapped__(record, analysis, decay_filtering)


@pytest.mark.parametrize("decay_filtering", ["time_reversed", "forward"])
@pytest.mark.parametrize(
    ("record", "band_hz", "t20", "t30"),
    [
        ("Ely R02", 8000, 1.630, None),
        ("Ely R05", 8000, 1.643, 1.638),
        ("St Nicholas R19", 630, 4.526, 4.496),
    ],
)
def test_a_band_is_read_to_where_the_background_it_met_steps_down(
    record: str,
    band_hz: int,
    t20: float,
    t30: float | None,
    decay_filtering: DecayFiltering,
) -> None:
    """The background a decay met, and not the lower one the record ends in.

    The 8 kHz one-third octave of the Ely Lady Chapel meets a background that
    stands from 1.8 s or 2.2 s on and falls at once 2.5 s after the direct
    sound. Read over that fall, on the noise of the last tenth, the second
    position gave T30 2.827 s and the fifth 1.774 s, flagged valid, the record
    cut before the fall 1.638 s. The decay of the second starts less than
    45 dB over the background it met, and its T30 is not read. The 630 Hz
    band of St. Nicholas gave 4.855 s, where its authors print 4.525 s.
    """
    result = _analysed(record, "third", decay_filtering)
    band = _band(result, band_hz)
    np.testing.assert_allclose(result.t20[band], t20, rtol=4e-3)
    assert bool(result.t20_valid[band])
    if t30 is None:
        assert np.isnan(result.t30[band])
        assert result.decay_range is not None
        assert 35.0 < result.decay_range[band] < 45.0
    else:
        np.testing.assert_allclose(result.t30[band], t30, rtol=2e-3)
        assert bool(result.t30_valid[band])


@pytest.mark.parametrize(
    ("record", "decay_filtering", "quantity", "before", "now"),
    [
        (
            "St Paul's Hall +15 deg rear",
            "time_reversed",
            "t20",
            2.8461,
            3.6519,
        ),
        ("St Paul's Hall +15 deg rear", "forward", "t20", 2.8887, 3.7262),
        ("St Paul's Hall -30 deg", "forward", "t30", 2.4449, 2.6946),
    ],
)
def test_a_63_hz_octave_that_falls_for_seconds_is_read_as_a_slower_part(
    record: str,
    decay_filtering: DecayFiltering,
    quantity: Literal["t20", "t30"],
    before: float,
    now: float,
) -> None:
    """Declared: what St Paul's Hall holds in its 63 Hz octave after the decay.

    With the source at +15 degrees the octave falls by some 15 dB over the
    3 s after its decay is 29 dB down, which a line follows down to the
    noise: a slower part, to the record. The sources at 0 and -15 degrees read
    T20 1.9 s to 2.5 s in the same hall. Five microphones move by more than a
    just noticeable difference so, two of them at +15 degrees, one at
    +45 degrees and two at -30 degrees; these are the largest move and the
    smallest.
    """
    result = _analysed(record, "octave", decay_filtering)
    band = _band(result, 63)
    assert bool(np.asarray(getattr(result, f"{quantity}_valid"))[band])
    np.testing.assert_allclose(getattr(result, quantity)[band], now, rtol=2e-3)
    first = _on_the_first_line(record, "octave", decay_filtering)
    assert bool(np.asarray(getattr(first, f"{quantity}_valid"))[band])
    np.testing.assert_allclose(getattr(first, quantity)[band], before, rtol=2e-3)


@pytest.mark.parametrize(
    ("record", "band", "decay_filtering", "t30", "jnds"),
    [
        ("Live Room S2 R1", 125, "forward", 0.5130, -0.27),
        ("Koli site 3", 1000, "time_reversed", 1.5750, 1.0002),
    ],
)
def test_the_openair_values_a_second_slope_moves_across_one_jnd(
    record: str, band: int, decay_filtering: DecayFiltering, t30: float, jnds: float
) -> None:
    """The two bands of OpenAIR's tables that change sides of a just noticeable difference.

    The table of the Live Room prints T30 0.520 s in the octave of 125 Hz; up
    to the t1 of its first slope the record read 0.492 s, 1.09 just noticeable
    differences (5 %, ISO 3382-1:2009, Table A.1) under it. The table of Koli
    National Park in winter prints 1.5 s at 1 kHz; the third site read
    1.5741 s and reads 1.5750 s, 0.06 % more, and passes from 0.99 to 1.0002.
    Forward the same band read 1.5803 s and reads 1.5811 s, over one before
    and after. No other value a deposit prints changes sides.
    """
    result = _analysed(record, "octave", decay_filtering)
    row = _band(result, band)
    assert bool(result.t30_valid[row])
    np.testing.assert_allclose(result.t30[row], t30, atol=1e-4)
    published = {"Live Room S2 R1": 0.520068, "Koli site 3": 1.5}[record]
    away = float(rir_records.jnds("t30", result.t30[row], published))
    np.testing.assert_allclose(away, jnds, atol=0.005 if band == 125 else 5e-4)
    assert (abs(away) > 1.0) is (abs(jnds) > 1.0)
