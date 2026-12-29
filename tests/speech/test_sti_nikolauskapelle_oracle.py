#  Copyright (c) 2026. Jose Manuel Requena Plens
"""STI and STIPA(IR) of a real measured impulse response against published values.

Source: "Room acoustic measurement and decay analysis data of the St. Nicholas
Chapel, Aachen Cathedral", M. Zerwas and S. Kayku (FH Aachen), Zenodo, DOI
10.5281/zenodo.20428705, CC BY 4.0 (see ``tests/data/audio/README.md``). The
response is the omnidirectional channel of ``S1-Do_R1``, 10 s long in a chapel
whose decay is near 4.5 s, so it is well over the 1.6 s and the half of the
reverberation time that IEC 60268-16:2011, 6.2 b) asks for. The expected
values are transcribed from the deposit's workbook
(``Nikolauskapelle_Source1_Results_20260205.xlsx``, sheet "Speech", row
"S1-Do_R1", scenario "SNR Not Defined"). The workbook is the output of IRIS,
which follows the fourth edition of the standard (2011) and in that scenario
rates the response alone, with no noise, no auditory masking and no reception
threshold, which is what ``sti_from_impulse_response`` does without levels.

The tolerances are the maximum deviations IEC 60268-16:2011, 5.4 gives between
repeated measurements in stationary noise: 0.02 for the full STI
(``rir_published.STI_LIMIT``, which the conformance report applies too) and
0.03 for STIPA. Measured:

- STI Male: 0.5638 against 0.5652;
- STI Female: 0.5805 against 0.5814, with the weighting factors of
  IEC 60268-16:2011, Table A.3, PDF page 44 (printed p. 42), on the band
  indices of the library, since the fifth edition dropped the female voice and
  the library gives the male one alone;
- STIPA(IR): 0.5569 against 0.5582.
"""

from __future__ import annotations

import numpy as np
import oracle_data
import pytest
import rir_published

from phonometry import speech

_NPZ = oracle_data.DATA / "audio" / "nikolauskapelle" / "s1_do_r1_w.npz"

#: The tolerance of the STIPA(IR) (module docstring).
_STIPA_LIMIT = 0.03

# The workbook's row "S1-Do_R1", sheet "Speech", to four decimals.
_STI_MALE = 0.5652
_STI_FEMALE = 0.5814
_STIPA_IR = 0.5582

# IEC 60268-16:2011, Table A.3, PDF page 44 (printed p. 42), rows "Females".
# The table prints a dash at 125 Hz: the female voice has no such band.
_ALPHA_FEMALE = np.array([0.117, 0.223, 0.216, 0.328, 0.250, 0.194])
_BETA_FEMALE = np.array([0.099, 0.066, 0.062, 0.025, 0.076])


@pytest.fixture(scope="module")
def result() -> speech.STIResult:
    with np.load(_NPZ) as stored:
        ir, fs = stored["w"].astype(np.float64), int(stored["fs"])
    return speech.sti_from_impulse_response(ir, fs)


def test_the_male_sti_is_the_published_one(result: speech.STIResult) -> None:
    assert result.sti == pytest.approx(_STI_MALE, abs=rir_published.STI_LIMIT)


def test_the_band_indices_give_the_published_female_sti(
    result: speech.STIResult,
) -> None:
    """The same seven band indices under another set of weights."""
    mti = result.mti[1:]
    female = _ALPHA_FEMALE @ mti - _BETA_FEMALE @ np.sqrt(mti[:-1] * mti[1:])
    assert female == pytest.approx(_STI_FEMALE, abs=rir_published.STI_LIMIT)


def test_the_stipa_ir_is_the_published_one(result: speech.STIResult) -> None:
    assert result.stipa_ir == pytest.approx(_STIPA_IR, abs=_STIPA_LIMIT)
