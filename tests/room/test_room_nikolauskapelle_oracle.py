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
from dataclasses import replace

import numpy as np
import oracle_data
import pytest

from phonometry.room import RoomAcousticsWarning, _decay, room_parameters
from phonometry.room._shared import BandBank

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
    ) as caught:
        result = room_parameters(
            noisy,
            _FS,
            limits=(240.0, 260.0),
            fraction=3,
            decay_filtering=decay_filtering,  # type: ignore[arg-type]
        )
    # Its second half is not shown to keep a level within 1 dB, so the band
    # is not read as lying in its noise.
    assert not any("second half keeps" in str(item.message) for item in caught)
    assert result.truncation_level[0] == math.inf
    assert np.isnan(result.t20[0])
    assert np.isnan(result.t30[0])
    assert not bool(result.edt_valid[0])
    assert result.ts[0] == pytest.approx(2.5463, abs=1e-4)
    assert result.ts[0] < 0.5 * _W.size / _FS


#: White noise 30 dB under the peak of the record, of four seeds, over the
#: 4 kHz octave: (seed, C80 dB, D50, Ts s) the time-reversed analysis reads.
#: The record without the noise reads 4.247 dB, 0.6496 and 0.0672 s.
_BURIED = ((1, 6.044, 0.7094, 0.0417), (2, 5.239, 0.7191, 0.0421))


def _under_white_noise(seed: int) -> np.ndarray:
    """The record with white noise 30 dB under its peak."""
    noise = np.random.default_rng(seed).standard_normal(_W.size)
    return np.asarray(_W + noise * np.max(np.abs(_W)) * 10.0 ** (-30.0 / 20.0))


@pytest.mark.parametrize(("seed", "c80", "d50", "ts"), _BURIED)
@pytest.mark.parametrize("decay_filtering", ["time_reversed", "forward"])
def test_a_band_that_lies_in_its_noise_is_read_up_to_where_it_meets_it(
    seed: int, c80: float, d50: float, ts: float, decay_filtering: str
) -> None:
    """A band whose record shows it lies in its noise has that noise taken out.

    With white noise 30 dB under the peak, the 4 kHz octave peaks 31 dB over
    the level the record ends at and shows no decay line. It meets that
    level within the first half of the record, what it holds after it, less
    the power of that level, would change its energy by less than 1 dB, and
    the second half keeps its level to within 1 dB at two standard errors:
    the record itself shows that the band lies in its noise. ISO 3382-1:2009, 5.3.3, has the integration stop
    where the decay meets the noise; the energies are read up to there, less
    the noise, and nothing is added. Read with the noise of the whole record
    in, C80 was -12.77 dB and -13.04 dB, D50 0.042 and Ts 4.72 s; it reads
    6.04 dB and 5.24 dB, 0.709 and 0.719 and 42 ms, against 4.247 dB, 0.6496
    and 67 ms without the noise: C80 within 2 dB, D50 within its 0.05 just
    noticeable difference (Table A.1) of 0.65 and 0.72, and Ts short, as it
    is with nothing added.
    """
    record = _under_white_noise(seed)
    with (
        pytest.warns(RoomAcousticsWarning, match="start of the direct sound"),
        pytest.warns(
            RoomAcousticsWarning, match="a level its second half keeps within 1 dB"
        ),
    ):
        result = room_parameters(
            record,
            _FS,
            limits=(3000.0, 5000.0),
            fraction=1,
            decay_filtering=decay_filtering,  # type: ignore[arg-type]
        )
    assert result.truncation_level[0] == math.inf
    assert np.isnan(result.t20[0])
    assert result.c80[0] == pytest.approx(c80, abs=0.01)
    assert result.d50[0] == pytest.approx(d50, abs=1e-3)
    assert result.ts[0] == pytest.approx(ts, abs=2e-4)
    assert abs(result.c80[0] - 4.247) < 2.0
    assert result.ts[0] < 0.0672


def test_a_band_whose_noise_holds_more_than_it_shows_is_left_whole() -> None:
    """A band read as noise only where what follows the meeting is noise.

    Of the first seed, the 4 kHz octave meets the level the record ends at,
    but what it holds after that, less the power of that level, is 0.48 of
    what it holds before, and would raise its energy by 1.7 dB: over a record
    this long, 0.1 dB over the noise is as much. The record does not show the
    band lies in its noise, and it is read whole, the noise of the whole
    record in, as it was (C80 -13.054 dB), and said so.
    """
    record = _under_white_noise(0)
    with (
        pytest.warns(RoomAcousticsWarning, match="start of the direct sound"),
        pytest.warns(RoomAcousticsWarning, match="hold the noise of the whole record"),
    ):
        result = room_parameters(record, _FS, limits=(3000.0, 5000.0))
    assert result.truncation_level[0] == math.inf
    assert result.c80[0] == pytest.approx(-13.054, abs=1e-3)


