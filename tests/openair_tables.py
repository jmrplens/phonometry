#  Copyright (c) 2026. Jose Manuel Requena Plens
"""The thirty-nine tables of OpenAIR that one of its responses gives.

OpenAIR prints one table of room parameters for each of fifty-seven spaces and
names neither the response nor the method. For thirty-nine of them one response
at hand, through a Butterworth octave of four, six or eight poles run forward
over it and cut afterwards at the onset
(:func:`reference_chains.forward_band`), gives the C80 of the table within
0.25 dB in every octave from 500 Hz to 8 kHz. :data:`PAIRS` holds them with the
poles that do it. In eight the table is that of the mean of the two channels of
a stereo file. The other eighteen spaces are tied to no response at hand, and
their tables are not evidence of anything read here.

The tables do not come from one chain. Two more things differ between them, and
:class:`Pair` records both:

- the early decay time is six times a time to -10 dB counted in blocks of 512
  samples at 48 kHz in twenty-six tables, and the line of least squares of the
  first 10 dB in four. Nine follow neither;
- the background is left in the backward integral of T30 in some tables, and
  its mean power, that of the last tenth of the band, is taken off in others.
  In most the record is quiet enough for both to give the table.

Thirty-three tables are read from the workbook OpenAIR serves beside the
responses. The other six are pictures on the page of the space, and
:data:`PRINTED` holds what they print.

None of the responses is committed: ``tests/data/rir/openair-local`` and
``tests/data/rir/openair`` pin them and say where to get them.
"""

from __future__ import annotations

import functools
import hashlib
import math
from typing import TYPE_CHECKING, Literal, NamedTuple

import numpy as np
import oracle_data
import pytest
import rir_records

if TYPE_CHECKING:
    from numpy.typing import NDArray

#: The octaves of a table read here, 62.5 Hz to 8 kHz, and their columns.
CENTRES = tuple(1000.0 * 2.0**k for k in range(-4, 4))
_COLUMNS = "BCDEFGHI"
_ROWS = {"t30": 5, "edt": 7, "d50": 9, "c50": 11, "c80": 13}


class Pair(NamedTuple):
    """A table of OpenAIR and the response it is the table of."""

    #: OpenAIR's folder of the space.
    space: str
    #: The response, in its folder of the archive of the space.
    response: str
    #: What is read of it: ``omni``, the first channel, omnidirectional, of a
    #: response measured in the space; ``two``, the mean of two channels;
    #: ``one``, the first channel of a cardioid microphone, a contact
    #: microphone or a computed response.
    channel: Literal["omni", "two", "one"]
    #: The poles of the octave filter that gives the C80 of the table.
    poles: int
    #: How the table counts its early decay time.
    early_decay: Literal["blocks", "line", "neither"]
    #: What gives its T30: the background left in the integral, taken off it,
    #: either of the two, or neither.
    background: Literal["left in", "subtracted", "either", "neither"]
    #: Where the archive of the space keeps the folder, if not in the space's
    #: own name twice.
    folder: str | None = None

    @property
    def path(self) -> str:
        """The response in the full local set."""
        folder = self.folder or f"{self.space}/{self.space}"
        return f"extracted/{self.space}/{folder}/{self.response}"


