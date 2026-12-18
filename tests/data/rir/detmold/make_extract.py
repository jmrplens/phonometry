#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Rebuild ``tests/data/rir/detmold`` from the Detmold spatial RIR deposit.

The deposit (Zenodo, DOI 10.5281/zenodo.4116247, version 0.2, CC BY 4.0)
measured the Konzerthaus of the Detmold University of Music. Set C sampled
the stage densely with three receivers at each position; position S2R10 is
kept with all three, byte for byte:

- ``S2R10_omni.wav``: the omnidirectional microphone, 1.5 s for a decay of
  about 1.5 s, with the longest initial time gap of the catalogue (13 ms);
- ``S2R10_fig8.wav``: a true figure-of-eight microphone (Schoeps CCM 8), not
  a B-format channel;
- ``S2R10_dummyhead.wav``: the two ears of a Neumann KU 100 dummy head.

The deposit publishes no room parameter for Set C, so these files are
regression records (``tests/data/rir/snapshots.json``) and consistency checks.

    python -I tests/data/rir/detmold/make_extract.py [--check] [deposit]
"""

from __future__ import annotations

import pathlib
import sys

_PATH = str(pathlib.Path(__file__).resolve().parent.parent)
if _PATH not in sys.path:
    sys.path.insert(0, _PATH)

import rirdata

_SET_C = "SetC_DenseKH_LSOrchestra/Data/{}/S2R10.wav"

COLLECTION = rirdata.Collection(
    folder="detmold",
    directory="detmold-srir",
    licence="CC-BY-4.0",
    recordings=(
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
)

if __name__ == "__main__":
    raise SystemExit(rirdata.main_extract(COLLECTION))
