#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Rebuild ``tests/data/rir/air`` from the Aachen Impulse Response database.

The AIR database, release 1.4 (RWTH Aachen University, IND; MIT License),
measured the stairway of the institute at one position twice: once with a
maximum length sequence and once with an exponential sweep. Both are kept,
byte for byte (24-bit, 48 kHz): the same room and position measured by two
methods, which the suite holds to each other. ``LICENSE`` is the database's
``license.txt``, byte for byte, as the MIT License asks.

    python -I tests/data/rir/air/make_extract.py [--check] [deposit]
"""

from __future__ import annotations

import pathlib
import sys

_PATH = str(pathlib.Path(__file__).resolve().parent.parent)
if _PATH not in sys.path:
    sys.path.insert(0, _PATH)

import rirdata

LICENCE = "AIR_1_4/license.txt"


def licence(source: pathlib.Path) -> bytes:
    """The database's ``license.txt``, byte for byte."""
    return (source / LICENCE).read_bytes()


COLLECTION = rirdata.Collection(
    folder="air",
    directory="air-aachen",
    licence="MIT",
    recordings=(
        rirdata.Recording(
            "air_stairway_1_1_1_90_mls.wav",
            "AIR_1_4/wav/air_stairway_1_1_1_90_mls.wav",
            "f6ee137c3d3c24b278d401d6bfa513587bf996c3bbf53444a63d5a273199261d",
            "copy",
            "MIT",
        ),
        rirdata.Recording(
            "air_stairway_1_1_1_90_logsweep.wav",
            "AIR_1_4/wav/air_stairway_1_1_1_90_logsweep.wav",
            "d6e684b9fee94e86abf6df8b278c12ee6238bdf0707399b979993843939e37a6",
            "copy",
            "MIT",
        ),
    ),
    tables={
        LICENCE: "576e14bfd0215f50085d9980f8586f2cd3e69b0db43cbf1cb12aa49807406347"
    },
    written={"LICENSE": licence},
)

if __name__ == "__main__":
    raise SystemExit(rirdata.main_extract(COLLECTION))
