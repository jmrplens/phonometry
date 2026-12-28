#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Electroacoustics: distortion & frequency response (IEC 60268-3 / Bendat).

Transducer and amplifier metrics measured on synthesized signals whose
distortion is known by construction: total harmonic distortion and its
variants, intermodulation distortion (IEC 60268-3 and the difference-frequency
method), the IEC 60268-4/-5 microphone and loudspeaker quantities, the
ITU-R BS.468-4 weighted noise measurement and the AES17 conventions.

The oracle for a distortion figure is the polynomial that produced it: a
signal built as ``x + a2 x^2 + a3 x^3`` has harmonic amplitudes given in closed
form, so the expected value is arithmetic rather than a published number.
"""

from __future__ import annotations

import math

import numpy as np
import reference_data as ref
from scipy import signal as sg

import phonometry as ph

from ..registry import Basis, Outcome, bounded, exact, fft_rounding, numeric, register

_ELECTRO = "Electroacoustics: distortion & frequency response"


def _electro_fs() -> int:
    return 48000


def _electro_tone(t: np.ndarray, freq: float, amp: float) -> np.ndarray:
    """A single sine of amplitude ``amp`` at ``freq`` over the time base ``t``.

    The phase is reduced to within a turn before the sine is taken: for the
    integer frequencies and the sample times ``n / fs`` of every row, ``f n``
    modulo ``fs`` is an exact integer, so the argument of the sine stays below
    2 pi and rounds as such. ``2 pi f t`` itself reaches 1e5 rad over a
    second, where its rounding, 1e-11 rad, would put a phase error into the
    tone far above the rounding of the transform the rows judge.
    """
    fs = _electro_fs()
    samples = np.rint(np.asarray(t) * fs)
    tone: np.ndarray = amp * np.sin(2.0 * np.pi * (np.mod(freq * samples, fs) / fs))
    return tone


def _bin_rounding(record: np.ndarray, *groups: tuple[float, ...]) -> float:
    """The FFT's rounding carried to a ratio of tone amplitudes read off bins.

    A tone of amplitude ``a`` on an exact bin of an N-point record has
    ``|y_k| = a N/2``, and ``||y|| = sqrt(N) ||x||`` (Parseval), so its bin
    carries :func:`~conformance.registry.fft_rounding` times
    ``2 ||x|| / (a sqrt(N))`` of itself, the synthesis of the record counted
    as one more stage. A sum or a root sum of squares of amplitudes is good to
    the worst share of its terms, and a ratio to the sum of the two.

    :param record: The record the library transforms.
    :param groups: The amplitudes of each sum the quantity is a ratio of.
    :return: The bound, a fraction of the quantity.
    """
    n = record.size
    share = (
        fft_rounding(n, stages=1) * 2.0 * float(np.linalg.norm(record)) / math.sqrt(n)
    )
    return sum(share / min(group) for group in groups)


def _electro_harmonic_signal() -> np.ndarray:
    fs = _electro_fs()
    t = np.arange(fs) / fs  # 1 s, tones on integer bins
    a1, a2, a3, a4 = ref.DISTORTION_HARMONICS
    sig = (
        _electro_tone(t, 1000.0, a1)
        + _electro_tone(t, 2000.0, a2)
        + _electro_tone(t, 3000.0, a3)
        + _electro_tone(t, 4000.0, a4)
    )
    return np.asarray(sig, dtype=np.float64)


@register(
    _ELECTRO,
    "IEC 60268-3:2013 (14.12.3.2)",
    "THD (rel. total RMS, the R convention the clause defines)",
    basis=Basis.CLOSED_FORM,
)
def _chk_thd_r() -> Outcome:
    value = ph.electroacoustics.thd(
        _electro_harmonic_signal(), _electro_fs(), 1000.0, kind="R"
    )
    return exact(ref.DISTORTION_THD_R, value, places=6)


@register(
    _ELECTRO,
    "Closed-form harmonic synthesis (THD_F convention)",
    "THD (rel. fundamental, the widespread datasheet convention)",
    basis=Basis.CLOSED_FORM,
)
def _chk_thd_f() -> Outcome:
    value = ph.electroacoustics.thd(
        _electro_harmonic_signal(), _electro_fs(), 1000.0, kind="F"
    )
    return exact(ref.DISTORTION_THD_F, value, places=6)


def _loudspeaker_flat_response() -> tuple[np.ndarray, np.ndarray]:
    """Flat 90 dB on-axis response with ramps crossing 80 dB at 50/18000 Hz."""
    f = np.geomspace(20.0, 20000.0, 400)
    spl = np.full_like(f, 90.0)
    below = f < 80.0
    spl[below] = 90.0 - 10.0 * (np.log2(80.0 / f[below]) / np.log2(80.0 / 50.0))
    above = f > 15000.0
    spl[above] = 90.0 - 10.0 * (
        np.log2(f[above] / 15000.0) / np.log2(18000.0 / 15000.0)
    )
    return f, spl


@register(
    _ELECTRO,
    "IEC 60268-5:2003 (20.3/20.4)",
    "Characteristic sensitivity level, 1 W into 8 ohm at 1 m (flat 90 dB)",
    basis=Basis.CLOSED_FORM,
)
def _chk_loudspeaker_sensitivity() -> Outcome:
    f, spl = _loudspeaker_flat_response()
    result = ph.electroacoustics.loudspeaker_characteristics(
        frequencies=f,
        spl=spl,
        rated_impedance_ohm=8.0,
        sensitivity_band=(200.0, 4000.0),
    )
    # A flat 90 dB response driven at sqrt(8) V (1 W) at 1 m has a
    # characteristic sensitivity level of 90 dB exactly (the corrections vanish).
    return exact(90.0, result.sensitivity_level, unit="dB", places=6)


@register(
    _ELECTRO,
    "IEC 60268-5:2003 (21.2)",
    "Effective frequency range = -10 dB crossings (50 Hz / 18 kHz)",
    basis=Basis.CLOSED_FORM,
)
def _chk_loudspeaker_effective_range() -> Outcome:
    f, spl = _loudspeaker_flat_response()
    result = ph.electroacoustics.loudspeaker_characteristics(
        frequencies=f,
        spl=spl,
        rated_impedance_ohm=8.0,
        sensitivity_band=(200.0, 4000.0),
    )
    lo, hi = result.effective_range
    worst = max(abs(lo / 50.0 - 1.0), abs(hi / 18000.0 - 1.0))
    return exact(
        0.0,
        worst,
        scale=1.0,
        places=15,
        expected_label="50 Hz / 18000 Hz, max rel dev",
        computed_label=f"{lo:.6f} Hz / {hi:.6f} Hz",
    )


@register(
    _ELECTRO,
    "IEC 60268-3:2013 (14.12.5)",
    "2nd-order harmonic distortion d2 (rel. total)",
    basis=Basis.CLOSED_FORM,
)
def _chk_harmonic_d2() -> Outcome:
    value = ph.electroacoustics.harmonic_distortion(
        _electro_harmonic_signal(), _electro_fs(), fundamental=1000.0, order=2
    )
    return exact(ref.DISTORTION_D2, value, places=6)


def _microphone_flat_response() -> tuple[np.ndarray, np.ndarray]:
    """Flat 0 dB relative response with ramps crossing -3 dB at 40/18000 Hz."""
    f = np.geomspace(20.0, 20000.0, 400)
    rel = np.zeros_like(f)
    below = f < 63.0
    rel[below] = -3.0 * (np.log2(63.0 / f[below]) / np.log2(63.0 / 40.0))
    above = f > 15000.0
    rel[above] = -3.0 * (np.log2(f[above] / 15000.0) / np.log2(18000.0 / 15000.0))
    return f, rel


@register(
    _ELECTRO,
    "IEC 60268-4:2014 (11.1/11.3)",
    "Microphone sensitivity level, 12.5 mV/Pa -> 20 lg 0.0125 dB re 1 V/Pa",
    basis=Basis.CLOSED_FORM,
)
def _chk_microphone_sensitivity_level() -> Outcome:
    f, rel = _microphone_flat_response()
    result = ph.electroacoustics.microphone_characteristics(
        frequencies=f, response_db=rel, sensitivity_mv_per_pa=12.5, tolerance_db=3.0
    )
    # 12.5 mV/Pa is 20 lg 0.0125 = -38.0618 dB re 1 V/Pa.
    return exact(
        20.0 * math.log10(0.0125), result.sensitivity_level, unit="dB", places=6
    )


@register(
    _ELECTRO,
    "IEC 60268-4:2014 (12.2)",
    "Effective frequency range = +/-3 dB tolerance crossings (40 Hz / 18 kHz)",
    basis=Basis.CLOSED_FORM,
)
def _chk_microphone_effective_range() -> Outcome:
    f, rel = _microphone_flat_response()
    result = ph.electroacoustics.microphone_characteristics(
        frequencies=f, response_db=rel, sensitivity_mv_per_pa=12.5, tolerance_db=3.0
    )
    lo, hi = result.effective_range
    worst = max(abs(lo / 40.0 - 1.0), abs(hi / 18000.0 - 1.0))
    return exact(
        0.0,
        worst,
        scale=1.0,
        places=15,
        expected_label="40 Hz / 18000 Hz, max rel dev",
        computed_label=f"{lo:.6f} Hz / {hi:.6f} Hz",
    )


@register(
    _ELECTRO,
    "IEC 60268-4:2014 (13.2.2)",
    "Directivity index of the ideal cardioid, 10 lg 3 dB (11.2.2 a integral)",
    basis=Basis.CLOSED_FORM,
    bound="the trapezoid rule on a 0.1 degree grid, (b - a) h^2 max|f''|/12",
    bound_es="la regla del trapecio en una malla de 0.1 grados, (b - a) h^2 max|f''|/12",
)
def _chk_microphone_cardioid_di() -> Outcome:
    f, rel = _microphone_flat_response()
    angles = np.linspace(0.0, 179.9, 1800)
    pattern = 20.0 * np.log10((1.0 + np.cos(np.radians(angles))) / 2.0)
    result = ph.electroacoustics.microphone_characteristics(
        frequencies=f,
        response_db=rel,
        sensitivity_mv_per_pa=12.5,
        tolerance_db=3.0,
        directivity=ph.electroacoustics.MicrophoneDirectivity(polar=(angles, pattern)),
    )
    di = result.directivity_index
    if di is None:
        return Outcome(
            expected="4.771213 dB", computed="None", delta="n/a", passed=False
        )
    # Closed form: D = 10 lg 3 = 4.771213 dB.
    # The library integrates on a 0.1 degree grid by the trapezoid rule, whose
    # error bound (b - a) h^2 max|f''|/12 is 8.7e-6 dB here.
    return bounded(10.0 * math.log10(3.0), di, bound=8.7e-6, unit="dB", places=8)


@register(
    _ELECTRO,
    "IEC 60268-4:2014 (17.2)",
    "Equivalent noise level, 2.5 uV over 12.5 mV/Pa -> 200 uPa = 20 dB SPL",
    basis=Basis.CLOSED_FORM,
)
def _chk_microphone_equivalent_noise() -> Outcome:
    f, rel = _microphone_flat_response()
    result = ph.electroacoustics.microphone_characteristics(
        frequencies=f,
        response_db=rel,
        sensitivity_mv_per_pa=12.5,
        tolerance_db=3.0,
        noise=ph.electroacoustics.MicrophoneNoise(voltage_v=2.5e-6),
    )
    noise = result.equivalent_noise_level
    if noise is None:
        return Outcome(expected="20 dB SPL", computed="None", delta="n/a", passed=False)
    return exact(20.0, noise, unit="dB SPL", places=6)


def _electro_smpte_signal() -> tuple[np.ndarray, float, float]:
    fs = _electro_fs()
    t = np.arange(fs) / fs
    fl, fh = 250.0, 8000.0
    x = (
        _electro_tone(t, fl, 1.0)
        + _electro_tone(t, fh, 0.25)
        + _electro_tone(t, fh + fl, 0.02)
        + _electro_tone(t, fh - fl, 0.02)
        + _electro_tone(t, fh + 2 * fl, 0.01)
        + _electro_tone(t, fh - 2 * fl, 0.01)
    )
    return x, fl, fh


@register(
    _ELECTRO,
    "IEC 60268-3:2013 (14.12.7.2 g)",
    "Modulation distortion d_m,2 (arithmetic sideband sum over U_2,f2)",
    basis=Basis.CLOSED_FORM,
)
def _chk_modulation_d2() -> Outcome:
    x, fl, fh = _electro_smpte_signal()
    # Sidebands 0.02 + 0.02 over the 0.25 carrier: d_m,2 = 0.16 exactly.
    value = ph.electroacoustics.modulation_distortion(
        x, _electro_fs(), f_low=fl, f_high=fh
    ).d2
    return exact(0.16, value, scale=1.0, places=6)


@register(
    _ELECTRO,
    "IEC 60268-3:2013 (14.12.7.2 h)",
    "Modulation distortion d_m,3 (arithmetic sideband sum over U_2,f2)",
    basis=Basis.CLOSED_FORM,
)
def _chk_modulation_d3() -> Outcome:
    x, fl, fh = _electro_smpte_signal()
    # Sidebands 0.01 + 0.01 over the 0.25 carrier: d_m,3 = 0.08 exactly.
    value = ph.electroacoustics.modulation_distortion(
        x, _electro_fs(), f_low=fl, f_high=fh
    ).d3
    return exact(0.08, value, scale=1.0, places=6)


def _electro_dfd_signal() -> tuple[np.ndarray, float, float]:
    fs = _electro_fs()
    t = np.arange(fs) / fs
    f1, f2 = 13000.0, 14000.0
    x = (
        _electro_tone(t, f1, 0.5)
        + _electro_tone(t, f2, 0.5)
        + _electro_tone(t, f2 - f1, 0.03)
        + _electro_tone(t, 2 * f1 - f2, 0.02)
        + _electro_tone(t, 2 * f2 - f1, 0.02)
    )
    return x, f1, f2


@register(
    _ELECTRO,
    "IEC 60268-3:2013 (14.12.8.1 a)",
    "Difference-frequency distortion d_d,2 (over U_2,ref = 2 U_2,f2)",
    basis=Basis.CLOSED_FORM,
    bound=(
        "the rounding of the FFT, L eta of its norm with L = log2 N stages "
        "(Higham, Thm 24.2), carried to the bins"
    ),
    bound_es=(
        "el redondeo de la FFT, L eta de su norma con L = log2 N etapas "
        "(Higham, teorema 24.2), llevado a los bins"
    ),
)
def _chk_dfd_d2() -> Outcome:
    x, f1, f2 = _electro_dfd_signal()
    # Product 0.03 over the tone-amplitude sum 1.0: d_d,2 = 0.03 exactly.
    value = ph.electroacoustics.difference_frequency_distortion(
        x, _electro_fs(), f1=f1, f2=f2, order=2
    )
    return bounded(
        0.03, value, bound=0.03 * _bin_rounding(x, (0.03,), (0.5, 0.5)), places=6
    )


@register(
    _ELECTRO,
    "IEC 60268-3:2013 (14.12.8.1 b)",
    "Difference-frequency distortion d_d,3 (arithmetic product sum)",
    basis=Basis.CLOSED_FORM,
    bound=(
        "the rounding of the FFT, L eta of its norm with L = log2 N stages "
        "(Higham, Thm 24.2), carried to the bins"
    ),
    bound_es=(
        "el redondeo de la FFT, L eta de su norma con L = log2 N etapas "
        "(Higham, teorema 24.2), llevado a los bins"
    ),
)
def _chk_dfd_d3() -> Outcome:
    x, f1, f2 = _electro_dfd_signal()
    # Products 0.02 + 0.02 over the tone-amplitude sum 1.0: d_d,3 = 0.04.
    value = ph.electroacoustics.difference_frequency_distortion(
        x, _electro_fs(), f1=f1, f2=f2, order=3
    )
    return bounded(
        0.04, value, bound=0.04 * _bin_rounding(x, (0.02, 0.02), (0.5, 0.5)), places=6
    )


@register(
    _ELECTRO,
    "IEC 60268-3:2013 (14.12.10)",
    "Total difference-frequency distortion (8 kHz / 11.95 kHz tones)",
    basis=Basis.CLOSED_FORM,
)
def _chk_tdfd() -> Outcome:
    fs = _electro_fs()
    t = np.arange(fs) / fs
    f1, f2 = 8000.0, 11950.0
    x = (
        _electro_tone(t, f1, 0.5)
        + _electro_tone(t, f2, 0.5)
        + _electro_tone(t, f2 - f1, 0.02)
        + _electro_tone(t, 2 * f1 - f2, 0.03)
    )
    # Only the in-band products at f0 -/+ delta (3950/4050 Hz) enter:
    # d_TDFD = sqrt(0.02^2 + 0.03^2) / (0.5 + 0.5) = sqrt(0.0013).
    value = ph.electroacoustics.total_difference_frequency_distortion(x, fs)
    return exact(math.sqrt(0.0013), value, scale=1.0, places=8)


@register(
    _ELECTRO,
    "ITU-R BS.468-4 Table 1",
    "Weighting network response at the 6.3 kHz peak (14.12.11 network)",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_itu_468_peak() -> Outcome:
    # Table 1 prints +12.2 dB here; the Fig. 1a network the row samples reads
    # +12.2167 dB, so the tolerance is the table's own rounding quantum and
    # not the 1e-9 an interpolated table used to return for its own knot.
    value = float(ph.electroacoustics.weighting_bs468([6300.0])[0])
    return numeric(12.2, value, ref.ITU_R_468_TABLE1_ROUNDING_DB, unit="dB", places=4)


@register(
    _ELECTRO,
    "IEC 60268-3:2013 (14.12.9)",
    "DIM of the 15 kHz / 3.15 kHz signal (Table 2, 9 products)",
    basis=Basis.CLOSED_FORM,
    bound=(
        "the rounding of the FFT, L eta of its norm with L = log2 N stages "
        "(Higham, Thm 24.2), carried to the bins"
    ),
    bound_es=(
        "el redondeo de la FFT, L eta de su norma con L = log2 N etapas "
        "(Higham, teorema 24.2), llevado a los bins"
    ),
)
def _chk_dim() -> Outcome:
    fs = _electro_fs()
    t = np.arange(fs) / fs
    fsine, fsq = 15000.0, 3150.0
    comps = sorted(
        round(abs(k * fsq - fsine), 6)
        for k in range(1, 10)
        if abs(k * fsq - fsine) < fsine
    )
    amps = [0.01 * (i + 1) for i in range(len(comps))]
    # 15 kHz sine + the strong 3.15 kHz fundamental + the nine products.
    x = _electro_tone(t, fsine, 1.0) + _electro_tone(t, fsq, 0.8)
    for c, a in zip(comps, amps, strict=True):
        x = x + _electro_tone(t, c, a)
    expected = math.sqrt(sum(a**2 for a in amps))
    return bounded(
        expected,
        ph.electroacoustics.dynamic_intermodulation_distortion(x, fs),
        bound=expected * _bin_rounding(x, tuple(amps), (1.0,)),
        places=6,
    )


@register(
    _ELECTRO,
    "Bendat & Piersol, Random Data 4e",
    "H1 recovers a known first-order IIR gain at 1 kHz",
    basis=Basis.SIMULATION,
)
def _chk_h1_gain() -> Outcome:
    fs = _electro_fs()
    rng = np.random.default_rng(1)
    x = rng.standard_normal(200000)
    b, a = sg.butter(1, 2000.0 / (fs / 2.0), btype="low")
    y = sg.lfilter(b, a, x)
    res = ph.electroacoustics.transfer_function(x, y, fs, estimator="H1")
    _, h = sg.freqz(b, a, worN=res.frequencies, fs=fs)
    idx = int(np.argmin(np.abs(res.frequencies - 1000.0)))
    # The path is noiseless: the random error of |H1| is the B&P
    # sqrt(1 - g^2)/(|g| sqrt(2 nd)), about 8.6e-5; over 20 seeds the bias is
    # -2.1e-5 and sigma 7.7e-5, and 2.5e-4 is |bias| + 3 sigma.
    return numeric(
        float(np.abs(h[idx])),
        float(np.abs(res.response[idx])),
        2.5e-4,
        places=7,
    )


@register(
    _ELECTRO,
    "Bendat & Piersol, Random Data 4e",
    "Ordinary coherence = 1 for a noiseless LTI path",
    basis=Basis.SIMULATION,
)
def _chk_coherence_unity() -> Outcome:
    fs = _electro_fs()
    rng = np.random.default_rng(1)
    x = rng.standard_normal(200000)
    b, a = sg.butter(1, 2000.0 / (fs / 2.0), btype="low")
    y = sg.lfilter(b, a, x)
    coh = ph.electroacoustics.coherence(x, y, fs)
    f, g = coh.frequencies, coh.coherence
    band = (f > 100.0) & (f < 5000.0)
    return numeric(1.0, float(np.mean(g[band])), 1e-4, places=6)


@register(
    _ELECTRO,
    "AES17-2015 (6.4.2 / 5.2.7)",
    "Idle channel noise, 1 kHz -20 dBFS tone (CCIR-RMS -5.63 dB offset)",
    basis=Basis.CLOSED_FORM,
)
def _chk_aes17_idle_noise() -> Outcome:
    fs = _electro_fs()
    t = np.arange(fs) / fs
    # 468 is 0 dB at 1 kHz, so CCIR-RMS reads -5.63 dB there: a -20 dBFS tone
    # measures -25.63 dBFS CCIR-RMS in closed form.
    sig = _electro_tone(t, 1000.0, 10.0 ** (-20.0 / 20.0))
    return exact(
        -25.63, ph.electroacoustics.idle_channel_noise(sig, fs), unit="dB", places=6
    )


@register(
    _ELECTRO,
    "AES17-2015 (6.4.1)",
    "Dynamic range, full-scale reference over a -40 dBFS residual at 2 kHz",
    basis=Basis.SIMULATION,
)
def _chk_aes17_dynamic_range() -> Outcome:
    fs = _electro_fs()
    t = np.arange(fs) / fs
    # 997 Hz test tone at -60 dBFS plus a lone 2 kHz residual at -40 dBFS.
    # The full-scale sine over the residual is 40 dB, less what the 997 Hz
    # notch (effective Q of 2 through a forward-backward pass) takes from the
    # residual twice, 0.38 dB, and what CCIR-RMS weighting does at 2 kHz,
    # W468(2000) - 5.63 = -0.0008 dB. That last term comes from the library's
    # own weighting_bs468, so this row does not test the weighting (the
    # ITU-R 468 rows do). The library weights the notched record through its
    # filters, an estimate on a finite record that reads 2e-5 dB off, which no
    # closed form bounds.
    sig = _electro_tone(t, 997.0, 10.0 ** (-60.0 / 20.0))
    sig = sig + _electro_tone(t, 2000.0, 10.0 ** (-40.0 / 20.0))
    b, a = sg.iirnotch(997.0, 2.0 * math.sqrt(1.0 + math.sqrt(2.0)), fs)
    _, notch = sg.freqz(b, a, worN=[2000.0], fs=fs)
    ccir_2k = float(ph.electroacoustics.weighting_bs468([2000.0])[0]) - 5.63
    expected = 40.0 - 40.0 * math.log10(abs(notch[0])) - ccir_2k
    return numeric(
        expected,
        ph.electroacoustics.dynamic_range(sig, fs, 997.0),
        1e-3,
        unit="dB",
        places=6,
    )
