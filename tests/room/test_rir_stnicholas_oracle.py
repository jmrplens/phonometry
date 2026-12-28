#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Room acoustic parameters of nine measured chapel responses against IRIS.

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
  channels, and those of ``S3-Do_R3``, ``S3-Do_R4``, ``S3-Do_R7`` and
  ``S3-Do_R8``, in the gallery, from W and the figure-of-eight steered out of
  X and Y;
- the class of the nonlinearity ξ and of the curvature C of the seven whose
  room parameters are read, against the 10 ‰ and 10 % of
  ISO 3382-2:2008, Annex B.

The tolerances are one JND (``rir_records.JND``): ISO 3382-1:2009, Table A.1
for EDT, C80, D50, Ts, JLF and JLFC; ISO 3382-2:2008, 4.3.4 and Annex A for
T20 and T30 (5 % in third octaves, 2.5 % for a single number that stands for
an octave); C50 borrows the 1 dB of C80, as Table A.1 has no line for it.
The single numbers are those of ISO 3382-1:2009, Table 1, taken as the mean
of the third octaves the depositors average to octaves: 400 to 1250 Hz for
the 500 Hz and 1 kHz octaves, 100 to 1250 Hz for JLF and JLFC (125 Hz to
1 kHz).

The room parameters of the gallery positions are read from the start IRIS
took: their distance to the source (``distance_iris_m``: 12.115, 18.883 and
13.528 m at ``S3-Do_R7``, ``S3-Do_R8`` and ``S3-Do_R11``) over a speed of
sound of 340.6 m/s. That speed was fitted, out of sample, on the 34 positions
of sources 1 and 2, where the library and IRIS find the same start; the
campaign's 14 °C would give about 339.7 m/s.

In the gallery the start IRIS took is an arrival later than the first. The
deposit's README says so: the balustrade screens part of the direct sound,
and the IRIS detection overestimates the distance there.
``test_where_each_start_of_the_gallery_falls`` holds the starts. At
``S3-Do_R8`` the start the library finds (the first sample within 20 dB of
the maximum, ISO 3382-1:2009, A.3.4) is the first rise of the record, 36.52
and 36.48 ms, and the geometry gives 36.32 ms; IRIS counts from 55.44 ms, an
arrival 7.0 dB stronger. At ``S3-Do_R3`` and ``S3-Do_R4`` it counts 18.7 and
14.2 ms after the start the library finds, from arrivals 8.6 and 2.5 dB
stronger, and the first rise lies 1.7 and 5.65 ms before that start, more than
20 dB under the maximum. At ``S3-Do_R7`` IRIS counts 2.57 ms later, and at
``S3-Do_R11`` the two starts agree.

A published value read from another start is another value, and the library
reads the published ones where it is given the start they were counted from
(``onset_time_s``). From the start it finds it reads C80 of ``S3-Do_R7``
within one JND in 15 bands of 18 and C50 in 12; at ``S3-Do_R8`` it reads C50
up to 11.3 JND and C80 up to 4.3 JND under the workbook, and within one JND
from the start IRIS took
(``test_r8_reads_the_published_clarity_only_from_the_start_iris_took``). The
lateral fractions say the same of ``S3-Do_R3``, ``S3-Do_R4`` and
``S3-Do_R8``, for every direction the null of the figure-of-eight can point
(``test_no_direction_of_the_null_reads_the_published_fraction_but_from_the_start_iris_took``).

The steered lateral fractions are read from 250 Hz, as those of ``S1-Do_R1``,
with the null on the direction the first millisecond arrives from, counted
from the same start as the windows. What that leaves open was measured and is
not asserted:

- the cells of JLF move with the null, which 0.13 ms of start turn by 10 to
  15 degrees. From the IRIS start at 339.7 m/s, 0.13 ms later, ``S3-Do_R3``
  has one cell at 2.34 JND and ``S3-Do_R4`` one at 1.17; at 341.5 m/s
  ``S3-Do_R8`` has two, up to 1.63; with the direction read over the 2 ms IRIS
  documents, ``S3-Do_R3`` has one at 1.64 and ``S3-Do_R8`` two, up to 1.87,
  with one of JLFC at 1.06. JLFC with the 1 ms stays within 0.94 JND at
  every speed from 339.7 to 341.5 m/s;
- the two records share one start. Timed from its own, 8.98 ms later at
  ``S3-Do_R7``, the steered lateral record puts four cells of JLF and four of
  JLFC beyond one JND where the shared start puts none (6.23 ms and six and
  eight cells at ``S1-Do_R16``, which is not committed);
- at ``S3-Do_R1``, ``S3-Do_R2``, ``S3-Do_R5``, ``S3-Do_R6``, ``S3-Do_R9`` and
  ``S3-Do_R10``, not committed, the null of the first millisecond misses the
  published JLF from the IRIS start in 4 to 13 cells, and at ``S3-Do_R11``,
  whose X and Y are not committed, in one, by 1.09 JND. From that start spans
  of 11 to 40 degrees of the null read every cell of the seven: that is the
  direction of the null and not the start;
- the geometric start (``distance_geometric_m`` over 340.6 m/s) does not read
  them either: 7 cells of JLF and 4 of JLFC beyond one JND at ``S3-Do_R3``,
  10 and 6 at ``S3-Do_R4``, 4 and 2 at ``S3-Do_R8``.

Cells held at an outer bound and not at one JND, each asserted to lie beyond
one JND so the list cannot go stale:

- the centre time below 320 Hz, by 1.0 to 4.8 JND under the workbook, for
  the two reasons the next paragraph accounts for cell by cell. The bands
  from 100 to 200 Hz are held at four JNDs, the others at three, and 100 Hz
  of ``S3-Do_R11`` (4.84 JND) at five. At ``S2-Do_R6`` the same reaches
  400 Hz (1.44 JND);
- EDT at 100 Hz (1.07 JND) of ``S1-Do_R17``;
  EDT at 100 Hz (2.11), 200 Hz (2.62) and 5 kHz (1.26) of ``S1-Do_R2``; EDT
  at 400 Hz (1.41) of ``S2-Do_R6``;
- JLFC at 250 Hz of ``S1-Do_R1`` (1.12 JND). Below 250 Hz the 75 ms window of
  JLF holds a bandwidth-time product under 4, the limit ISO 3382-2:2008, 7.3
  sets for a band to resolve what it measures, and those bands are held to
  the unit interval and to the single number only.

