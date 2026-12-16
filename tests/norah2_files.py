#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Readers of the NORAH2 public release, for the tests and the conformance rows.

The NORAH2 V2.0.74 public release (EASA.2020.FC.06) writes its hemispheres
(``.hem``), its triangulation lookup (``.int``) and, per ARP verification case,
the input flight path (``.inp``), the per-step history at one microphone
(``.his``) and the per-microphone metrics (``.onl``) in the NORAH/HELENA text
formats. The readers here take a release folder either on disk or inside the
committed extract ``tests/data/norah2/norah2_arp_extract.zip``, so
``tests/aircraft/test_rotorcraft_norah2.py`` and the rotorcraft rows of the
conformance report read the same files the same way.
"""

from __future__ import annotations

import contextlib
import pathlib
import re
import zipfile
from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol, TypedDict

import numpy as np

from phonometry.aircraft.rotorcraft_noise import (
    FlightConditionInterpolation,
    RotorcraftEventResult,
    RotorcraftGround,
    RotorcraftHemisphere,
    RotorcraftTrackState,
    rotorcraft_event_level,
)

if TYPE_CHECKING:
    from numpy.typing import NDArray

#: The committed verification subset of the public release.
COMMITTED_EXTRACT = (
    pathlib.Path(__file__).parent / "data" / "norah2" / "norah2_arp_extract.zip"
)
#: The top folder of the release, inside either archive.
RELEASE_FOLDER = "NORAH2_V2.0.74_public"

#: Members of the release the committed extract holds: the R22 hemisphere set
#: and the ARP single-event cases the oracle suite reads.
PREFIXES = (
    f"{RELEASE_FOLDER}/Hemispheres/R22_",
    f"{RELEASE_FOLDER}/ARP/Case2/SE/R22_H1_DEP_STD1_NE",
    f"{RELEASE_FOLDER}/ARP/Case2/SE/R22_H1_APP_STD1_NE",
    f"{RELEASE_FOLDER}/ARP/Case2/SE/A600_H1_APP_STD1_NE",
    f"{RELEASE_FOLDER}/ARP/Case2/SE/A600_APP_RT1",
    f"{RELEASE_FOLDER}/ARP/Case3/SE/CH7_H1_APP_STD1_NE",
    f"{RELEASE_FOLDER}/ARP/Case3/SE/A600_H1_APP_STD2_NE",
    f"{RELEASE_FOLDER}/ARP/Case4/SE/R22_H1_APP_STD2_NE",
    f"{RELEASE_FOLDER}/ARP/Case4/SE/R22_DEP_RT2",
)

#: The thirteen first-microphone metrics every ``.his`` header carries.
_HIS_KEYS = (
    "XMICM",
    "YMICM",
    "ZMIC",
    "HMIC",
    "SIGMA",
    "LAE",
    "LAMAX",
    "PNLTM",
    "EPNL",
    "SELA",
    "T1pnlt",
    "T2pnlt",
    "I10db",
)


class ReleaseFile(Protocol):
    """A file or folder of the release, on disk or inside a zip archive."""

    @property
    def name(self) -> str:
        """The last component of the path."""
        ...

    def read_bytes(self) -> bytes:
        """The content of the file."""
        ...

    def __truediv__(self, child: str, /) -> ReleaseFile:
        """The child *child* of this folder."""
        ...


class HemisphereSet(TypedDict):
    """A hemisphere database with its flight conditions and triangulation."""

    hemispheres: list[RotorcraftHemisphere]
    airspeeds: NDArray[np.float64]
    path_angles_deg: NDArray[np.float64]
    triangles: NDArray[np.intp]


class FlightPath(TypedDict):
    """The constants and the time-dependent table of an ``.inp`` file."""

    heli: str
    times: NDArray[np.float64]
    positions: NDArray[np.float64]
    speed: NDArray[np.float64]
    vang: NDArray[np.float64]
    heading: NDArray[np.float64]
    roll: NDArray[np.float64]
    ddb: NDArray[np.float64]


def committed_release() -> ReleaseFile:
    """The release folder inside the committed extract, read without unpacking."""
    return zipfile.Path(COMMITTED_EXTRACT, at=f"{RELEASE_FOLDER}/")


def _text(path: ReleaseFile) -> str:
    """The file as text, with any byte the release does not encode replaced."""
    return path.read_bytes().decode("utf-8", errors="replace")


def parse_hem(path: ReleaseFile) -> tuple[NDArray[np.float64], ...]:
    """Azimuth, polar, band and level arrays of a .hem hemisphere file."""
    lines = _text(path).splitlines()
    theta = phi = freqs = None
    i = 0
    while i < len(lines):
        ln = lines[i]
        if ln.startswith("THETAOBSAC"):
            theta = np.array([float(v) for v in lines[i + 1].split()])
            i += 2
            continue
        if ln.startswith("PHIOBSAC") and "=" not in ln:
            phi = np.array([float(v) for v in lines[i + 1].split()])
            i += 2
            continue
        if ln.startswith("NFREQ"):
            freqs = np.array([float(v) for v in lines[i + 1].split()])
            i += 2
            break
        i += 1
    assert phi is not None, path.name
    assert theta is not None, path.name
    assert freqs is not None, path.name
    levels = np.full((phi.size, theta.size, freqs.size), np.nan)
    row_ix = None
    for ln in lines[i:]:
        m = re.match(r"\s*PHIOBSAC\s*=\s*(-?[\d.]+)", ln)
        if m:
            row_ix = int(np.argmin(np.abs(phi - float(m.group(1)))))
            continue
        parts = ln.split()
        if row_ix is not None and len(parts) == freqs.size + 1:
            col_ix = int(np.argmin(np.abs(theta - float(parts[0]))))
            row = np.array([float(v) for v in parts[1:]])
            row[row <= -998.0] = np.nan
            levels[row_ix, col_ix, :] = row
    return phi, theta, freqs, levels


def parse_ring(
    path: ReleaseFile,
) -> tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.float64], float]:
    """Bearings, bands, band levels and polar distance of a ring-format .hem.

    The hover-disk format carries a single ``PHIOBSEC`` bearing axis instead
    of the hemisphere's two angle axes; each data row is the bearing followed
    by the band levels (and derived summary columns, not read here).
    """
    lines = _text(path).splitlines()
    dist = bearings = freqs = None
    i = 0
    while i < len(lines):
        ln = lines[i]
        if ln.startswith("POLDIST"):
            dist = float(ln.split()[1])
        if ln.startswith("PHIOBSEC") and bearings is None and len(ln.split()) > 1:
            bearings = np.array([float(v) for v in lines[i + 1].split()])
            i += 2
            continue
        if ln.startswith("NFREQ"):
            freqs = np.array([float(v) for v in lines[i + 1].split()])
            i += 2
            break
        i += 1
    assert dist is not None, path.name
    assert bearings is not None, path.name
    assert freqs is not None, path.name
    levels = np.full((bearings.size, freqs.size), np.nan)
    for ln in lines[i:]:
        parts = ln.split()
        if len(parts) > freqs.size:
            try:
                bearing = float(parts[0])
            except ValueError:
                continue
            row = np.array([float(v) for v in parts[1 : freqs.size + 1]])
            levels[int(np.argmin(np.abs(bearings - bearing)))] = row
    assert np.all(np.isfinite(levels)), path.name
    return bearings, freqs, levels, dist


def parse_int(
    path: ReleaseFile,
) -> tuple[list[tuple[int, float, float, str]], list[tuple[int, ...]]]:
    """Hemisphere table and triangulation of a *_triangulation.int file."""
    txt = _text(path)
    hems = [
        (int(m.group(1)), float(m.group(2)), float(m.group(3)), m.group(4))
        for m in re.finditer(
            r"^(\d+)\t([\d.+-]+)\t([\d.+-]+)\t(\S+\.hem)", txt, re.MULTILINE
        )
    ]
    tris: list[tuple[int, ...]] = []
    in_tri = False
    for line in txt.splitlines():
        if line.startswith("iTri"):
            in_tri = True
            continue
        if in_tri:
            parts = line.split()
            if len(parts) == 4 and parts[0].isdigit():
                tris.append(tuple(int(v) for v in parts[1:]))
            elif parts and not parts[0].isdigit():
                break
    return hems, tris


def parse_inp(path: ReleaseFile) -> FlightPath:
    """Constants and the time-dependent flight-path table of an .inp file."""
    txt = _text(path)
    rows = []
    started = False
    for line in txt.splitlines():
        parts = line.split()
        if started and len(parts) >= 10:
            with contextlib.suppress(ValueError):
                rows.append(
                    [float(parts[i]) for i in (0, 1, 2, 3)]
                    + [float(parts[i]) for i in (5, 6, 7, 8, 9)]
                )
        if line.strip().startswith("sec"):
            started = True
    arr = np.asarray(rows, dtype=np.float64)
    heli = re.search(r"HELIHEM\s*=\s*(\S+)", txt)
    assert heli is not None
    return {
        "heli": heli.group(1),
        "times": arr[:, 0],
        "positions": arr[:, 1:4],
        "speed": arr[:, 4],
        "vang": arr[:, 5],
        "heading": arr[:, 6],
        "roll": arr[:, 7],
        "ddb": arr[:, 8],
    }


def parse_his(path: ReleaseFile) -> tuple[dict[str, float], NDArray[np.float64]]:
    """The first-microphone header metrics and history rows of a .his file.

    The history columns the oracle suite reads are the retarded time (4), the
    slant distance (5), the emission angles (6, 7), ``L_A`` (9) and ``PNLT``
    (10), the levels printed to a hundredth of a decibel.
    """
    lines = _text(path).splitlines()
    header: dict[str, float] | None = None
    rows = []
    for i, line in enumerate(lines):
        if line.strip().startswith("m          m          m"):
            vals = [float(v) for v in lines[i + 1].split()]
            # Every .his header of the public release carries exactly these
            # thirteen metrics, in the committed extract and in the full
            # archive alike, so a file that carries another count is a change
            # of format worth failing on rather than absorbing.
            header = dict(zip(_HIS_KEYS, vals, strict=True))
            continue
        parts = line.split()
        if header is not None and len(parts) == 12:
            with contextlib.suppress(ValueError):
                rows.append([float(v) for v in parts])
    assert header is not None, path.name
    return header, np.asarray(rows, dtype=np.float64)


def parse_onl(path: ReleaseFile) -> NDArray[np.float64]:
    """Per-microphone metric rows of a SingleEvt .onl file.

    Columns: XMICM YMICM ZMIC HMIC SIGMA EPNL PNLTM LAE LAMAX SELA I10db.
    """
    rows = []
    for line in _text(path).splitlines():
        parts = line.split()
        if len(parts) == 12 and parts[0].isdigit():
            rows.append([float(v) for v in parts[1:]])
    return np.asarray(rows, dtype=np.float64)


def r22_set(root: ReleaseFile) -> HemisphereSet:
    """The R22 hemisphere set with the shipped triangulation lookup."""
    folder = root / "Hemispheres"
    hems, tris = parse_int(folder / "R22_triangulation.int")
    objs, speeds, angles, ids = [], [], [], []
    for ih, spd, ang, fname in hems:
        if spd <= 0.0:
            continue  # the hover disk uses a different (ring) format
        phi, theta, freqs, lv = parse_hem(folder / fname)
        objs.append(
            RotorcraftHemisphere(
                frequencies=freqs, azimuth_deg=phi, polar_deg=theta, levels=lv
            )
        )
        speeds.append(spd)
        angles.append(ang)
        ids.append(ih)
    id2pos = {ih: i for i, ih in enumerate(ids)}
    triangles = [
        [id2pos[a], id2pos[b], id2pos[c]]
        for a, b, c in tris
        if a in id2pos and b in id2pos and c in id2pos
    ]
    return {
        "hemispheres": objs,
        "airspeeds": np.array(speeds, dtype=np.float64),
        "path_angles_deg": np.array(angles, dtype=np.float64),
        "triangles": np.array(triangles, dtype=np.intp),
    }


@dataclass(frozen=True)
class EventCase:
    """An ARP single event at its first microphone, as the release writes it.

    :ivar header: The ``.his`` header metrics of the microphone.
    :ivar rows: The ``.his`` history rows.
    :ivar path: The ``.inp`` flight path.
    :ivar receiver: The microphone's ground position, in metres.
    :ivar ground: The microphone height, elevation and flow resistivity.
    :ivar track_state: The airspeed, path angle, heading and bank per point.
    :ivar interpolation: The triangulation the hemisphere set ships with.
    """

    header: dict[str, float]
    rows: NDArray[np.float64]
    path: FlightPath
    receiver: tuple[float, float]
    ground: RotorcraftGround
    track_state: RotorcraftTrackState
    interpolation: FlightConditionInterpolation


def event_case(folder: ReleaseFile, name: str, hemispheres: HemisphereSet) -> EventCase:
    """The inputs and the printed history of one ARP single event.

    :param folder: The case folder, such as ``ARP/Case4/SE`` of the release.
    :param name: The operation, the stem its ``.inp`` and ``.his`` share.
    :param hemispheres: The hemisphere set the operation flies.
    :return: What the library needs to compute the event at the microphone of
        the ``.his`` file, beside what that file prints.
    """
    header, rows = parse_his(folder / f"{name}.his")
    inp = parse_inp(folder / f"{name}.inp")
    return EventCase(
        header=header,
        rows=rows,
        path=inp,
        receiver=(header["XMICM"], header["YMICM"]),
        ground=RotorcraftGround(
            receiver_height_m=header["HMIC"],
            ground_elevation=header["ZMIC"],
            flow_resistivity=header["SIGMA"],
        ),
        track_state=RotorcraftTrackState(
            airspeed=inp["speed"],
            path_angle_deg=inp["vang"],
            heading=inp["heading"],
            bank_angle_deg=inp["roll"],
        ),
        interpolation=FlightConditionInterpolation(triangles=hemispheres["triangles"]),
    )


def run_case(
    folder: ReleaseFile, name: str, hemispheres: HemisphereSet
) -> tuple[dict[str, float], NDArray[np.float64], RotorcraftEventResult]:
    """One ARP single event at its first microphone, with the default atmosphere.

    :param folder: The case folder, such as ``ARP/Case4/SE`` of the release.
    :param name: The operation, the stem its ``.inp`` and ``.his`` share.
    :param hemispheres: The hemisphere set the operation flies.
    :return: The ``.his`` header metrics, its history rows and the event the
        library computes over the same flight path, microphone and ground.
    """
    case = event_case(folder, name, hemispheres)
    res = rotorcraft_event_level(
        hemispheres["hemispheres"],
        hemispheres["airspeeds"],
        hemispheres["path_angles_deg"],
        case.path["times"],
        case.path["positions"],
        case.receiver,
        level_offset=case.path["ddb"],
        ground=case.ground,
        track_state=case.track_state,
        interpolation=case.interpolation,
    )
    return case.header, case.rows, res
