#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Rebuild ``tests/data/rir/bras`` from the BRAS benchmark.

BRAS, the Benchmark for Room Acoustical Simulation (TU Berlin, DepositOnce,
DOI 10.14279/depositonce-6726.3, CC BY-SA 4.0), is committed as whole files
only, byte for byte, so that every file here is the licensed material itself
and not an adaptation:

- the ten dodecahedron impulse responses of scene CR2, the seminar room (two
  source positions, five receivers, 44.1 kHz float), and the ten of scene
  CR4, the auditorium. The deposit's script
  ``calculateRoomAcousticParameters.m`` reads exactly these ten of a scene,
  with the ITA-Toolbox, and its ``Evaluation_<scene>_<parameter>.txt`` files
  publish the mean of the ten per third octave, 80 Hz to 16 kHz, for EDT,
  T20, C80 and D50 (D50 in percent). CR2 is the scene that script selects by
  default (``sceneID = 2``); CR4 is the largest room of the benchmark;
- two loudspeaker impulse responses of scene CR1, the coupled laboratory and
  reverberation chamber: door angle 3, orientation 02, whose decay has two
  slopes and a level that rises again at 3.35 s; and door angle 1,
  orientation 04, a loudspeaker turned away from the receiver, whose maximum
  comes 175.6 ms after the response begins. They are regression records.

``expected.json`` transcribes the four evaluation files of CR2 and of CR4,
each value with its file and column. They are tables of the BRAS database
and stay under CC BY-SA 4.0, as the README says.

The ten dodecahedron responses of scene CR3, the chamber music hall, and its
four evaluation files are pinned and read by the local tests, not committed
(:data:`LOCAL_SCENE`): the ten hold 6.2 MB, which the budget of ``tests/data/rir``
has no room for.

    python -I tests/data/rir/bras/make_extract.py [--check] [deposit]
