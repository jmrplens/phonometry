#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Reverberation times of fourteen office and lecture room responses against ACE.

Source: J. Eaton, N. D. Gaubitch, A. H. Moore and P. A. Naylor, the ACE
Challenge corpus, Zenodo, DOI 10.5281/zenodo.6257551; see
``tests/data/rir/ace``. Seven rooms of Imperial College London, each measured
in two configurations; the single-channel set holds one 16-bit response per
room and configuration, 0.52 s to 5 s long. The Zenodo record describes that
set as "Single-channel (based on cruciform channel 1)", and the corpus'
results table gives the authors' ISO 3382 T20 and T30 per third octave for
channel 1 of configuration ``Crucif``, which ``expected.json`` transcribes
with each value's line.

The authors' per-band values hold outliers (in the lobby at 1 kHz their T30
is 7.85 s where their T20 is 0.99 s), so the oracle is the set of cells,
from 100 Hz to 5 kHz, where the authors' own T20 and T30 agree within 10 %:
145 cells of 252. That filter reads the authors' data alone, never the
library's. No clause gives it, so the cells the library reads beyond one JND
(5 %, ISO 3382-2:2008, 4.3.4) of the authors' value, and those it reads no
value of, are named one by one (``rir_published.ACE_BEYOND`` and
``ACE_NOT_READ``) and asserted both ways, the first within an outer bound of
4 JND for the T20 and 2 JND for the T30:

- T20: 132 of 145 within one JND, 11 beyond, 3.1 JND at most, and 2 NaN. Six
  of the 11 are flagged valid, 1.48 JND at most; what sets them apart is not
  established;
- T30: 116 of 145 within one JND, 2 beyond (1.33 and 1.18 JND), both flagged
  valid, and 27 NaN: the curve of each is held less than 45 dB under its
  start, the level ISO 3382-1:2009, 5.3.2 asks of a T30, one of them because
  the band meets a background that falls
  (:func:`test_the_upper_bands_of_a_lecture_room_meet_a_background_that_falls`).
"""

from __future__ import annotations

import math
import warnings

import numpy as np
import pytest
import rir_published
import rir_records

from phonometry import room

#: The tests share one measurement of the fourteen responses (rule T19).
pytestmark = pytest.mark.xdist_group("rir-ace")

_EXPECTED = rir_published.expected("ace")
_RECORDS = rir_published.ace_records()

#: The cells that count, and those within one JND, per quantity.
_CELLS = 145
_WITHIN = {"t20": 132, "t30": 116}
#: The outer bound of the cells named beyond, in JNDs (module docstring).
_OUTER_JNDS = {"t20": 4.0, "t30": 2.0}


@pytest.fixture(scope="module")
def deviations() -> dict[str, dict[str, np.ndarray]]:
    """T20 and T30 of each record less the authors', in JNDs, per band."""
    found = {}
    for name in _RECORDS:
        ir, fs = rir_records.read(f"ace/{name}.wav")
        result, keys = rir_records.room_measured(ir, fs)
        assert keys == [], name
        assert np.allclose(result.frequencies, rir_records.BANDS, rtol=0.06)
        found[name] = {
            quantity: rir_records.jnds(quantity, getattr(result, quantity), published)
            for quantity, published in rir_published.ace_published(name).items()
        }
    return found


def test_the_corpus_tables_name_fourteen_records_two_per_room() -> None:
    assert len(_RECORDS) == 14
    rooms = {_EXPECTED[name]["room"] for name in _RECORDS}
    assert len(rooms) == 7
    assert {_EXPECTED[name]["rows"] for name in _RECORDS} == {"Crucif, channel 1"}


@pytest.mark.parametrize("quantity", ["t20", "t30"])
def test_each_cell_that_counts_is_within_one_jnd_but_the_ones_named(
    quantity: str, deviations: dict[str, dict[str, np.ndarray]]
) -> None:
    beyond, not_read, cells = set(), set(), 0
    for name in _RECORDS:
        counts = rir_published.ace_counts(rir_published.ace_published(name))
        for band, jnd, counted in zip(
            rir_records.BANDS, deviations[name][quantity], counts, strict=True
        ):
            if not counted:
                continue
            cells += 1
            if math.isnan(jnd):
                not_read.add((name, band))
            elif abs(jnd) > 1.0:
                assert abs(jnd) <= _OUTER_JNDS[quantity], (name, band, jnd)
                beyond.add((name, band))
    assert cells == _CELLS
    assert beyond == _named(rir_published.ACE_BEYOND[quantity])
    assert not_read == _named(rir_published.ACE_NOT_READ[quantity])
    assert cells - len(beyond) - len(not_read) == _WITHIN[quantity]


def _named(cells: dict[str, tuple[int, ...]]) -> set[tuple[str, int]]:
    """Record and band of every cell of a table of :mod:`rir_published`."""
    return {(name, band) for name, bands in cells.items() for band in bands}


#: The authors' values of ``Single_403a_1_RIR`` in the 6.3 kHz third octave,
#: from line 12122 of their results table (module docstring): T30 ISO, T20 ISO
#: and T60 by their AHM method, in seconds.
_LECTURE_ROOM_6300 = {"t30": 0.9526953892, "t20": 0.7665926656, "t60_ahm": 0.7170423955}


