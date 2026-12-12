#  Copyright (c) 2026. Jose Manuel Requena Plens
"""The response of an earphone or of a simulator at the tympanic membrane.

ISO 532-2:2017 clauses 7.2.3 and 7.2.5 take it from a "correction file" and
clause 7.2.6 says how it is read between and beyond its frequencies; example
B.1.5 is the one case with a file.  Its tone stands on a frequency the file
gives, so the interpolation is held here to the words of clause 7.2.6: a tone
heard through a response is the tone at the level the response leaves it.
"""

from __future__ import annotations

import dataclasses
from typing import TYPE_CHECKING, Any, Literal

import numpy as np
import pytest
from reference_data import (
    ISO532_2_B1_5_PHON,
    ISO532_2_B1_5_SONE,
    ISO532_2_TDH39_RESPONSE,
)

from phonometry import psychoacoustics

if TYPE_CHECKING:
    from collections.abc import Callable

FS = 32000.0


def _tone(frequency: float, level: float, seconds: float = 0.2) -> np.ndarray:
    t = np.arange(round(seconds * FS)) / FS
    amplitude = np.sqrt(2.0) * 2e-5 * 10.0 ** (level / 20.0)
    return np.asarray(amplitude * np.sin(2.0 * np.pi * frequency * t))


def test_b1_5_tone_through_tdh39_earphones() -> None:
    result = psychoacoustics.loudness_moore_glasberg_from_spectrum(
        [(100.0, 50.0)],
        field="eardrum",
        eardrum_transfer_function=ISO532_2_TDH39_RESPONSE,
    )
    assert result.loudness == pytest.approx(ISO532_2_B1_5_SONE, abs=0.0005)
    assert result.loudness_level == pytest.approx(ISO532_2_B1_5_PHON, abs=0.05)


@pytest.mark.parametrize(
    ("frequency", "difference"),
    [
        (150.0, (-13.8 - 8.1) / 2.0),  # halfway between 100 Hz and 200 Hz
        (9353.0, (-9.0 - 12.1) / 2.0),  # halfway between 8706 Hz and 10 kHz
        (50.0, -15.3),  # below the first frequency, 80 Hz
        (15000.0, -15.2),  # above the last one, 12 kHz
    ],
)
def test_the_response_is_read_as_clause_7_2_6_says(
    frequency: float, difference: float
) -> None:
    heard = psychoacoustics.loudness_moore_glasberg_from_spectrum(
        [(frequency, 75.0)],
        field="eardrum",
        eardrum_transfer_function=ISO532_2_TDH39_RESPONSE,
    )
    at_the_membrane = psychoacoustics.loudness_moore_glasberg_from_spectrum(
        [(frequency, 75.0 + difference)], field="eardrum"
    )
    assert heard.loudness == pytest.approx(at_the_membrane.loudness, rel=1e-9)


@pytest.mark.parametrize(
    "analyze",
    [
        psychoacoustics.loudness_moore_glasberg,
        psychoacoustics.loudness_moore_glasberg_time,
    ],
)
def test_both_ears_of_a_recording_are_heard_through_it(
    analyze: Callable[..., Any],
) -> None:
    """A response that is flat at -6 dB halves the pressure at both ears."""
    pair = np.stack([_tone(1000.0, 60.0), _tone(3000.0, 60.0)])
    heard = analyze(
        pair, FS, field="eardrum", eardrum_transfer_function=[(1000.0, -6.0)]
    )
    softer = analyze(pair * 10.0 ** (-6.0 / 20.0), FS, field="eardrum")
    np.testing.assert_allclose(
        getattr(heard, "n_max", getattr(heard, "loudness", None)),
        getattr(softer, "n_max", getattr(softer, "loudness", None)),
        rtol=1e-9,
    )


@pytest.mark.parametrize(
    ("frequency", "level"), [(50.0, 90.0), (100.0, 80.0), (1000.0, 60.0)]
)
def test_in_time_the_response_filters_the_signal(
    frequency: float, level: float
) -> None:
    """ISO 532-3 clause 7.2.5 e): the signal is filtered, not its spectrum.

    Added to the lines of the spectrum, the response leaves what the short
    windows spread above a low tone louder than the tone, and the one at 50 Hz
    comes out 38 % too loud.  The two are compared while the tone lasts: its
    abrupt end is a click, which the response colours otherwise than the tone.
    """
    tone = _tone(frequency, level, seconds=0.5)
    heard = psychoacoustics.loudness_moore_glasberg_time(
        tone,
        FS,
        field="eardrum",
        eardrum_transfer_function=ISO532_2_TDH39_RESPONSE,
    )
    rows = np.asarray(ISO532_2_TDH39_RESPONSE)
    difference = np.interp(frequency, rows[:, 0], rows[:, 1])
    at_the_membrane = psychoacoustics.loudness_moore_glasberg_time(
        tone * 10.0 ** (difference / 20.0), FS, field="eardrum"
    )
    # 64 ms, the longest window of clause 7.3, reach 32 ms either way.
    before_the_end = heard.times < 0.5 - 0.032
    np.testing.assert_allclose(
        heard.long_term_loudness[before_the_end][-1],
        at_the_membrane.long_term_loudness[before_the_end][-1],
        rtol=5e-3,
    )