# fmt: off
#: The thirty-nine pairs, by space.
PAIRS: dict[str, Pair] = {pair.space: pair for pair in (
    Pair("1st-baptist-nashville", "stereo/1st_baptist_nashville_balcony.wav", "two", 8, "blocks", "either"),
    Pair("PL001", "PL001-bformat/IR_EigenmikePL001F1_processed_Bformat.wav", "omni", 8, "line", "either", folder="PL001-UoY/PL001-UoY"),
    Pair("Theatre41", "Averaged_Theatre41_IRs/theatre41_CenterAVG_32_48.wav", "omni", 8, "line", "either", folder="Theatre41"),
    Pair("air-museum", "b-format/AR_bformat_S1R1_1.wav", "omni", 8, "neither", "either", folder="air-museum"),
    Pair("alcuin-college-university-york", "b-format/alcuin_s1r1_bformat.wav", "omni", 6, "neither", "subtracted"),
    Pair("cliffords-tower", "clifford-tower-IR-Bformat/clifford_tower_S1R1_Bformat.wav", "omni", 8, "line", "subtracted", folder="clifford-tower"),
    Pair("creswell-crags", "b-format/1_s_mainlevel_r_mainlevel2.wav", "omni", 4, "blocks", "neither"),
    Pair("dixon-studio-theatre-university-york", "b-format/r1_rir_bformat.wav", "omni", 6, "blocks", "either"),
    Pair("elveden-hall-suffolk-england", "stereo/1a_marble_hall.wav", "two", 6, "neither", "neither"),
    Pair("falkland-palace-bottle-dungeon", "b-format/bottledungeon1_sf_edited.wav", "omni", 6, "blocks", "either"),
    Pair("falkland-palace-royal-tennis-court", "b-format/falkland_tennis_court_b_format.wav", "omni", 8, "neither", "neither"),
    Pair("gill-heads-mine", "b-format/mine_site2_2way_bformat.wav", "omni", 6, "blocks", "either"),
    Pair("holy-trinity-church", "IRs_AVG/AVG_bformat_IR_holyTp1_32_48.wav", "omni", 8, "line", "either", folder="Holy_Trinity_Goodramgate"),
    Pair("innocent-railway-tunnel", "b-format/tunnel_entrance_f_1way_bformat.wav", "omni", 6, "blocks", "either"),
    Pair("koli-national-park-summer", "b-format/koli_summer_site1_4way_bformat.wav", "omni", 6, "blocks", "neither"),
    Pair("koli-national-park-winter", "b-format/koli_snow_site1_4way_bformat.wav", "omni", 6, "blocks", "neither"),
    Pair("lady-chapel-st-albans-cathedral", "b-format/stalbans_a_wxyz.wav", "omni", 4, "neither", "either"),
    Pair("r1-nuclear-reactor-hall", "b-format/r1_bformat-48k.wav", "omni", 6, "blocks", "either"),
    Pair("saint-lawrence-church-molenbeek-wersbeek-belgium", "stereo/ir_church_saint-laurentius_molenbeek_bekkevoort_belgium.wav", "two", 6, "blocks", "left in"),
    Pair("shrine-and-parish-church-all-saints-north-street-_", "mono/r1.wav", "omni", 6, "blocks", "neither"),
    Pair("slinky-ir", "mono/slinky_ir.wav", "one", 6, "neither", "either"),
    Pair("spokane-womans-club", "stereo/spokane_womans_club_ir.wav", "two", 6, "blocks", "either"),
    Pair("sports-centre-university-york", "mono/sportscentre_cardioid.wav", "one", 6, "blocks", "left in"),
    Pair("st-georges-episcopal-church", "stereo/st_georges_far.wav", "two", 8, "blocks", "subtracted"),
    Pair("st-margarets-church-national-centre-early-music", "b-format/r17_1st_configuration.wav", "omni", 6, "blocks", "either"),
    Pair("st-margarets-church-ncem-5-piece-band-spatial-measurements", "stereo/5_nt1_r.wav", "one", 6, "blocks", "either"),
    Pair("st-marys-abbey-reconstruction", "b-format/phase2_bformat.wav", "one", 6, "neither", "either"),
    Pair("st-patricks-church-patrington", "b-format/soundfield_s1r1.wav", "omni", 6, "blocks", "either"),
    Pair("st-patricks-church-patrington-model", "b-format/stpatricks_s1r1.wav", "one", 6, "blocks", "either"),
    Pair("stairway-university-york", "stereo/stairwell_ortf.wav", "two", 6, "blocks", "either"),
    Pair("terrys-factory-warehouse", "mono/terrys_warehouse_omni.wav", "omni", 6, "blocks", "neither"),
    Pair("terrys-typing-room", "b-format/terrys_typing_b_format.wav", "omni", 6, "blocks", "either"),
    Pair("trollers-gill", "b-format/dales_site2_4way_bformat.wav", "omni", 8, "blocks", "either"),
    Pair("tvisongur-sound-sculpture-iceland-model", "stereo/source1domefareceiver4domedobinaural.wav", "two", 8, "neither", "either"),
    Pair("tyndall-bruce-monument", "b-format/tyndall_bruce_b_format.wav", "omni", 6, "blocks", "neither"),
    Pair("usina-del-arte-symphony-hall", "stereo/usina_main_s1_p5.wav", "two", 6, "blocks", "either"),
    Pair("virtual-membranes", "mono/circularoutput.wav", "one", 6, "blocks", "neither"),
    Pair("wheldrake-wood", "IR_M30/S1R2_M30.wav", "omni", 8, "neither", "subtracted", folder="Forest-in-WheldrakeWood/Forest-in-WheldrakeWood"),
    Pair("york-minster", "b-format/minster1_bformat_48k.wav", "omni", 6, "blocks", "either"),
)}

