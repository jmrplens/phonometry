#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Room acoustic parameters of three measured chapel responses against IRIS.

Source: M. Zerwas and S. Kayku, "Room acoustic measurement and decay analysis
data of the St. Nicholas Chapel, Aachen Cathedral", Zenodo, 2026, DOI
10.5281/zenodo.23312556 (v1.2), CC BY 4.0; see ``tests/data/rir/stnicholas``.
The authors measured the chapel (about 3050 m3, a decay near 4.5 s, coupled
volumes) per ISO 3382-1 with a dodecahedron and an exponential sweep, and
published, per position and third octave, the parameters IRIS 3D computed
from the omnidirectional (W) channel. ``expected.json`` transcribes them, cell
by cell. ``tests/room/test_room_nikolauskapelle_oracle.py`` holds the room
parameters of ``S1-Do_R1``; this module adds:

- ``S1-Do_R17``, the far receiver (12.3 m), whose high bands carry a late
  sound from 5 s on;
- ``S3-Do_R7``, in the gallery, whose direct sound the balustrade hides: its
  maximum comes 125 ms after the response begins;
- the lateral energy fractions JLF and JLFC of ``S1-Do_R1``, from its W and Y
  channels;
- the class of the nonlinearity ξ and of the curvature C of all three, against
  the 10 ‰ and 10 % of ISO 3382-2:2008, Annex B.

The tolerances are one JND (``rir_records.JND``): ISO 3382-1:2009, Table A.1
for EDT, C80, D50, Ts, JLF and JLFC; ISO 3382-2:2008, 4.3.4 and Annex A for
T20 and T30 (5 % in third octaves, 2.5 % for a single number that stands for
an octave); C50 borrows the 1 dB of C80, as Table A.1 has no line for it.
The single numbers are those of ISO 3382-1:2009, Table 1, taken as the mean
of the third octaves the depositors average to octaves: 400 to 1250 Hz for
the 500 Hz and 1 kHz octaves, 100 to 1250 Hz for JLF and JLFC (125 Hz to
1 kHz).

``S3-Do_R7`` is analysed from the onset IRIS uses: its distance to the
source (``distance_iris_m``, 12.115 m) over a speed of sound of 340.6 m/s.
That speed was fitted, out of sample, on the 34 positions of sources 1 and 2,
where the library and IRIS find the same onset; the campaign's 14 °C would
give about 339.7 m/s, and the deposit's README says IRIS overstates the
distance in the gallery. From its own onset, which the hidden direct sound
moves, the library reads C80 within one JND in 15 bands of 18, C50 in 12.

Cells held at an outer bound and not at one JND, each asserted to lie beyond
one JND so the list cannot go stale:

- the centre time below 320 Hz, by 1.0 to 3.5 JND under the workbook: the
  delay of the workbook's band filter, which ``test_room_nikolauskapelle_oracle``
  explains, grows as the band narrows. The bands from 100 to 200 Hz are held
  at four JNDs, the others at three;
- EDT at 100 Hz (1.07 JND) and T20 at 5 kHz (1.19 JND) of ``S1-Do_R17``;
- JLFC at 250 Hz of ``S1-Do_R1`` (1.12 JND). Below 250 Hz the 75 ms window of
  JLF holds a bandwidth-time product under 4, the limit ISO 3382-2:2008, 7.3
  sets for a band to resolve what it measures, and those bands are held to
  the unit interval and to the single number only.

