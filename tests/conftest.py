#  Copyright (c) 2026. Jose Manuel Requena Plens
import importlib
import os
import sys
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType

import guard_caches
import own_cycles
import pinned_stack
import pytest

# pytest's limit on a test's time (faulthandler_timeout in pyproject.toml),
# set again once a test has failed, so that its teardown has one too;
# matplotlib's settings, which a test must leave as it found them and which
# are put back after each test module is imported; and the fixtures of the
# simulation engine tests, which live in a module of their own name because a
# second `conftest.py` would share this one's module name; and the count of
# the repository's files each test opens, with --without-whole-tree, which
# leaves out the tests that read the repository whole (tests/whole_tree.py);
# and the git commands each test runs on the repository, with the skip of the
# tests that ask git about it where there is no .git (tests/git_checkout.py);
# and the order of a refusal and an advisory, which fails a test whose
# awaited refusal came after a library warning (tests/refusal_order.py).
pytest_plugins = (
    "engine_fixtures",
    "git_checkout",
    "hang_guard",
    "matplotlib_guard",
    "refusal_order",
    "whole_tree",
)

# Select a non-interactive matplotlib backend for the headless test suite.
# The library no longer forces a backend (see issue #52), so the test harness
# must opt into Agg itself; otherwise matplotlib picks a GUI backend (e.g.
# TkAgg on Windows runners) and figure creation fails without a display/Tcl.
# Set at import time so it takes effect before any test module imports pyplot.
os.environ.setdefault("MPLBACKEND", "Agg")


def pytest_configure(config: pytest.Config) -> None:
    """Configure environment variables for the test session.
    We disable Numba JIT to allow coverage tools to trace inside the kernels.
    """
    # Disable JIT by default for tests to ensure 100% coverage reporting.
    # setdefault: the CI tests-perf job sets NUMBA_DISABLE_JIT=0 explicitly
    # to exercise the jitted kernel; an externally-set value must win.
    os.environ.setdefault("NUMBA_DISABLE_JIT", "1")
    # A placement in the developer's shell must not move the suite onto a GPU
    # or refuse it: the tests that want a device ask for it by name.
    os.environ.pop("PHONOMETRY_COMPUTE", None)
    import_domains_on_the_xdist_controller(config)


def import_domains_on_the_xdist_controller(config: pytest.Config) -> None:
    """Import every domain package on the pytest-xdist controller, in its main thread.

    pytest-xdist 3.8 rebuilds each warning a worker forwards in a receiver
    thread of the controller, one per worker, and imports the module of the
    warning's class by its dotted name to do it. Several receivers importing
    deep modules of the package at once lost the race to ``_DeadlockError``,
    which with ``--max-worker-restart=0`` ended the run at an INTERNALERROR.
    Imported here first, every such module is already in ``sys.modules``. A
    worker, and a run without ``-n``, imports nothing here: there the suite's
    own imports, after coverage has started, are the first.

    :param config: The pytest configuration; on a worker it carries
        ``workerinput``.
    """
    if getattr(config, "workerinput", None) is not None:
        return
    if not getattr(config.option, "numprocesses", None):
        return
    import phonometry

    for name in phonometry._PACKAGES:
        importlib.import_module(f"phonometry.{name}")


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        pinned_stack.OPTION,
        action="store_true",
        default=False,
        dest="without_pinned_stack",
        help=(
            "leave out the tests of the figure, diagram and badge tooling, "
            "which runs on the pinned figure stack only"
        ),
    )


def pytest_ignore_collect(collection_path: Path, config: pytest.Config) -> bool | None:
    """Leave a pinned-stack test module out before it is imported, when asked.

    At the dependency floors such a module can fail on import, and a module
    that fails on import is an error whatever mark it carries; see
    ``tests/pinned_stack.py``.
    """
    if not config.getoption("without_pinned_stack"):
        return None
    if collection_path.suffix != ".py" or not collection_path.name.startswith("test_"):
        return None
    if pinned_stack.declares(collection_path.read_text(encoding="utf-8")):
        return True
    return None


