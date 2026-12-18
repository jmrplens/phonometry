#  Copyright (c) 2026. Jose Manuel Requena Plens
"""The measured impulse responses of ``tests/data/rir``, read and measured.

``tests/data/rir`` holds recordings other people published (see its README).
Those with values their authors published are true oracles, and their tests
compare with those values; the others carry a hazard of real measurements
(a plateau of noise, a fade, a late onset, a constant offset, a short record)
and no published value, and the suite freezes what the library measures on
them in ``tests/data/rir/snapshots.json``, so that a change of the library
that moves them is seen and has to be argued.

This module reads the files and says what is frozen of each: :data:`RECORDS`
maps the name of each regression record to the measurement it freezes, and
:func:`measure` runs it. ``tests/data/rir/make_snapshots.py`` writes the
snapshots from it, and ``tests/room/test_rir_snapshots.py`` compares a run
with them at :data:`TOLERANCES`. The snapshots carry the version of the
library and a digest of ``phonometry.room`` they were written with, as a
record of where they come from; the README of ``tests/data/rir`` gives the
rule for writing them again.
"""

from __future__ import annotations

import hashlib
import math
import pathlib
import re
import warnings
from typing import TYPE_CHECKING

import numpy as np
import oracle_data
import pytest

import phonometry
from phonometry import io as pio
from phonometry import room

if TYPE_CHECKING:
    from collections.abc import Callable

    from numpy.typing import NDArray

#: ``tests/data/rir``.
RIR = oracle_data.DATA / "rir"
#: The frozen measurements.
SNAPSHOTS = RIR / "snapshots.json"

#: The third-octave range every room measurement here reads.
LIMITS = (100.0, 5000.0)

#: The nominal centres of the eighteen third-octave bands of :data:`LIMITS`.
BANDS = (
    100, 125, 160, 200, 250, 315, 400, 500, 630, 800,
    1000, 1250, 1600, 2000, 2500, 3150, 4000, 5000,
)  # fmt: skip

#: The just noticeable differences of ISO 3382-1:2009, Table A.1, by the
#: name :class:`phonometry.room.RoomAcousticsResult` gives the quantity:
#: ``("rel", x)`` a fraction of the published value, ``("abs", x)`` a
#: difference in the quantity's unit (dB, a fraction, or seconds for Ts).
#: Table A.1 gives no JND for T20 or T30; ISO 3382-2:2008, 4.3.4 and Annex A
#: hold a reverberation time to 5 % in one-third-octave bands (2.5 % in
#: octave bands), which is the figure used for them. Nor does it give one for
#: C50, which borrows the 1 dB of C80.
JND: dict[str, tuple[str, float]] = {
    "edt": ("rel", 0.05),
    "t20": ("rel", 0.05),
    "t30": ("rel", 0.05),
    "c80": ("abs", 1.0),
    "c50": ("abs", 1.0),
    "d50": ("abs", 0.05),
    "ts": ("abs", 0.010),
    "energy_fraction": ("abs", 0.05),
}


def jnds(name: str, measured: object, published: object) -> NDArray[np.float64]:
    """How far ``measured`` lies from ``published``, in JNDs of :data:`JND`.

    Signed (positive where the library reads more); NaN where either is NaN.
    """
    kind, step = JND[name]
    lib = np.asarray(measured, dtype=np.float64)
    ref = np.asarray(published, dtype=np.float64)
    if kind == "rel":
        return (lib / ref - 1.0) / step
    return (lib - ref) / step


def room_measured(
    ir: NDArray[np.float64], fs: float, *, onset_time_s: float | None = None
) -> tuple[room.RoomAcousticsResult, list[str]]:
    """The room parameters of ``ir`` per third octave over :data:`LIMITS`.

    With the keys (:func:`warning_key`) of the warnings the call raised,
    which every caller asserts: a record that starts to raise one is a
    change to look at.
    """
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        result = room.room_parameters(
            ir, fs, limits=LIMITS, fraction=3, onset_time_s=onset_time_s
        )
    return result, sorted({warning_key(item.message) for item in caught})


#: The room quantities frozen, as :class:`phonometry.room.RoomAcousticsResult`
#: names them, then the validity masks.
ROOM_QUANTITIES = (
    "edt",
    "t20",
    "t30",
    "c50",
    "c80",
    "d50",
    "ts",
    "curvature",
    "nonlinearity_t20",
    "nonlinearity_t30",
)
ROOM_MASKS = ("edt_valid", "t20_valid", "t30_valid")

