#  Copyright (c) 2026. Jose Manuel Requena Plens
"""T20 and T30 of a concert-hall stage response against the depositors' values.

Source: S. V. Amengual Garí, B. Sahin, D. Eddy and M. Kob, "Open Database of
Spatial Room Impulse Responses at Detmold University of Music", Zenodo, 2020,
DOI 10.5281/zenodo.4116247, CC BY 4.0; see ``tests/data/rir/detmold``. The
response is Set A of the Konzerthaus with no artificial reverberation
(``C1S1R1_RevC1``): receiver R1 on the stage, 62 cm behind the source, the six
capsules of the open array (front, back, right, left, top and bottom, 10 cm
apart), 32-bit float, 48 kHz, 5.46 s. The deposit's
``SetA_SingleSources/Documentation/StageParameters.xlsx`` publishes, in the
sheet named for the original condition (no artificial reverberation) at
receiver R1, ``KHoriginalR1``, one value per third octave, which this suite
takes to be this response's (the deposit does not name the file; its
measurement software is "Matlab + ITA Toolbox", ``KH_Measurement_Info.txt``);
``expected.json`` transcribes its columns T20 and T30, each value with its
cell. The fit supports the link: T30 within one JND in 16 bands of 18.

The deposit does not say how the six capsules were combined into one value,
nor how much of the record was read. Both are this module's choices, stated
here: the arithmetic mean of the six capsules' values, and the first 4 s of
the record. The last second carries the harmonic images of the sweep: the
level of each capsule rises from 84 to 96 dB under its maximum at 4 s (the
back capsule 84 dB) to about 60 dB under it in the last quarter second. 3 s gives the same
agreement as 4 s, and 5 s reaches the images. Measured, first 4 s, against
5 % in third octaves (ISO 3382-2:2008, 4.3.4):

- T30 within one JND in 16 bands of 18, at 100 Hz (1.35 JND) and 315 Hz
  (1.07) beyond it;
- T20 within one JND in 14 bands of 18, at 100 Hz (2.56), 125 Hz (2.07),
  200 Hz (2.36) and 250 Hz (1.71) beyond it, all under the workbook.

Those cells are held at three JNDs and asserted to lie beyond one, so the
list cannot go stale. EDT, C80 and Ts are not compared: the deposit does
not say where its software takes the start of the response, which those
three weigh and T20 and T30 do not.

On the whole record the images cost the library bands: its T30 comes out
NaN in eight bands of each capsule and its T20 in three or four.
``test_the_whole_record_loses_the_bands_the_sweep_images_reach`` pins that
mask, capsule by capsule, as the hazard this record was kept for: a change
that reads through the images flips it, and is argued in the CHANGELOG.
"""

from __future__ import annotations

import functools
import json

import numpy as np
import pytest
import rir_records

#: The tests share one measurement of the response on one worker (rule T19).
pytestmark = pytest.mark.xdist_group("rir-detmold")

_FILE = "detmold/KH_C1S1R1_RevC1.wav"
_EXPECTED = json.loads(
    (rir_records.RIR / "detmold" / "expected.json").read_text(encoding="utf-8")
)

#: The part of the record read, s (module docstring).
_WINDOW_S = 4.0

#: The workbook's column of each quantity.
_COLUMNS = {"t20": "T20 (s)", "t30": "T30 (s)"}

#: The cells beyond one JND (module docstring), and the outer bound.
_BEYOND_ONE_JND = {"t20": (100, 125, 200, 250), "t30": (100, 315)}
_OUTER_JNDS = 3.0

#: The bands whose value comes out NaN on the whole record, capsule by
#: capsule (module docstring).
_WHOLE_RECORD_NAN: dict[str, tuple[tuple[int, ...], ...]] = {
    "t20": (
        (125, 800, 1250),
        (100, 125, 800, 1250),
        (100, 125, 800, 1250),
        (125, 800, 1250),
        (100, 125, 800, 1250),
        (125, 800, 1250),
    ),
    "t30": (
        (100, 125, 160, 200, 315, 800, 1250, 1600),
        (100, 125, 160, 200, 800, 1250, 1600, 2000),
        (100, 125, 160, 200, 315, 800, 1250, 1600),
        (100, 125, 160, 200, 315, 800, 1250, 1600),
        (100, 125, 160, 200, 800, 1250, 1600, 2000),
        (100, 125, 160, 200, 315, 800, 1250, 1600),
    ),
}


@functools.cache
def _record() -> tuple[np.ndarray, float]:
    return rir_records.read(_FILE)


@functools.cache
def _per_capsule(window_s: float | None) -> dict[str, np.ndarray]:
    """T20 and T30 of each capsule, capsules by rows, over ``window_s``."""
    samples, fs = _record()
    end = samples.shape[1] if window_s is None else int(window_s * fs)
    found: dict[str, list[np.ndarray]] = {"t20": [], "t30": []}
    for capsule in samples:
        result, keys = rir_records.room_measured(capsule[:end], fs)
        assert keys == []
        assert np.allclose(result.frequencies, rir_records.BANDS, rtol=0.06)
        for name, values in found.items():
            values.append(np.asarray(getattr(result, name), dtype=float))
    return {name: np.array(values) for name, values in found.items()}


def _published(quantity: str) -> np.ndarray:
    """The sheet's values, matched to the library's bands by nearest centre."""
    cells = _EXPECTED[_COLUMNS[quantity]]
    centres = np.array([float(band) for band in cells])
    values = np.array([cell["value"] for cell in cells.values()])
    return np.array(
        [values[int(np.argmin(np.abs(centres - band)))] for band in rir_records.BANDS]
    )


def test_the_record_is_the_six_capsules_of_the_array() -> None:
    """Six channels of float at 48 kHz, read whole by ``phonometry.io``."""
    samples, fs = _record()
    assert samples.shape == (6, 262144)
    assert fs == 48000.0


@pytest.mark.parametrize("quantity", list(_COLUMNS))
def test_the_mean_of_the_six_capsules_is_the_published_one(quantity: str) -> None:
    measured = np.mean(_per_capsule(_WINDOW_S)[quantity], axis=0)
    deviation = rir_records.jnds(quantity, measured, _published(quantity))
    for band, jnd in zip(rir_records.BANDS, deviation, strict=True):
        if band in _BEYOND_ONE_JND[quantity]:
            assert 1.0 < abs(jnd) <= _OUTER_JNDS, (band, jnd)
        else:
            assert abs(jnd) <= 1.0, (band, jnd)


def test_the_transcription_holds_the_bands_it_is_matched_by() -> None:
    """Each library band finds a sheet band within 6 % of its centre."""
    for column in _COLUMNS.values():
        centres = np.array([float(band) for band in _EXPECTED[column]])
        for band in rir_records.BANDS:
            nearest = centres[int(np.argmin(np.abs(centres - band)))]
            assert abs(nearest / band - 1.0) < 0.06, (column, band, nearest)


@pytest.mark.parametrize("quantity", list(_COLUMNS))
def test_the_whole_record_loses_the_bands_the_sweep_images_reach(
    quantity: str,
) -> None:
    """The NaN mask of the whole record, capsule by capsule; none in 4 s."""
    whole = _per_capsule(None)[quantity]
    lost = tuple(
        tuple(
            band
            for band, value in zip(rir_records.BANDS, row, strict=True)
            if np.isnan(value)
        )
        for row in whole
    )
    assert lost == _WHOLE_RECORD_NAN[quantity]
    assert np.all(np.isfinite(_per_capsule(_WINDOW_S)[quantity]))
