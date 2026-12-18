#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Download the AIR database files ``make_extract.py`` reads.

From the IKS (formerly IND) page of RWTH Aachen University into
``tests/data-local/air-aachen/``, checking each file against the SHA-256
``make_extract.py`` pins. Only the two recordings used and the licence are
kept from ``air_database_release_1_4.zip``.

    python -I tests/data/rir/air/fetch.py [--verify] [--dest DIR]
"""

from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import make_extract
import rirdata

DOWNLOADS = (
    rirdata.Download(
        "https://www.iks.rwth-aachen.de/fileadmin/user_upload/downloads/forschung/"
        "tools-downloads/air_database_release_1_4.zip",
        {
            path: path
            for path in (
                *(rec.source for rec in make_extract.COLLECTION.recordings),
                *make_extract.COLLECTION.tables,
            )
        },
    ),
)

if __name__ == "__main__":
    raise SystemExit(rirdata.main_fetch(make_extract.COLLECTION, DOWNLOADS))