#: How far a run may move from a snapshot, by quantity: ``("rel", x)`` a
#: relative change, ``("abs", x)`` an absolute one in the quantity's unit.
#: Measured on six of these records (Terry's warehouse, Creswell Crags, the
#: far St. Nicholas receiver, ACE 403a, a BRAS loudspeaker response and a
#: Detmold stage response), four trials each with a multiplicative noise of
#: 1e-6 and 1e-7 on the input: the decay times moved by 1.3e-6 relative at
#: most, the clarities by 2.4e-5 dB, D50 by 9e-7 and Ts by 3.3e-7 s, and no
#: validity and no NaN changed. The libm and BLAS of the three systems CI runs
#: on differ by about 1e-15, so the tolerances leave a margin of some hundred
#: times over a perturbation 1e9 times larger than that.
TOLERANCES: dict[str, tuple[str, float]] = {
    "edt": ("rel", 1e-4),
    "t20": ("rel", 1e-4),
    "t30": ("rel", 1e-4),
    "c50": ("abs", 1e-3),
    "c80": ("abs", 1e-3),
    "d50": ("abs", 1e-4),
    "ts": ("abs", 1e-5),
    "curvature": ("abs", 1e-3),
    "nonlinearity_t20": ("abs", 1e-3),
    "nonlinearity_t30": ("abs", 1e-3),
    "energy_fraction": ("abs", 1e-4),
    "levels": ("abs", 1e-3),
    "strength": ("abs", 1e-3),
    "coefficient": ("abs", 1e-4),
}


def read(relative: str) -> tuple[NDArray[np.float64], float]:
    """The samples (channels first) and the sample rate of a committed file."""
    signal = pio.read(RIR / relative)
    return np.asarray(signal, dtype=np.float64), float(signal.fs)


def skip_reason(dataset: oracle_data.LocalDataset) -> str:
    """Why a test of ``dataset``'s full set skips, and where to get the set."""
    folder = dataset.key.removeprefix("rir/")
    return (
        f"the full {folder} set is not in tests/data-local/{dataset.directory}/: "
        f"fetch it with `python -I tests/data/rir/{folder}/fetch.py` "
        f"(tests/data/rir/{folder}/README.md says where it comes from)"
    )


def read_local(
    dataset: oracle_data.LocalDataset, path: str
) -> tuple[NDArray[np.float64], float]:
    """The samples and sample rate of ``path`` in ``dataset``'s full local set.

    The file must be the one its folder's ``fetch.py`` pins: another version
    of a deposit fails the test that reads it instead of testing other data.
    """
    resolution = oracle_data.resolve(dataset)
    if resolution.path is None:
        pytest.skip(skip_reason(dataset))
    folder = dataset.key.removeprefix("rir/")
    pinned = oracle_data.rirdata().collections()[folder].pins()[path]
    target = resolution.path / path
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    assert digest == pinned, f"{target} is not the file {folder}/fetch.py pins"
    signal = pio.read(target)
    return np.asarray(signal, dtype=np.float64), float(signal.fs)


#: Where the hazards of a record are written, measured by :func:`hazards`.
DERIVED = RIR / "derived"


