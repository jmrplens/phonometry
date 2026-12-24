#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Download the MIT IR Survey responses the local tests read.

From the McDermott lab page of the survey
(``https://mcdermottlab.mit.edu/Reverb/IR_Survey.html``), into
``tests/data-local/mit-ir-survey/``, checking each file against its SHA-256
below: fifteen of the 271 responses, six that carry the hazards of the survey
(the largest constant offsets, the latest maximum, the shortest record, a
level that holds before its maximum), a classroom that sounds again after
its low bands meet their background, and a living room, a dining room and a
second classroom that sound again within 10 dB of a T30, a hallway whose
record ends under the background its decay met, and a driveway, a
restaurant, a street and an atrium whose decay has two slopes. The page
states no licence, so the audio is all rights reserved and none is committed; see the
README.

    python -I tests/data/rir/mit-ir-survey/fetch.py [--verify] [--dest DIR]
"""

from __future__ import annotations

import pathlib
import sys

_PATH = str(pathlib.Path(__file__).resolve().parent.parent)
if _PATH not in sys.path:
    sys.path.insert(0, _PATH)

import rirdata

COLLECTION = rirdata.Collection(
    folder="mit-ir-survey",
    directory="mit-ir-survey",
    licence="LicenseRef-none-stated",
    recordings=(),
    tables={
        "Audio/h023_Bedroom_9txts.wav": (
            "135236ed53d00ca1a5906e8a290343b6943c2447ea345d2aecc1b12e6cd91bb1"
        ),
        "Audio/h039_Classroom_5txts.wav": (
            "97dbb619a6eb4dfd5660ab5aab24b0e708c07c80de450bea89e57540b9fd7cbb"
        ),
        "Audio/h057_Outside_SuburbanDriveway_3txts.wav": (
            "119d8add9836501b1026c3c1768f8e5d8093ff4f46b28f247418cbc676f14082"
        ),
        "Audio/h055_Hallway_House_3txts.wav": (
            "4a843c8035f5d22da369b0f34c29478144de977757443867c7126d983f0ecf1a"
        ),
        "Audio/h108_MITCampus_ComputerRoom_1txts.wav": (
            "f2010a93da0f60c19c2543a2e0f403db8a26d4c1cbad72b013cc62d9102beb43"
        ),
        "Audio/h136_SamdwichShop_1txts.wav": (
            "ce03adf63f13df6bb6dd3ccaba9a13de0d1bc0ea66268214e1c8e84dcd64e504"
        ),
        "Audio/h176_LivingRoom_1txts.wav": (
            "215f844f179d70795a2445ef0b5d2d6b40e217be44f2936da76ff962824f98d4"
        ),
        "Audio/h202_Diningroom_1txts.wav": (
            "137abf62517ae78051a4f2751b50b64e43c8e53322333b27558ead31f232d1c0"
        ),
        "Audio/h213_SubwayStation_CentralSquareCambridge_1txts.wav": (
            "e7abf49e40312800a377a1be795074787e5a7d3900e15df02f43320484085102"
        ),
        "Audio/h227_Outside_ParkingLot_1txts.wav": (
            "d7110ade28722b92e89437a7f285f5d4bdf9f835eaab0bfcc5aa8b816a549c15"
        ),
        "Audio/h245_Classroom_1txts.wav": (
            "1391546f7084e5aa305c2588b3dbcab5052c8fac3c85d7530cf8afc9514731c5"
        ),
        "Audio/h088_Outside_SuburbanDriveway_2txts.wav": (
            "1d26315e0d65e829eb4d2aa6aeb0f6fbb4c92854603dc53c3b1b7a3a05b7d4f8"
        ),
        "Audio/h093_Restaurant_2txts.wav": (
            "c2ca8a07002943409d31a2c6d6d07ba826aa428fe6ef6cecf2c4ff33d7d4a8a8"
        ),
        "Audio/h139_OutsideStreetsOfBoston_1txts.wav": (
            "fa9cda5e957bfebd6773fc41e41d2951c95a423064596c59aaca667f161fb876"
        ),
        "Audio/h267_MITCampus_Atrium_1txts.wav": (
            "df6f647575a90d0efd716c4ca9d4c16cb1fdd7694737f1972593accc0fd9749a"
        ),
    },
    committed=False,
)

DOWNLOADS = (
    rirdata.Download(
        "https://mcdermottlab.mit.edu/Reverb/IRMAudio/Audio.zip",
        {path.split("/")[-1]: path for path in COLLECTION.tables},
    ),
)

if __name__ == "__main__":
    raise SystemExit(rirdata.main_fetch(COLLECTION, DOWNLOADS))
