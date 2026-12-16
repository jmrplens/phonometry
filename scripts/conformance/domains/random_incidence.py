#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Random-incidence and diffuse-field sensitivity of a sound level meter.

IEC 61183:1994 prints no worked calibration, but Annex A prints the numbers
its free-field method is built from: the adjustment factors of Formulas (A.1)
and (A.2) for 10° steps in two planes (Table A.1), the size of the largest
element that division leaves (A.1.7), and the directions of a division of the
sphere into 38 elements of equal area (note to A.1.8). Annex B prints the
directivity factor and the diffuse-to-pressure difference of the reference
microphone the diffuse-field routes of Formulas (10) and (11) default to
(Table B.1). The rows below reproduce each of those from the library, and add
the invariant every weighting of the sphere has to keep: its factors sum to
one, so an omnidirectional instrument has a directivity factor of one.

Oracle: BS EN 61183:1995, the English text of EN 61183:1994, which is
IEC 1183:1994 unchanged: A.1.6 on printed folio 8 (PDF page 12), A.1.7 on
folio 9 (PDF page 13), Table A.1 and the note to A.1.8 on folio 10 (PDF page
14), Table B.1 on folio 14 (PDF page 18).

One printed defect sits in this oracle and is recorded in ``docs/ERRATA.md``:
the note to A.1.8 lists 77.9° and 282.1° where the symmetry of its own list,
and the equal-area construction, give 77.8° and 282.2°. The row on that list
checks the other 18 and names the two.
"""

from __future__ import annotations

import numpy as np
import reference_data as ref

from phonometry import metrology

from ..registry import (
    LEVEL_SCALE,
    Basis,
    Outcome,
    cell_print,
    count,
    exact,
    numeric,
    register,
)

_IEC61183 = "Random-incidence and diffuse-field sensitivity (IEC 61183)"

_STEP = ref.IEC61183_TABLE_A1_STEP_DEG


def _printed_factor_by_angle() -> dict[int, float]:
    return {angle: k for angles, k in ref.IEC61183_TABLE_A1 for angle in angles}


@register(
    _IEC61183,
    "IEC 61183:1994 Formulas (A.1), (A.2), Table A.1",
    "Adjustment factors K(phi) of all 36 angles, 10° steps in two planes",
    basis=Basis.WORST_OF_CELLS,
)
def _chk_table_a1() -> Outcome:
    """Every angle of a plane within half a unit of the five decimals printed.

    Table A.1 prints ten values, one for each group of angles that lie on the
    same ring; the row checks the factor of each of the 36 angles against the
    value of its group, from 0.00095 at the poles to 0.02179 at 90°.
    """
    factors = metrology.adjustment_factors(_STEP)
    printed = _printed_factor_by_angle()
    worst = max(
        abs(float(factors[round(angle / _STEP)]) - value)
        for angle, value in printed.items()
    )
    return numeric(
        0.0,
        worst,
        5e-6,
        places=7,
        expected_label=(
            f"{len(printed)} angles, each within half a unit of the fifth "
            "decimal printed"
        ),
        cells=len(printed),
        printed=cell_print(printed),
    )


@register(
    _IEC61183,
    "IEC 61183:1994 A.6 NOTE 2, Table A.1",
    "Four planes at 45° take half the factors of Table A.1",
    basis=Basis.WORST_OF_CELLS,
)
def _chk_four_planes() -> Outcome:
    """Twice each four-plane factor within half a unit of what Table A.1 prints."""
    factors = metrology.adjustment_factors(_STEP, n_planes=4)
    printed = _printed_factor_by_angle()
    worst = max(
        abs(2.0 * float(factors[round(angle / _STEP)]) - value)
        for angle, value in printed.items()
    )
    return numeric(
        0.0,
        worst,
        5e-6,
        places=7,
        expected_label=(
            f"{len(printed)} angles, twice each factor within half a unit of the "
            "fifth decimal printed"
        ),
        cells=len(printed),
        printed=cell_print(printed),
    )


@register(
    _IEC61183,
    "IEC 61183:1994 A.1.7",
    "Largest of the 70 elements of 10° steps in two planes, about 2.2 % of the sphere",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_largest_element() -> Outcome:
    """The element at 90°, K(90°) = 2.179 %, and below the 3 % of A.1.6."""
    largest = 100.0 * metrology.largest_element_fraction(_STEP)
    return numeric(ref.IEC61183_A17_LARGEST_PERCENT, largest, 0.05, unit="%", places=3)


@register(
    _IEC61183,
    "IEC 61183:1994 Formula (A.3), Table A.1",
    "The 72 factors of two planes sum to one with the poles in both sums",
    basis=Basis.CLOSED_FORM,
)
def _chk_factor_sum() -> Outcome:
    """Each plane's pole factor covers half its cap, so both enter.

    Counted once, as a reading of the paragraph under (A.3) would have it,
    the sum is 0.998097: an omnidirectional instrument's 10 lg gamma comes out
    0.008 dB high, and a directional one's by more.
    """
    total = 2.0 * float(np.sum(metrology.adjustment_factors(_STEP)))
    return exact(1.0, total, places=6)


@register(
    _IEC61183,
    "IEC 61183:1994 Formulas (A.3), (1)",
    "An omnidirectional instrument has 10 lg gamma = 0 dB, so G_RI = G_F",
    basis=Basis.CLOSED_FORM,
)
def _chk_omnidirectional() -> Outcome:
    """72 equal readings at 10° steps in two planes."""
    result = metrology.directivity_factor(np.full((2, 36), 94.0))
    return exact(0.0, result.directivity_index, scale=LEVEL_SCALE, unit="dB", places=6)


@register(
    _IEC61183,
    "IEC 61183:1994 note to A.1.8",
    "Directions of the 38 equal-area elements, to the 0.1° printed",
    basis=Basis.WORST_OF_CELLS,
)
def _chk_equal_area_angles() -> Outcome:
    """The 20 printed angles of the horizontal plane, less the two errata.

    Each direction halves its element's area in polar angle. The note prints
    77.9° and 282.1°, which break the list's symmetry about 90°; the
    construction gives 77.85° and 282.15° (``docs/ERRATA.md``).
    """
    horizontal = metrology.equal_area_incidence_angles().horizontal_deg
    printed = ref.IEC61183_EQUAL_AREA_HORIZONTAL_DEG
    errata = ref.IEC61183_EQUAL_AREA_ERRATA_DEG
    checked = [
        (float(computed), value)
        for computed, value in zip(horizontal, printed, strict=True)
        if value not in errata
    ]
    worst = max(abs(computed - value) for computed, value in checked)
    return numeric(
        0.0,
        worst,
        0.05,
        unit="deg",
        places=4,
        expected_label=(
            f"{len(checked)} printed angles other than 77.9° and 282.1°, each "
            "within half a unit of the 0.1° printed"
        ),
        cells=len(checked),
        printed=cell_print([value for _, value in checked]),
    )


@register(
    _IEC61183,
    "IEC 61183:1994 note to A.1.8, Formula (A.5)",
    "Each of the 38 equal-area elements is 2.6 % of the sphere",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_equal_area_element() -> Outcome:
    """The weight of every reading of Formula (A.5), 1/38."""
    result = metrology.equal_area_directivity_factor(
        np.full(20, 90.0), np.full(18, 90.0)
    )
    return numeric(
        ref.IEC61183_EQUAL_AREA_ELEMENT_PERCENT,
        100.0 * result.largest_element_fraction,
        0.05,
        unit="%",
        places=3,
    )


@register(
    _IEC61183,
    "IEC 61183:1994 Formulas (10), (11), Table B.1",
    "Reference corrections of an LS2aP/LS2F microphone, 25 Hz to 20 kHz",
    basis=Basis.RECORD,
)
def _chk_table_b1_defaults() -> Outcome:
    """What the diffuse-field routes take from Table B.1 when not told.

    Formula (10) subtracts 10 lg gamma_ref and Formula (11) adds Delta_DP; with
    every other term zero, the diffuse-field level is the table's own cell.
    The table prints 15 rows of two cells. The row printed "25 to 800" covers
    16 preferred frequencies, and its cell counts as reproduced only when the
    library returns it at every one of them.
    """
    frequencies = np.array(sorted(metrology.IEC61183_TABLE_B1))
    zero = np.zeros(frequencies.size)
    free_field = -metrology.diffuse_field_sensitivity(
        frequencies=frequencies,
        indicated_level=zero,
        reference_indicated_level=zero,
        reference_free_field_level=0.0,
    ).diffuse_field_level
    pressure = metrology.diffuse_field_sensitivity(
        frequencies=frequencies,
        indicated_level=zero,
        reference_indicated_level=zero,
        reference_pressure_level=0.0,
    ).diffuse_field_level
    matching = 0
    for (
        _label,
        lowest,
        highest,
        index,
        difference,
    ) in ref.IEC61183_TABLE_B1_PRINTED:
        covered = (frequencies >= lowest) & (frequencies <= highest)
        for column, printed in ((free_field, index), (pressure, difference)):
            matching += bool(
                np.any(covered)
                and np.allclose(column[covered], printed, rtol=0.0, atol=1e-12)
            )
    printed_cells = 2 * len(ref.IEC61183_TABLE_B1_PRINTED)
    return count(matching, printed_cells, subject="printed cells of Table B.1")
