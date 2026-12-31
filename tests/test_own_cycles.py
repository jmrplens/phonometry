#  Copyright (c) 2026. Jose Manuel Requena Plens
"""A test's own cycles are collected when it ends, and no older object is read.

The scan at the end holds the rest of the suite to it: a test that asks for a
collection of its own runs under the ``collected_cycles`` fixture.
"""

from __future__ import annotations

import ast
import gc
import weakref
from pathlib import Path
from typing import TYPE_CHECKING

import own_cycles
import pytest

if TYPE_CHECKING:
    from collections.abc import Iterator

_TESTS = Path(__file__).resolve().parent

#: The modules that may collect outside the fixture, each with its reason.
_MAY_COLLECT: dict[str, str] = {
    "tests/own_cycles.py": "it sets the older objects aside itself before it collects",
    "tests/test_own_cycles.py": "it checks which objects a collection reads",
}


class _Node:
    """An object that holds itself, so only the garbage collector frees it."""

    def __init__(self) -> None:
        self.itself = self


@pytest.fixture(autouse=True)
def _no_collection_of_its_own() -> Iterator[None]:
    """Only the collections these tests ask for run, and the collector is put back."""
    collecting = gc.isenabled()
    gc.disable()
    yield
    if collecting:
        gc.enable()


def _dropped_cycle() -> weakref.ref[_Node]:
    """A cycle nothing holds any more."""
    return weakref.ref(_Node())


def test_a_cycle_made_inside_is_collected_and_an_older_one_is_not_read() -> None:
    older = _dropped_cycle()
    with own_cycles.collecting_own_cycles():
        made_inside = _dropped_cycle()
        assert made_inside() is not None
    assert made_inside() is None
    # Garbage as well, so a collection that had read it would have freed it.
    assert older() is not None
    gc.collect()
    assert older() is None


def test_a_collection_asked_for_inside_reads_what_was_made_inside() -> None:
    older = _dropped_cycle()
    with own_cycles.collecting_own_cycles():
        made_inside = _dropped_cycle()
        gc.collect()
        assert made_inside() is None
        assert older() is not None


def test_the_older_objects_go_back_to_the_collector_when_the_block_raises() -> None:
    older = _dropped_cycle()
    refusal = "the test failed"
    with pytest.raises(RuntimeError, match=refusal), own_cycles.collecting_own_cycles():
        raise RuntimeError(refusal)
    assert gc.get_freeze_count() == 0
    gc.collect()
    assert older() is None


def test_the_fixture_sets_the_older_objects_aside_while_the_test_runs(
    request: pytest.FixtureRequest,
) -> None:
    older = _dropped_cycle()
    request.getfixturevalue("collected_cycles")
    gc.collect()
    assert older() is not None


def _collections(tree: ast.AST) -> list[ast.Call]:
    """The calls of ``gc.collect`` in *tree*, under any name it is imported as."""
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names |= {
                f"{alias.asname or alias.name}.collect"
                for alias in node.names
                if alias.name == "gc"
            }
        elif isinstance(node, ast.ImportFrom) and node.module == "gc":
            names |= {
                alias.asname or alias.name
                for alias in node.names
                if alias.name == "collect"
            }
    return [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and ast.unparse(node.func) in names
    ]


def _is_fixture(node: ast.AST) -> bool:
    """Whether *node* defines a pytest fixture."""
    if not isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
        return False
    decorators = (ast.unparse(item).split("(")[0] for item in node.decorator_list)
    return any(name.split(".")[-1] == "fixture" for name in decorators)


def _asks_for_collected_cycles(tree: ast.Module) -> bool:
    """Whether the ``pytestmark`` of a module puts every test of it under the fixture."""
    return any(
        isinstance(call, ast.Call)
        and ast.unparse(call.func) == "pytest.mark.usefixtures"
        and any(ast.unparse(name) == "'collected_cycles'" for name in call.args)
        for statement in tree.body
        if isinstance(statement, ast.Assign)
        and ast.unparse(statement.targets[0]) == "pytestmark"
        for call in ast.walk(statement.value)
    )


def _whole_heap_collections(source: str) -> list[int]:
    """The lines of *source* whose collection may read the worker's whole heap.

    One in a fixture always may, since nothing says that the older objects
    are set aside when it runs, and so does one that runs as the module is
    imported, before any fixture. One in another function does unless the
    module asks for ``collected_cycles``.
    """
    tree = ast.parse(source)
    calls = _collections(tree)
    if _asks_for_collected_cycles(tree):
        functions = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
        ]
        covered = {
            id(child)
            for node in functions
            if not _is_fixture(node)
            for statement in node.body
            for child in ast.walk(statement)
        } - {
            id(child)
            for node in functions
            if _is_fixture(node)
            for child in ast.walk(node)
        }
        calls = [call for call in calls if id(call) not in covered]
    return sorted(call.lineno for call in calls)


_MARK = "pytestmark = pytest.mark.usefixtures('collected_cycles')\n"
_FIXTURE = "@pytest.fixture(autouse=True)\ndef _tidy():\n    yield\n    gc.collect()\n"
_TEST = "def test_it():\n    gc.collect()\n"


@pytest.mark.parametrize(
    ("source", "lines"),
    [
        ("import gc\n" + _FIXTURE, [5]),
        ("import gc\n" + _TEST, [3]),
        ("import gc as g\ng.collect()\n", [2]),
        ("from gc import collect as tidy\ntidy()\n", [2]),
        # The mark covers what the tests of the module ask for, not a fixture.
        ("import gc\n" + _MARK + _TEST, []),
        ("import gc\n" + _MARK + _FIXTURE, [6]),
        # Nor what runs as the module is imported, a default value included.
        ("import gc\n" + _MARK + "gc.collect()\n", [3]),
        ("import gc\n" + _MARK + "def f(n=gc.collect()):\n    gc.collect()\n", [3]),
        # A mark that asks for another fixture sets nothing aside.
        ("import gc\npytestmark = pytest.mark.usefixtures('other')\n" + _TEST, [4]),
        # Another object's collect is no collection of garbage.
        ("import gc\nitems.collect()\ngc.freeze()\n", []),
    ],
)
def test_a_collection_of_the_whole_heap_is_found(source: str, lines: list[int]) -> None:
    assert _whole_heap_collections(source) == lines


@pytest.mark.whole_tree
def test_no_test_collects_the_whole_heap_of_its_worker() -> None:
    """A plain ``gc.collect()`` took minutes of a run once a worker had run the guards."""
    lines = {
        path.relative_to(_TESTS.parent).as_posix(): _whole_heap_collections(
            path.read_text(encoding="utf-8")
        )
        for path in sorted(_TESTS.rglob("*.py"))
    }
    stale = [name for name in _MAY_COLLECT if not lines.get(name)]
    assert not stale, f"exempted, and nothing left there to exempt: {stale}"
    found = [
        f"{name}:{line}"
        for name, at in lines.items()
        if name not in _MAY_COLLECT
        for line in at
    ]
    assert not found, (
        "a gc.collect() that reads every object the worker holds: put the module "
        "under the collected_cycles fixture (tests/own_cycles.py), which also "
        "collects as each test ends:\n" + "\n".join(found)
    )
