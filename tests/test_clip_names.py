#  Copyright (c) 2026. Jose Manuel Requena Plens
"""The names the site serves the locked clips under.

``scripts/clip_names.py`` records, for each ``.webm`` at the commit
``assets.lock`` pins, the first 16 hex digits of its git blob id, and the
site names each clip after it, so no key of the clip host is ever written
twice. These build a throwaway assets repository and hold the record to
``git hash-object`` of the same bytes, the check to every way the record can
drift from the commit, and the committed record to the committed lock.
"""

from __future__ import annotations

import json
import pathlib
import sys

import child_process
import pytest

_ROOT = pathlib.Path(__file__).resolve().parent.parent
_SCRIPTS = str(_ROOT / "scripts")
if _SCRIPTS not in sys.path:
    sys.path.insert(0, _SCRIPTS)

import clip_names

#: The bytes of the clip the site test (site/src/lib/clip-name.test.mjs)
#: hashes too, so both sides are held to one git blob id.
FIXTURE = b"phonometry clip fixture\n\x00\x01\x02"
#: Its blob id, which that test expects of blobId() as well.
FIXTURE_BLOB = "1b7abcd0087443f60e45db7d54b493faa54a5803"


def _git(cwd: pathlib.Path, *args: str) -> str:
    return child_process.run(
        ["git", "-C", str(cwd), *args],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=120,
    ).stdout.strip()


@pytest.fixture
def assets(tmp_path: pathlib.Path) -> tuple[pathlib.Path, str]:
    """An assets repository with two clips, a poster, a GIF and a nested clip."""
    work = tmp_path / "phonometry-assets"
    work.mkdir()
    _git(work, "init", "-q", "-b", "main")
    _git(work, "config", "user.email", "t@example.invalid")
    _git(work, "config", "user.name", "t")
    images = work / "images"
    (images / "old").mkdir(parents=True)
    (images / "anim_one.webm").write_bytes(FIXTURE)
    (images / "anim_one_es.webm").write_bytes(b"es")
    (images / "anim_one_poster.webp").write_bytes(b"poster")
    (images / "anim_one.gif").write_bytes(b"gif")
    (images / "old" / "anim_gone.webm").write_bytes(b"nested")
    _git(work, "add", "-A")
    _git(work, "commit", "-q", "-m", "seed")
    return work, _git(work, "rev-parse", "HEAD")


def test_each_clip_is_named_by_its_git_blob_id(
    assets: tuple[pathlib.Path, str],
) -> None:
    work, commit = assets
    names = clip_names.locked_names(work, commit)
    assert list(names) == ["anim_one.webm", "anim_one_es.webm"], "WebM only, top level"
    loose = work.parent / "fixture.bin"
    loose.write_bytes(FIXTURE)
    blob = _git(work, "hash-object", str(loose))
    assert blob == FIXTURE_BLOB
    assert names["anim_one.webm"] == blob[:16]
    assert len(set(names.values())) == 2


def test_the_written_record_passes_its_check(
    assets: tuple[pathlib.Path, str], tmp_path: pathlib.Path
) -> None:
    work, commit = assets
    path = tmp_path / "clip-names.json"
    assert clip_names.write(work, commit, path) == 2
    held = json.loads(path.read_text(encoding="utf-8"))
    assert held["commit"] == commit
    assert set(held) == {"about", "commit", "clips"}
    assert clip_names.problems(work, commit, path) == []


@pytest.mark.parametrize(
    ("edit", "expected"),
    [
        (lambda r: r["clips"].update({"anim_one.webm": "0" * 16}), "says 0000"),
        (lambda r: r["clips"].pop("anim_one_es.webm"), "missing from"),
        (lambda r: r["clips"].update({"anim_new.webm": "1" * 16}), "not at the locked"),
        (lambda r: r.update({"commit": "f" * 40}), "records commit"),
    ],
    ids=["a different hash", "a missing clip", "an extra clip", "another commit"],
)
def test_the_check_names_every_difference(
    assets: tuple[pathlib.Path, str],
    tmp_path: pathlib.Path,
    edit: object,
    expected: str,
) -> None:
    work, commit = assets
    path = tmp_path / "clip-names.json"
    clip_names.write(work, commit, path)
    record = json.loads(path.read_text(encoding="utf-8"))
    edit(record)  # type: ignore[operator]
    path.write_text(json.dumps(record), encoding="utf-8")
    found = clip_names.problems(work, commit, path)
    assert len(found) == 1
    assert expected in found[0]


def test_a_render_after_the_lock_is_seen(
    assets: tuple[pathlib.Path, str], tmp_path: pathlib.Path
) -> None:
    """A clip re-rendered on the assets main after the lock changes its name."""
    work, commit = assets
    path = tmp_path / "clip-names.json"
    clip_names.write(work, commit, path)
    (work / "images" / "anim_one.webm").write_bytes(b"re-rendered")
    _git(work, "commit", "-q", "-am", "render")
    later = _git(work, "rev-parse", "HEAD")
    assert clip_names.problems(work, commit, path) == []
    found = clip_names.problems(work, later, path)
    assert any(line.startswith("anim_one.webm: ") for line in found)


def test_a_missing_record_and_a_missing_commit_are_named(
    assets: tuple[pathlib.Path, str],
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    work, commit = assets
    path = tmp_path / "clip-names.json"
    assert clip_names.problems(work, commit, path) == [
        "clip-names.json is missing: run `make clip-names` and commit it"
    ]
    monkeypatch.setattr(clip_names, "MANIFEST", path)
    code = clip_names.main(["--checkout", str(work), "--commit", "e" * 40])
    assert code == 1
    assert "fetch it there first" in capsys.readouterr().out


def test_the_committed_record_is_of_the_committed_lock() -> None:
    """A lock changed without ``make clip-names`` fails here, with no checkout."""
    held = json.loads(clip_names.MANIFEST.read_text(encoding="utf-8"))
    lock = (_ROOT / "assets.lock").read_text(encoding="utf-8").strip()
    assert held["commit"] == lock
    assert held["about"] == clip_names.ABOUT
    assert held["clips"], "the site serves clips"
    assert all(
        name.endswith(".webm") and len(value) == clip_names.HASH_DIGITS
        for name, value in held["clips"].items()
    )
    assert clip_names.render(held) == clip_names.MANIFEST.read_text(encoding="utf-8")
