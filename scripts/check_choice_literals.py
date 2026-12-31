#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Every fixed choice a public parameter or record field offers is a ``Literal``.

A choice typed ``str`` reaches the function as any string a caller types:
``weighting_filter("a")`` or ``sii_procedure("one third octave")`` is
checked, at best, when the call runs, and a type checker sees nothing wrong.
Typed ``Literal["A", "C", "Z"]``, the options are part of the signature, the
editor offers them, and ``mypy`` refuses a misspelling before anything runs.

The guard walks every public function, method and record of the imported
package and reads the source of each. A parameter annotated ``str``, or a
union with a bare ``str`` in it (``str | None``, ``str | float``,
``Literal[...] | str``), is a closed choice when the function itself says so:

* it hands the parameter to a shared validator (``require_choice``,
  ``check_language``, ``check_engine``);
* it compares the parameter with ``in`` against a collection of strings, or
  with ``==`` or ``!=`` against a string;
* it looks the parameter up in a mapping keyed by strings
  (``TABLE[name]``, ``TABLE.get(name)``) or matches it in a ``match``;
* its ``:param:`` text (``:ivar:`` for a record field) names two quoted
  options or more;
* its annotation sets the ``str`` beside an ``Enum`` (``RoadSurface | str``),
  whose members are the options the string spells.

The text is followed through what only normalises it (``str(name)``,
``name.strip().lower()``) and into the local names bound from it (``key =
name.lower()``, ``key = _normalise(name, ALIASES)``, ``key = ALIASES.get(name,
name)``), so a choice checked after it is cleaned up is still a choice.

A record field is read the same way, in the ``__post_init__`` that checks it.
A closed choice is annotated with a ``Literal`` (a shared alias where one
vocabulary recurs: ``Language``, ``ReportEngine``), and a string that is open
by its nature (a path, a label, a catalogue name a caller's catalogue can add
to) goes in :data:`OPEN` with the reason. An entry of :data:`OPEN` that names
nothing the walk finds fails, so the table cannot outlive its reasons. The
fields of a catalogue row are passed over as a class (:data:`CATALOGUE_ROW`):
the catalogue contract holds every text cell to ``str`` and refuses any other
annotation when the package is imported.

A parameter passed on untouched is followed into the function that receives
it, up to six calls deep, so ``hearing_groups(guidance)`` is a choice
because the private ``_check_guidance(guidance)`` it calls compares the text
with a set; a parameter handed to one that is already a ``Literal`` is caught
by ``mypy`` as well, since a ``str`` does not fit it. The parameter is followed
when it is handed on by keyword, by position, inside a dict spread into the
call (``f(**options)``, through each binding of the dict that may stand at
the call), and into a function the body imports itself; and a
table handed on beside it (``_area_key(area_type, _ACTIVITY_LIMITS)``) is
known to the receiving function by its keys, so the helper's ``key not in
table`` is the closed set it is.

A collection of strings (``Sequence[str]``, ``tuple[str, ...]``,
``set[str]``) and the keys of a mapping are choices of the same kind: each
item is followed through a ``for`` loop, a comprehension, ``enumerate``,
``.items()`` and ``.keys()``, and a set difference with the options
(``set(sides) - _SIDES``) or a subset test (``<=``, ``issubset``) closes the
collection as a whole; a comprehension that copies each item (``{str(d)
for d in limits}``) holds the caller's strings as surely as ``set(sides)``.
The table a test reads may be written in place, held in a local, picked by a
conditional expression both of whose branches are tables, picked out of a
table of tables (``_BUDGET_TABLES[field]``, read as the keys of all of them)
or imported from another module of the package; a frozen table the source
builds with code (``MappingProxyType({**_rows(...)})``) is read off the
imported module. A record field is followed out of the ``__post_init__`` into
the helper it is handed to, and a comparison of ``<record>.<field>`` with a
string in any function of the record's module closes it as well.

A local holds what its binding put there only where the guard can vouch for
it: a name a function written inside the body binds again with ``nonlocal``
holds anything (:func:`_rebound_inside`), and so do a dict, a list or a set
read in any way other than to look into it (:func:`_changed_names`), since a
call it is handed to, a list or a tuple it is put in, another name bound to
it or a loop that yields it may write into it.

An annotation is read through the type aliases of the module that writes it
(:func:`expanded`), the ones under ``if TYPE_CHECKING:`` and the imported
ones included, so ``free_sides: _FreeSides | None`` with ``_FreeSides =
Iterable[str]`` is a collection of any strings. An imported alias is spelled
out in the module that writes it, through that module's own aliases.

A string a caller writes below the top level of a collection or a mapping
(the columns of ``Mapping[int, Mapping[str, float]]``, the items of
``Sequence[Sequence[str]]``) is not followed through the code, so it is
called a choice as it stands: it is typed with its ``Literal``, or it goes
in :data:`OPEN` with the reason it is open (:func:`takes_nested_strings`).

A choice typed ``Literal`` promises one spelling of each option, and the
guard holds the code to it (rule A45, :func:`cleaned_up_choices`): a public
parameter or record field whose annotation is a ``Literal`` (an alias of one,
a union holding one, or a collection or mapping of one) fails when the code
folds its case, strips its spaces, replaces its separators, makes a text of
any value with ``str()`` or maps an alias the ``Literal`` does not list,
before it checks the text as the caller wrote it with ``require_choice`` (or
``if text not in OPTIONS: raise``). A check as written holds the text to the
``Literal`` only when the options it is held against are ones the
``Literal`` lists, so a ``require_choice``, a membership test or a subset
test against a wider set fails too; against one row of a table picked when
the code runs, it is held to the row closest to the ``Literal``. The text is
followed into every function it is handed to, six calls deep, and a record
field from its ``__post_init__`` into every function of its module that
reads it. A check reached through a name, the parameter itself, a copy of
it or a dict of keywords spread into a call, checks the choice on every path
only when every binding of the name that may stand at the check holds the
choice or a value worked out from it (:func:`_held_on_every_path`,
:func:`_spread_variants`).

A ``Literal`` lists only values its call takes (rule D24,
:func:`refused_choices`): a value every call refuses, whatever the other
arguments, is one the editor offers and the field lists for nothing. Each
value it lists, a text, a number or an ``Enum`` member, is taken from the
annotation's value and not its text (:func:`_listed_values`), and read
through the function as it runs (:class:`_ValueReader`), every other argument
unknown: a test the value alone decides takes its branch, a test that asks
anything else takes both, a local, an import and a dict of keywords spread
into a call hold what the path that reaches them bound them to (a dict two
branches build with different keys, or one built over a key or a ``**``
mapping the path cannot read, is open, and fills any key written before it
where it is merged into another), and the value fails when every path
raises and one of them raises for it, at a shared check that does not take
it, a fixed table with no key for it, an ``Enum`` with no member of it, a
``raise`` a test of it steered the call to, or a function of the package it
is handed to that refuses it in turn. A value refused only beside a value of
another argument is a combination the ``Literal`` cannot say, and passes.
"""

from __future__ import annotations

import ast
import builtins
import collections
import collections.abc
import copy
import dataclasses
import enum
import functools
import importlib
import importlib.util
import inspect
import pathlib
import pkgutil
import re
import sys
import textwrap
import typing
from types import CodeType, MappingProxyType, ModuleType, UnionType
from typing import TYPE_CHECKING, Any, NamedTuple

from ast_scan import (
    COMPOUND_STATEMENTS,
    binding_of,
    bindings_by_name,
    block_statements,
    empty_type_checking_bodies,
    every_path_calls,
    first_parameter,
    for_the_type_checker,
    global_bindings,
    held_before,
    imported_names,
    live_bindings,
    own_names,
    scope_nodes,
    standing_bindings,
)

import phonometry
from phonometry._internal.catalogue import CatalogueRow

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence, Set
    from types import FunctionType

    from ast_scan import OwnNames

#: The members of an annotation that let any string through.
_STRING_MEMBERS = frozenset({"str", "Optional[str]"})

#: The generic collections whose items a caller writes one by one.
_COLLECTIONS = frozenset(
    {
        "AbstractSet",
        "Collection",
        "FrozenSet",
        "Iterable",
        "List",
        "MutableSequence",
        "MutableSet",
        "Sequence",
        "Set",
        "Tuple",
        "frozenset",
        "list",
        "set",
        "tuple",
    }
)

#: The generic mappings whose keys a caller writes.
_MAPPINGS = frozenset({"Dict", "Mapping", "MutableMapping", "dict"})

#: The class of the values each origin of :data:`_COLLECTIONS` and
#: :data:`_MAPPINGS` stands for, as a test of the form reads it:
#: ``isinstance(sides, Mapping)`` holds for every value of a ``Mapping[...]``
#: member and for no text.
_ORIGINS: Mapping[str, type] = MappingProxyType(
    {
        "AbstractSet": collections.abc.Set,
        "Collection": collections.abc.Collection,
        "Dict": dict,
        "FrozenSet": frozenset,
        "Iterable": collections.abc.Iterable,
        "List": list,
        "Mapping": collections.abc.Mapping,
        "MutableMapping": collections.abc.MutableMapping,
        "MutableSequence": collections.abc.MutableSequence,
        "MutableSet": collections.abc.MutableSet,
        "Sequence": collections.abc.Sequence,
        "Set": collections.abc.Set,
        "Tuple": tuple,
        "dict": dict,
        "frozenset": frozenset,
        "list": list,
        "set": set,
        "tuple": tuple,
    }
)

#: A subscripted annotation member, ``Sequence[str]`` or
#: ``collections.abc.Mapping[str, float]``, split into its origin and arguments.
_GENERIC = re.compile(r"(?:\w+\.)*(?P<origin>\w+)\[(?P<arguments>.*)\]", re.DOTALL)

#: Calls that only hold the items of a collection in another container:
#: ``set(sides)`` holds the strings ``sides`` holds.
_CONTAINERS = frozenset({"frozenset", "list", "set", "sorted", "tuple"})

#: Methods that only clean up a text: what they return is the caller's choice.
_NORMALISERS = frozenset(
    {"strip", "lstrip", "rstrip", "lower", "upper", "casefold", "replace", "title"}
)

#: Shared validators that take the value first and refuse what is not an option.
VALIDATORS = frozenset({"require_choice", "check_language", "check_engine"})

#: A quoted option in a docstring: ``"free"``, ``'free'`` or a bare ``"free"``.
_QUOTED = re.compile(
    r"``['\"]([^'\"`]+)['\"]``|(?<![\w`])['\"]([^'\"\s][^'\"]{0,40})['\"](?![\w`])"
)

_EXAMPLE = (
    "an open string: the documented values are examples of what a caller "
    "writes, not the whole set the function accepts"
)
_CATALOGUE_NAME = (
    "a row name of a published catalogue, which a caller's own catalogue "
    "extends at run time (io.Catalogue), so the set is open"
)
_CATALOGUE_KEY = (
    "a '<table>/<row>' key of a published catalogue, the key io.Catalogue "
    "gives every row; the rows are the catalogue's data files, and a caller's "
    "own row is passed as the record itself"
)
_TEXT = "free text a caller writes into a record or a fiche"
_LABEL = "a label the record prints as the page or the caller wrote it"
_NOTATION = (
    "the notation of a single number as the standard prints it (LA,eq, "
    "LC,Fmax,nT), a label"
)
_POSITION_LABEL = "the name the caller gives a measurement position, a label"
_ROW_LABEL = "the name the caller gives a row of the comparison, a label"
_COLUMNS = (
    "the columns of one row of the result, named as the record names them, not "
    "a choice a caller makes"
)
_ANP_FILE = (
    "a word as the ANP database file spells it, and a caller's own database "
    "file may spell it otherwise"
)
_GRADED = (
    "a requirement name read back from the result's own requirements, a key "
    "refused with KeyError (A44), not a choice a caller makes"
)

_PRINTED_TEXT = (
    "the words the standard prints in that row of its table, read, not chosen"
)
_CLAUSE = "the clause, table or figure the standard prints a row under, a reference"
_UNIT = "the unit or reference a value is printed with, a label for display"
_REFERENCE = "the document a row cites, as the source prints it, a reference"

#: Strings that are open on purpose, keyed by ``(module, qualified name,
#: parameter)``, each with its reason. An entry that matches nothing fails.
OPEN: dict[tuple[str, str, str], str] = {
    ("phonometry._internal.catalogue", "CatalogueIssue", "location"): (
        "where in a caller's file the problem is: a JSON pointer, a cell "
        "reference or '<Python>'"
    ),
    ("phonometry._report.metadata", "ReportMetadata", "measurement_standard"): (_TEXT),
    ("phonometry.aircraft.anp_fleet", "ANPAircraft", "engine_type"): _ANP_FILE,
    ("phonometry.aircraft.anp_fleet", "ANPDatabase.__init__", "aircraft"): (
        "the ANP aircraft rows by identifier, each keyed by the column names of "
        "the file it was read from, which a database release may extend"
    ),
    ("phonometry.aircraft.anp_fleet", "ANPDatabase.profile", "profile_id"): (
        "an identifier of the loaded ANP database, whose set depends on the file"
    ),
    ("phonometry.aircraft.anp_fleet", "SpectralClass", "class_id"): (
        "an identifier of the loaded ANP database, whose set depends on the file"
    ),
    ("phonometry.aircraft.flight_performance", "ApproachStep", "step_type"): (
        _ANP_FILE
    ),
    ("phonometry.aircraft.flight_performance", "DepartureStep", "step_type"): (
        _ANP_FILE
    ),
    ("phonometry.aircraft.flight_performance", "DepartureStep", "thrust_rating"): (
        _ANP_FILE
    ),
    (
        "phonometry.building.measurement.ratings",
        "WeightedRatingResult.report",
        "symbol",
    ): "the descriptor ISO 717-1 Tables 1 and 2 print, a label for the fiche",
    ("phonometry.building.regulation.spain", "DBHRRequirement", "quantity"): (
        "the symbol of the quantity the requirement is stated in, a label"
    ),
    (
        "phonometry.building.prediction.installed_structure_borne",
        "installed_source_prediction",
        "paths",
    ): (
        "the named terms of one transmission path, values of different kinds "
        "the function reads by name, not a choice a caller makes"
    ),
    ("phonometry.emission.sound_power_plant", "PlantRequirement", "clause"): (_LABEL),
    (
        "phonometry.environment.assessment.soundscape",
        "method_b_source_ranking",
        "rankings",
    ): (
        "the sources each participant names, compared as given; a study codes "
        "them to its own vocabulary (ISO/TS 12913-2 C.3.2.4)"
    ),
    (
        "phonometry.environment.assessment.soundscape",
        "SoundscapeAcousticEnvironment",
        "site_description",
    ): "ISO/TS 12913-2 A.3 g), the study site described in words",
    (
        "phonometry.environment.assessment.soundscape_binaural",
        "BinauralMetric",
        "symbol",
    ): "the metric as Table D.1 prints it, a label",
    ("phonometry.environment.assessment.spain", "RegulationLimits", "index"): (
        "the noise index as the regulation prints it, a label"
    ),
    ("phonometry.filters.compliance", "FilterComplianceResult", "band_margins"): (
        _COLUMNS
    ),
    ("phonometry.filters.compliance", "FilterComplianceResult.plot", "requirement"): (
        "one of the result's own requirements, a set that depends on the "
        "filter class and the edition the result was judged against"
    ),
    (
        "phonometry.filters.compliance",
        "FilterComplianceResult.binding_margin",
        "requirement",
    ): _GRADED,
    (
        "phonometry.filters.compliance",
        "FilterComplianceResult.requirement_class",
        "requirement",
    ): _GRADED,
    ("phonometry.fluids._state", "Fluid", "composition"): (
        "the names of what a caller's fluid is made of, any of them accepted; the "
        "set it is read against only says which one is a coordinate with a sign"
    ),
    ("phonometry.fluids.catalogue", "gases_named", "name"): _CATALOGUE_NAME,
    ("phonometry.materials.absorbers.carpets", "carpets_named", "name"): (
        _CATALOGUE_NAME
    ),
    ("phonometry.materials.absorbers.catalogue", "porous_materials_named", "name"): (
        _CATALOGUE_NAME
    ),
    (
        "phonometry.materials.absorbers.resistive_sheets",
        "resistive_sheets_named",
        "name",
    ): _CATALOGUE_NAME,
    (
        "phonometry.materials.diffusers.measured_scattering",
        "scattering_named",
        "name",
    ): _CATALOGUE_NAME,
    (
        "phonometry.materials.diffusers.predicted_diffusion",
        "diffusion_named",
        "name",
    ): _CATALOGUE_NAME,
    (
        "phonometry.materials.diffusers.predicted_scattering",
        "predicted_scattering_named",
        "name",
    ): _CATALOGUE_NAME,
    ("phonometry.metrology.conformance", "ConformanceVerification", "unit"): (
        "the unit of the numbers the verification holds, a label for the figure"
    ),
    (
        "phonometry.metrology.free_field_corrections",
        "UncertaintyComponentRow",
        "symbol",
    ): "the symbol or name as the table prints it, a label",
    ("phonometry.metrology.reference_values", "ReferenceValue", "quantity"): (
        "the name of the quantity as ISO 1683 prints it, a label"
    ),
    (
        "phonometry.metrology.sound_level_meter",
        "SoundLevelMeterPeriodicRequirement.failure_reason",
        "label",
    ): (
        "a label of the requirement's own 'failed' results, read back from "
        "the record as a key (A44), not a choice a caller makes"
    ),
    ("phonometry.noise_control._duct_path", "DuctElement", "code"): (
        "a worksheet code the caller chooses, a label"
    ),
    (
        "phonometry.noise_control.duct_walls",
        "duct_transmission_loss_named",
        "name",
    ): _CATALOGUE_NAME,
    ("phonometry.materials.resilient.dynamic_stiffness", "resilient_layer", "layer"): (
        _CATALOGUE_KEY
    ),
    ("phonometry.signals._correlation", "time_delay", "window"): (
        "any window scipy.signal.get_window accepts, an open set"
    ),
    ("phonometry.simulation.compute", "RunProvenance", "cuda_driver_api"): (
        "a CUDA version the GPU driver reports, open like every version number"
    ),
    ("phonometry.simulation.compute", "RunProvenance", "cuda_runtime"): (
        "a CUDA version the array library reports, open like every version number"
    ),
    ("phonometry.solids.catalogue", "solids_named", "name"): _CATALOGUE_NAME,
    (
        "phonometry.vibration.machinery.diagnostics",
        "FaultFrequencyResult",
        "source",
    ): "a description of the machine element, the plot's title",
    (
        "phonometry.vibration.machinery.diagnostics",
        "BladePassResult",
        "source",
    ): "the field FaultFrequencyResult opens for the plot's title; a "
    "BladePassResult is one, and combine_fault_lines joins it with others",
    ("phonometry.vibration.machinery.diagnostics", "FaultLine", "name"): (
        "a short label of the line, unique within a result"
    ),
    (
        "phonometry.building.measurement.service_equipment",
        "ServiceEquipmentResult",
        "ratings",
    ): _NOTATION,
    (
        "phonometry.building.measurement.service_equipment",
        "check_instrument_agreement",
        "instrument_levels",
    ): _NOTATION,
    ("phonometry.emission.sound_power_plant", "partial_plant_contributions", "names"): (
        "the name the caller gives each part, the label of its row"
    ),
    ("phonometry.emission.turbine_noise", "TurbineMicrophoneArray", "labels"): (
        _POSITION_LABEL
    ),
    (
        "phonometry.emission.turbine_noise",
        "TurbineSoundPowerResult.plot",
        "position_labels",
    ): _POSITION_LABEL,
    (
        "phonometry.environment.assessment.soundscape",
        "SoundscapeAcousticEnvironment",
        "measurement_results",
    ): (
        "the symbols ISO/TS 12913-2 A.3 f) prints, seven required and any other "
        "result the study reports allowed, so the set is open"
    ),
    (
        "phonometry.environment.propagation.software_quality",
        "CalculationVerification",
        "labels",
    ): _ROW_LABEL,
    (
        "phonometry.environment.propagation.software_quality",
        "verify_calculation_results",
        "labels",
    ): _ROW_LABEL,
    (
        "phonometry.environment.sources._statistical_pass_by",
        "normalized_reference_levels",
        "surface_levels",
    ): (
        "a label for each surface averaged; the vehicle categories inside each "
        "are the typed choice"
    ),
    (
        "phonometry.environment.sources.rolling_stock_noise",
        "rolling_stock_test",
        "run_levels",
    ): (_POSITION_LABEL),
    (
        "phonometry.filters.weighting_compliance",
        "WeightingComplianceResult",
        "band_margins",
    ): _COLUMNS,
    (
        "phonometry.filters.weighting_compliance",
        "WeightingComplianceResult",
        "between_nominals",
    ): _COLUMNS,
    ("phonometry.io._catalogue", "Catalogue", "extras"): (
        "the caller's own x-... columns of each row, named by the caller"
    ),
    ("phonometry.io._catalogue", "Catalogue", "name"): (
        "the name the caller gives a catalogue, the table its rows are filed under"
    ),
    ("phonometry.io._catalogue", "write_catalogue", "rows"): _CATALOGUE_KEY,
    ("phonometry.io._wav", "AudioFileInfo", "container"): (
        "the container a file declares: WAV, RF64 or BW64 for the WAV family, or the "
        "format name libsndfile reports for any other, an open set"
    ),
    (
        "phonometry.metrology.free_field_corrections",
        "CorrectionUncertaintyBudget",
        "descriptors",
    ): (
        "a1 to a15 of Table I.1, then the names the laboratory gives the "
        "components its own method adds"
    ),
    ("phonometry.noise_control.enclosure_insulation", "MethodEntry", "quantities"): (
        "the symbols of the quantities a row of Table 1 gives, as it prints them"
    ),
    (
        "phonometry.building.measurement.heavy_impact",
        "HeavyImpactSourceSpec",
        "description",
    ): _PRINTED_TEXT,
    (
        "phonometry.building.measurement.service_equipment",
        "OperatingCondition",
        "clause",
    ): _CLAUSE,
    (
        "phonometry.building.measurement.service_equipment",
        "OperatingCondition",
        "conditions",
    ): _PRINTED_TEXT,
    (
        "phonometry.building.measurement.service_equipment",
        "OperatingCondition",
        "equipment",
    ): _PRINTED_TEXT,
    ("phonometry.building.regulation.spain", "DBHRRequirement", "unit"): _UNIT,
    (
        "phonometry.electroacoustics.induction_loop",
        "LoopRequirement",
        "clause",
    ): _CLAUSE,
    (
        "phonometry.electroacoustics.induction_loop",
        "OverloadTestFrequency",
        "program",
    ): _PRINTED_TEXT,
    (
        "phonometry.electroacoustics.induction_loop_components",
        "NeckLoopType",
        "description",
    ): _PRINTED_TEXT,
    (
        "phonometry.emission.sound_power_plant",
        "PlantRequirement",
        "description",
    ): _PRINTED_TEXT,
    ("phonometry.emission.sound_power_plant", "PlantRequirement", "key"): _GRADED,
    ("phonometry.emission.sound_power_plant", "PlantRequirement", "unit"): _UNIT,
    (
        "phonometry.environment.assessment.soundscape",
        "QuestionnaireScale",
        "figure",
    ): _CLAUSE,
    (
        "phonometry.environment.assessment.soundscape",
        "QuestionnaireScale",
        "instruction",
    ): _PRINTED_TEXT,
    (
        "phonometry.environment.assessment.soundscape",
        "QuestionnaireScale",
        "question",
    ): _PRINTED_TEXT,
    (
        "phonometry.environment.assessment.soundscape",
        "QuestionnaireScale",
        "subject",
    ): _PRINTED_TEXT,
    (
        "phonometry.environment.assessment.soundscape_binaural",
        "BinauralMetric",
        "method",
    ): _PRINTED_TEXT,
    (
        "phonometry.environment.assessment.soundscape_binaural",
        "BinauralMetric",
        "unit",
    ): _UNIT,
    (
        "phonometry.environment.assessment.soundscape_binaural",
        "BinauralParameter",
        "metrics",
    ): _NOTATION,
    (
        "phonometry.environment.assessment.soundscape_binaural",
        "BinauralParameter",
        "parameter",
    ): _PRINTED_TEXT,
    (
        "phonometry.environment.assessment.soundscape_binaural",
        "BinauralParameter",
        "reference",
    ): _REFERENCE,
    (
        "phonometry.environment.assessment.spain",
        "RegulationLimits",
        "reference",
    ): _REFERENCE,
    (
        "phonometry.environment.assessment.wind_turbine_receptor",
        "GroundImpedanceClass",
        "description",
    ): _PRINTED_TEXT,
    (
        "phonometry.environment.sources.rolling_stock_noise",
        "TrackCondition",
        "clause",
    ): _CLAUSE,
    ("phonometry.filters.periodic_tests", "PeriodicTestClause", "title"): _PRINTED_TEXT,
    (
        "phonometry._internal.video",
        "VideoOptions",
        "vaapi_device",
    ): "the path of a render device on the caller's machine",
    (
        "phonometry.materials.absorbers.porous",
        "FiberResistivityFit",
        "source",
    ): _REFERENCE,
    (
        "phonometry.metrology.comparison_calibration",
        "ComparisonUncertaintyRow",
        "component",
    ): _PRINTED_TEXT,
    (
        "phonometry.metrology.comparison_calibration",
        "ReferenceCalibrationRow",
        "method",
    ): _PRINTED_TEXT,
    (
        "phonometry.metrology.comparison_calibration",
        "ReferenceCalibrationRow",
        "references",
    ): _REFERENCE,
    (
        "phonometry.metrology.free_field_corrections",
        "UncertaintyComponentRow",
        "description",
    ): _PRINTED_TEXT,
    (
        "phonometry.metrology.reciprocity_calibration",
        "ReciprocityUncertaintyRow",
        "group",
    ): _PRINTED_TEXT,
    (
        "phonometry.metrology.reference_values",
        "ReferenceValue",
        "printed",
    ): _PRINTED_TEXT,
    ("phonometry.metrology.reference_values", "ReferenceValue", "unit"): _UNIT,
    (
        "phonometry.metrology.sound_level_meter",
        "SoundLevelMeterPeriodicRequirement",
        "tables",
    ): _CLAUSE,
    (
        "phonometry.noise_control.enclosure_insulation",
        "MethodEntry",
        "base_standard",
    ): _REFERENCE,
    (
        "phonometry.noise_control.enclosure_insulation",
        "MethodEntry",
        "subclause",
    ): _CLAUSE,
    (
        "phonometry.noise_control.enclosure_insulation",
        "MethodEntry",
        "test_environment",
    ): _PRINTED_TEXT,
    ("phonometry.room.auditorium", "AuditoriumQuantity", "aspect"): _PRINTED_TEXT,
    ("phonometry.room.auditorium", "AuditoriumQuantity", "unit"): _UNIT,
    ("phonometry.room.workroom_prediction", "PredictionMethod", "rooms"): _PRINTED_TEXT,
    (
        "phonometry.underwater.bioacoustics.weighting",
        "ExposureCriteria",
        "peak_reference",
    ): _UNIT,
    (
        "phonometry.underwater.bioacoustics.weighting",
        "ExposureCriteria",
        "sel_reference",
    ): _UNIT,
    (
        "phonometry.underwater.bioacoustics.weighting",
        "WeightingParameters",
        "description",
    ): _PRINTED_TEXT,
    (
        "phonometry.underwater.propagation.weston_regimes",
        "WestonSeabed",
        "name",
    ): "the name a caller gives a seabed of their own; the two published ones are the keys of WESTON_SEABEDS",
}

#: Why a catalogue row is passed over: the catalogue contract
#: (``phonometry._internal.catalogue``) classifies every field from its
#: annotation and refuses at import anything but ``str`` for a text cell,
#: because a cell the page leaves blank is the empty string and a caller's
#: catalogue (io.Catalogue) prints the words of its own page.
CATALOGUE_ROW = (
    "a text cell of a catalogue row is str by the catalogue contract, which "
    "refuses any other annotation"
)


class Choice(NamedTuple):
    """One public string parameter or field and what says it is closed."""

    module: str
    qualname: str
    name: str
    annotation: str
    evidence: tuple[str, ...]


def _members(annotation: str) -> list[str]:
    """The members of a union annotation, split at its top-level ``|``."""
    members: list[str] = []
    depth = 0
    current: list[str] = []
    for character in annotation:
        if character in "[(":
            depth += 1
        elif character in "])":
            depth -= 1
        if character == "|" and depth == 0:
            members.append("".join(current).strip())
            current = []
        else:
            current.append(character)
    members.append("".join(current).strip())
    return members


def takes_any_string(annotation: str) -> bool:
    """Whether an annotation lets any string through: ``str`` alone or in a union."""
    return any(member in _STRING_MEMBERS for member in _members(annotation))


def _generic(member: str) -> tuple[str, list[str]] | None:
    """The origin and the arguments of a subscripted member, or ``None``."""
    found = _GENERIC.fullmatch(member.strip())
    if found is None:
        return None
    return found["origin"], [part.strip() for part in _split(found["arguments"])]


def _split(arguments: str) -> list[str]:
    """The arguments of a subscript, split at its top-level commas."""
    parts: list[str] = []
    depth = 0
    current: list[str] = []
    for character in arguments:
        if character in "[(":
            depth += 1
        elif character in "])":
            depth -= 1
        if character == "," and depth == 0:
            parts.append("".join(current))
            current = []
        else:
            current.append(character)
    parts.append("".join(current))
    return parts


def _item(member: str) -> str | None:
    """The annotation of what a caller writes into a collection or mapping member.

    The item of ``Sequence[X]``, ``tuple[X, ...]`` or ``frozenset[X]``, and the
    key of ``Mapping[X, Y]``; ``None`` for any other member.
    """
    parsed = _generic(member)
    if parsed is None:
        return None
    origin, arguments = parsed
    if origin in _MAPPINGS and len(arguments) == 2:
        return arguments[0]
    if origin in {"tuple", "Tuple"}:
        homogeneous = len(arguments) == 2 and arguments[1] == "..."
        return arguments[0] if homogeneous else None
    if origin in _COLLECTIONS and len(arguments) == 1:
        return arguments[0]
    return None


def takes_any_strings(annotation: str) -> bool:
    """Whether an annotation lets a collection of any strings through.

    A ``Sequence[str]``, ``Iterable[str]``, ``tuple[str, ...]``, ``set[str]``
    or ``frozenset[str]``, or a ``Mapping[str, ...]`` whose keys a caller
    writes, alone or in a union: ``free_sides: str | Iterable[str]`` takes the
    choice one string at a time as surely as ``str`` takes one.
    """
    return any(_item(member) in _STRING_MEMBERS for member in _members(annotation))


def _inner(member: str) -> list[str]:
    """What a caller writes inside one collection or mapping member.

    The values of ``Mapping[X, Y]``, the item of ``Sequence[X]`` or
    ``tuple[X, ...]`` and each member of a fixed ``tuple[X, Y]``; nothing for
    any other member.
    """
    parsed = _generic(member)
    if parsed is None:
        return []
    origin, arguments = parsed
    if origin in _MAPPINGS and len(arguments) == 2:
        return [arguments[1]]
    if origin in {"tuple", "Tuple"}:
        return [argument for argument in arguments if argument != "..."]
    if origin in _COLLECTIONS and len(arguments) == 1:
        return arguments
    return []


def takes_nested_strings(annotation: str) -> bool:
    """Whether a caller writes any strings below the top level of an annotation.

    The keys of the inner mapping of ``Mapping[int, Mapping[str, float]]``,
    the items of the inner sequence of ``Sequence[Sequence[str]]``, at any
    depth. The code evidence follows a collection's items and a mapping's
    keys one level down and no further, so a string held deeper is called a
    choice without it: it takes its ``Literal``, or :data:`OPEN` says why it
    is open.
    """
    return any(
        takes_any_strings(inner) or takes_nested_strings(inner)
        for member in _members(annotation)
        for inner in _inner(member)
    )


#: What a string below the top level of an annotation is called by.
NESTED = "a string below the top level of what a caller writes, not followed"


def enum_beside(annotation: str, module: ModuleType | None) -> list[str]:
    """The evidence that a ``str`` stands beside an ``Enum`` of the options.

    ``RoadSurface | str`` takes the members or the strings they stand for: the
    string half is the same closed set, written out as text.
    """
    namespace = vars(module) if module is not None else {}
    return [
        f"a str beside the Enum {member}"
        for member in _members(annotation)
        if isinstance(namespace.get(member), type)
        and issubclass(namespace[member], enum.Enum)
    ]


def _bare(node: ast.expr) -> ast.expr:
    """*node* without the calls that only clean up a text around it."""
    while isinstance(node, ast.Call):
        if (
            isinstance(node.func, ast.Name)
            and node.func.id == "str"
            and len(node.args) == 1
        ):
            node = node.args[0]
        elif isinstance(node.func, ast.Attribute) and node.func.attr in _NORMALISERS:
            node = node.func.value
        else:
            break
    return node


#: Private helpers that say what a value holds, by a word of their own,
#: rather than hand the value back cleaned up: ``_misread_member(x)`` answers
#: ``"bytearray"``, ``"nesting"`` or ``None`` for whatever *x* is, so a
#: comparison of what it returns with a text compares no value of *x*.
_CLASSIFYING_HELPERS = frozenset({"_misread_member"})


def _derived_from(value: ast.expr, matches: Callable[[ast.expr], bool]) -> bool:
    """Whether an assigned *value* is the target, cleaned up, resolved or held.

    The target itself through the calls that only clean it up, an alias
    lookup ``ALIASES.get(name, name)``, a private helper handed the target
    first (``_normalise(name, ALIASES, "name")``), or the strings of the
    target held in another container: ``tuple(sides)``, ``set(sides)``, a
    comprehension that copies each item (``{str(d) for d in limits}``) or
    the one-item ``(side,)`` a bare string becomes, on either branch of a
    conditional expression.
    """
    if matches(value):
        return True
    if isinstance(value, ast.Call) and value.args and matches(value.args[0]):
        name = _call_name(value)
        if name in _CLASSIFYING_HELPERS:
            return False
        return name == "get" or name.startswith("_") or _holds_items(value)
    if isinstance(value, ast.Call) and _holds_items(value):
        return _derived_from(value.args[0], matches)
    if isinstance(value, ast.IfExp):
        # ``(x,) if isinstance(x, str) else tuple(x)``: one name or several.
        return _derived_from(value.body, matches) or _derived_from(
            value.orelse, matches
        )
    if isinstance(value, ast.Tuple | ast.List | ast.Set):
        return any(matches(element) for element in value.elts)
    if isinstance(value, ast.SetComp | ast.ListComp | ast.GeneratorExp):
        return _copies_items(value, matches)
    return False


def _copies_items(
    value: ast.SetComp | ast.ListComp | ast.GeneratorExp,
    matches: Callable[[ast.expr], bool],
) -> bool:
    """Whether a comprehension holds the target's items, each cleaned up.

    ``{str(direction) for direction in limits}`` or ``[s.lower() for s in
    sides]``: one loop over the target (its keys, for a mapping) whose element
    is the loop variable through the calls that only clean up a text.
    """
    if len(value.generators) != 1:
        return False
    generator = value.generators[0]
    element = _bare(value.elt)
    return (
        isinstance(generator.target, ast.Name)
        and isinstance(element, ast.Name)
        and element.id == generator.target.id
        and matches(_held(_keys_of(generator.iter)))
    )


def _keys_of(node: ast.expr) -> ast.expr:
    """*node* without a ``.keys()`` that only reads a mapping's keys."""
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "keys"
        and not node.args
        and not node.keywords
    ):
        return node.func.value
    return node


def _holds_items(node: ast.Call) -> bool:
    """Whether a call only holds the items of its one argument.

    ``set(x)``, ``tuple(x)``, ``sorted(x)`` and ``dict.fromkeys(x)``, which
    keeps the strings of ``x`` as its keys, in their order, once each.
    """
    if len(node.args) != 1 or node.keywords:
        return False
    if isinstance(node.func, ast.Name):
        return node.func.id in _CONTAINERS
    return (
        isinstance(node.func, ast.Attribute)
        and node.func.attr == "fromkeys"
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "dict"
    )


def _held(node: ast.expr) -> ast.expr:
    """*node* without a call that only holds its items: ``set(x)`` is ``x``."""
    while isinstance(node, ast.Call) and _holds_items(node):
        node = node.args[0]
    return node