"""

from __future__ import annotations

import pathlib
import sys

_PATH = str(pathlib.Path(__file__).resolve().parent.parent)
if _PATH not in sys.path:
    sys.path.insert(0, _PATH)

import rirdata

#: The scenes whose ten dodecahedron responses and evaluation are kept.
SCENES = {
    "CR2": "CR2 small room (seminar room)",
    "CR4": "CR4 large room (auditorium)",
}
#: The scene whose ten responses and evaluation only the local tests read.
LOCAL_SCENE = "CR3"
_LOCAL_FOLDER = "CR3 medium room (chamber music hall)"
_SCENE = "scenes/{}/RIRs/wav/{}"
_EVALUATION = (
    "additional/4 Additional data/Room acoustic parameters/data/Evaluation_{}_{}.txt"
)
#: The parameters the deposit evaluates, in the order its files are named.
PARAMETERS = ("EDT", "T20", "C80", "D50")

#: The SHA-256 of each dodecahedron response, by scene, source and receiver.
_DODECAHEDRON_SHA = {
    ("CR2", 1, 1): "3a820f428a755e70e4b43785e2f135280ad9a415201c47498e4a38c0f0c0f9ee",
    ("CR2", 1, 2): "9795901a277a19f1abb2015dcb79a5a2ab4c6f627cd844a5f49971a16e03f88b",
    ("CR2", 1, 3): "b78e0ed15b0678c8a696ef5f8f78a4b0896defb509f33f7336c8680a81f239c4",
    ("CR2", 1, 4): "52ace43828dda6f102d521dc1f4db67658a5b46e90b4928664c7dfb635b9c304",
    ("CR2", 1, 5): "018632f093965ea8fbd1dcc8027eb9b38858b3724702ccbf0e61658c339c0360",
    ("CR2", 2, 1): "90039db8ea791fd404bac37c34afc4662597d2e5fe3b9f7b6e9a0a20ec708970",
    ("CR2", 2, 2): "50e961daf8f24cc3ad28f714d7264e8812d5ed890b6808511105711b65debe75",
    ("CR2", 2, 3): "0a094cc4e809e3e259e8ef090bea2044cef9a0ff9ca1c50e1ef220a999b11512",
    ("CR2", 2, 4): "22de25be557686f763177da733d79307f9d959d7ffb9d952a730e2c7623c9c0c",
    ("CR2", 2, 5): "ea589a9ad9ce40c532d872903ea1b14500fd6cde8b405a8c6f8c2e7abbdddd76",
    ("CR4", 1, 1): "2f7a71f412513fd4fb1b665274c5ba4fe713e95b40f6a0bfd13083ad93009c1d",
    ("CR4", 1, 2): "a4adf3f952a017fa7b03a02696f3df32b522e76d0ae03bf638f892cb80fd991e",
    ("CR4", 1, 3): "27a6696e0400a9f8dba28aea53528f05776c522a146a255926454525a7a4b270",
    ("CR4", 1, 4): "b97144d51a876507250d93228e6c67c6e065e9898818687ca968c38ccb73e27d",
    ("CR4", 1, 5): "a129a50ef029678ea7d7a36063ecccbc4cef19b24ead0ca0f1797e64009dfe36",
    ("CR4", 2, 1): "6890c2ead99dd048283da7d5479d57659731cfad4e4cdbbc2bd104424c5c9052",
    ("CR4", 2, 2): "425725841784e08b1fabf3cb670e594c8999a1466e9b7608bf9cfaa1baac1e96",
    ("CR4", 2, 3): "289c9dcc1b773ce7ca0fc38277aad19be0e135e34beef3d44ff347c01c50a733",
    ("CR4", 2, 4): "dd7d1a3d2e7bc45021b9755f4f6eccd79fe1845fe980683db01a2171dda48889",
    ("CR4", 2, 5): "7451c2b6fa514be67cc13c0c54cfbe80a502e39bfb4af730e629f39c6948a747",
}
#: The SHA-256 of each evaluation file, by scene and parameter.
_EVALUATION_SHA = {
    ("CR2", "C80"): "5e80259aa7f3ca80246847494b6b65695b68bf8b2b6cfe767a604dbc9e64ce6b",
    ("CR2", "D50"): "c69170c96741661832561a5fca3a0c2dea8db6e0279d0ab70afc7264625e2560",
    ("CR2", "EDT"): "9ba8ef4e1209c9556b9dc553a755c3639abacbe62f3b7b384367d6241821902a",
    ("CR2", "T20"): "34fbeaddb055f28ae550c23781d9fbfe8c7f5f7dc728c4e4baa3e2f7a55b42c2",
    ("CR4", "C80"): "a89317a5ff4ef3251d1f15deddf94e23da464ec7f5dc37434fe8f050d82c012a",
    ("CR4", "D50"): "35d58307c5b4892bfe32c0268bc885171ad6117f18c764701c6f9338af658b17",
    ("CR4", "EDT"): "8644e9ce9dc34621ac4b5d8a132d48f764d473afe85822ad860b4cd4618877af",
    ("CR4", "T20"): "4a7aa28d806627f0b2e59a2499f992ff5a9947ce5a0d960a86e250b893b36a1b",
}
#: The SHA-256 of each file of :data:`LOCAL_SCENE`: the dodecahedron responses,
#: by source and receiver, and the evaluation files, by parameter.
_LOCAL_DODECAHEDRON_SHA = {
    (1, 1): "72c8544af7bb84ab581c423d2ea6e598a42fc8356ce4237d578d6841f2e96f35",
    (1, 2): "7296c188279b0e7aed0f0578d8a20023fc0fc652b3c5fdba65519d59c5b7c535",
    (1, 3): "4f7f9a43eadd2be501cbad65de9f954783a71786bf17e8c5bd08931999e13fd4",
    (1, 4): "19e5523fd1919ce56104cdfd5bdeebbf9cdcd1fe713c157a8a01be99ca08def8",
    (1, 5): "1edd81bb1858a96243721dbb6a4b07c304cc8b793d2f44620984d2a7fcf4f675",
    (2, 1): "fc973f9afeaac110b437c380590790cfa77f690aff146bef164dc19aeab63679",
    (2, 2): "052281c3293c959fb3520168d88b74af052f41b188d00af7a0e29732d7a0e745",
    (2, 3): "29b3cbbcefe29d10e833d66bc4ad2648c7d7c9b5be7afa1448ecf801cd70587f",
    (2, 4): "83018001da590dd6a02fee8ca266eed3e5a93cfc9d46864626a1786ce0b28f8f",
    (2, 5): "b763b2ffa4f8c2e4ee6c50284fa3d3ee079b05c2aec82a5ef90d19fcaf551a39",
}
_LOCAL_EVALUATION_SHA = {
    "C80": "d7127d6ddbd6a57011ff7954cdd70744b8cf8b7182fbc7da94b40b3b7cf875d2",
    "D50": "30382c5e875b4d59060d2337368adb99e32205deb694f1dd21de64bb6282d6c7",
    "EDT": "083649f2d967b26aa71edb3352eb93b6cd6b35dedca20c2745d7d7043099e604",
    "T20": "03fad0e5f4d7896f23f477a37a1c989328bd20678f78411ca1a3560eac738881",
}
_CR1 = "CR1 coupled rooms (laboratory and reverberation chamber)"
_CR1_FILES = (
    (
        "CR1_RIR_DoorAngle3_LS1_MP4_Genelec8020c_LSorientation-02.wav",
        "1f8be6489cc434572f46aa2839118275bcd74b44df4845a7a393da5e17bba893",
    ),
    (
        "CR1_RIR_DoorAngle1_LS1_MP4_Genelec8020c_LSorientation-04.wav",
        "9cc0837a99d7d719f5692c3a3c8138ed4320aeddc944f8d599c590b2f1735132",
    ),
)


def recording(scene: str, source: int, receiver: int) -> str:
    """The deposit's path of a dodecahedron response of ``scene``."""
    folder = _LOCAL_FOLDER if scene == LOCAL_SCENE else SCENES[scene]
    name = f"{scene}_RIR_LS{source}_MP{receiver}_Dodecahedron.wav"
    return _SCENE.format(folder, name)


