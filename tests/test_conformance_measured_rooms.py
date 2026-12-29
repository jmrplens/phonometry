#  Copyright (c) 2026. Jose Manuel Requena Plens
"""The conformance rows on measured rooms say which cells lie outside.

A row of ``scripts/conformance/domains/measured_rooms.py`` compares every
published cell and passes with some of them beyond its limit, which it names.
These tests hold what makes that honest: the row fails when a cell it does not
name leaves the limit or holds no value, when a cell it names comes back
within, and when a cell it says is not read is read. The deviations are typed
here, so nothing is measured; the measured values are judged by the rows
themselves and by ``tests/room/test_rir_*_oracle.py``.
"""

from __future__ import annotations

import json
import math
import pathlib
import re
import sys

import numpy as np
import pytest
import rir_published as rir

_ROOT = pathlib.Path(__file__).resolve().parent.parent
_SCRIPTS = str(_ROOT / "scripts")
if _SCRIPTS not in sys.path:
    sys.path.insert(0, _SCRIPTS)

import conformance_report as cr
from conformance.domains import measured_rooms
from conformance.domains.measured_rooms import _cells_row, _Named

#: One position beyond the limit at 100 Hz, not read at 125 Hz, and at most
#: 0.9 of the limit elsewhere, at 5 kHz.
_BEYOND = _Named({"R1": (100,)}, "a reason")
_NOT_READ = _Named({"R1": (125,)}, "another", not_read=True)


def _deviations(**changed: float) -> dict[str, np.ndarray]:
    """Eighteen cells as the two groups above name them, some changed."""
    cells = dict.fromkeys(rir.BANDS, 0.2) | {100: -1.5, 125: math.nan, 5000: -0.9}
    cells |= {int(band.removeprefix("hz")): value for band, value in changed.items()}
    return {"R1": np.array([cells[band] for band in rir.BANDS])}


def test_a_row_counts_every_cell_and_names_the_ones_outside() -> None:
    outcome = _cells_row("t20", _deviations(), _BEYOND, _NOT_READ)
    assert outcome.passed
    assert outcome.computed_data is not None
    assert outcome.computed_data.value == pytest.approx(0.9)
    assert outcome.expected == (
        "16 of 18 cells within 5 %, the nominal accuracy assumed of the precision "
        "method, asked here of each cell; beyond it: R1 at 100 Hz (a reason); "
        "not read: R1 at 125 Hz (another)"
    )
    assert outcome.computed == (
        "16 of 18 cells within, the worst of them 0.900 of the limit (R1 at 5000 Hz); "
        "1 beyond, at 1.50 times it; 1 not read"
    )


@pytest.mark.parametrize(
    "changed",
    [
        pytest.param({"hz1000": 1.01}, id="a cell not named leaves the limit"),
        pytest.param({"hz1000": math.nan}, id="a cell not named is not read"),
        pytest.param({"hz100": -0.99}, id="a cell named beyond comes within"),
        pytest.param({"hz100": math.nan}, id="a cell named beyond is not read"),
        pytest.param({"hz125": 0.1}, id="a cell named as not read is read"),
        pytest.param({"hz125": 3.0}, id="a cell named as not read reads far off"),
    ],
)
def test_a_row_fails_when_a_cell_is_not_where_it_says(
    changed: dict[str, float],
) -> None:
    assert not _cells_row("t20", _deviations(**changed), _BEYOND, _NOT_READ).passed


def test_only_a_cell_left_out_by_name_is_not_counted() -> None:
    """A value of any size counts, an infinite one too, unless it is left out."""
    far = _deviations(hz1000=math.inf)
    outcome = _cells_row("t20", far, _BEYOND, _NOT_READ, left_out={("R1", 1000)})
    assert outcome.passed
    assert outcome.expected.startswith("15 of 17 cells within 5 %")
    assert not _cells_row("t20", far, _BEYOND, _NOT_READ).passed


