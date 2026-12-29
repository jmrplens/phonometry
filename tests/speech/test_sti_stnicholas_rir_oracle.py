#  Copyright (c) 2026. Jose Manuel Requena Plens
"""STI of six measured chapel responses against the values published with them.

Source: M. Zerwas and S. Kayku, "Room acoustic measurement and decay analysis
data of the St. Nicholas Chapel, Aachen Cathedral", Zenodo, 2026, DOI
10.5281/zenodo.23312556 (v1.2), CC BY 4.0; see ``tests/data/rir/stnicholas``.
The responses are the omnidirectional (W) channels of ``S1-Do_R2`` and
``S1-Do_R17``, a near and the far receiver of the main source (10 s), of
``S2-Do_R6``, from the second source (6 s), and of ``S3-Do_R7``,
``S3-Do_R8`` and ``S3-Do_R11``, in the gallery, whose direct sound the
balustrade hides (6 s). All are longer than the 1.6 s and the half of the
reverberation time (near 4.5 s) that IEC 60268-16:2011, 6.2 b) asks for. The
expected values are those of the workbooks' sheet "Speech", scenario "SNR Not
Defined", transcribed with their cells in
``tests/data/rir/stnicholas/expected.json``: IRIS, following the fourth
edition of the standard (2011), rates the response alone, with no noise, no
auditory masking and no reception threshold, which is what
``sti_from_impulse_response`` does without levels.

The tolerance is 0.02 (``rir_published.STI_LIMIT``), the maximum deviation
IEC 60268-16:2011, 5.4 gives between repeated measurements of the full STI in
stationary noise, and the one the conformance report applies. Measured (male against published, then female):

- S1-Do_R2: 0.4956 against 0.4972, female 0.5111 against 0.5122;
- S1-Do_R17: 0.3967 against 0.3973, female 0.4071 published;
- S2-Do_R6: 0.4047 against 0.4053, female 0.4195 against 0.4198;
- S3-Do_R7: 0.2975 against 0.2978, female 0.3074 published;
- S3-Do_R8: 0.2963 against 0.2985, female 0.3080 against 0.3104;
- S3-Do_R11: 0.2979 against 0.2980, female 0.3068 against 0.3070.

The female STI weights the same band indices with IEC 60268-16:2011, Table A.3
(PDF page 44, printed p. 42), since the fifth edition dropped the female voice
and the library gives the male one alone.
"""

from __future__ import annotations

import functools

import numpy as np
import pytest
import rir_published

from phonometry import speech

#: The tests share one measurement of the responses on one worker (rule T19).
pytestmark = pytest.mark.xdist_group("rir-stnicholas-sti")

_EXPECTED = rir_published.expected("stnicholas")

#: The positions whose W is read here.
_FILES = rir_published.STNICHOLAS_FILES

# IEC 60268-16:2011, Table A.3, PDF page 44 (printed p. 42), rows "Females".
# The table prints a dash at 125 Hz: the female voice has no such band.
_ALPHA_FEMALE = np.array([0.117, 0.223, 0.216, 0.328, 0.250, 0.194])
_BETA_FEMALE = np.array([0.099, 0.066, 0.062, 0.025, 0.076])


@functools.cache
def _result(position: str) -> speech.STIResult:
    return speech.sti_from_impulse_response(*rir_published.stnicholas_w(position))


def _published(position: str, name: str) -> float:
    return float(_EXPECTED[position]["Speech"][name]["value"])


@pytest.mark.parametrize("position", list(_FILES))
def test_the_male_sti_is_the_published_one(position: str) -> None:
    assert _result(position).sti == pytest.approx(
        _published(position, "STI Male"), abs=rir_published.STI_LIMIT
    )


@pytest.mark.parametrize("position", list(_FILES))
def test_the_band_indices_give_the_published_female_sti(position: str) -> None:
    mti = _result(position).mti[1:]
    female = _ALPHA_FEMALE @ mti - _BETA_FEMALE @ np.sqrt(mti[:-1] * mti[1:])
    assert female == pytest.approx(
        _published(position, "STI Female"), abs=rir_published.STI_LIMIT
    )
