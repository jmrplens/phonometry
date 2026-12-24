#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Room parameters of the benchmark problems of the AIJ.

Source: the working group on the analysis of acoustical parameters of the
Architectural Institute of Japan, "Benchmark problems for acoustical
parameters", https://news-sv.aij.or.jp/kankyo/s24/benchmark/, copyright AIJ,
all rights reserved; see ``tests/data/rir/aij``. The site sets thirteen
problems; these are the ten that ask for room parameters, and A-21, B-31 and
B-32, which ask for STI, are not read. Each is an impulse response, 48 kHz,
and the values one to four of the group's members computed from it, per
octave from 125 Hz to 4 kHz. They are typed here as the pages show them;
rows a page keeps in HTML comments, withdrawn, are left out.

The library is held to the median of the members who give a value, within
one JND: 2.5 % for T20 and T30 in octave bands (ISO 3382-2:2008, 4.3.4 and
Annex A), 5 % for EDT, 1 dB for C80 and 10 ms for Ts (ISO 3382-1:2009,
Table A.1). Against each member alone that would be too narrow: the
library's EDT of C-11 lies 5.6 % under one member at 500 Hz and 5.4 % over
another at 125 Hz, and within 3.2 % of the median. Measured, the library
stands within 2.1 % of the median T30 in every band of A-11, A-12, A-13 and
C-11, and within 0.5 dB of C80 in every problem but C-11 at 125 Hz.

Four problems are read otherwise:

- B-11 is A-12 with a stationary background added, and the three members'
  T20 carry it: 7 % to 11 % over the decay A-12 holds without it. The
  library's T20 of B-11 is held to its T20 of A-12 instead. The fourth
  member, Hoshi, gives T30, 0.1 % under to 6.0 % over the library's T30 of
  A-12; the library reads no T30 of B-11, its bands truncated 37.4 to
  42.0 dB down, short of the 45 dB a T30 needs, which is a declined value
  like the T20 of B-12
  (``test_the_background_of_b11_leaves_t20_within_five_percent``).
- B-12 is the first 1.65 s of A-13 after 0.35 s of silence, its bands
  truncated 28.5 to 32.2 dB under their start. The library reads no T20
  there, where the members read 2.89 to 3.15 s: a T20 needs its curve 10 dB
  clear of -25 dB, and reading one from a shorter decay is a choice the
  library declines
  (``test_the_decay_b12_cuts_short_reads_no_t20``).
- C-11 at 125 Hz reads C80 1.55 dB and Ts 10.4 ms off the median. Both
  orders of the window and the filter were measured first: with a
  Butterworth band, the window first gives the library's value and the
  filter first moves it further off. Of the bands tried, an FIR band with
  the window first comes closest to the members, -1.82 dB at 2049 taps,
  still 0.35 dB under the median; the pages do not say which filter the
  members used. The skirts of that band alone move this cell by 1.6 dB, so
  it is held at two JNDs
  (``test_the_125_hz_octave_of_c11_is_decided_by_the_band_filter``).
- C-12, an echoic room, decays into its background, an offset of -130 on a
  peak of 23792, and its record is then gated to -94 dB at 9.6 s. The last tenth of the
  record holds what the gate leaves and no background (ISO 3382-1:2009,
  4.2.2.3), so the library reads the record as one that ends where its
  level falls, 9.533 s after its direct sound, and holds every parameter
  the page gives within one JND of the median, forward too
  (``test_the_record_of_c12_is_read_up_to_its_gate``).

