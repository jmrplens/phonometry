← [Documentation index](../README.md)

# Tests

This page governs the test suite and the checks around it: where a test lives and what it is called, where an expected value comes from, how a test waits on an error or a warning, which data the repository keeps, how a guard and its exemptions are written and proved, how a conformance row reaches the library, how a workflow under `.github/` is held, and what the pytest configuration may import. Read it before you add or change a file under `tests/`, a guard under `scripts/check_*.py`, a row under `scripts/conformance/`, a workflow under `.github/workflows/` or the pytest configuration in `pyproject.toml`.

<a id="t1"></a>
### T1. Give each module one test file, named `test_<module>.py`

**Why.** A contributor finds the tests of a module by its name, and a reviewer sees at once which module a change left without tests.

**Do**

```text
src/phonometry/environment/assessment/impulsive_sound.py
tests/environment/assessment/test_impulsive_sound.py
```

**Don't**

```text
tests/test_misc.py
tests/test_new_stuff.py
```

**Enforced by:** review

**Exceptions.** A cross-cutting suite (a guard, the architecture, the vocabulary) takes a descriptive name. A private helper module (`_shared.py`, `_choices.py`) may be tested through the public modules that use it. Two modules with one basename cannot both have their `test_<module>.py` ([T2](#t2)): the second test file takes a longer name, as `building/regulation/spain.py` is tested by `test_spanish_building_code.py`.

<a id="t2"></a>
### T2. Give every test file a basename no other test file uses

**Why.** No folder that holds a test file has an `__init__.py`, so pytest imports a test file by its bare basename, and a second `test_spain.py` anywhere is an import mismatch that shows only when the whole tree is collected.

**Do**

```text
tests/environment/assessment/test_spain.py
tests/building/regulation/test_spanish_building_code.py
```

**Don't**

```text
tests/environment/assessment/test_spain.py
tests/building/regulation/test_spain.py
```

**Enforced by:** `tests/test_package_architecture.py::test_collected_test_modules_have_unique_import_names`

<a id="t3"></a>
### T3. Derive an expected value from the printed standard, never from the code under test

**Why.** The IEC 60268-3 DIM test (#143) listed the intermodulation products with the analyzer's own loop and synthesized only the sine and the products, so an off-by-one that dropped the ninth product of Table 2 (13.35 kHz) and a search window wider than the 750 Hz spacing (which caught the 3.15 kHz fundamental) both passed: the test checked self-consistency, not correctness. Feed the method the whole signal it meets in use, strong neighboring tones included, and keep a search half-window below the smallest spectral separation, so a window too wide or an off-by-one fails. Cite each printed number to its table or clause, PDF page and printed folio, so a reviewer can find it on the page; a report fiche is anchored the same way, on the worked example its standard publishes (ISO 717-1 Annex C, ISO 11654 Annex A, ISO 532-1 Annex B, EBU 3341 Table 1).

**Do**

```python
import numpy as np

from phonometry import emission

# ISO 6926:2016 Table 2, PDF page 20, folio 14: hemi-anechoic room, fixed positions
printed = [2.0, 0.8, 0.5, 0.5, 1.0, 1.0, 1.0]
got = emission.reference_source_reproducibility(
    [63, 125, 250, 2000, 4000, 8000, 16000],
    environment="hemi-anechoic",
    arrangement="fixed",
    fraction=1,
)
np.testing.assert_array_equal(got, printed)
```

**Don't**

```py
expected = [f1 + k * spacing for k in range(1, 9)]  # the analyzer's own loop, off-by-one included
```

**Enforced by:** review

**Exceptions.** Where the standard prints no worked example, the test anchors on closed forms instead ([T4](#t4)).

<a id="t4"></a>
### T4. Without a printed worked example, test closed forms and say so in the module

**Why.** Many standards print no worked example (ISO 10848-1 to -4, ISO 16251-1, ISO 17497-1 and -2, ISO 10846-4 and -5, ISO/TS 12913-2 and -3, IEC 61260-2 and others); their conformance then rests on closed forms synthesized to a known result and on structural identities, and the reader of the module must know which numbers are printed and which are not. A missing oracle does not block the change: anchor, say so, move on.

**Do**

```python
# src/phonometry/vibration/structural/_impact_mobility.py
"""Mechanical mobility measured by impact excitation (ISO 7626-5:2019).

The part prints no worked example, so the implementation is anchored in closed
form: a single-degree-of-freedom structure struck by a smooth pulse gives its
mobility back from the averaged estimate, and its damping and mobility back
after exponential windowing and the Annex A correction.
"""
```

**Don't**

```py
"""Mechanical mobility measured by impact excitation (ISO 7626-5:2019)."""
# and the tests compare against numbers an earlier run printed, which nothing says
```

**Enforced by:** review

**Exceptions.** When a later source prints the numbers in tables (not only in figures), those tables replace the closed-form anchor ([T3](#t3)).

<a id="t5"></a>
### T5. Commit the data a test reads, with a note of its source; never commit documents

**Why.** Committed data takes the downloads out of CI and keeps those tests simple. The line is data against document, not the license: the numeric reference attachment of ISO 532-1 is data and is committed, the standard's PDF is a document and is not. Agree the subset, size and terms of a new dataset with the maintainer before committing it.

**Do**

```text
tests/data/iso532_1/iso532_1_test_signal_10.wav     byte-identical to the attachment
tests/data/iso532_1/iso532_1_annexB_expected.json   transcribed from its workbooks
tests/data/iso532_1/README.md                       source, license, version, how it was obtained
```

**Don't**

```text
tests/data/iso532_1/ISO_532-1_2017.pdf
```

**Enforced by:** review

**Exceptions.** The generated example fiches (`.github/reports/*.pdf`) are outputs of the library, not documents, and are committed.

<a id="t6"></a>
### T6. Never skip an assertion on committed oracle data; skip only full-set tests, saying why

**Why.** The committed oracle under `tests/data/<dataset>/` is what CI runs; a skip there leaves the dataset unchecked on every pull request while a local full set hides it.

**Do**

```python
import pytest

FULL_BENCH_PRESENT = False  # true only where the full stipa.info bench is on disk


def test_the_committed_extract_decodes() -> None: ...  # never skipped: the extract is committed


@pytest.mark.skipif(not FULL_BENCH_PRESENT, reason="full stipa.info bench absent")
def test_certified_bench_inventory() -> None: ...
```

**Don't**

```py
@pytest.mark.skipif(not FULL_BENCH_PRESENT, reason="no data")
def test_committed_oracle_rows(): ...  # the committed subset is always there
```

**Enforced by:** review

<a id="t7"></a>
### T7. Put one call that can raise inside a `pytest.raises`, `pytest.warns` or `pytest.deprecated_call` block

**Why.** The block passes as soon as anything inside it raises the named error, so a block that also builds its input passes on a refusal from the builder. Seven catalogue-writer tests had `io.write_catalogue(_mine(), path)` inside the block, and six warning tests built their case inside the model's block.

**Do**

```python
import pytest

from phonometry import room

surfaces = [(120.0, 0.25)]
with pytest.raises(ValueError, match="'volume' must be positive"):
    room.sabine_reverberation_time(-200.0, surfaces)
```

**Don't**

```py
with pytest.raises(ValueError):
    surfaces = [(120.0, 0.25)]
    room.sabine_reverberation_time(-200.0, surfaces)
```

**Enforced by:** `scripts/check_raises_blocks.py`, `make raises-blocks`, `CI: guards-source/raises-blocks`, `ruff PT012`, `tests/test_check_raises_blocks.py`

**Exceptions.** Calls SonarCloud holds safe do not count (python:S5778 and S9088, which the script copies): builtin conversions and containers (`float("nan")`, `len`, `list`), `pathlib` paths, `copy`, and anything in NumPy or SciPy. A call inside a lambda or a nested `def` is deferred. Unlike ruff PT012, the script refuses a block of several statements even with `noqa: PT012`. `EXEMPT` in the script, keyed by (file, test) with its reason, is empty.

<a id="t8"></a>
### T8. Match every `pytest.raises` to its quoted identifier and a stable predicate

**Why.** A withdrawn name, a misspelled field and an assignment to a frozen record all raise `AttributeError`, and a bare block passes on whichever happened; `match=` is `re.search`, so a loose fragment passes when the wrong guard fires, and one that quotes the whole sentence breaks every time the prose is reworded. Read the fragment off the real `raise` in the source, keep the identifier and the predicate, trim what moves (an enumeration of allowed values, a numeric bound, third-party wording, a compound predicate that could split into two guards), and check that no sibling guard of the same call matches it; a message that is already an identifier and a simple predicate stays whole (`'frequencies' must be positive`).

**Do**

```python
import pytest

from phonometry import fluids

# the message ends "above -273.15 degC.": the bound is trimmed, the predicate kept
with pytest.raises(ValueError, match="'temperature_c' must be a finite temperature"):
    fluids.air(temperature_c=-300.0)
```

**Don't**

```py
with pytest.raises(ValueError, match="finite"):
    fluids.air(temperature_c=-300.0)
```

**Enforced by:** `ruff PT011`, review

<a id="t9"></a>
### T9. Never pin a test to numpy's or Python's own message; validate in the function

**Why.** numpy's broadcast message is assembled in a C extension with no promise of stability, and a test that can only match it shows that the function lacks its own validation: fix the library, not the test.

**Do**

```python
import pytest

from phonometry import environment

with pytest.raises(ValueError, match="'levels' and 'probabilities' must have the same shape"):
    environment.long_term_sel([60.0, 62.0, 65.0], [0.5, 0.5])
```

**Don't**

```py
with pytest.raises(ValueError, match="operands could not be broadcast"):
    some_function(levels, frequencies[:-1])
```

**Enforced by:** review

**Exceptions.** A test that proves a removal pins Python's message on purpose, because nothing is left for the library to validate: `No module named` or `has no attribute` for a retired name ([T11](#t11)), `cannot unpack non-iterable` for a return that became a record.

<a id="t10"></a>
### T10. Name the topic warning class in `pytest.warns`, never `UserWarning`

**Why.** A test that waits on `UserWarning` passes on any advisory, and the topic class is what a caller filters on.

**Do**

```python
import pytest

from phonometry import emission

with pytest.warns(emission.SoundPowerWarning, match="16 kHz octave band"):
    emission.high_frequency_sound_power([60.0], frequencies=[8_000.0], room_constant=4.0)
```

**Don't**

```py
with pytest.warns(UserWarning):
    emission.high_frequency_sound_power([60.0], frequencies=[8_000.0], room_constant=4.0)
```

**Enforced by:** review

<a id="t11"></a>
### T11. Pin a retired public name as gone in `tests/test_removed_names.py`

**Why.** Without a pin, a later change can bring an old address back as a second one: a module re-exported one level up, a constant reintroduced under its old spelling, a stale file left on disk after a package split.

**Do**

```python
import importlib

import pytest

# tests/test_removed_names.py
with pytest.raises(ModuleNotFoundError, match="No module named 'phonometry.signals.correlation'"):
    importlib.import_module("phonometry.signals.correlation")
```

**Don't**

```py
# the rename's only test: the new name works, and nothing says the old path is gone
def test_correlation_is_callable():
    assert callable(signals.correlation)
```

**Enforced by:** review

<a id="t12"></a>
### T12. Test what a renderer draws, and add it to the plot contract

**Why.** Three review rounds (2026-09-02/03) found every defect in figure code and none in the normative arithmetic, which is checked against the page and comes out right first time; running a renderer and looking at it validates legibility, not code, and Sonar put new-code coverage at 68.8 % with the whole graph as the hole. So read the drawn artists back (line data, limits, labels, title) in English and Spanish in the domain's own test file, and give the result its row in `_KWARG_PLOT_CASES` of `tests/test_result_plots.py`, the cross-cutting contract (`ax` first, `language` by name, keywords reach the primary artist). A second segment or an overlay that the reader sees as one thing with the primary artist gets every option but `label` forwarded to it, and a test of its own; how a renderer defaults a style is [F33](docs-and-figures.md#f33).

**Do**

```python
from phonometry import materials

check = materials.check_base_plate_scattering([0.05] * 18)
ax = check.plot(language="es")
assert list(ax.get_lines()[0].get_ydata()) == [0.05] * 18
assert ax.get_title() == "Placa base sola frente a la tabla 1 (ISO 17497-1)"
```

**Don't**

```py
def test_the_coherence_plots():
    assert result.plot() is not None
```

**Enforced by:** `tests/test_result_plots.py`, `tests/test_answer_record_plots.py`, review

**Exceptions.** The contract tests run over the rows `_KWARG_PLOT_CASES` holds and the content tests over the renderers they name; that a new renderer has its row and a test of what it draws is review.

<a id="t13"></a>
### T13. Show a new value test failing on a deliberately broken copy

**Why.** A value test that passes on broken code tests nothing; a time axis scaled by 1.5 used to pass the whole metrology suite.

**Do**

```text
break _find_peak of src/phonometry/psychoacoustics/quality/tonality.py so it
ignores tone_frequency: the new test fails; restore it: the test passes
```

**Don't**

```text
a new value test only ever seen green
```

**Enforced by:** review

<a id="t14"></a>
### T14. Close a defect's whole class with a guard, and watch the guard fail on it

**Why.** On 2026-09-03/04 four point findings became three closed classes, and every sweep found cases nobody had reported (a published field type no package published, then a second one; `frozen=True` not reaching what a field points to). A guard only ever seen passing is not proven: only seeing it red tells "configured" from "detects". A new guard script ships with a test that shows it failing on the defect it closes (`tests/test_check_<name>.py`), and a new CI job is proved on a scratch draft pull request that carries the real defect, with a value that really falls outside the limit, then closed.

**Do**

```text
Found:   noise_control.HVACWarning raised and not published, reproduced by running it
Class:   a warning a package can raise and does not publish
Guard:   tests/test_package_architecture.py::test_every_warning_a_package_can_raise_is_published
Proved:  red on the base with the fix reverted in a scratch copy, then green on the branch
```

**Don't**

```text
Fixed the export of HVACWarning; nothing else looked at, nothing added.
```

**Enforced by:** review

<a id="t15"></a>
### T15. Key every guard exemption by location with its reason, and fail a stale one

**Why.** An exemption list without reasons cannot be reviewed, and one that is never pruned rots: an entry outlives the site it excused and silently covers the next defect written there. A two-way ratchet goes further and also fails when the excused defect is fixed and its line stays (`PAGE_UNKNOWN` of `scripts/check_published_sources.py`, `ACCEPTED` of `scripts/check_solid_agreement.py`).

**Do**

```python
POSITIONAL: dict[tuple[str, str, str], str] = {
    ("phonometry.metrology.calibration", "sensitivity", "reference_pressure_pa"): (
        "the positional form is part of the Signal overload contract of this function"
    ),
}
used: set[tuple[str, str, str]] = set()  # filled by the scan with every key it met
stale = [key for key in POSITIONAL if key not in used]  # each one fails the guard
```

**Don't**

```py
EXEMPT = {"sensitivity"}  # no location, no reason, never checked for staleness
```

**Enforced by:** review

**Exceptions.** A positional exemption that is part of the rule itself (the em-dash guard's standard titles) needs no table.

<a id="t16"></a>
### T16. Read public names from the imported package, and source text through `ast`

**Why.** Two guards missed their whole class: the unit guard first scanned files and never saw `ReportMetadata`, published from the root and defined in the private `_report/metadata.py`; the comma-decimal guard read src line by line, saw only the `msg = (` of each multi-line refusal and caught zero cases, and rewritten with `ast` found five (#674).

**Do**

```python
import ast
import inspect

from phonometry import environment

published = environment.__all__
module = inspect.getmodule(environment.long_term_sel)  # its private home
messages = [
    node.value
    for node in ast.walk(ast.parse(inspect.getsource(module)))
    if isinstance(node, ast.Assign) and ast.unparse(node.targets[0]) == "msg"
]
```

**Don't**

```py
for line in path.read_text().splitlines():
    if line.lstrip().startswith("msg = "):
        ...
```

**Enforced by:** review

**Exceptions.** What an f-string interpolates is invisible statically and cannot be required; only its literal parts can. A message scan leaves docstrings out on purpose, since a citation there keeps its source's separator, and a pattern for a decimal skips subscript notation such as `k2,1` and `F2,b` (`(?<![A-Za-z])\d,\d`).

<a id="t17"></a>
### T17. Fix a tool that misreads correct data; never trim the data to pass

**Why.** The conformance reference reader accepted only four-digit years, so `DIN 45669-1:2010-09` was cut to `:2010` and `Ber 1:2012-12` turned into a clause; measured, the class was larger (`VDI 2081 Blatt 1:2001-07` and `Blatt 2:2005-05` fused into one undated designation). A precedent that already degraded the data is another site to fix, not a permission.

**Do**

```text
DIN 45669-1:2010-09 kept; the reference reader learns month editions; the
tree is swept for the class; a test pins it.
```

**Don't**

```text
DIN 45669-1:2010  (edition trimmed so the reader accepts it)
```

**Enforced by:** review

<a id="t18"></a>
### T18. Mark a test of the figure, diagram or badge tooling `pinned_stack`

**Why.** The dependency-floors job runs the library's tests without the pinned figure stack and leaves the marked modules out before importing them, reading the module-level `pytestmark` from the source (`tests/pinned_stack.py`); an unmarked one fails there on a stack its figures were never drawn with.

**Do**

```python
import pytest

pytestmark = pytest.mark.pinned_stack
```

**Don't**

```py
# a test module of the figure tooling, with no pinned_stack mark
from figures import registry
```

**Enforced by:** `tests/test_minimum_requirements.py`, `CI: minimum-versions/library-tests`

<a id="t19"></a>
### T19. Group the tests of an expensive module fixture with `xdist_group`

**Why.** Under `-n` each worker would otherwise compute the same FDTD steady state, ECMA-418-2 reference or conformance registry once more.

**Do**

```python
import pytest

pytestmark = pytest.mark.xdist_group("conformance-report")
```

**Don't**

```py
# a module-scoped fixture that takes a minute, its consumers spread over workers
```

**Enforced by:** review

<a id="t20"></a>
### T20. Make every conformance row call the library; never recompute the expected value

**Why.** A row that computes its expected value from the same constants compares a formula with itself and passes whatever the library does: the rows for VDI 2081 Equations (16), (17) and (34) would have passed with a wrong sign in the straight-duct flow noise.

**Do**

```python
from phonometry import noise_control

# VDI 2081 Blatt 1:2001-07 Eq. (16), Table 1 element 5: printed as 38 dB
area_m2 = 0.5 * 0.4
got = noise_control.flow_noise_straight_duct_overall((4200.0 / 3600.0) / area_m2, area_m2)
assert abs(got - 38.0) <= 0.5
```

**Don't**

```py
got = 10 * math.log10(...)  # Eq. (16) again, from the same constants, not the library
assert abs(got - 38.0) <= 0.5
```

**Enforced by:** `scripts/check_conformance_rows.py`, `make conformance-rows`, `CI: guards-source/conformance-rows`

**Exceptions.** `ORACLE_ONLY` in `scripts/check_conformance_rows.py`, keyed `'<module>.<check function>'`, each entry with its reason: a row that pins the geometry of a test case, checks the standard against itself, or pins a dependency's published constant. A declared row that has since learned to call the library fails, so the list cannot rot.

<a id="t21"></a>
### T21. Add a new conformance vocabulary value to the site schema and both label maps

**Why.** The verdict, comparison, tolerance, document-kind and relation vocabularies are Python enums restated in `site/src/content.config.ts` (Zod) and in `site/src/components/Conformance.astro` (English and Spanish labels). A fifth relation value, `supplies`, reached ten rows of the artifact and stopped the site build with an `InvalidContentEntryDataError` naming no cause; the Spanish table would have printed `supplies` raw.

**Do**

```text
scripts/conformance/references.py       Relation.SUPPLIES = "supplies"
site/src/content.config.ts              "supplies" in the relation z.enum
site/src/components/Conformance.astro   an English and a Spanish label for supplies
then                                    make conformance
```

**Don't**

```text
the enum member in Python only, and the artifact regenerated
```

**Enforced by:** `scripts/check_conformance_vocabulary.py`, `make conformance-vocabulary`, `CI: guards-package/conformance-vocabulary`

<a id="t22"></a>
### T22. Write every workflow so that zizmor finds nothing under `.github/`

**Why.** The workflows hold the repository's tokens and the release's identity, and nothing reviewed them: the release step expanded a workflow expression straight into a shell, eight checkouts left their token in `.git` for any later step to read, and the mirror waited on a `workflow_run` trigger that had never fired. The CI step reads every file under `.github/` and fails on any finding. Run it before you push a workflow change: `zizmor --config .github/zizmor.yml .github/` (zizmor is in `requirements-dev.txt`).

**Do**

```yaml
- uses: actions/checkout@v7
  with:
    persist-credentials: false
```

**Don't**

```yaml
- uses: actions/checkout@v7  # leaves the token in .git for every later step
```

**Enforced by:** `CI: quality/zizmor`

**Exceptions.** A finding that is not a defect is settled once for the repository in `.github/zizmor.yml`, with its reason in a comment, never in a workflow.

<a id="t23"></a>
### T23. Pin every action to a release tag, never a branch or a commit SHA

**Why.** zizmor's `ref-pin` policy accepts any ref, so a workflow that ran an action at `@master` passed it: the JOSS draft action did, and a push to that branch would have run in the next build of the paper. A commit SHA is not used either: a tag is what Dependabot moves and what a reader can check against the action's releases.

**Do**

```yaml
- uses: openjournals/openjournals-draft-action@v1.0
```

**Don't**

```yaml
- uses: openjournals/openjournals-draft-action@master  # runs whatever lands on the branch next
```

**Enforced by:** `tests/test_repository_config.py::test_every_action_is_pinned_to_a_release_tag`, `CI: quality/zizmor`

**Exceptions.** An action whose maintainers publish no moving major tag is followed on the branch its README names as the release channel, listed with its reason in `_ACTION_CHANNELS` of the test: `pypa/gh-action-pypi-publish@release/v1`.

<a id="t24"></a>
### T24. Bound every wait a test makes on another process or thread

**Why.** A wait with no bound holds its pytest-xdist worker for good when what it waits on never answers, and the run reports nothing more from that worker: Windows runs on Python 3.13 and 3.14 stopped at 30258 of 30261 tests and sat there for hours, one of them until the six-hour limit, with no test named. Give `subprocess.run` and its kin `timeout=`, and `communicate`, `join`, `wait`, `result` and `acquire` a timeout: ten times the longest the wait took on the slowest runner or more, so that a slow runner does not fail the test, and short of the fifteen minutes pytest gives the whole test, so that a wait that never ends fails with the test's own message. On Windows `subprocess.run` reads the pipes to their end after its timeout has killed the program, so a program that hands its pipes to a process of its own, as Git for Windows does, runs through `child_process.run` of `tests/`; a `multiprocessing` child is joined with `child_process.join`. Behind every bound, `faulthandler_timeout` in `pyproject.toml` ends a test still running after fifteen minutes with the stack of every thread, and under `-n` the test's name; pytest lifts that limit when a test fails, and `tests/hang_guard.py` sets it again, so the teardown of a failed test has fifteen minutes from the failure.

**Do**

```python
import subprocess
import sys
import threading

done = subprocess.run(
    [sys.executable, "-c", "print('ready')"],
    capture_output=True,
    text=True,
    check=True,
    timeout=30,  # the program takes a second at most
)
reader = threading.Thread(target=print, args=(done.stdout,))
reader.start()
reader.join(30)
assert not reader.is_alive()
```

**Don't**

```py
listed = subprocess.run(["git", "ls-files"], capture_output=True)  # waits as long as git does
reader.join()  # waits as long as the thread does
```

**Enforced by:** `tests/test_child_process.py::test_every_wait_in_the_suite_has_a_bound`, review

**Exceptions.** `_UNBOUNDED` in `tests/test_child_process.py`, keyed `"path::function"` with its reason: today only the test that shows `child_process.run` refusing a limit of `None`, which it does before it starts anything. Which program hands its pipes on, the scan cannot tell; review does.

<a id="t25"></a>
### T25. Filter a warning in the pytest configuration by a builtin class, never an imported one

**Why.** pytest imports the class a `filterwarnings` entry or a `-W` in `addopts` names while it reads `pyproject.toml`, before pytest-cov starts measuring and before `tests/conftest.py` runs. The entry that named `phonometry.filters.FilterBankWarning` imported 71 modules of the package there, unmeasured: every line that runs at import time (the imports, the `def` and `class` lines, the module constants, the dataclass field defaults) was reported uncovered by Codecov and SonarCloud, which charged those lines to the new code of every pull request, and the suite measured 92.0 % where it ran 96.9 %. With numba installed, the same import compiled the impulse kernel of `filters.weighting` before `tests/conftest.py` set `NUMBA_DISABLE_JIT`, so the kernel the suite means to trace ran compiled and was never counted. A class of a third-party package is no safer: pytest imports that package, and whatever it imports, at the same moment, where a builtin class imports nothing. Name the builtin class the warning derives from, `UserWarning` for every `PhonometryWarning`, and let the message single it out, once you have checked that no other warning of the library, its dependencies or the standard library starts with that message. A warning its message cannot single out is filtered by a `filterwarnings` mark on the tests that meet it, which pytest resolves when the test runs. Inside a test, [T10](#t10) still holds: `pytest.warns` and a mark name the topic class.

**Do**

```toml
[tool.pytest.ini_options]
filterwarnings = [
    "error:.*is deprecated since phonometry.*:DeprecationWarning",
]
```

**Don't**

```toml
[tool.pytest.ini_options]
filterwarnings = [
    "ignore:Low sampling rate:phonometry.filters.FilterBankWarning",  # imports the package before coverage starts
]
```

**Enforced by:** `tests/test_repository_config.py::test_the_pytest_configuration_filters_warnings_by_builtin_class`

<a id="t26"></a>
### T26. Mark a test that reads the repository whole `whole_tree`

**Why.** A test that runs a guard, a census or a generator over the package, the scripts, the documentation, the site or the committed figures reads the repository's own text, which neither the numba-jitted kernel nor the dependency floors change, and the operating system little. Run again in the two jobs that exist for those, 199 such tests made up more than a third of the test time, and both jobs took 39 minutes of their 50 (2026-11-06). Those jobs run `pytest --without-whole-tree`, which leaves the marked tests out. So do the three macOS legs of the test matrix and two of its three Windows ones, where the marked tests had grown to 467 and took a quarter of the test time (2026-12-29). The three Linux legs run every test, and so does the Windows leg on 3.13, for the faults of paths and encodings only Windows shows. What makes a test one is what it reads: while a test sets up and runs, `tests/whole_tree.py` counts the files it opens of `src/`, `scripts/`, `docs/`, `site/`, `tests/` and `.github/`, where the committed figures are, through the higher-scoped fixtures it uses too, and an unmarked test that opened a hundred or more fails, naming the count. A guard's test on planted sources opens none and stays unmarked; one that runs the guard over the package to judge a planted case opens it whole and carries the mark.

**Do**

```python
import pytest


@pytest.mark.whole_tree
def test_the_shipped_pages_pass() -> None:
    import check_markdown_hazards

    assert check_markdown_hazards.main() == 0
```

**Don't**

```py
def test_the_shipped_pages_pass() -> None:  # opens 932 pages of docs/ and site/, unmarked
    assert check_markdown_hazards.main() == 0
```

**Enforced by:** `tests/whole_tree.py`, `tests/test_whole_tree.py`, `tests/test_ci_scope.py::test_every_linux_leg_and_one_windows_leg_run_the_whole_tree_tests`, `CI: tests/tests`, `CI: tests-perf/tests`, `CI: minimum-versions/library-tests`

**Exceptions.** A test that reads the tree to find what it then runs through the library, so that the kernel or a floor dependency decides its verdict, stays unmarked and stands in `RUNS_THE_LIBRARY` of `tests/whole_tree.py` with its reason. A file the package opens itself, as the remote runner ships its own modules, and a file the import system opens are not counted. The count does not see a file a child process reads, a test that lists names without opening files, or one that takes what a guard's own cache kept from an earlier test of its worker; a test that reads a smaller part of a tree whole, such as the 85 rows of the conformance package, is marked by review.

<a id="t27"></a>
### T27. Mark a test that asks git about the repository `git_checkout`

**Why.** A tree unpacked from a source archive, GitHub's "Source code" download or a packager's export, holds every file of the repository and no `.git`, and git refuses to answer there: 21 tests failed in such a tree with `CalledProcessError` from `git ls-files` (2026-11-07). A test that asks git about the repository, which files it tracks, what their attributes are, what the last commit holds, carries the `git_checkout` mark, on itself or as its module's `pytestmark`, and `tests/git_checkout.py` skips it, saying why, where the repository has no `.git`. Every CI job runs from a checkout, where such a test passes with the mark or without it, so the plugin also notes the git commands each test starts while it sets up and runs, those its higher-scoped fixtures started included, and fails an unmarked test that ran git on the repository, naming the command. A git a test runs on a repository of its own under `tmp_path`, or one that asks no repository anything (`git init`, `git --version`), needs no mark.

**Do**

```python
import pytest


@pytest.mark.git_checkout
def test_every_install_command_quotes_its_extras() -> None:
    import check_quoted_extras

    assert check_quoted_extras.main() == 0
```

**Don't**

```py
def test_every_install_command_quotes_its_extras() -> None:  # git ls-files inside the guard, unmarked
    assert check_quoted_extras.main() == 0
```

**Enforced by:** `tests/git_checkout.py`, `tests/test_git_checkout.py`

**Exceptions.** A helper that asks git about the repository and takes its refusal as an answer, so that a test reaching it runs the same in a tree with no `.git`, stands in `TOLERATES_NO_CHECKOUT` of `tests/git_checkout.py`, keyed `"path::function"` by the code that starts git, with its reason; none stands there today. The check reads the program and arguments the `subprocess.Popen` audit event carries, so it does not see a git that a child process starts, such as a script run with `sys.executable` that runs git in turn, a git run through a shell, or a test that takes what a helper's own cache kept from an earlier test of its worker. On Windows the event carries one command line, which the check leaves unread; every test it would judge there runs on Linux and macOS too. A run of the suite from a `git ls-files` export, with no `.git`, finds what the check cannot see.

<a id="t28"></a>
### T28. Assert the advisory a test meets, or give the call the input its clause asks for

**Why.** Every advisory of the library is a `UserWarning`, and NumPy reports an overflow, a division by zero or a NaN as a `RuntimeWarning`; `pyproject.toml` turns both into errors, so a test that meets one it did not ask for fails. Before, 63 tests in 14 files met an advisory they did not assert: a sound power determination with no background levels, an expansion chamber analysed past its cut-on, a fan efficiency below the table it is read from. The suite printed each in its summary, where a new advisory beside them read as one more of the same, and a test that reproduced a printed example could not tell the reader the example lacked an input the standard asks for. Where the advisory is what the test is about, or comes with a printed example that lacks the input, `pytest.warns` names its topic class and its message ([T10](#t10)); where it is not, the call gets the input the clause asks for: the background levels, ten positions, a grid below the cut-on, a neck narrower than its slit. A warning a dependency raises is filtered in the test by its message, with the reason beside it, never by its class. So is an advisory that comes with every input a test needs, such as the fit-range advisory of a porous model at the resistivity of a real ground: a filter in a test that ignores a warning, or shows it without raising it, names the message it lets through, by `warnings.filterwarnings` with `message=` or by the message part of a `filterwarnings` mark. `warnings.simplefilter` names no message, so it lets warnings through only inside a recorder the test reads, `pytest.warns` or a `warnings.catch_warnings(record=True)` whose list the test binds by `as` and reads before it binds that name again, which also covers a filter in a later item of its `with` statement, and so does `warnings.resetwarnings`, which drops the configuration's errors with every other filter. A recorder whose list no name holds, or no line reads while the name still holds it, hides every warning of its block as an `ignore` would. A filter whose action the text does not settle, such as one read off a loop, is one the check cannot clear: it names its message or stands among the exceptions below.

**Do**

```python
import pytest

from phonometry import emission

with pytest.warns(emission.SoundPowerWarning, match="Only 1 measurement position"):
    emission.sound_power_intensity_points([[1e-6]], [0.1], frequencies=[1000.0])
```

**Don't**

```py
@pytest.mark.filterwarnings("ignore::UserWarning")  # hides this advisory and every later one
def test_one_position_reports_no_indicators() -> None:
    emission.sound_power_intensity_points([[1e-6]], [0.1], frequencies=[1000.0])
```

**Enforced by:** `pyproject.toml`, `tests/test_repository_config.py::test_a_stray_warning_fails_the_suite`, `tests/test_warning_filters_in_tests.py::test_every_warning_filter_in_the_suite_names_its_message`

**Exceptions.** A filter that lets warnings through by no message stands in `_BY_CLASS` of `tests/test_warning_filters_in_tests.py`, keyed `"path::function"` with its reason: today the recorder `tests/refusal_order.py` opens by hand around a `pytest.raises`, the census of `tests/test_scalar_guards.py` that calls every public function with values chosen for their type and reads only its refusals, the census of number returns in `tests/test_census_of_number_returns.py` (`_first_call`), which calls every public function of numbers the same way and reads only the kind of what it returns, the reading of the documentation's code spans as Python in `tests/test_curated_examples.py`, and the block of `tests/simulation/test_remote_node.py` that serves a job under the filters a node starts with, Python's defaults, whose warnings the node records and sends back. A test helper that takes a logarithm of an exact zero on purpose says so with `np.errstate(divide="ignore")` around that one line. The `DeprecationWarning` Python gives at a fork while another thread lives is filtered in the configuration by its message ([T25](#t25)), because every process the suite forks meets it. pytest's own warning that it cannot write its cache directory, as in a read-only tree, is shown and not raised, by its two messages, since it comes once the last test has run and speaks of none.

<a id="t29"></a>
### T29. Judge a conformance row at the limit its source gives, on the value the library computes

**Why.** The share of its tolerance a row spends is what the conformance report publishes, and it means something only if the limit is one the source gives and the value judged is the library's own. A row judges at half a unit of the last digit the source prints, at the tolerance its clause states, or at a numerical tolerance derived and said in the row. A limit set just above the worst deviation one build measured reads about 50 % by construction; a value rounded to the print before it is compared reads 0 % whether it lay 0.0001 or 0.49 units off; and `0.1 + 1e-9` publishes a limit no page printed. Before this rule, 122 rows of the report rounded the computed side and more than 400 judged at a limit that was not the print, the clause or a derivation. A value that lies on its limit on paper and lands a few units in the last place past it in binary is a tie, which the builders of `scripts/conformance/registry.py` and its `within`, `within_cells` and `reaches` settle by one slack relative to the limit; a row adds none of its own. A limit is never widened to absorb a defect, and never narrower than the print without a printed reason; a printed value that is wrong goes to the errata registry, and the row compares with the value the entry derives, giving the print in its label, or names the cell as lying beyond its print.

**Do**

```python
import pathlib
import sys

import phonometry

checkout = pathlib.Path(phonometry.__file__).resolve().parents[2]
sys.path.insert(0, str(checkout / "scripts"))  # a script in scripts/ has it already
from conformance.registry import numeric

# IEC 60268-7:2010 8.7.3.3 NOTE 1 prints the 70 Hz tone at -1.9 dB:
# the library's level, unrounded, at half a unit of that last digit
printed = -1.9
computed = -1.9137
row = numeric(printed, computed, 0.05, unit="dB", places=2)
```

**Don't**

```py
row = numeric(printed, round(computed, 1), 0.05)  # 0 % used anywhere within 0.05
row = numeric(printed, computed, 0.05 + 1e-9)  # a limit no page printed
```

**Enforced by:** `scripts/check_conformance_rounding.py`, `make conformance-rounding`, `CI: guards-source/conformance-rounding`, review

**Exceptions.** `EXEMPT` in `scripts/check_conformance_rounding.py`, keyed `'<module>.<check function>'`, each entry with its reason: a row whose clause prescribes the rounding it judges, such as a rating the standard defines on the rounded value. A rounding that only builds an input for the library, an index or a label is not the value judged and is not refused. The guard does not see a limit fitted to a measured worst case, which review holds to the source.

<a id="t30"></a>
### T30. Declare where every conformance row's limit comes from, in the basis vocabulary

**Why.** The report prints for every row the window its value has to fall in and the share of it the row spends, and neither means anything to a reader who cannot tell a half unit of a printed digit from a clause's tolerance or a numerical one: 100 % used is a defect under a clause and the expected outcome for the worst of 384 printed cells, which spends about N/(N+1) of its allowance where the library is exact. So every row names its basis in `register(..., basis=...)`, from a closed vocabulary (`Basis` of `scripts/conformance/registry.py`): `PRINTED_DIGIT`, half a unit of the last digit the source prints, with `numeric(..., printed="26.0")` where the source writes a trailing zero the float drops; `CLAUSE`, a clause's tolerance, with `clause=` where it is not the clause the citation names; `CLOSED_FORM`, a closed form, its expected value the form evaluated in the row and never a decimal written out by hand, whose limit is derived rather than chosen: where the computation has no error of method of its own (no limit taken at a finite parameter, truncated series, quadrature, grid, time step, finite difference, iteration stopped on a tolerance, estimator or window), the row is built with `exact(expected, computed)` and judged at machine rounding, `ROUNDING_MULTIPLE` (32) times `MACHINE_EPSILON` of `S = max(|expected|, scale)`, with `scale=` the magnitude of the operands it subtracts or compares wherever the expected value is 0 or a small difference of larger quantities (`LEVEL_SCALE` for levels in decibels), and the report shows it exact (machine rounding); where the computation has an error of method, the row derives the size of its bound in the row and builds the outcome with `bounded(expected, computed, bound=...)`, which judges it at that size, rounded up to two digits, plus machine rounding, as an absolute tolerance at most `NUMERICAL_CEILING` (1e-4) of the larger of 1 and the value, and it states where the bound comes from in English and in Spanish with `register(..., bound=..., bound_es=...)` (the first neglected term, or better the term kept in the expected value and the next one bounding the rest, the next term of a series or its grid convergence index, the trapezoid h^2 term or the quadrature's error target, h^2 f'''/6 plus the rounding of f carried over the step of a finite difference, the solver's stopping rule on both sides, the rounding of an FFT carried to its bin by Higham's Theorem 24.2 through `fft_rounding`, rounding times the condition number); an estimate through a window, a filter, an estimator or a model, whose error no derivation sizes, is a `SIMULATION`; `PROPAGATED`, a limit carried from the half units of `terms=` rounded printed inputs; `WORST_OF_CELLS`, the worst of N printed cells each at half a unit, N counted in the builder (`numeric(..., cells=..., printed=cell_print(table))`, with `share=True` where the deviation is the worst cell's share of its allowance; `printed_share` sets both); `SIMULATION`, a simulation or an estimate at the error of its own method (a grid convergence index, the sampling error of its draws, an estimator's bias); `MASK`, a band a clause states; `RECORD`, a fact compared exactly, which is also what a library constant transcribed from the source is; `REFERENCE_IMPLEMENTATION`, the value a reference implementation computes when run as the source prints it, the program published with the source or an independent implementation of its text, named with `clause=`, at the precision that implementation gives its result to or, read unrounded, at a numerical tolerance. A limit is never fitted to what a run measured: where the source states the value a calibration has to reach and the text as printed misses it, the row compares with an independent implementation of that text, and the miss goes to the errata registry. A name the tolerance contradicts is worse than none, because the report prints it as the reason the window is as wide as it is: a printed digit whose limit is not half a unit of the last digit the source prints, a worst of one cell, a closed form at a tolerance chosen by hand with no stated bound, at a tolerance other than the size of the bound it states plus machine rounding, with a bound that has no size or no source in either language, or whose deviation is only the rounding of a hand-written expected value, a clause with no clause, a reference implementation that names none. A row whose basis names a limit publishes it: an `Outcome` built by hand around a `numeric(...)` drops the tolerance the report prints the window from, so a row that adds a condition keeps the outcome and changes its verdict with `dataclasses.replace`.

**Do**

```python
import math
import pathlib
import sys

import phonometry

checkout = pathlib.Path(phonometry.__file__).resolve().parents[2]
sys.path.insert(0, str(checkout / "scripts"))  # a script in scripts/ has it already
from conformance.registry import Basis, Outcome, bounded, exact, numeric, register


@register(
    "Example",
    "IEC 60268-7:2010 8.7.3.3 NOTE 1",
    "Level of the 70 Hz tone, dB",
    basis=Basis.PRINTED_DIGIT,
)
def _row() -> Outcome:
    # -1.9 printed: half a unit of its last digit
    return numeric(-1.9, -1.9137, 0.05, unit="dB", places=2)


@register(
    "Example",
    "ISO 3382-1:2009 Annex A (informative) Eq. (A.14)",
    "Early lateral energy fraction of one reflection at 45 degrees",
    basis=Basis.CLOSED_FORM,
)
def _exact_row() -> Outcome:
    # Early energy 1 + 0.25, its lateral share 0.25 cos^2(45 deg); no error
    # of method, so the limit is machine rounding and no tolerance is chosen
    expected = 0.25 * math.cos(math.radians(45.0)) ** 2 / 1.25
    return exact(expected, 0.1, places=6)


@register(
    "Example",
    "Beranek & Mellow 2e Eq. (13.117)",
    "R1 -> x^2/8 as x -> 0, at x = 0.02",
    basis=Basis.CLOSED_FORM,
    bound="the rest of the alternating series after x^4/192, at most x^6/9216",
    bound_es="el resto de la serie alternada tras x^4/192, a lo sumo x^6/9216",
)
def _bounded_row() -> Outcome:
    # R1 = x^2/8 - x^4/192 + x^6/9216 - ...: the term in x^4 is kept and the
    # next one bounds the rest, so the tolerance is derived, not chosen
    x = 0.02
    return bounded(x**2 / 8 - x**4 / 192, 4.99991666736e-05, bound=x**6 / 9216)
```

**Don't**

```py
@register("Example", "ISO 1:2020 Table 1", "Level, dB")  # no basis
@register("Example", "ISO 1:2020 Table 1", "Level, dB", basis=Basis.PRINTED_DIGIT)
def _row() -> Outcome:
    return numeric(-1.93, -1.9137, 0.05, unit="dB")  # 0.05 is no half unit of -1.93


@register("Example", "ISO 1:2020 Eq. (1)", "Ratio", basis=Basis.CLOSED_FORM)
def _closed_row() -> Outcome:
    return numeric(0.1, ratio(), 1e-12)  # 1e-12 chosen by hand, from no bound


@register(
    "Example",
    "ISO 1:2020 Eq. (2)",
    "Limit",
    basis=Basis.CLOSED_FORM,
    bound="the first term the limit neglects",  # a sentence, and no size
    bound_es="el primer término que desprecia el límite",
)
def _limit_row() -> Outcome:
    return numeric(-5.23, limit(), 1e-9)  # the bound is 1.7e-11, not 1e-9
```

**Enforced by:** `scripts/check_conformance_basis.py`, `make conformance-basis`, `CI: guards-package/conformance-basis`, `tests/test_check_conformance_basis.py`

**Exceptions.** A row whose outcome is words only, with no tolerance, still declares a basis; the guard holds it to the vocabulary, to the shape of its comparison (a mask declares `MASK` and only a mask does) and, for the worst of N cells, to a count of at least two, and has no limit to hold the name to.
