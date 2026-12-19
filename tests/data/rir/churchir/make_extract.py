#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Rebuild ``tests/data/rir/churchir`` from the ChurchIR deposit.

ChurchIR (Politecnico di Milano, Zenodo, DOI 10.5281/zenodo.14901751, CC BY
4.0) measured churches of Cremona with an omnidirectional microphone and a
spherical array. One omnidirectional response is kept, byte for byte:
``SL_MC_OMNI_1.wav``, 16-bit, 48 kHz, 7 s, in a church of about 4.5 s, whose
tail carries the largest constant offset of the collection. It is a regression
record: the deposit publishes no room parameter.

    python -I tests/data/rir/churchir/make_extract.py [--check] [deposit]
"""

from __future__ import annotations

import pathlib
import sys

_PATH = str(pathlib.Path(__file__).resolve().parent.parent)
if _PATH not in sys.path:
    sys.path.insert(0, _PATH)

import rirdata

COLLECTION = rirdata.Collection(
    folder="churchir",
    directory="churchir-cremona",
    licence="CC-BY-4.0",
    recordings=(
        rirdata.Recording(
            "SL_MC_OMNI_1.wav",
            "OMNI/SL_MC_OMNI_1.wav",
            "9f6a337b37f6dcef17565ce660dce96787891696a9c309256d73f6314b4a7cb6",
            "copy",
            "CC-BY-4.0",
        ),
    ),
)

if __name__ == "__main__":
    raise SystemExit(rirdata.main_extract(COLLECTION))
