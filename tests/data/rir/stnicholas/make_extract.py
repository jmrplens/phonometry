#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Rebuild ``tests/data/rir/stnicholas`` from the St. Nicholas Chapel deposit.

The deposit (Zenodo, DOI 10.5281/zenodo.23312556, CC BY 4.0) holds 46
four-channel B-format impulse responses (FuMa order W, X, Y, Z, float32,
48 kHz) and the authors' IRIS results workbooks. Nine positions are kept, and
of each only the channels a test reads:

- ``S1-Do_R1_Y.wav``: the Y channel of ``S1-Do_R1``. Its W channel is already
  committed as ``tests/data/audio/nikolauskapelle/s1_do_r1_w.npz``, and the
  lateral energy fractions are read from W and Y;
- ``S1-Do_R2_W.wav``: the W channel of ``S1-Do_R2``, whose T30 the library
  withholds in five adjacent bands where IRIS reads a clean decay;
- ``S1-Do_R17_W.wav``: the W channel of ``S1-Do_R17``, the far receiver;
- ``S2-Do_R6_W.wav``: the W channel of ``S2-Do_R6``, from the second source,
  in the apse;
- ``S3-Do_R3_WXY.wav`` and ``S3-Do_R4_WXY.wav``: the W, X and Y channels of
  ``S3-Do_R3`` and ``S3-Do_R4``, in the gallery, whose lateral fractions IRIS
  counts from an arrival 18.7 and 14.2 ms after the start the library finds;
- ``S3-Do_R7_WY.wav``: the W and Y channels of ``S3-Do_R7``, the position
  whose direct sound the balustrade hides, and ``S3-Do_R7_X.wav``, its X
  channel, for a figure-of-eight steered with its null at the source;
- ``S3-Do_R8_W.wav``: the W channel of ``S3-Do_R8``, whose direct sound the
  balustrade hides further still, and ``S3-Do_R8_XY.wav``, its X and Y
  channels, for the same;
- ``S3-Do_R11_W.wav``: the W channel of ``S3-Do_R11``, whose T30 an
  earlier version read near twice the published value at 125 Hz and 1 kHz,
  marked valid, and which now reads none there.

The four files of the steered figure-of-eight hold the first half second of
their channels (:data:`STEERED_FRAMES`); the others hold whole channels.

``expected.json`` transcribes, for those nine positions, the sheets
"Parameters" (one value per third octave from 100 Hz to 5 kHz) and "Speech" of
the three results workbooks, each value with its cell, and the source-receiver
distances of ``source_receiver_distances.csv`` with its line; a cell is
named in the position's ``workbook``. The workbook of source 2 spells a
position ``S2-Do_R-6`` where the recording is ``S2-Do_R6``
(:data:`WORKBOOK_LABELS`). The groups the
workbooks leave empty (G and GLL: the campaign was not calibrated) are left
out. ``LICENSE.txt`` is the deposit's own, byte for byte.

The other 37 positions are pinned and read by the local tests of the centre
time, not committed (:data:`LOCAL_RECORDINGS`).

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
    "S3": ("S3-Do_R3", "S3-Do_R4", "S3-Do_R7", "S3-Do_R8", "S3-Do_R11"),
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
    """The transcribed published values of the nine positions."""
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


#: The samples kept of the channels only the steered lateral fractions read,
#: 0.5 s at 48 kHz. The fractions are cut at 80 ms after a start that falls at
#: 55.5 ms at the latest, before any filter. Only the estimates of the noise and
#: of the offset read the end of the record, and the cut moves no third octave
#: by more than 5e-5.
STEERED_FRAMES = 24_000

_BRIR = "Nikolauskapelle_Source{}_BRIR/{}.wav"

