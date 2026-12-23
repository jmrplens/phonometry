#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Download the Ely Lady Chapel responses the local tests read.

From Zenodo record 5150020 (version 1.0), into
``tests/data-local/ely-lady-chapel/``, checking each file against its
SHA-256 below: three measured B-format responses of the Lady Chapel of Ely
Cathedral. ``CA-PUB-EC-LC-DataSet-v1.0.zip`` is 125 MB; only the three
are kept. The deposit's own licence file says CC BY-NC-SA 4.0, so none is
committed; see the README.

    python -I tests/data/rir/ely-lady-chapel/fetch.py [--verify] [--dest DIR]
"""

from __future__ import annotations

import pathlib
import sys

_PATH = str(pathlib.Path(__file__).resolve().parent.parent)
if _PATH not in sys.path:
    sys.path.insert(0, _PATH)

import rirdata

COLLECTION = rirdata.Collection(
    folder="ely-lady-chapel",
    directory="ely-lady-chapel",
    licence="CC-BY-NC-SA-4.0",
    recordings=(),
    tables={
        "CA-PUB-EC-LC-DataSet-v1.0/CA-MRIR-EC-LC/MRIR_EC_S0_DO_Sw_R01_Bformat.wav": (
            "fe79ef05e1e3b20ce88b1c0eb66a5384a0e1e450351ca0b34bad6fe5f76a58d8"
        ),
        "CA-PUB-EC-LC-DataSet-v1.0/CA-MRIR-EC-LC/MRIR_EC_S0_DO_Sw_R02_Bformat.wav": (
            "fd6d16021608cd05a0890310c9667e44cc0bf3138419cd77aa932f520432ef9e"
        ),
        "CA-PUB-EC-LC-DataSet-v1.0/CA-MRIR-EC-LC/MRIR_EC_S0_DO_Sw_R05_Bformat.wav": (
            "989db5d0e51918dd3de57b1c682393cce5ff5795c2f312d5792f115c2ce26288"
        ),
    },
    committed=False,
)

DOWNLOADS = (
    rirdata.Download(
        "https://zenodo.org/api/records/5150020/files/"
        "CA-PUB-EC-LC-DataSet-v1.0.zip/content",
        {path.split("/")[-1]: path for path in COLLECTION.tables},
    ),
)

if __name__ == "__main__":
    raise SystemExit(rirdata.main_fetch(COLLECTION, DOWNLOADS))
