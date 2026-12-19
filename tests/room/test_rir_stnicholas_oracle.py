#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Room acoustic parameters of seven measured chapel responses against IRIS.

Source: M. Zerwas and S. Kayku, "Room acoustic measurement and decay analysis
data of the St. Nicholas Chapel, Aachen Cathedral", Zenodo, 2026, DOI
10.5281/zenodo.23312556 (v1.2), CC BY 4.0; see ``tests/data/rir/stnicholas``.
The authors measured the chapel (about 3050 m3, a decay near 4.5 s, coupled
volumes) per ISO 3382-1 with a dodecahedron and an exponential sweep, and
published, per position and third octave, the parameters IRIS 3D computed
from the omnidirectional (W) channel. ``expected.json`` transcribes them, cell
by cell. ``tests/room/test_room_nikolauskapelle_oracle.py`` holds the room
parameters of ``S1-Do_R1``; this module adds:

- ``S1-Do_R2`` (3.8 m from source 1), whose T30 the library withholds in five
  adjacent bands where IRIS reads a clean decay;
- ``S1-Do_R17``, the far receiver (12.3 m), whose high bands carry a late
  sound from 5 s on;
- ``S2-Do_R6``, from the second source, in the apse, from the third
  workbook;
- ``S3-Do_R7``, ``S3-Do_R8`` and ``S3-Do_R11``, in the gallery, whose
  direct sound the balustrade hides: their maxima come 125, 52 and 127 ms
  after the response begins;
- the lateral energy fractions JLF and JLFC of ``S1-Do_R1``, from its W and Y
  channels;
- the class of the nonlinearity ξ and of the curvature C of all seven,
  against the 10 ‰ and 10 % of ISO 3382-2:2008, Annex B.

The tolerances are one JND (``rir_records.JND``): ISO 3382-1:2009, Table A.1
for EDT, C80, D50, Ts, JLF and JLFC; ISO 3382-2:2008, 4.3.4 and Annex A for
T20 and T30 (5 % in third octaves, 2.5 % for a single number that stands for
an octave); C50 borrows the 1 dB of C80, as Table A.1 has no line for it.
The single numbers are those of ISO 3382-1:2009, Table 1, taken as the mean
of the third octaves the depositors average to octaves: 400 to 1250 Hz for
the 500 Hz and 1 kHz octaves, 100 to 1250 Hz for JLF and JLFC (125 Hz to
1 kHz).

The gallery positions are analysed from the onset IRIS uses: their distance
to the source (``distance_iris_m``: 12.115, 18.883 and 13.528 m) over a speed
of sound of 340.6 m/s. That speed was fitted, out of sample, on the 34
positions of sources 1 and 2, where the library and IRIS find the same onset;
the campaign's 14 °C would give about 339.7 m/s, and the deposit's README says
IRIS overstates the distance in the gallery. From its own onset, which the
hidden direct sound moves, the library reads C80 of ``S3-Do_R7`` within one
JND in 15 bands of 18, C50 in 12; at ``S3-Do_R8`` it reads C50 up to 11.3
JND and C80 up to 4.3 JND under the workbook, and within one JND from the
IRIS onset (``test_r8_from_its_own_onset_misreads_the_clarity``). At
``S3-Do_R11`` the two onsets agree.

Cells held at an outer bound and not at one JND, each asserted to lie beyond
one JND so the list cannot go stale:

- the centre time below 320 Hz, by 1.0 to 4.6 JND under the workbook: the
  delay of the workbook's band filter, which ``test_room_nikolauskapelle_oracle``
  explains, grows as the band narrows. The bands from 100 to 200 Hz are held
  at four JNDs, the others at three, and 100 Hz of ``S3-Do_R11`` (4.57 JND)
  at five. At ``S2-Do_R6`` the same reaches 400 Hz (1.48 JND);
- EDT at 100 Hz (1.07 JND) of ``S1-Do_R17``;
  EDT at 100 Hz (2.11), 200 Hz (2.62) and 5 kHz (1.26) of ``S1-Do_R2``; EDT
  at 400 Hz (1.41) of ``S2-Do_R6``;
- JLFC at 250 Hz of ``S1-Do_R1`` (1.12 JND). Below 250 Hz the 75 ms window of
  JLF holds a bandwidth-time product under 4, the limit ISO 3382-2:2008, 7.3
  sets for a band to resolve what it measures, and those bands are held to
  the unit interval and to the single number only.

