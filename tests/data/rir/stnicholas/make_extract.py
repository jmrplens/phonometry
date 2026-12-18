#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Rebuild ``tests/data/rir/stnicholas`` from the St. Nicholas Chapel deposit.

The deposit (Zenodo, DOI 10.5281/zenodo.23312556, CC BY 4.0) holds 46
four-channel B-format impulse responses (FuMa order W, X, Y, Z, float32,
48 kHz) and the authors' IRIS results workbooks. Seven positions are kept, and
of each only the channels a test reads:

- ``S1-Do_R1_Y.wav``: the Y channel of ``S1-Do_R1``. Its W channel is already
  committed as ``tests/data/audio/nikolauskapelle/s1_do_r1_w.npz``, and the
  lateral energy fractions are read from W and Y;
- ``S1-Do_R2_W.wav``: the W channel of ``S1-Do_R2``, whose T30 the library
  withholds in five adjacent bands where IRIS reads a clean decay;
- ``S1-Do_R17_W.wav``: the W channel of ``S1-Do_R17``, the far receiver;
- ``S2-Do_R6_W.wav``: the W channel of ``S2-Do_R6``, from the second source,
  in the apse;
- ``S3-Do_R7_WY.wav``: the W and Y channels of ``S3-Do_R7``, the position
  whose direct sound the balustrade hides;
- ``S3-Do_R8_W.wav``: the W channel of ``S3-Do_R8``, whose direct sound the
  balustrade hides further still;
- ``S3-Do_R11_W.wav``: the W channel of ``S3-Do_R11``, whose T30 the library
  reads near twice the published value at 125 Hz and 1 kHz, marked valid.

``expected.json`` transcribes, for those seven positions, the sheets
"Parameters" (one value per third octave from 100 Hz to 5 kHz) and "Speech" of
the three results workbooks, each value with its cell, and the source-receiver
distances of ``source_receiver_distances.csv`` with its line; a cell is
named in the position's ``workbook``. The workbook of source 2 spells a
position ``S2-Do_R-6`` where the recording is ``S2-Do_R6``
(:data:`WORKBOOK_LABELS`). The groups the
workbooks leave empty (G and GLL: the campaign was not calibrated) are left
out. ``LICENSE.txt`` is the deposit's own, byte for byte.

    python -I tests/data/rir/stnicholas/make_extract.py [--check] [deposit]
"""

from __future__ import annotations

import csv
import pathlib
import re
import sys

_PATH = str(pathlib.Path(__file__).resolve().parent.parent)
if _PATH not in sys.path:
    sys.path.insert(0, _PATH)

import rirdata

#: The workbooks, by source.
BOOKS = {
    "S1": "Nikolauskapelle_Source1_Results_20260205.xlsx",
    "S2": "Nikolauskapelle-Source2_Results_20260205.xlsx",
    "S3": "Nikolauskapelle_Source3_Results_20260205.xlsx",
}
#: The positions transcribed, by source.
POSITIONS = {
    "S1": ("S1-Do_R1", "S1-Do_R17", "S1-Do_R2"),
    "S2": ("S2-Do_R6",),
    "S3": ("S3-Do_R7", "S3-Do_R8", "S3-Do_R11"),
}
#: The label a workbook gives a position where it is not the recording's name.
WORKBOOK_LABELS = {"S2-Do_R6": "S2-Do_R-6"}
#: The groups of sheet "Parameters" a test reads.
GROUPS = (
    "EDT (s)",
    "T20 (s)",
    "T30 (s)",
    "ξ T20 (‰)",
    "ξ T30 (‰)",
    "Curvature (%)",
    "LF",
    "LFC",
    "C80 (dB)",
    "C50 (dB)",
    "D50",
    "Ts (ms)",
)
#: The third-octave bands transcribed, by the label the workbook prints.
BANDS = (
    "100", "125", "160", "200", "250", "315", "400", "500", "630", "800",
    "1000", "1250", "1600", "2000", "2500", "3150", "4000", "5000",
)  # fmt: skip
#: The columns of sheet "Speech" a test reads.
SPEECH = (("STI Male", "H"), ("STI Female", "I"), ("STIPA (IR)", "J"))
DISTANCES = "source_receiver_distances.csv"


def _row(cells: dict[str, str | float], position: str) -> int:
    """The row of ``position`` in column B of a sheet."""
    return next(
        int(ref[1:])
        for ref, value in cells.items()
        if re.fullmatch(r"B\d+", ref) and value == position
    )


def _label(value: str | float) -> str:
    """A band label as the workbook prints it (``1000``, not ``1000.0``)."""
    return f"{value:g}" if isinstance(value, float) else str(value)


def expected(source: pathlib.Path) -> bytes:
    """The transcribed published values of the seven positions."""
    out: dict[str, dict[str, object]] = {}
    for key, book in BOOKS.items():
        path = source / book
        sheet = rirdata.xlsx_sheet(path, "Parameters")
        titles = {
            ref[:-1]: value
            for ref, value in sheet.items()
            if re.fullmatch(r"[A-Z]+2", ref) and isinstance(value, str)
        }
        labels = {
            ref[:-1]: _label(value)
            for ref, value in sheet.items()
            if re.fullmatch(r"[A-Z]+3", ref)
        }
        columns = sorted(labels, key=lambda col: (len(col), col))
        speech = rirdata.xlsx_sheet(path, "Speech")
        for position in POSITIONS[key]:
            in_book = WORKBOOK_LABELS.get(position, position)
            row = _row(sheet, in_book)
            record: dict[str, object] = {"workbook": book}
            group = None
            for col in columns:
                group = titles.get(col, group)
                if group not in GROUPS or labels[col] not in BANDS:
                    continue
                cell = f"{col}{row}"
                values = record.setdefault(group, {})
                assert isinstance(values, dict)
                values[labels[col]] = {
                    "value": sheet.get(cell),
                    "cell": f"Parameters!{cell}",
                }
            missing = [name for name in GROUPS if name not in record]
            if missing:
                msg = f"{book}: no group {missing} for {position}"
                raise SystemExit(msg)
            srow = _row(speech, in_book)
            record["Speech"] = {
                name: {
                    "value": speech.get(f"{col}{srow}"),
                    "cell": f"Speech!{col}{srow}",
                }
                for name, col in SPEECH
            }
            out[position] = record
    with (source / DISTANCES).open(encoding="utf-8", newline="") as handle:
        for line, row in enumerate(csv.DictReader(handle, delimiter=";"), start=2):
            position = f"{row['source']}-Do_R{row['receiver']}"
            if position in out:
                for name in ("distance_iris_m", "distance_geometric_m"):
                    out[position][name] = {
                        "value": float(row[name].replace(",", ".")),
                        "cell": f"{DISTANCES}, line {line}, column {name}",
                    }
    return rirdata.dumps(out)


def licence(source: pathlib.Path) -> bytes:
    """The deposit's ``LICENSE.txt``, byte for byte."""
    return (source / "LICENSE.txt").read_bytes()