def test_a_band_that_lies_in_its_noise_is_said_whatever_a_lower_one_does() -> None:
    """Each of the two readings of a band with no line is said of its lowest band.

    Over the octaves from 125 Hz to 8 kHz the record under the noise of the
    second seed shows no line at 125 Hz, 250 Hz, 500 Hz and 4 kHz. The 125 Hz
    one keeps the noise of the whole record; the 4 kHz one has its noise
    taken out. A warning that named the lowest alone would say of the record
    that nothing was compensated.
    """
    record = _under_white_noise(1)
    with (
        pytest.warns(RoomAcousticsWarning, match="start of the direct sound"),
        pytest.warns(
            RoomAcousticsWarning,
            match=r"noise in the 125 Hz band, .*hold the noise of the whole record",
        ),
        pytest.warns(
            RoomAcousticsWarning,
            match=r"noise in the 4k Hz band, .*a level its second half keeps within",
        ),
        pytest.warns(RoomAcousticsWarning, match="rest on an extrapolated tail"),
    ):
        result = room_parameters(record, _FS, limits=(125.0, 8000.0), fraction=1)
    lineless = np.isposinf(result.truncation_level)
    np.testing.assert_array_equal(np.flatnonzero(lineless), [0, 1, 2, 5])
    assert result.c80[5] == pytest.approx(6.044, abs=0.01)


def test_a_band_that_peaks_little_over_its_noise_is_not_read_as_lying_in_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The maximum must stand 15 dB or more over the level the record ends at.

    The 4 kHz octave of the second seed lies in its noise, its maximum
    31 dB over it. Given the same samples with a maximum 15 dB over, it still
    does; with one 14.9 dB over, it does not.
    """
    judge = _decay._lies_in_its_noise
    meetings: list[int | None] = []

    def spy(
        band: _decay._BandRecord,
        integration: _decay.Integration,
        increments: np.ndarray,
    ) -> int | None:
        meetings.extend(
            judge(band, replace(integration, dynamic_range=level), increments)
            for level in (15.0, 14.9)
        )
        return judge(band, integration, increments)

    monkeypatch.setattr(_decay, "_lies_in_its_noise", spy)
    record = _under_white_noise(1)
    with (
        pytest.warns(RoomAcousticsWarning, match="start of the direct sound"),
        pytest.warns(RoomAcousticsWarning, match="second half keeps"),
    ):
        room_parameters(record, _FS, limits=(3000.0, 5000.0))
    met, unmet = meetings
    assert met is not None
    assert unmet is None


#: The 500 Hz one-third octave of the record cut where it has decayed 13 dB,
#: with white noise 6 dB under the level at the cut, of three seeds:
#: (seed, C80 dB) as the record holding that noise whole reads it. The
#: record without the noise reads -0.438 dB.
_CUT_IN_ITS_DECAY = ((0, -0.1467), (1, -0.0490), (2, 0.4722))


@pytest.mark.parametrize(("seed", "c80"), _CUT_IN_ITS_DECAY)
def test_a_band_cut_in_its_decay_is_not_read_as_lying_in_its_noise(
    seed: int, c80: float
) -> None:
    """A record cut 13 dB into its decay keeps the noise of the whole record.

    Cut there with noise 6 dB under, the band shows no decay line and meets
    the level its record ends at, which holds its own decay as well as the
    noise. Its second half falls more than 1 dB, so the record does not show
    the band lies in its noise, and it is read with the noise of the whole
    record in, within 1 dB of the C80 of the record without the noise. Read
    as lying in its noise, as every band that meets its background would be,
    most such cut records lose that value.
    """
    lim = (475.0, 525.0)
    bank = BandBank(_FS, lim, 3)
    power = bank.filter(0, _W) ** 2
    width = round(0.05 * _FS)
    smooth = np.convolve(power, np.ones(width) / width, "same")
    peak = int(np.argmax(smooth))
    fall = 10.0 * np.log10(smooth[peak:] / smooth[peak])
    cut = peak + int(np.flatnonzero(fall <= -13.0)[0])
    noise = np.random.default_rng(seed).standard_normal(_W.size)
    band_noise = float(np.mean(bank.filter(0, noise) ** 2))
    scale = math.sqrt(smooth[cut] * 10.0 ** (-6.0 / 10.0) / band_noise)
    record = (_W + noise * scale)[:cut]
    with pytest.warns(
        RoomAcousticsWarning,
        match="No decay could be told from the background noise in the 500 Hz band",
    ) as caught:
        result = room_parameters(record, _FS, limits=lim, fraction=3)
    assert not any("second half keeps" in str(item.message) for item in caught)
    assert result.truncation_level[0] == math.inf
    assert result.c80[0] == pytest.approx(c80, abs=1e-3)
    assert abs(result.c80[0] - -0.438) < 1.0


def test_a_record_with_nothing_before_its_sound_says_what_its_end_would_do() -> None:
    """With no background before the direct sound, the level is said, not taken.

    Of the fourth seed the start of the direct sound falls on the first
    sample, so the record holds nothing before it to compare its end with,
    and the band is read whole (C80 -13.040 dB). Were that end background
    noise, C80 would be 15 dB off, and the result says so.
    """
    record = _under_white_noise(3)
    with (
        pytest.warns(RoomAcousticsWarning, match="start of the direct sound"),
        pytest.warns(RoomAcousticsWarning, match="holds no decay"),
        pytest.warns(
            RoomAcousticsWarning,
            match=(
                r"No decay could be told in the 4k Hz band, .*the record holds "
                r"nothing before its direct sound .*If it is, C80 there is \d+ dB off"
            ),
        ),
    ):
        result = room_parameters(record, _FS, limits=(3000.0, 5000.0))
    assert result.truncation_level[0] == math.inf
    assert result.c80[0] == pytest.approx(-13.040, abs=1e-3)
