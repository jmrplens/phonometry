#  Copyright (c) 2026. Jose Manuel Requena Plens
"""ISO 532-2:2017 (Moore-Glasberg) stationary loudness conformance tests.

The primary oracle is Annex B of the standard, which tabulates the calculated
loudness (sone) and loudness level (phon) for a set of reference signals:
sinusoidal tones (B.1), bands of white and pink noise (B.2), multiple-tone
complexes (B.3) and a tone in noise (B.4).  These informative values are
reproduced here to within a tolerance well inside the standard's own expanded
uncertainty (2.8 phon, clause 9).  The definitional anchor of the sone
(clause 3.17) - a 1 kHz tone at 40 dB SPL, binaural, free field = 1.000 sone /
40 phon - is asserted end-to-end; it follows from the tabulated calibration
constant C = 0.0617 sone/Cam (Formula 7) without any tuning.

The remaining checks are internal consistency properties the model implies:
monotonicity in level, the +10 phon ~ x2 sone rule, free/diffuse/eardrum
differences, silence and input validation.
"""

import dataclasses

import numpy as np
import pytest
from reference_data import (
    ISO532_2_PROGRAM_DIOTIC,
    ISO532_2_PROGRAM_ONE_BAND_80DB,
)

from phonometry import psychoacoustics

FS = 48000


def _white_band(f_lo: float, f_hi: float, spectrum_density_level: float) -> list:
    """White-noise band as components spaced 10 Hz (clause 5.3).

    Level of each component = spectrum density level + 10 dB (10 Hz spacing).
    The first one stands half a spacing inside the band, as in EXAMPLE 1 of the
    clause: 205, 215 ... 495 Hz for a band from 200 Hz to 500 Hz.
    """
    return [
        (float(f), spectrum_density_level + 10.0)
        for f in np.arange(f_lo + 5.0, f_hi, 10.0)
    ]


def _pink_band(f_lo: float, f_hi: float, density_at_1k: float) -> list:
    """Pink-noise band as components spaced 10 Hz (clause 5.3).

    The power per hertz is inversely proportional to frequency, 10 lg 2 dB per
    octave; the value at 1 kHz is ``density_at_1k``.
    The components stand where those of :func:`_white_band` do.
    """
    comps = []
    for f in np.arange(f_lo + 5.0, f_hi, 10.0):
        level = density_at_1k - 10.0 * np.log10(f / 1000.0)
        comps.append((float(f), level + 10.0))
    return comps


# --------------------------------------------------------------------------
# Definitional anchor (clause 3.17 / Annex B.1.1)
# --------------------------------------------------------------------------


def test_anchor_1khz_40db_is_one_sone() -> None:
    result = psychoacoustics.loudness_moore_glasberg_from_spectrum([(1000.0, 40.0)])
    # C is the standard's tabulated constant; the anchor emerges near-exactly.
    assert result.loudness == pytest.approx(1.0, abs=0.01)
    assert result.loudness_level == pytest.approx(40.0, abs=0.3)


def test_anchor_single_ear_is_two_thirds_of_binaural() -> None:
    binaural = psychoacoustics.loudness_moore_glasberg_from_spectrum(
        [(1000.0, 40.0)]
    ).loudness
    monaural = psychoacoustics.loudness_moore_glasberg_from_spectrum(
        [(1000.0, 40.0)], presentation="monaural"
    ).loudness
    # Diotic binaural loudness is 1.5x the single-ear loudness (clause 8.1).
    assert binaural / monaural == pytest.approx(1.5, abs=0.02)


def test_calibration_constant_is_the_tabulated_c() -> None:
    # ISO 532-2 Formula (7) tabulates C = 0.0617 sone/Cam; the implementation
    # must use the standard's value verbatim (shared oracle in
    # tests/reference_data/).
    from reference_data import ISO532_2_C

    from phonometry.psychoacoustics.loudness.moore_glasberg import _C_SONE

    assert _C_SONE == ISO532_2_C