def test_the_result_in_time_keeps_the_response() -> None:
    heard = psychoacoustics.loudness_moore_glasberg_time(
        _tone(1000.0, 60.0, 0.02),
        FS,
        field="eardrum",
        eardrum_transfer_function=ISO532_2_TDH39_RESPONSE,
    )
    assert heard.eardrum_transfer_function is not None
    np.testing.assert_array_equal(
        heard.eardrum_transfer_function, ISO532_2_TDH39_RESPONSE
    )


@pytest.mark.parametrize(
    "result",
    [
        psychoacoustics.loudness_moore_glasberg_from_spectrum(
            [(1000.0, 60.0)], field="eardrum"
        ),
        psychoacoustics.loudness_moore_glasberg_time(
            _tone(1000.0, 60.0, 0.02), FS, field="eardrum"
        ),
    ],
    ids=["ISO 532-2", "ISO 532-3"],
)
def test_a_result_holds_its_response_to_the_same_rules(
    result: psychoacoustics.MooreGlasbergLoudness
    | psychoacoustics.MooreGlasbergTimeVaryingLoudness,
) -> None:
    with pytest.raises(ValueError, match="eardrum_transfer_function"):
        dataclasses.replace(result, eardrum_transfer_function=np.array([1000.0, -3.0]))
    with pytest.raises(ValueError, match="in strictly ascending order"):
        dataclasses.replace(
            result, eardrum_transfer_function=np.array([[2e3, 0.0], [1e3, 0.0]])
        )
    with pytest.raises(ValueError, match="^'field' must be 'eardrum' when"):
        dataclasses.replace(
            result, field="free", eardrum_transfer_function=np.array([[1e3, 0.0]])
        )


def test_band_levels_are_heard_through_it() -> None:
    bands = np.full(29, 55.0)
    heard = psychoacoustics.loudness_moore_glasberg_from_third_octave(
        bands, field="eardrum", eardrum_transfer_function=[(20.0, 5.0)]
    )
    louder = psychoacoustics.loudness_moore_glasberg_from_third_octave(
        bands + 5.0, field="eardrum"
    )
    assert heard.loudness == pytest.approx(louder.loudness, rel=1e-9)


def test_the_result_reports_the_response_it_used() -> None:
    """Clause 10 e) asks for the contents of the correction file."""
    tone = [(1000.0, 60.0)]
    plain = psychoacoustics.loudness_moore_glasberg_from_spectrum(tone)
    assert plain.eardrum_transfer_function is None
    heard = psychoacoustics.loudness_moore_glasberg_from_spectrum(
        tone, field="eardrum", eardrum_transfer_function=ISO532_2_TDH39_RESPONSE
    )
    assert heard.eardrum_transfer_function is not None
    np.testing.assert_array_equal(
        heard.eardrum_transfer_function, ISO532_2_TDH39_RESPONSE
    )


@pytest.mark.parametrize("field", ["free", "diffuse"])
def test_a_field_brings_its_own_transfer_function(
    field: Literal["free", "diffuse"],
) -> None:
    with pytest.raises(ValueError, match="^'field' must be 'eardrum' when"):
        psychoacoustics.loudness_moore_glasberg_from_spectrum(
            [(1000.0, 60.0)], field=field, eardrum_transfer_function=[(1000.0, -3.0)]
        )


@pytest.mark.parametrize(
    ("rows", "message"),
    [
        ([], "must be a sequence of .frequency_Hz, difference_dB. pairs"),
        ([1000.0, -3.0], "must be a sequence of .frequency_Hz, difference_dB. pairs"),
        ([(1000.0, np.nan)], "must contain only finite values"),
        ([(2000.0, 0.0), (1000.0, -3.0)], "must be .* in strictly ascending order"),
        ([(1000.0, 0.0), (1000.0, -3.0)], "must be .* in strictly ascending order"),
        ([(-10.0, 0.0), (1000.0, -3.0)], "must be non-negative"),
    ],
)
def test_a_response_that_is_no_response_is_refused(
    rows: list[float] | list[tuple[float, float]], message: str
) -> None:
    named = f"'eardrum_transfer_function' {message}"
    with pytest.raises(ValueError, match=named):
        psychoacoustics.loudness_moore_glasberg_from_spectrum(
            [(1000.0, 60.0)], field="eardrum", eardrum_transfer_function=rows
        )
