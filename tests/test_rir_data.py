#  Copyright (c) 2026. Jose Manuel Requena Plens
"""The measured impulse responses of ``tests/data/rir`` keep their rules.

``tests/data/rir`` holds recordings other people published, under their
licences, and the published values of collections that may not be committed
at all (its README says which and why). This module holds what keeps that
legitimate and small: the manifest is the tree, file by file; ``tests/data``
stays under its size budget; every folder's README gives the provenance, the
terms, the exact ``tests/data-local`` directory and the SHA-256 of every
file its tests read; every committed folder carries its attribution and its
licence; no licence outside the allowed ones is committed, and a licence
that forbids adaptations, or binds them to its own terms, is committed as
whole files only; every committed copy has the SHA-256 pinned for its
deposit file, so that none is altered in place; and a folder that may not be
committed holds no audio.

Whether a committed folder is still what its deposit rebuilds, byte for
byte, is checked where the deposit is at hand, and skipped, saying where to
get it, where it is not.
"""

from __future__ import annotations

import json
import re
from pathlib import PurePosixPath

import oracle_data
import pytest
import rir_records

RIRDATA = oracle_data.rirdata()
COLLECTIONS = RIRDATA.collections()
COMMITTED = sorted(folder for folder, c in COLLECTIONS.items() if c.committed)
LOCAL_ONLY = sorted(folder for folder, c in COLLECTIONS.items() if not c.committed)

#: ``tests/data`` as a whole, and any one file in it, in bytes
#: (``tests/data/README.md``).
BUDGET_DATASET = 50_000_000
BUDGET_FILE = 8_000_000

#: The sections every README of ``tests/data/rir`` has, in this order: the
#: four of ``tests/data/README.md`` and where to get the full set.
SECTIONS = (
    "## What this folder contains",
    "## Source and authorship",
    "## Purpose and scope of use",
    "## Getting the full set",
    "## Removal policy",
)

#: What a folder that may not be committed holds, at most.
LOCAL_ONLY_FILES = {"README.md", "fetch.py", "expected.json"}

#: The suffixes of recordings, which no local-only folder may hold.
AUDIO = {".wav", ".flac", ".sofa", ".mat", ".npz", ".npy", ".zip", ".aif", ".aiff"}


def _readme(folder: str) -> str:
    return (rir_records.RIR / folder / "README.md").read_text(encoding="utf-8")


def _prose(text: str) -> str:
    """The README as one line, without emphasis, for phrases that wrap."""
    return re.sub(r"\s+", " ", text.replace("**", ""))


@pytest.mark.whole_tree
def test_the_manifest_is_the_tree() -> None:
    """``MANIFEST.json`` lists every file, with its kind, licence and digest."""
    committed = json.loads(RIRDATA.MANIFEST.read_text(encoding="utf-8"))
    assert committed == RIRDATA.manifest_rows(), (
        "run `python -I tests/data/rir/rirdata.py manifest`"
    )
    assert not [row["file"] for row in committed if row["kind"] == "unknown"]


def test_every_dataset_stays_within_its_budget() -> None:
    """Each dataset of ``tests/data`` under 50,000,000 bytes, no file over 8,000,000."""
    sizes = {
        path.relative_to(oracle_data.DATA).as_posix(): path.stat().st_size
        for path in oracle_data.DATA.rglob("*")
        if path.is_file() and "__pycache__" not in path.parts
    }
    per_dataset: dict[str, int] = {}
    for name, size in sizes.items():
        if "/" in name:
            dataset = name.split("/", 1)[0]
            per_dataset[dataset] = per_dataset.get(dataset, 0) + size
    assert {
        name: size for name, size in per_dataset.items() if size >= BUDGET_DATASET
    } == {}
    assert {name: size for name, size in sizes.items() if size > BUDGET_FILE} == {}


def test_every_collection_is_a_dataset_of_the_run_header() -> None:
    """Each folder resolves through ``tests/oracle_data.py``, by its folder."""
    keys = {dataset.key for dataset in oracle_data.DATASETS}
    assert {f"rir/{folder}" for folder in COLLECTIONS} <= keys
    for dataset in oracle_data.RIR_LOCAL_ONLY:
        assert dataset.local_only
    assert {d.key for d in oracle_data.RIR_LOCAL_ONLY} == {
        f"rir/{f}" for f in LOCAL_ONLY
    }
    assert {d.key for d in oracle_data.RIR_COMMITTED} == {f"rir/{f}" for f in COMMITTED}


def test_the_index_names_every_collection() -> None:
    """``tests/data/rir/README.md`` lists every folder, and has its sections."""
    index = (rir_records.RIR / "README.md").read_text(encoding="utf-8")
    assert [index.index(section) for section in SECTIONS] == sorted(
        index.index(section) for section in SECTIONS
    )
    for folder in [*COLLECTIONS, "derived"]:
        assert f"`{folder}/`" in index, folder