class _Binding(NamedTuple):
    """An assignment that binds a value: its targets, the value, and the
    annotation it is written with, ``None`` for a plain one.
    """

    targets: list[ast.expr]
    value: ast.expr
    annotation: ast.expr | None


def _bindings(tree: ast.AST) -> Iterator[_Binding]:
    """Every assignment in *tree* that binds a value.

    ``given: tuple[Side, ...] = (side,)`` binds ``given`` to the same value as
    ``given = (side,)``, so a reader of locals reads both; an annotation
    with no value (``given: tuple[Side, ...]``) binds nothing.
    """
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            yield _Binding(node.targets, node.value, None)
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            yield _Binding([node.target], node.value, node.annotation)


def _one_name(binding: _Binding) -> str | None:
    """The name a binding of one plain name binds, else ``None``."""
    target = _one_target(binding)
    return None if target is None else target.id


def _one_target(binding: _Binding) -> ast.Name | None:
    """The one plain name a binding binds, else ``None``."""
    if len(binding.targets) == 1 and isinstance(binding.targets[0], ast.Name):
        return binding.targets[0]
    return None


#: A name as Python scopes it: its spelling and the scope of the tree that
#: binds it, ``None`` for one the tree reads from the module or no scope of
#: it binds.
type _Bound = tuple[str, ast.AST | None]


def _bound_at(tree: ast.AST, node: ast.Name) -> _Bound:
    """The name read or written at *node*, with the scope whose binding of it
    the access reaches (:func:`ast_scan.binding_of`): a comprehension's
    variable, a lambda's or a nested function's parameter is another name
    than the function's of the same spelling.
    """
    return node.id, binding_of(tree, node, node.id)[1]


def _named(tree: ast.AST, names: Set[_Bound]) -> Callable[[ast.expr], bool]:
    """A predicate for a name of *names*, read where its own scope binds it.

    *names* is read at each call, so a set that grows is followed.
    """

    def matches(node: ast.expr) -> bool:
        return (
            isinstance(node, ast.Name)
            and any(node.id == name for name, _ in names)
            and _bound_at(tree, node) in names
        )

    return matches


def _following(
    tree: ast.AST, is_target: Callable[[ast.expr], bool]
) -> Callable[[ast.expr], bool]:
    """*is_target* widened to the cleaned-up text and the locals bound from it.

    A local is the name its own scope binds: one of the same spelling that a
    comprehension, a lambda or a nested function binds is another.
    """
    names: set[_Bound] = set()
    bound = _named(tree, names)

    def matches(node: ast.expr) -> bool:
        node = _bare(node)
        return is_target(node) or bound(node)

    changed = True
    while changed:
        changed = False
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Assign)
                and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
            ):
                written, value = node.targets[0], node.value
            elif (
                isinstance(node, ast.AnnAssign)
                and isinstance(node.target, ast.Name)
                and node.value is not None
            ):
                written, value = node.target, node.value
            else:
                continue
            key = _bound_at(tree, written)
            if key not in names and _derived_from(value, matches):
                names.add(key)
                changed = True
    return matches


def _module_constants(module: ModuleType | None) -> dict[str, ast.expr]:
    """The module-level assignments of *module*, by name, as expressions.

    A constant the module imports from another module of the package
    (``from .fdtd import _SIDES``) is the expression it is assigned there.
    """
    if module is None:
        return {}
    return dict(_constants_of(module.__name__))


#: How many imports deep a module's constants are followed.
_IMPORT_DEPTH = 3


def _assigned(node: ast.stmt) -> list[tuple[str, ast.expr]]:
    """The names a module-level assignment binds, each with its value.

    ``X = ...``, ``X: T = ...`` and the ``type X = ...`` of an alias.
    """
    if isinstance(node, ast.TypeAlias) and isinstance(node.name, ast.Name):
        return [(node.name.id, node.value)]
    if isinstance(node, ast.Assign):
        return [
            (target.id, node.value)
            for target in node.targets
            if isinstance(target, ast.Name)
        ]
    if (
        isinstance(node, ast.AnnAssign)
        and isinstance(node.target, ast.Name)
        and node.value is not None
    ):
        return [(node.target.id, node.value)]
    return []


def _import_source(node: ast.ImportFrom, package: str) -> str | None:
    """The module of the package a ``from ... import`` reads, or None for one
    outside the package or a relative import that resolves to nothing.
    """
    try:
        source = importlib.util.resolve_name(
            "." * node.level + (node.module or ""), package
        )
    except ValueError:
        return None
    return source if source.startswith("phonometry") else None


@functools.cache
def _parsed_module(module_name: str) -> tuple[ModuleType, ast.Module, str] | None:
    """The imported module *module_name*, its parsed source and its package,
    or None when it cannot be imported or its source cannot be read.

    A module of the package imported only under ``TYPE_CHECKING`` is not
    loaded yet: it is imported here, or the readers cached on this keep it
    empty whatever runs later. Parsed once, whatever reads it: the program's
    bindings and the type checker's are read from the one tree
    (:func:`_read_module`).
    """
    module = sys.modules.get(module_name)
    if module is None and module_name.startswith("phonometry"):
        try:
            module = importlib.import_module(module_name)
        except ImportError:
            module = None
    if module is None:
        return None
    try:
        tree = ast.parse(inspect.getsource(module))
    except (OSError, TypeError, SyntaxError):
        return None
    return module, tree, module.__package__ or module_name.rpartition(".")[0]


def _imported_constants(
    node: ast.ImportFrom, package: str, depth: int, *, annotations: bool = False
) -> list[tuple[str, ast.expr]]:
    """The constants a ``from ... import`` of the package brings in, by the
    name the importing module gives them.
    """
    source = _import_source(node, package)
    if source is None:
        return []
    imported = _constants_of(source, depth + 1, annotations=annotations)
    return [
        (alias.asname or alias.name, imported[alias.name])
        for alias in node.names
        if alias.name in imported
    ]


def _module_statements(body: list[ast.stmt]) -> Iterator[ast.stmt]:
    """The statements of a module body, those of every compound statement's
    blocks included (:func:`ast_scan.block_statements`): an alias or an
    import under ``if TYPE_CHECKING:`` or in a ``try`` is the module's as
    surely as one written at the top.
    """
    for node in body:
        if isinstance(node, COMPOUND_STATEMENTS):
            yield from _module_statements(block_statements(node))
        else:
            yield node


def _standing(
    tree: ast.Module, *, annotations: bool = False
) -> dict[str, list[ast.AST]]:
    """Each name a module binds, with the bindings of it that may stand once
    the module has run (:func:`ast_scan.standing_bindings`): of those at the
    top of the module the later of two in a row and either of two in the
    branches of a ``try`` or an ``if``, and whatever a function inside it
    binds the name to under ``global``.

    A value is what the program holds, the ``else`` of an ``if TYPE_CHECKING:``
    block; with *annotations*, what an annotation names is what the type
    checker reads, the block.
    """
    return standing_bindings(tree, annotations=annotations)


@functools.cache
def _read_module(
    module_name: str, *, annotations: bool = False
) -> tuple[ModuleType, ast.Module, str, dict[str, list[ast.AST]]] | None:
    """:func:`_parsed_module` with the bindings that stand in it
    (:func:`_standing`), read once for each module whatever reads it.
    """
    parsed = _parsed_module(module_name)
    if parsed is None:
        return None
    module, tree, package = parsed
    return module, tree, package, _standing(tree, annotations=annotations)


def _assignments(tree: ast.Module) -> dict[ast.AST, ast.stmt]:
    """Each node of an assignment at the top of a module, with the assignment."""
    return {
        node: statement
        for statement in _module_statements(tree.body)
        if isinstance(statement, ast.Assign | ast.AnnAssign | ast.TypeAlias)
        for node in ast.walk(statement)
    }


def _agreed(values: list[ast.expr | None]) -> ast.expr | None:
    """The one expression *values* all read as.

    None when one is missing or two differ.
    """
    first = values[0] if values else None
    if first is None:
        return None
    spelled = ast.dump(first)
    return (
        first if all(v is not None and ast.dump(v) == spelled for v in values) else None
    )


@functools.cache
def _constants_of(
    module_name: str, depth: int = 0, *, annotations: bool = False
) -> MappingProxyType[str, ast.expr]:
    """The constants *module_name* binds as it is imported, by name.

    Each assignment's value, and each constant an import from the package
    brings in (:func:`_imported_constants`), read from the bindings of the
    name that may stand once the module has run (:func:`_standing`): of two
    in a row the later, as Python leaves it, so an import of anything else
    or a ``def`` after a constant takes the name from it. Two that may each
    stand, in the branches of a ``try`` or an ``if``, give the name a value
    only when they agree. *annotations* reads what a type checker reads, for
    an alias.

    A name of the module an assignment's value reads is what it held where
    the assignment runs: those of its bindings at the top of the module that
    may stand there (:func:`ast_scan.held_before`), and each a function makes
    under ``global``, which may have run at any time; what an
    ``if TYPE_CHECKING:`` block holds never runs, and is none of them.
    ``ALLOWED = KINDS`` holds the table ``KINDS`` names there, whatever a
    later assignment binds ``KINDS`` to. A name the module binds once, or not
    at all, holds there what it holds once the module has run, and is read as
    it was.
    """
    read = _read_module(module_name, annotations=annotations)
    if read is None:
        return MappingProxyType({})
    module, tree, package, standing = read
    assignments = _assignments(tree)
    imported: dict[ast.AST, dict[str, ast.expr]] = {}
    checker = for_the_type_checker(tree)
    top = bindings_by_name(tree)
    inside = global_bindings(tree)

    def value(
        node: ast.AST, name: str, seen: frozenset[str] = frozenset()
    ) -> ast.expr | None:
        if isinstance(node, ast.ImportFrom) and depth < _IMPORT_DEPTH:
            if node not in imported:
                imported[node] = dict(
                    _imported_constants(node, package, depth, annotations=annotations)
                )
            return imported[node].get(name)
        statement = assignments.get(node)
        assigned = dict(_assigned(statement)).get(name) if statement else None
        if assigned is None or annotations:
            return assigned
        return as_written(assigned, seen | {name})

    def as_written(expr: ast.expr, seen: frozenset[str]) -> ast.expr:
        """*expr* with each name of the module it reads that held another
        binding where *expr* is written than once the module has run
        replaced by what it held there; by nothing the guard reads when the
        bindings there disagree.
        """
        by: dict[int, ast.expr] = {}
        for read in ast.walk(expr):
            if (
                not isinstance(read, ast.Name)
                or not isinstance(read.ctx, ast.Load)
                or read.id in seen
                or read.id not in standing
            ):
                continue
            own = [n for n in top.get(read.id, ()) if id(n) not in checker]
            sent = [n for n in inside.get(read.id, ()) if id(n) not in checker]
            if len(own) + len(sent) < 2:
                continue
            if binding_of(tree, read, read.id)[1] not in {None, tree}:
                continue
            here = [*held_before(tree, own, read), *sent]
            if not here or {id(node) for node in here} == {
                id(node) for node in standing[read.id]
            }:
                continue
            held = _agreed([value(node, read.id, seen) for node in here])
            by[id(read)] = held if held is not None else ast.Constant(value=None)
        return typing.cast("ast.expr", _replaced(expr, by)) if by else expr

    found: dict[str, ast.expr] = {}
    for name, nodes in standing.items():
        agreed = _agreed([value(node, name) for node in nodes])
        if agreed is not None:
            found[name] = agreed
    _read_frozen_tables(found, vars(module))
    return MappingProxyType(found)


def _replaced(node: ast.AST, by: Mapping[int, ast.expr]) -> ast.AST:
    """A copy of *node* with each node under it whose id *by* holds replaced
    by the expression it gives; *node* itself, shared, when it holds none of
    them, so the module's own tree is never written into.
    """
    if id(node) in by:
        return by[id(node)]
    if not any(id(child) in by for child in ast.walk(node)):
        return node
    copied = copy.copy(node)
    for name, field in ast.iter_fields(node):
        if isinstance(field, ast.AST):
            setattr(copied, name, _replaced(field, by))
        elif isinstance(field, list):
            setattr(
                copied,
                name,
                [
                    _replaced(item, by) if isinstance(item, ast.AST) else item
                    for item in field
                ],
            )
    return copied


def _read_frozen_tables(
    found: dict[str, ast.expr], namespace: dict[str, object]
) -> None:
    """Replace each constant of *found* the source builds with code by its value.

    Only a constant whose expression holds no strings :func:`strings_of` can
    read, and only when the running module holds a frozen table under its name
    (:func:`_runtime_table`).
    """
    for name, value in list(found.items()):
        if strings_of(value, found):
            continue
        held = _runtime_table(namespace.get(name))
        if held is not None:
            found[name] = held


#: How many tables deep a table of tables is spelled out from its value.
_TABLE_DEPTH = 2


def _runtime_table(value: object, depth: int = 0) -> ast.expr | None:
    """A frozen table of strings the source builds with code, as its value reads.

    ``MappingProxyType({**_rows(...)})`` names its keys only when it runs; a
    published table is frozen (a ``MappingProxyType``, a ``tuple`` or a
    ``frozenset``), so its keys or items are read off the imported module and
    spelled as the display that would hold them. A mutable ``dict`` is left
    alone: a cache or a registry fills one as the program runs.
    """
    if depth > _TABLE_DEPTH:
        return None
    if (
        isinstance(value, MappingProxyType)
        and value
        and all(isinstance(key, str) for key in value)
    ):
        return ast.Dict(
            keys=[ast.Constant(value=key) for key in value],
            values=[
                _runtime_table(item, depth + 1) or ast.Constant(value=None)
                for item in value.values()
            ],
        )
    if (
        isinstance(value, tuple | frozenset)
        and value
        and all(isinstance(item, str) for item in value)
    ):
        items = sorted(value) if isinstance(value, frozenset) else list(value)
        return ast.Tuple(
            elts=[ast.Constant(value=item) for item in items], ctx=ast.Load()
        )
    return None


#: How many names, calls and subscripts deep a set of strings is resolved.
_STRINGS_DEPTH = 6


def strings_of(
    node: ast.expr | None, constants: Mapping[str, ast.expr], depth: int = 0
) -> tuple[str, ...]:
    """The string options an expression holds, or ``()`` when it holds none.

    A tuple, list or set of string constants, the string keys of a dict, a
    call wrapping one of those (``frozenset(...)``, ``MappingProxyType(...)``),
    a name bound to one of those (a module constant, or a local the caller
    adds to *constants*), a conditional expression both of whose branches
    hold one (``_SIDES if strict else ("top",)``), and one table of a table of
    tables (``_TABLES[kind]``), read as the keys any of its tables holds.
    """
    if node is None or depth > _STRINGS_DEPTH:
        return ()
    if isinstance(node, ast.Tuple | ast.List | ast.Set):
        return _display_strings(node.elts, constants, depth)
    if isinstance(node, ast.Dict):
        return tuple(
            text for key in node.keys if (text := _key_text(key, constants)) is not None
        )
    if isinstance(node, ast.Call) and node.args:
        return strings_of(node.args[0], constants, depth + 1)
    if isinstance(node, ast.Name) and node.id in constants:
        return strings_of(constants[node.id], constants, depth + 1)
    return _picked_strings(node, constants, depth)


def _display_strings(
    elements: list[ast.expr], constants: Mapping[str, ast.expr], depth: int
) -> tuple[str, ...]:
    """The strings a tuple, list or set display holds, or ``()``.

    Each item is a string written in place or a starred set of strings
    (``(*_SINGLE, *_ALIASES)`` holds the items of one and the keys of the
    other); one item of another kind makes the display no set of strings.
    """
    values: list[str] = []
    for element in elements:
        if isinstance(element, ast.Constant) and isinstance(element.value, str):
            values.append(element.value)
            continue
        held = (
            strings_of(element.value, constants, depth + 1)
            if isinstance(element, ast.Starred)
            else ()
        )
        if not held:
            return ()
        values.extend(held)
    return tuple(values)


def _key_text(key: ast.expr | None, constants: Mapping[str, ast.expr]) -> str | None:
    """The string a dict display key holds: written in place, or a module
    constant bound to one (``{_DNT_A: ...}`` with ``_DNT_A = "DnT,A"``).
    """
    if isinstance(key, ast.Name) and key.id in constants:
        key = constants[key.id]
    if isinstance(key, ast.Constant) and isinstance(key.value, str):
        return key.value
    return None


def _picked_strings(
    node: ast.expr, constants: Mapping[str, ast.expr], depth: int
) -> tuple[str, ...]:
    """The strings of a table picked when the code runs, or ``()``.

    One branch of a conditional expression both of whose branches hold
    strings, or one table of a table of tables (:func:`_keys_of_tables`).
    """
    if isinstance(node, ast.IfExp):
        body = strings_of(node.body, constants, depth + 1)
        orelse = strings_of(node.orelse, constants, depth + 1)
        return tuple(dict.fromkeys(body + orelse)) if body and orelse else ()
    if isinstance(node, ast.Subscript):
        return _keys_of_tables(node.value, constants, depth + 1)
    return ()


def _dict_display(
    node: ast.expr, constants: Mapping[str, ast.expr], depth: int
) -> ast.Dict | None:
    """The dict display a name or a wrapping call stands for, or ``None``."""
    while depth <= _STRINGS_DEPTH:
        if isinstance(node, ast.Dict):
            return node
        if isinstance(node, ast.Name) and node.id in constants:
            node = constants[node.id]
        elif isinstance(node, ast.Call) and node.args:
            node = node.args[0]
        else:
            return None
        depth += 1
    return None


def _keys_of_tables(
    node: ast.expr, constants: Mapping[str, ast.expr], depth: int
) -> tuple[str, ...]:
    """The keys of the tables a table of tables holds, all of them together.

    ``_BUDGET_TABLES[field]`` is one of the tables ``_BUDGET_TABLES`` maps to,
    so a key is closed when every one of them holds strings; the union is the
    set a caller may pick from, whichever table is picked.
    """
    table = _dict_display(node, constants, depth)
    if table is None or not table.values:
        return ()
    keys: list[str] = []
    for value in table.values:
        held = strings_of(value, constants, depth + 1)
        if not held:
            return ()
        keys.extend(held)
    return tuple(dict.fromkeys(keys))


def _call_name(node: ast.Call) -> str:
    if isinstance(node.func, ast.Name):
        return node.func.id
    if isinstance(node.func, ast.Attribute):
        return node.func.attr
    return ""


def _validator_functions() -> tuple[object, ...]:
    """The shared checks :data:`VALIDATORS` names, as the functions they are."""
    from phonometry._i18n import check_language
    from phonometry._internal.validation import check_engine, require_choice

    return (require_choice, check_language, check_engine)


def _names_for_call(
    node: ast.Call,
    namespace: Mapping[str, object],
    tree: ast.AST,
    module_name: str | None,
) -> Mapping[str, object] | None:
    """The names the first name of a call is read in, where *tree*'s function makes it.

    Looked up as Python looks it up (:func:`ast_scan.binding_of`), from the
    scope the call runs in out to the function: ``None`` when a scope binds
    it by a parameter, a value it stores or a function or a class it
    defines, which reaches what the function put there, never a function of
    its module of the same name; the imports of the scope that imports it,
    those that may stand for it at the call (:func:`_imports_at`); and the
    module's own names when no scope binds it, or one declares it
    ``global``. What a function, a class or a comprehension inside the
    function binds or imports for itself hides nothing outside it. A module
    that is not loaded is read in *namespace*.
    """
    head: ast.expr = node.func
    while isinstance(head, ast.Attribute):
        head = head.value
    if not isinstance(head, ast.Name):
        return namespace
    root = tree.body[0] if isinstance(tree, ast.Module) and tree.body else tree
    how, scope = binding_of(root, node, head.id)
    if how in {"definition", "binding"}:
        return None
    if how == "import" and scope is not None and module_name is not None:
        return _imports_at(scope, node, head.id, module_name)
    module = _module_names(module_name) if module_name else {}
    return module or namespace


def _calls_a_validator(
    node: ast.Call, function: ast.AST | None, module_name: str
) -> bool:
    """:func:`_is_validator` for a call written in *function* of *module_name*.

    The names are read in the module and in what *function* imports itself.
    """
    if _call_name(node) not in VALIDATORS:
        return False
    if function is None:
        empty = ast.Module(body=[], type_ignores=[])
        return _is_validator(node, _module_names(module_name), empty, module_name)
    return _is_validator(
        node, _names_read_by(function, module_name), function, module_name
    )


@functools.lru_cache(maxsize=256)
def _names_read_by(function: ast.AST, module_name: str) -> Mapping[str, object]:
    """The names *function* of *module_name* reads: its own imports, then its module's.

    Kept for the last functions read, which are read whole one after another.
    """
    own = _local_imports(function, module_name)
    return collections.ChainMap(own, _module_names(module_name))


@functools.cache
def _module_names(module_name: str) -> dict[str, object]:
    """The names the module *module_name* binds: its namespace itself, read only."""
    module = sys.modules.get(module_name)
    return vars(module) if module is not None else {}


def _is_validator(
    node: ast.Call,
    namespace: Mapping[str, object],
    tree: ast.AST,
    module_name: str | None = None,
) -> bool:
    """Whether *node* calls one of the shared checks, by the function its name reaches.

    Never by the last part of its name alone: a method of another object, a
    function imported under the name and a name the function binds itself
    (:func:`_names_for_call`) check nothing, though each is called
    ``require_choice``.
    """
    if _call_name(node) not in VALIDATORS:
        return False
    names = _names_for_call(node, namespace, tree, module_name)
    if names is None:
        return False
    found = _named_object(node.func, names)
    return any(found is check for check in _validator_functions())


#: The set methods that keep what is not, or say whether all is, in a set of
#: strings: ``set(sides).difference(SIDES)``, ``set(sides).issubset(SIDES)``.
_SET_TESTS = frozenset({"difference", "issubset"})

_SUBSET = "a subset of a set of strings"


def _set_call_evidence(
    node: ast.Call,
    is_target: Callable[[ast.expr], bool],
    constants: dict[str, ast.expr],
) -> list[str]:
    """What a set method call says of the target's strings."""
    if not (isinstance(node.func, ast.Attribute) and node.args):
        return []
    owner, argument = node.func.value, node.args[0]
    if (
        node.func.attr in _SET_TESTS
        and is_target(_held(owner))
        and strings_of(argument, constants)
    ):
        return [_SUBSET]
    if (
        node.func.attr == "issuperset"
        and strings_of(owner, constants)
        and is_target(_held(argument))
    ):
        return [_SUBSET]
    return []


def _text_evidence(
    operator: ast.cmpop, right: ast.expr, constants: dict[str, ast.expr]
) -> list[str]:
    """What ``target <operator> right`` says of the target's text."""
    if isinstance(operator, ast.In | ast.NotIn) and strings_of(right, constants):
        return ["'in' a set of strings"]
    # An empty text is no option: ``label == ""`` asks whether one was
    # written at all.
    if (
        isinstance(operator, ast.Eq | ast.NotEq)
        and isinstance(right, ast.Constant)
        and isinstance(right.value, str)
        and right.value
    ):
        return [f"== {right.value!r}"]
    return []


def _subset_evidence(
    left: ast.expr,
    operator: ast.cmpop,
    right: ast.expr,
    is_target: Callable[[ast.expr], bool],
    constants: dict[str, ast.expr],
) -> bool:
    """Whether ``left <operator> right`` tests the target's strings as a
    subset of a set of strings (``set(sides) <= SIDES``).
    """
    if isinstance(operator, ast.LtE | ast.Lt):
        return is_target(_held(left)) and bool(strings_of(right, constants))
    if isinstance(operator, ast.GtE | ast.Gt):
        return bool(strings_of(left, constants)) and is_target(_held(right))
    return False


def _looked_for(
    left: ast.expr,
    operator: ast.cmpop,
    right: ast.expr,
    is_target: Callable[[ast.expr], bool],
) -> list[str]:
    """``"top" in sides``: one string looked for among the target's items."""
    if (
        isinstance(operator, ast.In | ast.NotIn)
        and isinstance(left, ast.Constant)
        and isinstance(left.value, str)
        and is_target(right)
    ):
        return [f"{left.value!r} 'in' it"]
    return []


def _comparison_evidence(
    node: ast.Compare,
    is_target: Callable[[ast.expr], bool],
    constants: dict[str, ast.expr],
    *,
    collection: bool,
) -> list[str]:
    """What one comparison says of the target, pair by pair."""
    found: list[str] = []
    left = node.left
    for operator, right in zip(node.ops, node.comparators, strict=True):
        if is_target(left):
            found.extend(_text_evidence(operator, right, constants))
        if _subset_evidence(left, operator, right, is_target, constants):
            found.append(_SUBSET)
        if collection:
            found.extend(_looked_for(left, operator, right, is_target))
        left = right
    return found


def _item_names(tree: ast.AST, is_target: Callable[[ast.expr], bool]) -> set[_Bound]:
    """The names a loop or a comprehension binds to each item of the target,
    each with the scope that binds it (:func:`_bound_at`).

    ``for side in sides``, ``[f for f in fields]``, ``for i, side in
    enumerate(sides)`` and, for a mapping, the key of ``for key, value in
    levels.items()`` or ``for key in levels.keys()``. A comprehension's
    variable is its own: a name of the same spelling elsewhere is another.
    """
    names: set[_Bound] = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.For | ast.AsyncFor | ast.comprehension):
            continue
        source, bound = node.iter, node.target
        position = 0
        if (
            isinstance(source, ast.Call)
            and isinstance(source.func, ast.Attribute)
            and source.func.attr in {"items", "keys"}
            and not source.args
        ):
            source = source.func.value
        elif (
            isinstance(source, ast.Call)
            and isinstance(source.func, ast.Name)
            and source.func.id == "enumerate"
            and source.args
        ):
            source, position = source.args[0], 1
        if not is_target(_held(source)):
            continue
        if isinstance(bound, ast.Tuple) and len(bound.elts) > position:
            bound = bound.elts[position]
        if isinstance(bound, ast.Name):
            names.add(_bound_at(tree, bound))
    return names


def _local_tables(
    tree: ast.AST, constants: Mapping[str, ast.expr]
) -> dict[str, ast.expr]:
    """The locals of *tree* bound to a set of strings, by name.

    ``table = _BUDGET_TABLES[field]``, ``table = _SIDES if strict else
    ("top",)`` or ``options = tuple(_SIDES)``: a test against the local is a
    test against the strings it holds (:func:`strings_of`).
    """
    found: dict[str, ast.expr] = {}
    shadowed = _bound_in_two_scopes(tree)
    for node in ast.walk(tree):
        if not isinstance(node, ast.Assign | ast.AnnAssign):
            continue
        for name, value in _assigned(node):
            if strings_of(value, {**constants, **found}):
                # A spelling two scopes bind (the function and a
                # comprehension, a lambda or a nested function in it) names
                # two values, and a test against it is read against neither.
                found.setdefault(name, _NO_STRINGS if name in shadowed else value)
    return found


#: What a local stands for when it holds strings in one scope and something
#: else in another of the same function: no set of strings.
_NO_STRINGS: ast.expr = ast.Constant(value=None)


def _bound_in_two_scopes(tree: ast.AST) -> set[str]:
    """The spellings more than one scope of *tree* binds as its own: the
    function, a comprehension, a lambda, a nested function or a class body.
    """
    seen: set[str] = set()
    twice: set[str] = set()
    for scope in ast.walk(tree):
        if not isinstance(scope, _SCOPES + _COMPREHENSIONS):
            continue
        names = own_names(scope)
        own = {
            name
            for name in (
                *names.parameters,
                *names.defined,
                *names.imported,
                *names.stored,
                *names.annotated,
            )
            if names.binds(name)
        }
        twice |= own & seen
        seen |= own
    return twice


def code_evidence(
    tree: ast.AST,
    is_target: Callable[[ast.expr], bool],
    constants: dict[str, ast.expr],
    *,
    module_name: str,
    collection: bool = False,
) -> list[str]:
    """What in *tree*, a function of *module_name*, treats the target as one
    of a fixed set of strings.

    A shared check counts by the function its name reaches in *tree* and its
    module (:func:`_calls_a_validator`), never by the last part of its name:
    ``registry.require_choice(mode, ...)`` says nothing of ``mode``.

    A *collection* of strings is one when what is left of it once a set of
    strings is taken away is refused (``set(sides) - set(SIDES)``), when it
    is tested as a subset of one (``set(sides) <= SIDES``,
    ``.issubset(SIDES)``), or when one string is looked for in it
    (``"top" in sides``). The set of strings may be held in a local of
    *tree* (:func:`_local_tables`) as well as written in place.
    """
    found: list[str] = []
    constants = {**constants, **_local_tables(tree, constants)}
    is_target = _following(tree, is_target)
    items = _item_names(tree, is_target) if collection else set()
    if items:
        found.extend(
            f"each item {evidence}"
            for evidence in code_evidence(
                tree,
                _named(tree, items),
                constants,
                module_name=module_name,
            )
        )
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            name = _call_name(node)
            if (
                node.args
                and is_target(node.args[0])
                and _calls_a_validator(node, tree, module_name)
            ):
                found.append(f"{name}()")
            if (
                name == "get"
                and isinstance(node.func, ast.Attribute)
                and node.args
                and is_target(node.args[0])
                and strings_of(node.func.value, constants)
            ):
                found.append("a lookup by key")
            found.extend(_set_call_evidence(node, is_target, constants))
        elif isinstance(node, ast.Compare):
            found.extend(
                _comparison_evidence(node, is_target, constants, collection=collection)
            )
        elif (
            isinstance(node, ast.BinOp)
            and isinstance(node.op, ast.Sub)
            and is_target(_held(node.left))
            and strings_of(node.right, constants)
        ):
            found.append("a set difference with a set of strings")
        elif (
            isinstance(node, ast.Subscript)
            and is_target(node.slice)
            and strings_of(node.value, constants)
        ):
            found.append("a lookup by key")
        elif isinstance(node, ast.Match) and is_target(node.subject):
            found.append("a match on strings")
    return found


#: How many calls deep a parameter passed on untouched is followed.
_PASS_DEPTH = 6


def _local_imports(
    tree: ast.AST, module_name: str, *, own: bool = False
) -> dict[str, object]:
    """The names a function body imports itself, resolved to their objects.

    Those of the functions written inside it too, whose calls are read as
    the function's; with *own*, those of its own scope alone
    (:func:`ast_scan.scope_nodes`), what a call written in it reads.
    """
    module = sys.modules.get(module_name)
    package = getattr(module, "__package__", None) or module_name.rpartition(".")[0]
    found: dict[str, object] = {}
    for node in scope_nodes(tree) if own else ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(_plain_imports(node))
        elif isinstance(node, ast.ImportFrom):
            found.update(_from_imports(node, package))
    return found


def _imports_at(
    scope: ast.AST, node: ast.AST, name: str, module_name: str
) -> Mapping[str, object] | None:
    """What the imports of *name* that *scope* makes, and that may stand for it
    at *node* (:func:`ast_scan.live_bindings`), bind it to; ``None`` when two
    of them bind it to different objects, which the call may reach either.
    """
    imports = sorted(
        (
            statement
            for statement in scope_nodes(scope)
            if isinstance(statement, ast.Import | ast.ImportFrom)
            and name in imported_names(statement)
        ),
        key=lambda statement: (statement.lineno, statement.col_offset),
    )
    found = [
        _local_imports(ast.Module(body=[statement], type_ignores=[]), module_name)
        for statement in live_bindings(scope, imports, node)
    ]
    objects = {id(names.get(name)) for names in found}
    return found[-1] if len(objects) == 1 else None


def _plain_imports(node: ast.Import) -> dict[str, object]:
    """What an ``import`` binds, by name: ``import a.b as c`` binds ``c`` to
    the module ``a.b``, ``import a.b`` binds ``a`` to the package ``a``.
    """
    found: dict[str, object] = {}
    for alias in node.names:
        try:
            imported = importlib.import_module(alias.name)
        except ImportError:
            continue
        if alias.asname:
            found[alias.asname] = imported
        else:
            top = alias.name.partition(".")[0]
            found[top] = sys.modules.get(top)
    return found


def _from_imports(node: ast.ImportFrom, package: str) -> dict[str, object]:
    """What a ``from ... import`` binds, by name, read from *package* when relative."""
    source = "." * node.level + (node.module or "")
    try:
        imported = importlib.import_module(importlib.util.resolve_name(source, package))
    except (ImportError, ValueError):
        return {}
    return {
        alias.asname or alias.name: getattr(imported, alias.name, None)
        for alias in node.names
    }


def _keyword_entries(value: ast.expr) -> tuple[dict[str, ast.expr], bool] | None:
    """The keywords a dict display or a ``dict(...)`` call binds, by name,
    each with the expression that fills it, and whether every one of them
    holds once the dict is built; ``None`` for any other value.

    Read in the order Python fills the dict: a ``**`` mapping, a positional
    mapping of ``dict(...)``, or a key no text spells, may fill a key written
    before it, so ``{"mode": mode, **overrides}`` holds ``mode`` only when
    ``overrides`` has no ``"mode"``; written before every entry, it fills
    only keys no entry names.
    """
    pairs: list[tuple[ast.expr | None, ast.expr]]
    if isinstance(value, ast.Dict):
        pairs = list(zip(value.keys, value.values, strict=True))
    elif isinstance(value, ast.Call) and _is_dict_call(value):
        pairs = [(None, argument) for argument in value.args]
        pairs.extend(
            (
                None if keyword.arg is None else ast.Constant(value=keyword.arg),
                keyword.value,
            )
            for keyword in value.keywords
        )
    else:
        return None
    entries: dict[str, ast.expr] = {}
    holds = True
    for key, item in pairs:
        if isinstance(key, ast.Constant) and isinstance(key.value, str):
            entries[key.value] = item
        elif entries and not isinstance(key, ast.Constant):
            holds = False
    return entries, holds


@functools.cache
def _changed_names(scope: ast.AST) -> frozenset[str]:
    """The names whose value *scope* may change after binding it, the
    functions and classes written inside it included.

    A name every read of which only looks into what it holds
    (:func:`_looks_into`) keeps what its binding put there: a dict spread
    with ``**``, read by key or through a method that changes nothing, or
    tested. Any other read may hand the value to something that writes into
    it: a call it is handed to, a list, a tuple or a dict it is put in,
    another name bound to it, a conditional expression or a loop that
    yields it. A name a function or a class written inside *scope* binds
    again with ``nonlocal`` (:func:`_rebound_inside`) holds what a call of
    it may have put there.
    """
    parents = _parents(scope)
    read_otherwise = {
        node.id
        for node in ast.walk(scope)
        if isinstance(node, ast.Name)
        and isinstance(node.ctx, ast.Load)
        and not _looks_into(node, parents)
    }
    return frozenset(read_otherwise) | _rebound_inside(scope)


def _looks_into(node: ast.Name, parents: Mapping[ast.AST, ast.AST]) -> bool:
    """Whether the read *node* only looks into what its name holds.

    A ``**`` spread into a call or a dict display, which copies the
    entries; an operand of a comparison or of ``in``; the receiver of a
    method that changes nothing (:data:`_PURE_METHODS`); a test
    (:func:`_tested`); and a lookup by key or by index, unless what it
    finds is written into in turn (``options["axle"]["side"] = "left"``,
    ``rows[0].append(gear)``).
    """
    parent = parents.get(node)
    if isinstance(parent, ast.keyword):
        return parent.arg is None
    if isinstance(parent, ast.Dict):
        return any(
            key is None and value is node
            for key, value in zip(parent.keys, parent.values, strict=True)
        )
    if isinstance(parent, ast.Compare):
        return True
    if isinstance(parent, ast.Attribute):
        return isinstance(parent.ctx, ast.Load) and parent.attr in _PURE_METHODS
    if isinstance(parent, ast.Subscript) and parent.value is node:
        found = parent
        while isinstance(found.ctx, ast.Load):
            above = parents.get(found)
            if not (isinstance(above, ast.Subscript) and above.value is found):
                break
            found = above
        if not isinstance(found.ctx, ast.Load):
            return False
        holder = parents.get(found)
        return not (
            isinstance(holder, ast.Attribute)
            and (
                not isinstance(holder.ctx, ast.Load) or holder.attr in _WRITING_METHODS
            )
        )
    return _tested(node, parents)


