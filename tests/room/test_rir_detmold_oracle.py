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

On the whole record the images cost the library bands.
``test_the_whole_record_loses_the_bands_the_sweep_images_reach`` pins that
mask, capsule by capsule, as the hazard this record was kept for: a change
that reads through the images flips it, and is argued in the CHANGELOG.
Before the library told a decay that meets its background from what follows
it, its T30 came out NaN in eight bands of each capsule and its T20 in three
or four, and the T20 it read at 100 Hz from the front capsule, 0.70 s, was
less than half the sheet's 1.50 s. The line of a band now ends where its
decay meets the background and stays there, and the images after it are not
read: the T30 is NaN in one to three bands of each capsule and the T20 in
one or two, 1250 Hz in all six, and every value the whole record reads lies
within one JND of what the first 4 s of the same capsule read, the T30 at
315 Hz of the back capsule apart (1.23 JND).

One band is the cost of it: at 100 Hz the front capsule never meets its
background before the images, and its line runs through them, a decay time
of 33 s. Its T20 and T30 are NaN, its early decay time too (0.04 s from the
first 4 s), and C80, D50 and Ts rest on the tail that line adds: C80
10.0 dB and Ts 586 ms, where the first 4 s read 14.6 dB and 11 ms. The
library says so: it warns that the band decays 13 dB before the end of the
record, so that C, D and Ts rest on an extrapolated tail, and this is the
one advisory the six capsules raise (``_WHOLE_RECORD_ADVISORIES``).
"""

from __future__ import annotations

import functools
import json

import numpy as np
import pytest
import rir_records

from phonometry import room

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
    "t20": ((100, 1250), (125, 1250), (1250,), (1250,), (1250,), (1250,)),
    "t30": (
        (100, 1250, 1600),
        (125, 1250),
        (1250,),
        (1250, 1600),
        (1250, 1600),
        (1250, 1600),
    ),
}
#: The advisories of the whole record, capsule by capsule: the front capsule
#: at 100 Hz (module docstring).
_WHOLE_RECORD_ADVISORIES: tuple[tuple[str, ...], ...] = (
    (
        "RoomAcousticsWarning: The # Hz band decays # dB before its noise floor"
        " or the end of the record",
    ),
    (),
    (),
    (),
    (),
    (),
)
#: The values of the whole record beyond one JND of what the first 4 s of the
#: same capsule read, by quantity, as (capsule, band) (module docstring).
_WHOLE_BEYOND_ONE_JND: dict[str, tuple[tuple[int, int], ...]] = {
    "t20": (),
    "t30": ((1, 315),),
}


@functools.cache
def _record() -> tuple[np.ndarray, float]:
    return rir_records.read(_FILE)


@functools.cache
def _measured(
    window_s: float | None,
) -> tuple[dict[str, np.ndarray], tuple[tuple[str, ...], ...]]:
    """T20 and T30 of each capsule over ``window_s``, and its advisories.

    The values come capsules by rows, the advisories one tuple per capsule.
    """
    samples, fs = _record()
    end = samples.shape[1] if window_s is None else int(window_s * fs)
    found: dict[str, list[np.ndarray]] = {"t20": [], "t30": []}
    advisories = []
    for capsule in samples:
        result, keys = rir_records.room_measured(capsule[:end], fs)
        advisories.append(tuple(keys))
        assert np.allclose(result.frequencies, rir_records.BANDS, rtol=0.06)
        for name, values in found.items():
            values.append(np.asarray(getattr(result, name), dtype=float))
    return {name: np.array(values) for name, values in found.items()}, tuple(advisories)


def _per_capsule(window_s: float | None) -> dict[str, np.ndarray]:
    """T20 and T30 of each capsule, capsules by rows, over ``window_s``."""
    return _measured(window_s)[0]


def test_the_first_4_s_raise_no_advisory_and_the_whole_record_one() -> None:
    """The first 4 s raise none; the whole record the one of the module docstring."""
    assert _measured(_WINDOW_S)[1] == ((),) * 6
    assert _measured(None)[1] == _WHOLE_RECORD_ADVISORIES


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
    """The NaN mask of the whole record, capsule by capsule; none in 4 s.

    Where the whole record reads a value, it is that of the first 4 s of the
    same capsule within one JND, the stated cells apart, held at three.
    """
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
    first = _per_capsule(_WINDOW_S)[quantity]
    assert np.all(np.isfinite(first))
    deviation = rir_records.jnds(quantity, whole, first)
    for capsule, row in enumerate(deviation):
        for band, jnd in zip(rir_records.BANDS, row, strict=True):
            if band in _WHOLE_RECORD_NAN[quantity][capsule]:
                continue
            if (capsule, band) in _WHOLE_BEYOND_ONE_JND[quantity]:
                assert 1.0 < abs(jnd) <= _OUTER_JNDS, (capsule, band, jnd)
            else:
                assert abs(jnd) <= 1.0, (capsule, band, jnd)


@pytest.mark.parametrize(
    ("decay_filtering", "ts_s", "c80_db"),
    [("time_reversed", 0.586, 10.01), ("forward", 0.549, 10.32)],
)
def test_the_front_capsule_reads_its_100_hz_clarity_through_the_images(
    decay_filtering: str, ts_s: float, c80_db: float
) -> None:
    """C80 and Ts of the 100 Hz one-third octave of the front capsule, whole.

    The band never meets its background before the images of the sweep at
    4.9 s to 5.3 s, 40 dB over it: its 5.3.3 line runs from 0.165 s to
    5.18 s through them, at -0.92 dB/s, it no longer follows that line at
    the end of the record, and no noise is taken off. C80 and Ts integrate
    the images: 10.0 dB and 586 ms time-reversed, 10.3 dB and 549 ms
    forward, where the sheet reads 12.475 dB and 21.9 ms (KHoriginalR1!E7
    and K7), the first 4 s of the capsule 14.6 dB and 11 ms, and the
    analysis that took the images in the last tenth for the band's noise
    15.7 dB and 8 ms. The band's T20, T30 and early decay time are NaN, and
    the warning that it decays 13 dB before the end of the record says its
    C, D and Ts rest on an extrapolated tail
    (``_WHOLE_RECORD_ADVISORIES``). Reading a meeting with the background
    before the images would restore them, and would also take the gap after
    a direct sound for one.
    """
    samples, fs = _record()
    with pytest.warns(
        room.RoomAcousticsWarning,
        match="The 100 Hz band decays 13 dB before its noise floor",
    ):
        result = room.room_parameters(
            samples[0],
            fs,
            limits=rir_records.LIMITS,
            fraction=3,
            decay_filtering=decay_filtering,
        )
    assert rir_records.BANDS[0] == 100
    np.testing.assert_allclose(result.ts[0], ts_s, atol=0.001)
    np.testing.assert_allclose(result.c80[0], c80_db, atol=0.01)
    assert np.isnan(result.t30[0])
    assert np.isnan(result.t20[0])
