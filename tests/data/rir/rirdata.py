#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Rebuild, check and fetch the measured impulse responses of ``tests/data/rir``.

Every folder here holds recordings other people published, committed so that
the suite can hold the library's room acoustics to them in CI. Each folder has
a ``make_extract.py`` that rebuilds its committed files from a local copy of
the full deposit under ``tests/data-local/<directory>/``, and a ``fetch.py``
that downloads that copy and checks it. Both declare their data and call this
module, which needs nothing but the standard library: run them with
``python -I`` from the repository root, so that nothing beside the deposits'
files is ever imported, and the deposits are only ever read as bytes.

A folder whose deposit may not be committed in any part has no
``make_extract.py``: its ``fetch.py`` declares the collection, with the files
its tests read and their SHA-256, and the folder holds that script, its
README and at most the published values, transcribed as facts. ``derived/``
holds our own measurements of such a deposit.

What a rebuild does, recording by recording:

1. checks the SHA-256 of the source file against the digest pinned in the
   folder's ``make_extract.py``, so a different download is refused instead of
   used;
2. copies it byte for byte (``copy``), or takes channels out of its ``data``
   chunk at the byte level (``extract``), whole or their first samples, as
   many as the folder's ``make_extract.py`` says: no sample is decoded,
   rescaled or rounded, so an extract of a float or 24-bit record is
   bit-exact, written in a minimal ``fmt `` (+ ``fact``) + ``data`` RIFF;
3. writes the folder's transcribed tables (``expected.json``), each value
   with the sheet and cell, or the file and column, it was read from;
4. rewrites ``MANIFEST.json``, one row per file under ``tests/data/rir``.