def _tested(node: ast.expr, parents: Mapping[ast.AST, ast.AST]) -> bool:
    """Whether *node* is read for its truth alone: the test of an ``if``, a
    ``while``, an ``assert``, a conditional expression or a comprehension's
    ``if``, the operand of ``not``, or an operand of ``and`` and ``or``
    read for its truth in turn.
    """
    parent = parents.get(node)
    if isinstance(parent, ast.If | ast.While | ast.Assert | ast.IfExp):
        return parent.test is node
    if isinstance(parent, ast.comprehension):
        return any(test is node for test in parent.ifs)
    if isinstance(parent, ast.UnaryOp):
        return isinstance(parent.op, ast.Not)
    if isinstance(parent, ast.BoolOp):
        return _tested(parent, parents)
    return False


@functools.cache
def _rebound_inside(scope: ast.AST) -> frozenset[str]:
    """The names a function or a class written inside *scope* declares
    ``nonlocal`` and binds again: what *scope* holds under one is what the
    last call of that function left there, if any ran.
    """
    names: set[str] = set()
    for node in ast.walk(scope):
        if node is scope or not isinstance(
            node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef
        ):
            continue
        declared = {
            name
            for part in scope_nodes(node)
            if isinstance(part, ast.Nonlocal)
            for name in part.names
        }
        if declared:
            names.update(declared & set().union(*map(_stored_names, node.body)))
    return frozenset(names)


def _spread_bindings(
    tree: ast.AST, read: ast.Name, call: ast.Call
) -> list[dict[str, ast.expr]]:
    """What the dict *read* names may hold where *call* spreads it with ``**``.

    The entries of each binding of the name that may stand at the call
    (:func:`ast_scan.held_before`), a dict display or a ``dict(...)`` call
    (:func:`_keyword_entries`); nothing known (an empty map) for any other
    binding, and for none. One whose entries may not all hold when the call
    runs is read as holding them or not: one a later ``**`` mapping fills,
    and the dict of a name the function changes after binding it
    (:func:`_changed_names`). The dict holds its entries as they were where
    it was built; a name an entry reads, bound again before the call, is
    another value than the call reads.
    """
    root = tree.body[0] if isinstance(tree, ast.Module) and tree.body else tree
    _, scope = binding_of(root, read, read.id)
    if scope is None:
        return [{}]
    live = held_before(scope, bindings_by_name(scope).get(read.id, []), call)
    if not live:
        return [{}]
    parents = _parents(scope)
    changed = read.id in _changed_names(scope)
    found: list[dict[str, ast.expr]] = []
    for node in live:
        holder = parents.get(node)
        value = _bound_value(holder, node)
        read_off = _keyword_entries(value) if value is not None else None
        if read_off is None:
            found.append({})
            continue
        entries, holds = read_off
        found.append(entries)
        if changed or not holds:
            found.append({})
    unique: dict[str, dict[str, ast.expr]] = {}
    for entries in found:
        unique.setdefault(
            repr(sorted((key, ast.dump(item)) for key, item in entries.items())),
            entries,
        )
    return list(unique.values())


def _bound_value(holder: ast.AST | None, target: ast.AST) -> ast.expr | None:
    """What *holder*, the node around the name *target* binds, binds it to
    alone: an assignment of one name, annotated or not, or a ``:=``.
    """
    if isinstance(holder, ast.Assign) and holder.targets == [target]:
        return holder.value
    if (
        isinstance(holder, ast.AnnAssign | ast.NamedExpr)
        and holder.target is target
        and holder.value is not None
    ):
        return holder.value
    return None


def _held_on_every_path(
    tree: ast.AST,
    read: ast.Name,
    choice: Callable[[ast.expr], bool],
    parents: Mapping[ast.AST, ast.AST],
) -> bool:
    """Whether the name *read* holds the choice, or a value worked out from
    it, on every path that reaches the read.

    It does when every binding of the name that may stand there
    (:func:`ast_scan.held_before`) assigns a value that reads the choice
    (*choice*, the parameter or a copy of it), or adds to what the name
    held; a parameter no statement binds again holds it from the start. A
    branch that binds the name to a fixed text or to anything else, a
    binding of a loop, a ``with`` or a handler, and a function written
    inside the body that binds it again with ``nonlocal``
    (:func:`_rebound_inside`) leave a path on which the read holds
    something else.
    """
    name, scope = _bound_at(tree, read)
    if scope is None or name not in _names_stored_under(scope):
        return True
    if name in _rebound_inside(scope):
        return False
    bindings = _scope_bindings(scope).get(name)
    if not bindings:
        return True
    for binding in held_before(scope, bindings, read):
        holder = parents.get(binding)
        if isinstance(holder, ast.AugAssign) and holder.target is binding:
            continue
        value = _bound_value(holder, binding)
        if value is None or not any(
            isinstance(part, ast.expr) and choice(part) for part in ast.walk(value)
        ):
            return False
    return True


@functools.cache
def _names_stored_under(scope: ast.AST) -> frozenset[str]:
    """Every name a statement anywhere under *scope* binds, the scopes
    written inside it included: a name outside it is bound nowhere but as a
    parameter.
    """
    found: set[str] = set()
    for node in ast.walk(scope):
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store | ast.Del):
            found.add(node.id)
        elif isinstance(node, ast.alias) and node.name != "*":
            found.add(node.asname or node.name.partition(".")[0])
        elif isinstance(
            node,
            ast.MatchAs
            | ast.MatchStar
            | ast.ExceptHandler
            | ast.FunctionDef
            | ast.AsyncFunctionDef
            | ast.ClassDef,
        ) and isinstance(node.name, str):
            found.add(node.name)
        elif isinstance(node, ast.MatchMapping) and node.rest:
            found.add(node.rest)
    return frozenset(found)


@functools.cache
def _scope_bindings(scope: ast.AST) -> Mapping[str, Sequence[ast.AST]]:
    """Each name *scope* binds itself, with the nodes that bind it
    (:func:`ast_scan.bindings_by_name`), read once for each scope.
    """
    return MappingProxyType(
        {name: tuple(nodes) for name, nodes in bindings_by_name(scope).items()}
    )


#: The most combinations of what the dicts one call spreads may hold that a
#: reader follows; a call past it is read as spreading nothing it knows.
_SPREAD_VARIANTS = 64


def _spread_variants(
    tree: ast.AST, call: ast.Call
) -> list[dict[str, dict[str, ast.expr]]]:
    """What the dicts *call* spreads with ``**`` may hold, one map from each
    spread name to its entries for each combination of what each may hold
    there (:func:`_spread_bindings`); the one empty map for a call that
    spreads none of its function's own.

    A reader that asks whether some call hands on the choice reads each; one
    that asks whether every call does holds a check to all of them.
    """
    variants: list[dict[str, dict[str, ast.expr]]] = [{}]
    for keyword in call.keywords:
        if keyword.arg is not None or not isinstance(keyword.value, ast.Name):
            continue
        name = keyword.value.id
        held = _spread_bindings(tree, keyword.value, call)
        variants = [
            {**variant, name: entries} for variant in variants for entries in held
        ]
        if len(variants) > _SPREAD_VARIANTS:
            return [{}]
    return variants


def _is_dict_call(node: ast.expr) -> bool:
    return (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "dict"
    )


def _callee(
    node: ast.Call, namespace: Mapping[str, object], home: str = "phonometry"
) -> FunctionType | None:
    """The function a call names, looked up in *namespace*.

    One of the package's, or one of the module *home* the caller lives in. A
    method reaches its own class through ``self`` and ``cls``
    (:func:`_namespace`), and an object it holds through the annotation of
    the field (``self.database.event_level(...)``). A class is the
    ``__init__`` a call of it runs (:func:`_runs_init`).
    """
    return _function_of(_call_target(node, namespace), home)


def _runs_init(cls: type) -> object:
    """The ``__init__`` a call of *cls* runs: that of the first class of its
    method resolution order with one of its own, so a class that is no
    record over one runs the one ``@dataclass`` wrote for it.
    """
    # ``object``, last in every order, has an ``__init__`` of its own.
    return next(
        vars(owner)["__init__"] for owner in cls.__mro__ if "__init__" in vars(owner)
    )


def _function_of(target: object, home: str) -> FunctionType | None:
    """The function of the package, or of module *home*, a call of *target* runs."""
    target = getattr(target, "__func__", target)
    if inspect.isclass(target):
        target = _runs_init(target)
    if inspect.isfunction(target) and (
        target.__module__.startswith("phonometry") or target.__module__ == home
    ):
        return target
    return None


def _call_target(node: ast.Call, namespace: Mapping[str, object]) -> object | None:
    """What a call names, looked up in *namespace* (:func:`_callee`)."""
    target: object | None = None
    function = node.func
    if isinstance(function, ast.Name):
        target = namespace.get(function.id)
    elif isinstance(function, ast.Attribute) and isinstance(function.value, ast.Name):
        owner = namespace.get(function.value.id)
        target = getattr(owner, function.attr, None) if owner is not None else None
    elif (
        isinstance(function, ast.Attribute)
        and isinstance(function.value, ast.Attribute)
        and isinstance(function.value.value, ast.Name)
        and function.value.value.id == "self"
    ):
        holder = namespace.get("self")
        held = (
            _held_class(holder, function.value.attr)
            if inspect.isclass(holder)
            else None
        )
        target = getattr(held, function.attr, None) if held is not None else None
    return target


def _arguments[Entry](
    node: ast.Call,
    callee: FunctionType,
    spread: Mapping[str, Mapping[str, Entry]],
    namespace: Mapping[str, object],
) -> dict[str, ast.expr | Entry]:
    """What a call hands each parameter of *callee*, by the parameter's name.

    By position, by keyword, and from a dict of keywords the body built and
    spreads into the call (``f(**options)``), whose entries *spread* holds
    by the name it is spread by: what one reader of the call knows the dict
    holds there (:func:`_spread_variants`, :class:`_ValueReader`). The first
    parameter is the receiver's when the call fills it itself
    (:func:`_fills_the_first`), whatever it is called, ``def
    __init__(instance, pace)`` too, and the call's first argument when it
    does not, as in a function or a static method, or a method called
    through its class.
    """
    try:
        parameters = list(inspect.signature(callee).parameters)
    except (TypeError, ValueError):
        return {}
    if parameters and _fills_the_first(node, namespace):
        parameters = parameters[1:]
    handed: dict[str, ast.expr | Entry] = {}
    for index, argument in enumerate(node.args):
        if isinstance(argument, ast.Starred) or index >= len(parameters):
            break
        handed[parameters[index]] = argument
    for keyword in node.keywords:
        if keyword.arg is not None:
            handed[keyword.arg] = keyword.value
        elif isinstance(keyword.value, ast.Name):
            handed.update(
                (key, value)
                for key, value in spread.get(keyword.value.id, {}).items()
                if key in parameters
            )
    return handed


def _fills_the_first(node: ast.Call, namespace: Mapping[str, object]) -> bool:
    """Whether a call fills the first parameter of what it runs itself,
    looked up in *namespace* as :func:`_call_target` looks it up.

    A call of a class fills the ``self`` of the ``__init__`` it runs, a
    method bound to an object or a class method its first parameter, and a
    method called on ``self``, ``cls`` or a field of ``self`` its instance.
    A function, a static method however it is called, and a method called
    through its class (:func:`_instance_handed`) take the call's first
    argument there, the class a class method is bound to or ``__new__`` is
    handed among them (:data:`_CLASS_RECEIVER`): ``cls.check(pace)`` there
    hands ``pace`` to a plain ``check`` as its instance.
    """
    target = _call_target(node, namespace)
    if inspect.isclass(target) or inspect.ismethod(target):
        return True
    func = node.func
    if not isinstance(func, ast.Attribute):
        return False
    receiver = func.value
    owner: object = None
    if isinstance(receiver, ast.Name) and receiver.id in {"self", "cls"}:
        if receiver.id == namespace.get(_CLASS_RECEIVER):
            return False
        owner = namespace.get(receiver.id)
    elif (
        isinstance(receiver, ast.Attribute)
        and isinstance(receiver.value, ast.Name)
        and receiver.value.id == "self"
    ):
        holder = namespace.get("self")
        owner = _held_class(holder, receiver.attr) if inspect.isclass(holder) else None
    else:
        return False
    return not (
        inspect.isclass(owner)
        and isinstance(inspect.getattr_static(owner, func.attr, None), staticmethod)
    )


def _instance_handed(node: ast.Call, namespace: Mapping[str, object]) -> bool:
    """Whether a call hands a method its instance as its first argument: a
    method called through the class it is looked up on,
    ``Base.method(self, ...)`` or ``Base.__init__(self, ...)``, but a class
    or static method, which that class does not bind to an instance.
    """
    func = node.func
    if not (
        isinstance(func, ast.Attribute)
        and isinstance(func.value, ast.Name)
        and func.value.id not in {"self", "cls"}
    ):
        return False
    owner = namespace.get(func.value.id)
    return inspect.isclass(owner) and inspect.isfunction(
        inspect.getattr_static(owner, func.attr, None)
    )


def _fills_the_helpers_first(
    call: ast.Call, caller: ast.AST | None, module_name: str, *, bound_to_class: bool
) -> bool:
    """Whether *call*, written in *caller* in module *module_name* (``None``
    at the top of the module), fills the first parameter of the private
    helper it calls itself, as a method called on an object does.

    A call by a bare name runs a function, and one through a module a
    function of it, which take the call's first argument there, as a method
    called through its class does (:func:`_instance_handed`); a class
    method called through its class is bound to it (*bound_to_class*). So is
    one called on the class a class method is bound to or ``__new__`` is
    handed (:func:`_class_receiver`), which hands a plain method the call's
    first argument as its instance. The name before the helper is read as
    an import of *caller* (:func:`_local_imports`), or else as the module's.
    """
    func = call.func
    if not isinstance(func, ast.Attribute):
        return False
    if isinstance(func.value, ast.Name) and func.value.id == _class_receiver(caller):
        return bound_to_class
    if not isinstance(func.value, ast.Name) or func.value.id in {"self", "cls"}:
        return True
    head = func.value.id
    imported = _local_imports(caller, module_name) if caller is not None else {}
    owner = (
        imported[head]
        if head in imported
        else getattr(_module_object(module_name), head, None)
    )
    return not (inspect.ismodule(owner) or _instance_handed(call, {head: owner}))


#: The key of :func:`_namespace` that holds the name the function it reads
#: binds its class to: the first parameter of a class method, or of
#: ``__new__``, which a call of its class hands the class first.
_CLASS_RECEIVER = "<class receiver>"

#: The methods Python makes class methods without a ``classmethod``
#: decorator.
_IMPLICIT_CLASS_METHODS = frozenset({"__init_subclass__", "__class_getitem__"})


def _class_receiver(function: ast.AST | None) -> str | None:
    """The first parameter of *function* when it holds the class: in a
    class method, one Python makes one (:data:`_IMPLICIT_CLASS_METHODS`),
    and ``__new__``; ``None`` for any other function.
    """
    if not isinstance(function, ast.FunctionDef | ast.AsyncFunctionDef):
        return None
    decorated = any(
        isinstance(decorator, ast.Name) and decorator.id == "classmethod"
        for decorator in function.decorator_list
    )
    if not (
        decorated
        or function.name in _IMPLICIT_CLASS_METHODS
        or function.name == "__new__"
    ):
        return None
    return first_parameter(function)


def _bound_tables(
    handed: dict[str, ast.expr], constants: dict[str, ast.expr]
) -> dict[str, ast.expr]:
    """The parameters a call hands a collection of strings, as that collection.

    ``_area_key(area_type, _ACTIVITY_LIMITS)`` hands ``table`` the keys of the
    caller's table, so the helper's ``key not in table`` is a closed set.
    """
    bound: dict[str, ast.expr] = {}
    for parameter, argument in handed.items():
        options = strings_of(argument, constants)
        if options:
            bound[parameter] = ast.Tuple(
                elts=[ast.Constant(value=option) for option in options],
                ctx=ast.Load(),
            )
    return bound


@functools.cache
def _literal_aliases() -> frozenset[str]:
    """Every name a phonometry module binds to a ``Literal`` alias."""
    names: set[str] = set()
    for module_name, module in list(sys.modules.items()):
        if not module_name.startswith("phonometry") or module is None:
            continue
        for name, value in vars(module).items():
            if typing.get_origin(value) is typing.Literal:
                names.add(name)
    return frozenset(names)


def _is_literal(annotation: str) -> bool:
    """Whether a parameter annotation, as written, is a ``Literal`` choice.

    Alone, in a union, or as what a collection holds (``Sequence[Field]``)
    and a mapping is keyed by.
    """
    for part in _members(annotation):
        if part.startswith("Literal[") or part in _literal_aliases():
            return True
        item = _item(part)
        if item is not None and _is_literal(item):
            return True
    return False


def _namespace(function: object, tree: ast.AST, module_name: str) -> dict[str, object]:
    """The names *function* can call: its module's, and those it imports itself.

    A wrapped function (a record's ``__post_init__`` is wrapped where the
    record takes ownership of its arrays) names what its own module imports,
    not what the wrapper's module does. A method also names its own class as
    ``self`` and ``cls``, so ``self._range_mask(weighting)`` is followed into
    the method it calls.
    """
    unwrapped = inspect.unwrap(function) if callable(function) else function
    names: dict[str, object] = {
        **getattr(unwrapped, "__globals__", {}),
        **_local_imports(tree, module_name),
    }
    owner = _owning_class(unwrapped, module_name)
    if owner is not None:
        names["self"] = owner
        names["cls"] = owner
        receiver = _class_receiver(_parsed_function(tree))
        if receiver is not None:
            names[_CLASS_RECEIVER] = receiver
    return names


def _owning_class(function: object, module_name: str) -> type | None:
    """The class *function* is defined in, read off its ``__qualname__``."""
    path = (getattr(function, "__qualname__", "") or "").split(".")[:-1]
    if not path or "<locals>" in path:
        return None
    owner: object = sys.modules.get(module_name)
    for part in path:
        owner = getattr(owner, part, None)
    return owner if inspect.isclass(owner) else None


def _held_class(owner: type, attribute: str) -> type | None:
    """The class the field *attribute* of *owner* is annotated with.

    ``database: ANPDatabase`` makes ``self.database.event_level`` the method
    of :class:`ANPDatabase`. An annotation written as text (``from
    __future__ import annotations``) is read in the module that wrote it; a
    union holding one class is that class.
    """
    for base in owner.__mro__:
        hint = inspect.get_annotations(base).get(attribute)
        if hint is None:
            continue
        if isinstance(hint, str):
            namespace = vars(sys.modules[base.__module__])
            candidates = [namespace.get(part.strip()) for part in hint.split("|")]
        else:
            candidates = [hint, *typing.get_args(hint)]
        classes = [
            candidate
            for candidate in candidates
            if inspect.isclass(candidate) and candidate is not type(None)
        ]
        return classes[0] if len(classes) == 1 else None
    return None


def _checks_received(
    callee: Callable[..., object],
    received: str,
    constants: dict[str, ast.expr],
    *,
    collection: bool,
) -> bool:
    """Whether *callee* types its parameter *received* ``Literal`` or checks
    it against a fixed set of strings itself.
    """
    annotation = expanded(
        str(inspect.signature(callee).parameters[received].annotation),
        callee.__module__,
    )
    if _is_literal(annotation):
        return True
    tree = _parsed(callee)
    return tree is not None and bool(
        code_evidence(
            tree,
            _the_name(received, tree),
            constants,
            module_name=callee.__module__,
            collection=collection,
        )
    )


# PLR0913: the recursion carries what it has followed so far.
def passed_on_evidence(  # noqa: PLR0913
    function: object,
    name: str,
    depth: int = 0,
    seen: frozenset[str] = frozenset(),
    constants: dict[str, ast.expr] | None = None,
    *,
    target: Callable[[ast.expr], bool] | None = None,
    collection: bool = False,
) -> list[str]:
    """What a function that receives parameter *name* untouched says of it.

    Follows the parameter into each phonometry function it is handed to, and
    reports the first one that checks it against a fixed set of strings or
    already types it ``Literal``. *constants* are the names the function
    knows as collections of strings: its module's, and the tables its caller
    handed it. *target* reads the value in *function* some other way than by
    the parameter's name: ``self.<field>`` in a ``__post_init__`` that hands a
    record field to a helper. *collection* says the value is a collection of
    strings, whose items are the choice.
    """
    if depth >= _PASS_DEPTH:
        return []
    tree = _parsed(function)
    if tree is None:
        return []
    module_name = getattr(function, "__module__", "") or ""
    if constants is None:
        constants = _module_constants(sys.modules.get(module_name))
    namespace = _namespace(function, tree, module_name)
    matches = _following(tree, target or _the_name(name, tree))
    known = {**constants, **_local_tables(tree, constants)}
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        callee = _callee(node, namespace, module_name)
        if callee is None:
            continue
        # A dict spread into the call hands the choice on when any binding
        # of it that may stand there holds it.
        for spread in _spread_variants(tree, node):
            handed = _arguments(node, callee, spread, namespace)
            received = next(
                (parameter for parameter, value in handed.items() if matches(value)),
                None,
            )
            key = f"{getattr(callee, '__qualname__', '')}.{received}"
            if received is None or key in seen:
                continue
            callee_constants = {
                **_module_constants(sys.modules.get(callee.__module__)),
                **_bound_tables(handed, known),
            }
            label = f"handed to {callee.__qualname__}({received})"
            if _checks_received(
                callee, received, callee_constants, collection=collection
            ):
                return [label]
            deeper = passed_on_evidence(
                callee,
                received,
                depth + 1,
                seen | {key},
                callee_constants,
                collection=collection,
            )
            if deeper:
                return [f"{label}, {deeper[0]}"]
    return []


def documented_options(doc: str | None, name: str) -> tuple[str, ...]:
    """The quoted options the ``:param:`` or ``:ivar:`` text of *name* lists."""
    entry = re.search(
        rf":(?:param|ivar)\s+{re.escape(name)}:(.*?)(?=\n\s*:[a-z]+[\s:]|\Z)",
        inspect.cleandoc(doc or ""),
        re.DOTALL,
    )
    if entry is None:
        return ()
    options = [a or b for a, b in _QUOTED.findall(entry.group(1))]
    return tuple(dict.fromkeys(options))


def _public_modules() -> Iterator[ModuleType]:
    yield phonometry
    for info in pkgutil.walk_packages(phonometry.__path__, "phonometry."):
        if any(part.startswith("_") for part in info.name.split(".")[1:]):
            continue
        yield importlib.import_module(info.name)


def _public_methods(cls: type) -> Iterator[tuple[str, object]]:
    """``(name, function)`` of every public method of *cls*, ``__init__``
    included, a class or static method by the function it wraps.

    A catalogue row's constructor takes its cells, which the catalogue
    contract holds to str (:data:`CATALOGUE_ROW`), so it is passed over.

    The namespace is read once, before the first method is handed out: what
    the caller does with a method may write into it, as reading the class's
    annotations does on Python 3.14 (``__annotate_func__`` and
    ``__annotations_cache__``), and a live view would then fail with
    ``RuntimeError: dictionary changed size during iteration``.
    """
    row = issubclass(cls, CatalogueRow)
    for attribute, member in tuple(vars(cls).items()):
        if attribute == "__init__" and row:
            continue
        if attribute.startswith("_") and attribute != "__init__":
            continue
        function = (
            member.__func__
            if isinstance(member, classmethod | staticmethod)
            else member
        )
        if inspect.isfunction(function):
            yield attribute, function


def _exported_targets(exported: str, obj: object) -> Iterator[tuple[str, object]]:
    """``(qualname, object)`` of what one exported name puts under the rule:
    a function, or a record and the public methods of a class.
    """
    if inspect.isfunction(obj):
        yield exported, obj
        return
    if not inspect.isclass(obj):
        return
    if dataclasses.is_dataclass(obj):
        yield exported, obj
    for attribute, function in _public_methods(obj):
        yield f"{exported}.{attribute}", function


def _targets() -> Iterator[tuple[str, str, object]]:
    """``(module, qualname, object)`` of every public callable and record.

    A public method a public class inherits from a base the package does not
    export (``plot`` of the layers of :mod:`~phonometry.materials.absorbers.layered`,
    defined on a private ``_DrawableLayer``) is a public method of each of
    them; it is read once, under the base that defines it.
    """
    seen: set[tuple[str, str]] = set()
    walked: set[int] = set()
    classes: dict[type, None] = {}
    for module in _public_modules():
        for exported in getattr(module, "__all__", ()):
            obj = getattr(module, exported, None)
            home = getattr(obj, "__module__", "") or ""
            if not home.startswith("phonometry"):
                continue
            if inspect.isclass(obj):
                classes[obj] = None
            for qualname, target in _exported_targets(exported, obj):
                if (home, qualname) not in seen:
                    seen.add((home, qualname))
                    walked.add(id(target))
                    yield home, qualname, target
    for cls in classes:
        for base, attribute, function in _inherited_methods(cls):
            if id(function) not in walked:
                walked.add(id(function))
                yield base.__module__, f"{base.__qualname__}.{attribute}", function


def _inherited_methods(cls: type) -> Iterator[tuple[type, str, object]]:
    """``(base, name, function)`` of every public method *cls* inherits from
    a base of the package, and does not define again itself.
    """
    row = issubclass(cls, CatalogueRow)
    for base in cls.__mro__[1:]:
        if not base.__module__.startswith("phonometry"):
            continue
        for attribute, function in _public_methods(base):
            if attribute == "__init__" and row:
                continue
            resolved = inspect.getattr_static(cls, attribute, None)
            if getattr(resolved, "__func__", resolved) is function:
                yield base, attribute, function


def _parsed(obj: object) -> ast.AST | None:
    """The source of *obj*, without what a function of it never runs
    (:func:`ast_scan.empty_type_checking_bodies`): what it compares or hands on
    there says nothing of what its caller may pass.
    """
    try:
        source = textwrap.dedent(inspect.getsource(obj))  # type: ignore[arg-type]
        return empty_type_checking_bodies(ast.parse(source))
    except (OSError, TypeError, SyntaxError):
        return None


def _annotation(value: object) -> str:
    return value if isinstance(value, str) else getattr(value, "__name__", str(value))


#: A quoted string inside an annotation (``Literal['top', 'left']``), whose
#: words are options, never names.
_QUOTED_TEXT = re.compile(r"""('[^']*'|"[^"]*")""")

#: A bare name in an annotation, not the attribute part of a dotted one.
_ANNOTATION_NAME = re.compile(r"(?<![\w.])[A-Za-z_]\w*")

#: How many aliases deep an annotation is spelled out.
_ALIAS_DEPTH = 4


def _reads_as_type(node: ast.expr) -> bool:
    """Whether a module-level value is a type alias's definition.

    A subscripted type (``Iterable[str]``, ``Literal[...]``), a union of
    types (``str | Iterable[str]``) or ``str`` itself.
    """
    if isinstance(node, ast.Subscript):
        return isinstance(node.value, ast.Name | ast.Attribute)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
        return all(
            _reads_as_type(side)
            or isinstance(side, ast.Name | ast.Attribute)
            or (isinstance(side, ast.Constant) and side.value is None)
            for side in (node.left, node.right)
        )
    return isinstance(node, ast.Name) and node.id == "str"


@functools.cache
def _imports_of(module_name: str) -> MappingProxyType[str, tuple[str, str]]:
    """What *module_name* imports from the package, by the name it gives each:
    the module imported from and the name there.

    Read from the bindings of each name that may stand once the module has
    run (:func:`_standing`), as :func:`_constants_of` reads the module: of
    two imports of one name in a row the later stands, as Python leaves it,
    and a name the module assigns, defines, or imports from outside the
    package after its import is its own, and is left out, as is one that two
    imports in the branches of a ``try`` or an ``if`` take from two places.
    It serves the aliases, so it reads what a type checker reads.
    """
    read = _read_module(module_name, annotations=True)
    if read is None:
        return MappingProxyType({})
    _, _, package, standing = read
    imports: dict[str, tuple[str, str]] = {}
    for name, nodes in standing.items():
        sources = {_import_of(node, name, package) for node in nodes}
        (source,) = sources if len(sources) == 1 else (None,)
        if source is not None:
            imports[name] = source
    return MappingProxyType(imports)


def _import_of(node: ast.AST, name: str, package: str) -> tuple[str, str] | None:
    """The module of the package and the name there that *node* imports as *name*.

    None for any other binding, and for an import from outside the package.
    """
    if not isinstance(node, ast.ImportFrom):
        return None
    source = _import_source(node, package)
    if source is None:
        return None
    for alias in node.names:
        if alias.name != "*" and (alias.asname or alias.name) == name:
            return source, alias.name
    return None


@functools.cache
def _type_aliases(module_name: str) -> MappingProxyType[str, tuple[str, str]]:
    """The type aliases *module_name* defines or imports, each with the module
    that writes it and its definition there.

    An imported alias is read where it is written: ``B = A | None`` imported
    alone names the ``A`` of its own module, which the importing module may
    not hold.
    """
    imports = _imports_of(module_name)
    aliases: dict[str, tuple[str, str]] = {}
    for name, value in _constants_of(module_name, annotations=True).items():
        if not _reads_as_type(value):
            continue
        where = imports.get(name)
        home = _type_aliases(where[0]).get(where[1]) if where else None
        aliases[name] = home or (module_name, ast.unparse(value))
    return MappingProxyType(aliases)


def expanded(annotation: str, module_name: str, depth: int = 0) -> str:
    """*annotation* with every type alias of its module spelled out.

    ``free_sides: _FreeSides | None`` with ``_FreeSides = Iterable[str]`` in
    the module takes any strings as surely as ``Iterable[str] | None``: the
    guard reads what the alias stands for, not its name. A ``Literal`` alias
    becomes its ``Literal[...]``, which stays a closed choice. An alias
    imported from another module of the package is spelled out there, through
    the aliases of that module.
    """
    if depth > _ALIAS_DEPTH:
        return annotation
    aliases = _type_aliases(module_name)

    def substitute(match: re.Match[str]) -> str:
        name = match.group(0)
        if name not in aliases:
            return name
        home, definition = aliases[name]
        # No parentheses: a union is read the same inside a union or a
        # subscript, and a member in parentheses would hide its own members.
        return expanded(definition, home, depth + 1)

    pieces = _QUOTED_TEXT.split(annotation)
    # Odd indices are the quoted strings the split kept; they stay as written.
    return "".join(
        piece if index % 2 else _ANNOTATION_NAME.sub(substitute, piece)
        for index, piece in enumerate(pieces)
    )


def _field_module(record: type, name: str) -> str:
    """The module that annotates field *name* of *record*, where its aliases live."""
    for owner in record.__mro__:
        if name in inspect.get_annotations(owner):
            return owner.__module__
    return record.__module__


def _field_of_self(name: str) -> Callable[[ast.expr], bool]:
    """A predicate for ``self.<name>``, the way a ``__post_init__`` reads a field."""

    def matches(node: ast.expr) -> bool:
        return (
            isinstance(node, ast.Attribute)
            and node.attr == name
            and isinstance(node.value, ast.Name)
            and node.value.id == "self"
        )

    return matches


def _the_name(name: str, tree: ast.AST | None = None) -> Callable[[ast.expr], bool]:
    """A predicate for the bare name of a parameter.

    Given the *tree* of the function that takes it, the name read where the
    function binds it: a comprehension's variable, a lambda's or a nested
    function's parameter of the same spelling is another name.
    """
    home = _function_in(tree) if tree is not None else None

    def matches(node: ast.expr) -> bool:
        if not (isinstance(node, ast.Name) and node.id == name):
            return False
        return tree is None or home is None or _bound_at(tree, node)[1] is home

    return matches


def _function_in(tree: ast.AST) -> ast.FunctionDef | ast.AsyncFunctionDef | None:
    """The function *tree* is the source of: itself, or the first one its
    body defines.
    """
    if isinstance(tree, ast.FunctionDef | ast.AsyncFunctionDef):
        return tree
    return next(
        (
            node
            for node in getattr(tree, "body", [])
            if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
        ),
        None,
    )


def _field_read(name: str, *, own: bool) -> Callable[[ast.expr], bool]:
    """A predicate for ``<expr>.<name>``, a field read off a record.

    In a method of the record's own class (*own*) ``self.<name>`` is the
    field too; in another class's method it is that class's attribute, which
    only shares the name.
    """

    def matches(node: ast.expr) -> bool:
        return (
            isinstance(node, ast.Attribute)
            and node.attr == name
            and (
                own
                or not (isinstance(node.value, ast.Name) and node.value.id == "self")
            )
        )

    return matches


@functools.cache
def _module_functions(
    module_name: str,
) -> tuple[tuple[str, ast.FunctionDef | ast.AsyncFunctionDef], ...]:
    """Every function and method *module_name* defines, with its class.

    Nested functions are included, each paired with the class whose body
    holds it, or the empty string at module level.
    """
    module = sys.modules.get(module_name)
    if module is None:
        return ()
    try:
        tree = empty_type_checking_bodies(ast.parse(inspect.getsource(module)))
    except (OSError, TypeError, SyntaxError):
        return ()
    found: list[tuple[str, ast.FunctionDef | ast.AsyncFunctionDef]] = []

    def visit(node: ast.AST, owner: str) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.ClassDef):
                visit(child, child.name)
            elif isinstance(child, ast.FunctionDef | ast.AsyncFunctionDef):
                found.append((owner, child))
                visit(child, owner)
            else:
                visit(child, owner)

    visit(tree, "")
    return tuple(found)


@functools.cache
def _attribute_readers(
    module_name: str,
) -> dict[str, tuple[tuple[str, ast.FunctionDef | ast.AsyncFunctionDef], ...]]:
    """The functions of a module that read each attribute name, by the name."""
    readers: dict[str, list[tuple[str, ast.FunctionDef | ast.AsyncFunctionDef]]] = {}
    for owner, function in _module_functions(module_name):
        for attribute in {
            node.attr for node in ast.walk(function) if isinstance(node, ast.Attribute)
        }:
            readers.setdefault(attribute, []).append((owner, function))
    return {attribute: tuple(found) for attribute, found in readers.items()}


def _functions_reading(
    module_name: str, name: str
) -> tuple[tuple[str, ast.FunctionDef | ast.AsyncFunctionDef], ...]:
    """The functions of a module that read ``<expr>.<name>``, with their class."""
    return _attribute_readers(module_name).get(name, ())


def compared_in_module(
    record: type,
    name: str,
    constants: dict[str, ast.expr],
    *,
    collection: bool = False,
) -> list[str]:
    """What the record's module says of a field it reads as ``<expr>.<name>``.

    A field the record does not check when it is built is often checked where
    it is used: ``source.direction not in _SIDE_TRAVEL`` in the function that
    places a plane wave. Each function of the module the record is defined in
    is read on its own, so a local bound from the field in one function is not
    taken for another's, and ``self.<name>`` counts only in the record's own
    methods.
    """
    found: list[str] = []
    for owner, function in _functions_reading(record.__module__, name):
        is_field = _field_read(name, own=owner == record.__name__)
        found.extend(
            f"{evidence} in {function.name}()"
            for evidence in code_evidence(
                function,
                is_field,
                constants,
                module_name=record.__module__,
                collection=collection,
            )
        )
    return list(dict.fromkeys(found))


def _field_evidence(
    record: type,
    name: str,
    constants: dict[str, ast.expr],
    *,
    collection: bool,
) -> list[str]:
    """What the code says of record field *name*, where the record is built or used.

    The ``__post_init__`` that checks it, the helper that ``__post_init__``
    hands ``self.<name>`` to (followed as a parameter is), and the functions of
    the record's module that compare ``<expr>.<name>`` with strings.
    """
    check = vars(record).get("__post_init__")
    tree = _parsed(check) if check is not None else None
    if tree is not None:
        evidence = code_evidence(
            tree,
            _field_of_self(name),
            constants,
            module_name=record.__module__,
            collection=collection,
        )
        if evidence:
            return evidence
        evidence = passed_on_evidence(
            check,
            name,
            target=_field_of_self(name),
            collection=collection,
        )
        if evidence:
            return evidence
    return compared_in_module(record, name, constants, collection=collection)