The responses are kept locally, not committed; in CI these tests skip by
design.
"""

from __future__ import annotations

import functools
import hashlib
import math
import warnings
from typing import TYPE_CHECKING

import numpy as np
import oracle_data
import pytest
import reference_chains
import rir_records
from scipy import signal

from phonometry import room

if TYPE_CHECKING:
    from numpy.typing import NDArray

pytestmark = pytest.mark.xdist_group("rir-local")

#: The rate of every problem, Hz, and the octaves the pages give.
_FS = 48000.0
_CENTRES = tuple(125.0 * 2.0**k for k in range(6))

#: One JND per parameter, as ``("rel", x)`` or ``("abs", x)`` (module docstring).
_JND = {
    "t30": ("rel", 0.025),
    "t20": ("rel", 0.025),
    "edt": ("rel", 0.05),
    "c80": ("abs", 1.0),
    "ts": ("abs", 0.010),
}

#: The values each page shows, by problem, parameter and member, 125 Hz to
#: 4 kHz. T30 is read from -5 to -35 dB, T20 from -5 to -25 dB, as each page
#: states for its row.
_PUBLISHED: dict[str, dict[str, dict[str, tuple[float, ...]]]] = {
    "a11": {
        "t30": {
            "Okubo": (0.58, 0.45, 0.49, 0.51, 0.51, 0.51),
            "Miyazaki": (0.59, 0.45, 0.50, 0.50, 0.50, 0.51),
            "Hoshi": (0.58, 0.45, 0.49, 0.51, 0.51, 0.51),
        },
        "edt": {
            "Okubo": (0.38, 0.54, 0.48, 0.57, 0.50, 0.50),
            "Miyazaki": (0.37, 0.53, 0.48, 0.58, 0.51, 0.49),
        },
        "c80": {"Hoshi": (11.80, 9.72, 8.91, 8.09, 8.82, 9.43)},
        "ts": {
            "Hoshi": (0.032, 0.037, 0.038, 0.040, 0.038, 0.036),
            "Miyazaki": (0.039, 0.042, 0.040, 0.042, 0.038, 0.036),
            "Yairi": (0.033, 0.034, 0.038, 0.042, 0.035, 0.036),
        },
    },
    "a12": {
        "t30": {
            "Okubo": (1.50, 1.60, 1.58, 1.50, 1.50, 1.50),
            "Yasuda": (1.51, 1.60, 1.58, 1.50, 1.50, 1.50),
            "Miyazaki": (1.52, 1.60, 1.58, 1.50, 1.50, 1.50),
        },
        "edt": {
            "Okubo": (1.82, 1.30, 1.46, 1.53, 1.54, 1.56),
            "Yasuda": (1.82, 1.31, 1.46, 1.53, 1.54, 1.56),
            "Miyazaki": (1.84, 1.31, 1.48, 1.51, 1.51, 1.55),
        },
        "c80": {
            "Hoshi": (2.19, 1.24, 0.40, -0.60, 0.08, 0.53),
            "Miyazaki": (2.28, 1.17, 0.49, -0.60, 0.10, 0.51),
        },
        "ts": {
            "Hoshi": (0.106, 0.100, 0.109, 0.115, 0.112, 0.110),
            "Miyazaki": (0.110, 0.106, 0.110, 0.116, 0.112, 0.111),
        },
    },
    "a13": {
        "t30": {
            "Okubo": (3.00, 3.01, 2.88, 2.98, 2.97, 3.01),
            "Yasuda": (3.00, 3.01, 2.88, 2.98, 2.98, 3.01),
            "Miyazaki": (2.99, 3.02, 2.88, 2.97, 2.98, 3.01),
            "Yairi": (3.04, 2.92, 2.90, 2.98, 2.97, 3.00),
        },
        "edt": {
            "Okubo": (3.07, 2.88, 3.19, 2.94, 3.03, 3.05),
            "Yasuda": (3.07, 2.88, 3.19, 2.94, 3.03, 3.05),
            "Miyazaki": (3.20, 2.87, 3.21, 2.94, 3.05, 3.06),
        },
        "c80": {"Hoshi": (-2.43, -2.45, -3.57, -4.36, -3.82, -3.47)},
        "ts": {
            "Hoshi": (0.228, 0.202, 0.224, 0.224, 0.225, 0.223),
            "Miyazaki": (0.232, 0.210, 0.225, 0.224, 0.222, 0.223),
            "Yairi": (0.210, 0.219, 0.219, 0.217, 0.222, 0.223),
        },
    },
    "b11": {
        "t30": {"Hoshi": (1.53, 1.60, 1.63, 1.57, 1.58, 1.59)},
        "t20": {
            "Okubo": (1.62, 1.63, 1.73, 1.61, 1.63, 1.65),
            "Miyazaki": (1.63, 1.63, 1.74, 1.62, 1.63, 1.65),
            "Yairi": (1.62, 1.65, 1.71, 1.65, 1.65, 1.67),
        },
    },
    "b12": {
        "t20": {
            "Hoshi": (3.02, 3.14, 2.89, 2.91, 2.89, 2.93),
            "Miyazaki": (3.00, 3.15, 2.89, 2.89, 2.92, 2.92),
            "Okubo": (3.02, 3.14, 2.89, 2.91, 2.89, 2.93),
        },
    },
    "b21": {
        "c80": {
            "Hoshi": (11.26, 8.50, 8.72, 7.14, 8.00, 9.05),
            "Miyazaki": (11.21, 8.37, 8.59, 7.05, 7.97, 8.99),
        },
    },
    "b22": {
        "c80": {
            "Hoshi": (13.41, 11.19, 9.69, 8.60, 9.35, 10.24),
            "Miyazaki": (13.42, 11.14, 9.73, 8.45, 9.38, 10.20),
        },
    },
    "b23": {"c80": {"Hoshi": (11.71, 9.63, 8.67, 7.80, 8.58, 9.17)}},
    "c11": {
        "t30": {
            "Okubo": (1.80, 1.66, 1.72, 1.94, 1.98, 1.72),
            "Yasuda": (1.80, 1.69, 1.75, 1.98, 2.01, 1.74),
            "Miyazaki": (1.79, 1.66, 1.72, 1.94, 1.98, 1.70),
            "Yairi": (1.75, 1.67, 1.73, 1.93, 1.94, 1.76),
        },
        "edt": {
            "Okubo": (1.63, 1.93, 1.96, 1.93, 2.11, 1.72),
            "Yasuda": (1.63, 1.95, 1.87, 1.94, 2.13, 1.73),
            "Miyazaki": (1.58, 1.90, 1.86, 1.90, 2.12, 1.67),
            "Yairi": (1.64, 1.82, 1.87, 2.01, 2.03, 1.68),
        },
        "c80": {
            "Yasuda": (-1.52, -2.93, -1.29, -0.59, -1.98, -1.48),
            "Hoshi": (-1.47, -3.01, -1.31, -0.60, -1.96, -1.49),
            "Miyazaki": (-1.18, -3.06, -1.22, -0.61, -1.90, -1.49),
        },
        "ts": {
            "Hoshi": (0.131, 0.158, 0.140, 0.138, 0.155, 0.136),
            "Miyazaki": (0.139, 0.160, 0.137, 0.133, 0.153, 0.134),
        },
    },
    "c12": {
        "t30": {
            "Toyoda": (11.37, 10.42, 8.26, 6.43, 4.77, 3.57),
            "Okubo": (11.55, 10.38, 8.09, 6.33, 4.73, 3.45),
            "Miyazaki": (11.39, 10.44, 8.26, 6.42, 4.78, 3.44),
        },
        "edt": {
            "Okubo": (10.53, 10.15, 8.12, 6.08, 4.59, 3.13),
            "Miyazaki": (10.36, 10.21, 8.17, 6.09, 4.61, 3.11),
            "Yairi": (10.10, 9.88, 8.08, 6.23, 4.48, 3.39),
        },
        "c80": {
            "Hoshi": (-8.99, -8.75, -10.35, -7.59, -6.49, -3.60),
            "Miyazaki": (-9.11, -8.62, -10.25, -7.80, -6.41, -3.69),
        },
        "ts": {
            "Hoshi": (0.815, 0.777, 0.605, 0.457, 0.338, 0.219),
            "Miyazaki": (0.812, 0.778, 0.614, 0.460, 0.338, 0.223),
            "Yairi": (0.818, 0.759, 0.602, 0.456, 0.326, 0.242),
        },
    },
}

#: The warning each problem raises, by a phrase of it; none for the others.
_WARNS = {
    "b12": "rest on an extrapolated tail",
    "c12": "Every band is read as the record that ends 9.533 s after its direct sound",
}

#: The cells held at two JNDs, not one, and why (module docstring).
_C11_AT_125 = {("c11", "c80"): 0, ("c11", "ts"): 0}


@functools.cache
def _response(problem: str) -> NDArray[np.float64]:
    """The impulse response of ``problem``, as its page publishes it."""
    resolution = oracle_data.resolve(oracle_data.RIR_AIJ)
    if resolution.path is None:
        pytest.skip(rir_records.skip_reason(oracle_data.RIR_AIJ))
    relative = f"{problem}/{problem}.fb"
    pinned = oracle_data.rirdata().collections()["aij"].pins()[relative]
    raw = (resolution.path / relative).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == pinned, relative
    return np.frombuffer(raw, dtype="<f4").astype(np.float64)


@functools.cache
def _measured(
    problem: str, decay_filtering: str = "time_reversed"
) -> room.RoomAcousticsResult:
    """The library's octaves of ``problem``, with the warning it expects."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        result = room.room_parameters(
            _response(problem),
            _FS,
            limits=(125.0, 4000.0),
            fraction=1,
            decay_filtering=decay_filtering,
        )
    messages = [str(item.message) for item in caught]
    expected = _WARNS.get(problem)
    assert [expected in text for text in messages] == ([True] if expected else [])
    assert np.allclose(result.frequencies, _CENTRES, rtol=0.03)
    return result


