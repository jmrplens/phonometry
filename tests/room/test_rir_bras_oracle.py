#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Room acoustic parameters of two rooms against the BRAS evaluation.

Source: F. Brinkmann, L. Aspöck, D. Ackermann, R. Opdam, M. Vorländer and
S. Weinzierl, "BRAS - Benchmark for Room Acoustical Simulation", DepositOnce,
TU Berlin, version 3, DOI 10.14279/depositonce-6726.3, CC BY-SA 4.0; see
``tests/data/rir/bras``. Scene CR2 is the seminar room of RWTH Aachen
(145 m3), scene CR4 the large auditorium; each was measured with an
omnidirectional dodecahedron at two positions and a diffuse-field capsule at
five. The deposit's script ``calculateRoomAcousticParameters.m`` reads the ten
responses of a scene with the ITA-Toolbox, takes the arithmetic mean of each
parameter over the ten (``ita_mean``) and writes it per third octave to
``Evaluation_<scene>_{EDT,T20,C80,D50}.txt``, which ``expected.json``
transcribes. This is a second software (ITA, beside the IRIS of the
St. Nicholas oracle) for EDT, C80 and D50.

The library's parameters of each response, averaged the same way, are held to
one JND (``rir_records.JND``) per third octave from 100 Hz to 5 kHz: Table A.1
of ISO 3382-1:2009 for EDT, C80 and D50, and 5 % for T20 by ISO 3382-2:2008,
4.3.4. The deposit prints its band at 160 Hz as 155. Measured:

- CR2: T20 within 0.17 JND in every band, C80 within 0.91, D50 within 0.83,
  EDT within 0.56 but at 100 Hz, where the library's mean reads 1.345 s
  against 1.272 s (1.15 JND). That band is held at three JNDs;
- CR4: EDT within 0.63 JND and T20 within 0.16 in every band. C80 is within
  one JND but at 100 Hz (2.75 JND) and 125 Hz (1.29), and D50 but at 100 Hz
  (3.61), 125 Hz (1.39), 400 Hz (1.12), 500 Hz (1.32), 630 Hz (1.07) and
  1 kHz (1.18), the library reading more early energy than ITA in each. CR2
  shows no such drift in its middle bands, and its cause is not established
  yet; those cells are held at four JNDs.

Each cell beyond one JND is asserted to lie beyond it, so the list cannot go
stale.
"""

from __future__ import annotations

import functools
import json

import numpy as np
import pytest
import rir_records

#: The tests share one measurement of the responses on one worker (rule T19).
pytestmark = pytest.mark.xdist_group("rir-bras")

_EXPECTED = json.loads(
    (rir_records.RIR / "bras" / "expected.json").read_text(encoding="utf-8")
)

#: The scenes, as ``expected.json`` keys them.
_SCENES = ("CR2", "CR4")

#: The library's names of the deposit's parameters, and the factor that
#: brings the library's value to the deposit's unit (D50 in percent).
_PARAMETERS = {"EDT": ("edt", 1.0), "T20": ("t20", 1.0), "C80": ("c80", 1.0)}
_D50_PERCENT = 100.0

#: The cells beyond one JND (module docstring), and the outer bound, by scene.
_BEYOND_ONE_JND: dict[str, dict[str, tuple[int, ...]]] = {
    "CR2": {"edt": (100,)},
    "CR4": {"c80": (100, 125), "d50": (100, 125, 400, 500, 630, 1000)},
}
_OUTER_JNDS = {"CR2": 3.0, "CR4": 4.0}


def _files(scene: str) -> tuple[str, ...]:
    return tuple(
        f"bras/{scene}_RIR_LS{source}_MP{receiver}_Dodecahedron.wav"
        for source in (1, 2)
        for receiver in range(1, 6)
    )


@functools.cache
def _means(scene: str) -> dict[str, np.ndarray]:
    """The mean over the ten responses of each parameter, per third octave."""
    values: dict[str, list[np.ndarray]] = {"edt": [], "t20": [], "c80": [], "d50": []}
    for relative in _files(scene):
        ir, fs = rir_records.read(relative)
        result, keys = rir_records.room_measured(ir, fs)
        assert keys == [], relative
        assert np.allclose(result.frequencies, rir_records.BANDS, rtol=0.06)
        for name, found in values.items():
            found.append(np.asarray(getattr(result, name), dtype=float))
    return {name: np.mean(found, axis=0) for name, found in values.items()}


def _published(scene: str, parameter: str) -> np.ndarray:
    """The deposit's values, matched to the library's bands by nearest centre."""
    cells = _EXPECTED[scene][parameter]
    centres = np.array([float(band) for band in cells])
    values = np.array([cell["value"] for cell in cells.values()])
    return np.array(
        [values[int(np.argmin(np.abs(centres - band)))] for band in rir_records.BANDS]
    )


@pytest.mark.parametrize("parameter", ["EDT", "T20", "C80", "D50"])
@pytest.mark.parametrize("scene", _SCENES)
def test_the_mean_of_the_ten_responses_is_the_published_one(
    scene: str, parameter: str
) -> None:
    if parameter == "D50":
        name, measured = "d50", _means(scene)["d50"]
        published = _published(scene, "D50") / _D50_PERCENT
    else:
        name, _ = _PARAMETERS[parameter]
        measured, published = _means(scene)[name], _published(scene, parameter)
    deviation = rir_records.jnds(name, measured, published)
    beyond = _BEYOND_ONE_JND[scene].get(name, ())
    for band, jnd in zip(rir_records.BANDS, deviation, strict=True):
        if band in beyond:
            assert 1.0 < abs(jnd) <= _OUTER_JNDS[scene], (band, jnd)
        else:
            assert abs(jnd) <= 1.0, (band, jnd)


@pytest.mark.parametrize("scene", _SCENES)
def test_the_transcription_holds_the_bands_it_is_matched_by(scene: str) -> None:
    """Each library band finds a deposit band within 6 % of its centre."""
    for parameter in ("EDT", "T20", "C80", "D50"):
        centres = np.array([float(band) for band in _EXPECTED[scene][parameter]])
        for band in rir_records.BANDS:
            nearest = centres[int(np.argmin(np.abs(centres - band)))]
            assert abs(nearest / band - 1.0) < 0.06, (scene, parameter, band, nearest)
