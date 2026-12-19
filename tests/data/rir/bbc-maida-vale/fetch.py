#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Download the BBC Maida Vale responses the local tests read.

From Zenodo record 10020866 (version 2.01), into
``tests/data-local/bbc-maida-vale/``, checking each file against its SHA-256
below: four responses of setup AS3 ("ISO 3382", dodecahedron to the
reference omnidirectional microphone) of studio MV5. ``MV5.zip`` is 543 MB;
only the four are kept. Not committed while the licence is in doubt; see the
README.

    python -I tests/data/rir/bbc-maida-vale/fetch.py [--verify] [--dest DIR]
"""

from __future__ import annotations

import pathlib
import sys

_PATH = str(pathlib.Path(__file__).resolve().parent.parent)
if _PATH not in sys.path:
    sys.path.insert(0, _PATH)

import rirdata

COLLECTION = rirdata.Collection(
    folder="bbc-maida-vale",
    directory="bbc-maida-vale",
    licence="CC-BY-3.0 (unconfirmed)",
    recordings=(),
    tables={
        "MV5/AS3/AS3/Reference Lav/MV5_AS3_Ref_Lav_R_PA-04_S_PA-06.wav": (
            "334266d59f1508db791001670b888c9e2a3b280944c5f3b2a433cd93f2732c48"
        ),
        "MV5/AS3/AS3/Reference Lav/MV5_AS3_Ref_Lav_R_PA-05_S_PA-06.wav": (
            "d55e40a03d52d305a230194b3256dc0c987ad1fe48977f1b0d7ef3edbfb472f9"
        ),
        "MV5/AS3/AS3/Reference Lav/MV5_AS3_Ref_Lav_R_PA-3A_S_PA-06.wav": (
            "4a72309d81d06959898411927ab22932ae68c97762996b96c151a08aa9a8f0e3"
        ),
        "MV5/AS3/AS3/Reference Lav/MV5_AS3_Ref_Lav_R_PA-7B_S_PA-06.wav": (
            "9e9528f1ec83a4ec1252499872e0ad3b128bf8f6ef579e18bf0595eb2078ebf0"
        ),
    },
    committed=False,
)

DOWNLOADS = (
    rirdata.Download(
        "https://zenodo.org/api/records/10020866/files/MV5.zip/content",
        {path.split("/")[-1]: path for path in COLLECTION.tables},
    ),
)

if __name__ == "__main__":
    raise SystemExit(rirdata.main_fetch(COLLECTION, DOWNLOADS))