Three bands of the gallery sound again before they meet their background:
``S3-Do_R8`` at 200 Hz, and ``S3-Do_R11`` at 125 Hz and 1 kHz, in the middle
band of a 6 s record. Each falls lowest 3.470, 3.418 and 3.272 s after the
direct sound and then rises 13.2, 15.4 and 12.7 dB over that level and 10 dB
or more over the 5.3.3 line it followed, before its decay meets the
background, so it has no point where 5.3.3 has the decay meet the noise:
the library reads no decay time within 10 dB of all it holds from where it
falls lowest (the curve held 33.5, 33.0 and 30.5 dB under its start), and
names the band in a warning (``test_a_band_that_sounds_again_reads_no_decay_time``).
Their T20 and T30 are NaN. Before that rule the library read T30 7.03 s,
8.75 s and 8.14 s there against 4.48, 4.47 and 4.36 s (11.4, 19.2 and
17.4 JND), flagged valid, which its own ξ30 said was no straight line
(70 ‰, 119 ‰ and 86 ‰, IRIS 7.9 ‰, 3.7 ‰ and 1.0 ‰), and T20 4.69 s,
4.80 s and 4.86 s against 4.53, 4.44 and 4.50 s (0.72, 1.62 and 1.58 JND).
The rule takes one value that agreed with IRIS, the T20 of ``S3-Do_R8`` at
200 Hz, and is declared here for it. The 1 kHz third octave is one of those
the single numbers of ``S3-Do_R11`` average, which are NaN with it.

A T30 the library withholds (NaN) where IRIS reads a clean decay, its ξ30
under 10 ‰, is no defect: ``S1-Do_R2`` in the five adjacent bands from 200
to 500 Hz (IRIS 4.82, 4.69, 4.81, 5.05 and 4.83 s, ξ30 at most 4.0 ‰) and
``S3-Do_R8`` at 125 Hz (4.53 s). Each band was truncated between 43 and
45 dB under the start of its curve, and ISO 3382-1:2009, 5.3.2 asks "a
level at least 45 dB above the background level" of a T30: the lower end of
its range, -35 dB, lies within the 10 dB the library keeps from the
truncation (``TRUST_MARGIN_DB``). The T20 of each is valid and within one
JND (``test_the_t30_under_45_db_of_its_background_is_withheld``).

Cells of T30 that an earlier version read far from IRIS or withheld, and
that the library reads now, each held to one JND as every other band is,
and to the validity the library gives it
(``test_the_mended_t30_within_one_jnd``):

- ``S1-Do_R17`` at 4 and 5 kHz, where a late sound in the high bands rises
  from -65 dB to -45 dB after 5 s: the line ends where the decay of the band
  meets its background and stays there, before that sound, and reads 1.99 s
  and 1.61 s against 1.99 s and 1.59 s (ξ30 1.1 ‰ and 0.7 ‰), where it read
  15.1 s and 20.0 s (ξ30 574 ‰) through the late sound. At 800 Hz and
  1.6 kHz, whose last tenth stands over the background the decay meets, the
  background is read again where the decay has fallen to it, and the band
  reads 4.66 s and 3.83 s against 4.61 s and 3.78 s, where it read NaN. All
  four are valid.
- ``S3-Do_R11`` at 500, 630 and 800 Hz: 4.61, 4.67 and 4.58 s against 4.48,
  4.45 and 4.41 s (0.58, 0.99 and 0.75 JND), where they read NaN; the
  background before the onset the IRIS distance gives tells where the decay
  of the record meets it. The 800 Hz band holds 51.1 dB of dynamic range,
  under the 54 dB the library asks of a valid T30, and is marked invalid.