def _median(problem: str, name: str) -> NDArray[np.float64]:
    return np.median(np.array(list(_PUBLISHED[problem][name].values())), axis=0)


def _jnds(name: str, measured: object, published: object) -> NDArray[np.float64]:
    kind, step = _JND[name]
    lib = np.asarray(measured, dtype=np.float64)
    ref = np.asarray(published, dtype=np.float64)
    return (lib / ref - 1.0) / step if kind == "rel" else (lib - ref) / step


#: The problems and parameters held to the median of the members.
_HELD = [
    (problem, name)
    for problem, parameters in _PUBLISHED.items()
    for name in parameters
    if problem not in ("b11", "b12")
]


@pytest.mark.parametrize(("problem", "name"), _HELD)
def test_the_library_reads_the_median_of_the_members(problem: str, name: str) -> None:
    """Within one JND of the median in every octave, and valid where it says.

    Two cells, C80 and Ts of C-11 at 125 Hz, are held at two JNDs and
    accounted for apart.
    """
    result = _measured(problem)
    deviation = _jnds(name, getattr(result, name), _median(problem, name))
    held = _C11_AT_125.get((problem, name))
    for i, jnd in enumerate(deviation):
        bound = 2.0 if i == held else 1.0
        assert abs(jnd) <= bound, (_CENTRES[i], jnd)
        if i == held:
            assert abs(jnd) > 1.0, (_CENTRES[i], jnd)
    if name in ("t30", "t20", "edt"):
        assert np.all(getattr(result, f"{name}_valid"))