# --------------------------------------------------------------------------
# Annex B.1 - sinusoidal tones
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("level", "sone", "phon"),
    [
        (10.0, 0.03, 10.0),
        (20.0, 0.14, 20.0),
        (30.0, 0.43, 30.0),
        (40.0, 1.0, 40.0),
        (50.0, 2.1, 50.0),
        (60.0, 4.1, 60.0),
        (70.0, 8.1, 70.0),
        (80.0, 15.8, 80.0),
    ],
)
def test_b1_1_tone_1khz_free_binaural(level: float, sone: float, phon: float) -> None:
    result = psychoacoustics.loudness_moore_glasberg_from_spectrum([(1000.0, level)])
    assert result.loudness == pytest.approx(sone, rel=0.05, abs=0.01)
    assert result.loudness_level == pytest.approx(phon, abs=1.0)


@pytest.mark.parametrize(
    ("level", "sone", "phon"),
    [(20.0, 0.35, 28.0), (40.0, 1.8, 48.0), (60.0, 7.0, 68.0), (80.0, 27.2, 87.5)],
)
def test_b1_2_tone_3khz_free_binaural(level: float, sone: float, phon: float) -> None:
    result = psychoacoustics.loudness_moore_glasberg_from_spectrum([(3000.0, level)])
    assert result.loudness == pytest.approx(sone, rel=0.05)
    # Annex B.1.2 phon column (reproduces to < 0.1 phon).
    assert result.loudness_level == pytest.approx(phon, abs=0.15)


@pytest.mark.parametrize(
    ("level", "sone", "phon"),
    [(20.0, 0.07, 14.7), (40.0, 0.54, 32.7), (60.0, 2.31, 51.5), (80.0, 8.82, 71.4)],
)
def test_b1_3_tone_1khz_earphone_monaural(
    level: float, sone: float, phon: float
) -> None:
    result = psychoacoustics.loudness_moore_glasberg_from_spectrum(
        [(1000.0, level)], field="eardrum", presentation="monaural"
    )
    assert result.loudness == pytest.approx(sone, rel=0.05)
    # Annex B.1.3 phon column (reproduces to < 0.1 phon).
    assert result.loudness_level == pytest.approx(phon, abs=0.15)


def test_b1_4_tone_100hz_50db_free_binaural() -> None:
    result = psychoacoustics.loudness_moore_glasberg_from_spectrum([(100.0, 50.0)])
    assert result.loudness == pytest.approx(0.351, abs=0.0015)
    assert result.loudness_level == pytest.approx(28.0, abs=0.15)


# --------------------------------------------------------------------------
# Annex B.2 - filtered noise
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("f_lo", "f_hi", "density", "sone", "phon"),
    [
        (950.0, 1050.0, 40.0, 4.21, 60.2),  # B.2.1, and B.2.2 at 60 dB overall
        (500.0, 1500.0, 40.0, 14.17, 78.4),  # B.2.1
        (500.0, 1500.0, 30.0, 7.97, 69.9),  # B.2.2
    ],
)
def test_b2_1_b2_2_white_noise(
    f_lo: float, f_hi: float, density: float, sone: float, phon: float
) -> None:
    # Half of the last printed digit, so a level X formed over a rectangular
    # band (clause 7.4 asks for a rounded exponential) does not pass: it reads
    # 4.24 sone for the 100 Hz band.
    result = psychoacoustics.loudness_moore_glasberg_from_spectrum(
        _white_band(f_lo, f_hi, density)
    )
    assert result.loudness == pytest.approx(sone, abs=0.005)
    assert result.loudness_level == pytest.approx(phon, abs=0.1)


@pytest.mark.parametrize(
    ("density", "sone", "phon"),
    [(0.0, 3.64, 58.1), (20.0, 15.85, 80.0), (40.0, 48.59, 95.2)],
)
def test_b2_3_pink_noise(density: float, sone: float, phon: float) -> None:
    result = psychoacoustics.loudness_moore_glasberg_from_spectrum(
        _pink_band(50.0, 15000.0, density)
    )
    assert result.loudness == pytest.approx(sone, abs=0.005)
    # Annex B.2.3 phon column (reproduces to < 0.1 phon).
    assert result.loudness_level == pytest.approx(phon, abs=0.15)


