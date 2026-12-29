#  Copyright (c) 2026. Jose Manuel Requena Plens
"""The values published with the committed room recordings, and the cells apart.

``tests/data/rir`` holds recordings whose authors published the room
parameters they computed from them. The oracle tests compare the library with
those values (``tests/room/test_rir_*_oracle.py``,
``tests/speech/test_sti_stnicholas_rir_oracle.py`` and
``test_sti_nikolauskapelle_oracle.py``), and so do the rows of the
conformance report (``scripts/conformance/domains/measured_rooms.py`` and
``speech.py``). Both read this module, so the report and the tests cannot
compare with different values, take a different tolerance or name different
cells as lying beyond it. It imports neither the analysis under test nor
pytest, since the report runs where pytest is not installed.

Every table of cells names what a comparison leaves outside its tolerance and
is asserted both ways by whoever reads it: a cell named here lies beyond, and
every other within. What is known of the reasons is in the docstring of the
oracle test of each collection.
"""

from __future__ import annotations

import functools
import json
import math
from typing import TYPE_CHECKING, Any

import numpy as np
import oracle_data

from phonometry import io as pio

if TYPE_CHECKING:
    from collections.abc import Mapping

    from numpy.typing import NDArray

#: ``tests/data/rir``.
RIR = oracle_data.DATA / "rir"

#: The third-octave range every room measurement here reads.
LIMITS = (100.0, 5000.0)

#: The nominal centres of the eighteen third-octave bands of :data:`LIMITS`.
BANDS = (
    100, 125, 160, 200, 250, 315, 400, 500, 630, 800,
    1000, 1250, 1600, 2000, 2500, 3150, 4000, 5000,
)  # fmt: skip

#: The limits a cell is held to, by the name
#: :class:`phonometry.room.RoomAcousticsResult` gives the quantity:
#: ``("rel", x)`` a fraction of the published value, ``("abs", x)`` a
#: difference in the quantity's unit (dB, a fraction, or seconds for Ts). They
#: are the just noticeable differences of ISO 3382-1:2009, Table A.1 (p. 12).
#: The table gives each for the mean of octave bands, 500 Hz and 1 kHz or
#: 125 Hz to 1 kHz for the lateral fractions, and it is asked here of each
#: one-third octave. It gives no JND for T20 or T30: ISO 3382-2:2008, 4.3.4
#: assumes of the precision method a nominal accuracy better than 5 % in
#: one-third-octave bands (2.5 % in octave bands), which is the figure used for
#: them. Nor does it give one for C50, which borrows the 1 dB of C80.
JND: dict[str, tuple[str, float]] = {
    "edt": ("rel", 0.05),
    "t20": ("rel", 0.05),
    "t30": ("rel", 0.05),
    "c80": ("abs", 1.0),
    "c50": ("abs", 1.0),
    "d50": ("abs", 0.05),
    "ts": ("abs", 0.010),
    "energy_fraction": ("abs", 0.05),
}

#: The limit of an STI: the maximum deviation, about 0.02 STI, that
#: IEC 60268-16:2011, 5.4 (p. 26) gives between repeated measurements of the full
#: STI over 10 s for each modulation index in stationary noise.
STI_LIMIT = 0.02


def jnds(name: str, measured: object, published: object) -> NDArray[np.float64]:
    """How far ``measured`` lies from ``published``, in JNDs of :data:`JND`.

    Signed (positive where the library reads more); NaN where either is NaN.
    """
    kind, step = JND[name]
    lib = np.asarray(measured, dtype=np.float64)
    ref = np.asarray(published, dtype=np.float64)
    if kind == "rel":
        return np.asarray((lib / ref - 1.0) / step, dtype=np.float64)
    return np.asarray((lib - ref) / step, dtype=np.float64)


def read(relative: str) -> tuple[NDArray[np.float64], float]:
    """The samples (channels first) and the sample rate of a committed file."""
    signal = pio.read(RIR / relative)
    return np.asarray(signal, dtype=np.float64), float(signal.fs)


@functools.cache
def expected(folder: str) -> dict[str, Any]:
    """The transcription of a collection, ``expected.json``."""
    text = (RIR / folder / "expected.json").read_text(encoding="utf-8")
    loaded: dict[str, Any] = json.loads(text)
    return loaded


