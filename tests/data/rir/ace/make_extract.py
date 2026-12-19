#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Rebuild ``tests/data/rir/ace`` from the ACE challenge corpus.

The corpus (Zenodo, DOI 10.5281/zenodo.6257551) measured seven rooms of
Imperial College London twice each, in two configurations of source and
microphones. Its single-channel set holds one 16-bit, 48 kHz impulse response
per room and configuration; all fourteen are kept byte for byte, as the
authors' own page licenses the corpus CC BY-ND 4.0 (the Zenodo record says
CC BY 4.0; the stricter reading is followed).

``expected.json`` transcribes the authors' ISO 3382 T20 and T30 of each file,
per third octave from 100 Hz to 5 kHz, from their results table
``Data/20150225T195903_test_t60_DRR_measurement_results.csv``, each value with
its line. That table has no row for the single-channel set: the Zenodo record
describes it as "Single-channel (based on cruciform channel 1)", so the rows
read are those of configuration ``Crucif``, channel 1. Which of a room's two
sessions is configuration 1 and which is 2 is not printed beside the files;
the rebuild takes the lower session ID for configuration 1 and asserts it
against the authors' per-configuration table
``Data/20150814T154139_Corpus_Mean_DRRs_and_T60s.csv``, whose full-band T60 of
cruciform channel 1 must equal that of the session chosen. It also asserts
that the results table has no row of a ``Single`` configuration, so the
mapping is never silently replaced by one.

    python -I tests/data/rir/ace/make_extract.py [--check] [deposit]
"""

from __future__ import annotations

import csv
import math
import pathlib
import sys

_PATH = str(pathlib.Path(__file__).resolve().parent.parent)
if _PATH not in sys.path:
    sys.path.insert(0, _PATH)

import rirdata

RESULTS = "Data/20150225T195903_test_t60_DRR_measurement_results.csv"
MEANS = "Data/20150814T154139_Corpus_Mean_DRRs_and_T60s.csv"
#: The rooms, by the code the file names use and the folder the corpus uses.
ROOMS = (
    ("EE_lobby", "Building_Lobby"),
    ("508", "Lecture_Room_1"),
    ("403a", "Lecture_Room_2"),
    ("503", "Meeting_Room_1"),
    ("611", "Meeting_Room_2"),
    ("502", "Office_1"),
    ("803", "Office_2"),
)
#: The third-octave bands transcribed, 100 Hz to 5 kHz (the table prints
#: exact centre frequencies, 125.8925412 for the 125 Hz band).
LOWEST, HIGHEST = 100.0, 5100.0


def _read(path: pathlib.Path) -> list[list[str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return [[cell.strip() for cell in row] for row in csv.reader(handle)]


def expected(source: pathlib.Path) -> bytes:
    """The authors' T20 and T30 of the fourteen single-channel files."""
    rows = _read(source / RESULTS)
    header = [name.rstrip(":").strip() for name in rows[0]]
    col = {name: i for i, name in enumerate(header)}
    configs = {row[col["Config"]] for row in rows[1:] if len(row) > col["Config"]}
    if "Single" in configs:
        msg = f"{RESULTS} has rows of a Single configuration: read those instead"
        raise SystemExit(msg)
    sessions: dict[str, dict[int, dict[str, object]]] = {}
    for line, row in enumerate(rows[1:], start=2):
        if len(row) < len(header) - 1:
            continue
        if row[col["Config"]] != "Crucif" or row[col["Channel"]] != "1":
            continue
        room, session = row[col["Room"]], int(row[col["Session ID"]])
        entry = sessions.setdefault(room, {}).setdefault(
            session, {"fb_t60": float(row[col["FB T60 AHM"]]), "T20": {}, "T30": {}}
        )
        centre = float(row[col["Centre freq"]])
        if not LOWEST <= centre <= HIGHEST:
            continue
        band = f"{centre:.6g}"
        for name, column in (("T20", "T20 ISO"), ("T30", "T30 ISO")):
            values = entry[name]
            assert isinstance(values, dict)
            values[band] = {"value": float(row[col[column]]), "csv_line": line}
    means: dict[tuple[str, int], float] = {}
    for row in _read(source / MEANS)[1:]:
        if len(row) > 5 and row[0] == "Crucif" and row[4] == "1":
            means[row[1], int(row[3])] = float(row[5])
    out: dict[str, object] = {}
    for code, folder in ROOMS:
        found = sorted(sessions[code])
        if len(found) != 2:
            msg = f"{RESULTS}: room {code} has sessions {found}, not two"
            raise SystemExit(msg)
        for config, session in enumerate(found, start=1):
            entry = sessions[code][session]
            mean = means[code, config]
            if not math.isclose(float(str(entry["fb_t60"])), mean, rel_tol=1e-9):
                msg = (
                    f"{code}: session {session} is not configuration {config} "
                    f"({entry['fb_t60']} s against {mean} s in {MEANS})"
                )
                raise SystemExit(msg)
            out[f"Single_{code}_{config}_RIR"] = {
                "room": folder,
                "configuration": config,
                "session": session,
                "rows": "Crucif, channel 1",
                "T20": entry["T20"],
                "T30": entry["T30"],
            }
    return rirdata.dumps({"table": RESULTS, **out})