@pytest.mark.parametrize(
    ("level", "sone", "phon"),
    [
        (0.0, 0.077, 15.4),
        (10.0, 0.69, 35.5),
        (20.0, 2.54, 52.8),
        (30.0, 6.25, 66.2),
        (40.0, 12.6, 76.7),
        (50.0, 23.1, 85.2),
    ],
)
def test_b2_4_broadband_third_octave_binaural(
    level: float, sone: float, phon: float
) -> None:
    result = psychoacoustics.loudness_moore_glasberg_from_third_octave([level] * 29)
    # Half of the last printed digit.  It tells the band system apart: base-ten
    # bands read 0.696 sone at 10 dB and 6.259 at 30 dB.
    half_digit = 0.5 * 10.0 ** (-3 if sone < 0.1 else -2 if sone < 10.0 else -1)
    assert result.loudness == pytest.approx(sone, abs=half_digit)
    # Annex B.2.4 phon column (reproduces to < 0.1 phon).
    assert result.loudness_level == pytest.approx(phon, abs=0.15)


@pytest.mark.parametrize(
    ("level", "sone", "phon"),
    [
        (10.0, 0.08, 16.0),
        (20.0, 0.72, 35.9),
        (30.0, 2.41, 52.0),
        (40.0, 5.55, 64.4),
        (50.0, 10.7, 74.3),
    ],
)
def test_b2_5_broadband_third_octave_monaural(
    level: float, sone: float, phon: float
) -> None:
    result = psychoacoustics.loudness_moore_glasberg_from_third_octave(
        [level] * 29, field="eardrum", presentation="monaural"
    )
    # Half of the last printed digit, with one part in ten thousand for two rows:
    # at 50 dB ISO's program computes 10.7509 where the annex prints 10.7, and at
    # 40 dB it computes 5.5455 and the library 5.5449 for a printed 5.55.  The row
    # at 0 dB per band is left out: the annex prints 0.0004 sone and calls it
    # inaudible, and that program computes 0.0007.
    half_digit = 0.05 if sone > 10.0 else 0.005
    assert result.loudness == pytest.approx(sone, abs=half_digit + 1e-4 * sone)
    # Annex B.2.5 phon column (reproduces to < 0.1 phon).
    assert result.loudness_level == pytest.approx(phon, abs=0.15)


# --------------------------------------------------------------------------
# Annex B.3 - multiple tones, and B.4 - tone with noise
# --------------------------------------------------------------------------


def test_b3_1_three_close_tones() -> None:
    comps = [(1500.0, 60.0), (1600.0, 60.0), (1700.0, 60.0)]
    result = psychoacoustics.loudness_moore_glasberg_from_spectrum(comps)
    assert result.loudness == pytest.approx(6.31, abs=0.005)
    assert result.loudness_level == pytest.approx(66.3, abs=0.1)


def test_b3_2_three_spread_tones_louder_than_close() -> None:
    close = psychoacoustics.loudness_moore_glasberg_from_spectrum(
        [(1500.0, 60.0), (1600.0, 60.0), (1700.0, 60.0)]
    ).loudness
    spread = psychoacoustics.loudness_moore_glasberg_from_spectrum(
        [(1000.0, 60.0), (1600.0, 60.0), (2400.0, 60.0)]
    ).loudness
    assert spread == pytest.approx(12.49, abs=0.015)
    # Wider spectral spacing is louder (less mutual masking), Annex B.3 note.
    assert spread > close


def test_b3_3_harmonic_complex() -> None:
    comps = [(float(f), 30.0) for f in range(100, 1001, 100)]
    result = psychoacoustics.loudness_moore_glasberg_from_spectrum(comps)
    assert result.loudness == pytest.approx(2.00, abs=0.005)
    assert result.loudness_level == pytest.approx(49.4, abs=0.2)


