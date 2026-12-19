#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Download the AIR database files ``make_extract.py`` reads.

From the IKS (formerly IND) page of RWTH Aachen University into
``tests/data-local/air-aachen/``, checking each file against the SHA-256
``make_extract.py`` pins. Only the licence is kept from
``air_database_release_1_4.zip``, and only the two recordings used from the
``AIR_1_4/AIR_wav_files.zip`` it holds, whose members carry no folder.

    python -I tests/data/rir/air/fetch.py [--verify] [--dest DIR]
"""

from __future__ import annotations

import pathlib
import sys

for _path in (
    str(pathlib.Path(__file__).resolve().parent.parent),
    str(pathlib.Path(__file__).resolve().parent),
):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import make_extract
import rirdata

DOWNLOADS = (
    rirdata.Download(
        "https://www.iks.rwth-aachen.de/fileadmin/user_upload/downloads/forschung/"
        "tools-downloads/air_database_release_1_4.zip",
        {path: path for path in make_extract.COLLECTION.tables},
        inner="AIR_1_4/AIR_wav_files.zip",
        inner_members={
            pathlib.PurePosixPath(rec.source).name: rec.source
            for rec in make_extract.COLLECTION.recordings
        },
    ),
)

if __name__ == "__main__":
    raise SystemExit(rirdata.main_fetch(make_extract.COLLECTION, DOWNLOADS))
