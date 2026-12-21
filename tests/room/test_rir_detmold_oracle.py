#  Copyright (c) 2026. Jose Manuel Requena Plens
"""T20, T30, C80 and Ts of a concert-hall stage response against its authors'.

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
``expected.json`` transcribes its columns T20, T30, C80 and TS, each value with
its cell. The fit supports the link: T30 within one JND in 16 bands of 18.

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
list cannot go stale. EDT is not compared: the deposit does not say how its
line was fitted.

The C80 and the TS of the sheet are reproduced and then compared. The
ITA-Toolbox (``ita_roomacoustics.m`` and ``ita_start_IR.m``; copyright of the
Institute of Technical Acoustics of RWTH Aachen University, under the terms of
its ``license.txt``, https://git.rwth-aachen.de/ita/toolbox) moves the start of
the response to t = 0, filters each band with the modulus of a Butterworth
filter of ten poles and no phase, and keeps the samples from t = 0 on. A
filter with no phase rings before a sound as much as after it, so what it puts
before t = 0 is dropped, 10 % to 39 % of the energy of a band here. That chain,
written here from its description with none of its code, gives the sheet in its
18 bands within 0.002 dB and 0.10 ms as the mean of the six capsules
(``test_the_sheet_is_a_chain_that_drops_what_rings_before_the_start``). The
library drops nothing: it windows before it filters (ISO 3382-1:2009, A.3.4).
The same chain with that energy kept reads what the library reads: the means of
the six capsules agree within 0.84 dB and 4.8 ms, and each capsule's Ts within
one JND (``test_the_library_reads_the_chain_with_that_energy_kept``). The sheet
itself is therefore not asked of the library's C80 and Ts. The three halls of
the deposit are read the same way where it is at hand
(``test_the_three_halls_read_the_same_way``).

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
14.6 dB and 10.3 ms, where the sheet, the mean of six capsules of a chain that
drops what rings before the start, reads 12.475 dB and 21.9 ms, both beyond
one JND. Forward, the left and top capsules read
no T20 and no T30 at 100 Hz on the whole record (the band reaches 34.4 dB
under its maximum, short of the 35 dB a T20 needs), as that analysis did; the
first 4 s read them.
"""

from __future__ import annotations

import functools
import json
import math
import warnings

import numpy as np
import oracle_data
import pytest
import rir_records
from scipy import fft, signal

from phonometry import room

#: The tests share one measurement of the response on one worker (rule T19).
pytestmark = pytest.mark.xdist_group("rir-detmold")

_FILE = "detmold/KH_C1S1R1_RevC1.wav"
_EXPECTED = json.loads(
    (rir_records.RIR / "detmold" / "expected.json").read_text(encoding="utf-8")
)

#: The part of the record read, s (module docstring).
_WINDOW_S = 4.0

#: The workbook's column of each quantity, and those the library is held to.
_COLUMNS = {"t20": "T20 (s)", "t30": "T30 (s)", "c80": "C80 (dB)", "ts": "TS (s)"}
_DECAY_TIMES = ("t20", "t30")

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
    """T20, T30, C80 and Ts of each capsule over ``window_s``, and its advisories.

    The values come capsules by rows, the advisories one tuple per capsule.
    """
    samples, fs = _record()
    end = samples.shape[1] if window_s is None else int(window_s * fs)
    found: dict[str, list[np.ndarray]] = {name: [] for name in _COLUMNS}
    advisories = []
    for capsule in samples:
        result, keys = rir_records.room_measured(capsule[:end], fs)
        advisories.append(tuple(keys))
        assert np.allclose(result.frequencies, rir_records.BANDS, rtol=0.06)
        for name, values in found.items():
            values.append(np.asarray(getattr(result, name), dtype=float))
    return {name: np.array(values) for name, values in found.items()}, tuple(advisories)


def _per_capsule(window_s: float | None) -> dict[str, np.ndarray]:
    """What :func:`_measured` reads, capsules by rows, over ``window_s``."""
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


@pytest.mark.parametrize("quantity", _DECAY_TIMES)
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


