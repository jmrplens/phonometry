#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Write ``mit_hazards.json`` from the full MIT IR Survey set.

The MIT IR Survey states no licence, so its audio is not committed (see
``tests/data/rir/mit-ir-survey/README.md``). What is committed is what the
suite measured on fifteen of its responses: :func:`rir_records.hazards` of each,
our own numbers and none of the authors'. ``tests/room/test_rir_hazards.py``
builds surrogates from them that CI runs, and checks, with the full set at
hand, that they still come out of the audio.

    PYTHONPATH=src:tests python tests/data/rir/derived/make_mit_hazards.py
"""

from __future__ import annotations

import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "tests"))

import oracle_data
import rir_records

OUT = pathlib.Path(__file__).with_name("mit_hazards.json")


def build() -> dict[str, dict[str, float]]:
    """The hazards of every response of the MIT set its folder pins."""
    out = {}
    for path in oracle_data.RIR_MIT.markers:
        ir, fs = rir_records.read_local(oracle_data.RIR_MIT, path)
        out[path.split("/")[-1]] = rir_records.hazards(ir, fs)
    return out


if __name__ == "__main__":
    text = json.dumps(build(), indent=1, sort_keys=True) + "\n"
    OUT.write_text(text, encoding="utf-8")