``S1-Do_R17`` shows a defect of the library: at 4 and 5 kHz it reads T30 as
15.1 s and 20.0 s, marked valid, where IRIS publishes 1.99 s and 1.59 s, and
its own ξ30 there is 574 ‰. A late sound in the high bands rises from -65 dB
to -45 dB after 5 s, and the T30 fit reaches it. T30 also comes out NaN at
800 Hz and 1.6 kHz, which IRIS gives. Both are strict expected failures:
when a change mends them, they fail, and the snapshot and this list are
written again.
"""

from __future__ import annotations

import functools
import json
import math

import numpy as np
import oracle_data
import pytest
import rir_records

from phonometry import room

_FOLDER = rir_records.RIR / "stnicholas"
#: The tests share one measurement of the responses on one worker (rule T19).
pytestmark = pytest.mark.xdist_group("rir-stnicholas")

_EXPECTED = json.loads((_FOLDER / "expected.json").read_text(encoding="utf-8"))
_NPZ = oracle_data.DATA / "audio" / "nikolauskapelle" / "s1_do_r1_w.npz"

#: The workbook's group of each quantity, and the factor to seconds or to a
#: fraction.
_GROUPS = {
    "edt": ("EDT (s)", 1.0),
    "t20": ("T20 (s)", 1.0),
    "t30": ("T30 (s)", 1.0),
    "c80": ("C80 (dB)", 1.0),
    "c50": ("C50 (dB)", 1.0),
    "d50": ("D50", 1.0),
    "ts": ("Ts (ms)", 1e-3),
}

#: Speed of sound of the IRIS onset of S3-Do_R7, m/s (module docstring).
_SPEED_OF_SOUND = 340.6

#: The outer bound, in JNDs, and the wider one of the centre time from 100 to
#: 200 Hz (module docstring).
_OUTER_JNDS = 3.0
_OUTER_TS_LOW_JNDS = 4.0
_TS_LOW_BANDS = (100, 125, 160, 200)

#: Cells beyond one JND, by position and quantity (module docstring).
_BEYOND_ONE_JND: dict[str, dict[str, tuple[int, ...]]] = {
    "S1-Do_R17": {"edt": (100,), "t20": (5000,), "ts": (125, 160, 200)},
    "S3-Do_R7": {"ts": (100, 125, 160, 200, 315)},
}

#: The T30 cells of S1-Do_R17 the defect holds (module docstring).
_T30_DEFECT_HIGH = (4000, 5000)
_T30_DEFECT_NAN = (800, 1600)

#: The single-number bands of ISO 3382-1:2009, Table 1, as third octaves.
_SINGLE = (400, 500, 630, 800, 1000, 1250)
_SINGLE_LATERAL = (100, 125, 160, 200, 250, 315, 400, 500, 630, 800, 1000, 1250)

#: The lateral fractions are read at one JND from this band (module docstring).
_LATERAL_FROM = 250
_LATERAL_BEYOND_ONE_JND = {"LF": (), "LFC": (250,)}

#: The class thresholds of ISO 3382-2:2008, Annex B: ξ in permille, C in %.
_XI_LIMIT = 10.0
_CURVATURE_LIMIT = 10.0
_CLASS_EXCEPTIONS: dict[str, dict[str, tuple[int, ...]]] = {
    "S1-Do_R1": {},
    "S1-Do_R17": {
        "nonlinearity_t30": _T30_DEFECT_HIGH,
        "curvature": _T30_DEFECT_HIGH,
    },
    "S3-Do_R7": {"curvature": (400,)},
}


def _published(position: str, quantity: str) -> np.ndarray:
    """The workbook's values of ``quantity`` at ``position``, 100 Hz to 5 kHz."""
    group, scale = _GROUPS.get(quantity, (quantity, 1.0))
    cells = _EXPECTED[position][group]
    return np.array(
        [cells[str(band)]["value"] * scale for band in rir_records.BANDS], dtype=float
    )


def _class_published(position: str, group: str) -> np.ndarray:
    cells = _EXPECTED[position][group]
    return np.array([cells[str(band)]["value"] for band in rir_records.BANDS])


@functools.cache
def _w_r1() -> tuple[np.ndarray, float]:
    with np.load(_NPZ) as stored:
        return stored["w"].astype(np.float64), float(stored["fs"])