A licence that forbids adapted material (CC BY-ND) or binds it to its own
terms (CC BY-SA) allows only byte copies, and the rebuild refuses an extract
under one. ``--check`` rebuilds in memory and compares byte for byte with
what is committed.
"""

from __future__ import annotations

import argparse
import functools
import hashlib
import importlib.util
import json
import pathlib
import shutil
import struct
import sys
import tarfile
import urllib.parse
import urllib.request
import zipfile
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import TYPE_CHECKING
from xml.etree import ElementTree as ET

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Mapping, Sequence
    from types import ModuleType

#: ``tests/data/rir``.
HERE = pathlib.Path(__file__).resolve().parent
#: ``tests/data``.
DATA = HERE.parent
#: ``tests/data-local``, gitignored, where the full deposits live.
DATA_LOCAL = DATA.parent / "data-local"
#: The manifest of every file under :data:`HERE`.
MANIFEST = HERE / "MANIFEST.json"

#: The licences, by the identifier the manifest uses.
LICENCES = {
    "CC-BY-4.0": "Creative Commons Attribution 4.0 International",
    "CC-BY-SA-4.0": "Creative Commons Attribution-ShareAlike 4.0 International",
    "CC-BY-4.0/CC-BY-ND-4.0": (
        "Creative Commons Attribution 4.0 International (Zenodo record) and "
        "Attribution-NoDerivatives 4.0 International (the authors' page)"
    ),
    "MIT": "MIT License",
}

#: The terms of the deposits nothing of which is committed, the reason each
#: folder's README gives at length.
LOCAL_LICENCES = {
    "CC-BY-NC-3.0": "Creative Commons Attribution-NonCommercial 3.0 Unported",
    "CC-BY-NC-SA-4.0": (
        "Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International"
    ),
    "CC-BY-3.0 (unconfirmed)": (
        "Creative Commons Attribution 3.0 on the record, with a noncommercial "
        "condition stated elsewhere and not resolved"
    ),
    "LicenseRef-Pori-noncommercial": (
        "free for noncommercial use with citation, copyright TKK, Akukon and the authors"
    ),
    "LicenseRef-none-stated": "no licence stated: all rights reserved",
    "LicenseRef-OpenAIR-not-redistributed": (
        "OpenAIR spaces whose licence was noncommercial, is in doubt or is not stated"
    ),
    "LicenseRef-AIJ-all-rights-reserved": (
        "copyright Architectural Institute of Japan, all rights reserved"
    ),
}

#: The licences under which only byte-identical copies are committed.
COPY_ONLY = frozenset({"CC-BY-SA-4.0", "CC-BY-4.0/CC-BY-ND-4.0"})

#: The licence the manifest gives values transcribed from a source no file of
#: which may be committed: facts, each with the page or cell it was read from.
FACTS = "facts"


@dataclass(frozen=True)
class Recording:
    """One committed recording and the deposit file it comes from.

    :param file: path of the committed file inside the collection's folder.
    :param source: path of the deposit's file inside ``tests/data-local/<directory>``.
    :param source_sha256: the SHA-256 of that file, as downloaded.
    :param kind: ``"copy"`` (byte-identical) or ``"extract"`` (channels).
    :param licence: one of :data:`LICENCES`.
    :param channels: the channels an extract keeps, counted from 0.
    :param frames: the samples of each channel an extract keeps, from the
        first; ``None`` keeps all of them.
    :param tier: the OpenAIR tier of the space: ``"A"`` (CC BY 4.0 since its
        first capture) or ``"B"`` (relicensed to CC BY 4.0 from CC BY-SA 3.0,
        committed as whole copies only).
    """

    file: str
    source: str
    source_sha256: str
    kind: str
    licence: str
    channels: tuple[int, ...] | None = None
    frames: int | None = None
    tier: str | None = None


@dataclass(frozen=True)
class Download:
    """One file the publisher serves, and what is taken from it.

    :param url: where the publisher serves it.
    :param members: the files to take from it, each the end of a path inside
        the archive (``""`` for a file that is no archive) mapped to its path
        inside ``tests/data-local/<directory>``.
    :param inner: the end of the path of an archive inside the archive, for a
        publisher that nests one; ``None`` where none is read.
    :param inner_members: the files to take from that inner archive, mapped
        as ``members`` are.
    """

    url: str
    members: Mapping[str, str]
    inner: str | None = None
    inner_members: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class Collection:
    """A folder of ``tests/data/rir`` and the deposit it is rebuilt from.

    :param folder: the folder under ``tests/data/rir``.
    :param directory: the folder under ``tests/data-local`` holding the deposit.
    :param licence: the licence of the deposit, one of :data:`LICENCES`.
    :param recordings: the committed recordings.
    :param tables: the other deposit files read (tables, licence files), each
        path inside the deposit mapped to its SHA-256.
    :param written: the files the folder writes from the deposit, each name
        inside the folder mapped to the function that writes its bytes from
        the deposit's root.
    :param committed: ``False`` for a deposit whose licence lets nothing of
        it be committed: its folder holds a README, its ``fetch.py`` and at
        most values transcribed as facts, and its tests read the full set
        from ``tests/data-local/<directory>`` or skip.
    """

    folder: str
    directory: str
    licence: str
    recordings: tuple[Recording, ...]
    tables: Mapping[str, str] = field(default_factory=dict)
    written: Mapping[str, Callable[[pathlib.Path], bytes]] = field(default_factory=dict)
    committed: bool = True

    def pins(self) -> dict[str, str]:
        """Every deposit file the rebuild reads, mapped to its SHA-256."""
        pinned = {rec.source: rec.source_sha256 for rec in self.recordings}
        pinned.update(self.tables)
        return dict(sorted(pinned.items()))


def sha256(data: bytes) -> str:
    """The SHA-256 of ``data``, in hexadecimal."""
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: pathlib.Path) -> str:
    """The SHA-256 of the file at ``path``, read in blocks."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


# ------------------------------------------------------------------ RIFF/WAVE
def riff_chunks(blob: bytes) -> dict[bytes, bytes]:
    """The chunks of a RIFF/WAVE file, first of each kind, by identifier."""
    if blob[:4] != b"RIFF" or blob[8:12] != b"WAVE":
        msg = "not a RIFF/WAVE file"
        raise ValueError(msg)
    chunks: dict[bytes, bytes] = {}
    position = 12
    while position + 8 <= len(blob):
        identifier = blob[position : position + 4]
        (size,) = struct.unpack("<I", blob[position + 4 : position + 8])
        chunks.setdefault(identifier, blob[position + 8 : position + 8 + size])
        position += 8 + size + (size & 1)
    return chunks


