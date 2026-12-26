#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Download the BRAS files ``make_extract.py`` reads.

From DepositOnce (TU Berlin), BRAS version 3, handle 11303/7506.3, into
``tests/data-local/bras/``, checking each file against the SHA-256
``make_extract.py`` pins. The scene archives are large (CR1 371 MB, CR2
587 MB, CR3 706 MB, CR4 749 MB); only the thirty-two recordings used are kept
from them, and the twelve evaluation files from ``4_additional_data.zip``
(22.5 MB).

    python -I tests/data/rir/bras/fetch.py [--verify] [--dest DIR]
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

_BITSTREAM = "https://depositonce.tu-berlin.de/bitstreams/{}/download"
_RECORDINGS = make_extract.COLLECTION.recordings
_TABLES = make_extract.COLLECTION.tables


def _tail(path: str, parts: int) -> str:
    """The last ``parts`` components of ``path``.

    The archives name their own top folders, so a member is matched by the
    end of its path.
    """
    return "/".join(path.split("/")[-parts:])


DOWNLOADS = (
    # 1_scene_descriptions-CR1.zip
    rirdata.Download(
        _BITSTREAM.format("1278fae8-7d1d-4b92-b522-35b45f2b73fc"),
        {
            _tail(rec.source, 3): rec.source
            for rec in _RECORDINGS
            if rec.file.startswith("CR1")
        },
    ),
    # 1_scene_descriptions-CR2.zip
    rirdata.Download(
        _BITSTREAM.format("53c3cf64-3547-4aa6-946b-1b4755729f2a"),
        {
            _tail(rec.source, 3): rec.source
            for rec in _RECORDINGS
            if rec.file.startswith("CR2")
        },
    ),
    # 1_scene_descriptions-CR3.zip, read by the local tests only
    rirdata.Download(
        _BITSTREAM.format("e7b13112-0306-4596-9d9f-c6db057b0552"),
        {_tail(path, 3): path for path in _TABLES if path.endswith(".wav")},
    ),
    # 1_scene_descriptions-CR4.zip
    rirdata.Download(
        _BITSTREAM.format("bad0610b-293c-47cb-9926-c30c32f9b4c8"),
        {
            _tail(rec.source, 3): rec.source
            for rec in _RECORDINGS
            if rec.file.startswith("CR4")
        },
    ),
    # 4_additional_data.zip
    rirdata.Download(
        _BITSTREAM.format("5e27800e-78ef-47a8-855e-78ac5a5adff6"),
        {_tail(path, 3): path for path in _TABLES if path.endswith(".txt")},
    ),
)

if __name__ == "__main__":
    raise SystemExit(rirdata.main_fetch(make_extract.COLLECTION, DOWNLOADS))