@pytest.mark.parametrize("folder", sorted(COLLECTIONS))
def test_every_readme_says_where_to_get_the_full_set(folder: str) -> None:
    """The sections, the directory, the fetch command and every pinned file."""
    collection = COLLECTIONS[folder]
    readme = _readme(folder)
    positions = [readme.find(section) for section in SECTIONS]
    assert -1 not in positions, folder
    assert positions == sorted(positions), folder
    assert f"`tests/data-local/{collection.directory}/`" in readme
    assert f"python -I tests/data/rir/{folder}/fetch.py" in _prose(readme)
    for path, digest in collection.pins().items():
        assert f"| `{path}` | `{digest}` |" in readme, path
    assert "MIT licence does not cover" in _prose(readme)


@pytest.mark.parametrize("folder", COMMITTED)
def test_every_committed_folder_carries_its_attribution_and_licence(
    folder: str,
) -> None:
    """An ``Attribution:`` string, a licence file and the rebuild command."""
    collection = COLLECTIONS[folder]
    readme = _readme(folder)
    assert re.search(r'^Attribution: \*\*"[^*]+"\*\*', readme, re.MULTILINE), folder
    assert list((rir_records.RIR / folder).glob("LICENSE*")), folder
    assert (rir_records.RIR / folder / "make_extract.py").is_file()
    assert f"tests/data/rir/{folder}/make_extract.py" in _prose(readme)
    assert collection.licence in RIRDATA.LICENCES


@pytest.mark.parametrize("folder", LOCAL_ONLY)
def test_a_folder_that_may_not_be_committed_holds_no_recording(folder: str) -> None:
    """Its README, its ``fetch.py`` and at most its published values."""
    collection = COLLECTIONS[folder]
    files = {
        path.relative_to(rir_records.RIR / folder).as_posix()
        for path in (rir_records.RIR / folder).rglob("*")
        if path.is_file() and "__pycache__" not in path.parts
    }
    assert files <= LOCAL_ONLY_FILES, files
    assert collection.recordings == ()
    assert collection.licence in RIRDATA.LOCAL_LICENCES
    assert collection.pins(), folder


def test_no_recording_is_committed_under_a_licence_outside_the_allowed() -> None:
    """Allowed licences only, none noncommercial; copies only where bound."""
    rows = json.loads(RIRDATA.MANIFEST.read_text(encoding="utf-8"))
    allowed = {*RIRDATA.LICENCES, RIRDATA.FACTS}
    for row in rows:
        assert row["licence"] in allowed, row["file"]
        assert "NC" not in str(row["licence"]), row["file"]
        folder = str(row["file"]).split("/", 1)[0]
        if folder in LOCAL_ONLY:
            assert row["kind"] in {"readme", "script", "transcribed"}, row["file"]
            assert PurePosixPath(str(row["file"])).suffix.lower() not in AUDIO
        if row["kind"] in {"copy", "extract"}:
            bound = row["licence"] in RIRDATA.COPY_ONLY or row.get("tier") == "B"
            assert not (bound and row["kind"] == "extract"), row["file"]


def test_every_copy_is_its_deposit_file_byte_for_byte() -> None:
    """A committed copy has the SHA-256 pinned for the deposit's file.

    The manifest takes ``sha256`` from the bytes on disk and ``source_sha256``
    from the pin in the folder's ``make_extract.py``, so a copy altered in
    place, under a licence that forbids adaptations or not, differs from its
    pin even where the deposit is not at hand.
    """
    rows = json.loads(RIRDATA.MANIFEST.read_text(encoding="utf-8"))
    copies = [row for row in rows if row["kind"] == "copy"]
    assert copies
    assert [
        row["file"] for row in copies if row["sha256"] != row["source_sha256"]
    ] == []


@pytest.mark.parametrize("dataset", oracle_data.RIR_COMMITTED, ids=lambda d: d.key)
def test_a_committed_folder_is_what_its_deposit_rebuilds(
    dataset: oracle_data.LocalDataset,
) -> None:
    """Byte for byte, where the full deposit is at hand."""
    resolution = oracle_data.resolve(dataset)
    if resolution.path is None:
        pytest.skip(rir_records.skip_reason(dataset))
    collection = COLLECTIONS[dataset.key.removeprefix("rir/")]
    files = RIRDATA.build(collection, resolution.path)
    folder = rir_records.RIR / collection.folder
    differ = sorted(
        name
        for name, blob in files.items()
        if not (folder / name).is_file() or (folder / name).read_bytes() != blob
    )
    assert differ == []