def test_b4_tone_with_noise_less_overlap_is_louder() -> None:
    overlap = psychoacoustics.loudness_moore_glasberg_from_spectrum(
        [(1000.0, 60.0), *_white_band(950.0, 1050.0, 40.0)]
    ).loudness
    apart = psychoacoustics.loudness_moore_glasberg_from_spectrum(
        [(1000.0, 60.0), *_white_band(1450.0, 1550.0, 40.0)]
    ).loudness
    assert overlap == pytest.approx(5.09, abs=0.005)
    assert apart == pytest.approx(7.17, abs=0.005)
    # Reduced spectral overlap of tone and noise is louder (Annex B.4.2 note).
    assert apart > overlap


# --------------------------------------------------------------------------
# The program ISO publishes with the standard (Annex C), run on sounds whose
# components share an ERB: the level X of clause 7.4 decides them
# --------------------------------------------------------------------------


@pytest.mark.parametrize("case", ISO532_2_PROGRAM_DIOTIC, ids=lambda case: case[0])
def test_the_level_around_a_component_follows_the_published_program(
    case: tuple[str, tuple[tuple[float, float], ...], float],
) -> None:
    """Tones closer than an ERB load one another through a rounded-exponential filter.

    A rectangular band one ERB wide, which clause 7.4 rules out, counts a
    neighbour whole or not at all: it reads the pair at 250 Hz 3.7 % too loud and
    the five tones from 500 Hz up 2.3 % too soft.
    """
    _, components, sone = case
    result = psychoacoustics.loudness_moore_glasberg_from_spectrum(components)
    assert result.loudness == pytest.approx(sone, rel=2e-4)


def test_gathering_the_components_does_not_move_the_level_around_them() -> None:
    """The level X of a dense spectrum equals the sum over every pair of components.

    The oracle is Formulae (2) to (4) written out for each component, on a
    noise with a tone 40 dB above it, the case the gathering could blur.
    """
    from phonometry.psychoacoustics.loudness.moore_glasberg import _source_levels

    rng = np.random.default_rng(1210)
    freqs = np.arange(20.0, 4000.0, 1.7)
    powers = rng.exponential(1e3, freqs.size)
    powers[600] *= 1e4
    direct = np.empty(freqs.size)
    for j, fc in enumerate(freqs):
        pg = 4.0 * np.abs(freqs - fc) / (24.673 * (0.004368 * fc + 1.0))
        weight = (1.0 + pg) * np.exp(-pg) * (freqs <= 5.0 * fc)
        direct[j] = 10.0 * np.log10(np.sum(weight * powers))
    np.testing.assert_allclose(_source_levels(freqs, powers), direct, atol=2e-3)


@pytest.mark.parametrize("far", [(100.0, 0.0), (300.0, 60.0), (20.0, -2500.0)])
def test_a_far_tone_does_not_change_the_level_around_a_close_pair(
    far: tuple[float, float],
) -> None:
    """X is not read across an empty stretch of the spectrum.

    Two tones 0.9 Hz apart share a cell.  Reading X on the straight line from
    their mean to a tone several ERB away made a quiet tone at 100 Hz take
    0.06 % off their loudness.  The oracle is Formulae (2) to (4) written out
    over every pair of components.
    """
    from phonometry.psychoacoustics.loudness.moore_glasberg import _source_levels

    components = np.array(sorted([(1000.0, 90.0), (1000.9, 90.0), far]))
    freqs, powers = components[:, 0], 10.0 ** (components[:, 1] / 10.0)
    direct = []
    for fc in freqs[freqs > 999.0]:
        pg = 4.0 * np.abs(freqs - fc) / (24.673 * (0.004368 * fc + 1.0))
        weight = (1.0 + pg) * np.exp(-pg) * (freqs <= 5.0 * fc)
        direct.append(10.0 * np.log10(np.sum(weight * powers)))
    levels = _source_levels(freqs, powers)[freqs > 999.0]
    np.testing.assert_allclose(levels, direct, atol=1e-3)


def test_a_component_too_weak_to_have_a_power_changes_nothing() -> None:
    """Powers that underflow to zero leave the loudness of the rest as it was."""
    tone = psychoacoustics.loudness_moore_glasberg_from_spectrum([(1000.0, 60.0)])
    with_underflow = psychoacoustics.loudness_moore_glasberg_from_spectrum(
        [(1000.0, 60.0), (2000.0, -4000.0)]
    )
    nothing = psychoacoustics.loudness_moore_glasberg_from_spectrum([(1000.0, -4000.0)])
    assert with_underflow.loudness == tone.loudness
    assert nothing.loudness == 0.0