#: Those of the same record in the 5 kHz third octave.
_LECTURE_ROOM_5000 = {"t30": 1.125120972, "t20": 1.062359086}


@pytest.mark.parametrize(
    ("decay_filtering", "t20", "t30"),
    [("time_reversed", (1.046, 0.733), 0.743), ("forward", (1.044, 0.732), 0.743)],
)
def test_the_upper_bands_of_a_lecture_room_meet_a_background_that_falls(
    decay_filtering: str, t20: tuple[float, float], t30: float
) -> None:
    """A value lost that agreed with the authors', and one read again.

    The background of ``Single_403a_1_RIR``, a record of 1.04 s, falls 0.92 s
    after its direct sound in the 5 kHz third octave and 0.89 s after it in the
    6.3 kHz one, and each band is read to there (ISO 3382-1:2009, 5.3.3).

    - At 5 kHz the decay curve then starts 44.5 dB over the background the
      decay met, half a decibel under the 45 dB of 5.3.2, and T30 is not read.
      On the noise of the last tenth it read 1.124 s, flagged valid, for the
      authors' 1.125 s. T20 stays, valid, 1.6 % under theirs.
    - At 6.3 kHz the sound 0.67 s after the direct one that rises 13.5 dB over
      the noise of the last tenth lies under the background the decay met: the
      band no longer sounds again before it, and its T30, that of a curve that
      starts 46.2 dB over that background, is valid. The authors' per-band ISO
      columns hold outliers (module docstring), and there their T30 ISO
      (0.953 s) lies 24 % over their T20 ISO (0.767 s) and 33 % over their
      T60 AHM (0.717 s): the T20 lies within one JND of theirs, and the T30
      within one of their T60 AHM.
    """
    ir, fs = rir_records.read("ace/Single_403a_1_RIR.wav")
    with warnings.catch_warnings():
        warnings.simplefilter("error", room.RoomAcousticsWarning)
        result = room.room_parameters(
            ir, fs, (5000.0, 8000.0), 3, decay_filtering=decay_filtering
        )
    np.testing.assert_allclose(result.t20[:2], t20, atol=0.002)
    assert np.all(result.t20_valid[:2])
    assert math.isnan(result.t30[0])
    assert result.decay_range is not None
    np.testing.assert_allclose(result.decay_range[:2], [44.5, 46.2], atol=0.1)
    np.testing.assert_allclose(result.t30[1], t30, atol=0.002)
    assert bool(result.t30_valid[1])
    for band, theirs in enumerate((_LECTURE_ROOM_5000, _LECTURE_ROOM_6300)):
        assert abs(rir_records.jnds("t20", result.t20[band], theirs["t20"])) <= 1.0
    ahm = _LECTURE_ROOM_6300["t60_ahm"]
    assert abs(rir_records.jnds("t30", result.t30[1], ahm)) <= 1.0


#: The authors' values of ``Single_502_1_RIR`` in the 2.5 kHz third octave,
#: from line 6102 of the same table: T30 ISO, T20 ISO and T60 AHM, in seconds.
_OFFICE_2500 = {"t30": 0.3905809542, "t20": 0.3387241354, "t60_ahm": 0.3397774849}


@pytest.mark.parametrize(
    ("decay_filtering", "t30"), [("time_reversed", 0.3661), ("forward", 0.3655)]
)
def test_the_2500_hz_band_of_an_office_reads_past_the_noise_of_its_last_tenth(
    decay_filtering: str, t30: float
) -> None:
    """A T30 that leaves the authors' by 1.3 JND, outside the cells of the oracle.

    The last tenth of ``Single_502_1_RIR`` holds more than the background the
    2.5 kHz third octave has fallen to. The background is read again under
    it, by the iteration of Lundeby et al. (1995), and the integral runs to
    the point ISO 18233:2006, 6.3.5.2 asks for, where the decay meets the
    noise of the response: the tail added lies 69 dB under the band, where
    it lay 53 dB under it, and the curvature falls from 16 % to 8 %. The T30
    reads 0.366 s, where the analysis before that rule read 0.395 s against
    the authors' T30 ISO of 0.391 s. Their T20 ISO (0.339 s) and T60 AHM
    (0.340 s) of the band differ from that T30 by 13 %, past the 10 % the
    oracle admits (module docstring), and the value lies nearer to both than
    the one it replaces; the T20 stays within 1 % of theirs.
    """
    ir, fs = rir_records.read("ace/Single_502_1_RIR.wav")
    result = room.room_parameters(
        ir, fs, (2000.0, 3150.0), 3, decay_filtering=decay_filtering
    )
    assert bool(result.t30_valid[1])
    np.testing.assert_allclose(result.t30[1], t30, atol=5e-4)
    assert -70.0 < float(result.truncation_level[1]) < -69.0
    assert rir_records.jnds("t30", result.t30[1], _OFFICE_2500["t30"]) < -1.0
    for other in ("t20", "t60_ahm"):
        assert abs(result.t30[1] - _OFFICE_2500[other]) < 0.6 * abs(
            0.3948 - _OFFICE_2500[other]
        )
    assert bool(result.t20_valid[1])
    np.testing.assert_allclose(result.t20[1], _OFFICE_2500["t20"], rtol=0.01)