@pytest.mark.parametrize("quantity", _DECAY_TIMES)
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
    read: C80 14.61 dB, Ts 10.3 ms, T20 1.275 s time-reversed and 1.202 s
    forward, T30 1.552 s and 1.513 s, with no advisory. The sheet reads C80
    12.475 dB and Ts 21.9 ms (``KHoriginalR1!E7`` and ``K7``): both lie
    beyond one JND (1 dB, 10 ms). The sheet is the mean of six capsules, which
    the library reads 14.19 dB and 11.2 ms; with a filter of no phase and
    nothing dropped the toolbox's chain reads that mean 14.35 dB and 11.2 ms;
    and once it drops the 34 % of the band's energy that filter puts before
    t = 0, 12.47 dB and 22.0 ms (module docstring).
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
    np.testing.assert_allclose(whole.ts[0], 0.01035, atol=1e-5)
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
    up to its t1 (ISO 3382-1:2009, 5.3.3; ISO 18233:2006, B.5): Ts 23.6 ms
    under either filtering, what the first 4 s read, with T20 1.488 s and
    T30 1.502 s (1.489 s and 1.503 s forward), flagged valid. The sheet
    reads 34.7 ms (``KHoriginalR1!K18``): 1.11 JND (10 ms) over this, for the
    reasons the module docstring gives. The analysis that took the images in
    the last tenth for the band's noise read 30.1 ms (30.4 ms forward) with
    its T20 and T30 NaN, within one JND of the sheet, its late energy holding
    the images.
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
    np.testing.assert_allclose(whole.ts[1], 0.02356, atol=1e-5)
    np.testing.assert_allclose(whole.ts[1], first.ts[1], atol=2e-5)
    assert whole.t20_valid[1]
    assert whole.t30_valid[1]
    np.testing.assert_allclose(whole.t20[1], first.t20[1], rtol=1e-3)
    np.testing.assert_allclose(whole.t30[1], first.t30[1], rtol=1e-3)
    assert abs(whole.ts[1] - 0.0347) > 0.010


# ---------------------------------------------------------------------------
# The C80 and the TS of the sheet, accounted for (module docstring)
# ---------------------------------------------------------------------------

#: Exact centres of the toolbox's one-third octaves, 1000 2^(k/3) Hz.
_CENTRES = tuple(1000.0 * 2.0 ** (k / 3.0) for k in range(-10, 8))
#: Samples the toolbox keeps of the impulse response of a band filter.
_FILTER_SAMPLES = 2**15
#: The sheet of ``StageParameters.xlsx`` and the recording of each hall.
_HALLS = {
    "Konzerthaus": (
        "KHoriginalR1",
        "SetA_SingleSources/Data/KonzertHaus/OpenArray/C1S1R1_RevC1.wav",
    ),
    "Sommertheater": (
        "DSToriginalR1",
        "SetA_SingleSources/Data/SommerTheater/OpenArray/C1S1R1.wav",
    ),
    "Brahmssaal": (
        "BSoriginalR1",
        "SetA_SingleSources/Data/Brahmssaal/OpenArray/C1S1R1.wav",
    ),
}

#: The centre times that lay within one JND (10 ms) of the sheet while the
#: library read Ts as the area under the early curve, and no longer do: by
#: hall, capsule (``None`` for the mean of the six) and band, ms under the
#: sheet then and now.
_TS_LEAVING_ONE_JND: dict[str, dict[tuple[int | None, int], tuple[float, float]]] = {
    "Konzerthaus": {(1, 200): (-9.85, -10.37)},
    "Sommertheater": {
        (0, 100): (-8.20, -10.03),
        (0, 1600): (-9.30, -10.03),
        (5, 100): (-7.92, -10.16),
    },
    "Brahmssaal": {(2, 500): (-9.93, -10.23), (None, 1250): (-9.85, -10.15)},
}
#: How many of the 108 cells of the six capsules, and of the 18 of their mean,
#: lie within one JND of the sheet.
_TS_WITHIN_ONE_JND = {
    "Konzerthaus": (73, 13),
    "Sommertheater": (97, 17),
    "Brahmssaal": (37, 5),
}


def _assert_the_raw_centre_times(hall: str, ts: np.ndarray, sheet: np.ndarray) -> None:
    """The library's Ts against the sheet as read, capsules by rows, in s.

    The cells of :data:`_TS_LEAVING_ONE_JND` where they are stated, beyond one
    JND, and the count of the cells within it.
    """
    off = 1e3 * (ts - sheet)
    mean = 1e3 * (np.mean(ts, axis=0) - sheet)
    for (capsule, band), (before, now) in _TS_LEAVING_ONE_JND[hall].items():
        read = (mean if capsule is None else off[capsule])[
            rir_records.BANDS.index(band)
        ]
        assert read == pytest.approx(now, abs=0.02), (hall, capsule, band)
        assert abs(before) <= 10.0 < abs(read), (hall, capsule, band)
    within = [int(np.count_nonzero(np.abs(cells) <= 10.0)) for cells in (off, mean)]
    assert tuple(within) == _TS_WITHIN_ONE_JND[hall]


