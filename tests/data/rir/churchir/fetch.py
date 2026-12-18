#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Download the ChurchIR file ``make_extract.py`` reads.

From Zenodo record 14901751 into ``tests/data-local/churchir-cremona/``,
checking it against the SHA-256 ``make_extract.py`` pins. ``ChurchIR.zip`` is
797 MB; only the one recording used is kept from it.

    python -I tests/data/rir/churchir/fetch.py [--verify] [--dest DIR]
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
        "https://zenodo.org/api/records/14901751/files/ChurchIR.zip/content",
        {rec.source: rec.source for rec in make_extract.COLLECTION.recordings},
    ),
)

if __name__ == "__main__":
    raise SystemExit(rirdata.main_fetch(make_extract.COLLECTION, DOWNLOADS))
