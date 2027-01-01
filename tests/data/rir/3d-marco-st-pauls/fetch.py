#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Download the 3D-MARCo responses the local tests read.

From Zenodo record 3477602 (version 1.0.1), into
``tests/data-local/3d-marco-st-pauls/``, checking each file against its
SHA-256 below: the front centre omnidirectional microphone of the 2L-Cube
array (a DPA 4006) for the sources at 0 and +90 degrees, its front right
one for the source at -30 degrees, two rear ones of the Decca Cuboid for the
source at +15 degrees and the two ears of the dummy head (a Neumann KU 100)
for the source at -15 degrees, St Paul's Hall, University of Huddersfield.
``03 3D-MARCo Impulse Responses.zip`` is 741 MB; only the seven are kept.
CC BY-NC 3.0, so none is committed; see the README.

    python -I tests/data/rir/3d-marco-st-pauls/fetch.py [--verify] [--dest DIR]
"""

from __future__ import annotations

import pathlib
import sys

_PATH = str(pathlib.Path(__file__).resolve().parent.parent)
if _PATH not in sys.path:
    sys.path.insert(0, _PATH)

import rirdata

COLLECTION = rirdata.Collection(
    folder="3d-marco-st-pauls",
    directory="3d-marco-st-pauls",
    licence="CC-BY-NC-3.0",
    recordings=(),
    tables={
        "3D-MARCo Impulse Responses/07_Speaker_0deg_3m/0deg_021_2LCube_3_FC.wav": (
            "7bd5efc137a43997a986ed2c9d4f610601c9de359bdf1b199388962d93d09786"
        ),
        "3D-MARCo Impulse Responses/01_Speaker_+90deg_3m/+90deg_021_2LCube_3_FC.wav": (
            "c11f20dda434db12e1f3a2c9c4d1c478a42256aebbe7f56a5592facc255b12c0"
        ),
        "3D-MARCo Impulse Responses/06_Speaker_+15deg_4m/+15deg_031_DeccaCuboid_4_RL.wav": (
            "0cef47489c8f6cca5026c7e15b50b90ba34ba14dfcee88e4ef56919d4f356150"
        ),
        "3D-MARCo Impulse Responses/06_Speaker_+15deg_4m/+15deg_035_DeccaCuboid_8_RLh_2m.wav": (
            "5254b1845fc00078956ade9c15545e3fede759b06418d747ad9b053ddd229e70"
        ),
        "3D-MARCo Impulse Responses/09_Speaker_-30deg_3m/-30deg_020_2LCube_2_FR.wav": (
            "458e175a4bbdc5d7bbb3f5713298301f868a9a19b735929a1d8221e8c14ab3b4"
        ),
        "3D-MARCo Impulse Responses/08_Speaker_-15deg_4m/-15deg_057_KU100_1_L.wav": (
            "11783a84b5b6f8d48efec341a0cd857fc4dc7d69a895bd45348c457e93973b9c"
        ),
        "3D-MARCo Impulse Responses/08_Speaker_-15deg_4m/-15deg_058_KU100_2_R.wav": (
            "c24295f9b836ef2051a0d74d3b865c0be993d4b3d99863303909501dbaef3f70"
        ),
    },
    committed=False,
)

DOWNLOADS = (
    rirdata.Download(
        "https://zenodo.org/api/records/3477602/files/"
        "03%203D-MARCo%20Impulse%20Responses.zip/content",
        {path.split("/")[-1]: path for path in COLLECTION.tables},
    ),
)

if __name__ == "__main__":
    raise SystemExit(rirdata.main_fetch(COLLECTION, DOWNLOADS))