_BRIR = "Nikolauskapelle_Source{}_BRIR/{}.wav"

COLLECTION = rirdata.Collection(
    folder="stnicholas",
    directory="st-nicholas-aachen-rir",
    licence="CC-BY-4.0",
    recordings=(
        rirdata.Recording(
            "S1-Do_R1_Y.wav",
            _BRIR.format(1, "S1-Do_R1"),
            "3b235d106febae979de60d2efa74bd830565570efe122f664670d3687635c06a",
            "extract",
            "CC-BY-4.0",
            channels=(2,),
        ),
        rirdata.Recording(
            "S1-Do_R2_W.wav",
            _BRIR.format(1, "S1-Do_R2"),
            "ff281c5e691038747ecd1549a6ccc51b658e3e2253c922e90d3f3d168fe4d17e",
            "extract",
            "CC-BY-4.0",
            channels=(0,),
        ),
        rirdata.Recording(
            "S1-Do_R17_W.wav",
            _BRIR.format(1, "S1-Do_R17"),
            "0f91332dc07f69edd25fbb94998f75da659261035433979809b43a019016b2a7",
            "extract",
            "CC-BY-4.0",
            channels=(0,),
        ),
        rirdata.Recording(
            "S2-Do_R6_W.wav",
            _BRIR.format(2, "S2-Do_R6"),
            "329d089048d3a67cf3714734ad9ae52123de5a05f419582c6f8c46c18b6da592",
            "extract",
            "CC-BY-4.0",
            channels=(0,),
        ),
        rirdata.Recording(
            "S3-Do_R7_WY.wav",
            _BRIR.format(3, "S3-Do_R7"),
            "43929c24f6f61fe7bbcc24c6415415e5c092a544ef0661568ae41f3619a56962",
            "extract",
            "CC-BY-4.0",
            channels=(0, 2),
        ),
        rirdata.Recording(
            "S3-Do_R8_W.wav",
            _BRIR.format(3, "S3-Do_R8"),
            "1d2aff057d2c455d1d9ea476f6abe03d8d6558f64b41157d0b074ee39af63598",
            "extract",
            "CC-BY-4.0",
            channels=(0,),
        ),
        rirdata.Recording(
            "S3-Do_R11_W.wav",
            _BRIR.format(3, "S3-Do_R11"),
            "be252173e3560f55d7d57e74d0f5c18ab65abed238153236470891d5809e16e5",
            "extract",
            "CC-BY-4.0",
            channels=(0,),
        ),
    ),
    tables={
        BOOKS["S1"]: "7535f3599766b5b1a96ea95e13ccc2ccfe497427a2ad5ffa27ade7e061497af8",
        BOOKS["S2"]: "315d1a2d98366faa51066d80f4c8b2a335ffc500754d90a6137fe39a9f13272c",
        BOOKS["S3"]: "e8faf3f4ccacdf9481cde7f177bddd36158d894ad5fb4b71ab39ca95b8a278c9",
        DISTANCES: "e02e79d143bff9ccba5ce72ef528e1f3ae1f6a2f87c1729edefe86a17d627649",
        "LICENSE.txt": "819330daec31cb0ecad71d2d305bd6276e1286af59472daa71f3792318216848",
    },
    written={"expected.json": expected, "LICENSE.txt": licence},
)

if __name__ == "__main__":
    raise SystemExit(rirdata.main_extract(COLLECTION))
