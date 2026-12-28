#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Room acoustic parameters of three rooms against the BRAS evaluation.

Source: F. Brinkmann, L. Aspöck, D. Ackermann, R. Opdam, M. Vorländer and
S. Weinzierl, "BRAS - Benchmark for Room Acoustical Simulation", DepositOnce,
TU Berlin, version 3, DOI 10.14279/depositonce-6726.3, CC BY-SA 4.0; see
``tests/data/rir/bras``. Scene CR2 is the seminar room of RWTH Aachen
(145 m3), scene CR4 the large auditorium and scene CR3 the chamber music hall,
which is not committed and is read where the full set is at hand; each was
measured with an omnidirectional dodecahedron at two positions and a diffuse-field capsule at
five. The deposit's script ``calculateRoomAcousticParameters.m`` reads the ten
responses of a scene with the ITA-Toolbox, takes the arithmetic mean of each
parameter over the ten (``ita_mean``) and writes it per third octave to
``Evaluation_<scene>_{EDT,T20,C80,D50}.txt``, which ``expected.json``
transcribes. This is a second software (ITA, beside the IRIS of the
St. Nicholas oracle) for EDT, C80 and D50. The files hold the mean of a room,
and are not the values of a response: one response read by the toolbox itself
stands within one JND of them in 231 of the 540 EDT of the three scenes, 370 of
the T20, 277 of the C80 and 221 of the D50, and the library's in 231, 358, 270
and 221 (``test_one_response_of_the_chain_is_as_far_from_the_room_mean``).

The library's parameters of each response, averaged the same way, are held to
one JND (``rir_records.JND``) per third octave from 100 Hz to 5 kHz: Table A.1
of ISO 3382-1:2009 for EDT, C80 and D50, and 5 % for T20 by ISO 3382-2:2008,
4.3.4. The deposit prints its band at 160 Hz as 155. Measured:

- CR2: T20 within 0.17 JND in every band, C80 within 0.91, D50 within 0.84,
  EDT within 0.56 but at 100 Hz, where the library's mean reads 1.345 s
  against 1.272 s (1.15 JND). That band is held at three JNDs. Its D50 at
  100 Hz is the mean of nine responses: in that of LS1 and MP5 the cut at
  50 ms delivers of itself 0.52 of what the band holds, and the library gives
  no D50 there. With the 0.393 it would read, the mean is 0.3999, and without
  it 0.4006; the sheet gives 0.3585;
- CR4: EDT within 0.63 JND and T20 within 0.16 in every band. C80 is within
  one JND but at 100 Hz (2.75 JND) and 125 Hz (1.29), and D50 but at 100 Hz
  (3.61), 125 Hz (1.39), 400 Hz (1.12), 500 Hz (1.32), 630 Hz (1.07) and
  1 kHz (1.18), the library reading more early energy than ITA in each; those
  cells are held at four JNDs;
- CR3: EDT and T20 within one JND in every band, C80 but at 100 Hz (1.79 JND)
  and 125 Hz (1.03), and D50 but at 100 Hz (2.10) and 125 Hz (1.04), held at
  three JNDs.

With every one of the ten flagged valid, that is 53 of the 54 EDT and 53 of the
54 T20 (at 100 Hz in CR2 one of the ten is not), 50 of the 54 C80 and 46 of the
54 D50. The deposit's mean stays that of its ten. Each cell beyond one JND is
asserted to lie beyond it, so the list cannot go stale.