def by_nearest_band(cells: Mapping[str, Mapping[str, Any]]) -> NDArray[np.float64]:
    """The published values of ``cells`` in :data:`BANDS`, by nearest centre.

    :param cells: Value records keyed by the centre the deposit prints, which
        for one third octave can be nominal, exact or, in BRAS, 155 Hz.
    """
    centres = np.array([float(band) for band in cells])
    values = np.array([float(cell["value"]) for cell in cells.values()])
    return np.asarray(
        [values[int(np.argmin(np.abs(centres - band)))] for band in BANDS],
        dtype=np.float64,
    )


# ---------------------------------------------------------------------------
# St. Nicholas Chapel (tests/data/rir/stnicholas)
# ---------------------------------------------------------------------------

#: The W channel of ``S1-Do_R1``.
_STNICHOLAS_R1 = oracle_data.DATA / "audio" / "nikolauskapelle" / "s1_do_r1_w.npz"

#: The workbook's group of each quantity, and the factor to seconds or to a
#: fraction.
STNICHOLAS_GROUPS: dict[str, tuple[str, float]] = {
    "edt": ("EDT (s)", 1.0),
    "t20": ("T20 (s)", 1.0),
    "t30": ("T30 (s)", 1.0),
    "c80": ("C80 (dB)", 1.0),
    "c50": ("C50 (dB)", 1.0),
    "d50": ("D50", 1.0),
    "ts": ("Ts (ms)", 1e-3),
}

#: The committed file of each position's W, and its channel in that file
#: (``None`` for a file of one channel). ``S1-Do_R1`` reads its W from
#: ``tests/data/audio/nikolauskapelle``.
STNICHOLAS_FILES: dict[str, tuple[str, int | None]] = {
    "S1-Do_R2": ("stnicholas/S1-Do_R2_W.wav", None),
    "S1-Do_R17": ("stnicholas/S1-Do_R17_W.wav", None),
    "S2-Do_R6": ("stnicholas/S2-Do_R6_W.wav", None),
    "S3-Do_R7": ("stnicholas/S3-Do_R7_WY.wav", 0),
    "S3-Do_R8": ("stnicholas/S3-Do_R8_W.wav", None),
    "S3-Do_R11": ("stnicholas/S3-Do_R11_W.wav", None),
}
#: The positions whose room parameters are compared.
STNICHOLAS_POSITIONS = ("S1-Do_R1", *STNICHOLAS_FILES)
#: Those read from the start IRIS took (the oracle test says why).
STNICHOLAS_GALLERY = ("S3-Do_R7", "S3-Do_R8", "S3-Do_R11")

#: Speed of sound of the IRIS start of the gallery positions, m/s, fitted out
#: of sample (the oracle test says how).
STNICHOLAS_SPEED_OF_SOUND = 340.6