# --------------------------------------------------------------------------
# One-third-octave bands as components (clause 5.5)
# --------------------------------------------------------------------------


def test_every_band_keeps_the_level_it_was_given() -> None:
    """The components of a band add up to its level, and the bands meet.

    Components on the multiples of 10 Hz left the 160 Hz band, 37 Hz wide, with
    three of them and 0.92 dB short.
    """
    from phonometry.psychoacoustics.loudness.moore_glasberg import (
        _third_octave_components,
    )

    centres = 1000.0 * 2.0 ** (np.arange(-16, 13) / 3.0)
    levels = np.linspace(30.0, 72.0, 29)
    freqs, component_levels = _third_octave_components(levels)
    band = np.floor(3.0 * np.log2(freqs / centres[0]) + 0.5).astype(int)
    power = np.bincount(band, 10.0 ** (component_levels / 10.0))
    np.testing.assert_allclose(10.0 * np.log10(power), levels, atol=1e-9)
    spacing = np.diff(freqs)
    fine = freqs[1:] < 125.0 * 2.0 ** (1.0 / 6.0)
    assert np.all(np.abs(spacing[fine] - 1.0) < 0.1)
    assert np.all(np.abs(spacing[~fine][1:] - 10.0) < 1.0)


@pytest.mark.parametrize(("band", "sone"), ISO532_2_PROGRAM_ONE_BAND_80DB)
def test_one_band_alone_follows_the_published_program(band: int, sone: float) -> None:
    """A single band at 80 dB, the others empty, against the program of Annex C.

    Full spectra hide an error in one band behind its neighbours, which is why
    Annex B.2.4 and B.2.5 did not show the 25 Hz band 21 % too loud.
    """
    levels = np.full(29, -100.0)
    levels[band] = 80.0
    result = psychoacoustics.loudness_moore_glasberg_from_third_octave(levels)
    assert result.loudness == pytest.approx(sone, rel=2e-3)


# --------------------------------------------------------------------------
# Internal cross-checks
# --------------------------------------------------------------------------


def test_monotonic_in_level() -> None:
    values = [
        psychoacoustics.loudness_moore_glasberg_from_spectrum([(1000.0, lvl)]).loudness
        for lvl in (20.0, 40.0, 60.0, 80.0)
    ]
    assert values[0] < values[1] < values[2] < values[3]


def test_a_1_khz_tone_on_straight_lines_through_table_5() -> None:
    """Clause 8.2: how far a 1 kHz tone reads from its own level, pinned.

    Clause 3.15 defines the loudness level by the 1 kHz tone, binaural in a
    free field, and clause 8.2 builds Table 5 from it, so such a tone would
    read its own level if the rows were read as the definition samples them.
    Table 5 prints rows and no rule between them.  ISO 532-2 keeps straight
    lines in phon over lg N, the reading of the program published with it,
    which computed the levels printed in Annex B: that annex is the worked
    example of the standard, and its levels are held here as printed (the
    tests of Annex B above).  A monotone cubic through the same rows would
    bring the tone within 0.09 phon of its level, but would take printed
    levels of Annex B off their last digit, B.1.5 to 12.4 phon for the
    printed 12.5 among them.  ISO 532-3, whose program reads a finer table of
    its own and no straight lines, takes the cubic (``test_moore_glasberg_time``).
    On straight lines the tone reads its level within 0.194 phon from 5 dB to
    120 dB, the worst at 12.6 dB, and that departure is pinned here so it
    cannot drift unseen.  From 120 dB up it reads the 120 phon of the last row.
    """
    levels = np.union1d(np.arange(5.0, 120.01, 1.0), np.arange(10.0, 20.01, 0.1))
    levels = np.round(levels, 1)
    read = np.array(
        [
            psychoacoustics.loudness_moore_glasberg_from_spectrum(
                [(1000.0, float(level))]
            ).loudness_level
            for level in levels
        ]
    )
    departure = read - levels
    assert float(levels[np.argmax(departure)]) == pytest.approx(12.6)
    assert float(np.max(departure)) == pytest.approx(0.1936, abs=5e-4)
    assert float(np.min(departure)) > -0.08


