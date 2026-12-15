#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Tests for zero-phase (sosfiltfilt) filtering in OctaveFilterBank.

No standard prints a value for a filter applied forward and backward. The
expected values are closed forms: two passes square the magnitude response, so
a band that is at half power at its edges, 10 lg 2 = 3.01 dB down, is at a
quarter after both, 20 lg 2 = 6.02 dB down.
"""

import math

import numpy as np
import pytest
from scipy import integrate

from phonometry import filters

FS = 48000


def test_zero_phase_no_group_delay() -> None:
    """A pulse filtered zero-phase keeps its energy centered at the pulse time."""
    bank = filters.OctaveFilterBank(fs=FS, fraction=1, limits=[800, 1200])
    x = np.zeros(FS)
    center = FS // 2
    x[center] = 1.0

    bands_zp = bank.filter(
        x, sigbands=True, zero_phase=True, calculate_level=False
    ).bands
    yb = bands_zp[0]
    centroid = int(np.sum(np.arange(len(yb)) * yb**2) / np.sum(yb**2))
    assert abs(centroid - center) < FS // 1000  # within 1 ms


def test_zero_phase_doubles_attenuation() -> None:
    """filtfilt applies the filter twice: stopband attenuation doubles.

    Measured on the steady-state middle segment: the whole-signal RMS is
    dominated by the filter onset transient, which masks the difference.
    """
    bank = filters.OctaveFilterBank(fs=FS, fraction=1, limits=[800, 1200])
    t = np.arange(FS) / FS
    x = np.sin(2 * np.pi * 4000 * t)  # far out of band

    bands_fwd = bank.filter(x, sigbands=True, calculate_level=False).bands
    bands_zp = bank.filter(
        x, sigbands=True, calculate_level=False, zero_phase=True
    ).bands
    mid = slice(FS // 4, 3 * FS // 4)
    rms_fwd = np.sqrt(np.mean(bands_fwd[0][mid] ** 2))
    rms_zp = np.sqrt(np.mean(bands_zp[0][mid] ** 2))
    assert 20 * np.log10(rms_zp / rms_fwd) < -20


def _edge_attenuations(
    bank: filters.OctaveFilterBank, *, zero_phase: bool
) -> np.ndarray:
    """Attenuation of every band at its two edges re its centre, in dB.

    Read on the bands of a unit impulse in the middle of a record, far from
    the ends of the array.
    """
    x = np.zeros(2 * FS)
    x[FS] = 1.0
    bands = bank.filter(
        x, sigbands=True, zero_phase=zero_phase, calculate_level=False, detrend=False
    ).require_bands()
    samples = np.arange(x.size)

    def level(band: np.ndarray, frequency: float) -> float:
        phase = -2j * np.pi * frequency / FS * samples
        return 20.0 * math.log10(abs(np.sum(band * np.exp(phase))))

    return np.array(
        [
            level(np.asarray(band), center) - level(np.asarray(band), edge)
            for band, center, lower, upper in zip(
                bands,
                bank.frequencies,
                bank.lower_edges,
                bank.upper_edges,
                strict=True,
            )
            for edge in (lower, upper)
        ]
    )


@pytest.mark.parametrize(
    ("fraction", "limits", "order"),
    [
        (1, [100, 8000], 6),
        (3, [100, 5000], 6),
        (1, [100, 8000], 4),
        (3, [100, 5000], 3),
    ],
)
def test_zero_phase_pair_is_six_decibels_down_at_the_band_edges(
    fraction: int, limits: list[int], order: int
) -> None:
    """One pass is 3.01 dB down at the band edges and the pair 6.02 dB, at any
    order. Measured 3.010 dB and 6.021 dB in every band of the four banks.

    IEC 61260-1:2014, Table 1 allows a class 1 filter at most 5.3 dB of
    relative attenuation just inside a band edge: one pass is inside that
    limit and the pair is not, so the pair is no class 1 filter.
    """
    bank = filters.OctaveFilterBank(
        fs=FS, fraction=fraction, order=order, limits=limits
    )
    forward = _edge_attenuations(bank, zero_phase=False)
    pair = _edge_attenuations(bank, zero_phase=True)
    assert forward == pytest.approx(10.0 * math.log10(2.0), abs=0.005)
    assert pair == pytest.approx(20.0 * math.log10(2.0), abs=0.005)

    edge = (10.0**0.3) ** (0.5 / fraction)
    _, most = filters.class_limits(fraction, 1, [edge * (1.0 - 1e-9)])
    assert most[0] == pytest.approx(5.3, abs=1e-6)
    assert forward.max() < most[0] < pair.min()


def test_zero_phase_rejects_stateful() -> None:
    bank = filters.OctaveFilterBank(
        fs=FS,
        design=filters.FilterDesign(resample=False),
        block_processing=filters.BlockProcessing(stateful=True),
    )
    silence = np.zeros(FS)
    with pytest.raises(
        ValueError, match=r"zero_phase is not compatible with stateful processing"
    ):
        bank.filter(silence, zero_phase=True)


def test_zero_phase_passband_level_matches() -> None:
    """In-band level must match forward filtering (0 dB passband both ways)."""
    bank = filters.OctaveFilterBank(fs=FS, fraction=1, limits=[800, 1200])
    t = np.arange(FS * 2) / FS
    x = np.sin(2 * np.pi * 1000 * t)
    spl_fwd = bank.filter(x).levels
    spl_zp = bank.filter(x, zero_phase=True).levels
    assert spl_zp[0] == pytest.approx(spl_fwd[0], abs=0.1)


def test_zero_phase_broadband_band_narrowing() -> None:
    """Forward-backward filtering narrows the effective passband, lowering the
    measured broadband band level (a pure center tone, tested above, does not
    exercise this). Characterizes the documented bias.

    Filtering twice squares the magnitude, so white noise passes the noise
    bandwidth of ``1/(1+x^12)^2`` instead of ``1/(1+x^12)``, for the
    sixth-order Butterworth prototype: 11/12 of it, or -0.38 dB. The top
    band, filtered at the full rate close to its Nyquist frequency, narrows a
    little less.
    """
    bank = filters.OctaveFilterBank(fs=FS, fraction=1, limits=[100, 8000])
    x = np.random.default_rng(7).standard_normal(FS * 4)
    spl_fwd = bank.filter(x).levels
    spl_zp = bank.filter(x, zero_phase=True).levels
    delta = spl_zp - spl_fwd
    # Every band shifts down by a small, bounded amount (never up).
    assert np.all(delta < 0.0)
    assert np.all(delta > -0.5)
    assert -0.40 < float(np.mean(delta)) < -0.33


def _two_pass_loss_db(order: int, spectrum_slope: float) -> float:
    """Level that two passes of the analog octave-band Butterworth prototype
    lose against one, for a noise whose density goes as ``f**spectrum_slope``.

    The prototype is ``1/(1 + Q^(2 order))`` in power, with
    ``Q = (f/fm - fm/f)/(f2/fm - f1/fm)``; the powers are integrated over
    ``ln f``, twelve units each side of the band centre.
    """
    edge = 10.0**0.15
    width = edge - 1.0 / edge

    def power(log_ratio: float, passes: int) -> float:
        ratio = math.exp(log_ratio)
        detuning = (ratio - 1.0 / ratio) / width
        gain: float = (1.0 + detuning ** (2 * order)) ** -passes
        return gain * ratio ** (spectrum_slope + 1.0)

    one, two = (
        integrate.quad(
            power,
            -12.0,
            12.0,
            args=(passes,),
            points=[-math.log(edge), 0.0, math.log(edge)],
            limit=800,
            epsabs=1e-14,
            epsrel=1e-12,
        )[0]
        for passes in (1, 2)
    )
    return 10.0 * math.log10(two / one)


def test_zero_phase_noise_loss_is_that_of_the_noise_colour() -> None:
    """``10 lg(1 - 1/(2 order))`` is the loss of a white noise, not of any
    broadband one: a pink noise loses less in an octave band.

    Measured on the response of the 1 kHz octave band to a unit impulse, one
    pass against the pair, with a flat and a 1/f power density. The white
    value is the closed form, 10 lg(11/12) = -0.3779 dB at order 6; the pink
    one is the integral of the analog prototype, -0.3618 dB.
    """
    bank = filters.OctaveFilterBank(fs=FS, fraction=1, limits=[800, 1200])
    n = 2**19
    x = np.zeros(n)
    x[n // 2] = 1.0
    one, two = (
        np.abs(
            np.fft.rfft(
                bank.filter(
                    x,
                    sigbands=True,
                    detrend=False,
                    calculate_level=False,
                    zero_phase=zero_phase,
                ).bands[0]
            )
        )
        ** 2
        for zero_phase in (False, True)
    )
    f = np.fft.rfftfreq(n, 1.0 / FS)
    white = np.ones_like(f)
    pink = np.zeros_like(f)
    pink[1:] = 1.0 / f[1:]

    def loss_db(density: np.ndarray) -> float:
        return float(10.0 * np.log10(np.sum(two * density) / np.sum(one * density)))

    assert _two_pass_loss_db(6, 0.0) == pytest.approx(
        10.0 * math.log10(11.0 / 12.0), abs=1e-9
    )
    assert loss_db(white) == pytest.approx(10.0 * math.log10(11.0 / 12.0), abs=0.002)
    assert _two_pass_loss_db(6, -1.0) == pytest.approx(-0.3618, abs=5e-5)
    assert loss_db(pink) == pytest.approx(_two_pass_loss_db(6, -1.0), abs=0.002)


def test_zero_phase_short_signal_does_not_crash() -> None:
    """Heavily decimated bands can be shorter than sosfiltfilt's default padlen."""
    bank = filters.OctaveFilterBank(fs=FS, fraction=1, limits=[100, 200])
    x = np.random.default_rng(3).standard_normal(4000)  # ~23 samples after decimation
    filtered = bank.filter(x, zero_phase=True)
    spl, _freq = filtered.levels, filtered.frequencies
    assert np.all(np.isfinite(spl))


def test_spectrogram_supports_zero_phase() -> None:
    bank = filters.OctaveFilterBank(fs=FS, fraction=1, limits=[800, 1200])
    x = np.random.default_rng(4).standard_normal(FS)
    levels_zp = bank.spectrogram(x, window_time=0.125, zero_phase=True).levels
    levels_fwd = bank.spectrogram(x, window_time=0.125, zero_phase=False).levels
    assert levels_zp.shape == levels_fwd.shape
    assert np.all(np.isfinite(levels_zp))
