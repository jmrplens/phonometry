#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Room acoustic parameters of a seminar room against the BRAS evaluation.

Source: F. Brinkmann, L. Aspöck, D. Ackermann, R. Opdam, M. Vorländer and
S. Weinzierl, "BRAS - Benchmark for Room Acoustical Simulation", DepositOnce,
TU Berlin, version 3, DOI 10.14279/depositonce-6726.3, CC BY-SA 4.0; see
``tests/data/rir/bras``. Scene CR2 is the seminar room of RWTH Aachen
(145 m3), measured with an omnidirectional dodecahedron at two positions and
a diffuse-field capsule at five. The deposit's script
``calculateRoomAcousticParameters.m`` reads these ten responses with the
ITA-Toolbox, takes the arithmetic mean of each parameter over the ten
(``ita_mean``) and writes it per third octave to
``Evaluation_CR2_{EDT,T20,C80,D50}.txt``, which ``expected.json`` transcribes.
This is a second software (ITA, beside the IRIS of the St. Nicholas oracle)
for EDT, C80 and D50.

The library's parameters of each response, averaged the same way, are held to
one JND (``rir_records.JND``) per third octave from 100 Hz to 5 kHz: Table A.1
of ISO 3382-1:2009 for EDT, C80 and D50, and 5 % for T20 by ISO 3382-2:2008,
4.3.4. Measured: T20 within 0.17 JND in every band, C80 within 0.91, D50
within 0.83, EDT within 0.56 but at 100 Hz, where the library's mean reads
1.345 s against 1.272 s (1.15 JND). That band is held at three JNDs and
asserted to lie beyond one. The deposit prints its band at 160 Hz as 155.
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

#: The library's names of the deposit's parameters, and the factor that
#: brings the library's value to the deposit's unit (D50 in percent).
_PARAMETERS = {"EDT": ("edt", 1.0), "T20": ("t20", 1.0), "C80": ("c80", 1.0)}
_D50_PERCENT = 100.0

#: The cell beyond one JND (module docstring), and the outer bound.
_BEYOND_ONE_JND = {"edt": (100,)}
_OUTER_JNDS = 3.0

_FILES = tuple(
    f"bras/CR2_RIR_LS{source}_MP{receiver}_Dodecahedron.wav"
    for source in (1, 2)
    for receiver in range(1, 6)
)


@functools.cache
def _means() -> dict[str, np.ndarray]:
    """The mean over the ten responses of each parameter, per third octave."""
    values: dict[str, list[np.ndarray]] = {"edt": [], "t20": [], "c80": [], "d50": []}
    for relative in _FILES:
        ir, fs = rir_records.read(relative)
        result, keys = rir_records.room_measured(ir, fs)
        assert keys == [], relative
        assert np.allclose(result.frequencies, rir_records.BANDS, rtol=0.06)
        for name, found in values.items():
            found.append(np.asarray(getattr(result, name), dtype=float))
    return {name: np.mean(found, axis=0) for name, found in values.items()}


def _published(parameter: str) -> np.ndarray:
    """The deposit's values, matched to the library's bands by nearest centre."""
    cells = _EXPECTED[parameter]
    centres = np.array([float(band) for band in cells])
    values = np.array([cell["value"] for cell in cells.values()])
    return np.array(
        [values[int(np.argmin(np.abs(centres - band)))] for band in rir_records.BANDS]
    )


@pytest.mark.parametrize("parameter", ["EDT", "T20", "C80", "D50"])
def test_the_mean_of_the_ten_responses_is_the_published_one(parameter: str) -> None:
    if parameter == "D50":
        name, measured = "d50", _means()["d50"]
        published = _published("D50") / _D50_PERCENT
    else:
        name, _ = _PARAMETERS[parameter]
        measured, published = _means()[name], _published(parameter)
    deviation = rir_records.jnds(name, measured, published)
    for band, jnd in zip(rir_records.BANDS, deviation, strict=True):
        if band in _BEYOND_ONE_JND.get(name, ()):
            assert 1.0 < abs(jnd) <= _OUTER_JNDS, (band, jnd)
        else:
            assert abs(jnd) <= 1.0, (band, jnd)


def test_the_transcription_holds_the_bands_it_is_matched_by() -> None:
    """Each library band finds a deposit band within 6 % of its centre."""
    for parameter in ("EDT", "T20", "C80", "D50"):
        centres = np.array([float(band) for band in _EXPECTED[parameter]])
        for band in rir_records.BANDS:
            nearest = centres[int(np.argmin(np.abs(centres - band)))]
            assert abs(nearest / band - 1.0) < 0.06, (parameter, band, nearest)