def hazards(ir: NDArray[np.float64], fs: float) -> dict[str, float]:
    """The hazards of a real record the suite's surrogates reproduce.

    Our own measurements of the samples, none of them the authors': the
    onset (the first sample within 20 dB of the maximum of the squared
    response), how long after it the maximum comes, and the last tenth of
    the record, its mean in standard deviations (a constant offset) and its
    level below the maximum.
    """
    energy = ir**2
    peak = int(np.argmax(energy))
    onset = int(np.argmax(energy >= energy[peak] * 1e-2))
    tail = ir[-(ir.size // 10) :]
    return {
        "fs": float(fs),
        "frames": int(ir.size),
        "onset_s": round(onset / fs, 6),
        "peak_after_onset_s": round((peak - onset) / fs, 6),
        "tail_mean_sigma": round(float(tail.mean() / tail.std()), 3),
        "tail_level_db": round(
            float(10.0 * np.log10(np.mean(tail**2) / energy[peak])), 2
        ),
    }


def _values(array: object) -> list[float | None]:
    """An array as JSON values, NaN as ``None``."""
    return [
        None if not math.isfinite(value) else float(value)
        for value in np.asarray(array, dtype=np.float64).ravel().tolist()
    ]


_NUMBER = re.compile(r"[-+]?\d+(?:\.\d+)?(?:e[-+]?\d+)?")


def warning_key(message: Warning) -> str:
    """A key of a warning that a change of its figures does not move.

    The class of the warning and its first clause, every number in it read as
    ``#``: the warning a record raises is frozen, its exact wording is not.
    """
    first = re.split(r"[,;:(]", str(message), maxsplit=1)[0].strip()
    return f"{type(message).__name__}: {_NUMBER.sub('#', first)}"


def _caught(
    call: Callable[[], dict[str, object]],
) -> dict[str, object]:
    """Run ``call``, adding the sorted set of warning keys it raised."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        found = call()
    found["warnings"] = sorted({warning_key(item.message) for item in caught})
    return found


def room_snapshot(relative: str, channel: int = 0) -> Callable[[], dict[str, object]]:
    """The room parameters of one channel of a file, per third octave."""

    def run() -> dict[str, object]:
        samples, fs = read(relative)
        ir = samples if samples.ndim == 1 else samples[channel]
        result = room.room_parameters(ir, fs, limits=LIMITS, fraction=3)
        found: dict[str, object] = {"frequencies": _values(result.frequencies)}
        for name in ROOM_QUANTITIES:
            found[name] = _values(getattr(result, name))
        for name in ROOM_MASKS:
            found[name] = [bool(flag) for flag in getattr(result, name)]
        return found

    return lambda: _caught(run)


def lateral_snapshot(
    omni: str, lateral: str, *, omni_gain: float = 1.0, lateral_channel: int = 0
) -> Callable[[], dict[str, object]]:
    """JLF, JLFC and LJ (reference level 0 dB) per third octave.

    ``omni_gain`` scales the omnidirectional channel (``sqrt(2)`` for the W
    channel of FuMa B-format, recorded 3 dB down).
    """

    def run() -> dict[str, object]:
        p, fs = read(omni)
        q, _ = read(lateral)
        p = omni_gain * (p if p.ndim == 1 else p[0])
        q = q if q.ndim == 1 else q[lateral_channel]
        found: dict[str, object] = {}
        for weighting in ("squared", "cosine"):
            result = room.early_lateral_energy_fraction(
                p, q, fs, weighting=weighting, limits=LIMITS, fraction=3
            )
            found["frequencies"] = _values(result.frequencies)
            found[f"energy_fraction_{weighting}"] = _values(result.energy_fraction)
        late = room.late_lateral_sound_level(
            p, q, fs=fs, reference_level=np.zeros(18), limits=LIMITS, fraction=3
        )
        found["levels"] = _values(late.levels)
        return found

    return lambda: _caught(run)


def strength_snapshot(relative: str) -> Callable[[], dict[str, object]]:
    """The sound strength against a reference level of 0 dB, per third octave."""

    def run() -> dict[str, object]:
        samples, fs = read(relative)
        result = room.sound_strength(
            samples, fs=fs, reference_level=np.zeros(18), limits=LIMITS, fraction=3
        )
        return {
            "frequencies": _values(result.frequencies),
            "strength": _values(result.strength),
        }

    return lambda: _caught(run)


#: The early, late and whole windows of ISO 3382-1:2009, A.4.2.2.
IACC_WINDOWS = {"early": (0.0, 0.08), "late": (0.08, None), "all": (0.0, None)}


def iacc_snapshot(relative: str) -> Callable[[], dict[str, object]]:
    """IACC over the early, late and whole windows, per third octave."""

    def run() -> dict[str, object]:
        samples, fs = read(relative)
        found: dict[str, object] = {}
        for name, window in IACC_WINDOWS.items():
            result = room.interaural_cross_correlation(
                samples[0], samples[1], fs, window=window, limits=LIMITS, fraction=3
            )
            found["frequencies"] = _values(result.frequencies)
            found[f"coefficient_{name}"] = _values(result.coefficient)
        return found

    return lambda: _caught(run)


_CR1 = "bras/CR1_RIR_DoorAngle{}_LS1_MP4_Genelec8020c_LSorientation-{}.wav"

#: The regression records, by name, and the measurement each one freezes.
RECORDS: dict[str, Callable[[], dict[str, object]]] = {
    "churchir/SL_MC_OMNI_1": room_snapshot("churchir/SL_MC_OMNI_1.wav"),
    "air/stairway MLS": room_snapshot("air/air_stairway_1_1_1_90_mls.wav"),
    "air/stairway sweep": room_snapshot("air/air_stairway_1_1_1_90_logsweep.wav"),
    "openair/theatre41 C02 W": room_snapshot("openair/theatre41/C02_W.wav"),
    "detmold/S2R10 omni strength": strength_snapshot("detmold/S2R10_omni.wav"),
    "detmold/S2R10 lateral": lateral_snapshot(
        "detmold/S2R10_omni.wav", "detmold/S2R10_fig8.wav"
    ),
    "detmold/S2R10 dummy head": iacc_snapshot("detmold/S2R10_dummyhead.wav"),
    "stnicholas/S3-Do_R7 lateral": lateral_snapshot(
        "stnicholas/S3-Do_R7_WY.wav",
        "stnicholas/S3-Do_R7_WY.wav",
        omni_gain=math.sqrt(2.0),
        lateral_channel=1,
    ),
}

#: The regression records whose room parameters are not frozen yet, and why:
#: two changes under review move them (how a record that does not decay to
#: its noise is read, and the energy of a windowed record), and the README's
#: rule has the pull request that moves a record write its snapshot. Until
#: then their hazards are pinned (``tests/room/test_rir_hazards.py``), and so
#: are the defects they show.
AWAITING: dict[str, str] = {
    _CR1.format(3, "02"): "curvature, nonlinearity and validity move",
    _CR1.format(1, "04"): "EDT at 125 Hz and the nonlinearity move",
    "openair/terrys-factory-warehouse/terrys_warehouse_omni.wav": (
        "C50, C80 and D50 at 100 Hz move, and the curvature"
    ),
    "openair/creswell-crags/6_r_pinholemouth_s_pinholepath.wav": (
        "the curvature moves"
    ),
    "openair/pl001/PL001F2_W.wav": "the curvature moves",
    "detmold/S2R10_omni.wav": "the curvature and nonlinearity at 1.6 kHz move",
}


def measure(name: str) -> dict[str, object]:
    """What :data:`RECORDS` freezes of the record ``name``, measured now."""
    return RECORDS[name]()


def room_digest(root: pathlib.Path | None = None) -> str:
    """A SHA-256 over the source files of ``phonometry.room``, path and bytes."""
    base = root or pathlib.Path(room.__file__).resolve().parent
    digest = hashlib.sha256()
    for path in sorted(base.rglob("*.py"), key=lambda path: path.as_posix()):
        digest.update(path.relative_to(base).as_posix().encode("utf-8") + b"\0")
        digest.update(path.read_bytes() + b"\0")
    return digest.hexdigest()


def provenance() -> dict[str, str]:
    """The library a run measures with: its version and the digest of its room code."""
    return {"version": phonometry.__version__, "room_sha256": room_digest()}


def tolerance(key: str) -> tuple[str, float]:
    """The tolerance of a frozen array, by the quantity its key names."""
    for name, value in TOLERANCES.items():
        if key == name or key.startswith(f"{name}_"):
            return value
    msg = f"no tolerance for {key!r}"
    raise KeyError(msg)


def differences(frozen: dict[str, object], measured: dict[str, object]) -> list[str]:
    """How ``measured`` departs from ``frozen``, one line per departure."""
    lines: list[str] = []
    for key in sorted(set(frozen) | set(measured)):
        old, new = frozen.get(key), measured.get(key)
        if key == "frequencies" or key == "warnings" or key.endswith("_valid"):
            if old != new:
                lines.append(f"{key}: {old} -> {new}")
            continue
        if (
            not isinstance(old, list)
            or not isinstance(new, list)
            or len(old) != len(new)
        ):
            lines.append(f"{key}: {old} -> {new}")
            continue
        kind, bound = tolerance(key)
        for band, (a, b) in enumerate(zip(old, new, strict=True)):
            if a is None or b is None:
                if a is not b:
                    lines.append(f"{key}[{band}]: {a} -> {b}")
                continue
            moved = abs(b - a) / abs(a) if kind == "rel" and a else abs(b - a)
            if moved > bound:
                lines.append(
                    f"{key}[{band}]: {a} -> {b} ({kind} {moved:.3g} > {bound})"
                )
    return lines