def test_the_background_of_b11_leaves_t20_within_five_percent() -> None:
    """B-11 is A-12 and a stationary background; its T20 is that of A-12.

    The difference of the two records is white noise of one level over its
    three seconds. The library's T20 of B-11 stands within one JND of its T20
    of A-12 in five octaves, and 3.2 % under it at 125 Hz, past the 2.5 %
    taken here for one JND and within the 5 % of ISO 3382-1:2009, Table A.1.
    All six are marked valid: the decay of each starts 37 dB to 42 dB over the
    noise, where 5.3.2 asks for 35 dB, and at 125 Hz, whose product of
    bandwidth and T20 is 126, for 38 dB with the margin of that product. The
    members' T20 of B-11 read 7 % to 11 % over that, the background left in.
    Hoshi's T30 of B-11 reads 0.1 % under to 6.0 % over the library's T30 of
    A-12; the library reads none, each band truncated 37.4 to 42.0 dB down,
    short of the 45 dB a T30 needs.
    """
    clean, noisy = _response("a12"), _response("b11")
    rest = noisy - clean[: noisy.size]
    seconds = [
        float(np.std(rest[i : i + int(_FS)])) for i in range(0, rest.size, int(_FS))
    ]
    assert max(seconds) / min(seconds) < 1.02
    with_noise, without = _measured("b11"), _measured("a12")
    off = _jnds("t20", with_noise.t20, without.t20)
    assert np.all(with_noise.t20_valid)
    starts = np.asarray(with_noise.decay_range, dtype=float)
    assert np.all((starts > 37.0) & (starts < 42.5))
    np.testing.assert_allclose(off[1:], 0.0, atol=1.0)
    assert with_noise.t20[0] / without.t20[0] - 1.0 == pytest.approx(-0.032, abs=0.002)
    over = _median("b11", "t20") / np.asarray(without.t20) - 1.0
    assert np.all((over > 0.07) & (over < 0.115))
    assert np.all(np.isnan(with_noise.t30))
    level = np.asarray(with_noise.truncation_level, dtype=float)
    assert np.all((level > -42.5) & (level < -37.0))
    hoshi = np.array(_PUBLISHED["b11"]["t30"]["Hoshi"]) / np.asarray(without.t30)
    assert np.all((hoshi > 0.998) & (hoshi < 1.061))