#: The other 37 positions, with their SHA-256: read whole by the local tests of
#: the centre time, and not committed.
LOCAL_RECORDINGS = {
    f"Nikolauskapelle_Source{name[1]}_BRIR/{name}.wav": digest
    for name, digest in (
        (
            "S1-Do_R3",
            "270d9799295db60fbaef495a18d183f049f07b92633413df2fc9c55c684095b5",
        ),
        (
            "S1-Do_R4",
            "fe4849a425129377f2f6c509cdd7cdbd3897b62cab14e1b09467df384800dae5",
        ),
        (
            "S1-Do_R6",
            "75aa257739891ab33aa422f320af42964015bb29861f85e52c2b4fcaf502d7fb",
        ),
        (
            "S1-Do_R7",
            "873e30f87f9cb05a02322902c9fe3e41f59f7b80013b81e32139944a243b0f85",
        ),
        (
            "S1-Do_R8",
            "ee72847e922882fd220fe41138933a810d01e63b3ec54bc2315afa69b25e3095",
        ),
        (
            "S1-Do_R9",
            "70d4d12f8050e1ac8904f8804f0317f6ef8756c217534ffd40b7faba14bce4db",
        ),
        (
            "S1-Do_R10",
            "e6adbfc747ad6e6324f4f3b51708cdff0ac4e97658d8f5b0f7bb6b445541b9c1",
        ),
        (
            "S1-Do_R11",
            "587fe66eb633d48841da258e951fa29772dd6e8a77526dcbd5fc932af6ff1f4a",
        ),
        (
            "S1-Do_R12",
            "b0df0cf359e3242b5c2c3c7215bb793e175b33391b59172c9c7c28d7c386f0e7",
        ),
        (
            "S1-Do_R13",
            "b84d9a22e50791b03265cb0344d3b8dc1e8ee463bc489e05dbc3e318fbba0811",
        ),
        (
            "S1-Do_R14",
            "d50df9e8159995b8736cec5152e1f303a0369ecb9401df418e92eef2e24df7a6",
        ),
        (
            "S1-Do_R15",
            "51a30e9c628544a2e791f999f24fa738ce85fdc74571e2295465b477891bfe67",
        ),
        (
            "S1-Do_R16",
            "6d7d8c7fa64b1ba0f94ef05c8cf9b0be87bfbbce0ba1fb0b71a7cfa3ba76644d",
        ),
        (
            "S1-Do_R18",
            "67e167a17f9d47c1ddd0aedf816320c36f9d9608540c7741eb072ae5bb991ff6",
        ),
        (
            "S1-Do_R19",
            "7a0b0fb8dd8cfb14d203260a0b75955049c2893f216599f52db301f11d01811a",
        ),
        (
            "S1-Do_R20",
            "1c3d980558e56a4331ce080b49214e5bab856185cc36568ee7c1ef84ae8f10b4",
        ),
        (
            "S1-Do_R21",
            "ad78e20cf919d4492f1ceb3dc4f099ce65ebfcabd507f3f2ccbf7bf1ee65982e",
        ),
        (
            "S1-Do_R22",
            "8a5ddde3b18c987901df38b1ef609e0fc6334f57cd969df4a3b11c3ee4d2d234",
        ),
        (
            "S1-Do_R23",
            "0bf5871bed261e66a02cf9990c340c84aa5eeb13db6773c188f445b2dd5e1200",
        ),
        (
            "S2-Do_R1",
            "346b0906d08b3d1e129cda25094e18a53976f8071006a634820c21bc3f1bab49",
        ),
        (
            "S2-Do_R2",
            "9064f58e58d8c843facd6f2fdc856dfff2b174b478f58c45684701729a4eb500",
        ),
        (
            "S2-Do_R3",
            "8d982b53eefde2d3f0777c5d8bb5ff9d02625bcd63e21e2b2aaaa588cd981418",
        ),
        (
            "S2-Do_R4",
            "205b54afe5c88e1459f13b87de4f93f44ecb6c52aa970b0fb6fd241c0f32218e",
        ),
        (
            "S2-Do_R5",
            "a7bada29bb25ac93002229a3b91d8391e0b581184291b38535826aacd547b6fb",
        ),
        (
            "S2-Do_R7",
            "81c749021f2e361627185eb5d8b362e4f480cc1181e7b8a3f76d806c934282b5",
        ),
        (
            "S2-Do_R8",
            "9fdcf8028d5c95b21077ff3a26f54931783bc3646002db8059378f98faad4c3a",
        ),
        (
            "S2-Do_R9",
            "64aaef04c10d7a080b603d2d96ae4668b676cd48ece7a71350ce0477423c2bc0",
        ),
        (
            "S2-Do_R10",
            "3d854ba748bbba007f91c611df92acfb8826808cc480a57e98aa7eabd82f352f",
        ),
        (
            "S2-Do_R11",
            "f32c16ce77a48f8f119cf03818fb4e63d4322244fe553aaf2c266477599212f5",
        ),
        (
            "S2-Do_R12",
            "51350345ae2fb60018a145e7ce32cae6d31653888ac96b8be5cfdf222b69729d",
        ),
        (
            "S3-Do_R1",
            "4e0057a11eb54b5d3b3f8599837e1d7b1a404c7ab7b0e5bc4ae693b55f554e12",
        ),
        (
            "S3-Do_R2",
            "d60a1716dd0202db2eef24ace06bb89ad7cfeb8fa5772bb2c63b9d19090fb66c",
        ),
        (
            "S3-Do_R5",
            "63b159301c3b125ecf809a422183308d0a5739b570adb0a0035963e797a31648",
        ),
        (
            "S3-Do_R6",
            "821a3e9260c06e03563d03bfda6b36c2b10cedd3e5869554e37d7fd07e242a15",
        ),
        (
            "S3-Do_R9",
            "9eca6eac25bc791f498977be34bfc836c76c71fccbf8e288c1ae3c1fb2a97eb9",
        ),
        (
            "S3-Do_R10",
            "a83799dac61e1808b76e194d8dfeb2cbc83bda0a3d589e4788327dcfdb43786d",
        ),
        (
            "S3-Do_R12",
            "6017d68c2f453bcf4e820dfde672b7ba626fbc7acf17f8134656f6cce72e1cdc",
        ),
    )
}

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
            "S3-Do_R3_WXY.wav",
            _BRIR.format(3, "S3-Do_R3"),
            "58ddbc705c27c51a7e2fe6c97e39616523dfee34431e84d1e5d96d44669ef91d",
            "extract",
            "CC-BY-4.0",
            channels=(0, 1, 2),
            frames=STEERED_FRAMES,
        ),
        rirdata.Recording(
            "S3-Do_R4_WXY.wav",
            _BRIR.format(3, "S3-Do_R4"),
            "6b4fccaa724eaccaa7a01cbaaa19a559592d3afa6bbab2864fe89d889a6c11e2",
            "extract",
            "CC-BY-4.0",
            channels=(0, 1, 2),
            frames=STEERED_FRAMES,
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
            "S3-Do_R7_X.wav",
            _BRIR.format(3, "S3-Do_R7"),
            "43929c24f6f61fe7bbcc24c6415415e5c092a544ef0661568ae41f3619a56962",
            "extract",
            "CC-BY-4.0",
            channels=(1,),
            frames=STEERED_FRAMES,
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
            "S3-Do_R8_XY.wav",
            _BRIR.format(3, "S3-Do_R8"),
            "1d2aff057d2c455d1d9ea476f6abe03d8d6558f64b41157d0b074ee39af63598",
            "extract",
            "CC-BY-4.0",
            channels=(1, 2),
            frames=STEERED_FRAMES,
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
        **LOCAL_RECORDINGS,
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
