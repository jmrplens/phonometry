#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Figures for the devices guides: transducers, sound power and intensity.

The measuring and reproducing hardware: loudspeaker and microphone datasheet
curves, distortion and swept-sine measurements, the sound-power methods
(pressure, reverberation room, intensity scan) and the field indicators and
instrument classes that qualify them. Everything here is embedded by a page
under ``devices/``.
"""

import math
import re
import warnings
from typing import TYPE_CHECKING, Any, Literal

import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
from matplotlib.colors import Normalize
from numpy.typing import NDArray
from scipy import signal as scipy_signal

from phonometry._plot.common import (
    _OFFSET_POINTS,
    _format_freq,
    format_frequency_axis,
    theme_fill,
    theme_line,
)
from phonometry.emission.free_field_qualification import PathTarget

from .i18n import _LANG, _fmt_minus, localize_panel, lookup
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
    apply_axis_styling,
    measure_weighting_response,
    save_figure,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

    from phonometry.electroacoustics import (
        LoudspeakerCharacteristics,
        MicrophoneCharacteristics,
    )
    from phonometry.emission import (
        PlantMeasurementContour,
        TurbineEnvironmentalCorrection,
        TurbineMeasurementSurface,
        TurbineMicrophoneArray,
        TurbineSoundPowerResult,
    )
    from phonometry.noise_control import (
        EnclosureInsertionLossResult,
        HydrodynamicValveNoise,
        RoomToRoomResult,
    )

# A negative reading a library plot assembled with ``format()``: the ASCII
# hyphen before a digit, in a position no word or bracket claims. Restated to
# the typographic U+2212 the axis formatters ship (the criterion of the
# corpus-wide sweep over rendered SVG text).
_ASCII_MINUS_RE = re.compile(r"(?<![\w)\]])-(?=\d)")


def generate_intensity_demo(output_dir: str) -> None:
    """p-p intensity: plane progressive wave vs reactive standing wave."""
    print("Generating intensity_demo.png...")
    from phonometry import emission

    fs = 48000
    dr, c = 0.012, 343.0
    duration = 4.0
    n = int(fs * duration)

    # Broadband noise, band-limited and scaled to ~70 dB SPL, in pascals.
    rng = np.random.default_rng(2026)
    noise = rng.standard_normal(n)
    sos = scipy_signal.butter(4, [80.0, 6000.0], btype="bandpass", fs=fs, output="sos")
    noise = scipy_signal.sosfilt(sos, noise)
    noise *= 0.063 / np.std(noise)

    spectrum = np.fft.rfft(noise)
    freqs = np.fft.rfftfreq(n, 1 / fs)
    k = 2 * np.pi * freqs / c

    # Plane progressive wave: microphone 2 sees the wave dr/c later.
    p1_plane = noise
    p2_plane = np.fft.irfft(spectrum * np.exp(-2j * np.pi * freqs * dr / c), n)
    plane = emission.sound_intensity(
        p1_plane, p2_plane, fs, spacing_m=dr, fraction=3, limits=[100.0, 5000.0]
    )

    # Standing wave: equal counter-propagating waves, probe centred at x0.
    x0 = 0.30

    def standing_pressure(pos: float) -> np.ndarray:
        return np.fft.irfft(spectrum * 2.0 * np.cos(k * pos), n)

    standing = emission.sound_intensity(
        standing_pressure(x0 - dr / 2),
        standing_pressure(x0 + dr / 2),
        fs,
        spacing_m=dr,
        fraction=3,
        limits=[100.0, 5000.0],
    )

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5), sharey=True)
    for ax, res, title in [
        (ax1, plane, "Plane wave: $L_p \\approx L_I$"),
        (ax2, standing, "Standing wave: reactive field"),
    ]:
        ax.semilogx(
            res.frequencies,
            res.pressure_level,
            marker="o",
            markersize=5,
            color=COLOR_PRIMARY,
            linewidth=1.5,
            markerfacecolor="white",
            markeredgewidth=1.3,
            label="Pressure level $L_p$",
        )
        ax.semilogx(
            res.frequencies,
            res.intensity_level,
            marker="s",
            markersize=5,
            color=COLOR_SECONDARY,
            linewidth=1.5,
            linestyle="--",
            markerfacecolor="white",
            markeredgewidth=1.3,
            label="Intensity level $L_I$",
        )
        apply_axis_styling(ax, title, xlim=(90, 5600), ylim=(0, 85))
        # The standard octave ticks extend past the band range: re-clamp.
        ax.set_xlim(90, 5600)
        dpi_db = round(float(res.total_pressure_intensity_index), 1) + 0.0
        ax.text(
            0.05,
            0.33,
            f"Pressure-intensity index\n"
            f"$\\delta_{{pI}}$ = {_fmt_minus(dpi_db, '.1f')} dB",
            transform=ax.transAxes,
            fontsize=10,
            va="bottom",
            color=COLOR_FG,
        )
        ax.legend(loc="upper right", fontsize=9)
    ax2.set_ylabel("")

    fig.suptitle("Sound Intensity with a p-p Probe (IEC 61043)")
    plt.tight_layout()
    save_figure(output_dir, "intensity_demo.png")
    plt.close()


def generate_sound_reinforcement_geometry(output_dir: str) -> None:
    """The four points of a reinforcement feedback loop, schematically.

    One concept: the distances that set the two direct-field levels
    ``L(H-M)`` and ``L(H-L)`` of Long's stability criterion. The layout is
    schematic and each path carries its own length, because a talker 0.3 m
    from the microphone and a listener 12 m from the loudspeaker cannot share
    one usable drawing scale.
    """
    print("Generating sound_reinforcement_geometry...")
    from phonometry import electroacoustics

    _fig, ax = plt.subplots(figsize=(10, 4.6))
    electroacoustics.plot_sound_reinforcement_geometry(
        0.3, 4.0, 12.0, ax=ax, language=_LANG
    )
    plt.tight_layout()
    save_figure(output_dir, "sound_reinforcement_geometry.svg")
    plt.close()


_FS_ELECTRO = 48000  # audio sample rate for the electroacoustic demos


def generate_distortion(output_dir: str) -> None:
    """Annotated harmonic spectrum with the THD of a synthetic amplifier output."""
    print("Generating distortion...")
    from phonometry import electroacoustics

    fs = _FS_ELECTRO
    n = fs  # 1 s -> 1 Hz bins; every harmonic lands on a bin
    t = np.arange(n) / fs
    f0 = 1000.0
    # A 1 kHz fundamental with a decaying harmonic series over a broadband
    # noise floor, the kind of output an amplifier under a single-tone test
    # produces. The noise makes THD+N exceed the harmonic-only THD (it also
    # counts the noise), while SINAD reports the noise-and-distortion headroom.
    amps = {1: 1.0, 2: 0.02, 3: 0.012, 4: 0.006, 5: 0.003}
    sig = sum(a * np.sin(2 * np.pi * k * f0 * t) for k, a in amps.items())
    rng = np.random.default_rng(2026)
    sig = sig + rng.standard_normal(n) * 1.2e-2

    res = electroacoustics.harmonic_analysis(sig, fs, f0, n_harmonics=len(amps))

    # Magnitude spectrum (coherent-gain normalised) in dB re the fundamental.
    window = np.hanning(n)
    spectrum = np.abs(np.fft.rfft(sig * window)) * 2.0 / np.sum(window)
    freqs = np.fft.rfftfreq(n, d=1.0 / fs)
    ref = np.max(spectrum)
    spec_db = 20.0 * np.log10(np.maximum(spectrum, 1e-12) / ref)

    _fig, ax = plt.subplots(figsize=(10, 6.0))
    ax.plot(
        freqs,
        spec_db,
        color=COLOR_PRIMARY,
        linewidth=1.0,
        alpha=0.8,
        label="Magnitude spectrum",
    )
    hz = np.asarray(res.harmonic_frequencies)
    ha = np.asarray(res.harmonic_amplitudes)
    hdb = 20.0 * np.log10(np.maximum(ha, 1e-12) / ha[0])
    ax.plot(
        hz,
        hdb,
        "o",
        color=COLOR_SECONDARY,
        markersize=7,
        zorder=6,
        label="Harmonics $n f_1$",
    )
    for k, (fk, lk) in enumerate(zip(hz, hdb, strict=True), start=1):
        ax.annotate(
            f"$n$ = {k}",
            xy=(fk, lk),
            xytext=(0, 7),
            textcoords=_OFFSET_POINTS,
            ha="center",
            fontsize=8,
            color=COLOR_FG,
        )

    ax.set_xlim(0.0, 9000.0)
    ax.set_ylim(-100.0, 8.0)
    ax.set_xlabel("Frequency [Hz]")
    ax.set_ylabel("Level re fundamental [dB]")
    ax.set_title("Harmonic Distortion of a Single-Tone Test (IEC 60268-3)", pad=12)
    ax.grid(which="major", color=COLOR_GRID, linestyle="--", alpha=0.5)
    ax.set_axisbelow(True)
    ax.legend(loc="upper right", fontsize=9)

    info = [
        f"THD (F) = {res.thd_f * 100:.2f}%",
        f"THD (R) = {res.thd_r * 100:.2f}%",
        f"THD+N   = {res.thd_plus_noise * 100:.2f}%",
        f"SINAD   = {res.sinad_db:.1f} dB",
    ]
    ax.text(
        0.015,
        0.03,
        "\n".join(info),
        transform=ax.transAxes,
        va="bottom",
        ha="left",
        fontsize=9,
        color=COLOR_FG,
        family="monospace",
        bbox={
            "boxstyle": "round,pad=0.5",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
    )
    plt.tight_layout()
    save_figure(output_dir, "distortion.svg")
    plt.close()


def generate_frequency_response(output_dir: str) -> None:
    """H1 against H2 with the noise on each channel in turn, and coherence.

    Bendat & Piersol's rule is that the unbiased estimator is the one whose
    noisy channel sits in the denominator, and that the coherence floor of an
    output-noise measurement is SNR/(1 + SNR). Both are statements a single
    H1 curve cannot make: the same record has to be analysed twice, and the
    noise has to be moved from one channel to the other.
    """
    print("Generating frequency_response...")
    from scipy import signal as sp_signal

    from phonometry import electroacoustics

    fs = _FS_ELECTRO
    n = 400000
    rng = np.random.default_rng(7)
    clean_x = rng.standard_normal(n)
    # A resonant second-order band-pass "device under test".
    b, a = sp_signal.butter(2, [400.0, 4000.0], btype="band", fs=fs)
    clean_y = sp_signal.lfilter(b, a, clean_x)
    noise_frac = 0.05

    # Case 1: the noise is on the output, which is the usual acoustic case.
    y_out = clean_y + rng.standard_normal(n) * np.sqrt(np.mean(clean_y**2)) * noise_frac
    # Case 2: the same path with the noise on the reference channel instead.
    # A larger fraction, because an input-noise bias is uniform across the
    # band and a 5 % one would be invisible at this scale.
    noise_frac_in = 0.5
    x_in = (
        clean_x + rng.standard_normal(n) * np.sqrt(np.mean(clean_x**2)) * noise_frac_in
    )

    cases = (
        ("Noise on the output: $H_1$ is unbiased", clean_x, y_out),
        ("Noise on the input: $H_2$ is unbiased", x_in, clean_y),
    )

    _fig, axes = plt.subplots(
        2,
        2,
        figsize=(11.4, 7.6),
        sharex=True,
        gridspec_kw={"height_ratios": [2.0, 1.0]},
    )
    for col, (title, xx, yy) in enumerate(cases):
        h1 = electroacoustics.transfer_function(xx, yy, fs, estimator="H1")
        h2 = electroacoustics.transfer_function(xx, yy, fs, estimator="H2")
        _, h_true = sp_signal.freqz(b, a, worN=h1.frequencies, fs=fs)
        pos = h1.frequencies > 0.0
        freqs = h1.frequencies[pos]
        true_db = 20.0 * np.log10(np.maximum(np.abs(h_true[pos]), 1e-12))

        ax_mag, ax_coh = axes[0][col], axes[1][col]
        ax_mag.semilogx(
            freqs,
            true_db,
            color=COLOR_FG,
            linestyle="--",
            linewidth=1.6,
            alpha=0.7,
            label="True $|H|$",
        )
        ax_mag.semilogx(
            freqs,
            h1.magnitude_db[pos],
            color=COLOR_PRIMARY,
            linewidth=1.8,
            label="$H_1 = G_{xy}/G_{xx}$",
        )
        ax_mag.semilogx(
            freqs,
            h2.magnitude_db[pos],
            color=COLOR_SECONDARY,
            linewidth=1.5,
            linestyle="-.",
            label="$H_2 = G_{yy}/G_{yx}$",
        )
        ax_mag.set_ylim(-80.0, 12.0)
        ax_mag.set_title(title, fontsize=11, pad=10)
        ax_mag.grid(which="both", color=COLOR_GRID, linestyle="--", alpha=0.5)
        ax_mag.set_axisbelow(True)
        ax_mag.legend(loc="lower center", fontsize=8.5)

        ax_coh.semilogx(
            freqs,
            h1.coherence[pos],
            color=COLOR_TERTIARY,
            linewidth=1.8,
            label="measured",
        )
        # The closed-form floor the section states, from the local SNR.
        if col == 0:
            # Output noise: the SNR follows |H|, so the coherence collapses
            # wherever the filter has thrown the output into the noise.
            snr = (
                np.abs(h_true[pos]) ** 2
                * np.mean(clean_x**2)
                / (np.mean(clean_y**2) * noise_frac**2)
            )
        else:
            # Input noise: the ratio is the same in every band, so the
            # coherence is depressed uniformly and never at the band edges.
            snr = np.full_like(freqs, 1.0 / noise_frac_in**2)
        snr = np.maximum(snr, 1e-9)
        ax_coh.semilogx(
            freqs,
            snr / (1.0 + snr),
            color=COLOR_FG,
            linestyle=":",
            linewidth=1.4,
            label="$\\mathrm{SNR}/(1 + \\mathrm{SNR})$",
        )
        ax_coh.axhline(
            0.9, color=COLOR_SECONDARY, linestyle="--", linewidth=1.2, alpha=0.8
        )
        ax_coh.set_ylabel("Coherence" if col == 0 else "")
        ax_coh.set_xlabel(LABEL_FREQ_HZ)
        ax_coh.set_ylim(0.0, 1.05)
        ax_coh.set_xlim(20.0, fs / 2.0)
        ax_coh.grid(which="both", color=COLOR_GRID, linestyle="--", alpha=0.5)
        ax_coh.set_axisbelow(True)
        ax_coh.legend(loc="lower center", fontsize=8)
        for _axf in (ax_mag, ax_coh):
            format_frequency_axis(_axf, 20.0, fs / 2.0, language=_LANG)
    axes[0][0].set_ylabel("Magnitude [dB]")
    _fig.suptitle("Choosing Between $H_1$ and $H_2$ (Bendat & Piersol)", fontsize=13)
    plt.tight_layout()
    save_figure(output_dir, "frequency_response.svg")
    plt.close()


def generate_swept_sine_thd(output_dir: str) -> None:
    """THD(f) by order from one synchronized sweep (Farina / Novak)."""
    print("Generating swept_sine_thd...")
    from scipy import signal as sp_signal

    from phonometry import electroacoustics

    fs = 48000
    f1, f2, seconds = 20.0, 6000.0, 4.0
    a2, a3 = 0.12, 0.08
    # Hammerstein chain: a memoryless cubic polynomial (exact Chebyshev
    # harmonic levels) followed by a 3 kHz low-pass, so each order rolls off
    # where its own product n*f crosses the filter corner.
    x = electroacoustics.synchronized_sweep_signal(fs, f1, f2, seconds)
    b, a = sp_signal.butter(2, 3000.0, fs=fs)
    y = sp_signal.lfilter(b, a, x + a2 * x**2 + a3 * x**3)
    res = electroacoustics.swept_sine_distortion(
        y, fs, f1=f1, f2=f2, duration_s=seconds, n_harmonics=3
    )

    sel = (res.thd_frequencies >= 30.0) & (res.thd_frequencies <= 2800.0)
    freqs = res.thd_frequencies[sel]
    h1_ref = 1.0 + 3.0 * a3 / 4.0  # Chebyshev fundamental gain

    _fig, ax = plt.subplots(figsize=(10, 6))
    ax.loglog(
        freqs,
        100.0 * res.thd_ratio[sel],
        color=COLOR_PRIMARY,
        linewidth=2.0,
        label="Total $\\mathrm{THD}(f)$",
    )
    ax.loglog(
        freqs,
        100.0 * res.distortion_ratios[0][sel],
        color=COLOR_SECONDARY,
        linewidth=1.5,
        linestyle="--",
        label="2nd harmonic $d_2(f)$",
    )
    ax.loglog(
        freqs,
        100.0 * res.distortion_ratios[1][sel],
        color=COLOR_TERTIARY,
        linewidth=1.5,
        linestyle="--",
        label="3rd harmonic $d_3(f)$",
    )
    ax.axhline(
        100.0 * (a2 / 2.0) / h1_ref,
        color=COLOR_SECONDARY,
        linestyle=":",
        linewidth=1.2,
        alpha=0.8,
        label="Chebyshev asymptote $(a_2/2)/H_1$",
    )
    ax.axhline(
        100.0 * (a3 / 4.0) / h1_ref,
        color=COLOR_TERTIARY,
        linestyle=":",
        linewidth=1.2,
        alpha=0.8,
        label="Chebyshev asymptote $(a_3/4)/H_1$",
    )
    ax.set_xlabel("Excitation frequency [Hz]")
    ax.set_ylabel("Distortion re fundamental [%]")
    ax.set_title("Swept-Sine Harmonic Distortion by Order (Farina / Novak)", pad=12)
    ax.set_xlim(30.0, 2800.0)
    ax.set_ylim(0.05, 20.0)
    format_frequency_axis(ax, 30.0, 2800.0, language=_LANG)
    ax.grid(which="both", color=COLOR_GRID, linestyle="--", alpha=0.5)
    ax.set_axisbelow(True)
    ax.legend(loc="lower left", fontsize=9)
    ax.text(
        0.985,
        0.965,
        "one sweep separates every distortion order;\n"
        "each rolls off where its product $n f$ crosses the 3 kHz corner",
        transform=ax.transAxes,
        va="top",
        ha="right",
        fontsize=8.5,
        color=COLOR_FG,
    )
    plt.tight_layout()
    save_figure(output_dir, "swept_sine_thd.svg")
    plt.close()


def generate_piston_directivity(output_dir: str) -> None:
    """Far-field beam pattern of a baffled circular piston at three ka values."""
    print("Generating piston_directivity...")
    from phonometry import electroacoustics

    electroacoustics.piston_directivity_pattern([3.0, 8.0, 16.0]).plot(language=_LANG)
    save_figure(output_dir, "piston_directivity.svg")
    plt.close()


def _loudspeaker_datasheet_example() -> "LoudspeakerCharacteristics":
    """The IEC 60268-5 loudspeaker result shared by the section-7 .plot() figures."""
    from phonometry import electroacoustics

    freqs = np.geomspace(30, 24000, 320)
    spl = 87.0 + 1.2 * np.sin(2 * np.log2(freqs / 900.0))
    spl -= 10 * np.log10(1 + (50.0 / freqs) ** 6)  # low-frequency roll-off
    spl -= 10 * np.log10(1 + (freqs / 16000.0) ** 7)  # high-frequency roll-off
    fz = np.geomspace(20, 20000, 260)
    thd_f = np.geomspace(50, 5000, 140)
    return electroacoustics.loudspeaker_characteristics(
        frequencies=freqs,
        spl=spl,
        rated_impedance_ohm=8.0,
        sensitivity_band=(200.0, 4000.0),
        impedance=(fz, 6.6 + 24 * np.exp(-(np.log2(fz / 52.0) ** 2) / 0.12)),
        distortion=(
            thd_f,
            0.3 + 2.6 * np.exp(-(np.log2(thd_f / 70.0) ** 2) / 0.45),
        ),
        directivity=electroacoustics.LoudspeakerDirectivity(
            piston=electroacoustics.radiating_piston(
                0.075,
                np.array([1000.0, 2000.0, 4000.0]),
                angles_rad=np.radians(np.linspace(0, 90, 46)),
            ),
            frequency=2000.0,
        ),
    )


def _microphone_datasheet_example() -> "MicrophoneCharacteristics":
    """The IEC 60268-4 microphone result shared by the section-8 .plot() figures."""
    from phonometry import electroacoustics

    freqs = np.geomspace(20, 20000, 400)
    response = -10 * np.log10(1 + (30.0 / freqs) ** 4)  # low-frequency roll-off
    response -= 10 * np.log10(1 + (freqs / 19000.0) ** 8)  # high-frequency roll-off
    response += 2.0 * np.exp(-(np.log2(freqs / 9000.0) ** 2) / 0.3)  # presence region
    angles = np.linspace(0, 179, 359)
    cardioid = 20 * np.log10((1 + np.cos(np.radians(angles))) / 2)
    noise_f = np.geomspace(20, 20000, 31)
    spl_axis = np.linspace(100, 140, 81)
    return electroacoustics.microphone_characteristics(
        frequencies=freqs,
        response_db=response,
        sensitivity_mv_per_pa=12.5,
        tolerance_db=3.0,  # 12.5 mV/Pa at 1 kHz
        directivity=electroacoustics.MicrophoneDirectivity(
            polar=(angles, cardioid), frequency=1000.0
        ),
        noise=electroacoustics.MicrophoneNoise(
            voltage_v=1.25e-6,
            spectrum=(noise_f, 6.0 + 12.0 * np.log10(1000.0 / noise_f)),
        ),
        overload=electroacoustics.MicrophoneOverload(
            distortion=(spl_axis, 0.5 * 10 ** ((spl_axis - 130.0) * 0.08)),
            thd_percent=0.5,
        ),
        electrical=electroacoustics.MicrophoneElectrical(
            rated_impedance_ohm=150.0,
            min_load_impedance_ohm=1000.0,
            powering="Phantom P48 (IEC 61938)",
            supply_current_ma=3.1,
        ),
    )


def generate_loudspeaker_response(output_dir: str) -> None:
    """On-axis SPL response with tolerance band and effective range (IEC 60268-5)."""
    print("Generating loudspeaker_response...")
    _loudspeaker_datasheet_example().plot(quantity="response", language=_LANG)
    save_figure(output_dir, "loudspeaker_response.svg")
    plt.close()


def generate_loudspeaker_impedance(output_dir: str) -> None:
    """Impedance modulus with the rated and 80 %-of-rated lines (IEC 60268-5)."""
    print("Generating loudspeaker_impedance...")
    _loudspeaker_datasheet_example().plot(quantity="impedance", language=_LANG)
    save_figure(output_dir, "loudspeaker_impedance.svg")
    plt.close()


def generate_loudspeaker_thd(output_dir: str) -> None:
    """Total harmonic distortion against frequency (IEC 60268-5)."""
    print("Generating loudspeaker_thd...")
    _loudspeaker_datasheet_example().plot(quantity="thd", language=_LANG)
    save_figure(output_dir, "loudspeaker_thd.svg")
    plt.close()


def generate_loudspeaker_directivity(output_dir: str) -> None:
    """Polar directivity on the IEC 60263 25 dB reference circle (IEC 60268-5)."""
    print("Generating loudspeaker_directivity...")
    _loudspeaker_datasheet_example().plot(quantity="directivity", language=_LANG)
    save_figure(output_dir, "loudspeaker_directivity.svg")
    plt.close()


def generate_microphone_response(output_dir: str) -> None:
    """Free-field response with tolerance band and reference markers (IEC 60268-4)."""
    print("Generating microphone_response...")
    _microphone_datasheet_example().plot(quantity="response", language=_LANG)
    save_figure(output_dir, "microphone_response.svg")
    plt.close()


def generate_microphone_directivity(output_dir: str) -> None:
    """Cardioid directional pattern on the 25 dB reference circle (IEC 60268-4)."""
    print("Generating microphone_directivity...")
    _microphone_datasheet_example().plot(quantity="directivity", language=_LANG)
    save_figure(output_dir, "microphone_directivity.svg")
    plt.close()


def generate_microphone_noise(output_dir: str) -> None:
    """Inherent-noise equivalent band-level spectrum (IEC 60268-4)."""
    print("Generating microphone_noise...")
    _microphone_datasheet_example().plot(quantity="noise", language=_LANG)
    save_figure(output_dir, "microphone_noise.svg")
    plt.close()


def generate_microphone_distortion(output_dir: str) -> None:
    """Total harmonic distortion against sound pressure level (IEC 60268-4)."""
    print("Generating microphone_distortion...")
    _microphone_datasheet_example().plot(quantity="distortion", language=_LANG)
    save_figure(output_dir, "microphone_distortion.svg")
    plt.close()


def generate_program_loudness(output_dir: str) -> None:
    """EBU R 128 metering of a synthetic programme: M, S, I and LRA."""
    print("Generating program_loudness...")
    from scipy import signal as sp_signal

    from phonometry import broadcast

    fs = 48000
    rng = np.random.default_rng(1770)
    # A one-minute synthetic programme: quiet ambience, two dialogue
    # passages around the -23 LUFS target, a louder music sting and a
    # fade-out. Pink-ish noise stands in for programme material.
    sections = [
        ("ambience", -38.0, 8.0),
        ("dialogue", -23.0, 16.0),
        ("music", -17.0, 12.0),
        ("dialogue", -25.0, 16.0),
        ("fade-out", -45.0, 8.0),
    ]
    sos = sp_signal.butter(2, 2000.0, fs=fs, output="sos")
    chunks = []
    for _, level, duration in sections:
        n = int(duration * fs)
        noise = sp_signal.sosfilt(sos, rng.standard_normal(n))
        noise /= np.sqrt(np.mean(noise**2))
        # Slow, aperiodic amplitude modulation so the momentary trace
        # breathes like real programme material.
        t = np.arange(n) / fs
        wobble = (
            1.0
            + 0.22 * np.sin(2.0 * np.pi * 0.9 * t)
            + 0.14 * np.sin(2.0 * np.pi * 2.83 * t + 1.0)
        )
        chunks.append(10.0 ** (level / 20.0) * noise * wobble)
    x = np.concatenate(chunks)
    # Loudness-normalise the programme to the R 128 target of -23.0 LUFS,
    # exactly what a broadcast workflow does before delivery.
    raw = broadcast.program_loudness(np.vstack([x, x]), fs)
    x *= 10.0 ** ((-23.0 - raw.integrated) / 20.0)
    res = broadcast.program_loudness(np.vstack([x, x]), fs)

    _fig, ax = plt.subplots(figsize=(11.5, 5.8))
    ax.axhspan(
        res.lra_low,
        res.lra_high,
        color=theme_fill(COLOR_TERTIARY, ax),
        zorder=0,
        label=f"LRA = {res.loudness_range:.1f} LU (P10-P95)",
    )
    ax.plot(
        res.momentary_time,
        res.momentary,
        color="#9e9e9e",
        linewidth=0.8,
        label="Momentary M (400 ms)",
    )
    ax.plot(
        res.short_term_time,
        res.short_term,
        color=COLOR_PRIMARY,
        linewidth=2.2,
        label="Short-term S (3 s)",
    )
    ax.axhline(
        res.integrated,
        color=COLOR_SECONDARY,
        linestyle="--",
        linewidth=1.8,
        label=f"Integrated I = {_fmt_minus(res.integrated, '.1f')} LUFS",
    )

    # Label the programme sections along the top.
    t0 = 0.0
    for name, _, duration in sections:
        ax.text(
            t0 + duration / 2.0,
            -11.0,
            name,
            ha="center",
            va="top",
            fontsize=8.5,
            color=COLOR_FG,
            alpha=0.75,
            style="italic",
        )
        t0 += duration
        if t0 < 60.0:
            ax.axvline(t0, color=COLOR_GRID, linewidth=0.8)

    info = [
        f"I     = {_fmt_minus(res.integrated, '6.1f')} LUFS",
        f"LRA   = {res.loudness_range:6.1f} LU",
        f"max M = {_fmt_minus(res.max_momentary, '6.1f')} LUFS",
        f"max S = {_fmt_minus(res.max_short_term, '6.1f')} LUFS",
        f"TPmax = {_fmt_minus(res.true_peak, '6.1f')} dBTP",
    ]
    ax.text(
        0.985,
        0.03,
        "\n".join(info),
        transform=ax.transAxes,
        va="bottom",
        ha="right",
        fontsize=8.5,
        color=COLOR_FG,
        family="monospace",
        bbox={
            "boxstyle": "round,pad=0.5",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
    )

    ax.set_xlim(0.0, 60.0)
    ax.set_ylim(-58.0, -10.0)
    ax.set_xlabel("Time [s]")
    ax.set_ylabel("Loudness [LUFS]")
    ax.set_title("Programme Loudness Metering (EBU R 128)", pad=12)
    ax.grid(color=COLOR_GRID, linestyle="--", alpha=0.5)
    ax.set_axisbelow(True)
    ax.legend(loc="lower left", fontsize=9)
    plt.tight_layout()
    save_figure(output_dir, "program_loudness.svg")
    plt.close()


def generate_k_weighting_response(output_dir: str) -> None:
    """K-weighting magnitude frequency response (ITU-R BS.1770-5 Annex 1)."""
    print("Generating k_weighting_response...")
    from phonometry import broadcast

    _fig, ax = plt.subplots(figsize=(10, 6))
    broadcast.k_weighting_response().plot(ax=ax, language=_LANG)
    plt.tight_layout()
    save_figure(output_dir, "k_weighting_response.svg")
    plt.close()


def generate_quasi_peak_meter(output_dir: str) -> None:
    """ITU-R BS.468-4 quasi-peak needle over the Table 3 burst train."""
    print("Generating quasi_peak_meter...")
    from phonometry import broadcast, filters, signals

    fs = 48000.0
    # The clause 2.2 stimulus itself: 5 ms (25-period) bursts of 5 kHz at 10
    # per second, then half a second of silence so the needle can fall back.
    # The amplitude is the one the clause specifies, by way of clause 2.6:
    # whatever makes the *steady* 5 kHz tone read 0 dBqps. The gap between the
    # two horizontal lines is then Table 3's 10-per-second cell drawn to
    # scale, against which the printed reference reading is -2.3 dB.
    steady = np.sin(2.0 * np.pi * 5000.0 * np.arange(3 * int(fs)) / fs)
    reference = broadcast.DBQPS_REFERENCE_V
    amplitude = reference / broadcast.quasi_peak_meter(steady, fs).reading
    burst = signals.tone_burst(
        fs,
        5000.0,
        25,
        amplitude=amplitude,
        # Sixteen bursts, not the eight that fit more comfortably: the needle
        # is still 0.4 percentage points short of its settled value after
        # eight, and the point of the figure is the settled Table 3 reading.
        n_repetitions=16,
        repetition_rate=10.0,
        post_silence=0.5,
    )
    result = broadcast.quasi_peak_meter(burst.signal, fs)
    weighted = filters.weighting_filter(burst.signal, round(fs), "468")
    rectified = np.abs(np.asarray(weighted))

    _fig, ax = plt.subplots(figsize=(11.0, 5.6))
    ax.plot(
        result.times,
        rectified,
        color=theme_line(COLOR_MUTED, ax, quiet=0.55),
        linewidth=0.6,
        label="Rectified 468-weighted signal",
    )
    ax.plot(
        result.times,
        result.trace,
        color=COLOR_PRIMARY,
        linewidth=2.2,
        label="Quasi-peak detector output",
    )
    ax.axhline(
        result.reading,
        color=COLOR_SECONDARY,
        linestyle="--",
        linewidth=1.4,
        label=(
            f"Reading: {result.reading:.4f} V, {_fmt_minus(result.level, '.2f')} dBqps"
        ),
    )
    ax.axhline(
        reference,
        color=COLOR_TERTIARY,
        linestyle=":",
        linewidth=1.6,
        label="Steady 5 kHz tone: 0.775 V, 0 dBqps",
    )
    # The chip sits over the curves, so it takes the opaque panel: a
    # translucent box belongs in an empty corner, not on top of a trace.
    ax.text(
        0.985,
        0.955,
        "The reading is the maximum of the needle over the record;\n"
        "Table 3 accepts 72 to 82 % of the steady reading at this rate.\n"
        "1.41 ms charge / 293 ms discharge / 140 ms reading device,\n"
        "fitted to Tables 2 and 3: BS.468-4 prints no time constant",
        transform=ax.transAxes,
        va="top",
        ha="right",
        fontsize=9,
        color=COLOR_FG,
        bbox={
            "boxstyle": "round,pad=0.5",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
    )
    ax.set_xlim(0.0, float(result.times[-1]))
    ax.set_ylim(0.0, 1.95 * float(rectified.max()))
    ax.set_xlabel("Time [s]")
    ax.set_ylabel("Quasi-peak reading [V]")
    ax.set_title(
        "Quasi-peak detector (ITU-R BS.468-4): 5 ms bursts at 10 per second",
        pad=12,
    )
    ax.grid(color=COLOR_GRID, linestyle="--", alpha=0.5)
    ax.set_axisbelow(True)
    ax.legend(loc="upper left", fontsize=9)
    plt.tight_layout()
    save_figure(output_dir, "quasi_peak_meter.svg")
    plt.close()


def generate_vibration_sound_power(output_dir: str) -> None:
    """ISO/TS 7849 sound power from surface vibration: upper limit vs engineering."""
    print("Generating vibration_sound_power...")
    from phonometry import emission

    bands = np.array([125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0])
    # A plausible surface velocity level spectrum and a measured radiation factor.
    lv = np.array([78.0, 82.0, 85.0, 83.0, 79.0, 74.0])
    eps = np.array([0.20, 0.45, 0.75, 0.95, 1.00, 1.00])
    area = 1.6

    lw_max = emission.radiated_sound_power_level(lv, area)  # Part 1, eps=1
    lw_eng = emission.radiated_sound_power_level(
        lv, area, radiation_factor=eps
    )  # Part 2

    x = np.arange(bands.size)
    _fig, ax = plt.subplots(figsize=(10, 6.2))
    ax.bar(
        x - 0.2,
        lw_max,
        width=0.4,
        color=COLOR_SECONDARY,
        edgecolor=COLOR_FG,
        linewidth=0.6,
        label="Part 1 upper limit ($\\varepsilon$ = 1)",
    )
    ax.bar(
        x + 0.2,
        lw_eng,
        width=0.4,
        color=COLOR_PRIMARY,
        edgecolor=COLOR_FG,
        linewidth=0.6,
        label="Part 2 engineering ($\\varepsilon$ measured)",
    )

    total_max = 10.0 * np.log10(np.sum(10.0 ** (0.1 * lw_max)))
    total_eng = 10.0 * np.log10(np.sum(10.0 ** (0.1 * lw_eng)))
    ax.axhline(
        total_max,
        color=COLOR_SECONDARY,
        ls="--",
        lw=1.2,
        label=f"total (limit) {total_max:.1f} dB",
    )
    ax.axhline(
        total_eng,
        color=COLOR_PRIMARY,
        ls="--",
        lw=1.2,
        label=f"total (eng.) {total_eng:.1f} dB",
    )

    ax.set_xticks(x)
    ax.set_xticklabels([f"{b:g}" for b in bands])
    ax.set_xlabel(LABEL_FREQ_HZ)
    ax.set_ylabel(r"Sound power level $L_W$ [dB re 1 pW]")
    ax.set_title("ISO/TS 7849 Sound Power from Surface Vibration", pad=12)
    ax.grid(which="major", axis="y", color=COLOR_GRID, linestyle="--", alpha=0.5)
    ax.legend(loc="upper right", fontsize=9)

    info = [
        (
            "$L_W = L_v + 10\\,\\log_{10}(S/S_0) + 10\\,\\log_{10}(\\varepsilon)"
            " + 10\\,\\log_{10}(411/400)$"
        ),
        f"$S$ = {area:g} m²,  $S_0$ = 1 m²",
        "Part 1: $\\varepsilon = 1$ → upper limit $L_{W,\\mathrm{max}}$",
    ]
    ax.text(
        0.015,
        0.02,
        "\n".join(info),
        transform=ax.transAxes,
        va="bottom",
        ha="left",
        fontsize=9,
        color=COLOR_FG,
        bbox={
            "boxstyle": "round,pad=0.5",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
    )
    plt.tight_layout()
    save_figure(output_dir, "vibration_sound_power.svg")
    plt.close()


def generate_expansion_chamber_geometry(output_dir: str) -> None:
    """To-scale cross-section of the 4:1 expansion chamber of the TL figure.

    The 0.3 m chamber with 0.04 m2 over a 0.01 m2 pipe, drawn with the
    equivalent circular diameters. One concept: the geometry behind the
    expansion-chamber transmission-loss curve.
    """
    print("Generating expansion_chamber_geometry...")
    from phonometry import noise_control

    _fig, ax = plt.subplots(figsize=(10, 6.2))
    noise_control.plot_silencer_geometry(
        "expansion chamber",
        {"length": 0.3, "chamber_area": 0.04, "pipe_area": 0.01},
        ax=ax,
        language=_LANG,
    )
    plt.tight_layout()
    save_figure(output_dir, "expansion_chamber_geometry.svg")
    plt.close()


def generate_helmholtz_branch_geometry(output_dir: str) -> None:
    """To-scale cross-section of the side-branch Helmholtz resonator.

    The resonator of the side-branch TL figure (1 cm2 neck of 2 cm on a
    1 L cavity over a 0.01 m2 duct), cavity drawn as its equal-volume cube.
    One concept: the branch geometry that shorts the duct at its tuning.
    """
    print("Generating helmholtz_branch_geometry...")
    from phonometry import noise_control

    _fig, ax = plt.subplots(figsize=(10, 6.2))
    noise_control.plot_silencer_geometry(
        "Helmholtz resonator",
        {
            "duct_area": 0.01,
            "neck_area": 1e-4,
            "neck_length": 0.02,
            "cavity_volume": 1e-3,
        },
        ax=ax,
        language=_LANG,
    )
    plt.tight_layout()
    save_figure(output_dir, "helmholtz_branch_geometry.svg")
    plt.close()


def generate_quarter_wave_geometry(output_dir: str) -> None:
    """To-scale cross-section of the quarter-wave side branch.

    The 0.3 m closed tube (20 cm2) of the side-branch TL figure on the same
    0.01 m2 duct. One concept: a quarter-wave stub is just a closed tube of
    the right length.
    """
    print("Generating quarter_wave_geometry...")
    from phonometry import noise_control

    _fig, ax = plt.subplots(figsize=(10, 6.2))
    noise_control.plot_silencer_geometry(
        "quarter-wave resonator",
        {"duct_area": 0.01, "length": 0.3, "branch_area": 2e-3},
        ax=ax,
        language=_LANG,
    )
    plt.tight_layout()
    save_figure(output_dir, "quarter_wave_geometry.svg")
    plt.close()


def _es(text: str) -> str:
    """Localise a caller-supplied label the save-time pass cannot reach.

    A branch label is passed *into* the library, which renders it verbatim
    inside a two-line callout; the Spanish pass looks up whole rendered
    strings and would never match the compound. Translating the label here
    keeps it in the same table as every other Spanish string of the corpus.
    """
    return lookup(text) if _LANG == "es" else text


def generate_silencer_chain_geometry(output_dir: str) -> None:
    """To-scale drawing of a silencer assembled element by element.

    A run of nominal 200 mm circular duct opening into a 400 mm shell of
    600 mm, with a quarter-wave stub on the inlet run and a Helmholtz
    resonator at the outlet junction. One concept: what a hand-built chain
    can honestly draw, which is its ducts to scale and its branches marked.
    """
    print("Generating silencer_chain_geometry...")
    from phonometry import noise_control
    from phonometry.noise_control.silencers import (
        helmholtz_impedance,
        quarter_wave_impedance,
    )

    freqs = np.linspace(20.0, 500.0, 481)
    s_duct = np.pi * 0.100**2  # nominal 200 mm duct
    s_shell = np.pi * 0.200**2  # nominal 400 mm shell
    s_stub = np.pi * 0.050**2  # nominal 100 mm branch
    chain = (
        noise_control.SilencerChain(freqs)
        .duct(0.10, s_duct)
        .shunt(
            quarter_wave_impedance(freqs, 343.0 / (4.0 * 125.0), s_stub),
            label=_es("Quarter-wave stub"),
        )
        .duct(0.20, s_duct)
        .duct(0.60, s_shell)
        .shunt(
            helmholtz_impedance(freqs, np.pi * 0.025**2, 0.05, 2e-3),
            label=_es("Helmholtz resonator"),
        )
        .duct(0.30, s_duct)
    )
    _fig, ax = plt.subplots(figsize=(10, 6.2))
    chain.plot_geometry(ax=ax, language=_LANG)
    plt.tight_layout()
    save_figure(output_dir, "silencer_chain_geometry.svg")
    plt.close()


def generate_microphone_positions_hemisphere(output_dir: str) -> None:
    """The ISO 3744 engineering hemisphere microphone array in 3-D.

    The tabulated 10-microphone array on a 2 m hemisphere over one
    reflecting plane, numbered as in the standard. One concept: where the
    sound-power microphones actually sit.
    """
    print("Generating microphone_positions_hemisphere...")
    from phonometry import emission

    positions = emission.measurement_positions("hemisphere", radius=2.0)
    plt.figure(figsize=(9.0, 7.0))
    ax = plt.subplot(projection="3d")
    emission.plot_microphone_positions(positions, ax=ax, radius=2.0, language=_LANG)
    plt.tight_layout()
    save_figure(output_dir, "microphone_positions_hemisphere.svg")
    plt.close()


def generate_piston_baffle_geometry(output_dir: str) -> None:
    """The baffled piston to scale with its high-frequency lobe.

    A 10 cm piston in an infinite baffle with the normalised far-field
    directivity overlaid at ka about 7 (where the main lobe has narrowed).
    One concept: the piston the radiation-impedance and directivity curves
    describe.
    """
    print("Generating piston_baffle_geometry...")
    from phonometry import electroacoustics

    result = electroacoustics.radiating_piston(
        0.1,
        np.array([500.0, 2000.0, 4000.0]),
        angles_rad=np.linspace(-np.pi / 2.0, np.pi / 2.0, 181),
    )
    _fig, ax = plt.subplots(figsize=(9.0, 6.2))
    result.plot_geometry(ax=ax, language=_LANG)
    plt.tight_layout()
    save_figure(output_dir, "piston_baffle_geometry.svg")
    plt.close()


def generate_plenum_geometry(output_dir: str) -> None:
    """Plenum chamber section honouring the acoustic geometry exactly.

    A 1.2 m line of sight at 20 degrees off the inlet axis, a 0.09 m2
    outlet and 6 m2 of lined walls: the two geometric parameters of the
    attenuation formula are drawn exactly and the areas annotated. One
    concept: what the plenum formula actually measures.
    """
    print("Generating plenum_geometry...")
    from phonometry import noise_control

    _fig, ax = plt.subplots(figsize=(10, 6.2))
    noise_control.plot_plenum_geometry(
        0.09, 1.2, 6.0, ax=ax, angle_rad=0.35, language=_LANG
    )
    plt.tight_layout()
    save_figure(output_dir, "plenum_geometry.svg")
    plt.close()


def generate_radiation_plate_geometry(output_dir: str) -> None:
    """The baffled plate of the radiation-efficiency model, to scale.

    The 1.5 x 1.25 m simply supported plate in its rigid baffle, the
    geometry the sigma(f) curves describe. One concept: the radiator
    behind the radiation-efficiency plateau and coincidence peak.
    """
    print("Generating radiation_plate_geometry...")
    from phonometry import vibration

    _fig, ax = plt.subplots(figsize=(9.0, 6.2))
    vibration.plot_plate_geometry(1.5, 1.25, ax=ax, language=_LANG)
    plt.tight_layout()
    save_figure(output_dir, "radiation_plate_geometry.svg")
    plt.close()


def generate_pp_probe_geometry(output_dir: str) -> None:
    """The face-to-face p-p intensity probe to scale.

    Two phase-matched half-inch microphones on the classic 12 mm solid
    spacer, the intensity axis through both. One concept: the finite
    difference the p-p method is built on.
    """
    print("Generating pp_probe_geometry...")
    from phonometry import emission

    _fig, ax = plt.subplots(figsize=(9.0, 5.4))
    emission.plot_pp_probe_geometry(ax=ax, language=_LANG)
    plt.tight_layout()
    save_figure(output_dir, "pp_probe_geometry.svg")
    plt.close()


def generate_sound_power_pressure_result(output_dir: str) -> None:
    """ISO 3744: enveloping-surface LW spectrum from hemisphere pressure levels."""
    print("Generating sound_power_pressure_result.png...")
    from phonometry import emission

    # The sound-power guide's section-1 example: octave-band SPL at the 10
    # hemisphere positions of ISO 3744 (Annex B) around a machine on one
    # reflecting plane, with a flat 55 dB background, corrected for background
    # (K1) and for the test room (K2 from T = 0.6 s, V = 300 m^3). The library
    # forms LW = Lp_bar - K1 - K2 + 10 log10(S/S0) per band and the A-weighted
    # total LWA.
    freqs = np.array([63, 125, 250, 500, 1000, 2000, 4000, 8000], dtype=float)
    base = np.array([70.0, 74.0, 78.0, 80.0, 79.0, 76.0, 72.0, 66.0])
    rng = np.random.default_rng(0)
    levels = base + rng.normal(0.0, 0.5, size=(10, 8))
    background = np.full((10, 8), 55.0)
    result = emission.sound_power_pressure(
        levels,
        "hemisphere",
        radius=1.5,
        n_reflecting_planes=1,
        background_levels=background,
        frequencies=freqs,
        room=emission.RoomEnvironment(reverberation_time=0.6, volume=300.0),
    )

    lw = result.sound_power_level
    lwa = result.sound_power_level_a
    positions = np.arange(freqs.size, dtype=float)
    _fig, ax = plt.subplots(figsize=(10, 6.3))
    ax.bar(
        positions,
        lw,
        width=0.7,
        color=COLOR_PRIMARY,
        edgecolor=COLOR_FG,
        linewidth=0.7,
        zorder=3,
    )
    ax.set_xticks(positions)
    ax.set_xticklabels([f"{f:g}" for f in freqs], rotation=45, ha="right")
    ax.set_title(
        "Enveloping-surface sound power (ISO 3744)  "
        f"$L_{{W\\!\\mathrm{{A}}}}$ = {lwa:.1f} dB(A)",
        pad=12,
    )
    ax.set_xlabel(LABEL_FREQ_HZ)
    ax.set_ylabel("Sound power level $L_W$ [dB]")
    ax.set_ylim(0.0, float(np.nanmax(lw)) + 8.0)
    ax.grid(axis="y", color=COLOR_GRID, linestyle="--", alpha=0.5, zorder=0)
    ax.set_axisbelow(True)
    plt.tight_layout()
    save_figure(output_dir, "sound_power_pressure_result.png")
    plt.close()


def generate_sound_power_reverberation_result(output_dir: str) -> None:
    """ISO 3741: reverberation-room LW spectrum (direct method)."""
    print("Generating sound_power_reverberation_result.png...")
    from phonometry.emission import sound_power_reverberation

    # The sound-power guide's section-2 example: one-third-octave mean room
    # SPL from 100 Hz to 10 kHz in a qualified 200 m^3 reverberation room with
    # T60 = 2 s, carried to LW through the Sabine absorption area, the
    # Waterhouse correction and the meteorological corrections C1/C2
    # (ISO 3741 Eq. 20).
    freqs = np.array(
        [
            100,
            125,
            160,
            200,
            250,
            315,
            400,
            500,
            630,
            800,
            1000,
            1250,
            1600,
            2000,
            2500,
            3150,
            4000,
            5000,
            6300,
            8000,
            10000,
        ],
        dtype=float,
    )
    lp = np.linspace(80.0, 70.0, freqs.size)
    t60 = np.full(freqs.size, 2.0)
    result = sound_power_reverberation(
        lp,
        t60,
        volume=200.0,
        surface_area=220.0,
        frequencies=freqs,
        temperature_c=20.0,
        static_pressure_kpa=101.0,
    )

    lw = result.sound_power_level
    lwa = result.sound_power_level_a
    positions = np.arange(freqs.size, dtype=float)
    _fig, ax = plt.subplots(figsize=(10, 6.3))
    ax.bar(
        positions,
        lw,
        width=0.7,
        color=COLOR_PRIMARY,
        edgecolor=COLOR_FG,
        linewidth=0.7,
        zorder=3,
    )
    ax.set_xticks(positions)
    ax.set_xticklabels([f"{f:g}" for f in freqs], rotation=45, ha="right")
    ax.set_title(
        "Reverberation-room sound power (ISO 3741)  "
        f"$L_{{W\\!\\mathrm{{A}}}}$ = {lwa:.1f} dB(A)",
        pad=12,
    )
    ax.set_xlabel(LABEL_FREQ_HZ)
    ax.set_ylabel("Sound power level $L_W$ [dB]")
    ax.set_ylim(0.0, float(np.nanmax(lw)) + 8.0)
    ax.grid(axis="y", color=COLOR_GRID, linestyle="--", alpha=0.5, zorder=0)
    ax.set_axisbelow(True)
    plt.tight_layout()
    save_figure(output_dir, "sound_power_reverberation_result.png")
    plt.close()


def generate_sound_energy_burst(output_dir: str) -> None:
    """ISO 3744 8.3: how a burst's L_E accumulates, and the L_J spectrum it gives."""
    print("Generating sound_energy_burst.svg...")
    from phonometry import emission

    # --- left: the running single event level of two very different sources.
    # A press stroke, an impact whose mean-square pressure decays with a
    # 0.35 s time constant, is measured through a T = 10 s window beside a
    # steady 80 dB source. The burst is sized so that its whole exposure is
    # 90 dB; the steady source reaches the same 90 dB at T because
    # L_E = L_p + 10 lg(T/T0) (ISO 3744 clause 3.4 NOTE 1). Same energy in the
    # window, same L_J: which is what the sound energy level is for.
    p0_sq = (20.0e-6) ** 2  # (20 uPa)^2
    e0 = p0_sq * 1.0  # E0 = (20 uPa)^2 s
    window = 10.0
    onset, tau = 2.0, 0.35
    t = np.linspace(0.0, window, 4001)
    burst_exposure = e0 * 10.0 ** (90.0 / 10.0)  # L_E = 90 dB, all of it
    burst_p_sq = np.where(
        t >= onset, (burst_exposure / tau) * np.exp(-(t - onset) / tau), 0.0
    )
    steady_p_sq = np.full_like(t, p0_sq * 10.0 ** (80.0 / 10.0))  # L_p = 80 dB
    dt = t[1] - t[0]
    with np.errstate(divide="ignore"):
        burst_le = 10.0 * np.log10(np.cumsum(burst_p_sq) * dt / e0)
        steady_le = 10.0 * np.log10(np.cumsum(steady_p_sq) * dt / e0)

    # --- right: the same press stroke over an ISO 3744 hemisphere. Ten
    # positions on r = 2 m over one reflecting plane, five strokes measured one
    # at a time (Eq. 19), a 62 dB time-averaged background over the same
    # 10 s window, and a workshop of V = 900 m3, T = 1.2 s behind K2.
    freqs = np.array([125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0, 8000.0])
    base = np.array([84.0, 88.0, 91.0, 92.0, 90.0, 86.0, 80.0])
    rng = np.random.default_rng(83)
    events = base[None, None, :] + rng.normal(0.0, 0.8, (5, 10, freqs.size))
    result = emission.sound_energy_pressure(
        events,
        "hemisphere",
        radius=2.0,
        n_reflecting_planes=1,
        background_levels=np.full((10, freqs.size), 62.0),
        integration_time=window,
        frequencies=freqs,
        room=emission.RoomEnvironment(reverberation_time=1.2, volume=900.0),
    )
    lj = np.asarray(result.sound_energy_level)
    lja = float(result.sound_energy_level_a)

    fig, (axl, axr) = plt.subplots(1, 2, figsize=(12.5, 5.4), width_ratios=(1.15, 1.0))

    axl.plot(t, burst_le, color=COLOR_PRIMARY, linewidth=2.2, label="impact burst")
    axl.plot(
        t,
        steady_le,
        color=COLOR_SECONDARY,
        linewidth=2.2,
        label="steady source, $L_p$ = 80 dB",
    )
    axl.axvline(window, color=COLOR_MUTED, linestyle="--", linewidth=1.2, zorder=1)
    axl.text(
        window - 0.15,
        93.3,
        "window $T$ = 10 s",
        ha="right",
        va="top",
        fontsize=9.5,
        color=COLOR_FG,
    )
    chip = {
        "boxstyle": "round,pad=0.4",
        "facecolor": COLOR_PANEL,
        "edgecolor": COLOR_GRID,
    }
    arrow = {"arrowstyle": "->", "color": COLOR_FG, "linewidth": 1.0}
    axl.annotate(
        "burst: all of its $L_E$ = 90.0 dB\nis in the first second",
        xy=(onset + 1.0, float(np.interp(onset + 1.0, t, burst_le))),
        xytext=(3.9, 82.0),
        ha="left",
        va="center",
        fontsize=9.5,
        color=COLOR_FG,
        arrowprops=arrow,
        bbox=chip,
    )
    axl.annotate(
        "steady: $L_E$ = $L_p$ + 10 lg($T/T_0$)\n= 80 + 10 = 90.0 dB at $T$",
        xy=(9.0, float(np.interp(9.0, t, steady_le))),
        xytext=(7.7, 73.0),
        ha="center",
        va="center",
        fontsize=9.5,
        color=COLOR_FG,
        arrowprops=arrow,
        bbox=chip,
    )
    axl.set_xlim(0.0, window + 0.6)
    axl.set_ylim(60.0, 94.0)
    axl.set_xticks(np.arange(0, 11, 2))
    axl.set_xlabel("Time [s]")
    axl.set_ylabel("Single event level $L_E(t)$ [dB]")
    axl.set_title("One burst and one steady source, the same energy in $T$", pad=12)
    axl.grid(color=COLOR_GRID, linestyle="--", alpha=0.5, zorder=0)
    axl.set_axisbelow(True)
    axl.legend(loc="lower right", fontsize=9)

    positions = np.arange(freqs.size, dtype=float)
    axr.bar(
        positions,
        lj,
        width=0.7,
        color=COLOR_PRIMARY,
        edgecolor=COLOR_FG,
        linewidth=0.7,
        zorder=3,
    )
    axr.set_xticks(positions)
    axr.set_xticklabels([f"{f:g}" for f in freqs], rotation=45, ha="right")
    axr.set_xlabel(LABEL_FREQ_HZ)
    axr.set_ylabel("Sound energy level $L_J$ [dB]")
    axr.set_ylim(0.0, float(np.max(lj)) + 8.0)
    axr.set_title(
        "Sound energy level of the burst (ISO 3744)  "
        f"$L_{{J\\!\\mathrm{{A}}}}$ = {lja:.1f} dB(A)",
        pad=12,
    )
    axr.grid(axis="y", color=COLOR_GRID, linestyle="--", alpha=0.5, zorder=0)
    axr.set_axisbelow(True)
    plt.tight_layout()
    save_figure(output_dir, "sound_energy_burst.svg")
    plt.close()


def generate_in_duct_flow_correction(output_dir: str) -> None:
    """ISO 5136: the sampling-tube correction C3,4 against frequency and flow."""
    print("Generating in_duct_flow_correction.svg...")
    from phonometry import emission

    # A 0.5 m test duct, the middle of the method's range, seen from both
    # sides of the fan: the outlet duct carries the flow away from it
    # (U > 0) and the inlet duct brings the flow in (U < 0). Eq. (7) is a
    # polynomial with both even and odd powers, so the same speed corrects
    # the two sides by different amounts, and the gap widens with frequency
    # as the modal part of the correction grows.
    diameter_m = 0.5
    bands = np.array(
        [
            50, 63, 80, 100, 125, 160, 200, 250, 315, 400, 500, 630, 800, 1000,
            1250, 1600, 2000, 2500, 3150, 4000, 5000, 6300, 8000, 10000, 12500,
            16000, 20000,
        ],
        dtype=float,
    )  # fmt: skip
    fig, (axf, axu) = plt.subplots(1, 2, figsize=(12.5, 5.6))
    for speed, color in (
        (5.0, COLOR_PRIMARY),
        (15.0, COLOR_TERTIARY),
        (30.0, COLOR_SECONDARY),
    ):
        for sign, style, marker, label in (
            (1.0, "-", "o", f"Outlet, $U$ = +{speed:.0f} m/s"),
            (-1.0, "--", "s", f"Inlet, $U$ = −{speed:.0f} m/s"),
        ):
            c34 = emission.flow_modal_correction(bands, sign * speed, diameter_m)
            axf.semilogx(
                bands,
                c34,
                style,
                color=color,
                linewidth=1.8,
                marker=marker,
                markersize=3.8,
                markerfacecolor="white",
                markeredgewidth=1.1,
                label=label,
                zorder=3,
            )
    # Above 10 kHz the coefficients are printed for information only. The
    # callout sits inside the axes, right of the boundary it explains: the
    # decade past it is only a tenth of the width, so anchoring the box there
    # from the left would run it over the right spine and its ticks.
    boundary = float(np.sqrt(10000.0 * 12500.0))
    axf.axvline(boundary, color=COLOR_MUTED, linestyle=":", linewidth=1.4, zorder=2)
    axf.text(
        0.985,
        0.035,
        "12.5 kHz to 20 kHz:\nfor information only",
        transform=axf.transAxes,
        ha="right",
        va="bottom",
        fontsize=9,
        color=COLOR_FG,
        bbox={
            "boxstyle": "round,pad=0.35",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
        zorder=5,
    )
    axf.axhline(0.0, color=COLOR_GRID, linewidth=1.0, zorder=1)
    format_frequency_axis(axf, 45.0, 24000.0, language=_LANG)
    axf.set_xlim(45.0, 24000.0)
    axf.set_ylim(-3.0, 25.0)
    axf.set_xlabel(LABEL_FREQ_HZ)
    axf.set_ylabel("Correction $C_{3,4}$ [dB]")
    axf.set_title("Sampling-tube correction $C_{3,4}$ (ISO 5136), $d$ = 0.5 m", pad=12)
    axf.grid(visible=True, which="major", color=COLOR_GRID, linestyle="--", alpha=0.5)
    axf.set_axisbelow(True)
    axf.legend(loc="upper left", fontsize=9, ncol=2)

    # The same correction read the other way: against the flow velocity in
    # three bands, over the normative +/-40 m/s, with the frequency-
    # independent convective term of the omni-directional shields beside it.
    speeds = np.linspace(-40.0, 40.0, 161)
    for band, color in (
        (1000.0, COLOR_PRIMARY),
        (4000.0, COLOR_TERTIARY),
        (10000.0, COLOR_SECONDARY),
    ):
        c34 = np.array(
            [
                float(emission.flow_modal_correction([band], u, diameter_m)[0])
                for u in speeds
            ]
        )
        axu.plot(
            speeds,
            c34,
            color=color,
            linewidth=1.9,
            label=f"{band / 1000:g} kHz",
            zorder=3,
        )
    # The omni-directional shields stop at their own scope, 20 m/s for the
    # nose cone (clause 1.1), so Eq. (8) is drawn no further.
    cone_speeds = np.linspace(-20.0, 20.0, 81)
    cone = np.array(
        [
            float(
                emission.flow_modal_correction(
                    [1000.0], u, diameter_m, shield="nose-cone"
                )[0]
            )
            for u in cone_speeds
        ]
    )
    axu.plot(
        cone_speeds,
        cone,
        color=COLOR_QUATERNARY,
        linestyle="--",
        linewidth=1.7,
        label="Nose cone and foam ball, Eq. (8)",
        zorder=3,
    )
    axu.axhline(0.0, color=COLOR_GRID, linewidth=1.0, zorder=1)
    axu.axvline(0.0, color=COLOR_GRID, linewidth=1.0, zorder=1)
    axu.text(
        -38.0,
        23.2,
        "Inlet side",
        ha="left",
        va="top",
        fontsize=9.5,
        color=COLOR_FG,
        bbox={
            "boxstyle": "round,pad=0.3",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
    )
    axu.text(
        38.0,
        23.2,
        "Outlet side",
        ha="right",
        va="top",
        fontsize=9.5,
        color=COLOR_FG,
        bbox={
            "boxstyle": "round,pad=0.3",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
    )
    axu.set_xlim(-40.0, 40.0)
    axu.set_ylim(-3.0, 25.0)
    axu.set_xlabel("Mean flow velocity $U$ [m/s]")
    axu.set_ylabel("Correction $C_{3,4}$ [dB]")
    axu.set_title("The same correction against the flow velocity", pad=12)
    axu.grid(visible=True, color=COLOR_GRID, linestyle="--", alpha=0.5)
    axu.set_axisbelow(True)
    axu.legend(loc="upper left", bbox_to_anchor=(0.01, 0.9), fontsize=9)
    fig.tight_layout()
    save_figure(output_dir, "in_duct_flow_correction.svg")
    plt.close()


def _in_duct_fan_example() -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """The ducted-fan measurement the in-duct guide runs, as four arrays.

    A 630 mm axial fan on its outlet test duct at 12 m/s, about 3.7 m3/s,
    read with a sampling tube at three circumferential positions in the 24
    bands from 50 Hz to 10 kHz: the broadband hump of an axial fan around
    250 Hz to 500 Hz with the blade-passage tone of six blades at
    1 450 r/min, 145 Hz, in the 160 Hz band; the microphone's free-field
    correction C1 and the sampling tube's own response C2 from their
    calibration sheets, both growing towards the top of the range.
    Returns ``(frequencies, levels, c1, c2)``.
    """
    freqs = np.array(
        [
            50, 63, 80, 100, 125, 160, 200, 250, 315, 400, 500, 630, 800, 1000,
            1250, 1600, 2000, 2500, 3150, 4000, 5000, 6300, 8000, 10000,
        ],
        dtype=float,
    )  # fmt: skip
    mean = np.array(
        [
            78.0, 79.5, 81.0, 82.5, 84.0, 88.0, 85.5, 86.0, 86.5, 86.0, 85.0, 84.0,
            83.0, 82.0, 80.5, 79.0, 77.5, 76.0, 74.0, 72.0, 70.0, 67.5, 65.0, 62.0,
        ]
    )  # fmt: skip
    # Three positions 120 degrees apart, each a few tenths off the mean.
    spread = np.array([[0.4], [-0.3], [-0.1]]) + 0.3 * np.sin(
        np.arange(freqs.size) * np.array([[1.0], [1.7], [2.3]])
    )
    levels = mean + spread
    c1 = np.array([0.0] * 19 + [0.1, 0.2, 0.4, 0.7, 1.1])
    c2 = np.array(
        [0.0] * 11 + [0.2, 0.3, 0.5, 0.6, 0.8, 1.0, 1.2, 1.5, 1.9, 2.3, 2.8, 3.4, 4.0]
    )
    return freqs, levels, c1, c2


def generate_sound_power_in_duct_result(output_dir: str) -> None:
    """ISO 5136: in-duct LW spectrum of a ducted fan, sampling tube, outlet side."""
    print("Generating sound_power_in_duct_result.png...")
    from phonometry.emission import sound_power_in_duct

    freqs, levels, c1, c2 = _in_duct_fan_example()
    result = sound_power_in_duct(
        levels,
        frequencies=freqs,
        duct_diameter_m=0.63,
        flow_velocity=12.0,
        microphone_correction=c1,
        shield_correction=c2,
    )
    lw = result.sound_power_level
    lwa = result.sound_power_level_a
    positions = np.arange(freqs.size, dtype=float)
    _fig, ax = plt.subplots(figsize=(10, 6.3))
    ax.bar(
        positions,
        lw,
        width=0.7,
        color=COLOR_PRIMARY,
        edgecolor=COLOR_FG,
        linewidth=0.7,
        zorder=3,
        label="Sound power level $L_W$",
    )
    ax.plot(
        positions,
        result.mean_pressure_level,
        "o--",
        color=COLOR_SECONDARY,
        linewidth=1.5,
        markersize=4.5,
        markerfacecolor="white",
        markeredgewidth=1.2,
        zorder=4,
        label="Measured in-duct level, before the corrections",
    )
    ax.set_xticks(positions)
    ax.set_xticklabels([f"{f:g}" for f in freqs], rotation=45, ha="right")
    ax.set_title(
        f"In-duct sound power (ISO 5136)  $L_{{W\\!\\mathrm{{A}}}}$ = {lwa:.1f} dB(A)",
        pad=12,
    )
    ax.set_xlabel(LABEL_FREQ_HZ)
    ax.set_ylabel("Level [dB]")
    ax.set_ylim(0.0, float(np.nanmax(levels)) + 10.0)
    ax.grid(axis="y", color=COLOR_GRID, linestyle="--", alpha=0.5, zorder=0)
    ax.set_axisbelow(True)
    ax.legend(loc="upper right", fontsize=9)
    plt.tight_layout()
    save_figure(output_dir, "sound_power_in_duct_result.png")
    plt.close()


def generate_sound_power_intensity_result(output_dir: str) -> None:
    """ISO 9614-2: intensity-scanning LW spectrum from segment sweeps."""
    print("Generating sound_power_intensity_result.png...")
    from phonometry.emission import sound_power_intensity

    # The sound-power guide's section-3 example: two repeated intensity sweeps
    # over 6 surface segments and 6 octave bands, with the segment surface SPL
    # and the probe's pressure-residual intensity index. The partial powers
    # In_i * Si sum to the band LW; every band passes the field-indicator
    # criteria at engineering grade here (no SoundPowerWarning fires).
    freqs = np.array([125, 250, 500, 1000, 2000, 4000], dtype=float)
    areas = np.full(6, 0.5)
    rng = np.random.default_rng(0)
    scan1 = np.abs(rng.normal(1e-4, 2e-5, size=(6, 6)))
    scan2 = scan1 * (1.0 + rng.normal(0.0, 0.02, size=(6, 6)))
    pressure = np.full((6, 6), 80.0)
    result = sound_power_intensity(
        scan1,
        areas,
        normal_intensity_2=scan2,
        pressure_levels=pressure,
        pressure_residual_index=12.0,
        frequencies=freqs,
        fraction=1,
        grade="engineering",
    )

    lw = result.sound_power_level
    lwa = result.sound_power_level_a
    positions = np.arange(freqs.size, dtype=float)
    _fig, ax = plt.subplots(figsize=(10, 6.3))
    # Plot only the determinable (finite-LW) bands; an undeterminable band
    # (net inflow -> NaN) is left as a gap rather than faked to 0 dB. All six
    # bands are finite with this synthetic data, so this is future-proofing.
    finite = np.isfinite(lw)
    ax.bar(
        positions[finite],
        lw[finite],
        width=0.7,
        color=COLOR_PRIMARY,
        edgecolor=COLOR_FG,
        linewidth=0.7,
        zorder=3,
    )
    ax.set_xticks(positions)
    ax.set_xticklabels([f"{f:g}" for f in freqs], rotation=45, ha="right")
    ax.set_title(
        "Intensity-scanning sound power (ISO 9614-2)  "
        f"$L_{{W\\!\\mathrm{{A}}}}$ = {lwa:.1f} dB(A)",
        pad=12,
    )
    ax.set_xlabel(LABEL_FREQ_HZ)
    ax.set_ylabel("Sound power level $L_W$ [dB]")
    ax.set_ylim(0.0, float(np.nanmax(lw)) + 8.0)
    ax.grid(axis="y", color=COLOR_GRID, linestyle="--", alpha=0.5, zorder=0)
    ax.set_axisbelow(True)
    plt.tight_layout()
    save_figure(output_dir, "sound_power_intensity_result.png")
    plt.close()


def generate_discrete_point_qualification(output_dir: str) -> None:
    """ISO 9614-1: the criterion-2 position budget and the Formula (B.3) interval."""
    print("Generating discrete_point_qualification.svg...")
    from phonometry import emission

    # A 1.2 m x 0.8 m x 1.0 m machine standing on a reflecting floor, measured
    # over a box surface at the 0.5 m the standard asks for: 2.2 m x 1.8 m x
    # 1.5 m, five faces, 15.96 m2, sampled at 16 positions - one per square
    # metre and comfortably over the ten of clause 8.2.
    freqs = np.array([125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0])
    areas = np.concatenate(
        [
            np.full(4, 3.96 / 4),  # top, 2.2 m x 1.8 m
            np.full(3, 3.3 / 3),  # long side, 2.2 m x 1.5 m
            np.full(3, 3.3 / 3),  # the other long side
            np.full(3, 2.7 / 3),  # end, 1.8 m x 1.5 m
            np.full(3, 2.7 / 3),  # the other end
        ]
    )
    # The field the figure turns on, set by its two indicators rather than
    # drawn at random: the pressure-intensity gap F2 widens towards low
    # frequency as the field turns reactive, and the spatial non-uniformity F4
    # widens towards high frequency as the radiation grows directional and the
    # intensity concentrates on part of the surface. Writing
    # In_i = In_bar (1 + F4 z_i) with z of zero mean and unit sample standard
    # deviation makes F4 exactly the target, so the bars below are the printed
    # C times a number the reader can check. F2 lands on its target the same
    # way everywhere except 4 kHz, where an F4 of 0.72 turns a few positions
    # inward and the mean of magnitudes A.2.2 asks for reads 2.8 dB instead of
    # 3.0 - which is the indicator behaving as defined, not the field drifting.
    surface_pressure = 84.0
    nonuniformity = np.array([0.25, 0.30, 0.38, 0.45, 0.58, 0.72])
    pressure_intensity = np.array([11.5, 8.0, 6.0, 4.5, 3.5, 3.0])
    rng = np.random.default_rng(9614)
    deviation = rng.normal(0.0, 1.0, (areas.size, freqs.size))
    deviation = (deviation - deviation.mean(axis=0)) / deviation.std(axis=0, ddof=1)
    mean_intensity = 10.0 ** ((surface_pressure - pressure_intensity) / 10.0) * 1.0e-12
    normal_intensity = mean_intensity[None, :] * (
        1.0 + nonuniformity[None, :] * deviation
    )
    result = emission.sound_power_intensity_points(
        normal_intensity,
        areas,
        pressure_levels=np.full((areas.size, freqs.size), surface_pressure),
        pressure_residual_index=20.0,  # Ld = 20 - 10 = 10 dB (Table 1, octaves)
        frequencies=freqs,
        fraction=1,
    )
    f4 = np.asarray(result.f4)
    criterion_1 = np.asarray(result.criterion_1)
    interval = np.asarray(result.confidence_interval)
    required = {
        grade: np.array(
            [emission.position_count_factor(grade, float(f), fraction=1) for f in freqs]
        )
        * f4**2
        for grade in ("precision", "engineering")
    }

    fig, (axt, axb) = plt.subplots(
        2, 1, figsize=(10, 7.6), height_ratios=(2.1, 1.0), sharex=True
    )
    x = np.arange(freqs.size, dtype=float)
    width = 0.36
    # A band that already failed criterion 1 never reaches criterion 2: Figure
    # B.1 sends it straight to an action box. Its bars are recoloured to the
    # neutral grey the corpus uses for context rather than data, because the
    # number is computable but carries no verdict. Recolouring the individual
    # patches after the call, rather than passing a list of colours, is what
    # keeps the legend swatch the colour of the series.
    from matplotlib.patches import Patch

    handles: list[Any] = []
    for offset, grade, color, label in (
        (-width / 2, "precision", COLOR_PRIMARY, "Grade 1 (precision)"),
        (+width / 2, "engineering", COLOR_TERTIARY, "Grade 2 (engineering)"),
    ):
        bars = axt.bar(
            x + offset,
            required[grade],
            width=width,
            color=color,
            edgecolor=COLOR_FG,
            linewidth=0.7,
            zorder=3,
        )
        for patch, qualified in zip(bars.patches, criterion_1, strict=True):
            if not qualified:
                patch.set_facecolor(COLOR_MUTED)
        # The swatch is built rather than taken from the container: the
        # container's is its first patch, which is the grey 125 Hz bar.
        handles.append(
            Patch(facecolor=color, edgecolor=COLOR_FG, linewidth=0.7, label=label)
        )
    handles.append(
        axt.axhline(
            float(result.n_positions),
            color=COLOR_SECONDARY,
            linestyle="--",
            linewidth=1.8,
            zorder=4,
            label="Positions measured, $N$",
        )
    )
    # The grade strip: one chip per band, so the verdict is read off the
    # figure and not inferred from which bar pokes above the line.
    grade_text = {
        "precision": "Grade 1",
        "engineering": "Grade 2",
        "none": "No grade",
    }
    for band, verdict in enumerate(np.asarray(result.achieved_grade)):
        axt.text(
            x[band],
            37.0,
            grade_text[str(verdict)],
            ha="center",
            va="center",
            fontsize=9,
            color=COLOR_FG,
            bbox={
                "boxstyle": "round,pad=0.28",
                "facecolor": COLOR_PANEL,
                "edgecolor": COLOR_GRID,
            },
        )
    axt.annotate(
        (
            "125 Hz never reaches criterion 2:\n"
            "$F_2 > L_\\mathrm{d}$ sends it to action a or b"
        ),
        xy=(x[0] + width / 2, float(required["engineering"][0]) + 0.4),
        xytext=(x[0] + 0.45, 20.5),
        ha="left",
        va="center",
        fontsize=9.5,
        color=COLOR_FG,
        arrowprops={"arrowstyle": "->", "color": COLOR_FG, "linewidth": 1.0},
        bbox={
            "boxstyle": "round,pad=0.4",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
    )
    axt.set_ylabel("Positions required, $C F_4^2$")
    axt.set_ylim(0.0, 40.0)
    axt.set_title(
        "Discrete-point sound power (ISO 9614-1): criterion 2 band by band",
        pad=12,
    )
    axt.grid(axis="y", color=COLOR_GRID, linestyle="--", alpha=0.5, zorder=0)
    axt.set_axisbelow(True)
    axt.legend(
        handles=handles, loc="upper left", bbox_to_anchor=(0.01, 0.87), fontsize=9
    )

    axb.errorbar(
        x,
        np.zeros_like(x),
        yerr=np.vstack([-interval[:, 0], interval[:, 1]]),
        fmt="o",
        markersize=5,
        color=COLOR_PRIMARY,
        ecolor=COLOR_PRIMARY,
        elinewidth=1.8,
        capsize=6,
        zorder=3,
    )
    axb.axhline(0.0, color=COLOR_GRID, linewidth=1.0, zorder=1)
    axb.set_ylabel("95 % interval [dB]")
    axb.set_ylim(-2.6, 2.6)
    axb.text(
        0.015,
        0.95,
        (
            "Formula (B.3): $10\\lg(1 \\pm 2 F_4/\\sqrt{N})$,\n"
            "the sampling part of the band uncertainty"
        ),
        transform=axb.transAxes,
        ha="left",
        va="top",
        fontsize=9.5,
        color=COLOR_FG,
        bbox={
            "boxstyle": "round,pad=0.4",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
    )
    axb.grid(axis="y", color=COLOR_GRID, linestyle="--", alpha=0.5, zorder=0)
    axb.set_axisbelow(True)
    axb.set_xticks(x)
    axb.set_xticklabels([f"{f:g}" for f in freqs])
    axb.set_xlabel(LABEL_FREQ_HZ)
    axb.set_xlim(-0.6, freqs.size - 0.4)
    fig.tight_layout()
    save_figure(output_dir, "discrete_point_qualification.svg")
    plt.close()


def generate_precision_anechoic_power(output_dir: str) -> None:
    """ISO 3745: precision LW spectrum from a hemisphere pressure measurement."""
    print("Generating precision_anechoic_power.png...")
    from phonometry import emission

    # A mid-frequency-peaked machine measured over the 40-position hemisphere
    # array (ISO 3745 Annex E) in a hemi-anechoic room. levels_positions is the
    # (40, NB) surface pressure spectrum: a base machine spectrum peaked near
    # 1 kHz plus a small per-position spatial variation. The library forms the
    # surface-averaged LW = Lp_bar + 10 log10(S/S0) + C1+C2+C3 and the A-weighted
    # total LWA.
    freqs = np.array([125, 250, 500, 1000, 2000, 4000, 8000], dtype=float)
    base = 70.0 + 8.0 * np.exp(-(np.log2(freqs / 1000.0) ** 2) / 2.0)
    rng = np.random.default_rng(7)
    levels = base[None, :] + rng.normal(0.0, 1.0, (40, freqs.size))
    result = emission.sound_power_anechoic(
        levels, "hemisphere", radius=1.0, frequencies=freqs
    )

    lw = result.sound_power_level
    lwa = result.sound_power_level_a
    positions = np.arange(freqs.size, dtype=float)
    _fig, ax = plt.subplots(figsize=(10, 6.3))
    ax.bar(
        positions,
        lw,
        width=0.7,
        color=COLOR_PRIMARY,
        edgecolor=COLOR_FG,
        linewidth=0.7,
        zorder=3,
    )
    ax.set_xticks(positions)
    ax.set_xticklabels([f"{f:g}" for f in freqs], rotation=45, ha="right")
    ax.set_title(
        "Precision sound power (ISO 3745)  "
        f"$L_{{W\\!\\mathrm{{A}}}}$ = {lwa:.1f} dB(A)",
        pad=12,
    )
    ax.set_xlabel(LABEL_FREQ_HZ)
    ax.set_ylabel("Sound power level $L_W$ [dB]")
    ax.set_ylim(0.0, float(np.nanmax(lw)) + 8.0)
    ax.grid(axis="y", color=COLOR_GRID, linestyle="--", alpha=0.5, zorder=0)
    ax.set_axisbelow(True)
    plt.tight_layout()
    save_figure(output_dir, "precision_anechoic_power.png")
    plt.close()


def generate_intensity_scan_power(output_dir: str) -> None:
    """ISO 9614-3: precision LW spectrum by intensity scanning (with a NaN band)."""
    print("Generating intensity_scan_power.png...")
    import warnings

    from phonometry import emission

    # Four partial surfaces scanned over five one-third-octave bands. Each cell
    # of partial_intensity is the signed normal intensity In_i (W/m^2) already
    # reduced to the two-scan result; areas are the partial-surface areas Si.
    # The 250 Hz band has net-negative power (more energy flowing in than out),
    # so ISO 9614-3 flags it not-applicable (clause 9.2) and it is hatched.
    freqs = np.array([250, 500, 1000, 2000, 4000], dtype=float)
    areas = np.array([0.5, 1.0, 0.75, 0.5])
    base_intensity = np.array([2.0e-6, 8.0e-6, 2.0e-5, 1.0e-5, 3.0e-6])
    per_segment = np.array([1.0, 1.1, 0.9, 1.05])
    partial_intensity = base_intensity[None, :] * per_segment[:, None]
    # A locally reactive 250 Hz band: the segment intensities cancel to a
    # net-negative total.
    partial_intensity[:, 0] = np.array([2.0e-6, -3.0e-6, -4.0e-6, -1.0e-6])
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        result = emission.sound_power_intensity_precision(
            partial_intensity, areas, frequencies=freqs
        )

    lw = result.sound_power_level
    neg = result.not_applicable_band
    lwa = result.sound_power_level_a
    positions = np.arange(freqs.size, dtype=float)
    _fig, ax = plt.subplots(figsize=(10, 6.3))
    # Determinate bands: a solid LW bar. Non-applicable bands carry no LW (NaN),
    # so instead of a zero-height bar they are flagged by a full-height greyed,
    # hatched span - clearly a marker, not a plotted value (ISO 9614-3, 9.2).
    ax.bar(
        positions[~neg],
        np.nan_to_num(lw)[~neg],
        width=0.7,
        color=COLOR_PRIMARY,
        edgecolor=COLOR_FG,
        linewidth=0.7,
        zorder=3,
    )
    for pos, is_neg in zip(positions, neg, strict=True):
        if is_neg:
            ax.axvspan(
                pos - 0.35,
                pos + 0.35,
                facecolor="#888888",
                alpha=0.28,
                hatch="//",
                edgecolor="#888888",
                linewidth=0.8,
                zorder=2,
            )
    ax.set_xticks(positions)
    ax.set_xticklabels([f"{f:g}" for f in freqs], rotation=45, ha="right")
    ax.set_title(
        "Precision intensity scanning (ISO 9614-3)  "
        f"$L_{{W\\!\\mathrm{{A}}}}$ = {lwa:.1f} dB(A)",
        pad=12,
    )
    ax.set_xlabel(LABEL_FREQ_HZ)
    ax.set_ylabel("Sound power level $L_W$ [dB]")
    ax.set_ylim(0.0, float(np.nanmax(lw)) + 8.0)
    from matplotlib.patches import Patch

    handle = Patch(
        facecolor="#888888",
        alpha=0.28,
        hatch="//",
        edgecolor="#888888",
        label="Non-applicable band",
    )
    ax.legend(handles=[handle], loc="upper right", fontsize=9)
    ax.grid(axis="y", color=COLOR_GRID, linestyle="--", alpha=0.5, zorder=0)
    ax.set_axisbelow(True)
    plt.tight_layout()
    save_figure(output_dir, "intensity_scan_power.png")
    plt.close()


def generate_silencer_expansion_chamber(output_dir: str) -> None:
    """Expansion-chamber transmission loss for four area ratios (Bies 8.111)."""
    print("Generating silencer_expansion_chamber.svg...")
    from phonometry import noise_control

    freqs = np.linspace(20.0, 2000.0, 2000)
    pipe_area, length = 0.01, 0.3
    ratios = (2.0, 4.0, 8.0, 16.0)
    colors = (COLOR_PRIMARY, COLOR_SECONDARY, COLOR_TERTIARY, "#9467bd")

    _fig, ax = plt.subplots(figsize=(9.0, 5.2))
    for m, color in zip(ratios, colors, strict=True):
        res = noise_control.expansion_chamber(freqs, length, m * pipe_area, pipe_area)
        peak = 10.0 * np.log10(1.0 + 0.25 * (m - 1.0 / m) ** 2)
        ax.plot(
            freqs,
            res.transmission_loss,
            color=color,
            lw=1.8,
            label=f"$m$ = {int(m)}  →  {peak:.1f} dB",
        )
    ax.set_xlabel("Frequency [Hz]")
    ax.set_ylabel("Transmission loss [dB]")
    ax.set_title("Expansion-chamber transmission loss (Bies Eq. 8.111)", pad=10)
    ax.set_xlim(20.0, 2000.0)
    ax.set_ylim(0.0, 20.0)
    format_frequency_axis(ax, 20.0, 2000.0, language=_LANG)
    ax.grid(visible=True, which="both", alpha=0.4)
    ax.legend(
        loc="upper right",
        fontsize="small",
        title="Area ratio $m = S_{\\mathrm{exp}}/S_{\\mathrm{duct}}$",
    )
    plt.tight_layout()
    save_figure(output_dir, "silencer_expansion_chamber.svg")
    plt.close()


def generate_silencer_insertion_loss(output_dir: str) -> None:
    """The same chamber: one transmission loss, two insertion losses."""
    print("Generating silencer_insertion_loss.svg...")
    import warnings as _warnings

    from phonometry import electroacoustics, noise_control

    pipe_area, rho, c = 0.01, 1.206, 343.0
    radius = float(np.sqrt(pipe_area / np.pi))
    z0 = rho * c / pipe_area  # 41.4 kPa.s/m3
    freqs = np.linspace(20.0, 880.0, 1600)  # up to the cut-on, 890.8 Hz
    piston = electroacoustics.radiating_piston(
        radius, freqs, speed_of_sound=c, density=rho
    )
    # Acoustic (not mechanical) radiation impedance of the open end:
    # Z_r = (rho c / S) (R_1 + j X_1), with the normalised R_1 / X_1 the
    # result carries as .resistance / .reactance.
    z_r = z0 * (np.asarray(piston.resistance) + 1j * np.asarray(piston.reactance))

    with _warnings.catch_warnings():
        _warnings.simplefilter("ignore")
        plain = noise_control.expansion_chamber(freqs, 0.3, 0.04, pipe_area)
        matched = noise_control.expansion_chamber(
            freqs,
            0.3,
            0.04,
            pipe_area,
            source_impedance=z0,
            radiation_impedance=z_r,
        )
        stiff = noise_control.expansion_chamber(
            freqs,
            0.3,
            0.04,
            pipe_area,
            source_impedance=20.0 * z0,
            radiation_impedance=z_r,
        )

    _fig, ax = plt.subplots(figsize=(10, 6.2))
    ax.axhline(0.0, color=COLOR_GRID, lw=1.0)
    ax.plot(
        freqs,
        plain.transmission_loss,
        color=COLOR_FG,
        lw=2.6,
        label="Transmission loss (anechoic ports)",
    )
    ax.plot(
        freqs,
        np.asarray(stiff.insertion_loss),
        color=COLOR_SECONDARY,
        lw=1.7,
        ls="--",
        label="Insertion loss, stiff source ($Z_\\mathrm{s} = 20\\,\\rho c/S$)",
    )
    ax.plot(
        freqs,
        np.asarray(matched.insertion_loss),
        color=COLOR_PRIMARY,
        lw=1.7,
        label="Insertion loss, matched source ($Z_\\mathrm{s} = \\rho c/S$)",
    )
    ax.set_xlim(20.0, 880.0)
    ax.set_ylim(-30.0, 24.0)
    ax.set_xlabel(LABEL_FREQ_HZ)
    ax.set_ylabel("Attenuation [dB]")
    ax.set_title(
        "One chamber, one TL, and as many insertion losses as installations", pad=10
    )
    ax.annotate(
        "near 180 Hz the chamber and the open end it\ndischarges "
        "through resonate together: the\ninstallation is LOUDER with "
        "the silencer in it",
        xy=(182.0, -22.6),
        xytext=(250.0, -25.0),
        fontsize="small",
        color=COLOR_SECONDARY,
        arrowprops={"arrowstyle": "->", "color": COLOR_SECONDARY, "lw": 1.0},
    )
    ax.annotate(
        "near 645 Hz, just past the half-wave trough\nof the TL, both "
        "insertion losses dip again",
        xy=(645.0, -8.5),
        xytext=(560.0, -17.5),
        fontsize="small",
        color=COLOR_FG,
        arrowprops={"arrowstyle": "->", "color": COLOR_FG, "lw": 1.0},
    )
    ax.grid(visible=True, which="both", alpha=0.4)
    ax.legend(loc="upper left", fontsize="small")
    plt.tight_layout()
    save_figure(output_dir, "silencer_insertion_loss.svg")
    plt.close()


def generate_silencer_selection(output_dir: str) -> None:
    """Reactive against dissipative, on one axis, with the validity ceiling."""
    print("Generating silencer_selection.svg...")
    import warnings as _warnings

    from phonometry import noise_control
    from phonometry.noise_control import hvac

    inch, foot = 0.0254, 0.3048
    bands = np.array([63.0, 125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0, 8000.0])
    freqs = np.linspace(30.0, 8000.0, 4000)

    with _warnings.catch_warnings():
        _warnings.simplefilter("ignore")
        chamber = noise_control.expansion_chamber(freqs, 0.3, 0.04, 0.01)
        branch = noise_control.helmholtz_resonator(
            freqs,
            duct_area=0.01,
            neck_area=1e-4,
            neck_length=0.0296,
            cavity_volume=1e-3,
        )
    limit = float(chamber.plane_wave_limit or 8000.0)
    inside = freqs <= limit

    _fig, ax = plt.subplots(figsize=(10, 6.4))
    ax.semilogx(
        freqs[inside],
        np.asarray(chamber.transmission_loss)[inside],
        color=COLOR_PRIMARY,
        lw=1.9,
        label="Reactive: 0.3 m expansion chamber, $m = 4$",
    )
    ax.semilogx(
        freqs[inside],
        np.asarray(branch.transmission_loss)[inside],
        color=COLOR_PRIMARY,
        lw=1.7,
        ls="--",
        label="Reactive: Helmholtz branch tuned to 100 Hz",
    )
    for thickness, style in ((0.025, ":"), (0.050, "-.")):
        lined = hvac.lined_rectangular_duct_attenuation(
            bands, 36 * inch, 24 * inch, 1.5, thickness, include_unlined=True
        )
        ax.semilogx(
            bands,
            np.asarray(lined.values),
            style,
            color=COLOR_TERTIARY,
            lw=1.8,
            marker="o",
            ms=4,
            label=f"Dissipative: 1.5 m of {thickness * 1000:.0f} mm "
            f"lined 36 × 24 in duct",
        )
    splitter = hvac.splitter_silencer_insertion_loss(
        frequencies=bands,
        height_m=24 * inch,
        length=5 * foot,
        airway_widths=[0.125] * 4,
        splitter_thickness_m=0.10,
    )
    ax.semilogx(
        bands,
        np.asarray(splitter.values),
        "-",
        color=COLOR_SECONDARY,
        lw=2.0,
        marker="s",
        ms=5,
        label="Dissipative: four-airway splitter unit, 5 ft",
    )
    ax.axvline(limit, color=COLOR_PRIMARY, lw=1.6, ls=":")
    ax.text(
        limit * 1.10,
        38.5,
        f"first duct cut-on, {limit:.0f} Hz: the blue "
        "four-pole\ncurves stop applying beyond it; the "
        "dissipative\nregressions carry on",
        fontsize="small",
        color=COLOR_FG,
        va="top",
    )
    ax.set_xlim(40.0, 8000.0)
    # Five entries of a legend, and the widest of them names a lining in
    # millimetres and a duct in inches, so the box reaches across most of the
    # panel: the top has to clear the 26 dB the splitter unit reads at 500 Hz,
    # under the right end of it, and leave the note above its 30 dB peak at 1 kHz.
    ax.set_ylim(0.0, 40.0)
    format_frequency_axis(ax, 40.0, 8000.0, language=_LANG)
    ax.set_xlabel(LABEL_FREQ_HZ)
    ax.set_ylabel("Attenuation [dB]")
    ax.set_title("Choosing the family: where each one is worth having", pad=10)
    ax.grid(visible=True, which="both", alpha=0.4)
    ax.legend(loc="upper left", fontsize="small")
    plt.tight_layout()
    save_figure(output_dir, "silencer_selection.svg")
    plt.close()


def generate_silencer_extended_tube(output_dir: str) -> None:
    """The internal extensions that fill the plain chamber's 0 dB troughs."""
    print("Generating silencer_extended_tube.svg...")
    import warnings as _warnings

    from phonometry import noise_control

    freqs = np.linspace(20.0, 880.0, 2400)
    kwargs = {"length": 0.4, "chamber_area": 0.04, "pipe_area": 0.01}
    with _warnings.catch_warnings():
        _warnings.simplefilter("ignore")
        plain = noise_control.expansion_chamber(
            freqs,
            kwargs["length"],
            kwargs["chamber_area"],
            kwargs["pipe_area"],
        )
        inlet = noise_control.extended_tube_chamber(
            freqs, inlet_extension=0.1, **kwargs
        )
        both = noise_control.extended_tube_chamber(
            freqs, inlet_extension=0.1, outlet_extension=0.2, **kwargs
        )

    _fig, ax = plt.subplots(figsize=(10, 6.2))
    ax.plot(
        freqs,
        plain.transmission_loss,
        color=COLOR_FG,
        lw=1.6,
        ls="--",
        label="Plain chamber, 0.4 m",
    )
    ax.plot(
        freqs,
        inlet.transmission_loss,
        color=COLOR_PRIMARY,
        lw=1.9,
        label="Inlet extension $L/4$ = 0.10 m",
    )
    ax.plot(
        freqs,
        both.transmission_loss,
        color=COLOR_SECONDARY,
        lw=1.7,
        ls="-.",
        label="Inlet $L/4$ and outlet $L/2$ = 0.20 m",
    )
    # Each extension is a quarter-wave stub, so its length picks which trough
    # it fills: c/4(L/2) = c/2L is the first, c/4(L/4) = c/L the second.
    first = 343.0 / (2.0 * kwargs["length"])
    second = 343.0 / kwargs["length"]
    for fx in (first, second):
        ax.axvline(fx, color=COLOR_GRID, lw=1.2, ls=":")
    ax.annotate(
        f"$c/2L$ = {first:.0f} Hz: plain chamber 0.0 dB and the "
        "$L/4$ inlet\nstill only 0.6 dB, because $L/4$ is not tuned "
        "here.\nThe $L/2$ outlet is, and shorts the duct",
        xy=(first, 27.0),
        xytext=(60.0, 35.0),
        fontsize="small",
        color=COLOR_FG,
        arrowprops={"arrowstyle": "->", "color": COLOR_FG, "lw": 1.0},
    )
    ax.annotate(
        f"$c/L$ = {second:.0f} Hz:\nthe $L/4$ inlet\nis tuned here",
        xy=(second, 27.0),
        xytext=(second - 175.0, 22.0),
        fontsize="small",
        color=COLOR_PRIMARY,
        arrowprops={"arrowstyle": "->", "color": COLOR_PRIMARY, "lw": 1.0},
    )
    ax.annotate(
        "the inlet alone only moves\nthe surviving trough, to 444 Hz",
        xy=(444.0, 0.3),
        xytext=(150.0, 11.5),
        fontsize="small",
        color=COLOR_PRIMARY,
        # Chipped rather than moved: the outlet curve climbs through this
        # corner from 20 Hz to the first tuned trough, so a horizontal label
        # anywhere along it meets it somewhere, and here it crossed the last
        # word of the note in both languages. Nothing is lost under the chip,
        # which covers a stretch of that rise and no plotted point.
        zorder=6,
        bbox={
            "boxstyle": "round,pad=0.4",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
        arrowprops={"arrowstyle": "->", "color": COLOR_PRIMARY, "lw": 1.0},
    )
    ax.set_xlim(20.0, 880.0)
    ax.set_ylim(0.0, 46.0)
    ax.set_xlabel(LABEL_FREQ_HZ)
    ax.set_ylabel("Transmission loss [dB]")
    ax.set_title("Extended-tube chamber: quarter-wave branches buried inside", pad=10)
    ax.grid(visible=True, which="both", alpha=0.4)
    ax.legend(loc="upper right", fontsize="small")
    plt.tight_layout()
    save_figure(output_dir, "silencer_extended_tube.svg")
    plt.close()


def generate_extended_tube_geometry(output_dir: str) -> None:
    """The dimensioned cross-section of the extended-tube chamber."""
    print("Generating extended_tube_geometry.svg...")
    import warnings as _warnings

    from phonometry import noise_control

    _fig, ax = plt.subplots(figsize=(10, 6.2))
    with _warnings.catch_warnings():
        _warnings.simplefilter("ignore")
        result = noise_control.extended_tube_chamber(
            np.linspace(20.0, 880.0, 800),
            length=0.4,
            chamber_area=0.04,
            pipe_area=0.01,
            inlet_extension=0.1,
            outlet_extension=0.2,
        )
    result.plot_geometry(ax=ax, language=_LANG)
    plt.tight_layout()
    save_figure(output_dir, "extended_tube_geometry.svg")
    plt.close()


def generate_modulation_distortion(output_dir: str) -> None:
    """IEC 60268-3 14.12.7 modulation sidebands via ModulationDistortionResult.plot()."""
    print("Generating modulation_distortion.svg...")
    from phonometry import electroacoustics

    # The standard two-tone test: a large low tone f1 = 60 Hz and a small high
    # tone f2 = 7 kHz (4:1), captured at the output of a weakly non-linear
    # amplifier (a memoryless polynomial stands in for the device). One second
    # at 48 kHz puts every tone on an FFT bin (coherent sampling).
    fs = 48000
    t = np.arange(fs) / fs
    x = 1.0 * np.sin(2.0 * np.pi * 60.0 * t) + 0.25 * np.sin(2.0 * np.pi * 7000.0 * t)
    y = x + 0.04 * x**2 + 0.012 * x**3

    res = electroacoustics.modulation_distortion(y, fs, f_low=60.0, f_high=7000.0)
    _fig, ax = plt.subplots(figsize=(10, 6))
    # The result's own .plot() draws the carrier (0 dB reference) and the four
    # modulation sidebands at f2 +/- f1 and f2 +/- 2 f1, annotated with the
    # per-order d2/d3 and the SMPTE combined RMS.
    res.plot(ax=ax, language=_LANG)
    ax.set_xlim(6600.0, 7400.0)
    plt.tight_layout()
    save_figure(output_dir, "modulation_distortion.svg")
    plt.close()


def generate_piston_radiation_impedance(output_dir: str) -> None:
    """Baffled-piston R1/X1 against ka via RadiatingPistonResult.plot()."""
    print("Generating piston_radiation_impedance.svg...")
    from phonometry import electroacoustics

    # A 75 mm-radius piston (a typical mid-woofer cone) over the audio band:
    # ka runs from well below 0.1 (mass-controlled) past 10 (resistive).
    res = electroacoustics.radiating_piston(
        radius=0.075, frequencies=np.geomspace(20.0, 20000.0, 400)
    )
    _fig, ax = plt.subplots(figsize=(10, 6))
    # The result's own .plot() draws the normalized radiation resistance R1 and
    # reactance X1 against ka (the classic Beranek & Mellow figure).
    res.plot(ax=ax, language=_LANG)
    plt.tight_layout()
    save_figure(output_dir, "piston_radiation_impedance.svg")
    plt.close()


def generate_reverberation_correction_terms(output_dir: str) -> None:
    """The five terms of ISO 3741 Eq. 20, on the guide's own room.

    Every value is read off the ``ReverberationSoundPowerResult`` the page's
    own call returns, so the stack adds up to the LW - Lp the guide prints.
    """
    print("Generating reverberation_correction_terms.svg...")
    from phonometry import emission

    freqs = np.array(
        [
            100,
            125,
            160,
            200,
            250,
            315,
            400,
            500,
            630,
            800,
            1000,
            1250,
            1600,
            2000,
            2500,
            3150,
            4000,
            5000,
            6300,
            8000,
            10000,
        ],
        dtype=float,
    )
    lp = np.linspace(80.0, 70.0, freqs.size)
    surface_area = 220.0
    res = emission.sound_power_reverberation(
        lp,
        np.full(freqs.size, 2.0),
        volume=200.0,
        surface_area=surface_area,
        frequencies=freqs,
        temperature_c=20.0,
        static_pressure_kpa=101.0,
    )

    absorption = 10.0 * np.log10(res.absorption_area)
    eyring = 4.34 * res.absorption_area / surface_area
    meteo = np.full(freqs.size, res.c1 + res.c2)
    minus_six = np.full(freqs.size, -6.0)
    terms = (
        ("$10\\,\\mathrm{lg}(A/A_0)$", absorption, COLOR_PRIMARY),
        ("$4.34\\,A/S$", eyring, COLOR_TERTIARY),
        ("Waterhouse", res.waterhouse_correction, COLOR_SECONDARY),
        ("$C_1 + C_2$", meteo, COLOR_MUTED),
        ("−6 dB", minus_six, theme_fill(COLOR_MUTED, None)),
    )

    _fig, ax = plt.subplots(figsize=(11, 5.6))
    x = np.arange(freqs.size)
    up = np.zeros(freqs.size)
    down = np.zeros(freqs.size)
    for label, values, colour in terms:
        base = np.where(values >= 0.0, up, down)
        ax.bar(
            x,
            values,
            bottom=base,
            width=0.72,
            color=colour,
            edgecolor=COLOR_FG,
            linewidth=0.4,
            label=label,
        )
        up = up + np.clip(values, 0.0, None)
        down = down + np.clip(values, None, 0.0)
    ax.plot(
        x,
        res.sound_power_level - lp,
        "o-",
        color=COLOR_FG,
        markersize=4,
        linewidth=1.6,
        label="$L_W - \\bar{L}_p$",
    )
    ax.axhline(0.0, color=COLOR_FG, linewidth=1.0)
    ax.annotate(
        "the Waterhouse term rules the low bands\n"
        "(1.68 dB at 100 Hz, 0.02 dB at 10 kHz)",
        (0.6, 14.4),
        fontsize=10,
        color=COLOR_SECONDARY,
    )
    ax.annotate(
        "$4.34\\,A/S$ is 0.32 dB in this hard room, and 0.79 dB with "
        "the same room damped to $T_{60}$ = 0.8 s",
        (0.6, -7.4),
        fontsize=10,
        color=COLOR_TERTIARY,
    )
    ax.set_xticks(x)
    ax.set_xticklabels([f"{f:g}" for f in freqs], rotation=60, ha="right", fontsize=8)
    ax.set(
        xlabel=LABEL_FREQ_HZ,
        ylabel="Contribution to $L_W - \\bar{L}_p$ [dB]",
        ylim=(-8.0, 17.5),
    )
    ax.set_title("The five terms of ISO 3741 Eq. 20", pad=12)
    ax.grid(axis="y", color=COLOR_GRID, linestyle="-")
    ax.legend(loc="upper right", fontsize=9, ncol=3)
    plt.tight_layout()
    save_figure(output_dir, "reverberation_correction_terms.svg")
    plt.close()


def generate_precision_positions_arrays(output_dir: str) -> None:
    """The two ISO 3745 arrays: the 40-position hemisphere and the sphere.

    The hemisphere panel splits the array at position 20, which is where the
    standard's escalation cuts: positions 1 to 20 are used first and 21 to 40
    are added only when the band level range demands it.
    """
    print("Generating precision_positions_arrays.svg...")
    from phonometry import emission

    hemi = emission.precision_positions("hemisphere", radius=1.0, n_positions=40)
    sphere = emission.precision_positions("sphere", radius=1.0, n_positions=20)

    from matplotlib.lines import Line2D
    from matplotlib.transforms import offset_copy

    fig, (axl, axr) = plt.subplots(
        1, 2, figsize=(13, 7.0), subplot_kw={"projection": "3d"}
    )
    # Two colours through the scatter kwargs, so the escalation the standard
    # makes at position 20 reads straight off the array.
    emission.plot_microphone_positions(
        hemi,
        ax=axl,
        radius=1.0,
        language=_LANG,
        color=[COLOR_SECONDARY] * 20 + [COLOR_PRIMARY] * 20,
        s=36,
    )
    # Forty numbered positions on one dome is the densest array the corpus
    # draws, and at the library's default view whole numbers disappeared under
    # their neighbours: 14 under 36, 34 under 22, 10 under 25, 26 under 30.
    # Three layout moves open the array up, none of them touching a position.
    # The dome is drawn taller and seen from lower down, because Table E.1
    # spirals its positions up in z and it is z that has to carry them apart.
    axl.set_box_aspect((1.0, 1.0, 0.78))
    axl.view_init(elev=14, azim=-24)
    # And the numbers the helper wrote on the points lean apart: a position of
    # the first set leans left of its dot, one of the escalation set leans
    # right. The array is two interleaved spirals, so nearly every stack was
    # one number of each set, and leaning the sets in opposite directions
    # stands those two side by side; which way a number leans reads off its
    # own colour. Their chips also carry no more padding than the digits need,
    # which buys the dense rings room without setting the digits smaller.
    badges = [t for t in axl.texts if t.get_text().isdigit()]
    for order, badge in enumerate(badges):
        badge.set_transform(
            offset_copy(
                badge.get_transform(),
                fig=fig,
                x=-3.8 if order < 20 else 3.8,
                units="points",
            )
        )
        badge.get_bbox_patch().set_boxstyle("round,pad=0.12")
    # The plane's own label is anchored on the rim at the left of the default
    # view, which from this lower, turned view is exactly where position 23
    # sits; take it out to the front edge of the plane it names, running
    # outwards from there, clear of the chip of position 21.
    plane = next(t for t in axl.texts if not t.get_text().isdigit())
    plane.set_position_3d((1.35, 0.0, 0.0))
    plane.set_horizontalalignment("left")
    axl.set_title("Hemisphere, 40 positions (Table E.1)")
    axl.legend(
        handles=[
            Line2D(
                [],
                [],
                marker="o",
                linestyle="none",
                color=COLOR_SECONDARY,
                label="positions 1-20: always",
            ),
            Line2D(
                [],
                [],
                marker="o",
                linestyle="none",
                color=COLOR_PRIMARY,
                label="positions 21-40: on escalation",
            ),
        ],
        loc="upper left",
        fontsize=8,
    )

    emission.plot_microphone_positions(sphere, ax=axr, radius=1.0, language=_LANG)
    # Nine labels to an axis ran the tick chain of the sphere's x axis into
    # itself ("−1.00" into "−0.75" into "−0.50"); the half-metre step reads
    # the same radius with room between the labels, and matches the ticks the
    # hemisphere panel carries.
    for setter in (axr.set_xticks, axr.set_yticks, axr.set_zticks):
        setter([-1.0, -0.5, 0.0, 0.5, 1.0])
    # Table D.1 puts positions 2 and 19 on opposite faces of the sphere, and
    # the default view laid one number over the other; four degrees of
    # elevation and ten of azimuth part them by half a panel.
    axr.view_init(elev=34, azim=-70)
    axr.set_title("Sphere, 20 positions (Table D.1)")

    fig.suptitle("ISO 3745 precision microphone arrays")
    # The lower eye widens the hemisphere's 3-D box on the page, and its z
    # label then reached over the sphere panel, which paints its own white
    # ground over anything of its neighbour's that arrives there. The wider
    # gutter keeps the label on its own panel.
    plt.tight_layout(w_pad=5.0)
    save_figure(output_dir, "precision_positions_arrays.svg")
    plt.close()


def generate_k1_k2_corrections(output_dir: str) -> None:
    """The shape of the two ISO 3744 corrections, and where they are capped.

    Left: K1 against the source-to-background margin, swept through
    ``sound_power_pressure`` itself so the curve is the library's. Right: K2
    against 4S/A, with the two validity limits and what a 20 % error in A
    costs at the engineering limit.
    """
    print("Generating k1_k2_corrections.svg...")
    from phonometry import emission

    # --- left: K1(delta Lp) --------------------------------------------------
    freqs = np.array([1000.0])
    margins = np.linspace(0.5, 20.0, 400)
    surface = 80.0
    k1 = np.array(
        [
            float(
                emission.sound_power_pressure(
                    np.full((10, 1), surface),
                    "hemisphere",
                    radius=2.0,
                    background_levels=np.full((10, 1), surface - m),
                    frequencies=freqs,
                ).background_correction[0]
            )
            for m in margins
        ]
    )

    # --- right: K2(4S/A) -----------------------------------------------------
    ratio = np.geomspace(0.05, 10.0, 400)
    k2 = 10.0 * np.log10(1.0 + ratio)

    _fig, (axl, axr) = plt.subplots(1, 2, figsize=(12, 5))

    axl.plot(margins, k1, color=COLOR_PRIMARY, linewidth=2.0)
    axl.axvspan(0.0, 6.0, color=theme_fill(COLOR_SECONDARY, axl), zorder=0)
    axl.axvline(6.0, color=COLOR_SECONDARY, linestyle="--", linewidth=1.4)
    axl.axvline(3.0, color=COLOR_TERTIARY, linestyle=":", linewidth=1.4)
    axl.text(6.2, 2.4, "ISO 3744 criterion\n6 dB", fontsize=9, color=COLOR_SECONDARY)
    # Three short lines, so the note ends before the ISO 3746 line at 3 dB,
    # which ran through "upper bound" on two.
    axl.text(0.3, 3.2, "capped:\nupper\nbound", fontsize=9, color=COLOR_SECONDARY)
    axl.text(3.15, 0.9, "ISO 3746\n3 dB", fontsize=9, color=COLOR_TERTIARY)
    for m, label in ((15.0, "0.14 dB"), (10.0, "0.46 dB"), (6.0, "1.26 dB")):
        value = float(np.interp(m, margins, k1))
        axl.plot([m], [value], "o", color=COLOR_FG, markersize=5)
        axl.annotate(
            f"{m:g} dB → {label}",
            (m, value),
            textcoords=_OFFSET_POINTS,
            xytext=(8, 8),
            fontsize=9,
        )
    axl.set(
        xlabel="Source-to-background margin $\\Delta L_p$ [dB]",
        ylabel="Background correction $K_1$ [dB]",
        xlim=(0, 20),
        ylim=(0, 4.2),
    )
    axl.set_title("$K_1$ is a cliff, not a slope", pad=12)
    axl.grid(color=COLOR_GRID, linestyle="-")

    axr.semilogx(ratio, k2, color=COLOR_PRIMARY, linewidth=2.0)
    # A +/- 20 % error in A moves 4S/A the other way by the same factor.
    axr.fill_between(
        ratio,
        10.0 * np.log10(1.0 + ratio / 1.2),
        10.0 * np.log10(1.0 + ratio / 0.8),
        color=theme_fill(COLOR_PRIMARY, axr),
        zorder=0,
        label="$A$ known to ±20 %",
    )
    for limit, colour, name in (
        (4.0, COLOR_SECONDARY, "ISO 3744 limit"),
        (7.0, COLOR_TERTIARY, "ISO 3746 limit"),
    ):
        r_limit = 10.0 ** (limit / 10.0) - 1.0
        share = 100.0 * r_limit / (1.0 + r_limit)
        axr.axhline(limit, color=colour, linestyle="--", linewidth=1.4)
        axr.annotate(
            f"{name}: $K_2$ = {limit:g} dB\n{share:.0f} % of the "
            f"measured energy is room",
            (0.055, limit + 0.18),
            fontsize=9,
            color=colour,
        )
    axr.set(xlabel="$4S/A$", ylabel="Environmental correction $K_2$ [dB]", ylim=(0, 11))
    axr.set_title("$K_2$ saturates, and inherits every error in $A$", pad=12)
    axr.grid(which="both", color=COLOR_GRID, linestyle="-")
    axr.legend(loc="lower right", fontsize=9)

    plt.tight_layout()
    save_figure(output_dir, "k1_k2_corrections.svg")
    plt.close()


def generate_radiation_efficiency(output_dir: str) -> None:
    """sigma(f) for the page's own plate, against the Part 1 assumption eps = 1."""
    print("Generating radiation_efficiency_sigma.svg...")
    from phonometry import vibration

    # A 3 mm steel casing panel: m'' = 23.4 kg/m2, B' from the plate stiffness,
    # so the coincidence frequency lands near 4 kHz.
    freqs = np.geomspace(50.0, 5000.0, 400)
    stiffness = vibration.plate_bending_stiffness(2.0e11, 0.003, 0.30)
    fc = vibration.coincidence_frequency(7800.0 * 0.003, stiffness)
    sigma = vibration.radiation_efficiency(freqs, 1.5, 1.25, fc)

    _fig, ax = plt.subplots(figsize=(10, 5.6))
    # The result's own .plot() draws sigma(f) on a log axis with the sigma = 1
    # line and the critical frequency already marked.
    sigma.plot(ax=ax, language=_LANG)
    values = sigma.radiation_efficiency
    ax.fill_between(
        freqs,
        values,
        1.0,
        where=values < 1.0,
        color=theme_fill(COLOR_SECONDARY, ax),
        zorder=0,
    )
    ax.annotate(
        "ISO/TS 7849-1 assumes $\\varepsilon = 1$ here",
        (60.0, 1.35),
        fontsize=10,
        color=COLOR_SECONDARY,
    )
    for band in (125.0, 1000.0):
        index = float(np.interp(band, freqs, sigma.radiation_index))
        ax.annotate(
            f"{_fmt_minus(index, '.1f')} dB",
            (band, float(np.interp(band, freqs, values))),
            textcoords=_OFFSET_POINTS,
            xytext=(6, -16),
            fontsize=10,
            color=COLOR_SECONDARY,
        )
    ax.annotate(
        "the gap Part 1 pays for: 25 dB at 63 Hz,\n"
        "14 dB at 2 kHz, gone only above coincidence",
        (55.0, 0.02),
        fontsize=10,
        color=COLOR_SECONDARY,
    )
    plt.tight_layout()
    save_figure(output_dir, "radiation_efficiency_sigma.svg")
    plt.close()


def generate_partial_power_map(output_dir: str) -> None:
    """The per-segment partial powers of an ISO 9614-2 scan, over the unfolded box.

    Five faces of a measurement box laid flat, each tiled by its segments and
    coloured by its partial power level, with the one net-negative segment
    hatched: the diagnostic a band-summed LW spectrum cannot show.
    """
    print("Generating partial_power_map.svg...")
    import matplotlib.patches as mpatches

    from phonometry import emission

    # A 1.2 x 0.8 x 1.0 m machine boxed at d = 0.25 m: five faces, each cut
    # into four segments. The front face dominates; one segment on the shadow
    # side takes net inflow from a louder neighbour.
    faces = ("front", "right", "back", "left", "top")
    areas_face = np.array([1.7 * 1.5, 1.3 * 1.5, 1.7 * 1.5, 1.3 * 1.5, 1.7 * 1.3])
    seg_area = np.repeat(areas_face / 4.0, 4)
    share = np.array(
        [
            2.6,
            2.2,
            2.0,
            1.8,  # front
            0.9,
            0.8,
            0.7,
            0.7,  # right
            0.5,
            0.4,
            -0.35,
            0.3,  # back, one segment net inward
            0.8,
            0.7,
            0.6,
            0.6,  # left
            1.1,
            1.0,
            0.9,
            0.8,  # top
        ]
    )
    freqs = np.array([500.0])
    i_n = (share * 1.0e-5 / seg_area)[:, None]
    res = emission.sound_power_intensity(i_n, seg_area, frequencies=freqs)
    level = res.partial_power_level[:, 0]
    signed = res.partial_power[:, 0]

    # Unfolded net: the four side faces in a row with the top above the front.
    origins = {
        "front": (0.0, 0.0),
        "right": (1.7, 0.0),
        "back": (3.0, 0.0),
        "left": (4.7, 0.0),
        "top": (0.0, 1.5),
    }
    sizes = {
        "front": (1.7, 1.5),
        "right": (1.3, 1.5),
        "back": (1.7, 1.5),
        "left": (1.3, 1.5),
        "top": (1.7, 1.3),
    }

    fig, (ax, axb) = plt.subplots(
        2, 1, figsize=(11, 7.4), gridspec_kw={"height_ratios": [3.0, 1.0]}
    )
    vmin, vmax = float(level.min()), float(level.max())
    cmap = plt.get_cmap("viridis")
    for f_index, face in enumerate(faces):
        ox, oy = origins[face]
        w, h = sizes[face]
        for k in range(4):
            cx = ox + (k % 2) * w / 2.0
            cy = oy + (1 - k // 2) * h / 2.0
            value = level[4 * f_index + k]
            shade = cmap((value - vmin) / max(vmax - vmin, 1e-9))
            ax.add_patch(
                mpatches.Rectangle(
                    (cx, cy),
                    w / 2.0,
                    h / 2.0,
                    facecolor=shade,
                    edgecolor=COLOR_FG,
                    linewidth=1.0,
                    hatch="//" if signed[4 * f_index + k] < 0 else None,
                )
            )
            sign = "−" if signed[4 * f_index + k] < 0 else ""
            ax.text(
                cx + w / 4.0,
                cy + h / 4.0,
                f"{sign}{value:.0f}",
                ha="center",
                va="center",
                fontsize=9,
                color="white",
                # A mask in the segment's own colour, not the documentation
                # chip: the digits are white, so a light panel behind them
                # would erase them. On the nineteen plain segments the mask is
                # the shade it sits on and cannot be seen at all; on the
                # hatched one it is the whole point, since the hatching is
                # drawn in the foreground colour straight through the number.
                bbox={
                    "boxstyle": "round,pad=0.18",
                    "facecolor": shade,
                    "edgecolor": "none",
                },
            )
        ax.add_patch(
            mpatches.Rectangle(
                (ox, oy), w, h, fill=False, edgecolor=COLOR_FG, linewidth=2.0
            )
        )
        if face == "top":
            ax.text(
                ox + w / 2.0,
                oy + h + 0.10,
                face,
                ha="center",
                va="bottom",
                fontsize=10,
                fontweight="bold",
            )
        else:
            ax.text(
                ox + w / 2.0,
                oy - 0.12,
                face,
                ha="center",
                va="top",
                fontsize=10,
                fontweight="bold",
            )
    ax.set_xlim(-0.2, 6.2)
    ax.set_ylim(-0.4, 3.0)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_title("Partial power level per segment [dB re 1 pW], the box unfolded")
    fig.colorbar(
        plt.cm.ScalarMappable(norm=Normalize(vmin, vmax), cmap=cmap),
        ax=ax,
        shrink=0.8,
        label="$L_{Wi}$ [dB]",
    )

    per_face = np.add.reduceat(signed, np.arange(0, 20, 4))
    axb.bar(
        range(5),
        10.0 * np.log10(np.abs(per_face) / 1e-12),
        color=[COLOR_PRIMARY] * 5,
        width=0.6,
    )
    axb.axhline(
        float(res.sound_power_level[0]),
        color=COLOR_SECONDARY,
        linestyle="--",
        linewidth=1.6,
        label=f"$L_W$ = {float(res.sound_power_level[0]):.1f} dB",
    )
    axb.set_xticks(range(5))
    axb.set_xticklabels(faces)
    axb.set_ylabel("Face total [dB]")
    axb.set_ylim(60, float(res.sound_power_level[0]) + 4.0)
    axb.legend(loc="upper right", fontsize=9)
    axb.grid(axis="y", color=COLOR_GRID, linestyle="-")

    plt.tight_layout()
    save_figure(output_dir, "partial_power_map.svg")
    plt.close()


def generate_spacer_bandwidth(output_dir: str) -> None:
    """What each p-p spacer costs at both ends of the band.

    Upper panel: the finite-difference bias against frequency for 6, 12 and
    50 mm, taken from ``sound_intensity`` itself. Lower panel: the residual
    index requirement each spacer inherits, which scales as 10 lg(dr/25 mm),
    so the two limits close in from opposite sides and no single spacer covers
    the audio range.
    """
    print("Generating spacer_bandwidth.svg...")
    from phonometry import emission

    fs, c = 48000, 343.0
    n = fs  # one second of white noise: enough bands to read the bias off
    rng = np.random.default_rng(61043)
    noise = rng.standard_normal(n)
    spectrum = np.fft.rfft(noise)
    freqs = np.fft.rfftfreq(n, 1 / fs)

    _fig, (axt, axb) = plt.subplots(
        2, 1, figsize=(10, 7.2), sharex=True, gridspec_kw={"height_ratios": [2.0, 1.0]}
    )
    colours = (COLOR_PRIMARY, COLOR_SECONDARY, COLOR_TERTIARY)
    for dr, colour in zip((0.006, 0.012, 0.050), colours, strict=True):
        p2 = np.fft.irfft(spectrum * np.exp(-2j * np.pi * freqs * dr / c), n)
        res = emission.sound_intensity(
            noise, p2, fs, spacing_m=dr, fraction=3, limits=[20.0, 12500.0]
        )
        # bias_correction is the compensating factor (k dr)/sin(k dr); the bias
        # itself is its reciprocal in decibels. Drop the bands the library
        # clamps at k dr = pi/2 so the curve stays the physics.
        assert res.frequencies is not None, "band analysis returns its frequencies"
        assert res.bias_correction is not None, "the result must carry the bias"
        usable = res.frequencies < c / (4.0 * dr)
        axt.semilogx(
            res.frequencies[usable],
            -10.0 * np.log10(res.bias_correction[usable]),
            color=colour,
            linewidth=2.0,
            label=f"$\\Delta r$ = {dr * 1000:.0f} mm",
        )
        f_max = res.max_valid_frequency
        axt.axvline(f_max, color=colour, linestyle=":", linewidth=1.3)
        axt.annotate(
            f"{f_max / 1000:.2f} kHz",
            (f_max, -1.9),
            fontsize=9,
            color=colour,
            rotation=90,
            ha="right",
            va="bottom",
        )
        # The IEC 61043 Table 2 requirement moves with the spacer, by the
        # 10 lg(x/25) of its own Note 1.
        margin = 10.0 * np.log10(dr / 0.025)
        axb.semilogx(
            res.frequencies,
            np.full(res.frequencies.shape, margin),
            color=colour,
            linewidth=2.2,
        )
        axb.annotate(
            f"{_fmt_minus(margin, '+.1f')} dB",
            (11000.0, margin + 0.3),
            fontsize=10,
            color=colour,
            ha="right",
        )
    axt.axhline(-0.3, color=COLOR_FG, linestyle="--", linewidth=1.3)
    axt.annotate(
        "−0.3 dB: the bound $f_{\\mathrm{max}}$ is quoted against",
        (24.0, -0.24),
        fontsize=9,
    )
    axt.set(ylabel="Finite-difference bias [dB]", ylim=(-2.4, 0.35))
    axt.set_title(
        "High end: the finite-difference bias, and "
        "$f_{\\mathrm{max}} = 0.1\\,c/\\Delta r$",
        pad=12,
    )
    axt.grid(which="both", color=COLOR_GRID, linestyle="-")
    axt.legend(loc="lower left", fontsize=9)

    axb.axhline(0.0, color=COLOR_FG, linewidth=1.0)
    axb.annotate(
        "25 mm: the separation Table 2 is written for", (24.0, 0.3), fontsize=9
    )
    axb.set(
        xlabel=LABEL_FREQ_HZ,
        ylabel="$\\delta_{pI0}$ margin,\nre 25 mm [dB]",
        ylim=(-8.0, 4.6),
    )
    axb.set_title("Low end: doubling the spacer is worth 3 dB of margin", pad=10)
    axb.grid(which="both", color=COLOR_GRID, linestyle="-")
    format_frequency_axis(axb, language=_LANG)

    plt.tight_layout()
    save_figure(output_dir, "spacer_bandwidth.svg")
    plt.close()


def generate_true_peak_intersample(output_dir: str) -> None:
    """What a sample-peak meter misses, and what oversampling recovers."""
    print("Generating true_peak_intersample.svg...")
    from phonometry import broadcast

    fs = 48000
    f0 = fs / 4.0  # the worst case of the closed form
    phase = np.pi / 4.0  # badly phased: every sample at 1/sqrt(2)
    # The page's own signal: one second of it is metered, twelve samples drawn.
    t_full = np.arange(fs) / fs
    x_full = np.sin(2.0 * np.pi * f0 * t_full + phase)
    sample_peak = float(broadcast.true_peak_level(x_full, fs, oversample=1))
    true_peak = float(broadcast.true_peak_level(x_full, fs))

    n = 12
    t = np.arange(n) / fs
    x = x_full[:n]
    t_fine = np.linspace(0.0, (n - 1) / fs, 2000)
    fine = np.sin(2.0 * np.pi * f0 * t_fine + phase)

    _fig, (axl, axr) = plt.subplots(1, 2, figsize=(12, 5))
    axl.plot(
        t_fine * 1000.0,
        fine,
        color=COLOR_PRIMARY,
        linewidth=1.8,
        label="band-limited reconstruction",
    )
    axl.plot(
        t * 1000.0,
        x,
        "o",
        color=COLOR_SECONDARY,
        markersize=7,
        label="samples at 48 kHz",
    )
    axl.axhline(np.abs(x).max(), color=COLOR_SECONDARY, linestyle="--", linewidth=1.3)
    axl.axhline(1.0, color=COLOR_FG, linestyle="--", linewidth=1.3)
    # A tenth of full scale above the line it names, not four hundredths. The
    # samples sit *on* that line and are 7 pt across, half of which is 0.03 FS
    # here, and the chip's own pad reaches further below the baseline than the
    # words do: at the closer offset the box came down over two of the twelve
    # dots and left them as half-discs, on a figure whose title is that every
    # sample misses the peak.
    axl.annotate(
        f"sample peak {_fmt_minus(sample_peak, '.2f')} dBFS",
        (0.012, np.abs(x).max() + 0.10),
        fontsize=9,
        color=COLOR_SECONDARY,
        zorder=6,
        bbox={
            "boxstyle": "round,pad=0.3",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
    )
    axl.annotate(
        f"true peak {_fmt_minus(true_peak, '.2f')} dBTP", (0.012, 1.04), fontsize=9
    )
    for tick in np.arange(0, (n - 1) / fs, 1.0 / (4 * fs)):
        axl.plot([tick * 1000.0], [-1.28], "|", color=COLOR_MUTED, markersize=6)
    axl.annotate("4× oversampled grid", (0.02, -1.24), fontsize=9, color=COLOR_MUTED)
    axl.set(xlabel="Time [ms]", ylabel="Amplitude [FS]", ylim=(-1.35, 1.25))
    axl.set_title("A 12 kHz tone at $\\pi/4$: every sample misses the peak", pad=12)
    axl.grid(color=COLOR_GRID, linestyle="-")
    axl.legend(loc="lower right", fontsize=9)

    f_norm = np.linspace(0.0, 0.5, 400)
    for ratio, colour in zip(
        (1, 2, 4, 8),
        (COLOR_SECONDARY, COLOR_TERTIARY, COLOR_PRIMARY, COLOR_MUTED),
        strict=True,
    ):
        bound = 20.0 * np.log10(np.cos(np.pi * f_norm / ratio))
        axr.plot(f_norm, bound, color=colour, linewidth=2.0, label=f"$n$ = {ratio}")
    worst = 20.0 * np.log10(np.cos(np.pi * 0.25 / 4))
    axr.plot([0.25], [worst], "o", color=COLOR_FG, markersize=6)
    axr.annotate(
        f"BS.1770 asks for $n \\geq 4$ at 48 kHz:\n"
        f"{_fmt_minus(worst, '.2f')} dB left at "
        "$f_{\\mathrm{norm}} = 1/4$",
        (0.25, worst),
        textcoords=_OFFSET_POINTS,
        xytext=(-150, -46),
        fontsize=9,
        zorder=6,
        bbox={
            "boxstyle": "round,pad=0.5",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
    )
    axr.axvline(0.25, color=COLOR_FG, linestyle=":", linewidth=1.2)
    axr.set(
        xlabel="Tone frequency / sampling rate",
        ylabel="Under-read [dB]",
        xlim=(0.0, 0.5),
        ylim=(-7.0, 0.4),
    )
    axr.set_title(
        "Worst-case under-read, $20\\,\\mathrm{lg}\\,\\cos(\\pi f_{\\mathrm{norm}}/n)$",
        pad=12,
    )
    axr.grid(color=COLOR_GRID, linestyle="-")
    axr.legend(loc="lower left", fontsize=9)

    plt.tight_layout()
    save_figure(output_dir, "true_peak_intersample.svg")
    plt.close()


def generate_channel_weight_map(output_dir: str) -> None:
    """The BS.1770 Annex 3 channel weight as a map of the reproduction layout."""
    print("Generating channel_weight_map.svg...")
    from phonometry import broadcast

    az = np.linspace(-180.0, 180.0, 361)
    el = np.linspace(-90.0, 90.0, 181)
    grid_az, grid_el = np.meshgrid(az, el)
    weight = broadcast.channel_weight(grid_az, grid_el)
    high = float(np.max(weight))

    _fig, ax = plt.subplots(figsize=(11, 5.6))
    # contourf, not pcolormesh: the map is two-valued with straight
    # boundaries, so a filled contour keeps the SVG to a handful of paths.
    ax.contourf(
        grid_az,
        grid_el,
        weight,
        levels=[0.5 * (1.0 + high), 2.0],
        colors=[theme_fill(COLOR_PRIMARY, ax)],
        zorder=0,
    )
    ax.contour(
        grid_az,
        grid_el,
        weight,
        levels=[0.5 * (1.0 + high)],
        colors=[COLOR_FG],
        linewidths=1.4,
    )
    for sign in (-1.0, 1.0):
        ax.text(
            sign * 90.0,
            20.0,
            f"{high:.2f}\n(+1.5 dB)",
            ha="center",
            va="center",
            fontsize=11,
            fontweight="bold",
        )
    ax.text(0.0, 62.0, "1.0 everywhere else", ha="center", fontsize=11)
    ax.annotate(
        "$60° \\leq |\\mathrm{azimuth}| \\leq 120°$,  $|\\mathrm{elevation}| < 30°$",
        (0.0, -50.0),
        ha="center",
        fontsize=10,
    )

    speakers = (
        ("L", -30.0, 0.0),
        ("R", 30.0, 0.0),
        ("C", 0.0, 0.0),
        ("Ls", -110.0, 0.0),
        ("Rs", 110.0, 0.0),
        ("U+110", 110.0, 45.0),
    )
    for name, a, e in speakers:
        ax.plot([a], [e], "o", color=COLOR_SECONDARY, markersize=8)
        # Rs sits 10 degrees inside the edge of its region, so its label goes
        # to the left of it, into the region, rather than across the edge.
        left = name == "Rs"
        ax.annotate(
            f"{name}  ({broadcast.channel_weight(a, e):.2f})",
            (a, e),
            textcoords=_OFFSET_POINTS,
            xytext=(-9 if left else 9, -16),
            ha="right" if left else "left",
            fontsize=9,
            color=COLOR_SECONDARY,
        )
    ax.set(
        xlabel="Azimuth [°]", ylabel="Elevation [°]", xlim=(-180, 180), ylim=(-90, 90)
    )
    ax.set_xticks([-180, -120, -60, 0, 60, 120, 180])
    ax.set_yticks([-90, -30, 0, 30, 90])
    ax.set_title(
        "BS.1770 Annex 3: the weight is a property of the loudspeaker position", pad=12
    )
    ax.grid(color=COLOR_GRID, linestyle=":", alpha=0.6)
    plt.tight_layout()
    save_figure(output_dir, "channel_weight_map.svg")
    plt.close()


def generate_sound_power_grades_declaration(output_dir: str) -> None:
    """What the grade buys, and what the declaration has to absorb.

    Left: one measured LWA = 92.4 dB carried by the three accuracy grades,
    each interval computed through ``precision_uncertainty``. Right: the
    ISO 4871 Annex B example, declared value against verification level.
    """
    print("Generating sound_power_grades_declaration.svg...")
    from phonometry import emission

    lwa = 92.4
    grades = (
        ("Grade 1\nISO 3741 / 3745", 0.5),
        ("Grade 2\nISO 3744 / 9614-2", 1.5),
        ("Grade 3\nISO 3746", 3.0),
    )
    sigma_omc = 0.0

    _fig, (axl, axr) = plt.subplots(1, 2, figsize=(12, 5.2))
    for k, (_name, sigma_r0) in enumerate(grades):
        u = float(emission.precision_uncertainty(sigma_r0, sigma_omc, 2.0))
        axl.errorbar(
            [k],
            [lwa],
            yerr=[[u], [u]],
            fmt="o",
            markersize=8,
            capsize=10,
            elinewidth=2.4,
            color=COLOR_PRIMARY,
        )
        axl.annotate(
            f"$U$ = {u:.1f} dB",
            (k, lwa - u),
            textcoords=_OFFSET_POINTS,
            xytext=(0, -16),
            ha="center",
            va="top",
            fontsize=10,
        )
    axl.axhline(
        93.0,
        color=COLOR_SECONDARY,
        linestyle="--",
        linewidth=1.6,
        label="declared limit 93 dB(A)",
    )
    axl.set_xticks(range(len(grades)))
    axl.set_xticklabels([name for name, _ in grades], fontsize=9)
    # Half a grade of room either side: at the default margins the outer two
    # "U =" readings ran out across the spines, the first over the "90" of
    # the level axis.
    axl.set_xlim(-0.5, len(grades) - 0.5)
    axl.set_ylabel("$L_{W\\!\\mathrm{A}}$ [dB re 1 pW]")
    axl.set_ylim(84.0, 101.0)
    axl.set_title(
        "One measurement, three grades: 92.4 dB(A) against a 93 dB limit", pad=12
    )
    axl.grid(axis="y", color=COLOR_GRID, linestyle="-")
    axl.legend(loc="upper left", fontsize=9)

    modes = (
        ("Operating mode 1", 88.0, 2.0, 89.0),
        ("Operating mode 2", 95.0, 2.0, 98.0),
    )
    for k, (_name, level, k_wa, l1) in enumerate(modes):
        axr.bar(
            [k],
            [level],
            width=0.5,
            color=COLOR_PRIMARY,
            label="$L_{W\\!\\mathrm{A}}$" if k == 0 else None,
        )
        axr.bar(
            [k],
            [k_wa],
            width=0.5,
            bottom=level,
            color=COLOR_MUTED,
            label="$K_{W\\!\\mathrm{A}}$" if k == 0 else None,
        )
        axr.plot(
            [k],
            [l1],
            "D",
            color=COLOR_SECONDARY,
            markersize=10,
            label="verification level $L_1$" if k == 0 else None,
        )
        verdict = "verified" if l1 <= level + k_wa else "not verified"
        axr.annotate(
            f"$L_{{W\\!\\mathrm{{Ad}}}}$ = {level + k_wa:.0f} dB\n"
            f"$L_1$ = {l1:.0f} dB\n{verdict}",
            (k, max(l1, level + k_wa) + 1.4),
            ha="center",
            fontsize=9,
        )
    axr.set_xticks(range(len(modes)))
    axr.set_xticklabels([name for name, *_ in modes], fontsize=9)
    axr.set_ylabel("A-weighted sound power level [dB]")
    axr.set_ylim(80.0, 106.0)
    axr.set_title(
        "ISO 4871 Annex B: $L_{W\\!\\mathrm{Ad}} = "
        "L_{W\\!\\mathrm{A}} + K_{W\\!\\mathrm{A}}$, "
        "verified when $L_1 \\leq L_{W\\!\\mathrm{Ad}}$",
        pad=12,
    )
    axr.grid(axis="y", color=COLOR_GRID, linestyle="-")
    axr.legend(loc="upper left", fontsize=9)

    plt.tight_layout()
    save_figure(output_dir, "sound_power_grades_declaration.svg")
    plt.close()


def generate_field_indicators(output_dir: str) -> None:
    """ISO 9614-1 F2/F3/F4 per band vs dynamic capability via FieldIndicators.plot()."""
    print("Generating field_indicators.svg...")
    from phonometry import emission

    # A 10-position discrete-point scan (ISO 9614-1) of a machine in an
    # ordinary room. The surface pressure is nearly uniform; the normal
    # intensity per band is set so the pressure-intensity gap widens towards
    # low frequency (the field turns reactive), with two inward-flowing
    # positions in the 125 Hz band (F3 rises above F2 there).
    freqs = np.array([125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0])
    delta_pi = np.array([10.5, 8.5, 6.0, 4.5, 3.5, 3.0])  # target Lp - L|In| per band
    rng = np.random.default_rng(9614)
    lp = 78.0 + rng.normal(0.0, 0.4, (10, freqs.size))
    i_mean = 10.0 ** ((78.0 - delta_pi) / 10.0) * 1.0e-12
    i_n = i_mean[None, :] * (1.0 + rng.normal(0.0, 0.18, (10, freqs.size)))
    # Two positions see net inward flow in the 125 Hz band; rescale the rest so
    # the algebraic band mean keeps its target (the band stays determinable).
    i_n[:2, 0] = -0.35 * i_mean[0]
    i_n[2:, 0] *= (10.0 * i_mean[0] - i_n[:2, 0].sum()) / i_n[2:, 0].sum()

    fi = emission.field_indicators(lp, i_n, frequencies=freqs)
    ld = emission.dynamic_capability_index(18.0)  # delta_pI0 = 18 dB, K = 10 dB
    _fig, ax = plt.subplots(figsize=(10, 6))
    # The result's own .plot() draws F2 and F3 per band, the dynamic
    # capability Ld (criterion 1: adequate where Ld > F2) and F4 on a twin axis.
    fi.plot(ax=ax, dynamic_capability=ld, language=_LANG)
    plt.tight_layout()
    save_figure(output_dir, "field_indicators.svg")
    plt.close()


def generate_intensity_class(output_dir: str) -> None:
    """Measured delta_pI0 of a p-p chain over the IEC 61043 Table 2 masks."""
    print("Generating intensity_class.svg...")
    from phonometry import emission

    # A complete instrument verified with the common 12 mm spacer, so the
    # printed 25 mm minima come down by 10 log10(12/25) = -3.2 dB (Table 2,
    # Note 1). The measured index is modelled from the physics behind the
    # table: a residual channel phase mismatch phi_s turns into
    # delta_pI0 = 10 log10(kd/phi_s), so a mismatch that is constant in degrees
    # already buys 10 dB per decade of index - which is exactly the slope of
    # the Table 2 requirement below 250 Hz. Above 1 kHz the mismatch of a real
    # chain grows with frequency instead of staying put, so the index levels
    # off where the requirement does.
    spacing = 0.012
    freqs = emission.residual_index_limits("instrument", spacing_m=spacing).frequencies
    phase_mismatch = 0.05 * np.maximum(1.0, freqs / 1000.0)  # degrees
    measured = emission.residual_index_from_phase_mismatch(
        phase_mismatch, frequency=freqs, spacing_m=spacing
    )
    # A vent resonance of the capsules costs 4 dB around 100 Hz, the one band
    # that drops out of class 1 and drags the whole verdict down to class 2.
    measured = measured - 4.0 * np.exp(-(((np.log(freqs / 100.0)) / 0.25) ** 2))

    result = emission.verify_intensity_class(
        measured, frequencies=freqs, spacing_m=spacing
    )
    _fig, ax = plt.subplots(figsize=(10, 6))
    # The result's own .plot() shades the pass region of the achieved class and
    # rings the bands that cost the chain the next class up.
    result.plot(ax=ax, language=_LANG)
    plt.tight_layout()
    save_figure(output_dir, "intensity_class.svg")
    plt.close()


def generate_silencer_side_branch(output_dir: str) -> None:
    """Helmholtz and quarter-wave side branches shorting the duct at tuning."""
    print("Generating silencer_side_branch.svg...")
    from phonometry import noise_control

    freqs = np.linspace(20.0, 600.0, 4000)
    hr = noise_control.helmholtz_resonator(
        freqs,
        duct_area=0.01,
        neck_area=1e-4,
        neck_length=0.02,
        cavity_volume=1e-3,
    )
    qw = noise_control.quarter_wave_resonator(
        freqs, duct_area=0.01, length=0.3, branch_area=2e-3
    )

    _fig, ax = plt.subplots(figsize=(10, 6))
    ax.plot(
        freqs,
        hr.transmission_loss,
        color=COLOR_PRIMARY,
        lw=1.8,
        label="Helmholtz resonator",
    )
    ax.plot(
        freqs,
        qw.transmission_loss,
        color=COLOR_SECONDARY,
        lw=1.8,
        ls="--",
        label="Quarter-wave tube",
    )
    for resonances in (hr.resonances, qw.resonances):
        if resonances is not None:
            ax.axvline(float(resonances[0]), color=COLOR_TERTIARY, ls=":", lw=1.0)
    ax.set_xlim(20.0, 600.0)
    ax.set_ylim(0.0, 50.0)
    format_frequency_axis(ax, 20.0, 600.0, language=_LANG)
    ax.set_xlabel(LABEL_FREQ_HZ)
    ax.set_ylabel("Transmission loss [dB]")
    ax.set_title(
        "Side-branch resonators: transmission loss (Bies Eqs. 8.44, 8.46)", pad=10
    )
    ax.grid(visible=True, which="both", alpha=0.4)
    ax.legend(loc="upper right", fontsize="small")
    plt.tight_layout()
    save_figure(output_dir, "silencer_side_branch.svg")
    plt.close()


def generate_hvac_end_reflection(output_dir: str) -> None:
    """ASHRAE duct end reflection loss for three diameters (HVACSpectrumResult)."""
    print("Generating hvac_end_reflection.svg...")
    from phonometry.noise_control import hvac

    bands = [63.0, 125.0, 250.0, 500.0, 1000.0, 2000.0]
    _fig, ax = plt.subplots(figsize=(10, 6))
    for diameter_m, color in (
        (0.15, COLOR_PRIMARY),
        (0.30, COLOR_SECONDARY),
        (0.60, COLOR_TERTIARY),
    ):
        er = hvac.end_reflection_loss(bands, diameter_m=diameter_m, termination="flush")
        ax.semilogx(
            np.asarray(er.frequencies),
            np.asarray(er.values),
            "o-",
            color=color,
            lw=1.8,
            ms=4,
            label=f"$D$ = {int(diameter_m * 1000)} mm",
        )
    ax.set_xlim(50.0, 2500.0)
    ax.set_ylim(bottom=0.0)
    format_frequency_axis(ax, 50.0, 2500.0, language=_LANG)
    ax.set_xlabel(LABEL_FREQ_HZ)
    ax.set_ylabel("End reflection loss [dB]")
    ax.set_title("Duct end reflection loss (ASHRAE Table 8.14)", pad=10)
    ax.grid(visible=True, which="both", alpha=0.4)
    ax.legend(loc="upper right", fontsize="small", title="Duct diameter")
    plt.tight_layout()
    save_figure(output_dir, "hvac_end_reflection.svg")
    plt.close()


def generate_duct_attenuation_elements(output_dir: str) -> None:
    """The eight element models of section 3, drawn instead of printed."""
    print("Generating duct_attenuation_elements.svg...")
    from phonometry.noise_control import hvac

    inch, foot = 0.0254, 0.3048
    bands = np.array([63.0, 125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0, 8000.0])
    _fig, axes = plt.subplots(2, 2, figsize=(12.4, 8.6))

    ax = axes[0][0]
    runs = (
        (
            "Bare",
            hvac.unlined_rectangular_duct_attenuation(
                bands, 36 * inch, 24 * inch, 5 * foot
            ),
            COLOR_FG,
            ":",
        ),
        (
            "Externally wrapped",
            hvac.unlined_rectangular_duct_attenuation(
                bands, 36 * inch, 24 * inch, 5 * foot, wrapped=True
            ),
            COLOR_TERTIARY,
            "-.",
        ),
        (
            "25 mm lining, insertion loss",
            hvac.lined_rectangular_duct_attenuation(
                bands, 36 * inch, 24 * inch, 5 * foot, 1 * inch
            ),
            COLOR_SECONDARY,
            "--",
        ),
        (
            "25 mm lining + side walls",
            hvac.lined_rectangular_duct_attenuation(
                bands, 36 * inch, 24 * inch, 5 * foot, 1 * inch, include_unlined=True
            ),
            COLOR_PRIMARY,
            "-",
        ),
    )
    for label, res, color, style in runs:
        ax.semilogx(
            bands,
            np.asarray(res.values),
            style,
            color=color,
            lw=1.8,
            marker="o",
            ms=4,
            label=label,
        )
    ax.set_title("(a) 36 × 24 in run, 5 ft", pad=8)
    ax.set_ylabel("Attenuation [dB]")

    ax = axes[0][1]
    for label, kwargs, color, style in (
        ("Square, lined", {"bend_type": "square", "lined": True}, COLOR_PRIMARY, "-"),
        ("Square, bare", {"bend_type": "square"}, COLOR_SECONDARY, "--"),
        ("Square, vanes", {"bend_type": "square", "vanes": True}, COLOR_TERTIARY, "-."),
        ("Round, bare", {"bend_type": "round"}, COLOR_FG, ":"),
    ):
        el = hvac.elbow_insertion_loss(bands, width_m=24 * inch, **kwargs)
        ax.semilogx(
            bands,
            np.asarray(el.values),
            style,
            color=color,
            lw=1.8,
            marker="o",
            ms=4,
            label=label,
        )
    ax.axvline(343.0 / (24 * inch), color=COLOR_FG, lw=1.2, ls=":", alpha=0.7)
    ax.annotate(
        "$W/\\lambda = 1$",
        xy=(343.0 / (24 * inch), 1.0),
        xytext=(700.0, 1.4),
        fontsize="small",
        color=COLOR_FG,
    )
    ax.set_title("(b) One bend, $W$ = 24 in", pad=8)

    ax = axes[1][0]
    methods: tuple[tuple[Literal["bies", "long"], str, str], ...] = (
        ("bies", COLOR_PRIMARY, "-"),
        ("long", COLOR_SECONDARY, "--"),
    )
    for method, color, style in methods:
        er = hvac.end_reflection_loss(bands[:6], diameter_m=0.30, method=method)
        ax.semilogx(
            bands[:6],
            np.asarray(er.values),
            style,
            color=color,
            lw=1.8,
            marker="o",
            ms=4,
            label=f'method="{method}"',
        )
    ax.set_title("(c) Open end, 300 mm flush", pad=8)
    ax.set_ylabel("Attenuation [dB]")
    ax.set_xlabel(LABEL_FREQ_HZ)

    ax = axes[1][1]
    sil = hvac.splitter_silencer_insertion_loss(
        frequencies=bands,
        height_m=24 * inch,
        length=5 * foot,
        airway_widths=[0.125] * 4,
        splitter_thickness_m=0.10,
    )
    ax.semilogx(
        bands,
        np.asarray(sil.values),
        "-",
        color=COLOR_PRIMARY,
        lw=1.9,
        marker="o",
        ms=4,
        label="Geometry-only model, 5 ft, 4 airways",
    )
    ax.plot(
        [63.0, 125.0],
        [16.0, 21.0],
        "D",
        color=COLOR_SECONDARY,
        ms=9,
        mfc="none",
        mew=2.0,
        label="The unit Long's sheet specifies",
    )
    ax.annotate(
        "12.0 dB and 14.4 dB of low-frequency\nperformance the model cannot see",
        xy=(66.0, 10.0),
        xytext=(150.0, 3.0),
        fontsize="small",
        color=COLOR_SECONDARY,
        arrowprops={"arrowstyle": "->", "color": COLOR_SECONDARY, "lw": 1.0},
    )
    ax.set_title("(d) Splitter silencer", pad=8)
    ax.set_xlabel(LABEL_FREQ_HZ)

    for row in axes:
        for ax in row:
            ax.set_xlim(50.0, 10000.0)
            ax.set_ylim(bottom=0.0)
            format_frequency_axis(ax, 50.0, 10000.0, language=_LANG)
            ax.grid(visible=True, which="both", alpha=0.4)
            # Three of the four panels rise to the right and leave the top
            # left empty. Panel (c) is the one that falls from its first
            # band, and the legend there sat on the 63 Hz point of both
            # curves: the blue marker showed half of itself under the frame
            # and the red one not at all.
            corner = "upper right" if ax is axes[1][0] else "upper left"
            ax.legend(loc=corner, fontsize="x-small")
    plt.tight_layout()
    save_figure(output_dir, "duct_attenuation_elements.svg")
    plt.close()


def generate_duct_sheet_verification(output_dir: str) -> None:
    """Which rows of Long's Table 14.9 the printed equations reproduce."""
    print("Generating duct_sheet_verification.svg...")
    from phonometry import noise_control, room
    from phonometry.noise_control import hvac

    inch, foot = 0.0254, 0.3048
    cfm, in_wg = 0.0004719474432, 249.0
    bands = np.array([63.0, 125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0, 8000.0])

    fan = noise_control.fan_sound_power(
        volume_flow=5000 * cfm,
        fan_static_pressure_pa=2 * in_wg,
        fan_type="forward_curved",
        relative_efficiency_percent=80.0,
    )
    flex = hvac.flexible_duct_insertion_loss(
        bands[:7], diameter_m=12 * inch, length=6 * foot
    )
    lined_small = hvac.lined_rectangular_duct_attenuation(
        bands, 18 * inch, 12 * inch, 6 * foot, 1 * inch, include_unlined=True
    )
    lined_large = hvac.lined_rectangular_duct_attenuation(
        bands, 36 * inch, 24 * inch, 5 * foot, 1 * inch, include_unlined=True
    )
    diffuser = hvac.diffuser_sound_power(
        bands, (24 * inch) ** 2, volume_flow=312 * cfm, pressure_drop_pa=0.05 * in_wg
    )
    # room.NC_OCTAVE_BANDS_HZ starts at 16 Hz; the panels start at 63 Hz.
    nc30 = np.asarray(room.nc_curve(30), dtype=float)[2:]

    panels = (
        ("Fan, Eq. 13.1", [90, 86, 82, 79, 77, 75, 71, 61], np.asarray(fan.values)),
        (
            "Flexible duct, 12 in × 6 ft",
            [14, 14, 16, 15, 17, 22, 16],
            np.asarray(flex.values),
        ),
        (
            "Lined duct, 18 × 12 in, 6 ft",
            [3, 3, 5, 11, 25, 22, 16, 13],
            np.asarray(lined_small.values),
        ),
        (
            "Lined duct, 36 × 24 in, 5 ft",
            [2, 2, 3, 7, 15, 12, 11, 9],
            np.asarray(lined_large.values),
        ),
        (
            "Supply diffuser, 312 cfm",
            [33, 32, 29, 23, 15, 4, 0, 0],
            np.asarray(diffuser.values),
        ),
        ("NC 30 curve", [57, 48, 41, 35, 31, 29, 28, 27], nc30),
    )

    _fig, axes = plt.subplots(2, 3, figsize=(13.0, 7.6))
    for ax, (title, sheet_row, model_row) in zip(axes.ravel(), panels, strict=True):
        printed = np.asarray(sheet_row, dtype=float)
        computed = np.asarray(model_row, dtype=float)
        n = min(printed.size, computed.size)
        printed, computed, axis = printed[:n], computed[:n], bands[:n]
        ax.fill_between(
            axis, printed, computed, color=theme_fill(COLOR_SECONDARY, ax), zorder=0
        )
        ax.semilogx(
            axis, printed, "o", color=COLOR_FG, ms=6, label="Long's printed row"
        )
        ax.semilogx(
            axis, computed, "-", color=COLOR_PRIMARY, lw=1.9, label="the library"
        )
        # Long floors an absent row at 0 dB, so a band the sheet prints as
        # zero carries no level to disagree about.
        carries = printed > 0.0
        worst = float(np.max(np.abs(printed - computed)[carries]))
        ax.set_title(
            f"{title}  (worst $\\Delta$ {worst:.0f} dB)", fontsize="medium", pad=7
        )
        ax.set_xlim(50.0, 10000.0)
        format_frequency_axis(ax, 50.0, 10000.0, language=_LANG)
        ax.grid(visible=True, which="both", alpha=0.4)
        ax.legend(loc="best", fontsize="x-small")
    for ax in axes[1]:
        ax.set_xlabel(LABEL_FREQ_HZ)
    for ax in axes[:, 0]:
        ax.set_ylabel("Level [dB]")
    plt.tight_layout()
    save_figure(output_dir, "duct_sheet_verification.svg")
    plt.close()


def generate_duct_regenerated_noise(output_dir: str) -> None:
    """The two velocity laws of section 4, as slopes rather than as numbers."""
    print("Generating duct_regenerated_noise.svg...")
    from phonometry import noise_control
    from phonometry.noise_control import hvac

    inch, cfm, in_wg = 0.0254, 0.0004719474432, 249.0
    bands = np.array([63.0, 125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0, 8000.0])
    _fig, axes = plt.subplots(1, 2, figsize=(12.6, 5.6))

    ax = axes[0]
    for velocity, color in (
        (5.0, COLOR_TERTIARY),
        (10.0, COLOR_PRIMARY),
        (20.0, COLOR_SECONDARY),
        (40.0, COLOR_FG),
    ):
        res = hvac.silencer_self_noise(
            bands, airway_velocity=velocity, n_passages=5, height_m=24 * inch
        )
        ax.semilogx(
            bands,
            np.asarray(res.values),
            "o-",
            color=color,
            lw=1.8,
            ms=4,
            label=f"{velocity:.0f} m/s",
        )
    ax.annotate(
        "$55\\,\\mathrm{lg}(V/V_0)$: 16.6 dB per\ndoubling, every band",
        xy=(250.0, 55.0),
        # The four curves are the same curve 16.6 dB apart, so the corridor
        # between two of them is the only room on the panel and it slopes
        # down to the right while the note stays level. Two dB lower than it
        # used to sit: at 26 dB the last word reached the 10 m/s curve, which
        # has fallen to 30 dB by the time the Spanish line ends.
        xytext=(400.0, 24.0),
        fontsize="small",
        color=COLOR_FG,
        arrowprops={"arrowstyle": "->", "color": COLOR_FG, "lw": 1.0},
    )
    ax.set_title("Silencer self-noise (Long Eq. 14.31)", pad=10)
    ax.set_ylabel("Regenerated $L_W$ [dB re 1 pW]")
    # Bottom left, where the four curves leave the whole corner empty, and not
    # the top right the English legend fitted into: the Spanish title is half
    # again as wide, and the box it sizes reached back to 500 Hz and closed
    # over the 40 m/s point at 1 kHz.
    ax.legend(loc="lower left", fontsize="small", title="Airway velocity")

    ax = axes[1]
    for flow, color in (
        (312.0, COLOR_TERTIARY),
        (624.0, COLOR_PRIMARY),
        (1248.0, COLOR_SECONDARY),
    ):
        res = hvac.diffuser_sound_power(
            bands,
            (24 * inch) ** 2,
            volume_flow=flow * cfm,
            pressure_drop_pa=0.05 * in_wg,
        )
        velocity = flow * cfm / (24 * inch) ** 2
        peak = 48.8 * velocity / 0.3048
        ax.semilogx(
            bands,
            np.asarray(res.values),
            "o-",
            color=color,
            lw=1.8,
            ms=4,
            label=f"{flow:.0f} cfm ({velocity:.1f} m/s)",
        )
        ax.axvline(peak, color=color, lw=1.0, ls=":")
    limit = noise_control.air_terminal_velocity_limit(30, opening="supply")
    ax.annotate(
        f"peak band $f_\\mathrm{{P}} = 48.8\\,U_\\mathrm{{G}}$ moves "
        f"up one octave per\n"
        f"doubling of the face velocity; ASHRAE Table 9 caps\nthe "
        f"neck of an RC 30 supply outlet at {limit:.1f} m/s",
        xy=(250.0, 33.0),
        # Anchored where the Spanish edition fits, not where the English one
        # would sit: the translated note is a hundred points wider, and from
        # 340 Hz its box ran past the right spine and finished outside the
        # panel. The English one has the room to spare.
        #
        # The height is chosen the same way. The three flows are the same
        # curve shifted an octave at a time, so every one of them has a point
        # at 15.9 dB and another at 5.9, and the box is tall enough to reach
        # from one row to the other: at 12 dB it sat on the 15.9 dB row and
        # swallowed one point of each curve. Between the two rows it hides
        # only the slopes, which is what a backing is for.
        xytext=(200.0, 8.6),
        fontsize="small",
        color=COLOR_FG,
        zorder=6,
        bbox={
            "boxstyle": "round,pad=0.5",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
        arrowprops={"arrowstyle": "->", "color": COLOR_FG, "lw": 1.0},
    )
    ax.set_title("Diffuser sound power (Long Eqs. 13.27-13.33)", pad=10)
    ax.legend(loc="upper right", fontsize="small", title="24 × 24 in device")

    for ax in axes:
        ax.set_xlim(50.0, 10000.0)
        format_frequency_axis(ax, 50.0, 10000.0, language=_LANG)
        ax.set_xlabel(LABEL_FREQ_HZ)
        ax.grid(visible=True, which="both", alpha=0.4)
    plt.tight_layout()
    save_figure(output_dir, "duct_regenerated_noise.svg")
    plt.close()


def generate_fan_sound_power(output_dir: str) -> None:
    """The source row: the efficiency staircase and the blade-tone increment."""
    print("Generating fan_sound_power.svg...")
    from phonometry import noise_control

    cfm, in_wg = 0.0004719474432, 249.0
    volume_flow, static_pressure_pa = 5000 * cfm, 2 * in_wg
    fan_type: Literal["forward_curved"] = "forward_curved"
    _fig, ax = plt.subplots(figsize=(10, 6.4))
    for efficiency, color, style in (
        (90.0, COLOR_TERTIARY, ":"),
        (80.0, COLOR_PRIMARY, "-"),
        (55.0, COLOR_SECONDARY, "--"),
    ):
        fan = noise_control.fan_sound_power(
            volume_flow,
            fan_static_pressure_pa=static_pressure_pa,
            fan_type=fan_type,
            relative_efficiency_percent=efficiency,
        )
        ax.semilogx(
            np.asarray(fan.frequencies),
            np.asarray(fan.values),
            style,
            color=color,
            lw=1.9,
            marker="o",
            ms=4,
            label=f"{efficiency:.0f} % of peak static efficiency "
            f"(+{noise_control.fan_efficiency_correction(relative_efficiency_percent=efficiency):.0f} dB)",
        )
    tone = noise_control.fan_sound_power(
        volume_flow,
        fan_static_pressure_pa=static_pressure_pa,
        fan_type=fan_type,
        relative_efficiency_percent=80.0,
        blade_frequency=2000.0,
    )
    # The same fan again, so the same colour: what changed is the blade tone,
    # not the fan. A shade back rather than an opacity back, which on the dark
    # page took the whole curve back to the page.
    ax.semilogx(
        np.asarray(tone.frequencies),
        np.asarray(tone.values),
        "-",
        color=theme_line(COLOR_PRIMARY, ax, quiet=0.55),
        lw=1.0,
        marker="^",
        ms=4,
        label="the same fan with its blade tone at 2 kHz",
    )
    casing = noise_control.fan_casing_attenuation()
    ax.semilogx(
        np.asarray(casing.frequencies),
        np.asarray(casing.values),
        "-.",
        color=COLOR_FG,
        lw=1.6,
        marker="s",
        ms=4,
        label="Casing attenuation (Table 13.8)",
    )
    # The annotation starts clear of the efficiency inset (the committed
    # asset drew the inset over its first words).
    ax.annotate(
        "the $C_{\\mathrm{BFI}}$ increment is 2 dB and lands whole in "
        "the\noctave containing the blade tone: 500 Hz at "
        "1200 rev/min\n× 24 blades, 2 kHz if the fan is selected "
        "faster",
        xy=(2000.0, 82.0),
        xytext=(460.0, 44.0),
        fontsize="small",
        color=COLOR_FG,
        arrowprops={"arrowstyle": "->", "color": COLOR_FG, "lw": 1.0},
    )
    ax.set_xlim(50.0, 10000.0)
    ax.set_ylim(-4.0, 116.0)
    format_frequency_axis(ax, 50.0, 10000.0, language=_LANG)
    ax.set_xlabel(LABEL_FREQ_HZ)
    ax.set_ylabel("Level [dB]")
    ax.set_title(
        "The fan row: 5000 cfm at 2 in w.g., forward curved (Long Eq. 13.1)", pad=10
    )
    ax.grid(visible=True, which="both", alpha=0.4)
    ax.legend(loc="upper right", fontsize="small")

    inset = ax.inset_axes((0.07, 0.22, 0.33, 0.26))
    grid = np.linspace(40.0, 100.0, 400)
    # The inset exists to show the staircase below the 50 % floor Table 13.6 is
    # tabulated from, which is exactly what HVACWarning is there to flag. The
    # warning is aimed at a caller who passed a fraction where a percentage was
    # wanted, not at a figure drawing the extrapolation on purpose, so it is
    # silenced here and nowhere wider: a warnings-as-errors run would otherwise
    # stop before writing the asset.
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", noise_control.HVACWarning)
        corrections = [
            noise_control.fan_efficiency_correction(relative_efficiency_percent=v)
            for v in grid
        ]
    inset.plot(grid, corrections, color=COLOR_PRIMARY, lw=1.8)
    inset.set_xlabel("static efficiency [% of peak]", fontsize="x-small")
    inset.set_ylabel("$C_{\\mathrm{EFF}}$ [dB]", fontsize="x-small")
    inset.tick_params(labelsize="x-small")
    inset.grid(visible=True, alpha=0.4)
    localize_panel(inset)
    plt.tight_layout()
    save_figure(output_dir, "fan_sound_power.svg")
    plt.close()


def generate_hvac_elbow_flow_noise(output_dir: str) -> None:
    """The bend a designer chooses, and the noise the same bend regenerates."""
    print("Generating hvac_elbow_flow_noise.svg...")
    from phonometry.noise_control import hvac

    bands = np.array([63.0, 125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0, 8000.0])
    width = 0.3
    _fig, axes = plt.subplots(1, 2, figsize=(12.6, 5.4))

    ax = axes[0]
    families = (
        ("Square, lined", {"bend_type": "square", "lined": True}, COLOR_PRIMARY, "-"),
        ("Square, bare", {"bend_type": "square"}, COLOR_SECONDARY, "--"),
        ("Square, vanes", {"bend_type": "square", "vanes": True}, COLOR_TERTIARY, "-."),
        ("Round, bare", {"bend_type": "round"}, COLOR_FG, ":"),
    )
    for label, kwargs, color, style in families:
        el = hvac.elbow_insertion_loss(bands, width_m=width, **kwargs)
        ax.semilogx(
            np.asarray(el.frequencies),
            np.asarray(el.values),
            style,
            color=color,
            lw=1.8,
            marker="o",
            ms=4,
            label=label,
        )
    f_unity = 343.0 / width
    ax.axvline(f_unity, color=COLOR_FG, lw=1.2, ls=":", alpha=0.7)
    ax.annotate(
        "$W/\\lambda = 1$\n($W$ = 0.30 m, 1143 Hz)",
        xy=(f_unity, 1.6),
        xytext=(1.35 * f_unity, 1.2),
        fontsize="small",
        color=COLOR_FG,
    )
    ax.set_xlim(50.0, 10000.0)
    ax.set_ylim(bottom=0.0)
    format_frequency_axis(ax, 50.0, 10000.0, language=_LANG)
    ax.set_xlabel(LABEL_FREQ_HZ)
    ax.set_ylabel("Insertion loss [dB per bend]")
    ax.set_title("Elbow insertion loss (ASHRAE Table 8.11)", pad=10)
    ax.grid(visible=True, which="both", alpha=0.4)
    ax.legend(loc="upper left", fontsize="small")

    ax = axes[1]
    for velocity, color in (
        (5.0, COLOR_TERTIARY),
        (10.0, COLOR_PRIMARY),
        (20.0, COLOR_SECONDARY),
    ):
        fn = hvac.flow_noise_straight_duct(bands, flow_velocity=velocity, area=0.04)
        ax.semilogx(
            np.asarray(fn.frequencies),
            np.asarray(fn.values),
            "o-",
            color=color,
            lw=1.8,
            ms=4,
            label=f"Straight duct, $U$ = {velocity:.0f} m/s",
        )
    bend = hvac.flow_noise_bend(bands, flow_velocity=10.0, area=0.04, height_m=0.2)
    ax.semilogx(
        np.asarray(bend.frequencies),
        np.asarray(bend.values),
        "s--",
        color=COLOR_FG,
        lw=1.8,
        ms=4,
        label="Mitred bend, $U$ = 10 m/s",
    )
    ax.annotate(
        "one bend at 10 m/s beats\na straight run at 20 m/s\nbelow 500 Hz",
        xy=(125.0, 57.8),
        xytext=(56.0, 73.5),
        va="top",
        fontsize="small",
        color=COLOR_FG,
        arrowprops={"arrowstyle": "->", "color": COLOR_FG, "lw": 1.0, "shrinkB": 5.0},
    )
    ax.set_xlim(50.0, 10000.0)
    ax.set_ylim(-16.0, 76.0)
    ax.set_yticks(np.arange(-10.0, 71.0, 10.0))
    format_frequency_axis(ax, 50.0, 10000.0, language=_LANG)
    ax.set_xlabel(LABEL_FREQ_HZ)
    ax.set_ylabel("Regenerated $L_W$ [dB re 1 pW]")
    ax.set_title("Flow-generated sound power (VDI 2081, Bies Eq. 8.252)", pad=10)
    ax.grid(visible=True, which="both", alpha=0.4)
    ax.legend(loc="upper right", fontsize="small")

    plt.tight_layout()
    save_figure(output_dir, "hvac_elbow_flow_noise.svg")
    plt.close()


def _long_duct_paths() -> tuple[Any, Any]:
    """The supply and return paths of Long's worked HVAC sheet (Table 14.9).

    Every row is the one printed in the sheet, including the manufacturer data
    for the silencers and the terminal devices, so the figure shows what the
    published calculation delivers into the room rather than a re-derivation.
    """
    from phonometry import noise_control

    bands = [63.0, 125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0, 8000.0]
    fan = [90.0, 86.0, 82.0, 79.0, 77.0, 75.0, 71.0, 61.0]
    source = "Fan, centrifugal FC, 5000 cfm, 2 in w.g."
    supply = noise_control.duct_path(
        frequencies=bands,
        source_level=fan,
        elements=[
            noise_control.DuctElement(
                label="Elbow, 36 x 24 in, unlined",
                attenuation=[0, 1, 2, 3, 3, 3, 3, 3],
                self_noise=[41, 39, 36, 29, 20, 6, 0, 0],
                code="2",
            ),
            noise_control.DuctElement(
                label="Silencer, 3 ft, standard pressure drop",
                attenuation=[7, 12, 16, 28, 35, 35, 28, 17],
                self_noise=[49, 43, 44, 42, 42, 45, 35, 24],
                code="3",
            ),
            noise_control.DuctElement(
                label="Duct, 36 x 24 in, 5 ft, 1 in lining",
                attenuation=[2, 2, 3, 7, 15, 12, 11, 9],
                code="4",
            ),
            noise_control.DuctElement(
                label="Split, 25 per cent", attenuation=6.0, code="5"
            ),
            noise_control.DuctElement(
                label="Duct, 18 x 12 in, 6 ft, 1 in lining",
                attenuation=[3, 3, 5, 11, 25, 22, 16, 13],
                code="6",
            ),
            noise_control.DuctElement(
                label="Flexible duct, 12 in, 6 ft",
                attenuation=[14, 14, 16, 15, 17, 22, 16, 13],
                code="7",
            ),
            noise_control.DuctElement(
                label="Rectangular diffuser, 312 cfm",
                attenuation=None,
                self_noise=[33, 32, 29, 23, 15, 4, 0, 0],
                code="8",
            ),
        ],
        room_effect=[6, 6, 5, 5, 6, 7, 6, 6],
        source_label=source,
        target=30.0,
        label="Supply",
    )
    ret = noise_control.duct_path(
        frequencies=bands,
        source_level=fan,
        elements=[
            noise_control.DuctElement(
                label="Elbow, 36 x 24 in, unlined",
                attenuation=[0, 1, 2, 3, 3, 3, 3, 3],
                self_noise=[43, 42, 39, 33, 24, 12, 0, 0],
                code="2",
            ),
            noise_control.DuctElement(
                label="Silencer, 5 ft, low-frequency type",
                attenuation=[16, 21, 35, 41, 41, 28, 21, 15],
                self_noise=[51, 49, 53, 56, 56, 59, 60, 53],
                code="3",
            ),
            noise_control.DuctElement(
                label="Elbow, 36 x 24 in, lined, 1 in",
                attenuation=[1, 2, 3, 4, 5, 6, 8, 10],
                self_noise=[39, 38, 34, 28, 18, 4, 0, 0],
                code="4",
            ),
            noise_control.DuctElement(
                label="Plenum, 800 sq ft, 50 per cent lined",
                attenuation=[12, 13, 19, 20, 20, 20, 21, 21],
                code="5",
            ),
            noise_control.DuctElement(
                label="Rectangular grille, 24 x 24 in, 563 cfm",
                attenuation=None,
                self_noise=[30, 29, 26, 20, 12, 1, 0, 0],
                code="6",
            ),
        ],
        room_effect=[9, 8, 6, 8, 8, 8, 9, 10],
        source_label=source,
        target=30.0,
        label="Return",
    )
    return supply, ret


def generate_duct_path_cascade(output_dir: str) -> None:
    """Long Table 14.9 supply + return duct paths against NC 30."""
    print("Generating duct_path_cascade.svg...")
    from phonometry import noise_control

    supply, ret = _long_duct_paths()
    total = noise_control.combine_duct_paths([supply, ret], label="Supply + return")

    _fig, ax = plt.subplots(figsize=(10, 6))
    # The result's own .plot() draws each contributing path, the received
    # spectrum and the design criterion curve.
    total.plot(ax=ax, language=_LANG)
    ax.set_ylim(-6.0, 62.0)
    ax.set_title("Duct-borne noise into the room: supply, return and NC 30", pad=10)
    plt.tight_layout()
    save_figure(output_dir, "duct_path_cascade.svg")
    plt.close()


def generate_enclosure_required_tl(output_dir: str) -> None:
    """Norton problem 4.16: the panel TL an enclosure needs, band by band."""
    print("Generating enclosure_required_tl.svg...")
    from phonometry import noise_control, room

    bands = np.array([63.0, 125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0, 8000.0])
    wool = [0.10, 0.20, 0.45, 0.65, 0.75, 0.80, 0.80, 0.80]
    concrete = [0.01, 0.01, 0.01, 0.02, 0.02, 0.02, 0.03, 0.03]
    lp1 = np.array([72.0, 79.0, 81.0, 84.0, 83.0, 81.0, 80.0, 75.0])
    nc45 = np.array([67.0, 60.0, 54.0, 49.0, 46.0, 44.0, 43.0, 41.0])
    radiating = 2 * (2.5 * 2.5) + 2 * (3.5 * 2.5) + 2.5 * 3.5
    machine = 2 * (1.5 * 1.5) + 2 * (2.5 * 1.5) + 1.5 * 2.5
    bare_floor = 2.5 * 3.5 - 1.5 * 2.5
    alpha = room.mean_absorption([(radiating, wool), (bare_floor + machine, concrete)])

    def _required(model: Literal["bies", "norton"]) -> "EnclosureInsertionLossResult":
        return noise_control.enclosure_required_transmission_loss(
            lp1 - nc45,
            radiating,
            radiating + bare_floor + machine,
            alpha,
            frequencies=bands,
            model=model,
        )

    norton, bies = _required("norton"), _required("bies")
    printed = np.array([14.4, 25.2, 28.9, 34.4, 35.2, 34.7, 34.7, 31.6])

    _fig, ax = plt.subplots(figsize=(10, 6))
    ax.bar(
        np.arange(bands.size) - 0.16,
        lp1 - nc45,
        width=0.32,
        color=theme_fill(COLOR_TERTIARY, ax),
        edgecolor=COLOR_TERTIARY,
        label="Target $\\mathrm{IL}$ = $L_{p1}$ − NC 45",
    )
    ax.bar(
        np.arange(bands.size) + 0.16,
        np.asarray(norton.correction, dtype=float),
        width=0.32,
        color=theme_fill(COLOR_SECONDARY, ax),
        edgecolor=COLOR_SECONDARY,
        label="Interior correction $10\\,\\lg(S_\\mathrm{E}/R_\\mathrm{i})$",
    )
    ax.plot(
        np.arange(bands.size),
        np.asarray(norton.panel_transmission_loss, dtype=float),
        "o-",
        color=COLOR_PRIMARY,
        lw=2.0,
        ms=6,
        label="Required panel $R$ (Norton)",
    )
    ax.plot(
        np.arange(bands.size),
        np.asarray(bies.panel_transmission_loss, dtype=float),
        "--",
        color=COLOR_FG,
        lw=1.6,
        label="Required panel $R$ (Bies default)",
    )
    ax.plot(
        np.arange(bands.size),
        printed,
        "D",
        color=COLOR_PRIMARY,
        ms=7,
        mfc="none",
        label="Norton's printed answer",
    )
    ax.axhline(0.0, color=COLOR_GRID, lw=1.0)
    ax.annotate(
        "the peak: the lining works and\nthe compressor is still loud",
        xy=(4.0, 35.2),
        xytext=(4.4, 18.0),
        fontsize="small",
        color=COLOR_FG,
        # It is set down among the correction bars, whose outlines cross both
        # of its lines, so it takes the chip.
        zorder=6,
        bbox={
            "boxstyle": "round,pad=0.4",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
        arrowprops={"arrowstyle": "->", "color": COLOR_FG, "lw": 1.0},
    )
    ax.set_xticks(np.arange(bands.size))
    ax.set_xticklabels(["63", "125", "250", "500", "1k", "2k", "4k", "8k"])
    ax.set_xlabel(LABEL_FREQ_HZ)
    ax.set_ylabel("Level [dB]")
    ax.set_title("What the enclosure panels have to be: Norton problem 4.16", pad=10)
    ax.set_ylim(-5.0, 45.0)
    ax.grid(visible=True, axis="y", alpha=0.4)
    ax.legend(loc="upper left", fontsize="small", ncol=2)
    plt.tight_layout()
    save_figure(output_dir, "enclosure_required_tl.svg")
    plt.close()


def generate_room_to_room_partitions(output_dir: str) -> None:
    """Norton problem 4.21: three partitions, one room, one gap curve."""
    print("Generating room_to_room_partitions.svg...")
    from phonometry import noise_control, room

    bands = np.array([125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0])
    receiving = np.asarray(
        room.equivalent_absorption_area(
            [
                (102.0, [0.04, 0.04, 0.09, 0.15, 0.17, 0.23]),  # walls
                (72.0, [0.02, 0.06, 0.14, 0.37, 0.60, 0.66]),  # floor
                (72.0, [0.30, 0.20, 0.15, 0.05, 0.05, 0.05]),  # ceiling
            ]
        ),
        dtype=float,
    )
    wall_area = 8.0 * 3.0
    partitions = (
        (
            "Two 13 mm wallboards, 64 mm gap",
            [18.0, 27.0, 37.0, 45.0, 43.0, 39.0],
            COLOR_PRIMARY,
            "o-",
        ),
        (
            "125 mm plastered brick",
            [36.0, 36.0, 40.0, 46.0, 54.0, 57.0],
            COLOR_SECONDARY,
            "s--",
        ),
        (
            "Double brick, 50 mm cavity",
            [37.0, 41.0, 48.0, 60.0, 61.0, 61.0],
            COLOR_TERTIARY,
            "^-.",
        ),
    )

    _fig, axes = plt.subplots(2, 1, figsize=(10, 8.4), sharex=True)

    ax = axes[0]
    for label, tl, color, style in partitions:
        res = noise_control.room_to_room_transmission(
            frequencies=bands,
            transmission_loss=tl,
            partition_area=wall_area,
            receiving_absorption=receiving,
            source=noise_control.SourceRoom(level=90.0),
            label=label,
        )
        gap = np.asarray(res.noise_reduction, dtype=float) - np.asarray(tl)
        ax.semilogx(
            bands, gap, style, color=color, lw=1.8, ms=7, mfc="none", label=label
        )
    ax.axhline(0.0, color=COLOR_FG, lw=1.2)
    ax.annotate(
        "the three curves are one curve:\nthe gap belongs to the room, not to the wall",
        xy=(250.0, -0.22),
        xytext=(300.0, -2.6),
        fontsize="small",
        color=COLOR_FG,
        arrowprops={"arrowstyle": "->", "color": COLOR_FG, "lw": 1.0},
    )
    ax.set_ylim(-4.0, 6.5)
    ax.set_ylabel("NR − TL [dB]")
    ax.set_title("What the receiving room adds to (or takes from) the wall", pad=10)
    ax.grid(visible=True, which="both", alpha=0.4)
    ax.legend(loc="upper left", fontsize="small")

    ax = axes[1]
    ax.semilogx(
        bands,
        receiving,
        "o-",
        color=COLOR_PRIMARY,
        lw=1.8,
        ms=6,
        label="Receiving-room absorption $S_2\\alpha_2$",
    )
    ax.axhline(
        wall_area,
        color=COLOR_SECONDARY,
        lw=1.8,
        ls="--",
        label=f"Partition area $S_\\mathrm{{w}}$ = {wall_area:.0f} m²",
    )
    ax.fill_between(
        bands,
        wall_area,
        receiving,
        where=receiving > wall_area,
        color=theme_fill(COLOR_PRIMARY, ax),
        zorder=0,
    )
    ax.annotate(
        "crossing: below it the wall delivers less than its TL,\nabove it, more",
        xy=(430.0, 27.0),
        xytext=(520.0, 8.0),
        fontsize="small",
        color=COLOR_FG,
        arrowprops={"arrowstyle": "->", "color": COLOR_FG, "lw": 1.0},
    )
    ax.set_ylim(0.0, 82.0)
    format_frequency_axis(ax, 110.0, 4600.0, language=_LANG)
    ax.set_xlim(110.0, 4600.0)
    ax.set_xlabel(LABEL_FREQ_HZ)
    ax.set_ylabel("Area [m²]")
    ax.set_title("Why: the same room, band by band", pad=10)
    ax.grid(visible=True, which="both", alpha=0.4)
    ax.legend(loc="upper left", fontsize="small")

    plt.tight_layout()
    save_figure(output_dir, "room_to_room_partitions.svg")
    plt.close()


def _norton_plant_room_chain() -> "RoomToRoomResult":
    """Norton problem 4.18: a blower in a plant room, into the operator room.

    Every number is the one printed in the problem statement, so the figure
    shows the published calculation rather than a re-derivation: the blower
    sound power level, the ceiling, floor and wall absorption of the
    8 x 10 x 3 m plant room, the transmission loss of the separating wall and
    the carpeted floor of the 5 x 5 x 3 m operator room.
    """
    from phonometry import noise_control, room

    bands = [125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0]
    ceiling = [0.07, 0.20, 0.40, 0.52, 0.60, 0.67]
    walls = [0.03, 0.03, 0.03, 0.04, 0.05, 0.07]
    plant = [
        (80.0, [0.01, 0.01, 0.015, 0.02, 0.02, 0.02]),
        (80.0, ceiling),
        (108.0, walls),
    ]
    operator = [
        (25.0, [0.08, 0.24, 0.57, 0.69, 0.71, 0.73]),
        (25.0, ceiling),
        (60.0, walls),
    ]
    return noise_control.room_to_room_transmission(
        frequencies=bands,
        transmission_loss=[39.0, 42.0, 50.0, 58.0, 63.0, 67.0],
        partition_area=5.0 * 3.0,
        receiving_absorption=room.equivalent_absorption_area(operator),
        source=noise_control.SourceRoom(
            power_level=[105.0, 103.0, 98.0, 108.0, 107.0, 109.0],
            room_constant=room.room_constant(268.0, room.mean_absorption(plant)),
            # The blower sits on the floor along the middle of a wall (Q = 4)
            # and the problem asks for a conservative estimate, i.e. the
            # constant-volume sound power model of Norton Table 4.5.
            directivity=4.0,
            model="constant_volume",
        ),
        criterion=noise_control.DesignCriterion(target=45.0),
        label="Plant room to operator room",
    )


def generate_room_to_room_chain(output_dir: str) -> None:
    """Norton problem 4.18: plant room to operator room against NC 45."""
    print("Generating room_to_room_chain.svg...")
    result = _norton_plant_room_chain()

    _fig, ax = plt.subplots(figsize=(10, 6))
    # The level scale is fixed before the result draws, so the renderer places
    # its legend against the limits the figure is published with rather than
    # against its own autoscaled ones.
    ax.set_ylim(20.0, 115.0)
    # The result's own .plot() draws both reverberant spectra, the criterion
    # curve and the band-by-band noise reduction on the twin axis.
    result.plot(ax=ax, language=_LANG)
    ax.set_title(
        "Plant room to operator room: what the wall delivers, and NC 45",
        pad=10,
    )
    plt.tight_layout()
    save_figure(output_dir, "room_to_room_chain.svg")
    plt.close()


def generate_duct_mode_cut_on(output_dir: str) -> None:
    """Higher-order-mode cut-on ladder of a 254 mm steam line at 200 m/s."""
    print("Generating duct_mode_cut_on.svg...")
    from phonometry import noise_control

    # Norton & Karczub problem 7.1: a 254 mm circular duct carrying steam
    # (c = 405 m/s) at a mean flow velocity of 200 m/s, i.e. M = 0.494, where
    # the sqrt(1 - M^2) shift separates the two ladders visibly.
    modes = noise_control.circular_duct_cut_on(
        0.254, flow_velocity=200.0, speed_of_sound=405.0, n_modes=6
    )

    _fig, ax = plt.subplots(figsize=(10, 6))
    # The result's own .plot() draws the still-air ladder, the with-flow
    # ladder and the plane-wave band below the first cut-on.
    modes.plot(ax=ax, language=_LANG)
    ax.set_title("Duct higher-order-mode cut-on: 254 mm steam line at 200 m/s", pad=10)
    plt.tight_layout()
    save_figure(output_dir, "duct_mode_cut_on.svg")
    plt.close()


def generate_enclosure_insertion_loss(output_dir: str) -> None:
    """Machine-enclosure IL = R - C per band via EnclosureInsertionLossResult.plot()."""
    print("Generating enclosure_insertion_loss.svg...")
    from phonometry import noise_control

    # A measured panel transmission loss combined with a modest interior
    # lining (mean absorption 0.3): the reverberant build-up inside the small
    # hard cavity spends part of the panel R.
    bands = np.array([125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0])
    panel_r = np.array([18.0, 24.0, 30.0, 36.0, 42.0, 46.0])
    enc = noise_control.enclosure_insertion_loss(
        panel_r,
        external_area=6.0,
        internal_area=5.0,
        internal_absorption=0.3,
        frequencies=bands,
    )
    _fig, ax = plt.subplots(figsize=(10, 6))
    # The result's own .plot() draws the panel R, the interior correction C
    # and the net insertion loss IL = R - C.
    enc.plot(ax=ax, language=_LANG)
    plt.tight_layout()
    save_figure(output_dir, "enclosure_insertion_loss.svg")
    plt.close()


def generate_phase_decomposition(output_dir: str) -> None:
    """Minimum-phase / all-pass split of a delayed band-pass response."""
    print("Generating phase_decomposition.svg...")
    from scipy import signal as sp_signal

    from phonometry import signals

    # A strictly minimum-phase equalizer response (an RBJ +6 dB peaking biquad
    # at 1 kHz) measured through a 2.5 ms latency (a digital processing
    # delay): the minimum-phase part carries what an equalizer can invert, the
    # all-pass excess carries the pure delay, read directly off the flat
    # excess group delay.
    fs = 48000.0
    delay = int(0.0025 * fs)  # 2.5 ms
    gain_a = 10.0 ** (6.0 / 40.0)  # +6 dB peaking gain
    w0 = 2.0 * np.pi * 1000.0 / fs
    alpha = np.sin(w0) / (2.0 * 1.0)  # Q = 1
    b = np.array([1.0 + alpha * gain_a, -2.0 * np.cos(w0), 1.0 - alpha * gain_a])
    a = np.array([1.0 + alpha / gain_a, -2.0 * np.cos(w0), 1.0 - alpha / gain_a])
    imp = np.zeros(16384)
    imp[delay] = 1.0
    ir = sp_signal.lfilter(b / a[0], a / a[0], imp)

    res = signals.phase_decomposition(np.fft.rfft(ir), fs)
    # The result's own .plot() draws three stacked panels: |H|, the measured /
    # minimum / excess phases and the total and excess group delays.
    res.plot(language=_LANG)
    plt.gcf().set_size_inches(9.0, 8.0)
    plt.tight_layout()
    save_figure(output_dir, "phase_decomposition.svg")
    plt.close()


def _r128_noise_programme(sections: list[tuple[float, float]], fs: int) -> np.ndarray:
    """Deterministic band-limited noise programme from (level dBFS, seconds)."""
    from scipy import signal as sp_signal

    rng = np.random.default_rng(3341)
    sos = sp_signal.butter(2, 2000.0, fs=fs, output="sos")
    chunks = []
    for level, seconds in sections:
        noise = sp_signal.sosfilt(sos, rng.standard_normal(int(seconds * fs)))
        noise /= np.sqrt(np.mean(noise**2))
        chunks.append(10.0 ** (level / 20.0) * noise)
    return np.concatenate(chunks)


def generate_loudness_gating(output_dir: str) -> None:
    """BS.1770 gating: a long quiet tail does not drag the integrated loudness."""
    print("Generating loudness_gating.svg...")
    from phonometry import broadcast

    # 20 s of programme material on the -23 LUFS target followed by 40 s of
    # quiet room ambience ~29 LU lower: the -70 LUFS absolute gate keeps
    # everything, but the relative gate (10 LU below the survivors) drops the
    # tail, so the integrated loudness stays on the foreground while the
    # ungated mean sinks. The programme is loudness-normalised to -23.0 LUFS
    # first, exactly as a delivery workflow would.
    fs = 48000

    x = _r128_noise_programme([(-23.0, 20.0), (-52.0, 40.0)], fs)
    x *= 10.0 ** ((-23.0 - broadcast.integrated_loudness(np.vstack([x, x]), fs)) / 20.0)
    res = broadcast.program_loudness(np.vstack([x, x]), fs)

    _fig, ax = plt.subplots(figsize=(10.5, 5.8))
    # The result's own .plot() draws the momentary and short-term traces, the
    # integrated line and the LRA band.
    res.plot(ax=ax, language=_LANG)
    # The library legend carries "Integrated -23.0 LUFS" assembled with
    # ``format``: restate its sign before the legend below is drawn.
    for line in ax.get_lines():
        line.set_label(_ASCII_MINUS_RE.sub("−", str(line.get_label())))
    finite = res.momentary[np.isfinite(res.momentary)]
    ungated = 10.0 * np.log10(np.mean(10.0 ** (finite / 10.0)))
    ax.axhline(
        ungated,
        color=COLOR_TERTIARY,
        ls="-.",
        lw=1.6,
        label=f"Ungated mean {_fmt_minus(ungated, '.1f')} LUFS",
    )
    ax.legend(loc="center right", fontsize=9)
    plt.tight_layout()
    save_figure(output_dir, "loudness_gating.svg")
    plt.close()


def generate_loudness_range(output_dir: str) -> None:
    """EBU Tech 3342 loudness range on its two-step reference case (LRA = 10 LU)."""
    print("Generating loudness_range.svg...")
    from phonometry import broadcast

    # EBU Tech 3342 test case 1: 20 s at -20 dBFS then 20 s at -30 dBFS. The
    # short-term distribution has two plateaus 10 LU apart, and the P10-P95
    # spread reads exactly LRA = 10.0 LU (the shaded band of the plot).
    fs = 48000
    t = np.arange(20 * fs) / fs
    tone = np.sin(2.0 * np.pi * 1000.0 * t)
    x = np.concatenate([10.0 ** (-20.0 / 20.0) * tone, 10.0 ** (-30.0 / 20.0) * tone])
    res = broadcast.program_loudness(np.vstack([x, x]), fs)

    _fig, ax = plt.subplots(figsize=(10.5, 5.8))
    # The result's own .plot() shades the loudness range between its 10th and
    # 95th percentile edges under the momentary / short-term / integrated traces.
    res.plot(ax=ax, language=_LANG)
    # Its legend reads "Integrated -22.6 LUFS" assembled with ``format``:
    # restate the sign with the typographic minus of the axes.
    legend = ax.get_legend()
    if legend is not None:
        for entry in legend.get_texts():
            entry.set_text(_ASCII_MINUS_RE.sub("−", entry.get_text()))
    plt.tight_layout()
    save_figure(output_dir, "loudness_range.svg")


def generate_weighting_bs468(output_dir: str) -> None:
    """The ITU-R BS.468-4 network and its CCIR-RMS renormalisation."""
    print("Generating weighting_bs468...")
    from phonometry import electroacoustics

    freqs = np.geomspace(20.0, 20000.0, 600)
    w468 = np.asarray(electroacoustics.weighting_bs468(freqs), dtype=float)
    ccir = w468 - 5.63

    _fig, ax = plt.subplots(figsize=(10, 6))
    fa, wa = measure_weighting_response(48000, "A")
    sel = (fa >= 20.0) & (fa <= 20000.0)
    # A wide band of the page's own ink, laid behind the networks as the
    # reference everybody knows. It is a colour, not an opacity: 18 % of the
    # ink is a pale grey on the white page and a shade of the dark page on the
    # dark one, which is where the reference used to disappear.
    ax.semilogx(
        fa[sel],
        wa[sel],
        color=theme_line(COLOR_FG, ax, quiet=0.18),
        linewidth=4.0,
        label="A-weighting (reference)",
    )
    ax.semilogx(
        freqs,
        w468,
        color=COLOR_PRIMARY,
        linewidth=2.2,
        label="ITU-R BS.468-4 (0 dB at 1 kHz)",
    )
    ax.semilogx(
        freqs,
        ccir,
        color=COLOR_SECONDARY,
        linewidth=1.8,
        linestyle="--",
        label="AES17 CCIR-RMS (0 dB at 2 kHz)",
    )

    for f0, level, col, txt in (
        (
            6300.0,
            float(electroacoustics.weighting_bs468([6300.0])[0]),
            COLOR_PRIMARY,
            "+12.2 dB at 6.3 kHz",
        ),
        (1000.0, 0.0, COLOR_PRIMARY, "0 dB at 1 kHz"),
        (1000.0, -5.63, COLOR_SECONDARY, "−5.63 dB at 1 kHz"),
    ):
        ax.plot([f0], [level], "o", color=col, markersize=7, zorder=6)
        # Both 1 kHz labels sit where another curve passes, so they take the
        # chip the rest of the corpus uses for an annotation over a line.
        ax.annotate(
            txt,
            xy=(f0, level),
            xytext=(-10, 10),
            textcoords=_OFFSET_POINTS,
            ha="right",
            fontsize=9,
            color=col,
            zorder=7,
            bbox={
                "boxstyle": "round,pad=0.3",
                "facecolor": COLOR_PANEL,
                "edgecolor": COLOR_GRID,
            },
        )

    ax.set_xlabel(LABEL_FREQ_HZ)
    ax.set_ylabel("Weighting [dB]")
    ax.set_title("The ITU-R BS.468-4 Network and Its CCIR-RMS Form", pad=12)
    ax.set_xlim(20.0, 20000.0)
    ax.set_ylim(-45.0, 20.0)
    format_frequency_axis(ax, 20.0, 20000.0, language=_LANG)
    ax.grid(which="both", color=COLOR_GRID, linestyle="--", alpha=0.5)
    ax.set_axisbelow(True)
    ax.legend(loc="lower right", fontsize=9)
    ax.text(
        0.015,
        0.96,
        "for a 100 Hz fundamental the network cuts $d_2$ by 13.8 dB\n"
        "and $d_3$ by 10.3 dB, and lifts the 10th order and above",
        transform=ax.transAxes,
        va="top",
        ha="left",
        fontsize=8.5,
        color=COLOR_FG,
    )
    plt.tight_layout()
    save_figure(output_dir, "weighting_bs468.svg")
    plt.close()


def generate_intermodulation_tests(output_dir: str) -> None:
    """Which products the three scalar intermodulation tests count."""
    print("Generating intermodulation_tests...")
    from phonometry import electroacoustics

    fs = 96000
    n = fs  # 1 s -> 1 Hz bins, every tone on a bin
    t = np.arange(n) / fs
    a2, a3 = 0.05, 0.02  # one weak non-linearity for all three

    def through(x: NDArray[np.float64]) -> NDArray[np.float64]:
        return x + a2 * x**2 + a3 * x**3

    def spectrum(
        sig: NDArray[np.float64],
    ) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
        win = np.hanning(len(sig))
        mag = np.abs(np.fft.rfft(sig * win)) * 2.0 / np.sum(win)
        f = np.fft.rfftfreq(len(sig), d=1.0 / fs)
        return f, 20.0 * np.log10(np.maximum(mag, 1e-12) / np.max(mag))

    # (a) difference-frequency test, 13 and 14 kHz (IEC 60268-3 14.12.8).
    x_dfd = 0.5 * (np.sin(2 * np.pi * 13000.0 * t) + np.sin(2 * np.pi * 14000.0 * t))
    y_dfd = through(x_dfd)
    # (b) total difference-frequency test at the default 8 / 11.95 kHz.
    x_tdfd = 0.5 * (np.sin(2 * np.pi * 8000.0 * t) + np.sin(2 * np.pi * 11950.0 * t))
    y_tdfd = through(x_tdfd)
    # (c) DIM: a 15 kHz sine plus a low-passed 3.15 kHz square, 1:4 peak
    # (14.12.9). The square is built from its own band-limited Fourier series
    # so that nothing aliases before the device sees it, then taken through
    # the first-order 30 kHz low-pass the clause specifies.
    square = np.zeros_like(t)
    for k in range(1, 200, 2):
        if k * 3150.0 >= fs / 2.0:
            break
        square += np.sin(2 * np.pi * k * 3150.0 * t) / k
    square *= 4.0 / np.pi
    b_lp, a_lp = scipy_signal.butter(1, 30000.0, fs=fs)
    x_dim = 0.8 * scipy_signal.lfilter(b_lp, a_lp, square) + 0.2 * np.sin(
        2 * np.pi * 15000.0 * t
    )
    y_dim = through(x_dim)

    dfd2 = electroacoustics.difference_frequency_distortion(
        y_dfd, fs, f1=13e3, f2=14e3, order=2
    )
    tdfd = electroacoustics.total_difference_frequency_distortion(y_tdfd, fs)
    dim = electroacoustics.dynamic_intermodulation_distortion(y_dim, fs)

    # Each mark is (frequency, label, label offset in points, horizontal
    # alignment): the offsets keep every label off its own stem, off its
    # neighbours' markers and off the panel frame.
    panels = (
        (
            y_dfd,
            (0.0, 16000.0),
            (f"(a) Difference frequency, 13 / 14 kHz: $d(d,2)$ = {dfd2 * 100:.2f} %"),
            (
                (1000.0, "$f_2 - f_1$", (0.0, 10.0), "center"),
                (12000.0, "$2f_1 - f_2$", (0.0, 22.0), "center"),
                (15000.0, "$2f_2 - f_1$", (0.0, 10.0), "center"),
            ),
            "denominator: $a(f_1) + a(f_2)$",
        ),
        (
            y_tdfd,
            (0.0, 16000.0),
            (
                f"(b) Total difference frequency, 8 / 11.95 kHz: "
                f"$d(\\mathrm{{TDFD}})$ = {tdfd * 100:.2f} %"
            ),
            # The two sidebands are 100 Hz apart and 17 dB apart, so the lower
            # one is labelled sideways with a leader instead of overhead.
            (
                (3950.0, "$f_0 - \\delta$", (0.0, 10.0), "center"),
                (4050.0, "$f_0 + \\delta$", (30.0, 0.0), "left"),
            ),
            "only the two in-band products count",
        ),
        (
            y_dim,
            (0.0, 16000.0),
            (
                f"(c) Dynamic intermodulation, 15 kHz + 3.15 kHz square: "
                f"DIM = {dim * 100:.2f} %"
            ),
            tuple(
                (
                    abs(k * 3150.0 - 15000.0),
                    f"$k$ = {k}",
                    (0.0, 10.0 if j % 2 == 0 else 22.0),
                    "center",
                )
                for j, k in enumerate((1, 2, 3, 4, 5))
                if 0.0 < abs(k * 3150.0 - 15000.0) < 15000.0
            ),
            "denominator: the 15 kHz sine alone",
        ),
    )

    _fig, axes = plt.subplots(3, 1, figsize=(10, 10.5), sharex=True)
    for ax, (sig, xlim, title, marks, note) in zip(axes, panels, strict=True):
        f, mag_db = spectrum(sig)
        ax.plot(f, mag_db, color=COLOR_PRIMARY, linewidth=0.9, alpha=0.85)
        for fm, lab, offset, halign in marks:
            k = int(np.argmin(np.abs(f - fm)))
            ax.plot(
                [f[k]], [mag_db[k]], "o", color=COLOR_SECONDARY, markersize=6, zorder=6
            )
            leader = (
                {
                    "arrowstyle": "-",
                    "color": COLOR_SECONDARY,
                    "linewidth": 0.8,
                    "shrinkA": 1.0,
                    "shrinkB": 4.0,
                }
                if offset[0] != 0.0
                else None
            )
            ax.annotate(
                lab,
                xy=(f[k], mag_db[k]),
                xytext=offset,
                textcoords=_OFFSET_POINTS,
                ha=halign,
                va="center" if offset[0] != 0.0 else "baseline",
                fontsize=8,
                color=COLOR_SECONDARY,
                arrowprops=leader,
            )
        ax.set_xlim(*xlim)
        # The top 20 dB carry no data (every spectrum is normalised to 0 dB),
        # which leaves the corner note a clear band of its own instead of
        # sitting down among the stems at the noise floor.
        ax.set_ylim(-110.0, 20.0)
        ax.set_ylabel("Level [dB]")
        ax.set_title(title, fontsize=10, pad=6)
        ax.grid(which="major", color=COLOR_GRID, linestyle="--", alpha=0.5)
        ax.set_axisbelow(True)
        ax.text(
            0.985,
            10.0,
            note,
            transform=ax.get_yaxis_transform(),
            va="center",
            ha="right",
            fontsize=8.5,
            color=COLOR_FG,
        )
    axes[-1].set_xlabel("Frequency [Hz]")
    plt.tight_layout()
    save_figure(output_dir, "intermodulation_tests.svg")
    plt.close()


def generate_feedback_stability(output_dir: str) -> None:
    """The gain structure of Long's criterion, one open microphone and four."""
    print("Generating feedback_stability...")
    from phonometry import electroacoustics as ea

    one = ea.feedback_stability(-6.0, 76.0, 80.0)
    four = ea.feedback_stability(-6.0, 76.0, 80.0, n_open_microphones=4)

    _fig, axes = plt.subplots(2, 1, figsize=(10, 9.2), sharey=True)
    titles = (
        f"One open microphone, headroom {_fmt_minus(one.headroom, '+.1f')} dB",
        (f"Four open microphones, headroom {_fmt_minus(four.headroom, '+.1f')} dB"),
    )
    for ax, res, title in zip(axes, (one, four), titles, strict=True):
        res.plot(ax=ax, language=_LANG)
        # The library assembles the four bar readouts with ``format``: restate
        # their negative signs with the typographic minus of the axes.
        for reading in ax.texts:
            reading.set_text(_ASCII_MINUS_RE.sub("−", reading.get_text()))
        ax.set_title(title, fontsize=11, pad=8)
    plt.tight_layout()
    save_figure(output_dir, "feedback_stability.svg")
    plt.close()


def generate_microphone_patterns(output_dir: str) -> None:
    """The first-order family and the directivity index each member returns."""
    print("Generating microphone_patterns...")
    from phonometry import electroacoustics

    freqs = np.geomspace(20.0, 20000.0, 200)
    response = -10.0 * np.log10(1.0 + (30.0 / freqs) ** 4)
    angles = np.linspace(0.0, 179.0, 359)
    family = (
        (0.0, "Omnidirectional"),
        (1.0 / 3.0, "Subcardioid"),
        (0.5, "Cardioid"),
        (0.63, "Supercardioid"),
        (0.75, "Hypercardioid"),
        (1.0, "Figure-of-eight"),
    )
    # Six distinguishable inks; the two that share 4.8 dB (cardioid and
    # figure-of-eight) are deliberately the two heaviest.
    colors = (
        COLOR_MUTED,
        "#9467bd",
        COLOR_PRIMARY,
        COLOR_TERTIARY,
        "#e8a838",
        COLOR_SECONDARY,
    )

    _fig, ax_any = plt.subplots(figsize=(8.4, 8.4), subplot_kw={"projection": "polar"})
    ax: Any = ax_any
    theta = np.radians(np.linspace(0.0, 360.0, 721))
    for (b, name), col in zip(family, colors, strict=True):
        polar_response_db = 20.0 * np.log10(
            np.maximum(
                np.abs((1.0 - b) + b * np.cos(np.radians(angles))), 10 ** (-30.0 / 20.0)
            )
        )
        res = electroacoustics.microphone_characteristics(
            frequencies=freqs,
            response_db=response,
            sensitivity_mv_per_pa=12.5,
            tolerance_db=3.0,
            directivity=electroacoustics.MicrophoneDirectivity(
                polar=(angles, polar_response_db), frequency=1000.0
            ),
        )
        assert res.directivity_index is not None, "polar input gives a DI"
        di = float(res.directivity_index)
        mag = np.maximum(np.abs((1.0 - b) + b * np.cos(theta)), 10 ** (-30.0 / 20.0))
        radius = np.maximum(20.0 * np.log10(mag), -30.0)
        ax.plot(
            theta,
            radius,
            color=col,
            linewidth=2.0,
            label=f"{name} ($b$ = {b:.2f}): DI = {di:.1f} dB",
        )
    ax.set_ylim(-30.0, 0.0)
    ax.set_yticks([-30.0, -20.0, -10.0, 0.0])
    ax.set_theta_zero_location("N")
    ax.set_theta_direction(-1)
    ax.set_title(
        "The First-Order Family and Its Directivity Index (IEC 60268-4 13.2.2)", pad=22
    )
    ax.grid(color=COLOR_GRID, linestyle="--", alpha=0.6)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.05), fontsize=9, ncol=2)
    plt.tight_layout()
    save_figure(output_dir, "microphone_patterns.svg")
    plt.close()


def generate_microphone_noise_weightings(output_dir: str) -> None:
    """How much of the dB(A)-to-dB(468) gap the *weighting* accounts for.

    The customary "about 10 dB" mixes two effects: the network, which is what
    the library implements and what this figure computes, and the ITU-R BS.468-4
    quasi-peak detector, which it does not. Separating them also shows that
    the weighting half is not a constant: it depends on the shape of the
    particular capsule's noise.
    """
    print("Generating microphone_noise_weightings...")
    from phonometry import electroacoustics

    noise_f = np.geomspace(20.0, 20000.0, 31)
    falling = 6.0 + 12.0 * np.log10(1000.0 / noise_f)  # the page's capsule
    bright = 6.0 + 3.0 * np.log10(noise_f / 1000.0)  # a hissier capsule

    fa, wa_curve = measure_weighting_response(48000, "A")
    a_w = np.interp(noise_f, fa, wa_curve)
    w468 = np.asarray(electroacoustics.weighting_bs468(noise_f), dtype=float)

    def total(bands: NDArray[np.float64], weight: NDArray[np.float64]) -> float:
        return float(10.0 * np.log10(np.sum(10.0 ** ((bands + weight) / 10.0))))

    _fig, (ax_top, ax_bot) = plt.subplots(
        2, 1, figsize=(10, 8.6), gridspec_kw={"height_ratios": [2.0, 1.2]}
    )

    ax_top.semilogx(
        noise_f,
        falling,
        color=COLOR_FG,
        linewidth=2.0,
        marker="o",
        markersize=4,
        label="Inherent noise, unweighted",
    )
    ax_top.semilogx(
        noise_f,
        falling + a_w,
        color=COLOR_PRIMARY,
        linewidth=1.8,
        linestyle="--",
        label="A-weighted",
    )
    ax_top.semilogx(
        noise_f,
        falling + w468,
        color=COLOR_SECONDARY,
        linewidth=1.8,
        linestyle="--",
        label="ITU-R BS.468-4 weighted",
    )
    ax_top.set_ylabel("Band level [dB]")
    ax_top.set_xlabel(LABEL_FREQ_HZ)
    ax_top.set_title("One Noise Voltage, Two Networks (IEC 60268-4 17.2)", pad=12)
    ax_top.set_xlim(20.0, 20000.0)
    format_frequency_axis(ax_top, 20.0, 20000.0, language=_LANG)
    ax_top.grid(which="both", color=COLOR_GRID, linestyle="--", alpha=0.5)
    ax_top.set_axisbelow(True)
    ax_top.legend(loc="lower left", fontsize=9)

    groups = (
        ("this capsule\n($1/f$, falling)", falling),
        ("a hissier capsule\n(rising to 20 kHz)", bright),
    )
    width, offset = 0.34, 0.19
    for k, (_label, bands) in enumerate(groups):
        la, l468 = total(bands, a_w), total(bands, w468)
        ax_bot.bar(
            k - offset,
            la,
            width=width,
            color=COLOR_PRIMARY,
            label="A-weighted" if k == 0 else None,
        )
        ax_bot.bar(
            k + offset,
            l468,
            width=width,
            color=COLOR_SECONDARY,
            label="ITU-R BS.468-4" if k == 0 else None,
        )
        for xpos, val in ((k - offset, la), (k + offset, l468)):
            ax_bot.annotate(
                f"{val:.1f} dB",
                xy=(xpos, val),
                xytext=(0, 4),
                textcoords=_OFFSET_POINTS,
                ha="center",
                fontsize=9,
                color=COLOR_FG,
            )
        ax_bot.annotate(
            f"network alone: {_fmt_minus(l468 - la, '+.1f')} dB",
            xy=(k, max(la, l468)),
            xytext=(0, 22),
            textcoords=_OFFSET_POINTS,
            ha="center",
            fontsize=9,
            color=COLOR_FG,
            fontweight="bold",
        )
    ax_bot.set_xticks([0, 1])
    ax_bot.set_xticklabels([g[0] for g in groups])
    ax_bot.set_ylabel("Band-summed level [dB]")
    ax_bot.set_ylim(0.0, 34.0)
    ax_bot.grid(axis="y", color=COLOR_GRID, linestyle="--", alpha=0.5)
    ax_bot.set_axisbelow(True)
    ax_bot.legend(loc="upper left", fontsize=9)
    ax_bot.set_title(
        "the quasi-peak detector of ITU-R BS.468-4 adds the rest "
        "of the customary ~10 dB, and is not implemented here",
        fontsize=9.5,
        pad=8,
    )
    plt.tight_layout()
    save_figure(output_dir, "microphone_noise_weightings.svg")
    plt.close()


def generate_swept_sine_harmonic_responses(output_dir: str) -> None:
    """Each separated order is a full frequency response, not a number."""
    print("Generating swept_sine_harmonic_responses...")
    from phonometry import electroacoustics

    fs = 48000
    f1, f2, seconds = 20.0, 6000.0, 4.0
    a2, a3 = 0.12, 0.08
    x = electroacoustics.synchronized_sweep_signal(fs, f1, f2, seconds)
    b, a = scipy_signal.butter(2, 3000.0, fs=fs)
    y = scipy_signal.lfilter(b, a, x + a2 * x**2 + a3 * x**3)
    res = electroacoustics.swept_sine_distortion(
        y, fs, f1=f1, f2=f2, duration_s=seconds, n_harmonics=3
    )

    h1_ref = 1.0 + 3.0 * a3 / 4.0
    _fig, ax = plt.subplots(figsize=(10, 6))
    orders = (
        (0, "$|H_1(f)|$", COLOR_PRIMARY, h1_ref),
        (1, "$|H_2(f)|$", COLOR_SECONDARY, a2 / 2.0),
        (2, "$|H_3(f)|$", COLOR_TERTIARY, a3 / 4.0),
    )
    for idx, label, col, asymptote in orders:
        mag = np.abs(np.asarray(res.harmonic_responses[idx]))
        band = (res.frequencies >= (idx + 1) * f1) & (res.frequencies <= (idx + 1) * f2)
        ax.semilogx(
            res.frequencies[band],
            20.0 * np.log10(np.maximum(mag[band], 1e-9)),
            color=col,
            linewidth=1.8,
            label=f"{label} over $[{idx + 1}f_1, {idx + 1}f_2]$",
        )
        ax.axhline(
            20.0 * np.log10(asymptote),
            color=col,
            linestyle=":",
            linewidth=1.2,
            alpha=0.8,
        )

    ax.set_xlabel("Frequency of the harmonic itself [Hz]")
    ax.set_ylabel("Magnitude [dB]")
    ax.set_title("The Separated Harmonic Frequency Responses (Farina / Novak)", pad=12)
    ax.set_xlim(20.0, 20000.0)
    ax.set_ylim(-70.0, 6.0)
    format_frequency_axis(ax, 20.0, 20000.0, language=_LANG)
    ax.grid(which="both", color=COLOR_GRID, linestyle="--", alpha=0.5)
    ax.set_axisbelow(True)
    ax.legend(loc="lower left", fontsize=9)
    ax.text(
        0.56,
        0.04,
        "dotted: the Chebyshev levels $1 + 3a_3/4$, $a_2/2$ and $a_3/4$;\n"
        "each order rolls off at the 3 kHz post-filter, not at $n f_2$",
        transform=ax.transAxes,
        va="bottom",
        ha="center",
        fontsize=8.5,
        color=COLOR_FG,
    )
    plt.tight_layout()
    save_figure(output_dir, "swept_sine_harmonic_responses.svg")
    plt.close()


def generate_swept_sine_methods(output_dir: str) -> None:
    """Synchronized against Farina on one recording: band and phase."""
    print("Generating swept_sine_methods...")
    from phonometry import electroacoustics

    fs = 48000
    f1, f2, seconds = 20.0, 6000.0, 4.0
    a2, a3 = 0.12, 0.08
    x = electroacoustics.synchronized_sweep_signal(fs, f1, f2, seconds)
    # The memoryless cubic, with no post-filter: the Chebyshev identities then
    # fix |H2| = a2/2 and arg H2 = -pi/2 at every frequency, so any departure
    # on the figure is the method and not the device.
    y = x + a2 * x**2 + a3 * x**3

    # The synchronized generator quantises the duration slightly; the Farina
    # analysis of the same recording has to be told the length it really is.
    actual = len(x) / fs
    sync = electroacoustics.swept_sine_distortion(
        y, fs, f1=f1, f2=f2, duration_s=actual, n_harmonics=3
    )
    farina = electroacoustics.swept_sine_distortion(
        y, fs, f1=f1, f2=f2, duration_s=actual, n_harmonics=3, method="farina"
    )

    _fig, (ax_mag, ax_ph) = plt.subplots(
        2, 1, figsize=(10, 8.0), sharex=True, gridspec_kw={"height_ratios": [1.4, 1.0]}
    )

    for res, label, col, style in (
        (sync, "synchronized", COLOR_PRIMARY, "-"),
        (farina, "farina", COLOR_SECONDARY, "--"),
    ):
        h2 = np.asarray(res.harmonic_responses[1])
        band = (res.frequencies >= 2 * f1) & (
            res.frequencies <= (2 * f2 if label == "synchronized" else f2)
        )
        ax_mag.semilogx(
            res.frequencies[band],
            20.0 * np.log10(np.maximum(np.abs(h2[band]), 1e-9)),
            color=col,
            linewidth=1.8,
            linestyle=style,
            label=f'$|H_2|$: method="{label}"',
        )
        ax_ph.semilogx(
            res.frequencies[band],
            np.unwrap(np.angle(h2[band])),
            color=col,
            linewidth=1.6,
            linestyle=style,
            label=f'$\\arg H_2$: method="{label}"',
        )

    ax_mag.axhline(
        20.0 * np.log10(a2 / 2.0),
        color=COLOR_FG,
        linestyle=":",
        linewidth=1.2,
        label="Chebyshev level $a_2/2$",
    )
    ax_mag.axvline(f2, color=COLOR_FG, linestyle=":", linewidth=1.2)
    ax_mag.annotate(
        "$f_2$ = 6 kHz: the Farina band stops here",
        xy=(f2, -40.0),
        xytext=(-8, 0),
        textcoords=_OFFSET_POINTS,
        ha="right",
        fontsize=9,
        color=COLOR_FG,
    )
    ax_mag.axvline(2 * f2, color=COLOR_PRIMARY, linestyle=":", linewidth=1.2)
    # Inside the octave between the two lines, lower than the f_2 note: to
    # the right of 12 kHz the label ran out through the right spine.
    ax_mag.annotate(
        "$2 f_2$ = 12 kHz",
        xy=(2 * f2, -50.0),
        xytext=(-6, 0),
        textcoords=_OFFSET_POINTS,
        ha="right",
        fontsize=9,
        color=COLOR_PRIMARY,
    )
    ax_mag.set_ylabel("Magnitude [dB]")
    ax_mag.set_ylim(-70.0, 0.0)
    ax_mag.set_title(
        "Same Recording, Two Deconvolutions (Novak et al. 2015, Fig. 6)", pad=12
    )
    ax_ph.axhline(-np.pi / 2.0, color=COLOR_FG, linestyle=":", linewidth=1.2)
    ax_ph.annotate(
        "true phase of $H_2$: $-\\pi/2$ at every frequency",
        xy=(60.0, -np.pi / 2.0),
        xytext=(0, 8),
        textcoords=_OFFSET_POINTS,
        ha="left",
        fontsize=9,
        color=COLOR_FG,
    )
    ax_ph.set_ylabel("Unwrapped phase [rad]")
    ax_ph.set_xlabel(LABEL_FREQ_HZ)
    for axis in (ax_mag, ax_ph):
        axis.set_xlim(40.0, 20000.0)
        format_frequency_axis(axis, 40.0, 20000.0, language=_LANG)
        axis.grid(which="both", color=COLOR_GRID, linestyle="--", alpha=0.5)
        axis.set_axisbelow(True)
        axis.legend(loc="lower left", fontsize=9)
    plt.tight_layout()
    save_figure(output_dir, "swept_sine_methods.svg")
    plt.close()


def generate_in_situ_sound_power(output_dir: str) -> None:
    """ISO 3747: the in situ comparison position by position, and the LW it yields."""
    print("Generating in_situ_sound_power.svg...")
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch

    from phonometry import emission

    # A floor-standing screw compressor, 2.2 m x 1.4 m x 1.8 m, that cannot
    # leave the plant: four microphone positions 1.5 m from the reference
    # box, one reference sound source location alongside it, octave bands
    # from 125 Hz to 8 kHz. The floor is loud at the low end, so at 125 Hz
    # the compressor keeps a margin below 6 dB at one position and the
    # quieter reference source at all four: the band fails 8.1, and with
    # both corrections capped it is no upper bound either; 250 Hz shows the
    # correction at work on both sources.
    freqs = np.array([125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0, 8000.0])
    lw_rss = np.array([84.5, 88.0, 91.0, 92.5, 92.0, 90.5, 87.0])
    st = np.array(
        [
            [82.4, 84.9, 86.1, 85.3, 82.6, 78.4, 72.1],
            [80.9, 84.1, 85.4, 84.7, 81.8, 77.5, 71.3],
            [83.1, 85.6, 86.8, 85.9, 83.2, 79.0, 72.8],
            [81.7, 84.5, 85.8, 85.0, 82.3, 78.0, 71.7],
        ]
    )
    rss = np.array(
        [
            [78.2, 81.8, 84.6, 86.0, 85.6, 84.1, 80.4],
            [77.5, 81.1, 84.0, 85.4, 85.0, 83.4, 79.8],
            [78.9, 82.4, 85.1, 86.5, 86.1, 84.6, 80.9],
            [78.0, 81.6, 84.4, 85.8, 85.4, 83.9, 80.2],
        ]
    )
    background = np.array(
        [
            [75.0, 74.0, 72.0, 70.0, 67.0, 62.0, 57.0],
            [76.5, 75.0, 73.0, 71.0, 68.0, 63.0, 58.0],
            [74.5, 73.5, 71.5, 69.5, 66.5, 61.5, 56.5],
            [75.5, 74.5, 72.5, 70.5, 67.5, 62.5, 57.5],
        ]
    )
    result = emission.sound_power_in_situ(
        st,
        rss,
        lw_rss,
        frequencies=freqs,
        background_levels=background,
        conditions=emission.GradeConditions(
            excess_levels=[8.2, 7.6, 8.9, 8.0], directivity_range=4.0
        ),
        sigma_omc_db=0.5,
    )
    corrected_st = st - result.background_correction
    corrected_rss = rss - result.reference_background_correction[0]
    failing = ~np.asarray(result.background_requirement_met, dtype=bool)

    fig, (axt, axb) = plt.subplots(
        2, 1, figsize=(10, 8.4), height_ratios=(1.25, 1.0), sharex=True
    )
    x = np.arange(freqs.size, dtype=float)
    offsets = np.linspace(-0.27, 0.27, st.shape[0])
    handles: list[Any] = []
    for i, offset in enumerate(offsets):
        # The measured level survives as a hollow marker wherever the
        # correction moved it, joined to where it went: the gap is K1.
        for measured, corrected, color in (
            (st[i], corrected_st[i], COLOR_PRIMARY),
            (rss[i], corrected_rss[i], COLOR_TERTIARY),
        ):
            moved = measured - corrected > 0.05
            axt.vlines(
                x[moved] + offset,
                corrected[moved],
                measured[moved],
                color=color,
                linewidth=1.0,
                zorder=3,
            )
            axt.plot(
                x[moved] + offset,
                measured[moved],
                "o",
                markerfacecolor="none",
                markeredgecolor=color,
                markersize=5.5,
                zorder=4,
            )
        axt.plot(
            x + offset,
            corrected_st[i],
            "o",
            color=COLOR_PRIMARY,
            markersize=5.5,
            zorder=5,
        )
        axt.plot(
            x + offset,
            corrected_rss[i],
            "s",
            color=COLOR_TERTIARY,
            markersize=5,
            zorder=5,
        )
        axt.plot(
            x + offset, background[i], "x", color=COLOR_MUTED, markersize=6, zorder=4
        )
    (mean_st,) = axt.plot(
        x,
        result.mean_source_level,
        "-",
        color=COLOR_PRIMARY,
        linewidth=1.8,
        zorder=2,
        label="Mean corrected $\\overline{L_{p(\\mathrm{ST})}}$ (Eq. 8)",
    )
    (mean_rss,) = axt.plot(
        x,
        result.mean_reference_level,
        "-",
        color=COLOR_TERTIARY,
        linewidth=1.8,
        zorder=2,
        label="Mean corrected $\\overline{L_{p(\\mathrm{RSS})}}$ (Eq. 9)",
    )
    handles = [
        Line2D(
            [],
            [],
            marker="o",
            linestyle="",
            color=COLOR_PRIMARY,
            markersize=5.5,
            label="Source under test, corrected $L_{pi(\\mathrm{ST})}$",
        ),
        Line2D(
            [],
            [],
            marker="s",
            linestyle="",
            color=COLOR_TERTIARY,
            markersize=5,
            label="Reference source, corrected $L_{pi(\\mathrm{RSS})}$",
        ),
        Line2D(
            [],
            [],
            marker="o",
            linestyle="",
            markerfacecolor="none",
            markeredgecolor=COLOR_FG,
            markersize=5.5,
            label="As measured, before $K_1$",
        ),
        Line2D(
            [],
            [],
            marker="x",
            linestyle="",
            color=COLOR_MUTED,
            markersize=6,
            label="Background $L_{pi(\\mathrm{B})}$",
        ),
        mean_st,
        mean_rss,
    ]
    axt.legend(handles=handles, loc="upper right", fontsize=8.5, ncol=2)
    axt.annotate(
        (
            "125 Hz: margin below 6 dB here, and at every\n"
            "position for the reference source: both $K_1$\n"
            "capped at 1.3 dB, the band fails 8.1 and is\n"
            "no upper bound"
        ),
        xy=(x[0] + offsets[1], float(corrected_st[1, 0]) - 0.6),
        xytext=(x[0] + 0.15, 61.0),
        ha="left",
        va="center",
        fontsize=9,
        color=COLOR_FG,
        zorder=6,
        arrowprops={"arrowstyle": "->", "color": COLOR_FG, "linewidth": 1.0},
        bbox={
            "boxstyle": "round,pad=0.5",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
    )
    axt.set_ylabel("Sound pressure level [dB]")
    axt.set_ylim(52.0, 96.0)
    axt.set_title(
        "In situ comparison (ISO 3747): four positions round a compressor, "
        "reference source alongside",
        pad=12,
    )
    axt.grid(axis="y", color=COLOR_GRID, linestyle="--", alpha=0.5, zorder=0)
    axt.set_axisbelow(True)

    lw = result.sound_power_level
    bars = axb.bar(
        x,
        lw,
        width=0.62,
        color=COLOR_PRIMARY,
        edgecolor=COLOR_FG,
        linewidth=0.7,
        zorder=3,
        label="$L_W$ of the source under test (Eq. 11)",
    )
    for patch, fails in zip(bars.patches, failing, strict=True):
        if fails:
            patch.set_hatch("xx")
    axb.plot(
        x,
        result.reference_power_level,
        "D--",
        color=COLOR_SECONDARY,
        markersize=5.5,
        linewidth=1.4,
        zorder=4,
        label="$L_{W(\\mathrm{RSS})}$, calibrated",
    )
    lower_handles = [
        Patch(
            facecolor=COLOR_PRIMARY,
            edgecolor=COLOR_FG,
            linewidth=0.7,
            label="$L_W$ of the source under test (Eq. 11)",
        ),
        Patch(
            facecolor=COLOR_PRIMARY,
            edgecolor=COLOR_FG,
            linewidth=0.7,
            hatch="xx",
            label="Background requirement not met (8.1)",
        ),
        Line2D(
            [],
            [],
            marker="D",
            linestyle="--",
            color=COLOR_SECONDARY,
            markersize=5.5,
            linewidth=1.4,
            label="$L_{W(\\mathrm{RSS})}$, calibrated",
        ),
    ]
    # The bars run to the floor of the axis, so the legend goes in the head
    # room above the calibrated line rather than over the 125 Hz bar.
    axb.legend(handles=lower_handles, loc="upper left", fontsize=8.5, ncol=3)
    axb.set_xticks(x)
    axb.set_xticklabels([f"{f:g}" for f in freqs])
    axb.set_xlabel(LABEL_FREQ_HZ)
    axb.set_ylabel("Sound power level $L_W$ [dB re 1 pW]")
    axb.set_ylim(0.0, float(np.max(lw)) + 22.0)
    axb.set_title(
        f"$L_{{W\\!\\mathrm{{A}}}}$ = {result.sound_power_level_a:.1f} dB(A), "
        f"grade 2: $U$ = {result.expanded_uncertainty:.1f} dB with $k$ = 2 "
        "and $\\sigma_\\mathrm{omc}$ = 0.5 dB",
        pad=10,
    )
    axb.grid(axis="y", color=COLOR_GRID, linestyle="--", alpha=0.5, zorder=0)
    axb.set_axisbelow(True)
    fig.tight_layout()
    save_figure(output_dir, "in_situ_sound_power.svg")
    plt.close()


def _iso9295_printed_cells() -> list[tuple[int, float, float, float, float]]:
    """Every printed cell of ISO 9295 Tables 1 and 2: (table, Hz, degC, %, alpha).

    Read from the shared oracle the tests and the conformance report read, so
    the figure cannot drift from the rows that pin it.
    """
    import sys
    from pathlib import Path

    # parents[2] is the repository root from scripts/figures/<module>.py.
    tests = str(Path(__file__).resolve().parents[2] / "tests")
    if tests not in sys.path:
        sys.path.insert(0, tests)
    import reference_data as ref

    cells = []
    for table, rows, temperatures in (
        (1, ref.ISO9295_TABLE_1_NP_PER_M, ref.ISO9295_TABLE_1_TEMPERATURES_C),
        (2, ref.ISO9295_TABLE_2_NP_PER_M, ref.ISO9295_TABLE_2_TEMPERATURES_C),
    ):
        columns = [
            (t, rh) for t in temperatures for rh in ref.ISO9295_HUMIDITIES_PERCENT
        ]
        for frequency, row in zip(ref.ISO9295_FREQUENCIES_HZ, rows, strict=True):
            for (t, rh), printed in zip(columns, row, strict=True):
                cells.append((table, frequency, t, rh, printed))
    return cells


def generate_high_frequency_air_absorption(output_dir: str) -> None:
    """ISO 9295 Annex A against Tables 1 and 2, and the 43 cells they misprint."""
    print("Generating high_frequency_air_absorption.svg...")
    from phonometry import emission
    from phonometry._internal.air_absorption import _pure_tone_terms

    cells = _iso9295_printed_cells()
    fig, (axa, axd) = plt.subplots(1, 2, figsize=(12.5, 5.4))

    # Left: Annex A through the octave at the driest-coolest, the reference
    # and the wettest-warmest corner of the tables, with the printed cells of
    # those three columns on it.
    grid = np.linspace(10_000.0, 22_400.0, 250)
    corners = (
        (18.0, 40.0, COLOR_SECONDARY, "o"),
        (23.0, 50.0, COLOR_PRIMARY, "s"),
        (27.0, 60.0, COLOR_TERTIARY, "D"),
    )
    for t, rh, color, marker in corners:
        alpha = emission.air_absorption_np_per_m(
            grid, temperature_c=t, relative_humidity_percent=rh
        )
        axa.plot(
            grid / 1000.0,
            alpha,
            color=color,
            linewidth=1.8,
            label=f"Annex A, {t:g} °C and {rh:g} %",
        )
        printed = [(f, value) for _, f, tc, h, value in cells if tc == t and h == rh]
        axa.plot(
            [f / 1000.0 for f, _ in printed],
            [value for _, value in printed],
            marker,
            color=color,
            markersize=4.5,
            markerfacecolor="white",
            markeredgewidth=1.1,
            linestyle="",
        )
    axa.plot(
        [],
        [],
        "o",
        color=COLOR_FG,
        markerfacecolor="white",
        markersize=4.5,
        linestyle="",
        label="Printed cells of that column",
    )
    axa.set_xlim(9.8, 22.6)
    axa.set_xlabel("Frequency [kHz]")
    axa.set_ylabel("Air absorption $\\alpha$ [Np/m]")
    axa.set_title("Annex A through the 16 kHz octave", pad=10)
    axa.grid(visible=True, color=COLOR_GRID, linestyle="--", alpha=0.5)
    axa.set_axisbelow(True)
    axa.legend(loc="upper left", fontsize=9)

    # Right: every cell's departure from Annex A as the tables computed it,
    # with the temperature converted as theta + 273.16 K (the left panel is
    # the library's 273.15 K), in units of the fourth decimal. 581 sit on
    # zero; the 43 do not, and every one of them is a cell whose Annex A value
    # ends in 0. The title says which conversion, since at 273.15 K 61 of the
    # 581 would sit one unit off.
    right: list[tuple[float, int]] = []
    wrong: list[tuple[float, int]] = []
    for _, f, t, rh, cell_value in cells:
        f2, bracket = _pure_tone_terms(np.asarray([f]), t + 273.16, rh, 101.325)
        table_value = round(float((f2 * bracket)[0]), 4)
        units = round((cell_value - table_value) * 1e4)
        (wrong if units else right).append((f / 1000.0, units))
    axd.axhline(0.0, color=COLOR_MUTED, linewidth=0.8, zorder=1)
    axd.plot(
        [f for f, _ in right],
        [u for _, u in right],
        "o",
        color=COLOR_MUTED,
        markersize=4,
        linestyle="",
        zorder=2,
        label=f"{len(right)} cells printed as Annex A gives them",
    )
    axd.plot(
        [f for f, _ in wrong],
        [u for _, u in wrong],
        "X",
        color=COLOR_SECONDARY,
        markersize=7,
        linestyle="",
        zorder=3,
        label=f"{len(wrong)} cells where a 0 is printed as another digit",
    )
    axd.set_xlim(9.8, 22.6)
    axd.set_ylim(-4.0, 56.0)
    axd.set_xlabel("Frequency [kHz]")
    axd.set_ylabel("Printed less Annex A [$10^{-4}$ Np/m]")
    axd.set_title("All 624 cells, against Annex A at $\\theta$ + 273.16 K", pad=10)
    axd.grid(visible=True, color=COLOR_GRID, linestyle="--", alpha=0.5)
    axd.set_axisbelow(True)
    axd.legend(loc="upper left", fontsize=9)
    fig.tight_layout()
    save_figure(output_dir, "high_frequency_air_absorption.svg")
    plt.close()


def generate_high_frequency_sound_power(output_dir: str) -> None:
    """ISO 9295: a direct determination over the thirds, and three tones."""
    print("Generating high_frequency_sound_power.svg...")
    from phonometry import emission

    # The guide's example: a printer in a 200 m3 reverberation room with a
    # 210 m2 surface at 23 degC and 50 %, measured in the three thirds of the
    # 16 kHz octave at four orientations, its room constant from the air
    # absorption of clause 7; and a power supply whose three tones are read
    # against a reference source with a 12.5 Hz FFT.
    thirds = np.array([12500.0, 16000.0, 20000.0])
    room = emission.room_constant_from_air_absorption(
        thirds,
        volume=200.0,
        surface_area=210.0,
        temperature_c=23.0,
        relative_humidity_percent=50.0,
    )
    orientations = np.array(
        [
            [58.3, 56.1, 51.2],
            [59.0, 56.8, 52.0],
            [57.6, 55.7, 50.9],
            [58.8, 56.5, 51.6],
        ]
    )
    broadband = emission.high_frequency_sound_power(
        orientations, frequencies=thirds, room_constant=room
    )
    tone = emission.tone_level_from_sidebands([42.9, 41.3, 38.0])
    tones = emission.high_frequency_sound_power_comparison(
        [tone, 38.5, 31.0],
        frequencies=[15625.0, 17000.0, 20500.0],
        reference_pressure_levels=[41.8, 41.2, 40.1],
        reference_sound_power_levels=[44.3, 43.9, 43.0],
        noise_bandwidth_hz=12.5,
    )
    fig, (axb, axt) = plt.subplots(1, 2, figsize=(12.5, 5.6))
    broadband.plot(ax=axb, language=_LANG)
    tones.plot(ax=axt, language=_LANG)
    fig.tight_layout()
    save_figure(output_dir, "high_frequency_sound_power.svg")
    plt.close()


#: The hemi-anechoic room of the free-field qualification guide: 8 m x 6 m x
#: 5 m between the wedge tips, a hard floor at z = 0 that returns all of the
#: pressure, and the pressure reflection coefficient of the wedges at 100,
#: 125, 250, 500 Hz and 10 kHz.
_FF_SURFACES = ((0, -4.0), (0, 4.0), (1, -3.0), (1, 3.0), (2, 5.0))
_FF_WEDGE_R = (0.30, 0.22, 0.12, 0.07, 0.05)
_FF_PATHS: tuple[
    tuple[str, str, tuple[float, float, float], tuple[PathTarget, ...]], ...
] = (
    ("dihedral corner", "diedro", (4.0, 3.0, 2.5), ("dihedral corner",)),
    ("trihedral corner", "triedro", (-4.0, 3.0, 5.0), ("trihedral corner",)),
    ("centre of a wall", "centro de una pared", (0.0, -3.0, 2.5), ("boundary center",)),
    ("nearest wall", "pared más cercana", (0.0, 3.0, 1.2), ("closest boundary",)),
    ("door", "puerta", (-4.0, -1.5, 1.0), ("unique features",)),
    ("towards the ceiling", "hacia el techo", (1.5, 1.0, 4.0), ()),
)


def _free_field_room() -> tuple[Any, Any, Any]:
    """The guide's qualification: the fit, the verdict and the source directionality."""
    from phonometry import emission

    grid = emission.qualification_frequencies()
    wedge = np.interp(
        np.log10(grid), np.log10([100.0, 125.0, 250.0, 500.0, 10000.0]), _FF_WEDGE_R
    )
    # The source sits in a cavity in the floor, its acoustic centre in the
    # plane (A.3.2.2), so it and its image in the floor coincide.
    centre = np.array([0.02, -0.01, 0.0])
    d = np.arange(0.25, 3.0001, 0.025)

    def levels_at(points: NDArray[np.float64]) -> NDArray[np.float64]:
        k = 2.0 * np.pi * grid / 343.0
        images: list[tuple[NDArray[np.float64], Any]] = [(centre, 1.0)]
        for axis, plane in _FF_SURFACES:
            image = centre.copy()
            image[axis] = 2.0 * plane - centre[axis]
            images.append((image, wedge))
        p = np.zeros((points.shape[0], grid.size), dtype=np.complex128)
        for source, gain in images:
            for mirrored in (source, source * np.array([1.0, 1.0, -1.0])):
                r = np.linalg.norm(points - mirrored, axis=1)[:, None]
                p = p + gain * np.exp(-1j * k * r) / r
        return np.asarray(88.0 + 20.0 * np.log10(np.abs(p)), dtype=np.float64)

    traverses = []
    for name, name_es, target, aims in _FF_PATHS:
        unit = np.asarray(target) / np.linalg.norm(target)
        traverses.append(
            emission.MicrophoneTraverse.along(
                target,
                d,
                levels_at(d[:, None] * unit[None, :]),
                background_levels=np.full(grid.size, 25.0),
                name=name_es if _LANG == "es" else name,
                targets=aims,
            )
        )
    fit = emission.inverse_square_law_deviations(
        traverses,
        frequencies=grid,
        room="hemi-anechoic",
        source_box_m=((-0.05, -0.05, 0.0), (0.05, 0.05, 0.08)),
    )
    rows = np.arange(32)[:, None]
    bands = np.arange(grid.size)[None, :]
    directionality = emission.verify_source_directionality(
        80.0 + 0.4 * np.sin(0.7 * rows + bands) * (1.0 + bands / 10.0),
        frequencies=grid,
        room="hemi-anechoic",
    )
    check = emission.check_free_field(
        fit,
        bandwidth="discrete-frequency",
        source_directionality=directionality,
        measurement_radius_m=1.5,
        reflecting_plane_absorption_coefficient=0.02,
        reflecting_plane_margin_m=1.2,
        paths_in_working_area=True,
    )
    return fit, check, directionality


def generate_free_field_deviations(output_dir: str) -> None:
    """ISO 26101: the deviations along six traverses at 100 Hz and at 1 kHz."""
    print("Generating free_field_deviations.svg...")
    fit, _, _ = _free_field_room()
    fig, (low, high) = plt.subplots(1, 2, figsize=(12.5, 5.6))
    fit.plot(ax=low, frequency_hz=100.0, language=_LANG)
    fit.plot(ax=high, frequency_hz=1000.0, language=_LANG)
    fig.tight_layout()
    save_figure(output_dir, "free_field_deviations.svg")
    plt.close()


def generate_free_field_check(output_dir: str) -> None:
    """ISO 3745 Annex A as amended: the verdict and the test source directionality."""
    print("Generating free_field_check.svg...")
    _, check, source = _free_field_room()
    fig, (left, right) = plt.subplots(1, 2, figsize=(12.5, 5.6))
    check.plot(ax=left, language=_LANG)
    source.plot(ax=right, language=_LANG)
    fig.tight_layout()
    save_figure(output_dir, "free_field_check.svg")
    plt.close()


#: The fan-type reference sound source of the guide: its one-third octave
#: sound power from 100 Hz to 10 kHz, dB re 1 pW.
_RSS_THIRDS = np.array(
    [100.0, 125.0, 160.0, 200.0, 250.0, 315.0, 400.0, 500.0, 630.0, 800.0, 1000.0,
     1250.0, 1600.0, 2000.0, 2500.0, 3150.0, 4000.0, 5000.0, 6300.0, 8000.0, 10000.0]
)  # fmt: skip
_RSS_LW = np.array(
    [86.0, 86.8, 87.5, 88.1, 88.4, 88.6, 88.7, 88.6, 88.4, 88.1, 87.7, 87.2, 86.6,
     85.9, 85.1, 84.2, 83.2, 82.1, 80.9, 79.6, 78.2]
)  # fmt: skip


def generate_reference_source_calibration(output_dir: str) -> None:
    """ISO 6926: a calibration on the 2 m hemisphere and the clause 5 verdict."""
    print("Generating reference_source_calibration.svg...")
    from phonometry import emission, environment

    positions = emission.precision_positions("hemisphere", radius=2.0, n_positions=20)
    upward = positions[:, 2:3] / 2.0 - 0.5
    pattern = 4.0 * upward * np.sqrt(_RSS_THIRDS / 10000.0)[None, :]
    alpha = environment.air_attenuation(
        _RSS_THIRDS,
        temperature_c=20.0,
        relative_humidity_percent=45.0,
        static_pressure_kpa=98.6,
    )
    levels = (
        _RSS_LW[None, :]
        - 10.0 * np.log10(2.0 * np.pi * 2.0**2)
        + pattern
        - 2.0 * alpha[None, :]
    )
    calibration = emission.reference_source_calibration(
        levels,
        frequencies=_RSS_THIRDS,
        arrangement="fixed",
        conditions=emission.CalibrationConditions(
            temperature_c=20.0, static_pressure_kpa=98.6, air_absorption_db_per_m=alpha
        ),
    )
    jitter = np.array([[0.05], [-0.08], [0.04]]) * np.where(
        _RSS_THIRDS < 200.0, 3.0, 1.0
    )
    supply = 0.12 + 0.06 * np.cos(np.arange(_RSS_THIRDS.size) / 3.0)
    verdict = emission.verify_reference_sound_source(
        calibration,
        repeated_levels=calibration.sound_power_level[None, :] + jitter,
        supply_variation_db=supply,
    )
    fig, (left, right) = plt.subplots(1, 2, figsize=(12.5, 5.6))
    calibration.plot(ax=left, language=_LANG)
    verdict.plot(ax=right, language=_LANG)
    fig.tight_layout()
    save_figure(output_dir, "reference_source_calibration.svg")
    plt.close()


#: VDI 2081 Part 2:2005 Table 1: the octave bands the worked sheet is written
#: in, and the A-weighting column it carries beside them.
_VDI_BANDS = np.array([63.0, 125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0, 8000.0])
_VDI_A_WEIGHTING = np.array([-26.2, -16.1, -8.6, -3.2, 0.0, 1.2, 1.0, -1.1])


def _vdi_fan(assembly: Literal["rr", "t", "am"]) -> NDArray[np.float64]:
    """Element 1 of the worked sheet, for one assembly type."""
    from phonometry import noise_control

    return np.asarray(
        noise_control.fan_sound_power(
            16000.0 / 3600.0,
            model="vdi2081",
            fan_total_pressure_pa=600.0,
            assembly=assembly,
            fan_speed_rpm=1250.0,
        ).values
    )


def generate_vdi2081_fan_assemblies(output_dir: str) -> None:
    """One duty point, three assemblies: what the German method asks first."""
    print("Generating vdi2081_fan_assemblies...")

    assemblies: tuple[tuple[Literal["rr", "t", "am"], str, str, str], ...] = (
        ("rr", "radial, blades curved backwards", COLOR_PRIMARY, "-"),
        ("t", "cylindrical rotor, blades curved forwards", COLOR_TERTIARY, "--"),
        ("am", "axial, with a diffuser downstream", COLOR_SECONDARY, "-."),
    )
    _fig, (ax, ax2) = plt.subplots(
        1, 2, figsize=(11.4, 5.6), gridspec_kw={"width_ratios": [1.35, 1.0]}
    )
    for assembly, label, colour, style in assemblies:
        values = _vdi_fan(assembly)
        total = 10.0 * np.log10(float(np.sum(10.0 ** (values / 10.0))))
        ax.semilogx(
            _VDI_BANDS,
            values,
            style,
            color=colour,
            lw=1.9,
            marker="o",
            ms=4,
            label=f"{label} ({total:.0f} dB overall)",
        )
    ax.set_xlabel(LABEL_FREQ_HZ)
    ax.set_ylabel("Sound power level (dB)")
    ax.set_title("The Same Duty Point, Three Assemblies", pad=10)
    ax.set_ylim(56.0, 107.0)
    format_frequency_axis(ax, language=_LANG)
    ax.grid(color=COLOR_GRID, linestyle="--", alpha=0.5, which="both")
    ax.set_axisbelow(True)
    ax.legend(loc="lower left", fontsize=8)
    ax.text(
        0.015,
        0.975,
        "16 000 m³/h against 600 Pa of total pressure rise, at 1250 min⁻¹",
        transform=ax.transAxes,
        va="top",
        ha="left",
        fontsize=8.5,
        color=COLOR_FG,
        bbox={
            "boxstyle": "round,pad=0.32",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
    )

    # Equation (15) is where the three shapes come from: one parabola in the
    # logarithm of the Strouhal number, moved along it by c3 alone.
    speed = 1250.0
    fine = np.logspace(np.log10(45.0), np.log10(11000.0), 400)
    strouhal = fine * 60.0 / (np.pi * speed)
    band_strouhal = _VDI_BANDS * 60.0 / (np.pi * speed)
    for (assembly, label, colour, style), c3 in zip(
        assemblies, (0.4, 0.15, -0.6), strict=True
    ):
        ax2.semilogx(
            fine,
            -5.0 - 5.0 * (np.log10(strouhal) + c3) ** 2,
            style,
            color=colour,
            lw=1.8,
            label=f"{label.split(',')[0]}, $c_3$ = {_fmt_minus(c3, 'g')}",
        )
        # Equation (13) gives the overall level the correction is applied to,
        # which is not the energy sum of the eight bands it produces; recover
        # it from the first band so the markers land where the curve says.
        values = _vdi_fan(assembly)
        overall = values[0] + 5.0 + 5.0 * (np.log10(band_strouhal[0]) + c3) ** 2
        ax2.semilogx(
            _VDI_BANDS,
            values - overall,
            "none",
            color=colour,
            marker="o",
            ms=4,
        )
    ax2.set_xlabel(LABEL_FREQ_HZ)
    ax2.set_ylabel("Correction on the overall level (dB)")
    ax2.set_title("One Parabola, Moved Along by $c_3$", pad=10)
    ax2.set_xlim(45.0, 11000.0)
    ax2.set_ylim(-32.0, 1.0)
    format_frequency_axis(ax2, language=_LANG)
    ax2.grid(color=COLOR_GRID, linestyle="--", alpha=0.5, which="both")
    ax2.set_axisbelow(True)
    ax2.legend(loc="lower center", fontsize=8)
    ax2.text(
        0.03,
        0.955,
        "$\\Delta L_{W,\\mathrm{oct}} = -5 - 5(\\lg St + c_3)^2$,\n"
        "$St = 60 f/(\\pi n)$: no impeller diameter, it cancels\n"
        "markers: the eight octaves the sheet is written in",
        transform=ax2.transAxes,
        va="top",
        ha="left",
        fontsize=8.5,
        color=COLOR_FG,
        bbox={
            "boxstyle": "round,pad=0.32",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
    )
    plt.tight_layout()
    save_figure(output_dir, "vdi2081_fan_assemblies.svg")
    plt.close()


def generate_vdi2081_chain_cascade(output_dir: str) -> None:
    """The worked sheet end to end: 90 dB at the fan, 48 dB at the ear."""
    print("Generating vdi2081_chain_cascade...")
    from phonometry import noise_control

    # Element 1, brought onto the 96 dB overall the sheet works from.
    fan = _vdi_fan("rr")
    fan = fan + (96.0 - 10.0 * np.log10(float(np.sum(10.0 ** (fan / 10.0)))))

    # Element 2: the splitter silencer takes out its insertion loss and puts
    # back the noise its own gaps make.
    attenuation = np.array([6.0, 17.0, 42.0, 41.0, 47.0, 33.0, 20.0, 18.0])
    self_noise = np.asarray(
        noise_control.silencer_self_noise(
            _VDI_BANDS,
            14.81,
            5,
            0.6,
            model="vdi2081",
            pressure_drop_pa=145.0,
            approach_area=1.5 * 0.6,
            airway_width=0.100,
        ).values
    )
    after_silencer = 10.0 * np.log10(
        10.0 ** ((fan - attenuation) / 10.0) + 10.0 ** (self_noise / 10.0)
    )

    # Element 3: the branch takes its share of the flow and makes its own noise.
    split = noise_control.split_loss(
        0.30 + 0.36 + 0.42, [0.30, 0.36, 0.42], branch=0, model="vdi2081"
    )
    junction = np.asarray(
        noise_control.flow_noise_bend(
            _VDI_BANDS,
            (4200.0 / 3600.0) / 0.30,
            0.30,
            0.6,
            model="vdi2081",
            branch_diameter_m=0.62,
            approach_velocity=(16000.0 / 3600.0) / 0.90,
            rounding_ratio=0.025,
        ).values
    )
    after_junction = 10.0 * np.log10(
        10.0 ** ((after_silencer - split) / 10.0) + 10.0 ** (junction / 10.0)
    )

    # Element 19: what the two swirl diffusers finally put into the room, and
    # element 20: what a listener 1.5 m away hears of it.
    entering = np.array([53.4, 51.4, 50.1, 41.2, 29.9, 27.8, 33.0, 32.6])
    room = np.asarray(
        noise_control.room_effect(
            1.5,
            absorption_area=20.0,
            directivity=np.array([2.1, 2.4, 3.0, 4.0, 5.5, 6.7, 7.0, 7.2]),
        )
    )
    at_the_ear = entering - room

    stages = (
        (fan, "at the fan (element 1)", COLOR_MUTED, ":", "o"),
        (after_silencer, "past the silencer (element 2)", COLOR_PRIMARY, "-", "o"),
        (after_junction, "past the branch (element 3)", COLOR_TERTIARY, "--", "s"),
        (entering, "into the room (element 19)", COLOR_QUATERNARY, "-", "^"),
        (at_the_ear, "at the listener (element 20)", COLOR_SECONDARY, "-", "D"),
    )
    _fig, ax = plt.subplots(figsize=(10.4, 6.4))
    for values, label, colour, style, marker in stages:
        weighted = values + _VDI_A_WEIGHTING
        total = 10.0 * np.log10(float(np.sum(10.0 ** (weighted / 10.0))))
        ax.semilogx(
            _VDI_BANDS,
            values,
            style,
            color=colour,
            lw=2.0 if marker == "D" else 1.7,
            marker=marker,
            ms=4,
            label=f"{label}: {total:.0f} dB(A)",
        )
    ax.set_xlabel(LABEL_FREQ_HZ)
    ax.set_ylabel("Level (dB)")
    ax.set_title("One Supply Duct, Element by Element", pad=12)
    format_frequency_axis(ax, language=_LANG)
    ax.grid(color=COLOR_GRID, linestyle="--", alpha=0.5, which="both")
    ax.set_axisbelow(True)
    ax.legend(loc="lower left", fontsize=8.5)
    ax.text(
        0.985,
        0.965,
        "the first four rows are sound power, the last is sound pressure:\n"
        "the room step is where the quantity changes",
        transform=ax.transAxes,
        va="top",
        ha="right",
        fontsize=8.5,
        color=COLOR_FG,
        bbox={
            "boxstyle": "round,pad=0.32",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
    )
    plt.tight_layout()
    save_figure(output_dir, "vdi2081_chain_cascade.svg")
    plt.close()


def generate_vdi2081_room_step(output_dir: str) -> None:
    """Equation (36): the step from sound power to the level in the room."""
    print("Generating vdi2081_room_step...")
    from phonometry import noise_control

    directivity = np.array([2.1, 2.4, 3.0, 4.0, 5.5, 6.7, 7.0, 7.2])
    absorption_area, distance = 20.0, 1.5
    shaped = np.asarray(
        noise_control.room_effect(
            distance, absorption_area=absorption_area, directivity=directivity
        )
    )
    hemisphere = float(
        noise_control.room_effect(distance, absorption_area=absorption_area)
    )

    _fig, (ax, ax2) = plt.subplots(1, 2, figsize=(11.4, 5.6))
    ax.semilogx(
        _VDI_BANDS,
        shaped,
        "-",
        color=COLOR_PRIMARY,
        lw=2.0,
        marker="o",
        ms=4,
        label="the outlet's own $Q$, band by band",
    )
    ax.axhline(
        hemisphere,
        color=COLOR_SECONDARY,
        ls="--",
        lw=1.6,
        label=f"a half space, $Q$ = 2: {hemisphere:.1f} dB in every band",
    )
    ax.set_xlabel(LABEL_FREQ_HZ)
    ax.set_ylabel("$L_W - L_p$ (dB)")
    ax.set_title("A Directivity That Moves With Frequency", pad=10)
    ax.set_ylim(3.1, 6.1)
    format_frequency_axis(ax, language=_LANG)
    ax.grid(color=COLOR_GRID, linestyle="--", alpha=0.5, which="both")
    ax.set_axisbelow(True)
    ax.legend(loc="lower left", fontsize=8)

    # The same room written the two ways it can be written, against distance.
    radius = np.logspace(np.log10(0.4), np.log10(8.0), 240)
    for mean_alpha, colour, style in (
        (0.15, COLOR_TERTIARY, "-"),
        (0.4, COLOR_QUATERNARY, "--"),
    ):
        constant = absorption_area / (1.0 - mean_alpha)
        ax2.semilogx(
            radius,
            [
                float(noise_control.room_effect(r, room_constant=constant))
                for r in radius
            ],
            style,
            color=colour,
            lw=1.8,
            label=f"$R = A/(1-\\bar\\alpha)$ = {constant:.0f} m², "
            f"$\\bar\\alpha$ = {mean_alpha:g}",
        )
    ax2.semilogx(
        radius,
        [
            float(noise_control.room_effect(r, absorption_area=absorption_area))
            for r in radius
        ],
        "-",
        color=COLOR_PRIMARY,
        lw=2.0,
        label=f"$A$ = {absorption_area:.0f} m², the guideline's own argument",
    )
    ax2.axvline(distance, color=COLOR_FG, ls=":", lw=1.2, alpha=0.6)
    ax2.annotate(
        "the listener, 1.5 m out",
        xy=(distance, 0.06),
        xycoords=("data", "axes fraction"),
        xytext=(6.0, 0.06),
        textcoords=("data", "axes fraction"),
        ha="right",
        va="bottom",
        fontsize=8.5,
        color=COLOR_FG,
        arrowprops={"arrowstyle": "->", "color": COLOR_FG, "linewidth": 1.0},
        bbox={
            "boxstyle": "round,pad=0.28",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
    )
    # A distance axis reads in metres, not in powers of ten.
    ax2.set_xticks([0.5, 1.0, 1.5, 2.0, 3.0, 5.0, 8.0])
    ax2.set_xticklabels(["0.5", "1", "1.5", "2", "3", "5", "8"])
    ax2.minorticks_off()
    ax2.set_xlim(0.4, 8.0)
    ax2.set_xlabel("Distance from the outlet (m)")
    ax2.set_ylabel("$L_W - L_p$ (dB)")
    ax2.set_title("Two Areas That Are Not the Same Number", pad=10)
    ax2.grid(color=COLOR_GRID, linestyle="--", alpha=0.5, which="both")
    ax2.set_axisbelow(True)
    ax2.legend(loc="upper left", fontsize=8)
    plt.tight_layout()
    save_figure(output_dir, "vdi2081_room_step.svg")
    plt.close()


def generate_vdi2081_section_change(output_dir: str) -> None:
    """Figure 26: what a sudden change of duct section reflects, and when."""
    print("Generating vdi2081_section_change...")
    from phonometry import noise_control

    ratios = np.logspace(np.log10(0.03), np.log10(33.0), 400)
    uncapped = 10.0 * np.log10((ratios + 1.0) ** 2 / (4.0 * ratios))
    cap = 5.0
    _fig, (ax, ax2) = plt.subplots(1, 2, figsize=(11.4, 5.6))

    ax.semilogx(
        ratios,
        uncapped,
        "--",
        color=COLOR_MUTED,
        lw=1.6,
        label=r"$10\,\lg\,(r+1)^2/(4r)$, as the figure prints it",
    )
    ax.semilogx(
        ratios,
        np.minimum(uncapped, cap),
        "-",
        color=COLOR_PRIMARY,
        lw=2.0,
        label="what the library returns, with the VDI 3733 ceiling",
    )
    ax.axhline(cap, color=COLOR_SECONDARY, ls=":", lw=1.4)
    # The ceiling bites where the expression reaches it, at a ratio of 10.55
    # and again at its reciprocal.
    for crossing in (0.0947, 10.5544):
        ax.plot(crossing, cap, marker="o", ms=6, color=COLOR_SECONDARY, zorder=5)
    ax.annotate(
        "5 dB from $r$ = 10.55 up,\nand from 0.095 down",
        xy=(10.5544, cap),
        xytext=(0.42, 0.78),
        textcoords="axes fraction",
        ha="center",
        va="center",
        fontsize=8.5,
        color=COLOR_FG,
        arrowprops={"arrowstyle": "->", "color": COLOR_FG, "linewidth": 1.0},
        bbox={
            "boxstyle": "round,pad=0.32",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
    )
    # A ratio axis reads in ratios, not in powers of ten.
    ax.set_xticks([0.05, 0.1, 0.2, 0.5, 1.0, 2.0, 5.0, 10.0, 20.0])
    ax.set_xticklabels(["0.05", "0.1", "0.2", "0.5", "1", "2", "5", "10", "20"])
    ax.minorticks_off()
    ax.set_xlim(0.03, 33.0)
    ax.set_xlabel("Section ratio $r = S_1/S_2$")
    ax.set_ylabel("Reflection loss (dB)")
    ax.set_title("Symmetric in the Ratio, and Capped at 5 dB", pad=10)
    ax.set_ylim(0.0, 10.5)
    ax.grid(color=COLOR_GRID, linestyle="--", alpha=0.5, which="both")
    ax.set_axisbelow(True)
    ax.legend(loc="lower center", fontsize=8)

    bands = np.array([63.0, 125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0, 8000.0])
    widening = noise_control.section_change_loss(
        bands, 0.2, 0.5, shape="rectangular", upstream_size=0.8
    )
    narrowing = noise_control.section_change_loss(
        bands, 0.5, 0.2, shape="rectangular", upstream_size=0.8
    )
    ax2.semilogx(
        bands,
        np.asarray(narrowing.values),
        "-",
        color=COLOR_PRIMARY,
        lw=2.0,
        marker="o",
        ms=4,
        label="a sudden reduction: every band",
    )
    ax2.semilogx(
        bands,
        np.asarray(widening.values),
        "--",
        color=COLOR_SECONDARY,
        lw=2.0,
        marker="s",
        ms=4,
        label="a sudden increase: below the limit frequency only",
    )
    limit = 343.0 / (2.0 * 0.8)
    ax2.axvline(limit, color=COLOR_FG, linestyle="--", linewidth=1.0, alpha=0.55)
    ax2.annotate(
        rf"$f_\mathrm{{G}}$ = {limit:.0f} Hz",
        xy=(limit, 0.5),
        xycoords=("data", "axes fraction"),
        ha="center",
        va="center",
        fontsize=9,
        color=COLOR_FG,
        bbox={
            "boxstyle": "round,pad=0.25",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
    )
    ax2.set_xlabel(LABEL_FREQ_HZ)
    ax2.set_ylabel("Reflection loss (dB)")
    ax2.set_title("The Same 0.88 dB, on Two Different Rules", pad=10)
    ax2.set_ylim(-0.15, 1.3)
    format_frequency_axis(ax2, language=_LANG)
    ax2.grid(color=COLOR_GRID, linestyle="--", alpha=0.5, which="both")
    ax2.set_axisbelow(True)
    ax2.legend(loc="upper right", fontsize=8)
    ax2.text(
        0.015,
        0.035,
        "0.5 m² and 0.2 m² either way about, in a 0.8 m duct",
        transform=ax2.transAxes,
        va="bottom",
        ha="left",
        fontsize=8.5,
        color=COLOR_FG,
        bbox={
            "boxstyle": "round,pad=0.32",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
    )
    plt.tight_layout()
    save_figure(output_dir, "vdi2081_section_change.svg")
    plt.close()


def generate_vdi2081_flow_noise(output_dir: str) -> None:
    """Equations (16) and (17), and the spectrum Figure 16 spreads them over."""
    print("Generating vdi2081_flow_noise...")
    from phonometry import noise_control

    # Element 5 of the worked example: a 500 x 400 mm supply run carrying
    # 4200 m3/h, which is 5.83 m/s.
    area = 0.5 * 0.4
    duty = (4200.0 / 3600.0) / area
    speeds = np.linspace(1.0, 15.0, 300)
    overall = np.array(
        [noise_control.flow_noise_straight_duct_overall(v, area) for v in speeds]
    )
    weighted = np.array(
        [
            noise_control.flow_noise_straight_duct_overall(v, area, weighting="A")
            for v in speeds
        ]
    )

    _fig, (ax, ax2) = plt.subplots(1, 2, figsize=(11.4, 5.6))
    ax.plot(
        speeds,
        overall,
        "-",
        color=COLOR_PRIMARY,
        lw=2.0,
        label=r"Eq. (16): $7 + 50\,\lg v + 10\,\lg S$",
    )
    ax.plot(
        speeds,
        weighted,
        "--",
        color=COLOR_SECONDARY,
        lw=2.0,
        label=r"Eq. (17): $-25 + 70\,\lg v + 10\,\lg S$",
    )
    ax.axvline(duty, color=COLOR_FG, linestyle=":", linewidth=1.2, alpha=0.7)
    for level, colour, offset in (
        (noise_control.flow_noise_straight_duct_overall(duty, area), COLOR_PRIMARY, 8),
        (
            noise_control.flow_noise_straight_duct_overall(duty, area, weighting="A"),
            COLOR_SECONDARY,
            -14,
        ),
    ):
        ax.plot(duty, level, marker="o", ms=6, color=colour, zorder=5)
        # Chipped: the readout sits on the curve it reads off.
        ax.annotate(
            f"{level:.0f} dB",
            xy=(duty, level),
            xytext=(15, offset),
            textcoords=_OFFSET_POINTS,
            fontsize=9,
            color=colour,
            bbox={
                "boxstyle": "round,pad=0.3",
                "facecolor": COLOR_PANEL,
                "edgecolor": COLOR_GRID,
            },
            zorder=6,
        )
    # The two forms cross where 32 = 20 lg v, which is 39.8 m/s in any duct:
    # far outside a ventilation system, so the A-weighted overall stays the
    # lower of the two throughout and closes on the other as the air speeds up.
    ax.annotate(
        f"the worked example runs at {duty:.2f} m/s;\n"
        "halving that is worth 15 dB unweighted\nand 21 dB A-weighted",
        xy=(duty, 20.0),
        xytext=(0.52, 0.16),
        textcoords="axes fraction",
        ha="left",
        va="bottom",
        fontsize=8.5,
        color=COLOR_FG,
        arrowprops={"arrowstyle": "->", "color": COLOR_FG, "linewidth": 1.0},
        bbox={
            "boxstyle": "round,pad=0.32",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
    )
    ax.set_xlim(1.0, 15.0)
    ax.set_xlabel("Duct velocity $v$ (m/s)")
    ax.set_ylabel("Overall sound power level (dB)")
    ax.set_title("How Fast the Air May Go, in a 0.2 m$^2$ Duct", pad=10)
    ax.grid(color=COLOR_GRID, linestyle="--", alpha=0.5)
    ax.set_axisbelow(True)
    ax.legend(loc="upper left", fontsize=8.5)

    bands = np.array([63.0, 125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0, 8000.0])
    for velocity, colour, style, marker in (
        (3.0, COLOR_TERTIARY, ":", "^"),
        (duty, COLOR_PRIMARY, "-", "o"),
        (10.0, COLOR_SECONDARY, "--", "s"),
    ):
        spectrum = noise_control.flow_noise_straight_duct(bands, velocity, area)
        ax2.semilogx(
            bands,
            np.asarray(spectrum.values),
            style,
            color=colour,
            lw=2.0,
            marker=marker,
            ms=4,
            label=f"$v$ = {velocity:.2f} m/s".replace(".00", ""),
        )
    ax2.set_xlabel(LABEL_FREQ_HZ)
    ax2.set_ylabel("Band sound power level (dB)")
    ax2.set_title("Faster Air Is Louder, and Flatter", pad=10)
    format_frequency_axis(ax2, language=_LANG)
    ax2.grid(color=COLOR_GRID, linestyle="--", alpha=0.5, which="both")
    ax2.set_axisbelow(True)
    ax2.legend(loc="lower left", fontsize=8.5)
    # Headroom over the loudest band for the note, which in Spanish runs
    # back over the 250 Hz mark of the 10 m/s curve when it shares its rows.
    bottom, top = ax2.get_ylim()
    ax2.set_ylim(bottom, top + 0.22 * (top - bottom))
    ax2.text(
        0.985,
        0.955,
        "Figure 16 prints a level difference, not a share:\n"
        "the bands do not sum back to the overall",
        transform=ax2.transAxes,
        ha="right",
        va="top",
        fontsize=8.5,
        color=COLOR_FG,
        bbox={
            "boxstyle": "round,pad=0.32",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
    )

    plt.tight_layout()
    save_figure(output_dir, "vdi2081_flow_noise.svg")
    plt.close()


def generate_workstation_emission(output_dir: str) -> None:
    """ISO 11200 group: where the correction comes from, and what it takes off."""
    print("Generating workstation_emission...")
    from phonometry import emission

    _fig, axes = plt.subplots(1, 2, figsize=(11.4, 5.4))

    # -- Left: K3 against the ratio it is a function of, with its three branches.
    ax = axes[0]
    z = np.logspace(np.log10(0.05), np.log10(3.0), 800)
    k3 = np.asarray(emission.local_environmental_correction(z))
    ax.semilogx(z, k3, color=COLOR_PRIMARY, lw=2.0, zorder=4)

    # The 4 dB boundary: at or below it the determination is grade 2.
    ax.axhline(
        emission.GRADE_2_MAX_K3,
        color=COLOR_SECONDARY,
        ls="--",
        lw=1.4,
        zorder=3,
        label="grade 2 boundary: 4 dB",
    )
    z_grade2 = 10.0 ** (-emission.GRADE_2_MAX_K3 / 10.0)
    ax.axvspan(z_grade2, 3.0, color=theme_fill(COLOR_TERTIARY, ax), zorder=0)
    ax.axvspan(0.05, z_grade2, color=theme_fill(COLOR_SECONDARY, ax), zorder=0)

    ax.set_xlim(0.05, 3.0)
    ax.set_ylim(-0.4, 8.0)
    ax.set_xlabel("Ratio $z$")
    ax.set_ylabel("Local environmental correction $K_3$ (dB)")
    ax.set_title("What the room adds, and where grade 2 ends")
    ax.grid(visible=True, which="both", color=COLOR_GRID, ls="--", alpha=0.5)
    ax.set_axisbelow(True)
    ax.annotate(
        "capped at 7 dB, which is\n$-10\\,\\lg 0.2$ to a tenth of a decibel",
        xy=(0.2, emission.MAX_K3),
        xytext=(0.30, 6.4),
        textcoords="data",
        fontsize=8.5,
        color=COLOR_FG,
        ha="left",
        va="top",
        arrowprops={"arrowstyle": "->", "color": COLOR_FG, "linewidth": 1.1},
        bbox={
            "boxstyle": "round,pad=0.3",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
        zorder=6,
    )
    ax.legend(loc="lower left", fontsize=8.5)

    # -- Right: the worked example, as the subtraction it is.
    ax2 = axes[1]
    surface = 2.0 * np.pi * 1.6**2
    absorption = 0.16 * (11.0 * 8.0 * 4.0) / 1.2
    correction = float(
        emission.local_environmental_correction(
            emission.environmental_ratio_from_absorption(absorption, surface)
        )
    )
    readings = np.array([77.5, 76.0, 77.2, 77.7, 75.9])
    measured = float(10.0 * np.log10(np.mean(np.power(10.0, readings / 10.0))))
    level = float(
        emission.emission_sound_pressure_level(measured, local_correction=correction)
    )

    bars = ax2.bar(
        [0, 1, 2],
        [measured, correction, level],
        bottom=[0.0, level, 0.0],
        color=[COLOR_PRIMARY, COLOR_SECONDARY, COLOR_TERTIARY],
        edgecolor=COLOR_FG,
        width=0.55,
        zorder=3,
    )
    for bar, value, sign in zip(
        bars, (measured, correction, level), ("", "−", ""), strict=True
    ):
        ax2.annotate(
            f"{sign}{value:.1f}",
            xy=(bar.get_x() + bar.get_width() / 2.0, bar.get_y() + bar.get_height()),
            xytext=(0, 4),
            textcoords=_OFFSET_POINTS,
            ha="center",
            va="bottom",
            fontsize=10,
            color=COLOR_FG,
            zorder=5,
        )
    ax2.set_xticks([0, 1, 2])
    ax2.set_xticklabels(
        [
            "measured\n$L'_{p\\mathrm{A}}$",
            "room\n$K_{3\\mathrm{A}}$",
            "emission\n$L_{p\\mathrm{A}}$",
        ]
    )
    ax2.set_ylim(0.0, 88.0)
    ax2.set_ylabel("A-weighted sound pressure level (dB)")
    ax2.set_title("A work station 1.6 m from the source")
    ax2.grid(axis="y", color=COLOR_GRID, ls="--", alpha=0.5)
    ax2.set_axisbelow(True)
    ax2.annotate(
        "the room is 11 m $\\times$ 8 m $\\times$ 4 m\nwith a 1.2 s reverberation time",
        xy=(0.5, 0.06),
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
    save_figure(output_dir, "workstation_emission.svg")
    plt.close()


def generate_valve_cavitation_noise(output_dir: str) -> None:
    """IEC 60534-8-4: the threshold, the two humps, and what the bubbles add."""
    print("Generating valve_cavitation_noise.svg...")
    from phonometry import noise_control

    liquid: dict[str, Any] = {
        "inlet_pressure_pa": 1.0e6,
        "vapor_pressure_pa": 2.32e3,
        "density": 997.0,
        "speed_of_sound": 1400.0,
    }
    trim: dict[str, Any] = {
        "flow_coefficient": 90.0,
        "style_modifier": 0.42,
        "pressure_recovery": 0.92,
        "power_ratio": 0.25,
        "valve_diameter_m": 0.1,
        "seat_diameter_m": 0.1,
    }
    water_pipe = noise_control.LiquidPipe(
        internal_diameter_m=0.1071, wall_thickness_m=0.0036, density=7800.0
    )
    inlet, vapour = 1.0e6, 2.32e3
    threshold = noise_control.incipient_cavitation_ratio(90.0, 0.42, 0.92)

    def at(ratio: float, *, incipient: float) -> "HydrodynamicValveNoise":
        """The valve at differential pressure ratio ``ratio``.

        The mass flow is not held constant along the sweep: a valve of fixed
        travel passes what the differential gives it, so the flow follows
        the square root of the differential of Equation (2) and stops
        growing when that one does. The two printed examples are on this
        curve, 30 kg/s at 2 bar and 40 at 3.5.
        """
        outlet = inlet - ratio * (inlet - vapour)
        choked = noise_control.cavitation_differential(
            inlet_pressure_pa=inlet,
            outlet_pressure_pa=outlet,
            vapor_pressure_pa=vapour,
            pressure_recovery=0.92,
        )
        return noise_control.valve_hydrodynamic_noise(
            noise_control.LiquidStream(
                **liquid,
                mass_flow=30.0 * math.sqrt(choked / 2.0e5),
                outlet_pressure_pa=outlet,
            ),
            noise_control.LiquidTrim(**trim, incipient_ratio=incipient),
            water_pipe,
        )

    _fig, axes = plt.subplots(1, 3, figsize=(16.4, 5.4))

    # -- Left: Figure A.1 of the annex, which is the whole argument of the
    # standard in one plot: the same valve, the same flow, and a
    # characteristic pressure ratio 0.1 apart.
    ax = axes[0]
    ratios = np.linspace(0.03, 0.92, 300)
    for incipient, colour, style, label in (
        (threshold, COLOR_PRIMARY, "-", "Measured $x_{Fz}$"),
        (threshold + 0.1, COLOR_SECONDARY, "--", "$x_{Fz} + 0.1$"),
    ):
        levels = [at(x, incipient=incipient).external_level for x in ratios]
        ax.plot(ratios, levels, color=colour, lw=2.4, ls=style, label=label)
    for ratio, marker in ((0.2005, "D"), (0.3508, "s")):
        ax.plot(
            ratio,
            at(ratio, incipient=threshold).external_level,
            marker,
            color=COLOR_PRIMARY,
            markersize=7,
            zorder=5,
        )
    ax.plot(
        0.3508,
        at(0.3508, incipient=threshold + 0.1).external_level,
        "o",
        color=COLOR_SECONDARY,
        markersize=7,
        zorder=5,
    )
    ax.set_xlim(0.0, 1.0)
    ax.set_ylim(30.0, 100.0)
    ax.set_xlabel("Differential pressure ratio $x_F$")
    ax.set_ylabel("Level 1 m from the pipe [dB]")
    ax.set_title("Where the noise stops being turbulence")
    ax.grid(color=COLOR_GRID, ls="--", alpha=0.5)
    ax.set_axisbelow(True)
    ax.legend(loc="lower right", fontsize=9)
    ax.annotate(
        "the same valve at the same flow, with a\nthreshold 0.1 apart: 14 dB between the\n"
        "two markers, and the standard asks for\na measured value for exactly this reason",
        xy=(0.3508, 74.0),
        xytext=(0.30, 38.0),
        fontsize=8.5,
        color=COLOR_FG,
        ha="left",
        arrowprops={"arrowstyle": "->", "color": COLOR_FG, "linewidth": 1.1},
        bbox={
            "boxstyle": "round,pad=0.3",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
        zorder=6,
    )

    # -- Middle: the cavitating spectrum, taken apart. Equation (19b) is
    # the two distributions added in energy, each weighted by the share of
    # the sound power its own efficiency accounts for, and the sum is a
    # two-humped spectrum whose taller hump is decided by that share alone.
    ax2 = axes[1]
    cavitating = at(0.3508, incipient=threshold)
    cavitation_peak = cavitating.cavitation_peak
    efficiency = cavitating.cavitation_efficiency
    if cavitation_peak is None or efficiency is None:  # pragma: no cover
        msg = "Example 2 of Annex A cavitates; its cavitation terms are not None."
        raise RuntimeError(msg)
    share = efficiency / (cavitating.turbulent_efficiency + efficiency)
    bands = np.asarray(cavitating.frequencies)
    turbulent_hump = (
        cavitating.internal_level
        + 10.0 * math.log10(1.0 - share)
        + noise_control.turbulent_distribution(bands, cavitating.turbulent_peak)
    )
    cavitation_hump = (
        cavitating.internal_level
        + 10.0 * math.log10(share)
        + noise_control.cavitation_distribution(bands, cavitation_peak)
    )
    ax2.plot(
        bands,
        np.asarray(cavitating.band_internal_level),
        color=COLOR_PRIMARY,
        lw=2.4,
        label="Inside the pipe, $L_{pi}(f_i)$",
    )
    ax2.plot(
        bands,
        np.asarray(turbulent_hump),
        color=COLOR_TERTIARY,
        lw=1.6,
        ls=":",
        label="Turbulent share",
    )
    ax2.plot(
        bands,
        np.asarray(cavitation_hump),
        color=COLOR_QUATERNARY,
        lw=1.6,
        ls="-.",
        label="Cavitating share",
    )
    ax2.plot(
        bands,
        np.asarray(cavitating.band_external_level),
        color=COLOR_SECONDARY,
        lw=2.0,
        ls="--",
        label="One metre outside, $L_{pe,1m}(f_i)$",
    )
    for frequency, name, side in (
        (cavitating.turbulent_peak, r"$f_\mathrm{p,turb}$", "right"),
        (cavitation_peak, r"$f_\mathrm{p,cav}$", "left"),
    ):
        ax2.axvline(frequency, color=COLOR_MUTED, ls=":", lw=1.4)
        # Above the humps: at 118 dB the arrow of the note below ran
        # through the cavitating peak's name.
        ax2.text(
            frequency * (0.93 if side == "right" else 1.07),
            155.0,
            name,
            fontsize=10,
            color=COLOR_MUTED,
            ha=side,
            va="bottom",
        )
    format_frequency_axis(ax2, 50.0, 20000.0, language=_LANG)
    ax2.set_ylim(60.0, 165.0)
    ax2.set_ylabel("Sound pressure level [dB]")
    ax2.set_title("Two humps, weighted by two efficiencies")
    ax2.grid(color=COLOR_GRID, ls="--", alpha=0.5)
    ax2.set_axisbelow(True)
    ax2.legend(loc="lower left", fontsize=8.5)
    ax2.annotate(
        "the cavitating share is 38 % of the power\nhere, and it sits an octave above the\n"
        "turbulent one: the wall passes it better",
        xy=(cavitation_peak, 140.0),
        xytext=(330.0, 92.0),
        fontsize=8.5,
        color=COLOR_FG,
        arrowprops={"arrowstyle": "->", "color": COLOR_FG, "linewidth": 1.1},
        bbox={
            "boxstyle": "round,pad=0.3",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
        zorder=6,
    )

    # -- Right: the two efficiencies that decide all of it.
    ax3 = axes[2]
    turbulent, cavitation = [], []
    for x in ratios:
        found = at(x, incipient=threshold)
        turbulent.append(found.turbulent_efficiency)
        cavitation.append(found.cavitation_efficiency or float("nan"))
    corrected = at(0.3508, incipient=threshold).corrected_ratio
    ax3.axvspan(0.0, corrected, color=theme_fill(COLOR_PRIMARY, ax3), lw=0, zorder=0)
    ax3.plot(
        ratios,
        turbulent,
        color=COLOR_PRIMARY,
        lw=2.4,
        label="Turbulent, $\\eta_\\mathrm{turb}$",
    )
    ax3.plot(
        ratios,
        cavitation,
        color=COLOR_SECONDARY,
        lw=2.4,
        ls="--",
        label="Cavitating, $\\eta_\\mathrm{cav}$",
    )
    ax3.axvline(corrected, color=COLOR_MUTED, ls=":", lw=1.4)
    ax3.set_yscale("log")
    ax3.set_xlim(0.0, 1.0)
    ax3.set_ylim(1e-10, 1e-2)
    ax3.set_xlabel("Differential pressure ratio $x_F$")
    ax3.set_ylabel("Acoustical efficiency $\\eta$")
    ax3.set_title("What the bubbles add")
    ax3.grid(color=COLOR_GRID, ls="--", alpha=0.5)
    ax3.set_axisbelow(True)
    ax3.legend(loc="upper left", fontsize=9)
    ax3.annotate(
        "zero at the threshold, then a fifth power:\nthe cavitation term passes the turbulent\n"
        "one within a tenth of $x_F$ of starting",
        xy=(corrected, 3.0e-7),
        xytext=(0.33, 2.0e-10),
        fontsize=8.5,
        color=COLOR_FG,
        ha="left",
        arrowprops={"arrowstyle": "->", "color": COLOR_FG, "linewidth": 1.1},
        bbox={
            "boxstyle": "round,pad=0.3",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
        zorder=6,
    )

    plt.tight_layout()
    save_figure(output_dir, "valve_cavitation_noise.svg")
    plt.close()


def generate_control_valve_noise(output_dir: str) -> None:
    """IEC 60534-8-3: the five regimes, the pipe, and what comes out."""
    print("Generating control_valve_noise.svg...")
    from phonometry import noise_control

    stream: dict[str, Any] = {
        "inlet_pressure_pa": 1.0e6,
        "inlet_density": 5.3,
        "inlet_temperature_c": 176.85,
        "specific_heat_ratio": 1.22,
        "molar_mass_kg_kmol": 19.8,
    }
    trim = noise_control.ValveTrim(
        flow_coefficient=90.0,
        style_modifier=noise_control.valve_style_modifier(0.00137, 0.181, 6),
        pressure_recovery=0.792 / 0.984,
        outlet_diameter_m=0.1,
        efficiency_correction=-3.8,
        strouhal_number=0.2,
    )
    pipe = noise_control.DownstreamPipe(
        internal_diameter_m=0.2031, wall_thickness_m=0.008, density=8000.0
    )
    bounds = noise_control.pressure_ratio_boundaries(1.22, 0.792 / 0.984)

    _fig, axes = plt.subplots(1, 3, figsize=(16.4, 5.4))

    # -- Left: the acoustical efficiency across the five regimes.
    #
    # Table 3 gives each regime its own expression, so the curve is drawn by
    # running the whole method at 400 outlet pressures and reading off what
    # it did. The jumps at the boundaries are the standard's, not an
    # artefact: neighbouring regimes are different formulae that were never
    # asked to meet.
    ax = axes[0]
    ratios = np.linspace(0.02, 0.985, 400)
    efficiency = []
    for x in ratios:
        result = noise_control.valve_aerodynamic_noise(
            noise_control.GasStream(
                **stream, mass_flow=2.22, outlet_pressure_pa=1.0e6 * (1.0 - x)
            ),
            trim,
            pipe,
        )
        efficiency.append(result.acoustical_efficiency)
    edges = [
        0.0,
        bounds.critical,
        bounds.vena_contracta,
        bounds.break_point,
        bounds.constant_efficiency,
        1.0,
    ]
    labels = ["I", "II", "III", "IV", "V"]
    wash = theme_fill(COLOR_PRIMARY, ax)
    for index, (low, high) in enumerate(zip(edges[:-1], edges[1:], strict=True)):
        if index % 2 == 0:
            ax.axvspan(low, high, color=wash, lw=0, zorder=0)
        ax.text(
            0.5 * (low + min(high, 1.0)),
            4.0e-3,
            labels[index],
            ha="center",
            va="center",
            fontsize=11,
            color=COLOR_MUTED,
        )
    for edge in edges[1:-1]:
        ax.axvline(edge, color=COLOR_MUTED, ls=":", lw=1.2, zorder=1)
    ax.plot(ratios, efficiency, color=COLOR_PRIMARY, lw=2.4, zorder=3)
    ax.set_yscale("log")
    ax.set_xlim(0.0, 1.0)
    ax.set_ylim(1e-7, 1e-2)
    ax.set_xlabel("Differential pressure ratio $x$")
    ax.set_ylabel("Acoustical efficiency $\\eta$")
    ax.set_title("What throttling costs, regime by regime")
    ax.grid(color=COLOR_GRID, ls="--", alpha=0.5)
    ax.set_axisbelow(True)
    ax.annotate(
        "one valve, one part in a million of\nthe stream power at the left and two\n"
        "parts in a thousand at the right",
        xy=(0.93, 2.0e-3),
        xytext=(0.06, 1.6e-5),
        fontsize=8.5,
        color=COLOR_FG,
        ha="left",
        arrowprops={"arrowstyle": "->", "color": COLOR_FG, "linewidth": 1.1},
        bbox={
            "boxstyle": "round,pad=0.3",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
        zorder=6,
    )

    # -- Middle: what the pipe wall does to the spectrum.
    ax2 = axes[1]
    result = noise_control.valve_aerodynamic_noise(
        noise_control.GasStream(**stream, mass_flow=2.22, outlet_pressure_pa=7.2e5),
        trim,
        pipe,
    )
    bands = np.asarray(result.frequencies)
    ax2.plot(
        bands,
        np.asarray(result.band_internal_level),
        color=COLOR_PRIMARY,
        lw=2.4,
        label="Inside the pipe, $L_{pi}(f_i)$",
    )
    ax2.plot(
        bands,
        np.asarray(result.band_external_level),
        color=COLOR_SECONDARY,
        lw=2.0,
        ls="--",
        label="One metre outside, $L_{pe,1m}(f_i)$",
    )
    ax2.axvline(result.peak_frequency, color=COLOR_MUTED, ls=":", lw=1.4)
    format_frequency_axis(ax2, 12.5, 20000.0, language=_LANG)
    ax2.set_ylim(0.0, 160.0)
    ax2.set_ylabel("Sound pressure level [dB]")
    ax2.set_title("A wall worth a hundred decibels")
    ax2.grid(color=COLOR_GRID, ls="--", alpha=0.5)
    ax2.set_axisbelow(True)
    ax2.legend(loc="lower left", fontsize=9)
    ax2.annotate(
        "the peak frequency, set by the jet\ndiameter and not by the valve size",
        xy=(result.peak_frequency, 118.0),
        xytext=(300.0, 40.0),
        fontsize=8.5,
        color=COLOR_FG,
        arrowprops={"arrowstyle": "->", "color": COLOR_FG, "linewidth": 1.1},
        bbox={
            "boxstyle": "round,pad=0.3",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
        zorder=6,
    )

    # -- Right: the transmission loss, and the three frequencies shaping it.
    ax3 = axes[2]
    frequencies = result.pipe_frequencies
    ax3.plot(
        bands,
        np.asarray(result.band_transmission_loss),
        color=COLOR_FG,
        lw=2.4,
    )
    for frequency, name in (
        (frequencies.external_coincidence, "$f_g$"),
        (frequencies.internal_coincidence, "$f_o$"),
        (frequencies.ring, "$f_r$"),
    ):
        ax3.axvline(frequency, color=COLOR_MUTED, ls=":", lw=1.4)
        ax3.text(
            frequency * 1.06,
            -98.0,
            name,
            fontsize=10,
            color=COLOR_MUTED,
            va="bottom",
        )
    format_frequency_axis(ax3, 12.5, 20000.0, language=_LANG)
    ax3.set_ylim(-100.0, -30.0)
    ax3.set_ylabel("Pipe transmission loss [dB]")
    ax3.set_title("The pipe is the loudspeaker")
    ax3.grid(color=COLOR_GRID, ls="--", alpha=0.5)
    ax3.set_axisbelow(True)
    ax3.annotate(
        "the wall lets most through where the\nsound inside it and the bending waves\n"
        "in it travel at the same speed",
        xy=(frequencies.internal_coincidence, -49.5),
        xytext=(25.0, -42.0),
        fontsize=8.5,
        color=COLOR_FG,
        arrowprops={"arrowstyle": "->", "color": COLOR_FG, "linewidth": 1.1},
        bbox={
            "boxstyle": "round,pad=0.3",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
        zorder=6,
    )

    plt.tight_layout()
    save_figure(output_dir, "control_valve_noise.svg")
    plt.close()


def generate_silencer_measurement(output_dir: str) -> None:
    """ISO 7235 and ISO 11691: the octave fold, the mouth, and the spread."""
    print("Generating silencer_measurement.svg...")
    from phonometry import noise_control

    _fig, axes = plt.subplots(1, 3, figsize=(16.4, 5.4))

    # -- Left: what ISO 11691 Equation (2) does that an average of decibels
    # does not. The two cases share their loudest band and differ only in how
    # much the worst one leaks.
    ax = axes[0]
    cases = (
        ("Flat", (22.0, 24.0, 23.0), COLOR_PRIMARY),
        ("One band leaks", (30.0, 30.0, 5.0), COLOR_SECONDARY),
    )
    width = 0.18
    for index, (label, thirds, colour) in enumerate(cases):
        offset = index * 1.05
        positions = offset + np.arange(3) * width
        ax.bar(
            positions,
            thirds,
            width=width * 0.9,
            color=colour,
            alpha=0.45,
            edgecolor=colour,
            linewidth=1.2,
            label=f"{label}: the three one-third octaves",
        )
        octave = float(noise_control.octave_insertion_loss(thirds)[0])
        decibels = float(np.mean(thirds))
        ax.bar(
            offset + 3.35 * width,
            octave,
            width=width * 0.9,
            color=colour,
            edgecolor=colour,
            linewidth=1.2,
        )
        ax.plot(
            [offset - 0.4 * width, offset + 3.9 * width],
            [decibels, decibels],
            color=COLOR_MUTED,
            ls="--",
            lw=1.6,
        )
        ax.annotate(
            f"{octave:.1f} dB",
            xy=(offset + 3.35 * width, octave),
            xytext=(0.0, 4.0),
            textcoords=_OFFSET_POINTS,
            ha="center",
            fontsize=9,
            color=colour,
        )
        ax.annotate(
            f"{decibels:.1f} dB",
            xy=(offset + 3.95 * width, decibels),
            xytext=(3.0, 0.0),
            textcoords=_OFFSET_POINTS,
            ha="left",
            va="center",
            fontsize=8,
            color=COLOR_MUTED,
        )
    ax.set_xticks([1.7 * width, 1.05 + 1.7 * width])
    ax.set_xticklabels([f"{case[0]}\nthree thirds, then the octave" for case in cases])
    ax.set_xlim(-0.5 * width, 1.05 + 5.2 * width)
    ax.set_ylim(0.0, 46.0)
    ax.set_ylabel("Insertion loss [dB]")
    ax.set_title("The octave is the energy, not the average")
    ax.grid(axis="y", color=COLOR_GRID, ls="--", alpha=0.5)
    ax.set_axisbelow(True)
    ax.plot([], [], color=COLOR_MUTED, ls="--", lw=1.6, label="Mean of the decibels")
    ax.legend(loc="upper left", fontsize=8.5)
    ax.annotate(
        "the filled bar is Equation (2): the band that\nleaks carries the transmitted sound, so the\n"
        "octave sits 12 dB under the mean of the three",
        xy=(1.05 + 3.35 * width, 11.0),
        xytext=(0.62, 32.0),
        fontsize=8.5,
        color=COLOR_FG,
        ha="left",
        arrowprops={"arrowstyle": "->", "color": COLOR_FG, "linewidth": 1.1},
        bbox={
            "boxstyle": "round,pad=0.3",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
        zorder=6,
    )

    # -- Middle: the mouth of a 350 mm duct, for the three distinct solid
    # angles of Table B.1, against the rival closed form the library already
    # carried.
    ax2 = axes[1]
    bands = np.logspace(np.log10(50.0), np.log10(4000.0), 400)
    area = 0.0962
    diameter_m = math.sqrt(4.0 * area / math.pi)
    for angle, colour, style, label in (
        (math.pi, COLOR_TERTIARY, ":", "$\\Omega = \\pi$, wall and floor"),
        (2.0 * math.pi, COLOR_PRIMARY, "-", "$\\Omega = 2\\pi$, flush in a wall"),
        (4.0 * math.pi, COLOR_SECONDARY, "--", "$\\Omega = 4\\pi$, free in the room"),
    ):
        ax2.plot(
            bands,
            noise_control.open_end_transmission_loss(bands, area, solid_angle_sr=angle),
            color=colour,
            lw=2.4,
            ls=style,
            label=label,
        )
    ax2.plot(
        bands,
        noise_control.end_reflection_loss_closed_form(
            bands, diameter_m, termination="flush"
        ).values,
        color=COLOR_QUATERNARY,
        lw=1.8,
        ls="-.",
        label="Long's closed form, exponent 1.88",
    )
    ax2.set_xscale("log")
    ax2.set_xlim(50.0, 4000.0)
    ax2.set_ylim(0.0, 21.0)
    ax2.set_xlabel(LABEL_FREQ_HZ)
    ax2.set_ylabel("Open-end transmission loss [dB]")
    ax2.set_title("What the mouth keeps in")
    ax2.grid(color=COLOR_GRID, ls="--", alpha=0.5, which="both")
    ax2.set_axisbelow(True)
    format_frequency_axis(ax2, language=_LANG)
    ax2.legend(loc="upper right", fontsize=8.5)
    ax2.annotate(
        "the solid angle is in the numerator, so an\nunbaffled mouth keeps more in, not less:\n"
        "a baffle is what makes an opening radiate",
        xy=(70.0, 15.6),
        xytext=(230.0, 11.5),
        fontsize=8.5,
        color=COLOR_FG,
        ha="left",
        arrowprops={"arrowstyle": "->", "color": COLOR_FG, "linewidth": 1.1},
        bbox={
            "boxstyle": "round,pad=0.3",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
        zorder=6,
    )

    # -- Right: how repeatable any of it is, read off the two printed tables
    # as the step functions they are.
    ax3 = axes[2]
    steps = np.logspace(np.log10(50.0), np.log10(10000.0), 400)
    quantities: tuple[
        tuple[
            Literal["insertion_loss", "transmission_loss", "intensity"], str, str, str
        ],
        ...,
    ] = (
        ("insertion_loss", COLOR_PRIMARY, "-", "ISO 7235 Table 7, insertion loss"),
        (
            "transmission_loss",
            COLOR_TERTIARY,
            ":",
            "ISO 7235 Table 7, transmission loss",
        ),
        ("intensity", COLOR_QUATERNARY, "-.", "ISO 7235 Table 7, sound intensity"),
    )
    for quantity, colour, style, label in quantities:
        inside = steps[steps <= (5000.0 if quantity == "intensity" else 10000.0)]
        ax3.step(
            inside,
            [
                noise_control.measurement_reproducibility(f, quantity=quantity)
                for f in inside
            ],
            where="post",
            color=colour,
            lw=2.2,
            ls=style,
            label=label,
        )
    ax3.step(
        steps,
        [noise_control.survey_reproducibility(f) for f in steps],
        where="post",
        color=COLOR_SECONDARY,
        lw=2.4,
        ls="--",
        label="ISO 11691 Table 1, survey method",
    )
    ax3.set_xscale("log")
    ax3.set_xlim(50.0, 10000.0)
    ax3.set_ylim(0.0, 4.6)
    ax3.set_xlabel(LABEL_FREQ_HZ)
    ax3.set_ylabel("Reproducibility $\\sigma_R$ [dB]")
    ax3.set_title("How repeatable the number is")
    ax3.grid(color=COLOR_GRID, ls="--", alpha=0.5, which="both")
    ax3.set_axisbelow(True)
    format_frequency_axis(ax3, language=_LANG)
    ax3.legend(loc="upper left", fontsize=8.5)
    ax3.annotate(
        "only the insertion-loss column came from\ntests; a column that does not move with\n"
        "frequency is the shape of an estimate.\nThe report carries twice these values",
        xy=(3200.0, 3.0),
        xytext=(70.0, 0.25),
        fontsize=8.5,
        color=COLOR_FG,
        ha="left",
        arrowprops={"arrowstyle": "->", "color": COLOR_FG, "linewidth": 1.1},
        bbox={
            "boxstyle": "round,pad=0.3",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
        zorder=6,
    )

    plt.tight_layout()
    save_figure(output_dir, "silencer_measurement.svg")
    plt.close()


def generate_enclosure_cabin_insulation(output_dir: str) -> None:
    """ISO 11546 and ISO 11957: the two runs, the room, and the positions."""
    print("Generating enclosure_cabin_insulation.svg...")
    from phonometry import noise_control
    from phonometry.noise_control.enclosure_insulation import (
        ROOM_ABSORPTION_ESTIMATES,
    )

    _fig, axes = plt.subplots(1, 3, figsize=(16.4, 5.4))

    # -- Left: the insulation is the gap between two determinations of the
    # same machine, and the A-weighted number is what a declaration carries.
    ax = axes[0]
    bands = np.array([125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0])
    without = np.array([96.0, 98.0, 99.0, 97.0, 94.0, 89.0])
    with_enclosure = np.array([88.0, 86.0, 81.0, 74.0, 68.0, 63.0])
    res = noise_control.enclosure_sound_power_insulation(
        without, with_enclosure, frequencies=bands, fraction=1
    )
    ax.fill_between(
        bands,
        with_enclosure,
        without,
        color=theme_fill(COLOR_PRIMARY, ax),
        lw=0.0,
        zorder=1,
    )
    ax.semilogx(
        bands,
        without,
        color=COLOR_SECONDARY,
        lw=1.6,
        ls="--",
        marker="s",
        ms=4,
        label="Sound power without the enclosure",
        zorder=3,
    )
    ax.semilogx(
        bands,
        with_enclosure,
        color=COLOR_TERTIARY,
        lw=1.6,
        ls="-.",
        marker="v",
        ms=4,
        label="Sound power with the enclosure",
        zorder=3,
    )
    ax.set_ylim(55.0, 125.0)
    ax.set_ylabel("Sound power level [dB re 1 pW]")
    ax.set_xlabel(LABEL_FREQ_HZ)
    ax.set_title("The insertion loss is the gap, band by band")
    twin = ax.twinx()
    twin.semilogx(
        bands,
        res.insulation,
        color=COLOR_PRIMARY,
        lw=2.2,
        marker="o",
        ms=4.5,
        label="Insertion loss $D_W$ of Equation (1)",
        zorder=4,
    )
    twin.set_ylim(0.0, 60.0)
    twin.set_yticks([0, 10, 20, 30])
    twin.set_ylabel("Insertion loss [dB]", color=COLOR_PRIMARY)
    twin.tick_params(axis="y", labelcolor=COLOR_PRIMARY)
    twin.grid(visible=False)
    weighted = res.a_weighted_insulation or 0.0
    twin.annotate(
        rf"A-weighted insertion loss $D_{{W\mathrm{{A}}}}$ = {weighted:.1f} dB,"
        "\n"
        "which is the single number a declaration carries",
        xy=(2000.0, float(res.insulation[4])),
        xytext=(330.0, 44.0),
        fontsize=8.5,
        color=COLOR_FG,
        ha="left",
        arrowprops={"arrowstyle": "->", "color": COLOR_FG, "linewidth": 1.1},
        bbox={
            "boxstyle": "round,pad=0.3",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
        zorder=6,
    )
    handles, labels = ax.get_legend_handles_labels()
    extra_handles, extra_labels = twin.get_legend_handles_labels()
    ax.legend(
        handles + extra_handles,
        labels + extra_labels,
        loc="upper left",
        fontsize=8,
        framealpha=1.0,
    )
    format_frequency_axis(ax, language=_LANG)
    format_frequency_axis(twin, language=_LANG)
    ax.grid(visible=True, which="both", color=COLOR_GRID, alpha=0.45)

    # -- Middle: Annex C of part 2 asks how much room a method needs, which is
    # the curve of Figure C.1 read as a closed form.
    ax2 = axes[1]
    alpha = np.linspace(0.03, 0.6, 400)
    for limit, colour, name in (
        (2.0, COLOR_PRIMARY, "Precision and engineering methods, $K_2 \\leq 2$ dB"),
        (7.0, COLOR_SECONDARY, "Survey methods, $K_2 \\leq 7$ dB"),
    ):
        ratio = 4.0 / ((10.0 ** (limit / 10.0) - 1.0) * alpha)
        ax2.loglog(alpha, ratio, color=colour, lw=1.9, label=name)
    printed = np.array(sorted(ROOM_ABSORPTION_ESTIMATES))
    ax2.loglog(
        printed,
        4.0 / ((10.0 ** (2.0 / 10.0) - 1.0) * printed),
        color=COLOR_PRIMARY,
        ls="none",
        marker="o",
        ms=5,
        label="The seven room descriptions of Table C.2",
    )
    ax2.set_ylim(1.2, 400.0)
    ax2.set_xticks(printed)
    ax2.set_xticklabels([f"{value:g}" for value in printed])
    ax2.xaxis.set_minor_formatter(mticker.NullFormatter())
    ax2.set_xlabel("Mean sound absorption coefficient $\\alpha$")
    ax2.set_ylabel("Required area ratio $S_V/S$")
    ax2.set_title("How much room a method needs")
    ax2.text(
        0.035,
        1.55,
        "an empty room with hard walls needs about 140 times the\n"
        "measurement surface for a precision method, and a well\n"
        "absorbing one about 14",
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
    ax2.grid(visible=True, which="both", color=COLOR_GRID, alpha=0.45)

    # -- Right: the one acceptance criterion of ISO 11957 that is read off the
    # answer rather than fixed in advance.
    ax3 = axes[2]
    spread = np.linspace(0.0, 9.0, 400)
    required = np.clip(np.ceil(spread), 3.0, 6.0)
    ax3.step(spread, required, where="post", color=COLOR_PRIMARY, lw=2.0)
    ax3.axhspan(
        6.0,
        7.2,
        color=theme_fill(COLOR_SECONDARY, ax3),
        lw=0.0,
        zorder=0,
    )
    ax3.axvline(6.0, color=COLOR_SECONDARY, lw=1.4, ls="--")
    ax3.set_xlabel("Largest deviation of $D'_p$ between two positions [dB]")
    ax3.set_ylabel("Loudspeaker positions required")
    ax3.set_title("The count is read off the answer")
    ax3.set_ylim(2.4, 7.2)
    ax3.set_yticks([3, 4, 5, 6])
    ax3.annotate(
        "three positions to begin with, and one more for every\n"
        "decibel the answer moves between them; past six the\n"
        "excess is stated in the report instead",
        xy=(6.6, 6.0),
        xytext=(0.3, 6.55),
        fontsize=8.5,
        color=COLOR_FG,
        ha="left",
        arrowprops={"arrowstyle": "->", "color": COLOR_FG, "linewidth": 1.1},
        bbox={
            "boxstyle": "round,pad=0.3",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
        zorder=6,
    )
    ax3.grid(visible=True, which="major", color=COLOR_GRID, alpha=0.45)

    plt.tight_layout()
    save_figure(output_dir, "enclosure_cabin_insulation.svg")
    plt.close()


def generate_in_situ_noise_control(output_dir: str) -> None:
    """ISO 11820, ISO 11821 and ISO 10847: three rules read where they apply."""
    print("Generating in_situ_noise_control.svg...")
    from phonometry import environment, noise_control

    _fig, axes = plt.subplots(1, 3, figsize=(16.4, 5.4))

    # -- Left: three standards, three answers to the same question, which is
    # why the library keeps three implementations of it.
    ax = axes[0]
    # Both tables are read by flooring the margin, so a row holds from its own
    # decibel up to the next one and the steps are post-aligned. The silencer
    # needs one sample the grid does not carry: its last row is a point rather
    # than an interval, since 10 dB takes off 0.5 dB and anything above it
    # nothing, so the sample after 10 sits immediately above 10 and the drop is
    # drawn there rather than a decibel late. Immediately is a millionth of a
    # decibel: the margin is judged to nine decimals, so the next float above
    # 10 is still 10.
    table_margins = np.concatenate([np.arange(3.0, 11.0, 1.0), [10.0 + 1e-6, 12.4]])
    silencer = np.array(
        [noise_control.silencer_background_correction([m])[0] for m in table_margins]
    )
    barrier_margins = np.arange(4.0, 13.0, 1.0)
    barrier = np.array(
        [-environment.barrier_background_correction([m])[0] for m in barrier_margins]
    )
    formula_margins = np.linspace(6.0, 12.0, 400)
    formula = np.array(
        [
            100.0
            - noise_control.screen_background_corrected_level([100.0], [100.0 - m])[0]
            for m in formula_margins
        ]
    )
    ax.step(
        table_margins,
        silencer,
        where="post",
        color=COLOR_PRIMARY,
        lw=2.2,
        label="ISO 11820 Table 1, taken off the measured level",
    )
    ax.step(
        barrier_margins,
        barrier,
        where="post",
        color=COLOR_SECONDARY,
        lw=2.2,
        ls="--",
        label="ISO 10847 Table 3, printed negative and added",
    )
    ax.plot(
        formula_margins,
        formula,
        color=COLOR_TERTIARY,
        lw=2.0,
        ls="-.",
        label="ISO 11821 clause 5.7, the energy subtraction",
    )
    ax.axvspan(
        2.4,
        3.0,
        color=theme_fill(COLOR_PRIMARY, ax),
        lw=0.0,
        zorder=0,
    )
    ax.axvspan(
        3.0,
        4.0,
        color=theme_fill(COLOR_SECONDARY, ax),
        lw=0.0,
        zorder=0,
    )
    ax.plot(
        [9.0, 9.0],
        [0.5, 1.0],
        color=COLOR_FG,
        lw=1.2,
        ls=":",
        zorder=5,
    )
    ax.set_xlim(2.4, 12.4)
    ax.set_ylim(-0.25, 3.6)
    ax.set_xticks([3, 4, 5, 6, 7, 8, 9, 10, 11, 12])
    ax.set_xlabel("Margin over the background [dB]")
    ax.set_ylabel("Decibels removed from the measured level")
    ax.set_title("One correction, three standards, three answers")
    ax.annotate(
        "at a margin of 9 dB one table takes off 0.5 dB and the\n"
        "other 1 dB, and under their own thresholds neither\n"
        "corrects at all: the measurement is refused",
        xy=(9.0, 0.75),
        xytext=(5.4, 2.55),
        fontsize=8.5,
        color=COLOR_FG,
        ha="left",
        arrowprops={"arrowstyle": "->", "color": COLOR_FG, "linewidth": 1.1},
        bbox={
            "boxstyle": "round,pad=0.3",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
        zorder=6,
    )
    ax.legend(loc="upper right", fontsize=8, framealpha=1.0)
    ax.grid(visible=True, which="major", color=COLOR_GRID, alpha=0.45)

    # -- Middle: the microphone positions of ISO 11821, and the floor that
    # holds the quarter-height one out below 4 m and the half-height one below
    # 2 m, which is the only height at which two of them coincide.
    ax2 = axes[1]
    heights = np.linspace(1.5, 10.0, 400)
    positions = np.array([noise_control.microphone_distances_m(h) for h in heights])
    for index, (name, colour, style) in enumerate(
        (
            ("A quarter of\nthe screen height", COLOR_PRIMARY, "-"),
            ("Half the\nscreen height", COLOR_SECONDARY, "--"),
            ("The screen\nheight itself", COLOR_TERTIARY, "-."),
            ("Twice the\nscreen height", COLOR_QUATERNARY, ":"),
        )
    ):
        ax2.plot(
            heights,
            positions[:, index],
            color=colour,
            lw=2.0,
            ls=style,
        )
        ax2.text(
            10.25,
            float(positions[-1, index]),
            name,
            fontsize=8.5,
            color=colour,
            ha="left",
            va="center",
        )
    ax2.axvspan(
        1.5,
        4.0,
        color=theme_fill(COLOR_PRIMARY, ax2),
        lw=0.0,
        zorder=0,
    )
    ax2.plot(
        [1.5, 10.0],
        [1.0, 1.0],
        color=COLOR_FG,
        lw=1.2,
        ls=":",
        zorder=4,
    )
    # The curves' names are set in two lines: in one, the Spanish ran out of
    # the panel through its right spine.
    ax2.set_xlim(1.5, 17.2)
    ax2.set_ylim(0.0, 21.0)
    ax2.set_xticks([2, 4, 6, 8, 10])
    ax2.set_xlabel("Screen height [m]")
    ax2.set_ylabel("Distance from the screen [m]")
    ax2.set_title("Where the microphones stand")
    ax2.text(
        1.75,
        16.6,
        "no microphone stands closer than 1 m, so a screen of 2 m\n"
        "or less is measured at three distances rather than four:\n"
        "its two nearest positions run together on the floor",
        fontsize=8.5,
        color=COLOR_FG,
        ha="left",
        va="top",
        bbox={
            "boxstyle": "round,pad=0.3",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
        zorder=6,
    )
    ax2.grid(visible=True, which="major", color=COLOR_GRID, alpha=0.45)

    # -- Right: the reference microphone of ISO 10847, whose whole job is to
    # hear the source and not the barrier.
    ax3 = axes[2]
    barrier_height = 4.0
    distances = np.linspace(2.0, 22.0, 400)
    heights_ref = np.array(
        [
            environment.reference_microphone_height_m(
                barrier_height, source_to_barrier_m=d
            )
            for d in distances
        ]
    )
    near = distances < 15.0
    ax3.plot(
        distances[near],
        heights_ref[near],
        color=COLOR_PRIMARY,
        lw=2.4,
        zorder=5,
        label="Reference microphone height of 7.2.2",
    )
    ax3.plot(
        distances[~near],
        heights_ref[~near],
        color=COLOR_PRIMARY,
        lw=2.4,
        zorder=5,
    )
    ax3.axhline(
        barrier_height + 1.5,
        color=COLOR_SECONDARY,
        lw=1.8,
        ls="--",
        zorder=3,
        label="1.5 m above the top edge",
    )
    ax3.axhline(
        barrier_height,
        color=COLOR_TERTIARY,
        lw=1.6,
        ls="-.",
        label="Top edge of the barrier, 4 m",
    )
    ax3.axvspan(
        2.0,
        15.0,
        color=theme_fill(COLOR_PRIMARY, ax3),
        lw=0.0,
        zorder=0,
    )
    ax3.set_xlim(2.0, 22.0)
    ax3.set_ylim(3.0, 9.0)
    ax3.set_xlabel("Distance from the near end of the source to the barrier [m]")
    ax3.set_ylabel("Height above the ground [m]")
    ax3.set_title("The microphone that hears the source")
    ax3.annotate(
        "for a source region nearer than 15 m the microphone rises\n"
        "until it looks over the top edge by 10 degrees, which asks\n"
        "for more height than the clearance rule and drops back to\n"
        "it the moment the source is far enough away",
        xy=(6.0, float(heights_ref[np.argmin(np.abs(distances - 6.0))])),
        xytext=(8.2, 8.5),
        fontsize=8.5,
        color=COLOR_FG,
        ha="left",
        va="top",
        arrowprops={"arrowstyle": "->", "color": COLOR_FG, "linewidth": 1.1},
        bbox={
            "boxstyle": "round,pad=0.3",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
        zorder=6,
    )
    ax3.legend(loc="lower left", fontsize=8, framealpha=1.0)
    ax3.grid(visible=True, which="major", color=COLOR_GRID, alpha=0.45)

    plt.tight_layout()
    save_figure(output_dir, "in_situ_noise_control.svg")
    plt.close()


#: The ISO 3743 guide's worked examples, shared by the three figures that draw
#: them so the page and the figures show the same numbers.
_ISO3743_FREQS = np.array([125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0, 8000.0])


def _iso3743_1_example() -> tuple[Any, np.ndarray, np.ndarray, np.ndarray]:
    """The blender of the ISO 3743-1 guide: five microphone positions, one on
    each side of the reference box and one above it as 7.3 asks where the room
    allows, the reference source where the blender stood, and a background
    loud at the low end, so that at 125 Hz the blender's own margin falls below
    6 dB while the louder reference source keeps 9 dB: the upper bound of 8.1.3.
    """
    from phonometry import emission

    st = np.array(
        [
            [84.1, 86.0, 88.2, 90.1, 87.4, 83.2, 78.1],
            [82.6, 85.1, 87.5, 89.6, 88.0, 83.9, 77.5],
            [83.3, 86.8, 88.9, 90.8, 86.9, 82.8, 78.6],
            [85.0, 85.6, 87.8, 89.2, 87.7, 84.4, 77.9],
            [82.9, 86.3, 88.4, 90.5, 88.3, 83.5, 78.3],
        ]
    )
    rss = np.array(
        [
            [87.8, 83.9, 86.8, 87.9, 87.1, 85.2, 81.8],
            [87.1, 83.1, 86.1, 87.3, 86.6, 84.7, 81.2],
            [88.5, 84.4, 87.2, 88.4, 87.6, 85.8, 82.4],
            [87.7, 83.6, 86.5, 87.8, 87.0, 85.1, 81.6],
            [88.2, 83.8, 86.9, 88.1, 87.4, 85.4, 82.0],
        ]
    )
    background = np.array(
        [
            [78.5, 71.0, 64.0, 58.0, 52.0, 45.0, 40.0],
            [79.5, 71.5, 64.5, 58.5, 52.5, 45.5, 40.5],
            [78.0, 70.5, 63.5, 57.5, 51.5, 44.5, 39.5],
            [79.0, 71.0, 64.0, 58.0, 52.0, 45.0, 40.0],
            [79.5, 71.5, 64.5, 58.5, 52.5, 45.5, 40.5],
        ]
    )
    lw_rss = np.array([94.0, 89.9, 92.8, 94.1, 93.2, 91.3, 87.9])
    with warnings.catch_warnings():
        # The 125 Hz band is an upper bound on purpose: that is what the
        # figure shows.
        warnings.simplefilter("ignore", emission.SoundPowerWarning)
        result = emission.sound_power_hard_walled(
            st,
            rss,
            lw_rss,
            frequencies=_ISO3743_FREQS,
            background_levels=background,
            sigma_omc_db=1.0,
        )
    return result, st, rss, background


def generate_hard_walled_sound_power(output_dir: str) -> None:
    """ISO 3743-1: the comparison in a hard-walled room, and the LW it yields."""
    print("Generating hard_walled_sound_power.svg...")
    from matplotlib.lines import Line2D

    result, st, rss, background = _iso3743_1_example()
    fig, (axt, axb) = plt.subplots(
        2, 1, figsize=(10, 8.6), height_ratios=(1.15, 1.0), sharex=False
    )
    x = np.arange(_ISO3743_FREQS.size, dtype=float)
    offsets = np.linspace(-0.24, 0.24, st.shape[0])
    for i, offset in enumerate(offsets):
        axt.plot(x + offset, st[i], "o", color=COLOR_PRIMARY, markersize=5.5, zorder=5)
        axt.plot(x + offset, rss[i], "s", color=COLOR_TERTIARY, markersize=5, zorder=5)
        axt.plot(
            x + offset, background[i], "x", color=COLOR_MUTED, markersize=6, zorder=4
        )
    (mean_st,) = axt.plot(
        x,
        result.mean_source_level,
        "-",
        color=COLOR_PRIMARY,
        linewidth=1.8,
        zorder=3,
        label="Mean $\\overline{L'_{p(\\mathrm{ST})}}$ of the blender (Eq. 10)",
    )
    (mean_rss,) = axt.plot(
        x,
        result.mean_reference_level,
        "-",
        color=COLOR_TERTIARY,
        linewidth=1.8,
        zorder=3,
        label="Mean $\\overline{L'_{p(\\mathrm{RSS})}}$ of the reference source (Eq. 11)",
    )
    (mean_bg,) = axt.plot(
        x,
        result.mean_background_level,
        ":",
        color=COLOR_MUTED,
        linewidth=1.6,
        zorder=3,
        label="Mean background $\\overline{L_{p(\\mathrm{B})}}$ (Eq. 12)",
    )
    handles = [
        Line2D(
            [],
            [],
            marker="o",
            linestyle="",
            color=COLOR_PRIMARY,
            markersize=5.5,
            label="Blender at each microphone position, $L'_{pi(\\mathrm{ST})}$",
        ),
        Line2D(
            [],
            [],
            marker="s",
            linestyle="",
            color=COLOR_TERTIARY,
            markersize=5,
            label="Reference source at each microphone position, $L'_{pi(\\mathrm{RSS})}$",
        ),
        Line2D(
            [],
            [],
            marker="x",
            linestyle="",
            color=COLOR_MUTED,
            markersize=6,
            label="Background $L_{pi(\\mathrm{B})}$",
        ),
        mean_st,
        mean_rss,
        mean_bg,
    ]
    axt.legend(handles=handles, loc="lower right", fontsize=8.5, ncol=2)
    axt.set_xticks(x)
    # The band labels the lower panel's own axis prints, so both read alike.
    axt.set_xticklabels([_format_freq(float(f), _LANG) for f in _ISO3743_FREQS])
    axt.set_xlabel(LABEL_FREQ_HZ)
    axt.set_ylabel("Sound pressure level [dB]")
    axt.set_ylim(22.0, 96.0)
    axt.set_title(
        "Hard-walled test room (ISO 3743-1): the blender and the reference "
        "source at five microphone positions",
        pad=12,
    )
    axt.grid(axis="y", color=COLOR_GRID, linestyle="--", alpha=0.5, zorder=0)
    axt.set_axisbelow(True)
    result.plot(ax=axb, language=_LANG)
    axb.set_xlabel(LABEL_FREQ_HZ)
    fig.tight_layout()
    save_figure(output_dir, "hard_walled_sound_power.svg")
    plt.close()


def generate_special_room_reverberation(output_dir: str) -> None:
    """ISO 3743-2 6.3: a 72 m3 room's reverberation time within its curves."""
    print("Generating special_room_reverberation.svg...")
    from phonometry import emission

    thirds = np.array(
        [100.0, 125.0, 160.0, 200.0, 250.0, 315.0, 400.0, 500.0, 630.0, 800.0,
         1000.0, 1250.0, 1600.0, 2000.0, 2500.0, 3150.0, 4000.0, 5000.0, 6300.0,
         8000.0, 10000.0]
    )  # fmt: skip
    measured = np.array(
        [1.30, 1.13, 1.14, 1.01, 0.99, 0.90, 0.94, 0.86, 0.87, 0.82, 0.83,
         0.83, 0.79, 0.83, 0.79, 0.80, 0.77, 0.81, 0.74, 0.71, 0.67]
    )  # fmt: skip
    check = emission.check_special_room_reverberation(
        measured, frequencies=thirds, volume=72.0
    )
    fig, ax = plt.subplots(figsize=(10, 5.6))
    check.plot(ax=ax, language=_LANG)
    fig.tight_layout()
    save_figure(output_dir, "special_room_reverberation.svg")
    plt.close()


def generate_special_room_sound_power(output_dir: str) -> None:
    """ISO 3743-2: the survey of 9.4 and the direct and comparison methods."""
    print("Generating special_room_sound_power.svg...")
    from phonometry import emission

    ck = np.array([-16.1, -8.6, -3.2, 0.0, 1.2, 1.0, -1.1])
    survey = np.array(
        [
            [62.1, 65.4, 63.2, 64.2, 61.5, 58.1, 52.3],
            [60.4, 66.2, 69.1, 64.9, 61.1, 57.7, 51.8],
            [63.0, 64.1, 64.0, 63.8, 62.0, 58.6, 52.9],
            [61.2, 66.8, 68.7, 64.6, 61.7, 57.9, 52.1],
            [62.6, 64.7, 62.9, 63.5, 61.3, 58.4, 52.6],
            [60.9, 65.9, 67.8, 64.1, 61.9, 58.0, 52.0],
        ]
    )
    second = survey + np.array(
        [
            [0.3, -0.4, 2.1, 0.2, -0.1, 0.2, 0.1],
            [-0.2, 0.3, -3.8, -0.1, 0.2, -0.1, 0.0],
            [0.1, 0.2, 3.3, 0.1, 0.0, 0.1, -0.1],
            [-0.3, -0.2, -3.1, 0.2, 0.1, 0.0, 0.2],
            [0.2, 0.1, 2.9, -0.2, -0.2, 0.1, 0.1],
            [-0.1, 0.0, -2.4, 0.0, 0.1, -0.2, 0.0],
        ]
    )
    levels = np.stack([survey, second])
    a_levels = np.round(
        10.0 * np.log10(np.sum(10.0 ** ((levels + ck) / 10.0), axis=2)), 1
    )
    background = np.array([48.0, 45.0, 42.0, 40.0, 38.0, 36.0, 35.0])
    plan = emission.special_room_source_locations(
        survey, frequencies=_ISO3743_FREQS, a_weighted_levels=a_levels[0]
    )
    direct = emission.sound_power_special_room(
        levels,
        frequencies=_ISO3743_FREQS,
        volume=72.0,
        nominal_reverberation_time_s=0.77,
        background_levels=background,
        a_weighted_levels=a_levels,
        a_weighted_background_levels=46.0,
        sigma_omc_db=0.5,
    )
    reference_sound_power_levels = np.array([80.0, 83.5, 86.2, 86.9, 86.4, 84.3, 80.7])
    rss = np.array(
        [
            [74.5, 76.8, 79.8, 80.0, 80.2, 77.2, 73.7],
            [73.6, 77.3, 79.3, 80.3, 79.7, 77.5, 73.3],
            [74.3, 77.5, 79.7, 79.9, 80.0, 77.7, 73.8],
            [73.8, 76.9, 79.5, 80.4, 79.6, 77.3, 73.7],
            [74.2, 77.2, 79.9, 80.2, 80.1, 77.2, 73.4],
            [74.1, 76.9, 79.4, 79.8, 79.8, 77.5, 73.6],
        ]
    )
    comparison = emission.sound_power_special_room_comparison(
        levels,
        rss,
        reference_sound_power_levels,
        frequencies=_ISO3743_FREQS,
        background_levels=background,
    )
    fig, (axt, axb) = plt.subplots(2, 1, figsize=(10, 8.6), height_ratios=(0.85, 1.0))
    plan.plot(ax=axt, language=_LANG)
    direct.plot(ax=axb, language=_LANG)
    axb.plot(
        np.arange(_ISO3743_FREQS.size, dtype=float),
        comparison.sound_power_level,
        "D",
        color=COLOR_SECONDARY,
        markersize=7,
        zorder=6,
        label="Comparison method, Formula (10)",
    )
    axb.legend(loc="lower right", fontsize="small")
    fig.tight_layout()
    save_figure(output_dir, "special_room_sound_power.svg")
    plt.close()


def generate_special_room_suitability(output_dir: str) -> None:
    """ISO 3743-2 6.7: the reference source in the 72 m3 room against its
    ISO 6926 calibration, read at 22 degC and 97.5 kPa.
    """
    print("Generating special_room_suitability.svg...")
    from phonometry import emission

    thirds = np.array(
        [100.0, 125.0, 160.0, 200.0, 250.0, 315.0, 400.0, 500.0, 630.0, 800.0,
         1000.0, 1250.0, 1600.0, 2000.0, 2500.0, 3150.0, 4000.0, 5000.0, 6300.0,
         8000.0, 10000.0]
    )  # fmt: skip
    lw_r = np.array([80.0, 83.5, 86.2, 86.9, 86.4, 84.3, 80.7])
    hemisphere = np.tile(
        np.repeat(lw_r, 3) - 10.0 * np.log10(3.0 * 2.0 * np.pi * 2.0**2), (20, 1)
    )
    calibration = emission.reference_source_calibration(
        hemisphere, frequencies=thirds, arrangement="fixed"
    )
    rss = np.array(
        [
            [74.5, 76.8, 79.8, 80.0, 80.2, 77.2, 73.7],
            [73.6, 77.3, 79.3, 80.3, 79.7, 77.5, 73.3],
            [74.3, 77.5, 79.7, 79.9, 80.0, 77.7, 73.8],
            [73.8, 76.9, 79.5, 80.4, 79.6, 77.3, 73.7],
            [74.2, 77.2, 79.9, 80.2, 80.1, 77.2, 73.4],
            [74.1, 76.9, 79.4, 79.8, 79.8, 77.5, 73.6],
        ]
    )
    in_room = emission.sound_power_special_room(
        rss,
        frequencies=_ISO3743_FREQS,
        volume=72.0,
        nominal_reverberation_time_s=0.77,
        background_levels=np.array([48.0, 45.0, 42.0, 40.0, 38.0, 36.0, 35.0]),
        temperature_c=22.0,
        static_pressure_kpa=97.5,
    )
    check = emission.check_special_room_suitability(
        in_room.sound_power_level,
        calibration,
        frequencies=_ISO3743_FREQS,
        temperature_c=22.0,
        static_pressure_kpa=97.5,
    )
    fig, ax = plt.subplots(figsize=(10, 5.2))
    check.plot(ax=ax, language=_LANG)
    fig.tight_layout()
    save_figure(output_dir, "special_room_suitability.svg")
    plt.close()


#: The large turbine set of the IEC 61063 guide, in reference boxes (length,
#: width, height in metres, and the part each encloses): the HP and IP casings
#: share one box and the LP turbine has its own, as Figure 2 b draws them.
_TURBINE_SET = (
    (6.0, 4.0, 3.5, "HP-IP"),
    (5.0, 5.0, 4.5, "LP"),
    (7.0, 3.5, 3.0, "Generator"),
    (3.0, 2.5, 2.2, "Exciter"),
)
#: The A-weighted levels at the 23 positions of the guide's array at full
#: load, in the order the array lists them, and the background the auxiliary
#: plant leaves at each, in dB.
_TURBINE_LEVELS = (
    91.8, 93.1, 93.6, 94.2, 93.0, 90.4, 89.7, 88.2, 87.5, 88.6, 90.1, 90.9,
    93.4, 94.6, 93.9, 92.7, 92.2, 94.0, 95.1, 93.8, 90.6, 89.3, 87.9,
)  # fmt: skip
_TURBINE_BACKGROUND = (
    84.0, 84.2, 84.5, 84.8, 85.0, 83.2, 82.5, 81.4, 80.6, 81.3, 82.9, 83.4,
    85.0, 84.8, 84.5, 84.2, 83.0, 83.0, 83.0, 83.0, 83.0, 82.0, 81.0,
)  # fmt: skip


#: The parts as the Spanish figures name them: HP, IP and LP turbines are
#: "alta", "media" and "baja presión" there.
_TURBINE_PARTS_ES = {
    "HP-IP": "AP-MP",
    "LP": "BP",
    "Generator": "Generador",
    "Exciter": "Excitatriz",
}


def _turbine_example() -> tuple[
    "TurbineMeasurementSurface",
    "TurbineMicrophoneArray",
    "TurbineEnvironmentalCorrection",
]:
    """The guide's set, its positions and its turbine hall."""
    from phonometry import emission

    surface = emission.turbine_measurement_surface(
        [
            emission.TurbineReferenceBox(
                length_m=length,
                width_m=width,
                height_m=height,
                label=_TURBINE_PARTS_ES[part] if _LANG == "es" else part,
            )
            for length, width, height, part in _TURBINE_SET
        ]
    )
    array = emission.turbine_microphone_positions(
        surface, microphone_height_m=1.5, spacing_m=4.0, n_turbine_boxes=2
    )
    room = emission.turbine_environmental_correction(
        surface.area, volume=60000.0, reverberation_time=3.2
    )
    return surface, array, room


def generate_turbine_positions(output_dir: str) -> None:
    """IEC 61063 Figure 2: the stepped surface and its positions, plan and side."""
    print("Generating turbine_positions.svg...")
    _surface, array, _room = _turbine_example()
    fig, (plan, side) = plt.subplots(2, 1, figsize=(10.5, 10.0))
    array.plot(ax=plan, language=_LANG)
    array.plot(ax=side, view="elevation", language=_LANG)
    fig.tight_layout()
    save_figure(output_dir, "turbine_positions.svg")
    plt.close()


def generate_turbine_background_correction(output_dir: str) -> None:
    """IEC 61063 Table 2 against the K1A of ISO 3746:2010 Equation (12)."""
    print("Generating turbine_background_correction.svg...")
    from phonometry import emission

    grid = np.linspace(3.0, 12.0, 1801)
    steps = np.asarray(emission.turbine_background_correction(grid))
    # ISO 3746 applies its K1A to the surface-averaged levels; for one level
    # against one background the correction is the same function of the
    # difference, which is what is drawn.
    iso = np.asarray(
        emission.background_noise_correction(grid, np.zeros_like(grid), grade="survey")
    )
    rows = np.arange(3.0, 12.0)
    fig, (ax, diff) = plt.subplots(
        1, 2, figsize=(12.0, 5.2), gridspec_kw={"width_ratios": [1.25, 1.0]}
    )
    ax.plot(
        grid,
        iso,
        color=COLOR_SECONDARY,
        lw=2.0,
        label="ISO 3746:2010 Equation (12), $K_{1\\mathrm{A}}$",
    )
    ax.plot(grid, steps, color=COLOR_PRIMARY, lw=2.0, label="Table 2 of IEC 61063")
    ax.plot(
        rows,
        np.asarray(emission.turbine_background_correction(rows)),
        linestyle="none",
        marker="o",
        ms=6.0,
        color=COLOR_PRIMARY,
        label="The printed rows",
    )
    ax.set_xlabel("Level with the source operating less the background [dB]")
    ax.set_ylabel("Correction to subtract [dB]")
    ax.set_title("Two Corrections for One Background")
    ax.set_xlim(3.0, 12.0)
    ax.set_ylim(-0.1, 3.3)
    ax.grid(color=COLOR_GRID, linestyle="--", alpha=0.5)
    ax.legend(loc="upper right", fontsize=9)

    departure = steps - iso
    diff.axhline(0.0, color=COLOR_MUTED, lw=1.0)
    diff.plot(
        grid, departure, color=COLOR_PRIMARY, lw=1.8, label="Table 2 less Equation (12)"
    )
    diff.plot(
        rows[:-1],
        departure[np.searchsorted(grid, rows[:-1])],
        linestyle="none",
        marker="o",
        ms=6.0,
        color=COLOR_PRIMARY,
        label="At the printed rows",
    )
    diff.set_xlabel("Level with the source operating less the background [dB]")
    diff.set_ylabel("Difference [dB]")
    diff.set_title("Where the Steps Leave the Curve")
    diff.set_xlim(3.0, 12.0)
    diff.set_ylim(-0.75, 0.75)
    diff.grid(color=COLOR_GRID, linestyle="--", alpha=0.5)
    diff.legend(loc="lower right", fontsize=9)
    for panel in (ax, diff):
        panel.set_axisbelow(True)
        localize_panel(panel)
    fig.tight_layout()
    save_figure(output_dir, "turbine_background_correction.svg")
    plt.close()


def generate_turbine_room_correction(output_dir: str) -> None:
    """IEC 61063 Figure A.3 with the turbine hall of the guide on it."""
    print("Generating turbine_room_correction.svg...")
    from phonometry import emission

    _surface, _array, room = _turbine_example()
    fig, ax = plt.subplots(figsize=(8.0, 5.4))
    emission.check_turbine_test_environment(room).plot(ax=ax, language=_LANG)
    fig.tight_layout()
    save_figure(output_dir, "turbine_room_correction.svg")
    plt.close()


def generate_turbine_sound_power(output_dir: str) -> None:
    """IEC 61063: the positions of the full-load run and the two-load report."""
    print("Generating turbine_sound_power.svg...")
    from phonometry import emission

    surface, array, room = _turbine_example()
    levels = np.asarray(_TURBINE_LEVELS)
    background = np.asarray(_TURBINE_BACKGROUND)

    def run(drop_db: float) -> "TurbineSoundPowerResult":
        return emission.turbine_sound_power(
            levels - drop_db,
            surface_area=surface.area,
            background_levels=background,
            environmental_correction=room.environmental_correction,
            overhead_mask=array.overhead_mask,
        )

    full = run(0.0)
    half, rated = (
        ("50 % de carga", "100 % de carga")
        if _LANG == "es"
        else ("50 % load", "100 % load")
    )
    report = emission.turbine_noise_declaration(
        {half: run(1.5), rated: full},
        turbine="Three-casing condensing set, 60 MW, generator and exciter",
        noise_control="none",
        measured_at="2026-09-25, 10:30 to 12:10",
        tonal=True,
    )
    fig, (ax, bars) = plt.subplots(
        1, 2, figsize=(13.0, 5.4), gridspec_kw={"width_ratios": [2.0, 1.0]}
    )
    full.plot(ax=ax, position_labels=array.labels, language=_LANG)
    report.plot(ax=bars, language=_LANG)
    fig.tight_layout()
    save_figure(output_dir, "turbine_sound_power.svg")
    plt.close()


# ---------------------------------------------------------------------------
# IEC 60118-4 and IEC 62489-1: audio-frequency induction loops
# ---------------------------------------------------------------------------
#
# The figures of the guide devices/electroacoustics/induction-loops, built with
# the code the guide prints, step for step: the field of a 10 m by 14 m loop at
# listening height, the meter reading the combi signal, the verdict on a
# 10 m by 20 m loop over its seating, a counter loop at the points of Figure 3,
# the overload test of Amendment 1 on the same loop, an amplifier's AGC and
# quadrature network, and a neck loop on the test jig of IEC 62489-1.

#: The sample rate the guide generates its test signals at, in hertz.
_LOOP_FS = 48000

#: The background noise with the loop off and the noise with the system on at
#: five points of the seating, A-weighted, dB re 400 mA/m.
_LOOP_NOISE_OFF_DB = (-38.5, -36.0, -40.2, -37.1, -35.4)
_LOOP_NOISE_ON_DB = (-38.1, -35.6, -39.9, -36.6, -35.0)


def _worship_loop_levels() -> NDArray[np.float64]:
    """The seating of a 10 m by 20 m loop at 1.2 m and 1.7 m, in dB re 400 mA/m.

    The Biot-Savart field at fifteen points of each height, with the current
    that gives 400 mA/m above the centre at 1.2 m, then turned down 2 dB so
    the spread straddles the reference.
    """
    from phonometry import electroacoustics

    current = electroacoustics.loop_current(10.0, 20.0, height_m=1.2)
    x, y = np.meshgrid([-3.5, 0.0, 3.5], [-8.0, -4.0, 0.0, 4.0, 8.0])
    levels = np.stack(
        [
            electroacoustics.rectangular_loop_field(
                current, 10.0, 20.0, x, y, height
            ).level("z")
            for height in (1.2, 1.7)
        ]
    )
    return np.asarray(levels - 2.0)


def generate_induction_loop_field(output_dir: str) -> None:
    """The vertical field across a 10 m by 14 m loop at 1.2 m (IEC 60118-4 Annex E)."""
    print("Generating induction_loop_field...")
    from phonometry import electroacoustics

    current = electroacoustics.loop_current(10.0, 14.0, height_m=1.2)
    x = np.linspace(-8.0, 8.0, 641)
    field = electroacoustics.rectangular_loop_field(current, 10.0, 14.0, x, 0.0, 1.2)
    fig, ax = plt.subplots(figsize=(10, 5.6))
    field.plot(ax, language=_LANG)
    ax.set_ylim(-30.0, 8.0)
    fig.tight_layout()
    save_figure(output_dir, "induction_loop_field.svg")
    plt.close()


def generate_induction_loop_combi(output_dir: str) -> None:
    """The true-RMS meter of IEC 60118-4 6.1.3 reading the combi signal of 6.6."""
    print("Generating induction_loop_combi...")
    from phonometry import electroacoustics

    combi = 0.4 * electroacoustics.combi_signal(_LOOP_FS, n_cycles=2, seed=7)
    reading = electroacoustics.field_strength_meter(combi, _LOOP_FS)
    fig, ax = plt.subplots(figsize=(10, 5.2))
    reading.plot(ax, language=_LANG)
    ax.set_ylim(-16.0, 4.0)
    fig.tight_layout()
    save_figure(output_dir, "induction_loop_combi.svg")
    plt.close()


def generate_induction_loop_verification(output_dir: str) -> None:
    """The site's background noise (7.2) and the verdict of clause 8 and 10.4.7."""
    print("Generating induction_loop_verification...")
    from phonometry import electroacoustics

    verdict = electroacoustics.verify_induction_loop_system(
        _worship_loop_levels(),
        frequencies=[100.0, 1000.0, 5000.0],
        response_db=[[-0.4, 0.0, -1.8], [-0.3, 0.0, -2.4], [-0.6, 0.0, -3.4]],
        background_noise_levels=_LOOP_NOISE_OFF_DB,
        system_noise_levels=_LOOP_NOISE_ON_DB,
    )
    fig, (ax_noise, ax_verdict) = plt.subplots(1, 2, figsize=(13.5, 5.6))
    if verdict.background_noise is not None:
        verdict.background_noise.plot(ax_noise, language=_LANG)
    verdict.plot(ax_verdict, language=_LANG)
    fig.tight_layout()
    save_figure(output_dir, "induction_loop_verification.svg")
    plt.close()


def generate_induction_loop_counter(output_dir: str) -> None:
    """A counter loop at the points of Figure 3, judged by 9.5 as amended."""
    print("Generating induction_loop_counter...")
    from phonometry import electroacoustics

    verdict = electroacoustics.verify_small_volume_system(
        [[5.1, 4.2, 5.3], [2.0, 1.1, 2.2], [-2.9, -3.8, -2.7]],
        layout="counter",
        standing_area_levels=[6.5, 7.9, 9.2],
    )
    fig, (ax_area, ax_verdict) = plt.subplots(1, 2, figsize=(13.5, 5.6))
    verdict.requirement("standing_area").plot(ax_area, language=_LANG)
    verdict.plot(ax_verdict, language=_LANG)
    fig.tight_layout()
    save_figure(output_dir, "induction_loop_counter.svg")
    plt.close()


def generate_induction_loop_overload(output_dir: str) -> None:
    """The loop of Table B.1 as a load and the overload test of 10.3 as amended."""
    print("Generating induction_loop_overload...")
    from phonometry import electroacoustics

    resistance = electroacoustics.loop_resistance(60.0, 1.5)
    inductance = electroacoustics.rectangular_loop_inductance(
        10.0, 20.0, 1.5, internal_inductance=False
    )
    impedance = electroacoustics.loop_impedance(resistance, inductance)
    response = electroacoustics.amplifier_frequency_response(
        frequencies=[100.0, 1000.0, 2000.0, 3150.0, 4000.0, 5000.0, 8000.0],
        output_current_a=[2.0, 2.0, 2.4, 2.9, 3.2, 3.5, 3.6],
    )
    overload = electroacoustics.verify_amplifier_overload(
        electroacoustics.loop_current(10.0, 20.0, height_m=1.2),
        impedance,
        11.0,
        program="music",
        current_response=response,
    )
    fig, (ax_z, ax_overload) = plt.subplots(1, 2, figsize=(13.5, 5.6))
    impedance.plot(ax_z, language=_LANG)
    overload.plot(ax_overload, language=_LANG)
    fig.tight_layout()
    save_figure(output_dir, "induction_loop_overload.svg")
    plt.close()


def generate_induction_loop_amplifier(output_dir: str) -> None:
    """An amplifier's AGC range (5.4.13) and quadrature phase error (5.4.14)."""
    print("Generating induction_loop_amplifier...")
    from phonometry import electroacoustics

    emf = np.arange(-60.0, 1.0, 5.0)
    output = np.where(emf < -40.0, emf + 30.0, -10.0 + 2.5 * (emf + 40.0) / 40.0)
    agc = electroacoustics.agc_characteristic(emf, output)
    f = np.array(
        [100.0, 125, 160, 200, 250, 315, 400, 500, 630, 800, 1000]
        + [1250, 1600, 2000, 2500, 3150, 4000, 5000]
    )
    phase = 90.0 - 4.0 * np.log2(f / 700.0) ** 2 / 3.0
    quadrature = electroacoustics.quadrature_phase_error(
        frequencies=f, phase_difference_deg=phase
    )
    fig, (ax_agc, ax_phase) = plt.subplots(1, 2, figsize=(13.5, 5.6))
    agc.plot(ax_agc, language=_LANG)
    quadrature.plot(ax_phase, language=_LANG)
    fig.tight_layout()
    save_figure(output_dir, "induction_loop_amplifier.svg")
    plt.close()


def generate_induction_loop_neck_loop(output_dir: str) -> None:
    """A neck loop on the jig of IEC 62489-1 Annex E, and the draft's type 1."""
    print("Generating induction_loop_neck_loop...")
    from phonometry import electroacoustics

    f = np.array([100.0, 200, 500, 1000, 2000, 5000, 8000, 10000])
    z = np.abs(32.2 + 2j * np.pi * f * 0.53e-3)
    level = -6.0 + 20 * np.log10(z[3] / z)
    neck = electroacoustics.neck_loop_characteristics(
        frequencies=f,
        field_strength_level=level,
        impedance_ohm=z,
        input_voltage_v=0.5,
    )
    verdict = electroacoustics.verify_neck_loop(
        32.4, neck.reference_input_voltage_v, neck_loop_type=1
    )
    fig, (ax_response, ax_verdict) = plt.subplots(1, 2, figsize=(13.5, 5.6))
    neck.plot(ax_response, language=_LANG)
    verdict.plot(ax_verdict, language=_LANG)
    fig.tight_layout()
    save_figure(output_dir, "induction_loop_neck_loop.svg")
    plt.close()


# ---------------------------------------------------------------------------
# ISO 8297:1994: the sound power of a multisource industrial plant.
# ---------------------------------------------------------------------------

#: The octave bands of the plant example, 63 Hz to 8 kHz.
_PLANT_BANDS = np.array([63.0, 125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0, 8000.0])
#: The eight sources of the example crushing and screening plant: position and
#: height of each midpoint in metres, and its octave-band sound power level.
_PLANT_SOURCES = (
    ((30.0, 30.0, 3.0), (108, 110, 109, 106, 103, 99, 93, 85)),  # primary crusher
    ((80.0, 25.0, 6.5), (104, 106, 106, 104, 101, 97, 91, 83)),  # secondary crusher
    ((150.0, 30.0, 12.0), (100, 103, 105, 104, 102, 99, 94, 87)),  # screen tower
    ((60.0, 85.0, 9.0), (98, 100, 101, 99, 96, 92, 86, 78)),  # conveyor transfer
    ((100.0, 90.0, 4.0), (101, 102, 100, 97, 94, 90, 84, 76)),  # generator set
    ((20.0, 95.0, 15.0), (97, 99, 100, 98, 95, 91, 85, 77)),  # stacker
    ((130.0, 15.0, 7.5), (99, 101, 101, 98, 95, 91, 85, 77)),  # compressor house
    ((95.0, 45.0, 5.0), (96, 98, 99, 97, 94, 90, 84, 76)),  # pumps
)
#: The asphalt mixing plant that shares the industrial area, 120 m to the east:
#: its three sources, as in section 5 of the guide.
_ASPHALT_SOURCES = (
    ((315.0, 40.0, 4.0), (106, 105, 103, 100, 97, 93, 87, 79)),  # dryer drum
    ((340.0, 30.0, 8.0), (100, 102, 101, 98, 95, 91, 85, 77)),  # exhaust fan
    ((350.0, 52.0, 12.0), (95, 97, 97, 95, 92, 88, 82, 74)),  # mixing tower
)


#: One source of an example plant: (x, y, height of the midpoint) in metres and
#: the octave-band sound power level, 63 Hz to 8 kHz, in dB re 1 pW.
_PlantSource = tuple[tuple[float, float, float], tuple[int, ...]]


def _plant_levels(
    contour: "PlantMeasurementContour", sources: "Sequence[_PlantSource]"
) -> NDArray[np.float64]:
    """What the microphones of a contour read from sources of known power:
    each radiates over the ground as a hemisphere and loses alpha r to the
    air of Table 3, and the levels are rounded to 0.1 dB as a meter shows them.
    """
    from phonometry import emission

    alpha = emission.plant_air_absorption_db_per_m(_PLANT_BANDS)
    mic = contour.prescribed_microphone_height_m
    squares = np.zeros((contour.positions_m.shape[0], _PLANT_BANDS.size))
    for (x, y, z), lw in sources:
        dx = contour.positions_m[:, 0] - x
        dy = contour.positions_m[:, 1] - y
        r = np.sqrt(dx**2 + dy**2 + (mic - z) ** 2)[:, None]
        level = np.asarray(lw) - 10.0 * np.log10(2.0 * np.pi * r**2) - alpha * r
        squares += 10.0 ** (level / 10.0)
    return np.asarray(np.round(10.0 * np.log10(squares), 1), dtype=np.float64)


def _plant_example() -> tuple[Any, Any, NDArray[np.float64]]:
    """The crushing and screening plant of the ISO 8297 guide.

    An L-shaped plant area of 180 m by 110 m, a rectangular contour 25 m out,
    and eight sources whose power is known, so the level the contour reads
    is computed rather than invented: each source radiates over the ground,
    spreads as a hemisphere and loses alpha r to the air of Table 3. What
    ISO 8297 makes of those levels can then be held against the power the
    sources actually radiate.
    """
    from phonometry import emission

    plant = [[0, 0], [180, 0], [180, 60], [120, 60], [120, 110], [0, 110]]
    contour_m = [[-25, -25], [205, -25], [205, 135], [-25, 135]]
    height = emission.plant_characteristic_height_m(
        [z for (_x, _y, z), _lw in _PLANT_SOURCES], n_low_sources=14
    )
    contour = emission.plant_measurement_contour(
        plant, contour_m, characteristic_height_m=height
    )
    levels = _plant_levels(contour, _PLANT_SOURCES)
    background = levels - np.array([14.0, 13.0, 15.0, 17.0, 19.0, 20.0, 22.0, 24.0])
    result = contour.sound_power(
        levels, frequencies=_PLANT_BANDS, background_levels=background
    )
    true_lw = 10.0 * np.log10(
        np.sum([10.0 ** (np.asarray(lw) / 10.0) for _p, lw in _PLANT_SOURCES], axis=0)
    )
    return contour, result, true_lw


def generate_plant_measurement_contour(output_dir: str) -> None:
    """ISO 8297: the contour round the example plant, positions and sources."""
    print("Generating plant_measurement_contour.svg...")
    from matplotlib.lines import Line2D

    contour, _result, _true_lw = _plant_example()
    fig, ax = plt.subplots(figsize=(10.5, 5.8), layout="constrained")
    contour.plot(ax=ax, language=_LANG)
    xs = [x for (x, _y, _z), _lw in _PLANT_SOURCES]
    ys = [y for (_x, y, _z), _lw in _PLANT_SOURCES]
    ax.plot(
        xs,
        ys,
        linestyle="none",
        marker="*",
        markersize=11,
        color=COLOR_QUATERNARY,
        markeredgecolor=COLOR_FG,
        markeredgewidth=0.6,
        zorder=6,
    )
    legend = ax.get_legend()
    if legend is None:
        msg = "PlantMeasurementContour.plot() drew no legend to extend."
        raise RuntimeError(msg)
    handles: list[Any] = [h for h in legend.legend_handles if h is not None]
    labels = [t.get_text() for t in legend.get_texts()]
    handles.append(
        Line2D(
            [],
            [],
            linestyle="none",
            marker="*",
            markersize=11,
            color=COLOR_QUATERNARY,
            markeredgecolor=COLOR_FG,
            markeredgewidth=0.6,
        )
    )
    labels.append("Noise source of the example")
    legend.remove()
    ax.legend(
        handles,
        labels,
        fontsize="small",
        loc="upper left",
        bbox_to_anchor=(1.02, 1.0),
        borderaxespad=0.0,
    )
    save_figure(output_dir, "plant_measurement_contour.svg")
    plt.close(fig)


def generate_plant_sound_power(output_dir: str) -> None:
    """ISO 8297: the plant's L_W beside the contour average and the true power."""
    print("Generating plant_sound_power.svg...")
    _contour, result, true_lw = _plant_example()
    fig, (axl, axr) = plt.subplots(1, 2, figsize=(12.5, 5.4), layout="constrained")
    result.plot(ax=axl, language=_LANG)

    lower, upper = result.uncertainty_db
    lw = result.sound_power_level
    x = np.arange(_PLANT_BANDS.size, dtype=float)
    axr.errorbar(
        x,
        lw,
        yerr=[np.full(x.size, -lower), np.full(x.size, upper)],
        fmt="o",
        color=COLOR_PRIMARY,
        ecolor=COLOR_PRIMARY,
        capsize=4,
        markersize=6,
        linewidth=1.3,
        label="ISO 8297 $L_W$ with the interval of Table 1",
        zorder=3,
    )
    axr.plot(
        x,
        true_lw,
        linestyle="none",
        marker="D",
        markersize=6,
        markerfacecolor="white",
        color=COLOR_SECONDARY,
        markeredgewidth=1.4,
        label="Power the eight sources radiate",
        zorder=4,
    )
    axr.set_xticks(x)
    axr.set_xticklabels(
        [f"{f:g}" if f < 1000 else f"{f / 1000:g}k" for f in _PLANT_BANDS]
    )
    axr.set_xlabel(LABEL_FREQ_HZ)
    axr.set_ylabel("Sound power level $L_W$ [dB]")
    axr.set_ylim(float(np.min(lw)) - 8.0, float(np.max(lw)) + 8.0)
    axr.set_title("Against the power the sources radiate")
    axr.grid(visible=True, axis="y", color=COLOR_GRID, linestyle="--", alpha=0.6)
    axr.set_axisbelow(True)
    axr.legend(loc="lower left", fontsize=9)
    save_figure(output_dir, "plant_sound_power.svg")
    plt.close(fig)


def generate_plant_air_absorption(output_dir: str) -> None:
    """ISO 8297 Table 3 against the ISO 3891 coefficient it was taken from."""
    print("Generating plant_air_absorption.svg...")
    from phonometry import emission

    fig, ax = plt.subplots(figsize=(10.0, 5.6))
    x = np.arange(_PLANT_BANDS.size, dtype=float)
    printed = emission.plant_air_absorption_db_per_m(_PLANT_BANDS)
    for (temp, rh), color, marker in (
        ((15.0, 70.0), COLOR_PRIMARY, "o"),
        ((0.0, 80.0), COLOR_TERTIARY, "s"),
        ((30.0, 40.0), COLOR_SECONDARY, "^"),
    ):
        alpha = emission.plant_air_absorption_db_per_m(
            _PLANT_BANDS, temperature_c=temp, relative_humidity_percent=rh
        )
        ax.plot(
            x,
            1000.0 * alpha,
            color=color,
            marker=marker,
            linewidth=1.7,
            markersize=5.5,
            label=f"ISO 3891 Annex A, {temp:g} °C and {rh:g} %",
            zorder=3,
        )
    ax.plot(
        x,
        1000.0 * printed,
        linestyle="none",
        marker="X",
        markersize=10,
        color=COLOR_FG,
        label="ISO 8297 Table 3 as printed (15 °C, 70 %)",
        zorder=4,
    )
    ax.set_xticks(x)
    ax.set_xticklabels(
        [f"{f:g}" if f < 1000 else f"{f / 1000:g}k" for f in _PLANT_BANDS]
    )
    ax.set_xlabel(LABEL_FREQ_HZ)
    ax.set_ylabel(r"Attenuation coefficient $\alpha$ [dB/km]")
    ax.set_ylim(0.0, 110.0)
    ax.set_title("The air absorption of Table 3 and of the weather at the measurement")
    ax.grid(visible=True, axis="y", color=COLOR_GRID, linestyle="--", alpha=0.6)
    ax.set_axisbelow(True)
    ax.legend(loc="upper left", fontsize=9)
    plt.tight_layout()
    save_figure(output_dir, "plant_air_absorption.svg")
    plt.close(fig)


def generate_plant_proximity_uncertainty(output_dir: str) -> None:
    """ISO 8297: the proximity term of 10.5 and the uncertainty of Table 1."""
    print("Generating plant_proximity_uncertainty.svg...")
    from phonometry import emission

    _contour, result, _true_lw = _plant_example()
    ratio = result.distance_ratio
    ratios = np.geomspace(0.05, 0.5, 200)
    term = np.log10(ratios / 4.0)
    fig, (axl, axr) = plt.subplots(1, 2, figsize=(12.5, 5.2))
    axl.semilogx(ratios, term, color=COLOR_PRIMARY, linewidth=2.0, zorder=3,
                 label=r"$\Delta L_\mathrm{F} = \lg[\bar{d}/(4\sqrt{S_\mathrm{p}})]$")  # fmt: skip
    for value in (-0.9, -1.9):
        axl.axhline(value, color=COLOR_MUTED, linestyle="--", linewidth=1.2, zorder=2)
    axl.plot(
        [ratio],
        [result.near_field_term_db],
        marker="o",
        markersize=8,
        color=COLOR_SECONDARY,
        linestyle="none",
        zorder=4,
        label="The example plant",
    )
    axl.set_xlim(0.045, 0.55)
    axl.set_ylim(-2.1, -0.7)
    axl.set_xticks([0.05, 0.1, 0.2, 0.5])
    axl.set_xticklabels(["0.05", "0.1", "0.2", "0.5"])
    axl.xaxis.set_minor_formatter(mticker.NullFormatter())
    axl.set_xlabel(r"$\bar{d}/\sqrt{S_\mathrm{p}}$")
    axl.set_ylabel(r"Proximity term $\Delta L_\mathrm{F}$ [dB]")
    axl.set_title("NOTE 11: from −1.9 dB to −0.9 dB inside 9.1.1 a)")
    axl.grid(visible=True, which="major", color=COLOR_GRID, linestyle="--", alpha=0.6)
    axl.legend(loc="lower right", fontsize=9)

    # The four printed rows as intervals at their own ratio, and the reading
    # between them: each row holds up to the next, the wider interval.
    rows = sorted(emission.PLANT_METHOD_UNCERTAINTY_DB)
    lowers = np.array([emission.PLANT_METHOD_UNCERTAINTY_DB[r][0] for r in rows])
    uppers = np.array([emission.PLANT_METHOD_UNCERTAINTY_DB[r][1] for r in rows])
    fill = theme_fill(COLOR_PRIMARY, ax=axr)
    for start, stop, lower, upper in zip(
        rows[:-1], rows[1:], lowers, uppers, strict=False
    ):
        axr.fill_between(
            [start, stop], lower, upper, color=fill, linewidth=0.0, zorder=1
        )
        axr.plot([start, stop], [upper, upper], color=COLOR_PRIMARY, linestyle="--",
                 linewidth=1.3, zorder=2)  # fmt: skip
        axr.plot([start, stop], [lower, lower], color=COLOR_PRIMARY, linestyle="--",
                 linewidth=1.3, zorder=2)  # fmt: skip
    axr.errorbar(
        rows,
        np.zeros(len(rows)),
        yerr=[-lowers, uppers],
        fmt="none",
        ecolor=COLOR_PRIMARY,
        elinewidth=2.2,
        capsize=6,
        zorder=3,
        label="Printed row of Table 1",
    )
    axr.axhline(0.0, color=COLOR_FG, linewidth=0.8)
    axr.axvline(ratio, color=COLOR_SECONDARY, linestyle=":", linewidth=1.6,
                label="The example plant")  # fmt: skip
    axr.set_xscale("log")
    axr.set_xlim(0.045, 0.55)
    axr.set_xticks([0.05, 0.1, 0.2, 0.5])
    axr.set_xticklabels(["0.05", "0.1", "0.2", "0.5"])
    # Headroom above the widest row for the legend, in the upper left: the
    # dotted line of the example runs the full height at 0.24, and a legend
    # on the right of the panel would sit across it.
    axr.set_ylim(-4.2, 5.4)
    axr.set_xlabel(r"$\bar{d}/\sqrt{S_\mathrm{p}}$")
    axr.set_ylabel("95 % interval of one determination [dB]")
    axr.set_title("Table 1, each row read up to the next")
    axr.xaxis.set_minor_formatter(mticker.NullFormatter())
    axr.legend(loc="upper left", fontsize=9)
    axr.grid(visible=True, which="major", color=COLOR_GRID, linestyle="--", alpha=0.6)
    plt.tight_layout()
    save_figure(output_dir, "plant_proximity_uncertainty.svg")
    plt.close(fig)


def generate_plant_partial_contributions(output_dir: str) -> None:
    """ISO 8297 0.2 b): two plants of one industrial area and their sum."""
    print("Generating plant_partial_contributions.svg...")
    from phonometry import emission

    _contour, result, _true_lw = _plant_example()
    asphalt = emission.plant_measurement_contour(
        [[300, 20], [360, 20], [360, 60], [300, 60]],
        [[285, 5], [375, 5], [375, 75], [285, 75]],
        characteristic_height_m=emission.plant_characteristic_height_m(
            [z for (_x, _y, z), _lw in _ASPHALT_SOURCES]
        ),
    )
    asphalt_result = asphalt.sound_power(
        _plant_levels(asphalt, _ASPHALT_SOURCES), frequencies=_PLANT_BANDS
    )
    area = emission.partial_plant_contributions(
        [result, asphalt_result],
        names=[_es("Crushing and screening"), _es("Asphalt mixing")],
    )
    fig, ax = plt.subplots(figsize=(10.0, 5.6), layout="constrained")
    area.plot(ax=ax, language=_LANG)
    save_figure(output_dir, "plant_partial_contributions.svg")
    plt.close(fig)


def generate_plant_measurement_check(output_dir: str) -> None:
    """ISO 8297: the verdict on the example, requirement by requirement."""
    print("Generating plant_measurement_check.svg...")
    from phonometry import emission

    contour, result, _true_lw = _plant_example()
    check = emission.check_plant_measurement(
        contour, result, measurement_time_s=120.0, leq_range_db=0.6
    )
    rows = len(check.requirements)
    fig, ax = plt.subplots(figsize=(10.0, 1.8 + 0.42 * rows), layout="constrained")
    check.plot(ax=ax, language=_LANG)
    save_figure(output_dir, "plant_measurement_check.svg")
    plt.close(fig)


# ---------------------------------------------------------------------------
# IEC 60268-1:1985 Clause 7 and IEC 60268-7:2010: the simulated programme
# signal and headphones.
# ---------------------------------------------------------------------------
#
# The figures of the guide devices/electroacoustics/headphones, built with the
# code the guide prints: the programme signal from the filter of Figure 2 and
# from the generator, clipped for the limiting voltages; a 32 ohm headphone's
# impedance; its programme characteristic voltage on an ear simulator; its
# coupler response and crosstalk; a panel of eight test persons; and the
# protective device and the probe microphone.

#: The sample rate the guide generates its programme signal at, in hertz.
_HEADPHONE_FS = 48000

#: One-third-octave centres from 100 Hz to 10 kHz.
_HEADPHONE_BANDS = np.array(
    [100.0, 125.0, 160.0, 200.0, 250.0, 315.0, 400.0, 500.0, 630.0, 800.0, 1000.0]
    + [1250.0, 1600.0, 2000.0, 2500.0, 3150.0, 4000.0, 5000.0, 6300.0, 8000.0]
    + [10000.0]
)


def _headphone_impedance() -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """A 32 ohm moving-coil headphone: its resonance at 90 Hz and the coil's rise."""
    f = np.geomspace(10.0, 30000.0, 241)
    z = 31.0 + 22.0 / (1.0 + ((f / 90.0 - 90.0 / f) / 0.9) ** 2) + 4.0 * (f / 20000.0)
    return f, z


def _ear_simulator_bands() -> NDArray[np.float64]:
    """Band levels of a headphone on an ear simulator at 0.1 V of programme signal.

    The programme signal's own spectrum, from 100 Hz to 10 kHz, lifted by the
    ear simulator's rise towards its canal resonance near 3 kHz.
    """
    from phonometry import electroacoustics

    table = electroacoustics.SIMULATED_PROGRAM_SPECTRUM
    f = np.array(list(table))
    levels = np.array([band.relative_level for band in table.values()])
    keep = (f >= 100.0) & (f <= 10000.0)
    resonance = 9.0 / (1.0 + ((f[keep] / 3000.0 - 3000.0 / f[keep]) / 0.8) ** 2)
    return np.asarray(72.0 + levels[keep] + resonance)


def generate_headphones_programme_signal(output_dir: str) -> None:
    """IEC 60268-1 Clause 7: Figure 2 against Table II, and the clipped signal of 8.3.2."""
    print("Generating headphones_programme_signal...")
    from phonometry import electroacoustics
    from phonometry.filters import octave_filter

    x = electroacoustics.simulated_program_signal(
        _HEADPHONE_FS, 60.0, spectrum="figure_2", seed=2
    )
    bands = octave_filter(x, _HEADPHONE_FS, fraction=3, limits=[19.95, 19952.6])
    figure_2 = electroacoustics.check_program_signal(
        frequencies=np.asarray(bands.frequencies, dtype=np.float64),
        band_levels=np.asarray(bands.levels),
    )
    clipped = electroacoustics.simulated_program_signal(
        _HEADPHONE_FS, 60.0, peak_to_rms=2.0, seed=2
    )
    limiting = electroacoustics.check_limiting_test_signal(clipped, _HEADPHONE_FS)
    fig, (ax_figure_2, ax_limiting) = plt.subplots(1, 2, figsize=(13.5, 5.6))
    figure_2.plot(ax_figure_2, language=_LANG)
    limiting.plot(ax_limiting, language=_LANG)
    for ax in (ax_figure_2, ax_limiting):
        ax.set_ylim(-27.0, 5.0)
    fig.tight_layout()
    save_figure(output_dir, "headphones_programme_signal.svg")
    plt.close()


def generate_headphones_impedance(output_dir: str) -> None:
    """IEC 60268-7 8.2: a 32 ohm headphone's impedance and its rated value."""
    print("Generating headphones_impedance...")
    from phonometry import electroacoustics

    f, z = _headphone_impedance()
    verdict = electroacoustics.verify_rated_impedance(
        frequencies=f,
        impedance_ohm=z,
        rated_impedance_ohm=32.0,
        rated_frequency_range_hz=(15.0, 25000.0),
    )
    fig, ax = plt.subplots(figsize=(10, 5.4))
    verdict.plot(ax, language=_LANG)
    fig.tight_layout()
    save_figure(output_dir, "headphones_impedance.svg")
    plt.close()


def generate_headphones_characteristic_voltage(output_dir: str) -> None:
    """IEC 60268-7 8.3.4 and 8.3.5: three fittings on an ear simulator, A-weighted only.

    The free-field compensation 8.3.5 adds needs the response of a head and
    torso simulator, which is an input the library does not hold, so the
    figure stops at the A-weighting and its title says so.
    """
    print("Generating headphones_characteristic_voltage...")
    from phonometry import electroacoustics

    bands = _ear_simulator_bands()
    fittings = np.vstack([bands, bands + 0.6, bands - 0.4])
    result = electroacoustics.program_characteristic_voltage(
        0.1, frequencies=_HEADPHONE_BANDS, band_levels=fittings, weighting="A"
    )
    fig, ax = plt.subplots(figsize=(10, 5.4))
    result.plot(ax, language=_LANG)
    fig.tight_layout()
    save_figure(output_dir, "headphones_characteristic_voltage.svg")
    plt.close()


def generate_headphones_coupler_response(output_dir: str) -> None:
    """IEC 60268-7 8.6.2 and 8.12: the coupler response at 50 dB a decade, and crosstalk."""
    print("Generating headphones_coupler_response...")
    from phonometry import electroacoustics

    f = np.geomspace(20.0, 20000.0, 241)
    level = (
        104.0
        - 10.0 * np.log10(1.0 + (60.0 / f) ** 4)
        + 6.0 / (1.0 + ((f / 3200.0 - 3200.0 / f) / 0.6) ** 2)
        - 10.0 * np.log10(1.0 + (f / 12000.0) ** 6)
    )
    response = electroacoustics.coupler_frequency_response(
        frequencies=f,
        sound_pressure_level=level,
        rated_frequency_range_hz=(20.0, 20000.0),
    )
    crosstalk = electroacoustics.crosstalk_attenuation(
        frequencies=_HEADPHONE_BANDS,
        driven_level=np.full(_HEADPHONE_BANDS.size, 100.0),
        other_level=52.0 - 12.0 * np.log10(_HEADPHONE_BANDS / 1000.0) ** 2,
    )
    fig, (ax_response, ax_crosstalk) = plt.subplots(1, 2, figsize=(13.5, 5.2))
    response.plot(ax_response, language=_LANG)
    crosstalk.plot(ax_crosstalk, language=_LANG)
    fig.tight_layout()
    save_figure(output_dir, "headphones_coupler_response.svg")
    plt.close()


def generate_headphones_test_persons(output_dir: str) -> None:
    """IEC 60268-7 8.6.3 and 8.6.5: eight persons, by loudness and in the ear canal.

    Both responses at the 50 dB to the decade the part prefers, one above the
    other so each keeps the full width that scale needs.
    """
    print("Generating headphones_test_persons...")
    from phonometry import electroacoustics

    rng = np.random.default_rng(7)
    persons = 8
    shape_db = 3.0 / (
        1.0 + ((_HEADPHONE_BANDS / 2500.0 - 2500.0 / _HEADPHONE_BANDS) / 0.7) ** 2
    )
    spread = rng.normal(0.0, 1.2, (persons, _HEADPHONE_BANDS.size))
    emf = 0.05 * 10.0 ** (-(shape_db + spread) / 20.0)
    comparison = electroacoustics.field_comparison_response(
        frequencies=_HEADPHONE_BANDS,
        field_level=70.0,
        source_emf_v=emf,
        field="free",
    )
    field = 70.0 + rng.normal(0.0, 0.4, (persons, 2, _HEADPHONE_BANDS.size))
    earphone = (
        field + shape_db + rng.normal(0.0, 0.6, (persons, 2, _HEADPHONE_BANDS.size))
    )
    ear_canal = electroacoustics.ear_canal_frequency_response(
        frequencies=_HEADPHONE_BANDS,
        earphone_levels=earphone,
        sound_field_levels=field,
    )
    fig, (ax_comparison, ax_ear) = plt.subplots(2, 1, figsize=(10, 9.6))
    comparison.plot(ax_comparison, language=_LANG)
    ear_canal.plot(ax_ear, language=_LANG)
    fig.tight_layout()
    save_figure(output_dir, "headphones_test_persons.svg")
    plt.close()


def generate_headphones_protection_microphone(output_dir: str) -> None:
    """IEC 60268-7 8.3.6 and Annex B: a limiter's operating point, a probe microphone."""
    print("Generating headphones_protection_microphone...")
    from phonometry import electroacoustics

    emf = np.array([0.1, 0.2, 0.5, 1.0, 1.5, 2.0, 3.0, 5.0])
    shortfall = np.array([0.0, 0.0, 0.05, 0.2, 0.7, 1.6, 3.5, 7.0])
    protection = electroacoustics.protection_voltage(
        emf, 94.0 + 20.0 * np.log10(emf / 0.1) - shortfall
    )
    microphone = electroacoustics.verify_ear_canal_microphone(
        entrance_area_mm2=3.8,
        canal_section_area_mm2=19.0,
        volume_mm3=95.0,
        pink_noise_band_levels=[61.0, 62.2, 63.1, 62.5, 61.4],
        open_levels=[62.0, 63.0, 62.5],
        sealed_levels=[41.0, 44.0, 45.5],
    )
    fig, (ax_protection, ax_microphone) = plt.subplots(1, 2, figsize=(13.5, 5.4))
    protection.plot(ax_protection, language=_LANG)
    microphone.plot(ax_microphone, language=_LANG)
    fig.tight_layout()
    save_figure(output_dir, "headphones_protection_microphone.svg")
    plt.close()
