#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Download the benchmark problems of the Architectural Institute of Japan.

From the pages of the AIJ working group on the analysis of acoustical
parameters (``https://news-sv.aij.or.jp/kankyo/s24/benchmark/``), into
``tests/data-local/aij-benchmark/``, checking each file against its SHA-256
below: the impulse response of each of the ten problems that ask for room
parameters, 32-bit floating point, little endian, mono, 48 kHz, with no
header. The site is copyright of the AIJ, all rights reserved, so none is
committed; see the README.

    python -I tests/data/rir/aij/fetch.py [--verify] [--dest DIR]
"""

from __future__ import annotations

import pathlib
import sys

_PATH = str(pathlib.Path(__file__).resolve().parent.parent)
if _PATH not in sys.path:
    sys.path.insert(0, _PATH)

import rirdata

COLLECTION = rirdata.Collection(
    folder="aij",
    directory="aij-benchmark",
    licence="LicenseRef-AIJ-all-rights-reserved",
    recordings=(),
    tables={
        "a11/a11.fb": (
            "1d894ebf263ccb11cfdfa3534785085719b9604a7d1e66066dbae61cc6cad51a"
        ),
        "a12/a12.fb": (
            "09ecf69ba8965415212a70bf1ed6af209be70e70f0869baa11c336dfb59b2cb3"
        ),
        "a13/a13.fb": (
            "dac5d94314696da954b116c7e1145fbf59f0e91109e4aaa9b5d9714272de4b3a"
        ),
        "b11/b11.fb": (
            "cda872f4b443d170ac9e1a49a241d0e6d2b7a2b873b044d895171bcdac45da4d"
        ),
        "b12/b12.fb": (
            "c7ff2ea835d8f214e2221280673222cbadc87ed35473c960c2329dbace47f4a9"
        ),
        "b21/b21.fb": (
            "5751355e7425de899f161c8d05bbb33d3739cd9a3d7190c619a7a62c55a4359f"
        ),
        "b22/b22.fb": (
            "3b02c9ddc1860b55205a453ff83f99396d089fcb921df8d2841ecfe1a4531804"
        ),
        "b23/b23.fb": (
            "6b52818692f0d64e7b867e57fa59a3f773817234d0307b5a754560037d746f73"
        ),
        "c11/c11.fb": (
            "e693c2544e4a4de2c7b18156f0771dd7c4c402dd85d5ead4c6095effcd50c9f3"
        ),
        "c12/c12.fb": (
            "9774f3c45e16954ff5e2eb16fa888b95222667f1eb2971bd71b431ebc338ba14"
        ),
    },
    committed=False,
)

_SERVER = "https://news-sv.aij.or.jp/kankyo/s24/benchmark/"

DOWNLOADS = tuple(
    rirdata.Download(_SERVER + path, {"": path}) for path in COLLECTION.tables
)

if __name__ == "__main__":
    raise SystemExit(rirdata.main_fetch(COLLECTION, DOWNLOADS))