def string_choices() -> Iterator[Choice]:
    """Every public string parameter or field, with what says it is closed."""
    for home, qualname, obj in _targets():
        constants = _module_constants(sys.modules.get(home))
        if inspect.isclass(obj):
            if issubclass(obj, CatalogueRow):
                continue
            for field in dataclasses.fields(obj):  # type: ignore[arg-type]
                annotation = _annotation(field.type)
                read = expanded(annotation, _field_module(obj, field.name))
                collection = takes_any_strings(read)
                nested = takes_nested_strings(read)
                if not (collection or nested or takes_any_string(read)):
                    continue
                name = field.name
                evidence = (
                    _field_evidence(obj, name, constants, collection=collection)
                    if collection or takes_any_string(read)
                    else []
                )
                if nested:
                    evidence.append(NESTED)
                options = documented_options(obj.__doc__, name)
                if len(options) >= 2:
                    evidence.append("documented options " + ", ".join(options[:6]))
                evidence.extend(enum_beside(annotation, sys.modules.get(home)))
                yield Choice(home, qualname, name, annotation, tuple(evidence))
            continue
        try:
            signature = inspect.signature(obj)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            continue
        tree = _parsed(obj)
        for parameter in signature.parameters.values():
            if parameter.name in {"self", "cls"}:
                continue
            annotation = _annotation(parameter.annotation)
            read = expanded(annotation, home)
            collection = takes_any_strings(read)
            # A constructor the dataclass machinery writes has no source; the
            # record's own field is the one read for a nested string.
            nested = tree is not None and takes_nested_strings(read)
            if not (collection or nested or takes_any_string(read)):
                continue
            name = parameter.name
            evidence = []
            if collection or takes_any_string(read):
                if tree is not None:
                    evidence = code_evidence(
                        tree,
                        _the_name(name, tree),
                        constants,
                        module_name=getattr(obj, "__module__", home),
                        collection=collection,
                    )
                if not evidence:
                    evidence = passed_on_evidence(obj, name, collection=collection)
            if nested:
                evidence.append(NESTED)
            options = documented_options(getattr(obj, "__doc__", None), name)
            if len(options) >= 2:
                evidence.append("documented options " + ", ".join(options[:6]))
            evidence.extend(enum_beside(annotation, sys.modules.get(home)))
            yield Choice(home, qualname, name, annotation, tuple(evidence))


#: How many calls deep a ``Literal`` choice is followed into the functions it
#: is handed to, looking for a clean-up before its check.
_SPELLING_DEPTH = 6


class _Reading(NamedTuple):
    """How one function reads a choice: where it cleans the text up, and
    where it checks the text as the caller wrote it.

    *folds* pairs where each clean-up starts with what it does; *checks*
    holds where each check of the text as written ends. Positions are
    ``(line, column)`` in the function's own source.
    """

    folds: tuple[tuple[tuple[int, int], str], ...]
    checks: tuple[tuple[int, int], ...]


def _start(node: ast.AST) -> tuple[int, int]:
    """Where *node* starts, ``(line, column)``."""
    line: int = getattr(node, "lineno", 0)
    column: int = getattr(node, "col_offset", 0)
    return line, column


def _end(node: ast.AST) -> tuple[int, int]:
    """Where *node* ends, ``(line, column)``, or where it starts if unknown."""
    line: int | None = getattr(node, "end_lineno", None)
    column: int | None = getattr(node, "end_col_offset", None)
    if line is None or column is None:
        return _start(node)
    return line, column


def _cleaned_up(
    node: ast.Call,
    matches: Callable[[ast.expr], bool],
    constants: dict[str, ast.expr],
    options: frozenset[str],
) -> str | None:
    """What a call does to the caller's text, when it cleans it up or maps it.

    A method that only cleans up a text (``mode.lower()``,
    ``str(mode).strip()``, ``_require_str(mode).upper()`` on what a private
    helper hands back), ``str(mode)``, which makes a text of any value (``2``
    for ``"2"``), and an alias map that hands back what it does not know
    (``ALIASES.get(mode, mode)``). An alias map whose every key is one of the
    *options* the ``Literal`` lists on purpose (``{"J_LFC": "J_LF"}``) maps a
    spelling the caller was offered, and accepts nothing more.
    """
    function = node.func
    if (
        isinstance(function, ast.Attribute)
        and function.attr in _NORMALISERS
        and _derived_from(function.value, matches)
    ):
        return f".{function.attr}()"
    if (
        isinstance(function, ast.Name)
        and function.id == "str"
        and len(node.args) == 1
        and matches(node.args[0])
    ):
        return "str()"
    if (
        isinstance(function, ast.Attribute)
        and function.attr == "get"
        and len(node.args) == 2
        and all(matches(argument) for argument in node.args)
    ):
        keys = strings_of(function.value, constants)
        if keys and set(keys) <= options:
            return None
        return "an alias map .get(text, text)"
    return None


def _raises(body: list[ast.stmt]) -> bool:
    return any(
        isinstance(node, ast.Raise)
        for statement in body
        for node in ast.walk(statement)
    )


def _unlisted_items(
    tree: ast.AST, is_raw: Callable[[ast.expr], bool], constants: dict[str, ast.expr]
) -> dict[str, ast.expr]:
    """The locals bound to what a collection holds beyond a set of strings,
    each with the options it is taken against.

    ``extra = set(levels) - set(OPTIONS)`` or ``set(levels).difference(OPTIONS)``:
    a collection whose leftover is refused is checked as written, as a whole.
    """
    names: dict[str, ast.expr] = {}
    for binding in _bindings(tree):
        value = binding.value
        against: ast.expr | None = None
        if (
            isinstance(value, ast.BinOp)
            and isinstance(value.op, ast.Sub)
            and is_raw(_held(value.left))
        ):
            against = value.right
        elif (
            isinstance(value, ast.Call)
            and isinstance(value.func, ast.Attribute)
            and value.func.attr == "difference"
            and bool(value.args)
            and is_raw(_held(value.func.value))
        ):
            against = value.args[0]
        if against is not None and strings_of(against, constants):
            names.update(
                (target.id, against)
                for target in binding.targets
                if isinstance(target, ast.Name)
            )
    return names


class _Refusal(NamedTuple):
    """A test that refuses the text as written: where it starts and ends, and
    the options it lets through.
    """

    start: tuple[int, int]
    end: tuple[int, int]
    against: ast.expr


def _refused_unless_listed(
    node: ast.If,
    is_raw: Callable[[ast.expr], bool],
    constants: dict[str, ast.expr],
    unlisted: dict[str, ast.expr],
) -> list[_Refusal]:
    """The tests of *node* that refuse the text as written.

    ``if text not in OPTIONS: raise ...``; for a collection, ``if not
    set(levels) <= OPTIONS: raise ...`` or ``if extra: raise ...`` with
    ``extra`` bound to what it holds beyond the options (:func:`_unlisted_items`).
    Each comes with the options it is held against, which the caller holds
    to the ``Literal`` (:func:`_wider_than_the_literal`).
    """
    if not _raises(node.body):
        return []
    found: list[_Refusal] = []
    for part in ast.walk(node.test):
        if isinstance(part, ast.Name) and part.id in unlisted:
            found.append(
                _Refusal(_start(node.test), _end(node.test), unlisted[part.id])
            )
        if not isinstance(part, ast.Compare):
            continue
        left, operator, right = part.left, part.ops[0], part.comparators[0]
        if is_raw(left) and isinstance(operator, ast.NotIn):
            if strings_of(right, constants):
                found.append(_Refusal(_start(part), _end(part), right))
        elif _subset_evidence(left, operator, right, is_raw, constants):
            options = right if isinstance(operator, ast.LtE | ast.Lt) else left
            found.append(_Refusal(_start(part), _end(part), options))
    return found


def _strings_picked(
    node: ast.expr | None, constants: Mapping[str, ast.expr]
) -> list[tuple[str, ...]]:
    """Each set of strings *node* may hold when the code runs.

    One set for a set written out (:func:`strings_of`); one per branch of a
    conditional expression, and one per table of a table of tables picked by
    a key the code works out (``_FIELD_QUANTITIES[type(result)]``), where
    :func:`strings_of` reads them all together.
    """
    for _ in range(_STRINGS_DEPTH):
        if isinstance(node, ast.Name) and node.id in constants:
            node = constants[node.id]
        elif isinstance(node, ast.Call) and node.args:
            node = node.args[0]
        else:
            break
    if isinstance(node, ast.IfExp):
        branches = [
            *_strings_picked(node.body, constants),
            *_strings_picked(node.orelse, constants),
        ]
        if branches:
            return branches
    if isinstance(node, ast.Subscript):
        table = _dict_display(node.value, constants, 0)
        rows = [strings_of(value, constants) for value in table.values] if table else []
        if rows and all(rows):
            return rows
    held = strings_of(node, constants)
    return [held] if held else []


def _wider_than_the_literal(
    against: ast.expr | None,
    constants: Mapping[str, ast.expr],
    options: frozenset[str],
) -> tuple[str, ...]:
    """The strings a check of the text as written lets through that the
    ``Literal``'s *options* do not list, none when the options are unknown.

    A check against one of several sets picked when the code runs
    (:func:`_strings_picked`) lets through what the closest of them holds
    beyond the options: none, when one of them lists only options.
    """
    if not options:
        return ()
    extras = [
        tuple(sorted(set(held) - options))
        for held in _strings_picked(against, constants)
    ]
    return min(extras, key=len, default=())


def _cleans_up_first(reading: _Reading) -> list[str]:
    """The clean-ups a reading makes before its first check of the text as
    written, or all of them when it never checks the text as written.
    """
    first = min(reading.checks, default=None)
    return list(
        dict.fromkeys(
            label
            for start, label in sorted(reading.folds)
            if first is None or start < first
        )
    )


class _Reader(NamedTuple):
    """What one function's reading of a choice needs, carried down its calls."""

    is_raw: Callable[[ast.expr], bool]
    matches: Callable[[ast.expr], bool]
    namespace: dict[str, object]
    module_name: str
    constants: dict[str, ast.expr]
    options: frozenset[str]
    collection: bool
    depth: int
    #: The function's tree, whose own names hide a check's (:func:`_names_for_call`),
    #: and whose bindings say what a dict spread into a call holds there
    #: (:func:`_spread_variants`).
    tree: ast.AST = ast.Module(body=[], type_ignores=[])


# PLR0913: the recursion carries what it has followed so far.
def _spelling(  # noqa: PLR0913
    tree: ast.AST,
    target: Callable[[ast.expr], bool],
    namespace: dict[str, object],
    module_name: str,
    constants: dict[str, ast.expr],
    *,
    options: frozenset[str],
    collection: bool,
    depth: int,
) -> _Reading:
    """How *tree* reads the choice *target* picks out, among *options*.

    The text as the caller wrote it is the target itself and, for a
    collection, each of its items; a clean-up is read off the text as written
    and off the locals bound from it (:func:`_following`). A function the
    text is handed to is followed: a clean-up inside it, before its own check,
    is a clean-up where the call is made, and a check inside it, before any
    clean-up, is a check where the call ends.
    """
    constants = {**constants, **_local_tables(tree, constants)}
    items = _item_names(tree, target) if collection else set()
    an_item = _named(tree, items)

    def is_raw(node: ast.expr) -> bool:
        return target(node) or an_item(node)

    reader = _Reader(
        is_raw=is_raw,
        matches=_following(tree, is_raw),
        namespace=namespace,
        module_name=module_name,
        constants=constants,
        options=options,
        collection=collection,
        depth=depth,
        tree=tree,
    )
    unlisted = _unlisted_items(tree, is_raw, constants) if collection else {}
    folds: list[tuple[tuple[int, int], str]] = []
    checks: list[tuple[int, int]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.If):
            for refusal in _refused_unless_listed(node, is_raw, constants, unlisted):
                checks.append(refusal.end)
                wider = _wider_than_the_literal(refusal.against, constants, options)
                if wider:
                    label = f"options wider than the Literal {wider}"
                    folds.append((refusal.start, label))
        elif isinstance(node, ast.Call):
            _read_call(node, reader, folds, checks)
    return _Reading(tuple(folds), tuple(checks))


def _read_call(
    node: ast.Call,
    reader: _Reader,
    folds: list[tuple[tuple[int, int], str]],
    checks: list[tuple[int, int]],
) -> None:
    """Add what one call does to the choice: a clean-up, a check as written,
    or either of those inside a function the choice is handed to.
    """
    label = _cleaned_up(node, reader.matches, reader.constants, reader.options)
    if label is not None:
        folds.append((_start(node), label))
    if (
        node.args
        and reader.is_raw(node.args[0])
        and _is_validator(node, reader.namespace, reader.tree, reader.module_name)
    ):
        checks.append(_end(node))
        wider = _beyond_the_literal(node, reader)
        if wider:
            folds.append((_start(node), f"options wider than the Literal {wider}"))
    callee = _callee(node, reader.namespace, reader.module_name)
    if callee is not None and reader.depth < _SPELLING_DEPTH:
        _read_handed_on(node, callee, reader, folds, checks)


def _beyond_the_literal(node: ast.Call, reader: _Reader) -> tuple[str, ...]:
    """The options a check of the text as written takes that the ``Literal``
    does not list.

    ``require_choice(text, "quantity", (*_SINGLE, *_ALIASES))`` reads the text
    as the caller wrote it, and still takes an alias of the table's own that
    no option spells: the check holds the text to the ``Literal`` only when
    its options are among the ones the ``Literal`` lists. A membership or
    subset test is held the same way (:func:`_refused_unless_listed`).
    """
    argument = node.args[2] if len(node.args) > 2 else None
    for keyword in node.keywords:
        if keyword.arg == "options":
            argument = keyword.value
    return _wider_than_the_literal(argument, reader.constants, reader.options)


def _read_handed_on(
    node: ast.Call,
    callee: FunctionType,
    reader: _Reader,
    folds: list[tuple[tuple[int, int], str]],
    checks: list[tuple[int, int]],
) -> None:
    """Add what *callee* does with the choice a call hands it, through any
    binding of a dict it spreads that may stand there (:func:`_spread_variants`).
    """
    handed: dict[tuple[str, int], tuple[str, ast.expr]] = {}
    for spread in _spread_variants(reader.tree, node):
        for parameter, value in _arguments(
            node, callee, spread, reader.namespace
        ).items():
            handed.setdefault((parameter, id(value)), (parameter, value))
    for parameter, value in handed.values():
        if not reader.matches(value):
            continue
        inner = _received(
            callee,
            parameter,
            options=reader.options,
            collection=reader.collection,
            depth=reader.depth + 1,
        )
        first = _cleans_up_first(inner)
        if first:
            label = f"handed to {callee.__qualname__}({parameter}), {first[0]}"
            folds.append((_start(node), label))
        elif inner.checks and reader.is_raw(value):
            checks.append(_end(node))


@functools.cache
def _received(
    function: Callable[..., object],
    name: str,
    *,
    options: frozenset[str],
    collection: bool,
    depth: int,
) -> _Reading:
    """How *function* reads the choice among *options* it receives as
    parameter *name*.
    """
    tree = _parsed(function)
    if tree is None:
        return _Reading((), ())
    module_name = getattr(function, "__module__", "") or ""
    return _spelling(
        tree,
        _the_name(name, tree),
        _namespace(function, tree, module_name),
        module_name,
        _module_constants(sys.modules.get(module_name)),
        options=options,
        collection=collection,
        depth=depth,
    )


def _literal_options(annotation: str) -> frozenset[str]:
    """The options the ``Literal`` of an annotation, read through its
    aliases (:func:`expanded`), lists: every quoted text in it, read as the
    string it spells, so an escape written in the annotation is the
    character it stands for (a tab, not a backslash and a ``t``).
    """
    return frozenset(_spelled(text) for text in _QUOTED_TEXT.findall(annotation))


def _spelled(quoted: str) -> str:
    """The string a quoted text of an annotation spells, escapes read."""
    try:
        text = ast.literal_eval(quoted)
    except (SyntaxError, ValueError):
        return quoted[1:-1]
    return text if isinstance(text, str) else quoted[1:-1]


def _literal_shape(annotation: str) -> tuple[bool, bool]:
    """Whether an annotation is a ``Literal`` choice, and whether its
    ``Literal`` is what a collection holds or a mapping is keyed by.
    """
    collection = any(
        (item := _item(member)) is not None and _is_literal(item)
        for member in _members(annotation)
    )
    return _is_literal(annotation), collection


def _code_names(code: CodeType) -> set[str]:
    """The attribute and global names a function's code reads, those of the
    functions and lambdas written in it too.
    """
    names = set(code.co_names)
    for constant in code.co_consts:
        if isinstance(constant, CodeType):
            names |= _code_names(constant)
    return names


def _runs_a_post_init(record: type) -> bool:
    """Whether the ``__init__`` a call of *record* runs calls
    ``self.__post_init__``.

    That ``__init__`` is the one of the first class of the record's method
    resolution order that has one of its own (:func:`_first_init`). The one
    ``@dataclass`` writes calls the hook when the record it was written for
    had one at the time, which a class that is no record over it does not
    change, so ``Plain(_Count)``, over a record that has none, never runs
    the ``__post_init__`` it writes. One written by hand runs it when it
    calls it on ``self`` (:func:`_calls_the_hook`) on every path a call that
    returns takes (:func:`ast_scan.every_path_calls`), and runs what an
    ``__init__`` it hands ``self`` on to on every such path runs
    (:func:`_handed_on`): a hook it names without calling, calls on one
    branch, or runs on another instance does not check ``self``. One that
    does neither calls none, as ``object``'s does.
    """
    first = _first_init(record.__mro__)
    return first is not None and _init_runs_a_post_init(record, *first, frozenset())


def _first_init(order: Sequence[type]) -> tuple[type, Callable[..., object]] | None:
    """The first class of *order* with an ``__init__`` of its own, with that
    ``__init__``: the one a lookup of ``__init__`` through *order* finds.
    """
    for owner in order:
        init = vars(owner).get("__init__")
        if init is not None:
            return owner, init
    return None


def _init_runs_a_post_init(
    record: type, owner: type, init: Callable[..., object], seen: frozenset[type]
) -> bool:
    """Whether *init*, the ``__init__`` *owner* has, calls
    ``self.__post_init__`` when it builds an instance of *record*, itself or
    through an ``__init__`` it hands its values on to (:func:`_handed_on`).

    *seen* are the classes whose ``__init__`` is being read: a hand-off back
    to one of them runs nothing it has not run. One with no source, as the
    one ``@dataclass`` writes, calls the hook when its code names it, which
    it does on every path.
    """
    unwrapped = inspect.unwrap(init)
    code = getattr(unwrapped, "__code__", None)
    if code is None:
        return False
    function = _parsed_function(_parsed(unwrapped))
    if function is None:
        return "__post_init__" in _code_names(code)
    if any(
        _calls_the_hook(call, first_parameter(function))
        for call in every_path_calls(function)
    ):
        return True
    seen = seen | {owner}
    return any(
        (found := _first_init(order)) is not None
        and found[0] not in seen
        and _init_runs_a_post_init(record, *found, seen)
        for order in _handed_on(record, owner, init)
    )


def _handed_on(
    record: type, owner: type, init: Callable[..., object]
) -> Iterator[Sequence[type]]:
    """The orders the ``__init__`` each ``<receiver>.__init__(...)`` call of
    *init* runs is looked up through, for an instance of *record*.

    ``super().__init__(...)``, in the ``__init__`` of *owner*, looks it up
    from the class after *owner* in the record's method resolution order on,
    and ``super(Base, self).__init__(...)`` from the class after ``Base``;
    ``Base.__init__(self, ...)`` looks it up through the order of ``Base``,
    the class it names, so a base before ``Base`` in the record's order,
    which a lookup from the next class on would find, is passed over. A
    receiver that names no class the guard can read (``self``, whose
    ``__init__`` is the one being read) yields none. Only a call that runs
    on every path a call that returns takes (:func:`ast_scan.every_path_calls`)
    and hands on ``self`` is a hand-off: ``Base.__init__(other, ...)`` and
    ``super(Base, other)`` build another instance.
    """
    unwrapped = inspect.unwrap(init)
    tree = _parsed(unwrapped)
    function = _parsed_function(tree)
    if tree is None or function is None:
        return
    instance = first_parameter(function)
    module_name = getattr(unwrapped, "__module__", "") or ""
    namespace = _namespace(unwrapped, tree, module_name)
    namespace.pop("self", None)
    namespace.pop("cls", None)
    order = record.__mro__
    for node in every_path_calls(function):
        if not (isinstance(node.func, ast.Attribute) and node.func.attr == "__init__"):
            continue
        receiver = node.func.value
        if (
            isinstance(receiver, ast.Call)
            and isinstance(receiver.func, ast.Name)
            and receiver.func.id == "super"
        ):
            if receiver.args and not (
                len(receiver.args) == _SUPER_ARGUMENTS
                and isinstance(receiver.args[1], ast.Name)
                and receiver.args[1].id == instance
            ):
                continue
            start = (
                _named_object(receiver.args[0], namespace) if receiver.args else owner
            )
            if start in order:
                yield order[order.index(start) + 1 :]
            continue
        if not (
            node.args
            and isinstance(node.args[0], ast.Name)
            and node.args[0].id == instance
        ):
            continue
        named = _named_object(receiver, namespace)
        if inspect.isclass(named):
            yield named.__mro__


#: The arguments of ``super(Base, instance)``.
_SUPER_ARGUMENTS = 2


def _calls_the_hook(call: ast.Call, instance: str | None) -> bool:
    """Whether *call* runs a ``__post_init__`` on *instance*, the first
    parameter of the ``__init__`` it is written in: ``self.__post_init__()``,
    ``super().__post_init__()``, ``super(Base, self).__post_init__()`` or
    ``Base.__post_init__(self)``. Which hook that is, is
    :func:`_named_hook_order`'s.
    """
    func = call.func
    if not (isinstance(func, ast.Attribute) and func.attr == "__post_init__"):
        return False
    receiver = func.value
    if isinstance(receiver, ast.Name):
        if receiver.id == instance:
            return True
        return bool(
            call.args
            and isinstance(call.args[0], ast.Name)
            and call.args[0].id == instance
        )
    if (
        isinstance(receiver, ast.Call)
        and isinstance(receiver.func, ast.Name)
        and receiver.func.id == "super"
    ):
        return not receiver.args or (
            len(receiver.args) == _SUPER_ARGUMENTS
            and isinstance(receiver.args[1], ast.Name)
            and receiver.args[1].id == instance
        )
    return False


def _parsed_function(
    tree: ast.AST | None,
) -> ast.FunctionDef | ast.AsyncFunctionDef | None:
    """The function whose source *tree* is (:func:`_parsed`), or ``None``."""
    if not isinstance(tree, ast.Module):
        return None
    return next(
        (
            node
            for node in tree.body
            if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
        ),
        None,
    )


def _post_init(record: type) -> Callable[..., object] | None:
    """The ``__post_init__`` a record runs, its own or the nearest base's,
    when the ``__init__`` a call of it runs calls one (:func:`_runs_a_post_init`).

    The one ``@dataclass`` writes calls ``self.__post_init__()``, which the
    record's own order resolves; one written by hand that names the hook
    through a class, ``Base.__post_init__(self)``, runs the one that class's
    order resolves (:func:`_named_hook_order`), whatever a subclass writes.
    """
    if not _runs_a_post_init(record):
        return None
    for owner in _named_hook_order(record) or record.__mro__:
        check = vars(owner).get("__post_init__")
        if check is not None:
            unwrapped: Callable[..., object] = inspect.unwrap(check)
            return unwrapped
    return None


def _named_hook_order(record: type) -> tuple[type, ...] | None:
    """The order a hand-written ``__init__`` of *record* looks its hook up
    through when it names it through a class, ``Base.__post_init__(self)``,
    or past its own class, ``super().__post_init__()``: the order of
    ``Base``, or the part of the record's past the class the ``__init__`` is
    written in. ``None`` when the ``__init__`` that runs is the one
    ``@dataclass`` writes, or calls ``self.__post_init__()``, which the
    record's own order resolves, or names it two ways.
    """
    first = _first_init(record.__mro__)
    if first is None:
        return None
    owner, init = first
    unwrapped = inspect.unwrap(init)
    tree = _parsed(unwrapped)
    if tree is None:
        return None
    namespace = _namespace(unwrapped, tree, getattr(unwrapped, "__module__", "") or "")
    orders: list[tuple[type, ...]] = []
    for node in ast.walk(tree):
        if not (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "__post_init__"
        ):
            continue
        receiver = node.func.value
        if (
            isinstance(receiver, ast.Call)
            and isinstance(receiver.func, ast.Name)
            and receiver.func.id == "super"
            and not receiver.args
        ):
            mro = record.__mro__
            orders.append(mro[mro.index(owner) + 1 :])
        elif (
            isinstance(receiver, ast.Name)
            and receiver.id not in {"self", "cls"}
            and inspect.isclass(namespace.get(receiver.id))
        ):
            named = namespace[receiver.id]
            assert inspect.isclass(named)
            orders.append(named.__mro__)
        else:
            return None
    return orders[0] if len(set(orders)) == 1 else None


def _field_spelling(
    record: type,
    name: str,
    constants: dict[str, ast.expr],
    *,
    options: frozenset[str],
    collection: bool,
) -> list[str]:
    """The clean-ups the code makes of record field *name* before its check.

    A field the record's ``__post_init__`` checks as written is closed when
    the record is built, so a later clean-up accepts nothing more. A field it
    does not check is read wherever its module reads ``<expr>.<name>``.
    """
    check = _post_init(record)
    tree = _parsed(check) if check is not None else None
    if check is not None and tree is not None:
        module_name = check.__module__
        reading = _spelling(
            tree,
            _field_of_self(name),
            _namespace(check, tree, module_name),
            module_name,
            _module_constants(sys.modules.get(module_name)),
            options=options,
            collection=collection,
            depth=0,
        )
        first = _cleans_up_first(reading)
        if first or reading.checks:
            return first
    module = sys.modules.get(record.__module__)
    namespace = dict(vars(module)) if module is not None else {}
    found: list[str] = []
    for owner, function in _functions_reading(record.__module__, name):
        reading = _spelling(
            function,
            _field_read(name, own=owner == record.__name__),
            namespace,
            record.__module__,
            constants,
            options=options,
            collection=collection,
            depth=0,
        )
        found.extend(
            f"{label} in {function.name}()" for label in _cleans_up_first(reading)
        )
    return list(dict.fromkeys(found))


def cleaned_up_choices() -> Iterator[Choice]:
    """Every public ``Literal`` choice the code cleans up before it checks it.

    A parameter or a record field typed with a ``Literal`` of its options (an
    alias of one, a union holding one, or a collection or mapping of one)
    promises one spelling of each option. The code that reads it must check
    the text as the caller wrote it (``require_choice``, ``check_language``,
    ``check_engine``, or ``if text not in OPTIONS: raise``) before it folds
    the case, strips the spaces, makes a text of another value with
    ``str()`` or maps an alias it does not list (``ALIASES.get(text,
    text)``), in its own body or in a function it hands the text to, and the
    check must hold no option the ``Literal`` does not list; otherwise ``"a"``
    passes for ``"A"`` when the call runs while a type checker refuses it.
    A method is followed into the methods of its own class it calls
    (``self._range_mask(weighting)``) and into those of an object it holds
    (``self.database.event_level(...)``). This is rule A45.
    """
    for home, qualname, obj in _targets():
        if inspect.isclass(obj):
            if not issubclass(obj, CatalogueRow):
                yield from _cleaned_up_fields(home, qualname, obj)
        else:
            yield from _cleaned_up_parameters(home, qualname, obj)


def _cleaned_up_fields(home: str, qualname: str, record: type) -> Iterator[Choice]:
    """The ``Literal`` fields of a public record its code cleans up first."""
    constants = _module_constants(sys.modules.get(home))
    for field in dataclasses.fields(record):
        annotation = _annotation(field.type)
        read = expanded(annotation, _field_module(record, field.name))
        literal, collection = _literal_shape(read)
        if not literal:
            continue
        evidence = _field_spelling(
            record,
            field.name,
            constants,
            options=_literal_options(read),
            collection=collection,
        )
        if evidence:
            yield Choice(home, qualname, field.name, annotation, tuple(evidence))


def _cleaned_up_parameters(
    home: str, qualname: str, function: object
) -> Iterator[Choice]:
    """The ``Literal`` parameters of a public function its code cleans up first."""
    if not callable(function) or _parsed(function) is None:
        return
    try:
        signature = inspect.signature(function)
    except (TypeError, ValueError):
        return
    for parameter in signature.parameters.values():
        annotation = _annotation(parameter.annotation)
        read = expanded(annotation, home)
        literal, collection = _literal_shape(read)
        if not literal:
            continue
        reading = _received(
            function,
            parameter.name,
            options=_literal_options(read),
            collection=collection,
            depth=0,
        )
        evidence = _cleans_up_first(reading)
        if evidence:
            yield Choice(home, qualname, parameter.name, annotation, tuple(evidence))


# ---------------------------------------------------------------------------
# A vocabulary written down twice: a table keyed by text, a record field of
# text, and a choice that is not checked on every path
# ---------------------------------------------------------------------------

#: A published table keyed by text, or a tuple of texts, whose keys equal a
#: vocabulary of the package by coincidence, keyed by ``(module, name)``, with
#: the reason. An entry that matches nothing fails.
OPEN_TABLES: dict[tuple[str, str], str] = {
    ("phonometry.environment.assessment.soundscape", "METHOD_A_SCALES[...].items"): (
        "the rows a scale of ISO/TS 12913-2 rates, as the figure prints them: "
        "sound sources described in prose for part 1, the eight attributes "
        "for part 2, two kinds of row in one field"
    ),
}

_MAPPING_ORIGINS = frozenset({"Mapping", "MappingProxyType", "dict", "MutableMapping"})
#: The annotations of a collection that type its items with one argument, as
#: a published tuple or frozenset may be annotated.
_ITEM_ORIGINS = frozenset(
    {
        "AbstractSet",
        "Collection",
        "Container",
        "FrozenSet",
        "Iterable",
        "Reversible",
        "Sequence",
        "Set",
        "frozenset",
    }
)


def _package(module_name: str) -> str:
    """The top-level package of a module: ``building`` for
    ``phonometry.building.measurement.ratings``.
    """
    parts = module_name.split(".")
    return parts[1] if len(parts) > 1 else parts[0]


@functools.cache
def _vocabularies() -> tuple[tuple[str, str, frozenset[str]], ...]:
    """Every vocabulary of text the package writes: ``(module, name, options)``.

    The ``Literal`` aliases of each module, and every ``Literal`` of texts an
    annotation spells in place (named ``Literal@<line>``), so a table keyed by
    the options of an inline ``Literal`` is found as surely as one keyed by an
    alias.
    """
    found: list[tuple[str, str, frozenset[str]]] = []
    for module_name, module in list(sys.modules.items()):
        if not module_name.startswith("phonometry") or module is None:
            continue
        for name, value in vars(module).items():
            if typing.get_origin(value) is typing.Literal:
                options = typing.get_args(value)
                if options and all(isinstance(option, str) for option in options):
                    found.append((module_name, name, frozenset(options)))
        try:
            tree = ast.parse(inspect.getsource(module))
        except (OSError, TypeError, SyntaxError):
            continue
        for node in ast.walk(tree):
            if not (
                isinstance(node, ast.Subscript)
                and (
                    (isinstance(node.value, ast.Name) and node.value.id == "Literal")
                    or (
                        isinstance(node.value, ast.Attribute)
                        and node.value.attr == "Literal"
                    )
                )
            ):
                continue
            elements = (
                node.slice.elts if isinstance(node.slice, ast.Tuple) else [node.slice]
            )
            if elements and all(
                isinstance(element, ast.Constant) and isinstance(element.value, str)
                for element in elements
            ):
                written = frozenset(
                    element.value
                    for element in elements
                    if isinstance(element, ast.Constant)
                    and isinstance(element.value, str)
                )
                found.append((module_name, f"Literal@{node.lineno}", written))
    return tuple(found)


def _vocabulary_of(texts: frozenset[str], module_name: str) -> str | None:
    """The vocabulary *texts* spell, read where a table of *module_name* is.

    Equal to a vocabulary of the same top-level package, or a part of at least
    two options of one its own module writes.
    """
    package = _package(module_name)
    for home, name, options in _vocabularies():
        if options == texts and _package(home) == package:
            return f"the options of {home}.{name}"
    # One text is no vocabulary: a part has to hold two options at least.
    if len(texts) >= 2:  # noqa: PLR2004
        for home, name, options in _vocabularies():
            if home == module_name and texts < options:
                return f"part of the options of {home}.{name}"
    return None


#: The qualifiers an annotation of a constant may wrap its type in, which say
#: nothing of what the type holds: ``Final[Mapping[str, float]]`` is keyed by
#: any text as surely as ``Mapping[str, float]``.
_QUALIFIERS = frozenset({"Annotated", "ClassVar", "Final"})


def _annotation_node(
    annotation: object, module_name: str | None = None
) -> ast.expr | None:
    """*annotation* parsed, with the aliases of *module_name* spelled out
    (``_Table = Mapping[str, float]`` reads as what it stands for) and the
    qualifiers around it taken off.
    """
    if annotation is None:
        return None
    text = annotation if isinstance(annotation, str) else _annotation(annotation)
    if module_name is not None:
        text = expanded(text, module_name)
    try:
        node = ast.parse(text, mode="eval").body
    except SyntaxError:
        return None
    return _unqualified(node)


def _unqualified(node: ast.expr) -> ast.expr:
    """*node* without the ``Final``, ``ClassVar`` or ``Annotated`` around it."""
    while isinstance(node, ast.Subscript):
        origin = node.value
        name = (
            origin.attr
            if isinstance(origin, ast.Attribute)
            else getattr(origin, "id", "")
        )
        if name not in _QUALIFIERS:
            break
        inner = node.slice
        node = inner.elts[0] if isinstance(inner, ast.Tuple) and inner.elts else inner
    return node


def _origin_and_arguments(node: ast.expr | None) -> tuple[str, list[ast.expr]]:
    if node is None:
        return "", []
    node = _unqualified(node)
    if not isinstance(node, ast.Subscript):
        return "", []
    origin = node.value
    name = (
        origin.attr if isinstance(origin, ast.Attribute) else getattr(origin, "id", "")
    )
    arguments = node.slice.elts if isinstance(node.slice, ast.Tuple) else [node.slice]
    return name, list(arguments)


def _takes_text(node: ast.expr | None, module_name: str) -> bool:
    """Whether a key or item annotation lets any text through (or is absent)."""
    if node is None:
        return True
    return takes_any_string(expanded(ast.unparse(node), module_name))


def _item_types(
    origin: str, arguments: list[ast.expr], count: int
) -> list[ast.expr | None] | None:
    """The annotation of each of *count* items of a tuple or a frozenset.

    ``tuple[X, ...]`` and ``Sequence[X]`` give every item ``X``; ``tuple[X,
    Y]`` gives each item its own; no annotation, or one that says nothing of
    the items, gives none (any text, as a type checker reads it). ``None``
    for an annotation of a different length, which is not this value's.
    """
    if origin in {"tuple", "Tuple"}:
        if (
            len(arguments) == 2  # noqa: PLR2004
            and isinstance(arguments[1], ast.Constant)
            and arguments[1].value is Ellipsis
        ):
            return [arguments[0]] * count
        return list(arguments) if len(arguments) == count else None
    if origin in _ITEM_ORIGINS and len(arguments) == 1:
        return [arguments[0]] * count
    return [None] * count


def _texts_by_position(
    rows: list[tuple[object, ...]],
    types: list[ast.expr | None] | None,
    module_name: str,
    path: str,
) -> Iterator[tuple[str, frozenset[str]]]:
    """The texts each position of a set of tuples holds where its annotation
    lets any text in: each part of a key ``("group_1", "rigid")`` typed
    ``tuple[str, str]`` is a vocabulary of its own.
    """
    if types is None:
        return
    for index, held in enumerate(types):
        texts = [row[index] for row in rows]
        if all(isinstance(text, str) for text in texts) and _takes_text(
            held, module_name
        ):
            yield f"{path}<{index}>", frozenset(str(text) for text in texts)