"""

from __future__ import annotations

import functools
import json
import math
from typing import Literal

import numpy as np
import oracle_data
import pytest
import rir_records

from phonometry import room

#: The lateral weightings of ``room.early_lateral_energy_fraction``.
_Weighting = Literal["squared", "cosine"]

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

#: Speed of sound of the IRIS onset of the gallery positions, m/s (module
#: docstring).
_SPEED_OF_SOUND = 340.6

#: The committed file of each position's W, and its channel in that file
#: (``None`` for a file of one channel). ``S1-Do_R1`` reads its W from
#: ``tests/data/audio/nikolauskapelle``.
_FILES: dict[str, tuple[str, int | None]] = {
    "S1-Do_R2": ("stnicholas/S1-Do_R2_W.wav", None),
    "S1-Do_R17": ("stnicholas/S1-Do_R17_W.wav", None),
    "S2-Do_R6": ("stnicholas/S2-Do_R6_W.wav", None),
    "S3-Do_R7": ("stnicholas/S3-Do_R7_WY.wav", 0),
    "S3-Do_R8": ("stnicholas/S3-Do_R8_W.wav", None),
    "S3-Do_R11": ("stnicholas/S3-Do_R11_W.wav", None),
}
#: The positions read from the IRIS onset (module docstring).
_GALLERY = ("S3-Do_R7", "S3-Do_R8", "S3-Do_R11")
#: Every position of this module, and those whose bands it holds here.
_POSITIONS = ("S1-Do_R1", *_FILES)
_BANDED = tuple(_FILES)

#: The outer bound, in JNDs, the wider one of the centre time from 100 to
#: 200 Hz, and the cells held wider still (module docstring).
_OUTER_JNDS = 3.0
_OUTER_TS_LOW_JNDS = 4.0
_TS_LOW_BANDS = (100, 125, 160, 200)
_OUTER_CELLS = {("S3-Do_R11", "ts", 100): 5.0}

#: Cells beyond one JND, by position and quantity (module docstring).
_BEYOND_ONE_JND: dict[str, dict[str, tuple[int, ...]]] = {
    "S1-Do_R2": {"edt": (100, 200, 5000), "ts": (100, 125, 200, 250)},
    "S1-Do_R17": {"edt": (100,), "ts": (125, 160, 200)},
    "S2-Do_R6": {"edt": (400,), "ts": (100, 125, 200, 250, 400)},
    "S3-Do_R7": {"ts": (100, 125, 160, 200, 315)},
    "S3-Do_R8": {"ts": (100, 125, 160, 315)},
    "S3-Do_R11": {"ts": (100, 125, 200, 315)},
}

#: The bands that sound again before they meet their background, by position
#: (module docstring), with the seconds after the direct sound at which each
#: falls lowest before it does: no T20 and no T30 is read there.
_SOUNDS_AGAIN: dict[str, dict[int, float]] = {
    "S3-Do_R8": {200: 3.470},
    "S3-Do_R11": {125: 3.418, 1000: 3.272},
}
#: The T30 ISO 3382-1:2009, 5.3.2 withholds, by position (module docstring):
#: a band truncated less than 45 dB under the start of its curve. Of them,
#: the bands whose dynamic range is also under the 54 dB the library asks of
#: a valid T30.
_T30_LOST: dict[str, tuple[int, ...]] = {
    "S1-Do_R2": (200, 250, 315, 400, 500),
    "S3-Do_R8": (125,),
}
_T30_LOST_SHORT_RANGE: dict[str, tuple[int, ...]] = {
    "S1-Do_R2": (400,),
    "S3-Do_R8": (125,),
}
#: The cells an earlier version read far from IRIS or withheld, read now (module docstring), each
#: with the validity it gives them: whether its dynamic range reaches the
#: 54 dB it asks of a valid T30.
_T30_MENDED: dict[str, dict[int, bool]] = {
    "S1-Do_R17": {800: True, 1600: True, 4000: True, 5000: True},
    "S3-Do_R11": {500: True, 630: True, 800: False},
}

#: The single-number bands of ISO 3382-1:2009, Table 1, as third octaves.
_SINGLE = (400, 500, 630, 800, 1000, 1250)
_SINGLE_LATERAL = (100, 125, 160, 200, 250, 315, 400, 500, 630, 800, 1000, 1250)

#: The lateral fractions are read at one JND from this band (module docstring).
_LATERAL_FROM = 250
_LATERAL_BEYOND_ONE_JND = {"LF": (), "LFC": (250,)}

#: The class thresholds of ISO 3382-2:2008, Annex B: ξ in permille, C in %.
_XI_LIMIT = 10.0
_CURVATURE_LIMIT = 10.0
#: The bands where the library's class is not the published one: single
#: bands where one of the two reads within 2 (‰ or %) of the limit.
_CLASS_EXCEPTIONS: dict[str, dict[str, tuple[int, ...]]] = {
    "S1-Do_R1": {},
    "S1-Do_R2": {"nonlinearity_t20": (125,)},
    "S1-Do_R17": {},
    "S2-Do_R6": {"nonlinearity_t20": (160,)},
    "S3-Do_R7": {"curvature": (400,)},
    "S3-Do_R8": {"nonlinearity_t20": (250,)},
    "S3-Do_R11": {"nonlinearity_t20": (100,)},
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
def _w(position: str) -> tuple[np.ndarray, float]:
    """The W channel of ``position`` and its sample rate."""
    if position == "S1-Do_R1":
        return _w_r1()
    relative, channel = _FILES[position]
    samples, fs = rir_records.read(relative)
    return (samples if channel is None else samples[channel]), fs


def _iris_onset(position: str) -> float:
    """The onset IRIS uses, s: the distance it found over the fitted speed."""
    return _EXPECTED[position]["distance_iris_m"]["value"] / _SPEED_OF_SOUND


@functools.cache
def _measured(position: str) -> tuple[room.RoomAcousticsResult, tuple[str, ...]]:
    """The library's room parameters of ``position``, with its warning keys."""
    ir, fs = _w(position)
    onset = _iris_onset(position) if position in _GALLERY else None
    result, keys = rir_records.room_measured(ir, fs, onset_time_s=onset)
    return result, tuple(keys)