def extract_channels(
    blob: bytes, keep: Sequence[int], first: int | None = None
) -> bytes:
    """Channels of a PCM or IEEE float WAV, bit-exact, in a minimal RIFF.

    Whole, or their ``first`` samples; a record that holds fewer is refused.
    """
    chunks = riff_chunks(blob)
    fmt = chunks[b"fmt "]
    tag, channels, rate, _, align, bits = struct.unpack("<HHIIHH", fmt[:16])
    if tag == 0xFFFE:  # WAVE_FORMAT_EXTENSIBLE: the sub-format GUID opens with it
        (tag,) = struct.unpack("<H", fmt[24:26])
    if tag not in {1, 3}:
        msg = f"format tag {tag} is neither PCM nor IEEE float"
        raise ValueError(msg)
    if any(not 0 <= channel < channels for channel in keep):
        msg = f"channels {list(keep)} outside the {channels} of the file"
        raise ValueError(msg)
    width = align // channels
    data = memoryview(chunks[b"data"])
    frames = len(data) // align
    if first is not None:
        if not 0 < first <= frames:
            msg = f"{first} samples asked of a file of {frames}"
            raise ValueError(msg)
        frames = first
    out = bytearray(frames * width * len(keep))
    for frame in range(frames):  # byte slicing: nothing is decoded
        base = frame * align
        for slot, channel in enumerate(keep):
            start = (frame * len(keep) + slot) * width
            out[start : start + width] = data[
                base + channel * width : base + (channel + 1) * width
            ]
    new_align = width * len(keep)
    head = struct.pack(
        "<HHIIHH", tag, len(keep), rate, rate * new_align, new_align, bits
    )
    parts = [b"fmt " + struct.pack("<I", len(head)) + head]
    if tag == 3:  # an IEEE float file carries cbSize and a fact chunk
        head = struct.pack(
            "<HHIIHHH", tag, len(keep), rate, rate * new_align, new_align, bits, 0
        )
        parts = [
            b"fmt " + struct.pack("<I", len(head)) + head,
            b"fact" + struct.pack("<II", 4, frames),
        ]
    pad = b"\0" if len(out) & 1 else b""
    parts.append(b"data" + struct.pack("<I", len(out)) + bytes(out) + pad)
    body = b"WAVE" + b"".join(parts)
    return b"RIFF" + struct.pack("<I", len(body)) + body


# ------------------------------------------------------------------ xlsx
_SHEET = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
_RELATION = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_PACKAGE = "http://schemas.openxmlformats.org/package/2006/relationships"


def xlsx_sheet(path: pathlib.Path, name: str) -> dict[str, str | float]:
    """The cells of one sheet of a workbook, by reference, strings resolved.

    Read with :mod:`zipfile` and :mod:`xml.etree`, so no spreadsheet package
    is needed; a cell with no value is left out.
    """
    with zipfile.ZipFile(path) as book:
        strings: list[str] = []
        if "xl/sharedStrings.xml" in book.namelist():
            shared = ET.fromstring(book.read("xl/sharedStrings.xml"))
            strings = [
                "".join(text.text or "" for text in item.iter(f"{{{_SHEET}}}t"))
                for item in shared.findall(f"{{{_SHEET}}}si")
            ]
        workbook = ET.fromstring(book.read("xl/workbook.xml"))
        relations = ET.fromstring(book.read("xl/_rels/workbook.xml.rels"))
        sheets = workbook.find(f"{{{_SHEET}}}sheets")
        if sheets is None:
            msg = f"{path.name}: the workbook lists no sheet"
            raise ValueError(msg)
        rid = next(
            sheet.get(f"{{{_RELATION}}}id")
            for sheet in sheets
            if sheet.get("name") == name
        )
        target = next(
            str(rel.get("Target"))
            for rel in relations.iter(f"{{{_PACKAGE}}}Relationship")
            if rel.get("Id") == rid
        )
        member = "xl/" + target.lstrip("/").removeprefix("xl/")
        sheet = ET.fromstring(book.read(member))
    cells: dict[str, str | float] = {}
    for cell in sheet.iter(f"{{{_SHEET}}}c"):
        value = cell.find(f"{{{_SHEET}}}v")
        if value is None or value.text is None:
            continue
        kind = cell.get("t")
        reference = str(cell.get("r"))
        if kind == "s":
            cells[reference] = strings[int(value.text)]
        elif kind == "str":
            cells[reference] = value.text
        else:
            cells[reference] = float(value.text)
    return cells