The early decay time of the workbook, reproduced: the same filter as its
centre time, six poles run forward over the whole response, cut at the onset
IRIS uses, and a line of least squares through its backward integration from
t = 0 to the first sample 10 dB down, with nothing done about the background.
Nothing of the library is in it, and it gives the workbook's EDT within
0.18 JND in all 126 cells, where eight poles leave up to 0.96: one JND would
not tell the two filters apart, so the chain is held to a quarter of one
(``test_the_workbook_early_decay_is_that_of_a_forward_filter``). In the 1104
cells of the 46 positions of the deposit, 50 Hz to 10 kHz, it stays within a
quarter of one JND but at 63 Hz of ``S1-Do_R2`` (0.46) and ``S1-Do_R13``
(0.29) (``test_every_position_accounts_for_its_early_decay_time``, where the
deposit is at hand). The EDT the library reads is that of a band of twelve
poles whose windows are cut before it is filtered, within 0.14 JND in the 126
cells, so the eight cells beyond one JND (the five above, and 160 Hz, 200 Hz
and 5 kHz of ``S1-Do_R1``) have two causes, the delay of the filter of IRIS
and the width of its band, and
``test_why_an_early_decay_time_lies_beyond_one_jnd`` says which is whose: the
delay at 100 and 200 Hz of ``S1-Do_R2`` and at 200 Hz of ``S1-Do_R1``; the
band at 100 Hz of ``S1-Do_R17``, at 400 Hz of ``S2-Do_R6`` and at 5 kHz of
``S1-Do_R1`` and ``S1-Do_R2``; and the two together at 160 Hz of
``S1-Do_R1``. The chain reads each of the eight within a quarter of one JND.

The centre time of the workbook, reproduced: a band filter of six poles run
forward over the response from 1 ms before the onset, the mean of the last
tenth taken off, and the centre of gravity counted from the broadband onset
gives the workbook's Ts within 0.65 JND in all 126 cells
(``test_the_workbook_centre_time_is_that_of_a_forward_filter``). Equation
(A.13) of ISO 3382-1:2009 asks for the centre of gravity of the squared
response, A.3.4 notes that "filters create signal delays", and the standard
prints no correction of them for Ts. The figure of IRIS includes the delay of
its filter, and the library's leaves none:

- the delay is the centre of gravity of the filter's own response, 31.0 ms in
  the 100 Hz third, 12.4 ms at 250 Hz and 3.1 ms at 1 kHz
  (``test_the_delay_left_in_the_workbook_is_that_of_its_filter``);
- the two bands are not one: the skirts of six poles let in more of the
  neighbouring bands than the library's twelve, which moves Ts by up to
  2.04 JND in a single cell.

The library's Ts plus those two terms is within 1 JND of the workbook in all
126 cells, 6.6 ms at most
(``test_the_library_centre_time_accounts_for_the_workbook``), and in the 1104
cells of the 46 positions of the deposit from 50 Hz to 10 kHz
(``test_every_position_accounts_for_its_centre_time``, where the deposit is at
hand). The delay alone leaves six cells beyond it. ``S1-Do_R17`` at 100 Hz
read within 1 JND of the workbook with no term added while the library's Ts
was the area under its early curve: an error of 10.9 ms there hid part of the
delay.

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

The same clause is what marks a value valid: the decay range of the band,
35 dB for a T20 and 45 dB for a T30. While a T30 was flagged by a peak 54 dB
over the noise, four were marked invalid here that the clause accepts, each
within one JND of IRIS: 250 Hz of ``S1-Do_R17`` (45.3 dB of range) and of
``S3-Do_R7`` (47.5 dB), and 160 Hz and 800 Hz of ``S3-Do_R11`` (at least
46.2 dB, and 45.8 dB). No value read here lost its flag
(``test_a_t30_45_db_over_its_background_is_valid``).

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
  of the record meets it. The three are valid.
"""

from __future__ import annotations

import csv
import functools
import json
import math
import re
import warnings
from typing import Literal

import numpy as np
import oracle_data
import pytest
import reference_chains
import rir_records
from scipy import fft, signal

from phonometry import room
from phonometry.room import _decay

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

#: Speed of sound of the IRIS start of the gallery positions, m/s (module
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
#: The positions whose room parameters are read from the IRIS start (module
#: docstring).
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
    "S1-Do_R2": {"edt": (100, 200, 5000), "ts": (100, 125, 160, 200, 250)},
    "S1-Do_R17": {"edt": (100,), "ts": (100, 125, 160, 200)},
    "S2-Do_R6": {"edt": (400,), "ts": (100, 125, 200, 250, 400)},
    "S3-Do_R7": {"ts": (100, 125, 160, 200)},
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
#: a band truncated less than 45 dB under the start of its curve.
_T30_LOST: dict[str, tuple[int, ...]] = {
    "S1-Do_R2": (200, 250, 315, 400, 500),
    "S3-Do_R8": (125,),
}
#: The cells an earlier version read far from IRIS or withheld, read now
#: (module docstring).
_T30_MENDED: dict[str, tuple[int, ...]] = {
    "S1-Do_R17": (800, 1600, 4000, 5000),
    "S3-Do_R11": (500, 630, 800),
}
#: The T30 whose band stands 45 dB over its background and whose peak stands
#: under 54 dB over it (module docstring), with the decay range of each.
_T30_BY_RANGE: dict[str, dict[int, float]] = {
    "S1-Do_R17": {250: 45.3},
    "S3-Do_R7": {250: 47.5},
    "S3-Do_R11": {160: 46.2, 800: 45.8},
}

#: The single-number bands of ISO 3382-1:2009, Table 1, as third octaves.
_SINGLE = (400, 500, 630, 800, 1000, 1250)
_SINGLE_LATERAL = (100, 125, 160, 200, 250, 315, 400, 500, 630, 800, 1000, 1250)

#: The lateral fractions are read at one JND from this band (module docstring).
_LATERAL_FROM = 250
_LATERAL_BEYOND_ONE_JND = {"LF": (), "LFC": (250,)}

#: W, X and Y of the gallery positions whose lateral fractions are read: the
#: committed files, with the channels each holds, in that order.
_B_FORMAT: dict[str, tuple[tuple[str, str], ...]] = {
    "S3-Do_R3": (("stnicholas/S3-Do_R3_WXY.wav", "WXY"),),
    "S3-Do_R4": (("stnicholas/S3-Do_R4_WXY.wav", "WXY"),),
    "S3-Do_R7": (
        ("stnicholas/S3-Do_R7_WY.wav", "WY"),
        ("stnicholas/S3-Do_R7_X.wav", "X"),
    ),
    "S3-Do_R8": (
        ("stnicholas/S3-Do_R8_W.wav", "W"),
        ("stnicholas/S3-Do_R8_XY.wav", "XY"),
    ),
}
#: The positions whose published lateral fractions IRIS counted from an arrival
#: 14 to 19 ms after the start the library finds, with the cells of JLFC, of
#: 14, that lie beyond one JND from that start, at least (measured 7, 8, 4).
_LATER_START = {"S3-Do_R3": 5, "S3-Do_R4": 6, "S3-Do_R8": 2}
#: The time the direction of the source is read over, from the start, s.
_DIRECTION_S = 1e-3
#: The bands the steered fractions are held in, 250 Hz to 5 kHz.
_STEERED_FROM = rir_records.BANDS.index(_LATERAL_FROM)
#: The laterals three calls read every direction of the null from.
_LateralOf = Literal["x", "y", "diagonal", "null"]

#: The start of each gallery record and where the others lie, ms (module
#: docstring): the first rise over the pre-roll, the start the library finds
#: minus that rise, and the IRIS start minus the one the library finds.
_GALLERY_STARTS_MS: dict[str, tuple[float, float, float]] = {
    "S3-Do_R3": (31.38, 1.74, 18.73),
    "S3-Do_R4": (35.10, 5.65, 14.15),
    "S3-Do_R7": (32.98, 0.02, 2.57),
    "S3-Do_R8": (36.48, 0.04, 18.92),
}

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
    """The start IRIS took, s: the distance it found over the fitted speed."""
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
    3382-2:2008, 4.3.4), flagged valid, with ξ30 under the 10 ‰ of Annex B
    as IRIS has it.
    """
    result, _ = _measured(position)
    deviation = _t30_deviation(position)
    published_xi = _class_published(position, "ξ T30 (‰)")
    for band in _T30_MENDED[position]:
        i = rir_records.BANDS.index(band)
        assert math.isfinite(result.t30[i]), band
        assert abs(deviation[i]) <= 1.0, (band, deviation[i])
        assert bool(result.t30_valid[i]), band
        assert result.nonlinearity_t30[i] < _XI_LIMIT, band
        assert published_xi[i] < _XI_LIMIT, band


