#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Two ears that hear different sounds, in ISO 532-2:2017 and ISO 532-3:2023.

Neither standard prints an example with a different sound at each ear.  The
programs ISO publishes with them do take one, so the values asserted here come
from running those programs, and from the paper the binaural stage of both
standards was taken from.  The stage itself is worth a test of its own only
when the ears hear different frequencies: with the same frequency at both, the
smoothing of Formulae (10) and (11) moves the loudness by less than 0.3 %.
"""

from __future__ import annotations

import dataclasses
from typing import TYPE_CHECKING, Any, Literal

import numpy as np
import pytest
from reference_data import (
    ISO532_2_PROGRAM_TWO_EARS,
    ISO532_2_PROGRAM_TWO_EARS_BANDS,
    ISO532_2_PROGRAM_TWO_EARS_NOISE,
    ISO532_3_PROGRAM_TWO_EARS,
    MOORE_GLASBERG_2007_INTERAURAL_DIFFERENCE,
)

from phonometry import Signal, psychoacoustics
from phonometry._internal.ears import read_ears
from phonometry.psychoacoustics.loudness.moore_glasberg import _loudness_level

if TYPE_CHECKING:
    from collections.abc import Callable

FS = 32000.0
Components = tuple[tuple[float, float], ...]


def _tone(frequency: float, level: float, seconds: float = 0.3) -> np.ndarray:
    """A tone as the runs of the ISO 532-3 program had it, from k = 1."""
    k = np.arange(1, round(seconds * FS) + 1)
    amplitude = np.sqrt(2.0) * 2e-5 * 10.0 ** (level / 20.0)
    return np.asarray(amplitude * np.sin(2.0 * np.pi * frequency * k / FS))


def _white_noise(lower: float, upper: float, density: float) -> Components:
    """A band of white noise as the components of clause 5.3, 10 Hz apart."""
    return tuple((float(f), density + 10.0) for f in np.arange(lower + 5.0, upper, 10))


# --------------------------------------------------------------------------
# ISO 532-2: the program of Annex C and the paper behind clause 8
# --------------------------------------------------------------------------


@pytest.mark.parametrize("case", ISO532_2_PROGRAM_TWO_EARS, ids=lambda case: case[0])
def test_two_tones_follow_the_published_program(
    case: tuple[str, Components, Components, Any, tuple[float, float, float]],
) -> None:
    _, left, right, field, (total, at_left, at_right) = case
    result = psychoacoustics.loudness_moore_glasberg_from_spectrum(
        left, components_right=right, field=field
    )
    assert result.loudness == pytest.approx(total, rel=2e-4)
    assert result.loudness_left == pytest.approx(at_left, rel=2e-4, abs=1e-9)
    assert result.loudness_right == pytest.approx(at_right, rel=2e-4, abs=1e-9)


@pytest.mark.parametrize("case", ISO532_2_PROGRAM_TWO_EARS_NOISE)
def test_two_noises_follow_the_published_program(
    case: tuple[Any, Any, Any, tuple[float, float, float]],
) -> None:
    left, right, field, (total, at_left, at_right) = case
    result = psychoacoustics.loudness_moore_glasberg_from_spectrum(
        _white_noise(*left), components_right=_white_noise(*right), field=field
    )
    assert result.loudness == pytest.approx(total, rel=5e-4)
    assert result.loudness_left == pytest.approx(at_left, rel=5e-4)
    assert result.loudness_right == pytest.approx(at_right, rel=5e-4)


@pytest.mark.parametrize("case", ISO532_2_PROGRAM_TWO_EARS_BANDS)
def test_two_band_spectra_follow_the_published_program(
    case: tuple[Any, Any, Any, tuple[float, float, float]],
) -> None:
    left, right, field, (total, at_left, at_right) = case
    result = psychoacoustics.loudness_moore_glasberg_from_third_octave(
        left, band_levels_right=right, field=field
    )
    assert result.loudness == pytest.approx(total, rel=2e-3)
    assert result.loudness_left == pytest.approx(at_left, rel=2e-3)
    assert result.loudness_right == pytest.approx(at_right, rel=2e-3)


@pytest.mark.parametrize(
    ("difference", "percent"), MOORE_GLASBERG_2007_INTERAURAL_DIFFERENCE
)
def test_an_interaural_level_difference_weighs_as_the_authors_print(
    difference: float, percent: float
) -> None:
    edge = 2.0 ** (1.0 / 6.0)
    count = 46
    step = 2000.0 * (edge - 1.0 / edge) / count
    freqs = 2000.0 / edge + (np.arange(count) + 0.5) * step
    levels = np.full(count, 70.0 - 10.0 * np.log10(count))
    loud = np.column_stack((freqs, levels))
    soft = np.column_stack((freqs, levels - difference))
    one_ear = psychoacoustics.loudness_moore_glasberg_from_spectrum(
        loud, presentation="monaural"
    )
    both = psychoacoustics.loudness_moore_glasberg_from_spectrum(
        loud, components_right=soft
    )
    # Half a unit of the printed percentage.
    assert 100.0 * both.loudness / one_ear.loudness == pytest.approx(percent, abs=0.5)


def test_the_two_ears_can_be_exchanged() -> None:
    left = [(400.0, 65.0), (1000.0, 60.0)]
    right = [(3000.0, 55.0)]
    forward = psychoacoustics.loudness_moore_glasberg_from_spectrum(
        left, components_right=right
    )
    backward = psychoacoustics.loudness_moore_glasberg_from_spectrum(
        right, components_right=left
    )
    assert forward.loudness == pytest.approx(backward.loudness, rel=1e-12)
    assert forward.loudness_left == pytest.approx(backward.loudness_right, rel=1e-12)
    assert forward.specific_right is not None
    np.testing.assert_array_equal(forward.specific_right, backward.specific)


def test_equal_ears_are_one_sound_at_both_ears() -> None:
    tone = [(1000.0, 60.0)]
    one = psychoacoustics.loudness_moore_glasberg_from_spectrum(tone)
    two = psychoacoustics.loudness_moore_glasberg_from_spectrum(
        tone, components_right=tone
    )
    assert two.loudness == one.loudness
    assert one.specific_right is None
    assert (one.loudness_left, one.loudness_right) == (
        one.loudness / 2.0,
        one.loudness / 2.0,
    )
    assert two.loudness_left == pytest.approx(one.loudness_left, rel=1e-12)


def test_a_silent_ear_is_the_monaural_presentation() -> None:
    tone = [(1000.0, 60.0)]
    monaural = psychoacoustics.loudness_moore_glasberg_from_spectrum(
        tone, presentation="monaural"
    )
    silent = psychoacoustics.loudness_moore_glasberg_from_spectrum(
        tone, components_right=[]
    )
    assert silent.loudness == monaural.loudness
    assert (monaural.loudness_left, monaural.loudness_right) == (
        monaural.loudness,
        0.0,
    )


# --------------------------------------------------------------------------
# ISO 532-2: a recording of two channels
# --------------------------------------------------------------------------


def test_a_recording_reads_as_the_spectrum_at_each_ear() -> None:
    left = _tone(1000.0, 60.0, seconds=1.0)
    right = _tone(3000.0, 60.0, seconds=1.0)
    result = psychoacoustics.loudness_moore_glasberg(np.stack([left, right]), FS)
    lines = psychoacoustics.loudness_moore_glasberg_from_spectrum(
        [(1000.0, 60.0)], components_right=[(3000.0, 60.0)]
    )
    assert result.loudness == pytest.approx(lines.loudness, rel=1e-3)
    assert result.loudness_left == pytest.approx(lines.loudness_left, rel=1e-3)


_ENTRIES: list[Callable[..., Any]] = [
    psychoacoustics.loudness_moore_glasberg,
    psychoacoustics.loudness_moore_glasberg_time,
]


def _peak(result: object) -> float:
    if isinstance(result, psychoacoustics.MooreGlasbergTimeVaryingLoudness):
        return result.n_max
    assert isinstance(result, psychoacoustics.MooreGlasbergLoudness)
    return result.loudness


@pytest.mark.parametrize("analyze", _ENTRIES)
def test_every_layout_of_a_recording_gives_the_same_loudness(
    analyze: Callable[..., Any],
) -> None:
    pair = np.stack([_tone(1000.0, 60.0, 0.1), _tone(3000.0, 50.0, 0.1)])
    expected = _peak(analyze(pair, FS))
    assert _peak(analyze(pair.T, FS)) == expected
    assert _peak(analyze((pair[0], pair[1]), FS)) == expected
    assert _peak(analyze(Signal(pair, FS))) == expected


@pytest.mark.parametrize("analyze", _ENTRIES)
@pytest.mark.parametrize("shape", [(3, 4800), (4800, 3), (1, 4800), (2, 2, 2400)])
def test_anything_but_one_or_two_channels_is_refused(
    analyze: Callable[..., Any], shape: tuple[int, ...]
) -> None:
    record = np.zeros(shape)
    with pytest.raises(
        ValueError,
        match=r"^'x' must be a 1-D time series, or a recording of two channels",
    ):
        analyze(record, FS)


@pytest.mark.parametrize("analyze", _ENTRIES)
def test_a_signal_is_never_read_by_its_samples(analyze: Callable[..., Any]) -> None:
    """Eight channels of two samples are eight channels, not two ears."""
    record = Signal(np.ones((8, 2)), FS)
    with pytest.raises(ValueError, match=r"got shape \(8, 2\)"):
        analyze(record)


@pytest.mark.parametrize("analyze", _ENTRIES)
def test_ears_of_different_lengths_are_named_as_that(
    analyze: Callable[..., Any],
) -> None:
    for uneven in ([np.ones(100), np.ones(90)], ([0.1] * 100, [0.1] * 90)):
        with pytest.raises(ValueError, match="100 samples for the left ear and 90"):
            analyze(uneven, FS)


@pytest.mark.parametrize("analyze", _ENTRIES)
def test_a_list_of_signals_is_refused_by_name(analyze: Callable[..., Any]) -> None:
    """Its samples would stack and the calibration of each would be lost."""
    ear = Signal(_tone(1000.0, 60.0, 0.05) / 2.0, FS, calibration_factor=2.0)
    with pytest.raises(TypeError, match="^'x' must be one recording, not a list"):
        analyze([ear, ear], FS)


@pytest.mark.parametrize("analyze", _ENTRIES)
def test_a_value_that_is_not_finite_is_refused_at_either_ear(
    analyze: Callable[..., Any],
) -> None:
    for ear in (0, 1):
        pair = np.stack([_tone(1000.0, 60.0, 0.05)] * 2)
        pair[ear, 100] = np.nan
        with pytest.raises(ValueError, match="^'x' must contain only finite samples"):
            analyze(pair, FS)


@pytest.mark.parametrize("analyze", _ENTRIES)
def test_a_missing_signal_is_named_as_that(analyze: Callable[..., Any]) -> None:
    with pytest.raises(ValueError, match="^'x' must be a signal, not None"):
        analyze(None, FS)


def test_the_shapes_that_could_be_read_two_ways() -> None:
    """Two by two is read by rows, and two arrays without axes are two samples."""
    left, right = read_ears(np.array([[1.0, 2.0], [3.0, 4.0]]))
    np.testing.assert_array_equal(left, [1.0, 2.0])
    np.testing.assert_array_equal(right, [3.0, 4.0])
    one, none = read_ears([np.array(0.5), np.array(0.4)])
    np.testing.assert_array_equal(one, [0.5, 0.4])
    assert none is None


@pytest.mark.parametrize("analyze", _ENTRIES)
@pytest.mark.parametrize("presentation", ["diotic", "monaural"])
def test_two_channels_are_refused_where_one_sound_is_heard(
    analyze: Callable[..., Any], presentation: str
) -> None:
    """A channel is neither dropped nor labelled as the same sound.

    The check comes before the samples are read: the right channel holds a NaN
    that the caller would otherwise be told about first.
    """
    pair = np.stack([_tone(1000.0, 60.0, 0.05), np.full(1600, np.nan)])
    with pytest.raises(
        ValueError,
        match="^'presentation' must be 'binaural' for a two-channel 'x'",
    ):
        analyze(pair, FS, presentation=presentation)


@pytest.mark.parametrize("presentation", ["diotic", "monaural"])
def test_a_second_spectrum_is_refused_where_one_sound_is_heard(
    presentation: Literal["diotic", "monaural"],
) -> None:
    tone = [(1000.0, 60.0)]
    with pytest.raises(ValueError, match="when 'components_right' is given"):
        psychoacoustics.loudness_moore_glasberg_from_spectrum(
            tone, components_right=tone, presentation=presentation
        )
    bands = [50.0] * 29
    with pytest.raises(ValueError, match="when 'band_levels_right' is given"):
        psychoacoustics.loudness_moore_glasberg_from_third_octave(
            bands, band_levels_right=bands, presentation=presentation
        )


def test_a_fault_at_the_right_ear_is_reported_by_its_own_name() -> None:
    tone = [(1000.0, 60.0)]
    with pytest.raises(ValueError, match="^'components_right' must be a sequence"):
        psychoacoustics.loudness_moore_glasberg_from_spectrum(
            tone, components_right=[1000.0, 60.0]
        )
    bands = [50.0] * 29
    with pytest.raises(ValueError, match="^'band_levels_right' must contain exactly"):
        psychoacoustics.loudness_moore_glasberg_from_third_octave(
            bands, band_levels_right=bands[:28]
        )


# --------------------------------------------------------------------------
# ISO 532-2: what the result holds
# --------------------------------------------------------------------------


def _two_ear_result() -> psychoacoustics.MooreGlasbergLoudness:
    return psychoacoustics.loudness_moore_glasberg_from_spectrum(
        [(1000.0, 60.0)], components_right=[(3000.0, 60.0)]
    )


def test_a_total_that_the_two_ears_do_not_give_is_refused() -> None:
    result = _two_ear_result()
    other = psychoacoustics.loudness_moore_glasberg_from_spectrum([(1000.0, 60.0)])
    with pytest.raises(ValueError, match="must be the sum over the two ears"):
        dataclasses.replace(
            result, loudness=other.loudness, loudness_level=other.loudness_level
        )


@pytest.mark.parametrize("name", ["specific", "specific_right"])
def test_a_negative_pattern_is_refused_under_a_total_that_adds_up(name: str) -> None:
    """The clipped ratios of the inhibition turned it into a negative ear."""
    result = _two_ear_result()
    size = result.erb_number.size
    patterns = {"specific": np.full(size, 10.0), "specific_right": np.full(size, 10.0)}
    patterns[name] = np.full(size, -1.0)
    total = 334.8  # 37.2 Cam times 10 sone/Cam in one ear and -1 in the other
    level = float(np.asarray(_loudness_level(total)))
    with pytest.raises(ValueError, match=f"'{name}' must not be negative anywhere"):
        dataclasses.replace(result, **patterns, loudness=total, loudness_level=level)


def test_a_second_pattern_needs_a_binaural_presentation() -> None:
    result = _two_ear_result()
    with pytest.raises(ValueError, match="'presentation' must be 'binaural' when"):
        dataclasses.replace(result, presentation="diotic")


def test_a_second_pattern_needs_the_grid_of_the_inhibition() -> None:
    result = _two_ear_result()
    assert result.specific_right is not None
    with pytest.raises(ValueError, match="'erb_number' must run from 1.8 Cam"):
        dataclasses.replace(
            result,
            specific=result.specific[::2],
            specific_right=result.specific_right[::2],
            erb_number=result.erb_number[::2],
            frequencies=result.frequencies[::2],
        )
    with pytest.raises(ValueError, match="'erb_number' must run from 1.8 Cam"):
        dataclasses.replace(result, erb_number=result.erb_number + 1.0)


def test_a_second_pattern_of_another_shape_is_refused() -> None:
    result = _two_ear_result()
    assert result.specific_right is not None
    with pytest.raises(ValueError, match="specific_right"):
        dataclasses.replace(result, specific_right=result.specific_right[:-1])
    with pytest.raises(ValueError, match="specific_right"):
        dataclasses.replace(result, specific_right=result.specific_right[None, :])


# --------------------------------------------------------------------------
# ISO 532-3
# --------------------------------------------------------------------------


@pytest.mark.parametrize("case", ISO532_3_PROGRAM_TWO_EARS)
def test_two_tones_in_time_follow_the_published_program(
    case: tuple[Any, Any, Any, tuple[float, float, float]],
) -> None:
    """Within 0.5 %, where clause 8 allows 2.8 phon, some 20 %.

    The pair of 1 kHz and 3 kHz is the one that holds the smoothing of
    Formulae (14) and (15): without it the sound reads 14 % too loud.
    """
    left, right, field, (total, at_left, at_right) = case
    tone = _tone(*left)
    other = np.zeros_like(tone) if right is None else _tone(*right)
    result = psychoacoustics.loudness_moore_glasberg_time(
        np.stack([tone, other]), FS, field=field
    )
    assert result.n_max == pytest.approx(total, rel=5e-3)
    assert result.long_term_loudness_left is not None
    assert result.long_term_loudness_right is not None
    at = int(np.argmax(result.long_term_loudness))
    assert result.long_term_loudness_left[at] == pytest.approx(at_left, rel=5e-3)
    assert result.long_term_loudness_right[at] == pytest.approx(
        at_right, rel=5e-3, abs=1e-9
    )


def test_the_traces_of_the_ears_add_up_and_their_peaks_do_not() -> None:
    """Left ear first, then the right: each peaks while the other decays."""
    first = np.concatenate([_tone(1000.0, 75.0, 0.1), np.zeros(6400)])
    second = np.concatenate([np.zeros(3200), _tone(1000.0, 60.0, 0.1), np.zeros(3200)])
    result = psychoacoustics.loudness_moore_glasberg_time(np.stack([first, second]), FS)
    left, right = result.long_term_loudness_left, result.long_term_loudness_right
    assert left is not None
    assert right is not None
    np.testing.assert_allclose(left + right, result.long_term_loudness, rtol=1e-12)
    assert left.max() + right.max() > 1.05 * result.n_max
    short_left, short_right = (
        result.short_term_loudness_left,
        result.short_term_loudness_right,
    )
    assert short_left is not None
    assert short_right is not None
    np.testing.assert_allclose(
        short_left + short_right, result.short_term_loudness, rtol=1e-12
    )
    assert np.argmax(short_left) < np.argmax(short_right)


def test_one_channel_has_no_traces_per_ear() -> None:
    result = psychoacoustics.loudness_moore_glasberg_time(_tone(1000.0, 60.0, 0.05), FS)
    assert result.short_term_loudness_left is None
    assert result.long_term_loudness_right is None


def test_traces_per_ear_come_together_and_add_up() -> None:
    pair = np.stack([_tone(1000.0, 60.0, 0.05), _tone(3000.0, 60.0, 0.05)])
    result = psychoacoustics.loudness_moore_glasberg_time(pair, FS)
    with pytest.raises(ValueError, match="1 of the four traces are missing"):
        dataclasses.replace(result, long_term_loudness_right=None)
    halved = result.long_term_loudness / 2.0
    with pytest.raises(ValueError, match="must add up to 'long_term_loudness'"):
        dataclasses.replace(result, long_term_loudness_left=halved)
    halved = result.short_term_loudness / 2.0
    with pytest.raises(ValueError, match="must add up to 'short_term_loudness'"):
        dataclasses.replace(result, short_term_loudness_left=halved)
    with pytest.raises(ValueError, match="must not be negative in any frame"):
        dataclasses.replace(
            result,
            long_term_loudness_left=-result.long_term_loudness,
            long_term_loudness_right=2.0 * result.long_term_loudness,
        )
    assert result.short_term_loudness_right is not None
    with pytest.raises(ValueError, match="short_term_loudness_right"):
        dataclasses.replace(
            result, short_term_loudness_right=result.short_term_loudness_right[:-1]
        )
    with pytest.raises(ValueError, match="'presentation' must be 'binaural' when"):
        dataclasses.replace(result, presentation="monaural")