@pytest.mark.parametrize(("level", "phon"), [(130.0, 120.0), (-5.0, 0.0)])
def test_the_loudness_level_is_held_at_the_ends_of_table_5(
    level: float, phon: float
) -> None:
    """Beyond its first and last rows Table 5 is held, not extended.

    A 1 kHz tone at 130 dB gives 760 sone, past the 306 sone of the last row,
    and reads 120 phon; one at -5 dB gives 0.000113 sone, below the 0.001 sone
    of the first row, and reads 0 phon.  The straight lines of the last and
    the first two rows carried on past the ends would read 130.0 phon and
    -3.5 phon.
    """
    result = psychoacoustics.loudness_moore_glasberg_from_spectrum([(1000.0, level)])
    assert result.loudness > 0.0
    assert result.loudness_level == pytest.approx(phon, abs=1e-9)


def test_ten_phon_doubles_loudness() -> None:
    # A +10 phon step doubles the loudness in sone (clause 3.17 note 4).
    for phon in (50.0, 60.0, 70.0):
        low = psychoacoustics.loudness_moore_glasberg_from_spectrum(
            [(1000.0, phon)]
        ).loudness
        high = psychoacoustics.loudness_moore_glasberg_from_spectrum(
            [(1000.0, phon + 10.0)]
        ).loudness
        assert high / low == pytest.approx(2.0, rel=0.1)


def test_free_and_diffuse_differ() -> None:
    free = psychoacoustics.loudness_moore_glasberg_from_spectrum(
        [(3000.0, 60.0)], field="free"
    )
    diffuse = psychoacoustics.loudness_moore_glasberg_from_spectrum(
        [(3000.0, 60.0)], field="diffuse"
    )
    assert free.loudness != pytest.approx(diffuse.loudness, rel=1e-3)


def test_silence_is_zero() -> None:
    empty = psychoacoustics.loudness_moore_glasberg_from_spectrum([])
    assert empty.loudness == 0.0
    assert empty.loudness_level == 0.0
    assert np.all(empty.specific == 0.0)
    quiet = psychoacoustics.loudness_moore_glasberg_from_third_octave([-80.0] * 29)
    assert quiet.loudness < 1e-3


def test_ballpark_agreement_with_zwicker_broadband() -> None:
    # Different model, so only order-of-magnitude agreement is expected.

    levels_28 = [60.0] * 28  # ISO 532-1 uses 28 bands (25 Hz..12.5 kHz)
    zwicker = psychoacoustics.loudness_zwicker_from_spectrum(levels_28).loudness
    moore = psychoacoustics.loudness_moore_glasberg_from_third_octave(
        [60.0] * 29
    ).loudness
    assert 0.4 < moore / zwicker < 2.5


# --------------------------------------------------------------------------
# Structure, signal path and validation
# --------------------------------------------------------------------------


def test_result_structure() -> None:
    result = psychoacoustics.loudness_moore_glasberg_from_spectrum([(1000.0, 60.0)])
    assert isinstance(result, psychoacoustics.MooreGlasbergLoudness)
    assert result.specific.shape == (372,)
    assert result.erb_number.shape == (372,)
    assert result.frequencies.shape == (372,)
    assert result.erb_number[0] == pytest.approx(1.8)
    assert result.erb_number[-1] == pytest.approx(38.9)
    assert result.field == "free"
    assert result.presentation == "binaural"
    # Specific loudness peaks near the 1 kHz filter (~15.6 Cam).
    peak_cam = result.erb_number[int(np.argmax(result.specific))]
    assert 14.0 < peak_cam < 17.0


def _tone_signal(
    level: float, freq: float = 1000.0, seconds: float = 1.0
) -> np.ndarray:
    t = np.arange(int(FS * seconds)) / FS
    amp = np.sqrt(2.0) * 2e-5 * 10 ** (level / 20.0)
    return amp * np.sin(2.0 * np.pi * freq * t)


