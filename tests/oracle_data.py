#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Where the heavy, non-redistributable oracle sets come from.

A few suites are validated against reference material that cannot be
committed: it is either far too large for a repository (hundreds of megabytes
of PCM that does not compress as audio) or licensed for use but not for
redistribution. Each of those suites keeps a small **committed** oracle under
``tests/data/`` (a derived measurement series, or a lossless extract of a
representative subset) and prefers the full original when it is available
locally.

Resolution order, identical for every dataset:

1. the dataset's environment variable, when it is set and points at an
   existing copy;
2. ``tests/data-local/<directory>``, gitignored, where a full local copy of
   the original set is expected to live;
3. the committed data under ``tests/data/`` - the fallback that CI always
   takes. **Its assertions never skip**: the committed oracle pins real
   published values, and each suite documents in its module docstring what the
   full set covers that the committed one cannot. Cases that exist only to
   exercise a full set, with no committed counterpart, do skip there and say
   so in the skip reason.

A few sets cannot be committed in any part: their licence forbids
redistribution, or states none. They are ``local_only``: nothing of them is
under ``tests/data/`` but a README that says where to get them, the SHA-256
of every file their tests read, and any published values transcribed as
facts. Their tests read the full set or skip, and the skip reason says where
to get it; in CI they skip by design.

