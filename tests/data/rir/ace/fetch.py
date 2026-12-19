#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Download the ACE corpus files ``make_extract.py`` reads.

From Zenodo record 6257551 into ``tests/data-local/ace-corpus/``, checking each
file against the SHA-256 ``make_extract.py`` pins: the fourteen recordings from
``ACE_Corpus_RIRN_Single.tbz2`` (417 MB, its noise recordings are not kept)
and the two tables from ``ACE_Corpus_Data.tbz2``.

    python -I tests/data/rir/ace/fetch.py [--verify] [--dest DIR]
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

_RECORD = "https://zenodo.org/api/records/6257551/files/{}/content"

DOWNLOADS = (
    rirdata.Download(
        _RECORD.format("ACE_Corpus_RIRN_Single.tbz2"),
        {rec.source: rec.source for rec in make_extract.COLLECTION.recordings},
    ),
    rirdata.Download(
        _RECORD.format("ACE_Corpus_Data.tbz2"),
        {path: path for path in make_extract.COLLECTION.tables},
    ),
)

if __name__ == "__main__":
    raise SystemExit(rirdata.main_fetch(make_extract.COLLECTION, DOWNLOADS))