def test_the_decay_b12_cuts_short_reads_no_t20() -> None:
    """B-12 is A-13 cut 1.65 s after it starts: declined, not a failure.

    Each band is truncated 28.5 to 32.2 dB under its start, short of the
    35 dB a T20 needs with the 10 dB the library keeps from a truncation.
    The members read 2.89 to 3.15 s; the library reads none, and still the
    EDT of A-13 within one JND of the members' median there, which needs
    10 dB.
    """
    cut, whole = _response("b12"), _response("a13")
    silence = round(0.35 * _FS)
    assert not np.any(cut[:silence])
    np.testing.assert_array_equal(cut[silence:], whole[: cut.size - silence])
    result = _measured("b12")
    assert np.all(np.isnan(result.t20))
    level = np.asarray(result.truncation_level, dtype=float)
    assert np.all((level > -32.5) & (level < -28.0))
    deviation = _jnds("edt", result.edt, _median("a13", "edt"))
    np.testing.assert_allclose(deviation, 0.0, atol=1.0)


def _fir_energy(part: NDArray[np.float64], taps: NDArray[np.float64]) -> float:
    """The energy of ``part`` through an FIR filter, all of its ringing kept."""
    return float(np.sum(signal.fftconvolve(part, taps) ** 2))


def _c80(early: float, late: float) -> float:
    return 10.0 * math.log10(early / late)