def test_every_true_oracle_of_the_committed_recordings_has_its_rows() -> None:
    """The quantities each collection publishes values for, and no other."""
    quantities = {
        "Zerwas & Kayku (2026)": {
            *("EDT", "T20", "T30", "C50", "C80", "D50", "Ts", "LF", "LFC", "STI")
        },
        "Aspöck et al. (2020)": {"EDT", "T20", "C80", "D50"},
        "Eaton et al. (2022)": {"T20", "T30"},
        "Amengual Garí et al. (2020)": {"T20", "T30"},
    }
    found: dict[str, set[str]] = {source: set() for source in quantities}
    for check in cr.CHECKS:
        for source, names in found.items():
            if check.standard.startswith(f"{source} "):
                names.add(check.standard.removeprefix(f"{source} ").split()[0])
    assert found == quantities
    rows = [check for check in cr.CHECKS if check.domain == measured_rooms._DOMAIN]
    assert len(rows) == sum(map(len, quantities.values())) - 1  # the STI, in speech


def test_the_chapel_rows_say_from_which_start_they_count() -> None:
    """The gallery agrees from the start IRIS took, which the row must say."""
    rows = [
        check
        for check in cr.CHECKS
        if check.domain == measured_rooms._DOMAIN
        and check.standard.startswith("Zerwas & Kayku (2026) ")
    ]
    assert len(rows) == 9
    for row in rows:
        assert "of the gallery counted from the start IRIS took" in row.quantity
    # Of the eighteen typed cells sixteen lie within; the NaN is not one of them.
    assert measured_rooms._from_own_start(_deviations()).endswith("instead, 16 of 18")


@pytest.mark.parametrize(
    ("page", "sentence"),
    [
        (
            "buildings/rooms/room-acoustics.mdx",
            r"within one JND in the (\d+) cells of the seven positions, and from its "
            r"own start the library gives it in (\d+)\.",
        ),
        (
            "es/buildings/rooms/room-acoustics.mdx",
            r"a menos de una JND en las (\d+) celdas de las siete posiciones, y desde "
            r"su propio inicio la biblioteca lo da en (\d+)\.",
        ),
    ],
)
def test_the_guide_gives_the_clarity_counts_of_its_row(
    page: str, sentence: str
) -> None:
    """Both guides quote the cells the C80 row of the report counts."""
    report = json.loads((_ROOT / "docs/conformance.json").read_text(encoding="utf-8"))
    (computed,) = (
        check["computed"]["label"]
        for check in report["checks"]
        if check["domain"] == "measured-room-impulse-responses"
        and check["quantity"].startswith("C80 of seven responses of the St. Nicholas")
    )
    row = re.match(r"(\d+) of \1 cells within,.* instead, (\d+) of \1$", computed)
    assert row is not None
    text = (_ROOT / "site/src/content/docs" / page).read_text(encoding="utf-8")
    quoted = re.search(sentence, " ".join(text.split()))
    assert quoted is not None
    assert quoted.groups() == row.groups()


def test_the_cells_named_are_cells_of_the_comparison() -> None:
    """A table naming a band or a place no row compares would name nothing."""
    chapel = (
        *rir.STNICHOLAS_BEYOND.values(),
        *rir.STNICHOLAS_LATERAL_BEYOND.values(),
    )
    named = [
        *(bands for quantities in chapel for bands in quantities.values()),
        *map(tuple, rir.STNICHOLAS_SOUNDS_AGAIN.values()),
        *rir.STNICHOLAS_T30_WITHHELD.values(),
        *(bands for scene in rir.BRAS_BEYOND.values() for bands in scene.values()),
        *(bands for cells in rir.ACE_BEYOND.values() for bands in cells.values()),
        *(bands for cells in rir.ACE_NOT_READ.values() for bands in cells.values()),
        *rir.DETMOLD_BEYOND.values(),
    ]
    assert all(set(bands) <= set(rir.BANDS) for bands in named)
    records = {*rir.ACE_BEYOND["t20"], *rir.ACE_NOT_READ["t30"]}
    assert records <= set(rir.ace_records())