def _outer(position: str, quantity: str, band: int) -> float:
    if (position, quantity, band) in _OUTER_CELLS:
        return _OUTER_CELLS[position, quantity, band]
    if quantity == "ts" and band in _TS_LOW_BANDS:
        return _OUTER_TS_LOW_JNDS
    return _OUTER_JNDS


#: The warning of a band that sounds again before it meets its background.
_SOUNDS_AGAIN_KEY = (
    "RoomAcousticsWarning: The # Hz band sounds again before its decay meets "
    "its background"
)


@pytest.mark.parametrize("position", _POSITIONS)
def test_the_responses_raise_no_advisory_but_the_bands_that_sound_again(
    position: str,
) -> None:
    result, keys = _measured(position)
    expected = tuple(
        _SOUNDS_AGAIN_KEY.replace("# Hz", "#k Hz" if band >= 1000 else "# Hz")
        for band in _SOUNDS_AGAIN.get(position, {})
    )
    assert keys == expected
    assert np.allclose(result.frequencies, rir_records.BANDS, rtol=0.06)


@pytest.mark.parametrize("quantity", list(_GROUPS))
@pytest.mark.parametrize("position", _BANDED)
def test_each_band_within_one_jnd_but_the_cells_stated(
    position: str, quantity: str
) -> None:
    result, _ = _measured(position)
    deviation = rir_records.jnds(
        quantity, getattr(result, quantity), _published(position, quantity)
    )
    beyond = _BEYOND_ONE_JND.get(position, {}).get(quantity, ())
    skipped = (
        tuple(_SOUNDS_AGAIN.get(position, {})) if quantity in {"t20", "t30"} else ()
    )
    if quantity == "t30":
        skipped += _T30_LOST.get(position, ())
    for band, jnd in zip(rir_records.BANDS, deviation, strict=True):
        if band in skipped:
            continue
        if band in beyond:
            assert 1.0 < abs(jnd) <= _outer(position, quantity, band), (band, jnd)
        else:
            assert abs(jnd) <= 1.0, (band, jnd)


@pytest.mark.parametrize("quantity", list(_GROUPS))
@pytest.mark.parametrize("position", _POSITIONS)
def test_the_single_numbers_within_one_jnd(position: str, quantity: str) -> None:
    """The mean of the 500 Hz and 1 kHz octaves' third octaves.

    T20 and T30 stand for an octave here and are held to 2.5 %. Where the
    library withholds the T30 of one of those third octaves (module
    docstring), or the T20 and T30 of a band that sounds again, the single
    number is NaN with it.
    """
    result, _ = _measured(position)
    index = [rir_records.BANDS.index(band) for band in _SINGLE]
    measured = float(np.mean(np.asarray(getattr(result, quantity))[index]))
    withheld = (
        set(_SOUNDS_AGAIN.get(position, {})) if quantity in {"t20", "t30"} else set()
    )
    if quantity == "t30":
        withheld |= set(_T30_LOST.get(position, ()))
    if withheld & set(_SINGLE):
        assert math.isnan(measured)
        return
    published = float(np.mean(_published(position, quantity)[index]))
    jnd = float(rir_records.jnds(quantity, measured, published))
    if quantity in {"t20", "t30"}:
        jnd *= 2.0
    assert abs(jnd) <= 1.0, jnd


