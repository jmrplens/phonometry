#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Figures for the room-acoustics guides: the sound field inside one room.

The impulse response of a room and the ISO 3382 parameters read from it, the
ISO 18233 signals that recover it, the modes and the image sources behind it,
the absorption area and reverberation time predicted from the surfaces, the
decay of speech across an open plan, and the criteria that rate the background
noise the room is left with. Everything here is embedded by a page under
``buildings/rooms/``.
"""

from typing import TYPE_CHECKING, Literal, cast

import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
from matplotlib.axes import Axes
from matplotlib.patches import Rectangle
from scipy import signal as scipy_signal

from phonometry._plot.common import (
    _OFFSET_POINTS,
    format_frequency_axis,
    theme_fill,
    theme_fill_alpha,
)

from .i18n import _LANG, _fmt_minus
from .theme import (
    COLOR_FG,
    COLOR_GRID,
    COLOR_MUTED,
    COLOR_PANEL,
    COLOR_PRIMARY,
    COLOR_QUATERNARY,
    COLOR_SECONDARY,
    COLOR_TERTIARY,
    LABEL_FREQ_HZ,
    save_figure,
    series_colors,
)

if TYPE_CHECKING:
    from matplotlib.projections.polar import PolarAxes

    from phonometry.room.auditorium import RowSymbol


def generate_schroeder_decay(output_dir: str) -> None:
    """Schroeder backward integration with T20/T30/EDT regressions (ISO 3382)."""
    print("Generating schroeder_decay.png...")
    from phonometry import room
    from phonometry.room._decay import broadband_onset, fit_early_decay, fit_range
    from phonometry.room.acoustics import _EDT_RANGE, _T20_RANGE, _T30_RANGE

    fs = 48000
    reverb_t = 1.2  # target reverberation time (s)
    duration = 2.5
    rng = np.random.default_rng(2026)
    t = np.arange(int(duration * fs)) / fs
    # Exponential decay (T = 1.2 s) excited by white noise + a realistic
    # background-noise floor (~-45 dB re the peak envelope).
    ir = rng.standard_normal(t.size) * np.exp(-6.9077 * t / reverb_t)
    ir = ir + rng.standard_normal(t.size) * 10.0 ** (-45.0 / 20.0)

    # Library outputs: the annotated numbers are exactly these.
    decay = room.decay_curve(ir, fs)
    time, level = decay.times, decay.levels
    # The early decay time is read from the curve of its own (A.3.4), which
    # on a broadband response is this one from 1 ms before the direct sound.
    early = room.decay_curve(ir, fs, quantity="early_decay")
    res = room.room_parameters(ir, fs, limits=None)
    edt, t20, t30 = float(res.edt[0]), float(res.t20[0]), float(res.t30[0])

    # Raw squared-IR level trace (onset-trimmed, normalized to its peak):
    # the noisy line the backward integration smooths into the decay curve.
    p2 = ir.astype(np.float64) ** 2
    p2 = p2[broadband_onset(ir, fs).index :]
    t_raw = np.arange(p2.size) / fs
    raw_db = 10.0 * np.log10(np.maximum(p2, p2.max() * 1e-12) / p2.max())

    def fit_line(decay_range: tuple[float, float]) -> tuple[float, float]:
        """Least-squares (slope, intercept) over an evaluation range, made by
        the functions the numbers come from, so the drawn line has slope
        -60/T with the annotated T.
        """
        if decay_range[0] < 0.0:
            fit = fit_range(time, level, decay_range, decay.truncation_level)
        else:
            fit = fit_early_decay(
                early.times,
                early.levels,
                early.truncation_level,
                lower=decay_range[1],
            )
        return float(fit.slope), float(fit.intercept)

    _, ax = plt.subplots(figsize=(10, 6.5))
    ax.plot(
        t_raw,
        raw_db,
        color="gray",
        alpha=0.28,
        linewidth=0.6,
        zorder=0,
        label="Raw squared IR level",
    )
    ax.plot(
        time,
        level,
        color=COLOR_PRIMARY,
        linewidth=2.4,
        zorder=5,
        label="Schroeder decay curve",
    )

    lines = [
        (_EDT_RANGE, "#9467bd", "-", "EDT fit (0 to −10 dB)", (0.0, -13.0)),
        (_T20_RANGE, COLOR_SECONDARY, "--", "T20 fit (−5 to −25 dB)", (0.0, -60.0)),
        (_T30_RANGE, COLOR_TERTIARY, "-.", "T30 fit (−5 to −35 dB)", (0.0, -60.0)),
    ]
    for decay_range, color, style, label, (lo, hi) in lines:
        slope, intercept = fit_line(decay_range)
        t_lo, t_hi = (lo - intercept) / slope, (hi - intercept) / slope
        ax.plot(
            [t_lo, t_hi],
            [lo, hi],
            color=color,
            linestyle=style,
            linewidth=1.7,
            zorder=4,
            label=label,
        )

    # Evaluation levels -5 / -25 / -35 dB and the decay-curve crossings.
    for target in (-5.0, -25.0, -35.0):
        ax.axhline(target, color=COLOR_FG, linestyle=":", alpha=0.35, linewidth=1)
        t_cross = float(np.interp(target, level[::-1], time[::-1]))
        ax.plot(t_cross, target, "o", color=COLOR_FG, markersize=5, zorder=6)
        # Place level labels clear of the upper-right legend.
        ax.text(
            1.40,
            target + 0.8,
            f"{_fmt_minus(target, '.0f')} dB",
            ha="left",
            va="bottom",
            fontsize=8,
            color=COLOR_FG,
            alpha=0.85,
        )

    ax.text(
        0.12,
        -7.0,
        "EDT slope",
        fontsize=8,
        color="#9467bd",
        rotation=0,
        zorder=6,
        bbox={
            "boxstyle": "round,pad=0.3",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
    )
    facecolor = plt.rcParams["axes.facecolor"]
    ax.text(
        0.04,
        0.06,
        f"EDT = {edt:.2f} s\nT20 = {t20:.2f} s\nT30 = {t30:.2f} s",
        transform=ax.transAxes,
        va="bottom",
        ha="left",
        fontsize=11,
        bbox={
            "boxstyle": "round",
            "facecolor": facecolor,
            "edgecolor": COLOR_FG,
            "alpha": 0.85,
        },
    )

    ax.set_title("Schroeder Integration and Reverberation Time (ISO 3382)", pad=12)
    ax.set_xlabel("Time [s]")
    ax.set_ylabel("Level re steady state [dB]")
    ax.set_xlim(0, duration)
    ax.set_ylim(-65, 3)
    ax.grid(which="major", color=COLOR_GRID, linestyle="-", alpha=0.5)
    ax.legend(loc="upper right", fontsize=9)
    save_figure(output_dir, "schroeder_decay.png")
    plt.close()


def generate_excitation_signals(output_dir: str) -> None:
    """ISO 18233 excitations: ESS waveform + spectrogram and MLS + spectrum."""
    print("Generating excitation_signals.png...")
    from phonometry import room

    fs = 48000
    f1, f2, secs = 50.0, 20000.0, 1.0
    sweep = room.sweep_signal(fs, f1, f2, secs)
    t = np.arange(sweep.size) / fs
    mls = room.mls_signal(12)  # length 2**12 - 1 = 4095

    fig, axes = plt.subplots(2, 2, figsize=(12, 7.2))
    (ax_sw, ax_sp), (ax_ml, ax_ms) = axes

    # Exponential sine sweep: time-domain waveform.
    ax_sw.plot(t, sweep, color=COLOR_PRIMARY, linewidth=0.5)
    ax_sw.set_title("Exponential sine sweep: waveform")
    ax_sw.set_xlabel("Time [s]")
    ax_sw.set_ylabel("Amplitude")
    ax_sw.set_xlim(0.0, secs)
    ax_sw.set_ylim(-1.2, 1.2)
    ax_sw.grid(color=COLOR_GRID, linestyle="--", alpha=0.5)

    # Sweep spectrogram: the exponential frequency rise.
    ax_sp.specgram(sweep, NFFT=1024, Fs=fs, noverlap=512, cmap="magma")
    ax_sp.set_title("Sweep spectrogram (exponential rise)")
    ax_sp.set_xlabel("Time [s]")
    ax_sp.set_ylabel("Frequency [Hz]")
    ax_sp.set_ylim(0.0, fs / 2)

    # MLS: first samples of the bipolar sequence.
    show = 100
    ax_ml.step(
        np.arange(show), mls[:show], where="mid", color=COLOR_PRIMARY, linewidth=1.2
    )
    ax_ml.set_title(f"MLS: first {show} of {mls.size} samples")
    ax_ml.set_xlabel("Sample")
    ax_ml.set_ylabel("Amplitude")
    ax_ml.set_ylim(-1.4, 1.4)
    ax_ml.grid(color=COLOR_GRID, linestyle="--", alpha=0.5)

    # MLS magnitude spectrum: essentially flat (white excitation).
    spec = np.abs(np.fft.rfft(mls))
    freqs = np.fft.rfftfreq(mls.size, d=1.0 / fs)
    ax_ms.semilogx(
        freqs[1:],
        20.0 * np.log10(spec[1:] / np.median(spec[1:])),
        color=COLOR_SECONDARY,
        linewidth=0.7,
    )
    ax_ms.set_title("MLS magnitude spectrum (flat)")
    ax_ms.set_xlabel("Frequency [Hz]")
    ax_ms.set_ylabel("Magnitude [dB]")
    ax_ms.set_xlim(20.0, fs / 2)
    format_frequency_axis(ax_ms, 20.0, fs / 2, language=_LANG)
    ax_ms.set_ylim(-12.0, 12.0)
    ax_ms.grid(which="both", color=COLOR_GRID, linestyle="--", alpha=0.5)

    fig.suptitle("ISO 18233 excitation signals")
    plt.tight_layout()
    save_figure(output_dir, "excitation_signals.png")
    plt.close()


def generate_impulse_response(output_dir: str) -> None:
    """ISO 18233 recovered IR: waveform + log-magnitude / Schroeder decay."""
    print("Generating impulse_response.png...")
    from scipy.signal import fftconvolve

    from phonometry import room

    fs = 48000
    sweep = room.sweep_signal(fs, 20.0, 20000.0, 1.5)

    # A synthetic room: direct sound, two early reflections and an
    # exponentially decaying diffuse tail (T ~ 0.6 s) plus a low noise floor.
    rng = np.random.default_rng(2026)
    n = int(0.7 * fs)
    system = np.zeros(n)
    system[80] = 1.0  # direct sound
    system[1400] = 0.5  # early reflection
    system[3100] = 0.32  # second reflection
    tail_t = np.arange(n) / fs
    system += rng.standard_normal(n) * np.exp(-6.9077 * tail_t / 0.6) * 0.08
    system += rng.standard_normal(n) * 10.0 ** (-60.0 / 20.0)

    recorded = fftconvolve(sweep, system)
    ir = room.impulse_response(recorded, sweep, fs, length=n)

    h = np.asarray(ir, dtype=np.float64)
    time = np.arange(h.size) / fs
    peak = float(np.max(np.abs(h)))
    tiny = np.finfo(np.float64).tiny
    env_db = 20.0 * np.log10(np.maximum(np.abs(h), tiny) / peak)
    energy = np.cumsum(h[::-1] ** 2)[::-1]
    edc_db = 10.0 * np.log10(np.maximum(energy, tiny) / energy[0])

    _fig, (ax_w, ax_d) = plt.subplots(2, 1, figsize=(10, 7), sharex=True)
    ax_w.plot(time, h / peak, color=COLOR_PRIMARY, linewidth=0.7)
    ax_w.set_title("Recovered room impulse response (ISO 18233)", pad=10)
    ax_w.set_ylabel("Amplitude (norm.)")
    ax_w.set_ylim(-1.1, 1.1)
    ax_w.grid(color=COLOR_GRID, linestyle="--", alpha=0.5)
    ax_w.annotate(
        "direct sound",
        xy=(80 / fs, 1.0),
        xytext=(0.06, 0.86),
        textcoords="axes fraction",
        fontsize=9,
        color=COLOR_FG,
        arrowprops={"arrowstyle": "->", "color": COLOR_FG, "alpha": 0.7},
    )
    ax_w.annotate(
        "reflections",
        xy=(1400 / fs, 0.5),
        xytext=(0.20, 0.62),
        textcoords="axes fraction",
        fontsize=9,
        color=COLOR_FG,
        arrowprops={"arrowstyle": "->", "color": COLOR_FG, "alpha": 0.7},
    )

    ax_d.plot(
        time, env_db, color="#9ecae1", linewidth=0.7, label="Log-magnitude envelope"
    )
    ax_d.plot(
        time,
        edc_db,
        color=COLOR_SECONDARY,
        linewidth=1.9,
        label="Schroeder decay (EDC)",
    )
    ax_d.set_xlabel("Time [s]")
    ax_d.set_ylabel("Level re peak [dB]")
    ax_d.set_xlim(0.0, n / fs)
    ax_d.set_ylim(-80.0, 5.0)
    ax_d.grid(color=COLOR_GRID, linestyle="--", alpha=0.5)
    ax_d.legend(loc="upper right", fontsize=9)

    plt.tight_layout()
    save_figure(output_dir, "impulse_response.png")
    plt.close()


def _synthetic_room_system(
    fs: int, seconds: float = 1.0, reverberation: float = 0.7
) -> np.ndarray:
    """Direct sound, two early reflections and an exponential diffuse tail."""
    rng = np.random.default_rng(2026)
    n = int(seconds * fs)
    t = np.arange(n) / fs
    system = rng.standard_normal(n) * np.exp(-6.9077 * t / reverberation) * 0.02
    system[80] += 1.0  # direct sound
    system[1500] += 0.45  # early reflection
    system[3200] += 0.28  # second reflection
    return system


def generate_deconvolution_snr_gain(output_dir: str) -> None:
    """ISO 18233 6.2.3: what deconvolution buys over an impulsive source."""
    print("Generating deconvolution_snr_gain...")
    from scipy.signal import fftconvolve

    from phonometry import room

    fs = 48000
    seconds = 2.0
    n = int(seconds * fs)
    system = _synthetic_room_system(fs, seconds)
    # One background-noise level in the recording, the same for every
    # excitation: it belongs to the room, not to the signal being played.
    noise_rms = 10.0 ** (-46.0 / 20.0)
    # The effective SNR is read as peak-to-floor, with the floor measured in a
    # window that the room's own decay (T ~ 0.7 s) has long left behind.
    win = slice(int(1.0 * fs), int(1.6 * fs))

    def envelope(h: np.ndarray) -> tuple[np.ndarray, float]:
        mag = np.abs(np.asarray(h, dtype=np.float64))
        floor = float(np.sqrt(np.mean(mag[win] ** 2)))
        peak = float(mag.max())
        # 2 ms running RMS, so the trace reads as a level rather than as a
        # sample-by-sample scatter.
        span = int(0.002 * fs)
        smooth = np.sqrt(np.convolve(mag**2, np.ones(span) / span, mode="same"))
        tiny = np.finfo(np.float64).tiny
        return 20.0 * np.log10(np.maximum(smooth, tiny) / peak), 20.0 * np.log10(
            peak / floor
        )

    rng = np.random.default_rng(4242)
    cases = []
    # (a) an impulsive source of the same peak amplitude, recorded raw.
    recorded = system + rng.standard_normal(n) * noise_rms
    cases.append(("Pistol shot (no deconvolution)", COLOR_TERTIARY, recorded))
    # (b), (c) the same room through a 1 s and a 4 s sweep, deconvolved.
    for secs, color in ((1.0, COLOR_SECONDARY), (4.0, COLOR_PRIMARY)):
        sweep = room.sweep_signal(fs, 20.0, 20000.0, secs)
        played = fftconvolve(sweep, system)
        played = played + rng.standard_normal(played.size) * noise_rms
        cases.append(
            (
                f"{secs:g} s sweep, deconvolved",
                color,
                np.asarray(room.impulse_response(played, sweep, fs, length=n)),
            )
        )

    time = np.arange(n) / fs
    _fig, ax = plt.subplots(figsize=(10.5, 6.2))
    snrs = []
    for label, color, h in cases:
        trace, snr = envelope(h)
        snrs.append(snr)
        ax.plot(time, trace, color=color, linewidth=1.1, label=f"{label}: {snr:.0f} dB")
    # A hairline bracket rather than a filled band: a light wash over 30 % of
    # the canvas cannot clear the contrast gate against either background.
    ax.axvline(time[win.start], color=COLOR_FG, linestyle=":", linewidth=1.2)
    ax.axvline(time[win.stop - 1], color=COLOR_FG, linestyle=":", linewidth=1.2)
    ax.annotate(
        "noise floor read here",
        xy=(1.3, -12.0),
        fontsize=9,
        color=COLOR_FG,
        ha="center",
    )
    ax.set_title(
        "Effective signal-to-noise ratio of the recovered impulse response", pad=10
    )
    ax.set_xlabel("Time [s]")
    ax.set_ylabel("Level re peak [dB]")
    ax.set_xlim(0.0, seconds)
    ax.set_ylim(-105.0, 6.0)
    ax.grid(color=COLOR_GRID, linestyle="--", alpha=0.5)
    ax.legend(loc="upper right", fontsize=9)
    ax.text(
        0.03,
        0.06,
        f"sweep over pistol: +{snrs[1] - snrs[0]:.0f} dB\n"
        f"two doublings of sweep length: +{snrs[2] - snrs[1]:.0f} dB",
        transform=ax.transAxes,
        fontsize=10,
        va="bottom",
        ha="left",
        bbox={
            "boxstyle": "round",
            "facecolor": plt.rcParams["axes.facecolor"],
            "edgecolor": COLOR_FG,
            "alpha": 0.85,
        },
    )
    plt.tight_layout()
    save_figure(output_dir, "deconvolution_snr_gain.svg")
    plt.close()


def generate_sweep_distortion_separation(output_dir: str) -> None:
    """ISO 18233 B.5: harmonic packets at negative arrival times."""
    print("Generating sweep_distortion_separation...")
    from scipy.signal import fftconvolve

    from phonometry import room

    fs = 48000
    f1, f2, seconds = 20.0, 20000.0, 3.0
    sweep = room.sweep_signal(fs, f1, f2, seconds)
    system = np.zeros(int(0.4 * fs))
    system[80], system[1400], system[3100] = 1.0, 0.5, 0.32

    played = fftconvolve(sweep, system)
    # A mild memoryless nonlinearity: the loudspeaker driven near its limit.
    played = played + 0.08 * played**2 + 0.04 * played**3 + 0.02 * played**4
    full = np.asarray(
        room.impulse_response(played, sweep, fs, return_full=True),
        dtype=np.float64,
    )

    # Wrap the sequence so t = 0 sits in the middle: what the default return
    # keeps is the causal half, and the harmonic packets are the negative half.
    size = full.size
    half = size // 2
    wrapped = np.roll(np.abs(full), half)
    time = (np.arange(size) - half) / fs
    tiny = np.finfo(np.float64).tiny
    level = 20.0 * np.log10(np.maximum(wrapped, tiny) / wrapped.max())

    _fig, ax = plt.subplots(figsize=(10.5, 5.8))
    ax.axvspan(0.0, time[-1], color=theme_fill(COLOR_PRIMARY, ax), zorder=0)
    ax.plot(time, level, color=COLOR_PRIMARY, linewidth=0.7)
    # The predicted advance of the N-th harmonic, ISO 18233 B.5.
    span = np.log(f2 / f1)
    for order, color in ((2, COLOR_SECONDARY), (3, COLOR_TERTIARY), (4, "#9467bd")):
        advance = seconds * np.log(order) / span
        ax.axvline(-advance, color=color, linestyle="--", linewidth=1.3)
        ax.annotate(
            f"$H_{order:d}$\n−{advance:.2f} s",
            xy=(-advance, 2.0),
            xytext=(-advance, 6.0),
            fontsize=9,
            color=color,
            ha="center",
            va="bottom",
            zorder=6,
            bbox={
                "boxstyle": "round,pad=0.3",
                "facecolor": COLOR_PANEL,
                "edgecolor": COLOR_GRID,
            },
        )
    # Ending at the right edge of the plot rather than starting near it, and
    # above 0 dB: from t = 0.35 s the note ran out through the right spine,
    # and at -6 dB the impulse and its first reflections ran through it.
    ax.annotate(
        "causal part: what impulse_response() returns",
        xy=(0.41, 8.0),
        fontsize=10,
        color=COLOR_FG,
        ha="right",
    )
    ax.set_title("Harmonic distortion lands before $t$ = 0 (ISO 18233 B.5)", pad=18)
    ax.set_xlabel("Arrival time relative to the linear impulse response [s]")
    ax.set_ylabel("Level re peak [dB]")
    ax.set_xlim(-0.78, 0.42)
    ax.set_ylim(-95.0, 18.0)
    ax.grid(color=COLOR_GRID, linestyle="--", alpha=0.5)
    plt.tight_layout()
    save_figure(output_dir, "sweep_distortion_separation.svg")
    plt.close()


def generate_source_distance_bias(output_dir: str) -> None:
    """ISO 3382-2 Eq. (1): what a microphone inside d_min gets wrong."""
    print("Generating source_distance_bias...")
    from phonometry import room

    # The same 10 x 6 x 3.5 m room the two setup plates draw, V = 210 m3,
    # with the absorption tuned so the fitted T30 lands near the 0.6 s those
    # plates assume -- which is what makes d_min exactly 2.0 m there too.
    dims = (10.0, 6.0, 3.5)
    volume = float(np.prod(dims))
    alpha = 0.32
    source = (2.0, 3.0, 1.5)  # acoustic centre at 1.5 m
    distances = np.array(
        [0.6, 0.8, 1.0, 1.3, 1.6, 2.0, 2.5, 3.0, 3.5, 4.0, 5.0, 6.0, 7.0]
    )
    edt, t30, c80 = [], [], []
    for dist in distances:
        band = []
        # Four lateral offsets per distance: one specular receiver scatters,
        # and the spread is not what this figure is about.
        for offset in (-0.7, -0.25, 0.25, 0.7):
            res = room.image_source_rir(
                dims,
                source,
                (2.0 + dist, 3.0 + offset, 1.2),
                alpha,
                fs=48000,
                max_order=40,  # c*0.58*T/L_min, not the default
            )
            par = room.room_parameters(res.ir, res.fs, limits=(125.0, 4000.0))
            centres = np.asarray(par.frequencies, dtype=np.float64)
            mid = (centres > 400.0) & (centres < 1200.0)
            band.append(
                (
                    float(np.mean(par.edt[mid])),
                    float(np.mean(par.t30[mid])),
                    float(np.mean(par.c80[mid])),
                )
            )
        edt.append(np.mean([b[0] for b in band]))
        t30.append(np.mean([b[1] for b in band]))
        c80.append(np.mean([b[2] for b in band]))

    d_min = 2.0 * np.sqrt(volume / (343.0 * 0.6))
    surface = 2.0 * (10.0 * 6.0 + 10.0 * 3.5 + 6.0 * 3.5)
    r_c = float(room.critical_distance(surface * alpha / (1.0 - alpha)))

    _fig, (ax_t, ax_c) = plt.subplots(2, 1, figsize=(10, 7.4), sharex=True)
    ax_t.plot(distances, t30, "s-", color=COLOR_PRIMARY, label="T30 (500–1000 Hz)")
    ax_t.plot(distances, edt, "o-", color=COLOR_SECONDARY, label="EDT (500–1000 Hz)")
    ax_t.set_ylabel("Decay time [s]")
    ax_t.set_ylim(0.0, 0.80)
    ax_c.plot(distances, c80, "D-", color=COLOR_TERTIARY, label="C80 (500–1000 Hz)")
    ax_c.set_ylabel("Clarity C80 [dB]")
    ax_c.set_xlabel("Source–receiver distance [m]")
    ax_c.set_ylim(8.0, 20.0)

    # On the decay panel the critical-distance line stops under the
    # "excluded" note, which it used to run through.
    for axis, top in ((ax_t, 0.86), (ax_c, 1.0)):
        axis.axvspan(0.0, d_min, color=theme_fill(COLOR_SECONDARY, axis), zorder=0)
        axis.axvline(
            r_c, ymax=top, color=COLOR_FG, linestyle=":", linewidth=1.3, zorder=1
        )
        axis.grid(color=COLOR_GRID, linestyle="--", alpha=0.5)
        axis.set_xlim(0.0, 7.4)
        axis.legend(loc="lower right", fontsize=9)
    ax_t.annotate(
        rf"excluded: $r < d_{{\mathrm{{min}}}}$ = {d_min:.1f} m",
        xy=(d_min / 2, 0.73),
        fontsize=10,
        color=COLOR_SECONDARY,
        ha="center",
    )
    ax_t.annotate(
        f"critical distance {r_c:.1f} m",
        xy=(r_c, 0.08),
        xytext=(r_c + 0.4, 0.08),
        fontsize=9,
        color=COLOR_FG,
        va="center",
        ha="left",
    )
    ax_t.set_title(
        r"A microphone inside $d_{\mathrm{min}}$ returns wrong "
        "numbers, not noisy ones",
        pad=10,
    )
    plt.tight_layout()
    save_figure(output_dir, "source_distance_bias.svg")
    plt.close()


def generate_workroom_spatial_decay(output_dir: str) -> None:
    """ISO 14257 Annex C: the curve, the two descriptors, and the correction."""
    print("Generating workroom_spatial_decay.svg...")
    from phonometry import room

    # Annex C of ISO 14257: eleven positions in a shipyard hall, the source
    # power of Table C.2, the levels of Table C.4 and the free-field curve of
    # Table C.3. Everything drawn here is printed in the annex.
    radii = np.array([2, 3, 4, 5, 6, 8, 12, 16, 24, 32, 48], dtype=float)
    power = {125: 97.6, 1000: 110.8, 4000: 107.4}
    measured = {
        125: [85.7, 82.5, 80.8, 78.3, 77.1, 75.4, 73.7, 71.3, 70.4, 67.3, 65.7],
        1000: [98.9, 95.1, 93.0, 92.0, 91.0, 87.9, 85.8, 83.5, 81.5, 77.0, 75.6],
        4000: [93.8, 91.2, 88.3, 86.8, 85.7, 84.3, 80.4, 78.1, 74.9, 72.5, 70.5],
    }
    free_field = {
        125: [83.4, 79.8, 76.9, 74.9, 73.2, 70.7, 67.3, 65.1, 61.5, 59.1, 55.6],
        1000: [98.8, 94.7, 92.3, 90.3, 88.7, 86.1, 82.6, 79.8, 75.7, 73.7, 67.8],
        4000: [92.8, 90.2, 87.3, 85.0, 83.2, 80.4, 76.8, 75.2, 71.0, 68.0, 57.3],
    }
    corrected = {
        band: room.corrected_distribution_value(
            room.sound_distribution_value(measured[band], power[band]),
            room.sound_distribution_value(free_field[band], power[band]),
            radii,
            source_height_m=0.0,
        )
        for band in power
    }

    _fig, axes = plt.subplots(1, 3, figsize=(16.4, 5.4))

    # -- Left: the curve itself, against the free field it is judged by.
    ax = axes[0]
    reference = room.reference_distribution_value(radii)
    ax.fill_between(
        radii,
        reference,
        corrected[1000],
        color=theme_fill(COLOR_PRIMARY, ax),
        lw=0.0,
        zorder=1,
    )
    ax.semilogx(
        radii,
        reference,
        color=COLOR_FG,
        lw=1.6,
        ls="--",
        label="Free field, 6 dB per doubling",
        zorder=3,
    )
    for band, colour, marker in (
        (125, COLOR_SECONDARY, "s"),
        (1000, COLOR_PRIMARY, "o"),
        (4000, COLOR_TERTIARY, "v"),
    ):
        ax.semilogx(
            radii,
            corrected[band],
            color=colour,
            lw=1.8,
            marker=marker,
            ms=4.5,
            label=f"{band} Hz octave band",
            zorder=4,
        )
    ax.set_xlabel("Distance from the source [m]")
    ax.set_ylabel("Sound distribution value $D$ [dB]")
    ax.set_title("A workroom is not a free field")
    ax.set_xticks([2, 5, 10, 24, 48])
    ax.set_xticklabels(["2", "5", "10", "24", "48"])
    ax.xaxis.set_minor_formatter(mticker.NullFormatter())
    ax.set_ylim(-48.0, -8.0)
    ax.text(
        2.15,
        -44.0,
        "the shaded gap is the excess of sound pressure level:\n"
        "6.7 dB over the middle range at 1 kHz on this curve,\n"
        "and it grows with distance because the reverberant\n"
        "field is what is left once the direct sound has gone",
        fontsize=8.5,
        color=COLOR_FG,
        ha="left",
        va="bottom",
        bbox={
            "boxstyle": "round,pad=0.3",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
        zorder=6,
    )
    ax.legend(loc="upper right", fontsize=8, framealpha=1.0)
    ax.grid(visible=True, which="both", color=COLOR_GRID, alpha=0.45)

    # -- Middle: the two descriptors, region by region, as the annex tabulates
    # them.
    ax2 = axes[1]
    regions = ("near", "middle", "far")
    ranges = {"near": (2.0, 5.0), "middle": (5.0, 24.0), "far": (24.0, 48.0)}
    bands = (125, 1000, 4000)
    width = 0.26
    positions = np.arange(len(regions), dtype=np.float64)
    for index, (band, colour) in enumerate(
        zip(bands, (COLOR_SECONDARY, COLOR_PRIMARY, COLOR_TERTIARY), strict=True)
    ):
        values = []
        for region in regions:
            low, high = ranges[region]
            keep = (radii >= low) & (radii <= high)
            values.append(room.spatial_decay_rate(corrected[band][keep], radii[keep]))
        ax2.bar(
            positions + (index - 1) * width,
            values,
            width=width,
            color=colour,
            label=f"{band} Hz octave band",
        )
    ax2.axhspan(2.0, 5.0, color=theme_fill(COLOR_QUATERNARY, ax2), lw=0.0, zorder=0)
    ax2.axhline(6.0, color=COLOR_FG, lw=1.3, ls=":", zorder=2)
    ax2.set_xticks(positions)
    ax2.set_xticklabels(
        ["Near\n2 m to 5 m", "Middle\n5 m to 24 m", "Far\n24 m to 48 m"]
    )
    ax2.set_ylabel("Rate of spatial decay $\\mathrm{DL_2}$ [dB per doubling]")
    ax2.set_title("What the room does, range by range")
    ax2.set_ylim(0.0, 8.6)
    ax2.text(
        -0.44,
        6.35,
        "6 dB is the free field; the shaded band\n"
        "is the 2 dB to 5 dB ISO 11690-3 says\n"
        "to expect in the middle range",
        fontsize=8.5,
        color=COLOR_FG,
        ha="left",
        va="bottom",
        bbox={
            "boxstyle": "round,pad=0.3",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
        zorder=6,
    )
    ax2.legend(loc="upper right", fontsize=8, framealpha=1.0)
    ax2.grid(visible=True, axis="y", color=COLOR_GRID, alpha=0.45)

    # -- Right: what Annex B takes out, and why it matters to one descriptor
    # and not to the other.
    ax3 = axes[2]
    raw = room.sound_distribution_value(measured[4000], power[4000])
    ax3.semilogx(
        radii,
        raw - corrected[4000],
        color=COLOR_TERTIARY,
        lw=2.0,
        marker="v",
        ms=4.5,
        label="4000 Hz octave band",
    )
    raw_1k = room.sound_distribution_value(measured[1000], power[1000])
    ax3.semilogx(
        radii,
        raw_1k - corrected[1000],
        color=COLOR_PRIMARY,
        lw=2.0,
        marker="o",
        ms=4.5,
        label="1000 Hz octave band",
    )
    ax3.axhline(0.0, color=COLOR_FG, lw=1.2, ls=":")
    ax3.set_xlabel("Distance from the source [m]")
    ax3.set_ylabel("Correction of Equation (B.1) [dB]")
    ax3.set_title("The source's own curve, taken back out")
    ax3.set_xticks([2, 5, 10, 24, 48])
    ax3.set_xticklabels(["2", "5", "10", "24", "48"])
    ax3.xaxis.set_minor_formatter(mticker.NullFormatter())
    ax3.set_ylim(-1.2, 4.0)
    ax3.text(
        2.15,
        2.2,
        "at 1 kHz it is largest close to the source, where the\n"
        "source's own directivity and the floor reflection weigh\n"
        "most, and it dies away with distance; at 4 kHz it hardly\n"
        "leaves half a decibel until the last position. It moves a\n"
        "level by 2.0 dB and a slope by 0.3 dB per doubling",
        fontsize=8.5,
        color=COLOR_FG,
        ha="left",
        va="bottom",
        bbox={
            "boxstyle": "round,pad=0.3",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
        zorder=6,
    )
    ax3.legend(loc="lower left", fontsize=8, framealpha=1.0)
    ax3.grid(visible=True, which="both", color=COLOR_GRID, alpha=0.45)

    plt.tight_layout()
    save_figure(output_dir, "workroom_spatial_decay.svg")
    plt.close()


def generate_modal_count_per_band(output_dir: str) -> None:
    """How many modes an octave band holds, and why the low ones scatter."""
    print("Generating modal_count_per_band...")
    from phonometry import room

    # The same 7 x 5 x 3 m room as the image-source guide, T ~ 0.9 s.
    dims = (7.0, 5.0, 3.0)
    volume = float(np.prod(dims))
    reverberation = 0.9
    bands = np.array([63.0, 125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0])
    edges = np.sqrt(2.0)
    counts = np.array(
        [
            float(
                room.room_mode_count(frequency=f * edges, dimensions=dims)
                - room.room_mode_count(frequency=f / edges, dimensions=dims)
            )
            for f in bands
        ]
    )
    f_schroeder = float(room.schroeder_frequency(reverberation, volume))

    _fig, ax = plt.subplots(figsize=(10, 6.0))
    below = bands < f_schroeder
    ax.bar(
        bands[below],
        counts[below],
        width=bands[below] * 0.62,
        color=COLOR_SECONDARY,
        label="Below the Schroeder frequency",
    )
    ax.bar(
        bands[~below],
        counts[~below],
        width=bands[~below] * 0.62,
        color=COLOR_PRIMARY,
        label="Above it",
    )
    for centre, count in zip(bands, counts, strict=True):
        ax.annotate(
            f"{count:,.0f}".replace(",", " "),  # P8: a figure groups with a space
            xy=(centre, count * 1.25),
            fontsize=9,
            color=COLOR_FG,
            ha="center",
        )
    ax.axvline(f_schroeder, color=COLOR_FG, linestyle="--", linewidth=1.4)
    # Hung by its top from a fixed height, low enough to clear the legend: the
    # string reads up the line, so anchoring it anywhere else sends the longer
    # Spanish wording ("Frecuencia de Schroeder 185 Hz") up through the legend
    # box and out over the top spine. Growing downward, it still ends well
    # above the 250 Hz bar the line crosses.
    ax.annotate(
        f"Schroeder frequency {f_schroeder:.0f} Hz",
        xy=(f_schroeder * 1.06, 0.87),
        xycoords=("data", "axes fraction"),
        fontsize=10,
        color=COLOR_FG,
        ha="left",
        rotation=90,
        va="top",
    )
    ax.set_xscale("log")
    ax.set_yscale("log")
    format_frequency_axis(ax, 45.0, 5600.0, language=_LANG)
    ax.set_xlabel(LABEL_FREQ_HZ)
    ax.set_ylabel("Modes inside the octave band")
    ax.set_ylim(5.0, counts.max() * 6.0)
    ax.set_title(
        "What the analysis band averages over (7 × 5 × 3 m room, $V$ = 105 m³)", pad=10
    )
    ax.grid(which="both", axis="y", color=COLOR_GRID, linestyle="--", alpha=0.5)
    ax.set_axisbelow(True)
    # One point down from the usual 9: at 9 the Spanish entry is wide enough
    # for the legend box to reach past the Schroeder line and wash it out.
    ax.legend(loc="upper left", fontsize=8)
    plt.tight_layout()
    save_figure(output_dir, "modal_count_per_band.svg")
    plt.close()


def generate_excitation_robustness(output_dir: str) -> None:
    """ISO 18233 B.7 / A.4: sweep and MLS under a slow temperature drift."""
    print("Generating excitation_robustness...")
    from scipy.signal import fftconvolve

    from phonometry import room

    fs = 48000
    seconds = 1.4
    n = int(0.5 * fs)
    system = _synthetic_room_system(fs, 0.5, reverberation=0.4)
    noise_rms = 10.0 ** (-80.0 / 20.0)

    def drift(signal: np.ndarray, parts_per_million: float) -> np.ndarray:
        """Resample by a slowly growing factor: the room warming during a take.

        A stretch of ``parts_per_million`` by the end of the record is a speed
        of sound falling by the same fraction; since c ~ sqrt(T), 500 ppm is a
        rise of about 2 x 5e-4 x 293 K = 0.3 K across the take.
        """
        idx = np.arange(signal.size, dtype=np.float64)
        stretched = idx * (1.0 + parts_per_million * 1e-6 * idx / signal.size)
        resampled = np.interp(idx, stretched, signal, left=0.0, right=0.0)
        return np.asarray(resampled, dtype=np.float64)

    def envelope(h: np.ndarray) -> np.ndarray:
        mag = np.abs(np.asarray(h, dtype=np.float64))[:n]
        span = int(0.002 * fs)
        smooth = np.sqrt(np.convolve(mag**2, np.ones(span) / span, mode="same"))
        tiny = np.finfo(np.float64).tiny
        level = 20.0 * np.log10(np.maximum(smooth, tiny) / smooth.max())
        return np.asarray(level, dtype=np.float64)

    sweep = room.sweep_signal(fs, 20.0, 20000.0, seconds)
    mls = room.mls_signal(16)  # (2^16 - 1)/fs = 1.37 s period
    period = mls.size
    # The drifted MLS trips the library's own circular-aliasing warning. That
    # warning is the result this figure draws, not a defect in the run.
    import warnings

    traces = {}
    for name, ppm in (("stationary", 0.0), ("+0.3 K during the take", 500.0)):
        rng = np.random.default_rng(97)
        played = fftconvolve(sweep, system)
        played = drift(played, ppm) + rng.standard_normal(played.size) * noise_rms
        traces[("sweep", name)] = envelope(
            np.asarray(room.impulse_response(played, sweep, fs, length=n))
        )
        # Four periods played, the first discarded as warm-up: with the first
        # period kept the recovered floor sits 23 dB higher even with no drift.
        rec = fftconvolve(np.tile(mls, 4), system)[period : 4 * period]
        rec = drift(rec, ppm) + rng.standard_normal(rec.size) * noise_rms
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", room.ImpulseResponseWarning)
            recovered = np.asarray(room.mls_impulse_response(rec, mls, length=n))
        traces[("MLS", name)] = envelope(recovered)

    time = np.arange(n) / fs
    _fig, ax = plt.subplots(figsize=(10.5, 6.2))
    for (kind, name), trace in traces.items():
        color = COLOR_PRIMARY if kind == "sweep" else COLOR_SECONDARY
        style = "-" if name == "stationary" else "--"
        ax.plot(
            time,
            trace,
            color=color,
            linestyle=style,
            linewidth=1.0 if style == "-" else 1.5,
            label=f"{kind}, {name}",
        )
    ax.set_title("Time variance costs the MLS its dynamic range, not the sweep", pad=10)
    ax.set_xlabel("Time [s]")
    ax.set_ylabel("Level re peak [dB]")
    ax.set_xlim(0.0, n / fs)
    ax.set_ylim(-98.0, 5.0)
    ax.annotate(
        "the MLS floor rises to the room's own early decay:\nthe tail is gone",
        xy=(0.30, -15.0),
        xytext=(0.20, -40.0),
        fontsize=10,
        color=COLOR_SECONDARY,
        ha="left",
        arrowprops={"arrowstyle": "->", "color": COLOR_SECONDARY},
    )
    ax.annotate(
        "sweep: the two traces lie on top of each other",
        xy=(0.18, -34.0),
        xytext=(0.02, -76.0),
        fontsize=10,
        color=COLOR_PRIMARY,
        ha="left",
        arrowprops={"arrowstyle": "->", "color": COLOR_PRIMARY},
    )
    ax.grid(color=COLOR_GRID, linestyle="--", alpha=0.5)
    ax.legend(loc="upper right", fontsize=9)
    plt.tight_layout()
    save_figure(output_dir, "excitation_robustness.svg")
    plt.close()


def generate_open_plan_quality(output_dir: str) -> None:
    """Two ISO 3382-3 offices read against the Annex A ends of the scale."""
    print("Generating open_plan_quality...")
    from phonometry import room

    positions = np.array([2.0, 3.0, 4.0, 6.0, 8.0, 11.0, 16.0])
    cases = (
        # (label, D2,S, Lp,A,S,4m, STI intercept, STI slope, colour)
        ("Treated", 8.0, 47.0, 0.62, 0.0267, COLOR_PRIMARY),
        ("Untreated", 4.0, 52.0, 0.75, 0.0227, COLOR_SECONDARY),
    )

    _fig, (ax_l, ax_s) = plt.subplots(2, 1, figsize=(10, 7.6), sharex=True)
    # Annex A: the two ends of the informative scale, shaded on each axis.
    ax_l.axhspan(50.0, 62.0, color=theme_fill(COLOR_SECONDARY, ax_l), zorder=0)
    ax_l.axhspan(30.0, 48.0, color=theme_fill(COLOR_PRIMARY, ax_l), zorder=0)
    ax_l.annotate(
        r"$L_{p,\mathrm{A,S},4\,\mathrm{m}} > 50$ dB: poor",
        xy=(2.1, 59.0),
        fontsize=9,
        color=COLOR_FG,
    )
    ax_l.annotate(
        r"$L_{p,\mathrm{A,S},4\,\mathrm{m}} \leq 48$ dB: good target",
        xy=(2.1, 32.0),
        fontsize=9,
        color=COLOR_FG,
    )
    ax_s.axvspan(1.8, 5.0, color=theme_fill(COLOR_PRIMARY, ax_s), zorder=0)
    ax_s.axvspan(10.0, 20.0, color=theme_fill(COLOR_SECONDARY, ax_s), zorder=0)
    ax_s.annotate(
        r"$r_{\mathrm{D}} \leq 5$ m: good", xy=(2.1, 0.10), fontsize=9, color=COLOR_FG
    )
    ax_s.annotate(
        r"$r_{\mathrm{D}} > 10$ m: poor", xy=(10.4, 0.10), fontsize=9, color=COLOR_FG
    )

    for label, d2s, lp_4m, sti_0, sti_slope, color in cases:
        slope = -d2s / np.log10(2.0)
        levels = (lp_4m - slope * np.log10(4.0)) + slope * np.log10(positions)
        sti = sti_0 - sti_slope * positions
        res = room.open_plan_metrics(positions, levels, sti)
        span = np.logspace(np.log10(1.8), np.log10(20.0), 200)
        ax_l.plot(
            span,
            (res.lp_as_4m - slope * np.log10(4.0)) + slope * np.log10(span),
            "--",
            color=color,
            linewidth=1.6,
        )
        ax_l.plot(
            positions,
            levels,
            "o",
            color=color,
            markersize=7,
            markerfacecolor="white",
            markeredgewidth=1.6,
            label=rf"{label}: $D_{{2,\mathrm{{S}}}}$ = {res.d2s:.0f} dB, "
            rf"$L_{{p,\mathrm{{A,S}},4\,\mathrm{{m}}}}$ = "
            rf"{res.lp_as_4m:.0f} dB",
        )
        ax_l.plot(4.0, res.lp_as_4m, "D", color=color, markersize=9, zorder=6)
        ax_s.plot(span, sti_0 - sti_slope * span, "--", color=color, linewidth=1.6)
        ax_s.plot(
            positions,
            sti,
            "o",
            color=color,
            markersize=7,
            markerfacecolor="white",
            markeredgewidth=1.6,
            label=rf"{label}: $r_{{\mathrm{{D}}}}$ = {res.rd:.1f} m, "
            rf"$r_{{\mathrm{{P}}}}$ = {res.rp:.0f} m",
        )
        ax_s.plot(res.rd, 0.50, "D", color=color, markersize=9, zorder=6)

    ax_l.axvline(4.0, color=COLOR_FG, linestyle=":", alpha=0.35, linewidth=1)
    ax_l.set_ylabel("A-weighted speech level [dB]")
    ax_l.set_ylim(30.0, 62.0)
    ax_l.set_title("The same two quantities at the two ends of Annex A", pad=10)
    ax_s.axhline(0.50, color=COLOR_FG, linestyle="-", linewidth=1.1)
    ax_s.annotate("STI = 0.50", xy=(16.5, 0.52), fontsize=9, color=COLOR_FG)
    ax_s.axhline(0.20, color=COLOR_FG, linestyle="--", linewidth=1.0)
    ax_s.annotate("STI = 0.20", xy=(16.5, 0.22), fontsize=9, color=COLOR_FG)
    ax_s.set_ylabel("Speech transmission index")
    ax_s.set_ylim(0.0, 0.85)
    ax_s.set_xlabel("Distance from the talker $r$ [m]")

    from matplotlib.ticker import NullFormatter, ScalarFormatter

    for axis in (ax_l, ax_s):
        axis.set_xscale("log")
        axis.set_xlim(1.8, 20.0)
        axis.xaxis.set_major_formatter(ScalarFormatter())
        axis.xaxis.set_minor_formatter(NullFormatter())
        axis.set_xticks([2, 3, 4, 6, 8, 11, 16])
        axis.set_xticklabels(["2", "3", "4", "6", "8", "11", "16"])
        axis.grid(which="major", color=COLOR_GRID, linestyle="-", alpha=0.4)
        axis.set_axisbelow(True)
        axis.legend(loc="upper right", fontsize=9)

    plt.tight_layout()
    save_figure(output_dir, "open_plan_quality.svg")
    plt.close()


def generate_absorption_per_table(output_dir: str) -> None:
    """Long Eqs. (17.53)-(17.54): the absorption window a layout leaves open."""
    print("Generating absorption_per_table...")
    from phonometry import room

    span = np.linspace(0.6, 3.2, 200)
    communication = np.asarray(room.absorption_per_table(span, -6.0))
    privacy = np.asarray(room.absorption_per_table(span, -9.0))
    # A realistic restaurant layout: 1.2 m across the table, 2.0 m between.
    r_s, r_t = 1.2, 2.0
    lower = float(room.absorption_per_table(r_s, -6.0))
    upper = float(room.absorption_per_table(r_t, -9.0))
    closure = float(np.sqrt(6.31 / 3.16))

    _fig, (ax_a, ax_w) = plt.subplots(1, 2, figsize=(12.5, 5.8))

    ax_a.plot(
        span,
        communication,
        color=COLOR_PRIMARY,
        linewidth=2.0,
        label=r"Communication: $A_{\mathrm{tab}} > 6.31\,r_{\mathrm{s}}^2$"
        r"  ($L_{\mathrm{SN}} > -6$ dB)",
    )
    ax_a.plot(
        span,
        privacy,
        color=COLOR_SECONDARY,
        linewidth=2.0,
        label=r"Privacy: $A_{\mathrm{tab}} < 3.16\,r_{\mathrm{t}}^2$  "
        r"($L_{\mathrm{SN}} < -9$ dB)",
    )
    ax_a.axhspan(lower, upper, color=theme_fill(COLOR_TERTIARY, ax_a), zorder=0)
    ax_a.annotate(
        rf"feasible $A_{{\mathrm{{tab}}}}$: {lower:.1f} to "
        f"{upper:.1f} m²",
        xy=(2.55, (lower + upper) / 2 + 1.4),
        fontsize=9,
        color=COLOR_FG,
        ha="center",
    )
    ax_a.plot([r_s], [lower], "o", color=COLOR_PRIMARY, markersize=9)
    ax_a.plot([r_t], [upper], "o", color=COLOR_SECONDARY, markersize=9)
    ax_a.annotate(
        rf"$r_{{\mathrm{{s}}}}$ = {r_s:g} m → "
        rf"$A_{{\mathrm{{tab}}}}$ > {lower:.1f} m²",
        xy=(r_s, lower),
        xytext=(0.66, 22.0),
        fontsize=9,
        color=COLOR_PRIMARY,
        arrowprops={"arrowstyle": "->", "color": COLOR_PRIMARY},
    )
    ax_a.annotate(
        rf"$r_{{\mathrm{{t}}}}$ = {r_t:g} m → "
        rf"$A_{{\mathrm{{tab}}}}$ < {upper:.1f} m²",
        xy=(r_t, upper),
        xytext=(2.05, 6.0),
        fontsize=9,
        color=COLOR_SECONDARY,
        arrowprops={"arrowstyle": "->", "color": COLOR_SECONDARY},
    )
    ax_a.plot(
        [1.0],
        [float(room.absorption_per_table(1.0, -6.0))],
        "s",
        color=COLOR_PRIMARY,
        markersize=7,
        markerfacecolor="none",
    )
    ax_a.plot(
        [2.5],
        [float(room.absorption_per_table(2.5, -9.0))],
        "s",
        color=COLOR_SECONDARY,
        markersize=7,
        markerfacecolor="none",
    )
    ax_a.set_xlabel("Separation [m]")
    ax_a.set_ylabel(r"Absorption per occupied table $A_{\mathrm{tab}}$ [m²]")
    ax_a.set_ylim(0.0, 60.0)
    ax_a.set_xlim(0.6, 3.2)
    ax_a.set_title("The design window, for one layout", pad=10)
    ax_a.grid(color=COLOR_GRID, linestyle="--", alpha=0.5)
    ax_a.set_axisbelow(True)
    ax_a.legend(loc="upper left", fontsize=9)

    # Right: the window width against how far apart the tables stand.
    ratios = np.linspace(1.0, 2.2, 200)
    width = np.asarray(room.absorption_per_table(ratios * r_s, -9.0)) - float(
        room.absorption_per_table(r_s, -6.0)
    )
    ax_w.axhline(0.0, color=COLOR_FG, linewidth=1.2)
    ax_w.plot(ratios, width, color=COLOR_TERTIARY, linewidth=2.2)
    ax_w.fill_between(
        ratios,
        0.0,
        width,
        where=width > 0.0,
        zorder=0,
        color=theme_fill(COLOR_TERTIARY, ax_w),
    )
    ax_w.axvline(closure, color=COLOR_SECONDARY, linestyle="--", linewidth=1.6)
    ax_w.annotate(
        rf"window closes at $r_{{\mathrm{{t}}}}/r_{{\mathrm{{s}}}}$ = "
        rf"{closure:.2f}",
        xy=(closure, -4.0),
        xytext=(closure + 0.05, -4.0),
        fontsize=10,
        color=COLOR_SECONDARY,
    )
    ax_w.plot([r_t / r_s], [upper - lower], "o", color=COLOR_TERTIARY, markersize=9)
    ax_w.annotate(
        f"this layout: {r_t / r_s:.2f}, {upper - lower:.1f} m² wide",
        xy=(r_t / r_s, upper - lower),
        # Right of the closing line and above the curve: from 1.02 the note
        # ran across the dashed line at 1.41.
        xytext=(1.46, 12.2),
        fontsize=9,
        color=COLOR_TERTIARY,
        arrowprops={"arrowstyle": "->", "color": COLOR_TERTIARY},
    )
    ax_w.set_xlabel(
        r"Table spacing over cross-table separation, "
        r"$r_{\mathrm{t}}/r_{\mathrm{s}}$"
    )
    ax_w.set_ylabel(r"Width of the feasible $A_{\mathrm{tab}}$ window [m²]")
    ax_w.set_xlim(1.0, 2.2)
    ax_w.set_title(
        rf"Packed tables close it ($r_{{\mathrm{{s}}}}$ = {r_s:g} m)", pad=10
    )
    ax_w.grid(color=COLOR_GRID, linestyle="--", alpha=0.5)
    ax_w.set_axisbelow(True)

    plt.tight_layout()
    save_figure(output_dir, "absorption_per_table.svg")
    plt.close()


def generate_open_plan_decay(output_dir: str) -> None:
    """ISO 3382-3 spatial decay: speech SPL and STI vs source distance."""
    print("Generating open_plan_decay.png...")
    from phonometry import room

    # The worked example from the room-acoustics guide (matches its numbers).
    r = np.array([2.0, 4.0, 6.0, 8.0, 12.0, 16.0])  # distances (m)
    lp = 65.0 - 7.0 * np.log2(r)  # A-weighted speech level (dB)
    sti = 0.70 - 0.03 * r  # STI per position
    m = room.open_plan_metrics(r, lp, sti)

    # Reconstruct the two regressions the metrics come from (2-16 m window).
    b_log = -m.d2s / np.log10(2.0)  # slope vs log10(r/r0)
    a_lp = m.lp_as_4m - b_log * np.log10(4.0)
    d_sti, c_sti = np.polyfit(r, sti, 1)  # STI vs distance

    _fig, ax = plt.subplots(figsize=(10, 6.5))
    ax.set_xscale("log")
    rr = np.logspace(np.log10(2.0), np.log10(16.0), 100)
    (line_spl,) = ax.plot(
        rr,
        a_lp + b_log * np.log10(rr),
        color=COLOR_PRIMARY,
        linestyle="--",
        linewidth=1.8,
        label=rf"Spatial decay $D_{{2,\mathrm{{S}}}}$ = "
        rf"{m.d2s:.1f} dB",
    )
    (pts_spl,) = ax.plot(
        r,
        lp,
        "o",
        color=COLOR_PRIMARY,
        markersize=7,
        markerfacecolor="white",
        markeredgewidth=1.6,
        label=r"Measured $L_{p,\mathrm{A,S}}$",
    )
    ax.axvline(4.0, color=COLOR_FG, linestyle=":", alpha=0.35, linewidth=1)
    (mark_4m,) = ax.plot(
        4.0,
        m.lp_as_4m,
        "D",
        color=COLOR_SECONDARY,
        markersize=9,
        zorder=6,
        label=rf"$L_{{p,\mathrm{{A,S}},4\,\mathrm{{m}}}}$ = "
        rf"{m.lp_as_4m:.0f} dB",
    )
    ax.annotate(
        rf"$L_{{p,\mathrm{{A,S}},4\,\mathrm{{m}}}}$ = "
        rf"{m.lp_as_4m:.0f} dB",
        xy=(4.0, m.lp_as_4m),
        xytext=(4.7, m.lp_as_4m + 4.5),
        fontsize=10,
        arrowprops={"arrowstyle": "->", "lw": 1.0},
    )

    ax.set_title("Open-Plan Spatial Decay of Speech (ISO 3382-3)", pad=12)
    ax.set_xlabel("Distance from the talker $r$ [m]")
    ax.set_ylabel("A-weighted SPL [dB]", color=COLOR_PRIMARY)
    ax.set_xlim(1.7, 18.0)
    ax.set_ylim(30, 62)
    from matplotlib.ticker import NullFormatter, ScalarFormatter

    ax.xaxis.set_major_formatter(ScalarFormatter())
    ax.xaxis.set_minor_formatter(NullFormatter())
    ax.set_xticks([2, 3, 4, 6, 8, 12, 16])
    ax.set_xticklabels(["2", "3", "4", "6", "8", "12", "16"])
    ax.grid(which="major", color=COLOR_GRID, linestyle="-", alpha=0.4)

    # Right axis: STI vs distance with the distraction / privacy crossings.
    ax2 = ax.twinx()
    rr2 = np.linspace(1.7, 18.0, 100)
    (line_sti,) = ax2.plot(
        rr2,
        c_sti + d_sti * rr2,
        color=COLOR_TERTIARY,
        linewidth=1.7,
        label="STI vs distance",
    )
    ax2.plot(
        r,
        sti,
        "s",
        color=COLOR_TERTIARY,
        markersize=5,
        markerfacecolor="white",
        markeredgewidth=1.3,
    )
    # r_D is called out to the right of its marker: the space to its left holds
    # the 4 m diamond and the leader of the L_p,A,S,4m callout. r_P sits near the
    # right frame, so its own callout goes to the left.
    for dist, level, name, xfac, yoff in [
        (m.rd, 0.50, r"$r_{\mathrm{D}}$", 1.18, 0.07),
        (m.rp, 0.20, r"$r_{\mathrm{P}}$", 0.62, 0.03),
    ]:
        ax2.axhline(level, color=COLOR_FG, linestyle=":", alpha=0.25, linewidth=1)
        ax2.plot(dist, level, "v", color=COLOR_SECONDARY, markersize=9, zorder=6)
        ax2.annotate(
            f"{name} = {dist:.1f} m",
            xy=(dist, level),
            xytext=(dist * xfac, level + yoff),
            fontsize=9,
            color=COLOR_SECONDARY,
            arrowprops={"arrowstyle": "->", "lw": 0.9, "color": COLOR_SECONDARY},
        )
    ax2.set_ylabel("STI", color=COLOR_TERTIARY)
    ax2.set_ylim(0.1, 0.75)

    handles = [pts_spl, line_spl, mark_4m, line_sti]
    ax.legend(
        handles, [str(h.get_label()) for h in handles], loc="upper right", fontsize=9
    )
    save_figure(output_dir, "open_plan_decay.png")
    plt.close()


def generate_rectangular_room_modes(output_dir: str) -> None:
    """Mode ladder and modal density of Long's 7 x 5 x 3 m example room.

    One concept: where the eigenfrequencies of a rectangular room sit, which
    family each belongs to, and where the Schroeder frequency ends the modal
    regime.
    """
    print("Generating rectangular_room_modes...")
    from phonometry import room

    # Long, Architectural Acoustics 2nd ed., Table 8.1 (printed p. 325).
    result = room.room_modes(
        (7.0, 5.0, 3.0),
        max_frequency=200.0,
        speed_of_sound=344.0,
        reverberation_time=0.8,
    )
    result.plot(language=_LANG)
    plt.gcf().set_size_inches(10, 6.5)
    plt.tight_layout()
    save_figure(output_dir, "rectangular_room_modes.svg")
    plt.close()


def generate_restaurant_crowd_noise(output_dir: str) -> None:
    """Restaurant self-noise against occupancy for three absorption areas.

    One concept: the crowd generates its own background, and only absorption
    keeps it below the level at which cross-table conversation fails.
    """
    print("Generating restaurant_crowd_noise...")
    from phonometry import room

    # Long, Chapter 17 (printed pp. 665-666): a hard room of about 20 metric
    # sabins, the same room with a partly absorptive ceiling, and with the
    # full alpha 0.9 ceiling of his 13.7 x 13.7 m example (+170 sabins).
    result = room.crowd_noise([20.0, 95.0, 190.0], distance=1.2)
    ax = result.plot(language=_LANG)
    ax.set_xlim(1.0, 20.0)
    plt.gcf().set_size_inches(10, 6)
    plt.tight_layout()
    save_figure(output_dir, "restaurant_crowd_noise.svg")
    plt.close()


def generate_image_source_reflectogram(output_dir: str) -> None:
    """Image-source reflectogram: the synthetic RIR as reflections by order."""
    print("Generating image_source_reflectogram...")
    from phonometry import room

    dims = (7.0, 5.0, 3.0)
    res = room.image_source_rir(
        dims, (2.0, 1.6, 1.5), (5.2, 3.4, 1.7), 0.12, fs=48000, max_order=10
    )
    times = np.asarray(res.times) * 1e3  # ms
    amp = np.asarray(res.amplitudes)
    orders = np.asarray(res.orders)
    direct = float(np.max(np.abs(amp)))
    level = 20.0 * np.log10(np.maximum(np.abs(amp), 1e-30) / direct)
    dist = np.asarray(res.distances)
    d0 = float(dist[int(np.argmin(dist))])
    envelope = 20.0 * np.log10(np.maximum(d0 / dist, 1e-30))

    window = times <= 120.0
    fig, ax = plt.subplots(figsize=(10, 6))
    env_sort = np.argsort(times[window])
    ax.plot(
        times[window][env_sort],
        envelope[window][env_sort],
        color=COLOR_GRID,
        linestyle="--",
        linewidth=1.2,
        label=r"$1/r$ spreading envelope",
        zorder=1,
    )
    is_direct = orders == 0
    refl = window & ~is_direct
    sc = ax.scatter(
        times[refl],
        level[refl],
        c=orders[refl],
        cmap="viridis",
        s=18,
        alpha=0.85,
        zorder=3,
        label="Reflections (image sources)",
    )
    d = window & is_direct
    ax.vlines(times[d], -60.0, level[d], color=COLOR_PRIMARY, linewidth=2.0, zorder=4)
    ax.plot(
        times[d],
        level[d],
        "o",
        color=COLOR_PRIMARY,
        ms=9,
        zorder=5,
        label="Direct sound (order 0)",
    )

    cbar = fig.colorbar(sc, ax=ax, pad=0.02)
    cbar.set_label("Reflection order")
    ax.set_xlabel("Arrival time [ms]")
    ax.set_ylabel("Reflection level re direct [dB]")
    ax.set_title(
        "Image-Source Room Impulse Response: a 7 × 5 × 3 m room (order ≤ 10)", pad=12
    )
    ax.set_xlim(0.0, 120.0)
    ax.set_ylim(-60.0, 5.0)
    ax.grid(color=COLOR_GRID, linestyle="--", alpha=0.5)
    ax.set_axisbelow(True)
    ax.legend(loc="upper right", fontsize=9)
    ax.text(
        0.015,
        0.03,
        "each reflection is a mirror image of the source;\n"
        r"amplitude = product of wall reflection factors / ($4\pi r$)",
        transform=ax.transAxes,
        va="bottom",
        ha="left",
        fontsize=8.5,
        color=COLOR_FG,
        # The late reflections reach the floor of the plot, so the stems of
        # the last few land in the corner the note sits in: the chip backs it
        # and the zorder puts both above them.
        zorder=6,
        bbox={
            "boxstyle": "round,pad=0.4",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
    )
    plt.tight_layout()
    save_figure(output_dir, "image_source_reflectogram.svg")
    plt.close()


def generate_reverberation_models(output_dir: str) -> None:
    """Sabine/Eyring/Millington/Fitzroy/Arau reverberation time over octaves."""
    print("Generating reverberation_models...")
    from phonometry import environment, room

    bands = [125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0]
    # A 10 x 7 x 3.5 m room (V = 245 m3, S = 259 m2) with a strongly anisotropic
    # absorption distribution: a very absorptive floor/ceiling pair (carpet plus
    # an acoustic ceiling) against hard end walls and lightly treated side walls.
    # This is where the axial models (Fitzroy, Arau-Puchades) part company with
    # the isotropic Sabine and Eyring estimates.
    alpha_x = [0.06, 0.07, 0.08, 0.09, 0.10, 0.10]  # hard end walls
    alpha_y = [0.12, 0.14, 0.16, 0.18, 0.20, 0.20]  # lightly treated side walls
    alpha_z = [0.30, 0.50, 0.65, 0.78, 0.82, 0.80]  # carpet + acoustic ceiling
    m = environment.air_power_attenuation_per_m(
        bands, temperature_c=20.0, relative_humidity_percent=50.0
    )
    res = room.reverberation_time_models(
        (10.0, 7.0, 3.5),
        (alpha_x, alpha_y, alpha_z),
        air_attenuation_per_m=m,
        frequencies=bands,
    )

    x = np.arange(len(bands))
    _fig, ax = plt.subplots(figsize=(10, 6.2))
    styles = [
        ("Sabine", res.sabine, COLOR_SECONDARY, "s", 1.8),
        ("Eyring", res.eyring, COLOR_TERTIARY, "^", 1.8),
        ("Millington-Sette", res.millington_sette, "#9467bd", "v", 1.8),
        ("Fitzroy", res.fitzroy, "#ff7f0e", "D", 1.8),
        ("Arau-Puchades", res.arau_puchades, COLOR_PRIMARY, "o", 2.6),
    ]
    for label, curve, color, marker, lw in styles:
        ax.plot(
            x,
            curve,
            color=color,
            linewidth=lw,
            marker=marker,
            markersize=6,
            label=label,
            zorder=5,
        )

    ax.set_xticks(x)
    ax.set_xticklabels([f"{int(b)}" for b in bands])
    ax.set_xlabel(LABEL_FREQ_HZ)
    ax.set_ylabel(r"Reverberation time $T$ [s]")
    ax.set_title("Reverberation-time prediction models", pad=12)
    ax.set_ylim(bottom=0.0)
    ax.grid(color=COLOR_GRID, linestyle="--", alpha=0.5, zorder=0)
    ax.set_axisbelow(True)
    ax.legend(loc="upper right", fontsize=9)

    info = [
        "room 10 × 7 × 3.5 m",
        "$V$ = 245 m³, $S$ = 259 m²",
        "anisotropic: absorptive floor/ceiling",
        "$c_0$ = 343 m/s, air at 20 °C / 50 % RH",
    ]
    ax.text(
        0.015,
        0.03,
        "\n".join(info),
        transform=ax.transAxes,
        va="bottom",
        ha="left",
        fontsize=11,
        color=COLOR_FG,
        bbox={
            "boxstyle": "round,pad=0.5",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
    )
    plt.tight_layout()
    save_figure(output_dir, "reverberation_models.svg")
    plt.close()


def generate_image_source_plan(output_dir: str) -> None:
    """Plan view of the image-source lattice of the reflectogram example.

    The 7 x 5 x 3 m room with its source and receiver, and every image up
    to third order coloured by reflection order over the mirror-room grid.
    One concept: where the reflections of the reflectogram actually come
    from.
    """
    print("Generating image_source_plan...")
    from phonometry import room

    res = room.image_source_rir(
        (7.0, 5.0, 3.0),
        (2.0, 1.6, 1.5),
        (5.2, 3.4, 1.7),
        0.3,
        fs=16000,
        max_order=3,
    )
    _fig, ax = plt.subplots(figsize=(10, 6.6))
    res.plot_geometry(ax=ax, language=_LANG)
    plt.tight_layout()
    save_figure(output_dir, "image_source_plan.svg")
    plt.close()


def generate_open_plan_line_geometry(output_dir: str) -> None:
    """The open-plan measurement line to scale.

    Six microphones from 2 m to 16 m across the workstations with the
    distraction and privacy distances marked. One concept: the single
    line every ISO 3382-3 quantity comes from.
    """
    print("Generating open_plan_line_geometry...")
    from phonometry import room

    _fig, ax = plt.subplots(figsize=(10, 4.6))
    room.plot_open_plan_geometry(
        [2.0, 4.0, 6.0, 8.0, 12.0, 16.0],
        ax=ax,
        rd=6.5,
        rp=13.0,
        language=_LANG,
    )
    plt.tight_layout()
    save_figure(output_dir, "open_plan_line_geometry.svg")
    plt.close()


def generate_enclosed_space_absorption(output_dir: str) -> None:
    """EN 12354-6: absorption area and reverberation time of a room."""
    print("Generating enclosed_space_absorption.png...")
    from phonometry import room
    from phonometry.room.enclosed_space_absorption import _OCTAVE_BANDS

    # A 5 x 4 x 3 m office (60 m3): hard plaster walls and floor; the ceiling is
    # either bare plaster or lined with an absorbing acoustic tile.
    volume = 60.0
    plaster = [0.02, 0.03, 0.03, 0.04, 0.05, 0.05, 0.05]
    tile = [0.15, 0.35, 0.65, 0.85, 0.90, 0.90, 0.85]
    walls_floor = [(54.0, plaster), (20.0, plaster)]  # walls + floor
    bare = room.enclosed_space_reverberation(
        [*walls_floor, (20.0, plaster)], volume, air_condition="20C_50-70"
    )
    treated = room.enclosed_space_reverberation(
        [*walls_floor, (20.0, tile)], volume, air_condition="20C_50-70"
    )

    _fig, (ax_a, ax_t) = plt.subplots(1, 2, figsize=(12.5, 5.4))
    freq = _OCTAVE_BANDS
    labels = [f"{f:g}" if f < 1000 else f"{f / 1000:g}k" for f in freq]

    for res, colour, name in (
        (bare, COLOR_SECONDARY, "bare ceiling"),
        (treated, COLOR_PRIMARY, "acoustic ceiling"),
    ):
        ax_a.semilogx(freq, res.absorption_area, color=colour, marker="o", label=name)
        ax_t.semilogx(
            freq, res.reverberation_time, color=colour, marker="o", label=name
        )
    # Absorption area climbs to the right and reverberation time falls, so the
    # free corner is not the same one on the two panels: on the left the
    # treated ceiling ends its rise under a box in the upper right.
    for ax, ylab, title, corner in (
        (
            ax_a,
            "Equivalent absorption area $A$ [m²]",
            "Absorption area (Formula 1)",
            "upper left",
        ),
        (
            ax_t,
            "Reverberation time $T$ [s]",
            "Reverberation time (Formula 5)",
            "upper right",
        ),
    ):
        ax.set_xticks(freq)
        ax.set_xticklabels(labels)
        # The scale keeps labelling its own minor ticks between the bands
        # (2×10², 3×10², ...) unless told not to, and they land on 250 and 500.
        ax.xaxis.set_minor_formatter(mticker.NullFormatter())
        ax.set_xlabel("Octave-band centre frequency [Hz]")
        ax.set_ylabel(ylab)
        ax.set_title(title, pad=10)
        ax.set_ylim(bottom=0.0)
        ax.grid(which="both", color=COLOR_GRID, linestyle="-", alpha=0.4)
        ax.set_axisbelow(True)
        ax.legend(loc=corner)

    plt.tight_layout()
    save_figure(output_dir, "enclosed_space_absorption.png")
    plt.close()


def _room_criteria_axis(ax: Axes, bands: np.ndarray) -> None:
    """The shared octave-band axis of the two noise-criteria panels.

    The right limit is wider than the automatic margin so the family labels,
    which stand outside the last band, have room for their offset and for a
    chip where one is needed.
    """
    ax.set_xscale("log")
    ax.set_xlim(bands[0] / 1.4, bands[-1] * 1.65)
    ax.set_xticks(list(bands))
    ax.set_xticklabels([f"{f:g}" for f in bands], rotation=45, ha="right")
    ax.set_xlabel("Octave-band center frequency [Hz]")
    ax.set_ylabel("Octave-band sound pressure level [dB]")
    ax.grid(which="both", axis="y", color=COLOR_GRID, linestyle="-", alpha=0.4)
    ax.set_axisbelow(True)
    ax.legend(loc="upper right")


def generate_room_noise_criteria(output_dir: str) -> None:
    """ANSI S12.2-2019: NC tangency rating and RC Mark II classification."""
    print("Generating room_noise_criteria.png...")
    from phonometry import room
    from phonometry.room import NC_CURVE_LEVELS, NC_OCTAVE_BANDS_HZ, NC_RATINGS

    # A ventilation-dominated room spectrum: the low-frequency bands rise well
    # above the sloped RC reference (a rumble tag under RC Mark II) while the
    # mid bands set the NC tangency.
    spectrum = np.array([62.0, 62.0, 59.0, 57.0, 52.0, 42.0, 35.0, 29.0, 24.0, 19.0])
    nc = room.noise_criterion(spectrum)
    rc = room.room_criterion(spectrum)

    _fig, (ax_nc, ax_rc) = plt.subplots(1, 2, figsize=(12.5, 5.6))

    # How a curve of either family is named, at the right-hand end of its own
    # line. Offset clear of the point rather than sitting on it: the measured
    # series and the reference series both end on the last band, and their
    # markers are 6 pt across, so a label anchored there has a marker over its
    # first digit, and the chip that answers that would hide the marker
    # instead. Seven points puts the whole box past the marker, and
    # _room_criteria_axis leaves the margin it needs on the right.
    family_label = {
        "xytext": (7, 0),
        "textcoords": _OFFSET_POINTS,
        "fontsize": 7,
        "color": "#999999",
        "va": "center",
    }

    # --- Left: NC curves + tangency rating. ---
    for row, idx in zip(NC_CURVE_LEVELS, NC_RATINGS, strict=True):
        ax_nc.plot(NC_OCTAVE_BANDS_HZ, row, color=COLOR_GRID, lw=0.8, zorder=1)
        ax_nc.annotate(
            f"{idx:.0f}",
            (NC_OCTAVE_BANDS_HZ[-1], row[-1]),
            **family_label,
        )
    ax_nc.plot(
        NC_OCTAVE_BANDS_HZ,
        spectrum,
        "o-",
        color=COLOR_PRIMARY,
        zorder=3,
        label="Measured",
    )
    gov = spectrum[NC_OCTAVE_BANDS_HZ == nc.governing_frequency][0]
    ax_nc.plot(
        [nc.governing_frequency],
        [gov],
        "D",
        color=COLOR_SECONDARY,
        ms=9,
        zorder=4,
        label=f"Tangent @ {nc.governing_frequency:g} Hz",
    )
    ax_nc.set_title(f"Noise Criteria: tangency method   NC-{nc.rating:g}", pad=10)
    _room_criteria_axis(ax_nc, NC_OCTAVE_BANDS_HZ)

    # --- Right: RC Mark II family, reference + rumble/hiss tolerances. ---
    ref = rc.reference_curve
    low = NC_OCTAVE_BANDS_HZ <= 500.0
    high = NC_OCTAVE_BANDS_HZ >= 1000.0
    # The Table D.1 family, mirroring the NC family on the left: constant
    # -5 dB/octave keyed to the 1 kHz value, with the 55 dB low-frequency
    # floor flattening the 16/31.5 Hz end of RC-25 to RC-30.
    # The family label stands off the right-hand end of its own line, which
    # reads cleanly -- except on the one curve the reference series is drawn
    # along, where the reference line runs the length of the digits. That one
    # gets the chip; the rest have nothing behind them to hide.
    chip = {
        "boxstyle": "round,pad=0.3",
        "facecolor": COLOR_PANEL,
        "edgecolor": COLOR_GRID,
    }
    for index in range(25, 51, 5):
        family = room.rc_curve(float(index))
        ax_rc.plot(NC_OCTAVE_BANDS_HZ, family, color=COLOR_GRID, lw=0.8, zorder=1)
        struck = index == int(rc.rating)
        ax_rc.annotate(
            f"{index:d}",
            (NC_OCTAVE_BANDS_HZ[-1], family[-1]),
            zorder=6 if struck else 3,
            bbox=chip if struck else None,
            **family_label,
        )
    ax_rc.annotate(
        "55 dB floor\n(16 Hz = 31.5 Hz)",
        xy=(22.0, 55.0),
        xytext=(70.0, 66.0),
        fontsize=8,
        color=COLOR_FG,
        ha="left",
        zorder=6,
        bbox={
            "boxstyle": "round,pad=0.4",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
        arrowprops={"arrowstyle": "->", "color": COLOR_FG, "lw": 0.9},
    )
    ax_rc.plot(
        NC_OCTAVE_BANDS_HZ,
        ref,
        "s--",
        color="#7f7f7f",
        zorder=2,
        label=f"Reference RC-{rc.rating}",
    )
    ax_rc.fill_between(
        NC_OCTAVE_BANDS_HZ[low],
        ref[low],
        ref[low] + 5.0,
        zorder=0,
        color=theme_fill("#ff7f0e", ax_rc),
        label="Rumble tol. (+5 dB)",
    )
    ax_rc.fill_between(
        NC_OCTAVE_BANDS_HZ[high],
        ref[high],
        ref[high] + 3.0,
        zorder=0,
        color=theme_fill(COLOR_PRIMARY, ax_rc),
        label="Hiss tol. (+3 dB)",
    )
    ax_rc.plot(
        NC_OCTAVE_BANDS_HZ,
        spectrum,
        "o-",
        color=COLOR_PRIMARY,
        zorder=3,
        label="Measured",
    )
    ax_rc.set_title(f"Room Criteria Mark II   {rc.label}", pad=10)
    _room_criteria_axis(ax_rc, NC_OCTAVE_BANDS_HZ)

    plt.tight_layout()
    save_figure(output_dir, "room_noise_criteria.png")
    plt.close()


def generate_nc_blind_spot(output_dir: str) -> None:
    """Two rooms with the same NC rating and opposite spectral character."""
    print("Generating nc_blind_spot...")
    from phonometry import room
    from phonometry.room import NC_CURVE_LEVELS, NC_OCTAVE_BANDS_HZ, NC_RATINGS

    # Two ANSI/ASA S12.2 spectra built to touch the NC-40 curve at one band
    # each: a duct-rumble room tangent at 125 Hz, and a diffuser-hiss room
    # tangent at 4 kHz. Both rate NC-40; nothing in the NC number separates
    # them, and the RC Mark II tag does it in one letter.
    rumbly = np.array([66.0, 64.0, 62.0, 56.0, 48.0, 40.0, 34.0, 28.0, 24.0, 19.0])
    hissy = np.array([52.0, 52.0, 50.0, 46.0, 43.0, 39.0, 35.0, 34.0, 38.0, 34.0])
    cases = (
        ("Duct rumble", rumbly, COLOR_PRIMARY, "o-"),
        ("Diffuser hiss", hissy, COLOR_SECONDARY, "s-"),
    )
    nc_left = room.noise_criterion(rumbly)

    _fig, (ax_nc, ax_rc) = plt.subplots(1, 2, figsize=(12.5, 5.6))

    # --- Left: one NC label for two spectra. ---
    for row, idx in zip(NC_CURVE_LEVELS, NC_RATINGS, strict=True):
        ax_nc.plot(NC_OCTAVE_BANDS_HZ, row, color=COLOR_GRID, lw=0.8, zorder=1)
        ax_nc.annotate(
            f"{idx:.0f}",
            (NC_OCTAVE_BANDS_HZ[-1], row[-1]),
            fontsize=7,
            color="#999999",
            va="center",
        )
    for label, spectrum, color, style in cases:
        nc = room.noise_criterion(spectrum)
        ax_nc.plot(
            NC_OCTAVE_BANDS_HZ,
            spectrum,
            style,
            color=color,
            zorder=3,
            label=f"{label} (tangent at {nc.governing_frequency:g} Hz)",
        )
        gov = spectrum[NC_OCTAVE_BANDS_HZ == nc.governing_frequency][0]
        ax_nc.plot(
            [nc.governing_frequency],
            [gov],
            "D",
            color=color,
            ms=10,
            mec=COLOR_FG,
            mew=0.8,
            zorder=4,
        )
    ax_nc.set_title(f"One rating: NC-{nc_left.rating:g} for both rooms", pad=10)

    # --- Right: the deviation from each room's own RC reference curve. ---
    # The tag rule read directly: +5 dB at and below 500 Hz, +3 dB at and
    # above 1 kHz (clause D.3), drawn as one step threshold.
    threshold = np.where(NC_OCTAVE_BANDS_HZ <= 500.0, 5.0, 3.0)
    ax_rc.step(
        NC_OCTAVE_BANDS_HZ,
        threshold,
        where="mid",
        color=COLOR_FG,
        lw=1.4,
        ls="--",
        zorder=2,
        label="Tag threshold (D.3): +5 / +3 dB",
    )
    ax_rc.fill_between(
        NC_OCTAVE_BANDS_HZ,
        threshold,
        17.0,
        step="mid",
        zorder=0,
        color=theme_fill(COLOR_TERTIARY, ax_rc),
    )
    ax_rc.axhline(0.0, color=COLOR_GRID, lw=1.0, zorder=1)
    for label, spectrum, color, style in cases:
        rc = room.room_criterion(spectrum)
        ax_rc.plot(
            NC_OCTAVE_BANDS_HZ,
            spectrum - rc.reference_curve,
            style,
            color=color,
            zorder=3,
            label=f"{label}: {rc.label}",
        )
    ax_rc.set_ylim(-17.0, 17.0)
    ax_rc.set_title("Two ratings: the RC Mark II tag reads the character", pad=10)

    for axis in (ax_nc, ax_rc):
        axis.set_xscale("log")
        axis.set_xticks(list(NC_OCTAVE_BANDS_HZ))
        axis.set_xticklabels(
            [f"{f:g}" for f in NC_OCTAVE_BANDS_HZ], rotation=45, ha="right"
        )
        axis.set_xlabel("Octave-band center frequency [Hz]")
        axis.grid(which="both", axis="y", color=COLOR_GRID, linestyle="-", alpha=0.4)
        axis.set_axisbelow(True)
        axis.legend(loc="upper right", fontsize=9)
    ax_nc.set_ylabel("Octave-band sound pressure level [dB]")
    ax_rc.set_ylabel("Level minus the room's own RC curve [dB]")
    ax_rc.legend(loc="lower left", fontsize=9)

    plt.tight_layout()
    save_figure(output_dir, "nc_blind_spot.svg")
    plt.close()


def generate_steady_state_field(output_dir: str) -> None:
    """Bies steady-state room field: direct, reverberant, total and rc."""
    print("Generating steady_state_field...")
    from phonometry import room

    # A 90 dB re 1 pW source in a 12 x 8 x 4 m workshop (S = 352 m^2) with a
    # mean Sabine absorption of 0.15: the total level follows the 1/r^2 direct
    # field close in and flattens onto the reverberant plateau beyond rc.
    field = room.steady_state_field(
        sound_power_level=90.0,
        surface_area=352.0,
        mean_absorption=0.15,
    )
    field.plot(language=_LANG)
    plt.gcf().set_size_inches(10, 6)
    plt.tight_layout()
    save_figure(output_dir, "steady_state_field.svg")
    plt.close()


def generate_room_parameters_bands(output_dir: str) -> None:
    """ISO 3382: per-band EDT/T20/T30 and C50/C80 of a synthetic room IR."""
    print("Generating room_parameters_bands...")
    from phonometry import room

    # A synthetic room impulse response with a frequency-dependent decay:
    # octave-band noise carriers whose T60 falls from 1.4 s at 125 Hz to
    # 0.7 s at 4 kHz, the classic behaviour of a furnished, treated room.
    fs = 48000
    rng = np.random.default_rng(3382)
    t = np.arange(int(1.6 * fs)) / fs
    t60 = {125.0: 1.4, 250.0: 1.25, 500.0: 1.1, 1000.0: 1.0, 2000.0: 0.85, 4000.0: 0.7}
    ir = np.zeros_like(t)
    for fc, t60_band in t60.items():
        sos = scipy_signal.butter(
            4,
            [fc / np.sqrt(2.0), fc * np.sqrt(2.0)],
            btype="bandpass",
            fs=fs,
            output="sos",
        )
        carrier = scipy_signal.sosfilt(sos, rng.standard_normal(t.size))
        ir += carrier * np.exp(-3.0 * np.log(10.0) / t60_band * t)
    res = room.room_parameters(ir, fs)
    res.plot(language=_LANG)
    plt.gcf().set_size_inches(12.5, 5.4)
    plt.tight_layout()
    save_figure(output_dir, "room_parameters_bands.svg")
    plt.close()


#: The one-third-octave bands of the chapel's published row, 100 Hz to 5 kHz.
_CHAPEL_BANDS = (100, 125, 160, 200, 250, 315, 400, 500, 630, 800,
                 1000, 1250, 1600, 2000, 2500, 3150, 4000, 5000)  # fmt: skip
#: The published row S1-Do_R1 of the St. Nicholas Chapel deposit's workbook
#: (``Nikolauskapelle_Source1_Results_20260205.xlsx``, sheet "Parameters"),
#: as tests/room/test_room_nikolauskapelle_oracle.py transcribes it.
_CHAPEL_PUBLISHED = {
    "EDT": (3.3121, 3.4835, 4.6281, 4.2371, 4.3389, 3.8817, 3.6988, 3.8547, 4.4786,
            4.9678, 3.8599, 3.4878, 2.5415, 2.6911, 2.2371, 1.7814, 1.4736, 1.198),
    "T20": (4.3325, 4.4211, 4.2996, 4.7631, 4.944, 4.9925, 4.7133, 4.7381, 4.649,
            4.5321, 4.533, 4.1439, 3.8006, 3.3868, 2.8327, 2.4767, 1.9659, 1.5017),
    "T30": (4.7058, 4.7348, 4.4475, 4.6511, 4.6734, 4.8526, 4.7217, 4.8584, 4.7744,
            4.6152, 4.4409, 4.1049, 3.8218, 3.3945, 2.9959, 2.4781, 2.0283, 1.5823),
    "C50": (-0.8857, -1.6775, -1.1019, -0.8407, -2.4858, -1.0162, 0.0553, -0.7639,
            -2.097, 0.0628, -1.4394, 0.3681, 1.4292, 1.7993, 1.1941, 1.1194, 2.5834,
            4.6042),
    "C80": (-0.36, -0.8159, -1.2315, -0.1926, -1.8477, 0.7525, 0.9272, -0.171, -1.5149,
            0.9836, 0.023, 1.7805, 2.8353, 3.2893, 3.2199, 2.5758, 4.344, 6.177),
}  # fmt: skip


def generate_room_parameters_chapel(output_dir: str) -> None:
    """ISO 3382-1 on a measured chapel, against the values its authors published.

    The omnidirectional channel of the St. Nicholas Chapel impulse response
    committed under tests/data/audio/nikolauskapelle/ (CC BY 4.0, attribution
    on the page and in that folder's README), through ``room_parameters`` in
    one-third octaves and the result's own ``.plot()``; the deposit's
    published EDT, T20, T30, C50 and C80 are drawn over it as open markers.
    One concept: the library's per-band parameters land on the published ones.
    """
    print("Generating room_parameters_chapel...")
    from pathlib import Path

    from phonometry import room

    npz = (
        Path(__file__).resolve().parents[2]
        / "tests/data/audio/nikolauskapelle/s1_do_r1_w.npz"
    )
    with np.load(npz) as data:
        ir, fs = data["w"].astype(np.float64), int(data["fs"])
    chapel = room.room_parameters(ir, fs, limits=(100.0, 5000.0), fraction=3)
    ax_times, ax_clarity = chapel.plot(language=_LANG)
    plt.gcf().set_size_inches(12.5, 6.8)

    positions = np.arange(len(_CHAPEL_BANDS), dtype=np.float64)
    # The bars of the plot sit at these offsets, EDT, T20 and T30 left to right.
    for offset, name in ((-0.27, "EDT"), (0.0, "T20"), (0.27, "T30")):
        ax_times.plot(
            positions + offset,
            _CHAPEL_PUBLISHED[name],
            linestyle="none",
            marker="o",
            markersize=4.5,
            markerfacecolor="none",
            markeredgecolor=COLOR_FG,
            markeredgewidth=1.1,
            label="Published, FH Aachen" if name == "EDT" else None,
            zorder=5,
        )
    for name, color in (("C50", COLOR_TERTIARY), ("C80", COLOR_QUATERNARY)):
        ax_clarity.plot(
            positions,
            _CHAPEL_PUBLISHED[name],
            linestyle="none",
            marker="o",
            markersize=6,
            markerfacecolor="none",
            markeredgecolor=color,
            markeredgewidth=1.3,
            label=f"{name} published",
            zorder=5,
        )
    ax_times.legend(loc="upper right", fontsize="small", ncols=4)
    ax_clarity.legend(loc="upper left", fontsize="small", ncols=2)
    plt.tight_layout()
    save_figure(output_dir, "room_parameters_chapel.svg")
    plt.close()


def generate_reverberation_model_absorption(output_dir: str) -> None:
    """Sabine, Eyring and Millington-Sette against the mean absorption.

    The single axis along which the first three models differ. One concept:
    why Sabine survives at low absorption and breaks at high.
    """
    print("Generating reverberation_model_absorption...")
    from phonometry import room

    # The 8 x 5 x 3 m shoebox of the guide's section 1 (V = 120 m3, S = 158 m2).
    volume, area = 120.0, 158.0
    alpha = np.linspace(0.02, 0.99, 240)
    sabine = np.array(
        [float(room.sabine_reverberation_time(volume, [(area, a)])) for a in alpha]
    )
    eyring = np.array(
        [float(room.eyring_reverberation_time(volume, [(area, a)])) for a in alpha]
    )
    millington = np.array(
        [
            float(room.millington_sette_reverberation_time(volume, [(area, a)]))
            for a in alpha
        ]
    )

    _fig, (top, bottom) = plt.subplots(
        2, 1, figsize=(10, 7.4), sharex=True, gridspec_kw={"height_ratios": [2.0, 1.0]}
    )

    # Sabine's stated domain is a mean absorption up to about 0.2.
    for ax in (top, bottom):
        ax.axvspan(0.2, 1.0, color=theme_fill(COLOR_SECONDARY, ax), zorder=0)
        ax.grid(color=COLOR_GRID, linestyle="--", alpha=0.5, zorder=0)
        ax.set_axisbelow(True)

    top.semilogy(
        alpha, sabine, color=COLOR_SECONDARY, linewidth=2.2, label="Sabine", zorder=5
    )
    top.semilogy(
        alpha,
        eyring,
        color=COLOR_TERTIARY,
        linewidth=2.2,
        linestyle="--",
        label="Eyring",
        zorder=5,
    )
    top.semilogy(
        alpha,
        millington,
        color="#9467bd",
        linewidth=1.4,
        linestyle=":",
        label="Millington-Sette",
        zorder=6,
    )
    top.set_ylabel(r"Reverberation time $T$ [s]")
    top.set_ylim(0.02, 4.0)
    top.set_title("Model behaviour against the mean absorption", pad=12)
    top.legend(loc="upper right", fontsize=9)
    top.annotate(
        "Sabine stays finite:\n0.12 s at " + r"$\alpha = 1$",
        xy=(0.99, float(sabine[-1])),
        xytext=(0.66, 0.55),
        textcoords="axes fraction",
        fontsize=9,
        color=COLOR_FG,
        arrowprops={"arrowstyle": "->", "color": COLOR_FG, "lw": 1.0},
    )
    top.annotate(
        "Eyring falls to zero",
        xy=(0.99, float(eyring[-1])),
        xytext=(0.60, 0.10),
        textcoords="axes fraction",
        fontsize=9,
        color=COLOR_FG,
        arrowprops={"arrowstyle": "->", "color": COLOR_FG, "lw": 1.0},
    )

    departure = 100.0 * (eyring / sabine - 1.0)
    bottom.plot(alpha, departure, color=COLOR_TERTIARY, linewidth=2.2, zorder=5)
    for mark in (0.2, 0.5, 0.9):
        value = float(np.interp(mark, alpha, departure))
        bottom.plot([mark], [value], "o", color=COLOR_FG, ms=5, zorder=6)
        bottom.annotate(
            f"{_fmt_minus(value, '.0f')} %",
            xy=(mark, value),
            xytext=(mark + 0.02, value + 9.0),
            fontsize=9,
            color=COLOR_FG,
        )
    bottom.set_xlabel(r"Mean absorption coefficient $\bar\alpha$")
    bottom.set_ylabel("Departure from\nSabine [%]")
    bottom.set_xlim(0.0, 1.0)
    bottom.set_ylim(-85.0, 12.0)

    info = [
        "room 8 × 5 × 3 m",
        "$V$ = 120 m³, $S$ = 158 m²",
        "uniform absorption, no air term",
        "shaded: outside Sabine's domain",
    ]
    bottom.text(
        0.015,
        0.06,
        "\n".join(info),
        transform=bottom.transAxes,
        va="bottom",
        ha="left",
        fontsize=9,
        color=COLOR_FG,
        bbox={
            "boxstyle": "round,pad=0.4",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
    )
    plt.tight_layout()
    save_figure(output_dir, "reverberation_model_absorption.svg")
    plt.close()


def generate_enclosed_space_air_term(output_dir: str) -> None:
    """EN 12354-6 air term: six climate profiles and two room volumes.

    One concept: the air absorption is a volume effect, so the frequency
    threshold and the volume threshold of clause 4.3 are one rule.
    """
    print("Generating enclosed_space_air_term...")
    from phonometry import room
    from phonometry.room.enclosed_space_absorption import (
        _AIR_ATTENUATION,
        _OCTAVE_BANDS,
    )

    freq = np.asarray(_OCTAVE_BANDS)
    soft = [0.15] * freq.size  # a plausible ordinary room, per band
    hall_area, hall_volume = 1000.0, 2000.0

    _fig, (left, right) = plt.subplots(1, 2, figsize=(12.6, 5.4))

    still = room.enclosed_space_reverberation([(hall_area, soft)], hall_volume)
    colours = series_colors(len(_AIR_ATTENUATION))
    for colour, name in zip(colours, _AIR_ATTENUATION, strict=True):
        humid = room.enclosed_space_reverberation(
            [(hall_area, soft)], hall_volume, air_condition=name
        )
        left.loglog(
            freq,
            humid.absorption_area - still.absorption_area,
            color=colour,
            marker="o",
            markersize=4,
            linewidth=1.8,
            label=name.replace("C_", " °C, ") + " % RH",
        )
    left.set_ylabel(r"Air term $A_{\mathrm{air}} = 4mV(1-\psi)$ [m²]")
    left.set_title(r"Six climate profiles, $V$ = 2000 m³", pad=10)
    left.legend(loc="upper left", fontsize=8)

    styles = (
        (60.0, 94.0, COLOR_PRIMARY, "60 m³ office"),
        (2000.0, 1000.0, COLOR_SECONDARY, "2000 m³ hall"),
    )
    for volume, area, colour, label in styles:
        conditions: tuple[tuple[Literal["20C_50-70"] | None, str], ...] = (
            (None, "-"),
            ("20C_50-70", "--"),
        )
        for condition, dash in conditions:
            res = room.enclosed_space_reverberation(
                [(area, soft)], volume, air_condition=condition
            )
            suffix = " (no air)" if condition is None else " (20 °C, 50-70 %)"
            right.semilogx(
                freq,
                res.reverberation_time,
                dash,
                color=colour,
                marker="o",
                markersize=4,
                linewidth=1.8,
                label=label + suffix,
            )
    right.set_ylabel(r"Reverberation time $T$ [s]")
    right.set_ylim(bottom=0.0)
    right.set_title("The same absorption in two volumes", pad=10)
    right.legend(loc="lower left", fontsize=8)
    right.annotate(
        "−42 % at 8 kHz",
        xy=(8000.0, 1.24),
        # In the gap between the two rooms, not on the office pair. The two
        # office curves lie on top of each other at 0.67 s, so a box set at
        # that height covers the 1 kHz point of both at once, and 1 kHz is
        # the band the note beside it is about. Between the pairs the panel
        # is empty from 1.8 to 4.5 kHz, and the pointer has less far to go to
        # the 8 kHz end it names.
        xytext=(0.66, 0.57),
        textcoords="axes fraction",
        fontsize=9,
        color=COLOR_FG,
        zorder=6,
        bbox={
            "boxstyle": "round,pad=0.4",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
        arrowprops={"arrowstyle": "->", "color": COLOR_FG, "lw": 1.0},
    )
    right.annotate(
        "−1.7 % at 1 kHz",
        xy=(1000.0, 0.67),
        xytext=(0.05, 0.62),
        textcoords="axes fraction",
        fontsize=9,
        color=COLOR_FG,
        arrowprops={"arrowstyle": "->", "color": COLOR_FG, "lw": 1.0},
    )

    for ax in (left, right):
        format_frequency_axis(
            ax, float(freq[0]), float(freq[-1]), minor=None, language=_LANG
        )
        ax.set_xlabel(LABEL_FREQ_HZ)
        ax.grid(which="both", color=COLOR_GRID, linestyle="--", alpha=0.45)
        ax.set_axisbelow(True)
    plt.tight_layout()
    save_figure(output_dir, "enclosed_space_air_term.svg")
    plt.close()


def generate_enclosed_space_objects(output_dir: str) -> None:
    """EN 12354-6 Annex E: the object term and the volume-displacement psi.

    One concept: the objects' own absorption dominates, and the object
    fraction contributes a separate, constant few per cent.
    """
    print("Generating enclosed_space_objects...")
    from phonometry import room
    from phonometry.room.enclosed_space_absorption import _OCTAVE_BANDS

    freq = np.asarray(_OCTAVE_BANDS)
    n = freq.size
    # EN 12354-6 Annex E: a 4.54 x 2.73 x 2.40 m room, V = 29.75 m3, with the
    # annex's 1 kHz coefficients held across the band set.
    surfaces = [
        (12.39, [0.05] * n),
        (12.39, [0.02] * n),
        (10.90, [0.04] * n),
        (10.90, [0.04] * n),
        (6.55, [0.04] * n),
        (6.55, [0.04] * n),
    ]
    volumes = [0.15, 0.60, 0.05, 0.05, 0.65, 0.65]  # Annex E case 2
    objects = room.hard_object_absorption(volumes)
    psi = float(room.object_fraction(volumes, 29.75))

    bare = room.enclosed_space_reverberation(surfaces, 29.75, air_condition="20C_50-70")
    absorbing = room.enclosed_space_reverberation(
        surfaces, 29.75, objects=objects, air_condition="20C_50-70"
    )
    furnished = room.enclosed_space_reverberation(
        surfaces, 29.75, objects=objects, object_fraction=psi, air_condition="20C_50-70"
    )

    dry = room.enclosed_space_reverberation(surfaces, 29.75)
    air = bare.absorption_area - dry.absorption_area
    surface_area = dry.absorption_area
    objects_area = absorbing.absorption_area - bare.absorption_area

    _fig, (left, right) = plt.subplots(1, 2, figsize=(12.6, 5.4))
    x = np.arange(n)
    width = 0.38
    left.bar(
        x - width / 2,
        surface_area,
        width,
        color=COLOR_PRIMARY,
        label="surfaces",
        zorder=3,
    )
    left.bar(
        x - width / 2,
        air,
        width,
        bottom=surface_area,
        color=COLOR_MUTED,
        label="air",
        zorder=3,
    )
    left.bar(x + width / 2, surface_area, width, color=COLOR_PRIMARY, zorder=3)
    left.bar(
        x + width / 2, air, width, bottom=surface_area, color=COLOR_MUTED, zorder=3
    )
    left.bar(
        x + width / 2,
        objects_area,
        width,
        bottom=surface_area + air,
        color=COLOR_TERTIARY,
        label="objects (Formula 4)",
        zorder=3,
    )
    for centre, text in ((x - width / 2, "bare"), (x + width / 2, "furnished")):
        left.text(
            float(centre[0]),
            0.12,
            text,
            rotation=90,
            fontsize=8,
            ha="center",
            va="bottom",
            color=COLOR_FG,
            zorder=5,
        )
    left.set_xticks(x)
    left.set_xticklabels([f"{f:g}" if f < 1000 else f"{f / 1000:g}k" for f in freq])
    left.set_xlabel("Octave-band centre frequency [Hz]")
    left.set_ylabel("Equivalent absorption area $A$ [m²]")
    left.set_title("Where the absorption comes from", pad=10)
    left.legend(loc="upper left", fontsize=9)

    right.semilogx(
        freq,
        bare.reverberation_time,
        color=COLOR_SECONDARY,
        marker="o",
        markersize=4,
        linewidth=2.0,
        label="bare",
    )
    right.semilogx(
        freq,
        absorbing.reverberation_time,
        color=COLOR_TERTIARY,
        marker="s",
        markersize=4,
        linewidth=2.0,
        label=r"furnished, $\psi$ = 0 (absorption only)",
    )
    right.semilogx(
        freq,
        furnished.reverberation_time,
        color=COLOR_PRIMARY,
        marker="^",
        markersize=4,
        linewidth=2.0,
        label=rf"furnished, $\psi$ = {psi:.3f}",
    )
    right.set_xlabel(LABEL_FREQ_HZ)
    right.set_ylabel(r"Reverberation time $T$ [s]")
    right.set_ylim(bottom=0.0)
    right.set_title("The volume the objects displace", pad=10)
    right.legend(loc="lower left", fontsize=9)
    format_frequency_axis(
        right, float(freq[0]), float(freq[-1]), minor=None, language=_LANG
    )
    right.annotate(
        rf"the gap is $\psi$ alone: {100.0 * psi:.1f} %",
        xy=(1000.0, float(furnished.reverberation_time[3])),
        xytext=(0.30, 0.72),
        textcoords="axes fraction",
        fontsize=9,
        color=COLOR_FG,
        arrowprops={"arrowstyle": "->", "color": COLOR_FG, "lw": 1.0},
    )

    for ax in (left, right):
        ax.grid(which="both", color=COLOR_GRID, linestyle="--", alpha=0.45, zorder=0)
        ax.set_axisbelow(True)
    plt.tight_layout()
    save_figure(output_dir, "enclosed_space_objects.svg")
    plt.close()


def _specular_decay_time(res: object, window: float = 0.004) -> float:
    """Initial slope of the reverberant energy density of an image-source run.

    The estimator the conformance suite uses for the Eyring check: histogram
    the exact reflection table into ``window``-second bins and fit the -1 to
    -20 dB part of the resulting energy decay. Unlike a T30 read from the
    sampled RIR it does not depend on ``max_order``, because it only uses the
    first tenth of a second of arrivals.
    """
    times = np.asarray(res.times)  # type: ignore[attr-defined]
    amp = np.atleast_1d(np.asarray(res.amplitudes))  # type: ignore[attr-defined]
    if amp.ndim == 2:
        amp = amp[0]
    edges = np.arange(0.0, float(times.max()), window)
    energy, _ = np.histogram(times, bins=edges, weights=amp**2)
    centres = 0.5 * (edges[:-1] + edges[1:])
    good = energy > 0.0
    level = 10.0 * np.log10(np.where(good, energy, 1.0) / energy[good][0])
    band = good & (level <= -1.0) & (level >= -20.0)
    return float(-60.0 / np.polyfit(centres[band], level[band], 1)[0])


def generate_image_source_order_convergence(output_dir: str) -> None:
    """T30 of the synthetic RIR against the reflection-order cut-off.

    One concept: ``max_order`` is a time horizon, and the completeness rule
    is a floor rather than a convergence criterion.
    """
    print("Generating image_source_order_convergence...")
    from phonometry import room

    # The guide's own room: 7 x 5 x 3 m, V = 105 m3, S = 142 m2, alpha = 0.12.
    orders = np.arange(8, 62, 2)
    t30_acc = []
    images = []
    for order in orders:
        res = room.image_source_rir(
            (7.0, 5.0, 3.0),
            (2.0, 1.6, 1.5),
            (5.2, 3.4, 1.7),
            0.12,
            fs=48000,
            max_order=int(order),
        )
        params = room.room_parameters(res.ir, res.fs, limits=None)
        t30_acc.append(float(params.t30[0]))
        images.append(float(room.audible_image_count(int(order))))
    t30 = np.asarray(t30_acc)
    eyring = float(room.eyring_reverberation_time(105.0, [(142.0, 0.12)]))

    _fig, ax = plt.subplots(figsize=(10, 6.2))
    ax.axhspan(
        0.9 * eyring, 1.1 * eyring, color=theme_fill(COLOR_TERTIARY, ax), zorder=0
    )
    ax.axhline(
        eyring,
        color=COLOR_TERTIARY,
        linestyle="--",
        linewidth=1.8,
        label=f"Eyring, {eyring:.2f} s",
        zorder=4,
    )
    ax.plot(
        orders,
        t30,
        color=COLOR_PRIMARY,
        marker="o",
        markersize=5,
        linewidth=2.0,
        label="T30 from the synthetic RIR",
        zorder=5,
    )
    # A response that ends before its decay is 10 dB past the -35 dB end of
    # T30 has no T30: the low orders are left out of the line and counted.
    fitted = np.isfinite(t30)
    first_order = int(orders[fitted][0])
    crossing = float(np.interp(eyring, t30[fitted], orders[fitted]))
    ax.plot([crossing], [eyring], "o", color=COLOR_SECONDARY, ms=8, zorder=6)
    ax.annotate(
        f"crosses Eyring at order {crossing:.0f}\nand keeps rising",
        xy=(crossing, eyring),
        xytext=(0.06, 0.50),
        textcoords="axes fraction",
        fontsize=9,
        color=COLOR_FG,
        arrowprops={"arrowstyle": "->", "color": COLOR_FG, "lw": 1.0},
    )
    ax.set_xlabel("Reflection-order cut-off  max_order")
    ax.set_ylabel(r"Fitted $T_{30}$ [s]")
    ax.set_title("The image lattice is a time horizon", pad=12)
    ax.grid(color=COLOR_GRID, linestyle="--", alpha=0.5, zorder=0)
    ax.set_axisbelow(True)
    ax.legend(loc="upper left", fontsize=9)

    count = ax.twinx()
    count.plot(
        orders, images, color=COLOR_MUTED, linestyle=":", linewidth=1.6, zorder=3
    )
    count.set_yscale("log")
    count.set_ylabel("Audible images", color=COLOR_MUTED)
    count.tick_params(axis="y", colors=COLOR_MUTED)

    info = [
        r"room 7 × 5 × 3 m, $\alpha$ = 0.12",
        r"$V$ = 105 m³, $S$ = 142 m², $f_{\mathrm{s}}$ = 48 kHz",
        "shaded: ±10 % around Eyring",
        f"under order {first_order} the response ends less than 45 dB down: no T30",
    ]
    ax.text(
        0.985,
        0.04,
        "\n".join(info),
        transform=ax.transAxes,
        va="bottom",
        ha="right",
        fontsize=9,
        color=COLOR_FG,
        bbox={
            "boxstyle": "round,pad=0.4",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
    )
    plt.tight_layout()
    save_figure(output_dir, "image_source_order_convergence.svg")
    plt.close()


def generate_image_source_anisotropy(output_dir: str) -> None:
    """Specular decay against room elongation, at constant volume.

    One concept: where the image-source model leaves the diffuse-field
    estimate it is validated against.
    """
    print("Generating image_source_anisotropy...")
    from phonometry import room

    volume, alpha = 105.0, 0.12
    side = volume ** (1.0 / 3.0)
    # Four source/receiver pairs per room, as fractions of each dimension, so
    # one unlucky pair cannot set the curve.
    pairs = (
        ((0.28, 0.32, 0.50), (0.74, 0.68, 0.57)),
        ((0.20, 0.55, 0.42), (0.80, 0.30, 0.62)),
        ((0.35, 0.20, 0.55), (0.62, 0.80, 0.40)),
        ((0.15, 0.70, 0.35), (0.85, 0.45, 0.65)),
    )
    ratios = np.array([1.0, 1.5, 2.0, 3.0, 4.0, 5.0, 6.0])
    specular_acc, eyring_acc = [], []
    for ratio in ratios:
        lx = side * ratio ** (2.0 / 3.0)
        ly = side * ratio ** (-1.0 / 3.0)
        area = 2.0 * (2.0 * lx * ly + ly * ly)
        eyring_acc.append(
            float(room.eyring_reverberation_time(volume, [(area, alpha)]))
        )
        runs = []
        for source, receiver in pairs:
            res = room.image_source_rir(
                (lx, ly, ly),
                (lx * source[0], ly * source[1], ly * source[2]),
                (lx * receiver[0], ly * receiver[1], ly * receiver[2]),
                alpha,
                fs=48000,
                max_order=60,
            )
            runs.append(_specular_decay_time(res))
        specular_acc.append(float(np.mean(runs)))
    specular = np.asarray(specular_acc)
    eyring = np.asarray(eyring_acc)

    _fig, ax = plt.subplots(figsize=(10, 6.2))
    ax.fill_between(
        ratios,
        0.9 * eyring,
        1.1 * eyring,
        color=theme_fill(COLOR_TERTIARY, ax),
        zorder=0,
        label=r"$\pm$ 10 % around Eyring",
    )
    ax.plot(
        ratios,
        eyring,
        color=COLOR_TERTIARY,
        linestyle="--",
        linewidth=2.0,
        marker="s",
        markersize=5,
        label="Eyring (diffuse field)",
        zorder=5,
    )
    ax.plot(
        ratios,
        specular,
        color=COLOR_PRIMARY,
        linewidth=2.2,
        marker="o",
        markersize=6,
        label="specular (image source)",
        zorder=6,
    )
    for ratio, value, reference in zip(ratios, specular, eyring, strict=True):
        if ratio in (1.0, 3.0, 6.0):
            offset = -0.16 if ratio >= 5.0 else 0.11
            # Beside the point it names, on the left, where the curves are
            # not. At the first ratio the panel edge is nearer than that: the
            # label sat half outside, its chip drawn across the left spine and
            # breaking the frame for its own height, so that one is pulled in
            # far enough for the box to clear the spine.
            beside = ratio - (0.14 if ratio == ratios[0] else 0.32)
            ax.annotate(
                f"×{value / reference:.2f}",
                xy=(ratio, value),
                xytext=(beside, value + offset),
                fontsize=9,
                color=COLOR_FG,
                zorder=7,
                bbox={
                    "boxstyle": "round,pad=0.3",
                    "facecolor": COLOR_PANEL,
                    "edgecolor": COLOR_GRID,
                },
            )
    ax.set_xlabel(r"Room elongation  $L_x : L_y = L_z$")
    ax.set_ylabel(r"Reverberation time [s]")
    ax.set_title("Where the specular decay leaves the diffuse-field estimate", pad=12)
    ax.set_ylim(bottom=0.0)
    ax.grid(color=COLOR_GRID, linestyle="--", alpha=0.5, zorder=0)
    ax.set_axisbelow(True)
    ax.legend(loc="upper left", fontsize=9)

    info = [
        r"$V$ = 105 m³ and mean $\alpha$ = 0.12 held fixed",
        "cube (1:1) through a 6:1 corridor",
        "mean of 4 source-receiver pairs, max_order = 60",
    ]
    ax.text(
        0.985,
        0.04,
        "\n".join(info),
        transform=ax.transAxes,
        va="bottom",
        ha="right",
        fontsize=9,
        color=COLOR_FG,
        bbox={
            "boxstyle": "round,pad=0.4",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
    )
    plt.tight_layout()
    save_figure(output_dir, "image_source_anisotropy.svg")
    plt.close()


def generate_image_source_bands(output_dir: str) -> None:
    """Per-band image-source decay, with and without the air term.

    One concept: what the banded branch of ``image_source_rir`` produces,
    and how small the air loss is in a small room.
    """
    print("Generating image_source_bands...")
    from phonometry import environment, room

    freqs = [250.0, 500.0, 1000.0, 2000.0, 4000.0]
    alpha = np.array([[0.10, 0.15, 0.25, 0.40, 0.50]] * 6)
    m = environment.air_power_attenuation_per_m(
        freqs, temperature_c=20.0, relative_humidity_percent=50.0
    )

    _fig, ax = plt.subplots(figsize=(10, 6.2))
    colours = series_colors(len(freqs))
    for attenuation, dash, tag in ((0.0, "-", ""), (m, "--", " (with air)")):
        banded = room.image_source_rir(
            (7.0, 5.0, 3.0),
            (2.0, 1.6, 1.5),
            (5.2, 3.4, 1.7),
            alpha,
            fs=48000,
            max_order=60,
            frequencies=freqs,
            air_attenuation_per_m=attenuation,
        )
        for row, freq, colour in zip(banded.ir, freqs, colours, strict=True):
            decay = room.decay_curve(row, banded.fs)
            time, level = decay.times, decay.levels
            label = f"{freq:g} Hz{tag}" if not tag else None
            ax.plot(
                time, level, dash, color=colour, linewidth=1.8, label=label, zorder=5
            )
    ax.set_xlim(0.0, 1.6)
    ax.set_ylim(-60.0, 3.0)
    ax.set_xlabel("Time [s]")
    ax.set_ylabel("Level re steady state [dB]")
    ax.set_title("Per-band decay: solid without air, dashed with air", pad=12)
    ax.grid(color=COLOR_GRID, linestyle="--", alpha=0.5, zorder=0)
    ax.set_axisbelow(True)
    ax.legend(loc="upper right", fontsize=9)

    info = [
        "room 7 × 5 × 3 m, max_order = 60",
        r"wall $\alpha$ 0.10 → 0.50 with frequency",
        "air at 20 °C / 50 % RH: −0.4 % of T30 at 250 Hz,",
        "−4.4 % at 4 kHz",
    ]
    ax.text(
        0.015,
        0.04,
        "\n".join(info),
        transform=ax.transAxes,
        va="bottom",
        ha="left",
        fontsize=9,
        color=COLOR_FG,
        # The high bands decay into this corner, so four of the curves cross
        # the note. It had the chip and not the zorder, which is the case the
        # reader loses: the curves were drawn over the box and its text alike.
        zorder=6,
        bbox={
            "boxstyle": "round,pad=0.4",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
    )
    plt.tight_layout()
    save_figure(output_dir, "image_source_bands.svg")
    plt.close()


def generate_room_proportion_modes(output_dir: str) -> None:
    """Mode ladders of three rooms of the same volume: degeneracy, counted.

    One concept: proportion decides how many *distinct* frequencies a room
    has, which is why a cube is the worst listening room.
    """
    print("Generating room_proportion_modes...")
    from phonometry import room

    volume = 105.0
    half = (volume / 2.0) ** (1.0 / 3.0)
    bolt = (volume / (1.0 * 1.4 * 1.9)) ** (1.0 / 3.0)
    shapes = (
        ("cube", (volume ** (1.0 / 3.0),) * 3),
        ("2 : 1 : 1", (2.0 * half, half, half)),
        ("Bolt 1 : 1.4 : 1.9", (bolt, 1.4 * bolt, 1.9 * bolt)),
    )
    family = {
        "axial": COLOR_SECONDARY,
        "tangential": COLOR_TERTIARY,
        "oblique": COLOR_PRIMARY,
    }

    _fig, axes = plt.subplots(
        4,
        1,
        figsize=(10.5, 7.6),
        sharex=True,
        gridspec_kw={"height_ratios": [1, 1, 1, 1.5]},
    )
    for ax, (name, dims) in zip(axes[:3], shapes, strict=True):
        modes = room.room_modes(dims, max_frequency=200.0)
        freqs = np.asarray(modes.frequencies)
        kinds = np.asarray(modes.kinds)
        for kind, colour in family.items():
            sel = kinds == kind
            ax.vlines(freqs[sel], 0.0, 1.0, color=colour, linewidth=1.4)
        distinct = int(np.unique(np.round(freqs, 1)).size)
        gap = float(np.max(np.diff(np.unique(np.round(freqs, 1)))))
        ax.set_ylim(0.0, 1.0)
        ax.set_yticks([])
        ax.set_ylabel(
            f"{name}\n{dims[0]:.2f} × {dims[1]:.2f} × {dims[2]:.2f} m",
            fontsize=9,
            rotation=0,
            ha="right",
            va="center",
        )
        ax.text(
            0.99,
            0.82,
            f"{freqs.size} modes, {distinct} distinct "
            f"frequencies; largest gap {gap:.1f} Hz",
            transform=ax.transAxes,
            ha="right",
            va="top",
            fontsize=9,
            color=COLOR_FG,
            bbox={
                "boxstyle": "round,pad=0.3",
                "facecolor": COLOR_PANEL,
                "edgecolor": COLOR_GRID,
            },
        )

    spacing = axes[3]
    for (name, dims), style in zip(shapes, ("-", "--", ":"), strict=True):
        modes = room.room_modes(dims, max_frequency=200.0)
        unique = np.unique(np.round(np.asarray(modes.frequencies), 1))
        spacing.step(
            unique[1:], np.diff(unique), style, where="post", linewidth=1.8, label=name
        )
    spacing.set_xlabel(LABEL_FREQ_HZ)
    spacing.set_ylabel("Spacing to the next\ndistinct mode [Hz]")
    spacing.set_xlim(0.0, 200.0)
    spacing.grid(color=COLOR_GRID, linestyle="--", alpha=0.5, zorder=0)
    spacing.set_axisbelow(True)
    spacing.legend(loc="upper right", fontsize=9)

    from matplotlib.lines import Line2D

    handles = [
        Line2D([], [], color=colour, linewidth=2.0, label=kind)
        for kind, colour in family.items()
    ]
    axes[0].legend(handles=handles, loc="upper left", fontsize=8, ncol=3)
    axes[0].set_title("Three rooms of 105 m³, modes up to 200 Hz", pad=10)
    plt.tight_layout()
    save_figure(output_dir, "room_proportion_modes.svg")
    plt.close()


def generate_steady_state_directivity(output_dir: str) -> None:
    """The steady-state field against Q and against absorption.

    One concept: Q moves the crossover, absorption moves the plateau, and
    neither does the other's job.
    """
    print("Generating steady_state_directivity...")
    from phonometry import room

    grid = np.logspace(-1.0, 1.3, 240)
    _fig, (left, right) = plt.subplots(1, 2, figsize=(12.6, 5.6), sharey=True)

    colours = series_colors(4)
    for colour, q in zip(colours, (1.0, 2.0, 4.0, 8.0), strict=True):
        field = room.steady_state_field(
            sound_power_level=90.0,
            surface_area=352.0,
            mean_absorption=0.15,
            distances=grid,
            directivity=q,
        )
        left.semilogx(
            field.distances,
            field.total,
            color=colour,
            linewidth=2.0,
            label=rf"$Q$ = {q:g}  ($r_{{\mathrm{{c}}}}$ = "
            rf"{field.critical_distance:.2f} m)",
            zorder=5,
        )
        left.axvline(
            field.critical_distance,
            color=colour,
            linestyle=":",
            linewidth=1.2,
            zorder=3,
        )
    left.set_title(r"$Q$ moves $r_{\mathrm{c}}$, not the plateau", pad=10)
    left.legend(loc="upper right", fontsize=9)

    for colour, absorption in zip(
        colours[::2].tolist() + [colours[3]], (0.05, 0.15, 0.35), strict=True
    ):
        field = room.steady_state_field(
            sound_power_level=90.0,
            surface_area=352.0,
            mean_absorption=absorption,
            distances=grid,
            directivity=2.0,
        )
        right.semilogx(
            field.distances,
            field.total,
            color=colour,
            linewidth=2.0,
            label=rf"$\bar\alpha$ = {absorption:g}  ($R$ = "
            f"{field.room_constant:.0f} m²)",
            zorder=5,
        )
    right.set_title(r"Absorption moves the plateau, not the direct field", pad=10)
    right.legend(loc="upper right", fontsize=9)
    right.annotate(
        r"10.1 dB = $10\,\mathrm{lg}(R_2/R_1)$",
        xy=(8.0, 73.2),
        xytext=(0.06, 0.22),
        textcoords="axes fraction",
        fontsize=9,
        color=COLOR_FG,
        arrowprops={"arrowstyle": "->", "color": COLOR_FG, "lw": 1.0},
    )

    for ax in (left, right):
        ax.set_xlabel("Distance from source [m]")
        ax.grid(which="both", color=COLOR_GRID, linestyle="--", alpha=0.45, zorder=0)
        ax.set_axisbelow(True)
    left.set_ylabel("Sound pressure level [dB]")

    info = "12 × 8 × 4 m workshop, $S$ = 352 m², $L_W$ = 90 dB re 1 pW"
    left.text(
        0.015,
        0.04,
        info,
        transform=left.transAxes,
        va="bottom",
        ha="left",
        fontsize=9,
        color=COLOR_FG,
        bbox={
            "boxstyle": "round,pad=0.4",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
    )
    plt.tight_layout()
    save_figure(output_dir, "steady_state_directivity.svg")
    plt.close()


def generate_decay_signatures(output_dir: str) -> None:
    """Three decay shapes and the three diagnoses read off them.

    One concept: what a curvature above 10 % and a collapsed EDT look like.
    """
    print("Generating decay_signatures...")
    from phonometry import room

    fs = 48000
    rng = np.random.default_rng(3382)
    span = np.arange(int(4.0 * fs)) / fs

    def envelope(t60: float) -> np.ndarray:
        return np.asarray(np.exp(-6.0 * np.log(10.0) / t60 * span))

    noise = rng.standard_normal(span.size)
    tail = noise * np.sqrt(envelope(1.0))
    early = tail.copy()
    amplitude = np.sqrt(6.0 * float(np.sum(tail**2)) / 8.0)
    for k, index in enumerate(np.linspace(0, int(0.025 * fs), 8).astype(int)):
        early[index] += amplitude * 0.85**k * (1.0 if k % 2 == 0 else -1.0)

    cases = (
        ("single slope", tail, "T20 = T30, curvature ~ 0"),
        (
            "coupled volume",
            noise * np.sqrt(0.98 * envelope(0.6) + 0.02 * envelope(2.5)),
            "T30 > T20: report both",
        ),
        ("strong early energy", early, "EDT ≪ T30: a dry seat"),
    )

    _fig, axes = plt.subplots(1, 3, figsize=(13.2, 4.8), sharey=True)
    for ax, (name, signal, verdict) in zip(axes, cases, strict=True):
        res = room.room_parameters(signal, fs, limits=None)
        decay = room.decay_curve(signal, fs)
        time, level = decay.times, decay.levels
        ax.plot(time, level, color=COLOR_PRIMARY, linewidth=1.8, zorder=5)
        for edge, colour in (
            (-5.0, COLOR_TERTIARY),
            (-25.0, COLOR_TERTIARY),
            (-35.0, COLOR_SECONDARY),
        ):
            ax.axhline(edge, color=colour, linestyle=":", linewidth=1.0, zorder=3)
        ax.set_xlim(0.0, 3.0)
        ax.set_ylim(-60.0, 3.0)
        ax.set_xlabel("Time [s]")
        ax.set_title(name, pad=10)
        ax.grid(color=COLOR_GRID, linestyle="--", alpha=0.5, zorder=0)
        ax.set_axisbelow(True)
        summary = (
            f"EDT {float(res.edt[0]):.2f} s\n"
            f"T20 {float(res.t20[0]):.2f} s\n"
            f"T30 {float(res.t30[0]):.2f} s\n"
            f"$C$ = {_fmt_minus(float(res.curvature[0]), '.0f')} %"
            f"\n{verdict}"
        )
        ax.text(
            0.97,
            0.95,
            summary,
            transform=ax.transAxes,
            ha="right",
            va="top",
            fontsize=9,
            color=COLOR_FG,
            bbox={
                "boxstyle": "round,pad=0.4",
                "facecolor": COLOR_PANEL,
                "edgecolor": COLOR_GRID,
            },
        )
    axes[0].set_ylabel("Level re steady state [dB]")
    plt.tight_layout()
    save_figure(output_dir, "decay_signatures.svg")
    plt.close()


def generate_decay_range_bias(output_dir: str) -> None:
    """What the noise floor moves in a decay time, against the decay range.

    One concept: a flagged T20 stands 35 dB over the noise and a T30 45 dB, as
    ISO 3382-1:2009, 5.3.2 asks, a narrow band is asked for more, and what a
    flagged value still carries in each.
    """
    print("Generating decay_range_bias...")
    import math
    import warnings

    from phonometry import room

    fs = 16000
    draws = 24
    samples = round(3.0 * fs)
    envelope = 10.0 ** (-3.0 * np.arange(samples) / fs)
    targets = np.arange(35.5, 64.0, 2.0)

    def parameters(
        record: np.ndarray, limits: tuple[float, float], fraction: int
    ) -> "room.RoomAcousticsResult":
        with warnings.catch_warnings():
            # The sweep reaches noise floors the advisories speak of.
            warnings.simplefilter("ignore", room.RoomAcousticsWarning)
            return room.room_parameters(record, fs, limits=limits, fraction=fraction)

    def held(result: "room.RoomAcousticsResult") -> float:
        ranges = result.decay_range
        return math.nan if ranges is None else float(ranges[0])

    def shifts(
        centre: float, fraction: int
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        # Per noise level and record: the decay range the result reports,
        # and the shift of the flagged T20 and T30 against the same record
        # without noise, in percent (NaN where the flag is false).
        limits = (0.9 * centre, 1.1 * centre)
        ranges = np.empty((targets.size, draws))
        t20 = np.full((targets.size, draws), np.nan)
        t30 = np.full((targets.size, draws), np.nan)
        for draw in range(draws):
            rng = np.random.default_rng(3382 + draw)
            clean = np.concatenate(
                [np.zeros(round(0.05 * fs)), rng.standard_normal(samples) * envelope]
            )
            noise = rng.standard_normal(clean.size)
            peak = float(np.max(np.abs(clean)))
            quiet = parameters(clean, limits, fraction)
            # One run with the noise 60 dB under the peak of the record says
            # how far the band's own decay range sits from that figure.
            probe = parameters(clean + 1e-3 * peak * noise, limits, fraction)
            offset = held(probe) - 60.0
            for row, target in enumerate(targets):
                gain = peak * 10.0 ** (-(target - offset) / 20.0)
                res = parameters(clean + gain * noise, limits, fraction)
                ranges[row, draw] = held(res)
                if res.t20_valid[0]:
                    t20[row, draw] = 100.0 * (
                        float(res.t20[0]) / float(quiet.t20[0]) - 1.0
                    )
                if res.t30_valid[0]:
                    t30[row, draw] = 100.0 * (
                        float(res.t30[0]) / float(quiet.t30[0]) - 1.0
                    )
        return ranges.mean(axis=1), t20, t30

    fig, axes = plt.subplots(1, 2, figsize=(12.5, 5.6), sharey=True)
    panels = (
        (axes[0], 1000.0, 1, "1 kHz octave", (35.0, 45.0)),
        (axes[1], 100.0, 3, "100 Hz one-third octave", (45.4, 51.4)),
    )
    for ax, centre, fraction, title, needed in panels:
        ranges, t20, t30 = shifts(centre, fraction)
        for values, colour, marker, label in (
            (t20, COLOR_PRIMARY, "o", "T20"),
            (t30, COLOR_SECONDARY, "s", "T30"),
        ):
            # A level enters once half the records are flagged there; near
            # its threshold a decay time is withheld in the others.
            flagged = np.sum(np.isfinite(values), axis=1) >= draws // 2
            ax.fill_between(
                ranges[flagged],
                np.nanmin(values[flagged], axis=1),
                np.nanmax(values[flagged], axis=1),
                color=colour,
                lw=0.0,
                alpha=theme_fill_alpha(colour, ax),
                zorder=2,
            )
            ax.plot(
                ranges[flagged],
                np.nanmean(values[flagged], axis=1),
                color=colour,
                marker=marker,
                markersize=5,
                linewidth=2.0,
                label=label,
                zorder=5,
            )
        for level in (-5.0, 5.0):
            ax.axhline(level, color=COLOR_TERTIARY, linestyle="-.", linewidth=1.3)
        for limit, label, colour in (
            (needed[0], "flag T20", COLOR_PRIMARY),
            (needed[1], "flag T30", COLOR_SECONDARY),
        ):
            ax.axvline(limit, color=colour, linestyle="--", linewidth=1.3, zorder=4)
            ax.annotate(
                label,
                xy=(limit, -11.6),
                xytext=(-2.0, 0.0),
                textcoords=_OFFSET_POINTS,
                rotation=90,
                fontsize=8,
                ha="right",
                va="bottom",
                color=COLOR_FG,
            )
        ax.set_xlim(32.0, 65.0)
        ax.set_ylim(-12.0, 12.0)
        ax.set_xlabel("decay_range [dB]")
        ax.set_title(title, pad=8)
        ax.grid(color=COLOR_GRID, linestyle="--", alpha=0.5, zorder=0)
        ax.set_axisbelow(True)
    axes[0].set_ylabel("Shift of the decay time by the noise [%]")
    axes[1].legend(loc="upper right", fontsize=9)
    axes[0].text(
        0.98,
        0.96,
        "24 records of decaying noise, $T$ = 1.0 s\n"
        "line: mean of the flagged; band: all of them\n"
        "dash-dotted: the 5 % JND",
        transform=axes[0].transAxes,
        va="top",
        ha="right",
        fontsize=9,
        color=COLOR_FG,
        bbox={
            "boxstyle": "round,pad=0.4",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
    )
    fig.suptitle("What the noise floor moves in a flagged decay time")
    plt.tight_layout()
    save_figure(output_dir, "decay_range_bias.svg")
    plt.close()


def generate_decay_filter_limits(output_dir: str) -> None:
    """The T20 a band filter lets through, against the product B T.

    One concept: why ISO 3382-2:2008, 7.3 asks B T > 16 of the forward
    analysis and B T > 4 of the time-reversed one.
    """
    print("Generating decay_filter_limits...")
    import warnings

    from phonometry import room

    fs = 48000
    products = (2.0, 2.5, 3.0, 4.0, 5.0, 6.0, 8.0, 11.0, 16.0, 23.0, 32.0)

    def damped_mode(fc: float, t60: float, phase: float) -> np.ndarray:
        # A tone at the band centre whose energy falls 60 dB in t60, after
        # 50 ms of silence: the decay of one room mode, known in closed form.
        t = np.arange(round(max(3.0 * t60, 0.5) * fs)) / fs
        tone = np.sin(2.0 * np.pi * fc * t + phase) * 10.0 ** (-3.0 * t / t60)
        return np.concatenate([np.zeros(round(0.05 * fs)), tone])

    def worst_error(fc: float, fraction: int, product: float, technique: str) -> float:
        # The largest error over 16 starting phases of the tone, in percent:
        # the reading depends on where in its cycle the mode starts, and 64
        # phases move no point by more than 0.05 of a percent.
        t60 = product / float(room.filter_bandwidth(fc, fraction))
        errors = []
        for phase in np.arange(16) * np.pi / 16.0:
            with warnings.catch_warnings():
                # The sweep goes below the limit on purpose.
                warnings.simplefilter("ignore", room.RoomAcousticsWarning)
                res = room.room_parameters(
                    damped_mode(fc, t60, phase),
                    fs,
                    limits=(0.9 * fc, 1.1 * fc),
                    fraction=fraction,
                    decay_filtering=cast(
                        "Literal['time_reversed', 'forward']", technique
                    ),
                )
            errors.append(100.0 * abs(float(res.t20[0]) / t60 - 1.0))
        return max(errors)

    _fig, ax = plt.subplots(figsize=(10, 6.2))
    ax.axhspan(
        1e-4,
        5.0,
        color=theme_fill(COLOR_TERTIARY, ax),
        label="within the 5 % just noticeable difference",
        zorder=0,
    )
    series = (
        ("forward", 1, 125.0, COLOR_SECONDARY, "-", "o", "Forward, 125 Hz octave"),
        (
            "forward",
            3,
            100.0,
            COLOR_SECONDARY,
            "--",
            "s",
            "Forward, 100 Hz one-third octave",
        ),
        (
            "time_reversed",
            1,
            125.0,
            COLOR_PRIMARY,
            "-",
            "o",
            "Time-reversed, 125 Hz octave",
        ),
        (
            "time_reversed",
            3,
            100.0,
            COLOR_PRIMARY,
            "--",
            "s",
            "Time-reversed, 100 Hz one-third octave",
        ),
    )
    for technique, fraction, fc, colour, style, marker, label in series:
        errors = [worst_error(fc, fraction, product, technique) for product in products]
        ax.plot(
            products,
            errors,
            color=colour,
            linestyle=style,
            marker=marker,
            markersize=5,
            linewidth=2.0,
            label=label,
            zorder=5,
        )
    # Each label stands where no curve crosses it: under the curves at 4,
    # between the two families at 16.
    for limit, label, colour, foot in (
        (4.0, "$B\\,T$ > 4: time-reversed", COLOR_PRIMARY, 0.003),
        (16.0, "$B\\,T$ > 16: forward", COLOR_SECONDARY, 3.0),
    ):
        ax.axvline(limit, color=colour, linestyle=":", linewidth=1.4, zorder=4)
        ax.annotate(
            label,
            xy=(limit, foot),
            xytext=(-3.0, 0.0),
            textcoords=_OFFSET_POINTS,
            rotation=90,
            fontsize=8.5,
            ha="right",
            va="bottom",
            color=COLOR_FG,
        )
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(1.8, 36.0)
    ax.set_ylim(0.002, 1000.0)
    ax.set_xticks([2, 3, 4, 5, 6, 8, 11, 16, 23, 32])
    ax.xaxis.set_major_formatter(mticker.FormatStrFormatter("%d"))
    ax.xaxis.set_minor_formatter(mticker.NullFormatter())
    ax.set_xlabel("Bandwidth times reverberation time  $B\\,T$")
    ax.set_ylabel("Error of T20, either sign [%]")
    ax.set_title("What the band filter leaves of a short decay", pad=12)
    ax.grid(color=COLOR_GRID, linestyle="--", alpha=0.5, zorder=0)
    ax.set_axisbelow(True)
    ax.legend(loc="upper right", fontsize=9)
    plt.tight_layout()
    save_figure(output_dir, "decay_filter_limits.svg")
    plt.close()


def generate_window_before_filtering(output_dir: str) -> None:
    """Two impulses in a narrow band, split after and before the filter.

    One concept: why ISO 3382-1:2009, A.3.4 cuts the time windows on the
    broadband response and filters each part alone.
    """
    print("Generating window_before_filtering...")
    from phonometry import room
    from phonometry.filters import OctaveFilterBank

    fs = 48000
    lead = round(0.05 * fs)
    split = lead + round(0.05 * fs)
    response = np.zeros(round(1.5 * fs))
    response[lead] = 1.0
    response[lead + round(0.1 * fs)] = 0.5
    time_ms = 1000.0 * (np.arange(response.size) - lead) / fs

    bank = OctaveFilterBank(fs=fs, fraction=3, order=6, limits=[95.0, 105.0])

    def band_signal(x: np.ndarray) -> np.ndarray:
        filtered = bank.filter(x, sigbands=True, calculate_level=False).bands
        assert filtered is not None  # noqa: S101
        return np.asarray(filtered[0])

    # Filtered whole, then split 50 ms after the band signal's own start (its
    # first sample within 20 dB of its peak): the windowing after filtering.
    whole = band_signal(response)
    power = whole**2
    start = int(np.argmax(power >= 0.01 * float(power.max())))
    cut = start + round(0.05 * fs)
    after = 10.0 * np.log10(
        float(np.sum(power[start:cut])) / float(np.sum(power[cut:]))
    )

    # Cut on the broadband response, each part filtered alone (A.3.4): what
    # room_parameters reports.
    early = response.copy()
    early[split:] = 0.0
    late = response.copy()
    late[:split] = 0.0
    res = room.room_parameters(response, fs, limits=(100.0, 101.0), fraction=3)
    before = float(res.c50[0])

    _fig, axes = plt.subplots(2, 1, figsize=(10, 6.6), sharex=True, sharey=True)
    top, bottom = axes
    shown = slice(0, lead + round(0.32 * fs))
    for ax in axes:
        for index in (lead, lead + round(0.1 * fs)):
            ax.axvline(time_ms[index], color=COLOR_MUTED, linewidth=1.6, zorder=2)
        ax.axhline(0.0, color=COLOR_GRID, linewidth=0.8, zorder=1)
        ax.grid(color=COLOR_GRID, linestyle="--", alpha=0.5, zorder=0)
        ax.set_axisbelow(True)
        ax.set_ylabel("Band signal")
        ax.set_yticks([])

    before_start = np.zeros(whole.size, dtype=bool)
    before_start[: start + 1] = True
    top.plot(
        time_ms[shown],
        np.where(before_start, whole, np.nan)[shown],
        color=COLOR_MUTED,
        linewidth=1.6,
        label="before the start: not counted",
        zorder=5,
    )
    early_mask = np.zeros(whole.size, dtype=bool)
    early_mask[start : cut + 1] = True
    top.plot(
        time_ms[shown],
        np.where(early_mask, whole, np.nan)[shown],
        color=COLOR_PRIMARY,
        linewidth=1.8,
        label="counted as early",
        zorder=5,
    )
    late_mask = np.zeros(whole.size, dtype=bool)
    late_mask[cut:] = True
    top.plot(
        time_ms[shown],
        np.where(late_mask, whole, np.nan)[shown],
        color=COLOR_SECONDARY,
        linewidth=1.8,
        label="counted as late",
        zorder=5,
    )
    for index in (start, cut):
        top.axvline(
            time_ms[index], color=COLOR_FG, linestyle=":", linewidth=1.3, zorder=4
        )
    top.set_title(
        "Filtered whole, then split 50 ms after the start of the band signal: "
        f"$C_{{50}}$ = {_fmt_minus(after, '.2f')} dB",
        pad=8,
    )
    top.legend(loc="upper right", fontsize=9)

    bottom.plot(
        time_ms[shown],
        band_signal(early)[shown],
        color=COLOR_PRIMARY,
        linewidth=1.8,
        label="early part, filtered alone: all of it early",
        zorder=5,
    )
    bottom.plot(
        time_ms[shown],
        band_signal(late)[shown],
        color=COLOR_SECONDARY,
        linewidth=1.8,
        label="late part, filtered alone: all of it late",
        zorder=4,
    )
    bottom.set_title(
        "Cut at 50 ms on the broadband response, each part filtered alone: "
        f"$C_{{50}}$ = {_fmt_minus(before, '.2f')} dB",
        pad=8,
    )
    bottom.legend(loc="upper right", fontsize=9)
    bottom.set_xlabel("Time after the direct sound [ms]")
    bottom.set_xlim(-30.0, 300.0)
    peak = 1.25 * float(np.max(np.abs(whole)))
    bottom.set_ylim(-peak, 1.9 * peak)
    for index, label in (
        # On two lines: on one, the label reaches the dotted line that marks
        # the start of the band signal and is struck through by it.
        (lead, "direct\nsound"),
        (lead + round(0.1 * fs), "reflection,\nhalf the pressure"),
    ):
        top.annotate(
            label,
            xy=(time_ms[index], 1.8 * peak),
            xytext=(4.0, 0.0),
            textcoords=_OFFSET_POINTS,
            fontsize=8.5,
            ha="left",
            va="top",
            color=COLOR_FG,
        )
    plt.tight_layout()
    save_figure(output_dir, "window_before_filtering.svg")
    plt.close()


def generate_sound_strength_routes(output_dir: str) -> None:
    """ISO 3382-1 A.2.1: how the free-field reference is obtained, and what G does."""
    print("Generating sound_strength_routes...")
    from phonometry import room

    _fig, axes = plt.subplots(1, 2, figsize=(11.8, 5.2))

    # -- Left: one source, three printed routes to the same reference level.
    #
    # A dodecahedron source of L_W = 100 dB in one octave band, measured
    # three ways. The reverberation room is 200 m3 with a 2.0 s reverberation
    # time, so A = 0.16 * 200 / 2.0 = 16 m2 by Equation (A.6), where the
    # diffuse-field level is L_W + 10 lg(4/A).
    ax = axes[0]
    power_level = 100.0
    absorption_area = 0.16 * 200.0 / 2.0
    diffuse_level = power_level + 10.0 * np.log10(4.0 / absorption_area)
    # The free field at 5 m: the exact spread over a sphere of that radius.
    level_at_5m = power_level - 10.0 * np.log10(4.0 * np.pi * 25.0)

    routes = [
        (
            "anechoic room, 5 m from the source\n$L_{pE,10} = L_{pE,d} + 20\\,\\lg(d/10)$",
            float(room.free_field_reference_level(level_at_5m, 5.0)),
            COLOR_PRIMARY,
        ),
        (
            "reverberation room, $A$ = 16 m$^2$\n"
            "$L_{pE,10} = L_{pE} + 10\\,\\lg(A/S_0) - 37$",
            float(
                room.reverberation_room_reference_level(diffuse_level, absorption_area)
            ),
            COLOR_SECONDARY,
        ),
        (
            "sound power level of the source\n$L_{p,10} = L_W - 31$",
            power_level - room.SOUND_STRENGTH_POWER_OFFSET_DB,
            COLOR_TERTIARY,
        ),
    ]
    exact = power_level - 10.0 * np.log10(4.0 * np.pi * 100.0)

    positions = np.arange(len(routes))[::-1]
    for position, (label, value, colour) in zip(positions, routes, strict=True):
        ax.plot(
            [exact, value], [position, position], color=COLOR_MUTED, lw=1.2, zorder=2
        )
        ax.plot(
            [value], [position], "o", color=colour, markersize=11, zorder=4, label=label
        )
        # The exact free field runs vertically through the middle of the
        # panel, so a readout centred on its marker is cut in two by it.
        # Offset it to the side the marker leaves free, and give it the
        # chip every annotation over a line gets.
        ax.annotate(
            f"{value:.4f} dB",
            xy=(value, position),
            xytext=(-10 if value > exact else 10, 12),
            textcoords=_OFFSET_POINTS,
            ha="right" if value > exact else "left",
            fontsize=9,
            color=COLOR_FG,
            bbox={
                "boxstyle": "round,pad=0.22",
                "facecolor": COLOR_PANEL,
                "edgecolor": COLOR_GRID,
            },
            zorder=6,
        )
    ax.axvline(exact, color=COLOR_FG, ls=":", lw=1.3, zorder=3)
    ax.set_yticks(positions)
    ax.set_yticklabels([label for label, _, _ in routes], fontsize=8.5)
    ax.set_ylim(-1.45, len(routes) - 0.45)
    ax.set_xlim(68.9955, 69.0255)
    ax.set_xticks([69.000, 69.005, 69.010, 69.015, 69.020, 69.025])
    ax.set_xticklabels([f"{tick:.3f}" for tick in ax.get_xticks()])
    ax.set_xlabel("Reference level at 10 m, $L_{pE,10}$ (dB)")
    ax.set_title("Three printed routes, one reference")
    ax.grid(axis="x", color=COLOR_GRID, ls="--", alpha=0.5)
    ax.set_axisbelow(True)
    ax.annotate(
        "the dotted line is the exact free field, $L_W - 10\\,\\lg(4\\pi\\,10^2)$.\n"
        "31 dB and 37 dB differ by 6 dB where the closed forms differ\n"
        "by $10\\,\\lg 4$, so the three routes span 0.0206 dB, and cannot span less",
        xy=(0.5, 0.02),
        xycoords="axes fraction",
        ha="center",
        va="bottom",
        fontsize=8.5,
        color=COLOR_FG,
        bbox={
            "boxstyle": "round,pad=0.32",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
        zorder=6,
    )

    # -- Right: what A.5 suggests plotting, G against source-receiver distance.
    #
    # A 15 000 m3 concert hall of 3 800 m2 of surface with a 2.0 s
    # reverberation time. The direct field falls at 6 dB per doubling and the
    # reverberant field does not, so G flattens beyond the critical distance.
    ax2 = axes[1]
    volume, surface, reverberation = 15000.0, 3800.0, 2.0
    area = float(room.sabine_absorption_area(volume, reverberation))
    constant = float(room.room_constant(surface, area / surface))
    distance = np.linspace(3.0, 45.0, 400)
    strength = np.asarray(
        room.sound_strength_from_power(
            room.steady_state_spl(power_level, distance, constant), power_level
        )
    )
    direct_only = np.asarray(
        room.sound_strength_from_power(
            power_level + 10.0 * np.log10(1.0 / (4.0 * np.pi * distance**2)),
            power_level,
        )
    )

    low, high = -2.0, 10.0
    ax2.axhspan(low, high, color=theme_fill(COLOR_TERTIARY, ax2), zorder=0)
    ax2.plot(distance, strength, color=COLOR_PRIMARY, lw=2.2, zorder=4, label="$G$")
    ax2.plot(
        distance,
        direct_only,
        color=COLOR_SECONDARY,
        ls="--",
        lw=1.5,
        zorder=3,
        label="direct sound alone",
    )
    critical = float(room.critical_distance(constant))
    ax2.axvline(critical, color=COLOR_MUTED, ls=":", lw=1.4, zorder=2)
    ax2.annotate(
        f"critical distance, {critical:.1f} m",
        xy=(critical, 12.0),
        xytext=(6, 0),
        textcoords=_OFFSET_POINTS,
        ha="left",
        va="top",
        fontsize=8.5,
        color=COLOR_FG,
        zorder=5,
    )
    ax2.set_xlim(3.0, 45.0)
    ax2.set_ylim(-4.0, 14.0)
    ax2.set_xlabel("Source-receiver distance (m)")
    ax2.set_ylabel("Sound strength $G$ (dB)")
    ax2.set_title("A 15 000 m$^3$ hall with a 2.0 s reverberation time")
    ax2.grid(color=COLOR_GRID, ls="--", alpha=0.5)
    ax2.set_axisbelow(True)
    ax2.annotate(
        "the shaded band is the typical range of Table A.1,\n"
        "$-$2 dB to $+$10 dB in unoccupied halls",
        xy=(0.97, 0.06),
        xycoords="axes fraction",
        ha="right",
        va="bottom",
        fontsize=8.5,
        color=COLOR_FG,
        bbox={
            "boxstyle": "round,pad=0.32",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
        zorder=6,
    )
    ax2.legend(loc="upper right", fontsize=9)

    plt.tight_layout()
    save_figure(output_dir, "sound_strength_routes.svg")
    plt.close()


def generate_lateral_energy_measures(output_dir: str) -> None:
    """ISO 3382-1 A.2.4/A.2.5 and Annex B: what the second microphone is for."""
    print("Generating lateral_energy_measures...")
    from phonometry import room

    _fig, axes = plt.subplots(1, 3, figsize=(15.0, 4.6))

    # -- Left: the two angular weightings the annex prints, side by side.
    #
    # A.2.4 measures the angle of incidence "relative to the axis of maximum
    # sensitivity of the microphone", which is what this abscissa is, so the
    # weight follows its cosine. The null is at right angles to that axis and
    # is where the source sits, at the two edges of the panel. Equation
    # (A.14) squares the pressure and weights each reflection by cos^2;
    # Equation (A.15) multiplies it by the omnidirectional response instead
    # and weights it by the cosine itself.
    ax = axes[0]
    angle = np.linspace(-90.0, 90.0, 400)
    cosine = np.abs(np.cos(np.deg2rad(angle)))
    ax.plot(
        angle,
        cosine**2,
        color=COLOR_PRIMARY,
        lw=2.2,
        label="$J_\\mathrm{LF}$: $\\cos^2\\theta$  (A.14)",
    )
    ax.plot(
        angle,
        cosine,
        color=COLOR_SECONDARY,
        ls="--",
        lw=1.8,
        label="$J_\\mathrm{LFC}$: $|\\cos\\theta|$  (A.15)",
    )
    for null in (-90.0, 90.0):
        ax.axvline(null, color=COLOR_MUTED, ls=":", lw=1.4)
    ax.annotate(
        "the null points at the source,\nso the direct sound weighs nothing",
        xy=(90.0, 0.02),
        xytext=(0.0, 0.45),
        textcoords="data",
        fontsize=8.5,
        color=COLOR_FG,
        ha="center",
        va="top",
        arrowprops={"arrowstyle": "->", "color": COLOR_FG, "linewidth": 1.1},
        bbox={
            "boxstyle": "round,pad=0.3",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
        zorder=6,
    )
    ax.set_xlim(-95.0, 95.0)
    ax.set_ylim(0.0, 1.05)
    ax.set_xticks([-90, -45, 0, 45, 90])
    ax.set_xlabel("Angle from the axis of maximum sensitivity (degrees)")
    ax.set_ylabel("Weight of one reflection")
    ax.set_title("Two weightings for one reflection")
    ax.grid(color=COLOR_GRID, ls="--", alpha=0.5)
    ax.set_axisbelow(True)
    ax.legend(loc="upper right", fontsize=9)

    # -- Middle: both fractions per band, for a synthetic hall.
    #
    # A 2.0 s decay whose lateral component is a fixed share of the total,
    # so the two fractions differ only by the weighting above.
    ax2 = axes[1]
    fs = 48000
    rng = np.random.default_rng(3382)
    n = int(1.5 * fs)
    t = np.arange(n) / fs
    envelope = np.exp(-3.0 * np.log(10.0) * t / 2.0)
    omni = rng.standard_normal(n) * envelope
    omni[480] += 6.0
    lateral = 0.45 * rng.standard_normal(n) * envelope
    squared = room.early_lateral_energy_fraction(omni, lateral, fs)
    cosine_weighted = room.early_lateral_energy_fraction(
        omni, lateral, fs, weighting="cosine"
    )
    bands = np.arange(squared.energy_fraction.size)
    ax2.axhspan(0.05, 0.35, color=theme_fill(COLOR_TERTIARY, ax2), zorder=0)
    ax2.plot(
        bands,
        squared.energy_fraction,
        "o-",
        color=COLOR_PRIMARY,
        lw=2.0,
        label="$J_\\mathrm{LF}$",
    )
    ax2.plot(
        bands,
        cosine_weighted.energy_fraction,
        "s--",
        color=COLOR_SECONDARY,
        lw=1.6,
        label="$J_\\mathrm{LFC}$",
    )
    ax2.set_xticks(bands)
    ax2.set_xticklabels(["125", "250", "500", "1k", "2k", "4k"][: bands.size])
    ax2.set_ylim(0.0, 0.6)
    ax2.set_xlabel(LABEL_FREQ_HZ)
    ax2.set_ylabel("Early lateral energy fraction")
    ax2.set_title("A hall with 2.0 s of decay")
    ax2.grid(axis="y", color=COLOR_GRID, ls="--", alpha=0.5)
    ax2.set_axisbelow(True)
    ax2.annotate(
        "the shaded band is the typical range of Table A.1,\n"
        "0.05 to 0.35, and it is the range of the single number",
        xy=(0.5, 0.03),
        xycoords="axes fraction",
        ha="center",
        va="bottom",
        fontsize=8.5,
        color=COLOR_FG,
        bbox={
            "boxstyle": "round,pad=0.32",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
        zorder=6,
    )
    ax2.legend(loc="upper right", fontsize=9)

    # -- Right: the correlation function the coefficient is read off.
    ax3 = axes[2]
    # In the 500 Hz octave band, which is where B.4 says the coefficient is
    # measured: a broadband correlation is a spike and says nothing.
    band = (500.0, 700.0)
    left = rng.standard_normal(n) * envelope
    same = room.interaural_cross_correlation(left, left, fs, limits=band)
    apart = room.interaural_cross_correlation(
        left, rng.standard_normal(n) * envelope, fs, limits=band
    )
    for result, colour, label in (
        (same, COLOR_PRIMARY, "one signal in both ears"),
        (apart, COLOR_SECONDARY, "two independent ears"),
    ):
        ax3.plot(
            result.lag * 1000.0,
            result.correlation[0],
            color=colour,
            lw=2.0,
            label=f"{label}: IACC = {float(result.coefficient[0]):.2f}",
        )
        ax3.plot(
            [float(result.delay[0]) * 1000.0],
            [
                float(
                    result.correlation[0][int(np.argmax(np.abs(result.correlation[0])))]
                )
            ],
            "o",
            color=colour,
            markersize=7,
            zorder=4,
        )
    ax3.set_xlim(-1.0, 1.0)
    ax3.set_ylim(-1.05, 1.05)
    ax3.set_xlabel("Interaural delay $\\tau$ (ms)")
    ax3.set_ylabel("$\\mathrm{IACF}(\\tau)$")
    ax3.set_title("The 500 Hz band over the $\\pm$1 ms search window")
    ax3.grid(color=COLOR_GRID, ls="--", alpha=0.5)
    ax3.set_axisbelow(True)
    ax3.legend(loc="lower right", fontsize=9)

    plt.tight_layout()
    save_figure(output_dir, "lateral_energy_measures.svg")
    plt.close()


def generate_stage_support_windows(output_dir: str) -> None:
    """ISO 3382-1 Annex C and Clause 7: the windows, the supports, the spread."""
    print("Generating stage_support_windows...")
    from phonometry import room

    _fig, axes = plt.subplots(1, 3, figsize=(15.2, 4.6))

    # A platform response of the shape Annex C measures: the musician's own
    # direct sound at 1.0 m, a handful of reflections off the stage and the
    # enclosure inside the early window, and the hall's decay behind them.
    fs = 48000
    rng = np.random.default_rng(3382)
    n = int(1.6 * fs)
    t = np.arange(n) / fs
    envelope = np.exp(-3.0 * np.log(10.0) * t / 1.9)
    response = rng.standard_normal(n) * envelope * 0.0026
    for delay, amplitude in ((0.026, 0.032), (0.041, 0.025), (0.063, 0.018)):
        response[int(delay * fs)] += amplitude
    response[0] += 1.0

    # -- Left: the three windows on the response, and the two the prose omits.
    ax = axes[0]
    window = max(1, int(0.001 * fs))
    smoothed = np.convolve(response**2, np.ones(window) / window, mode="same")
    level = 10.0 * np.log10(np.maximum(smoothed, 1e-10))
    level -= float(np.max(level))
    ax.plot(t * 1000.0, level, color=COLOR_MUTED, lw=1.0, zorder=2)
    for (start, stop), colour, label in (
        (room.STAGE_DIRECT_WINDOW_S, COLOR_TERTIARY, "direct sound, 0 to 10 ms"),
        (room.EARLY_SUPPORT_WINDOW_S, COLOR_PRIMARY, "early support, 20 to 100 ms"),
        (room.LATE_SUPPORT_WINDOW_S, COLOR_SECONDARY, "late support, 100 to 1 000 ms"),
    ):
        ax.axvspan(
            start * 1000.0,
            stop * 1000.0,
            color=theme_fill(colour, ax),
            zorder=0,
            label=label,
        )
    ax.set_xscale("symlog", linthresh=10.0)
    ax.set_xlim(0.0, 1600.0)
    ax.set_ylim(-80.0, 4.0)
    ax.set_xlabel("Time from the direct sound (ms)")
    ax.set_ylabel("Energy envelope re the direct sound (dB)")
    ax.set_title("The three windows Annex C prints")
    ax.grid(color=COLOR_GRID, ls="--", alpha=0.5)
    ax.set_axisbelow(True)
    ax.annotate(
        "10 ms to 20 ms counts for neither,\n"
        "and past 1 000 ms counts for neither:\n"
        "the prose of C.2.1 and C.2.2 says\n"
        "neither of those things",
        xy=(0.03, 0.05),
        xycoords="axes fraction",
        ha="left",
        va="bottom",
        fontsize=8.5,
        color=COLOR_FG,
        bbox={
            "boxstyle": "round,pad=0.32",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
        zorder=6,
    )
    ax.legend(loc="upper right", fontsize=8.5)

    # -- Middle: both supports per band against the Table C.1 ranges.
    ax2 = axes[1]
    result = room.stage_support(response, fs)
    bands = np.arange(result.early.size)
    ax2.axhspan(-24.0, -8.0, color=theme_fill(COLOR_PRIMARY, ax2), zorder=0)
    ax2.axhspan(-24.0, -10.0, color=theme_fill(COLOR_SECONDARY, ax2), zorder=0)
    ax2.plot(
        bands,
        result.early,
        "o-",
        color=COLOR_PRIMARY,
        lw=2.0,
        label=r"$\mathrm{ST}_\mathrm{Early}$",
    )
    ax2.plot(
        bands,
        result.late,
        "s--",
        color=COLOR_SECONDARY,
        lw=1.6,
        label=r"$\mathrm{ST}_\mathrm{Late}$",
    )
    ax2.set_xticks(bands)
    ax2.set_xticklabels(["250", "500", "1k", "2k"][: bands.size])
    ax2.set_ylim(-30.0, -2.0)
    ax2.set_xlabel(LABEL_FREQ_HZ)
    ax2.set_ylabel("Stage support (dB)")
    ax2.set_title("A platform with 1.9 s of decay")
    ax2.grid(axis="y", color=COLOR_GRID, ls="--", alpha=0.5)
    ax2.set_axisbelow(True)
    ax2.annotate(
        "the two shaded bands are the typical ranges\n"
        "of Table C.1, which prints no JND for either",
        xy=(0.5, 0.03),
        xycoords="axes fraction",
        ha="center",
        va="bottom",
        fontsize=8.5,
        color=COLOR_FG,
        bbox={
            "boxstyle": "round,pad=0.32",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
        zorder=6,
    )
    ax2.legend(loc="upper right", fontsize=9)

    # -- Right: what the randomness of the excitation costs, Clause 7.1.
    ax3 = axes[2]
    positions = np.arange(1, 25)
    decay_time = 2.0
    for centre, colour, label in (
        (125.0, COLOR_PRIMARY, "125 Hz octave"),
        (1000.0, COLOR_SECONDARY, "1 kHz octave"),
    ):
        bandwidth = float(np.asarray(room.filter_bandwidth(centre)))
        sigma = np.asarray(
            room.reverberation_time_standard_deviation(
                decay_time, bandwidth, positions=positions
            )
        )
        ax3.plot(
            positions,
            100.0 * sigma / decay_time,
            "o-",
            color=colour,
            lw=1.8,
            markersize=4,
            label=label,
        )
    ax3.axhline(
        5.0,
        color=COLOR_TERTIARY,
        ls="--",
        lw=1.6,
        label="the 5 % JND of Table A.1",
    )
    ax3.set_xlim(0.0, 25.0)
    ax3.set_ylim(0.0, 12.0)
    ax3.set_xlabel("Independent source-receiver positions $N$")
    ax3.set_ylabel("$\\sigma(T_{30})$ as a percentage of $T_{30}$")
    ax3.set_title("$T_{30}$ = 2.0 s, ten decays in each position")
    ax3.grid(color=COLOR_GRID, ls="--", alpha=0.5)
    ax3.set_axisbelow(True)
    ax3.annotate(
        "the integrated impulse response is worth ten\n"
        "interrupted-noise decays per position (7.2)",
        xy=(0.97, 0.62),
        xycoords="axes fraction",
        ha="right",
        va="bottom",
        fontsize=8.5,
        color=COLOR_FG,
        bbox={
            "boxstyle": "round,pad=0.32",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
        zorder=6,
    )
    ax3.legend(loc="upper right", fontsize=9)

    plt.tight_layout()
    save_figure(output_dir, "stage_support_windows.svg")
    plt.close()


def generate_directivity_and_tables(output_dir: str) -> None:
    """ISO 3382-1 Table 1 and Table A.1: qualifying a source, and averaging."""
    print("Generating directivity_and_tables...")
    from phonometry import room

    _fig = plt.figure(figsize=(15.2, 4.8))
    ax = cast("PolarAxes", _fig.add_subplot(1, 3, 1, projection="polar"))
    ax2 = _fig.add_subplot(1, 3, 2)
    ax3 = _fig.add_subplot(1, 3, 3)

    # A dodecahedron source is close to omnidirectional where its faces are
    # small against the wavelength and lobed where they are not, which is
    # exactly the shape of the Table 1 limits: 1 dB at 125 Hz, 6 dB at 4 kHz.
    step = room.DIRECTIVITY_STEP_DEG
    bearings = np.arange(round(360.0 / step)) * step
    radians = np.deg2rad(bearings)
    # Eight lobes, not twelve: a twelve-lobe pattern has a 30 degree period
    # and the 30 degree arc averages exactly one of them at every bearing,
    # which would make the middle panel a flat line by coincidence.
    patterns = {
        125.0: 0.9 * np.cos(8.0 * radians),
        4000.0: 7.5 * np.cos(8.0 * radians) + 2.4 * np.cos(16.0 * radians),
    }
    colours = {125.0: COLOR_PRIMARY, 4000.0: COLOR_SECONDARY}

    closed = np.concatenate([radians, radians[:1]])
    for centre, pattern in patterns.items():
        values = np.concatenate([pattern, pattern[:1]])
        ax.plot(
            closed,
            values,
            color=colours[centre],
            lw=1.8,
            label="125 Hz survey" if centre < 1000 else "4 kHz survey",
        )
    ax.set_theta_zero_location("N")
    ax.set_rlim(-6.5, 6.5)
    # A ring every 3 dB and a label on every other one, on a ray between two
    # lobes: the eight lobes of the 4 kHz survey leave no ray that all five
    # labels clear, and their flanks run through the "−3" wherever it goes.
    rings = [-6, -3, 0, 3, 6]
    ax.set_rgrids(
        rings,
        [_fmt_minus(r, "d") if r % 6 == 0 else "" for r in rings],
        angle=74.0,
    )
    ax.set_title("A source measured every 5 degrees")
    ax.grid(color=COLOR_GRID, ls="--", alpha=0.6)
    ax.legend(loc="lower left", bbox_to_anchor=(-0.15, -0.12), fontsize=9)

    # -- Middle: the gliding arcs against the printed limits.
    for centre, pattern in patterns.items():
        deviation = room.gliding_directivity_deviation(94.0 + pattern)
        limit = room.source_directivity_limit(centre)
        label = "125 Hz" if centre < 1000 else "4 kHz"
        ax2.plot(
            bearings,
            deviation,
            color=colours[centre],
            lw=1.8,
            label=f"{label}, arcs",
        )
        for sign in (1.0, -1.0):
            ax2.axhline(
                sign * limit,
                color=colours[centre],
                ls="--",
                lw=1.2,
                label=f"{label}, Table 1 limit $\\pm${limit:.0f} dB"
                if sign > 0
                else None,
            )
    ax2.set_xlim(0.0, 360.0)
    ax2.set_xticks([0, 90, 180, 270, 360])
    ax2.set_ylim(-8.0, 8.0)
    ax2.set_xlabel("Bearing of the arc (degrees)")
    ax2.set_ylabel("Deviation from the whole turn (dB)")
    ax2.set_title("Gliding 30 degree arcs against Table 1")
    ax2.grid(color=COLOR_GRID, ls="--", alpha=0.5)
    ax2.set_axisbelow(True)
    ax2.annotate(
        "the arcs average energy, and so does the\n"
        "reference: a 360 degree average in the plane",
        xy=(0.5, 0.03),
        xycoords="axes fraction",
        ha="center",
        va="bottom",
        fontsize=8.5,
        color=COLOR_FG,
        bbox={
            "boxstyle": "round,pad=0.32",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
        zorder=6,
    )
    ax2.legend(loc="upper right", fontsize=8)

    # -- Right: which bands each single number of Table A.1 averages.
    octaves = [125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0]
    symbols: list[RowSymbol] = ["G", "EDT", "C80", "D50", "Ts", "J_LF", "L_J"]
    labels = {
        "G": "$G$",
        "EDT": "EDT",
        "C80": "$C_{80}$",
        "D50": "$D_{50}$",
        "Ts": "$T_\\mathrm{S}$",
        "J_LF": "$J_\\mathrm{LF}$",
        "L_J": "$L_J$",
    }
    for row, symbol in enumerate(symbols):
        quantity = room.TABLE_A1[symbol]
        for column, band in enumerate(octaves):
            inside = band in quantity.averaging_bands_hz
            ax3.add_patch(
                Rectangle(
                    (column - 0.42, row - 0.38),
                    0.84,
                    0.76,
                    facecolor=theme_fill(
                        COLOR_SECONDARY if quantity.energy_averaged else COLOR_PRIMARY,
                        ax3,
                    )
                    if inside
                    else "none",
                    edgecolor=COLOR_GRID,
                    lw=0.8,
                    zorder=1,
                )
            )
    ax3.set_xlim(-0.6, len(octaves) - 0.4)
    ax3.set_ylim(-0.7, len(symbols) + 0.9)
    ax3.set_xticks(range(len(octaves)))
    ax3.set_xticklabels(["125", "250", "500", "1k", "2k", "4k"])
    ax3.set_yticks(range(len(symbols)))
    ax3.set_yticklabels([labels[s] for s in symbols])
    ax3.invert_yaxis()
    ax3.set_xlabel(LABEL_FREQ_HZ)
    ax3.set_title("What each single number of Table A.1 averages")
    ax3.grid(visible=False)
    ax3.annotate(
        "five quantities average two bands and two average four;\n"
        "only the red row is averaged over energy, by Equation (A.17)",
        xy=(0.5, 0.015),
        xycoords="axes fraction",
        ha="center",
        va="bottom",
        fontsize=8.5,
        color=COLOR_FG,
        bbox={
            "boxstyle": "round,pad=0.32",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
        zorder=6,
    )

    plt.tight_layout()
    save_figure(output_dir, "directivity_and_tables.svg")
    plt.close()
