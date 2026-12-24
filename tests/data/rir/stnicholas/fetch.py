#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Download the St. Nicholas Chapel deposit files ``make_extract.py`` reads.

From Zenodo record 23312556 (version 1.2; the impulse responses are the same
archive, byte for byte, as in version 1.0, record 20428705) into
``tests/data-local/st-nicholas-aachen-rir/``, checking each file against the
SHA-256 ``make_extract.py`` pins. ``impulse_responses.zip`` is 271 MB; the
46 recordings are kept from it.

    python -I tests/data/rir/stnicholas/fetch.py [--verify] [--dest DIR]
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

_RECORD = "https://zenodo.org/api/records/23312556/files/{}/content"

DOWNLOADS = (
    rirdata.Download(
        _RECORD.format("impulse_responses.zip"),
        {
            path: path
            for path in (
                *(rec.source for rec in make_extract.COLLECTION.recordings),
                *make_extract.LOCAL_RECORDINGS,
            )
        },
    ),
    *(
        rirdata.Download(_RECORD.format(name), {"": name})
        for name in make_extract.COLLECTION.tables
        if name not in make_extract.LOCAL_RECORDINGS
    ),
)

if __name__ == "__main__":
    raise SystemExit(rirdata.main_fetch(make_extract.COLLECTION, DOWNLOADS))