#: The longest id a test may have [characters]. pytest writes the id of the
#: running test into the PYTEST_CURRENT_TEST environment variable, and Windows
#: holds no variable longer than 32767 characters: a parametrized case whose id
#: is its own large input fails its setup there. The bound is far below that,
#: so such an id fails on every system.
_MAX_NODE_ID = 2000


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_setup(item: pytest.Item) -> None:
    """Fail a test whose id is longer than :data:`_MAX_NODE_ID` characters.

    It runs before pytest names the test in PYTEST_CURRENT_TEST, so Windows
    shows this message too. A setup hook rather than a collection hook:
    under pytest-xdist the workers collect, and a refusal raised there
    reaches the run as an internal error without its message.
    """
    nodeid = item.nodeid
    if len(nodeid) > _MAX_NODE_ID:
        pytest.fail(
            f"this test's id is {len(nodeid)} characters long, more than the "
            f"{_MAX_NODE_ID} allowed: Windows cannot hold it in PYTEST_CURRENT_TEST. "
            "Give the case a short id (pytest.param(..., id=...) or ids=).",
            pytrace=False,
        )


#: Where the generators of the documentation's figures live.
_SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"


@pytest.fixture
def figure_theme() -> Iterator[ModuleType]:
    """The documentation figures' theme for one test: light, English, the generator's settings.

    ``scripts/figures/theme.py`` sets the settings the generator draws with
    when it is imported and again at every ``set_theme``, and ``set_theme``
    and ``i18n.set_lang`` rebind globals of the generator's modules. Here the
    theme is imported, set light and English, inside ``rc_context``, and
    after the test the language, the theme and every setting are put back,
    whatever the test switched. Importing a test module changes no setting
    for any test (``matplotlib_guard.py`` puts them back), so a test that
    draws with the generator's settings asks for them here.
    """
    import matplotlib as mpl

    if str(_SCRIPTS) not in sys.path:
        sys.path.insert(0, str(_SCRIPTS))
    with mpl.rc_context():
        from figures import i18n, theme

        i18n.set_lang("en")
        theme.set_theme(dark=False)
        try:
            yield theme
        finally:
            i18n.set_lang("en")
            theme.set_theme(dark=False)


@pytest.fixture
def collected_cycles() -> Iterator[None]:
    """Collect the reference cycles the test leaves before it ends, and no older one.

    For a test that builds what only the garbage collector frees and what
    warns when it is freed, an animation above all (``own_cycles.py``).
    """
    with own_cycles.collecting_own_cycles():
        yield


@pytest.fixture(autouse=True)
def _close_figures() -> Iterator[None]:
    """Close every pyplot figure a test leaves open.

    A figure made through pyplot, as every ``.plot()`` makes it, stays in
    pyplot's registry until it is closed, so a worker that runs hundreds of
    plotting tests would hold every one of their figures in memory to the end
    of the session and warn past the twentieth. pyplot is looked up rather
    than imported, so a test that never plots does not pay for importing it.
    """
    yield
    pyplot = sys.modules.get("matplotlib.pyplot")
    if pyplot is not None:
        pyplot.close("all")


@pytest.fixture(autouse=True)
def _forget_scanned_trees() -> Iterator[None]:
    """Let go of the trees the guards' shared reader kept for a test.

    ``scripts/ast_scan.py`` keeps what it reads of a tree (its scopes, their
    bindings, its blocks) in caches keyed by the tree, for as long as the
    process runs, so a guard that reads the whole package would leave every
    module it parsed in the worker to the end of the session, and the next
    guard's trees beside them. A test keeps all it reads while it runs; once
    it is done, ``forget_trees`` lets the trees go. The reader is looked up
    rather than imported, so a test that never reads code does not pay for
    importing it.
    """
    yield
    ast_scan = sys.modules.get("ast_scan")
    if ast_scan is not None:
        ast_scan.forget_trees()