def _keyed_by_text(
    value: object, annotation: ast.expr | None, module_name: str, path: str, depth: int
) -> Iterator[tuple[str, frozenset[str]]]:
    """Each key set or item set of a published value its annotation lets any
    text into, at any depth.

    The keys of a mapping, each part of a mapping's tuple keys, the items of
    a tuple or a frozenset, the parts of its tuple items, and the same in each
    field of a record the value holds, read through the record's own
    annotations. An annotation that does not say what a key or an item is
    (none, ``Any``, or one the guard cannot read) lets any text in, as it does
    for a type checker.
    """
    if depth > _TABLE_DEPTH + 2:
        return
    origin, arguments = _origin_and_arguments(annotation)
    if isinstance(value, collections.abc.Mapping):
        mapping = origin in _MAPPING_ORIGINS
        key_type = arguments[0] if mapping and arguments else None
        value_type = arguments[1] if mapping and len(arguments) > 1 else None
        keys = list(value)
        if keys and all(isinstance(key, str) for key in keys):
            if _takes_text(key_type, module_name):
                yield path, frozenset(keys)
        elif keys and all(isinstance(key, tuple) for key in keys):
            widths = {len(key) for key in keys}
            if len(widths) == 1:
                key_origin, key_arguments = _origin_and_arguments(key_type)
                yield from _texts_by_position(
                    keys,
                    _item_types(key_origin, key_arguments, widths.pop()),
                    module_name,
                    f"{path}[key]",
                )
        seen: set[int] = set()
        for held in value.values():
            if id(held) not in seen:
                seen.add(id(held))
                yield from _keyed_by_text(
                    held, value_type, module_name, f"{path}[...]", depth + 1
                )
    elif isinstance(value, tuple | frozenset):
        items = list(value)
        types = _item_types(origin, arguments, len(items))
        if items and all(isinstance(item, str) for item in items):
            if types is not None and any(
                _takes_text(held, module_name) for held in types
            ):
                yield path, frozenset(items)
        elif items and all(isinstance(item, tuple) for item in items):
            widths = {len(item) for item in items}
            item_type = types[0] if types else None
            if len(widths) == 1 and (types is None or len(set(map(id, types))) == 1):
                row_origin, row_arguments = _origin_and_arguments(item_type)
                yield from _texts_by_position(
                    items,
                    _item_types(row_origin, row_arguments, widths.pop()),
                    module_name,
                    f"{path}[...]",
                )
    elif dataclasses.is_dataclass(value) and not isinstance(value, type):
        record = type(value)
        for field in dataclasses.fields(record):
            home = _field_module(record, field.name)
            yield from _keyed_by_text(
                getattr(value, field.name, None),
                _annotation_node(field.type, home),
                home,
                f"{path}.{field.name}",
                depth + 1,
            )


def _home_of_constant(
    module: ModuleType, name: str, value: object
) -> tuple[str, object]:
    """The module that annotates a published constant, and its annotation."""
    holders: list[str] = []
    for module_name, other in list(sys.modules.items()):
        if not module_name.startswith("phonometry") or other is None:
            continue
        if getattr(other, name, None) is not value:
            continue
        annotations = getattr(other, "__annotations__", {}) or {}
        if name in annotations:
            return module_name, annotations[name]
        holders.append(module_name)
    holders.sort(key=lambda held: -held.count("."))
    return (holders[0] if holders else module.__name__), None


def vocabulary_tables() -> Iterator[Choice]:
    """Every published table keyed by text whose keys are a vocabulary.

    A published ``Mapping[str, ...]``, ``tuple[str, ...]`` or ``frozenset[str]``
    (or one with no annotation, which a type checker reads as keyed by any
    text), at any depth of the table, whose keys or items are the options of
    a ``Literal`` of its top-level package, or part of a ``Literal`` of its own
    module, is the vocabulary written twice: a caller indexing it with a
    misspelling meets a ``KeyError`` when the call runs, where a table keyed
    by the ``Literal`` is refused by ``mypy``. This is rule A21.
    """
    seen: set[tuple[str, str]] = set()
    for module in _public_modules():
        for name in getattr(module, "__all__", ()):
            value = getattr(module, name, None)
            if not (
                isinstance(value, collections.abc.Mapping | tuple | frozenset)
                or (dataclasses.is_dataclass(value) and not isinstance(value, type))
            ):
                continue
            home, annotation = _home_of_constant(module, name, value)
            if (home, name) in seen:
                continue
            seen.add((home, name))
            for path, texts in _keyed_by_text(
                value, _annotation_node(annotation, home), home, "", 0
            ):
                vocabulary = _vocabulary_of(texts, home)
                if vocabulary is not None:
                    yield Choice(
                        home,
                        f"{name}{path}",
                        "keys",
                        str(annotation),
                        (f"its keys are {vocabulary}",),
                    )


#: The class each function of :func:`_construction_sites` is a method of, by
#: the node of the function, and its qualified name in its module.
_METHOD_OWNERS: dict[int, str] = {}


@functools.cache
def _construction_sites() -> MappingProxyType[
    str, tuple[tuple[str, ast.AST | None, ast.Call], ...]
]:
    """Every call in the package by the name it calls: ``(module, function, call)``.

    *function* is the function the call is written in, or ``None`` at module
    level, so an argument is read where it is written. The class each
    function written in a class body is a method of goes in
    :data:`_METHOD_OWNERS`.
    """
    _METHOD_OWNERS.clear()
    sites: dict[str, list[tuple[str, ast.AST | None, ast.Call]]] = {}
    root = pathlib.Path(phonometry.__file__).parent
    for path in sorted(root.rglob("*.py")):
        parts = list(path.relative_to(root.parent).with_suffix("").parts)
        if parts[-1] == "__init__":
            parts = parts[:-1]
        module_name = ".".join(parts)
        tree = empty_type_checking_bodies(ast.parse(path.read_text(encoding="utf-8")))

        def visit(
            node: ast.AST,
            function: ast.AST | None,
            module_name: str = module_name,
            owner: str | None = None,
        ) -> None:
            for child in ast.iter_child_nodes(node):
                inner = (
                    child
                    if isinstance(child, ast.FunctionDef | ast.AsyncFunctionDef)
                    else function
                )
                if (
                    isinstance(child, ast.FunctionDef | ast.AsyncFunctionDef)
                    and owner is not None
                ):
                    _METHOD_OWNERS[id(child)] = owner
                # The class a body inside *child* is written in: a class at
                # the top or in another class, never one in a function; a
                # block keeps the class it is written in.
                if isinstance(child, ast.ClassDef):
                    held = (
                        (f"{owner}.{child.name}" if owner else child.name)
                        if function is None
                        else None
                    )
                elif isinstance(child, ast.FunctionDef | ast.AsyncFunctionDef):
                    held = None
                else:
                    held = owner
                if isinstance(child, ast.Call):
                    called = child.func
                    name = (
                        called.id
                        if isinstance(called, ast.Name)
                        else called.attr
                        if isinstance(called, ast.Attribute)
                        else None
                    )
                    if name is not None:
                        sites.setdefault(name, []).append(
                            (module_name, function, child)
                        )
                visit(child, inner, owner=held)

        visit(tree, None)
    return MappingProxyType({name: tuple(found) for name, found in sites.items()})


#: How deep a value is followed back to where it is written: through locals,
#: the callers of a private helper and the fields of the records it is read
#: off.
_SOURCE_DEPTH = 4


class _Source(NamedTuple):
    """What a value is made of: fixed texts, a ``Literal``, or something open."""

    kind: str  # "texts", "literal", "none" or "open"
    texts: frozenset[str]


_OPEN_SOURCE = _Source("open", frozenset())


def _merged(sources: list[_Source]) -> _Source:
    texts: set[str] = set()
    kinds: set[str] = set()
    for source in sources:
        if source.kind == "open":
            return _OPEN_SOURCE
        if source.kind != "none":
            kinds.add(source.kind)
            texts |= source.texts
    if not kinds:
        return _Source("none", frozenset())
    return _Source("literal" if "literal" in kinds else "texts", frozenset(texts))


def _module_object(module_name: str) -> ModuleType | None:
    try:
        return importlib.import_module(module_name)
    except ImportError:
        return None


def _parameters_of(function: ast.AST) -> list[ast.arg]:
    if not isinstance(function, ast.FunctionDef | ast.AsyncFunctionDef):
        return []
    arguments = function.args
    return [*arguments.posonlyargs, *arguments.args, *arguments.kwonlyargs]


@functools.cache
def _resolved(name: str, module_name: str) -> object:
    """What *name* stands for in *module_name*: an object the module binds,
    or one it imports only under ``TYPE_CHECKING`` (``None`` when neither).
    """
    module = _module_object(module_name)
    found = getattr(module, name, None)
    if found is not None or module is None:
        return found
    try:
        tree = ast.parse(inspect.getsource(module))
    except (OSError, TypeError, SyntaxError):
        return None
    package = module.__package__ or module_name.rpartition(".")[0]
    found = {id(held): held for held in _imported_objects(tree, name, package)}
    (held,) = found.values() if len(found) == 1 else (None,)
    return held


def _imported_objects(tree: ast.Module, name: str, package: str) -> list[object]:
    """What each import of *name* that may stand once the module has run
    (:func:`_standing`) binds it to: the later of two in a row, either of two
    in the branches of a ``try`` or an ``if``; ``None`` for one that cannot
    be imported and for any other binding of the name.
    """
    found: list[object] = []
    for node in _standing(tree, annotations=True).get(name, []):
        held = None
        if not isinstance(node, ast.ImportFrom):
            found.append(held)
            continue
        for alias in node.names:
            if (alias.asname or alias.name) != name:
                continue
            try:
                source = importlib.util.resolve_name(
                    "." * node.level + (node.module or ""), package
                )
                held = getattr(importlib.import_module(source), alias.name, None)
            except (ImportError, ValueError):
                held = None
        found.append(held)
    return found


def _returned(
    call: ast.Call, function: ast.AST | None, module_name: str
) -> tuple[str, str] | None:
    """The return annotation of what *call* calls, with the module it is read
    in: a function nested in *function*, or one *module_name* binds or
    imports. ``None`` when the callee is not found or says nothing.
    """
    if not isinstance(call.func, ast.Name):
        return None
    name = call.func.id
    if function is not None:
        for node in ast.walk(function):
            if (
                isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
                and node is not function
                and node.name == name
            ):
                returns = node.returns
                return None if returns is None else (ast.unparse(returns), module_name)
    called = _resolved(name, module_name)
    if not callable(called) or inspect.isclass(called):
        return None
    called = inspect.unwrap(called)
    if not inspect.isfunction(called):
        return None
    returned = inspect.get_annotations(called).get("return")
    if returned is None:
        return None
    return _annotation(returned), called.__module__


def _closed_options(annotation: str, module_name: str) -> frozenset[str]:
    """The options of an annotation each member of which is a ``Literal`` of
    texts or ``None``; empty when a member lets another value through.
    """
    read = expanded(annotation, module_name)
    members = _members(read)
    if not all(member == "None" or member.startswith("Literal[") for member in members):
        return frozenset()
    return _literal_options(read)


def _unpacked_source(
    value: ast.expr,
    index: int,
    width: int,
    function: ast.AST | None,
    module_name: str,
    depth: int,
) -> _Source:
    """What the item *index* of a *width*-tuple unpacked from *value* is made of.

    ``key, alpha = _resolve(...)`` reads the item of the callee's
    ``tuple[...]`` return annotation; ``a, b = "x", y`` the item written.
    """
    if isinstance(value, ast.Tuple) and len(value.elts) == width:
        return _source(value.elts[index], function, module_name, depth + 1)
    if isinstance(value, ast.Call):
        returned = _returned(value, function, module_name)
        if returned is not None:
            parsed = _generic(expanded(*returned))
            if (
                parsed is not None
                and parsed[0] in {"tuple", "Tuple"}
                and len(parsed[1]) == width
            ):
                options = _closed_options(parsed[1][index], returned[1])
                if options:
                    return _Source("literal", options)
    return _OPEN_SOURCE


def _literal_annotation(
    annotation: ast.expr | None, module_name: str
) -> frozenset[str]:
    if annotation is None:
        return frozenset()
    read = expanded(ast.unparse(annotation), module_name)
    return _literal_options(read) if _is_literal(read) else frozenset()


def _source(
    expression: ast.expr, function: ast.AST | None, module_name: str, depth: int
) -> _Source:
    """What *expression*, written in *function* of *module_name*, is made of."""
    if depth > _SOURCE_DEPTH:
        return _OPEN_SOURCE
    if isinstance(expression, ast.Constant):
        if isinstance(expression.value, str):
            return _Source("texts", frozenset({expression.value}))
        return (
            _Source("none", frozenset()) if expression.value is None else _OPEN_SOURCE
        )
    if isinstance(expression, ast.IfExp):
        return _merged(
            [
                _source(expression.body, function, module_name, depth + 1),
                _source(expression.orelse, function, module_name, depth + 1),
            ]
        )
    if isinstance(expression, ast.Call) and _calls_a_validator(
        expression, function, module_name
    ):
        return _Source("literal", frozenset())
    if isinstance(expression, ast.Call):
        # What a function annotated to return a Literal hands back.
        returned = _returned(expression, function, module_name)
        options = _closed_options(*returned) if returned is not None else frozenset()
        return _Source("literal", options) if options else _OPEN_SOURCE
    if isinstance(expression, ast.Name):
        return _name_source(expression, function, module_name, depth)
    if isinstance(expression, ast.Attribute):
        return _attribute_source(expression, function, module_name)
    if isinstance(expression, ast.Subscript) and isinstance(expression.value, ast.Name):
        table = getattr(_module_object(module_name), expression.value.id, None)
        if (
            isinstance(table, collections.abc.Mapping)
            and table
            and all(isinstance(held, str) for held in table.values())
        ):
            return _Source("texts", frozenset(table.values()))
    return _OPEN_SOURCE


def _name_source(
    name: ast.Name, function: ast.AST | None, module_name: str, depth: int
) -> _Source:
    """What the name read at *name* in *function* is made of.

    Read where Python binds it (:func:`ast_scan.binding_of`): a parameter by
    its annotation or what the callers of a private helper hand it, a local
    by what the statements of its own scope bind it to, a ``:=`` in a
    comprehension among them, a comprehension's variable by the items it
    walks, and a name no scope of *function* binds by the module's value.
    """
    if function is None:
        return _module_text(name.id, module_name)
    scope = binding_of(function, name, name.id)[1]
    if scope is None:
        return _module_text(name.id, module_name)
    if isinstance(scope, _COMPREHENSIONS):
        return _comprehended_source(scope, name.id, function, module_name, depth)
    if not isinstance(scope, ast.FunctionDef | ast.AsyncFunctionDef):
        return _OPEN_SOURCE
    for parameter in _parameters_of(scope):
        if parameter.arg != name.id:
            continue
        options = _literal_annotation(parameter.annotation, module_name)
        if options:
            return _Source("literal", options)
        if scope.name.startswith("_") and not scope.name.startswith("__"):
            return _callers_source(scope, name.id, module_name, depth)
        return _OPEN_SOURCE
    found = [
        source
        for node in _own_bindings(scope)
        for source in _bound_sources(node, name.id, function, module_name, depth)
    ]
    return _merged(found) if found else _module_text(name.id, module_name)


def _module_text(name: str, module_name: str) -> _Source:
    """The module's value of *name*, when it is a text; anything else is open."""
    value = getattr(_module_object(module_name), name, None)
    return (
        _Source("texts", frozenset({value})) if isinstance(value, str) else _OPEN_SOURCE
    )


def _own_bindings(scope: ast.AST) -> Iterator[ast.AST]:
    """The nodes of *scope*'s own that may bind a name of it: those it runs
    itself (:func:`ast_scan.scope_nodes`), and each ``:=`` in a comprehension
    it holds, which binds a name of *scope*, not of the comprehension.
    """
    for node in scope_nodes(scope):
        yield node
        if isinstance(node, _COMPREHENSIONS):
            pending = list(ast.iter_child_nodes(node))
            while pending:
                inner = pending.pop()
                if isinstance(inner, ast.NamedExpr):
                    yield inner
                if not isinstance(inner, _SCOPES):
                    pending.extend(ast.iter_child_nodes(inner))


def _bound_sources(
    node: ast.AST, name: str, function: ast.AST, module_name: str, depth: int
) -> list[_Source]:
    """What *node* binds *name* to, when it binds it."""
    if isinstance(node, ast.Assign):
        found = [
            _source(node.value, function, module_name, depth + 1)
            for target in node.targets
            if isinstance(target, ast.Name) and target.id == name
        ]
        if len(node.targets) == 1 and isinstance(node.targets[0], ast.Tuple):
            names = node.targets[0].elts
            found.extend(
                _unpacked_source(
                    node.value, index, len(names), function, module_name, depth
                )
                for index, bound in enumerate(names)
                if isinstance(bound, ast.Name) and bound.id == name
            )
        return found
    if isinstance(node, ast.AnnAssign | ast.NamedExpr) and (
        isinstance(node.target, ast.Name) and node.target.id == name
    ):
        if isinstance(node, ast.AnnAssign):
            options = _literal_annotation(node.annotation, module_name)
            if options:
                return [_Source("literal", options)]
        if node.value is None:
            return []
        return [_source(node.value, function, module_name, depth + 1)]
    if isinstance(node, ast.For | ast.AsyncFor) and (
        isinstance(node.target, ast.Name) and node.target.id == name
    ):
        return [_walked_source(node.iter, function, module_name, depth)]
    return []


def _walked_source(
    walked: ast.expr, function: ast.AST, module_name: str, depth: int
) -> _Source:
    """What each item of *walked* is made of: the items of a tuple, a list or
    a set written out; anything else is open.
    """
    if isinstance(walked, ast.Tuple | ast.List | ast.Set):
        return _merged(
            [_source(item, function, module_name, depth + 1) for item in walked.elts]
        )
    return _OPEN_SOURCE


def _comprehended_source(
    comprehension: ast.ListComp | ast.SetComp | ast.GeneratorExp | ast.DictComp,
    name: str,
    function: ast.AST,
    module_name: str,
    depth: int,
) -> _Source:
    """What a comprehension's variable *name* is made of: the items of what
    the loop that binds it walks.
    """
    found = [
        _walked_source(generator.iter, function, module_name, depth)
        for generator in comprehension.generators
        if isinstance(generator.target, ast.Name) and generator.target.id == name
    ]
    return _merged(found) if found else _OPEN_SOURCE


def _callers_source(
    function: ast.FunctionDef | ast.AsyncFunctionDef,
    name: str,
    module_name: str,
    depth: int,
) -> _Source:
    """What every caller of a private helper hands its parameter *name*.

    The first parameter of a method that is no static method, whatever it
    is called, is the receiver's when the call fills it itself
    (:func:`_fills_the_helpers_first`), and the call's first argument when
    it does not, as in a function or a static method, or a method called
    through its class (``Maker._helper(self, ...)``) or through the class a
    class method holds (``cls._helper(self, ...)``).
    The callers of a method are the calls that may reach it
    (:func:`_may_reach_method`), not every call of another class's method of
    its name.
    """
    _construction_sites()
    owner = _METHOD_OWNERS.get(id(function))
    defined = (
        _class_member(module_name, owner, function.name)
        if owner is not None
        else getattr(_module_object(module_name), function.name, None)
    )
    every = [
        argument.arg for argument in (*function.args.posonlyargs, *function.args.args)
    ]
    decorators = {
        decorator.id
        for decorator in function.decorator_list
        if isinstance(decorator, ast.Name)
    }
    static = "staticmethod" in decorators or function.name == "__new__"
    # The receiver of a method is its first parameter, whatever it is
    # called; of a function the guard places in no class, one called so.
    method = owner is not None or bool(every and every[0] in {"self", "cls"})
    receiver = 1 if every and method and not static else 0
    bound_to_class = (
        "classmethod" in decorators or function.name in _IMPLICIT_CLASS_METHODS
    )
    found: list[_Source] = []
    for caller_module, caller, call in _construction_sites().get(function.name, ()):
        if owner is not None:
            if not _may_reach_method(call, caller, caller_module, defined):
                continue
        elif getattr(_module_object(caller_module), function.name, None) is not defined:
            continue
        handed = _handed_in(
            call,
            name,
            every[receiver:]
            if _fills_the_helpers_first(
                call, caller, caller_module, bound_to_class=bound_to_class
            )
            else every,
            keyword=all(a.arg != name for a in function.args.posonlyargs),
        )
        if not isinstance(handed, ast.expr):
            return _OPEN_SOURCE
        found.append(_source(handed, caller, caller_module, depth + 1))
    return _merged(found) if found else _OPEN_SOURCE


def _class_named(module_name: str, owner: str) -> type | None:
    """The class of module *module_name* whose qualified name is *owner*."""
    holder: object = _module_object(module_name)
    for part in owner.split("."):
        holder = getattr(holder, part, None)
    return holder if inspect.isclass(holder) else None


def _class_member(module_name: str, owner: str, name: str) -> object | None:
    """The function the class *owner* of module *module_name* holds as
    *name*, its own or a base's, unwrapped of ``staticmethod`` and
    ``classmethod``.
    """
    holder = _class_named(module_name, owner)
    if holder is None:
        return None
    return _unwrapped(getattr(holder, name, None))


def _held_by_a_class_over(owner: type, name: str, defined: object) -> bool:
    """Whether *owner*, or a class over it, holds *defined* as *name*: a
    call of ``self.name`` in a method of *owner* runs what the class of the
    instance holds, and that may be a class over *owner*, a subclass that
    overrides the name or one that mixes it in from another base.
    """
    pending: list[type] = [owner]
    seen: set[type] = set()
    while pending:
        later = pending.pop()
        if later in seen:
            continue
        seen.add(later)
        if _unwrapped(getattr(later, name, None)) is defined:
            return True
        pending.extend(later.__subclasses__())
    return False


def _unwrapped(member: object) -> object | None:
    """*member* unwrapped of a bound method's instance and of decorators."""
    function = getattr(member, "__func__", member)
    return inspect.unwrap(function) if callable(function) else None


def _may_reach_method(
    call: ast.Call, caller: ast.AST | None, caller_module: str, defined: object
) -> bool:
    """Whether *call*, written in *caller* in *caller_module*, may run the
    method *defined*: a call on ``self`` or ``cls`` runs what the class of
    the instance holds of the name, the caller's class or a class over it
    (:func:`_held_by_a_class_over`), one through a class or a module what
    that holds, and a bare name a function, never a method; a call on any
    other object may run it.
    """
    if defined is None:
        return True
    func = call.func
    if isinstance(func, ast.Name):
        return False
    if not (isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name)):
        return True
    head = func.value.id
    if head in {"self", "cls"}:
        owner = _METHOD_OWNERS.get(id(caller)) if caller is not None else None
        held = _class_named(caller_module, owner) if owner is not None else None
        if held is None:
            return True
        return _held_by_a_class_over(held, func.attr, defined)
    imported = _local_imports(caller, caller_module) if caller is not None else {}
    holder = (
        imported[head]
        if head in imported
        else getattr(_module_object(caller_module), head, None)
    )
    if inspect.isclass(holder) or inspect.ismodule(holder):
        return _unwrapped(getattr(holder, func.attr, None)) is defined
    return True


def _field_options(record: object, name: str) -> frozenset[str]:
    if not (inspect.isclass(record) and dataclasses.is_dataclass(record)):
        return frozenset()
    for field in dataclasses.fields(record):
        if field.name == name:
            read = expanded(_annotation(field.type), _field_module(record, name))
            return _literal_options(read) if _is_literal(read) else frozenset()
    return frozenset()


def _attribute_source(
    expression: ast.Attribute, function: ast.AST | None, module_name: str
) -> _Source:
    """A field read off a record whose class types it with a ``Literal``.

    ``self.<field>`` in a method of the record's class, a parameter annotated
    with the record, or a local bound to what a function annotated to return
    it hands back (a function of the module, one it imports, or one nested in
    the function the field is read in). A record class imported only under
    ``TYPE_CHECKING`` is found where it is imported from.
    """
    module = _module_object(module_name)
    holder = expression.value
    if not isinstance(holder, ast.Name) or function is None or module is None:
        return _OPEN_SOURCE
    # The holder is the name its own scope binds: a parameter of the function,
    # or a local bound where the read reaches it, never a name of the same
    # spelling a comprehension, a lambda or a nested function binds.
    held = _bound_at(function, holder)
    candidates: list[object] = [
        _resolved(ast.unparse(parameter.annotation).strip("'\""), module_name)
        for parameter in _parameters_of(function)
        if parameter.arg == holder.id
        and parameter.annotation is not None
        and held[1] is function
    ]
    for binding in _bindings(function):
        if not any(
            isinstance(target, ast.Name) and _bound_at(function, target) == held
            for target in binding.targets
        ):
            continue
        if binding.annotation is not None:
            # ``held: Record = ...`` names the record it holds.
            candidates.append(
                _resolved(ast.unparse(binding.annotation).strip("'\""), module_name)
            )
        if isinstance(binding.value, ast.Call):
            called = getattr(module, _call_name(binding.value), None)
            if inspect.isclass(called):
                candidates.append(called)
                continue
            returned = _returned(binding.value, function, module_name)
            if returned is not None:
                candidates.append(_resolved(returned[0].strip("'\""), returned[1]))
    for candidate in candidates:
        options = _field_options(candidate, expression.attr)
        if options:
            return _Source("literal", options)
    return _OPEN_SOURCE


def _argument_for(
    call: ast.Call, field: dataclasses.Field[object], positional: list[str]
) -> ast.expr | None | str:
    """What a call to a record's constructor hands *field*: the expression,
    ``None`` when the field keeps its default, or ``"**"`` when a spread of
    keywords may (:func:`_handed_in`).
    """
    return _handed_in(call, field.name, positional)


def _handed_in(
    call: ast.Call, name: str, positional: list[str], *, keyword: bool = True
) -> ast.expr | None | str:
    """What *call* hands the parameter *name*: its keyword, wherever it is
    written, or the argument in its place before any ``*`` argument, which
    no ``*`` argument or ``**`` mapping may then fill too, since the call
    would raise; ``"**"`` when a ``*`` argument at or before its place, or a
    mapping, may hand it anything; ``None`` when nothing does. A parameter
    that takes no keyword (*keyword*), a positional-only one, is filled by
    neither a keyword nor a mapping: what they hand goes to ``**kwargs``.
    """
    for item in call.keywords if keyword else ():
        if item.arg == name:
            return item.value
    if name in positional:
        index = positional.index(name)
        if any(
            isinstance(argument, ast.Starred) for argument in call.args[: index + 1]
        ):
            return "**"
        if index < len(call.args):
            return call.args[index]
    if keyword and any(item.arg is None for item in call.keywords):
        return "**"
    return None


def constant_fields() -> Iterator[Choice]:
    """Every public record field of text that the package fills from fixed texts.

    A field annotated ``str`` (or ``tuple[str, ...]``) that every call to its
    record's constructor in the package fills with a string constant, a
    ``Literal``-typed value, or a choice from a fixed set of them, is a closed
    vocabulary typed open: a reader of the record cannot tell the four kinds
    of a silencer from free text. Each value is followed back through locals,
    the callers of a private helper and the fields of the records it is read
    off. A field no call fills, or one call fills from an open text, is not
    held to it. This is rule A21 for a record.
    """
    for home, qualname, target in _targets():
        if not inspect.isclass(target):
            continue
        if not dataclasses.is_dataclass(target) or issubclass(target, CatalogueRow):
            continue
        record: type = target
        fields = dataclasses.fields(record)
        positional = [
            field.name for field in fields if field.init and not field.kw_only
        ]
        for field in fields:
            read = expanded(_annotation(field.type), _field_module(record, field.name))
            collection = takes_any_strings(read)
            if not (collection or takes_any_string(read)):
                continue
            if (home, qualname, field.name) in OPEN:
                continue
            sources: list[_Source] = []
            for module_name, function, call in _construction_sites().get(
                record.__name__, ()
            ):
                if (
                    getattr(_module_object(module_name), record.__name__, None)
                    is not record
                ):
                    continue
                handed = _argument_for(call, field, positional)
                if handed == "**":
                    sources.append(_OPEN_SOURCE)
                elif handed is None:
                    default = field.default
                    sources.append(
                        _Source("texts", frozenset({default}))
                        if isinstance(default, str)
                        else _Source("none", frozenset())
                        if default is None
                        else _OPEN_SOURCE
                    )
                elif collection and isinstance(handed, ast.Tuple | ast.List):
                    sources.append(
                        _merged(
                            [
                                _source(item, function, module_name, 0)
                                for item in handed.elts
                            ]
                        )
                    )
                elif isinstance(handed, ast.expr):
                    sources.append(_source(handed, function, module_name, 0))
            built = _merged(sources) if sources else _OPEN_SOURCE
            if built.kind in {"texts", "literal"}:
                spelled = ", ".join(repr(text) for text in sorted(built.texts)[:6])
                yield Choice(
                    home,
                    qualname,
                    field.name,
                    _annotation(field.type),
                    (
                        f"every one of the {len(sources)} constructions in the "
                        f"package fills it with {spelled or 'a checked choice'}",
                    ),
                )


def _parents(tree: ast.AST) -> dict[ast.AST, ast.AST]:
    return {
        child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)
    }


def _mentions(node: ast.AST, is_raw: Callable[[ast.expr], bool]) -> bool:
    return any(isinstance(part, ast.expr) and is_raw(part) for part in ast.walk(node))


def _is_none(node: ast.expr) -> bool:
    return isinstance(node, ast.Constant) and node.value is None


def _never(node: ast.expr) -> bool:
    """No expression: a single choice has no emptiness to ask about."""
    return False


def _one_text(node: ast.expr) -> tuple[type, ...]:
    """The form of a single choice: a text."""
    return (str,)


def _classes_named(
    node: ast.expr, names: Mapping[str, object] | None = None
) -> tuple[type, ...] | None:
    """The classes an ``isinstance`` test or a class pattern names, read in
    *names* (a function's namespace), the builtins and :mod:`collections.abc`;
    ``None`` when one of them is not a class read there.
    """
    if isinstance(node, ast.Tuple):
        parts = [_classes_named(each, names) for each in node.elts]
    elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
        parts = [_classes_named(node.left, names), _classes_named(node.right, names)]
    else:
        found = _named_object(node, names)
        origin = typing.get_origin(found) or found
        return (origin,) if isinstance(origin, type) else None
    if any(part is None for part in parts):
        return None
    return tuple(cls for part in parts if part is not None for cls in part)


def _named_object(node: ast.expr, names: Mapping[str, object] | None) -> object:
    """The object a name or a dotted name stands for in *names*, the builtins,
    :mod:`collections.abc` or the modules imported (``np.ndarray``,
    ``collections.abc.Mapping``), or ``None``.
    """
    if isinstance(node, ast.Attribute):
        owner = _named_object(node.value, names)
        return getattr(owner, node.attr, None) if owner is not None else None
    if not isinstance(node, ast.Name):
        return None
    for scope in (names or {}, vars(builtins), vars(collections.abc)):
        if node.id in scope:
            return scope[node.id]
    return sys.modules.get(node.id)


class _Subject(NamedTuple):
    """What the path checks know of a choice: the expressions that hold it
    (*raw*), the one that is the whole of a collection of choices, whose
    emptiness says only that there is nothing to check (*whole*), the
    options its ``Literal`` lists (*listed*), for the items, keys or values
    of a choice that is also taken as one text, the expressions that hold
    the whole value, which hold none of them when they equal a text
    (*textless*), the classes of the values an expression that holds the
    choice takes that hold what the check reads (*forms*: a text for one
    choice, a mapping for the keys of ``Mapping[Side, ...]``), the classes
    a test of the form names (*classes*), and whether a value that holds
    nothing to check is one the annotation lists (*nontext*): a single
    choice of texts alone takes no other value, so one that is no text is
    refused with ``TypeError`` by the check (rule A45) and is no value to
    leave with before it.
    """

    raw: Callable[[ast.expr], bool]
    whole: Callable[[ast.expr], bool]
    listed: frozenset[str]
    textless: Callable[[ast.expr], bool] = _never
    forms: Callable[[ast.expr], tuple[type, ...]] = _one_text
    classes: Callable[[ast.expr], tuple[type, ...] | None] = _classes_named
    nontext: bool = True


def _overlaps(form: type, cls: type) -> bool:
    """Whether a value of *form* that holds something to check can be an
    instance of *cls*.

    A text holds no item, key or value, so a class of texts meets the form of
    a collection (``isinstance(sides, str)`` against ``Sequence[Side]``) only
    in a value that holds none of them; a form the guard does not know
    (``object``) meets every class.
    """
    if issubclass(form, cls):
        return True
    if not issubclass(cls, form):
        return False
    return form in {str, object} or not issubclass(cls, str)


def _form_holds_none(
    forms: tuple[type, ...], classes: tuple[type, ...], *, truth: bool
) -> bool:
    """Whether a value that is (*truth*) or is not an instance of one of
    *classes* holds nothing a check of the choice reads, the choice taking
    *forms* when it holds something.

    Being one of them holds nothing when no form meets any of them
    (:func:`_overlaps`); being none of them, when every form is one of them.
    """
    if truth:
        return not any(_overlaps(form, cls) for form in forms for cls in classes)
    return all(any(issubclass(form, cls) for cls in classes) for form in forms)


def _holds_none(test: ast.expr, subject: _Subject, *, truth: bool) -> bool:
    """Whether *test* is about the form of the choice and coming out *truth*
    means it holds nothing a check of it reads.

    A check of a choice may sit behind such a test, and a path may leave
    before the check through one, without leaving a choice unchecked: ``if
    text is not None: check``, ``if text is None: return``, ``if not
    isinstance(text, str): return``, ``if not texts: return`` (of a
    collection, which holds nothing to check when it is empty), and ``not``,
    ``and`` and ``or`` of such tests. A path that holds no text holds
    nothing to check only when the annotation lists such a value
    (*nontext* of :class:`_Subject`): for a ``Literal`` of texts alone, a
    number or ``None`` is refused with ``TypeError`` by the check, and a
    path that leaves with it before the check leaves it unrefused. The way the test comes out is what
    counts: ``if text is not None: return`` and ``if isinstance(text, str):
    return`` leave with the text, ``if texts: return`` with the items, and
    ``if isinstance(sides, Mapping): return`` with the keys of the mapping
    the keys' check reads, though not with a single choice. A test of the
    text (``mode == "fast"``, ``mode in _QUICK``, ``not mode``) is no test
    of the form, and one that also asks something else (``strict and text
    is not None``) holds nothing to check only where its test of the form
    says so.
    """
    if isinstance(test, ast.BoolOp):
        parts = [_holds_none(value, subject, truth=truth) for value in test.values]
        # An ``and`` that holds, or an ``or`` that fails, holds every part.
        every_part = isinstance(test.op, ast.And) == truth
        return any(parts) if every_part else all(parts)
    if isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not):
        return _holds_none(test.operand, subject, truth=not truth)
    if subject.whole(test):
        # A collection that tests false is empty.
        return not truth
    if isinstance(test, ast.Compare):
        return _none_holds_none(test, subject, truth=truth)
    if not (
        isinstance(test, ast.Call)
        and isinstance(test.func, ast.Name)
        and test.func.id == "isinstance"
        and len(test.args) == _PAIR
        and subject.raw(test.args[0])
    ):
        return False
    classes = subject.classes(test.args[1])
    return (
        subject.nontext
        and classes is not None
        and _form_holds_none(subject.forms(test.args[0]), classes, truth=truth)
    )


def _none_holds_none(test: ast.Compare, subject: _Subject, *, truth: bool) -> bool:
    """:func:`_holds_none` for a comparison: ``text is None`` holding, or
    ``text is not None`` failing, leaves with ``None``, which holds nothing
    to check when the annotation lists it (*nontext*); any other comparison
    is no test of the form.
    """
    sides = [test.left, *test.comparators]
    if (
        len(test.ops) == 1
        and isinstance(test.ops[0], ast.Is | ast.IsNot)
        and any(subject.raw(side) for side in sides)
        and any(_is_none(side) for side in sides)
    ):
        return subject.nontext and truth == isinstance(test.ops[0], ast.Is)
    return False


def _texts_of(node: ast.expr) -> frozenset[str]:
    """The texts a string, or a tuple, list or set of strings, writes out;
    empty for anything else.
    """
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return frozenset({node.value})
    if isinstance(node, ast.Tuple | ast.List | ast.Set):
        texts = [
            item.value
            for item in node.elts
            if isinstance(item, ast.Constant) and isinstance(item.value, str)
        ]
        if len(texts) == len(node.elts):
            return frozenset(texts)
    return frozenset()