All thirteen come from the order in which the toolbox works, and none from the
library's filter or its background. The toolbox moves the start of the
response to t = 0, filters the whole of it with a modulus and no phase, drops
what that filter rings before t = 0, and divides the band into its early and
late parts afterwards. That chain, written in ``reference_chains`` from its
description, gives the four files of each of the three scenes within 0.003 JND in
their 18 bands (``test_the_published_values_are_those_of_the_chain_of_the_toolbox``).
ISO 3382-1:2009, A.3.4 divides the response first and filters each part after
it. With that order, and with the filter, the background and the tail of the
toolbox unchanged, the chain reads what the library reads, within 0.13 dB of
C80, 0.19 JND of D50 and 0.28 JND of EDT in the mean of a scene, but for the EDT
of CR3 at 100 Hz (0.72)
(``test_the_library_reads_the_chain_with_its_windows_cut_first``). What the
chain drops before t = 0 is 1 % to 16 % of the energy of a band in CR4 and at
most 10 % in CR2 (``test_the_energy_the_chain_drops_before_the_start``). Each
response reads what the library says it reads, written again apart from it
(``test_each_response_reads_the_library_s_own_definition``), but for one T30 that
a later level moves (``test_a_later_level_reads_as_a_long_valid_t30``).
"""

from __future__ import annotations

import functools
import json
import math

import numpy as np
import oracle_data
import pytest
import reference_chains
import rir_records

#: The tests share one measurement of the responses on one worker (rule T19).
pytestmark = pytest.mark.xdist_group("rir-bras")

_EXPECTED = json.loads(
    (rir_records.RIR / "bras" / "expected.json").read_text(encoding="utf-8")
)

#: The scenes, as ``expected.json`` keys the two that are committed.
_SCENES = ("CR2", "CR3", "CR4")
#: The scene read from the full local set (module docstring).
_LOCAL_SCENE = "CR3"
_LOCAL_RESPONSE = (
    "scenes/CR3 medium room (chamber music hall)/RIRs/wav/"
    "CR3_RIR_LS{}_MP{}_Dodecahedron.wav"
)
_LOCAL_TABLE = (
    "additional/4 Additional data/Room acoustic parameters/data/Evaluation_CR3_{}.txt"
)
#: Source and receiver of the ten responses of a scene, in order.
_POSITIONS = tuple((source, mp) for source in (1, 2) for mp in range(1, 6))

#: The deposit prints D50 in percent.
_D50_PERCENT = 100.0

#: The cells beyond one JND (module docstring), and the outer bound, by scene.
_BEYOND_ONE_JND: dict[str, dict[str, tuple[int, ...]]] = {
    "CR2": {"edt": (100,)},
    "CR3": {"c80": (100, 125), "d50": (100, 125)},
    "CR4": {"c80": (100, 125), "d50": (100, 125, 400, 500, 630, 1000)},
}
_OUTER_JNDS = {"CR2": 3.0, "CR3": 3.0, "CR4": 4.0}

#: The cells the library gives of fewer than the ten responses, and of how many
#: (module docstring).
_HELD_OF_TEN = {("CR2", "d50", 100): 9}

#: What the analysis of one response warns of: the C50 and D50 it does not give at
#: 100 Hz.
_ADVISORIES = {
    ("CR2", 1, 5): [
        "RoomAcousticsWarning: The # Hz band holds too little beside the rest of the "
        "response to read C# and D#"
    ]
}
#: The quantities the deposit prints, as the library names them, and the flags.
_PRINTED = ("edt", "t20", "c80", "d50")
_READ = (*_PRINTED, "t30", "edt_valid", "t20_valid", "t30_valid")


def _response(scene: str, source: int, receiver: int) -> tuple[np.ndarray, float]:
    """A dodecahedron response of ``scene``, committed or of the full local set."""
    if scene == _LOCAL_SCENE:
        return rir_records.read_local(
            oracle_data.RIR_BRAS, _LOCAL_RESPONSE.format(source, receiver)
        )
    return rir_records.read(
        f"bras/{scene}_RIR_LS{source}_MP{receiver}_Dodecahedron.wav"
    )


@functools.cache
def _library(scene: str) -> dict[str, np.ndarray]:
    """What :data:`_READ` names of each response of ``scene``, responses by rows."""
    values: dict[str, list[np.ndarray]] = {name: [] for name in _READ}
    for source, receiver in _POSITIONS:
        ir, fs = _response(scene, source, receiver)
        result, keys = rir_records.room_measured(ir, fs)
        position = (scene, source, receiver)
        assert keys == _ADVISORIES.get(position, []), position
        assert np.allclose(result.frequencies, rir_records.BANDS, rtol=0.06)
        for name, found in values.items():
            found.append(np.asarray(getattr(result, name), dtype=float))
    return {name: np.array(found) for name, found in values.items()}


@functools.cache
def _means(scene: str) -> dict[str, np.ndarray]:
    """The mean of each parameter over the responses it is given of.

    The ten of a scene, but for the cells of ``_HELD_OF_TEN``, whose count is
    asserted.
    """
    library = _library(scene)
    for name in _PRINTED:
        given = np.count_nonzero(np.isfinite(library[name]), axis=0).tolist()
        assert given == [
            _HELD_OF_TEN.get((scene, name, band), 10) for band in rir_records.BANDS
        ], name
    return {name: np.nanmean(library[name], axis=0) for name in _PRINTED}


@functools.cache
def _table(scene: str, parameter: str) -> tuple[np.ndarray, np.ndarray]:
    """The bands and the values of an evaluation file, as the deposit prints them."""
    if scene != _LOCAL_SCENE:
        cells = _EXPECTED[scene][parameter]
        centres = np.array([float(band) for band in cells])
        return centres, np.array([cell["value"] for cell in cells.values()])
    _response(scene, 1, 1)
    deposit = oracle_data.resolve(oracle_data.RIR_BRAS).path
    assert deposit is not None
    text = (deposit / _LOCAL_TABLE.format(parameter)).read_text(encoding="utf-8")
    bands, values = (np.array(line.split(","), dtype=float) for line in text.split())
    return bands, values


def _published(scene: str, parameter: str) -> np.ndarray:
    """The deposit's values in the library's bands, by nearest centre.

    In the library's units: the deposit prints D50 in percent.
    """
    centres, values = _table(scene, parameter)
    found = np.array(
        [values[int(np.argmin(np.abs(centres - band)))] for band in rir_records.BANDS]
    )
    return found / _D50_PERCENT if parameter == "D50" else found


@pytest.mark.parametrize("parameter", ["EDT", "T20", "C80", "D50"])
@pytest.mark.parametrize("scene", _SCENES)
def test_the_mean_of_the_ten_responses_is_the_published_one(
    scene: str, parameter: str
) -> None:
    """Each parameter of a scene, in the 18 bands (module docstring).

    The library's mean is that of the responses it gives a value of: ten, but
    for the D50 at 100 Hz in CR2, which is that of nine.
    """
    name = parameter.lower()
    measured = _means(scene)[name]
    deviation = rir_records.jnds(name, measured, _published(scene, parameter))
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
        centres, _ = _table(scene, parameter)
        for band in rir_records.BANDS:
            nearest = centres[int(np.argmin(np.abs(centres - band)))]
            assert abs(nearest / band - 1.0) < 0.06, (scene, parameter, band, nearest)


# ---------------------------------------------------------------------------
# The chain of the toolbox (module docstring)
# ---------------------------------------------------------------------------

#: Exact centres of the toolbox's one-third octaves, 1000 2^(k/3) Hz.
_CENTRES = tuple(1000.0 * 2.0 ** (k / 3.0) for k in range(-10, 8))
#: What a window keeps ahead of the start of the response, s.
_GUARD_S = 0.001
#: How close the library stands to the chain with its windows cut first, JNDs.
#: EDT is held at 0.3. The curve cut first is taken from 0 dB at t = 0; taken
#: from 0 dB 1 ms earlier, where the window of the library opens, it moves
#: the EDT of a band by up to 0.1 JND, and the library stands 0.267 JND from
#: it at most in CR2 and 0.256 in CR4, against 0.280 and 0.158 here. Neither
#: start holds both scenes to a quarter.
#: In CR3 the mean at 100 Hz is 0.72 JND from it, and the others within 0.26.
_FIRST_JNDS = {"EDT": 0.3, "C80": 0.25, "D50": 0.25}
_CR3_EDT_AT_100 = 0.75


def _chain(ir: np.ndarray, fs: float, centre: float, nominal: int) -> dict[str, float]:
    """One band of one response by the chain of the toolbox.

    ``EDT``, ``T20`` (s), ``C80`` (dB) and ``D50`` (a fraction) as the toolbox
    reads them; the first, third and fourth again with the windows cut before
    the filter (``... first``); and the share of the band's energy the chain
    drops before t = 0.
    """
    found = reference_chains.toolbox_band(ir, fs, centre, float(nominal))
    start, crossing, tail = found.start, found.crossing, found.tail
    curve = found.curve_db()
    times = reference_chains.toolbox_decay_times(found, fs)
    late80 = 10.0 ** (curve[round(0.08 * fs)] / 10.0)
    values = {
        "EDT": times["edt"],
        "T20": times["t20"],
        "C80": 10.0 * math.log10(1.0 / late80 - 1.0),
        "D50": 1.0 - 10.0 ** (curve[round(0.05 * fs)] / 10.0),
    }
    ahead = min(round(_GUARD_S * fs), start)
    heard = ir[start - ahead : start + crossing]
    band_filter = reference_chains.toolbox_filter(centre, fs)
    parts = {}
    for limit in (0.05, 0.08):
        cut = ahead + round(limit * fs)
        early, late = heard[:cut], heard[cut:]
        parts[limit] = band_filter.energy(early), band_filter.energy(late) + tail
    values["D50 first"] = parts[0.05][0] / sum(parts[0.05])
    values["C80 first"] = 10.0 * math.log10(parts[0.08][0] / parts[0.08][1])
    from_start = band_filter.curve_db(heard, tail)[ahead:]
    values["EDT first"] = reference_chains.line_time(
        from_start - from_start[0], fs, 0.0, -10.0
    )
    values["dropped"] = found.dropped()
    values.update(_own(ir, fs, nominal, found))
    return values


def _own(
    ir: np.ndarray, fs: float, nominal: int, found: reference_chains.ToolboxBand
) -> dict[str, float]:
    """The band as the library defines it, written again (``own ...``).

    Twelve poles between edges of base ten, up to the crossing of the toolbox and
    with its tail.
    """
    step = rir_records.BANDS.index(nominal) - 10
    centre = 1000.0 * 10.0 ** (step / 10.0)
    stop = found.start + found.crossing
    ahead = reference_chains.own_ahead(ir, fs)
    heard = reference_chains.own_window(ir, fs, stop)
    band_filter = reference_chains.own_filter(centre, fs)
    parts = {}
    for limit in (0.05, 0.08):
        cut = ahead + round(limit * fs)
        late = band_filter.energy(heard[cut:]) + found.tail
        parts[limit] = band_filter.energy(heard[:cut]), late
    curve = reference_chains.own_curve(ir, fs, centre, stop, found.tail)
    t20, t30 = reference_chains.own_reverberation(ir, fs, centre, stop, found.tail)
    return {
        "own edt": reference_chains.own_early_line(curve, fs, ahead),
        "own t20": t20,
        "own t30": t30,
        "own c80": 10.0 * math.log10(parts[0.08][0] / parts[0.08][1]),
        "own d50": parts[0.05][0] / sum(parts[0.05]),
    }


@functools.cache
def _chains(scene: str) -> dict[str, np.ndarray]:
    """What :func:`_chain` reads of each response of ``scene``, responses by rows."""
    rows = []
    for source, receiver in _POSITIONS:
        ir, fs = _response(scene, source, receiver)
        rows.append(
            [
                _chain(ir, fs, centre, band)
                for centre, band in zip(_CENTRES, rir_records.BANDS, strict=True)
            ]
        )
    return {
        name: np.array([[cell[name] for cell in row] for row in rows])
        for name in rows[0][0]
    }


def _chain_means(scene: str) -> dict[str, np.ndarray]:
    """The mean of :func:`_chains` over the ten responses, per band."""
    return {name: np.mean(cells, axis=0) for name, cells in _chains(scene).items()}


@pytest.mark.parametrize("parameter", ["EDT", "T20", "C80", "D50"])
@pytest.mark.parametrize("scene", _SCENES)
def test_the_published_values_are_those_of_the_chain_of_the_toolbox(
    scene: str, parameter: str
) -> None:
    """The mean of the ten responses by the chain, against the deposit's file.

    Nothing of the library is in it. Within 0.05 JND in the 18 bands;
    measured, 0.0027 JND at most in T20, 0.0014 in EDT and 0.0001 in C80 and
    D50.
    """
    published = _published(scene, parameter)
    chain = _chain_means(scene)[parameter]
    deviation = rir_records.jnds(parameter.lower(), chain, published)
    np.testing.assert_allclose(deviation, 0.0, atol=0.05)


@pytest.mark.parametrize("parameter", ["EDT", "C80", "D50"])
@pytest.mark.parametrize("scene", _SCENES)
def test_the_library_reads_the_chain_with_its_windows_cut_first(
    scene: str, parameter: str
) -> None:
    """The order alone takes the sheet to the library (ISO 3382-1:2009, A.3.4).

    The filter, the background, the crossing and the tail are the toolbox's in
    both. The mean of the ten responses within a quarter of one JND in the 18
    bands, and 0.3 JND in EDT, whose start moves it by about 0.1 JND
    (``_FIRST_JNDS``); measured, 0.28 JND at most in EDT, 0.13 in C80 and
    0.19 in D50. The EDT of CR3 at 100 Hz is held apart: 0.72 JND. The library
    gives the D50 at 100 Hz of nine responses of CR2, and the chain that of ten.
    Each cell the library holds beyond one JND of the sheet, this reading holds
    beyond it too.
    """
    name = parameter.lower()
    first = _chain_means(scene)[f"{parameter} first"]
    deviation = rir_records.jnds(name, _means(scene)[name], first)
    if (scene, name) == (_LOCAL_SCENE, "edt"):
        assert _FIRST_JNDS["EDT"] < abs(deviation[0]) <= _CR3_EDT_AT_100
        deviation = deviation[1:]
    np.testing.assert_allclose(deviation, 0.0, atol=_FIRST_JNDS[parameter])
    published = _published(scene, parameter)
    off = rir_records.jnds(name, first, published)
    for band in _BEYOND_ONE_JND[scene].get(name, ()):
        assert off[rir_records.BANDS.index(band)] > 1.0, band


def test_the_energy_the_chain_drops_before_the_start() -> None:
    """What a filter with no phase rings before t = 0, dropped with the sheet.

    A share of the band's energy, in the mean of the ten responses: 15.9 % at
    100 Hz and 10.5 % at 1.6 kHz in the auditorium, at least 1 % in its every
    band, and at most 10.2 %, at 160 Hz, in the seminar room.
    """
    auditorium, seminar = (_chain_means(scene)["dropped"] for scene in ("CR4", "CR2"))
    assert auditorium[0] == pytest.approx(0.159, abs=0.002)
    assert auditorium[rir_records.BANDS.index(1600)] == pytest.approx(0.105, abs=0.002)
    assert float(np.min(auditorium)) > 0.01
    assert int(np.argmax(seminar)) == rir_records.BANDS.index(160)
    assert float(np.max(seminar)) == pytest.approx(0.102, abs=0.002)


#: The cells of the ten single responses within one JND of the deposit's mean, of
#: 180: by the chain of the toolbox, and by the library where it is flagged valid.
_SINGLE_WITHIN_ONE_JND = {
    "CR2": {"EDT": (75, 76), "T20": (119, 116), "C80": (111, 109), "D50": (97, 91)},
    "CR3": {"EDT": (74, 77), "T20": (118, 115), "C80": (99, 93), "D50": (66, 72)},
    "CR4": {"EDT": (82, 78), "T20": (133, 127), "C80": (67, 68), "D50": (58, 58)},
}


@pytest.mark.parametrize("parameter", ["EDT", "T20", "C80", "D50"])
@pytest.mark.parametrize("scene", _SCENES)
def test_one_response_of_the_chain_is_as_far_from_the_room_mean(
    scene: str, parameter: str
) -> None:
    """The mean of a room is not the value of any of its responses.

    The toolbox's own chain on one response stands within one JND of the files it
    wrote in a third to three quarters of the bands, and the library in as many:
    the two counts differ by no more than 10 of 180. A share of single responses
    within one JND of these files measures the spread of the positions and says
    nothing of the software that read them.
    """
    name = parameter.lower()
    published = _published(scene, parameter)
    library = _library(scene)
    flagged = library.get(f"{name}_valid", np.ones_like(library[name])) > 0.5
    chain = np.abs(rir_records.jnds(name, _chains(scene)[parameter], published)) <= 1.0
    read = np.abs(rir_records.jnds(name, library[name], published)) <= 1.0
    counts = int(np.count_nonzero(chain)), int(np.count_nonzero(read & flagged))
    assert counts == _SINGLE_WITHIN_ONE_JND[scene][parameter]
    assert abs(counts[0] - counts[1]) <= 10


#: The T30 a later level moves, by scene: the position of the response in
#: ``_POSITIONS`` and the band.
_LATER_LEVEL = {"CR2": (_POSITIONS.index((2, 2)), rir_records.BANDS.index(160))}


@pytest.mark.parametrize("scene", _SCENES)
def test_each_response_reads_the_library_s_own_definition(scene: str) -> None:
    """Every response and band against the definition written again (:func:`_own`).

    EDT within 0.25 JND, C80 within 0.05 dB, D50 within 0.001, and the T20 and
    T30 flagged valid within 0.55 JND. Measured: 0.11 JND, 0.025 dB, 0.0002,
    0.51 JND and 0.42 JND at most in the 540 cells of the three scenes, but for
    the T30 of :data:`_LATER_LEVEL`.
    """
    library, again = _library(scene), _chains(scene)
    edt = rir_records.jnds("edt", library["edt"], again["own edt"])
    np.testing.assert_allclose(edt, 0.0, atol=0.25)
    np.testing.assert_allclose(library["c80"], again["own c80"], rtol=0.0, atol=0.05)
    given = np.isfinite(library["d50"])
    assert np.count_nonzero(~given) == sum(key[0] == scene for key in _HELD_OF_TEN)
    np.testing.assert_allclose(
        library["d50"][given], again["own d50"][given], rtol=0.0, atol=0.001
    )
    for name in ("t20", "t30"):
        flagged = library[f"{name}_valid"] > 0.5
        off = np.abs(rir_records.jnds(name, library[name], again[f"own {name}"]))
        if name == "t30" and scene in _LATER_LEVEL:
            assert off[_LATER_LEVEL[scene]] > 1.0
            flagged[_LATER_LEVEL[scene]] = False
        assert float(np.max(off[flagged])) <= 0.55, name


def test_a_later_level_reads_as_a_long_valid_t30() -> None:
    """A declared hazard: 160 Hz of LS2 and MP2 in the seminar room.

    The band falls 45 dB to 49 dB in 1.1 s, comes back to -36 dB at 1.3 s and
    holds -40 dB to -42 dB until 1.9 s, which the line of T30 takes for its
    decay. The library reads
    2.119 s, flagged valid and with no advisory, where the definition written
    again up to the toolbox's crossing reads 1.271 s, the T20 of the same band is
    1.241 s and the T30 of the other four positions of that source are 1.13 s to
    1.33 s. What shows it is the curve: a curvature of 70.8 % and a non-linearity
    of 103 permille, over the 10 % and the 10 permille of ISO 3382-2:2008, B.3
    and B.2, and under the 300 permille from which the library withholds the flag.
    """
    ir, fs = _response("CR2", 2, 2)
    result, keys = rir_records.room_measured(ir, fs)
    row, band = _LATER_LEVEL["CR2"]
    assert keys == []
    assert result.t30_valid[band]
    assert result.t30[band] == pytest.approx(2.119, abs=0.005)
    assert result.t20[band] == pytest.approx(1.241, abs=0.005)
    assert _chains("CR2")["own t30"][row, band] == pytest.approx(1.271, abs=0.005)
    others = np.delete(_library("CR2")["t30"][5:, band], row - 5)
    np.testing.assert_allclose(sorted(others), [1.127, 1.275, 1.302, 1.330], atol=5e-3)
    assert result.curvature[band] == pytest.approx(70.8, abs=0.5)
    assert result.nonlinearity_t30 is not None
    assert result.nonlinearity_t30[band] == pytest.approx(103.4, abs=0.5)