def test_signal_path_monotonic_and_calibrated() -> None:
    low = psychoacoustics.loudness_moore_glasberg(_tone_signal(40.0), FS)
    high = psychoacoustics.loudness_moore_glasberg(_tone_signal(60.0), FS)
    assert isinstance(low, psychoacoustics.MooreGlasbergLoudness)
    assert high.loudness > low.loudness
    # The signal path builds a narrowband spectrum, so a pure tone reduces to a
    # single component and reproduces the definitional anchor.
    assert 0.5 < low.loudness < 8.0


def test_signal_path_anchor_is_one_sone() -> None:
    # A calibrated 1 kHz tone at 40 dB SPL is the definitional anchor of the
    # sone (clause 3.17): the signal path must reproduce 1.000 sone / 40 phon,
    # the same value as the exact spectrum path for a single 1 kHz line.
    result = psychoacoustics.loudness_moore_glasberg(_tone_signal(40.0), FS)
    assert result.loudness == pytest.approx(1.0, abs=0.02)
    assert result.loudness_level == pytest.approx(40.0, abs=0.5)


def test_signal_path_matches_spectrum_for_multitone() -> None:
    # The narrowband signal path must agree with the exact sinusoidal-component
    # (clause 5.2/5.4) spectrum path for a multi-tone signal.
    signal = (
        _tone_signal(50.0, freq=400.0)
        + _tone_signal(50.0, freq=1000.0)
        + _tone_signal(50.0, freq=2500.0)
    )
    from_signal = psychoacoustics.loudness_moore_glasberg(signal, FS).loudness
    from_spectrum = psychoacoustics.loudness_moore_glasberg_from_spectrum(
        [(400.0, 50.0), (1000.0, 50.0), (2500.0, 50.0)]
    ).loudness
    assert from_signal == pytest.approx(from_spectrum, rel=0.02)


def test_diotic_alias_matches_binaural() -> None:
    a = psychoacoustics.loudness_moore_glasberg_from_spectrum(
        [(1000.0, 60.0)], presentation="binaural"
    )
    b = psychoacoustics.loudness_moore_glasberg_from_spectrum(
        [(1000.0, 60.0)], presentation="diotic"
    )
    assert a.loudness == pytest.approx(b.loudness)


def test_invalid_inputs() -> None:
    with pytest.raises(ValueError, match="'field' must be one of"):
        psychoacoustics.loudness_moore_glasberg_from_spectrum(
            [(1000.0, 40.0)], field="near"
        )
    with pytest.raises(ValueError, match="'presentation' must be one of"):
        psychoacoustics.loudness_moore_glasberg_from_spectrum(
            [(1000.0, 40.0)], presentation="mono"
        )
    with pytest.raises(
        ValueError, match="frequencies of 'components' must be positive"
    ):
        psychoacoustics.loudness_moore_glasberg_from_spectrum([(-10.0, 40.0)])
    with pytest.raises(
        ValueError, match="'components' must contain only finite values"
    ):
        psychoacoustics.loudness_moore_glasberg_from_spectrum([(1000.0, np.inf)])
    with pytest.raises(ValueError, match="'band_levels' must contain exactly"):
        psychoacoustics.loudness_moore_glasberg_from_third_octave(
            [60.0] * 10
        )  # wrong length
    empty = np.array([])
    with pytest.raises(ValueError, match="^'x' must not be empty"):
        psychoacoustics.loudness_moore_glasberg(empty, FS)
    short = np.ones(100)
    with pytest.raises(ValueError, match="'fs' must be a positive sampling rate"):
        psychoacoustics.loudness_moore_glasberg(short, -1.0)


# --------------------------------------------------------------------------
# The one ERB-number grid the three arrays share
# --------------------------------------------------------------------------


