#!/usr/bin/env python3
#  Copyright (c) 2026. Jose Manuel Requena Plens
"""The names the site serves the locked clips under, and their check.

The site serves every clip from a bucket whose keys nothing ever overwrites,
so each clip is named after its bytes: ``anim_x.<hash>.webm``, the hash being
the first 16 hex digits of the clip's git blob id. A key is then written once,
by the deploy that first publishes those bytes, and a clip re-rendered for a
pull request that has not merged lands under a new key instead of over the
one the live site plays.

``site/src/data/clip-names.json`` records that hash for every published
``.webm`` of ``images/`` at the commit ``assets.lock`` pins, and is committed
beside the lock. The site reads it to name the clips in its pages, its
Markdown copies and its llms files without a checkout of the clips, so
``make llms``, ``astro dev`` and the tests need none; the build stages each
clip under that name, and refuses one whose bytes are not the ones recorded.

The names come from ``git ls-tree`` of the commit, which reads trees only:
the blobless, depth-1 fetch docs.yml makes is enough to check it.

Usage::

    python scripts/clip_names.py            # write it from the checkout at the lock
    python scripts/clip_names.py --check    # exit 1 naming each difference

``--checkout`` and ``--commit`` default to the clips checkout
(:mod:`assets_dir`) and the commit in ``assets.lock``. ``publish_assets.py``
writes the file in the same step as the lock; ``make clip-names`` writes it
after a lock edited by hand.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import subprocess
import sys
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Mapping

_SCRIPTS = pathlib.Path(__file__).resolve().parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

import assets_dir

#: The committed record of the names.
MANIFEST = _SCRIPTS.parent / "site" / "src" / "data" / "clip-names.json"

#: How many hex digits of the blob id a name carries: 64 bits, so two
#: different clips of one stem never share a name by accident.
HASH_DIGITS = 16

#: What the file says it is, for a reader who opens it.
ABOUT = (
    "The hash each published clip is served under, anim_x.<hash>.webm: the "
    "first 16 hex digits of its git blob id in jmrplens/phonometry-assets at "
    "commit, which equals assets.lock. Written by scripts/clip_names.py "
    "(publish_assets.py, or make clip-names after a lock edited by hand) and "
    "checked against the locked commit by docs.yml; never edited by hand."
)

#: How long one git command may take [s]: far past what ls-tree takes.
_GIT_S = 120.0


def locked_names(checkout: pathlib.Path, commit: str) -> dict[str, str]:
    """Each ``.webm`` directly under ``images/`` at *commit*, with its hash.

    :raises subprocess.CalledProcessError: when *checkout* lacks *commit*.
    """
    listing = subprocess.run(
        ["git", "-C", str(checkout), "ls-tree", "-z", commit, "--", "images/"],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=_GIT_S,
    ).stdout
    names: dict[str, str] = {}
    for entry in listing.split("\0"):
        if not entry:
            continue
        meta, path = entry.split("\t", 1)
        _mode, kind, blob = meta.split()
        name = path.removeprefix("images/")
        if kind == "blob" and name.endswith(".webm") and "/" not in name:
            names[name] = blob[:HASH_DIGITS]
    return dict(sorted(names.items()))


def manifest(checkout: pathlib.Path, commit: str) -> dict[str, object]:
    """The record of *commit*'s clips, as the file holds it."""
    return {"about": ABOUT, "commit": commit, "clips": locked_names(checkout, commit)}


def render(record: Mapping[str, object]) -> str:
    """The file's text: two-space JSON, one clip a line, a final newline."""
    return json.dumps(record, indent=2, ensure_ascii=False) + "\n"


def write(checkout: pathlib.Path, commit: str, path: pathlib.Path | None = None) -> int:
    """Write the record of *commit*'s clips to *path*; return how many it names.

    *path* defaults to :data:`MANIFEST`, read when called.
    """
    path = path or MANIFEST
    clips = locked_names(checkout, commit)
    record = {"about": ABOUT, "commit": commit, "clips": clips}
    path.write_text(render(record), encoding="utf-8", newline="\n")
    return len(clips)


def problems(
    checkout: pathlib.Path, commit: str, path: pathlib.Path | None = None
) -> list[str]:
    """What is wrong with the file at *path* (:data:`MANIFEST`) for *commit*, one line each."""
    path = path or MANIFEST
    if not path.exists():
        return [f"{path.name} is missing: run `make clip-names` and commit it"]
    try:
        held = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        return [f"{path.name} is not JSON: {error}"]
    found: list[str] = []
    if held.get("commit") != commit:
        found.append(
            f"{path.name} records commit {held.get('commit')!r}, the lock {commit!r}"
        )
    clips = held.get("clips") if isinstance(held.get("clips"), dict) else {}
    expected = locked_names(checkout, commit)
    found.extend(
        f"{name}: at the locked commit, missing from {path.name}"
        for name in sorted(expected.keys() - clips.keys())
    )
    found.extend(
        f"{name}: in {path.name}, not at the locked commit"
        for name in sorted(clips.keys() - expected.keys())
    )
    found.extend(
        f"{name}: {path.name} says {clips[name]}, the locked commit {expected[name]}"
        for name in sorted(expected.keys() & clips.keys())
        if clips[name] != expected[name]
    )
    if not found and render(held) != path.read_text(encoding="utf-8"):
        found.append(f"{path.name} is not as clip_names.py writes it")
    return found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "--check", action="store_true", help="compare instead of writing"
    )
    parser.add_argument(
        "--checkout",
        type=pathlib.Path,
        help="the phonometry-assets checkout (default: the clips checkout)",
    )
    parser.add_argument(
        "--commit", help="the assets commit (default: the one in assets.lock)"
    )
    arguments = parser.parse_args(argv)
    checkout = arguments.checkout or assets_dir.checkout_root(assets_dir.clips_dir())
    commit = arguments.commit or assets_dir.locked_commit()
    try:
        if arguments.check:
            found = problems(checkout, commit)
            for line in found:
                print(f"::error::{line}")
            if found:
                print(
                    f"{MANIFEST.name} does not match {assets_dir.REPOSITORY}@{commit[:12]}: "
                    "run `make clip-names` and commit it"
                )
                return 1
            print(
                f"{MANIFEST.name} names every clip of {assets_dir.REPOSITORY}@{commit[:12]}"
            )
            return 0
        count = write(checkout, commit)
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
        detail = (
            error.stderr.strip()
            if isinstance(error, subprocess.CalledProcessError) and error.stderr
            else error
        )
        print(
            f"::error::{checkout} cannot list {commit[:12]} ({detail}); "
            f"fetch it there first: git -C {checkout} fetch origin {commit}"
        )
        return 1
    print(
        f"wrote {MANIFEST.name}: {count} clips of {assets_dir.REPOSITORY}@{commit[:12]}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
