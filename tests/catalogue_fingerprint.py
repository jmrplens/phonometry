#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Every published catalogue, dumped cell by cell, and what changed it since.

The catalogues are data the library stands behind, and the gates that watch
them each see part of it: the provenance gate reads the citations, the page
generator's ``--check`` reads the numbers as the site prints them. Neither
sees the last digit of a float, and a change to how a row is built (a
conversion done in a different order, a hedge moved from one field to
another) moves exactly that and nothing a reader of the page would spot.

So the whole of every ``PUBLISHED_*`` mapping was dumped once, every float by
its ``repr``, into ``tests/data/published_catalogues/baseline.json``, before
the row shape was reworked. That file is never regenerated. Each change that
is meant to move a published cell is written here instead, as a step that
takes the baseline forward, and ``tests/test_published_catalogue_fingerprint.py``
asserts that the baseline carried through every step is exactly what the
library builds today. A cell that moves without a step fails; a step that
claims a change the library did not make fails too.
"""

from __future__ import annotations

import dataclasses
import importlib
import json
import pathlib
import pkgutil
import re
from collections.abc import Callable, Mapping
from types import MappingProxyType
from typing import Any, cast

#: Where the dump taken before the row shape was reworked is kept.
BASELINE = (
    pathlib.Path(__file__).resolve().parent
    / "data"
    / "published_catalogues"
    / "baseline.json"
)

#: What a dumped value is made of: what JSON has, and nothing else.
type Json = None | bool | int | float | str | list[Json] | dict[str, Json]

#: One row as it is dumped: field name to its canonical value.
Row = dict[str, Any]

#: A change to the published cells, as a step that takes a dump forward.
Change = Callable[[Mapping[str, Mapping[str, Row]]], dict[str, dict[str, Row]]]


def _is_empty(value: object) -> bool:
    """Whether a field holds nothing, so that the dump can leave it out.

    A field that holds nothing on every row is a column no row fills, and
    leaving it out keeps a new field with an empty default from moving every
    row of every table.
    """
    if value is None or value == "":
        return True
    if isinstance(value, (Mapping, tuple, list, frozenset, set)):
        return len(value) == 0
    return False


def canonical(value: object) -> Json:
    """*value* as JSON can hold it, exactly.

    A float stays a float: ``json`` writes one with ``repr``, which reads back
    as the same double, so the dump keeps every digit. A set is sorted, a
    tuple is a list, a mapping is keyed by text, and a dataclass is its
    fields, minus the ones that hold nothing.

    :param value: A field of a catalogue row, or a row.
    :return: The same content, built only of what JSON has.
    :raises TypeError: for a value no catalogue row should hold.
    """
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, (frozenset, set)):
        return sorted(value)
    if isinstance(value, (tuple, list)):
        return [canonical(item) for item in value]
    if isinstance(value, Mapping):
        return {str(key): canonical(item) for key, item in value.items()}
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {
            field.name: canonical(getattr(value, field.name))
            for field in dataclasses.fields(value)
            if not _is_empty(getattr(value, field.name))
        }
    msg = f"a catalogue row should not hold a {type(value).__name__}"
    raise TypeError(msg)


def published_mappings() -> dict[str, Mapping[str, object]]:
    """Every ``PUBLISHED_*`` mapping the public packages export, by name.

    Found rather than listed, so that a new catalogue lands in the dump the
    day it is published rather than the day someone remembers to add it here.
    """
    import phonometry

    found: dict[str, Mapping[str, object]] = {}
    for module in pkgutil.iter_modules(phonometry.__path__):
        if module.name.startswith("_") or not module.ispkg:
            continue
        package = importlib.import_module(f"phonometry.{module.name}")
        for name in getattr(package, "__all__", ()):
            value = getattr(package, name)
            if name.startswith("PUBLISHED_") and isinstance(value, Mapping):
                found[name] = value
    return dict(sorted(found.items()))


def dump() -> dict[str, dict[str, Row]]:
    """Every published row as it is built now, through a JSON round trip.

    The round trip is what makes the dump comparable with the baseline read
    from disk: both sides are then made of the same types.
    """
    live = {
        name: {key: canonical(row) for key, row in mapping.items()}
        for name, mapping in published_mappings().items()
    }
    return cast(
        "dict[str, dict[str, Row]]", json.loads(json.dumps(live, ensure_ascii=False))
    )


def render(catalogues: Mapping[str, Mapping[str, Row]]) -> str:
    """The dump as text, one row per line so that a change is one line."""
    lines = ["{"]
    names = list(catalogues)
    for index, name in enumerate(names):
        lines.append(f"{json.dumps(name)}: {{")
        rows = list(catalogues[name].items())
        for position, (key, row) in enumerate(rows):
            comma = "," if position < len(rows) - 1 else ""
            body = json.dumps(row, ensure_ascii=False, sort_keys=True)
            lines.append(f"{json.dumps(key, ensure_ascii=False)}: {body}{comma}")
        lines.append("}," if index < len(names) - 1 else "}")
    lines.append("}")
    return "\n".join(lines) + "\n"


def baseline() -> dict[str, dict[str, Row]]:
    """The dump taken before the row shape was reworked."""
    return cast(
        "dict[str, dict[str, Row]]", json.loads(BASELINE.read_text(encoding="utf-8"))
    )


# ---------------------------------------------------------------------------
# The changes, in the order they were made. Each one takes a dump forward.
# ---------------------------------------------------------------------------

#: How the page's own figure was written into the hand-written ``derived`` of
#: the rows that only converted it, and the unit it was printed in. The
#: ``degrees F`` and ``psi`` wordings are Ver and Beranek Table 14.1's; the
#: two ``sabins`` wordings are what ``_metric`` wrote for Long Table 7.1.
_CONVERSION_WORDINGS = (
    (
        re.compile(
            r"^(?P<figure>\S+) degrees F as the page prints it, by \(5/9\)\(F - 32\)$"
        ),
        "°F",
    ),
    (
        re.compile(
            r"^(?P<figure>\S+) psi as the page prints it, "
            r"by the exact 6894\.757293 Pa/psi$"
        ),
        "psi",
    ),
    (
        re.compile(
            r"^from the (?P<figure>\S+) sabins per 1000 cubic feet the page prints, "
        ),
        "sabins per 1000 ft3",
    ),
    (re.compile(r"^from the (?P<figure>\S+) sabins the page prints, "), "sabins"),
)

#: The rows whose hand-written ``derived`` said the page leaves the cell blank
#: and carries it from another row, by mapping.
CARRIED_ROWS = {
    "PUBLISHED_FLOW_RESISTANCE": (
        "ver-beranek-2006-table-8-7/sintered_fm_127",
        "ver-beranek-2006-table-8-7/sintered_fm_185",
        "ver-beranek-2006-table-8-7/sintered_347_10_20_ac3a_a",
        "ver-beranek-2006-table-8-7/sintered_347_10_30_ac3a_a",
        "ver-beranek-2006-table-8-7/sintered_fm_802",
        "ver-beranek-2006-table-8-7/sintered_fm_126",
        "ver-beranek-2006-table-8-7/sintered_fm_190",
        "ver-beranek-2006-table-8-7/sintered_347_50_30_ac3a_a",
    ),
    "PUBLISHED_DUCT_TRANSMISSION_LOSS": (
        "ashrae-2019-tables-29-to-34/t30_spiral_wound_610_gage_24_lined",
        "ashrae-2019-tables-29-to-34/t30_spiral_wound_610_gage_16",
    ),
    "PUBLISHED_IMPACT_INSULATION": (
        "harris-1995-tables-32-1-to-32-8/29",
        "harris-1995-tables-32-1-to-32-8/32",
        "harris-1995-tables-32-1-to-32-8/34B",
    ),
}


#: The row notes that said what the old hedges said, as the sentence each
#: had and the sentence it has now. ``None`` for a note the row did not have:
#: the musician of Long Table 7.1 prints its figures with no unit, which the
#: sabins recorded in ``converted`` would otherwise claim it prints.
NOTE_CHANGES: dict[tuple[str, str], tuple[str | None, str]] = {
    **{
        ("PUBLISHED_DUCT_TRANSMISSION_LOSS", key): (
            "The diameter cell is blank on the page, so the 610 mm this row "
            "carries was not read from it and is held as a derivation rather "
            "than as a printed number.",
            "The diameter cell is blank on the page, and the 610 mm this row "
            "serves is carried down from the row of its block that prints it "
            "rather than read from this row.",
        )
        for key in CARRIED_ROWS["PUBLISHED_DUCT_TRANSMISSION_LOSS"]
    },
    (
        "PUBLISHED_ABSORPTION_AREAS",
        "long-2014-table-7-1/musician_per_person_with_instrument",
    ): (
        None,
        "The page prints these six figures with no unit. They are held as "
        "sabins, square feet of absorption per person: the row is priced per "
        "person in a table set in inches and pounds, its figures run from 4.0 "
        "to 15.0 where no coefficient of the table passes 1.33, and the row "
        "below it names its sabins.",
    ),
}


def _renoted(name: str, key: str, row: Row) -> None:
    """Rewrite the note of *row* as :data:`NOTE_CHANGES` lists, in place.

    :raises ValueError: when the sentence the change replaces is not in the
        note, so that a step can never claim a rewrite it did not make.
    """
    change = NOTE_CHANGES.get((name, key))
    if change is None:
        return
    before, after = change
    note = row.get("note", "")
    if before is None:
        if note:
            msg = f"{name}[{key!r}] already has a note"
            raise ValueError(msg)
        row["note"] = after
        return
    if before not in note:
        msg = f"{name}[{key!r}]: the note does not say {before!r}"
        raise ValueError(msg)
    row["note"] = note.replace(before, after)


def _one_row_shape(name: str, key: str, row: Row) -> Row:
    """One row taken through the change that gave every row one shape.

    Three things moved, and nothing else may:

    * ``estimated``, a set the solids and the orthotropic woods each kept,
      became an entry of ``basis`` per field, with the value
      ``"estimated"``;
    * a hand-written ``derived`` that recorded a unit conversion became
      ``converted``, the page's figure and its unit, and one that recorded a
      value the page gives by reference to another row became ``carried``,
      word for word. ``derived`` keeps only what the library computes;
    * the notes of :data:`NOTE_CHANGES` stopped saying what the old hedge
      said, or started saying what the new one could not.
    """
    row = dict(row)
    _renoted(name, key, row)
    estimated = row.pop("estimated", [])
    if estimated:
        row["basis"] = dict.fromkeys(estimated, "estimated")
    derived = dict(row.pop("derived", {}))
    converted: dict[str, list[str]] = {}
    carried: dict[str, str] = {}
    for field, wording in list(derived.items()):
        if key in CARRIED_ROWS.get(name, ()):
            carried[field] = derived.pop(field)
            continue
        for pattern, unit in _CONVERSION_WORDINGS:
            match = pattern.match(wording)
            if match:
                converted[field] = [match["figure"], unit]
                del derived[field]
                break
    for hedge, entries in (
        ("derived", derived),
        ("converted", converted),
        ("carried", carried),
    ):
        if entries:
            row[hedge] = entries
    return row


def one_row_shape(
    catalogues: Mapping[str, Mapping[str, Row]],
) -> dict[str, dict[str, Row]]:
    """The whole dump taken through :func:`_one_row_shape`."""
    return {
        name: {key: _one_row_shape(name, key, row) for key, row in rows.items()}
        for name, rows in catalogues.items()
    }


#: The packaged table the resilient layers are read from since they became
#: catalogue rows. Before, they were written out in the module and keyed by
#: the row half alone.
RESILIENT_LAYER_TABLE = "hopkins-2007-table-a3"


#: The density cells Table A3 prints blank, with the row of their block that
#: prints the figure. The rows held the figure before as if each printed it.
RESILIENT_LAYER_CARRIED: dict[str, str] = {
    "mineral_wool_glass_36_25": (
        "carried down the blank cell of Table A3 from the 13 mm glass-wool row "
        "above it, which prints 36 kg/m3 once for the two rows of its block"
    ),
    "mineral_wool_glass_75_40": (
        "carried down the blank cell of Table A3 from the 25 mm glass-wool row "
        "above it, which prints 75 kg/m3 once for the two rows of its block"
    ),
    "rebond_foam_64_15": (
        "carried up the blank cell of Table A3 from the 20 mm rebond-foam row "
        "below it, which prints 64 kg/m3 once, level with the middle of the "
        "three rows of its block"
    ),
    "rebond_foam_64_25": (
        "carried down the blank cell of Table A3 from the 20 mm rebond-foam row "
        "above it, which prints 64 kg/m3 once, level with the middle of the "
        "three rows of its block"
    ),
}


def _resilient_layer_row(key: str, row: Row) -> Row:
    """One resilient layer taken through the change that made it a catalogue row."""
    row = dict(row)
    row["table"] = RESILIENT_LAYER_TABLE
    credit = row.pop("attributed_to", "")
    if credit:
        row["attributed_to"] = {"row": credit}
    if key in RESILIENT_LAYER_CARRIED:
        row["carried"] = {"density_kg_m3": RESILIENT_LAYER_CARRIED[key]}
    return row


def resilient_layer_row(
    catalogues: Mapping[str, Mapping[str, Row]],
) -> dict[str, dict[str, Row]]:
    """The dump taken through the change that made the resilient layers rows.

    Hopkins Table A3 moved out of the module into a packaged data file and
    its fifteen rows became catalogue rows like every other. Four things
    moved, and nothing else may:

    * the key gained the table half every catalogue key has,
      ``"hopkins-2007-table-a3/<row>"``, in the same order;
    * ``table`` names that table;
    * ``attributed_to``, a string on the four rebond foams, became the mapping
      every other row holds, the credit covering the whole row;
    * the four rows whose density cell the page prints blank, under or over
      the row of their block that prints it, gained a ``carried`` entry for
      ``density_kg_m3`` naming that row (:data:`RESILIENT_LAYER_CARRIED`).
      The density itself did not change.

    Every quantity became optional and none changed. The stiffness stays in
    ``dynamic_stiffness_n_m3``: the heading of Table A3 prints ``s'``, which
    the book defines as the stiffness of the installed layer, so the apparent
    ``s't`` field the rows gained stays empty and the dump leaves it out.
    """
    out = {name: dict(rows) for name, rows in catalogues.items()}
    out["PUBLISHED_RESILIENT_LAYERS"] = {
        f"{RESILIENT_LAYER_TABLE}/{key}": _resilient_layer_row(key, row)
        for key, row in catalogues["PUBLISHED_RESILIENT_LAYERS"].items()
    }
    return out


#: The six ground surfaces whose porosity Cox Table 6.7 prints in per cent,
#: in a column that prints a fraction on every other row and states no unit,
#: with the figure each prints there.
GROUND_POROSITY_IN_PER_CENT: Mapping[str, str] = {
    "cox-2017-table-6-7/mineral_layer_beneath_mixed_deciduous_forest": "36.5",
    "cox-2017-table-6-7/humus_on_pine_forest_floor": "58.1",
    "cox-2017-table-6-7/pine_forest_litter": "38.9",
    "cox-2017-table-6-7/grass_root_layer_in_loamy_sand": "48 ± 4",
    "cox-2017-table-6-7/loamy_sand": "37.5",
    "cox-2017-table-6-7/bare_sandy_plain": "26.9",
}

#: The sentence each of those six notes had, and the one it has now.
GROUND_POROSITY_NOTE = (
    "on the page it is plainly a percentage, but it is transcribed exactly as printed.",
    "on the page it is plainly a percentage, but the page does not say so, and "
    "the cell is held as misprinted (docs/ERRATA.md).",
)


def ground_porosity_misprint(figure: str) -> str:
    """What ``misprinted['porosity']`` says on one of the six rows."""
    return (
        f"the page prints “{figure}” in its Porosity column, which states no unit "
        "and prints a fraction on every other row, and a porosity is the open "
        "fraction of a volume, so it cannot pass 1. The figure reads as a per "
        "cent, but the page does not say so, and this library does not convert "
        "a unit the page does not print. The defect is registered in "
        "docs/ERRATA.md under “Cox & D'Antonio, Acoustic Absorbers and Diffusers "
        "3e (2017), Table 6.7”."
    )


def _porosity_misprinted(name: str, key: str, row: Row) -> Row:
    """One of the six ground surfaces with its porosity held as misprinted.

    :raises ValueError: when the row holds no porosity to empty, or its note
        does not say the sentence the step rewrites.
    """
    row = dict(row)
    if "porosity" not in row:
        msg = f"{name}[{key!r}] holds no porosity to empty"
        raise ValueError(msg)
    del row["porosity"]
    uncertainty = {
        field: spread
        for field, spread in row.get("uncertainty", {}).items()
        if field != "porosity"
    }
    if uncertainty:
        row["uncertainty"] = uncertainty
    else:
        row.pop("uncertainty", None)
    row["misprinted"] = {
        **row.get("misprinted", {}),
        "porosity": ground_porosity_misprint(GROUND_POROSITY_IN_PER_CENT[key]),
    }
    before, after = GROUND_POROSITY_NOTE
    if before not in row.get("note", ""):
        msg = f"{name}[{key!r}]: the note does not say {before!r}"
        raise ValueError(msg)
    row["note"] = row["note"].replace(before, after)
    return row


def row_contract(
    catalogues: Mapping[str, Mapping[str, Row]],
) -> dict[str, dict[str, Row]]:
    """The dump taken through the change that made every row check itself.

    Every row is now held, when it is built, to the contract
    ``CatalogueRow.__post_init__`` describes, and every packaged row but six
    already met it. Those six are ground surfaces of Cox Table 6.7 whose
    porosity the page prints in per cent (26.9 to 58.1) in a column of
    fractions that states no unit, and a porosity above 1 is refused. One
    thing moved for them, and nothing else may:

    * ``porosity`` was emptied, the ``48 ± 4`` of the grass root layer took
      its uncertainty with it, and ``misprinted['porosity']`` quotes the
      figure the page prints; the six notes say the cell is held as
      misprinted.
    """
    out = {name: dict(rows) for name, rows in catalogues.items()}
    name = "PUBLISHED_GROUND"
    ground = dict(out[name])
    for key in GROUND_POROSITY_IN_PER_CENT:
        ground[key] = _porosity_misprinted(name, key, ground[key])
    out[name] = ground
    return out


#: The four areas of Long Table 7.1 whose last digit moved when the page's
#: sabins began to be converted on their printed digits with the exact factor
#: of the foot and rounded once, rather than multiplied as floats, keyed by
#: row and field, with the value each held and the value it holds.
EXACT_CONVERSION: Mapping[tuple[str, str], tuple[float, float]] = {
    (
        "long-2014-table-7-1/musician_per_person_with_instrument",
        "absorption_area_500_m2",
    ): (1.0683849600000002, 1.06838496),
    (
        "long-2014-table-7-1/musician_per_person_with_instrument",
        "absorption_area_2000_m2",
    ): (1.3935456000000002, 1.3935456),
    (
        "long-2014-table-7-1/musician_per_person_with_instrument",
        "absorption_area_4000_m2",
    ): (1.1148364800000001, 1.11483648),
    (
        "long-2014-table-7-1/air_sabins_per_1000_cubic_feet_at_50percent_rh",
        "absorption_area_2000_m2",
    ): (0.007545931758530183, 0.007545931758530184),
}


def exact_unit_conversion(
    catalogues: Mapping[str, Mapping[str, Row]],
) -> dict[str, dict[str, Row]]:
    """The dump taken through the change that converts a figure exactly.

    The areas Long Table 7.1 prints in sabins are taken to square metres on
    the page's digits, times the exact factor of the 1959 foot, and rounded
    to a float once; before, the figure and the factor were each a float and
    their product was rounded a third time. One thing moved, and nothing
    else may:

    * the four cells of :data:`EXACT_CONVERSION` moved in their last digit,
      each to the float nearest the exact product. The other five converted
      cells of the two rows came out the same either way.

    :raises ValueError: when a cell does not hold the value the step says it
        replaces.
    """
    out = {name: dict(rows) for name, rows in catalogues.items()}
    name = "PUBLISHED_ABSORPTION_AREAS"
    areas = dict(out[name])
    for (key, field), (before, after) in EXACT_CONVERSION.items():
        row = dict(areas[key])
        if repr(row.get(field)) != repr(before):
            msg = f"{name}[{key!r}].{field} holds {row.get(field)!r}, not {before!r}"
            raise ValueError(msg)
        row[field] = after
        areas[key] = row
    out[name] = areas
    return out


#: The rows of Hopkins Table A2 whose Poisson ratio the page marks as an
#: estimate and from whose cells this library derives the moduli and speeds.
MIXED_BASIS_ROWS: tuple[str, ...] = tuple(
    f"hopkins-2007-table-a2/{row}"
    for row in (
        "calcium_silicate_block",
        "chipboard",
        "clinker_concrete_block_1030",
        "clinker_concrete_block_1720",
        "clinker_concrete_slab",
        "concrete_cast_in_situ",
        "dense_aggregate_block",
        "expanded_clay_block",
        "lightweight_aggregate_block",
        "mdf",
        "osb",
        "perspex",
        "plaster_gypsum",
        "plasterboard_natural_gypsum",
        "plasterboard_flue_gas_gypsum",
        "plasterboard_glass_fibre",
        "plywood_birch",
        "sand_cement_screed",
        "timber_softwood",
    )
)

#: What every derived text of those rows gained: the printed cells it rests
#: on, and the basis the source gives each.
MIXED_BASIS_CLAUSE = (
    "; it rests on poisson_ratio (estimated) and on "
    "plate_longitudinal_speed_m_s and density_kg_m3, whose basis the source "
    "does not state"
)


def derived_names_bases(
    catalogues: Mapping[str, Mapping[str, Row]],
) -> dict[str, dict[str, Row]]:
    """The dump taken through the change that names the bases a value mixes.

    A value this library derives rests on the printed cells it is worked
    out from, followed back through the ones it derived first, and when the
    source does not give all of them one basis, ``derived`` now says which
    it gives each. In the published catalogues that happens in one place:
    Hopkins marks the Poisson ratio of twenty-one rows of Table A2 as an
    estimate, and on the nineteen of them that print a single density every
    modulus and speed derived rests on it, beside a plate speed and a density
    whose basis the page does not state. Aircrete and brick print their
    density as a range, so nothing is derived on them.
    One thing moved, and nothing else may:

    * every ``derived`` text of the rows of :data:`MIXED_BASIS_ROWS` gained
      :data:`MIXED_BASIS_CLAUSE`. No value moved.

    :raises ValueError: when one of those rows derives nothing, so that the
        step can never claim a rewrite it did not make.
    """
    out = {name: dict(rows) for name, rows in catalogues.items()}
    name = "PUBLISHED_SOLIDS"
    solids = dict(out[name])
    for key in MIXED_BASIS_ROWS:
        row = dict(solids[key])
        if not row.get("derived"):
            msg = f"{name}[{key!r}] derives nothing"
            raise ValueError(msg)
        row["derived"] = {
            field: f"{text}{MIXED_BASIS_CLAUSE}"
            for field, text in row["derived"].items()
        }
        solids[key] = row
    out[name] = solids
    return out


#: The same clause with the cells it rests on named in words, as the rest of
#: each text names them, rather than by their field names.
WORDED_BASIS_CLAUSE = (
    "; it rests on the Poisson ratio (estimated) and on the plate speed and "
    "the density, whose basis the source does not state"
)


def bases_in_words(
    catalogues: Mapping[str, Mapping[str, Row]],
) -> dict[str, dict[str, Row]]:
    """The dump taken through the change that names those cells in words.

    The clause :func:`derived_names_bases` added named the printed cells by
    their field names, ``poisson_ratio``, ``plate_longitudinal_speed_m_s``
    and ``density_kg_m3``, in a text whose first half already said "the
    Poisson ratio", "the plate speed" and "the density", and the published
    catalogues page showed them to readers as they were. One thing moved,
    and nothing else may:

    * every ``derived`` text of the rows of :data:`MIXED_BASIS_ROWS` ends in
      :data:`WORDED_BASIS_CLAUSE` where it ended in
      :data:`MIXED_BASIS_CLAUSE`. No value moved.

    :raises ValueError: when one of those texts does not end in the old
        clause, so that the step can never claim a rewrite it did not make.
    """
    out = {name: dict(rows) for name, rows in catalogues.items()}
    name = "PUBLISHED_SOLIDS"
    solids = dict(out[name])
    for key in MIXED_BASIS_ROWS:
        row = dict(solids[key])
        worded = {}
        for field, text in row["derived"].items():
            if not text.endswith(MIXED_BASIS_CLAUSE):
                msg = f"{name}[{key!r}].derived[{field!r}] does not name the bases"
                raise ValueError(msg)
            worded[field] = text.removesuffix(MIXED_BASIS_CLAUSE) + WORDED_BASIS_CLAUSE
        row["derived"] = worded
        solids[key] = row
    out[name] = solids
    return out


#: The note of Cox Table 6.5's aerogel row, which told the reader how the row
#: is written down in the library's field names, and the one it has now.
AEROGEL_NOTE = (
    'Page superscript: 19. Cell printed ">0.75". The schema has bounded_above for "< x" cells only; by analogy this row uses ranges with the printed value as the low end and the physical ceiling of porosity (1.0, NOT a printed number) as the high end, flagged with bounded_below.',
    'Page superscript: 19. The page prints the porosity as ">0.75", so it is held as the interval from 0.75 to 1, the most a porosity can be, with 0.75 the bound the page gives; the 1 is not a printed figure.',
)


def aerogel_note_in_words(
    catalogues: Mapping[str, Mapping[str, Row]],
) -> dict[str, dict[str, Row]]:
    """The dump taken through the rewrite of the aerogel row's note.

    Its note explained the porosity it holds in terms of the schema,
    ``bounded_above``, ``ranges`` and ``bounded_below``, and the published
    catalogues page showed that to readers. One thing moved, and nothing
    else may:

    * the ``note`` of ``PUBLISHED_POROUS["cox-2017-table-6-5/aerogel"]`` is
      the second text of :data:`AEROGEL_NOTE` where it was the first.

    :raises ValueError: when the note is not the first text, so that the step
        can never claim a rewrite it did not make.
    """
    out = {name: dict(rows) for name, rows in catalogues.items()}
    name, key = "PUBLISHED_POROUS", "cox-2017-table-6-5/aerogel"
    row = dict(out[name][key])
    before, after = AEROGEL_NOTE
    if row.get("note") != before:
        msg = f"{name}[{key!r}]: the note is not the one the step rewrites"
        raise ValueError(msg)
    row["note"] = after
    out[name][key] = row
    return out


#: The scope each of Rossing's four tables of B/A credits its paper at: the
#: row for the three that print a Reference column beside every value, the
#: whole table for Table 8.2, whose caption names one paper for every cell.
NONLINEARITY_CREDIT_SCOPE: Mapping[str, str] = {
    "rossing-2014-table-8-1": "row",
    "rossing-2014-table-8-2": "table",
    "rossing-2014-table-8-3": "row",
    "rossing-2014-table-8-4": "row",
}


def nonlinearity_credits_by_scope(
    catalogues: Mapping[str, Mapping[str, Row]],
) -> dict[str, dict[str, Row]]:
    """The dump taken through the change that credits B/A at the page's scope.

    Every row of the four tables held its paper as the credit of its one
    value, ``attributed_to['b_over_a']``. The pages print it as the credit of
    a measurement: Tables 8.1, 8.3 and 8.4 in a Reference column, one paper
    per row, which covers the temperature and the year the row prints with
    the value, and Table 8.2 once in its caption, for the whole table. One
    thing moved, and nothing else may:

    * the ``attributed_to`` of every row of ``PUBLISHED_NONLINEARITY`` is
      keyed by the scope :data:`NONLINEARITY_CREDIT_SCOPE` gives its table
      where it was keyed by ``b_over_a``, with the same text. No value moved.

    :raises ValueError: when a row credits anything but its value, so that
        the step can never claim a move it did not make.
    """
    out = {name: dict(rows) for name, rows in catalogues.items()}
    name = "PUBLISHED_NONLINEARITY"
    rows = dict(out[name])
    for key, row in rows.items():
        credit = row.get("attributed_to", {})
        if list(credit) != ["b_over_a"]:
            msg = f"{name}[{key!r}] credits {sorted(credit)}, not b_over_a alone"
            raise ValueError(msg)
        scope = NONLINEARITY_CREDIT_SCOPE[row["table"]]
        rows[key] = {**row, "attributed_to": {scope: credit["b_over_a"]}}
    out[name] = rows
    return out


#: The rows of Cox Table 6.7 for the two sands printed at four water contents,
#: which the text beside the table ties to the two-parameter model of
#: Attenborough (Sect. 6.6.3, PDF page 272, printed p. 215) and no footnote
#: marks.
WET_SAND_ROWS = tuple(
    f"cox-2017-table-6-7/{sand}_water_{water}"
    for sand, waters in (
        ("coarse_sand_98um", (0, 11, 51, 95)),
        ("fine_sand_65um", (0, 15, 48, 95)),
    )
    for water in waters
)

#: The sentence each of their notes gained.
WET_SAND_SENTENCE = (
    " The text on folio 215 (PDF page 272) says Horoshenkov and Mohamed found"
    " the two-parameter model of Attenborough more suitable for these sands"
    " than one based on the Delany and Bazley formulations, and that these are"
    " the parameters of that model they deduced."
)


def wet_sands_fit_in_words(
    catalogues: Mapping[str, Mapping[str, Row]],
) -> dict[str, dict[str, Row]]:
    """The dump taken through the notes that name the fit of the wetted sands.

    No footnote marks the fit of the eight rows, and their notes said
    nothing of it, so a reader of the page could not tell that their
    resistivities are parameters of another model than the ones the outdoor
    functions take. One thing moved, and nothing else may:

    * the ``note`` of each row of :data:`WET_SAND_ROWS` in
      ``PUBLISHED_GROUND`` ends with :data:`WET_SAND_SENTENCE`, which it did
      not before.

    :raises ValueError: when a note already ends with it, so that the step
        can never claim a change it did not make.
    """
    out = {name: dict(rows) for name, rows in catalogues.items()}
    name = "PUBLISHED_GROUND"
    for key in WET_SAND_ROWS:
        row = dict(out[name][key])
        note = row.get("note", "")
        if not note or note.endswith(WET_SAND_SENTENCE):
            msg = f"{name}[{key!r}]: the note is not the one the step extends"
            raise ValueError(msg)
        row["note"] = note + WET_SAND_SENTENCE
        out[name][key] = row
    return out


#: The decay rate of a damping treatment, before and after it spelled its unit
#: the way every other rate in the library does.
DECAY_RATE_FIELD = ("decay_rate_db_s", "decay_rate_db_per_s")


def _field_renamed(row: Row, old: str, new: str) -> tuple[Row, bool]:
    """*row* with the field *old* called *new*, at its top and one level down.

    A cell is keyed by its field at the top of a row and again inside the
    records that hold something per field (the printed ranges, the hedges,
    the conversions), so both levels move together.
    """
    moved = False

    def renamed(record: Row) -> Row:
        nonlocal moved
        if old not in record:
            return record
        moved = True
        return {new if key == old else key: value for key, value in record.items()}

    out = renamed(dict(row))
    out = {
        key: renamed(value) if isinstance(value, dict) else value
        for key, value in out.items()
    }
    return out, moved


def decay_rate_spelled_once(
    catalogues: Mapping[str, Mapping[str, Row]],
) -> dict[str, dict[str, Row]]:
    """The dump taken through the rename of the damping treatments' decay rate.

    ``DampingTreatment`` called its decay rate ``decay_rate_db_s``, the one
    name in the library that spelled decibels per second without the
    ``_per_``. One thing moved, and nothing else may:

    * the field named by the first of :data:`DECAY_RATE_FIELD` is named by
      the second in every row of ``PUBLISHED_DAMPING_TREATMENTS`` that holds
      it, wherever the row keys a cell by its field. No value moved.

    :raises ValueError: when no row holds the old field, so that the step can
        never claim a rename it did not make.
    """
    out = {name: dict(rows) for name, rows in catalogues.items()}
    name = "PUBLISHED_DAMPING_TREATMENTS"
    old, new = DECAY_RATE_FIELD
    rows = dict(out[name])
    moved_any = False
    for key, row in rows.items():
        rows[key], moved = _field_renamed(row, old, new)
        moved_any = moved_any or moved
    if not moved_any:
        msg = f"{name}: no row holds {old!r}"
        raise ValueError(msg)
    out[name] = rows
    return out


#: The three catalogues whose name did not match their lookup, before and
#: after: ``<x>_named`` searches ``PUBLISHED_<X>``.
CATALOGUES_RENAMED = (
    ("PUBLISHED_GROUND", "PUBLISHED_GROUND_SURFACES"),
    ("PUBLISHED_POROUS", "PUBLISHED_POROUS_MATERIALS"),
    ("PUBLISHED_FLOW_RESISTANCE", "PUBLISHED_RESISTIVE_SHEETS"),
)


def catalogues_named_as_their_lookups(
    catalogues: Mapping[str, Mapping[str, Row]],
) -> dict[str, dict[str, Row]]:
    """The dump taken through the renames that match a catalogue to its lookup.

    ``ground_surfaces_named`` searched ``PUBLISHED_GROUND``,
    ``porous_materials_named`` searched ``PUBLISHED_POROUS`` and
    ``resistive_sheets_named`` searched ``PUBLISHED_FLOW_RESISTANCE``. Only
    the names of those three mappings moved: every row keeps its key, its
    place and every field, as :data:`CATALOGUES_RENAMED` lists.

    :raises ValueError: when a name to rename is missing or its new name is
        already taken, so that the step can never claim a rename it did not
        make.
    """
    out = {name: dict(rows) for name, rows in catalogues.items()}
    for old, new in CATALOGUES_RENAMED:
        if old not in out or new in out:
            msg = f"cannot rename {old} to {new}"
            raise ValueError(msg)
        out[new] = out.pop(old)
    return dict(sorted(out.items()))


#: The fields that spelled fiber the British way, by catalogue, before and
#: after: the carpets' fiber and the porous materials' fiber diameter and its
#: distribution parameter.
FIBER_FIELDS: Mapping[str, tuple[tuple[str, str], ...]] = MappingProxyType(
    {
        "PUBLISHED_CARPETS": (("fibre", "fiber"),),
        "PUBLISHED_POROUS_MATERIALS": (
            ("fibre_diameter_um", "fiber_diameter_um"),
            (
                "fibre_diameter_distribution_parameter",
                "fiber_diameter_distribution_parameter",
            ),
        ),
    }
)


def fiber_spelled_the_american_way(
    catalogues: Mapping[str, Mapping[str, Row]],
) -> dict[str, dict[str, Row]]:
    """The dump taken through the American spelling of the fiber fields.

    ``Carpet`` called the fiber of its pile ``fibre`` and ``PorousMaterial``
    its fiber diameter ``fibre_diameter_um``, the British spelling the rest of
    the library's names had left. One thing moved, and nothing else may:

    * each field of :data:`FIBER_FIELDS` is named by its American spelling in
      every row of its catalogue that holds it, wherever the row keys a cell
      by its field. No value moved.

    :raises ValueError: when no row of a catalogue holds one of the old
        fields, so that the step can never claim a rename it did not make.
    """
    out = {name: dict(rows) for name, rows in catalogues.items()}
    for name, fields in FIBER_FIELDS.items():
        rows = dict(out[name])
        for old, new in fields:
            moved_any = False
            for key, row in rows.items():
                rows[key], moved = _field_renamed(row, old, new)
                moved_any = moved_any or moved
            if not moved_any:
                msg = f"{name}: no row holds {old!r}"
                raise ValueError(msg)
        out[name] = rows
    return out


#: The English text of the rows whose own numbers were written with a decimal
#: comma, by catalogue, row and the path to the field that holds it. The rows
#: of the Spanish editions keep their printed labels; what moved is the prose
#: the library wrote about them, and the variants of two English books.
DECIMAL_POINT_TEXT: Mapping[str, Mapping[str, tuple[tuple[str, ...], ...]]] = (
    MappingProxyType(
        {
            "PUBLISHED_CARPETS": MappingProxyType(
                {
                    "harris-1995-table-30-2/de_nudo_1_1_14_cortado_nylon": (("note",),),
                    "harris-1995-table-30-2/de_nudo_1_5_13_cortado_madera": (
                        ("note",),
                    ),
                }
            ),
            "PUBLISHED_IMPACT_INSULATION": MappingProxyType(
                {
                    **{
                        f"harris-1995-tables-32-1-to-32-8/{row}": (
                            ("misprinted", "name"),
                        )
                        for row in (
                            "9",
                            "11",
                            "14",
                            "18",
                            "22",
                            "23",
                            "26",
                            "27",
                            "28",
                            "29",
                            "31",
                            "34A",
                            "35B",
                            "36B",
                            "37A",
                            "38",
                        )
                    },
                    "harris-1995-tables-32-1-to-32-8/35A": (
                        ("misprinted", "name"),
                        ("misprinted", "layer_density_kg_m3"),
                    ),
                }
            ),
            "PUBLISHED_SOLIDS": MappingProxyType(
                {
                    **{
                        f"bies-2017-table-c1/aluminum_honeycomb_{cell}": (("variant",),)
                        for cell in (
                            "64_mm_cell_005_mm_foil",
                            "64_mm_cell_008_mm_foil",
                            "95_mm_cell_005_mm_foil",
                            "95_mm_cell_013_mm_foil",
                        )
                    },
                    "long-2014-table-12-1/gypboard": (("variant",),),
                    "long-2014-table-12-1/plywood": (("variant",),),
                    "arau-1999-table-4-1/plomo": (("note",),),
                }
            ),
        }
    )
)

#: A quotation of the page, in straight or curly marks, which keeps the
#: separator it was printed with.
_QUOTATION = re.compile(r'"[^"]*"|“[^”]*”')

#: A comma between two digits.
_DECIMAL_COMMA = re.compile(r"(?<=\d),(?=\d)")


def _with_decimal_points(text: str) -> str:
    """*text* with every decimal comma outside a quotation of the page a point."""
    parts: list[str] = []
    last = 0
    for quotation in _QUOTATION.finditer(text):
        parts.append(_DECIMAL_COMMA.sub(".", text[last : quotation.start()]))
        parts.append(quotation.group())
        last = quotation.end()
    parts.append(_DECIMAL_COMMA.sub(".", text[last:]))
    return "".join(parts)


def decimal_point_in_english(
    catalogues: Mapping[str, Mapping[str, Row]],
) -> dict[str, dict[str, Row]]:
    """The dump taken through the decimal point of the English text.

    The library's English writes its own numbers, and the values it restates
    from a print, with a decimal point; only a quotation of the page keeps
    the comma it was printed with. One thing moved, and nothing else may:

    * in each field :data:`DECIMAL_POINT_TEXT` names, every comma between two
      digits outside a quotation became a point. No value, key or other field
      moved, and a Spanish label stayed as its edition prints it.

    :raises ValueError: when a field it names holds no such comma, so that
        the step can never claim a change it did not make.
    """
    out = {name: dict(rows) for name, rows in catalogues.items()}
    for name, rows in DECIMAL_POINT_TEXT.items():
        for key, paths in rows.items():
            row: Row = json.loads(json.dumps(out[name][key]))
            for path in paths:
                holder = row
                for part in path[:-1]:
                    holder = holder[part]
                text = holder[path[-1]]
                holder[path[-1]] = _with_decimal_points(text)
                if holder[path[-1]] == text:
                    msg = f"{name}[{key!r}]: {'/'.join(path)} has no decimal comma"
                    raise ValueError(msg)
            out[name][key] = row
    return out


#: Where docs/ERRATA.md registers the misprints of each absorption table.
ABSORPTION_ERRATA: Mapping[str, str] = MappingProxyType(
    {
        "long-2014-table-7-1": "Long, Architectural Acoustics 2e (2014), Table 7.1",
        "bies-2017-table-6-2": "Bies 5e (2017), Table 6.2",
        "arau-1999-table-6-1": "Arau-Puchades (1999), Table 6.1",
    }
)

#: The absorption coefficients withheld as misprints, by row and band: the
#: number the page prints, and why it cannot be the one of that row.
ABSORPTION_MISPRINTS: Mapping[str, Mapping[int, tuple[float, str]]] = MappingProxyType(
    {
        "long-2014-table-7-1/glass_3_32in_ordinary_window": MappingProxyType(
            {
                125: (
                    0.55,
                    (
                        "the page prints 0.55, a slip in one figure of a row that other "
                        "books print too: Bies (2017), Cox & D'Antonio (2017), Everest "
                        "(2001) and three more give its other five figures as this page "
                        "does, and 0.35 here."
                    ),
                )
            }
        ),
        "long-2014-table-7-1/glass_1_4in_heavy_plate": MappingProxyType(
            {
                1000: (
                    0.05,
                    (
                        "the page prints 0.05, a slip in one figure of a row that other "
                        "books print too: Bies (2017), Cox & D'Antonio (2017), Everest "
                        "(2001) and five more give its other five figures as this page "
                        "does, and 0.03 here."
                    ),
                )
            }
        ),
        "long-2014-table-7-1/plaster_7_8in_on_lath": MappingProxyType(
            {
                4000: (
                    0.05,
                    (
                        "the page prints 0.05, a slip in one figure of a row that other "
                        "books print too: Cox & D'Antonio (2017), Harris (1995), Arau-"
                        "Puchades (1999) and Barron (2003) give its other five figures as "
                        "this page does, and 0.03 here."
                    ),
                )
            }
        ),
        "long-2014-table-7-1/concrete_block_unpainted": MappingProxyType(
            {
                500: (
                    0.51,
                    (
                        "the page prints 0.51, a slip in one figure of a row that other "
                        "books print too: Cox & D'Antonio (2017), Everest (2001), Rossing "
                        "(2014) and five more give its other five figures as this page "
                        "does, and 0.31 here."
                    ),
                )
            }
        ),
        "long-2014-table-7-1/carpet_heavy_on_concrete": MappingProxyType(
            {
                1000: (
                    0.57,
                    (
                        "the page prints 0.57, a slip in one figure of a row that other "
                        "books print too: Bies (2017), Cox & D'Antonio (2017), Everest "
                        "(2001) and three more give its other five figures as this page "
                        "does, and 0.37 here."
                    ),
                )
            }
        ),
        "bies-2017-table-6-2/plaster_gypsum_or_lime_smooth_finish_on_concrete_block": MappingProxyType(
            {
                125: (
                    0.012,
                    (
                        "the page prints 0.012, ten times too small: Long (2014) and Egan "
                        "(2007) give the other five figures of this row as this page does, "
                        "and 0.12 here."
                    ),
                )
            }
        ),
        "bies-2017-table-6-2/plaster_gypsum_or_lime_smooth_finish_on_lath": MappingProxyType(
            {
                125: (
                    0.014,
                    (
                        "the page prints 0.014, ten times too small: Cox & D'Antonio "
                        "(2017), Harris (1995), Arau-Puchades (1999) and Barron (2003) give"
                        " the other five figures of this row as this page does, and 0.14 "
                        "here."
                    ),
                )
            }
        ),
        "bies-2017-table-6-2/concrete_block_painted": MappingProxyType(
            {
                125: (
                    0.01,
                    (
                        "the page prints 0.01, ten times too small: Long (2014), Cox & "
                        "D'Antonio (2017), Everest (2001) and five more give the other five"
                        " figures of this row as this page does, and 0.10 here."
                    ),
                )
            }
        ),
        "arau-1999-table-6-1/10_yeso_escayola_fibrosa_5_cm": MappingProxyType(
            {
                1000: (
                    0.55,
                    (
                        "the page prints 0.55 between 0.20 and 0.10. Barron (2003) prints "
                        "the other five figures of this fibrous plaster as this page does, "
                        "and 0.15 here."
                    ),
                )
            }
        ),
        "arau-1999-table-6-1/18_contrachapado_de_madera_de_10_mm_formando_pequenas_cavidades": MappingProxyType(
            {
                4000: (
                    0.08,
                    (
                        "the page prints 0.08, a slip in one figure of a row that "
                        "other books print too: Cox & D'Antonio (2017), Everest "
                        "(2001), Egan (2007), Harris (1995) and Barron (2003) give "
                        "the other five figures of this plywood, 3/8 in thick, as "
                        "this page does, and 0.11 here."
                    ),
                )
            }
        ),
        "arau-1999-table-6-1/62_idem_100_mm": MappingProxyType(
            {
                500: (
                    0.1,
                    (
                        "the page prints 0.1 between 0.87 at 250 Hz and 0.96 at 1 kHz, "
                        "where the same fibre gives 0.55, 0.77 and 0.88 at 30, 50 and 70 mm"
                        " in the three rows above it. No book was found that prints this "
                        "row, so no other figure is offered."
                    ),
                )
            }
        ),
    }
)

#: The two rows of Arau-Puchades whose six figures are another row's: the six
#: the page prints, and whose they are.
ABSORPTION_ROWS_MISPLACED: Mapping[str, tuple[tuple[float, ...], str]] = (
    MappingProxyType(
        {
            "arau-1999-table-6-1/97_grava_suelta_y_humeda_de_20_cm_de_grosor": (
                (0.15, 0.25, 0.4, 0.55, 0.6, 0.6),
                (
                    "one of six figures that belong to another row: they are the six "
                    "Egan (2007) and Rossing (2014) print for rough soil, and loose, "
                    "moist gravel is 0.25, 0.60, 0.65, 0.70, 0.75 and 0.80 in Egan "
                    "(2007), Barron (2003) and Llinares et al. (1996)."
                ),
            ),
            "arau-1999-table-6-1/98_suelo_aspero": (
                (0.21, 0.52, 0.64, 0.64, 0.6, 0.62),
                (
                    "one of six figures that belong to another row: they are the six of"
                    " row 79 of this table, a polyurethane foam with a plastic film, "
                    "and rough soil is 0.15, 0.25, 0.40, 0.55, 0.60 and 0.60 in Egan "
                    "(2007) and Rossing (2014), the six this table prints for the "
                    "gravel above."
                ),
            ),
        }
    )
)

#: The rows that gained a note on a number that is doubtful and still served,
#: by catalogue and row.
DOUBTFUL_CELL_NOTES: Mapping[str, Mapping[str, str]] = MappingProxyType(
    {
        "PUBLISHED_ABSORPTION": MappingProxyType(
            {
                "long-2014-table-7-1/unoccupied_leather_covered_seats": (
                    "The 0.57 at 250 Hz is doubtful: the other five figures are those "
                    "of the unoccupied well-upholstered seats in the row above, which "
                    "print 0.37 there. No other book was found with these figures for "
                    "leather, so the value is served as printed."
                ),
                "long-2014-table-7-1/acoustical_coating_k_13_1in": (
                    "Egan (2007), Rossing (2014) and Barron (2003) print the "
                    "other five figures of this row for one inch of sprayed "
                    "cellulose, and 0.76 at 4 kHz where this page prints 0.96. "
                    "The rows of the same coating agree with this page: its "
                    "1.5″ and 2″ print 0.97 there, and Barron prints 0.91 for a"
                    " coat of 5/8 in, thinner than this one, so the value is "
                    "served as printed."
                ),
                "bies-2017-table-6-2/unoccupied_average_well_upholstered_seating_areas": (
                    "Cox & D'Antonio (2017), Appendix A, prints the other five figures "
                    "from 125 Hz to 4 kHz as this page does and 0.89 at 1 kHz where "
                    "this page prints 0.84. Neither page shows which is right, so the "
                    "value is served as printed."
                ),
                "bies-2017-table-6-2/varnished_wood_joist_floor": (
                    "Barron (2003), Appendix D, and the wood floor on joists of this "
                    "table print the other five figures of this floor and 0.11 at 250 "
                    "Hz where this row prints 0.12. Neither shows which is right, so "
                    "the value is served as printed."
                ),
                "arau-1999-table-6-1/92_revestimiento_textil_de_suelo_o_moqueta_de_terciopelo_trenza": (
                    "The 0.015 at 1 kHz is doubtful: it stands between 0.09 at 500 Hz "
                    "and 0.30 at 2 kHz, where a carpet rises with frequency, and row "
                    "94, the closest carpet of this table, gives 0.18. It reads as 0.15"
                    " with a zero too many, but no other book was found with this row, "
                    "so the value is served as printed."
                ),
                "arau-1999-table-6-1/99_hierba_5_cm_de_altura": (
                    "Rossing (2014), Egan (2007) and Barron (2003) print the "
                    "other five figures of this grass as this page does, and "
                    "0.92 at 2 kHz where this page prints 0.82. The three agree"
                    " against this page, but the two figures are only a tenth "
                    "apart, so the value is served as printed."
                ),
            }
        ),
        "PUBLISHED_TRANSMISSION_LOSS": MappingProxyType(
            {
                "bies-2017-table-7-6/thermalite_blocks_100mm": (
                    "The 38 dB at 4 kHz is doubtful: it stands between 53 dB at 2 kHz "
                    "and 62 dB at 8 kHz, and the coincidence dip of a masonry wall 100 "
                    "mm thick lies some octaves lower. No other construction of this "
                    "table falls so far between two bands. It may be 58 with its first "
                    "digit wrong, but no other table with these blocks was found, so "
                    "the value is served as printed."
                ),
                "rossing-2014-table-11-4/wood_joist_floor_ceiling_with_1_2_inch_plywood_subfloor_and_1_2_inch_drywall": (
                    "The class of 37 is doubtful beside the six octave bands. The "
                    "contour of ASTM E413 set over the octaves, a rough estimate and "
                    "not the method of the standard, which rates third octaves, would "
                    "reach 42 with them, and every other row of this table is within "
                    "3 of its class that way. Egan (2007), p. 204, prints the same "
                    "six losses and the same 37 for this floor, so it is the figure "
                    "of the source and not a misprint of this page; nothing found "
                    "says which of the two is off."
                ),
            }
        ),
    }
)


def absorption_misprint(key: str, reason: str) -> str:
    """What ``misprinted`` says of one withheld absorption coefficient."""
    table = key.partition("/")[0]
    return (
        f"{reason} The defect is registered in docs/ERRATA.md under "
        f"“{ABSORPTION_ERRATA[table]}”."
    )


def withheld_absorption() -> dict[str, dict[int, tuple[float, str]]]:
    """Every coefficient the step empties: its number, and the text it leaves."""
    withheld = {
        key: {
            band: (printed, absorption_misprint(key, reason))
            for band, (printed, reason) in cells.items()
        }
        for key, cells in ABSORPTION_MISPRINTS.items()
    }
    bands = (125, 250, 500, 1000, 2000, 4000)
    for key, (figures, whose) in ABSORPTION_ROWS_MISPLACED.items():
        withheld[key] = {
            band: (
                printed,
                absorption_misprint(key, f"the page prints {printed:.2f}, {whose}"),
            )
            for band, printed in zip(bands, figures, strict=True)
        }
    return withheld


def _absorption_withheld(row: Row, cells: Mapping[int, tuple[float, str]]) -> Row:
    """One absorption row with *cells* emptied and quoted in ``misprinted``.

    :raises ValueError: when a cell to empty does not hold the number the page
        prints there, or the row already holds a misprint.
    """
    row = dict(row)
    if "misprinted" in row:
        msg = f"{row['name']!r} already holds a misprint"
        raise ValueError(msg)
    row["misprinted"] = {}
    for band, (printed, text) in cells.items():
        field = f"absorption_coefficient_{band}"
        if row.pop(field, None) != printed:
            msg = f"{row['name']!r} does not hold {printed} at {band} Hz"
            raise ValueError(msg)
        row["misprinted"][field] = text
    return row


def misprinted_absorption_withheld(
    catalogues: Mapping[str, Mapping[str, Row]],
) -> dict[str, dict[str, Row]]:
    """The dump taken through the misprints of the absorption tables.

    Three tables of absorption coefficients print cells that the page itself,
    or every other book that prints the row, shows to be misprints. Two things
    moved, and nothing else may:

    * each cell of :data:`ABSORPTION_MISPRINTS` and all six of the two rows of
      :data:`ABSORPTION_ROWS_MISPLACED` were emptied, and ``misprinted``
      quotes the number the page prints and why it cannot be that one.
    * each row of :data:`DOUBTFUL_CELL_NOTES` gained its note, and kept every
      number.

    :raises ValueError: when a cell does not hold the number to empty, or a row
        that is to gain a note has one.
    """
    out = {name: dict(rows) for name, rows in catalogues.items()}
    absorption = out["PUBLISHED_ABSORPTION"]
    for key, cells in withheld_absorption().items():
        absorption[key] = _absorption_withheld(absorption[key], cells)
    for name, notes in DOUBTFUL_CELL_NOTES.items():
        for key, note in notes.items():
            if "note" in out[name][key]:
                msg = f"{name}[{key!r}] already has a note"
                raise ValueError(msg)
            out[name][key] = {**out[name][key], "note": note}
    return out


#: Every change since the baseline, oldest first.
CHANGES: tuple[Change, ...] = (
    one_row_shape,
    resilient_layer_row,
    row_contract,
    exact_unit_conversion,
    derived_names_bases,
    bases_in_words,
    aerogel_note_in_words,
    nonlinearity_credits_by_scope,
    wet_sands_fit_in_words,
    decay_rate_spelled_once,
    catalogues_named_as_their_lookups,
    fiber_spelled_the_american_way,
    decimal_point_in_english,
    misprinted_absorption_withheld,
)


def expected() -> dict[str, dict[str, Row]]:
    """What the published catalogues should hold today."""
    catalogues: dict[str, dict[str, Row]] = baseline()
    for change in CHANGES:
        catalogues = change(catalogues)
    return catalogues