``pytest_report_header`` in ``tests/conftest.py`` prints the resolution of
every dataset at the top of each run, so a green run is never ambiguous about
which oracle produced it.
"""

from __future__ import annotations

import importlib.util
import os
import pathlib
import re
import sys
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from types import ModuleType

#: Gitignored root for full local copies of the original sets.
DATA_LOCAL = pathlib.Path(__file__).parent / "data-local"

#: Versioned root for the committed derived series and extracts.
DATA = pathlib.Path(__file__).parent / "data"


@dataclass(frozen=True)
class LocalDataset:
    """A heavy oracle set kept outside the repository."""

    #: Short identifier used in the run header.
    key: str
    #: Directory name under :data:`DATA_LOCAL` holding the full copy.
    directory: str
    #: Historical environment override pointing at a copy elsewhere.
    env_var: str
    #: Paths inside ``tests/data-local/<directory>`` that must **all** exist
    #: for the copy to count as complete. A partial download - one annex of a
    #: bench, one file of a set - must not be mistaken for the full thing:
    #: the suites would then look for files that are not there instead of
    #: falling back to the committed oracle.
    markers: tuple[str, ...]
    #: One-line description of the committed fallback under ``tests/data/``.
    committed: str
    #: Markers for the environment override, when it points at a differently
    #: shaped copy (``None`` reuses :attr:`markers`).
    env_markers: tuple[str, ...] | None = None
    #: True when nothing of the set may be committed, so its tests skip
    #: without the full copy (see the module docstring).
    local_only: bool = False


@dataclass(frozen=True)
class Resolution:
    """Which copy of a :class:`LocalDataset` this run will read."""

    dataset: LocalDataset
    #: Root of the full local copy, or ``None`` when the committed data is used.
    path: pathlib.Path | None
    #: ``"env"``, ``"data-local"`` or ``"committed"``.
    origin: str

    @property
    def is_full_set(self) -> bool:
        """True when a full local copy of the original set was found."""
        return self.path is not None

    def describe(self) -> str:
        """One-line report of the resolution, for the pytest run header."""
        if self.origin == "env":
            return f"{self.dataset.key}: full set from ${self.dataset.env_var}"
        if self.origin == "data-local":
            return f"{self.dataset.key}: full set from tests/data-local/{self.dataset.directory}"
        if self.dataset.local_only:
            return (
                f"{self.dataset.key}: absent, its tests skip ({self.dataset.committed})"
            )
        return f"{self.dataset.key}: committed oracle ({self.dataset.committed})"


def _complete(root: pathlib.Path, markers: tuple[str, ...]) -> bool:
    """True when ``root`` holds every one of ``markers``."""
    return all((root / marker).exists() for marker in markers)


def resolve(dataset: LocalDataset) -> Resolution:
    """Apply the resolution order above to ``dataset``.

    A copy that is present but incomplete is treated as absent, so an
    interrupted or partial download falls back to the committed oracle
    instead of sending the suites after files that are not there.
    """
    override = os.environ.get(dataset.env_var)
    if override and _complete(
        pathlib.Path(override), dataset.env_markers or dataset.markers
    ):
        return Resolution(dataset, pathlib.Path(override), "env")
    local = DATA_LOCAL / dataset.directory
    if _complete(local, dataset.markers):
        return Resolution(dataset, local, "data-local")
    return Resolution(dataset, None, "committed")


#: The certified IEC 60268-16 STIPA verification bench (stipa.info). All five
#: annex directories are required: they are five separate downloads, and the
#: suites read from all of them.
STIPA_BENCH = LocalDataset(
    key="stipa-verification",
    directory="stipa-verification",
    env_var="STIPA_VERIFICATION_DATA",
    markers=(
        "Annex C.3.2",
        "Annex C.3.3",
        "Annex C.4.2",
        "Annex A.2.2 - weight factor test",
        "Annex A.3.1.2 - filter bank phase test",
    ),
    committed="27 of 49 bench signals, tests/data/stipa/",
)

#: The EBU loudness test set (EBU Tech 3341 / 3342 sequences). Both
#: authentic-programme files are required; the suite reads both.
EBU_LOUDNESS_SET = LocalDataset(
    key="ebu-loudness-test-set",
    directory="ebu-loudness-test-set",
    env_var="EBU_LOUDNESS_TEST_SET",
    markers=(
        "seq-3341-7_seq-3342-5-24bit.wav",
        "seq-3341-2011-8_seq-3342-6-24bit-v02.wav",
    ),
    committed="block-loudness series, tests/data/broadcast/",
)

#: File name of the NORAH2 public release archive under
#: ``tests/data-local/norah2/``.
NORAH2_ARCHIVE = "NORAH2_V2.0.74_public.zip"

#: The NORAH2 V2.0.74 public release (EASA.2020.FC.06 prototype and database).
NORAH2_RELEASE = LocalDataset(
    key="norah2",
    directory="norah2",
    env_var="NORAH2_DATA",
    markers=(NORAH2_ARCHIVE,),
    committed="44-file ARP subset, tests/data/norah2/",
    # NORAH2_DATA has always pointed at an already extracted release root.
    env_markers=("Hemispheres",),
)


def rirdata() -> ModuleType:
    """``tests/data/rir/rirdata.py``, imported once under its own name.

    The folders of ``tests/data/rir`` declare their deposits through it (see
    its docstring); it needs nothing but the standard library.
    """
    loaded = sys.modules.get("rirdata")
    if loaded is not None:
        return loaded
    path = DATA / "rir" / "rirdata.py"
    spec = importlib.util.spec_from_file_location("rirdata", path)
    if spec is None or spec.loader is None:
        msg = f"cannot import {path}"
        raise ImportError(msg)
    module = importlib.util.module_from_spec(spec)
    sys.modules["rirdata"] = module
    spec.loader.exec_module(module)
    return module


#: The collections of ``tests/data/rir``, by folder, read once.
_RIR_COLLECTIONS = rirdata().collections()


def _rir_dataset(folder: str) -> LocalDataset:
    """The measured impulse responses of ``tests/data/rir/<folder>``.

    The full deposit lives in ``tests/data-local/<directory>`` under the name
    the folder's ``make_extract.py`` or ``fetch.py`` gives it, and counts as
    complete when every file the folder's tests read is there (the files
    those scripts pin, each with its SHA-256). A folder with no
    ``make_extract.py`` commits nothing of its deposit: its tests read the
    full set or skip, and its README says where to get it.
    """
    collection = _RIR_COLLECTIONS[folder]
    name = re.sub(r"[^A-Z0-9]+", "_", folder.upper())
    committed = (
        f"extract, tests/data/rir/{folder}/"
        if collection.committed
        else f"where to get it: tests/data/rir/{folder}/README.md"
    )
    return LocalDataset(
        key=f"rir/{folder}",
        directory=collection.directory,
        env_var=f"RIR_{name}_DATA",
        markers=tuple(collection.pins()),
        committed=committed,
        local_only=not collection.committed,
    )


#: The measured room impulse responses of ``tests/data/rir``, by folder: the
#: collections committed as extracts, then those tested only locally.
RIR_STNICHOLAS = _rir_dataset("stnicholas")
RIR_DETMOLD = _rir_dataset("detmold")
RIR_ACE = _rir_dataset("ace")
RIR_BRAS = _rir_dataset("bras")
RIR_CHURCHIR = _rir_dataset("churchir")
RIR_AIR = _rir_dataset("air")
RIR_OPENAIR = _rir_dataset("openair")
RIR_PORI = _rir_dataset("pori-concert-hall")
RIR_PORI_EXTRA = _rir_dataset("pori-concert-hall-extra")
RIR_BBC_MAIDA_VALE = _rir_dataset("bbc-maida-vale")
RIR_C4DM = _rir_dataset("c4dm-isophonics")
RIR_3D_MARCO = _rir_dataset("3d-marco-st-pauls")
RIR_ELY = _rir_dataset("ely-lady-chapel")
RIR_MIT = _rir_dataset("mit-ir-survey")
RIR_OPENAIR_LOCAL = _rir_dataset("openair-local")
RIR_AIJ = _rir_dataset("aij")

#: The collections of ``tests/data/rir`` whose committed extract is rebuilt
#: from the full set, and those nothing of which is committed.
RIR_COMMITTED: tuple[LocalDataset, ...] = (
    RIR_STNICHOLAS,
    RIR_DETMOLD,
    RIR_ACE,
    RIR_BRAS,
    RIR_CHURCHIR,
    RIR_AIR,
    RIR_OPENAIR,
)
RIR_LOCAL_ONLY: tuple[LocalDataset, ...] = (
    RIR_PORI,
    RIR_PORI_EXTRA,
    RIR_BBC_MAIDA_VALE,
    RIR_C4DM,
    RIR_3D_MARCO,
    RIR_ELY,
    RIR_MIT,
    RIR_OPENAIR_LOCAL,
    RIR_AIJ,
)

#: Every dataset reported in the pytest run header.
DATASETS: tuple[LocalDataset, ...] = (
    STIPA_BENCH,
    EBU_LOUDNESS_SET,
    NORAH2_RELEASE,
    *RIR_COMMITTED,
    *RIR_LOCAL_ONLY,
)