def test_a_result_refuses_a_centre_frequency_per_filter_missing() -> None:
    """``frequencies`` is the column nothing in the library reads.

    The chart draws the specific loudness against ``erb_number`` and takes the
    ends of that scale for its x limits, so a mismatch between those two stops
    matplotlib with a complaint about a first dimension. Nothing opens
    ``frequencies`` at all, here or in any renderer: one value short it
    plots and titles exactly as before, and every value of the pattern is then
    filed under the next auditory filter along. For the tone below the peak of
    the pattern moves from 1000.9 Hz to 1014.2 Hz without changing by a sone.
    """
    result = psychoacoustics.loudness_moore_glasberg_from_spectrum([(1000.0, 60.0)])
    one_filter_short = result.frequencies[1:]
    with pytest.raises(ValueError, match=rf"'frequencies' \({one_filter_short.size}\)"):
        dataclasses.replace(result, frequencies=one_filter_short)


def test_a_result_refuses_a_centre_frequency_column_of_pairs() -> None:
    """An extra axis carries the right count on the first one.

    A (372, 2) array holds one entry per auditory filter by every length the
    result compares, so the count agrees and the second axis travels on
    untouched: indexing the field by filter hands back a pair of frequencies
    where the standard has one. The rank pin is what refuses it.
    """
    result = psychoacoustics.loudness_moore_glasberg_from_spectrum([(1000.0, 60.0)])
    pairs = np.column_stack([result.frequencies, result.frequencies])
    with pytest.raises(ValueError, match="'frequencies' must have one axis"):
        dataclasses.replace(result, frequencies=pairs)


# --------------------------------------------------------------------------
# The one loudness the two units say
# --------------------------------------------------------------------------


def test_a_result_refuses_a_loudness_level_its_own_sone_value_does_not_state() -> None:
    """The chart prints both numbers, and says nothing when they disagree.

    The definitional anchor of clause 3.17 gives 1.000 sone, which Table 5
    puts at 40 phon; a result carrying that sone value beside 100.0 phon
    titled itself ``ISO 532-2 loudness N = 1.00 sone (100.0 phon)`` - the
    sone of one loudness and the phon of another, each plausible alone.
    """
    anchor = psychoacoustics.loudness_moore_glasberg_from_spectrum([(1000.0, 40.0)])
    assert anchor.loudness == pytest.approx(1.0, abs=1e-3)
    with pytest.raises(ValueError, match="'loudness_level' must be 'loudness'"):
        dataclasses.replace(anchor, loudness_level=100.0)


def test_a_result_refuses_a_loudness_level_off_by_more_than_float_noise() -> None:
    """The pin allows the last bit and nothing above it.

    A caller who recomputes the Table 5 mapping along another floating-point
    path keeps the result; one who rounds the phon value to the tenth the
    title displays does not, because a tenth of a phon is a different
    loudness level and the sone value beside it is the one that means it.
    """
    result = psychoacoustics.loudness_moore_glasberg_from_spectrum([(1000.0, 60.0)])
    recomputed = dataclasses.replace(
        result, loudness_level=result.loudness_level + 1e-12
    )
    assert recomputed.loudness_level == pytest.approx(result.loudness_level)
    rounded = round(result.loudness_level, 1)
    with pytest.raises(ValueError, match="'loudness_level' must be 'loudness'"):
        dataclasses.replace(result, loudness_level=rounded)


def test_a_result_refuses_a_loudness_that_is_not_a_sone_value() -> None:
    """A NaN loudness maps to a NaN level, which restates nothing.

    No calculation here can produce one - the pattern integrated is
    non-negative everywhere and every entry point refuses non-finite input -
    but a hand-built NaN would pass a restatement test by comparing equal to
    nothing, and reach the title as ``N = nan sone (nan phon)``.
    """
    result = psychoacoustics.loudness_moore_glasberg_from_spectrum([(1000.0, 60.0)])
    with pytest.raises(ValueError, match="'loudness' must be a finite"):
        dataclasses.replace(result, loudness=float("nan"))
    # Below the table Table 5 is read flat, so a negative sone value would
    # otherwise restate 0.0 phon and pass the pin above.
    with pytest.raises(ValueError, match="'loudness' must be a finite"):
        dataclasses.replace(result, loudness=-1.0, loudness_level=0.0)
