#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Room acoustic parameters of a real measured RIR against published values.

Source: "Room acoustic measurement and decay analysis data of the St. Nicholas
Chapel, Aachen Cathedral", M. Zerwas and S. Kayku (FH Aachen), Zenodo,
DOI 10.5281/zenodo.20428705, CC BY 4.0 (see ``tests/data/audio/README.md``):
a coupled Gothic chapel, V of about 3050 m3, measured per ISO 3382-1 with
a dodecahedral source and an exponential sweep. The committed npz holds
the omnidirectional (W) channel of the impulse response ``S1-Do_R1``
(source 1, receiver 1, 2.56 m apart); the expected values below are
transcribed from the deposit's own results workbook
(``Nikolauskapelle_Source1_Results_20260205.xlsx``, sheet "Parameters",
row "S1-Do_R1"), one value per one-third-octave band from 100 Hz to 5 kHz.

Tolerances are the just noticeable differences of ISO 3382-1:2009,
Table A.1 -- the standard's own yardstick for when two values of a
parameter count as the same: 5 % for the decay times (EDT, T20, T30),
1 dB for the clarities (C80, C50), 0.05 for D50 and 10 ms for Ts. The
authors' software and this library differ in filterbank realization,
onset detection and truncation handling, so agreeing within one JND on a
4.5 s decay is as strong an equivalence as the parameter definition
supports.

T20 (within 2.2 %), T30 (within 1.4 %), C80 (within 0.51 dB), C50 (within
0.59 dB) and D50 (within 0.034) agree within one JND in every band. Eight
cells are asserted at the looser bound below instead:

- the centre time at 100, 125, 160, 200 and 315 Hz, which this library
  reads 28.9, 24.2, 18.0, 16.0 and 12.5 ms under the workbook, for two
  reasons. ISO 3382-1:2009, Equation (A.13) asks for the centre of gravity
  of the squared response, A.3.4 notes that "filters create signal delays",
  and the standard prints no correction of them for Ts. The figure of the
  workbook includes the delay of its filter, six poles run forward and timed
  from the broadband onset: 31.0, 24.7, 19.6, 15.6, 12.4 and 9.8 ms from 100
  to 315 Hz, and 3.1 ms at 1 kHz. The library's has none in it. And the two
  bands are not one, six poles there and twelve here, which moves Ts by up to
  two JNDs in a single cell. ``test_rir_stnicholas_oracle`` rebuilds the
  workbook's figure and accounts for the difference cell by cell;
- the early decay time at 160 Hz (+6.7 %) and 5 kHz (+7.1 %), and at 200 Hz
  (+5.04 %), which sits on the JND itself. IRIS reads it through the same
  six poles run forward, and ``test_rir_stnicholas_oracle`` gives the
  workbook's EDT within 0.18 JND with that chain and names the cause of each
  of the three: the delay of the filter at 200 Hz, the width of its band at
  5 kHz, and the two together at 160 Hz.

