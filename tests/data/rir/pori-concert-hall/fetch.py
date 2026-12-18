#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Download the Pori concert hall responses the local tests read.

From the Aalto University page of the Pori impulse responses
(``http://legacy.spa.aalto.fi/projects/poririrs/``, plain http: the page has
no valid certificate), into ``tests/data-local/pori-concert-hall/``, checking
each file against its SHA-256 below: the twelve audience and nine stage
responses of the DPA 4006 pair (``omni.zip``, ``omni_p.zip``) and the twelve
SoundField B-format responses of the audience (``sndfld.zip``). The data are
free for noncommercial use only, so none of them is committed; see the README.

    python -I tests/data/rir/pori-concert-hall/fetch.py [--verify] [--dest DIR]
"""

from __future__ import annotations

import pathlib
import sys

_PATH = str(pathlib.Path(__file__).resolve().parent.parent)
if _PATH not in sys.path:
    sys.path.insert(0, _PATH)

import rirdata

COLLECTION = rirdata.Collection(
    folder="pori-concert-hall",
    directory="pori-concert-hall",
    licence="LicenseRef-Pori-noncommercial",
    recordings=(),
    tables={
        "omni/s1_r1_o.wav": (
            "1956210d764cd7bf8a12cd167923263b5f0a935c7549db0d1bcb1ce540abd643"
        ),
        "omni/s1_r2_o.wav": (
            "f04cf1c378dbded9d455123f67bcd4ce5ec92f78369bc5762decf00c43202af3"
        ),
        "omni/s1_r3_o.wav": (
            "42eb0ca158acbf52697c32ec25cdeed32b7ee180ebd13d6bf00f5991aa18e6f6"
        ),
        "omni/s1_r4_o.wav": (
            "a9e47ab5702a88970fa27daa9b94d77115b670759cb8895600e87a726d259b9c"
        ),
        "omni/s2_r1_o.wav": (
            "28c6cbf069cc966cf84cda7924097b62a3482d11e7ae32bf7c0fe76579ba0516"
        ),
        "omni/s2_r2_o.wav": (
            "59d3c6e9531db1529113c66c2c934c78526f43c2438081d00499184ce152e93d"
        ),
        "omni/s2_r3_o.wav": (
            "4e92d2406d33a4415d62c67b6ccb45f0afdd328b106ecf3a5b932345b39bf157"
        ),
        "omni/s2_r4_o.wav": (
            "4ca712c7f8603a35a42af251c00e90136733aadee69fa2e8f1714f261adc702b"
        ),
        "omni/s3_r1_o.wav": (
            "050058953416bcc6c6732dd869ccb8f37c83bbed01cef046e4e0cf1965581df2"
        ),
        "omni/s3_r2_o.wav": (
            "511a68c25bf734b460b2ff05b9637ea118e4cde5e32001125cefa9b2fcac61b4"
        ),
        "omni/s3_r3_o.wav": (
            "26a9723e67c1afe8734838b5fd96b8fb5104524eafdb36e7aa017c25078ef627"
        ),
        "omni/s3_r4_o.wav": (
            "a79ee484952e27037c4a843397e85d83a9ad696e9d1b3f51aad69815e931ca78"
        ),
        "omni_p/s1_p1_o.wav": (
            "af055ce911d57dd4c268bd8a3f958f276062e302e84d38dc1b3121384eb99f6c"
        ),
        "omni_p/s1_p2_o.wav": (
            "fea904bf6e6ac64892fce45b8de3714b02ce4ff1a7b7a0a31bcca40e0b687597"
        ),
        "omni_p/s1_p3_o.wav": (
            "bc139bcbfd911a56b8442059ca31bde70986408966d2c962a022b3bf25d3f312"
        ),
        "omni_p/s2_p1_o.wav": (
            "e466c76dcfdf568f8decf66c7a96437d3c32843a6688107bad9be359bd371cce"
        ),
        "omni_p/s2_p2_o.wav": (
            "90ebe68ce17734243b67e7f46eaa6ef8d657cea274452691400a0e8a3881bd90"
        ),
        "omni_p/s2_p3_o.wav": (
            "be6c8c7a836f49708f474f33888196aa67de3fd60fbb4eab25e70e05935af50c"
        ),
        "omni_p/s3_p1_o.wav": (
            "e4b7d00a361a525d799571d7dd38621b4c4ecbb5dc6dac7f8e914013e0568c7e"
        ),
        "omni_p/s3_p2_o.wav": (
            "62328491bce2c4f4804db96aa57b4326b228d53fbb025ff45110ad8bfc0531ea"
        ),
        "omni_p/s3_p3_o.wav": (
            "bbe5e0ec3f5bdc9afa39707707a7bd89c0350ef1491910716b05a20b14fe2f4c"
        ),
        "sndfld/s1_r1_sf.wav": (
            "c345a4b6b2cd83bd3970007c47be59c50ebeb5c8f30d7505bfa5aeb93ac56814"
        ),
        "sndfld/s1_r2_sf.wav": (
            "4fde662804701f937dd58cdcc2d55c00223f04798568a8c648f580abb594358d"
        ),
        "sndfld/s1_r3_sf.wav": (
            "3d9748493c9b9f960ffcabca48707fdbcdf966955aaa6041ecd1a16ef8ed275b"
        ),
        "sndfld/s1_r4_sf.wav": (
            "ece592cce8289d6eb8c57c1d243807cb945324a42ed3bd8b3caa79b00021ddae"
        ),
        "sndfld/s2_r1_sf.wav": (
            "e6b8f865d061686ed73ee3f775dcfe99a81b35b6f2e2544d121e4c829897f446"
        ),
        "sndfld/s2_r2_sf.wav": (
            "9390e2b753eef581a6d2c28f00ee44a1a4a734d95897ac02dcb1a5014c6ec8ee"
        ),
        "sndfld/s2_r3_sf.wav": (
            "690895e1f17ed18a460edc32978830aceea15b510fb59e137c3fb0040bd5e370"
        ),
        "sndfld/s2_r4_sf.wav": (
            "fd8ec78b969ccbb17dadac920a3cd365fc973714f75513ecf5939fccf790a276"
        ),
        "sndfld/s3_r1_sf.wav": (
            "787039797382c2bde02b2e8e51463c617a5c33f63b4911fc352a124f6633bb7b"
        ),
        "sndfld/s3_r2_sf.wav": (
            "c854382e724a9d1c7bf1a4b1d2d862366008e43a05230dffbeb373b08fc80af8"
        ),
        "sndfld/s3_r3_sf.wav": (
            "bec7b33e7b3af6f3cb1d5d70f8f5739b887a7f2ac33c0699bd351167134a666e"
        ),
        "sndfld/s3_r4_sf.wav": (
            "b3337801184ff414d31f58643f973a2cf72f0bfcb88c013ce15dd4fade236e68"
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
    for folder in ("omni", "omni_p", "sndfld")
)

if __name__ == "__main__":
    raise SystemExit(rirdata.main_fetch(COLLECTION, DOWNLOADS))
