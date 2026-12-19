#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Download the extra Pori responses the local tests read.

From the same Aalto University page as ``pori-concert-hall``
(``http://legacy.spa.aalto.fi/projects/poririrs/``), into
``tests/data-local/pori-concert-hall-extra/``, checking each file against its
SHA-256 below: the twelve audience responses of the dummy head, not diffuse-field
equalised (``binaural.zip``), and of the back-to-back cardioid pair
(``cardioid.zip``). Free for noncommercial use only; see the README.

    python -I tests/data/rir/pori-concert-hall-extra/fetch.py [--verify] [--dest DIR]
"""

from __future__ import annotations

import pathlib
import sys

_PATH = str(pathlib.Path(__file__).resolve().parent.parent)
if _PATH not in sys.path:
    sys.path.insert(0, _PATH)

import rirdata

COLLECTION = rirdata.Collection(
    folder="pori-concert-hall-extra",
    directory="pori-concert-hall-extra",
    licence="LicenseRef-Pori-noncommercial",
    recordings=(),
    tables={
        "binaural/s1_r1_b.wav": (
            "767fef640258f055650d7df08e3244cb32070ed1c806b9d436fbb9e42b5b15e8"
        ),
        "binaural/s1_r2_b.wav": (
            "931e81b0dfed737ebceef9e835999dcac4418df52e28b0de2d80149c1ac2fca6"
        ),
        "binaural/s1_r3_b.wav": (
            "179ab281953f6db8c9f0d0ffb6b5736c3093f81e6311420b6e205c518e689ec6"
        ),
        "binaural/s1_r4_b.wav": (
            "2abf2a9dc1962f5589c11da927970ea3cdcc73b8b341937c576751565c78f374"
        ),
        "binaural/s2_r1_b.wav": (
            "bccf8540370d0a62b27563ba2a7cd7d480169eb53aa20654d1ebad196de74eae"
        ),
        "binaural/s2_r2_b.wav": (
            "a3a58ca2f97bcf751ccad68e62d4db89282769fe9794bb70ca9b6fda024c0bde"
        ),
        "binaural/s2_r3_b.wav": (
            "db0be8e67e5771039c56c945b312e5d095ec853acb496a4bccac17ae32d26809"
        ),
        "binaural/s2_r4_b.wav": (
            "a8fde7d1cc1a9525c7d8732ce8e39495feff4848bd48ce86f6241410c2abe2b2"
        ),
        "binaural/s3_r1_b.wav": (
            "2b2ee97609a538c960e41525281f217458dd364b3ddc68696b59d6714186933a"
        ),
        "binaural/s3_r2_b.wav": (
            "a2f4ad9b85024c82cd84ab74748eb4386965dde8920f59c71c431bd104e6013c"
        ),
        "binaural/s3_r3_b.wav": (
            "2d11d5f66b4b5c7cfedb1f23f58d321dd8568bb505e16af84d762da67ad93fc9"
        ),
        "binaural/s3_r4_b.wav": (
            "bde2acd251c694dc692f8c039bc71f43203df7ed3c807b039987ef5ebc44b24f"
        ),
        "cardioid/s1_r1_c.wav": (
            "ffdc75700c391f826dd5877152a41b4069c48e9538fad7e9536f3cf3c0debeee"
        ),
        "cardioid/s1_r2_c.wav": (
            "4e78865231fcd7d1b0c279d17494d6880ed95f4a2da128d94750698e54df6bd8"
        ),
        "cardioid/s1_r3_c.wav": (
            "3e4adb74b2c6a8a08902f1197dd7a8b8f5375d80622b74776523adbfab018133"
        ),
        "cardioid/s1_r4_c.wav": (
            "566ab66003369bc2538aab0788846515f1b57dc034b7beb7cadf17f23abf0f49"
        ),
        "cardioid/s2_r1_c.wav": (
            "4778c1890b16add919c2492dc69fbd9acc99ee988c2901170e68b4cff6840cd7"
        ),
        "cardioid/s2_r2_c.wav": (
            "2dfbb60671ec070938d57883fdf6717d8d662096b754f6a8da4e6d7843fa3c34"
        ),
        "cardioid/s2_r3_c.wav": (
            "578d426a1cc2de270197a1cf7c45c9e5817566b467b2b13ba590e417b6cf021c"
        ),
        "cardioid/s2_r4_c.wav": (
            "13fdab9f36b7e5ff83173f9eaf10ebb5467efd12be42949278dc402a899e10e7"
        ),
        "cardioid/s3_r1_c.wav": (
            "79ca8328c4ae33bb402f8f88bd504b078842f8c9bd1785c6a155e41dcf7804ad"
        ),
        "cardioid/s3_r2_c.wav": (
            "678544b48fb2cf02fb81e5e27d16a9a63ab9bed9a586e8e6ac4ac187618d717b"
        ),
        "cardioid/s3_r3_c.wav": (
            "34eaa7179ec6f6523cf52e04e77900cbb221bfee2a40b8c86ad7ca26af0b90be"
        ),
        "cardioid/s3_r4_c.wav": (
            "ad709390b3c5965f6bb37dfa8343fcbe7a0e1d4375737e586f49d6d9e549d928"
        ),
    },
    committed=False,
)

_SITE = "http://legacy.spa.aalto.fi/projects/poririrs/wavs/{}.zip"

DOWNLOADS = tuple(
    rirdata.Download(
        _SITE.format(folder),
        {
            path.split("/")[-1]: path
            for path in COLLECTION.tables
            if path.split("/")[0] == folder
        },
    )
    for folder in ("binaural", "cardioid")
)

if __name__ == "__main__":
    raise SystemExit(rirdata.main_fetch(COLLECTION, DOWNLOADS))