def dumps(value: object) -> bytes:
    """The JSON the folders commit: sorted nowhere, indented by one, UTF-8."""
    return (json.dumps(value, indent=1, ensure_ascii=False) + "\n").encode("utf-8")


# ------------------------------------------------------------------ rebuild
def build(collection: Collection, source: pathlib.Path) -> dict[str, bytes]:
    """The committed files of ``collection``, rebuilt from the deposit at ``source``.

    Keyed by path inside the collection's folder. Refuses a source whose
    SHA-256 is not the pinned one, and an extract under a copy-only licence.
    """
    files: dict[str, bytes] = {}
    for path, pinned in collection.tables.items():
        found = sha256_file(source / path)
        if found != pinned:
            msg = f"{path}: SHA-256 {found} is not the pinned {pinned}"
            raise SystemExit(msg)
    for rec in collection.recordings:
        blob = (source / rec.source).read_bytes()
        found = sha256(blob)
        if found != rec.source_sha256:
            msg = f"{rec.source}: SHA-256 {found} is not the pinned {rec.source_sha256}"
            raise SystemExit(msg)
        if rec.kind == "copy":
            files[rec.file] = blob
        elif rec.licence in COPY_ONLY or rec.tier == "B":
            msg = f"{rec.file}: {rec.licence} (tier {rec.tier}) allows byte copies only"
            raise SystemExit(msg)
        else:
            files[rec.file] = extract_channels(blob, rec.channels or (), rec.frames)
    for name, writer in collection.written.items():
        files[name] = writer(source)
    return files


def default_source(collection: Collection) -> pathlib.Path:
    """``tests/data-local/<directory>`` of ``collection``."""
    return DATA_LOCAL / collection.directory


def main_extract(collection: Collection, argv: Sequence[str] | None = None) -> int:
    """The command line of a folder's ``make_extract.py``."""
    parser = argparse.ArgumentParser(
        description=f"Rebuild tests/data/rir/{collection.folder} from its deposit."
    )
    parser.add_argument(
        "source",
        nargs="?",
        type=pathlib.Path,
        default=default_source(collection),
        help="root of the full deposit (default: tests/data-local/%(default)s)",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="rebuild in memory and compare with the committed files",
    )
    args = parser.parse_args(argv)
    files = build(collection, args.source)
    folder = HERE / collection.folder
    if args.check:
        differ = sorted(
            name
            for name, blob in files.items()
            if not (folder / name).is_file() or (folder / name).read_bytes() != blob
        )
        if differ:
            print("differs from the deposit:", ", ".join(differ))
            return 1
        print(f"{collection.folder}: {len(files)} files identical to the deposit")
        return 0
    for name, blob in files.items():
        target = folder / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(blob)
    write_manifest()
    total = sum(len(blob) for blob in files.values())
    print(f"{collection.folder}: {len(files)} files, {total} bytes")
    return 0


