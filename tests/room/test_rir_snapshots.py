#  Copyright (c) 2026. Jose Manuel Requena Plens
"""What the library measures on the regression records of ``tests/data/rir``.

The regression records carry a hazard of real measurements (a constant
offset, a short record, a late onset, a binaural or figure-of-eight pair)
and no published value. ``tests/rir_records.py`` says what is frozen of each,
``tests/data/rir/snapshots.json`` holds it as the library measured it, and
this module holds every run to it at ``rir_records.TOLERANCES``, which the
module ``rir_records`` derives from a perturbation of the input: the arrays
within their tolerance, the validity masks, the NaN cells and the set of
advisories (by class and first clause) exactly.

A change of the library that moves a snapshot on purpose writes it again,
by the rule in ``tests/data/rir/README.md``: with
``tests/data/rir/make_snapshots.py``, the moves named record by record in the
CHANGELOG, no true oracle carried out of its tolerance. The file records the
library version and a digest of ``phonometry.room`` it was written with, as
where it comes from; neither is compared.

Six records wait for their snapshot (``rir_records.AWAITING``): two changes
under review move them, and the rule has the change that moves a record write
its snapshot.
"""

from __future__ import annotations

import json

import pytest
import rir_records

_SNAPSHOTS = json.loads(rir_records.SNAPSHOTS.read_text(encoding="utf-8"))


def test_the_snapshots_are_the_records_and_say_where_they_come_from() -> None:
    assert sorted(_SNAPSHOTS["records"]) == sorted(rir_records.RECORDS)
    library = _SNAPSHOTS["library"]
    assert set(library) == {"version", "room_sha256"}
    assert len(library["room_sha256"]) == 64


def test_the_records_awaiting_a_snapshot_are_committed_and_not_frozen() -> None:
    frozen = " ".join(_SNAPSHOTS["records"])
    for relative in rir_records.AWAITING:
        assert (rir_records.RIR / relative).is_file(), relative
        assert relative.removesuffix(".wav") not in frozen, relative


@pytest.mark.parametrize("name", sorted(rir_records.RECORDS))
def test_the_library_still_measures_what_was_frozen(name: str) -> None:
    measured = rir_records.measure(name)
    assert rir_records.differences(_SNAPSHOTS["records"][name], measured) == []