_SHA = {
    ("EE_lobby", 1): "2410fee5d320ae538364ff0d6920de2f987f69e9d2a15bff27ca90a48a539cb2",
    ("EE_lobby", 2): "472f36294aae44f4981c198b861700c94ef1b7063783e76317c0294b0bb17804",
    ("508", 1): "617b40262a6ae7f82eef86ae082e2766004d1d68d528baa5529d9eb3a651b870",
    ("508", 2): "0a0713d42156a831abd2fb3336bb4412a17727fb75cf9e9bea29ed84394943d4",
    ("403a", 1): "4e5ce69f0af2cc337b07ec509a9e8e42326e7c30c65a5ac6966fa94b8bc4c47f",
    ("403a", 2): "298fe51ea9a70a592cf6f3a25cd84b23443c11fa10692d9706549060aecaa28b",
    ("503", 1): "05cad454230d30acbed657c7760615a1e79961d68f858b89e0331be4d950f484",
    ("503", 2): "be9a20a9d82f3ba690cccaf5ffead0dc85b1a9c9cdd8d564b0c0d4f7be41493d",
    ("611", 1): "127b3b49d87c48642d86aefb998c29da190fd020979e5a12bae3a40c9c1e44ca",
    ("611", 2): "21b8a5b4530cd6acfdfb51323f9d59d15c35ce53c8af141f695716f3b6d5c85f",
    ("502", 1): "65b5c5ee8d6b0819796bab8d04e39694c732a8921a22ad79d162c039bc7f7683",
    ("502", 2): "752fe27d244329f35f3490eaa4db395a4cb4ddb08235e0d2b615efa4ea178935",
    ("803", 1): "6bffec943cafa07694d64894eccc0c993bc545436bc7930b005c62b07d516213",
    ("803", 2): "c8c0a48c4c44ce215d8319362dbc7396c567aadcb8d494d54ec61bcc8d737d50",
}

COLLECTION = rirdata.Collection(
    folder="ace",
    directory="ace-corpus",
    licence="CC-BY-4.0/CC-BY-ND-4.0",
    recordings=tuple(
        rirdata.Recording(
            f"Single_{code}_{config}_RIR.wav",
            f"Single/{folder}/{config}/Single_{code}_{config}_RIR.wav",
            _SHA[code, config],
            "copy",
            "CC-BY-4.0/CC-BY-ND-4.0",
        )
        for code, folder in ROOMS
        for config in (1, 2)
    ),
    tables={
        RESULTS: "7ebdf911dd9f74a0f6d0e4054f414a32d636cb944b8f7c04b34f533cad99dcd8",
        MEANS: "abb904c14885b788990d0b3045b53d7dd99ea9b20d72d20e35fd7b59047cf6b7",
    },
    written={"expected.json": expected},
)

if __name__ == "__main__":
    raise SystemExit(rirdata.main_extract(COLLECTION))