@functools.cache
def _measured(position: str) -> tuple[room.RoomAcousticsResult, tuple[str, ...]]:
    """The library's room parameters of ``position``, with its warning keys."""
    if position == "S1-Do_R1":
        ir, fs = _w_r1()
        onset = None
    elif position == "S1-Do_R17":
        ir, fs = rir_records.read("stnicholas/S1-Do_R17_W.wav")
        onset = None
    else:
        samples, fs = rir_records.read("stnicholas/S3-Do_R7_WY.wav")
        ir = samples[0]
        distance = _EXPECTED["S3-Do_R7"]["distance_iris_m"]["value"]
        onset = distance / _SPEED_OF_SOUND
    result, keys = rir_records.room_measured(ir, fs, onset_time_s=onset)
    return result, tuple(keys)


def _outer(quantity: str, band: int) -> float:
    if quantity == "ts" and band in _TS_LOW_BANDS:
        return _OUTER_TS_LOW_JNDS
    return _OUTER_JNDS


@pytest.mark.parametrize("position", ["S1-Do_R1", "S1-Do_R17", "S3-Do_R7"])
def test_the_responses_raise_no_advisory(position: str) -> None:
    result, keys = _measured(position)
    assert keys == ()
    assert np.allclose(result.frequencies, rir_records.BANDS, rtol=0.06)


@pytest.mark.parametrize("quantity", list(_GROUPS))
@pytest.mark.parametrize("position", ["S1-Do_R17", "S3-Do_R7"])
def test_each_band_within_one_jnd_but_the_cells_stated(
    position: str, quantity: str
) -> None:
    result, _ = _measured(position)
    deviation = rir_records.jnds(
        quantity, getattr(result, quantity), _published(position, quantity)
    )
    beyond = _BEYOND_ONE_JND.get(position, {}).get(quantity, ())
    skipped = (
        _T30_DEFECT_HIGH + _T30_DEFECT_NAN
        if (position, quantity) == ("S1-Do_R17", "t30")
        else ()
    )
    for band, jnd in zip(rir_records.BANDS, deviation, strict=True):
        if band in skipped:
            continue
        if band in beyond:
            assert 1.0 < abs(jnd) <= _outer(quantity, band), (band, jnd)
        else:
            assert abs(jnd) <= 1.0, (band, jnd)


@pytest.mark.parametrize("quantity", list(_GROUPS))
@pytest.mark.parametrize("position", ["S1-Do_R1", "S1-Do_R17", "S3-Do_R7"])
def test_the_single_numbers_within_one_jnd(position: str, quantity: str) -> None:
    """The mean of the 500 Hz and 1 kHz octaves' third octaves.

    T20 and T30 stand for an octave here and are held to 2.5 %. The T30 of
    S1-Do_R17 is NaN at 800 Hz (module docstring) and its single number with it.
    """
    result, _ = _measured(position)
    index = [rir_records.BANDS.index(band) for band in _SINGLE]
    measured = float(np.mean(np.asarray(getattr(result, quantity))[index]))
    if (position, quantity) == ("S1-Do_R17", "t30"):
        assert math.isnan(measured)
        return
    published = float(np.mean(_published(position, quantity)[index]))
    jnd = float(rir_records.jnds(quantity, measured, published))
    if quantity in {"t20", "t30"}:
        jnd *= 2.0
    assert abs(jnd) <= 1.0, jnd


@functools.cache
def _lateral(weighting: str) -> np.ndarray:
    w, fs = _w_r1()
    y, _ = rir_records.read("stnicholas/S1-Do_R1_Y.wav")
    # FuMa B-format records W 3 dB down: the omnidirectional response is √2 W.
    result = room.early_lateral_energy_fraction(
        math.sqrt(2.0) * w,
        y,
        fs,
        weighting=weighting,  # type: ignore[arg-type]
        limits=rir_records.LIMITS,
        fraction=3,
    )
    return np.asarray(result.energy_fraction, dtype=float)