#: The six tables OpenAIR prints as pictures, 62.5 Hz to 8 kHz: s, dB, and D50 as
#: a fraction. Wheldrake Wood starts at 125 Hz.
PRINTED: dict[str, dict[str, tuple[float, ...]]] = {
    "PL001": {
        "t30": (1.79, 1.22, 0.61, 0.62, 0.83, 1.23, 0.90, 0.42),
        "edt": (0.68, 1.26, 0.36, 0.45, 0.39, 0.24, 0.22, 0.23),
        "d50": (0.6793, 0.5163, 0.8878, 0.7935, 0.8768, 0.9307, 0.9230, 0.9203),
        "c50": (3.26, 0.28, 8.97, 5.85, 8.52, 11.28, 10.79, 10.62),
        "c80": (5.47, 0.78, 12.18, 11.02, 12.42, 15.89, 15.93, 16.75),
    },
    "Theatre41": {
        "t30": (0.73, 0.90, 0.91, 0.88, 0.80, 0.72, 0.66, 0.52),
        "edt": (0.90, 0.74, 0.77, 0.87, 0.76, 0.68, 0.57, 0.39),
        "d50": (0.5422, 0.6589, 0.5810, 0.6796, 0.7425, 0.7806, 0.8464, 0.9315),
        "c50": (0.73, 2.86, 1.42, 3.27, 4.60, 5.51, 7.41, 11.33),
        "c80": (6.98, 6.68, 3.98, 6.39, 6.86, 8.55, 10.78, 14.84),
    },
    "air-museum": {
        "t30": (1.72, 1.35, 2.26, 3.51, 4.20, 3.63, 1.69, 0.84),
        "edt": (0.71, 0.45, 0.79, 0.84, 0.65, 0.08, 0.06, 0.10),
        "d50": (0.13, 0.81, 0.86, 0.86, 0.90, 0.94, 0.97, 0.98),
        "c50": (-8.33, 6.40, 7.92, 7.75, 9.48, 12.13, 15.03, 16.48),
        "c80": (3.50, 12.66, 9.73, 9.63, 10.57, 13.34, 17.23, 19.39),
    },
    "cliffords-tower": {
        "t30": (2.67, 2.17, 2.34, 2.61, 2.39, 2.05, 1.40, 1.02),
        "edt": (1.70, 1.93, 2.68, 2.93, 2.38, 1.78, 0.90, 0.63),
        "d50": (0.3044, 0.2339, 0.1703, 0.3120, 0.3995, 0.6371, 0.7652, 0.8103),
        "c50": (-3.59, -5.15, -6.88, -3.43, -1.77, 2.44, 5.13, 6.31),
        "c80": (-1.09, -2.80, -3.44, -1.76, -0.19, 4.13, 7.09, 8.74),
    },
    "holy-trinity-church": {
        "t30": (0.79, 0.85, 1.22, 1.24, 1.27, 1.15, 0.96, 0.72),
        "edt": (0.63, 0.98, 1.14, 1.15, 1.21, 1.16, 1.00, 0.78),
        "d50": (0.2360, 0.3224, 0.6140, 0.6334, 0.5849, 0.6896, 0.7697, 0.8239),
        "c50": (-5.10, -3.23, 2.02, 2.38, 1.49, 3.47, 5.24, 6.70),
        "c80": (3.78, 3.17, 5.05, 3.76, 2.97, 5.02, 7.17, 9.15),
    },
    "wheldrake-wood": {
        "t30": (math.nan, 1.07, 0.69, 2.32, 2.58, 1.52, 1.06, 0.72),
        "edt": (math.nan, 0.10, 0.15, 0.08, 0.52, 0.28, 0.30, 0.36),
        "d50": (math.nan, 0.9704, 0.9752, 0.9746, 0.8748, 0.9458, 0.9353, 0.9143),
        "c50": (math.nan, 15.15, 15.94, 15.83, 8.44, 12.42, 11.60, 10.28),
        "c80": (math.nan, 17.27, 19.91, 18.51, 11.53, 15.99, 15.31, 13.74),
    },
}
# fmt: on