def _start_of_response(capsule: np.ndarray) -> int:
    """The sample the toolbox puts at t = 0.

    The last one before the maximum more than 20 dB under it, taken again
    before the first sample that reaches 14 dB under it earlier than that.
    """
    power = capsule * capsule
    before = power[: int(np.argmax(power)) + 1] / np.max(power)
    quiet = np.flatnonzero(before < 10.0**-2.0)
    start = int(quiet[-1]) if quiet.size else 0
    heard = np.flatnonzero(before[: start + 1] > 10.0**-1.4)
    if heard.size:
        quiet = quiet[quiet < heard[0]]
        start = int(quiet[-1]) if quiet.size else 0
    return start


def _chain(capsule: np.ndarray, fs: float) -> dict[str, np.ndarray]:
    """C80 in dB and Ts in s of one capsule by the chain of the toolbox.

    As the toolbox reads them, from t = 0 on, and with the energy its filter
    puts before t = 0 kept; with the share of the band's energy that is. The
    first 4 s are read (module docstring).
    """
    start = _start_of_response(capsule)
    shifted = np.concatenate([capsule[start:], np.zeros(start)])
    size = fft.next_fast_len(shifted.size + _FILTER_SAMPLES, real=True)
    spectrum = fft.rfft(shifted, size)
    impulse = np.zeros(_FILTER_SAMPLES)
    impulse[0] = 1.0
    end, limit = int(_WINDOW_S * fs), round(0.08 * fs)
    ahead = np.arange(end) / fs
    behind = -np.arange(size - shifted.size, 0, -1) / fs
    found: dict[str, list[float]] = {
        "c80": [],
        "ts": [],
        "c80 kept": [],
        "ts kept": [],
        "dropped": [],
    }
    for centre in _CENTRES:
        edges = [centre * 2.0 ** (-1 / 6), centre * 2.0 ** (1 / 6)]
        sections = signal.butter(5, edges, "bandpass", fs=fs, output="sos")
        gain = np.abs(fft.rfft(signal.sosfilt(sections, impulse), size))
        band = fft.irfft(spectrum * gain, size) ** 2
        after, before = band[:end], band[shifted.size :]
        energy, rung = float(np.sum(after)), float(np.sum(before))
        early = float(np.sum(after[:limit]))
        moment = float(np.dot(ahead, after))
        found["c80"].append(10.0 * math.log10(early / (energy - early)))
        found["ts"].append(moment / energy)
        found["c80 kept"].append(10.0 * math.log10((early + rung) / (energy - early)))
        found["ts kept"].append(
            (moment + float(np.dot(behind, before))) / (energy + rung)
        )
        found["dropped"].append(rung / (energy + rung))
    return {name: np.array(values) for name, values in found.items()}


@functools.cache
def _chains() -> tuple[dict[str, np.ndarray], ...]:
    """The chain of the toolbox over the six capsules of the committed record."""
    samples, fs = _record()
    return tuple(_chain(capsule, fs) for capsule in samples)


def _mean(chains: tuple[dict[str, np.ndarray], ...], name: str) -> np.ndarray:
    return np.asarray(np.mean([chain[name] for chain in chains], axis=0))


def test_the_sheet_is_a_chain_that_drops_what_rings_before_the_start() -> None:
    """C80 and TS of ``KHoriginalR1`` from the toolbox's chain, six capsules.

    Nothing of the library is in it. Within 0.05 dB and 0.5 ms in the 18
    bands; measured, 0.002 dB and 0.10 ms. The chain drops between 10 % and
    39 % of a band's energy in the mean of the capsules, what its filter of no
    phase puts before t = 0.
    """
    chains = _chains()
    np.testing.assert_allclose(
        _mean(chains, "c80"), _published("c80"), rtol=0.0, atol=0.05
    )
    np.testing.assert_allclose(
        _mean(chains, "ts"), _published("ts"), rtol=0.0, atol=0.5e-3
    )
    dropped = _mean(chains, "dropped")
    assert np.all((dropped > 0.05) & (dropped < 0.40)), dropped


def test_the_library_reads_the_chain_with_that_energy_kept() -> None:
    """With the energy before t = 0 kept, the chain reads the library's values.

    The means of the six capsules within one JND (1 dB, 10 ms) in the 18
    bands, measured 0.84 dB and 4.84 ms at most, and each capsule's Ts too,
    7.2 ms at most. Against the sheet itself the library's mean is beyond one
    JND of C80 in 16 of the 18 bands.
    """
    chains, library = _chains(), _per_capsule(_WINDOW_S)
    for name in ("c80", "ts"):
        kept = np.array([chain[f"{name} kept"] for chain in chains])
        off = rir_records.jnds(name, np.mean(library[name], axis=0), np.mean(kept, 0))
        assert np.all(np.abs(off) <= 1.0), (name, off)
    kept_ts = np.array([chain["ts kept"] for chain in chains])
    np.testing.assert_allclose(library["ts"], kept_ts, rtol=0.0, atol=0.010)
    raw = rir_records.jnds("c80", np.mean(library["c80"], axis=0), _published("c80"))
    assert np.count_nonzero(np.abs(raw) > 1.0) == 16