@functools.cache
def _lateral(weighting: _Weighting) -> np.ndarray:
    w, fs = _w_r1()
    y, _ = rir_records.read("stnicholas/S1-Do_R1_Y.wav")
    # FuMa B-format records W 3 dB down: the omnidirectional response is √2 W.
    result = room.early_lateral_energy_fraction(
        math.sqrt(2.0) * w,
        y,
        fs,
        weighting=weighting,
        limits=rir_records.LIMITS,
        fraction=3,
    )
    return np.asarray(result.energy_fraction, dtype=float)


@pytest.mark.parametrize(("group", "weighting"), [("LF", "squared"), ("LFC", "cosine")])
def test_the_lateral_fractions_of_r1_within_one_jnd(
    group: str, weighting: _Weighting
) -> None:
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
@pytest.mark.parametrize("position", _POSITIONS)
def test_the_class_of_the_decay_shape_is_the_published_one(
    position: str, quantity: str, group: str, limit: float
) -> None:
    """Above or below the limit of ISO 3382-2:2008, Annex B, as IRIS reads it.

    The exceptions are the single bands ``_CLASS_EXCEPTIONS`` names. Where
    the library withholds the T30, its ξ30 and C are NaN, and where it
    withholds T20 and T30 of a band that sounds again, its ξ20 too.
    """
    result, _ = _measured(position)
    measured = np.asarray(getattr(result, quantity), dtype=float)
    published = _class_published(position, group)
    stated = _CLASS_EXCEPTIONS[position].get(quantity, ())
    for band, ours, theirs in zip(rir_records.BANDS, measured, published, strict=True):
        if not math.isfinite(ours):
            withheld = tuple(_SOUNDS_AGAIN.get(position, {}))
            if quantity != "nonlinearity_t20":
                withheld += _T30_LOST.get(position, ())
            assert band in withheld, (quantity, band)
            continue
        agrees = (ours > limit) == (theirs > limit)
        assert agrees != (band in stated), (band, ours, theirs)


def _t30_deviation(position: str) -> np.ndarray:
    result, _ = _measured(position)
    return rir_records.jnds("t30", result.t30, _published(position, "t30"))


@pytest.mark.parametrize("position", list(_T30_MENDED))
def test_the_mended_t30_within_one_jnd(position: str) -> None:
    """The cells of the two defects the library reads now (module docstring).

    Each is a number within one JND of IRIS (5 % in a third octave, ISO
    3382-2:2008, 4.3.4), flagged valid where its dynamic range reaches 54 dB,
    with ξ30 under the 10 ‰ of Annex B as IRIS has it.
    """
    result, _ = _measured(position)
    deviation = _t30_deviation(position)
    published_xi = _class_published(position, "ξ T30 (‰)")
    for band, valid in _T30_MENDED[position].items():
        i = rir_records.BANDS.index(band)
        assert math.isfinite(result.t30[i]), band
        assert abs(deviation[i]) <= 1.0, (band, deviation[i])
        assert bool(result.t30_valid[i]) == valid, band
        assert (result.dynamic_range[i] >= 54.0) == valid, band
        assert result.nonlinearity_t30[i] < _XI_LIMIT, band
        assert published_xi[i] < _XI_LIMIT, band


@pytest.mark.parametrize("position", list(_SOUNDS_AGAIN))
def test_a_band_that_sounds_again_reads_no_decay_time(position: str) -> None:
    """A band of the gallery that rises again before it meets its background.

    ISO 3382-1:2009, 5.3.3 has no point there where the decay meets the
    noise, and the record cannot tell whether what follows belongs to the
    response: no T20 and no T30 is read within 10 dB of all the band holds
    from where it falls lowest (module docstring). The warning names the
    band and that time; the curve is held more than 30 dB and less than
    35 dB under its start, so neither range is read, and the early decay
    time is read as every other band's, within one JND.

    One value lost agreed with IRIS: the T20 of ``S3-Do_R8`` at 200 Hz,
    4.69 s against 4.53 s (0.72 JND) before the rule, now NaN. The others
    were beyond one JND: T30 7.03 s (``S3-Do_R8``, 200 Hz), 8.75 s and
    8.14 s (``S3-Do_R11``, 125 Hz and 1 kHz) against 4.48, 4.47 and 4.36 s,
    and T20 4.80 s and 4.86 s of ``S3-Do_R11`` against 4.44 s and 4.50 s.
    """
    result, _ = _measured(position)
    ir, fs = _w(position)
    with pytest.warns(room.RoomAcousticsWarning) as caught:
        room.room_parameters(
            ir, fs, rir_records.LIMITS, 3, onset_time_s=_iris_onset(position)
        )
    said = [str(warning.message) for warning in caught]
    edt = rir_records.jnds("edt", result.edt, _published(position, "edt"))
    for band, lowest in _SOUNDS_AGAIN[position].items():
        i = rir_records.BANDS.index(band)
        label = f"{band // 1000}k" if band >= 1000 else str(band)
        assert any(
            text.startswith(f"The {label} Hz band sounds again")
            and f"falls lowest {lowest:.3f} s after" in text
            for text in said
        ), said
        assert math.isnan(result.t20[i]), band
        assert math.isnan(result.t30[i]), band
        assert -35.0 < result.truncation_level[i] < -30.0, band
        assert abs(edt[i]) <= 1.0, (band, edt[i])