#: W, X and Y of the gallery positions whose lateral fractions are read: the
#: committed files, with the channels each holds, in that order.
STNICHOLAS_B_FORMAT: dict[str, tuple[tuple[str, str], ...]] = {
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
#: The time the direction of the source is read over, from the start, s.
STNICHOLAS_DIRECTION_S = 1e-3

#: Cells beyond one JND, by position and quantity.
STNICHOLAS_BEYOND: dict[str, dict[str, tuple[int, ...]]] = {
    "S1-Do_R1": {"edt": (160, 200, 5000), "ts": (100, 125, 160, 200, 315)},
    "S1-Do_R2": {"edt": (100, 200, 5000), "ts": (100, 125, 160, 200, 250)},
    "S1-Do_R17": {"edt": (100,), "ts": (100, 125, 160, 200)},
    "S2-Do_R6": {"edt": (400,), "ts": (100, 125, 200, 250, 400)},
    "S3-Do_R7": {"ts": (100, 125, 160, 200)},
    "S3-Do_R8": {"ts": (100, 125, 160, 315)},
    "S3-Do_R11": {"ts": (100, 125, 200, 315)},
}
#: The bands that sound again before they meet their background, by position,
#: with the seconds after the direct sound at which each falls lowest before
#: it does: no T20 and no T30 is read there.
STNICHOLAS_SOUNDS_AGAIN: dict[str, dict[int, float]] = {
    "S3-Do_R8": {200: 3.470},
    "S3-Do_R11": {125: 3.418, 1000: 3.272},
}
#: The T30 ISO 3382-1:2009, 5.3.2 withholds, by position: a band truncated
#: less than 45 dB under the start of its curve.
STNICHOLAS_T30_WITHHELD: dict[str, tuple[int, ...]] = {
    "S1-Do_R2": (200, 250, 315, 400, 500),
    "S3-Do_R8": (125,),
}
#: Cells of the lateral fractions beyond one JND, by position and group of the
#: workbook, those of the gallery from the start IRIS took.
STNICHOLAS_LATERAL_BEYOND: dict[str, dict[str, tuple[int, ...]]] = {
    "S1-Do_R1": {"LF": (100, 160), "LFC": (100, 125, 160, 250)},
    "S3-Do_R4": {"LF": (100,), "LFC": (100, 200)},
    "S3-Do_R8": {"LF": (100,), "LFC": (100,)},
}


def stnicholas_published(position: str, quantity: str) -> NDArray[np.float64]:
    """The workbook's values of a quantity, or of a group, in :data:`BANDS`."""
    group, scale = STNICHOLAS_GROUPS.get(quantity, (quantity, 1.0))
    cells = expected("stnicholas")[position][group]
    return np.asarray(
        [cells[str(band)]["value"] * scale for band in BANDS], dtype=np.float64
    )


def stnicholas_sti(position: str) -> float:
    """The workbook's STI of a position, male voice, no noise."""
    value: float = expected("stnicholas")[position]["Speech"]["STI Male"]["value"]
    return value


@functools.cache
def stnicholas_w(position: str) -> tuple[NDArray[np.float64], float]:
    """The W channel of ``position`` and its sample rate."""
    if position == "S1-Do_R1":
        with np.load(_STNICHOLAS_R1) as stored:
            return stored["w"].astype(np.float64), float(stored["fs"])
    relative, channel = STNICHOLAS_FILES[position]
    samples, fs = read(relative)
    return (samples if channel is None else samples[channel]), fs


def stnicholas_iris_onset(position: str) -> float:
    """The start IRIS took, s: the distance it found over the fitted speed."""
    distance: float = expected("stnicholas")[position]["distance_iris_m"]["value"]
    return distance / STNICHOLAS_SPEED_OF_SOUND


@functools.cache
def stnicholas_b_format(
    position: str,
) -> tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.float64], float]:
    """The pressure, X and Y of a gallery position, and the sample rate.

    The deposit is FuMa B-format, which records W 3 dB down: the pressure is
    √2 W, and X and Y are at unit gain. The channels only the lateral
    fractions read are committed over their first half second, and the three
    are read over it: the fractions end 80 ms after a start that falls by
    55.5 ms.
    """
    channels: dict[str, NDArray[np.float64]] = {}
    rate = 0.0
    for path, names in STNICHOLAS_B_FORMAT[position]:
        samples, rate = read(path)
        channels.update(zip(names, np.atleast_2d(samples), strict=True))
    shared = min(len(channel) for channel in channels.values())
    w, x, y = (channels[name][:shared] for name in "WXY")
    return math.sqrt(2.0) * w, x, y, rate


def stnicholas_direction(position: str, first: int) -> float:
    """Where the millisecond from a sample arrives from, rad from X to Y."""
    pressure, x, y, fs = stnicholas_b_format(position)
    cut = slice(first, first + round(STNICHOLAS_DIRECTION_S * fs))
    return math.atan2(
        float(np.sum(pressure[cut] * y[cut])), float(np.sum(pressure[cut] * x[cut]))
    )


# ---------------------------------------------------------------------------
# BRAS (tests/data/rir/bras)
# ---------------------------------------------------------------------------

#: Source and receiver of the ten responses of a scene, in order.
BRAS_POSITIONS = tuple((source, mp) for source in (1, 2) for mp in range(1, 6))
#: The scenes whose ten responses are committed.
BRAS_COMMITTED = ("CR2", "CR4")

#: The deposit prints D50 in percent.
_BRAS_D50_PERCENT = 100.0

#: The cells beyond one JND, by scene. CR3 is read where the full set is at
#: hand.
BRAS_BEYOND: dict[str, dict[str, tuple[int, ...]]] = {
    "CR2": {"edt": (100,)},
    "CR3": {"c80": (100, 125), "d50": (100, 125)},
    "CR4": {"c80": (100, 125), "d50": (100, 125, 400, 500, 630, 1000)},
}
#: The cells the library gives of fewer than the ten responses, and of how
#: many.
BRAS_HELD_OF_TEN: dict[tuple[str, str, int], int] = {("CR2", "d50", 100): 9}