def _implies_listed(test: ast.expr, subject: _Subject, *, truth: bool) -> bool:
    """Whether *test* coming out *truth* means the choice holds one of the
    options its ``Literal`` lists, or holds no part to check.

    ``if radiation == "unknown": return ...`` before the check leaves the
    function only for ``"unknown"``, an option, so no misspelling leaves
    with it; ``if mode == "typo": return`` and ``if mode != "fast": return``
    let a text the ``Literal`` does not list leave unchecked. For the keys
    of ``Pace | Mapping[Side, ...]``, ``if sides == "fast": return`` leaves
    with a text, which holds no key (*textless*), whether or not the text is
    a side; ``if side == "fast": continue`` skips a key spelt as a pace.
    """
    if isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not):
        return _implies_listed(test.operand, subject, truth=not truth)
    if isinstance(test, ast.BoolOp):
        parts = [_implies_listed(value, subject, truth=truth) for value in test.values]
        # An ``and`` that holds, or an ``or`` that fails, holds every part.
        every_part = isinstance(test.op, ast.And) == truth
        return any(parts) if every_part else all(parts)
    if not (isinstance(test, ast.Compare) and len(test.ops) == 1):
        return False
    operator, left, right = test.ops[0], test.left, test.comparators[0]
    if isinstance(operator, ast.Eq | ast.NotEq):
        if subject.raw(left):
            compared = left
            texts = _texts_of(right) if isinstance(right, ast.Constant) else frozenset()
        elif subject.raw(right):
            compared = right
            texts = _texts_of(left) if isinstance(left, ast.Constant) else frozenset()
        else:
            return False
        positive = isinstance(operator, ast.Eq) == truth
    elif isinstance(operator, ast.In | ast.NotIn) and subject.raw(left):
        compared = left
        texts = _texts_of(right)
        positive = isinstance(operator, ast.In) == truth
    else:
        return False
    return (
        positive
        and bool(texts)
        and (texts <= subject.listed or subject.textless(compared))
    )


def _pattern_holds_none(
    pattern: ast.pattern, subject: _Subject, matched: ast.expr
) -> bool:
    """Whether a value *pattern* matches holds nothing a check of the choice
    reads, by its form: ``None`` (or a flag), or a class the choice holding
    something never is (:func:`_form_holds_none`), the annotation listing
    such a value (*nontext* of :class:`_Subject`).
    """
    if isinstance(pattern, ast.MatchOr):
        return all(
            _pattern_holds_none(option, subject, matched) for option in pattern.patterns
        )
    if isinstance(pattern, ast.MatchAs):
        return pattern.pattern is not None and _pattern_holds_none(
            pattern.pattern, subject, matched
        )
    if isinstance(pattern, ast.MatchSingleton):
        return subject.nontext
    if isinstance(pattern, ast.MatchClass):
        classes = subject.classes(pattern.cls)
        return (
            subject.nontext
            and classes is not None
            and _form_holds_none(subject.forms(matched), classes, truth=True)
        )
    return False


def _case_holds_none(
    case: ast.match_case, subject: _Subject, matched: ast.expr
) -> bool:
    """Whether the paths through *case* of a ``match`` on the choice hold
    nothing a check of it reads: ``case None: return`` before the check
    leaves none unchecked, ``case str(): return`` leaves the text.
    """
    if case.guard is not None and _taken_safely(case.guard, subject, truth=True):
        return True
    return _pattern_holds_none(case.pattern, subject, matched)


def _taken_safely(test: ast.expr, subject: _Subject, *, truth: bool) -> bool:
    """Whether the paths on which *test* comes out *truth* hold no text the
    choice's check would refuse: coming out *truth* means, by the choice's
    form, that it holds nothing the check reads (:func:`_holds_none`), or
    that it holds a listed option (:func:`_implies_listed`).
    """
    return _holds_none(test, subject, truth=truth) or _implies_listed(
        test, subject, truth=truth
    )


#: The expressions that run an element once for each item their loops take.
_COMPREHENSIONS = (ast.ListComp, ast.SetComp, ast.GeneratorExp, ast.DictComp)


#: The calls that draw every item of a generator handed to them; ``any`` and
#: ``all`` stop at the first item that settles them.
_DRAWING_WHOLE = frozenset(
    {"list", "tuple", "set", "frozenset", "dict", "sorted", "sum", "min", "max"}
)


def _drawn_whole(generator: ast.GeneratorExp, parents: dict[ast.AST, ast.AST]) -> bool:
    """Whether a call draws every item of *generator* where it is written."""
    call = parents.get(generator)
    return (
        isinstance(call, ast.Call)
        and generator in call.args
        and (
            (isinstance(call.func, ast.Name) and call.func.id in _DRAWING_WHOLE)
            or (isinstance(call.func, ast.Attribute) and call.func.attr == "join")
        )
    )


def _branches_away(
    holder: ast.AST,
    child: ast.AST,
    subject: _Subject,
    parents: dict[ast.AST, ast.AST],
) -> bool:
    """Whether *holder* runs *child* on some paths only, and a path that skips
    it may hold a text the check would refuse (:func:`_taken_safely`).

    A later link of a chained comparison runs only when the links before it
    hold, ``python -O`` leaves an ``assert`` out, and the element of a
    generator runs only as far as something draws from it.
    """
    if isinstance(holder, ast.Compare) and child in holder.comparators[1:]:
        return True
    if isinstance(holder, ast.Assert):
        return True
    if (
        isinstance(holder, ast.GeneratorExp)
        and child not in holder.generators
        and not _drawn_whole(holder, parents)
    ):
        return True
    if isinstance(holder, ast.If) and child is not holder.test:
        # The paths that skip a statement of the body are those on which the
        # test fails, and those that skip one of the else block pass it.
        return not _taken_safely(holder.test, subject, truth=child not in holder.body)
    if isinstance(holder, ast.IfExp) and child is not holder.test:
        return not _taken_safely(holder.test, subject, truth=child is not holder.body)
    if isinstance(holder, ast.While):
        return child is not holder.test
    if isinstance(holder, ast.BoolOp) and child in holder.values:
        # An ``and`` skips the rest at the first part that fails, an ``or``
        # at the first that holds.
        skipped_at = isinstance(holder.op, ast.Or)
        before = holder.values[: holder.values.index(child)]
        return not all(
            _taken_safely(value, subject, truth=skipped_at) for value in before
        )
    if isinstance(holder, ast.For | ast.AsyncFor) and child is not holder.iter:
        return not _mentions(holder.iter, subject.raw)
    if isinstance(holder, _COMPREHENSIONS) and child not in holder.generators:
        # The element runs once for each item every filter keeps, and only
        # when each loop has an item: a loop over something else than the
        # choice may have none, as a ``for`` statement may, and a filter
        # skips the items it fails for, as a ``continue`` does.
        return not all(
            _mentions(loop.iter, subject.raw)
            and all(_taken_safely(test, subject, truth=False) for test in loop.ifs)
            for loop in holder.generators
        )
    if isinstance(holder, ast.Try):
        return child in holder.orelse
    return isinstance(
        holder,
        ast.ExceptHandler
        | ast.match_case
        | ast.Lambda
        | ast.FunctionDef
        | ast.AsyncFunctionDef
        | ast.comprehension,
    )


def _on_some_path_only(
    node: ast.AST,
    parents: dict[ast.AST, ast.AST],
    subject: _Subject,
    root: ast.AST,
) -> bool:
    """Whether *node* runs on some paths through *root* and not on others,
    and a path that skips it may hold a text its check would refuse.
    """
    child, holder = node, parents.get(node)
    while holder is not None and holder is not root:
        if _branches_away(holder, child, subject, parents):
            return True
        child, holder = holder, parents.get(holder)
    return False


#: The statements that open a scope of their own: a ``return`` inside one
#: ends a path of that scope, not of the function around it.
_SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)
_LOOPS = (ast.For, ast.AsyncFor, ast.While)


def _block_before(holder: ast.AST, child: ast.AST) -> list[ast.stmt]:
    """The statements of *holder*'s block that run before *child* in it."""
    for field in ("body", "orelse", "finalbody", "handlers", "cases"):
        block = getattr(holder, field, None)
        if isinstance(block, list) and child in block:
            return block[: block.index(child)]
    return []


def _own_nodes(statement: ast.AST) -> Iterator[ast.AST]:
    """The nodes of *statement*, nested scopes left out."""
    pending = [statement]
    while pending:
        node = pending.pop()
        yield node
        pending.extend(
            child
            for child in ast.iter_child_nodes(node)
            if not isinstance(child, _SCOPES)
        )


def _behind_a_test_of(
    node: ast.AST,
    statement: ast.AST,
    parents: dict[ast.AST, ast.AST],
    subject: _Subject,
) -> bool:
    """Whether *node*, inside *statement*, runs only behind a test of the
    choice that lets no text its check would refuse through: one of its form
    that holds only where it holds nothing to check (``if text is None:
    return``, ``case None: return``) or one that holds only for a listed
    option (``if method == "vdi2081": return ...``), :func:`_taken_safely`.
    """
    child, holder = node, parents.get(node)
    while holder is not None:
        if (
            isinstance(holder, ast.If | ast.IfExp | ast.While)
            and child is not holder.test
            and _taken_safely(
                holder.test,
                subject,
                truth=child is holder.body
                if isinstance(holder, ast.IfExp)
                else child in holder.body,
            )
        ) or (
            isinstance(holder, ast.Match)
            and isinstance(child, ast.match_case)
            and subject.raw(holder.subject)
            and _case_holds_none(child, subject, holder.subject)
        ):
            return True
        if holder is statement:
            return False
        child, holder = holder, parents.get(holder)
    return False


def _ends_a_path(
    node: ast.AST,
    statement: ast.AST,
    parents: dict[ast.AST, ast.AST],
) -> bool:
    """Whether *node*, inside *statement*, leaves the code after *statement*:
    a ``return`` of the function, or a ``continue`` or ``break`` of a loop
    *statement* sits in (one of a loop inside *statement* stays in it).
    """
    if isinstance(node, ast.Return):
        return True
    if not isinstance(node, ast.Continue | ast.Break):
        return False
    child: ast.AST = node
    holder = parents.get(node)
    while holder is not None:
        if isinstance(holder, _LOOPS) and child not in holder.orelse:
            return False
        if holder is statement:
            return True
        child, holder = holder, parents.get(holder)
    return True


def _left_before(
    node: ast.AST,
    parents: dict[ast.AST, ast.AST],
    subject: _Subject,
    root: ast.AST,
    checked: Callable[[ast.AST], bool],
) -> bool:
    """Whether a path through *root* can leave it before *node* runs with a
    text the check would refuse.

    A ``return`` in a statement before *node*, in *node*'s block or any block
    around it, ends the paths that take it; so does a ``continue`` or a
    ``break`` of a loop *node* sits in. One behind a test of the choice that
    lets no such text through (``if text is None: return``, ``if method ==
    "vdi2081": return ...``, :func:`_behind_a_test_of`), or one a check of
    the choice runs before (*checked*), leaves no choice unchecked.
    """
    child, holder = node, parents.get(node)
    while holder is not None and child is not root:
        for statement in _block_before(holder, child):
            for inner in _own_nodes(statement):
                if (
                    _ends_a_path(inner, statement, parents)
                    and not _behind_a_test_of(inner, statement, parents, subject)
                    and not checked(inner)
                ):
                    return True
        child, holder = holder, parents.get(holder)
    return False


class _Check(NamedTuple):
    """One check a choice reaches: whether every path runs it, and whether it
    refuses a value that is not a text with ``TypeError`` (a shared validator)
    or only an unknown text, with ``ValueError`` (``if text not in OPTIONS``).
    """

    every_path: bool
    validator: bool


def _keeps_keys(
    value: ast.expr,
    target: Callable[[ast.expr], bool],
    options: frozenset[str] = frozenset(),
) -> bool:
    """Whether *value* is a dict comprehension that keeps the target's keys.

    ``{side: float_keyed(row) for side, row in limits.items()}`` or ``{side:
    0.0 for side in limits}`` maps each key of ``limits`` to a new value and
    keeps the key as the caller wrote it. A filter drops the keys it fails
    for before anything reads them, so ``if side in _SIDES`` or ``if row``
    keeps only some: the comprehension keeps them all only when every filter
    fails for no key but an option of the ``Literal``'s *options* (``if side
    != "top"``) or asks only the key's form (:func:`_taken_safely`).
    """
    if not isinstance(value, ast.DictComp) or len(value.generators) != 1:
        return False
    loop = value.generators[0]
    source = loop.iter
    bound = loop.target
    if (
        isinstance(source, ast.Call)
        and isinstance(source.func, ast.Attribute)
        and source.func.attr == "items"
        and not source.args
    ):
        source = source.func.value
        if not (isinstance(bound, ast.Tuple) and len(bound.elts) == 2):
            return False
        bound = bound.elts[0]
    if not (
        isinstance(bound, ast.Name)
        and isinstance(value.key, ast.Name)
        and value.key.id == bound.id
        and target(_held(source))
    ):
        return False
    key = _Subject(_the_name(bound.id), _never, options)
    return all(_taken_safely(test, key, truth=False) for test in loop.ifs)


def _carries(
    value: ast.expr,
    target: Callable[[ast.expr], bool],
    options: frozenset[str] = frozenset(),
) -> bool:
    """Whether *value* holds the target's items: the target itself, a call
    that only holds its items (``tuple(x)``), the one-item tuple ``(x,)``
    that wraps a single choice of a choice-or-sequence parameter, or a dict
    comprehension that keeps its keys (:func:`_keeps_keys`, among the
    ``Literal``'s *options*).
    """
    value = _held(value)
    if _keeps_keys(value, target, options):
        return True
    if (
        isinstance(value, ast.Call)
        and isinstance(value.func, ast.Name)
        and value.func.id == "dict"
        and len(value.args) == 1
        and not value.keywords
    ):
        # dict(levels) or dict(levels.items()): the same keys.
        source = value.args[0]
        if (
            isinstance(source, ast.Call)
            and isinstance(source.func, ast.Attribute)
            and source.func.attr == "items"
            and not source.args
        ):
            source = source.func.value
        return target(_held(source))
    return target(value) or (
        isinstance(value, ast.Tuple) and len(value.elts) == 1 and target(value.elts[0])
    )


def _with_copies(
    tree: ast.AST,
    target: Callable[[ast.expr], bool],
    options: frozenset[str] = frozenset(),
) -> Callable[[ast.expr], bool]:
    """*target* widened to the locals bound to a copy of its items.

    ``rows = tuple(dict.fromkeys(parameters))`` or ``efforts = (effort,) if
    isinstance(effort, str) else tuple(effort)``: a check of each item of
    the local is a check of each item of the target. *options* are the texts
    the choice's ``Literal`` lists (:func:`_carries`).
    """
    copies: set[_Bound] = set()
    for binding in _bindings(tree):
        written = _one_target(binding)
        if written is None:
            continue
        value = binding.value
        branches = (
            [value.body, value.orelse] if isinstance(value, ast.IfExp) else [value]
        )
        if all(_carries(branch, target, options) for branch in branches):
            copies.add(_bound_at(tree, written))
    a_copy = _named(tree, copies)

    def matches(node: ast.expr) -> bool:
        return target(node) or a_copy(node)

    return matches


def _wrapping_copies(tree: ast.AST, target: Callable[[ast.expr], bool]) -> set[_Bound]:
    """The locals bound to a one-item tuple of the target, on some branch,
    each with the scope that binds it.

    ``given = (sides,) if isinstance(sides, str) else sides`` holds the
    single choice of a choice-or-sequence parameter as its one item, so a
    check of each item of ``given`` checks the single choice too.
    """
    names: set[_Bound] = set()
    for binding in _bindings(tree):
        written = _one_target(binding)
        if written is None:
            continue
        value = binding.value
        branches = (
            [value.body, value.orelse] if isinstance(value, ast.IfExp) else [value]
        )
        if any(
            isinstance(branch, ast.Tuple)
            and len(branch.elts) == 1
            and target(branch.elts[0])
            for branch in map(_held, branches)
        ):
            names.add(_bound_at(tree, written))
    return names


def _value_names(tree: ast.AST, target: Callable[[ast.expr], bool]) -> set[_Bound]:
    """The names a loop or a comprehension binds to each value of a mapping
    target, each with the scope that binds it.

    The value of ``for side, value in sides.items()`` and the name of ``for
    value in sides.values()``.
    """
    names: set[_Bound] = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.For | ast.AsyncFor | ast.comprehension):
            continue
        source, bound = node.iter, node.target
        if not (
            isinstance(source, ast.Call)
            and isinstance(source.func, ast.Attribute)
            and source.func.attr in {"items", "values"}
            and not source.args
            and target(_held(source.func.value))
        ):
            continue
        if source.func.attr == "items":
            if not (isinstance(bound, ast.Tuple) and len(bound.elts) == _PAIR):
                continue
            bound = bound.elts[1]
        if isinstance(bound, ast.Name):
            names.add(_bound_at(tree, bound))
    return names


#: The parts of a choice a check may cover, each a branch of its annotation:
#: the choice as one value (``Literal[...]``), each item of a sequence or key
#: of a mapping (``Sequence[Side]``, ``Mapping[Side, ...]``), and each value
#: of a mapping whose values may be a choice (``Mapping[..., Boundary |
#: float]``).
_WHOLE, _ITEMS, _VALUES = "the choice itself", "each item or key", "each value"
_PAIR = 2


def _branches(annotation: str) -> dict[str, frozenset[str]]:
    """The parts of a ``Literal`` choice its annotation lets a caller write,
    each with the options its own ``Literal`` lists.

    ``Boundary | Mapping[Side, Boundary | float]`` takes a choice as one
    value, a side as each key and a choice as each value: three parts, each
    of which a check must cover, a key against the sides and a value against
    the boundaries. The annotation is read with its aliases spelt out
    (:func:`expanded`), so a ``Literal`` is one by what it is, not by a name
    another module gives one.
    """
    found: dict[str, frozenset[str]] = {}

    def add(part: str, annotations: list[str]) -> None:
        literals = [each for each in annotations if each.startswith("Literal[")]
        if literals:
            options = frozenset(
                text for each in literals for text in _literal_options(each)
            )
            found[part] = found.get(part, frozenset()) | options

    for member in _members(annotation):
        add(_WHOLE, [member])
        item = _item(member)
        if item is not None:
            add(_ITEMS, _members(item))
        parsed = _generic(member)
        if parsed is not None and parsed[0] in _MAPPINGS and len(parsed[1]) == _PAIR:
            add(_VALUES, _members(parsed[1][1]))
    return found


def _forms(annotation: str, part: str | None, *, collection: bool) -> tuple[type, ...]:
    """The classes of the values a choice takes that hold what *part* checks.

    One text is a ``str``; the items or keys of a choice are held by the
    collections and mappings of its annotation (the keys of ``Boundary |
    Mapping[Side, ...]`` by a mapping only, so ``if isinstance(sides,
    Mapping): return`` leaves with them), its values by its mappings, and a
    choice read whole (*part* ``None``) by every member that holds a text. An
    origin the guard does not know is ``object``, which no test of the form
    tells apart from any other.
    """
    if part == _WHOLE or (part is None and not collection):
        return (str,)
    found: list[type] = []
    for member in _members(annotation):
        if part is None and member.startswith("Literal["):
            found.append(str)
            continue
        parsed = _generic(member)
        if parsed is None:
            continue
        origin, arguments = parsed
        item = _item(member)
        items = item is not None and any(
            each.startswith("Literal[") for each in _members(item)
        )
        values = (
            origin in _MAPPINGS
            and len(arguments) == _PAIR
            and any(each.startswith("Literal[") for each in _members(arguments[1]))
        )
        if (items and part in {None, _ITEMS}) or (values and part in {None, _VALUES}):
            found.append(_ORIGINS.get(origin, object))
    return tuple(dict.fromkeys(found)) or (object,)


def _part_verdict(
    function: Callable[..., object], name: str, annotation: str, *, field: bool
) -> str | None:
    """What is wrong with how one part of a choice of several parts is checked.

    A choice whose annotation has more than one part (:func:`_branches`)
    passes only when every part reaches a check on every path: a check of
    the single name says nothing of the keys of a mapping, nor a check of
    the keys of its values.
    """
    branches = _branches(annotation)
    if len(branches) < _PAIR:
        return None
    for branch, options in branches.items():
        verdict = _verdict(
            _checks_of(
                function,
                name,
                field=field,
                collection=True,
                depth=0,
                options=options,
                part=branch,
                forms=_forms(annotation, branch, collection=True),
            )
        )
        if verdict is not None:
            return f"{branch}: {verdict}"
    return None


def _choice_verdict(
    function: Callable[..., object] | None,
    name: str,
    annotation: str,
    *,
    field: bool,
) -> str | None:
    """What is wrong with how the choice *name* of *function* (a record's
    ``__post_init__`` with *field*) is checked, its annotation *annotation*
    read with its aliases spelt out, or ``None``.

    A choice its annotation lets a caller write in one part is read whole; one
    of several parts is read part by part (:func:`_part_verdict`), since a
    test of its form sends each part down a path of its own
    (``isinstance(sides, Mapping)``) and the whole value meets no one check
    on every path.
    """
    if function is None:
        return _verdict(())
    if len(_branches(annotation)) >= _PAIR:
        return _part_verdict(function, name, annotation, field=field)
    _, collection = _literal_shape(annotation)
    return _verdict(
        _checks_of(
            function,
            name,
            field=field,
            collection=collection,
            depth=0,
            options=_literal_options(annotation),
            forms=_forms(annotation, None, collection=collection),
            # A collection is read item by item, each a text or no item.
            nontext=collection or _lists_nontext(annotation),
        )
    )


def _as_handed(
    forms: tuple[type, ...] | None, *, nontext: bool, whole: bool
) -> dict[str, Any]:
    """What a function handed the choice knows of it from its caller.

    The value itself, handed on whole, takes the forms it took there and the
    values its annotation lists (:func:`_checks_of`); a copy or a part of it
    takes its own, and any value that is no text is the callee's to pass by.
    """
    if whole:
        return {"forms": forms, "nontext": nontext}
    return {"forms": None, "nontext": True}


def _lists_nontext(annotation: str) -> bool:
    """Whether a union annotation lists a value that is no text beside its texts.

    ``None``, a number, an array or a record beside the ``Literal``, or a
    ``Literal`` that lists a value that is no text itself (the members of an
    ``Enum``, ``Literal[RailRoughnessClass.NORMAL]``): a value of one is the
    caller's to give, and a path may take it past the check of the text. A
    ``Literal`` of texts alone takes no other value, and the check refuses
    one with ``TypeError`` (rule A45).
    """
    return any(
        _literal_lists_nontext(member)
        if member.startswith("Literal[")
        else member not in _STRING_MEMBERS
        for member in _members(annotation)
    )


def _literal_lists_nontext(member: str) -> bool:
    """Whether the ``Literal[...]`` *member* of a union lists a value that is
    no text: anything but a quoted string, as an ``Enum`` member is.
    """
    try:
        node = ast.parse(member, mode="eval").body
    except SyntaxError:
        return False
    if not isinstance(node, ast.Subscript):
        return False
    values = node.slice.elts if isinstance(node.slice, ast.Tuple) else [node.slice]
    return any(
        not (isinstance(value, ast.Constant) and isinstance(value.value, str))
        for value in values
    )


def _record_constructor(callee: Callable[..., object]) -> type | None:
    """The record a dataclass ``__init__`` builds, so a choice handed to it is
    read in the record's ``__post_init__``.
    """
    qualname = getattr(callee, "__qualname__", "")
    if not qualname.endswith(".__init__"):
        return None
    owner = sys.modules.get(getattr(callee, "__module__", ""))
    for part in qualname.split(".")[:-1]:
        owner = getattr(owner, part, None)
    return owner if inspect.isclass(owner) and dataclasses.is_dataclass(owner) else None


@functools.cache
def _checks_of(
    function: Callable[..., object],
    name: str,
    *,
    field: bool,
    collection: bool,
    depth: int,
    options: frozenset[str] = frozenset(),
    part: str | None = None,
    forms: tuple[type, ...] | None = None,
    nontext: bool = True,
) -> tuple[_Check, ...]:
    """The checks a choice reaches in *function*, received as parameter (or,
    with *field*, read as ``self.<name>``) *name*.

    *options* are the texts the choice's ``Literal`` lists: a path that skips
    the check only when the choice holds one of them leaves no misspelling
    unchecked (:func:`_implies_listed`).

    With *part* (:func:`_branches`), only the checks of that part: of the
    choice as one value, of each item or key, or of each value of a mapping.
    *forms* are the classes of the values the choice takes that hold what is
    checked (:func:`_forms`), so a test of the form tells apart the paths
    that hold it from those that do not: ``if isinstance(sides, Mapping):
    return`` leaves no single choice unchecked and every key of the mapping.
    Without them, a single text is a ``str`` and anything else a form no test
    tells apart. *nontext* says whether the annotation of a single choice
    lists a value that is no text (*nontext* of :class:`_Subject`).
    """
    tree = _parsed(function)
    if tree is None:
        return ()
    module_name = getattr(function, "__module__", "") or ""
    namespace = _namespace(function, tree, module_name)
    base = _field_of_self(name) if field else _the_name(name, tree)
    target = _with_copies(tree, base, options)
    whole = part in {None, _WHOLE}
    single = part == _WHOLE or (part is None and not collection)
    whole_forms = forms or ((str,) if single else (object,))
    # What a test of emptiness is about: a collection of choices, which holds
    # nothing to check when it is empty.
    whole_of = target if collection else _never
    if part is None:
        items = _item_names(tree, target) if collection else set()
    elif part == _WHOLE:
        wrapping = _wrapping_copies(tree, target)
        # The choice as one text has no emptiness to ask about (``""`` is no
        # option); the one-item tuple that holds it is never empty.
        whole_of = _with_copies(tree, _named(tree, wrapping), options)
        items = _item_names(tree, whole_of)
    elif part == _ITEMS:
        items = _item_names(tree, target)
    else:
        items = _value_names(tree, target)

    an_item = _named(tree, items)

    def is_raw(node: ast.expr) -> bool:
        if whole and target(node):
            return True
        if part == _VALUES and isinstance(node, ast.Subscript) and target(node.value):
            return True
        return an_item(node)

    def mentions(node: ast.expr) -> bool:
        return target(node) or is_raw(node)

    def forms_of(node: ast.expr) -> tuple[type, ...]:
        """The forms of what *node* holds: the choice's own for the choice, a
        text for one item, key or value, and none a test can tell apart for
        a copy of the choice in a form of its own (``tuple(sides)``).
        """
        if base(node):
            return whole_forms
        if target(node) or whole_of(node):
            return (object,)
        return (str,)

    def classes_of(node: ast.expr) -> tuple[type, ...] | None:
        return _classes_named(node, namespace)

    # A test of the choice as a whole (``if isinstance(sides, Mapping)``)
    # tells the paths apart by the forms that hold each part, and the whole
    # equal to a text holds no item, key or value.
    subject = _Subject(
        mentions,
        whole_of,
        options,
        target if part in {_ITEMS, _VALUES} else _never,
        forms_of,
        classes_of,
        nontext=nontext,
    )
    root = tree.body[0] if isinstance(tree, ast.Module) and tree.body else tree
    parents = _parents(tree)

    def held_alike(node: ast.expr) -> bool:
        """Whether every read of the choice in *node* holds it, or a value
        worked out from it, on every path that reaches the read
        (:func:`_held_on_every_path`).
        """
        return all(
            _held_on_every_path(tree, part, target, parents)
            for part in ast.walk(node)
            if isinstance(part, ast.Name) and target(part)
        )

    # Each place the choice meets a check, with the checks it meets there.
    sites: list[tuple[ast.AST, tuple[_Check, ...]]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.If) and _raises(node.body):
            test = node.test
            if (
                isinstance(test, ast.Compare)
                and is_raw(test.left)
                and isinstance(test.ops[0], ast.NotIn)
            ):
                sites.append((node, (_Check(every_path=True, validator=False),)))
        if not isinstance(node, ast.Call):
            continue
        if (
            node.args
            and is_raw(node.args[0])
            and _is_validator(node, namespace, tree, module_name)
        ):
            # A name a branch binds to something else holds the choice on
            # the other paths only.
            every_path = held_alike(node.args[0])
            sites.append((node, (_Check(every_path=every_path, validator=True),)))
            continue
        called = _call_target(node, namespace)
        callee = _function_of(called, module_name)
        if callee is None or depth >= _SPELLING_DEPTH:
            continue
        inner: list[_Check] = []
        if field and _reads_own_field(node, callee, namespace):
            # A method of the record reads the field itself back through
            # ``self``: the value its annotation lists, as here.
            inner.extend(
                _checks_of(
                    callee,
                    name,
                    field=True,
                    collection=collection,
                    depth=depth + 1,
                    options=options,
                    part=part,
                    forms=forms,
                    nontext=nontext,
                )
            )
        # A call of a record, or of a class that is no record over one, runs
        # the ``__post_init__`` the class called resolves.
        record = (
            called
            if inspect.isclass(called) and dataclasses.is_dataclass(called)
            else _record_constructor(callee)
        )
        # A dict spread into the call may hold the choice on some paths only
        # (:func:`_spread_variants`): a check it reaches runs on every path
        # only when each thing it may hold reaches one. So does a name of
        # the choice a branch binds to something else: on that path the
        # call hands the check nothing of the choice (:func:`_held_on_every_path`).
        variants: list[list[_Check]] = []
        for spread in _spread_variants(tree, node):
            reached: list[_Check] = []
            for parameter, handed in _arguments(
                node, callee, spread, namespace
            ).items():
                value = _held(handed)
                keys_kept = _keeps_keys(value, target, options)
                handed_part = _handed_part(
                    part,
                    value,
                    target,
                    is_raw,
                    keys_kept=keys_kept,
                    wrapped=whole_of if part == _WHOLE else _never,
                )
                if handed_part is False:
                    continue
                if not held_alike(value):
                    variants.append([])
                check = _post_init(record) if record is not None else callee
                if (
                    record is not None
                    and check is not callee
                    and _parsed(inspect.unwrap(callee)) is not None
                ):
                    # An ``__init__`` written by hand, which the record runs in
                    # place of the one ``@dataclass`` writes, checks what it is
                    # handed as any function does, beside the hook it may run.
                    reached.extend(
                        _checks_of(
                            callee,
                            parameter,
                            field=False,
                            collection=collection and (target(value) or keys_kept),
                            depth=depth + 1,
                            options=options,
                            part=handed_part,
                            **_as_handed(
                                forms,
                                nontext=nontext,
                                whole=base(value) and handed_part == part,
                            ),
                        )
                    )
                if check is not None:
                    reached.extend(
                        _checks_of(
                            check,
                            parameter,
                            field=record is not None,
                            collection=collection and (target(value) or keys_kept),
                            depth=depth + 1,
                            options=options,
                            part=handed_part,
                            # The value itself, handed on whole, takes the forms
                            # it took here, and the values its annotation lists;
                            # a copy or a part of it, its own.
                            **_as_handed(
                                forms,
                                nontext=nontext,
                                whole=base(value) and handed_part == part,
                            ),
                        )
                    )
            variants.append(reached)
        if len(variants) > 1 and not all(
            any(check.validator and check.every_path for check in reached)
            for reached in variants
        ):
            variants = [
                [
                    _Check(every_path=False, validator=check.validator)
                    for check in reached
                ]
                for reached in variants
            ]
        inner.extend(check for reached in variants for check in reached)
        if inner:
            sites.append((node, tuple(inner)))
    validated = [
        node
        for node, checks in sites
        if any(check.validator and check.every_path for check in checks)
    ]

    def checked(leaving: ast.AST) -> bool:
        """Whether a check of the choice runs before *leaving* on its path."""
        return any(
            _contains(leaving, node) or _runs_before(node, leaving, parents, subject)
            for node in validated
        )

    found: list[_Check] = []
    for node, checks in sites:
        here = not (
            _on_some_path_only(node, parents, subject, root)
            or _left_before(node, parents, subject, root, checked)
        )
        found.extend(
            _Check(here and check.every_path, check.validator) for check in checks
        )
    return tuple(found)


def _contains(outer: ast.AST, node: ast.AST) -> bool:
    return any(part is node for part in ast.walk(outer))


def _handed_part(
    part: str | None,
    value: ast.expr,
    target: Callable[[ast.expr], bool],
    is_raw: Callable[[ast.expr], bool],
    *,
    keys_kept: bool,
    wrapped: Callable[[ast.expr], bool] = _never,
) -> str | None | bool:
    """Which part of the choice a call hands on, read where it is received.

    Without a part, any reading of the choice (``None``); the whole value,
    or a mapping keeping its keys for the keys, hands the same part on; one
    item, key or value hands the choice itself. A local that holds the
    single choice as its one item (*wrapped*, ``(paces,) if
    isinstance(paces, str) else tuple(paces)``) hands it as an item, which
    the callee checks with the items it is handed. ``False`` when the call
    hands none of it.
    """
    if part is None:
        return None if is_raw(value) or keys_kept else False
    if (target(value) and part != _WHOLE) or (keys_kept and part == _ITEMS):
        return part
    if wrapped(value):
        return _ITEMS
    if is_raw(value):
        return _WHOLE
    return False


def _runs_before(
    node: ast.AST,
    later: ast.AST,
    parents: dict[ast.AST, ast.AST],
    subject: _Subject,
) -> bool:
    """Whether *node* runs on every path that reaches *later*: it sits, on
    every path through its statement, in a statement before *later*'s, in
    *later*'s block or a block around it.
    """
    child, holder = later, parents.get(later)
    while holder is not None and not isinstance(child, _SCOPES):
        for statement in _block_before(holder, child):
            if _contains(statement, node) and not _on_some_path_only(
                node, parents, subject, holder
            ):
                return True
        child, holder = holder, parents.get(holder)
    return False


def _reads_own_field(
    node: ast.Call, callee: Callable[..., object], namespace: dict[str, object]
) -> bool:
    """Whether a call is ``self.<method>(...)`` of the record's own class, whose
    body reads the record's fields as ``self.<field>`` too.
    """
    called = node.func
    owner = namespace.get("self")
    return (
        isinstance(called, ast.Attribute)
        and isinstance(called.value, ast.Name)
        and called.value.id == "self"
        and inspect.isclass(owner)
        and getattr(inspect.getattr_static(owner, called.attr, None), "__func__", None)
        in {callee, None}
        and callable(inspect.getattr_static(owner, called.attr, None))
    )


def _verdict(checks: tuple[_Check, ...]) -> str | None:
    """What is wrong with how a choice is checked, or ``None``."""
    if any(check.validator and check.every_path for check in checks):
        return None
    if any(check.validator for check in checks):
        return "checked on some paths only, so a misspelling passes on the others"
    if checks:
        return (
            "checked with ``not in``, so a value that is not a text is refused "
            "with ValueError instead of TypeError"
        )
    return "never checked, so a misspelling passes"


#: Choices a function or a record leaves unchecked on purpose, keyed by
#: ``(module, qualified name, parameter)``, with the reason. An entry that
#: matches nothing fails.
UNCHECKED: dict[tuple[str, str, str], str] = {
    ("phonometry._internal.catalogue", "Provenance", "kind"): (
        "a field of a catalogue's provenance: the catalogue contract refuses a "
        "field it cannot read, of any type, with the CatalogueError that names "
        "the field and where the file holds it"
    ),
}


@functools.cache
def _input_records() -> frozenset[type]:
    """The public records a caller builds: one a public function takes, or one
    such a record holds, as the parameter-units guard reads them.
    """
    # A sibling guard, imported where it is needed so this one runs alone.
    import check_parameter_units  # noqa: PLC0415

    taken = check_parameter_units._taken_as_arguments()
    return frozenset(
        record
        for name, record in check_parameter_units._public_records().items()
        if (record.__module__, record.__qualname__)
        not in check_parameter_units.RECORD_AXIS_EXEMPT
        and re.search(rf"\b{re.escape(name)}\b", taken)
    )


