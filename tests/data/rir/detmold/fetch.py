#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Download the Detmold deposit files ``make_extract.py`` reads.

From Zenodo record 4116247 (version 0.2) into ``tests/data-local/detmold-srir/``,
checking each file against the SHA-256 ``make_extract.py`` pins.
``DetmoldSRIR_v01.zip`` is 986 MB; only the recordings the suite reads, the
four committed and the thirteen read by the local tests, and the workbook
``StageParameters.xlsx`` are kept from it.

    python -I tests/data/rir/detmold/fetch.py [--verify] [--dest DIR]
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
        "https://zenodo.org/api/records/4116247/files/DetmoldSRIR_v01.zip/content",
        {path: path for path in make_extract.COLLECTION.pins()},
    ),
)

if __name__ == "__main__":
    raise SystemExit(rirdata.main_fetch(make_extract.COLLECTION, DOWNLOADS))
