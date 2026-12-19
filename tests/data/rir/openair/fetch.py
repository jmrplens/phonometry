#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Download the OpenAIR files ``make_extract.py`` reads.

From the University of York file server behind OpenAIR
(``webfiles.york.ac.uk/OPENAIR/IRs/<space>/``, which still serves the files
while the library's site is offline) into ``tests/data-local/openair/``,
checking each file against the SHA-256 ``make_extract.py`` pins. Each space
is one archive (Theatre@41 398 MB, Terry's Factory Warehouse 19 MB, Creswell
Crags 8 MB, P/L/001 37 MB); only the recordings used are kept.

    python -I tests/data/rir/openair/fetch.py [--verify] [--dest DIR]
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

_SERVER = "https://webfiles.york.ac.uk/OPENAIR/IRs/{}"
#: Each space's archive, by the folder its recordings are committed in.
_ARCHIVES = {
    "theatre41": "Theatre41/Theatre41.zip",
    "terrys-factory-warehouse": "terrys-factory-warehouse/terrys-factory-warehouse.zip",
    "creswell-crags": "creswell-crags/creswell-crags.zip",
    "pl001": "PL001/PL001-UoY.zip",
    "koli-national-park-winter": (
        "koli-national-park-winter/koli-national-park-winter.zip"
    ),
}


def _tail(path: str) -> str:
    """The last two components of ``path``.

    The folder and the file name tell a member of its archive apart
    (``mono/terrys_warehouse_omni.wav``, not the copy under ``examples/``).
    """
    return "/".join(path.split("/")[-2:])


DOWNLOADS = tuple(
    rirdata.Download(
        _SERVER.format(archive),
        {
            **{
                _tail(rec.source): rec.source
                for rec in make_extract.COLLECTION.recordings
                if rec.file.split("/")[0] == space
            },
            **{
                _tail(path): path
                for path in make_extract.COLLECTION.tables
                if path.startswith(f"extracted/{archive.split('/')[0]}/")
            },
        },
    )
    for space, archive in _ARCHIVES.items()
)

if __name__ == "__main__":
    raise SystemExit(rirdata.main_fetch(make_extract.COLLECTION, DOWNLOADS))
