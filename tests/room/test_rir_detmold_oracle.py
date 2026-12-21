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

On the whole record a band's line ends where its decay meets the background,
and the images of the sweep that rise over it after that point are not read
(ISO 3382-1:2009, 5.3.3; ISO 18233:2006, B.5 places those distortion products
in the noise of the response, "where they can be safely discarded by
windowing"). ``test_the_whole_record_reads_what_its_first_4_s_read`` pins it,
capsule by capsule, as the hazard this record was kept for: the whole record
raises no advisory, and every T20 and T30 it reads is finite and within 0.5 %
of what the first 4 s of the same capsule read. Before the library told a
decay that meets its background from what follows it, its T30 came out NaN in
eight bands of each capsule and its T20 in three or four, and the T20 it read
at 100 Hz from the front capsule, 0.70 s, was less than half the sheet's
1.50 s.

The front capsule's 100 Hz band reads its C80 and Ts before the images too,
as the first 4 s read them (``test_the_front_capsule_reads_its_100_hz_band_before_the_images``):
14.6 dB and 10.7 ms, where the sheet reads 12.475 dB and 21.9 ms, both still
beyond one JND, as the analysis before these rules read them (15.7 dB and
8.3 ms), and nearer the sheet than it. Forward, the left and top capsules read
no T20 and no T30 at 100 Hz on the whole record (the band reaches 34.4 dB
under its maximum, short of the 35 dB a T20 needs), as that analysis did; the
first 4 s read them.
"""

from __future__ import annotations

import functools
import json
import warnings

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

#: How far the whole record's T20 and T30 lie from those of its first 4 s,
#: relative (module docstring; measured, 0.34 % at most).
_WHOLE_RTOL = 0.005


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


def test_neither_the_first_4_s_nor_the_whole_record_raise_an_advisory() -> None:
    """No capsule warns, whole or over its first 4 s (module docstring)."""
    assert _measured(_WINDOW_S)[1] == ((),) * 6
    assert _measured(None)[1] == ((),) * 6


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
def test_the_whole_record_reads_what_its_first_4_s_read(quantity: str) -> None:
    """Every value of the whole record, capsule by capsule, is the first 4 s'.

    The images of the sweep after a band meets its background are left out
    of its line (module docstring), so no band is lost to them.
    """
    whole = _per_capsule(None)[quantity]
    first = _per_capsule(_WINDOW_S)[quantity]
    assert np.all(np.isfinite(whole))
    assert np.all(np.isfinite(first))
    np.testing.assert_allclose(whole, first, rtol=_WHOLE_RTOL)


@pytest.mark.parametrize(
    ("decay_filtering", "t20_s", "t30_s"),
    [("time_reversed", 1.2752, 1.5523), ("forward", 1.2015, 1.5125)],
)
def test_the_front_capsule_reads_its_100_hz_band_before_the_images(
    decay_filtering: str, t20_s: float, t30_s: float
) -> None:
    """The 100 Hz one-third octave of the front capsule, whole and over 4 s.

    The band meets its background before the images of the sweep at 4.9 s
    to 5.3 s rise 40 dB over it, and its line ends there (ISO 3382-1:2009,
    5.3.3; ISO 18233:2006, B.5). The whole record reads what its first 4 s
    read: C80 14.61 dB, Ts 10.7 ms, T20 1.275 s time-reversed and 1.202 s
    forward, T30 1.552 s and 1.513 s, with no advisory. The sheet reads C80
    12.475 dB and Ts 21.9 ms (``KHoriginalR1!E7`` and ``K7``): both lie
    beyond one JND (1 dB, 10 ms), as on the analysis that took the images in
    the last tenth for the band's noise (15.71 dB and 8.3 ms time-reversed,
    15.31 dB and 9.0 ms forward), and nearer the sheet than it. The branch
    before this rule read the line through the images, 10.0 dB and 586 ms,
    with the T20 and T30 NaN.
    """
    samples, fs = _record()
    results = []
    for end in (samples.shape[1], int(_WINDOW_S * fs)):
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always", room.RoomAcousticsWarning)
            results.append(
                room.room_parameters(
                    samples[0, :end],
                    fs,
                    limits=rir_records.LIMITS,
                    fraction=3,
                    decay_filtering=decay_filtering,
                )
            )
        assert not caught, [str(item.message) for item in caught]
    whole, first = results
    assert rir_records.BANDS[0] == 100
    np.testing.assert_allclose(whole.c80[0], 14.61, atol=0.01)
    np.testing.assert_allclose(whole.ts[0], 0.0107, atol=1e-4)
    np.testing.assert_allclose(whole.t20[0], t20_s, rtol=1e-3)
    np.testing.assert_allclose(whole.t30[0], t30_s, rtol=1e-3)
    assert whole.t20_valid[0]
    assert whole.t30_valid[0]
    for name in ("c80", "ts", "t20", "t30"):
        np.testing.assert_allclose(
            getattr(whole, name)[0], getattr(first, name)[0], rtol=1e-3
        )
    sheet_c80, sheet_ts = 12.475, 0.0219
    assert abs(whole.c80[0] - sheet_c80) > 1.0
    assert abs(whole.ts[0] - sheet_ts) > 0.010


@pytest.mark.parametrize("decay_filtering", ["time_reversed", "forward"])
def test_the_front_capsule_reads_its_1250_hz_centre_time_before_the_images(
    decay_filtering: str,
) -> None:
    """Ts of the 1.25 kHz one-third octave of the front capsule, whole.

    The band meets its background before the images of the sweep and is read
    up to its t1 (ISO 3382-1:2009, 5.3.3; ISO 18233:2006, B.5): Ts 23.8 ms
    under either filtering, what the first 4 s read, with T20 1.488 s and
    T30 1.502 s (1.489 s and 1.503 s forward), flagged valid. The sheet
    reads 34.7 ms (``KHoriginalR1!K18``): 1.09 JND (10 ms) over this. The
    analysis that took the images in the last tenth for the band's noise
    read 30.1 ms (30.4 ms forward) with its T20 and T30 NaN, within one JND
    of the sheet, its late energy holding the images.
    """
    samples, fs = _record()
    results = []
    for end in (samples.shape[1], int(_WINDOW_S * fs)):
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            results.append(
                room.room_parameters(
                    samples[0, :end],
                    fs,
                    limits=(1000.0, 1600.0),
                    fraction=3,
                    decay_filtering=decay_filtering,
                )
            )
    whole, first = results
    np.testing.assert_allclose(whole.ts[1], 0.0238, atol=1e-4)
    np.testing.assert_allclose(whole.ts[1], first.ts[1], atol=2e-5)
    assert whole.t20_valid[1]
    assert whole.t30_valid[1]
    np.testing.assert_allclose(whole.t20[1], first.t20[1], rtol=1e-3)
    np.testing.assert_allclose(whole.t30[1], first.t30[1], rtol=1e-3)
    assert abs(whole.ts[1] - 0.0347) > 0.010
