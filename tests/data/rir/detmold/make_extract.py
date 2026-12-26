#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Rebuild ``tests/data/rir/detmold`` from the Detmold spatial RIR deposit.

The deposit (Zenodo, DOI 10.5281/zenodo.4116247, version 0.2, CC BY 4.0)
measured three halls of the Detmold University of Music. Kept, byte for byte:

- ``KH_C1S1R1_RevC1.wav``: Set A, the Konzerthaus with no artificial
  reverberation (``RevC1``), receiver R1 on the stage 62 cm behind the source,
  the six capsules of the open array (32-bit float, 48 kHz, 5.46 s). Its last
  second carries the harmonic images of the sweep. The deposit's
  ``StageParameters.xlsx`` publishes, in the sheet named for the original
  condition (no artificial reverberation) at receiver R1, ``KHoriginalR1``,
  one value per third octave, which this suite takes to be this response's
  (the deposit does not name the file; its measurement software is "Matlab +
  ITA Toolbox", ``KH_Measurement_Info.txt``), and ``expected.json``
  transcribes its columns EDT, T20, T30, C80 and TS, each value with its cell;
- Set C sampled the stage densely with three receivers at each position;
  position S2R10 is kept with all three:

  - ``S2R10_omni.wav``: the omnidirectional microphone, 1.5 s for a decay of
    about 1.5 s, with the longest initial time gap of the catalogue (13 ms);
  - ``S2R10_fig8.wav``: a true figure-of-eight microphone (Schoeps CCM 8),
    not a B-format channel;
  - ``S2R10_dummyhead.wav``: the two ears of a Neumann KU 100 dummy head.

  The deposit publishes no room parameter for Set C, so these files are
  regression records (``tests/data/rir/snapshots.json``) and consistency
  checks.

Thirteen more recordings of Set A are pinned and read by the local tests, not
committed (:data:`LOCAL_RECORDINGS`).

    python -I tests/data/rir/detmold/make_extract.py [--check] [deposit]
"""

from __future__ import annotations

import pathlib
import re
import sys

_PATH = str(pathlib.Path(__file__).resolve().parent.parent)
if _PATH not in sys.path:
    sys.path.insert(0, _PATH)

import rirdata

_SET_C = "SetC_DenseKH_LSOrchestra/Data/{}/S2R10.wav"
_KH = "SetA_SingleSources/Data/KonzertHaus/OpenArray/C1S1R1_RevC1.wav"
STAGE_PARAMETERS = "SetA_SingleSources/Documentation/StageParameters.xlsx"
#: The sheet of :data:`STAGE_PARAMETERS` that holds the values of ``_KH``.
SHEET = "KHoriginalR1"
#: The columns of :data:`SHEET` a test reads, by the title row 1 gives them.
COLUMNS = ("EDT (s)", "T20 (s)", "T30 (s)", "C80 (dB)", "TS (s)")
#: Fourteen more recordings, read by the local tests and not committed, of Set A
#: but for the last:
#: receivers R1 of the Konzerthaus with the artificial reverberation of
#: condition 7, from source positions C1 and C2, receiver R1 of the
#: Sommertheater and receiver R1 of the Brahmssaal, whose values
#: :data:`STAGE_PARAMETERS` publishes in the sheets ``DSToriginalR1`` and
#: ``BSoriginalR1``, receivers R2, R3 and R6 of the Sommertheater and R3 of
#: the Brahmssaal, and receiver R1 of the Brahmssaal from source positions C2 to
#: C6 on the stage; and source 6 of the wave field synthesis of Set B at
#: receiver R1.
LOCAL_RECORDINGS = {
    "RevC7": "SetA_SingleSources/Data/KonzertHaus/OpenArray/ArtificialReverb/"
    "C1S1R1_RevC7.wav",
    "RevC7 C2": "SetA_SingleSources/Data/KonzertHaus/OpenArray/StandOnStage/"
    "C2S1R1_RevC7.wav",
    "Sommertheater": "SetA_SingleSources/Data/SommerTheater/OpenArray/C1S1R1.wav",
    "Brahmssaal": "SetA_SingleSources/Data/Brahmssaal/OpenArray/C1S1R1.wav",
    "Brahmssaal C1 R3": "SetA_SingleSources/Data/Brahmssaal/OpenArray/C1S1R3.wav",
    "Brahmssaal C2": "SetA_SingleSources/Data/Brahmssaal/OpenArray/StandOnStage/"
    "C2S1R1.wav",
    "Brahmssaal C3": "SetA_SingleSources/Data/Brahmssaal/OpenArray/StandOnStage/"
    "C3S1R1.wav",
    "Brahmssaal C4": "SetA_SingleSources/Data/Brahmssaal/OpenArray/StandOnStage/"
    "C4S1R1.wav",
    "Brahmssaal C5": "SetA_SingleSources/Data/Brahmssaal/OpenArray/StandOnStage/"
    "C5S1R1.wav",
    "Brahmssaal C6": "SetA_SingleSources/Data/Brahmssaal/OpenArray/StandOnStage/"
    "C6S1R1.wav",
    "Sommertheater R2": "SetA_SingleSources/Data/SommerTheater/OpenArray/C1S1R2.wav",
    "Sommertheater R3": "SetA_SingleSources/Data/SommerTheater/OpenArray/C1S1R3.wav",
    "Sommertheater R6": "SetA_SingleSources/Data/SommerTheater/OpenArray/C1S1R6.wav",
    "Set B S6": "SetB_LSandWFSOrchestra/Data/OpenArray/wfs_R1/S6.wav",
}


def _band(value: str | float) -> str:
    """A band centre as the sheet prints it (``1000``, not ``1000.0``)."""
    return f"{value:g}" if isinstance(value, float) else str(value)


def expected(source: pathlib.Path) -> bytes:
    """The columns :data:`COLUMNS` of ``KHoriginalR1``, with their cells."""
    sheet = rirdata.xlsx_sheet(source / STAGE_PARAMETERS, SHEET)
    titles = {
        ref[:-1]: value
        for ref, value in sheet.items()
        if re.fullmatch(r"[A-Z]+1", ref) and isinstance(value, str)
    }
    if titles.get("A") != "Freq. (Hz)" or not set(COLUMNS) <= set(titles.values()):
        msg = f"{STAGE_PARAMETERS}: sheet {SHEET} is not laid out as expected"
        raise SystemExit(msg)
    rows = sorted(
        int(ref[1:]) for ref in sheet if re.fullmatch(r"A\d+", ref) and ref != "A1"
    )
    out: dict[str, object] = {
        "file": "KH_C1S1R1_RevC1.wav",
        "workbook": STAGE_PARAMETERS.split("/")[-1],
        "sheet": SHEET,
    }
    for col, title in titles.items():
        if title not in COLUMNS:
            continue
        out[title] = {
            _band(sheet[f"A{row}"]): {
                "value": sheet[f"{col}{row}"],
                "cell": f"{SHEET}!{col}{row}",
            }
            for row in rows
        }
    return rirdata.dumps(out)


COLLECTION = rirdata.Collection(
    folder="detmold",
    directory="detmold-srir",
    licence="CC-BY-4.0",
    recordings=(
        rirdata.Recording(
            "KH_C1S1R1_RevC1.wav",
            _KH,
            "bc873041b688806124a6236da7b992482ee0fb383c8c50f46e2c129b11723e10",
            "copy",
            "CC-BY-4.0",
        ),
        rirdata.Recording(
            "S2R10_omni.wav",
            _SET_C.format("Omni"),
            "65a8ca2d0c60f7d366caaa6634caa183ef3a3375176b3ba7a9f12895b588bf2f",
            "copy",
            "CC-BY-4.0",
        ),
        rirdata.Recording(
            "S2R10_fig8.wav",
            _SET_C.format("Fig8"),
            "78038d74b78056c7e37345746f95f74409cca11ba639169d7b39d3881b08e06b",
            "copy",
            "CC-BY-4.0",
        ),
        rirdata.Recording(
            "S2R10_dummyhead.wav",
            _SET_C.format("DummyHead"),
            "544f873e15c42e883422a6616500c0d219845f3353be621fba1e7680eb4fae33",
            "copy",
            "CC-BY-4.0",
        ),
    ),
    tables={
        STAGE_PARAMETERS: (
            "b1404d50f77b67171ebb137800ba0c89c916b9691543e877019f2f8137956282"
        ),
        LOCAL_RECORDINGS["RevC7"]: (
            "504e3e7846d10b08fb1da8f4e3eb4dc017144399790889db8f7ceccfcd97c519"
        ),
        LOCAL_RECORDINGS["Sommertheater"]: (
            "aab16d5577d8c7bf4b5eab8f0cfa0a764658543ae70f2fd290830a6c79908304"
        ),
        LOCAL_RECORDINGS["RevC7 C2"]: (
            "b9abf1f7919e3052be6030bbf320f83989402a60f33d4f97f12da11c343c4e08"
        ),
        LOCAL_RECORDINGS["Brahmssaal"]: (
            "c0a441add80588024de32d586a729310840f38f4cb03c1d11dbaf9ba1fde7b42"
        ),
        LOCAL_RECORDINGS["Brahmssaal C1 R3"]: (
            "9f2c2b175f10f82903da1e341b12913a7976b111856157b1bbff90cb951bddb2"
        ),
        LOCAL_RECORDINGS["Brahmssaal C2"]: (
            "ab8053d0ee1e27a071aeab839d797514f5421f734f0a787b7b2a4288e025025b"
        ),
        LOCAL_RECORDINGS["Brahmssaal C3"]: (
            "4715a48d622033c48571e273221ec77396d931d94da6f9b47748fc84d60a2500"
        ),
        LOCAL_RECORDINGS["Brahmssaal C4"]: (
            "29e2376223403d1e0c28f748ca136f17150d986be45340e6d1e403656c5c1543"
        ),
        LOCAL_RECORDINGS["Brahmssaal C5"]: (
            "6e2606a73000a1634aa4f3fe874e1c6c33f88fb8061da6fa42aa9f9634daf1ab"
        ),
        LOCAL_RECORDINGS["Brahmssaal C6"]: (
            "37901e00142231ed6d31ae006c77d64c4b6fda3d0efc6f634c4faa64983d1347"
        ),
        LOCAL_RECORDINGS["Sommertheater R2"]: (
            "813e5c9641476bed393075138f28ef44555ee20dacc09a642ad015e575762f2f"
        ),
        LOCAL_RECORDINGS["Sommertheater R3"]: (
            "d26cdd184f697525e0609e64f4ed281a14b0cb78907decccd598e9fb8683385a"
        ),
        LOCAL_RECORDINGS["Sommertheater R6"]: (
            "7d0e43d27f1c03570931983eba5a1c7d8a58938958a9f15047808aa3488aac23"
        ),
        LOCAL_RECORDINGS["Set B S6"]: (
            "05801dfb0b88021528302f9c6c21786fb44e4ed83baf67d4f6bd0492d06f2c8a"
        ),
    },
    written={"expected.json": expected},
)

if __name__ == "__main__":
    raise SystemExit(rirdata.main_extract(COLLECTION))