def evaluation(scene: str, parameter: str) -> str:
    """The deposit's path of the evaluation file of ``scene``."""
    return _EVALUATION.format(scene, parameter)


def expected(source: pathlib.Path) -> bytes:
    """The deposit's means per scene and third octave, with file and column."""
    out: dict[str, object] = {}
    for scene, folder in SCENES.items():
        record: dict[str, object] = {
            "scene": folder,
            "averaged": "arithmetic mean of the ten dodecahedron responses (ita_mean)",
        }
        for name in PARAMETERS:
            path = evaluation(scene, name)
            lines = (source / path).read_text(encoding="utf-8").split()
            if len(lines) != 2:
                msg = f"{path}: not one row of bands over one row of values"
                raise SystemExit(msg)
            bands = lines[0].split(",")
            values = lines[1].split(",")
            if len(bands) != len(values):
                msg = f"{path}: not one row of bands over one row of values"
                raise SystemExit(msg)
            record[name] = {
                band: {
                    "value": float(value),
                    "cell": f"{path.split('/')[-1]}, column {i}",
                }
                for i, (band, value) in enumerate(
                    zip(bands, values, strict=True), start=1
                )
            }
        out[scene] = record
    return rirdata.dumps(out)


COLLECTION = rirdata.Collection(
    folder="bras",
    directory="bras",
    licence="CC-BY-SA-4.0",
    recordings=(
        *(
            rirdata.Recording(
                f"{scene}_RIR_LS{ls}_MP{mp}_Dodecahedron.wav",
                recording(scene, ls, mp),
                sha,
                "copy",
                "CC-BY-SA-4.0",
            )
            for (scene, ls, mp), sha in _DODECAHEDRON_SHA.items()
        ),
        *(
            rirdata.Recording(
                name, _SCENE.format(_CR1, name), sha, "copy", "CC-BY-SA-4.0"
            )
            for name, sha in _CR1_FILES
        ),
    ),
    tables={
        **{
            evaluation(scene, name): sha
            for (scene, name), sha in _EVALUATION_SHA.items()
        },
        **{
            evaluation(LOCAL_SCENE, name): sha
            for name, sha in _LOCAL_EVALUATION_SHA.items()
        },
        **{
            recording(LOCAL_SCENE, ls, mp): sha
            for (ls, mp), sha in _LOCAL_DODECAHEDRON_SHA.items()
        },
    },
    written={"expected.json": expected},
)

if __name__ == "__main__":
    raise SystemExit(rirdata.main_extract(COLLECTION))