@pytest.mark.parametrize("position", list(_T30_LOST))
def test_the_t30_under_45_db_of_its_background_is_withheld(position: str) -> None:
    """ISO 3382-1:2009, 5.3.2: a T30 asks for a level 45 dB over the background.

    Each band was truncated between 43 and 45 dB under the start of its
    curve, so the lower end of the T30 range, -35 dB, lies within the 10 dB
    the library keeps from the truncation (``TRUST_MARGIN_DB``), and its T30
    is NaN where IRIS reads a clean decay (ξ30 under 10 ‰). Its T20, which
    asks for 35 dB, is valid and within one JND.

    With no margin the library would read ``S1-Do_R2`` at 200, 250 and
    315 Hz 4.97, 4.88 and 4.96 s against 4.82, 4.69 and 4.81 s (3.1, 4.1 and
    3.1 % over), and at 500 Hz 4.84 s against 4.83 s. At 400 Hz of
    ``S1-Do_R2`` and 125 Hz of ``S3-Do_R8`` it would read 5.06 s and 4.53 s
    against 5.05 s and 4.53 s, exact, and still mark them invalid: their
    dynamic ranges, 53.1 and 52.3 dB, are under the 54 dB the library asks
    of a valid T30. Two rules withhold those two, 5.3.2 and the library's
    own, and the test says so.
    """
    result, _ = _measured(position)
    published = _published(position, "t30")
    published_xi = _class_published(position, "ξ T30 (‰)")
    t20 = rir_records.jnds("t20", result.t20, _published(position, "t20"))
    short = _T30_LOST_SHORT_RANGE.get(position, ())
    for band in _T30_LOST[position]:
        i = rir_records.BANDS.index(band)
        assert math.isnan(result.t30[i]), band
        assert not bool(result.t30_valid[i]), band
        assert -45.0 < result.truncation_level[i] <= -43.0, band
        assert bool(result.t20_valid[i]), band
        assert abs(t20[i]) <= 1.0, (band, t20[i])
        assert (result.dynamic_range[i] < 54.0) == (band in short), band
        assert math.isfinite(published[i]), band
        assert published_xi[i] < _XI_LIMIT, band


def test_r8_from_its_own_onset_misreads_the_clarity() -> None:
    """S3-Do_R8 from the library's onset: C50 off by more than three JNDs.

    The balustrade hides the direct sound, and the library's onset (the first
    sample within 20 dB of the maximum, ISO 3382-1:2009, A.3.4) comes before
    the one IRIS takes from its distance; from the IRIS onset every band of
    C50 is within one JND (``test_each_band_within_one_jnd_but_the_cells_stated``).
    A change that finds the hidden direct sound flips this test. From either
    onset the 200 Hz band sounds again before it meets its background.
    """
    ir, fs = _w("S3-Do_R8")
    own, keys = rir_records.room_measured(ir, fs)
    assert keys == [_SOUNDS_AGAIN_KEY]
    deviation = rir_records.jnds("c50", own.c50, _published("S3-Do_R8", "c50"))
    assert float(np.nanmax(np.abs(deviation))) > 3.0
    assert np.count_nonzero(np.abs(deviation) > 3.0) >= 10
    iris, _ = _measured("S3-Do_R8")
    assert np.all(
        np.abs(rir_records.jnds("c50", iris.c50, _published("S3-Do_R8", "c50"))) <= 1.0
    )