def unchecked_choices() -> Iterator[Choice]:
    """Every public ``Literal`` choice a caller can pass unchecked.

    A parameter typed with a ``Literal`` of texts, and a field of a record a
    caller builds, must reach a shared validator (``require_choice``,
    ``check_language``, ``check_engine``) on every path, in the function, in
    one it is handed to or in the ``__post_init__`` of the record it is handed
    to: a choice compared with ``==`` takes a misspelling down the ``else``
    branch, one checked only beside another argument passes a misspelling when
    that argument is absent, and one checked with ``if text not in OPTIONS``
    refuses a number with ``ValueError``. A check behind a test of the
    choice's form (``if text is not None``, ``if isinstance(text, str)``)
    runs whenever there is a choice to check, and a return behind one leaves
    none unchecked only when the test comes out holding nothing to check
    (``if text is None: return``, never ``if text is not None: return``, and
    ``if isinstance(sides, Mapping): return`` for the single name, never for
    the keys of the mapping, :func:`_holds_none`); a path that skips it only
    for an option the ``Literal`` lists (``if method == "vdi2081": return``)
    lets no misspelling past; a test of the text (``if mode == "fast"``)
    does (:func:`_taken_safely`). The filter of a comprehension is such a
    test of each item: ``{side: v for side, v in limits.items() if side in
    SIDES}`` hands on only the keys it keeps, and a check in the element of
    ``[... for side in sides if side != "both"]`` runs only for the items it
    keeps. A choice its annotation lets a caller write in several parts
    (:func:`_branches`) is checked in each (:func:`_part_verdict`). This is
    rule A45.
    """
    inputs = _input_records()
    for home, qualname, obj in _targets():
        if inspect.isclass(obj):
            if (
                not dataclasses.is_dataclass(obj)
                or issubclass(obj, CatalogueRow)
                or obj not in inputs
            ):
                continue
            check = _post_init(obj)
            for field in dataclasses.fields(obj):
                read = expanded(_annotation(field.type), _field_module(obj, field.name))
                literal, _ = _literal_shape(read)
                if not (literal and _literal_options(read)):
                    continue
                verdict = _choice_verdict(check, field.name, read, field=True)
                if verdict is not None:
                    yield Choice(
                        home, qualname, field.name, _annotation(field.type), (verdict,)
                    )
            continue
        if not callable(obj) or _parsed(obj) is None:
            continue
        try:
            signature = inspect.signature(obj)
        except (TypeError, ValueError):
            continue
        for parameter in signature.parameters.values():
            read = expanded(_annotation(parameter.annotation), home)
            literal, _ = _literal_shape(read)
            if not (literal and _literal_options(read)):
                continue
            verdict = _choice_verdict(obj, parameter.name, read, field=False)
            if verdict is not None:
                yield Choice(
                    home,
                    qualname,
                    parameter.name,
                    _annotation(parameter.annotation),
                    (verdict,),
                )


#: How deep a value of a choice is followed into the functions it is handed to.
_REFUSAL_DEPTH = 6


class _Unknown:
    """What a call holds that the guard cannot know before it runs: another
    argument, or anything worked out from one.
    """

    def __repr__(self) -> str:
        return "?"


#: The one :class:`_Unknown`.
_UNKNOWN: object = _Unknown()


class _Nothing:
    """What the paths that return hand back when none of them returns."""

    def __repr__(self) -> str:
        return "<nothing>"


#: The one :class:`_Nothing`.
_NOTHING: object = _Nothing()

#: The builtins a test of the choice may call, which read their arguments and
#: change nothing.
_PURE_BUILTINS = frozenset(
    {
        abs,
        all,
        any,
        bool,
        frozenset,
        int,
        isinstance,
        issubclass,
        len,
        list,
        max,
        min,
        set,
        sorted,
        str,
        tuple,
        type,
    }
)

#: The methods of a table or a collection a test may call, which change nothing.
_PURE_METHODS = frozenset(
    {
        "copy",
        "count",
        "difference",
        "get",
        "index",
        "intersection",
        "issubset",
        "issuperset",
        "items",
        "keys",
        "union",
        "values",
    }
)

#: The methods that write into a table, which then holds what the code put
#: there and not what the module wrote.
_WRITING_METHODS = frozenset(
    {
        "__setitem__",
        "add",
        "append",
        "clear",
        "discard",
        "extend",
        "insert",
        "pop",
        "popitem",
        "remove",
        "setdefault",
        "update",
    }
)

#: The types a binary operator is worked out on: what a module writes its
#: options and tables with.
_PLAIN_TYPES = (bool, int, float, str, tuple, frozenset, set, list)

#: The values a function may change in place once it holds them.
_MUTABLE_TYPES = (list, dict, set, bytearray)

#: The most items a comprehension over a known collection is worked out for.
_COMPREHENSION_ITEMS = 4096


def _same(one: object, other: object) -> bool:
    """Whether two values the paths hold are the same value."""
    if one is other:
        return True
    if one is _UNKNOWN or other is _UNKNOWN or type(one) is not type(other):
        return False
    try:
        return bool(one == other)
    except Exception:
        # A comparison that fails says "not the same".
        return False


def _hashable(value: object) -> bool:
    try:
        hash(value)
    except TypeError:
        return False
    return True


class _Held:
    """A known value a call hands a function, as the function is read for it.

    Compared and hashed by what it is when it can be, and by identity when
    it cannot: a table a module holds (a ``MappingProxyType``) is no hashable
    value, and is the same table at every call.
    """

    __slots__ = ("value",)

    def __init__(self, value: object) -> None:
        self.value = value

    def __hash__(self) -> int:
        if _hashable(self.value):
            return hash((type(self.value), self.value))
        return id(self.value)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, _Held):
            return NotImplemented
        if self.value is other.value:
            return True
        return (
            _hashable(self.value)
            and _hashable(other.value)
            and _same(self.value, other.value)
        )

    def __repr__(self) -> str:
        return repr(self.value)


class _Handed(NamedTuple):
    """What a call hands the function it runs, as the guard knows it.

    Each known parameter as ``(name, value, from the choice)``, and the same
    for each field of ``self`` a ``__post_init__`` reads, which the record's
    constructor filled.
    """

    parameters: tuple[tuple[str, _Held, bool], ...]
    fields: tuple[tuple[str, _Held, bool], ...] = ()


class _Entry(NamedTuple):
    """What one key of a dict a path built holds, as the path knew it where
    the dict was built, and whether it was worked out from the choice.
    """

    value: object
    derived: bool


class _Built(NamedTuple):
    """A dict of keywords a path built: what each key the path knows holds
    there (:class:`_Entry`), and whether those are all its keys.

    A dict is open (*closed* false) when it may hold a key the path does
    not know: one built over a ``**`` mapping or a key the path cannot
    read, or one two paths built with different keys. Its *entries* still
    hold, but merged into another dict after keys written before it, it may
    fill any of them.
    """

    entries: Mapping[str, _Entry]
    closed: bool


#: The dicts no path has built.
_NO_SPREADS: Mapping[str, _Built] = MappingProxyType({})


class _Path(NamedTuple):
    """What the paths that reach a statement know.

    *values* are the locals they bind on the way, each as it is or
    :data:`_UNKNOWN`, an import among them; *derived* the locals worked out
    from the choice, and *fields* the fields of ``self`` that still hold
    what the constructor put there; *steer* the last test of the choice they
    took, which a ``raise`` they meet refuses the choice under. *spreads*
    are the dicts of keywords each of them built, by the local that holds
    one, with what each key held where it was built and whether those are
    all its keys (:class:`_Built`): what a call that spreads it
    (``f(**options)``) hands the parameter of the key.
    """

    values: Mapping[str, object]
    derived: frozenset[str]
    fields: frozenset[str]
    steer: str | None
    spreads: Mapping[str, _Built] = _NO_SPREADS


class _Flow(NamedTuple):
    """Where the paths through a block end up.

    *returned* is what the paths that end the call with a ``return`` hand
    back, the same value on all of them, :data:`_UNKNOWN` when they differ
    or the guard cannot tell, and :data:`_NOTHING` when none returns;
    *after* is what the paths that go on to the next statement know
    (``None`` when none does); *refusals* names each refusal of the choice
    the paths that raise meet.
    """

    returned: object
    after: _Path | None
    refusals: tuple[str, ...]

    @property
    def returns(self) -> bool:
        """Whether one of the paths ends the call and hands a value back."""
        return self.returned is not _NOTHING


#: What a function's flow keeps of the paths that run off the end of its body.
_RUNS_OFF_THE_END = _Path(MappingProxyType({}), frozenset(), frozenset(), steer=None)


def _raising(reasons: tuple[str, ...] = ()) -> _Flow:
    """The flow of a statement that raises on every path."""
    return _Flow(returned=_NOTHING, after=None, refusals=reasons)


def _going_on(path: _Path | None) -> _Flow:
    """The flow of a statement every path goes on from, knowing *path*."""
    return _Flow(returned=_NOTHING, after=path, refusals=())


def _either_returned(one: object, other: object) -> object:
    """What two sets of paths that return hand back together."""
    if one is _NOTHING:
        return other
    if other is _NOTHING:
        return one
    return one if _same(one, other) else _UNKNOWN


def _joined(paths: Sequence[_Path]) -> _Path | None:
    """What the paths know together: a value they all hold alike, the rest unknown."""
    if not paths:
        return None
    first, *rest = paths
    if not rest:
        return first
    names = {name for path in paths for name in path.values}
    values: dict[str, object] = {}
    for name in names:
        held = [path.values.get(name, _UNKNOWN) for path in paths]
        values[name] = (
            held[0] if all(_same(held[0], other) for other in held[1:]) else _UNKNOWN
        )
    steers = {path.steer for path in paths}
    return _Path(
        MappingProxyType(values),
        frozenset().union(*(path.derived for path in paths)),
        frozenset.intersection(*(path.fields for path in paths)),
        first.steer if len(steers) == 1 else None,
        _joined_spreads(paths),
    )


def _joined_spreads(paths: Sequence[_Path]) -> Mapping[str, _Built]:
    """The dicts every one of *paths* built, each with the keys they all
    hold, and what they hold there when they hold it alike.

    A dict one path built and another did not is none the paths know. A key
    every path holds, under values that differ, holds a value no call that
    spreads the dict is known to hand; a key some paths hold and others do
    not leaves the dict open (:class:`_Built`), since merged into another
    it may fill a key written before it on one path and not on another.
    """
    first, *rest = paths
    joined: dict[str, _Built] = {}
    for name, built in first.spreads.items():
        others = [path.spreads.get(name) for path in rest]
        if any(other is None for other in others):
            continue
        every = [built, *(other for other in others if other is not None)]
        keys = set(built.entries)
        closed = all(one.closed and set(one.entries) == keys for one in every)
        kept: dict[str, _Entry] = {}
        for key, entry in built.entries.items():
            held = [one.entries.get(key) for one in every]
            if any(one is None for one in held):
                continue
            alike = all(
                one is not None and _same(entry.value, one.value) for one in held
            )
            kept[key] = _Entry(
                entry.value if alike else _UNKNOWN,
                any(one.derived for one in held if one is not None),
            )
        joined[name] = _Built(MappingProxyType(kept), closed=closed)
    return MappingProxyType(joined)


def _without(spreads: Mapping[str, _Built], names: Set[str]) -> Mapping[str, _Built]:
    """*spreads* but the dicts of *names*, which something else is bound to."""
    if names.isdisjoint(spreads):
        return spreads
    return MappingProxyType(
        {name: entries for name, entries in spreads.items() if name not in names}
    )


def _either(*flows: _Flow) -> _Flow:
    """The flow of a statement that takes one of *flows*, the guard cannot tell which."""
    returned = _NOTHING
    for flow in flows:
        returned = _either_returned(returned, flow.returned)
    return _Flow(
        returned=returned,
        after=_joined([flow.after for flow in flows if flow.after is not None]),
        refusals=tuple(refusal for flow in flows for refusal in flow.refusals),
    )


class _Raised(NamedTuple):
    """A part of a statement that raises whenever it runs, and the refusal of
    the choice that raises, when the choice is why.
    """

    reason: str | None


def _fixed_keys(table: object) -> Mapping[object, object] | None:
    """The keys a lookup in *table* finds, when it is a table that refuses any
    other: a mapping without a ``__missing__``, or an ``Enum`` looked up by
    the name of a member.
    """
    if inspect.isclass(table) and issubclass(table, enum.Enum):
        return {name: table[name] for name in table.__members__}
    if isinstance(table, collections.abc.Mapping) and not hasattr(
        type(table), "__missing__"
    ):
        return table
    return None


def _fits(key: object, known: Sequence[object]) -> bool:
    """Whether a key of a table is a tuple that holds what *known* holds,
    an unknown place holding anything.
    """
    if not isinstance(key, tuple) or len(key) != len(known):
        return False
    return all(
        part is _UNKNOWN or _same(part, held)
        for part, held in zip(known, key, strict=True)
    )


def _unknown_among(values: Iterable[object]) -> bool:
    """Whether one of *values* is unknown, asked by identity: an array a
    module holds has no truth to compare with.
    """
    return any(value is _UNKNOWN for value in values)


def _short(text: str, width: int = 96) -> str:
    """*text* on one line, cut to *width* characters."""
    line = " ".join(text.split())
    return line if len(line) <= width else line[: width - 3] + "..."


@functools.cache
def _pure_checks() -> tuple[object, ...]:
    """The shared checks of a choice, which read their arguments, change
    nothing and refuse what they do not take: :data:`VALIDATORS`, and the one
    that checks a spelling before mapping it to its option.
    """
    from phonometry._internal.validation import require_aliased_choice

    return (*_validator_functions(), require_aliased_choice)


def _written_into(root: ast.AST) -> frozenset[str]:
    """The names *root* writes into, by an item or by a method that changes
    what they hold: a table filled when the code runs is no table the guard
    can read before it does.
    """
    names: set[str] = set()
    for node in ast.walk(root):
        if (
            isinstance(node, ast.Subscript)
            and isinstance(node.ctx, ast.Store | ast.Del)
            and isinstance(node.value, ast.Name)
        ):
            names.add(node.value.id)
        elif (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr in _WRITING_METHODS
            and isinstance(node.func.value, ast.Name)
        ):
            names.add(node.func.value.id)
    return frozenset(names)


def _names_handed_to_calls(root: ast.AST) -> frozenset[str]:
    """The names *root* hands to a call, by position, by keyword or spread:
    what a call is handed it may change.
    """
    names: set[str] = set()
    for node in ast.walk(root):
        if not isinstance(node, ast.Call):
            continue
        for argument in (*node.args, *(keyword.value for keyword in node.keywords)):
            held = argument.value if isinstance(argument, ast.Starred) else argument
            if isinstance(held, ast.Name):
                names.add(held.id)
    return frozenset(names)