# ------------------------------------------------------------------ fetch
def _take(archive: pathlib.Path, wanted: Mapping[str, str], root: pathlib.Path) -> None:
    """Write the members of ``archive`` that ``wanted`` names to ``root``.

    Nothing is extracted by the archive's own names: each member is matched by
    the end of its path and written to the path ``wanted`` gives it, so a
    member named ``../x`` or an absolute path cannot reach outside ``root``.
    """

    def match(name: str) -> str | None:
        name = name.replace("\\", "/")
        for tail in wanted:
            if name == tail or name.endswith("/" + tail):
                return tail
        return None

    found: set[str] = set()
    if zipfile.is_zipfile(archive):
        with zipfile.ZipFile(archive) as book:
            for info in book.infolist():
                tail = match(info.filename)
                if tail is None or info.is_dir() or "__MACOSX" in info.filename:
                    continue
                target = root / wanted[tail]
                target.parent.mkdir(parents=True, exist_ok=True)
                with book.open(info) as member, target.open("wb") as out:
                    shutil.copyfileobj(member, out)
                found.add(tail)
    else:
        with tarfile.open(archive, "r:*") as ball:
            for info in ball:
                tail = match(info.name)
                if tail is None or not info.isfile():
                    continue
                member = ball.extractfile(info)
                if member is None:
                    continue
                target = root / wanted[tail]
                target.parent.mkdir(parents=True, exist_ok=True)
                with member, target.open("wb") as out:
                    shutil.copyfileobj(member, out)
                found.add(tail)
    missing = sorted(set(wanted) - found)
    if missing:
        msg = f"{archive.name} holds no {', '.join(missing)}"
        raise SystemExit(msg)


def _download(url: str, target: pathlib.Path) -> None:
    """Stream ``url`` to ``target``, through a partial file."""
    if urllib.parse.urlsplit(url).scheme not in {"http", "https"}:
        msg = f"{url} is not an http or https address"
        raise SystemExit(msg)
    partial = target.with_suffix(target.suffix + ".part")
    request = urllib.request.Request(
        url, headers={"User-Agent": "phonometry-test-data-fetch"}
    )
    print(f"downloading {url}")
    with urllib.request.urlopen(request) as response, partial.open("wb") as out:
        shutil.copyfileobj(response, out, 1 << 20)
    partial.replace(target)


def verify(collection: Collection, root: pathlib.Path) -> list[str]:
    """The deposit files under ``root`` that are missing or not as pinned."""
    bad = []
    for path, pinned in collection.pins().items():
        target = root / path
        if not target.is_file():
            bad.append(f"{path}: missing")
        elif sha256_file(target) != pinned:
            bad.append(f"{path}: SHA-256 is not the pinned {pinned}")
    return bad


def main_fetch(
    collection: Collection,
    downloads: Sequence[Download],
    argv: Sequence[str] | None = None,
) -> int:
    """The command line of a folder's ``fetch.py``."""
    parser = argparse.ArgumentParser(
        description=(
            f"Download the files tests/data/rir/{collection.folder} is built from "
            f"into tests/data-local/{collection.directory}/ and check their SHA-256."
        )
    )
    parser.add_argument(
        "--dest",
        type=pathlib.Path,
        default=default_source(collection),
        help="where to put the deposit (default: %(default)s)",
    )
    parser.add_argument(
        "--verify",
        action="store_true",
        help="only check the files already there; download nothing",
    )
    parser.add_argument(
        "--keep-archives",
        action="store_true",
        help="keep the downloaded archives in <dest>/.downloads/",
    )
    args = parser.parse_args(argv)
    root: pathlib.Path = args.dest
    if not args.verify:
        cache = root / ".downloads"
        for item in downloads:
            if all(
                (root / path).is_file()
                and path in collection.pins()
                and sha256_file(root / path) == collection.pins()[path]
                for path in [*item.members.values(), *item.inner_members.values()]
            ):
                continue
            cache.mkdir(parents=True, exist_ok=True)
            name = item.url.rstrip("/").split("/")[-1]
            if name in {"content", "download"}:
                name = item.url.rstrip("/").split("/")[-2]
            archive = cache / name
            if not archive.is_file():
                _download(item.url, archive)
            if "" in item.members:
                target = root / item.members[""]
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(archive, target)
            else:
                _take(archive, item.members, root)
            if item.inner is not None:
                nested = cache / pathlib.PurePosixPath(item.inner).name
                _take(archive, {item.inner: nested.relative_to(root).as_posix()}, root)
                _take(nested, item.inner_members, root)
                if not args.keep_archives:
                    nested.unlink()
            if not args.keep_archives:
                archive.unlink()
        if not args.keep_archives and cache.is_dir() and not any(cache.iterdir()):
            cache.rmdir()
    bad = verify(collection, root)
    for line in bad:
        print(line)
    if bad:
        return 1
    print(f"{collection.directory}: {len(collection.pins())} files as pinned")
    return 0


