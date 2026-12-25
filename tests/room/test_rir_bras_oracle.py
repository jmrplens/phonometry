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
  cells are held at four JNDs.

The deposit's mean stays that of its ten. Each cell beyond one JND is asserted to lie beyond it, so the list cannot go
stale.

All nine come from the order in which the toolbox works, and none from the
library's filter or its background. The toolbox moves the start of the
response to t = 0, filters the whole of it with a modulus and no phase, drops
what that filter rings before t = 0, and divides the band into its early and
late parts afterwards. That chain, written in ``reference_chains`` from its
description, gives the four files of each scene within 0.003 JND in their
18 bands (``test_the_published_values_are_those_of_the_chain_of_the_toolbox``).
ISO 3382-1:2009, A.3.4 divides the response first and filters each part after
it. With that order, and with the filter, the background and the tail of the
toolbox unchanged, the chain reads what the library reads, within 0.13 dB of
C80, 0.19 JND of D50 and 0.28 JND of EDT in the mean of a scene
(``test_the_library_reads_the_chain_with_its_windows_cut_first``). What the
chain drops before t = 0 is 1 % to 16 % of the energy of a band in CR4 and at
most 10 % in CR2 (``test_the_energy_the_chain_drops_before_the_start``).
"""

from __future__ import annotations

import functools
import json
import math

import numpy as np
import pytest
import reference_chains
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

#: The cells the library gives of fewer than the ten responses, and of how many
#: (module docstring).
_HELD_OF_TEN = {("CR2", "d50", 100): 9}

#: What the analysis of one response warns of: the C50, D50 and Ts it does not give
#: at 100 Hz.
_ADVISORIES = {
    "bras/CR2_RIR_LS1_MP5_Dodecahedron.wav": [
        "RoomAcousticsWarning: The # Hz band holds too little beside the rest of the "
        "response to read C#"
    ]
}


def _files(scene: str) -> tuple[str, ...]:
    return tuple(
        f"bras/{scene}_RIR_LS{source}_MP{receiver}_Dodecahedron.wav"
        for source in (1, 2)
        for receiver in range(1, 6)
    )


@functools.cache
def _means(scene: str) -> dict[str, np.ndarray]:
    """The mean of each parameter over the responses it is given of.

    The ten of a scene, but for the cells of ``_HELD_OF_TEN``, whose count is
    asserted.
    """
    values: dict[str, list[np.ndarray]] = {"edt": [], "t20": [], "c80": [], "d50": []}
    for relative in _files(scene):
        ir, fs = rir_records.read(relative)
        result, keys = rir_records.room_measured(ir, fs)
        assert keys == _ADVISORIES.get(relative, []), relative
        assert np.allclose(result.frequencies, rir_records.BANDS, rtol=0.06)
        for name, found in values.items():
            found.append(np.asarray(getattr(result, name), dtype=float))
    for name, found in values.items():
        given = np.count_nonzero(np.isfinite(found), axis=0).tolist()
        assert given == [
            _HELD_OF_TEN.get((scene, name, band), 10) for band in rir_records.BANDS
        ], name
    return {name: np.nanmean(found, axis=0) for name, found in values.items()}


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
    """Each parameter of a scene, in the 18 bands (module docstring).

    The library's mean is that of the responses it gives a value of: ten, but
    for the D50 at 100 Hz in CR2, which is that of nine.
    """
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
_FIRST_JNDS = {"EDT": 0.3, "C80": 0.25, "D50": 0.25}


def _chain(ir: np.ndarray, fs: float, centre: float, nominal: int) -> dict[str, float]:
    """One band of one response by the chain of the toolbox.

    ``EDT``, ``T20`` (s), ``C80`` (dB) and ``D50`` (a fraction) as the toolbox
    reads them; the first, third and fourth again with the windows cut before
    the filter (``... first``); and the share of the band's energy the chain
    drops before t = 0.
    """
    start = reference_chains.start_of_response(ir)
    shifted = np.concatenate([ir[start:], np.zeros(start)])
    band, rung = reference_chains.band_with_no_phase(shifted, fs, centre)
    # The toolbox keeps an even number of samples of the moved response.
    band = band[: ir.size - start - start % 2]
    found = reference_chains.background(band, fs, float(nominal))
    tail = reference_chains.tail_energy(found, fs)
    crossing = round(found.crossing_s * fs)
    curve = reference_chains.decay_curve_db(band[: crossing + 1], tail)
    late80 = 10.0 ** (curve[round(0.08 * fs)] / 10.0)
    values = {
        "EDT": reference_chains.line_time(curve, fs, 0.0, -10.0),
        "T20": reference_chains.line_time(curve, fs, -5.0, -25.0),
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
    before = float(np.sum(rung**2))
    values["dropped"] = before / (before + float(np.sum(band**2)))
    return values


@functools.cache
def _chain_means(scene: str) -> dict[str, np.ndarray]:
    """The mean over the ten responses of what :func:`_chain` reads, per band."""
    responses = [rir_records.read(relative) for relative in _files(scene)]
    rows = [
        [
            _chain(ir, fs, centre, band)
            for centre, band in zip(_CENTRES, rir_records.BANDS, strict=True)
        ]
        for ir, fs in responses
    ]
    return {
        name: np.mean([[cell[name] for cell in row] for row in rows], axis=0)
        for name in rows[0][0]
    }


@pytest.mark.parametrize("parameter", ["EDT", "T20", "C80", "D50"])
@pytest.mark.parametrize("scene", _SCENES)
def test_the_published_values_are_those_of_the_chain_of_the_toolbox(
    scene: str, parameter: str
) -> None:
    """The mean of the ten responses by the chain, against the deposit's file.

    Nothing of the library is in it. Within 0.05 JND in the 18 bands;
    measured, 0.0027 JND at most in T20, 0.0012 in EDT and 0.0001 in C80 and
    D50.
    """
    published = _published(scene, parameter)
    if parameter == "D50":
        published = published / _D50_PERCENT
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
    0.19 in D50. The library gives the D50 at 100 Hz of nine responses of CR2,
    and the chain that of ten. Each cell the library holds beyond one JND of the sheet,
    this reading holds beyond it too.
    """
    name = parameter.lower()
    first = _chain_means(scene)[f"{parameter} first"]
    deviation = rir_records.jnds(name, _means(scene)[name], first)
    np.testing.assert_allclose(deviation, 0.0, atol=_FIRST_JNDS[parameter])
    published = _published(scene, parameter)
    if parameter == "D50":
        published = published / _D50_PERCENT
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
