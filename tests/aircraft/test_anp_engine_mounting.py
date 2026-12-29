#  Copyright (c) 2026. Jose Manuel Requena Plens
"""The engine mounting of an ANP aircraft: read as the table says it, or refused.

The lateral directivity identifier picks the installation term of ECAC Doc 29
Vol. 2, Eq. 4-15. Any label the reader did not know was taken for ``"wing"``
without a word, "Fuselage-mounted" among them, which is how G2 of the same
volume (folio G-3) writes it.
"""

from __future__ import annotations

from importlib.resources import files
from typing import TYPE_CHECKING, Literal

import numpy as np
import pytest

from phonometry import aircraft

if TYPE_CHECKING:
    from pathlib import Path

_COLUMN = "Lateral Directivity Identifier"


def _export(root: Path, *, label: str | None = None, heading: str = _COLUMN) -> Path:
    """The bundled tables, with *label* in the first aircraft row, the 1900D."""
    source = files("phonometry.aircraft.data.anp")
    for name in (
        "NPD_data.csv",
        "Default_fixed_point_profiles.csv",
        "Spectral_classes.csv",
    ):
        (root / name).write_text((source / name).read_text("utf-8"), encoding="utf-8")
    lines = (source / "Aircraft.csv").read_text("utf-8").splitlines()
    assert lines[0].endswith(f";{_COLUMN}")
    assert lines[1].startswith("1900D;")
    lines[0] = lines[0].replace(_COLUMN, heading)
    if label is not None:
        lines[1] = lines[1].rsplit(";", 1)[0] + f";{label}"
    (root / "Aircraft.csv").write_text("\n".join(lines), encoding="utf-8")
    return root


@pytest.mark.parametrize(
    ("label", "mounting"),
    [
        ("Wing", "wing"),
        ("Fuselage", "fuselage"),
        ("Prop", "propeller"),
        ("Fuselage-mounted", "fuselage"),
        ("Wing-mounted", "wing"),
        (" FUSELAGE ", "fuselage"),
    ],
)
def test_the_labels_of_doc_29_and_of_its_table_are_read(
    label: str, mounting: str, tmp_path: Path
) -> None:
    database = aircraft.load_anp_database(_export(tmp_path, label=label))
    assert database.aircraft("1900D").mounting == mounting


@pytest.mark.parametrize("label", ["Fuselaje", "Tail", "Winglet", ""])
def test_a_label_that_names_no_mounting_is_refused_with_its_place(
    label: str, tmp_path: Path
) -> None:
    root = _export(tmp_path, label=label)
    with pytest.raises(
        ValueError,
        match=rf"^ANP table 'Aircraft\.csv', line 2, column '{_COLUMN}': '{label}', "
        r"and the engine mounting must be given as 'Wing', 'Fuselage' or 'Prop'",
    ):
        aircraft.load_anp_database(root)


def test_a_table_without_the_column_keeps_its_curves_and_no_mounting(
    tmp_path: Path,
) -> None:
    """The aircraft table EASA publishes as version 9 heads the column "Wing"."""
    database = aircraft.load_anp_database(_export(tmp_path, heading="Wing"))
    curves = database.npd_curves("1900D", "departure")
    assert curves.level(2000.0, 300.0) > 0.0
    with pytest.raises(
        ValueError, match=rf"column '{_COLUMN}': the table has no such column"
    ):
        database.aircraft("1900D")


@pytest.mark.parametrize("operation", ["departure", "arrival"])
def test_curves_for_another_air_need_no_mounting(
    operation: Literal["departure", "arrival"], tmp_path: Path
) -> None:
    """Doc 29 Vol. 2 Appendix D reads the NPD curves and the spectral class only.

    The 737-300 has another class for each operation, 102 to depart and 202 to
    arrive (rows of the bundled aircraft table).
    """
    database = aircraft.load_anp_database(_export(tmp_path, heading="Wing"))
    revised = database.revised_npd_curves(
        "737300", operation, temperature_c=20.0, relative_humidity_percent=50.0
    )
    classes = {"departure": 102, "arrival": 202}
    expected = aircraft.revise_npd_curves(
        database.npd_curves("737300", operation),
        database.spectral_class(classes[operation]),
        temperature_c=20.0,
        relative_humidity_percent=50.0,
    )
    np.testing.assert_array_equal(revised.revised.levels, expected.revised.levels)