@pytest.mark.parametrize("position", list(_T30_BY_RANGE))
def test_a_t30_45_db_over_its_background_is_valid(position: str) -> None:
    """The T30 ISO 3382-1:2009, 5.3.2 accepts and a 54 dB peak did not.

    Each is within one JND of IRIS, its decay curve starts the 45 dB of the
    clause over the background, and the peak of its band stands 51 to 54 dB
    over it. No other T30 of the band turns on which of the two is asked.
    """
    result, _ = _measured(position)
    assert result.decay_range is not None
    deviation = _t30_deviation(position)
    turned = np.isfinite(result.t30) & (result.dynamic_range < 54.0)
    assert [
        band
        for band, turns in zip(
            rir_records.BANDS, turned & result.t30_valid, strict=True
        )
        if turns
    ] == list(_T30_BY_RANGE[position])
    for band, held in _T30_BY_RANGE[position].items():
        i = rir_records.BANDS.index(band)
        assert result.decay_range[i] == pytest.approx(held, abs=0.1), band
        assert abs(deviation[i]) <= 1.0, (band, deviation[i])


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
    onset = _iris_onset(position)
    with pytest.warns(room.RoomAcousticsWarning) as caught:
        room.room_parameters(ir, fs, rir_records.LIMITS, 3, onset_time_s=onset)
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
    against 5.05 s and 4.53 s, exact, and mark them invalid with the rest:
    the decay range the flag of a T30 reads is this same level.
    """
    result, _ = _measured(position)
    published = _published(position, "t30")
    published_xi = _class_published(position, "ξ T30 (‰)")
    t20 = rir_records.jnds("t20", result.t20, _published(position, "t20"))
    assert result.decay_range is not None
    for band in _T30_LOST[position]:
        i = rir_records.BANDS.index(band)
        assert math.isnan(result.t30[i]), band
        assert not bool(result.t30_valid[i]), band
        assert -45.0 < result.truncation_level[i] <= -43.0, band
        assert bool(result.t20_valid[i]), band
        assert abs(t20[i]) <= 1.0, (band, t20[i])
        assert result.decay_range[i] == pytest.approx(
            -result.truncation_level[i], abs=0.01
        ), band
        assert math.isfinite(published[i]), band
        assert published_xi[i] < _XI_LIMIT, band


def test_r8_reads_the_published_clarity_only_from_the_start_iris_took() -> None:
    """S3-Do_R8 from the start the library finds: C50 off by over three JNDs.

    The start the library finds, the first sample within 20 dB of the maximum
    (ISO 3382-1:2009, A.3.4), is the first rise of the record, within 0.05 ms,
    and 0.2 ms after the time the geometry gives; IRIS counted the published
    values from an arrival 18.92 ms later
    (``test_where_each_start_of_the_gallery_falls``). Given that start every
    band of C50 is within one JND
    (``test_each_band_within_one_jnd_but_the_cells_stated``). From either
    start the 200 Hz band sounds again before it meets its background.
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


# ---------------------------------------------------------------------------
# The centre time of the workbook, accounted for (module docstring)
# ---------------------------------------------------------------------------

#: Poles of the band filter that reproduces IRIS's Ts and EDT, and of the
#: library's.
_IRIS_POLES = reference_chains.FORWARD_POLES
_LIBRARY_POLES = 12
#: The centre of gravity of the impulse response of IRIS's filter, ms.
_IRIS_DELAY_MS = {100: 31.04, 250: 12.36, 1000: 3.10}
#: Where the delay of that filter alone leaves the library's Ts beyond one
#: JND of the workbook, ms: what is left is the shape of the band.
_BAND_SHAPE_MS = {
    ("S1-Do_R17", 100): 16.7,
    ("S2-Do_R6", 100): 11.6,
    ("S2-Do_R6", 160): 20.6,
    ("S3-Do_R8", 250): 10.8,
    ("S3-Do_R11", 100): -17.4,
    ("S3-Do_R11", 160): 13.8,
}


def _band_filter(centre: float, poles: int, fs: float) -> reference_chains.BandFilter:
    """A Butterworth one-third octave, two seconds of its impulse response kept."""
    edges = reference_chains.third_octave(centre)
    return reference_chains.BandFilter(edges, poles, fs, int(2.0 * fs))


def _filter_response(centre: float, poles: int, fs: float) -> np.ndarray:
    """The impulse response of :func:`_band_filter`."""
    return reference_chains.filter_response(*_band_filter(centre, poles, fs))


def _delay_ms(centre: float, poles: int, fs: float) -> float:
    """Centre of gravity of the squared impulse response of a band filter."""
    power = _filter_response(centre, poles, fs) ** 2
    return float(1e3 * np.dot(np.arange(power.size), power) / np.sum(power) / fs)


def _from_the_onset(
    ir: np.ndarray, fs: float, onset_s: float | None
) -> tuple[np.ndarray, int]:
    """The response from 1 ms before its onset, and the onset in it.

    The onset is the one given or, without one, the first sample within 20 dB
    of the maximum (ISO 3382-1:2009, A.3.4).
    """
    onset = reference_chains.onset(ir) if onset_s is None else round(onset_s * fs)
    start = max(onset - int(0.001 * fs), 0)
    return ir[start:], onset - start