def test_the_125_hz_octave_of_c11_is_decided_by_the_band_filter() -> None:
    """C80 and Ts of C-11 at 125 Hz lie where its band filter puts them.

    Both orders, measured with a Butterworth octave of twelve poles: the
    window first reads C80 -2.87 dB, within 0.2 dB of the library's -3.02;
    the filter first reads -4.05. The members read -1.18 to -1.52. Of six
    FIR bands (Hamming), the window first, the one of 2049 taps comes
    closest at 125 Hz, -1.82 dB, 0.35 dB under the median; it reads C80
    within a quarter of one JND of the median in the other five octaves and
    Ts within 5 ms in all six, 135 ms at 125 Hz where the library's band of
    twelve poles reads 145.4 ms. From 257 to 8193 taps the same band reads
    -3.41 to -1.82 dB at 125 Hz, a spread of 1.6 dB, and moves no other
    octave by more than 0.4 dB. Which filter the members used, the pages do
    not say.
    """
    response = _response("c11")
    start = reference_chains.onset(response)
    ahead = round(0.001 * _FS)
    heard = response[start - ahead :]
    cut = ahead + round(0.08 * _FS)
    early, late = heard[:cut], heard[cut:]
    octave = reference_chains.octave(_CENTRES[0])
    band = reference_chains.BandFilter(octave, 12, _FS, int(2.0 * _FS))
    first = _c80(band.energy(early), band.energy(late))
    filtered = reference_chains.forward_band(response, _FS, octave, 12)[start:] ** 2
    after = _c80(
        float(np.sum(filtered[: cut - ahead])), float(np.sum(filtered[cut - ahead :]))
    )
    library = float(_measured("c11").c80[0])
    assert library == pytest.approx(-3.02, abs=0.01)
    assert first == pytest.approx(library, abs=0.2)
    assert after < first - 1.0
    published = _PUBLISHED["c11"]["c80"]
    assert min(values[0] for values in published.values()) > first + 1.2
    spans = []
    closest = 2049
    for taps in (257, 513, 1025, closest, 4097, 8193):
        c80 = []
        for centre in _CENTRES:
            kernel = signal.firwin(
                taps, reference_chains.octave(centre), pass_zero=False, fs=_FS
            )
            c80.append(_c80(_fir_energy(early, kernel), _fir_energy(late, kernel)))
            if taps == closest:
                rung = signal.fftconvolve(response, kernel)[(taps - 1) // 2 :]
                power = rung[start : response.size] ** 2
                ts = float(np.dot(np.arange(power.size) / _FS, power) / np.sum(power))
                assert abs(ts - _median("c11", "ts")[_CENTRES.index(centre)]) < 0.005
        spans.append(c80)
        if taps == closest:
            off = np.array(c80) - _median("c11", "c80")
            assert off[0] == pytest.approx(-0.35, abs=0.02)
            np.testing.assert_allclose(off[1:], 0.0, atol=0.25)
    at_125 = np.abs(np.array([c80[0] for c80 in spans]) - _median("c11", "c80")[0])
    assert int(np.argmin(at_125)) == 3
    low, high = np.min(spans, axis=0), np.max(spans, axis=0)
    assert high[0] - low[0] == pytest.approx(1.59, abs=0.02)
    assert np.all(high[1:] - low[1:] < 0.41)


@pytest.mark.parametrize("decay_filtering", ["time_reversed", "forward"])
def test_the_record_of_c12_is_read_up_to_its_gate(decay_filtering: str) -> None:
    """C-12 reads T20 and T30 in every octave, forward as time-reversed.

    The record holds an offset of -130 on a peak of 23792, its decay falls
    under that offset 5 s after its direct sound, and the gate takes both
    down 9.6 s on. Read on the tenth after the gate, it stopped 9.625 s after
    its direct sound with every curve 30.1 dB down, and read no T20 and no
    T30. It is read to 9.533 s, where the level it held falls, on the offset
    of the record read to there. The 125 Hz octave, still decaying at the
    gate, is truncated 51.0 dB under its start (50.8 dB forward), past the
    45 dB a T30 keeps clear of. The file cut by hand 9.5 s after its direct
    sound reads the same, no word raised: T20 and T30 within 0.3 %, C80
    within 0.001 dB. The pages give no T20 of C-12.
    """
    result = _measured("c12", decay_filtering)
    for name in ("t30", "edt", "c80", "ts"):
        deviation = _jnds(name, getattr(result, name), _median("c12", name))
        np.testing.assert_allclose(deviation, 0.0, atol=1.0, err_msg=name)
    assert np.all(result.t20_valid)
    assert np.all(result.t30_valid)
    assert np.all(result.edt_valid)
    level = {"time_reversed": -50.97, "forward": -50.83}[decay_filtering]
    assert result.truncation_level[0] == pytest.approx(level, abs=0.01)

    response = _response("c12")
    cut = reference_chains.onset(response) + round(9.5 * _FS)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        by_hand = room.room_parameters(
            response[:cut],
            _FS,
            limits=(125.0, 4000.0),
            fraction=1,
            decay_filtering=decay_filtering,
        )
    np.testing.assert_allclose(result.t20, by_hand.t20, rtol=0.003)
    np.testing.assert_allclose(result.t30, by_hand.t30, rtol=0.003)
    np.testing.assert_allclose(result.c80, by_hand.c80, atol=0.001)
