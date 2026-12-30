#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Speech Transmission Index per IEC 60268-16:2020 (Edition 5).

Validation vectors:
- Weighting-factor test (Ed.5 A.2.2): band pairs with TI=1 give exact STI
  values 0.127 / 0.279 / 0.398 / 0.531 / 0.486 / 0.302 (tol 0.001);
  analytically STI = alpha_k + alpha_{k+1} - beta_k.
- Filter-bank phase test pairs (Ed.5 A.3.1.2): uniform m <-> STI mapping,
  e.g. (0.5; 0.5), (0.11182; 0.2), tol +/-0.01.
- Indirect method (Ed.5 C.3.3): exponential-decay IRs vs the analytic
  Schroeder MTF m(F) = 1/sqrt(1 + (2 pi F T/13.8)^2).
- Analysis filters (Ed.5 A.3.2, printed p. 51): the response each band gives
  to a unit impulse against the four requirements of that page: the 3 dB
  crossing at the band edges, 42 dB at the centre of each adjacent band, the
  class 1 limits of IEC 61260-1:2014 (Table 1, 5.12.2 and 5.16) and the
  modulation depth test of C.3.3 with Equation (C.2), one carrier per band.
  No worked example is printed for any of them; the expected values are the
  limits themselves and the closed form of Equation (C.3).
- Auditory masking control points (Ed.5 Table A.2): L=60 -> -35 dB;
  65 -> -29.9; 80 -> -19.8; 100 -> -10.