def _centres_ms(
    response: np.ndarray, origin: int, fs: float, centre: float, poles: int
) -> tuple[float, float]:
    """Centre of gravity of a band, filtered forward and with no delay, in ms.

    With no delay, the band is the response filtered with the modulus of the
    filter's own and no phase, the part of it before the response included.
    The mean of the last tenth of the forward band is taken off every recorded
    sample in both.
    """
    n = response.size
    ring = _filter_response(centre, poles, fs)
    size = fft.next_fast_len(2 * (n + ring.size), real=True)
    spectrum, gain = fft.rfft(response, size), fft.rfft(ring, size)
    forward = fft.irfft(spectrum * gain, size)[:n] ** 2
    noise = float(np.mean(forward[n - n // 10 :]))
    recorded = np.arange(n) - origin
    ahead = np.dot(recorded, forward - noise) / np.sum(forward - noise)
    band = fft.irfft(spectrum * np.abs(gain), size) ** 2
    times = np.arange(size)
    times[(size + n) // 2 :] -= size
    moment = np.dot(times - origin, band) - noise * np.sum(recorded)
    still = moment / (np.sum(band) - noise * n)
    return float(1e3 * ahead / fs), float(1e3 * still / fs)


@functools.cache
def _accounted(position: str) -> dict[str, np.ndarray]:
    """The terms between the library's Ts and the workbook's, ms per band."""
    ir, fs = _w(position)
    onset = _iris_onset(position) if position in _GALLERY else None
    response, origin = _from_the_onset(ir, fs, onset)
    result, _ = _measured(position)
    centres = [float(centre) for centre in result.frequencies]
    iris = [_centres_ms(response, origin, fs, c, _IRIS_POLES) for c in centres]
    own = [_centres_ms(response, origin, fs, c, _LIBRARY_POLES)[1] for c in centres]
    return {
        "workbook": 1e3 * _published(position, "ts"),
        "library": 1e3 * np.asarray(result.ts),
        "forward": np.array([ahead for ahead, _ in iris]),
        "iris band": np.array([still for _, still in iris]),
        "library band": np.array(own),
        "delay": np.array([_delay_ms(c, _IRIS_POLES, fs) for c in centres]),
    }


@pytest.mark.parametrize("position", _POSITIONS)
def test_the_workbook_centre_time_is_that_of_a_forward_filter(position: str) -> None:
    """Six poles run forward and timed from the broadband onset read IRIS's Ts.

    Nothing of the library is in the chain. Within one JND (10 ms) in all 126
    cells of the seven positions; measured, 6.5 ms at most.
    """
    terms = _accounted(position)
    np.testing.assert_allclose(terms["forward"], terms["workbook"], rtol=0.0, atol=10.0)


@pytest.mark.parametrize("position", _POSITIONS)
def test_the_delay_left_in_the_workbook_is_that_of_its_filter(position: str) -> None:
    """The chain of IRIS less the centre of its own band is its filter's delay.

    That delay is the centre of gravity of the filter's impulse response,
    31.04 ms in the 100 Hz third and 3.10 ms at 1 kHz: what the chain reads of
    a lone impulse. Within half a JND in all 126 cells; measured, 2.4 ms at
    most.
    """
    terms = _accounted(position)
    for band, delay in _IRIS_DELAY_MS.items():
        i = rir_records.BANDS.index(band)
        assert terms["delay"][i] == pytest.approx(delay, abs=0.05)
    left = terms["forward"] - terms["iris band"]
    np.testing.assert_allclose(left, terms["delay"], rtol=0.0, atol=5.0)


def test_a_lone_impulse_reads_the_delay_of_the_filter_and_the_library_none() -> None:
    """A unit impulse through the chain of IRIS and through the library.

    The chain reads 31.04 ms in the 100 Hz third and 3.10 ms at 1 kHz, and
    ``room_parameters`` 0 in every band: the centre of gravity of an impulse at
    t = 0 (ISO 3382-1:2009, Equation (A.13)).
    """
    fs = 48000.0
    ir = np.zeros(int(3.0 * fs))
    ir[4800] = 1.0
    response, origin = _from_the_onset(ir, fs, None)
    result = room.room_parameters(ir, fs, limits=rir_records.LIMITS, fraction=3)
    np.testing.assert_allclose(result.ts, 0.0, atol=1e-9)
    for band, delay in _IRIS_DELAY_MS.items():
        centre = float(result.frequencies[rir_records.BANDS.index(band)])
        ahead, still = _centres_ms(response, origin, fs, centre, _IRIS_POLES)
        assert ahead == pytest.approx(delay, abs=0.05)
        assert still == pytest.approx(0.0, abs=1e-6)


@pytest.mark.parametrize("position", _POSITIONS)
def test_the_library_centre_time_is_that_of_its_own_band(position: str) -> None:
    """The library's Ts is the delay-free centre of a band of twelve poles.

    Within one JND in all 126 cells and within half of one from 100 to 315 Hz;
    measured, 2.1 ms at most there and 7.8 ms over all, at 500 Hz of
    ``S3-Do_R11``: the library truncates the band where it meets its
    background and adds the tail (ISO 3382-1:2009, 5.3.3), and the reference
    here takes the mean of the last tenth off to the end of the record.
    """
    terms = _accounted(position)
    off = np.abs(terms["library"] - terms["library band"])
    assert np.all(off <= 10.0), off
    assert np.all(off[: rir_records.BANDS.index(400)] <= 5.0), off


@pytest.mark.parametrize("position", _POSITIONS)
def test_the_library_centre_time_accounts_for_the_workbook(position: str) -> None:
    """The library's Ts plus the delay and the band shape is the workbook's.

    The band shape is the centre of IRIS's band of six poles less that of the
    library's of twelve, neither with a delay. Within one JND in all 126
    cells; measured, 6.6 ms at most and 0.1 ms in the median. With the delay
    alone six cells stay beyond one JND, by what :data:`_BAND_SHAPE_MS` says.
    """
    terms = _accounted(position)
    delayed = terms["library"] + terms["delay"] - terms["workbook"]
    shape = terms["iris band"] - terms["library band"]
    np.testing.assert_allclose(delayed + shape, 0.0, atol=10.0)
    beyond = {
        band: off
        for band, off in zip(rir_records.BANDS, delayed, strict=True)
        if abs(off) > 10.0
    }
    stated = {b: ms for (at, b), ms in _BAND_SHAPE_MS.items() if at == position}
    assert beyond.keys() == stated.keys()
    for band, off in beyond.items():
        assert off == pytest.approx(stated[band], abs=0.1), band
        assert 10.0 < abs(off) <= 25.0, band


# ---------------------------------------------------------------------------
# The early decay time of the workbook, accounted for (module docstring)
# ---------------------------------------------------------------------------

#: How close the chain of IRIS is held to its workbook, in JNDs: closer than
#: one, at which a filter of eight poles would pass too.
_CHAIN_JNDS = 0.25


def _forward_edt(
    ir: np.ndarray, fs: float, onset_s: float | None, centre: float, poles: int
) -> float:
    """EDT of one band by a filter run forward, as the workbook has it, s.

    The whole response is filtered and the band cut afterwards at the onset,
    the one given or the first sample within 20 dB of the maximum.
    """
    start = reference_chains.onset(ir) if onset_s is None else round(onset_s * fs)
    edges = reference_chains.third_octave(centre)
    band = reference_chains.forward_band(ir, fs, edges, poles)
    curve = reference_chains.decay_curve_db(band[start:])
    return reference_chains.line_time(curve, fs, 0.0, -10.0)


@functools.cache
def _early_decays(position: str) -> dict[str, np.ndarray]:
    """EDT less the workbook's by each reading, in JNDs, per band.

    ``forward``: the chain of IRIS, six poles. ``forward 8``: the same with
    eight. ``still 6`` and ``still 12``: the band of six and of twelve poles
    with its windows cut before the filter, which leaves no delay in it.
    """
    ir, fs = _w(position)
    onset = _iris_onset(position) if position in _GALLERY else None
    response, origin = _from_the_onset(ir, fs, onset)
    result, _ = _measured(position)
    read: dict[str, list[float]] = {
        "forward": [],
        "forward 8": [],
        "still 6": [],
        "still 12": [],
    }
    for centre in (float(c) for c in result.frequencies):
        read["forward"].append(_forward_edt(ir, fs, onset, centre, _IRIS_POLES))
        read["forward 8"].append(_forward_edt(ir, fs, onset, centre, 8))
        for poles in (_IRIS_POLES, _LIBRARY_POLES):
            curve = _band_filter(centre, poles, fs).curve_db(response)[origin:]
            read[f"still {poles}"].append(
                reference_chains.line_time(curve, fs, 0.0, -10.0)
            )
    published = _published(position, "edt")
    found = {
        name: rir_records.jnds("edt", values, published)
        for name, values in read.items()
    }
    found["library"] = rir_records.jnds("edt", result.edt, published)
    return found


@pytest.mark.parametrize("position", _POSITIONS)
def test_the_workbook_early_decay_is_that_of_a_forward_filter(position: str) -> None:
    """Six poles run forward and a line from t = 0 to -10 dB read IRIS's EDT.

    Nothing of the library is in the chain. Within a quarter of one JND (5 %)
    in all 126 cells of the seven positions; measured, 0.18 JND at most. A
    filter of eight poles stays within one JND too, 0.96 at most, and leaves
    the quarter in some band of every position: one JND would not tell the two
    filters apart, and a quarter does.
    """
    read = _early_decays(position)
    np.testing.assert_allclose(read["forward"], 0.0, atol=_CHAIN_JNDS)
    assert np.any(np.abs(read["forward 8"]) > _CHAIN_JNDS)


@pytest.mark.parametrize("position", _POSITIONS)
def test_the_library_early_decay_is_that_of_its_own_band(position: str) -> None:
    """The library's EDT is that of twelve poles windowed before the filter.

    ISO 3382-1:2009, A.3.4. Both are read against the workbook, and stand
    within a quarter of one JND of each other in all 126 cells; measured, 0.14
    JND at most.
    """
    read = _early_decays(position)
    off = read["library"] - read["still 12"]
    np.testing.assert_allclose(off, 0.0, atol=_CHAIN_JNDS)


#: The cells of EDT beyond one JND of the workbook, ``S1-Do_R1`` included, and
#: what takes the chain of IRIS there: the delay of its filter, the width of
#: its band, or the two together.
_EDT_CAUSES = {
    ("S1-Do_R1", 160): "both",
    ("S1-Do_R1", 200): "delay",
    ("S1-Do_R1", 5000): "band",
    ("S1-Do_R2", 100): "delay",
    ("S1-Do_R2", 200): "delay",
    ("S1-Do_R2", 5000): "band",
    ("S1-Do_R17", 100): "band",
    ("S2-Do_R6", 400): "band",
}


def test_why_an_early_decay_time_lies_beyond_one_jnd() -> None:
    """The delay of IRIS's filter or the width of its band, cell by cell.

    The chain of IRIS reads each cell within a quarter of one JND. Its band of
    six poles with the delay taken out of it lies beyond one JND where the
    delay is the cause, and still within a quarter where it is not; there, the
    band of twelve poles with no delay lies beyond one JND, on the side the
    library does. At 160 Hz of ``S1-Do_R1`` neither does it alone: the delay
    is 0.80 JND of it and the width the other 0.5.
    """
    beyond = {
        (position, band)
        for position in _POSITIONS
        for band, jnd in zip(
            rir_records.BANDS, _early_decays(position)["library"], strict=True
        )
        if abs(jnd) > 1.0
    }
    assert beyond == set(_EDT_CAUSES)
    for (position, band), cause in _EDT_CAUSES.items():
        i = rir_records.BANDS.index(band)
        cell = {name: jnds[i] for name, jnds in _early_decays(position).items()}
        assert abs(cell["forward"]) <= _CHAIN_JNDS, (position, band)
        assert abs(cell["still 12"]) > 1.0, (position, band)
        assert cell["still 12"] * cell["library"] > 0.0, (position, band)
        still = abs(cell["still 6"])
        if cause == "delay":
            assert still > 1.0, (position, band)
        elif cause == "band":
            assert still <= _CHAIN_JNDS, (position, band)
        else:
            assert still == pytest.approx(0.80, abs=0.02), (position, band)


#: Every position of the deposit, by source: source 1 has no receiver 5.
_ALL_POSITIONS = (
    *(f"S1-Do_R{n}" for n in (1, 2, 3, 4, *range(6, 24))),
    *(f"S2-Do_R{n}" for n in range(1, 13)),
    *(f"S3-Do_R{n}" for n in range(1, 13)),
)
#: A committed position of each workbook, whose record names it.
_BOOK_OF = {"S1": "S1-Do_R1", "S2": "S2-Do_R6", "S3": "S3-Do_R7"}
#: The third octaves the workbooks give, 50 Hz to 10 kHz.
_ALL_BANDS = (50, 63, 80, *rir_records.BANDS, 6300, 8000, 10000)
#: Their exact centres, 1000 10^(k/10) Hz.
_ALL_BANDS_EXACT = tuple(1000.0 * 10.0 ** (k / 10.0) for k in range(-13, 11))


@functools.cache
def _deposit_values(source: str, group: str) -> dict[str, np.ndarray]:
    """``group`` over :data:`_ALL_BANDS` of every position of one workbook."""
    deposit = oracle_data.resolve(oracle_data.RIR_STNICHOLAS).path
    assert deposit is not None
    book = _EXPECTED[_BOOK_OF[source]]["workbook"]
    cells = oracle_data.rirdata().xlsx_sheet(deposit / book, "Parameters")
    columns = [ref[:-1] for ref in cells if re.fullmatch(r"[A-Z]+3", ref)]
    columns.sort(key=lambda column: (len(column), column))
    first = next(i for i, c in enumerate(columns) if cells.get(f"{c}2") == group)
    bands: dict[int, str] = {}
    for column in columns[first:]:
        if bands and f"{column}2" in cells:
            break
        bands[round(float(cells[f"{column}3"]))] = column
    return {
        str(label).replace("R-", "R"): np.array(
            [cells[f"{bands[band]}{ref[1:]}"] for band in _ALL_BANDS], dtype=float
        )
        for ref, label in cells.items()
        if re.fullmatch(r"B\d+", ref) and str(label).startswith(source)
    }


@functools.cache
def _deposit_distances() -> dict[str, float]:
    """The source-receiver distance IRIS found, m, by position."""
    deposit = oracle_data.resolve(oracle_data.RIR_STNICHOLAS).path
    assert deposit is not None
    table = (deposit / "source_receiver_distances.csv").read_text(encoding="utf-8")
    rows = csv.DictReader(table.splitlines(), delimiter=";")
    return {
        f"{row['source']}-Do_R{row['receiver']}": float(
            row["distance_iris_m"].replace(",", ".")
        )
        for row in rows
    }


def _deposit_w(position: str) -> tuple[np.ndarray, float, float | None]:
    """The W channel of a position of the deposit, its rate and IRIS's onset."""
    source = position[:2]
    samples, fs = rir_records.read_local(
        oracle_data.RIR_STNICHOLAS,
        f"Nikolauskapelle_Source{source[1]}_BRIR/{position}.wav",
    )
    onset = _deposit_distances()[position] / _SPEED_OF_SOUND if source == "S3" else None
    return samples[0], fs, onset


@functools.cache
def _deposit_measured(position: str) -> room.RoomAcousticsResult:
    """The library's parameters of a position over 24 third octaves."""
    ir, fs, onset = _deposit_w(position)
    with warnings.catch_warnings():
        # Pinned above on the committed positions, the only ones that raise it.
        warnings.filterwarnings(
            "ignore",
            message=r"The \S+ Hz band sounds again before its decay meets",
            category=room.RoomAcousticsWarning,
        )
        result = room.room_parameters(
            ir, fs, limits=(50.0, 10000.0), fraction=3, onset_time_s=onset
        )
    assert np.allclose(result.frequencies, _ALL_BANDS, rtol=0.06)
    return result


@functools.cache
def _deposit_accounted(position: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Ts of the library less that of the workbook, ms, over 24 third octaves.

    As read, with the delay of IRIS's filter added, and with the shape of its
    band added too.
    """
    source = position[:2]
    ir, fs, onset = _deposit_w(position)
    result = _deposit_measured(position)
    response, origin = _from_the_onset(ir, fs, onset)
    raw = 1e3 * np.asarray(result.ts) - _deposit_values(source, "Ts (ms)")[position]
    centres = [float(centre) for centre in result.frequencies]
    delay = np.array([_delay_ms(c, _IRIS_POLES, fs) for c in centres])
    shape = np.array(
        [
            _centres_ms(response, origin, fs, c, _IRIS_POLES)[1]
            - _centres_ms(response, origin, fs, c, _LIBRARY_POLES)[1]
            for c in centres
        ]
    )
    return raw, raw + delay, raw + delay + shape


@pytest.mark.parametrize("position", _ALL_POSITIONS)
def test_every_position_accounts_for_its_centre_time(position: str) -> None:
    """The library's Ts plus the delay and the band shape is the workbook's.

    The 46 positions of the deposit in the 24 third octaves its workbooks give,
    50 Hz to 10 kHz: 1104 cells, all within one JND (10 ms); measured, 7.8 ms
    at most and 0.1 ms in the median.
    """
    _, _, accounted = _deposit_accounted(position)
    np.testing.assert_allclose(accounted, 0.0, atol=10.0)


#: The bands whose Ts lay within one JND (10 ms) of the workbook while the
#: library read it as the area under the early curve, and no longer does: ms
#: from the workbook then and now, with no term added.
_LEAVING_ONE_JND: dict[tuple[str, int], tuple[float, float]] = {
    ("S1-Do_R2", 160): (-8.6, -11.5),
    ("S1-Do_R8", 100): (-5.5, -12.1),
    ("S1-Do_R13", 125): (-7.1, -10.6),
    ("S1-Do_R13", 250): (-9.5, -10.3),
    ("S1-Do_R16", 200): (-9.0, -11.7),
    ("S1-Do_R17", 100): (-3.5, -14.4),
    ("S1-Do_R19", 100): (-9.6, -15.2),
    ("S1-Do_R21", 63): (-8.9, -27.0),
    ("S1-Do_R22", 250): (-9.8, -10.1),
    ("S1-Do_R23", 100): (-9.1, -19.4),
    ("S1-Do_R23", 250): (-9.5, -10.1),
    ("S2-Do_R1", 160): (-5.5, -10.3),
    ("S2-Do_R2", 400): (-9.8, -10.4),
    ("S2-Do_R8", 200): (-8.2, -11.7),
    ("S2-Do_R8", 400): (-9.7, -10.4),
    ("S2-Do_R10", 200): (-9.7, -12.1),
    ("S2-Do_R12", 80): (-2.4, -16.2),
    ("S2-Do_R12", 160): (-5.6, -10.3),
    ("S3-Do_R2", 160): (-9.9, -11.9),
    ("S3-Do_R4", 250): (-9.9, -10.6),
}
#: The bands that entered it, and the same two figures.
_ENTERING_ONE_JND: dict[tuple[str, int], tuple[float, float]] = {
    ("S1-Do_R9", 630): (-10.01, -9.51),
    ("S1-Do_R15", 160): (17.0, 7.5),
    ("S1-Do_R20", 63): (43.7, -3.2),
    ("S2-Do_R4", 315): (-10.3, -9.98),
    ("S3-Do_R7", 315): (-10.1, -9.7),
}
#: The bands that left it with the delay of IRIS's filter added, and the same
#: two figures with it: 50 Hz and 100 Hz, where the shape of its band moves Ts
#: by as much.
_LEAVING_WITH_THE_DELAY: dict[tuple[str, int], tuple[float, float]] = {
    ("S1-Do_R21", 100): (9.3, 10.5),
    ("S3-Do_R1", 50): (2.0, 10.1),
    ("S3-Do_R6", 100): (-7.0, -10.8),
    ("S3-Do_R12", 50): (8.4, 13.5),
}


def test_r8_from_its_own_onset_leaves_one_jnd_of_ts_in_two_bands() -> None:
    """Ts of S3-Do_R8 at 80 and 100 Hz, from the onset the library finds.

    Timed from the onset IRIS uses, neither band lay within one JND of the
    workbook before or lies there now. From the library's own, which its
    direct sound behind the balustrade moves
    (:func:`test_r8_from_its_own_onset_misreads_the_clarity`), the area under
    the early curve read 9.8 ms and 8.4 ms under it, an agreement of two
    errors; the centre of gravity reads 16.1 ms and 11.0 ms under it.
    """
    samples, fs = rir_records.read_local(
        oracle_data.RIR_STNICHOLAS, "Nikolauskapelle_Source3_BRIR/S3-Do_R8.wav"
    )
    own = room.room_parameters(samples[0], fs, limits=(80.0, 100.0), fraction=3)
    stated = _deposit_values("S3", "Ts (ms)")["S3-Do_R8"][
        [_ALL_BANDS.index(band) for band in (80, 100)]
    ]
    np.testing.assert_allclose(1e3 * own.ts - stated, (-16.07, -10.96), atol=0.1)


def test_which_of_the_1104_cells_each_term_brings_within_one_jnd() -> None:
    """738 as read, 1055 with the delay of IRIS's filter, 1104 with its shape.

    Read as the area under the early curve, as the library did until the
    centre time took the centre of gravity of the band, the first two were 753
    and 1013. As read, the 20 cells of :data:`_LEAVING_ONE_JND` leave one JND
    and the 5 of :data:`_ENTERING_ONE_JND` enter it: the first agreed because
    the error of that reading offset part of the delay in the workbook. With
    the delay added 46 enter and the 4 of :data:`_LEAVING_WITH_THE_DELAY`
    leave. Every one of them is within one JND with the two terms
    (:func:`test_every_position_accounts_for_its_centre_time`).
    """
    read, delayed, accounted = (
        np.array(column)
        for column in zip(*map(_deposit_accounted, _ALL_POSITIONS), strict=True)
    )
    assert read.size == 1104
    counts = [int(np.count_nonzero(np.abs(d) <= 10.0)) for d in (read, delayed)]
    assert counts == [738, 1055]
    assert np.all(np.abs(accounted) <= 10.0)
    assert len(_LEAVING_ONE_JND) - len(_ENTERING_ONE_JND) == 753 - 738
    for cells, table, leaves in (
        (read, _LEAVING_ONE_JND, True),
        (read, _ENTERING_ONE_JND, False),
        (delayed, _LEAVING_WITH_THE_DELAY, True),
    ):
        for (position, band), (before, now) in table.items():
            off = cells[_ALL_POSITIONS.index(position), _ALL_BANDS.index(band)]
            assert off == pytest.approx(now, abs=0.1), (position, band)
            assert bool(abs(off) > 10.0) is leaves, (position, band)
            assert (abs(before) > 10.0) is not leaves, (position, band)


#: The two early supports of the deposit the library withholds for the cuts of
#: their window: the published value and the one those windows give, dB, and what
#: the window from 20 ms to 100 ms, filtered alone, and its two cuts together
#: hold of what the band holds of the whole response.
_WITHHELD_SUPPORT: dict[str, tuple[float, float, float, float]] = {
    "S1-Do_R20": (14.04, 12.71, 1.02, 0.63),
    "S1-Do_R22": (10.48, 9.99, 1.33, 0.61),
}


def _energy_through(band: np.ndarray, part: np.ndarray) -> float:
    """What a band filter, given by its impulse response, delivers of a part."""
    return float(np.sum(signal.fftconvolve(part, band) ** 2))


@pytest.mark.parametrize("position", list(_WITHHELD_SUPPORT))
def test_the_early_support_of_two_positions_is_withheld_at_63_hz(position: str) -> None:
    """Declared: two early supports near the published ones, read as NaN.

    In the 63 Hz third the window from 20 ms to 100 ms, filtered alone, holds
    more than the band holds of the whole response, and its cuts more than half
    of that, so the library gives no value. The workbook cuts its windows
    before it filters them too, and prints one 1.33 dB and 0.49 dB from what the
    windows give. ISO 3382-1:2009, C.2 defines the support in octaves from
    250 Hz to 2 kHz at 1 m from the source; these are thirds at 12.90 m and
    6.85 m. The 80 Hz third is read, within the 1 dB the standard gives a single
    position (C.2.4).

    What a cut delivers of itself is half of what the band holds of its two sides
    filtered apart less what it holds of them together.
    """
    published, alone, holds, of_cuts = _WITHHELD_SUPPORT[position]
    ir, fs, onset = _deposit_w(position)
    with pytest.warns(
        room.AuditoriumWarning, match=r"63 Hz band of 'ir'[^.]*early support"
    ) as caught:
        read = room.stage_support(ir, fs, limits=(63.0, 80.0), fraction=3)
    assert len(caught) == 1
    assert np.isnan(read.early).tolist() == [True, False]
    assert np.all(np.isfinite(read.late))
    stated = _deposit_values("S1", "ST Early (dB)")[position][1:3]
    assert stated[0] == pytest.approx(published, abs=0.005)
    assert abs(float(read.early[1]) - stated[1]) <= 1.0

    response, origin = _from_the_onset(ir, fs, onset)
    band = _filter_response(_ALL_BANDS_EXACT[1], _LIBRARY_POLES, fs)
    ends = [origin + round(t * fs) for t in (0.010, 0.020, 0.100)]
    direct, early, whole = (
        _energy_through(band, part)
        for part in (response[: ends[0]], response[ends[1] : ends[2]], response)
    )
    assert early / whole == pytest.approx(holds, abs=0.01)
    cuts = math.fsum(
        _energy_through(band, response[:end])
        + _energy_through(band, response[end:])
        - whole
        for end in ends[1:]
    )
    assert 0.5 * cuts / whole == pytest.approx(of_cuts, abs=0.01)
    assert 10.0 * math.log10(early / direct) == pytest.approx(alone, abs=0.05)


@functools.cache
def _b_format(position: str) -> tuple[np.ndarray, np.ndarray, np.ndarray, float]:
    """The pressure, X and Y of a gallery position, and the sample rate.

    The deposit is FuMa B-format, which records W 3 dB down: the pressure is
    √2 W, and X and Y are at unit gain. The channels only these tests read are
    committed over their first half second, and the three are read over it:
    the fractions end 80 ms after a start that falls by 55.5 ms.
    """
    channels: dict[str, np.ndarray] = {}
    rate = 0.0
    for path, names in _B_FORMAT[position]:
        samples, rate = rir_records.read(path)
        channels.update(zip(names, np.atleast_2d(samples), strict=True))
    shared = min(len(channel) for channel in channels.values())
    w, x, y = (channels[name][:shared] for name in "WXY")
    return math.sqrt(2.0) * w, x, y, rate


def _found_start(position: str) -> int:
    """The sample the library counts a gallery record from when none is given."""
    pressure, _, _, fs = _b_format(position)
    return _decay.broadband_onset(pressure, fs).index


def _direction(position: str, onset: float | None) -> float:
    """Where the first millisecond from a start arrives from, rad from X to Y."""
    pressure, x, y, fs = _b_format(position)
    first = _found_start(position) if onset is None else round(onset * fs)
    cut = slice(first, first + round(_DIRECTION_S * fs))
    return math.atan2(
        float(np.sum(pressure[cut] * y[cut])), float(np.sum(pressure[cut] * x[cut]))
    )


@functools.cache
def _gallery_fraction(
    position: str, onset: float | None, weighting: _Weighting, lateral: _LateralOf
) -> np.ndarray:
    """A lateral fraction of a gallery position, per third octave.

    ``lateral`` is the record the figure-of-eight gives: ``"x"``, ``"y"``,
    ``"diagonal"``, (X + Y) / √2, all three from 250 Hz up, or ``"null"``,
    the one steered with its null where the first millisecond from the start
    arrives from, from 100 Hz up.
    """
    pressure, x, y, fs = _b_format(position)
    if lateral == "null":
        theta = _direction(position, onset)
        channel = -math.sin(theta) * x + math.cos(theta) * y
    elif lateral == "diagonal":
        channel = (x + y) / math.sqrt(2.0)
    else:
        channel = x if lateral == "x" else y
    lowest = rir_records.LIMITS[0] if lateral == "null" else float(_LATERAL_FROM)
    result = room.early_lateral_energy_fraction(
        pressure,
        channel,
        fs,
        weighting=weighting,
        limits=(lowest, rir_records.LIMITS[1]),
        fraction=3,
        onset_time_s=onset,
    )
    return np.asarray(result.energy_fraction, dtype=float)


def _steered(position: str, onset: float | None, theta: np.ndarray) -> np.ndarray:
    """JLF from 250 Hz with the null at each direction ``theta``, rad.

    The energy of -sin θ X + cos θ Y is a quadratic form of θ, so the
    fractions of X, of Y and of their diagonal give it for every direction.
    """
    jx, jy, jd = (
        _gallery_fraction(position, onset, "squared", "x"),
        _gallery_fraction(position, onset, "squared", "y"),
        _gallery_fraction(position, onset, "squared", "diagonal"),
    )
    sine, cosine = np.sin(theta)[:, None], np.cos(theta)[:, None]
    cross = jd - (jx + jy) / 2.0
    return sine**2 * jx + cosine**2 * jy - 2.0 * sine * cosine * cross


def _fraction_jnds(position: str, group: str, measured: np.ndarray) -> np.ndarray:
    """``measured`` minus the published fraction, in JNDs, in its top bands."""
    published = _class_published(position, group)[-measured.shape[-1] :]
    return np.asarray(
        rir_records.jnds("energy_fraction", measured, published), dtype=float
    )


def _single_lateral(position: str, group: str, measured: np.ndarray) -> float:
    """The single number of a lateral fraction, 125 Hz to 1 kHz, in JNDs off."""
    index = [rir_records.BANDS.index(band) for band in _SINGLE_LATERAL]
    published = _class_published(position, group)
    return float(
        rir_records.jnds(
            "energy_fraction", np.mean(measured[index]), np.mean(published[index])
        )
    )


@pytest.mark.parametrize("position", list(_LATER_START))
def test_no_direction_of_the_null_reads_the_published_fraction_but_from_the_start_iris_took(
    position: str,
) -> None:
    """The published JLF is counted from the start IRIS took, whatever the null.

    Whole degrees of the null over a half turn, 14 third octaves each. From
    the start IRIS took, 8, 28 and 24 degrees read every cell within one JND.
    From the start the library finds none does: the best leave 3, 4 and 3
    cells beyond, and the smallest largest deviation is 1.44, 1.61 and
    1.61 JND. So the difference is the start and not the steering.
    """
    iris = _iris_onset(position)
    degrees = np.radians(np.arange(180.0))
    theirs = np.abs(_fraction_jnds(position, "LF", _steered(position, iris, degrees)))
    found = np.abs(_fraction_jnds(position, "LF", _steered(position, None, degrees)))
    assert np.count_nonzero(np.all(theirs <= 1.0, axis=1)) >= 5
    assert np.min(np.count_nonzero(found > 1.0, axis=1)) >= 2
    assert np.min(np.max(found, axis=1)) >= 1.3
    # The quadratic form is the fraction of the record steered there, to the
    # rounding: 5.3e-15 at most over the three positions.
    direct = _gallery_fraction(position, iris, "squared", "null")[_STEERED_FROM:]
    steered = _steered(position, iris, np.array([_direction(position, iris)]))[0]
    assert steered == pytest.approx(direct, abs=1e-3)


@pytest.mark.parametrize("position", list(_LATER_START))
def test_the_cosine_fraction_reads_the_published_one_from_the_start_iris_took(
    position: str,
) -> None:
    """JLFC with the null where the first millisecond from each start arrives.

    From the start IRIS took every cell is within one JND (largest 0.51, 0.64
    and 0.39), and so are the single numbers of JLFC (+0.06, +0.04, +0.17)
    and of JLF (+0.10, +0.11, +0.21). From the start the library finds, 7, 8
    and 4 cells of JLFC lie beyond.
    """
    iris = _iris_onset(position)
    cosine = _gallery_fraction(position, iris, "cosine", "null")
    squared = _gallery_fraction(position, iris, "squared", "null")
    theirs = _fraction_jnds(position, "LFC", cosine)[_STEERED_FROM:]
    assert np.all(np.abs(theirs) <= 1.0), theirs
    assert abs(_single_lateral(position, "LFC", cosine)) <= 1.0
    assert abs(_single_lateral(position, "LF", squared)) <= 1.0
    own = _gallery_fraction(position, None, "cosine", "null")
    found = _fraction_jnds(position, "LFC", own)[_STEERED_FROM:]
    assert np.count_nonzero(np.abs(found) > 1.0) >= _LATER_START[position], found


@pytest.mark.parametrize(("group", "weighting"), [("LF", "squared"), ("LFC", "cosine")])
@pytest.mark.parametrize("start", ["found", "iris"])
def test_r7_steered_reads_the_published_fractions_from_either_start(
    start: str, group: str, weighting: _Weighting
) -> None:
    """``S3-Do_R7``, whose two starts lie 2.57 ms apart: every cell in one JND.

    Largest 0.54 (JLF) and 0.53 (JLFC) from the start the library finds, and
    0.30 and 0.47 from the one IRIS took. The lateral record is timed from
    the start of the omnidirectional one: from its own, 8.98 ms later, four
    cells of each would lie beyond.
    """
    onset = None if start == "found" else _iris_onset("S3-Do_R7")
    measured = _gallery_fraction("S3-Do_R7", onset, weighting, "null")
    deviation = _fraction_jnds("S3-Do_R7", group, measured)[_STEERED_FROM:]
    assert np.all(np.abs(deviation) <= 1.0), deviation
    assert abs(_single_lateral("S3-Do_R7", group, measured)) <= 1.0


@pytest.mark.parametrize("position", list(_GALLERY_STARTS_MS))
def test_where_each_start_of_the_gallery_falls(position: str) -> None:
    """The first rise of the record, the start found and the one IRIS took.

    The first rise is the first sample 30 dB over the maximum of the first
    15 ms, before any sound can arrive (the nearest gallery path takes 24 ms).
    """
    pressure, _, _, fs = _b_format(position)
    squared = pressure**2
    background = float(np.max(squared[: round(0.015 * fs)]))
    rise = int(np.argmax(squared >= 1000.0 * background)) / fs
    found = _found_start(position) / fs
    iris = _iris_onset(position)
    expected_rise, after_the_rise, later = _GALLERY_STARTS_MS[position]
    assert 1e3 * rise == pytest.approx(expected_rise, abs=0.2)
    assert 1e3 * (found - rise) == pytest.approx(after_the_rise, abs=0.2)
    assert 1e3 * (iris - found) == pytest.approx(later, abs=0.1)
    if position in {"S3-Do_R7", "S3-Do_R8"}:
        assert 1e3 * (found - rise) < 0.1


def _deposit_early_decays(position: str) -> np.ndarray:
    """EDT by the chain of IRIS less the workbook's, in JNDs, per third octave."""
    ir, fs, onset = _deposit_w(position)
    published = _deposit_values(position[:2], "EDT (s)")[position]
    chain = [
        _forward_edt(ir, fs, onset, float(centre), _IRIS_POLES)
        for centre in _ALL_BANDS_EXACT
    ]
    return rir_records.jnds("edt", chain, published)


#: The cells of the deposit where the chain of IRIS stands further than a
#: quarter of one JND from the workbook's EDT, and how far, in JNDs.
_DEPOSIT_EDT_WIDER = {("S1-Do_R2", 63): 0.46, ("S1-Do_R13", 63): 0.29}


@pytest.mark.parametrize("position", _ALL_POSITIONS)
def test_every_position_accounts_for_its_early_decay_time(position: str) -> None:
    """The chain of IRIS reads the workbook's EDT in every position.

    The 46 positions of the deposit in the 24 third octaves its workbooks give,
    50 Hz to 10 kHz: 1104 cells, all within a quarter of one JND but two at
    63 Hz, held at their measured distance. Nothing of the library is in it.
    """
    chain = _deposit_early_decays(position)
    for band, jnd in zip(_ALL_BANDS, chain, strict=True):
        wider = _DEPOSIT_EDT_WIDER.get((position, band))
        if wider is None:
            assert abs(jnd) <= _CHAIN_JNDS, band
        else:
            assert abs(jnd) == pytest.approx(wider, abs=0.01), band
