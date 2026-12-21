#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Tests for ISO 18233:2006 impulse-response acquisition.

Validation strategy (closed-form, not self-consistency):
- Ideal chain (recorded == excitation) -> band-limited delta at t=0.
- Known IIR system -> recovered in-band magnitude equals the analytic
  filter response (scipy.signal.freqz) within 0.1 dB (ISO 18233 5.4/B.5).
- Added noise -> IR peak-to-floor ratio grows ~3 dB per doubling of the
  sweep duration (ISO 18233 B.6).
- MLS: circular autocorrelation is L at lag 0 and -1 elsewhere with a flat
  magnitude spectrum (ISO 18233 A.1); a known IIR system is recovered in
  band within 0.1 dB via circular cross-correlation.
"""

from __future__ import annotations

import warnings
from typing import Any

import numpy as np
import pytest
from scipy import signal

from phonometry import room
from phonometry.room import ImpulseResponseWarning
from phonometry.room._impulse_response import _MLS_TAPS

FS = 48000


def _band_response_db(
    b: np.ndarray, a: np.ndarray, ir: np.ndarray, fs: int, f_lo: float, f_hi: float
) -> tuple[np.ndarray, np.ndarray]:
    """Return (estimated, true) magnitudes in dB on the rfft grid, in band."""
    n = ir.size
    freqs = np.fft.rfftfreq(n, d=1.0 / fs)
    h_est = np.fft.rfft(ir)
    _, h_true = signal.freqz(b, a, worN=freqs, fs=fs)
    mask = (freqs >= f_lo) & (freqs <= f_hi)
    est_db = 20.0 * np.log10(np.abs(h_est[mask]))
    true_db = 20.0 * np.log10(np.abs(h_true[mask]))
    return est_db, true_db


# --------------------------------------------------------------------------
# Sweep generation
# --------------------------------------------------------------------------
def test_sweep_length_and_bounds() -> None:
    x = room.sweep_signal(FS, 20.0, 20000.0, 1.0)
    assert x.size == FS
    assert np.max(np.abs(x)) <= 1.0 + 1e-12


def test_sweep_instantaneous_frequency_is_exponential() -> None:
    # Zero crossings of an exponential sweep should follow f(t)=f1*(f2/f1)^(t/T).
    fs, f1, f2, secs = 48000, 100.0, 10000.0, 2.0
    x = room.sweep_signal(fs, f1, f2, secs, fade=0.0)
    # Analytic phase; verify start/end instantaneous frequency via finite diff.
    # Use the analytic model directly: compare against the closed-form phase.
    t = np.arange(x.size) / fs
    ts = x.size / fs
    k = 2.0 * np.pi * f1 * ts / np.log(f2 / f1)
    phase = k * ((f2 / f1) ** (t / ts) - 1.0)
    assert np.allclose(x, np.sin(phase), atol=1e-9)


# --------------------------------------------------------------------------
# Ideal chain -> delta
# --------------------------------------------------------------------------
def test_sweep_ideal_chain_is_delta() -> None:
    """A near full-band sweep through an ideal chain comes back as a delta.

    By the plain division (``edge_fraction=0``) the delta is clean, its
    largest sidelobe 48.3 dB under its peak of 0.996. By default the fades
    at the two ends of the sweep lie outside its range and come back weighted
    by the sweep's own spectrum: the peak is 0.9757 and the largest sample
    20 or more after it 36.0 dB under.
    """
    x = room.sweep_signal(FS, 5.0, 23800.0, 2.0, fade=0.005)
    ir = room.impulse_response(x, x, FS, regularization=1e-8, edge_fraction=0.0)
    assert int(np.argmax(np.abs(ir))) == 0
    peak = np.abs(ir[0])
    sidelobe = np.abs(ir[20:]).max()
    assert 20.0 * np.log10(sidelobe / peak) < -40.0

    ir = room.impulse_response(x, x, FS, regularization=1e-8)
    assert int(np.argmax(np.abs(ir))) == 0
    peak = np.abs(ir[0])
    assert peak == pytest.approx(0.9757, abs=0.005)
    assert 20.0 * np.log10(np.abs(ir[20:]).max() / peak) < -34.0


def test_farina_inverse_filter_compresses_sweep() -> None:
    f1, f2, secs = 50.0, 20000.0, 1.0
    x = room.sweep_signal(FS, f1, f2, secs, fade=0.02)
    inv = room.inverse_filter(FS, f1, f2, secs, fade=0.02)
    y = signal.fftconvolve(x, inv)
    peak = np.abs(y).max()
    ipk = int(np.argmax(np.abs(y)))
    # Everything more than 1 ms away from the compression peak is a sidelobe.
    guard = FS // 1000
    mask = np.ones(y.size, dtype=bool)
    mask[max(0, ipk - guard) : ipk + guard] = False
    assert 20.0 * np.log10(np.abs(y[mask]).max() / peak) < -30.0


# --------------------------------------------------------------------------
# Known IIR system -> recovered response
# --------------------------------------------------------------------------
def test_sweep_recovers_iir_response_in_band() -> None:
    b, a = signal.butter(4, [200.0, 2000.0], btype="band", fs=FS)
    x = room.sweep_signal(FS, 20.0, 20000.0, 2.0)
    y = signal.lfilter(b, a, x)
    ir = room.impulse_response(y, x, FS, length=16384)
    est_db, true_db = _band_response_db(b, a, ir, FS, 300.0, 1500.0)
    assert np.max(np.abs(est_db - true_db)) < 0.1


def test_farina_method_recovers_iir_response_in_band() -> None:
    b, a = signal.butter(4, [200.0, 2000.0], btype="band", fs=FS)
    f1, f2, secs = 20.0, 20000.0, 2.0
    x = room.sweep_signal(FS, f1, f2, secs)
    y = signal.lfilter(b, a, x)
    ir = room.impulse_response(
        y, x, FS, method="farina", f_range=(f1, f2), length=16384
    )
    est_db, true_db = _band_response_db(b, a, ir, FS, 300.0, 1500.0)
    # Farina inverse-filter whitening is approximate; use a looser band bound.
    assert np.max(np.abs(est_db - true_db)) < 0.5


def test_farina_rejects_zero_padded_reference() -> None:
    """A reference zero-padded to the recording length (the correct input
    for method='spectral') silently rebuilds a wrong inverse filter for
    Farina; it must raise instead. The unpadded sweep is unaffected.
    """
    b, a = signal.butter(4, [200.0, 2000.0], btype="band", fs=FS)
    f1, f2, secs = 20.0, 20000.0, 2.0
    x = room.sweep_signal(FS, f1, f2, secs)
    y = signal.lfilter(b, a, x)
    # Pad the reference to the recording length, as one would for spectral.
    n = y.size + x.size - 1
    x_padded = np.concatenate([x, np.zeros(n - x.size)])
    with pytest.raises(
        ValueError, match=r"method='farina' requires the unpadded excitation sweep"
    ):
        room.impulse_response(y, x_padded, FS, method="farina", f_range=(f1, f2))
    # The unpadded sweep still works unchanged.
    ir = room.impulse_response(
        y, x, FS, method="farina", f_range=(f1, f2), length=16384
    )
    assert np.isfinite(ir).all()


# --------------------------------------------------------------------------
# Harmonic separation (Farina): distortion products at negative times
# --------------------------------------------------------------------------
def test_harmonic_products_appear_at_negative_time() -> None:
    f1, f2, secs = 50.0, 12000.0, 3.0
    x = room.sweep_signal(FS, f1, f2, secs)
    # Memoryless quadratic non-linearity -> strong 2nd-harmonic product.
    y = x + 0.3 * x**2
    full = room.impulse_response(y, x, FS, return_full=True)
    n = full.size

    # The 2nd harmonic of an ESS arrives ahead of the linear IR by
    # dt = T*ln(2)/ln(f2/f1) (Farina 2000); in the wrapped deconvolution this
    # negative time sits near index n - dt*fs.
    advance = round(secs * np.log(2.0) / np.log(f2 / f1) * FS)
    predicted = n - advance
    window = np.abs(full[predicted - 500 : predicted + 500])
    harmonic_peak = window.max()
    peak_idx = predicted - 500 + int(np.argmax(window))
    assert abs(peak_idx - predicted) < 50

    floor = np.sqrt(np.mean(full[n // 2 : predicted - 5000] ** 2))
    assert harmonic_peak > 15.0 * floor

    # The default (trimmed) IR is causal, so it excludes the harmonic product.
    causal = room.impulse_response(y, x, FS)
    assert int(np.argmax(np.abs(causal))) == 0
    assert causal.size == x.size


# --------------------------------------------------------------------------
# Noise -> SNR improves with sweep duration (~3 dB/doubling)
# --------------------------------------------------------------------------
def test_sweep_snr_improves_3db_per_doubling() -> None:
    rng = np.random.default_rng(12345)
    f1, f2, noise_amp = 20.0, 20000.0, 2e-3

    def snr_for(seconds: float) -> float:
        x = room.sweep_signal(FS, f1, f2, seconds)
        noise = rng.standard_normal(x.size) * noise_amp
        ir = room.impulse_response(x + noise, x, FS, length=x.size)
        peak = np.abs(ir).max()
        lo, hi = ir.size // 4, 3 * ir.size // 4
        floor = np.sqrt(np.mean(ir[lo:hi] ** 2))
        return 20.0 * np.log10(peak / floor)

    snr_1 = snr_for(1.0)
    snr_2 = snr_for(2.0)
    snr_4 = snr_for(4.0)
    assert snr_2 - snr_1 == pytest.approx(3.0, abs=1.0)
    assert snr_4 - snr_2 == pytest.approx(3.0, abs=1.0)


# --------------------------------------------------------------------------
# MLS
# --------------------------------------------------------------------------
def test_mls_length_and_levels() -> None:
    for order in (4, 8, 12, 15):
        a = room.mls_signal(order)
        assert a.size == 2**order - 1
        assert set(np.unique(a)).issubset({-1.0, 1.0})
        # bipolar sum of a maximum-length sequence is exactly -1
        assert round(a.sum()) == -1


def test_mls_taps_cover_supported_orders() -> None:
    for order, taps in _MLS_TAPS.items():
        assert max(taps) == order  # highest tap must be the register length
        assert min(taps) >= 1


def test_all_mls_orders_are_primitive() -> None:
    # Every tap set must yield a true maximum-length sequence: circular
    # autocorrelation == length at lag 0 and -1 elsewhere (ISO 18233 A.1).
    for order in _MLS_TAPS:
        a = room.mls_signal(order)
        length = a.size
        autocorr = np.fft.irfft(np.abs(np.fft.rfft(a)) ** 2, length)
        assert autocorr[0] == pytest.approx(length, rel=1e-9)
        assert np.max(np.abs(autocorr[1:] + 1.0)) < 1e-6


def test_mls_autocorrelation_is_delta() -> None:
    order = 12
    a = room.mls_signal(order)
    length = a.size
    spec = np.fft.rfft(a)
    autocorr = np.fft.irfft(np.abs(spec) ** 2, length)
    assert autocorr[0] == pytest.approx(length, abs=1e-6)
    assert np.allclose(autocorr[1:], -1.0, atol=1e-6)
    # Flat magnitude spectrum away from DC.
    mag = np.abs(spec[1:])
    assert mag.std() / mag.mean() < 1e-9


def test_mls_ideal_chain_is_delta() -> None:
    order = 12
    a = room.mls_signal(order)
    ir = room.mls_impulse_response(a, a)
    assert int(np.argmax(np.abs(ir))) == 0
    assert ir[0] == pytest.approx(1.0, abs=1e-3)
    assert np.max(np.abs(ir[1:])) < 2e-3


def test_mls_recovers_iir_response_in_band() -> None:
    order = 14
    a = room.mls_signal(order)
    length = a.size
    b, coef_a = signal.butter(4, [200.0, 2000.0], btype="band", fs=FS)
    # Periodic excitation -> steady-state period == circular convolution.
    x = np.tile(a, 3)
    y = signal.lfilter(b, coef_a, x)
    y_period = y[-length:]
    ir = room.mls_impulse_response(y_period, a)
    freqs = np.fft.rfftfreq(length, d=1.0 / FS)
    h_est = np.fft.rfft(ir)
    _, h_true = signal.freqz(b, coef_a, worN=freqs, fs=FS)
    mask = (freqs >= 300.0) & (freqs <= 1500.0)
    est_db = 20.0 * np.log10(np.abs(h_est[mask]))
    true_db = 20.0 * np.log10(np.abs(h_true[mask]))
    assert np.max(np.abs(est_db - true_db)) < 0.1


def test_mls_short_period_aliasing_warns() -> None:
    """An IR longer than one MLS period folds back circularly (A.1); the
    recovered IR keeps undecayed energy at the period end, which is warned.
    """
    order = 12  # L = 4095 samples (~85 ms at 48 kHz)
    a = room.mls_signal(order)
    length = a.size
    t = np.arange(int(0.3 * FS)) / FS  # 0.3 s IR >> one period
    h = np.exp(-6.9078 * t / 0.3) * np.random.default_rng(0).standard_normal(t.size)
    h[0] += 2.0
    hh = np.zeros(length)
    for i in range(h.size):
        hh[i % length] += h[i]  # circular wrap into one period
    y = np.real(np.fft.ifft(np.fft.fft(a) * np.fft.fft(hh)))
    with pytest.warns(
        ImpulseResponseWarning,
        match=r"likely longer than one period and aliases circularly",
    ):
        room.mls_impulse_response(y, a)


def test_mls_well_fitting_ir_does_not_warn() -> None:
    """A system IR that decays within one period must not warn."""
    order = 14  # L = 16383 samples (~340 ms)
    a = room.mls_signal(order)
    length = a.size
    b, coef_a = signal.butter(4, [200.0, 2000.0], btype="band", fs=FS)
    y = signal.lfilter(b, coef_a, np.tile(a, 3))[-length:]
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        room.mls_impulse_response(y, a)


def test_mls_snr_improves_with_averaging() -> None:
    order = 14
    a = room.mls_signal(order)
    length = a.size
    rng = np.random.default_rng(7)
    noise_amp = 0.5

    def snr_for(n_avg: int) -> float:
        # Average n_avg noisy periods before recovery (ISO 18233 6.3.6).
        acc = np.zeros(length)
        for _ in range(n_avg):
            acc += a + rng.standard_normal(length) * noise_amp
        recorded = acc / n_avg
        ir = room.mls_impulse_response(recorded, a)
        peak = np.abs(ir).max()
        floor = np.sqrt(np.mean(ir[length // 4 : length // 2] ** 2))
        return 20.0 * np.log10(peak / floor)

    snr_1 = snr_for(1)
    snr_4 = snr_for(4)
    # 4x averaging -> +6 dB (3 dB per doubling, ISO 18233 6.3.6).
    assert snr_4 - snr_1 == pytest.approx(6.0, abs=1.5)


def test_mls_multi_period_recording_averages_internally() -> None:
    """A >1-period recording exercises the internal reshape/mean averaging
    branch and recovers a known filter, beating a single noisy period.
    """
    order = 14
    a = room.mls_signal(order)
    length = a.size
    b = np.array([0.6, 0.25, 0.1, 0.05])  # known short FIR filter
    reps = 4
    rng = np.random.default_rng(2026)
    # Steady-state periodic response: filter reps+1 tiles and drop the first
    # (transient) period so every remaining period is the circular response.
    x = np.tile(a, reps + 1)
    y = signal.lfilter(b, 1.0, x)[length:]
    noisy = y + rng.standard_normal(y.size) * 0.3
    assert noisy.size == reps * length  # multi-period recording

    ir_multi = room.mls_impulse_response(noisy, a)  # internal averaging over reps
    ir_single = room.mls_impulse_response(noisy[:length], a)  # one noisy period

    err_multi = float(np.max(np.abs(ir_multi[: b.size] - b)))
    err_single = float(np.max(np.abs(ir_single[: b.size] - b)))
    assert err_multi < err_single  # averaging lowers the error
    assert err_multi < 0.02  # recovers the filter within a tight tolerance


def test_invalid_arguments() -> None:
    with pytest.raises(ValueError, match="f2 must be greater than f1"):
        room.sweep_signal(FS, 100.0, 100.0, 1.0)  # f1 == f2
    with pytest.raises(ValueError, match="f2 must be greater than f1"):
        room.sweep_signal(FS, 100.0, 50.0, 1.0)  # f1 > f2
    with pytest.raises(ValueError, match="f2 must not exceed the Nyquist frequency"):
        room.sweep_signal(FS, 20.0, 30000.0, 1.0)  # f2 > Nyquist
    with pytest.raises(ValueError, match="order must be one of"):
        room.mls_signal(1)  # order too small
    with pytest.raises(ValueError, match="order must be one of"):
        room.mls_signal(99)  # unsupported order
    ten = np.zeros(10)
    with pytest.raises(ValueError, match="'method' must be one of"):
        room.impulse_response(ten, ten, FS, method="bogus")
    with pytest.raises(ValueError, match=r"method='farina' requires f_range"):
        room.impulse_response(ten, ten, FS, method="farina")  # no f_range
    seq = room.mls_signal(4)
    with pytest.raises(
        ValueError,
        match="recorded length must be a positive multiple of the MLS length",
    ):
        room.mls_impulse_response(ten, seq)  # not a multiple of L


def test_inverse_filter_empty_band_raises() -> None:
    # A very short sweep over a razor-thin band yields no in-band FFT bin:
    # the median of an empty slice would be NaN, so this must raise instead.
    with pytest.raises(
        ValueError, match="no frequency bin falls within the sweep band"
    ):
        room.inverse_filter(FS, 1000.0, 1000.5, 0.001)
    # The error must propagate through the Farina deconvolution path too.
    # The reference must be non-zero, or the zero-padding guard fires first.
    silence, tone = np.zeros(48), np.ones(48)
    with pytest.raises(
        ValueError, match="no frequency bin falls within the sweep band"
    ):
        room.impulse_response(
            silence,
            tone,
            FS,
            method="farina",
            f_range=(1000.0, 1000.5),
        )


def test_impulse_response_rejects_bad_shapes() -> None:
    good = np.zeros(10)
    two_dimensional = np.zeros((2, 5))
    empty = np.zeros(0)
    with pytest.raises(
        ValueError, match="'recorded' and 'reference' must be one-dimensional"
    ):
        room.impulse_response(two_dimensional, good, FS)  # 2-D recorded
    with pytest.raises(
        ValueError, match="'recorded' and 'reference' must be one-dimensional"
    ):
        room.impulse_response(good, two_dimensional, FS)  # 2-D reference
    with pytest.raises(
        ValueError, match="'recorded' and 'reference' must be non-empty"
    ):
        room.impulse_response(empty, good, FS)  # empty recorded
    with pytest.raises(
        ValueError, match="'recorded' and 'reference' must be non-empty"
    ):
        room.impulse_response(good, empty, FS)  # empty reference


def test_mls_impulse_response_rejects_bad_shapes() -> None:
    seq = room.mls_signal(4)
    good = np.tile(seq, 2)
    two_dimensional = np.zeros((2, seq.size))
    empty = np.zeros(0)
    with pytest.raises(
        ValueError, match="'recorded' and 'mls' must be one-dimensional"
    ):
        room.mls_impulse_response(two_dimensional, seq)  # 2-D recorded
    with pytest.raises(
        ValueError, match="'recorded' and 'mls' must be one-dimensional"
    ):
        room.mls_impulse_response(good, two_dimensional)  # 2-D mls
    with pytest.raises(ValueError, match="'recorded' and 'mls' must be non-empty"):
        room.mls_impulse_response(empty, seq)  # empty recorded
    with pytest.raises(ValueError, match="'recorded' and 'mls' must be non-empty"):
        room.mls_impulse_response(good, empty)  # empty mls


# --------------------------------------------------------------------------
# Result object: backward compatibility (drop-in for the raw IR array)
# --------------------------------------------------------------------------
def _synthetic_recording() -> tuple[np.ndarray, np.ndarray]:
    sweep = room.sweep_signal(FS, 20.0, 20000.0, 1.0)
    system = np.zeros(FS)
    system[100] = 1.0
    system[2000] = 0.4
    return signal.fftconvolve(sweep, system), sweep


def test_impulse_response_returns_result_object() -> None:
    rec, sweep = _synthetic_recording()
    ir = room.impulse_response(rec, sweep, FS)
    assert isinstance(ir, room.ImpulseResponseResult)
    assert ir.fs == FS
    assert ir.method == "spectral"
    # Array protocol: np.asarray yields the raw IR and equals the .ir field.
    arr = np.asarray(ir)
    assert isinstance(arr, np.ndarray)
    assert np.array_equal(arr, ir.ir)
    # Drop-in array surface used across the codebase.
    assert ir.size == ir.ir.size == len(ir)
    assert ir.shape == ir.ir.shape
    assert ir.ndim == 1
    assert np.array_equal(ir[100:110], ir.ir[100:110])
    assert int(np.argmax(np.abs(ir))) == 100


def test_impulse_response_asarray_matches_untrimmed_math() -> None:
    """np.asarray(result) equals the division written out.

    With ``edge_fraction=0`` it is the plain division, bit for bit. By
    default the denominator is guarded outside the sweep's range, and the
    range is found here again with plain sums, bin by bin: below a bin, what
    the sweep plays beyond it against the octave above; above a bin, what it
    plays beyond against as many bins just inside, an octave at most. Of the
    120 000 bins of this 2 s sweep the range runs from bin 102 to bin 94 297.
    """
    rng = np.random.default_rng(0)
    sweep = room.sweep_signal(FS, 20.0, 20000.0, 2.0)
    rec = np.concatenate([sweep, np.zeros(FS)]) + 1e-3 * rng.standard_normal(3 * FS)
    n = rec.size + sweep.size - 1
    spec_x = np.fft.rfft(sweep, n=n)
    spec_y = np.fft.rfft(rec, n=n)
    power = np.abs(spec_x) ** 2
    reg = 1e-6 * float(power.max())
    plain = np.fft.irfft(spec_y * np.conj(spec_x) / (power + reg), n=n)[: rec.size]
    assert np.array_equal(
        np.asarray(room.impulse_response(rec, sweep, FS, edge_fraction=0.0)), plain
    )

    fraction = 0.05
    total = power.sum()
    middle = int(np.flatnonzero(np.cumsum(power) >= 0.5 * total)[0])
    lower = 0
    for k in range(1, middle + 1):
        if power[:k].sum() < fraction * power[k : 2 * k].sum():
            lower = k
    upper = power.size
    for k in range(middle, power.size):
        width = min(k - k // 2, power.size - 1 - k)
        if power[k + 1 :].sum() < fraction * power[k + 1 - width : k + 1].sum():
            upper = k + 1
            break
    assert (lower, upper, power.size) == (102, 94298, 120000)
    guarded = power.copy()
    guarded[:lower] = np.maximum(power[:lower], power[lower : middle + 1].min())
    guarded[upper:] = np.maximum(power[upper:], power[middle:upper].min())
    written = np.fft.irfft(spec_y * np.conj(spec_x) / (guarded + reg), n=n)
    got = np.asarray(room.impulse_response(rec, sweep, FS))
    assert np.allclose(
        got, written[: rec.size], rtol=0.0, atol=1e-9 * np.max(np.abs(written))
    )


def test_room_parameters_accepts_result_object() -> None:
    """room_parameters(result, fs) must work exactly like room_parameters(arr, fs).

    Of a system that decays, noise falling 60 dB in 0.2 s: the two impulses
    of the other tests are separate arrivals, which read no decay time.
    """
    sweep = room.sweep_signal(FS, 20.0, 20000.0, 1.0)
    t = np.arange(FS // 2) / FS
    system = np.random.default_rng(3).standard_normal(t.size) * 10.0 ** (-3.0 * t / 0.2)
    ir = room.impulse_response(signal.fftconvolve(sweep, system), sweep, FS)
    from_result = room.room_parameters(ir, FS, limits=None)
    from_array = room.room_parameters(np.asarray(ir), FS, limits=None)
    assert from_result.t30 == pytest.approx(0.2, rel=0.02)
    assert np.array_equal(from_result.edt, from_array.edt)
    assert np.array_equal(from_result.t30, from_array.t30)


def test_mls_result_metadata() -> None:
    a = room.mls_signal(14)
    ir = room.mls_impulse_response(np.tile(a, 2)[: a.size], a, fs=FS)
    assert isinstance(ir, room.ImpulseResponseResult)
    assert ir.method == "mls"
    assert ir.fs == FS
    # fs is optional; omitting it leaves the axis unitful-agnostic (None).
    assert room.mls_impulse_response(a, a).fs is None


# --------------------------------------------------------------------------
# Plotting (Agg backend): impulse response and excitation signals
# --------------------------------------------------------------------------
def test_impulse_response_plot_returns_axes() -> None:
    import matplotlib as mpl

    mpl.use("Agg")
    from matplotlib.axes import Axes

    rec, sweep = _synthetic_recording()
    ir = room.impulse_response(rec, sweep, FS)
    axes = ir.plot()
    assert isinstance(axes, tuple)
    assert len(axes) == 2
    assert all(isinstance(a, Axes) for a in axes)

    _, single = mpl.pyplot.subplots()
    returned = ir.plot(ax=single)
    assert returned is single
    mpl.pyplot.close("all")


def test_plot_excitation_returns_axes() -> None:
    import matplotlib as mpl

    mpl.use("Agg")
    from matplotlib.axes import Axes

    sweep = room.sweep_signal(FS, 20.0, 20000.0, 0.5)
    axes = room.plot_excitation(sweep, FS, kind="sweep")
    assert isinstance(axes, tuple)
    assert len(axes) == 2

    mls = room.mls_signal(12).astype(float)
    axes_m = room.plot_excitation(mls, FS, kind="mls")
    assert isinstance(axes_m, tuple)
    assert len(axes_m) == 2
    assert all(isinstance(a, Axes) for a in axes_m)
    mpl.pyplot.close("all")


def test_plot_excitation_short_and_empty_guards() -> None:
    import matplotlib as mpl

    mpl.use("Agg")
    import matplotlib.pyplot as plt

    # A short sweep must not crash the spectrogram (nperseg capped by length).
    short = room.sweep_signal(FS, 100.0, 4000.0, 0.02)
    axes = room.plot_excitation(short, FS, kind="sweep")
    assert len(axes) == 2
    plt.close("all")

    # Empty inputs raise a clear error rather than a cryptic reduction failure.
    empty = np.array([])
    with pytest.raises(ValueError, match=r"excitation signal is empty"):
        room.plot_excitation(empty, FS, kind="mls")
    empty_result = room.ImpulseResponseResult(ir=empty, fs=FS, method="spectral")
    with pytest.raises(ValueError, match=r"impulse response is empty"):
        empty_result.plot()


def test_plot_excitation_rejects_unknown_kind() -> None:
    """An unknown ``kind`` must be refused, not published as a sweep.

    A one-sided ``== "mls"`` sent every other tag down the sweep branch, so
    the typo ``"msl"`` for an actual MLS array drew the sequence under the
    title "ISO 18233 exponential sine sweep" beside a spectrogram panel
    announcing an exponential frequency rise, with no warning.
    """
    mls = room.mls_signal(12).astype(float)
    with pytest.raises(ValueError, match="'kind' must be one of"):
        room.plot_excitation(mls, FS, kind="msl")


def test_the_noise_below_the_sweep_is_not_enhanced_by_the_division() -> None:
    """The division does not enhance the noise the sweep left uncovered.

    ISO 18233:2006, B.5, asks that the extraneous noise close to the
    boundary of the sweep range not be enhanced, and the noise of a room is
    strongest there. A 15 s sweep from 20 Hz to 20 kHz through a decay of
    T = 0.5 s, with brownian noise 60 dB under the recording. Relative to the
    peak, the tail from 1.5 s to 1.9 s reads -70.6 dB broadband by the plain
    division (``edge_fraction=0``), which let a frequency the sweep left
    empty rise by up to 1 / (2 sqrt(1e-6)), 54 dB over the strongest one;
    -108.2 dB by the default division and -123.4 dB by the Farina filter.
    From 88 Hz to 11.3 kHz the three read -127.0, -126.8 and -126.7 dB.
    """
    sweep = room.sweep_signal(FS, 20.0, 20000.0, 15.0)
    rng = np.random.default_rng(0)
    decay = rng.standard_normal(FS) * 1000.0 ** (-np.arange(FS) / FS / 0.5)
    n = sweep.size + 2 * FS
    clean = np.zeros(n)
    played = signal.fftconvolve(sweep, decay)
    clean[: played.size] = played
    frequencies = np.maximum(np.fft.rfftfreq(n, 1.0 / FS), 1.0)
    noise = np.fft.irfft(np.fft.rfft(rng.standard_normal(n)) / frequencies, n)
    noise *= 1e-3 * np.std(clean) / np.std(noise)
    recorded = clean + noise

    band = signal.butter(4, [88.0, 11300.0], "bandpass", fs=FS, output="sos")

    def tails(ir: np.ndarray) -> tuple[float, float]:
        peak = np.max(np.abs(ir))
        stretch = slice(3 * FS // 2, 19 * FS // 10)
        broadband, banded = ir[stretch], signal.sosfiltfilt(band, ir)[stretch]
        return (
            20.0 * float(np.log10(np.std(broadband) / peak)),
            20.0 * float(np.log10(np.std(banded) / peak)),
        )

    plain = tails(
        np.asarray(room.impulse_response(recorded, sweep, FS, edge_fraction=0.0))
    )
    spectral = tails(np.asarray(room.impulse_response(recorded, sweep, FS)))
    farina = tails(
        np.asarray(
            room.impulse_response(
                recorded, sweep, FS, method="farina", f_range=(20.0, 20000.0)
            )
        )
    )
    assert spectral[0] < plain[0] - 30.0
    assert spectral[0] < farina[0] + 20.0
    assert plain[1] == pytest.approx(farina[1], abs=0.5)
    assert spectral[1] == pytest.approx(farina[1], abs=0.5)


# --------------------------------------------------------------------------
# The division outside the reference's range (ISO 18233:2006, B.5)
# --------------------------------------------------------------------------
_THIRD = 10.0**0.1


def _loopback(reference: np.ndarray, **options: float) -> np.ndarray:
    """The whole division of a reference followed by 1 s of silence by itself."""
    recorded = np.concatenate([reference, np.zeros(FS)])
    return np.asarray(
        room.impulse_response(recorded, reference, FS, return_full=True, **options)
    )


def _band_levels(response: np.ndarray, bands: list[tuple[float, float]]) -> np.ndarray:
    """Level in dB of the energy of ``response`` in each band ``(low, high)``."""
    energy = np.abs(np.fft.rfft(response)) ** 2
    frequencies = np.fft.rfftfreq(response.size, 1.0 / FS)
    return np.array(
        [
            10.0 * np.log10(energy[(frequencies >= low) & (frequencies < high)].sum())
            for low, high in bands
        ]
    )


def _thirds(centres: np.ndarray) -> list[tuple[float, float]]:
    return [(fc / _THIRD**0.5, fc * _THIRD**0.5) for fc in centres]


def _room(t60: float, seed: int, *, length: float = 3.0) -> np.ndarray:
    """A direct sound 10 times a decaying noise, 50 ms into the record."""
    n = int(length * t60 * FS)
    system = np.random.default_rng(seed).standard_normal(n)
    system *= 10.0 ** (-3.0 * np.arange(n) / FS / t60)
    system[0] = 10.0
    return np.concatenate([np.zeros(int(0.05 * FS)), system])


def _played(sweep: np.ndarray, system: np.ndarray, size: int) -> np.ndarray:
    """``sweep`` through ``system``, the first ``size`` samples."""
    out = signal.fftconvolve(sweep, system)[:size]
    return np.concatenate([out, np.zeros(max(size - out.size, 0))])


def _noise(size: int, colour: str, seed: int) -> np.ndarray:
    """Unit-rms noise, white, pink or falling as 1 / f^2 in power."""
    noise = np.random.default_rng(seed).standard_normal(size)
    if colour != "white":
        spectrum = np.fft.rfft(noise)
        frequencies = np.fft.rfftfreq(size, 1.0 / FS)
        frequencies[0] = frequencies[1]
        spectrum /= np.sqrt(frequencies) if colour == "pink" else frequencies
        noise = np.fft.irfft(spectrum, size)
    return noise / np.std(noise)


def _broadband_times(
    response: np.ndarray,
) -> tuple[room.RoomAcousticsResult, list[str]]:
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        result = room.room_parameters(response, FS, limits=None)
    return result, [str(warning.message) for warning in caught]


def _pink(size: int, seed: int) -> np.ndarray:
    noise = np.random.default_rng(seed).standard_normal(size)
    frequencies = np.fft.rfftfreq(size, 1.0 / FS)
    frequencies[0] = frequencies[1]
    return np.fft.irfft(np.fft.rfft(noise) / np.sqrt(frequencies), size)


@pytest.mark.parametrize(
    "name", ["white", "two-level", "pink", "mls", "linear to nyquist"]
)
def test_references_with_no_edge_are_divided_as_before(name: str) -> None:
    """A reference with no fall at its ends is divided as by the plain division.

    White noise, a two-level noise, pink noise and a linear chirp from 0 Hz
    to the Nyquist frequency with no fade have no edge: the default response
    is the plain one, bit for bit. An MLS plays no 0 Hz, which is its edge:
    that one bin changes, 100 dB or more under the peak. A noise draw that
    holds next to nothing at 0 Hz would change that bin too (6 of 600 draws
    did), which is why the seeds are fixed.
    """
    rng = np.random.default_rng(5)
    reference = {
        "white": lambda: rng.standard_normal(6 * FS),
        "two-level": lambda: np.sign(rng.standard_normal(6 * FS)),
        "pink": lambda: _pink(6 * FS, 11),
        "mls": lambda: np.asarray(room.mls_signal(18), dtype=float),
        "linear to nyquist": lambda: signal.chirp(
            np.arange(6 * FS) / FS, 0.0, 6.0, FS / 2
        ),
    }[name]()
    default = _loopback(reference)
    plain = _loopback(reference, edge_fraction=0.0)
    if name == "mls":
        assert np.max(np.abs(default - plain)) < 1e-5 * np.max(np.abs(plain))
        assert np.allclose(
            np.fft.rfft(default)[1:], np.fft.rfft(plain)[1:], rtol=1e-9, atol=1e-9
        )
    else:
        assert np.array_equal(default, plain)


def test_the_default_sweep_keeps_what_it_plays() -> None:
    """A 6 s sweep of sweep_signal from 20 Hz to 20 kHz keeps its range.

    From 20 Hz to 18.5 kHz the transfer function is the plain division's,
    and no one-third octave from 25 Hz to 16 kHz moves by 0.01 dB. Outside,
    the fades come back weighted by the sweep's own spectrum: 0.12 dB down
    at 16.9 Hz and 23.1 dB at 10 Hz; 0.10 dB at 18 869 Hz, 2.99 dB at
    19 050 Hz and 20.4 dB at 19.5 kHz. The loopback peak is 0.7988, for
    0.8256 by the plain division.
    """
    reference = room.sweep_signal(FS, 20.0, 20000.0, 6.0)
    default = _loopback(reference)
    plain = _loopback(reference, edge_fraction=0.0)
    frequencies = np.fft.rfftfreq(default.size, 1.0 / FS)
    kept = (frequencies >= 20.0) & (frequencies <= 18500.0)
    assert np.allclose(
        np.fft.rfft(default)[kept], np.fft.rfft(plain)[kept], rtol=1e-9, atol=0.0
    )
    thirds = _thirds(1000.0 * _THIRD ** np.arange(-16, 13))
    moved = _band_levels(default, thirds) - _band_levels(plain, thirds)
    assert np.max(np.abs(moved)) < 0.01
    spectrum_default, spectrum_plain = np.fft.rfft(default), np.fft.rfft(plain)

    def at(frequency: float) -> float:
        k = int(np.argmin(np.abs(frequencies - frequency)))
        return 20.0 * float(
            np.log10(np.abs(spectrum_default[k]) / np.abs(spectrum_plain[k]))
        )

    assert abs(at(20.0)) < 0.1
    assert abs(at(18500.0)) < 0.1
    assert at(10.0) < -3.0
    assert at(19500.0) < -3.0
    assert default[0] == pytest.approx(0.7988, abs=5e-4)
    assert plain[0] == pytest.approx(0.8256, abs=5e-4)


@pytest.mark.parametrize(
    ("f1", "f2", "slope", "duration"),
    [
        (89.1, 5623.0, 3.0, 3.0),
        (89.1, 5623.0, -9.0, 3.0),
        (44.67, 11220.0, 6.0, 3.0),
        (44.67, 11220.0, -6.0, 3.0),
        (89.1, 5623.0, 3.0, 1.0),
    ],
)
def test_an_emphasis_slope_is_not_an_edge(
    f1: float, f2: float, slope: float, duration: float
) -> None:
    """A sweep with emphasis keeps every band it covers.

    ISO 18233:2006, 6.2.2.1, asks a sweep for sound insulation to rise
    with frequency, as the sound reduction index does. Its spectrum then
    falls slowly towards one end, and that is not an edge: every one-third
    octave that lies whole inside [f1, f2] reads within 0.2 dB of the plain
    division (worst measured: -0.015, -0.052, -0.170, -0.001 and -0.110 dB).
    An edge set at a share of the sweep's whole energy read these bands up
    to 3 dB low.
    """
    target = np.array([f1, f2])
    reference = np.asarray(
        room.shaped_sweep_signal(
            FS, f1, f2, duration, target=(target, slope * np.log2(target / f1))
        )
    )
    default = _loopback(reference)
    plain = _loopback(reference, edge_fraction=0.0)
    covered = [
        (low, high)
        for low, high in _thirds(1000.0 * _THIRD ** np.arange(-20, 14))
        if low >= f1 * 0.999 and high <= f2 * 1.001
    ]
    moved = _band_levels(default, covered) - _band_levels(plain, covered)
    assert np.max(np.abs(moved)) < 0.2


def test_a_room_measured_with_an_emphasis_sweep_reads_as_before() -> None:
    """A room take with a sweep rising with frequency reads as by the plain division.

    T = 1 s, white noise 60 dB under, the sweep rising 3 dB per octave
    from 89.1 Hz to 5623 Hz in 3 s, the emphasis ISO 18233:2006, 6.2.2.1,
    asks for sound insulation. The 125 Hz octave reads 0.08 dB under
    the true room's level, for 0.02 dB by the plain division, and its T30
    1.055 s for 1.054 s.
    """
    system = _room(1.0, 11)
    target = np.array([89.1, 5623.0])
    reference = np.asarray(
        room.shaped_sweep_signal(
            FS, 89.1, 5623.0, 3.0, target=(target, 3.0 * np.log2(target / 89.1))
        )
    )
    recorded = _played(reference, system, reference.size + system.size + FS)
    recorded += 1e-3 * np.std(recorded) * _noise(recorded.size, "white", 5)
    cut = recorded.size - reference.size + 1
    octave = signal.butter(
        4, [125.89 / 10.0**0.15, 125.89 * 10.0**0.15], "bandpass", fs=FS, output="sos"
    )

    def level(response: np.ndarray) -> float:
        return 10.0 * float(np.log10(np.sum(signal.sosfilt(octave, response) ** 2)))

    default = np.asarray(room.impulse_response(recorded, reference, FS))[:cut]
    plain = np.asarray(
        room.impulse_response(recorded, reference, FS, edge_fraction=0.0)
    )[:cut]
    assert level(default) == pytest.approx(level(plain), abs=0.2)
    assert level(default) == pytest.approx(level(system), abs=0.2)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        read = room.room_parameters(default, FS, limits=(125.0, 250.0))
        true = room.room_parameters(system, FS, limits=(125.0, 250.0))
    assert all(issubclass(w.category, room.RoomAcousticsWarning) for w in caught)
    assert bool(read.t30_valid[0])
    assert read.t30[0] == pytest.approx(true.t30[0], rel=0.005)


# The takes the plain division read wrong: T, sweep, silence after it in
# units of T, colour and level of the noise under the sweep's rms, seed.
_WRONG_TAKES = [
    (1.0, 6.0, 1.6, "brown", 20, 1105),
    (1.0, 6.0, 1.6, "pink", 30, 1106),
    (1.0, 6.0, 1.6, "brown", 30, 1107),
    (2.5, 6.0, 1.0, "pink", 30, 1126),
    (2.5, 15.0, 1.0, "pink", 30, 1138),
]


def _take(
    t60: float, seconds: float, silence: float, colour: str, under: float, seed: int
) -> tuple[np.ndarray, np.ndarray, int]:
    """A sweep from 20 Hz to 20 kHz through a room, with noise, and its cut."""
    system = _room(t60, 1, length=4.0)
    sweep = room.sweep_signal(FS, 20.0, 20000.0, seconds)
    size = sweep.size + int(silence * t60 * FS)
    clean = _played(sweep, system, size)
    rms = np.sqrt(np.mean(clean[: sweep.size] ** 2))
    recorded = clean + _noise(size, colour, seed) * rms * 10.0 ** (-under / 20.0)
    return recorded, sweep, size - sweep.size + 1


@pytest.mark.parametrize(
    ("t60", "seconds", "silence", "colour", "under", "seed"), _WRONG_TAKES
)
def test_noise_outside_the_sweep_no_longer_reads_as_a_decay(
    t60: float, seconds: float, silence: float, colour: str, under: float, seed: int
) -> None:
    """Five takes whose broadband decay the plain division read wrong.

    A 6 s or 15 s sweep from 20 Hz through a room, with pink noise or noise
    falling as 1 / f^2 in power under it, read up to where the response is
    linear (the last ``len(recorded) - len(sweep) + 1`` samples). By the plain
    division their broadband T20 / T30 were 1.404 / not read; nothing and a
    false 'sounds again' at 0.854 s; 1.076 / 2.856; 3.145 / not read; and
    nothing. The default division reads 1.003 / 1.000, 1.002 / 0.998,
    1.002 / 0.999, 2.513 / 2.500 and 2.513 / 2.500, valid, with no advisory,
    within 0.5 % of the Farina filter, for 0.997 / 0.998 and 2.514 / 2.509
    noise-free.
    """
    recorded, sweep, cut = _take(t60, seconds, silence, colour, under, seed)
    noise_free, _ = _broadband_times(_room(t60, 1, length=4.0))
    read, advisories = _broadband_times(
        np.asarray(room.impulse_response(recorded, sweep, FS))[:cut]
    )
    farina, _ = _broadband_times(
        np.asarray(
            room.impulse_response(
                recorded, sweep, FS, method="farina", f_range=(20.0, 20000.0)
            )
        )[:cut]
    )
    assert advisories == []
    for name in ("t20", "t30"):
        assert bool(getattr(read, f"{name}_valid")[0])
        value = float(getattr(read, name)[0])
        assert value == pytest.approx(float(getattr(noise_free, name)[0]), rel=0.01)
        assert value == pytest.approx(float(getattr(farina, name)[0]), rel=0.005)


@pytest.mark.parametrize(
    ("t60", "seconds", "silence", "colour", "under", "seed", "band"),
    [
        (1.0, 15.0, 1.6, "pink", 30, 1118, 0),
        (2.5, 6.0, 3.0, "white", 20, 1066, 1),
    ],
)
def test_a_t30_read_from_the_whole_output_goes_with_the_enhanced_noise(
    t60: float,
    seconds: float,
    silence: float,
    colour: str,
    under: float,
    seed: int,
    band: int,
) -> None:
    """Declared loss: two T30 the plain division gives on the whole output.

    Past its last ``len(recorded) - len(sweep) + 1`` samples the output is no
    longer linear in the recording: its noise falls away there, and a cleaner
    division shows more of that fall. The 125 Hz octave of a 15 s sweep with
    pink noise 30 dB under reads T30 1.012 s by the plain division, whose
    noise hides the end of the output, and 'sounds again' at 11.208 s by the
    default one; the 250 Hz octave of a 6 s sweep with white noise 20 dB under
    reads 2.484 s and nothing valid. Read up to where the response is linear,
    both are read by the default division, 1.012 s and 2.470 s, for 1.006 s
    and 2.454 s noise-free.
    """
    recorded, sweep, cut = _take(t60, seconds, silence, colour, under, seed)

    def t30(response: np.ndarray) -> tuple[float, bool]:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            result = room.room_parameters(response, FS, limits=(125.0, 250.0))
        assert all(
            issubclass(warning.category, room.RoomAcousticsWarning)
            for warning in caught
        )
        return float(result.t30[band]), bool(result.t30_valid[band])

    noise_free, _ = t30(_room(t60, 1, length=4.0))
    default = np.asarray(room.impulse_response(recorded, sweep, FS))
    plain = np.asarray(room.impulse_response(recorded, sweep, FS, edge_fraction=0.0))
    assert t30(plain) == (pytest.approx(noise_free, rel=0.015), True)
    assert not t30(default)[1]
    assert t30(default[:cut]) == (pytest.approx(noise_free, rel=0.01), True)


@pytest.mark.parametrize("seconds", [2.0, 3.0, 4.0])
@pytest.mark.parametrize(
    ("colour", "under", "draw"), [("brown", 20, 0), ("brown", 30, 1), ("pink", 30, 2)]
)
def test_sweeps_of_a_few_seconds_read_their_decay(
    seconds: float, colour: str, under: float, draw: int
) -> None:
    """Sweeps of 2, 3 and 4 s fall away below their start, so it is an edge.

    T = 1 s, silence 1.6 T. The default division reads every broadband T20
    valid within 1 % and every T30 within 2 % of the noise-free 0.997 /
    0.998 (T20 1.001 to 1.004, T30 0.997 to 1.014), where the plain division
    read a T20 of 2.021 s flagged valid (3 s, 1 / f^2 noise 20 dB under) and
    nothing (2 s, the same noise).
    """
    seed = 1500 + 3 * int(seconds - 2.0) + draw
    recorded, sweep, cut = _take(1.0, seconds, 1.6, colour, under, seed)
    noise_free, _ = _broadband_times(_room(1.0, 1, length=4.0))
    read, _ = _broadband_times(
        np.asarray(room.impulse_response(recorded, sweep, FS))[:cut]
    )
    assert bool(read.t20_valid[0])
    assert read.t20[0] == pytest.approx(noise_free.t20[0], rel=0.01)
    assert read.t30[0] == pytest.approx(noise_free.t30[0], rel=0.02)


def test_the_low_bands_no_longer_depend_on_where_the_record_ends() -> None:
    """The truncation level of the low octaves holds wherever the array ends.

    T = 1 s, a 15 s sweep, 1 s of silence after it and white noise 20 dB
    under, the response ended at 6, 7, ... 11 s. Divided plainly, the noise
    the sweep left uncovered sets the 63 Hz octave's truncation level
    anywhere from -31 dB to -62 dB by where the array ends; by default it
    reads -63 dB at every end.
    """
    sweep = room.sweep_signal(FS, 20.0, 20000.0, 15.0)
    system = _room(1.0, 2, length=4.0)
    size = sweep.size + FS
    clean = _played(sweep, system, size)
    rms = np.sqrt(np.mean(clean[: sweep.size] ** 2))
    recorded = clean + 0.1 * rms * np.random.default_rng(102).standard_normal(size)

    def spread(edge_fraction: float) -> np.ndarray:
        response = np.asarray(
            room.impulse_response(recorded, sweep, FS, edge_fraction=edge_fraction)
        )
        levels = []
        for stop in range(6, 12):
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                result = room.room_parameters(
                    response[: stop * FS], FS, limits=(63.0, 125.0)
                )
            assert all(
                issubclass(w.category, room.RoomAcousticsWarning) for w in caught
            )
            levels.append(np.asarray(result.truncation_level))
        return np.ptp(np.array(levels), axis=0)

    assert np.all(spread(0.05) < 6.0)
    assert spread(0.0)[0] > 20.0


def _faded_linear_sweep(fade: float) -> np.ndarray:
    """A linear sweep from 20 Hz to 20 kHz in 6 s, raised-cosine faded at both ends."""
    t = np.arange(6 * FS) / FS
    window = np.ones(t.size)
    n_fade = int(fade * t.size)
    taper = np.hanning(2 * n_fade)
    window[:n_fade] = taper[:n_fade]
    window[-n_fade:] = taper[n_fade:]
    return signal.chirp(t, 20.0, 6.0, 20000.0) * window


def test_a_band_inside_a_fade_reads_low() -> None:
    """Declared limit: a band inside the reference's fade lies outside its range.

    ISO 18233:2006, B.5, names the case: the division does not enhance what
    lies close to the boundary of the sweep range, so what the fade holds
    comes back weighted by the sweep's own spectrum. A linear sweep from
    20 Hz to 20 kHz in 6 s with a fade of 1 % at each end spends its first
    200 Hz fading in: through a room of T = 1 s with no noise, the 63 Hz
    octave reads 14.1 dB under the plain division and the 125 Hz octave
    0.7 dB (the 63 Hz T30 1.133 s for 1.075 s); with a fade of 0.2 % nothing
    moves. The way out is a sweep that plays the bands read at full level
    (B.3.1), or ``edge_fraction=0``.
    """
    from phonometry.filters import OctaveFilterBank

    system = _room(1.0, 1, length=4.0)
    bank = OctaveFilterBank(FS, 1, limits=(63.0, 125.0))

    def moved(fade: float) -> np.ndarray:
        reference = _faded_linear_sweep(fade)
        size = reference.size + 2 * FS
        recorded = _played(reference, system, size)
        levels = []
        for edge_fraction in (0.05, 0.0):
            response = room.impulse_response(
                recorded, reference, FS, edge_fraction=edge_fraction
            )
            cut = np.asarray(response)[: size - reference.size + 1]
            levels.append(np.asarray(bank.filter(cut).levels))
        return levels[0] - levels[1]

    assert moved(0.01)[0] < -10.0
    assert np.all(np.abs(moved(0.002)) < 0.01)


def test_a_sweep_that_ends_on_the_edge_of_its_highest_band_reads_it_low() -> None:
    """Declared limit: the fade of a sweep that ends on a band's edge lies in it.

    ISO 18233:2006, B.3.1, lets a sweep end on the upper edge of the
    highest band read. Its fade then lies inside that band and outside the
    sweep's range: an exponential sweep from 44.67 Hz to 5623 Hz in 6 s,
    with the default fade, reads the 5 kHz one-third octave 0.76 dB low (its
    energy in the loopback, against the plain division) and the 50 Hz one
    as before. With one twelfth of an octave of margin at each end, both
    read as by the plain division.
    """
    low, high = 50.119 / _THIRD**0.5, 5011.9 * _THIRD**0.5
    bands = _thirds(np.array([50.119, 5011.9]))

    def moved(margin: float) -> np.ndarray:
        reference = room.sweep_signal(FS, low / margin, high * margin, 6.0)
        default = _loopback(reference)
        plain = _loopback(reference, edge_fraction=0.0)
        return _band_levels(default, bands) - _band_levels(plain, bands)

    exact = moved(1.0)
    assert -1.0 < exact[1] < -0.3
    assert abs(exact[0]) < 0.01
    assert np.all(np.abs(moved(2.0 ** (1.0 / 12.0))) < 0.01)


@pytest.mark.parametrize("value", [-1e-3, 1.0, float("nan")])
def test_edge_fraction_outside_its_range_is_refused(value: float) -> None:
    sweep = room.sweep_signal(FS, 20.0, 20000.0, 0.2)
    with pytest.raises(
        ValueError, match=r"'edge_fraction' must be in the range \[0, 1\)\."
    ):
        room.impulse_response(sweep, sweep, FS, edge_fraction=value)


def test_edge_fraction_must_be_one_number() -> None:
    sweep = room.sweep_signal(FS, 20.0, 20000.0, 0.2)
    with pytest.raises(TypeError, match="'edge_fraction' must be one number"):
        room.impulse_response(sweep, sweep, FS, edge_fraction=[0.05])  # type: ignore[call-overload]


def _offset_take(
    reference: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, int]:
    """A room of T = 1 s heard through ``reference``, with and without an offset.

    The response is 2.5 s long, the noise 100 dB under the recording, and the
    offset 1 % of the recording's peak.
    """
    rng = np.random.default_rng(1)
    n = int(2.5 * FS)
    t = np.arange(n) / FS
    system = rng.standard_normal(n) * 10.0 ** (-3.0 * t / 1.0)
    system[0] = 30.0
    system /= np.max(np.abs(system))
    clean = signal.fftconvolve(reference, system)[: reference.size + n]
    clean += 1e-5 * np.std(clean) * rng.standard_normal(clean.size)
    return clean, clean + 0.01 * np.max(np.abs(clean)), n


def _octave_ranges(
    response: np.ndarray, limits: tuple[float, float] = (63.0, 8000.0)
) -> room.RoomAcousticsResult:
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        result = room.room_parameters(response, FS, limits=limits)
    assert all(issubclass(w.category, room.RoomAcousticsWarning) for w in caught)
    return result


@pytest.mark.parametrize("method", ["spectral", "farina"])
def test_an_offset_in_the_recording_is_taken_off_with_remove_dc(method: str) -> None:
    """An offset deconvolves into a low-frequency artefact, and remove_dc takes it off.

    A 5 s sweep from 20 Hz to 20 kHz, a room of T = 1 s, an offset of 1 % of
    the recording's peak. The offset does not deconvolve into an offset but
    into the offset through the inverse filter (Novak et al. 2015, A.2.3):
    by the default division the 63 Hz octave keeps 91 dB of range, for 128 dB
    with no offset (57 dB and no T30 by the plain division). With
    ``remove_dc=True`` every octave from 63 Hz to 8 kHz reads its offset-free
    range, or more, by either method.
    """
    sweep = room.sweep_signal(FS, 20.0, 20000.0, 5.0)
    clean, offset, n = _offset_take(sweep)
    options: dict[str, Any] = (
        {"method": "farina", "f_range": (20.0, 20000.0)} if method == "farina" else {}
    )

    def ranges(recorded: np.ndarray, **more: Any) -> np.ndarray:
        response = room.impulse_response(recorded, sweep, FS, **options, **more)
        return np.asarray(_octave_ranges(np.asarray(response)[:n]).dynamic_range)

    offset_free = ranges(clean)
    assert np.all(ranges(offset, remove_dc=True) >= offset_free - 1.0)
    if method == "spectral":
        assert ranges(offset)[0] < offset_free[0] - 20.0


def test_an_offset_under_a_noise_reference_is_taken_off_with_remove_dc() -> None:
    """With a noise reference, which plays 0 Hz, the offset takes the low octave.

    The 63 Hz octave keeps 52.7 dB of range with the offset, for 100.7 dB
    with none, and 93.3 dB once ``remove_dc`` has taken the mean off: the
    mean of the recording is also the recording's own, the offset and what
    the system passes at 0 Hz together.
    """
    reference = 0.3 * np.random.default_rng(5).standard_normal(5 * FS)
    clean, offset, n = _offset_take(reference)

    def low_range(recorded: np.ndarray, *, remove_dc: bool = False) -> float:
        response = room.impulse_response(recorded, reference, FS, remove_dc=remove_dc)
        return float(
            _octave_ranges(np.asarray(response)[:n], (63.0, 125.0)).dynamic_range[0]
        )

    offset_free = low_range(clean)
    kept = low_range(offset)
    removed = low_range(offset, remove_dc=True)
    assert kept < offset_free - 20.0
    assert removed > kept + 30.0
    assert removed == pytest.approx(offset_free, abs=10.0)


def test_remove_dc_is_off_by_default() -> None:
    """Taking the mean off a take with no offset changes it, so it is not the default.

    A loopback of a 0.2 s sweep from 20 Hz: the mean of the recording is
    also what the system passes at 0 Hz, and taking it off moves the
    response by 76.4 dB under its peak.
    """
    sweep = room.sweep_signal(FS, 20.0, 20000.0, 0.2)
    default = np.asarray(room.impulse_response(sweep, sweep, FS))
    kept = np.asarray(room.impulse_response(sweep, sweep, FS, remove_dc=False))
    removed = np.asarray(room.impulse_response(sweep, sweep, FS, remove_dc=True))
    assert np.array_equal(default, kept)
    moved = 20.0 * np.log10(np.max(np.abs(removed - kept)) / np.max(np.abs(kept)))
    assert -90.0 < moved < -60.0