- Annex F qualification bands: edges 0.36-0.76 in 0.04 steps, U..A+.
"""

import math
import warnings
from itertools import pairwise
from typing import TYPE_CHECKING

import numpy as np
import pytest
from reference_data import (
    IEC60268_16_ANNEX_M_ART_DB,
    IEC60268_16_ANNEX_M_EFFECTIVE_SNR,
    IEC60268_16_ANNEX_M_INTENSITY_SCALE,
    IEC60268_16_ANNEX_M_INTENSITY_THRESHOLD,
    IEC60268_16_ANNEX_M_MEASURED_AMBIENT,
    IEC60268_16_ANNEX_M_MEASURED_COMBINED_ADJUSTMENT,
    IEC60268_16_ANNEX_M_MEASURED_COMBINED_LEVEL,
    IEC60268_16_ANNEX_M_MEASURED_INTENSITY,
    IEC60268_16_ANNEX_M_MEASURED_INTENSITY_MASKING,
    IEC60268_16_ANNEX_M_MEASURED_LEVEL,
    IEC60268_16_ANNEX_M_MEASURED_MASKING_DB,
    IEC60268_16_ANNEX_M_MEASURED_MASKING_MILLI,
    IEC60268_16_ANNEX_M_MEASURED_MASKING_THRESHOLD_ADJUSTMENT,
    IEC60268_16_ANNEX_M_MEASURED_MTF,
    IEC60268_16_ANNEX_M_MEASURED_NOISE_ADJUSTMENT,
    IEC60268_16_ANNEX_M_MEASURED_NOISE_TRANSFER,
    IEC60268_16_ANNEX_M_MEASURED_SNR,
    IEC60268_16_ANNEX_M_MTI,
    IEC60268_16_ANNEX_M_OPERATIONAL_AMBIENT,
    IEC60268_16_ANNEX_M_OPERATIONAL_COMBINED_ADJUSTMENT,
    IEC60268_16_ANNEX_M_OPERATIONAL_COMBINED_LEVEL,
    IEC60268_16_ANNEX_M_OPERATIONAL_INTENSITY,
    IEC60268_16_ANNEX_M_OPERATIONAL_INTENSITY_MASKING,
    IEC60268_16_ANNEX_M_OPERATIONAL_LEVEL,
    IEC60268_16_ANNEX_M_OPERATIONAL_MASKING_DB,
    IEC60268_16_ANNEX_M_OPERATIONAL_MASKING_MILLI,
    IEC60268_16_ANNEX_M_OPERATIONAL_MASKING_THRESHOLD_TRANSFER,
    IEC60268_16_ANNEX_M_OPERATIONAL_MTF,
    IEC60268_16_ANNEX_M_OPERATIONAL_NOISE_TRANSFER,
    IEC60268_16_ANNEX_M_OPERATIONAL_SNR,
    IEC60268_16_ANNEX_M_SOURCE_MTF,
    IEC60268_16_ANNEX_M_STI,
)
from scipy import signal

from phonometry import filters, speech
from phonometry.speech.sti import (
    _ALPHA_MALE,
    _ART_DB,
    _BETA_MALE,
    _MOD_FREQS,
    _NUM_BANDS,
    _RATING_EDGES,
    _RATING_LETTERS,
    STIResult,
    STIWarning,
    _analysis_pair,
    _empty_band_advisory,
    _level_correction,
    _LevelCorrection,
    _masking_amdb,
    _modulation_moments,
    _pair_attenuation,
    _pair_bands,
    _pair_sections,
    _rating,
    _sti_from_mtf,
    _stipa_modulation_depths,
    _truncated_mtf,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

FS = 48000


def _uniform_mtf(m: float) -> np.ndarray:
    return np.full((_NUM_BANDS, _MOD_FREQS.size), m)


def _decay_ir(t60: float, fs: int, seed: int = 0) -> np.ndarray:
    """Noise-carrier impulse response with exponential energy decay:
    p(t) ~ e^(-13.8 t / T60), i.e. -60 dB at t = T60, over two decays and no
    less than the 1.6 s the indirect method asks for.
    """
    rng = np.random.default_rng(seed)
    n = int(max(2.0 * t60, 1.6) * fs)
    t = np.arange(n) / fs
    return rng.standard_normal(n) * np.exp(-3.0 * np.log(10.0) * t / t60)


def _analytic_decay_sti(t60: float) -> float:
    """Expected STI from the closed-form Schroeder MTF of an exponential
    decay, identical in all bands: m(F) = 1/sqrt(1 + (2 pi F T/13.8)^2).
    """
    m = 1.0 / np.sqrt(1.0 + (2.0 * np.pi * _MOD_FREQS * t60 / 13.8) ** 2)
    return _sti_from_mtf(np.tile(m, (_NUM_BANDS, 1))).sti


# ---------------------------------------------------------------------------
# Final formula: weighting/redundancy factors (Ed.5 A.2.2 verification test)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("bands", "expected"),
    [
        ((0, 1), 0.127),  # 125 + 250 Hz
        ((1, 2), 0.279),  # 250 + 500 Hz
        ((2, 3), 0.398),  # 500 + 1000 Hz
        ((3, 4), 0.531),  # 1000 + 2000 Hz
        ((4, 5), 0.486),  # 2000 + 4000 Hz
        ((5, 6), 0.302),  # 4000 + 8000 Hz
    ],
)
def test_weighting_factor_pairs(bands: tuple[int, int], expected: float) -> None:
    # m=1 -> SNR_eff clipped to +15 -> TI=1; m=0 -> -15 -> TI=0.
    mtf = _uniform_mtf(0.0)
    mtf[list(bands), :] = 1.0
    result = _sti_from_mtf(mtf)
    assert result.sti == pytest.approx(expected, abs=0.001)
    # Analytic identity for adjacent pairs: alpha_k + alpha_{k+1} - beta_k.
    k = bands[0]
    assert result.sti == pytest.approx(
        _ALPHA_MALE[k] + _ALPHA_MALE[k + 1] - _BETA_MALE[k], abs=1e-12
    )


@pytest.mark.parametrize(
    ("m", "expected_sti"),
    [
        (0.0, 0.0),
        (0.059351, 0.1),
        (0.11182, 0.2),
        (0.20076, 0.3),
        (0.33386, 0.4),
        (0.5, 0.5),
        (0.66614, 0.6),
        (0.79924, 0.7),
        (0.88818, 0.8),
        (0.94065, 0.9),
        (1.0, 1.0),
    ],
)
def test_m_to_sti_mapping(m: float, expected_sti: float) -> None:
    # Ed.5 A.3.1.2 pairs: uniform m across all bands and modulation
    # frequencies maps to the given STI (tol +/-0.01).
    result = _sti_from_mtf(_uniform_mtf(m))
    assert result.sti == pytest.approx(expected_sti, abs=0.01)


def test_alpha_beta_artifact_truncated_to_one() -> None:
    # Ed.4 Table A.3 NOTE (= Ed.5 Table A.1): with the 250 Hz band knocked
    # out (TI=0) and all other bands at TI=1 the raw formula gives 1.036
    # (sum(alpha) - alpha_1 - sum(beta) + beta_0 + beta_1); it must be
    # truncated to 1.0.
    mtf = _uniform_mtf(1.0)
    mtf[1, :] = 0.0
    raw = (
        _ALPHA_MALE.sum()
        - _ALPHA_MALE[1]
        - _BETA_MALE.sum()
        + _BETA_MALE[0]
        + _BETA_MALE[1]
    )
    assert raw == pytest.approx(1.036, abs=1e-3)
    result = _sti_from_mtf(mtf)
    assert result.sti == 1.0
    assert result.rating == "A+"


# ---------------------------------------------------------------------------
# Indirect method: impulse responses
# ---------------------------------------------------------------------------


def test_delta_impulse_response_is_perfect_transmission() -> None:
    ir = np.zeros(2 * FS)
    ir[100] = 1.0
    result = speech.sti_from_impulse_response(ir, FS)
    # The residual error is the analysis filter bank's own MTF; the
    # standard allows < 0.01 STI systematic error (Ed.4 A.5.1.2).
    assert result.sti == pytest.approx(1.0, abs=0.01)
    assert result.rating == "A+"
    assert result.mtf.shape == (7, 14)
    assert result.mti.shape == (7,)
    assert result.band_levels is None
    assert isinstance(result, speech.STIResult)


def test_exponential_decay_matches_analytic_schroeder_mtf() -> None:
    fs = 24000
    stis = []
    for t60 in (0.5, 1.0, 2.0, 4.0):
        got = speech.sti_from_impulse_response(_decay_ir(t60, fs), fs).sti
        assert got == pytest.approx(_analytic_decay_sti(t60), abs=0.01)
        stis.append(got)
    # Monotonic: longer reverberation always degrades intelligibility.
    assert all(a > b for a, b in pairwise(stis))


@pytest.mark.parametrize("samples", [1, 4095, 4096, 4097, 12289, 100_003])
@pytest.mark.parametrize("fs", [22500.0, 48000.0 / 1.001, 96000.0])
def test_the_modulation_transform_of_a_decay_is_its_geometric_sum(
    samples: int, fs: float
) -> None:
    """The transform of the squared bands, against a sum known in closed form.

    A band whose power falls by the same factor r at each sample has the sum
    (1 - z^N) / (1 - z) with z = r exp(-2 pi i f / fs). The lengths stand on
    both sides of the 4096 samples the sum is taken in at a time, so a sample
    lost, counted twice or turned by the angle of another block shows.
    """
    decays = np.array([0.1, 0.25, 0.5, 1.0, 2.0, 4.0, 8.0])
    ratios = 10.0 ** (-6.0 / (decays * fs))
    power = ratios[:, np.newaxis] ** np.arange(samples)
    frequencies = np.append(_MOD_FREQS, 6.25)
    turn = 2.0 * np.pi * frequencies / fs
    z = np.outer(ratios, np.exp(-1j * turn))
    last = np.outer(ratios**samples, np.exp(-1j * turn * samples))
    np.testing.assert_allclose(
        _modulation_moments(power, fs, frequencies),
        (1.0 - last) / (1.0 - z),
        rtol=1e-10,
    )


def test_a_response_takes_no_exponential_as_long_as_itself(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """What makes the call quick, counted instead of timed.

    One exponential with a value for every sample of the bands, for each of
    the 14 frequencies of the matrix and the 14 of Table B.1, is more work
    than filtering the bands. All the frequencies together evaluate fewer
    values than the response has samples. The count is the same on every
    machine, which a time is not; it has to be over zero, so that a sum
    written without ``np.exp`` does not pass for a quick one.
    """
    evaluated: list[int] = []
    exponential = np.exp

    def counted(x: np.ndarray) -> np.ndarray:
        values = exponential(x)
        evaluated.append(np.size(values))
        return values

    ir = _decay_ir(1.0, FS)
    monkeypatch.setattr(np, "exp", counted)
    speech.sti_from_impulse_response(ir, FS)
    assert 0 < sum(evaluated) < ir.size


def test_snr_degradation_on_impulse_response() -> None:
    fs = 24000
    ir = _decay_ir(1.0, fs)
    plain = speech.sti_from_impulse_response(ir, fs)
    high_snr = speech.sti_from_impulse_response(ir, fs, snr=30.0)
    zero_snr = speech.sti_from_impulse_response(ir, fs, snr=0.0)
    # +30 dB SNR: m factor 1/(1+10^-3) = 0.999 -> no visible change.
    assert high_snr.sti == pytest.approx(plain.sti, abs=0.01)
    # 0 dB SNR: every m halved -> STI drops markedly.
    np.testing.assert_allclose(zero_snr.mtf, plain.mtf / 2.0, rtol=1e-12)
    assert zero_snr.sti < plain.sti - 0.1
    # Per-band SNR vector is accepted and equals the scalar case.
    vec = speech.sti_from_impulse_response(ir, fs, snr=np.zeros(7))
    assert vec.sti == pytest.approx(zero_snr.sti, abs=1e-12)


def test_level_corrections_reduce_sti() -> None:
    fs = 24000
    ir = _decay_ir(1.0, fs)
    plain = speech.sti_from_impulse_response(ir, fs)
    # Comfortable speech levels: masking/threshold effects are small.
    comfortable = speech.sti_from_impulse_response(
        ir, fs, levels=[62, 62, 59, 53, 47, 41, 35]
    )
    # Very quiet speech: the absolute reception threshold dominates.
    quiet = speech.sti_from_impulse_response(ir, fs, levels=[20, 20, 17, 11, 5, -1, -7])
    assert comfortable.sti <= plain.sti
    assert quiet.sti < comfortable.sti - 0.05
    assert comfortable.band_levels is not None
    # Ambient noise at the listener degrades further.
    noisy = speech.sti_from_impulse_response(
        ir, fs, levels=[62, 62, 59, 53, 47, 41, 35], ambient=[55] * 7
    )
    assert noisy.sti < comfortable.sti


def test_a_response_shorter_than_the_standard_asks_is_advised() -> None:
    """IEC 60268-16:2011, 6.2 b): "at least 1,6 s".

    Decaying noise with T = 2 s reads 0.437 whole and 0.502 cut at 0.3 s,
    twice the 0.03 by which repeated STIPA measurements differ (clause 5.4),
    with nothing in the number to show for it.
    """
    whole = _decay_ir(2.0, FS)
    full = speech.sti_from_impulse_response(whole, FS)
    with pytest.warns(
        STIWarning,
        match=r"lasts 0\.3 s \(14400 samples, 76800 needed\), .* at least 1\.6 s "
        r".*6\.2 b",
    ):
        cut = speech.sti_from_impulse_response(whole[: int(0.3 * FS)], FS)
    assert cut.sti > full.sti + 0.06


@pytest.mark.parametrize("fs", [22500, 44100, 48000, 96000])
def test_a_response_of_exactly_1_6_s_is_long_enough(fs: int) -> None:
    """The limit is inclusive, and no rate rounds it up by a sample."""
    ir = _decay_ir(0.5, fs)
    assert ir.size == 16 * fs // 10
    speech.sti_from_impulse_response(ir, fs)
    with pytest.warns(STIWarning, match=r"at least 1\.6 s"):
        speech.sti_from_impulse_response(ir[:-1], fs)


def test_a_fractional_rate_rounds_the_1_6_s_up() -> None:
    """At 48000.1 Hz, 1.6 s is 76800.16 samples: 76800 fall short of it."""
    fs = 48000.1
    ir = _decay_ir(0.5, FS)
    ir = np.concatenate([ir, ir[-1:]])  # 76801 samples, 1.60002 s
    with warnings.catch_warnings():
        warnings.simplefilter("error", STIWarning)
        speech.sti_from_impulse_response(ir, fs)
    with pytest.warns(STIWarning, match=r"\(76800 samples, 76801 needed\)"):
        speech.sti_from_impulse_response(ir[:-1], fs)


def test_the_stipa_ir_is_the_index_of_the_table_b1_frequencies() -> None:
    """IEC 60268-16:2020, Table B.1: two modulation frequencies per band.

    The full matrix and the expected index both come from Equation (C.3),
    the index at the frequencies the table prints, for bands that decay at
    different rates. A matrix given by hand holds no 6.25 Hz, and the 2 kHz
    band is read at 6.3 Hz, which is worth 0.0002 here; any one frequency read one column off its place
    moves the index by 0.0004 or more.
    """
    table_b1 = _TABLE_B1
    decays = np.array([8.0, 7.0, 6.0, 5.0, 4.0, 3.0, 2.0])

    def transfer(frequencies: np.ndarray, rt60: float) -> np.ndarray:
        x = 2.0 * np.pi * frequencies * rt60 / math.log(1.0e6)
        return 1.0 / np.sqrt(1.0 + x**2)

    full = _sti_from_mtf(np.array([transfer(_MOD_FREQS, t) for t in decays]))
    mti = np.empty(_NUM_BANDS)
    for k, pair in enumerate(table_b1):
        m = transfer(np.array(pair), decays[k])
        snr = np.clip(10.0 * np.log10(m / (1.0 - m)), -15.0, 15.0)
        mti[k] = np.mean((snr + 15.0) / 30.0)
    expected = np.dot(_ALPHA_MALE, mti) - np.dot(
        _BETA_MALE, np.sqrt(mti[:-1] * mti[1:])
    )
    assert full.stipa_ir == pytest.approx(expected, abs=2.5e-4)
    # The fourteen frequencies of the full method give another index.
    assert abs(expected - full.sti) > 0.001


_TABLE_B1 = (
    (1.60, 8.00),
    (1.00, 5.00),
    (0.63, 3.15),
    (2.00, 10.0),
    (1.25, 6.25),
    (0.80, 4.00),
    (2.50, 12.5),
)


def _schroeder_index(rt60: float) -> float:
    """The index of the Table B.1 pairs under one decay, Equation (C.3)."""
    x = 2.0 * np.pi * np.array(_TABLE_B1) * rt60 / math.log(1.0e6)
    m = 1.0 / np.sqrt(1.0 + x**2)
    snr = np.clip(10.0 * np.log10(m / (1.0 - m)), -15.0, 15.0)
    mti = np.mean((snr + 15.0) / 30.0, axis=1)
    return float(
        np.dot(_ALPHA_MALE, mti) - np.dot(_BETA_MALE, np.sqrt(mti[:-1] * mti[1:]))
    )


@pytest.mark.parametrize("rt60", [0.5, 1.0, 2.0])
def test_the_stipa_ir_of_a_response_reads_6_25_hz(rt60: float) -> None:
    """The 2 kHz band of Table B.1 is read at 6.25 Hz, not at the 6.3 Hz of
    the full method.

    One carrier per band at its centre, under the decay of Equation (C.2).
    The index comes within 0.0001 of Equation (C.3) at the printed
    frequencies; read at 6.3 Hz it was 0.0002 to 0.0003 low.
    """
    t = np.arange(int(max(1.2 * rt60, 1.6) * FS)) / FS
    centres = (125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0, 8000.0)
    ir = sum(np.sin(2.0 * np.pi * c * t) for c in centres) * 1000.0 ** (-t / rt60)
    res = speech.sti_from_impulse_response(ir, FS)
    assert res.stipa_ir == pytest.approx(_schroeder_index(rt60), abs=1e-4)


def test_the_stipa_ir_moves_to_other_levels_with_its_matrix() -> None:
    """Annex M moves the 6.25 Hz of the 2 kHz band as it moves the matrix."""
    ir = _decay_ir(1.0, FS)
    quiet = np.full(_NUM_BANDS, 60.0)
    loud = np.array([66.0, 64.0, 62.0, 58.0, 55.0, 52.0, 48.0])
    noise = np.array([50.0, 46.0, 42.0, 38.0, 34.0, 30.0, 26.0])
    measured = speech.sti_from_impulse_response(ir, FS, levels=quiet)
    direct = speech.sti_from_impulse_response(ir, FS, levels=loud, ambient=noise)
    moved = measured.adjusted_for_levels(
        operational_levels=loud, operational_ambient=noise
    )
    assert direct.stipa_ir is not None
    assert moved.stipa_ir == pytest.approx(direct.stipa_ir, abs=1e-12)
    assert moved.sti == pytest.approx(direct.sti, abs=1e-12)


def test_the_stipa_ir_carries_the_corrections_of_its_matrix() -> None:
    """Noise and levels reach it through the matrix, as they reach ``sti``."""
    ir = _decay_ir(1.0, FS)
    plain = speech.sti_from_impulse_response(ir, FS)
    noisy = speech.sti_from_impulse_response(ir, FS, snr=0.0)
    assert plain.stipa_ir is not None
    assert noisy.stipa_ir is not None
    assert plain.stipa_ir == pytest.approx(plain.sti, abs=0.02)
    assert noisy.stipa_ir < plain.stipa_ir - 0.1


def _two_decay_ir(t60_middle: float, t60_edges: float) -> np.ndarray:
    """Noise whose octave bands decay at one rate in the middle and another
    at the edges: the half octave about each band centre, the width of a STIPA
    carrier, decays in ``t60_middle`` and the half octave between two of them
    in ``t60_edges``. 3 s at 48 kHz.
    """
    n = 3 * FS
    spectrum = np.fft.rfft(np.random.default_rng(0).standard_normal(n))
    frequencies = np.maximum(np.fft.rfftfreq(n, 1.0 / FS), 1.0)
    octaves = np.log2(frequencies / 1000.0)
    middle = np.abs(octaves - np.round(octaves)) <= 0.25
    t = np.arange(n) / FS
    ir = np.zeros(n)
    for part, t60 in ((middle, t60_middle), (~middle, t60_edges)):
        ir += np.fft.irfft(np.where(part, spectrum, 0.0), n) * 1000.0 ** (-t / t60)
    return ir


def _stipa_in_the_room(ir: np.ndarray) -> float:
    """STIPA of 18 s of the test signal played through ``ir``, once it has built up."""
    played = speech.stipa_signal(FS, duration_s=18.0 + ir.size / FS, seed=5)
    heard = signal.fftconvolve(played, ir)[ir.size : ir.size + 18 * FS]
    return speech.stipa(heard, FS).sti


def test_the_direct_stipa_reads_the_half_octave_of_its_carriers() -> None:
    """IEC 60268-16:2020, A.5.2 (printed p. 54): half-octave carriers, with a
    half-octave gap between one and the next.

    Where the decay does not change inside the octave the direct STIPA and
    the STIPA(IR) agree: 0.504 and 0.498, inside the 0.03 by which repeated
    STIPA measurements may differ. Where the middle half octave decays in
    0.6 s and the rest in 3 s they read 0.652 and 0.404. The direct method
    follows the middle half octave, the only part it excites, whose 0.6 s
    alone give 0.70.
    """
    uniform = _two_decay_ir(1.5, 1.5)
    predicted = speech.sti_from_impulse_response(uniform, FS).stipa_ir
    assert _stipa_in_the_room(uniform) == pytest.approx(predicted, abs=0.03)

    uneven = _two_decay_ir(0.6, 3.0)
    predicted = speech.sti_from_impulse_response(uneven, FS).stipa_ir
    assert _stipa_in_the_room(uneven) > predicted + 0.2


def test_a_measured_stipa_is_no_stipa_ir() -> None:
    """The label is for a value read from an impulse response (Ed.5 B.1)."""
    measured = speech.stipa(speech.stipa_signal(FS, duration_s=16.0, seed=3), FS)
    assert measured.mtf.shape == (7, 2)
    assert measured.stipa_ir is None


# ---------------------------------------------------------------------------
# Analysis filters (Ed.5 A.3.2, printed p. 51)
# ---------------------------------------------------------------------------

# The octave ratio of IEC 61260-1:2014, 5.2, and the seven bands.
_G = 10.0**0.3
_CENTERS = tuple(1000.0 * _G**k for k in range(-3, 4))
# The lowest rate the functions take, the two common ones and their multiples.
_PAIR_RATES = (22500.0, 44100.0, 48000.0, 96000.0, 192000.0)


def _impulse_bands(fs: float) -> np.ndarray:
    """What the seven analysis bands make of a unit impulse, shape (7, n).

    The bands as the library applies them, both passes and the silence it
    adds included, so that the response below is the one a record meets.
    """
    return _pair_bands(np.ones(1), fs, ring_down=True)


def _level_at(band: np.ndarray, fs: float, frequency: float) -> float:
    """Level of the transform of ``band`` at one frequency, in dB."""
    phase = -2j * np.pi * frequency / fs * np.arange(band.size)
    return 20.0 * math.log10(abs(np.sum(band * np.exp(phase))))


def _relative_power(fs: float) -> tuple[np.ndarray, np.ndarray]:
    """Frequencies in Hz and the power response of each band re its centre.

    On the bins of a transform at most 0.25 Hz apart, the Nyquist bin left
    out; shape (7, bins). Far from a band its response is smaller than the
    smallest double and comes out as zero, which is kept off the logarithm.
    """
    bands = _impulse_bands(fs)
    n_fft = 2 ** math.ceil(math.log2(fs / 0.25))
    frequencies = np.fft.rfftfreq(n_fft, 1.0 / fs)[1:-1]
    power = np.abs(np.fft.rfft(bands, n_fft, axis=-1)[:, 1:-1]) ** 2
    for k, center in enumerate(_CENTERS):
        power[k] /= 10.0 ** (_level_at(bands[k], fs, center) / 10.0)
    return frequencies, np.maximum(power, np.finfo(np.float64).tiny)


@pytest.mark.parametrize("fs", _PAIR_RATES)
def test_the_analysis_bands_cross_at_their_three_decibel_points(fs: float) -> None:
    """Adjacent bands "intersect at the -3 dB attenuation points" (p. 51).

    Half the power is 10 lg 2 = 3.0103 dB. Measured 3.0096 dB to 3.0103 dB,
    the lowest in the 8 kHz band at 22.5 kHz. The order-6 bank filtered
    forward and backward, which these functions used before, was 6.02 dB down.
    """
    bands = _impulse_bands(fs)
    for k, center in enumerate(_CENTERS):
        reference = _level_at(bands[k], fs, center)
        for edge in (center / math.sqrt(_G), center * math.sqrt(_G)):
            attenuation = reference - _level_at(bands[k], fs, edge)
            assert attenuation == pytest.approx(10.0 * math.log10(2.0), abs=0.02)


@pytest.mark.parametrize("fs", _PAIR_RATES)
def test_the_analysis_bands_reject_the_centre_of_each_adjacent_band(
    fs: float,
) -> None:
    """ "42 dB minimum attenuation at the centre frequency of each adjacent
    band" (p. 51), at every adjacent centre under the Nyquist frequency.

    Measured least value 42.3 dB at 22.5 kHz, 52.1 dB at 44.1 kHz, 53.0 dB at
    48 kHz, 56.5 dB at 96 kHz and 57.4 dB at 192 kHz, each in the 8 kHz band.
    """
    bands = _impulse_bands(fs)
    for k, center in enumerate(_CENTERS):
        reference = _level_at(bands[k], fs, center)
        for adjacent in (center / _G, center * _G):
            if adjacent < 0.5 * fs:
                assert reference - _level_at(bands[k], fs, adjacent) >= 42.0


def test_only_the_top_band_at_a_low_rate_needs_a_higher_order() -> None:
    """An order-5 pair meets the 42 dB everywhere but in the 8 kHz band under
    27.1 kHz, where the warped band is too wide: 34.1 dB at 22.5 kHz. There
    the pair is of order 6, and nowhere else.
    """
    orders = {fs: [len(sos) for sos in _analysis_pair(fs)] for fs in _PAIR_RATES}
    assert orders[22500.0] == [5, 5, 5, 5, 5, 5, 6]
    for fs in _PAIR_RATES[1:]:
        assert orders[fs] == [5] * 7
    # The rule on both sides of the rate it turns at: an order-5 pair leaves
    # the 4 kHz centre 41.94 dB down at 27.0 kHz and 42.06 dB at 27.1 kHz.
    assert [len(sos) for sos in _analysis_pair(27000.0)] == [5, 5, 5, 5, 5, 5, 6]
    assert [len(sos) for sos in _analysis_pair(27100.0)] == [5] * 7
    top = _CENTERS[-1]
    fifth = _pair_sections(22500.0, top / math.sqrt(_G), top * math.sqrt(_G), 5)
    assert _pair_attenuation(fifth, 22500.0, top, top / _G) == pytest.approx(
        34.05, abs=0.05
    )


@pytest.mark.parametrize("fs", _PAIR_RATES)
def test_the_analysis_bands_are_inside_class_1(fs: float) -> None:
    """ "The shape and tolerance limits of the band-pass filters shall comply
    with IEC 61260-1, class 1" (p. 51): the limits on relative attenuation of
    IEC 61260-1:2014, Table 1, from four octaves under each centre to four
    over it. Measured margin 0.40 dB at every rate, at the centre, where the
    limit is -0.4 dB and the pair has no gain.
    """
    frequencies, power = _relative_power(fs)
    for k, center in enumerate(_CENTERS):
        omega = frequencies / center
        inside = (omega >= _G**-4) & (omega <= _G**4)
        attenuation = -10.0 * np.log10(power[k][inside])
        least, most = filters.class_limits(1, 1, omega[inside])
        assert np.all(attenuation >= least)
        assert np.all(attenuation <= most)


@pytest.mark.parametrize("fs", _PAIR_RATES)
def test_the_analysis_bands_have_the_bandwidth_of_an_octave(fs: float) -> None:
    """The effective bandwidth deviation of IEC 61260-1:2014, 5.12, Formulas
    (14) to (16), for which 5.12.2 allows class 1 0.4 dB either way.

    Measured -0.018 dB to -0.008 dB over the five rates; the pair these
    functions used before was 0.32 dB narrow.
    """
    frequencies, power = _relative_power(fs)
    for k, center in enumerate(_CENTERS):
        omega = frequencies / center
        effective = np.trapezoid(power[k] / omega, omega)
        deviation = 10.0 * math.log10(effective / math.log(_G))
        assert abs(deviation) <= 0.4
        assert deviation == pytest.approx(-0.013, abs=0.013)


@pytest.mark.parametrize("fs", _PAIR_RATES)
def test_the_analysis_bands_split_the_input_without_power_loss(fs: float) -> None:
    """ "The input signal shall be split by the filter bank into output signals
    without power loss" (p. 51). IEC 61260-1:2014, 5.16 puts the number: for
    a sinusoid between two consecutive mid-band frequencies the outputs sum
    to the input within +0.8 dB and -1.8 dB in class 1.

    Measured -0.82 dB to +0.56 dB at 22.5 kHz and -0.19 dB to +0.10 dB at
    48 kHz; the pair these functions used before summed to -3.03 dB at the
    band edges.
    """
    frequencies, power = _relative_power(fs)
    between = (frequencies >= _CENTERS[0]) & (frequencies <= _CENTERS[-1])
    total = 10.0 * np.log10(power[:, between].sum(axis=0))
    assert total.max() <= 0.8
    assert total.min() >= -1.8


@pytest.mark.parametrize("fs", [22500.0, 48000.0])
def test_modulation_depth_of_the_indirect_method(fs: float) -> None:
    """IEC 60268-16:2020, C.3.3: the response of Equation (C.2), a carrier at
    the band centre that decays 60 dB in RT60, read against Equation (C.3),
    "for RT60 values of 0,125 s, 0,25 s, 0,5 s, 1 s, 2 s, 4 s and 8 s in each
    octave band". The standard allows an error of 0.05 on any m.

    Measured worst error 0.0094 at both rates, at 0.125 s in the 125 Hz band;
    0.0010 or less from 0.25 s up. Each record is 1.2 RT60 long, and no
    shorter than the 1.6 s the method asks for (72 dB of decay or more).
    """
    worst = 0.0
    for rt60 in (0.125, 0.25, 0.5, 1.0, 2.0, 4.0, 8.0):
        t = np.arange(int(max(1.2 * rt60, 1.6) * fs)) / fs
        expected = 1.0 / np.sqrt(
            1.0 + (2.0 * np.pi * _MOD_FREQS * rt60 / math.log(1.0e6)) ** 2
        )
        for k, center in enumerate(_CENTERS):
            response = np.sin(2.0 * np.pi * center * t) * 1000.0 ** (-t / rt60)
            mtf = speech.sti_from_impulse_response(response, fs).mtf[k]
            worst = max(worst, float(np.max(np.abs(mtf - expected))))
    assert worst <= 0.02


@pytest.mark.parametrize("t60", [0.25, 1.0])
def test_silence_around_an_impulse_response_changes_nothing(t60: float) -> None:
    """A response that starts at its first sample reads as the same response
    recorded with silence before and after it.

    The pair filters backward as well as forward, so it needs to know what
    lies before the record: nothing. Continuing the record there, as
    ``scipy.signal.sosfiltfilt`` does unless told otherwise, moves the STI of
    these two responses by 0.0018 and 0.0015 and single values by up to 0.064
    and 0.117; over twenty responses of each decay the STI rises by 0.005 to
    0.007 in the mean. As computed, the two readings agree to 1e-13.
    """
    ir = _decay_ir(t60, FS)
    silence = np.zeros(FS // 2)
    alone = speech.sti_from_impulse_response(ir, FS)
    padded = speech.sti_from_impulse_response(
        np.concatenate([silence, ir, silence]), FS
    )
    np.testing.assert_allclose(alone.mtf, padded.mtf, rtol=0.0, atol=1e-9)
    assert alone.sti == pytest.approx(padded.sti, abs=1e-9)


# ---------------------------------------------------------------------------
# Auditory masking function (Ed.5 Table A.2)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("level", "expected"),
    [(60.0, -35.0), (65.0, -29.9), (80.0, -19.8), (100.0, -10.0)],
)
def test_masking_amdb_control_points(level: float, expected: float) -> None:
    assert _masking_amdb(level) == pytest.approx(expected, abs=1e-9)


def test_masking_amdb_is_vectorized_and_continuous() -> None:
    levels = np.array([62.999, 63.0, 66.999, 67.0, 99.999, 100.0, 120.0])
    out = _masking_amdb(levels)
    assert out.shape == levels.shape
    # The 63 and 67 dB joints are continuous; at 100 dB the table has a
    # deliberate 0.2 dB step onto the -10 dB plateau.
    assert out[0] == pytest.approx(out[1], abs=1e-2)
    assert out[2] == pytest.approx(out[3], abs=1e-2)
    assert out[4] == pytest.approx(-9.8, abs=1e-2)
    assert out[5] == -10.0
    assert out[6] == -10.0


# ---------------------------------------------------------------------------
# STIPA: direct method and test-signal generator
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def stipa_18s_seed1234() -> np.ndarray:
    """The 18 s seed-1234 STIPA test signal, generated once for the module."""
    return speech.stipa_signal(FS, duration_s=18.0, seed=1234)


def test_stipa_loopback_ideal_channel(stipa_18s_seed1234: np.ndarray) -> None:
    x = stipa_18s_seed1234
    result = speech.stipa(x, FS)
    # Ideal loopback recovers STI 0.998 and min MTF 0.944 at 18 s; lock those
    # in (was >= 0.95 / > 0.9, several x looser than the achieved accuracy).
    assert result.sti >= 0.99
    assert result.rating == "A+"
    assert result.mtf.shape == (7, 2)
    assert np.all(result.mtf > 0.93)


@pytest.mark.parametrize("start_s", [0.0, 0.004, 0.37])
@pytest.mark.parametrize("tone_over_carrier_db", [41.0, 56.0])
def test_stipa_reads_its_filter_slope_on_a_record_cut_from_a_tone(
    tone_over_carrier_db: float, start_s: float
) -> None:
    """The cuts of a record are not taken for modulation.

    The signal of IEC 60268-16:2020, C.4.2: a 125 Hz carrier modulated at the
    two frequencies of its band and a steady tone one octave below, here
    41 dB and 56 dB above the carrier, cut out of a signal that does not stop
    and at three points of the tone's period. A band that passes the tone
    A dB down leaves it 2 x 10^((L - A) / 10) times the mean intensity of the
    carrier, so both modulation transfer values are 1 / (1 + that): 0.969 and
    0.500 with the 59.0 dB of the analysis pair at 62.5 Hz. Where the record
    is cut the band sees the tone switched, and the click of the switch
    passes it 10 dB to 15 dB under the tone: counted in, the cuts of a record
    that starts on a zero of the tone read 1.18 and 1.36 at 41 dB and 3.08
    and 3.04 at 56 dB, all limited to 1. With
    the time the pair takes to ring out left off each end the readings are
    within 0.008 of the closed form at 41 dB and within 0.003 at 56 dB.
    """
    t = start_s + np.arange(int(16.0 * FS)) / FS
    envelope = 0.5 * (
        1.0 + 0.55 * (np.sin(2 * np.pi * 1.60 * t) - np.sin(2 * np.pi * 8.00 * t))
    )
    carrier = np.sin(2 * np.pi * 125.0 * t) * np.sqrt(np.maximum(envelope, 0.0))
    record = 10.0 ** (-tone_over_carrier_db / 20.0) * carrier + np.sin(
        2 * np.pi * 62.5 * t
    )
    tone_down_db = _pair_attenuation(_analysis_pair(FS)[0], FS, _CENTERS[0], 62.5)
    assert tone_down_db == pytest.approx(59.0, abs=0.05)
    expected = 1.0 / (
        1.0 + 2.0 * 10.0 ** ((tone_over_carrier_db - tone_down_db) / 10.0)
    )
    with warnings.catch_warnings():
        # The other six bands hold what leaks of the two tones and nothing
        # else: some come out without energy and some with m above 1.3, and
        # the function says both. Those two advisories, and no other, are
        # let through by their messages.
        warnings.filterwarnings(
            "ignore", message="No energy in octave band", category=STIWarning
        )
        warnings.filterwarnings(
            "ignore",
            message="Modulation transfer values above 1.3 detected",
            category=STIWarning,
        )
        readings = speech.stipa(record, FS).mtf[0]
    assert np.all(readings < 1.0)
    assert readings == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize("start_s", [0.0, 0.004, 0.37])
def test_stipa_leaves_the_cuts_out_before_it_smooths_the_envelope(
    start_s: float,
) -> None:
    """The ends are left off the squared band, not off its smoothed envelope.

    The signal of IEC 60268-16:2020, C.4.2 for the 8 kHz band: a carrier at
    8 kHz modulated at 2.5 Hz and 12.5 Hz and a steady tone at 4 kHz, 41 dB
    above it. The pair passes the tone 52.3 dB down, so both modulation
    transfer values are 1 / (1 + 2 x 10^((41 - 52.3) / 10)) = 0.871. The band
    rings out in 5 ms, less than the 100 Hz low-pass of the envelope takes,
    so with the ends taken off after that low-pass it had already spread the
    click of each cut into what was kept: the three records read 0.880 and
    0.890, 0.878 and 0.902, and 0.899 and 0.844. With the ends taken off the
    squared band first they read 0.871 and 0.869 to 0.870 wherever the
    record is cut.
    """
    t = start_s + np.arange(int(16.0 * FS)) / FS
    envelope = 0.5 * (
        1.0 + 0.55 * (np.sin(2 * np.pi * 2.50 * t) - np.sin(2 * np.pi * 12.50 * t))
    )
    carrier = np.sin(2 * np.pi * 8000.0 * t) * np.sqrt(np.maximum(envelope, 0.0))
    record = carrier + 10.0 ** (41.0 / 20.0) * np.sin(2 * np.pi * 4000.0 * t)
    tone_down_db = _pair_attenuation(_analysis_pair(FS)[6], FS, _CENTERS[6], 4000.0)
    assert tone_down_db == pytest.approx(52.3, abs=0.05)
    expected = 1.0 / (1.0 + 2.0 * 10.0 ** ((41.0 - tone_down_db) / 10.0))
    with warnings.catch_warnings():
        # The other six bands hold what leaks of the two tones and nothing
        # else: some come out without energy and some with m above 1.3, and
        # the function says both. Those two advisories, and no other, are
        # let through by their messages.
        warnings.filterwarnings(
            "ignore", message="No energy in octave band", category=STIWarning
        )
        warnings.filterwarnings(
            "ignore",
            message="Modulation transfer values above 1.3 detected",
            category=STIWarning,
        )
        readings = speech.stipa(record, FS).mtf[6]
    assert readings == pytest.approx(expected, abs=0.004)


def test_stipa_counts_its_periods_between_the_ends_it_leaves_out() -> None:
    """Each band must hold a period of its modulation besides its two ends.

    The 500 Hz band asks the most: one period of its 0.63 Hz is 1.587 s and
    its analysis filter takes 0.085 s to ring out (30 reciprocal bandwidths,
    353.6 Hz wide), so 1.757 s is the least a record can be. 1.75 s of test
    signal holds the period and is refused, and 1.77 s is analysed.
    """
    least = 1.0 / 0.63 + 2.0 * 30.0 / (500.0 * (math.sqrt(2.0) - math.sqrt(0.5)))
    assert least == pytest.approx(1.757, abs=5e-4)
    signal_ = speech.stipa_signal(FS, duration_s=18.0, seed=3)
    with pytest.raises(
        ValueError,
        match=r"the 500 Hz band must hold at least one full period of its 0\.63 Hz "
        r"modulation between the 0\.08 s .* \(>= 1\.76 s",
    ):
        speech.stipa(signal_[: int(1.75 * FS)], FS)
    with pytest.warns(STIWarning, match="shorter than the recommended"):
        result = speech.stipa(signal_[: int(1.77 * FS)], FS)
    assert 0.0 <= result.sti <= 1.0


def test_stipa_short_recording_warns(stipa_18s_seed1234: np.ndarray) -> None:
    """A recording shorter than the recommended 15 s biases the recovered
    modulation depths (and STI) low; stipa should warn (IEC 60268-16 STIPA
    practice recommends 15 s to 25 s).
    """
    short = speech.stipa_signal(FS, duration_s=5.0, seed=1234)
    with pytest.warns(
        STIWarning, match=r"STIPA recording is .* shorter than the recommended"
    ):
        speech.stipa(short, FS)
    # No warning at the recommended length.
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        speech.stipa(stipa_18s_seed1234, FS)


def test_stipa_with_noise_is_monotonic(stipa_18s_seed1234: np.ndarray) -> None:
    x = stipa_18s_seed1234
    rng = np.random.default_rng(7)
    rms = float(np.sqrt(np.mean(x**2)))
    stis = []
    for snr_db in (30.0, 10.0, 0.0):
        noise = rng.standard_normal(x.size) * rms * 10.0 ** (-snr_db / 20.0)
        stis.append(speech.stipa(x + noise, FS).sti)
    assert all(a > b for a, b in pairwise(stis))
    assert stis[-1] < 0.7  # 0 dB broadband SNR is clearly degraded


def test_stipa_reference_normalization() -> None:
    x = speech.stipa_signal(FS, duration_s=18.0, seed=99)
    with_nominal = speech.stipa(x, FS)
    with_reference = speech.stipa(0.25 * x, FS, reference=x)
    # Loop-back against the emitted signal itself: m = 1 in every band
    # (gain does not affect modulation depths).
    assert with_reference.sti == pytest.approx(1.0, abs=1e-6)
    assert with_nominal.sti == pytest.approx(with_reference.sti, abs=0.05)


def test_stipa_signal_properties() -> None:
    seconds = 18.0
    x = speech.stipa_signal(FS, duration_s=seconds, seed=0)
    assert x.shape == (int(seconds * FS),)
    # Default normalization: RMS = 0.1 digital units.
    assert float(np.sqrt(np.mean(x**2))) == pytest.approx(0.1, rel=1e-9)
    # Crest factor of the STIPA signal: expected around 12-14 dB (A.4).
    crest_db = 20.0 * np.log10(np.max(np.abs(x)) / np.sqrt(np.mean(x**2)))
    assert 9.0 < crest_db < 16.0
    # Calibrated output: overall level in dB re 20 uPa.
    x_cal = speech.stipa_signal(FS, duration_s=6.0, level=74.0, seed=0)
    level = 20.0 * np.log10(np.sqrt(np.mean(x_cal**2)) / 2e-5)
    assert level == pytest.approx(74.0, abs=1e-9)
    # Reproducible for a fixed seed.
    np.testing.assert_array_equal(
        x, speech.stipa_signal(FS, duration_s=seconds, seed=0)
    )


# ---------------------------------------------------------------------------
# Annex F qualification rating
# ---------------------------------------------------------------------------


def test_rating_letters_from_band_edges() -> None:
    assert _rating(0.74) == "A"
    # Compute the expected letter from the Annex F edges and assert the
    # helper is consistent across the whole scale, including boundaries.
    edges = np.asarray(_RATING_EDGES)
    for sti in np.arange(0.0, 1.001, 0.01):
        expected = _RATING_LETTERS[int(np.searchsorted(edges, sti, side="right"))]
        assert _rating(float(sti)) == expected
    # Band centres (Annex F): 0.38 -> J ... 0.74 -> A; extremes U / A+.
    assert _rating(0.30) == "U"
    assert _rating(0.38) == "J"
    assert _rating(0.50) == "G"
    assert _rating(0.62) == "D"
    assert _rating(0.80) == "A+"


# ---------------------------------------------------------------------------
# Input validation
# ---------------------------------------------------------------------------


def test_a_dead_band_reads_zero_modulation_with_a_warning() -> None:
    """A band whose intensity envelope integrates to nothing has no defined
    modulation depth: STIPA pins it to m = 0 (TI = 0) and warns rather than
    raising, so the IEC 60268-16 C.4.2 verification signals, which carry
    energy in two bands only, remain measurable.
    """
    envelopes = np.ones((7, 4 * FS))
    envelopes[2] = 0.0
    depths, empty_bands = _stipa_modulation_depths(envelopes, FS)
    assert empty_bands == [2]
    with pytest.warns(STIWarning, match=r"No energy in octave band\(s\) \[2\]"):
        _empty_band_advisory(empty_bands)
    assert np.all(depths[2] == 0.0)
    # A steady envelope carries no modulation either, but it has energy.
    assert np.all(np.abs(np.delete(depths, 2, axis=0)) < 1e-9)


@pytest.mark.parametrize("shape", [(1, FS), (FS, 1)], ids=["row", "column"])
def test_a_one_channel_record_with_an_axis_over_is_told_to_drop_it(
    shape: tuple[int, int],
) -> None:
    """One channel has no best ear to choose, so the advice for two is not given."""
    record = np.zeros(shape)
    with pytest.raises(
        ValueError, match=r"'ir' has shape .*np\.ravel\(ir\) and 'fs'\.$"
    ):
        speech.sti_from_impulse_response(record, FS)
    with pytest.raises(ValueError, match=r"'x' has shape .*np\.ravel\(x\) and 'fs'\.$"):
        speech.stipa(record, FS)


def test_invalid_inputs_raise() -> None:
    ir = np.zeros(FS // 4)
    ir[10] = 1.0
    # the signals are built outside the raises blocks, so each block holds
    # exactly the one call whose exception is under test
    two_dimensional_ir = np.zeros((2, 1000))
    silent_ir = np.zeros(FS // 4)

    with pytest.raises(
        ValueError,
        match=r"sti_from_impulse_response expects a 1D impulse response: 'ir' .*best ear",
    ):
        speech.sti_from_impulse_response(two_dimensional_ir, FS)
    with pytest.raises(ValueError, match=r"Sample rate 'fs' must be positive"):
        speech.sti_from_impulse_response(ir, -1)
    with pytest.raises(ValueError, match="8 kHz octave band"):
        speech.sti_from_impulse_response(ir, 16000)
    with pytest.raises(ValueError, match=r"Impulse response 'ir' is silent"):
        speech.sti_from_impulse_response(silent_ir, FS)
    with pytest.raises(
        ValueError, match=r"'levels' must contain exactly .* octave-band values"
    ):
        speech.sti_from_impulse_response(ir, FS, levels=[60.0, 60.0, 60.0])
    with pytest.raises(ValueError, match="'snr' must be a scalar or a vector"):
        speech.sti_from_impulse_response(ir, FS, snr=[10.0, 10.0])
    with pytest.raises(ValueError, match="requires the speech octave-band levels"):
        speech.sti_from_impulse_response(ir, FS, ambient=[40.0] * 7)
    with pytest.raises(
        ValueError, match=r"Provide either 'snr' or 'ambient' noise levels, not both"
    ):
        speech.sti_from_impulse_response(
            ir, FS, snr=10.0, levels=[60.0] * 7, ambient=[40.0] * 7
        )

    two_dimensional_signal = np.zeros((2, FS))
    with pytest.raises(ValueError, match=r"stipa expects a 1D signal: 'x' .*best ear"):
        speech.stipa(two_dimensional_signal, FS)
    half_second_clip = speech.stipa_signal(FS, duration_s=18.0, seed=3)[: FS // 2]
    # The 0.5 s clip is refused before the sub-15 s STIPA advisory is
    # raised, as every refusal comes ahead of an advisory.
    with pytest.raises(
        ValueError,
        match=r"Signal too short for STIPA: the 500 Hz band must hold at least one",
    ):
        speech.stipa(half_second_clip, FS)
    # A pure tone: the 4 s clip (correctly) raises the sub-15 s STIPA and the
    # m > 1.3 advisories; recording the whole STIWarning family keeps them out
    # of the run summary (a leaked warning is re-materialised on the
    # pytest-xdist controller by importing its module, which races the
    # phonometry import).
    t = np.arange(4 * FS) / FS
    tone = np.sin(2 * np.pi * 1000.0 * t)
    with pytest.warns(STIWarning) as tone_warnings:
        res_tone = speech.stipa(tone, FS)
    assert tone_warnings
    # The 1 kHz band carries the tone, unmodulated: m ~ 0.
    assert np.all(res_tone.mtf[3] < 0.01)

    with pytest.raises(ValueError, match=r"'duration_s' must be positive"):
        speech.stipa_signal(FS, duration_s=0.0)
    with pytest.raises(
        ValueError, match=r"Sample rate 'fs' must be .* half-octave carrier"
    ):
        speech.stipa_signal(8000)

    wrong_shape_mtf = np.full((3, 14), 0.5)
    negative_mtf = _uniform_mtf(-0.1)
    with pytest.raises(ValueError, match=r"'mtf' must have shape"):
        _sti_from_mtf(wrong_shape_mtf)
    with pytest.raises(ValueError, match=r"Modulation transfer values must be finite"):
        _sti_from_mtf(negative_mtf)


def test_mtf_above_1_3_warns_and_truncates() -> None:
    over_unity = _uniform_mtf(1.4)
    with pytest.warns(
        STIWarning, match=r"Modulation transfer values above .* detected"
    ):
        result = _sti_from_mtf(over_unity)
    assert result.sti == 1.0


# ---------------------------------------------------------------------------
# Ed.5 C.3.2 - modulation-depth test, direct method (end-to-end oracle)
# ---------------------------------------------------------------------------

# Expected STI for the Ed.5 Formula (C.1) test signal at modulation scale
# m = 0.0, 0.1, ... 1.0 (Ed.5 Table C.2 staircase), tolerance +/-0.05.
_C32_STI_STAIRCASE = [0.0, 0.18, 0.30, 0.38, 0.44, 0.50, 0.56, 0.62, 0.70, 0.82, 1.0]


def _c32_signal(m: float, fs: int, seconds: float) -> np.ndarray:
    """Ed.5 Formula (C.1) verification signal with sinusoidal carriers.

    A_k(t) = g_k sin(2 pi fc_k t) sqrt(0.5 (1 + 0.55 m (sin 2 pi f1_k t
    - sin 2 pi f2_k t))), with the Table B.1 modulation pairs and the
    A.6.1 male spectrum g_k; the values here restate the standard, not
    the implementation.
    """
    centers = [125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0, 8000.0]
    f1 = [1.60, 1.00, 0.63, 2.00, 1.25, 0.80, 2.50]
    f2 = [8.00, 5.00, 3.15, 10.00, 6.25, 4.00, 12.50]
    levels = [-2.5, 0.5, 0.0, -6.0, -12.0, -18.0, -24.0]
    t = np.arange(round(seconds * fs)) / fs
    x = np.zeros(t.size)
    for fc, fa, fb, level in zip(centers, f1, f2, levels, strict=True):
        envelope = 0.5 * (
            1.0 + 0.55 * m * (np.sin(2 * np.pi * fa * t) - np.sin(2 * np.pi * fb * t))
        )
        x += (
            10.0 ** (level / 20.0)
            * np.sin(2 * np.pi * fc * t)
            * np.sqrt(np.maximum(envelope, 0.0))
        )
    return x


@pytest.mark.parametrize("i", range(len(_C32_STI_STAIRCASE)))
def test_stipa_direct_method_modulation_depth_staircase(i: int) -> None:
    """Ed.5 C.3.2: the full stipa() audio path (octave bank, intensity
    envelopes, sine/cosine correlation, TI chain) must reproduce the
    published STI staircase for the Formula (C.1) signal within +/-0.05.
    """
    m = i / 10.0
    x = _c32_signal(m, FS, seconds=16.0)
    res = speech.stipa(x, FS)
    assert res.sti == pytest.approx(_C32_STI_STAIRCASE[i], abs=0.05)


# ---------------------------------------------------------------------------
# Annex M: adjusting a measured result to occupancy noise and other speech
# levels. Oracle: IEC 60268-16 Ed.4 (2011), Annex M, Table M.1 "Example
# calculation" (printed pp. 64-66), which walks the four steps of the
# procedure over one measurement and prints every intermediate on the way.
#
# Two tolerances recur below and both come from the same place: the step 1
# matrix is printed to three decimals, so every cell of it carries up to
# 0.0005 of hidden rounding. Propagated through the adjustment that is one
# unit in the last printed place of an MTF cell (0.001), and, because
# d/dm of 10 lg(m/(1-m)) reaches ~220 dB per unit m at the m ~ 0.98 of the
# first modulation frequencies, up to ~0.11 dB of an effective SNR.
# ---------------------------------------------------------------------------
_ANNEX_M_MTF_TOL = 0.001
_ANNEX_M_SNR_TOL = 0.08


def _annex_m_matrix(rows: tuple[tuple[float, ...], ...]) -> np.ndarray:
    """One printed MTF block as a (7 bands, 14 modulation frequencies) array.

    Table M.1 prints the modulation frequencies down the page and the octave
    bands across it, the transpose of the library's matrix.
    """
    matrix = np.asarray(rows, dtype=float).T
    assert matrix.shape == (_NUM_BANDS, _MOD_FREQS.size)
    return matrix


def _annex_m_measured_correction() -> _LevelCorrection:
    """The A.5.3 correction of the measurement condition (step 2 of Table M.1)."""
    return _level_correction(
        np.asarray(IEC60268_16_ANNEX_M_MEASURED_LEVEL, dtype=float),
        np.asarray(IEC60268_16_ANNEX_M_MEASURED_AMBIENT, dtype=float),
    )


def _annex_m_operational_correction() -> _LevelCorrection:
    """The A.5.3 correction of the operational condition (step 3 of Table M.1)."""
    return _level_correction(
        np.asarray(IEC60268_16_ANNEX_M_OPERATIONAL_LEVEL, dtype=float),
        np.asarray(IEC60268_16_ANNEX_M_OPERATIONAL_AMBIENT, dtype=float),
    )


def _annex_m_result() -> speech.STIResult:
    """The adjusted result of Table M.1, from step 1 to step 4."""
    return speech.sti_adjusted_for_levels(
        _annex_m_matrix(IEC60268_16_ANNEX_M_MEASURED_MTF),
        measured_levels=IEC60268_16_ANNEX_M_MEASURED_LEVEL,
        measured_ambient=IEC60268_16_ANNEX_M_MEASURED_AMBIENT,
        operational_levels=IEC60268_16_ANNEX_M_OPERATIONAL_LEVEL,
        operational_ambient=IEC60268_16_ANNEX_M_OPERATIONAL_AMBIENT,
    )


def _masked_bands(printed: tuple[float | None, ...]) -> tuple[np.ndarray, np.ndarray]:
    """The bands of a printed row that carry a value, and those values.

    The auditory masking rows print "not applicable" in the 125 Hz band,
    which has no band below it to be masked by.
    """
    bands = np.array([k for k, cell in enumerate(printed) if cell is not None])
    values = np.array([cell for cell in printed if cell is not None], dtype=float)
    return bands, values


def test_annex_m_step2_prints_the_measurement_correction() -> None:
    """Every printed intermediate of Table M.1 step 2, band by band.

    Step 2 removes the background noise, the auditory masking and the
    reception threshold that the measurement condition put into the matrix,
    and the annex prints the whole chain: the signal-to-noise ratio, m_k(f)
    for noise only and its reciprocal, the combined speech and noise level,
    the auditory masking factor in dB and as amf x 1000, the combined
    squared sound pressure I_k, I_am,k, the absolute reception threshold and
    I_rt,k, the masking and threshold adjustment, and the combined
    adjustment. Reproducing them one at a time is what tells a chain that
    lands on the right STI through two compensating errors from one that is
    right all the way down.
    """
    correction = _annex_m_measured_correction()

    assert correction.snr == pytest.approx(IEC60268_16_ANNEX_M_MEASURED_SNR, abs=0.005)
    assert correction.noise_transfer == pytest.approx(
        IEC60268_16_ANNEX_M_MEASURED_NOISE_TRANSFER, abs=0.0005
    )
    assert 1.0 / correction.noise_transfer == pytest.approx(
        IEC60268_16_ANNEX_M_MEASURED_NOISE_ADJUSTMENT, abs=0.0005
    )
    assert correction.combined_level == pytest.approx(
        IEC60268_16_ANNEX_M_MEASURED_COMBINED_LEVEL, abs=0.005
    )

    bands, printed_masking = _masked_bands(IEC60268_16_ANNEX_M_MEASURED_MASKING_DB)
    assert correction.masking_db[bands] == pytest.approx(printed_masking, abs=0.05)
    assert np.isneginf(correction.masking_db[0])
    bands, printed_milli = _masked_bands(IEC60268_16_ANNEX_M_MEASURED_MASKING_MILLI)
    assert 1000.0 * 10.0 ** (correction.masking_db[bands] / 10.0) == pytest.approx(
        printed_milli, rel=0.005
    )

    assert correction.intensity / IEC60268_16_ANNEX_M_INTENSITY_SCALE == pytest.approx(
        IEC60268_16_ANNEX_M_MEASURED_INTENSITY, rel=0.005
    )
    assert correction.intensity_masking[1:] == pytest.approx(
        IEC60268_16_ANNEX_M_MEASURED_INTENSITY_MASKING[1:], rel=0.005
    )
    assert correction.intensity_masking[0] == 0.0
    np.testing.assert_array_equal(_ART_DB, IEC60268_16_ANNEX_M_ART_DB)
    # The I_rt,k row is printed to two figures in four of its seven cells
    # (4.5 for 10^0.65 = 4.4668), which is what sets this tolerance.
    assert correction.intensity_threshold == pytest.approx(
        IEC60268_16_ANNEX_M_INTENSITY_THRESHOLD, rel=0.01
    )

    assert 1.0 / correction.masking_threshold_transfer == pytest.approx(
        IEC60268_16_ANNEX_M_MEASURED_MASKING_THRESHOLD_ADJUSTMENT, abs=0.0005
    )
    assert 1.0 / correction.factor == pytest.approx(
        IEC60268_16_ANNEX_M_MEASURED_COMBINED_ADJUSTMENT, abs=0.0005
    )


def test_annex_m_step2_recovers_the_printed_source_matrix() -> None:
    """The measured matrix divided by the measurement correction (step 2).

    The result is the modulation transfer of the transmission channel
    alone, printed in the annex as the "adjusted MTF matrix without noise,
    masking and threshold". All 98 cells land within one unit in the last
    printed place.
    """
    measured = _truncated_mtf(_annex_m_matrix(IEC60268_16_ANNEX_M_MEASURED_MTF))
    source = measured / _annex_m_measured_correction().factor[:, np.newaxis]
    np.testing.assert_allclose(
        source,
        _annex_m_matrix(IEC60268_16_ANNEX_M_SOURCE_MTF),
        atol=_ANNEX_M_MTF_TOL,
        rtol=0.0,
    )


def test_annex_m_step3_prints_the_operational_correction() -> None:
    """Every printed intermediate of Table M.1 step 3, band by band.

    The same chain as step 2 at the operational speech and occupancy-noise
    levels, printed as transfer factors rather than as their reciprocals
    because here the correction is applied instead of undone. The 250 Hz
    cell of the I_am,k row is the one printed value of the whole table that
    does not reproduce; it is asserted separately below against the quantity
    it names, and recorded in docs/ERRATA.md.
    """
    correction = _annex_m_operational_correction()

    assert correction.snr == pytest.approx(
        IEC60268_16_ANNEX_M_OPERATIONAL_SNR, abs=0.005
    )
    assert correction.noise_transfer == pytest.approx(
        IEC60268_16_ANNEX_M_OPERATIONAL_NOISE_TRANSFER, abs=0.0005
    )
    assert correction.combined_level == pytest.approx(
        IEC60268_16_ANNEX_M_OPERATIONAL_COMBINED_LEVEL, abs=0.05
    )

    bands, printed_masking = _masked_bands(IEC60268_16_ANNEX_M_OPERATIONAL_MASKING_DB)
    assert correction.masking_db[bands] == pytest.approx(printed_masking, abs=0.05)
    bands, printed_milli = _masked_bands(IEC60268_16_ANNEX_M_OPERATIONAL_MASKING_MILLI)
    assert 1000.0 * 10.0 ** (correction.masking_db[bands] / 10.0) == pytest.approx(
        printed_milli, rel=0.005
    )

    assert correction.intensity / IEC60268_16_ANNEX_M_INTENSITY_SCALE == pytest.approx(
        IEC60268_16_ANNEX_M_OPERATIONAL_INTENSITY, rel=0.005
    )
    assert correction.intensity_masking[2:] == pytest.approx(
        IEC60268_16_ANNEX_M_OPERATIONAL_INTENSITY_MASKING[2:], rel=0.005
    )
    assert correction.intensity_threshold == pytest.approx(
        IEC60268_16_ANNEX_M_INTENSITY_THRESHOLD, rel=0.01
    )

    assert correction.masking_threshold_transfer == pytest.approx(
        IEC60268_16_ANNEX_M_OPERATIONAL_MASKING_THRESHOLD_TRANSFER, abs=0.0005
    )
    assert correction.factor == pytest.approx(
        IEC60268_16_ANNEX_M_OPERATIONAL_COMBINED_ADJUSTMENT, abs=0.0005
    )


def test_annex_m_step3_masking_intensity_at_250_hz_is_the_printed_erratum() -> None:
    """The one printed cell of Table M.1 that names a value it is not.

    I_am,k at 250 Hz of step 3 is amf x I_k of the 125 Hz band below it,
    2 858 804 on the printed levels, which the table prints as 2 850 000.
    The 500 Hz cell beside it, 2 852 252, prints as 2 850 000 correctly, and
    step 2 prints the two neighbours apart (508 000 and 507 000), so the
    defect is this cell rather than the annex's rounding. It moves the
    masking and threshold correction of the band by 44 parts in a million
    and changes no printed result. See docs/ERRATA.md.
    """
    correction = _annex_m_operational_correction()
    assert correction.intensity_masking[1] == pytest.approx(2_858_803.8, abs=1.0)
    assert correction.intensity_masking[1] != pytest.approx(
        IEC60268_16_ANNEX_M_OPERATIONAL_INTENSITY_MASKING[1], rel=0.001
    )


def test_annex_m_adjustment_reproduces_the_worked_example() -> None:
    """The whole of Table M.1: measured matrix and levels in, STI out.

    Step 3's printed matrix, step 4a's effective SNRs, step 4c's per-band
    MTI row and the STI, from the step 1 matrix and the four printed level
    spectra. The MTI row is checked at the annex's own two decimals rather
    than with a tolerance on top of them, which would accept the
    neighbouring cent.
    """
    result = _annex_m_result()

    np.testing.assert_allclose(
        result.mtf,
        _annex_m_matrix(IEC60268_16_ANNEX_M_OPERATIONAL_MTF),
        atol=_ANNEX_M_MTF_TOL,
        rtol=0.0,
    )
    with np.errstate(divide="ignore"):
        effective_snr = 10.0 * np.log10(result.mtf / (1.0 - result.mtf))
    np.testing.assert_allclose(
        effective_snr,
        _annex_m_matrix(IEC60268_16_ANNEX_M_EFFECTIVE_SNR),
        atol=_ANNEX_M_SNR_TOL,
        rtol=0.0,
    )
    np.testing.assert_array_equal(
        np.round(result.mti, 2), np.asarray(IEC60268_16_ANNEX_M_MTI, dtype=float)
    )
    assert result.sti == pytest.approx(IEC60268_16_ANNEX_M_STI, abs=0.005)
    assert round(result.sti, 2) == IEC60268_16_ANNEX_M_STI
    assert result.band_levels == pytest.approx(IEC60268_16_ANNEX_M_OPERATIONAL_LEVEL)
    assert result.ambient_levels == pytest.approx(
        IEC60268_16_ANNEX_M_OPERATIONAL_AMBIENT
    )


def test_annex_m_step4_from_the_printed_effective_snrs() -> None:
    """Step 4b to 4c on the annex's own effective SNRs.

    Inverting step 4a exactly, m = 1/(1 + 10^(-SNR/10)), feeds the printed
    step 4a table straight into the library's +/-15 dB clamp, transmission
    indices, band MTI average and alpha/beta weighting. It pins that tail of
    the chain to the annex without going through the modulation matrix, so a
    defect in the adjustment and a compensating one in the weighting cannot
    both hide here.
    """
    printed_snr = _annex_m_matrix(IEC60268_16_ANNEX_M_EFFECTIVE_SNR)
    result = _sti_from_mtf(1.0 / (1.0 + 10.0 ** (-printed_snr / 10.0)))
    np.testing.assert_array_equal(
        np.round(result.mti, 2), np.asarray(IEC60268_16_ANNEX_M_MTI, dtype=float)
    )
    assert round(result.sti, 2) == IEC60268_16_ANNEX_M_STI


def test_annex_m_forward_chain_on_the_printed_source_matrix() -> None:
    """The forward A.5.3 chain agrees with the adjustment on step 3.

    Applying the operational levels to the printed step 2 matrix through the
    ordinary measurement entry point must give the same index as running the
    adjustment from step 1, because both multiply by the one correction of
    the module. Any second implementation of the masking and threshold model
    would show up as a difference here.
    """
    forward = _sti_from_mtf(
        _annex_m_matrix(IEC60268_16_ANNEX_M_SOURCE_MTF),
        level=np.asarray(IEC60268_16_ANNEX_M_OPERATIONAL_LEVEL, dtype=float),
        ambient=np.asarray(IEC60268_16_ANNEX_M_OPERATIONAL_AMBIENT, dtype=float),
    )
    assert round(forward.sti, 2) == IEC60268_16_ANNEX_M_STI
    assert forward.sti == pytest.approx(_annex_m_result().sti, abs=0.002)


def test_annex_m_adjustment_to_the_same_levels_is_the_measurement() -> None:
    """Adjusting to the condition already measured returns the measurement.

    Step 2 and step 3 are then the same correction undone and reapplied, so
    the matrix has to come back unchanged: the round trip is what says the
    two directions use one model rather than two that nearly agree.
    """
    measured = _annex_m_matrix(IEC60268_16_ANNEX_M_MEASURED_MTF)
    unmoved = speech.sti_adjusted_for_levels(
        measured,
        measured_levels=IEC60268_16_ANNEX_M_MEASURED_LEVEL,
        measured_ambient=IEC60268_16_ANNEX_M_MEASURED_AMBIENT,
        operational_levels=IEC60268_16_ANNEX_M_MEASURED_LEVEL,
        operational_ambient=IEC60268_16_ANNEX_M_MEASURED_AMBIENT,
    )
    np.testing.assert_allclose(unmoved.mtf, measured, atol=1e-12, rtol=0.0)


def test_annex_m_adjustment_from_a_measured_result() -> None:
    """``STIResult.adjusted_for_levels`` takes the measured condition itself.

    Closing the annex's own loop: the printed step 2 matrix put back through
    the measurement condition is the printed step 1 matrix, and a result of
    that measurement carries the
    two spectra the adjustment needs. Moving it to the operational condition
    then needs only that condition, and lands on the printed step 3 matrix
    and STI. Passing all four spectra to the module function must give the
    same number.
    """
    measured = _sti_from_mtf(
        _annex_m_matrix(IEC60268_16_ANNEX_M_SOURCE_MTF),
        level=np.asarray(IEC60268_16_ANNEX_M_MEASURED_LEVEL, dtype=float),
        ambient=np.asarray(IEC60268_16_ANNEX_M_MEASURED_AMBIENT, dtype=float),
    )
    np.testing.assert_allclose(
        measured.mtf,
        _annex_m_matrix(IEC60268_16_ANNEX_M_MEASURED_MTF),
        atol=_ANNEX_M_MTF_TOL,
        rtol=0.0,
    )
    occupied = measured.adjusted_for_levels(
        operational_levels=IEC60268_16_ANNEX_M_OPERATIONAL_LEVEL,
        operational_ambient=IEC60268_16_ANNEX_M_OPERATIONAL_AMBIENT,
    )
    np.testing.assert_allclose(
        occupied.mtf,
        _annex_m_matrix(IEC60268_16_ANNEX_M_OPERATIONAL_MTF),
        atol=_ANNEX_M_MTF_TOL,
        rtol=0.0,
    )
    assert round(occupied.sti, 2) == IEC60268_16_ANNEX_M_STI
    by_hand = speech.sti_adjusted_for_levels(
        measured.mtf,
        measured_levels=IEC60268_16_ANNEX_M_MEASURED_LEVEL,
        measured_ambient=IEC60268_16_ANNEX_M_MEASURED_AMBIENT,
        operational_levels=IEC60268_16_ANNEX_M_OPERATIONAL_LEVEL,
        operational_ambient=IEC60268_16_ANNEX_M_OPERATIONAL_AMBIENT,
    )
    assert occupied.sti == pytest.approx(by_hand.sti, abs=1e-12)


def test_annex_m_needs_the_levels_the_measurement_was_corrected_with() -> None:
    """A result without band levels has nothing to undo.

    Its matrix never had the masking, threshold and noise of a measurement
    condition applied, so dividing them out would remove what was never
    there and hand back a lower STI with no warning.
    """
    result = _sti_from_mtf(_annex_m_matrix(IEC60268_16_ANNEX_M_SOURCE_MTF))
    assert result.band_levels is None
    with pytest.raises(ValueError, match="needs the speech band levels"):
        result.adjusted_for_levels(
            operational_levels=IEC60268_16_ANNEX_M_OPERATIONAL_LEVEL
        )


@pytest.mark.parametrize(
    "name",
    [
        "measured_levels",
        "measured_ambient",
        "operational_levels",
        "operational_ambient",
    ],
)
def test_annex_m_adjustment_rejects_a_level_vector_of_the_wrong_length(
    name: str,
) -> None:
    """Each of the four spectra is seven octave bands, named when it is not."""
    measured = _annex_m_matrix(IEC60268_16_ANNEX_M_MEASURED_MTF)
    spectra: dict[str, Sequence[float]] = {
        "measured_levels": IEC60268_16_ANNEX_M_MEASURED_LEVEL,
        "operational_levels": IEC60268_16_ANNEX_M_OPERATIONAL_LEVEL,
        name: [70.0, 70.0],
    }
    with pytest.raises(
        ValueError, match=rf"'{name}' must contain exactly 7 octave-band"
    ):
        speech.sti_adjusted_for_levels(measured, **spectra)


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), float("-inf")])
def test_annex_m_adjustment_rejects_a_non_finite_level(bad: float) -> None:
    """A dB level is finite by definition, and the refusal names the vector.

    NaN would otherwise ride through the exponentiation into every band the
    masking couples, and an infinity into an intensity no room has.
    """
    measured = _annex_m_matrix(IEC60268_16_ANNEX_M_MEASURED_MTF)
    with pytest.raises(
        ValueError, match=r"'operational_levels' must contain only finite dB"
    ):
        speech.sti_adjusted_for_levels(
            measured,
            measured_levels=IEC60268_16_ANNEX_M_MEASURED_LEVEL,
            operational_levels=[70.0] * 6 + [bad],
        )


def test_an_sti_result_refuses_noise_levels_without_speech_levels() -> None:
    """Half of the level pair is not a condition the adjustment can undo.

    Noise levels only enter the chain against a speech spectrum; a result
    holding them alone would let the adjustment divide out a correction that
    was never applied.
    """
    import dataclasses

    result = _sti_from_mtf(_annex_m_matrix(IEC60268_16_ANNEX_M_SOURCE_MTF))
    with pytest.raises(ValueError, match="'ambient_levels' needs the speech"):
        dataclasses.replace(result, ambient_levels=np.full(7, 40.0))


# --------------------------------------------------------------------------
# Per-band quantities that do not run over the band axis
# --------------------------------------------------------------------------
def test_an_sti_result_refuses_an_mti_off_the_band_axis() -> None:
    """The fiche tabulates ``mti`` beside the modulation matrix and the levels.

    All three run over the same seven octave bands, so a per-band column of
    another length is a table whose rows no longer describe one band each.
    """
    import dataclasses

    result = STIResult(
        sti=0.75,
        mti=np.full(7, 0.75),
        mtf=np.full((7, 2), 0.75),
        band_levels=np.full(7, 60.0),
        rating="B",
    )
    with pytest.raises(ValueError, match=r"'mti' \(6\)"):
        dataclasses.replace(result, mti=result.mti[:-1])


@pytest.mark.parametrize("bad", [float("nan"), float("inf")])
def test_an_sti_result_refuses_a_non_finite_index(bad: float) -> None:
    """No measurement can return an STI that is not a number.

    Every path runs through the modulation-transfer validation, which refuses
    a non-finite matrix, and the chain from there is arithmetic on values
    clipped into [0, 1]. One built by hand used to crash the boxed statement
    of the fiche as "cannot convert float NaN to integer", from inside the
    display rounder, naming neither the field nor the result type.
    """
    import dataclasses

    result = STIResult(
        sti=0.75,
        mti=np.full(7, 0.75),
        mtf=np.full((7, 2), 0.75),
        band_levels=np.full(7, 60.0),
        rating="B",
    )
    with pytest.raises(ValueError, match="'sti' must be finite"):
        dataclasses.replace(result, sti=bad)


def test_an_sti_result_refuses_a_bare_number_for_a_band_column() -> None:
    """One number is not seven bands, however few axes it has.

    A field with no axis at all is exempt from the band pin, for the entry
    points elsewhere in the library that take a single frequency and answer
    with bare numbers throughout. An STI result is never one of those: its
    columns run over the seven octave bands, so a lone number among them is
    left to the band count, which reports it by name.
    """
    import dataclasses

    ir = np.zeros(2 * FS)
    ir[100] = 1.0
    result = speech.sti_from_impulse_response(ir, FS)
    with pytest.raises(ValueError, match="'mti' must have one axis; got 0"):
        dataclasses.replace(result, mti=0.75)
