#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Write ``tests/data/rir/snapshots.json`` with the library of this checkout.

The snapshots freeze what the library measures on the regression records of
this folder (``tests/rir_records.py`` says which, and what of each). Write
them again only by the rule of this folder's README: a change that moves them
on purpose, named record by record in the CHANGELOG.

    PYTHONPATH=src:tests python tests/data/rir/make_snapshots.py

Unlike the ``make_extract.py`` scripts, this one imports the library: it is
run from a checkout of the repository, never on a deposit.
"""

from __future__ import annotations

import pathlib
import sys

_TESTS = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_TESTS))
sys.path.insert(0, str(_TESTS / "data" / "rir"))

import rir_records
import rirdata


def main() -> int:
    """Measure every record of :data:`rir_records.RECORDS` and write them."""
    snapshots = {
        "library": rir_records.provenance(),
        "records": {name: rir_records.measure(name) for name in rir_records.RECORDS},
    }
    rir_records.SNAPSHOTS.write_bytes(rirdata.dumps(snapshots))
    rirdata.write_manifest()
    print(f"{rir_records.SNAPSHOTS.name}: {len(snapshots['records'])} records")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
