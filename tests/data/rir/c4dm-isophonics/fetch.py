#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Download the C4DM room responses the local tests read.

From the Isophonics page of the Centre for Digital Music, Queen Mary
University of London (``https://isophonics.net/content/room-impulse-response-data-set``),
into ``tests/data-local/c4dm-isophonics/``, checking each file against its
SHA-256 below: four omnidirectional responses of the Great Hall and two of
the Octagon, from ``greathallOmni.zip`` and ``octagonOmni.zip``. CC BY-NC-SA
4.0, so none is committed; see the README.

    python -I tests/data/rir/c4dm-isophonics/fetch.py [--verify] [--dest DIR]
"""

from __future__ import annotations

import pathlib
import sys

_PATH = str(pathlib.Path(__file__).resolve().parent.parent)
if _PATH not in sys.path:
    sys.path.insert(0, _PATH)

import rirdata

COLLECTION = rirdata.Collection(
    folder="c4dm-isophonics",
    directory="c4dm-isophonics",
    licence="CC-BY-NC-SA-4.0",
    recordings=(),
    tables={
        "greathall/Omni/x00y00.wav": (
            "e59d0943eaf50d84624aa5fa4cc2e109f29c6b579f0cd76978287091b5b21c3b"
        ),
        "greathall/Omni/x05y10.wav": (
            "77863069bd817ab64361cdcf02da4435b48b53adc273167820c7c230db6d1368"
        ),
        "greathall/Omni/x05y11.wav": (
            "2dd2ab6eb813e7139197588401b8bde27758184635833fdfbfdc77559812f2b0"
        ),
        "greathall/Omni/x06y06.wav": (
            "0a44d55024fb41345b99111c282cc2ce26437405de8566fade56883e2bd93ad2"
        ),
        "octagon/Omni/x00y00.wav": (
            "a65ebd537c2888d36185c29ae86d534a6e04512b3f57a504495d8305e73ac183"
        ),
        "octagon/Omni/x06y06.wav": (
            "a982b991f1197372a374d333b2b6b5e580edcd426ecb992c5dba9599cf93a98b"
        ),
    },
    committed=False,
)

_SITE = "https://isophonics.net/files/irs/{}Omni.zip"

DOWNLOADS = tuple(
    rirdata.Download(
        _SITE.format(room),
        {
            path.split("/")[-1]: path
            for path in COLLECTION.tables
            if path.split("/")[0] == room
        },
    )
    for room in ("greathall", "octagon")
)

if __name__ == "__main__":
    raise SystemExit(rirdata.main_fetch(COLLECTION, DOWNLOADS))