@pytest.fixture
def fresh_caches(monkeypatch: pytest.MonkeyPatch) -> Iterator[guard_caches.FreshCaches]:
    """Point globals of a module elsewhere for one test, with no cache of the module kept across it.

    A function a ``functools`` cache keeps answers with what it read the
    first time for as long as the process runs: a test that points
    ``generate_llms.DOCS`` at a tree of its own would read the pages of
    whatever tree an earlier test of its worker read, and leave its own to
    the next one, so its verdict would hang on the order the tests ran in.
    ``fresh_caches(module, NAME=value, ...)`` clears every cache a function
    of the module keeps (``guard_caches.forget``), then sets the names for
    the test; once the test is done the caches are cleared again, before
    ``monkeypatch`` puts the names back. Called with the module alone, it
    clears its caches on both sides of a test that replaces something else
    they read. A module that keeps what it read in a dict, set or list of
    its own, which no ``cache_clear`` reaches, is refused, naming it.
    """
    touched: list[ModuleType] = []

    def point(module: ModuleType, **values: object) -> None:
        kept = guard_caches.containers_filled_as_it_runs(module)
        if kept:
            pytest.fail(
                f"{module.__name__} keeps what it reads in {', '.join(kept)}, which "
                "fresh_caches cannot clear: give the module a function that empties "
                "them and call it here, as ast_scan.forget_trees does"
            )
        guard_caches.forget(module)
        touched.append(module)
        for name, value in values.items():
            monkeypatch.setattr(module, name, value)

    yield point
    guard_caches.forget(*touched)


# The modules whose tests dominate the wall clock (steady-state FDTD runs,
# the conformance registry, ECMA-418-2 chains, report generation). Collection
# order is dispatch order under pytest-xdist, so fronting them lets the long
# tests start while the workers still have plenty of short tests left to
# backfill with; leaving them in alphabetical collection order used to strand
# a 3-5 minute test on a lone worker at the end of the run.
_FRONTLOADED_MODULES = (
    "tests/simulation/test_fdtd_ntff.py",
    "tests/test_conformance_report.py",
    "tests/simulation/test_elastic_fdtd.py",
    "tests/aircraft/test_rotorcraft_norah2.py",
    "tests/test_generate_reports.py",
    "tests/simulation/test_elastic_fluid_solid.py",
    "tests/building/measurement/test_impact_insulation.py",
    "tests/building/measurement/test_insulation.py",
    "tests/psychoacoustics/quality/test_tonality_ecma.py",
    "tests/psychoacoustics/loudness/test_ecma.py",
    "tests/psychoacoustics/quality/test_fluctuation_strength_ecma.py",
    "tests/psychoacoustics/loudness/test_moore_glasberg_time.py",
    "tests/psychoacoustics/loudness/test_zwicker.py",
    "tests/underwater/propagation/test_numerical.py",
    "tests/filters/test_iec61260_report.py",
    "tests/room/test_impulse_response.py",
    "tests/test_golden_baseline.py",
)


def pytest_collection_modifyitems(
    config: pytest.Config, items: list[pytest.Item]
) -> None:
    """Move the known-heavy modules to the front of the dispatch order.

    The sort is stable, so relative order inside every module (and among all
    remaining modules) is untouched.
    """
    rank = {}
    for item in items:
        path = item.nodeid.split("::", 1)[0]
        if path not in rank:
            rank[path] = len(_FRONTLOADED_MODULES)
            for i, module in enumerate(_FRONTLOADED_MODULES):
                # Match on the tail so the rank survives being invoked from
                # a different rootdir (nodeids are rootdir-relative).
                if path.endswith(module) or module.endswith(path):
                    rank[path] = i
                    break
    items.sort(key=lambda item: rank[item.nodeid.split("::", 1)[0]])
    if config.getoption("without_pinned_stack"):
        # A test marked one by one, rather than through its module's
        # pytestmark, is collected and left out here.
        dropped = [i for i in items if i.get_closest_marker(pinned_stack.MARK)]
        if dropped:
            config.hook.pytest_deselected(items=dropped)
            items[:] = [i for i in items if not i.get_closest_marker(pinned_stack.MARK)]


def pytest_report_header(config: pytest.Config) -> list[str]:
    """Report which copy of every heavy oracle set this run will read.

    The suites in ``tests/oracle_data.DATASETS`` prefer a full local copy of
    reference material that cannot be committed and fall back to the small
    committed oracle under ``tests/data/``. Printing the resolution keeps a
    green run from being ambiguous about which of the two produced it.
    """
    import oracle_data

    lines = [oracle_data.resolve(d).describe() for d in oracle_data.DATASETS]
    return ["oracle data:", *[f"  {line}" for line in lines]]