#: The twenty-five pairs whose response was measured in the space with an
#: omnidirectional microphone: what a table can say of the library.
OWN = tuple(space for space, pair in PAIRS.items() if pair.channel == "omni")


def of_early_decay(family: str) -> tuple[str, ...]:
    """The spaces whose table counts its early decay time as ``family`` says."""
    return tuple(s for s, pair in PAIRS.items() if pair.early_decay == family)


def _dataset(path: str) -> oracle_data.LocalDataset:
    """The collection that pins ``path``."""
    pins = oracle_data.rirdata().collections()["openair"].pins()
    return oracle_data.RIR_OPENAIR if path in pins else oracle_data.RIR_OPENAIR_LOCAL


@functools.lru_cache(maxsize=4)
def response(space: str) -> tuple[NDArray[np.float64], float]:
    """What :class:`Pair` says is read of the response of ``space``, and its rate."""
    pair = PAIRS[space]
    samples, fs = rir_records.read_local(_dataset(pair.path), pair.path)
    if samples.ndim == 1:
        return samples, fs
    if pair.channel == "two":
        return np.asarray(np.mean(samples, axis=0)), fs
    return np.ascontiguousarray(samples[0]), fs


@functools.cache
def table(space: str) -> dict[str, NDArray[np.float64]]:
    """OpenAIR's table of ``space``, 62.5 Hz to 8 kHz, NaN where it has no octave."""
    if space in PRINTED:
        return {name: np.array(values) for name, values in PRINTED[space].items()}
    response(space)
    # The response of a space and its workbook may come from two collections.
    deposit = oracle_data.resolve(oracle_data.RIR_OPENAIR_LOCAL).path
    if deposit is None:
        pytest.skip(rir_records.skip_reason(oracle_data.RIR_OPENAIR_LOCAL))
    relative = f"files/{space}/Data Tables/{space}.xlsx"
    pinned = oracle_data.rirdata().collections()["openair-local"].pins()[relative]
    assert hashlib.sha256((deposit / relative).read_bytes()).hexdigest() == pinned
    sheet = space if space == "1st-baptist-nashville" else "Sheet1"
    cells = oracle_data.rirdata().xlsx_sheet(deposit / relative, sheet)
    assert [cells[f"{column}3"] for column in _COLUMNS[:2]] == ["62.5 Hz", "125 Hz"]
    return {
        name: np.array([float(cells[f"{column}{row}"]) for column in _COLUMNS])
        for name, row in _ROWS.items()
    }