def bras_response(
    scene: str, source: int, mp: int
) -> tuple[NDArray[np.float64], float]:
    """A committed dodecahedron response of ``scene`` and its sample rate."""
    return read(f"bras/{scene}_RIR_LS{source}_MP{mp}_Dodecahedron.wav")


def bras_in_library_units(
    parameter: str, values: NDArray[np.float64]
) -> NDArray[np.float64]:
    """Values of an evaluation file, the D50 as a fraction and not in percent."""
    return values / _BRAS_D50_PERCENT if parameter == "D50" else values


def bras_published(scene: str, parameter: str) -> NDArray[np.float64]:
    """The deposit's mean over the ten responses, in :data:`BANDS`."""
    cells = expected("bras")[scene][parameter]
    return bras_in_library_units(parameter, by_nearest_band(cells))


# ---------------------------------------------------------------------------
# ACE (tests/data/rir/ace)
# ---------------------------------------------------------------------------

#: The authors' T20 and T30 of a cell agree within this fraction for the cell
#: to count: their per-band values hold outliers.
ACE_AGREEMENT = 0.10

#: The cells that count and lie beyond 5 % of the authors' value, by quantity
#: and record.
ACE_BEYOND: dict[str, dict[str, tuple[int, ...]]] = {
    "t20": {
        "Single_502_1_RIR": (315,),
        "Single_503_1_RIR": (100,),
        "Single_508_1_RIR": (160,),
        "Single_508_2_RIR": (160,),
        "Single_611_1_RIR": (200, 315),
        "Single_611_2_RIR": (160, 315),
        "Single_803_1_RIR": (100, 250),
        "Single_803_2_RIR": (160,),
    },
    "t30": {"Single_803_1_RIR": (160,), "Single_803_2_RIR": (160,)},
}
#: The cells that count and the library reads no value of.
ACE_NOT_READ: dict[str, dict[str, tuple[int, ...]]] = {
    "t20": {"Single_508_1_RIR": (100,), "Single_611_1_RIR": (100,)},
    "t30": {
        "Single_403a_1_RIR": (400, 500, 630, 800, 1000, 1250, 2000, 2500, 5000),
        "Single_403a_2_RIR": (500, 630, 800, 1250, 1600, 2000, 2500),
        "Single_502_2_RIR": (125,),
        "Single_503_1_RIR": (100,),
        "Single_508_1_RIR": (100, 160, 250),
        "Single_508_2_RIR": (125, 160),
        "Single_611_1_RIR": (100,),
        "Single_611_2_RIR": (125, 160),
        "Single_803_2_RIR": (125,),
    },
}


def ace_records() -> tuple[str, ...]:
    """The fourteen responses, two of each of seven rooms, by name."""
    return tuple(sorted(name for name in expected("ace") if name.startswith("Single_")))


def ace_published(record: str) -> dict[str, NDArray[np.float64]]:
    """The authors' ``t20`` and ``t30`` of a response in :data:`BANDS`."""
    return {
        name: by_nearest_band(expected("ace")[record][name.upper()])
        for name in ("t20", "t30")
    }


def ace_counts(published: Mapping[str, NDArray[np.float64]]) -> NDArray[np.bool_]:
    """The bands where the authors' own T20 and T30 agree within 10 %."""
    apart = np.abs(published["t30"] / published["t20"] - 1.0)
    return np.asarray(apart <= ACE_AGREEMENT, dtype=np.bool_)


# ---------------------------------------------------------------------------
# Detmold (tests/data/rir/detmold)
# ---------------------------------------------------------------------------

#: The stage response of the Konzerthaus, six capsules.
DETMOLD_FILE = "detmold/KH_C1S1R1_RevC1.wav"
#: The part of the record read, s (the oracle test says why).
DETMOLD_WINDOW_S = 4.0
#: The sheet's column of each quantity.
DETMOLD_COLUMNS = {
    "edt": "EDT (s)",
    "t20": "T20 (s)",
    "t30": "T30 (s)",
    "c80": "C80 (dB)",
    "ts": "TS (s)",
}
#: The cells of the two decay times beyond one JND.
DETMOLD_BEYOND: dict[str, tuple[int, ...]] = {
    "t20": (100, 125, 200, 250),
    "t30": (100, 315),
}


def detmold_published(quantity: str) -> NDArray[np.float64]:
    """The sheet's values of a quantity in :data:`BANDS`."""
    return by_nearest_band(expected("detmold")[DETMOLD_COLUMNS[quantity]])