# ------------------------------------------------------------------ manifest
def _load(path: pathlib.Path, name: str) -> ModuleType:
    """The module at ``path``, imported under ``name``."""
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        msg = f"cannot import {path}"
        raise ImportError(msg)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@functools.cache
def collections() -> Mapping[str, Collection]:
    """Every collection of :data:`HERE`, by folder.

    Read from the folder's ``make_extract.py``, or, for a collection nothing
    of which is committed, from its ``fetch.py``, once per process: the
    scripts only declare data, and the mapping is read-only.
    """
    found: dict[str, Collection] = {}
    for folder in sorted(path for path in HERE.iterdir() if path.is_dir()):
        extract, fetch = folder / "make_extract.py", folder / "fetch.py"
        if extract.is_file():
            module = _load(extract, f"_rir_make_extract_{folder.name}")
        elif fetch.is_file():
            module = _load(fetch, f"_rir_fetch_{folder.name}")
        else:
            continue
        collection: Collection = module.COLLECTION
        found[collection.folder] = collection
    return MappingProxyType(found)


def _files() -> Iterator[pathlib.Path]:
    """Every file under :data:`HERE` but the manifest and Python caches.

    The order is that of the POSIX path, byte for byte: a Windows path
    compares without case, which would put ``README.md`` elsewhere.
    """
    for path in sorted(HERE.rglob("*"), key=lambda path: path.as_posix()):
        if path.is_file() and path != MANIFEST and "__pycache__" not in path.parts:
            yield path


def manifest_rows() -> list[dict[str, object]]:
    """The rows :data:`MANIFEST` holds, one per file, read from the tree."""
    known = collections()
    rows: list[dict[str, object]] = []
    for path in _files():
        relative = path.relative_to(HERE).as_posix()
        folder, _, inner = relative.partition("/")
        collection = known.get(folder)
        recording = (
            next((rec for rec in collection.recordings if rec.file == inner), None)
            if collection
            else None
        )
        row: dict[str, object] = {"file": relative}
        if recording is not None and collection is not None:
            row.update(
                kind=recording.kind,
                licence=recording.licence,
                source=f"tests/data-local/{collection.directory}/{recording.source}",
                source_sha256=recording.source_sha256,
                channels=list(recording.channels) if recording.channels else None,
            )
            if recording.tier is not None:
                row["tier"] = recording.tier
        elif (
            path.suffix == ".json"
            and collection is not None
            and inner in collection.written
        ):
            row.update(kind="transcribed", licence=collection.licence)
        elif (
            path.suffix == ".json"
            and collection is not None
            and not collection.committed
        ):
            row.update(kind="transcribed", licence=FACTS)
        elif path.parent.name == "LICENSES":
            row.update(kind="licence-text", licence=path.stem)
        elif path.name.startswith("LICENSE") and collection is not None:
            row.update(kind="licence-text", licence=collection.licence)
        elif path.name == "README.md":
            row.update(kind="readme", licence="MIT")
        elif path.suffix == ".py":
            row.update(kind="script", licence="MIT")
        elif path.name == "snapshots.json":
            row.update(kind="snapshot", licence="MIT")
        elif folder == "derived":
            row.update(kind="derived", licence="MIT")
        else:
            row.update(kind="unknown", licence=None)
        row.update(bytes=path.stat().st_size, sha256=sha256_file(path))
        rows.append(row)
    return rows


def write_manifest() -> None:
    """Rewrite :data:`MANIFEST` from the tree as it stands."""
    MANIFEST.write_bytes(dumps(manifest_rows()))


if __name__ == "__main__":
    if sys.argv[1:] != ["manifest"]:
        usage = f"usage: python -I {sys.argv[0]} manifest"
        raise SystemExit(usage)
    write_manifest()
    print(f"{MANIFEST.relative_to(DATA.parent.parent)}: {len(manifest_rows())} rows")