@pytest.mark.parametrize(("group", "weighting"), [("LF", "squared"), ("LFC", "cosine")])
def test_the_lateral_fractions_of_r1_within_one_jnd(group: str, weighting: str) -> None:
    measured = _lateral(weighting)
    published = _class_published("S1-Do_R1", group)
    deviation = rir_records.jnds("energy_fraction", measured, published)
    assert np.all((measured >= 0.0) & (measured <= 1.0))
    for band, jnd in zip(rir_records.BANDS, deviation, strict=True):
        if band < _LATERAL_FROM:
            continue
        if band in _LATERAL_BEYOND_ONE_JND[group]:
            assert 1.0 < abs(jnd) <= _OUTER_JNDS, (band, jnd)
        else:
            assert abs(jnd) <= 1.0, (band, jnd)
    index = [rir_records.BANDS.index(band) for band in _SINGLE_LATERAL]
    single = rir_records.jnds(
        "energy_fraction", np.mean(measured[index]), np.mean(published[index])
    )
    assert abs(float(single)) <= 1.0


@pytest.mark.parametrize(
    ("quantity", "group", "limit"),
    [
        ("nonlinearity_t20", "ξ T20 (‰)", _XI_LIMIT),
        ("nonlinearity_t30", "ξ T30 (‰)", _XI_LIMIT),
        ("curvature", "Curvature (%)", _CURVATURE_LIMIT),
    ],
)
@pytest.mark.parametrize("position", ["S1-Do_R1", "S1-Do_R17", "S3-Do_R7"])
def test_the_class_of_the_decay_shape_is_the_published_one(
    position: str, quantity: str, group: str, limit: float
) -> None:
    """Above or below the limit of ISO 3382-2:2008, Annex B, as IRIS reads it.

    The exceptions are the T30 defect of S1-Do_R17, where the library's own
    ξ30 and C flag the decay it marks valid, and the curvature at 400 Hz of
    S3-Do_R7.
    """
    result, _ = _measured(position)
    measured = np.asarray(getattr(result, quantity), dtype=float)
    published = _class_published(position, group)
    stated = _CLASS_EXCEPTIONS[position].get(quantity, ())
    for band, ours, theirs in zip(rir_records.BANDS, measured, published, strict=True):
        if not math.isfinite(ours):
            assert (position, band) in {("S1-Do_R17", b) for b in _T30_DEFECT_NAN}
            continue
        agrees = (ours > limit) == (theirs > limit)
        assert agrees != (band in stated), (band, ours, theirs)


@pytest.mark.xfail(
    strict=True,
    reason=(
        "S1-Do_R17 T30 at 4 and 5 kHz: the fit reaches a late sound and reads "
        "15.1 s and 20.0 s, marked valid, against 1.99 s and 1.59 s (module docstring)"
    ),
)
def test_r17_t30_at_4_and_5_khz_within_one_jnd() -> None:
    result, _ = _measured("S1-Do_R17")
    deviation = rir_records.jnds("t30", result.t30, _published("S1-Do_R17", "t30"))
    for band in _T30_DEFECT_HIGH:
        assert abs(deviation[rir_records.BANDS.index(band)]) <= 1.0


@pytest.mark.xfail(
    strict=True,
    reason=(
        "S1-Do_R17 T30 at 800 Hz and 1.6 kHz comes out NaN where IRIS gives "
        "4.61 s and 3.78 s (module docstring)"
    ),
)
def test_r17_t30_at_800_hz_and_1_6_khz_within_one_jnd() -> None:
    result, _ = _measured("S1-Do_R17")
    deviation = rir_records.jnds("t30", result.t30, _published("S1-Do_R17", "t30"))
    for band in _T30_DEFECT_NAN:
        assert abs(deviation[rir_records.BANDS.index(band)]) <= 1.0


def test_the_r17_defect_is_marked_valid_and_flagged_by_its_own_shape() -> None:
    """What the defect is today: a valid T30 that its own ξ30 says is no line."""
    result, _ = _measured("S1-Do_R17")
    for band in _T30_DEFECT_HIGH:
        i = rir_records.BANDS.index(band)
        assert result.t30[i] > 3.0 * _published("S1-Do_R17", "t30")[i]
        assert bool(result.t30_valid[i])
        assert result.nonlinearity_t30[i] > _XI_LIMIT