def _stored_names(node: ast.AST) -> set[str]:
    """The names *node* binds in the scope it runs in: its targets, ``:=``,
    ``with ... as``, ``except ... as``, a ``match`` capture, ``del``, an
    import, and the name of a function or a class it defines, whose body
    binds its own.
    """
    found: set[str] = set()
    pending = [node]
    while pending:
        part = pending.pop()
        if isinstance(part, ast.Name) and isinstance(part.ctx, ast.Store | ast.Del):
            found.add(part.id)
        elif isinstance(part, ast.alias) and part.name != "*":
            found.add(part.asname or part.name.partition(".")[0])
        elif isinstance(part, ast.MatchAs | ast.MatchStar) and part.name:
            found.add(part.name)
        elif isinstance(part, ast.MatchMapping) and part.rest:
            found.add(part.rest)
        elif isinstance(part, ast.ExceptHandler) and part.name:
            found.add(part.name)
        if isinstance(part, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
            found.add(part.name)
            continue
        if isinstance(part, ast.Lambda):
            continue
        if isinstance(part, _COMPREHENSIONS):
            # A comprehension's own targets are its own; ``:=`` in it binds
            # in the scope around.
            found.update(
                inner.target.id
                for inner in ast.walk(part)
                if isinstance(inner, ast.NamedExpr)
                and isinstance(inner.target, ast.Name)
            )
            continue
        pending.extend(ast.iter_child_nodes(part))
    return found


def _returns_in(statements: Iterable[ast.stmt]) -> bool:
    """Whether a ``return`` of the function's own is written in *statements*:
    one of them, or one in any branch of one, and not one of a function or a
    class written there.

    Read as the body of one scope (:func:`ast_scan.scope_nodes`). A statement
    handed to it alone is read as a scope of its own, entered by its
    ``body``: a bare ``return``, the ``else`` of a test, a handler and a
    ``finally`` go unseen, and the ``return`` of a ``def`` counts.
    """
    block = ast.Module(body=list(statements), type_ignores=[])
    return any(isinstance(node, ast.Return) for node in scope_nodes(block))


@functools.cache
def _rewritten_globals(module_name: str) -> frozenset[str]:
    """The names a function of the module may put something else in: those
    written into anywhere in it (:func:`_written_into`) and those a function
    declares ``global``. What the module holds under them when the guard
    reads it is what some call left there, not what every call meets.
    """
    parsed = _parsed_module(module_name)
    if parsed is None:
        return frozenset()
    tree = parsed[1]
    declared = {
        name
        for node in ast.walk(tree)
        if isinstance(node, ast.Global)
        for name in node.names
    }
    return _written_into(tree) | declared


def _reads_of(
    node: ast.AST, receiver: str | None
) -> tuple[frozenset[str], frozenset[str]]:
    """The names *node* reads, and the attributes of *receiver* it reads."""
    names: set[str] = set()
    fields: set[str] = set()
    for part in ast.walk(node):
        if isinstance(part, ast.Name) and isinstance(part.ctx, ast.Load):
            names.add(part.id)
        elif (
            isinstance(part, ast.Attribute)
            and isinstance(part.ctx, ast.Load)
            and isinstance(part.value, ast.Name)
            and part.value.id == receiver
        ):
            fields.add(part.attr)
    return frozenset(names), frozenset(fields)


class _Facts(NamedTuple):
    """What a function is, read once for every value it is read for."""

    tree: ast.AST
    root: ast.FunctionDef
    module_name: str
    #: The names it calls by (:func:`_namespace`).
    namespace: dict[str, object]
    own: OwnNames
    #: Its first parameter, ``self`` in a method.
    receiver: str | None
    #: The names it writes into (:func:`_written_into`).
    written: frozenset[str]
    #: The names it hands to a call (:func:`_names_handed_to_calls`).
    escaping: frozenset[str]
    #: The names whose value it may change after binding them
    #: (:func:`_changed_names`): a dict of one holds no entries the guard
    #: can vouch for where a call spreads it, nor a list, a dict or a set
    #: one holds anything it can vouch for where it is read.
    changed: frozenset[str]
    #: The names a function or a class written inside it binds again with
    #: ``nonlocal`` (:func:`_rebound_inside`), which hold nothing the guard
    #: can vouch for.
    rebound: frozenset[str]
    #: The names of its module, which a name it binds nowhere reads; not
    #: those a function written inside it imports for itself.
    module_names: Mapping[str, object]
    #: The names each call it makes reads its first name in
    #: (:func:`_names_for_call`), filled as the calls are met.
    call_names: dict[int, Mapping[str, object] | None]
    #: What each node of it reads: the bare names and the attributes of the
    #: receiver (:func:`_reads_of`), filled as the nodes are met.
    reads: dict[int, tuple[frozenset[str], frozenset[str]]]
    #: The names each statement of it binds (:func:`_stored_names`), filled
    #: as the statements are met.
    stores: dict[int, frozenset[str]]


@functools.cache
def _facts(function: Callable[..., object]) -> _Facts | None:
    """What *function* is, or ``None`` when its source cannot be read as one
    function: the ``__init__`` :mod:`dataclasses` writes, a builtin.
    """
    tree = _parsed(function)
    root = _function_in(tree) if tree is not None else None
    if tree is None or not isinstance(root, ast.FunctionDef):
        return None
    module_name = getattr(function, "__module__", "") or ""
    return _Facts(
        tree=tree,
        root=root,
        module_name=module_name,
        namespace=_namespace(function, tree, module_name),
        own=own_names(root),
        receiver=first_parameter(root),
        written=_written_into(root),
        escaping=_names_handed_to_calls(root),
        changed=_changed_names(root),
        rebound=_rebound_inside(root),
        module_names=getattr(inspect.unwrap(function), "__globals__", {}),
        call_names={},
        reads={},
        stores={},
    )


class _ValueReader:
    """How one function treats the values a call hands it, whatever its
    other arguments (:func:`_flow_of`).

    The function's statements are read in the order they run, with each
    parameter the call hands a known value holding it and every other one
    unknown. A test those values alone decide (``==`` or ``in`` against
    values the module writes, ``isinstance``, ``not``, ``and`` and ``or`` of
    such tests) takes one branch; a test that asks anything else, another
    argument above all, takes either, and a refusal on one of two branches
    refuses on some calls only. A refusal is a shared check of the choice
    that does not take the value, a lookup of it in a fixed table that holds
    no such key (or, by a tuple of the choice and other values, no key with
    the value in that place), an ``Enum`` the value names no member of, a
    ``raise`` a test of the choice steered the call into, or a function of
    the package it is handed to that raises on every call itself. What a
    function of the package hands back, read the same way for what it is
    handed, is what its call holds.
    """

    def __init__(self, facts: _Facts, handed: _Handed, *, depth: int) -> None:
        self.facts = facts
        self.tree = facts.tree
        self.namespace = facts.namespace
        self.module_name = facts.module_name
        self.own = facts.own
        self.receiver = facts.receiver
        self.written = facts.written
        self.escaping = facts.escaping
        self.handed = handed
        self.depth = depth
        self.fields = {name: held.value for name, held, _ in handed.fields}
        self.field_derived = frozenset(
            name for name, _, derived in handed.fields if derived
        )

    def start(self) -> _Path:
        """What the function knows where it starts: what the call hands it."""
        parameters = self.handed.parameters
        return _Path(
            MappingProxyType({name: held.value for name, held, _ in parameters}),
            frozenset(name for name, _, derived in parameters if derived),
            frozenset(self.fields),
            steer=None,
        )

    # -- the statements -------------------------------------------------

    def block(self, statements: Sequence[ast.stmt], path: _Path) -> _Flow:
        """Where the paths through *statements* end up, from *path*."""
        returned = _NOTHING
        refusals: list[str] = []
        current: _Path | None = path
        for statement in statements:
            if current is None:
                break
            flow = self.statement(statement, current)
            returned = _either_returned(returned, flow.returned)
            refusals.extend(flow.refusals)
            current = flow.after
        return _Flow(returned=returned, after=current, refusals=tuple(refusals))

    def statement(self, statement: ast.stmt, path: _Path) -> _Flow:
        """Where the paths through one statement end up, from *path*."""
        if isinstance(statement, ast.If):
            return self._if(statement, path)
        if isinstance(statement, ast.Match):
            return self._match(statement, path)
        if isinstance(statement, ast.For | ast.AsyncFor | ast.While):
            return self._loop(statement, path)
        if isinstance(statement, ast.Try | ast.TryStar):
            return self._try(statement, path)
        if isinstance(statement, ast.With | ast.AsyncWith):
            return self._with(statement, path)
        if isinstance(statement, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
            return _going_on(self._unbound(path, {statement.name}))
        if isinstance(statement, ast.Assert | ast.Break | ast.Continue | ast.Pass):
            # An assertion runs only without ``-O``; a loop's body is never
            # read in line, so neither of the other two meets the block.
            return _going_on(path)
        raised = self._raises_in(statement, path)
        if raised is not None:
            return raised
        if isinstance(statement, ast.Return):
            value = (
                self.evaluate(statement.value, path)
                if statement.value is not None
                else None
            )
            return _Flow(returned=value, after=None, refusals=())
        if isinstance(statement, ast.Raise):
            steered = f"raises where {_short(path.steer)}" if path.steer else None
            return _raising((steered,) if steered else ())
        return _going_on(self._bound(statement, path))

    def _if(self, statement: ast.If, path: _Path) -> _Flow:
        raised = self._raises_in(statement.test, path)
        if raised is not None:
            return raised
        truth = self.truth(statement.test, path)
        steer = (
            ast.unparse(statement.test)
            if self._mentions(statement.test, path)
            else None
        )
        path = self._unbound(path, self._stores(statement.test))
        if truth is _UNKNOWN:
            return _either(
                self.block(statement.body, path), self.block(statement.orelse, path)
            )
        if steer is not None:
            path = path._replace(steer=steer)
        return self.block(statement.body if truth else statement.orelse, path)

    def _match(self, statement: ast.Match, path: _Path) -> _Flow:
        raised = self._raises_in(statement.subject, path)
        if raised is not None:
            return raised
        subject = self.evaluate(statement.subject, path)
        steer = (
            f"match {ast.unparse(statement.subject)}"
            if self._mentions(statement.subject, path)
            else None
        )
        flows: list[_Flow] = []
        for case in statement.cases:
            matched = self._matched(case.pattern, subject, path)
            if matched is not _UNKNOWN and case.guard is not None:
                guard = self.truth(case.guard, path)
                matched = _UNKNOWN if guard is _UNKNOWN else matched and guard
            if matched is False:
                continue
            inner = self._unbound(path, self._stores(case.pattern))
            if matched is True and steer is not None:
                inner = inner._replace(steer=steer)
            flows.append(self.block(case.body, inner))
            if matched is True:
                return _either(*flows)
        return _either(*flows, _going_on(path))

    def _matched(self, pattern: ast.pattern, subject: object, path: _Path) -> object:
        """Whether *subject* matches *pattern*: ``True``, ``False`` or unknown."""
        if isinstance(pattern, ast.MatchAs):
            if pattern.pattern is None:
                return True
            return self._matched(pattern.pattern, subject, path)
        if subject is _UNKNOWN:
            return _UNKNOWN
        if isinstance(pattern, ast.MatchValue):
            value = self.evaluate(pattern.value, path)
            if value is _UNKNOWN:
                return _UNKNOWN
            try:
                return bool(subject == value)
            except Exception:
                # A comparison the types do not allow.
                return _UNKNOWN
        if isinstance(pattern, ast.MatchSingleton):
            return subject is pattern.value
        if isinstance(pattern, ast.MatchOr):
            each = [self._matched(option, subject, path) for option in pattern.patterns]
            if True in each:
                return True
            return False if all(one is False for one in each) else _UNKNOWN
        return _UNKNOWN

    def _loop(
        self, statement: ast.For | ast.AsyncFor | ast.While, path: _Path
    ) -> _Flow:
        """A loop's body may run no time at all, so what it does is no refusal;
        a ``return`` in it may end the call, with a value the guard does not read.
        """
        head = statement.test if isinstance(statement, ast.While) else statement.iter
        raised = self._raises_in(head, path)
        if raised is not None:
            return raised
        returns = _returns_in((*statement.body, *statement.orelse))
        return _Flow(
            returned=_UNKNOWN if returns else _NOTHING,
            after=self._unbound(path, self._stores(statement)),
            refusals=(),
        )

    def _try(self, statement: ast.Try | ast.TryStar, path: _Path) -> _Flow:
        """A handler may catch what the body raises and go on, so a refusal
        in the body refuses only when no handler ends the call or goes on.
        """
        body = self.block(statement.body, path)
        normal = (
            self.block(statement.orelse, body.after)
            if body.after is not None
            else _raising()
        )
        flows = [body._replace(after=None), normal]
        if statement.handlers:
            caught = self._unbound(
                path, set().union(*(self._stores(part) for part in statement.body))
            )
            for handler in statement.handlers:
                inner = self._unbound(caught, {handler.name} if handler.name else set())
                flows.append(self.block(handler.body, inner))
        flow = _either(*flows)
        if not statement.finalbody:
            return flow
        if _returns_in(statement.finalbody):
            # A ``return`` in ``finally`` swallows what the rest raised.
            return _Flow(returned=_UNKNOWN, after=None, refusals=())
        if flow.after is None:
            return flow
        final = self.block(statement.finalbody, flow.after)
        return _Flow(
            returned=_either_returned(flow.returned, final.returned),
            after=final.after,
            refusals=flow.refusals + final.refusals,
        )

    def _with(self, statement: ast.With | ast.AsyncWith, path: _Path) -> _Flow:
        """A ``with`` runs its body in line, but under ``suppress`` a refusal
        in it may be swallowed.
        """
        for item in statement.items:
            raised = self._raises_in(item.context_expr, path)
            if raised is not None:
                return raised
        inner = self._unbound(
            path, set().union(*(self._stores(item) for item in statement.items))
        )
        body = self.block(statement.body, inner)
        if any(self._suppresses(item.context_expr) for item in statement.items):
            bound = set().union(*(self._stores(part) for part in statement.body))
            return _Flow(
                returned=_UNKNOWN if body.returns else _NOTHING,
                after=self._unbound(inner, bound),
                refusals=(),
            )
        return body

    def _call_names(self, node: ast.Call) -> Mapping[str, object] | None:
        """The names a call reads its first name in (:func:`_names_for_call`)."""
        known = self.facts.call_names
        if id(node) not in known:
            known[id(node)] = _names_for_call(
                node, self.namespace, self.tree, self.module_name
            )
        return known[id(node)]

    def _suppresses(self, node: ast.expr) -> bool:
        return isinstance(node, ast.Call) and _call_name(node) == "suppress"

    # -- what a statement binds -------------------------------------------

    def _unbound(self, path: _Path, names: Set[str]) -> _Path:
        """*path* with *names* bound to what the guard cannot know."""
        if not names:
            return path
        values = dict(path.values)
        values.update(dict.fromkeys(names, _UNKNOWN))
        fields = frozenset() if self.receiver in names else path.fields
        return path._replace(
            values=MappingProxyType(values),
            derived=path.derived - names,
            fields=fields,
            spreads=_without(path.spreads, names),
        )

    def _bound(self, statement: ast.stmt, path: _Path) -> _Path:
        """*path* after a simple statement binds what it binds: an assignment
        what it assigns, a dict of keywords the entries it builds
        (:meth:`_spread_of`), and an import what it imports.
        """
        values = dict(path.values)
        derived = set(path.derived)
        stored = self._stores(statement)
        for name in stored:
            values[name] = _UNKNOWN
            derived.discard(name)
        spreads = dict(_without(path.spreads, stored))
        targets: list[ast.expr] = []
        source: ast.expr | None = None
        if isinstance(statement, ast.Assign):
            targets, source = statement.targets, statement.value
        elif isinstance(statement, ast.AnnAssign) and statement.value is not None:
            targets, source = [statement.target], statement.value
        elif isinstance(statement, ast.Import | ast.ImportFrom):
            values.update(self._imported(statement, stored))
        if source is not None:
            held = self.evaluate(source, path)
            from_choice = self._mentions(source, path)
            for target, value in self._unpacked(targets, held):
                values[target] = value
                if from_choice:
                    derived.add(target)
            built = self._spread_of(source, path)
            if (
                built is not None
                and len(targets) == 1
                and isinstance(targets[0], ast.Name)
                and targets[0].id not in self.facts.changed
            ):
                spreads[targets[0].id] = built
        return _Path(
            MappingProxyType(values),
            frozenset(derived),
            path.fields - self._fields_written(statement),
            path.steer,
            MappingProxyType(spreads),
        )

    def _imported(
        self, statement: ast.Import | ast.ImportFrom, names: Set[str]
    ) -> dict[str, object]:
        """What an import binds each of *names* to, unknown where it cannot
        be imported.
        """
        found = _local_imports(
            ast.Module(body=[statement], type_ignores=[]), self.module_name
        )
        return {name: found.get(name, _UNKNOWN) for name in names}

    def _spread_of(self, value: ast.expr, path: _Path) -> _Built | None:
        """The entries a dict display or a ``dict(...)`` call builds, each as
        *path* holds it there, and whether they are all its keys; ``None``
        for any other value.

        Read in the order Python fills the dict: a ``**`` mapping (or the
        positional mapping of ``dict(...)``) the path built with every key
        known adds its entries; any other, an open one among them
        (:class:`_Built`), or a key the path cannot read, may fill a key
        written before it, which is left out, and leaves the dict open.
        """
        pairs: list[tuple[ast.expr | None, ast.expr]]
        if isinstance(value, ast.Dict):
            pairs = list(zip(value.keys, value.values, strict=True))
        elif isinstance(value, ast.Call) and _is_dict_call(value):
            pairs = [(None, argument) for argument in value.args]
            pairs.extend(
                (
                    None if keyword.arg is None else ast.Constant(value=keyword.arg),
                    keyword.value,
                )
                for keyword in value.keywords
            )
        else:
            return None
        entries: dict[str, _Entry] = {}
        closed = True
        for key, item in pairs:
            if key is None:
                built = (
                    path.spreads.get(item.id) if isinstance(item, ast.Name) else None
                )
                if built is None or not built.closed:
                    entries.clear()
                    closed = False
                if built is not None:
                    entries.update(built.entries)
                continue
            text = self.evaluate(key, path)
            if isinstance(text, str):
                entries[text] = _Entry(
                    self.evaluate(item, path), self._mentions(item, path)
                )
            elif text is _UNKNOWN:
                entries.clear()
                closed = False
        return _Built(MappingProxyType(entries), closed=closed)

    def _unpacked(
        self, targets: Sequence[ast.expr], held: object
    ) -> Iterator[tuple[str, object]]:
        """Each name *targets* binds, with what it holds of *held*: a tuple
        of names takes a known tuple or list of its length item by item.
        """
        for target in targets:
            if isinstance(target, ast.Name):
                yield target.id, held
            elif (
                isinstance(target, ast.Tuple | ast.List)
                and isinstance(held, tuple | list)
                and len(held) == len(target.elts)
                and all(isinstance(element, ast.Name) for element in target.elts)
            ):
                for element, item in zip(target.elts, held, strict=True):
                    if isinstance(element, ast.Name):
                        yield element.id, item

    def _fields_written(self, statement: ast.stmt) -> frozenset[str]:
        """The fields of ``self`` *statement* puts something else in."""
        written: set[str] = set()
        for node in ast.walk(statement):
            if (
                isinstance(node, ast.Attribute)
                and isinstance(node.ctx, ast.Store)
                and isinstance(node.value, ast.Name)
                and node.value.id == self.receiver
            ):
                written.add(node.attr)
            elif (
                isinstance(node, ast.Call)
                and _call_name(node) == "__setattr__"
                and len(node.args) >= 2
                and isinstance(node.args[1], ast.Constant)
                and isinstance(node.args[1].value, str)
            ):
                written.add(node.args[1].value)
        return frozenset(written)

    # -- what an expression refuses ---------------------------------------

    def _field_read(self, node: ast.AST, path: _Path) -> str | None:
        """The field of ``self`` *node* reads, while it holds what the
        constructor put there.
        """
        if (
            isinstance(node, ast.Attribute)
            and isinstance(node.ctx, ast.Load)
            and isinstance(node.value, ast.Name)
            and node.value.id == self.receiver
            and node.attr in path.fields
        ):
            return node.attr
        return None

    def _mentions(self, node: ast.AST, path: _Path) -> bool:
        """Whether *node* reads the choice, or a value worked out from it."""
        known = self.facts.reads
        if id(node) not in known:
            known[id(node)] = _reads_of(node, self.receiver)
        names, fields = known[id(node)]
        return not names.isdisjoint(path.derived) or not (
            fields & path.fields
        ).isdisjoint(self.field_derived)

    def _stores(self, node: ast.AST) -> frozenset[str]:
        """The names *node* binds (:func:`_stored_names`)."""
        known = self.facts.stores
        if id(node) not in known:
            known[id(node)] = frozenset(_stored_names(node))
        return known[id(node)]

    def _eager(self, node: ast.AST, path: _Path) -> Iterator[ast.AST]:
        """The parts of *node* that run whenever it does, given *path*.

        The branch of a conditional expression its test does not take, an
        operand of ``and`` or ``or`` the ones before it may skip, a later
        link of a chained comparison whose links before it may not hold, all
        of a comprehension but what it iterates first, and the body of a
        lambda or a function written in it may not run.
        """
        yield node
        if isinstance(
            node, ast.Lambda | ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef
        ):
            return
        if isinstance(node, ast.AnnAssign):
            if node.value is not None:
                yield from self._eager(node.value, path)
            return
        if isinstance(node, ast.IfExp):
            yield from self._eager(node.test, path)
            truth = self.truth(node.test, path)
            if truth is not _UNKNOWN:
                yield from self._eager(node.body if truth else node.orelse, path)
            return
        if isinstance(node, ast.BoolOp):
            for operand in node.values:
                yield from self._eager(operand, path)
                truth = self.truth(operand, path)
                if truth is _UNKNOWN or truth is not isinstance(node.op, ast.And):
                    return
            return
        if isinstance(node, _COMPREHENSIONS):
            yield from self._eager(node.generators[0].iter, path)
            return
        if isinstance(node, ast.Compare) and len(node.ops) > 1:
            # ``a < b < c`` reads ``c`` only once ``a < b`` holds.
            yield from self._eager(node.left, path)
            yield from self._eager(node.comparators[0], path)
            left = node.left
            for comparison, right, following in zip(
                node.ops, node.comparators, node.comparators[1:], strict=False
            ):
                if self._compared(left, comparison, right, path) is not True:
                    return
                yield from self._eager(following, path)
                left = right
            return
        for child in ast.iter_child_nodes(node):
            yield from self._eager(child, path)

    def _raises_in(self, node: ast.AST, path: _Path) -> _Flow | None:
        """The flow of a statement whose *node* raises whenever it runs, with
        the refusal of the choice that raises; ``None`` when it may not raise.
        """
        for part in self._eager(node, path):
            raised: _Raised | None = None
            if isinstance(part, ast.Subscript) and isinstance(part.ctx, ast.Load):
                raised = self._missing_key(part, path)
            elif isinstance(part, ast.Call):
                raised = self._refused_by_call(part, path)
            if raised is not None:
                return _raising((raised.reason,) if raised.reason is not None else ())
        return None

    def _missing_key(self, node: ast.Subscript, path: _Path) -> _Raised | None:
        """A lookup of the choice in a fixed table that has no key for it."""
        if not self._mentions(node.slice, path):
            return None
        keys = _fixed_keys(self.evaluate(node.value, path))
        if keys is None:
            return None
        table = _short(ast.unparse(node.value), 48)
        key = self.evaluate(node.slice, path)
        if key is not _UNKNOWN:
            try:
                missing = key not in keys
            except TypeError:
                return None
            return _Raised(f"{table} has no key {key!r}") if missing else None
        if isinstance(node.slice, ast.Tuple) and not any(
            isinstance(part, ast.Starred) for part in node.slice.elts
        ):
            known = tuple(self.evaluate(part, path) for part in node.slice.elts)
            if not any(_fits(key, known) for key in keys):
                return _Raised(f"{table} has no key {known!r}")
        return None

    def _refused_by_call(self, node: ast.Call, path: _Path) -> _Raised | None:
        """A call that reads the choice and raises whatever else it is handed."""
        if not self._mentions(node, path):
            return None
        names = self._call_names(node)
        found = _named_object(node.func, names) if names is not None else None
        if any(found is check for check in _pure_checks()):
            return self._checked(node, found, path)
        if (
            inspect.isclass(found)
            and issubclass(found, enum.Enum)
            and len(node.args) == 1
            and not node.keywords
        ):
            return self._no_member(node, found, path)
        handed = self._handed(node, path)
        if handed is None:
            return None
        callee, what = handed
        flow = _flow_of(callee, what, depth=self.depth + 1)
        if flow is None or flow.returns or flow.after is not None:
            return None
        if flow.refusals:
            return _Raised(f"handed to {_qualified(callee)}, {flow.refusals[0]}")
        # The function raises on every call, whatever it is handed: the
        # choice is why only when a test of it steered the call there.
        return _Raised(f"raises where {_short(path.steer)}" if path.steer else None)

    def _handed(
        self, node: ast.Call, path: _Path
    ) -> tuple[Callable[..., object], _Handed] | None:
        """The function of the package a call runs and what it hands it, when
        one of the values is worked out from the choice.

        The ``__init__`` :mod:`dataclasses` writes has no source of its own:
        the record checks what it is handed in its ``__post_init__``, as the
        fields of ``self``, or there as the parameters of an ``InitVar``.
        """
        if self.depth >= _REFUSAL_DEPTH:
            return None
        namespace = self._call_namespace(node, path)
        callee = (
            _callee(node, namespace, self.module_name)
            if namespace is not None
            else None
        )
        if callee is None or namespace is None:
            return None
        parameters: list[tuple[str, _Held, bool]] = []
        # A dict spread into the call hands each key what the path held
        # there when it built the dict (:meth:`_spread_of`); a key it may
        # hold that the path does not know fills no parameter it knows.
        spread = {name: built.entries for name, built in path.spreads.items()}
        for parameter, argument in _arguments(node, callee, spread, namespace).items():
            if isinstance(argument, _Entry):
                held, derived = argument
            else:
                held = self.evaluate(argument, path)
                derived = self._mentions(argument, path)
            if held is not _UNKNOWN:
                parameters.append((parameter, _Held(held), derived))
        if not any(derived for _, _, derived in parameters):
            return None
        record = _record_constructor(callee)
        if record is None or _facts(callee) is not None:
            return callee, _Handed(tuple(parameters))
        hook = _post_init(record)
        if hook is None:
            return None
        takes = set(inspect.signature(hook).parameters)
        return hook, _Handed(
            tuple(part for part in parameters if part[0] in takes),
            tuple(part for part in parameters if part[0] not in takes),
        )

    def _call_namespace(
        self, node: ast.Call, path: _Path
    ) -> Mapping[str, object] | None:
        """The names a call is looked up in, its first name read as *path*
        holds it (:meth:`_name`): a function or a table the function binds
        or imports for itself on one branch, or another than its module's
        of the same name, is what the path bound it to, and ``None`` when
        the path does not know it. ``self`` and ``cls`` are the class the
        method is read in (:func:`_namespace`).
        """
        head: ast.expr = node.func
        while isinstance(head, ast.Attribute):
            head = head.value
        if not isinstance(head, ast.Name) or head.id in {"self", "cls"}:
            return self.namespace
        held = self._name(head.id, path)
        if held is _UNKNOWN:
            return None
        return collections.ChainMap({head.id: held}, self.namespace)

    def _checked(self, node: ast.Call, check: object, path: _Path) -> _Raised | None:
        """A shared check that refuses the choice, run on what it is handed."""
        held = self._arguments_held(node, path)
        if held is None or not callable(check):
            return None
        arguments, keywords = held
        try:
            check(*arguments, **keywords)
        except (TypeError, ValueError, KeyError) as error:
            called = _short(ast.unparse(node.func), 32)
            return _Raised(f"{called} refuses it: {_short(str(error))}")
        return None

    def _arguments_held(
        self, node: ast.Call, path: _Path
    ) -> tuple[list[object], dict[str, object]] | None:
        """What a call hands by position and by keyword, when all of it is known."""
        if any(isinstance(argument, ast.Starred) for argument in node.args) or any(
            keyword.arg is None for keyword in node.keywords
        ):
            return None
        arguments = [self.evaluate(argument, path) for argument in node.args]
        keywords = {
            keyword.arg: self.evaluate(keyword.value, path)
            for keyword in node.keywords
            if keyword.arg is not None
        }
        if _unknown_among(arguments) or _unknown_among(keywords.values()):
            return None
        return arguments, keywords

    def _no_member(
        self, node: ast.Call, members: type[enum.Enum], path: _Path
    ) -> _Raised | None:
        """An ``Enum`` called with the choice, which names no member of it."""
        held = self.evaluate(node.args[0], path)
        if held is _UNKNOWN:
            return None
        try:
            members(held)
        except ValueError:
            return _Raised(f"{members.__name__} has no member of value {held!r}")
        return None

    # -- what an expression holds -----------------------------------------

    def truth(self, node: ast.expr, path: _Path) -> object:
        """Whether *node* holds a true value: ``True``, ``False`` or unknown.

        ``and`` and ``or`` are read in three values, so that a test one of
        whose operands decides it (``mode not in OPTIONS or level < 0`` with
        the mode not among the options) is decided whatever the others hold.
        """
        if isinstance(node, ast.BoolOp):
            each = [self.truth(operand, path) for operand in node.values]
            decides = isinstance(node.op, ast.Or)
            if decides in each:
                return decides
            return (not decides) if not _unknown_among(each) else _UNKNOWN
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            inner = self.truth(node.operand, path)
            return inner if inner is _UNKNOWN else not inner
        held = self.evaluate(node, path)
        if held is _UNKNOWN:
            return _UNKNOWN
        try:
            return bool(held)
        except Exception:
            # An array, or anything with no truth.
            return _UNKNOWN

    def evaluate(self, node: ast.expr, path: _Path) -> object:
        """What *node* holds on every path *path* stands for, or unknown.

        Read off the module and the builtins: a constant, a name, an
        attribute of a module, a class or an ``Enum`` member, a display, a
        comparison, a subscript of a fixed table, a conditional expression
        its test decides, a call of a builtin that changes nothing or of a
        shared check of a choice, and what a function of the package hands
        back on every path that returns, read for what the call hands it.
        """
        if isinstance(node, ast.Constant):
            return node.value
        if isinstance(node, ast.Name):
            return self._name(node.id, path)
        if isinstance(node, ast.Attribute):
            return self._attribute(node, path)
        if isinstance(node, ast.Tuple | ast.List | ast.Set):
            return self._display(node, path)
        if isinstance(node, ast.Compare):
            return self._compare(node, path)
        if isinstance(node, ast.BoolOp | ast.UnaryOp | ast.BinOp):
            return self._operation(node, path)
        if isinstance(node, ast.IfExp):
            truth = self.truth(node.test, path)
            if truth is _UNKNOWN:
                return _UNKNOWN
            return self.evaluate(node.body if truth else node.orelse, path)
        if isinstance(node, ast.NamedExpr):
            return self.evaluate(node.value, path)
        if isinstance(node, ast.Subscript):
            return self._subscript(node, path)
        if isinstance(node, ast.Slice):
            parts = [
                None if part is None else self.evaluate(part, path)
                for part in (node.lower, node.upper, node.step)
            ]
            return _UNKNOWN if _unknown_among(parts) else slice(*parts)
        if isinstance(node, _COMPREHENSIONS):
            return self._comprehension(node, path)
        if isinstance(node, ast.Call):
            return self._call(node, path)
        return _UNKNOWN

    def _subscript(self, node: ast.Subscript, path: _Path) -> object:
        """A key of a fixed table, or an item or a slice of a tuple, a list
        or a text.
        """
        held = self.evaluate(node.value, path)
        key = self.evaluate(node.slice, path)
        if key is _UNKNOWN:
            return _UNKNOWN
        if isinstance(held, tuple | list | str) and isinstance(key, int | slice):
            try:
                return held[key]
            except (IndexError, TypeError):
                return _UNKNOWN
        keys = _fixed_keys(held)
        if keys is None:
            return _UNKNOWN
        try:
            return keys.get(key, _UNKNOWN)
        except TypeError:
            return _UNKNOWN

    def _comprehension(
        self,
        node: ast.ListComp | ast.SetComp | ast.GeneratorExp | ast.DictComp,
        path: _Path,
    ) -> object:
        """What a comprehension of one ``for`` over a known collection
        holds, each item read with its target bound to it; a generator is
        held as the tuple of what it yields.
        """
        if len(node.generators) != 1 or node.generators[0].is_async:
            return _UNKNOWN
        clause = node.generators[0]
        source = self.evaluate(clause.iter, path)
        if (
            source is _UNKNOWN
            or not isinstance(clause.target, ast.Name | ast.Tuple)
            or not isinstance(source, collections.abc.Iterable)
        ):
            return _UNKNOWN
        made: list[object] = []
        for count, item in enumerate(source):
            if count >= _COMPREHENSION_ITEMS:
                return _UNKNOWN
            values = dict(path.values)
            bound = list(self._unpacked([clause.target], item))
            if not bound:
                return _UNKNOWN
            values.update(bound)
            inner = path._replace(
                values=MappingProxyType(values),
                spreads=_without(path.spreads, {name for name, _ in bound}),
            )
            kept = [self.truth(test, inner) for test in clause.ifs]
            if _unknown_among(kept):
                return _UNKNOWN
            if not all(kept):
                continue
            if isinstance(node, ast.DictComp):
                pair = (
                    self.evaluate(node.key, inner),
                    self.evaluate(node.value, inner),
                )
                if _unknown_among(pair):
                    return _UNKNOWN
                made.append(pair)
                continue
            element = self.evaluate(node.elt, inner)
            if element is _UNKNOWN:
                return _UNKNOWN
            made.append(element)
        try:
            if isinstance(node, ast.DictComp):
                return dict(made)  # type: ignore[arg-type]
            if isinstance(node, ast.SetComp):
                return set(made)
        except TypeError:
            return _UNKNOWN
        return made if isinstance(node, ast.ListComp) else tuple(made)

    def _name(self, name: str, path: _Path) -> object:
        """What *name* holds on the paths *path* stands for.

        What the paths bound it to, an import among them; unknown for a name
        the function binds that the paths have not bound alike, and for one
        a function written inside it binds again with ``nonlocal``; and, for
        one it binds nowhere, what its module or the builtins hold, never
        what a function written inside it imports for itself.
        """
        if name in self.written or name in self.facts.rebound:
            return _UNKNOWN
        if name in path.values:
            value = path.values[name]
            # A list, a dict or a set the function hands on, or reads other
            # than to look into it, may come back holding something else;
            # what an import binds is its module's, read as the module's own
            # names are.
            if (
                isinstance(value, _MUTABLE_TYPES)
                and (name in self.escaping or name in self.facts.changed)
                and self.own.how(name) != "import"
            ):
                return _UNKNOWN
            return value
        if self.own.binds(name):
            return _UNKNOWN
        names = self.facts.module_names
        if name in names:
            if name in _rewritten_globals(self.module_name):
                return _UNKNOWN
            return names[name]
        return vars(builtins).get(name, _UNKNOWN)

    def _attribute(self, node: ast.Attribute, path: _Path) -> object:
        field = self._field_read(node, path)
        if field is not None:
            return self.fields.get(field, _UNKNOWN)
        owner = self.evaluate(node.value, path)
        if isinstance(owner, ModuleType):
            return vars(owner).get(node.attr, _UNKNOWN)
        if inspect.isclass(owner) and issubclass(owner, enum.Enum):
            if node.attr in owner.__members__:
                return owner.__members__[node.attr]
        elif isinstance(owner, enum.Enum) and node.attr in {"name", "value"}:
            return getattr(owner, node.attr)
        if inspect.isclass(owner):
            found = inspect.getattr_static(owner, node.attr, _UNKNOWN)
            if isinstance(found, (*_PLAIN_TYPES, MappingProxyType)):
                return found
        return _UNKNOWN

    def _display(self, node: ast.Tuple | ast.List | ast.Set, path: _Path) -> object:
        items: list[object] = []
        for element in node.elts:
            if isinstance(element, ast.Starred):
                spread = self.evaluate(element.value, path)
                if spread is _UNKNOWN or not isinstance(
                    spread, collections.abc.Iterable
                ):
                    return _UNKNOWN
                items.extend(spread)
                continue
            held = self.evaluate(element, path)
            if held is _UNKNOWN:
                return _UNKNOWN
            items.append(held)
        if isinstance(node, ast.Tuple):
            return tuple(items)
        if isinstance(node, ast.List):
            return items
        try:
            return set(items)
        except TypeError:
            return _UNKNOWN

    def _compare(self, node: ast.Compare, path: _Path) -> object:
        """A comparison, read in three values along its chain.

        A membership test of a tuple some of whose places are unknown is
        decided when no item of the collection could hold the known ones
        there.
        """
        outcomes: list[object] = []
        left = node.left
        for comparison, right in zip(node.ops, node.comparators, strict=True):
            outcomes.append(self._compared(left, comparison, right, path))
            left = right
        if False in outcomes:
            return False
        return True if all(one is True for one in outcomes) else _UNKNOWN

    def _compared(
        self, left: ast.expr, comparison: ast.cmpop, right: ast.expr, path: _Path
    ) -> object:
        one = self.evaluate(left, path)
        other = self.evaluate(right, path)
        if (
            one is _UNKNOWN
            and isinstance(comparison, ast.In | ast.NotIn)
            and other is not _UNKNOWN
            and isinstance(left, ast.Tuple)
            and isinstance(other, collections.abc.Iterable)
            and not any(isinstance(part, ast.Starred) for part in left.elts)
        ):
            known = tuple(self.evaluate(part, path) for part in left.elts)
            if any(_fits(item, known) for item in other):
                return _UNKNOWN
            return isinstance(comparison, ast.NotIn)
        if one is _UNKNOWN or other is _UNKNOWN:
            return _UNKNOWN
        compare = _COMPARISONS.get(type(comparison))
        if compare is None:
            return _UNKNOWN
        try:
            return bool(compare(one, other))
        except Exception:
            # A comparison the types do not allow.
            return _UNKNOWN

    def _operation(
        self, node: ast.BoolOp | ast.UnaryOp | ast.BinOp, path: _Path
    ) -> object:
        if isinstance(node, ast.BoolOp):
            held = [self.evaluate(operand, path) for operand in node.values]
            if _unknown_among(held):
                return _UNKNOWN
            result = held[0]
            for operand in held[1:]:
                try:
                    if bool(result) is isinstance(node.op, ast.Or):
                        break
                except Exception:
                    # An operand with no truth.
                    return _UNKNOWN
                result = operand
            return result
        if isinstance(node, ast.UnaryOp):
            operand = self.evaluate(node.operand, path)
            if isinstance(node.op, ast.USub) and isinstance(operand, int | float):
                return -operand
            if isinstance(node.op, ast.Not) and isinstance(operand, _PLAIN_TYPES):
                return not operand
            return _UNKNOWN
        one = self.evaluate(node.left, path)
        other = self.evaluate(node.right, path)
        apply = _OPERATORS.get(type(node.op))
        if (
            apply is None
            or not isinstance(one, _PLAIN_TYPES)
            or not isinstance(other, _PLAIN_TYPES)
        ):
            return _UNKNOWN
        try:
            return apply(one, other)
        except Exception:
            # An operation the types do not allow.
            return _UNKNOWN

    def _call(self, node: ast.Call, path: _Path) -> object:
        """What a call holds: one the guard may run on known values, or what a
        function of the package handed a value of the choice hands back.
        """
        function = self._runnable(node, path)
        if function is not None:
            held = self._arguments_held(node, path)
            if held is None:
                return _UNKNOWN
            arguments, keywords = held
            try:
                return function(*arguments, **keywords)
            except Exception:
                # What refuses is read as a refusal elsewhere.
                return _UNKNOWN
        if not self._mentions(node, path):
            return _UNKNOWN
        handed = self._handed(node, path)
        if handed is None or handed[1].fields:
            return _UNKNOWN
        flow = _flow_of(*handed, depth=self.depth + 1)
        if flow is None:
            return _UNKNOWN
        returned = _either_returned(
            flow.returned, None if flow.after is not None else _NOTHING
        )
        return _UNKNOWN if returned is _NOTHING else returned

    def _runnable(self, node: ast.Call, path: _Path) -> Callable[..., object] | None:
        """The function a call runs, when it is one the guard may run itself:
        a method of a text, a method of a table or a collection that changes
        nothing, a builtin that changes nothing or a shared check of a choice.
        """
        if isinstance(node.func, ast.Attribute):
            owner = self.evaluate(node.func.value, path)
            plain = isinstance(owner, str) and not node.func.attr.startswith("_")
            if plain or (
                type(owner) in {dict, MappingProxyType, tuple, frozenset, set, list}
                and node.func.attr in _PURE_METHODS
            ):
                method = getattr(owner, node.func.attr, None)
                return method if callable(method) else None
        names = self._call_names(node)
        found = _named_object(node.func, names) if names is not None else None
        if any(found is check for check in _pure_checks()) or (
            _hashable(found) and found in _PURE_BUILTINS
        ):
            return found if callable(found) else None
        return None


#: The comparisons a test is worked out with.
_COMPARISONS: Mapping[type[ast.cmpop], Callable[[Any, Any], object]] = MappingProxyType(
    {
        ast.Eq: lambda one, other: one == other,
        ast.NotEq: lambda one, other: one != other,
        ast.Lt: lambda one, other: one < other,
        ast.LtE: lambda one, other: one <= other,
        ast.Gt: lambda one, other: one > other,
        ast.GtE: lambda one, other: one >= other,
        ast.Is: lambda one, other: one is other,
        ast.IsNot: lambda one, other: one is not other,
        ast.In: lambda one, other: one in other,
        ast.NotIn: lambda one, other: one not in other,
    }
)

#: The binary operators an option set or a table is built with.
_OPERATORS: Mapping[type[ast.operator], Callable[[Any, Any], object]] = (
    MappingProxyType(
        {
            ast.Add: lambda one, other: one + other,
            ast.Sub: lambda one, other: one - other,
            ast.BitOr: lambda one, other: one | other,
            ast.BitAnd: lambda one, other: one & other,
        }
    )
)


def _qualified(function: Callable[..., object]) -> str:
    return getattr(function, "__qualname__", repr(function))


@functools.cache
def _flow_of(
    function: Callable[..., object], handed: _Handed, *, depth: int
) -> _Flow | None:
    """How a call of *function* ends when it is handed *handed*, whatever its
    other arguments (:class:`_ValueReader`), or ``None`` when its source
    cannot be read.

    A path that runs off the end of the body returns ``None``. A generator
    runs nothing when it is called, and neither does a coroutine, so a call
    of one raises nothing.
    """
    unwrapped = inspect.unwrap(function)
    if depth > _REFUSAL_DEPTH or not inspect.isfunction(unwrapped):
        return None
    if inspect.isgeneratorfunction(unwrapped) or inspect.iscoroutinefunction(unwrapped):
        return None
    facts = _facts(function)
    if facts is None:
        return None
    reader = _ValueReader(facts, handed, depth=depth)
    flow = reader.block(facts.root.body, reader.start())
    if flow.after is None:
        return flow
    # What the paths that run off the end know is no use to the caller, and
    # the cache would keep it for every call read.
    return _Flow(
        returned=_either_returned(flow.returned, None),
        after=_RUNS_OFF_THE_END,
        refusals=flow.refusals,
    )


def _always_refused(
    function: Callable[..., object], name: str, value: object, *, field: bool
) -> str | None:
    """Why every call of *function* refuses *value* for the choice *name*,
    whatever its other arguments, or ``None`` when some call may take it.

    With *field*, the choice is the record's ``self.<name>``, which
    *function*, its ``__post_init__``, checks. Every path must raise, and
    one of them must raise for the value: a function that raises on every
    call whatever it is handed says nothing of the choice.
    """
    choice = ((name, _Held(value), True),)
    handed = _Handed((), choice) if field else _Handed(choice)
    flow = _flow_of(function, handed, depth=0)
    if flow is None or flow.returns or not flow.refusals:
        return None
    return flow.refusals[0]


#: What a ``Literal`` lists that a caller hands as the choice itself: a text,
#: a number, or a member of an ``Enum``. A truth value is an ``int`` too, and
#: is left out.
_LISTED_KINDS = (str, int, enum.Enum)


class _AnnotationNames(dict[str, object]):
    """The names the annotations of one module read that the module does not
    hold once it has run: each it binds under ``if TYPE_CHECKING:``, an
    import or an alias, read where it points the first time an annotation
    reads it (:func:`_unbound_bindings`).

    Handed to :func:`eval` as the names to look in first, it is asked for
    every name an annotation reads; one the module holds, or a builtin, is a
    :class:`KeyError` at once, and Python reads it where it reads any name.
    Read lazily, so a module the package imports for the type checker alone
    (``reportlab``, ``matplotlib.axes``) is imported only when an annotation
    names it.
    """

    def __init__(self, module: ModuleType) -> None:
        super().__init__()
        self.module = module
        self._reading: set[str] = set()

    def __missing__(self, name: str) -> object:
        if name in self._reading or name in vars(self.module) or name in vars(builtins):
            raise KeyError(name)
        self._reading.add(name)
        try:
            for statement in _unbound_bindings(self.module.__name__).get(name, ()):
                try:
                    found = self._bound_by(name, statement)
                except Exception:
                    # An import that fails, or an alias that names what
                    # nothing binds: the next binding of the name may hold.
                    continue
                self[name] = found
                return found
        finally:
            self._reading.discard(name)
        raise KeyError(name)

    def _bound_by(self, name: str, statement: ast.stmt) -> object:
        """What *statement*, a binding of *name* the module never ran, binds."""
        if isinstance(statement, ast.ImportFrom):
            source = importlib.util.resolve_name(
                "." * statement.level + (statement.module or ""),
                self.module.__package__ or "",
            )
            for alias in statement.names:
                if (alias.asname or alias.name) == name:
                    module = importlib.import_module(source)
                    if hasattr(module, alias.name):
                        return getattr(module, alias.name)
                    return importlib.import_module(f"{source}.{alias.name}")
        elif isinstance(statement, ast.Import):
            for alias in statement.names:
                if alias.asname == name:
                    return importlib.import_module(alias.name)
                if alias.asname is None and alias.name.partition(".")[0] == name:
                    importlib.import_module(alias.name)
                    return importlib.import_module(name)
        elif (
            isinstance(statement, ast.TypeAlias | ast.Assign | ast.AnnAssign)
            and statement.value is not None
        ):
            return _evaluated(ast.unparse(statement.value), self.module.__name__)
        raise KeyError(name)


@functools.cache
def _unbound_bindings(module_name: str) -> MappingProxyType[str, tuple[ast.stmt, ...]]:
    """Each name a statement at the top of *module_name* binds, an import or
    an assignment, that the module does not hold once it has run, with the
    statements that bind it: those under ``if TYPE_CHECKING:``, which a type
    checker reads and the program never runs.

    ``event_level(metric: NoiseMetric)`` may name an alias its module imports
    for the type checker alone.
    """
    parsed = _parsed_module(module_name)
    if parsed is None:
        return MappingProxyType({})
    module, tree, _ = parsed
    held = vars(module)
    found: dict[str, list[ast.stmt]] = {}
    for statement in _module_statements(tree.body):
        for name in _names_bound_by(statement):
            if name not in held:
                found.setdefault(name, []).append(statement)
    return MappingProxyType({name: tuple(nodes) for name, nodes in found.items()})


def _names_bound_by(statement: ast.stmt) -> Iterator[str]:
    """The names an import, an assignment to a name or a ``type`` statement binds."""
    if isinstance(statement, ast.Import):
        for alias in statement.names:
            yield alias.asname or alias.name.partition(".")[0]
    elif isinstance(statement, ast.ImportFrom):
        for alias in statement.names:
            if alias.name != "*":
                yield alias.asname or alias.name
    elif isinstance(statement, ast.TypeAlias):
        yield statement.name.id
    elif isinstance(statement, ast.Assign):
        for target in statement.targets:
            if isinstance(target, ast.Name):
                yield target.id
    elif (
        isinstance(statement, ast.AnnAssign)
        and statement.value is not None
        and isinstance(statement.target, ast.Name)
    ):
        yield statement.target.id


@functools.cache
def _annotation_names(module_name: str) -> _AnnotationNames | None:
    """The names the annotations of *module_name* read beyond those it holds
    (:class:`_AnnotationNames`), or ``None`` when it is not imported.
    """
    module = sys.modules.get(module_name)
    return None if module is None else _AnnotationNames(module)


@functools.cache
def _evaluated(member: str, module_name: str) -> object:
    """*member*, an annotation written in *module_name* as text, as the
    package holds it: its value read in the module's names and in those its
    annotations read for the type checker alone (:func:`_annotation_names`).

    Raises what evaluating it raises, :class:`NameError` above all.
    """
    names = _annotation_names(module_name)
    if names is None:
        msg = f"{module_name} is not imported"
        raise LookupError(msg)
    # The text of an annotation the package writes, read as Python reads it
    # when typing.get_type_hints() asks for it.
    return eval(member, vars(names.module), names)


def _literal_values(held: object) -> Iterator[object]:
    """Each value a ``Literal`` of *held* lists for the choice itself, read
    through unions, ``Annotated``, ``type`` statements and a ``Literal``
    listed inside another; not an item of a collection of them.
    """
    if isinstance(held, typing.TypeAliasType):
        yield from _literal_values(held.__value__)
        return
    origin = typing.get_origin(held)
    if origin is typing.Annotated:
        yield from _literal_values(typing.get_args(held)[0])
    elif origin is typing.Union or origin is UnionType:
        for arm in typing.get_args(held):
            yield from _literal_values(arm)
    elif origin is typing.Literal:
        for value in typing.get_args(held):
            if isinstance(value, typing.TypeAliasType) or (
                typing.get_origin(value) is typing.Literal
            ):
                yield from _literal_values(value)
            elif isinstance(value, _LISTED_KINDS) and not isinstance(value, bool):
                yield value


def _listed_values(annotation: object, module_name: str) -> tuple[object, ...]:
    """The values the ``Literal`` of an annotation lists for the choice
    itself, as the package holds them: each text, number and ``Enum``
    member, read through aliases, unions, ``Annotated``, ``type`` statements
    and a ``Literal`` listed inside another (:func:`_literal_values`).

    Read from the objects, not from the text: the text of
    ``Literal[RailRoughnessClass.WELL_MAINTAINED, RailRoughnessClass.NORMAL]``
    holds no value, and that of ``Literal[WeightingName, "band-limiting"]``
    holds one of ten. An annotation its module writes as text is read one
    member of its union at a time, in *module_name*, where it is written
    (:func:`_evaluated`). A member written ``Literal[...]``, or a union with
    one, once its aliases are spelled out (:func:`expanded`), that cannot be
    read so is a :class:`LookupError` that names it: the check is taught to
    read it, rather than pass values it never saw. Any other member that
    cannot be read, ``typing.Literal[...]`` or ``Annotated[Literal[...], ...]``
    among them, and one that reads as a text, written in quotes inside an
    annotation its module already writes as text, is passed over as one that
    lists nothing.
    """
    held: list[object] = []
    if isinstance(annotation, str):
        for member in _members(annotation):
            try:
                held.extend(_literal_values(_evaluated(member, module_name)))
            except Exception as error:
                # A member that names something no import binds, a type
                # parameter of the function among them, says nothing of the
                # choice unless it is written as a Literal.
                if not any(
                    part.startswith("Literal[")
                    for part in _members(expanded(member, module_name))
                ):
                    continue
                msg = (
                    f"the Literal of {member!r} in {module_name} cannot be "
                    f"read as the package runs ({error!r}): teach "
                    "_annotation_names where it points"
                )
                raise LookupError(msg) from error
    else:
        held.extend(_literal_values(annotation))
    # An Enum member with a text or number value equals that value, and
    # both are listed.
    return tuple(value for _, value in dict.fromkeys((type(v), v) for v in held))


def _shown(value: object) -> str:
    """*value* as a report names it: an ``Enum`` member by its class and name."""
    if isinstance(value, enum.Enum):
        return f"{type(value).__name__}.{value.name}"
    return repr(value)


def _refused(
    check: Callable[..., object],
    name: str,
    annotation: object,
    module_name: str,
    *,
    field: bool,
) -> tuple[str, ...]:
    """Each value the ``Literal`` of *annotation*, written in *module_name*,
    lists that every call refuses, with why.
    """
    found: list[str] = []
    for value in _listed_values(annotation, module_name):
        reason = _always_refused(check, name, value, field=field)
        if reason is not None:
            found.append(f"{_shown(value)}: {reason}")
    return tuple(found)


def refused_choices() -> Iterator[Choice]:
    """Every public ``Literal`` choice that lists a value every call refuses.

    A ``Literal`` promises each value it lists: the editor offers it, a type
    checker passes it and the field lists it (rule D24). A value the call
    refuses whatever the other arguments are, ``"T2"`` for a junction with a
    straight section that only ``"X"`` and ``"T1"`` have, breaks that
    promise. A value refused beside one value of another argument and taken
    beside another is a combination the ``Literal`` cannot say, and passes;
    so does a refusal on some paths only. A record field is read in the
    ``__post_init__`` that checks it.
    """
    try:
        for home, qualname, obj in _targets():
            if inspect.isclass(obj):
                if not dataclasses.is_dataclass(obj):
                    continue
                check = _post_init(obj)
                if check is None:
                    continue
                for field in dataclasses.fields(obj):
                    refusals = _refused(
                        check,
                        field.name,
                        field.type,
                        _field_module(obj, field.name),
                        field=True,
                    )
                    if refusals:
                        yield Choice(
                            home,
                            qualname,
                            field.name,
                            _annotation(field.type),
                            refusals,
                        )
                continue
            if not callable(obj):
                continue
            try:
                signature = inspect.signature(obj)
            except (TypeError, ValueError):
                continue
            for parameter in signature.parameters.values():
                refusals = _refused(
                    obj, parameter.name, parameter.annotation, home, field=False
                )
                if refusals:
                    yield Choice(
                        home,
                        qualname,
                        parameter.name,
                        _annotation(parameter.annotation),
                        refusals,
                    )
    finally:
        # What the walk read of each function is no use once it is done,
        # and would stay in memory for whatever runs next.
        _flow_of.cache_clear()
        _facts.cache_clear()
        _evaluated.cache_clear()
        _annotation_names.cache_clear()
        _unbound_bindings.cache_clear()


def offenders() -> tuple[list[Choice], list[tuple[str, str, str]]]:
    """The closed choices typed ``str``, and the stale entries of :data:`OPEN`.

    A closed choice is one the code treats as one (:func:`string_choices`) or
    a record field the package fills only from fixed texts
    (:func:`constant_fields`).
    """
    found: dict[tuple[str, str, str], Choice] = {}
    used: set[tuple[str, str, str]] = set()
    for choice in string_choices():
        key = (choice.module, choice.qualname, choice.name)
        if key in OPEN:
            used.add(key)
            continue
        if choice.evidence:
            found[key] = choice
    for choice in constant_fields():
        found.setdefault((choice.module, choice.qualname, choice.name), choice)
    return list(found.values()), [key for key in OPEN if key not in used]


def _stale_tables(tables: list[Choice]) -> list[tuple[str, str]]:
    """The entries of :data:`OPEN_TABLES` no table of the walk needs."""
    flagged = {(choice.module, choice.qualname) for choice in tables}
    return [key for key in OPEN_TABLES if key not in flagged]


def _stale_unchecked(unchecked: list[Choice]) -> list[tuple[str, str, str]]:
    """The entries of :data:`UNCHECKED` no choice of the walk needs."""
    flagged = {(choice.module, choice.qualname, choice.name) for choice in unchecked}
    return [key for key in UNCHECKED if key not in flagged]


def _report(title: str, choices: list[Choice], advice: str) -> None:
    print(f"::error::{title}")
    for choice in sorted(choices):
        print(
            f"  {choice.module}.{choice.qualname}({choice.name}): "
            + "; ".join(dict.fromkeys(choice.evidence))
        )
    print(f"  -> {advice}")


def main() -> int:
    """Report every closed choice typed ``str``, every ``Literal`` choice
    cleaned up before its check, not checked on every path or listing a
    value every call refuses, and every published table keyed by text that
    is a vocabulary; the exit status says if any.
    """
    found, stale = offenders()
    cleaned = sorted(cleaned_up_choices())
    tables = [
        choice
        for choice in vocabulary_tables()
        if (choice.module, choice.qualname) not in OPEN_TABLES
    ]
    every_unchecked = list(unchecked_choices())
    unchecked = [
        choice
        for choice in every_unchecked
        if (choice.module, choice.qualname, choice.name) not in UNCHECKED
    ]
    stale_tables = _stale_tables(list(vocabulary_tables()))
    stale_unchecked = _stale_unchecked(every_unchecked)
    refused = sorted(refused_choices())
    if not (
        found
        or stale
        or cleaned
        or tables
        or unchecked
        or stale_tables
        or stale_unchecked
        or refused
    ):
        print(
            "Every public choice of a fixed set of strings is typed Literal, "
            "every string left open says why, every Literal choice is checked "
            "as the caller wrote it on every path and lists no value every "
            "call refuses, and every published table of a vocabulary is keyed "
            "by it."
        )
        return 0
    if refused:
        _report(
            "a Literal choice lists a value every call refuses",
            refused,
            "type the parameter with a Literal of the values the call takes (a "
            "narrower alias where the vocabulary is shared, as StraightJunction "
            "is of Junction) and say in its field why the others are not "
            "offered; a value refused only beside a value of another argument "
            "is a combination, and stays (rule D24).",
        )
    if cleaned:
        _report(
            "a Literal choice takes a spelling its Literal does not list",
            cleaned,
            "check the text as written (require_choice) against the options "
            "the Literal lists, before any clean-up, and drop the folding: the "
            "Literal lists the one spelling of each option (rule A45).",
        )
    if unchecked:
        _report(
            "a Literal choice is not checked on every path",
            unchecked,
            "hand it to require_choice where the function starts (in "
            "__post_init__ for a record a caller builds), so a misspelling is "
            "a ValueError and a value that is not a text a TypeError on every "
            "path (rule A45).",
        )
    if tables:
        _report(
            "a published table of a vocabulary is keyed by any text",
            tables,
            "key it by the Literal of its vocabulary (one of its own module "
            "when none fits); a table whose keys match a vocabulary by "
            "coincidence goes in OPEN_TABLES with its reason (rule A21).",
        )
    if found:
        _report(
            "a public choice of a fixed set is typed str",
            found,
            "annotate it with the Literal of its options (a shared alias where "
            "the vocabulary recurs); a string that is open by its nature goes "
            "in OPEN of scripts/check_choice_literals.py with its reason.",
        )
    for key in stale:
        print(
            f"::error::OPEN of scripts/check_choice_literals.py lists {key}, "
            "which no longer exists or no longer needs it"
        )
    for table_key in stale_tables:
        print(
            f"::error::OPEN_TABLES of scripts/check_choice_literals.py lists "
            f"{table_key}, which no longer matches a vocabulary"
        )
    for choice_key in stale_unchecked:
        print(
            f"::error::UNCHECKED of scripts/check_choice_literals.py lists "
            f"{choice_key}, which is now checked or no longer exists"
        )
    return 1


if __name__ == "__main__":
    sys.exit(main())