Every parameter in every band is still pinned within three JNDs (the
worst cells are 2.89 for Ts and 1.42 for EDT); nothing is left unasserted.
The room-acoustics guide works this comparison through for the reader,
edge cases included.
"""

from __future__ import annotations

import math

import numpy as np
import oracle_data
import pytest

from phonometry.room import RoomAcousticsWarning, room_parameters

_NPZ = oracle_data.DATA / "audio" / "nikolauskapelle" / "s1_do_r1_w.npz"

# fmt: off
#: One-third-octave band centres of the engineering range asserted here.
_BANDS = (100, 125, 160, 200, 250, 315, 400, 500, 630, 800,
          1000, 1250, 1600, 2000, 2500, 3150, 4000, 5000)

# Published values, transcribed to four decimals (Ts to two) from the
# deposit's workbook, sheet "Parameters", row "S1-Do_R1", 100 Hz..5 kHz.
_EDT = (3.3121, 3.4835, 4.6281, 4.2371, 4.3389, 3.8817, 3.6988, 3.8547,
        4.4786, 4.9678, 3.8599, 3.4878, 2.5415, 2.6911, 2.2371, 1.7814,
        1.4736, 1.198)
_T20 = (4.3325, 4.4211, 4.2996, 4.7631, 4.944, 4.9925, 4.7133, 4.7381,
        4.649, 4.5321, 4.533, 4.1439, 3.8006, 3.3868, 2.8327, 2.4767,
        1.9659, 1.5017)
_T30 = (4.7058, 4.7348, 4.4475, 4.6511, 4.6734, 4.8526, 4.7217, 4.8584,
        4.7744, 4.6152, 4.4409, 4.1049, 3.8218, 3.3945, 2.9959, 2.4781,
        2.0283, 1.5823)
_C80 = (-0.36, -0.8159, -1.2315, -0.1926, -1.8477, 0.7525, 0.9272, -0.171,
        -1.5149, 0.9836, 0.023, 1.7805, 2.8353, 3.2893, 3.2199, 2.5758,
        4.344, 6.177)
_C50 = (-0.8857, -1.6775, -1.1019, -0.8407, -2.4858, -1.0162, 0.0553,
        -0.7639, -2.097, 0.0628, -1.4394, 0.3681, 1.4292, 1.7993, 1.1941,
        1.1194, 2.5834, 4.6042)
_D50 = (0.4552, 0.4075, 0.4352, 0.4514, 0.3617, 0.4439, 0.5076, 0.4519,
        0.3836, 0.5026, 0.4179, 0.5206, 0.5817, 0.602, 0.5684, 0.564,
        0.6443, 0.743)
_TS_MS = (226.79, 220.39, 232.98, 189.96, 260.19, 182.72, 162.69, 202.2,
          242.02, 213.45, 195.51, 153.0, 114.73, 104.2, 100.94, 90.64,
          64.43, 44.36)
# fmt: on

#: ISO 3382-1:2009, Table A.1 JNDs.
_JND_DECAY_REL = 0.05
_JND_CLARITY_DB = 1.0
_JND_D50 = 0.05
_JND_TS_MS = 10.0

#: Everything must sit within this many JNDs; see the module docstring for
#: the handful of onset-convention-limited bands between one and three.
_OUTER_JNDS = 3.0

with np.load(_NPZ) as _f:
    _W = _f["w"].astype(np.float64)
    _FS = int(_f["fs"])

_RESULT = room_parameters(_W, _FS, limits=(100.0, 5000.0), fraction=3)


def _index(band: int) -> int:
    frequency = np.asarray(_RESULT.frequencies)
    return int(np.argmin(np.abs(frequency - band)))


def test_band_layout_matches_the_published_table() -> None:
    frequency = np.asarray(_RESULT.frequencies)
    assert frequency.shape == (len(_BANDS),)
    assert np.allclose(frequency, _BANDS, rtol=0.06)


#: The cells held at the outer bound and not at one JND (module docstring).
_EDT_BEYOND_ONE_JND = (160, 200, 5000)
_EDT_ON_THE_JND = 200
_TS_BEYOND_ONE_JND = (100, 125, 160, 200, 315)


def test_decay_times_within_one_jnd() -> None:
    """EDT, T20, T30 against the published row, 5 % JND each.

    EDT at 160 Hz, 200 Hz and 5 kHz is held at the outer bound (see the
    module docstring); T20 and T30 hold everywhere.
    """
    for name, lib, pub, bands in (
        (
            "EDT",
            _RESULT.edt,
            _EDT,
            tuple(b for b in _BANDS if b not in _EDT_BEYOND_ONE_JND),
        ),
        ("T20", _RESULT.t20, _T20, _BANDS),
        ("T30", _RESULT.t30, _T30, _BANDS),
    ):
        for band in bands:
            i = _index(band)
            rel = abs(lib[i] / pub[i] - 1.0)
            assert rel <= _JND_DECAY_REL, (name, band, lib[i], pub[i])


def test_decay_validity_flags_hold_over_the_whole_range() -> None:
    assert bool(np.all(_RESULT.t30_valid))
    assert bool(np.all(_RESULT.t20_valid))


def test_clarity_definition_and_centre_time_within_one_jnd() -> None:
    """C80, C50 and D50 in every band, and Ts from 250 Hz, against the row.

    In the five bands left out the workbook's centre time holds the delay of
    its band filter and the library's does not (module docstring); they stay
    pinned by the outer-bound test.
    """
    for band in _BANDS:
        i = _index(band)
        assert abs(_RESULT.c80[i] - _C80[i]) <= _JND_CLARITY_DB, ("C80", band)
        assert abs(_RESULT.c50[i] - _C50[i]) <= _JND_CLARITY_DB, ("C50", band)
        assert abs(_RESULT.d50[i] - _D50[i]) <= _JND_D50, ("D50", band)
    for band in _BANDS:
        if band in _TS_BEYOND_ONE_JND:
            continue
        i = _index(band)
        delta_ms = abs(_RESULT.ts[i] * 1000.0 - _TS_MS[i])
        assert delta_ms <= _JND_TS_MS, ("Ts", band)


def test_cells_beyond_one_jnd_are_the_ones_stated() -> None:
    """The exceptions are exceptions: each one is beyond one JND.

    A cell that came back inside would mean the analysis had changed, and
    the list above with it. EDT at 200 Hz is 0.04 % over the JND and is not
    asked to stay on either side of it.
    """
    for band in _EDT_BEYOND_ONE_JND:
        if band == _EDT_ON_THE_JND:
            continue
        i = _index(band)
        assert _RESULT.edt[i] / _EDT[i] - 1.0 > _JND_DECAY_REL, ("EDT", band)
    for band in _TS_BEYOND_ONE_JND:
        i = _index(band)
        assert _TS_MS[i] - _RESULT.ts[i] * 1000.0 > _JND_TS_MS, ("Ts", band)


def test_every_parameter_every_band_within_the_outer_bound() -> None:
    """No value drifts: three JNDs bound the whole table, no exclusions."""
    for i, band in enumerate(_BANDS):
        j = _index(band)
        assert abs(_RESULT.edt[j] / _EDT[i] - 1.0) <= _OUTER_JNDS * _JND_DECAY_REL
        assert abs(_RESULT.t20[j] / _T20[i] - 1.0) <= _OUTER_JNDS * _JND_DECAY_REL
        assert abs(_RESULT.t30[j] / _T30[i] - 1.0) <= _OUTER_JNDS * _JND_DECAY_REL
        assert abs(_RESULT.c80[j] - _C80[i]) <= _OUTER_JNDS * _JND_CLARITY_DB
        assert abs(_RESULT.c50[j] - _C50[i]) <= _OUTER_JNDS * _JND_CLARITY_DB
        assert abs(_RESULT.d50[j] - _D50[i]) <= _OUTER_JNDS * _JND_D50
        assert abs(_RESULT.ts[j] * 1000.0 - _TS_MS[i]) <= _OUTER_JNDS * _JND_TS_MS


@pytest.mark.parametrize("decay_filtering", ["time_reversed", "forward"])
def test_a_band_buried_in_noise_gives_no_decay_line(decay_filtering: str) -> None:
    """A band that barely clears its noise is integrated whole, and said so.

    White noise 45 dB under the peak of the record leaves the 250 Hz band
    27 dB of dynamic range, and the smoothed band response peaks 15.6 dB
    over the noise: the part a decay line is fitted to, from 5 dB under that
    peak to 10 dB over the noise, is 0.6 dB deep and 0.08 s long. A line
    through it had a slope of -1.4 dB/s where the room decays at -12 dB/s
    (time-reversed analysis; -0.3 dB/s forward), and the tail it gave put
    the centre time at 4.19 s and at 20.8 s in this 10 s record. It falls
    less than 0.5 dB over that part now, so no line is taken: T20 and T30
    are NaN, nothing is truncated or added, the two analyses give one centre
    time (2.546 s, the noise of the whole record, where the room's is
    0.261 s) and the result names the band.
    """
    noise = np.random.default_rng(0).standard_normal(_W.size)
    noisy = _W + noise * np.max(np.abs(_W)) * 10.0 ** (-45.0 / 20.0)
    with pytest.warns(
        RoomAcousticsWarning,
        match="No decay could be told from the background noise in the 250 Hz band",
    ):
        result = room_parameters(
            noisy,
            _FS,
            limits=(240.0, 260.0),
            fraction=3,
            decay_filtering=decay_filtering,  # type: ignore[arg-type]
        )
    assert result.truncation_level[0] == math.inf
    assert np.isnan(result.t20[0])
    assert np.isnan(result.t30[0])
    assert not bool(result.edt_valid[0])
    assert result.ts[0] == pytest.approx(2.5463, abs=1e-4)
    assert result.ts[0] < 0.5 * _W.size / _FS