def test_the_raw_centre_times_of_the_capsules_against_the_sheet() -> None:
    """Ts of the committed record against the sheet itself, with no term added.

    One microphone against the mean of six of another chain: 73 of the 108
    cells lie within one JND (10 ms) and 13 of the 18 means. Read as the area
    under the early curve they were 68 and 12. One cell left it: the back
    capsule at 200 Hz, 9.85 ms under the sheet then and 10.37 ms now. Six
    entered, 125 Hz and 160 Hz of that capsule and 160 Hz of the four after
    it, and so did the mean at 160 Hz, 11.13 ms under the sheet then and
    9.69 ms now. Each capsule reads the chain with the energy before t = 0
    kept within one JND, that cell included
    (:func:`test_the_library_reads_the_chain_with_that_energy_kept`).
    """
    _assert_the_raw_centre_times(
        "Konzerthaus", _per_capsule(_WINDOW_S)["ts"], _published("ts")
    )


@pytest.mark.parametrize("hall", list(_HALLS))
def test_the_three_halls_read_the_same_way(hall: str) -> None:
    """The stage of each hall of the deposit, receiver R1, with no reverberation
    system on: the sheet from the toolbox's chain, and the library from the
    same chain with the energy before t = 0 kept.

    Measured: the sheet within 0.003 dB and 0.19 ms in 54 cells; the library's
    Ts within 7.2 ms in the 324 cells of the 18 capsules and its mean C80
    within 0.84 dB; the energy dropped, 6 % to 45 % of a band.

    Against the sheet itself, with no term added, 207 of the 324 cells lie
    within one JND and 35 of the 54 means, where the library's earlier reading,
    the area under the early curve, gave 197 and 33. Five cells and one mean
    left it, each by less than 0.4 ms (:data:`_TS_LEAVING_ONE_JND`): in the
    Sommertheater the front capsule at 100 Hz and at 1.6 kHz (5.79 ms and
    32.70 ms against 15.82 ms and 42.73 ms) and the bottom one at 100 Hz, in
    the Brahmssaal the right one at 500 Hz and the mean of the six at 1.25 kHz,
    and in the Konzerthaus the back one at 200 Hz. Fifteen cells entered, and
    the means at 160 Hz of the Konzerthaus and the Sommertheater and at 100 Hz
    of the Brahmssaal.
    """
    sheet, path = _HALLS[hall]
    samples, fs = rir_records.read_local(oracle_data.RIR_DETMOLD, path)
    deposit = oracle_data.resolve(oracle_data.RIR_DETMOLD).path
    assert deposit is not None
    cells = oracle_data.rirdata().xlsx_sheet(
        deposit / "SetA_SingleSources/Documentation/StageParameters.xlsx", sheet
    )
    centres = np.array([cells[f"A{row}"] for row in range(7, 25)], dtype=float)
    assert np.allclose(centres, rir_records.BANDS, rtol=0.06)
    chains = tuple(_chain(capsule, fs) for capsule in samples)
    end = int(_WINDOW_S * fs)
    read = [rir_records.room_measured(capsule[:end], fs) for capsule in samples]
    assert [list(keys) for _, keys in read] == [[]] * 6
    library = [result for result, _ in read]
    for name, column, close in (("c80", "E", 0.05), ("ts", "K", 0.5e-3)):
        stated = np.array([cells[f"{column}{row}"] for row in range(7, 25)], float)
        np.testing.assert_allclose(_mean(chains, name), stated, rtol=0.0, atol=close)
        measured = np.mean([getattr(result, name) for result in library], axis=0)
        off = rir_records.jnds(name, measured, _mean(chains, f"{name} kept"))
        assert np.all(np.abs(off) <= 1.0), (name, off)
    kept_ts = np.array([chain["ts kept"] for chain in chains])
    ts = np.array([result.ts for result in library])
    np.testing.assert_allclose(ts, kept_ts, rtol=0.0, atol=0.010)
    stated_ts = np.array([cells[f"K{row}"] for row in range(7, 25)], dtype=float)
    _assert_the_raw_centre_times(hall, ts, stated_ts)
