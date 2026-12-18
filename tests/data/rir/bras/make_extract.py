#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Rebuild ``tests/data/rir/bras`` from the BRAS benchmark.

BRAS, the Benchmark for Room Acoustical Simulation (TU Berlin, DepositOnce,
DOI 10.14279/depositonce-6726.3, CC BY-SA 4.0), is committed as whole files
only, byte for byte, so that every file here is the licensed material itself
and not an adaptation:

- the ten dodecahedron impulse responses of scene CR2, the seminar room (two
  source positions, five receivers, 44.1 kHz float). The deposit's script
  ``calculateRoomAcousticParameters.m`` reads exactly these ten, with the
  ITA-Toolbox, and its ``Evaluation_CR2_<parameter>.txt`` files publish the
  mean of the ten per third octave, 80 Hz to 16 kHz, for EDT, T20, C80 and D50
  (D50 in percent). CR2 is the scene that script selects by default
  (``sceneID = 2``);
- two loudspeaker impulse responses of scene CR1, the coupled laboratory and
  reverberation chamber: door angle 3, orientation 02, whose decay has two
  slopes and a level that rises again at 3.35 s; and door angle 1,
  orientation 04, a loudspeaker turned away from the receiver, whose maximum
  comes 175.6 ms after the response begins. They are regression records.

``expected.json`` transcribes the four evaluation files of CR2, each value
with its file and column. It is a table of the BRAS database and stays under
CC BY-SA 4.0, as the README says.

    python -I tests/data/rir/bras/make_extract.py [--check] [deposit]
"""

from __future__ import annotations

import pathlib
import sys

_PATH = str(pathlib.Path(__file__).resolve().parent.parent)
if _PATH not in sys.path:
    sys.path.insert(0, _PATH)

import rirdata

_CR1 = "scenes/CR1 coupled rooms (laboratory and reverberation chamber)/RIRs/wav/{}"
_CR2 = "scenes/CR2 small room (seminar room)/RIRs/wav/{}"
_EVALUATION = (
    "additional/4 Additional data/Room acoustic parameters/data/Evaluation_CR2_{}.txt"
)
#: The parameters the deposit evaluates, in the order its files are named.
PARAMETERS = ("EDT", "T20", "C80", "D50")

_CR2_SHA = {
    (1, 1): "3a820f428a755e70e4b43785e2f135280ad9a415201c47498e4a38c0f0c0f9ee",
    (1, 2): "9795901a277a19f1abb2015dcb79a5a2ab4c6f627cd844a5f49971a16e03f88b",
    (1, 3): "b78e0ed15b0678c8a696ef5f8f78a4b0896defb509f33f7336c8680a81f239c4",
    (1, 4): "52ace43828dda6f102d521dc1f4db67658a5b46e90b4928664c7dfb635b9c304",
    (1, 5): "018632f093965ea8fbd1dcc8027eb9b38858b3724702ccbf0e61658c339c0360",
    (2, 1): "90039db8ea791fd404bac37c34afc4662597d2e5fe3b9f7b6e9a0a20ec708970",
    (2, 2): "50e961daf8f24cc3ad28f714d7264e8812d5ed890b6808511105711b65debe75",
    (2, 3): "0a094cc4e809e3e259e8ef090bea2044cef9a0ff9ca1c50e1ef220a999b11512",
    (2, 4): "22de25be557686f763177da733d79307f9d959d7ffb9d952a730e2c7623c9c0c",
    (2, 5): "ea589a9ad9ce40c532d872903ea1b14500fd6cde8b405a8c6f8c2e7abbdddd76",
}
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


def expected(source: pathlib.Path) -> bytes:
    """The deposit's CR2 means, per third octave, with file and column."""
    out: dict[str, object] = {
        "scene": "CR2 small room (seminar room)",
        "averaged": "arithmetic mean of the ten dodecahedron responses (ita_mean)",
    }
    for name in PARAMETERS:
        path = _EVALUATION.format(name)
        lines = (source / path).read_text(encoding="utf-8").split()
        bands = lines[0].split(",")
        values = lines[1].split(",")
        if len(lines) != 2 or len(bands) != len(values):
            msg = f"{path}: not one row of bands over one row of values"
            raise SystemExit(msg)
        out[name] = {
            band: {"value": float(value), "cell": f"{path.split('/')[-1]}, column {i}"}
            for i, (band, value) in enumerate(zip(bands, values, strict=True), start=1)
        }
    return rirdata.dumps(out)


COLLECTION = rirdata.Collection(
    folder="bras",
    directory="bras",
    licence="CC-BY-SA-4.0",
    recordings=(
        *(
            rirdata.Recording(
                f"CR2_RIR_LS{ls}_MP{mp}_Dodecahedron.wav",
                _CR2.format(f"CR2_RIR_LS{ls}_MP{mp}_Dodecahedron.wav"),
                sha,
                "copy",
                "CC-BY-SA-4.0",
            )
            for (ls, mp), sha in _CR2_SHA.items()
        ),
        *(
            rirdata.Recording(name, _CR1.format(name), sha, "copy", "CC-BY-SA-4.0")
            for name, sha in _CR1_FILES
        ),
    ),
    tables={
        _EVALUATION.format("C80"): (
            "5e80259aa7f3ca80246847494b6b65695b68bf8b2b6cfe767a604dbc9e64ce6b"
        ),
        _EVALUATION.format("D50"): (
            "c69170c96741661832561a5fca3a0c2dea8db6e0279d0ab70afc7264625e2560"
        ),
        _EVALUATION.format("EDT"): (
            "9ba8ef4e1209c9556b9dc553a755c3639abacbe62f3b7b384367d6241821902a"
        ),
        _EVALUATION.format("T20"): (
            "34fbeaddb055f28ae550c23781d9fbfe8c7f5f7dc728c4e4baa3e2f7a55b42c2"
        ),
    },
    written={"expected.json": expected},
)

if __name__ == "__main__":
    raise SystemExit(rirdata.main_extract(COLLECTION))
