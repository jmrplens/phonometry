#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Figures for the metrology guides: the calibration, the record, the budget.

The checks made around a measurement rather than on its result: the
short-term stability of the calibration tone against its class limit, the
nonparametric trend, stationarity and runs tests that qualify a record before
it is analysed, the Rice level-crossing and peak laws its statistics are read
against, and the GUM budget that puts an uncertainty on the number finally
reported. Everything here is embedded by a page under ``signals/metrology/``.
"""

import math
from typing import TYPE_CHECKING, Any, cast

import matplotlib.pyplot as plt
import numpy as np

from phonometry._plot.common import (
    format_frequency_axis,
    place_legend_clear,
    theme_fill,
)
from phonometry.metrology.free_field_corrections import TableI1Descriptor

from .i18n import _LANG, _fmt_minus
from .theme import (
    COLOR_FG,
    COLOR_GRID,
    COLOR_MUTED,
    COLOR_PANEL,
    COLOR_PRIMARY,
    COLOR_SECONDARY,
    COLOR_TERTIARY,
    save_figure,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from matplotlib.projections.polar import PolarAxes

    from phonometry.metrology import (
        ComparisonCalibration,
        ComparisonUncertaintyBudget,
        DirectivityFactor,
        FreeFieldCorrection,
        ImpedancePressureRatio,
        JigCouplerVerification,
        RandomIncidenceSensitivity,
        SoundLevelMeterPeriodicVerification,
    )
    from phonometry.metrology.comparison_calibration import (
        PressureComparisonComponent,
    )


def generate_calibration_stability(output_dir: str) -> None:
    """Stable vs unstable calibration tone against the IEC 60942 limit."""
    print("Generating calibration_stability.png...")
    from phonometry import filters

    fs = 48000
    seconds = 6.0
    tt = np.arange(int(fs * seconds)) / fs
    stable = 0.5 * np.sin(2 * np.pi * 1000 * tt)
    # 3 % amplitude modulation at 2 Hz: ~0.14 dB deviation, clearly over
    unstable = (
        0.5 * (1 + 0.03 * np.sin(2 * np.pi * 2.0 * tt)) * np.sin(2 * np.pi * 1000 * tt)
    )

    _, ax = plt.subplots(figsize=(10, 6))
    skip = fs  # discard the F-integrator attack (~8*tau = 1 s)
    for x, color, label in [
        (stable, COLOR_PRIMARY, "Stable tone (good coupling)"),
        (unstable, COLOR_SECONDARY, "3% AM tone (loose coupling)"),
    ]:
        env = filters.time_weighting(x, fs, mode="fast")[skip:]
        level = 10 * np.log10(np.maximum(env, np.finfo(float).eps))
        rel = level - np.mean(level)
        ax.plot(tt[skip:], rel, color=color, linewidth=1.4, label=label)

    ax.axhline(0.07, color=COLOR_FG, linestyle="--", linewidth=1.2, alpha=0.7)
    ax.axhline(
        -0.07,
        color=COLOR_FG,
        linestyle="--",
        linewidth=1.2,
        alpha=0.7,
        label="IEC 60942:2017 class 1 limit (deviation from mean)",
    )
    ax.fill_between([1, seconds], -0.07, 0.07, color=COLOR_PRIMARY, alpha=0.06)
    ax.set_title("Calibration Tone Stability Check (IEC 60942:2017, 5.3.3)", pad=12)
    ax.set_xlim(1, seconds)
    ax.set_ylim(-0.2, 0.2)
    ax.set_xlabel("Time [s]")
    ax.set_ylabel("F-weighted level re mean [dB]")
    ax.legend(loc="upper right", fontsize=9)
    save_figure(output_dir, "calibration_stability.png")
    plt.close()


def generate_calibration_narrowband_bias(output_dir: str) -> None:
    """Sensitivity error against coupler SNR: broadband RMS vs Goertzel."""
    print("Generating calibration_narrowband_bias...")
    import warnings

    from phonometry import metrology

    fs = 48000
    tt = np.arange(int(fs * 6.0)) / fs
    # 1 Pa RMS tone landing on exactly 1.0 digital unit RMS, so the true
    # sensitivity is the 94 dB pressure itself and the error reads directly.
    tone = np.sqrt(2.0) * np.sin(2 * np.pi * 1000.0 * tt)
    s_true = 2e-5 * 10 ** (94.0 / 20.0)
    rng = np.random.default_rng(7)
    raw = rng.standard_normal(tone.size)
    raw /= np.sqrt(np.mean(raw**2))

    snr_db = np.arange(0.0, 40.5, 1.0)
    err_rms, err_nb = [], []
    for snr in snr_db:
        x = tone + raw * 10 ** (-snr / 20.0)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            err_rms.append(20 * np.log10(metrology.sensitivity(x, fs=fs) / s_true))
            err_nb.append(
                20 * np.log10(metrology.sensitivity(x, fs=fs, narrowband=True) / s_true)
            )
    closed = -10 * np.log10(1.0 + 10 ** (-snr_db / 10.0))
    # Where the broadband estimator alone eats the whole class 1 acceptance
    # limit for the generated level (IEC 60942:2017 Table 2, 160 Hz-1.25 kHz).
    limit = 0.25
    crossing = 10 * np.log10(1.0 / (10 ** (limit / 10.0) - 1.0))

    _fig, ax = plt.subplots(figsize=(10, 6))
    ax.axhspan(
        -limit,
        limit,
        color=theme_fill(COLOR_PRIMARY, ax),
        zorder=0,
        label="IEC 60942 Table 2 class 1 acceptance limit (±0.25 dB)",
    )
    ax.plot(
        snr_db,
        err_rms,
        color=COLOR_SECONDARY,
        linewidth=2.0,
        label="narrowband=False (full-band RMS)",
    )
    ax.plot(
        snr_db,
        closed,
        color=COLOR_FG,
        linestyle=":",
        linewidth=1.4,
        label=r"closed form $-10\log_{10}(1 + 1/\mathrm{SNR})$",
    )
    ax.plot(
        snr_db,
        err_nb,
        color=COLOR_PRIMARY,
        linewidth=2.0,
        label="narrowband=True (Goertzel)",
    )
    ax.axvline(
        crossing, color=COLOR_SECONDARY, linestyle="--", linewidth=1.2, alpha=0.8
    )
    ax.annotate(
        f"below {crossing:.1f} dB SNR the estimator\nalone spends the "
        "whole class 1 limit",
        xy=(crossing, -limit),
        xytext=(crossing + 1.5, -0.95),
        fontsize=9,
        color=COLOR_SECONDARY,
        arrowprops={"arrowstyle": "->", "color": COLOR_SECONDARY, "lw": 1.1},
    )
    ax.set_xlim(0, 40)
    ax.set_ylim(-2.0, 0.5)
    ax.set_xlabel("Coupler signal-to-noise ratio [dB]")
    ax.set_ylabel(r"Sensitivity error $20\log_{10}(S/S_\mathrm{true})$ [dB]")
    ax.set_title(
        "Broadband noise in the calibrator take biases every later level", pad=12
    )
    ax.grid(color=COLOR_GRID, linestyle="-", alpha=0.5)
    ax.set_axisbelow(True)
    ax.legend(loc="lower right", fontsize=9)
    plt.tight_layout()
    save_figure(output_dir, "calibration_narrowband_bias.png")
    plt.close()


def generate_calibrator_verification(output_dir: str) -> None:
    """IEC 60942:2017: a class 1 calibrator's record, read requirement by requirement.

    A pattern-evaluation record at 1 kHz with every graded requirement in it,
    and one environmental reading 0.03 dB past its Table 5 limit, so the figure
    shows both what a pass looks like and what the one failure does to the
    verdict. Drawn by the result's own ``.plot()``.
    """
    print("Generating calibrator_verification...")
    from phonometry import metrology

    record = metrology.SoundCalibratorMeasurements(
        level_deviation_db=0.12,
        level_uncertainty_db=0.10,
        fluctuation_db=0.02,
        fluctuation_uncertainty_db=0.02,
        frequency_deviation_percent=-0.05,
        frequency_uncertainty_percent=0.02,
        distortion_percent=0.9,
        distortion_uncertainty_percent=0.3,
        supply_voltage_deviation_db=[0.01, -0.03],
        supply_voltage_uncertainty_db=0.03,
        environmental_level_deviation_db=[0.10, -0.18, 0.28],
        environmental_level_uncertainty_db=0.12,
        environmental_frequency_deviation_percent=[0.12, -0.20],
        environmental_frequency_uncertainty_percent=0.10,
        field_immunity_deviation_db=0.06,
        field_immunity_uncertainty_db=0.04,
    )
    result = metrology.verify_sound_calibrator("1", record, nominal_frequency_hz=1000.0)
    _fig, ax = plt.subplots(figsize=(10, 7.4), layout="constrained")
    result.plot(ax=ax, language=_LANG)
    save_figure(output_dir, "calibrator_verification.svg")
    plt.close()


def _slm_periodic_verification() -> "SoundLevelMeterPeriodicVerification":
    """IEC 61672-3:2013: a class 1 meter's periodic-test record, one result out.

    A meter with the A, C and Z weightings, the F and S time weightings, a
    time-averaged display and two level ranges, every result inside its
    limits but the maximum F-weighted response to the 0.25 ms toneburst:
    -30.4 dB against the -27.0 dB of IEC 61672-1 Table 4, a deviation of
    -3.4 dB where class 1 allows -3.0 dB. Clause 16 takes the 25 steps 16.3
    asks over a linear operating range of 80 dB, from 40 dB to 120 dB, and
    17.4 reads both level ranges, the reference one first. The numbers are
    illustrative, not a real meter's; they are the guide's record.
    """
    from phonometry import metrology

    record = metrology.SoundLevelMeterPeriodicMeasurements(
        static_pressures_kpa=[100.9, 100.7],
        air_temperatures_c=[22.8, 23.3],
        relative_humidities_percent=[48.0, 46.0],
        calibration_check_initial_level=93.8,
        calibration_check_adjusted_level=94.0,
        microphone_self_noise_level=16.9,
        electrical_self_noise_levels={"A": 11.8, "C": 13.9, "Z": 19.2},
        acoustic_weighting_deviations_db=[0.3, -0.9],
        acoustic_weighting_uncertainties_db=[0.28, 0.45],
        electrical_weighting_deviations_db={
            "A": [0.1, 0.1, 0.0, 0.0, 0.0, 0.0, -0.1, -0.3, -0.9],
            "C": [0.2, 0.1, 0.0, 0.0, 0.0, 0.0, -0.1, -0.4, -1.2],
            "Z": [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, -0.2, -0.8],
        },
        electrical_weighting_uncertainties_db={
            k: [0.14] * 7 + [0.18, 0.25] for k in ("A", "C", "Z")
        },
        weighting_at_1khz_deviations_db={"C": 0.0, "Z": 0.1},
        weighting_at_1khz_uncertainties_db={"C": 0.12, "Z": 0.12},
        time_weighting_at_1khz_deviations_db={"S": 0.0, "eq": 0.05},
        time_weighting_at_1khz_uncertainties_db={"S": 0.12, "eq": 0.12},
        long_term_stability_db=0.04,
        long_term_stability_uncertainty_db=0.07,
        linear_operating_range_db=[40.0, 120.0],
        linearity_starting_level=94.0,
        linearity_levels=[
            *(94.0, 99.0, 104.0, 109.0, 114.0, 119.0, 120.0, 121.0, 122.0),
            *(89.0, 84.0, 79.0, 74.0, 69.0, 64.0, 59.0, 54.0, 49.0, 44.0),
            *(43.0, 42.0, 41.0, 40.0, 39.0, 38.0),
        ],
        linearity_deviations_db=[
            *(0.0, 0.0, 0.1, 0.1, 0.1, 0.1, 0.0, -0.1, -0.2),
            *(0.0, 0.0, 0.0, -0.1, 0.0, 0.0, 0.1, 0.1, 0.1, 0.2),
            *(0.2, 0.3, 0.3, 0.4, 0.5, 0.6),
        ],
        linearity_uncertainties_db=[0.18] * 25,
        linearity_overload_level=123.0,
        linearity_under_range_level=37.0,
        range_linearity_deviations_db={"17.3": [0.1], "17.4": [0.1, -0.2]},
        range_linearity_uncertainties_db={"17.3": [0.18], "17.4": [0.18, 0.18]},
        toneburst_responses_db={
            "F": [-1.1, -18.2, -30.4],
            "S": [-7.5, -27.4],
            "E": [-7.0, -27.1, -36.6],
        },
        toneburst_uncertainties_db={
            "F": [0.2, 0.2, 0.25],
            "S": [0.2, 0.2],
            "E": [0.2, 0.2, 0.25],
        },
        c_peak_differences=[3.9, 2.5, 2.2],
        c_peak_uncertainties_db=[0.3, 0.3, 0.3],
        c_peak_overload_indicated=False,
        overload_difference=0.4,
        overload_uncertainty_db=0.2,
        overload_latched=True,
        high_level_stability_db=0.03,
        high_level_stability_uncertainty_db=0.07,
    )
    return metrology.verify_sound_level_meter_periodic(
        1, record, features=metrology.SoundLevelMeterFeatures(n_level_ranges=2)
    )


def generate_slm_periodic_verdict(output_dir: str) -> None:
    """IEC 61672-3:2013: every graded clause of a periodic test at its margin.

    Drawn by ``SoundLevelMeterPeriodicVerification.plot`` on the record of
    :func:`_slm_periodic_verification`: one slot per clause, every result a
    dash and the one that decides the clause marked over them, so the 25
    steps of Clause 16 take no more room than the one result of Clause 15.
    Its one toneburst result below its limit holds the verdict back.
    """
    print("Generating slm_periodic_verdict...")
    result = _slm_periodic_verification()
    _fig, ax = plt.subplots(figsize=(11, 6.2), layout="constrained")
    result.plot(ax=ax, language=_LANG)
    save_figure(output_dir, "slm_periodic_verdict.svg")
    plt.close()


def generate_slm_periodic_toneburst(output_dir: str) -> None:
    """IEC 61672-3:2013 Clause 18: the toneburst deviations against Table 4.

    The requirement the verdict of :func:`generate_slm_periodic_verdict`
    fails on, drawn by its own ``.plot()`` as IEC 61672-1 Figure C.1 draws
    its examples.
    """
    print("Generating slm_periodic_toneburst...")
    result = _slm_periodic_verification().requirement("toneburst")
    _fig, ax = plt.subplots(figsize=(10, 5.6), layout="constrained")
    result.plot(ax=ax, language=_LANG)
    save_figure(output_dir, "slm_periodic_toneburst.svg")
    plt.close()


#: IEC 61672-3:2013 16.3 (BS EN 61672-3:2013, page 14): "5 dB steps of
#: increasing input signal level from the starting point up to within 5 dB
#: of the upper boundary", "then at 1 dB steps", and the same with decreasing
#: level towards the lower boundary. The steps themselves are the record's.
_LINEARITY_COARSE_DB = 5.0
_LINEARITY_FINE_DB = 1.0


def _linearity_runs(
    levels: "Sequence[float]", start: float
) -> tuple[tuple[float, ...], tuple[float, ...]]:
    """The steps of a Clause 16 record, rising and then falling from the start.

    Read as the verdict reads them: every level above the starting point in
    rising order, every level below it in falling order.
    """
    rising = tuple(sorted(v for v in levels if v > start))
    falling = tuple(sorted((v for v in levels if v < start), reverse=True))
    return rising, falling


def _linearity_gap_record(
    result: "SoundLevelMeterPeriodicVerification",
) -> tuple[float, float, float, "SoundLevelMeterPeriodicVerification"]:
    """The guide's record without its first 1 dB step on the way up, re-graded.

    Returns the step before the gap, the step left out, the step after it and
    the verdict on the shortened record, which the inset of
    :func:`generate_slm_periodic_linearity` draws. Raises if the library's
    reading of 16.3 does not list Clause 16 as incomplete for it: the inset
    says it does.
    """
    import dataclasses

    from phonometry import metrology

    m = result.measurements
    levels = [float(v) for v in (m.linearity_levels or ())]
    start = float(m.linearity_starting_level or 0.0)
    rising, _ = _linearity_runs(levels, start)
    steps = (start, *rising)
    k = next(
        i
        for i in range(1, len(steps))
        if math.isclose(steps[i] - steps[i - 1], _LINEARITY_FINE_DB)
    )
    left_out = steps[k]
    deviations = m.linearity_deviations_db
    uncertainties = m.linearity_uncertainties_db
    if deviations is None or uncertainties is None:
        msg = "the guide's record gives a deviation and an uncertainty per step"
        raise RuntimeError(msg)
    keep = [i for i, v in enumerate(levels) if not math.isclose(v, left_out)]
    shortened = dataclasses.replace(
        m,
        linearity_levels=[levels[i] for i in keep],
        linearity_deviations_db=[float(deviations[i]) for i in keep],
        linearity_uncertainties_db=[float(uncertainties[i]) for i in keep],
    )
    verdict = metrology.verify_sound_level_meter_periodic(
        1, shortened, features=result.features
    )
    if not any(clause == "16" for clause, _why in verdict.incomplete):
        msg = (
            f"the record without its {left_out:g} dB step should leave Clause 16 "
            "incomplete, and the verdict lists nothing for it"
        )
        raise RuntimeError(msg)
    return steps[k - 1], left_out, steps[k + 1], verdict


def generate_slm_periodic_linearity(output_dir: str) -> None:
    """IEC 61672-3:2013 Clauses 16 and 17: the level linearity steps of a record.

    Every level is read from the record of :func:`_slm_periodic_verification`
    through the library: above, the staircase of Clause 16 at 8 kHz is its
    ``linearity_levels`` from ``linearity_starting_level``, rising then
    falling as 16.3 takes them, inside its ``linear_operating_range_db``, and
    the two crosses are ``linearity_overload_level`` and
    ``linearity_under_range_level``; where the steps turn from 5 dB to 1 dB is
    the print's 5 dB from each boundary (16.3). The inset re-grades the record
    without its first 1 dB step and shows the gap the verdict then lists as
    incomplete. Below, Clause 17 at 1 kHz, without a scale because the record
    states none: one bar for each level range ``range_linearity_deviations_db``
    reads under 17.4, the reference one first, the reading of 17.4 5 dB above
    the first indication of under-range on each, and the reading of 17.3 on
    every range besides the reference one, where the anticipated level is the
    one 17.2 set (IEC 61672-1:2013, 5.6.3).
    """
    print("Generating slm_periodic_linearity...")
    from matplotlib.lines import Line2D
    from matplotlib.patches import Rectangle

    result = _slm_periodic_verification()
    m = result.measurements
    levels = [float(v) for v in (m.linearity_levels or ())]
    start = float(m.linearity_starting_level or 0.0)
    lower, upper = (float(v) for v in (m.linear_operating_range_db or (0.0, 0.0)))
    overload = float(m.linearity_overload_level or 0.0)
    under = float(m.linearity_under_range_level or 0.0)
    rising, falling = _linearity_runs(levels, start)
    before, left_out, after, _ = _linearity_gap_record(result)
    rows = dict(m.range_linearity_deviations_db or {})
    n_ranges = len(rows.get("17.4", ()))
    coarse = _LINEARITY_COARSE_DB

    fig = plt.figure(figsize=(11, 11.6))
    fig.suptitle(
        "Level linearity in a periodic test: the steps of IEC 61672-3",
        fontsize=15,
        fontweight="bold",
        y=0.985,
    )
    fig.text(
        0.04,
        0.935,
        "Clause 16 · the reference level range at 8 kHz",
        fontsize=12.5,
        fontweight="bold",
        color=COLOR_FG,
    )
    fig.text(
        0.04,
        0.915,
        "frequency weighting A; every indication is recorded beside its "
        "anticipated level (§16.1)",
        fontsize=9.5,
        color=COLOR_MUTED,
    )

    # --- Clause 16: the staircase against the anticipated level ------------
    ax = fig.add_axes((0.09, 0.39, 0.88, 0.505))
    x_room = 37.0
    ax.set_xlim(-2.6, x_room)
    ax.set_ylim(34.0, 127.0)
    ax.set_xticks([])
    ax.set_yticks(np.arange(10 * math.ceil(lower / 10), upper + 1, 10))
    ax.tick_params(labelsize=9.5)
    for side in ("top", "right", "bottom"):
        ax.spines[side].set_visible(False)
    ax.grid(visible=False)
    ax.set_ylabel("Anticipated level [dB]", fontsize=10)
    n_slots = max(len(rising), len(falling)) + 1
    # A tint the white and the near-black page both read (check_figure_contrast).
    ax.fill_between(
        [-2.0, n_slots + 1.2], lower, upper, color=COLOR_PRIMARY, alpha=0.25, lw=0
    )
    # The two levels the step changes at, drawn where no step stands.
    ax.plot(
        [9.0, n_slots + 1.2], [upper - coarse] * 2, color=COLOR_MUTED, lw=0.9, ls="--"
    )
    ax.plot([-2.0, 7.4], [lower + coarse] * 2, color=COLOR_MUTED, lw=0.9, ls="--")

    labelled_fine = {upper, rising[-1], lower, falling[-1]}

    def run(steps: tuple[float, ...], end: float, *, up: bool) -> float:
        xs = [0.0, *(float(k) for k in range(1, len(steps) + 1))]
        ys = [start, *steps]
        ax.step(xs, ys, where="pre", color=COLOR_PRIMARY, lw=1.4, zorder=3)
        previous = start
        for x, level in zip(xs[1:], steps, strict=True):
            fine = math.isclose(abs(level - previous), _LINEARITY_FINE_DB)
            ax.plot(
                x, level, "o", ms=3.6 if fine else 6.0, color=COLOR_PRIMARY, zorder=4
            )
            if not fine or level in labelled_fine:
                # A 5 dB step is labelled beside its riser; a 1 dB step,
                # one slot from the next, straight over (or under) its dot.
                ax.text(
                    x if fine else x - 0.25,
                    level + (1.6 if up else -1.6),
                    f"{level:g}",
                    ha="center" if fine else "right",
                    va="bottom" if up else "top",
                    fontsize=9,
                    color=COLOR_FG,
                )
            previous = level
        x_mark = xs[-1] + 1.0
        ax.plot([xs[-1], x_mark], [steps[-1]] * 2, color=COLOR_PRIMARY, lw=1.2, ls=":")
        ax.plot(x_mark, end, "x", ms=9, mew=2.2, color=COLOR_SECONDARY, zorder=5)
        ax.plot([x_mark + 0.5, 20.0], [end] * 2, color=COLOR_MUTED, lw=0.7)
        return x_mark

    run(rising, overload, up=True)
    run(falling, under, up=False)
    ax.plot(
        0.0,
        start,
        "o",
        ms=8,
        mfc=ax.get_facecolor(),
        mec=COLOR_PRIMARY,
        mew=2.0,
        zorder=6,
    )
    ax.text(
        1.3,
        start,
        f"starting point of the manual, {start:g} dB (§16.2)",
        va="center",
        fontsize=9.5,
        color=COLOR_FG,
    )
    ax.text(
        -2.0,
        upper + 1.5,
        "up first",
        fontsize=10,
        fontweight="bold",
        color=COLOR_PRIMARY,
    )
    ax.text(
        -1.6, 58.0, "then down", fontsize=10, fontweight="bold", color=COLOR_PRIMARY
    )
    mid = 0.5 * (n_slots + 1.2) + 2.0
    ax.text(
        mid,
        106.0,
        "linear operating range",
        ha="center",
        fontsize=11.5,
        fontweight="bold",
        color=COLOR_FG,
    )
    ax.text(
        mid,
        102.6,
        "the manual states for 8 kHz:",
        ha="center",
        fontsize=9.5,
        color=COLOR_MUTED,
    )
    ax.text(
        mid,
        99.2,
        f"{lower:g} dB to {upper:g} dB",
        ha="center",
        fontsize=10.5,
        color=COLOR_FG,
    )

    # --- What each marked level means, beside it ---------------------------
    x_note = 20.6
    for top, foot in ((upper, upper - coarse), (lower + coarse, lower)):
        ax.plot(
            [19.6, 19.9, 19.9, 19.6], [top, top, foot, foot], color=COLOR_MUTED, lw=1.1
        )
    # The overload note rises above its cross and the under-range note
    # falls below its own, so neither meets the bracket notes beside them.
    for level, head, shift in (
        (overload, f"{overload:g} dB: first indication of overload,", 1.6),
        (under, f"{under:g} dB: first indication of under-range,", 0.0),
    ):
        ax.text(
            x_note,
            level + shift,
            head,
            va="center",
            fontsize=9.5,
            fontweight="bold",
            color=COLOR_SECONDARY,
        )
        ax.text(
            x_note,
            level + shift - 3.0,
            "which the steps stop short of",
            va="center",
            fontsize=9.5,
            color=COLOR_MUTED,
        )
    ax.text(
        x_note,
        upper - 1.2,
        "within 5 dB of the upper boundary,",
        va="top",
        fontsize=9.5,
        color=COLOR_FG,
    )
    ax.text(
        x_note,
        upper - 4.2,
        f"from {upper - coarse:g} dB: steps of 1 dB",
        va="top",
        fontsize=9.5,
        color=COLOR_FG,
    )
    ax.text(
        x_note,
        lower + coarse + 1.2,
        "within 5 dB of the lower boundary,",
        va="top",
        fontsize=9.5,
        color=COLOR_FG,
    )
    ax.text(
        x_note,
        lower + coarse - 1.8,
        f"from {lower + coarse:g} dB: steps of 1 dB",
        va="top",
        fontsize=9.5,
        color=COLOR_FG,
    )

    # --- The rule in words ---------------------------------------------------
    ax.text(
        x_note,
        102.0,
        "The steps of §16.3",
        fontsize=11,
        fontweight="bold",
        color=COLOR_FG,
        va="bottom",
    )
    ax.text(
        x_note,
        100.6,
        "up from the starting point by 5 dB at most,\n"
        "and by 1 dB once within 5 dB of the upper\n"
        "boundary; then from the starting point down\n"
        "the same way; smaller steps are accepted",
        fontsize=9.5,
        color=COLOR_FG,
        va="top",
        linespacing=1.45,
        bbox={
            "boxstyle": "round,pad=0.6",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_PRIMARY,
            "lw": 1.4,
        },
    )

    # --- A step too wide -------------------------------------------------------
    inset = ax.inset_axes((x_note - 0.4, 49.5, 16.6, 26.0), transform=ax.transData)
    inset.set_xlim(0.0, 16.6)
    inset.set_ylim(0.0, 26.0)
    inset.set_xticks([])
    inset.set_yticks([])
    inset.set_facecolor("none")
    for spine in inset.spines.values():
        spine.set_linestyle((0, (5, 4)))
        spine.set_edgecolor(COLOR_SECONDARY)
        spine.set_linewidth(1.4)
    inset.grid(visible=False)
    inset.text(
        0.6,
        23.4,
        "A step too wide",
        fontsize=11,
        fontweight="bold",
        color=COLOR_FG,
        va="top",
    )
    # The rise without the step, on a scale of its own: 4 units per dB.
    y0, per_db = 6.0, 4.0
    xa, xb, xc = 1.6, 3.4, 5.2

    def iy(level: float) -> float:
        return y0 + (level - before) * per_db

    inset.plot(
        [xa, xc, xc], [iy(before), iy(before), iy(after)], color=COLOR_PRIMARY, lw=1.4
    )
    inset.plot(
        [xa, xc], [iy(before), iy(after)], "o", ms=6, color=COLOR_PRIMARY, ls="none"
    )
    inset.plot(xb, iy(left_out), "o", ms=6, mfc="none", mec=COLOR_MUTED, mew=1.4)
    inset.text(
        xa,
        iy(before) - 1.4,
        f"{before:g}",
        ha="center",
        va="top",
        fontsize=9,
        color=COLOR_FG,
    )
    inset.text(
        xb - 0.4,
        iy(left_out),
        f"{left_out:g}",
        ha="right",
        va="center",
        fontsize=9,
        color=COLOR_MUTED,
    )
    inset.text(
        xc,
        iy(after) + 1.2,
        f"{after:g}",
        ha="center",
        va="bottom",
        fontsize=9,
        color=COLOR_FG,
    )
    inset.annotate(
        "",
        xy=(xc + 0.9, iy(after)),
        xytext=(xc + 0.9, iy(before)),
        arrowprops={"arrowstyle": "<->", "color": COLOR_MUTED, "lw": 1.1},
    )
    inset.text(
        xc + 1.2,
        0.5 * (iy(before) + iy(after)),
        f"{after - before:g} dB",
        va="center",
        fontsize=9,
        color=COLOR_FG,
    )
    inset.text(
        7.9,
        17.6,
        f"without its {left_out:g} dB step\n"
        f"the rise goes {after - before:g} dB where\n"
        f"§16.3 allows {_LINEARITY_FINE_DB:g} dB, and the\n"
        "verdict lists Clause 16\n"
        "as incomplete",
        fontsize=9.5,
        color=COLOR_FG,
        va="top",
        linespacing=1.45,
    )

    # --- Clause 17 -------------------------------------------------------------
    fig.add_artist(
        Line2D(
            [0.04, 0.96],
            [0.352, 0.352],
            transform=fig.transFigure,
            color=COLOR_MUTED,
            lw=0.8,
        )
    )
    fig.text(
        0.04,
        0.325,
        "Clause 17 · the level range control at 1 kHz, on two level ranges",
        fontsize=12.5,
        fontweight="bold",
        color=COLOR_FG,
    )
    fig.text(
        0.04,
        0.305,
        "frequency weighting A; drawn without a scale, the manual states each "
        "range; deviations are indicated minus anticipated level (§17.5)",
        fontsize=9.5,
        color=COLOR_MUTED,
    )
    bx = fig.add_axes((0.04, 0.115, 0.92, 0.175))
    bx.set_xlim(0.0, 100.0)
    bx.set_ylim(0.0, 10.0)
    bx.axis("off")
    x_ref = 62.0
    spans = [(30.0, 78.0), (44.0, 96.0)]
    names = ["reference level range", "the other level range"]
    heights = [7.2, 2.6]
    bx.text(
        x_ref,
        9.7,
        "reference sound level",
        ha="center",
        va="bottom",
        fontsize=9.5,
        color=COLOR_FG,
    )
    bx.plot(
        [x_ref, x_ref],
        [9.5, heights[-1] - 1.0],
        color=COLOR_MUTED,
        lw=1.0,
        ls=(0, (4, 4)),
    )
    for k in range(n_ranges):
        x0, x1 = spans[min(k, 1)]
        y = heights[min(k, 1)]
        bx.text(
            0.0,
            y,
            names[min(k, 1)],
            va="center",
            fontsize=10.5,
            fontweight="bold",
            color=COLOR_FG,
        )
        bx.add_patch(
            Rectangle(
                (x0, y - 0.55),
                x1 - x0,
                1.1,
                facecolor="none",
                edgecolor=COLOR_FG,
                lw=1.3,
            )
        )
        bx.plot(x0, y, "x", ms=9, mew=2.2, color=COLOR_SECONDARY, zorder=5)
        bx.plot(x0 + 5.0, y, "o", ms=7, color=COLOR_TERTIARY, zorder=5)
        bx.text(
            x0 + 5.0,
            y + 0.9,
            "§17.4",
            ha="center",
            va="bottom",
            fontsize=9.5,
            fontweight="bold",
            color=COLOR_TERTIARY,
        )
        bx.annotate(
            "",
            xy=(x0 + 5.0, y - 1.35),
            xytext=(x0, y - 1.35),
            arrowprops={"arrowstyle": "<->", "color": COLOR_MUTED, "lw": 1.1},
        )
        bx.text(
            x0 + 2.5,
            y - 1.7,
            f"{coarse:g} dB",
            ha="center",
            va="top",
            fontsize=9,
            color=COLOR_FG,
        )
        if k == 0:
            bx.plot(
                x_ref,
                y,
                "o",
                ms=7,
                mfc=bx.get_facecolor(),
                mec=COLOR_MUTED,
                mew=1.5,
                zorder=5,
            )
            bx.text(
                x_ref + 1.0,
                y + 0.9,
                "§17.2 sets it here",
                va="bottom",
                fontsize=9.5,
                color=COLOR_MUTED,
            )
        else:
            bx.plot(x_ref, y, "o", ms=7, color=COLOR_PRIMARY, zorder=5)
            bx.text(
                x_ref + 1.0,
                y + 0.9,
                "§17.3",
                va="bottom",
                fontsize=9.5,
                fontweight="bold",
                color=COLOR_PRIMARY,
            )

    handles = [
        Line2D([], [], ls="none", marker="x", ms=9, mew=2.2, color=COLOR_SECONDARY),
        Line2D([], [], ls="none", marker="o", ms=7, color=COLOR_TERTIARY),
        Line2D([], [], ls="none", marker="o", ms=7, color=COLOR_PRIMARY),
        Line2D(
            [], [], ls="none", marker="o", ms=7, mfc="none", mec=COLOR_MUTED, mew=1.5
        ),
    ]
    labels = [
        "the first indication of under-range on that level range",
        "§17.4: the input 5 dB above it, on each level range, the reference one first",
        "§17.3: the input held at the reference sound level, read on each other "
        "range that displays it",
        "on the reference range §17.3 has nothing to read: the anticipated level "
        "is the one §17.2 set (IEC 61672-1, 5.6.3)",
    ]
    fig.legend(
        handles,
        labels,
        loc="lower left",
        bbox_to_anchor=(0.03, 0.005),
        frameon=False,
        fontsize=9.5,
        handletextpad=0.6,
        labelspacing=0.55,
    )
    save_figure(output_dir, "slm_periodic_linearity.svg")
    plt.close()


def generate_conformance_rule_examples(output_dir: str) -> None:
    """The printed examples of the TC 29 rule, re-derived by verify_conformance.

    Left, the eight of IEC 60942:2017 Table E.1, whose deviations are absolute,
    so Figure E.1 draws its lower acceptance limit at 0 dB and its upper one at
    0.25 dB, and so does this panel; right, the ten of IEC 61672-1:2013 Table
    C.1 against +1.0 dB and -1.2 dB. Each marker is the verdict the rule
    returned, and it is the verdict the table prints.
    """
    print("Generating conformance_rule_examples...")
    from phonometry import metrology
    from phonometry._plot.metrology import _draw_conformance

    table_e1 = [
        (0.40, 0.12, 0.15),
        (0.35, 0.12, 0.15),
        (0.20, 0.13, 0.15),
        (0.00, 0.14, 0.15),
        (0.00, 0.17, 0.15),
        (0.25, 0.10, 0.15),
        (0.25, 0.15, 0.15),
        (0.40, 0.50, 0.20),
    ]
    table_c1 = [
        (1.7, 0.3),
        (1.1, 0.3),
        (1.0, 0.3),
        (0.0, 0.3),
        (0.0, 0.9),
        (-0.5, 0.3),
        (-1.2, 0.3),
        (-1.3, 0.3),
        (-2.0, 0.3),
        (-2.0, 0.7),
    ]
    e1 = tuple(
        metrology.verify_conformance(
            d, uncertainty=u, acceptance_limits=(0.0, 0.25), max_uncertainty=m
        )
        for d, u, m in table_e1
    )
    c1 = tuple(
        metrology.verify_conformance(
            d, uncertainty=u, acceptance_limits=(-1.2, 1.0), max_uncertainty=0.5
        )
        for d, u in table_c1
    )
    _fig, (ax_e, ax_c) = plt.subplots(
        1, 2, figsize=(13, 6.4), layout="constrained", width_ratios=(8, 10)
    )
    _draw_conformance(ax_e, e1, _LANG, {})
    _draw_conformance(ax_c, c1, _LANG, {})
    ax_e.set_title("IEC 60942:2017, Table E.1")
    ax_c.set_title("IEC 61672-1:2013, Table C.1")
    for ax in (ax_e, ax_c):
        ax.set_xlabel("Example number")
    # One legend is enough for two panels that draw the same six things.
    legend = ax_e.get_legend()
    if legend is not None:
        legend.remove()
    save_figure(output_dir, "conformance_rule_examples.svg")
    plt.close()


def generate_dbfs_versus_spl(output_dir: str) -> None:
    """The two reference frames of a band spectrum, and the peak overshoot."""
    print("Generating dbfs_versus_spl...")
    import warnings

    from phonometry import filters, metrology, signals

    fs = 48000
    tt = np.arange(fs) / fs
    # A calibrator take sitting 12 dB below full scale, as a gain set for a
    # louder measurement would leave it.
    cal = 0.25 * np.sqrt(2.0) * np.sin(2 * np.pi * 1000.0 * tt)
    rng = np.random.default_rng(3)
    # A machine-like record: pink background, a fan hump around 250 Hz and a
    # roll-off above 4 kHz, so the two frames have a shape to superimpose.
    noise = rng.standard_normal(fs)
    freqs = np.fft.rfftfreq(fs, 1.0 / fs)
    shape = np.zeros_like(freqs)
    shape[1:] = (
        (freqs[1:] / 1000.0) ** -0.5
        * (1.0 + 3.0 * np.exp(-((np.log2(freqs[1:] / 250.0)) ** 2) / 0.5))
        / np.sqrt(1.0 + (freqs[1:] / 4000.0) ** 4)
    )
    record = np.fft.irfft(np.fft.rfft(noise) * shape, n=fs)
    record *= 0.02 / np.sqrt(np.mean(record**2))

    limits = [22.0, 11300.0]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        factor = metrology.sensitivity(cal, fs=fs)
        filtered2 = filters.octave_filter(
            record,
            fs,
            fraction=3,
            limits=limits,
            calibration=filters.LevelCalibration(factor=factor),
        )
        spl, bands = filtered2.require_levels(), filtered2.frequencies
        dbfs = filters.octave_filter(
            record,
            fs,
            fraction=3,
            limits=limits,
            calibration=filters.LevelCalibration(dbfs=True),
        ).require_levels()
    offset = 20 * np.log10(factor / 2e-5)

    _fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(12.5, 5.4))

    # --- Left: one spectrum, two origins. ---
    ax_l.semilogx(
        bands,
        spl,
        color=COLOR_PRIMARY,
        marker="o",
        markersize=3.5,
        linewidth=1.8,
        label="dB SPL (factor from the calibrator)",
    )
    ax_l.semilogx(
        bands,
        dbfs + offset,
        color=COLOR_SECONDARY,
        linestyle="--",
        linewidth=1.8,
        label=f"dBFS + {offset:.2f} dB",
    )
    ax_l.set_xlabel("Frequency [Hz]")
    ax_l.set_ylabel("Third-octave band level [dB]")
    ax_l.set_title(f"Same shape, different origin: {offset:.2f} dB apart", pad=10)
    ax_l.grid(which="both", color=COLOR_GRID, linestyle="-", alpha=0.5)
    ax_l.set_axisbelow(True)
    format_frequency_axis(ax_l, 22.0, 11300.0, language=_LANG)
    # Lower left, not upper: the spectrum peaks near 250 Hz and an upper-left
    # box clips the peak, which is the one feature the panel exists to show.
    ax_l.legend(loc="lower left", fontsize=9)

    # --- Right: the band-filter onset overshoot the peak mode reads. ---
    drive = 0.5
    burst = signals.tone_burst(fs, 1000.0, 40, amplitude=drive, post_silence=0.03)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        filtered3 = filters.octave_filter(burst.signal, fs, fraction=1, sigbands=True)
        _levels, _bands, filtered = (
            filtered3.require_levels(),
            filtered3.frequencies,
            filtered3.require_bands(),
        )
    idx = int(np.argmin(np.abs(np.asarray(_bands, dtype=float) - 1000.0)))
    band = np.asarray(filtered[idx], dtype=float)
    overshoot = float(np.max(np.abs(band)))
    axis_ms = np.arange(band.size) / fs * 1000.0
    ax_r.plot(
        axis_ms, band, color=COLOR_MUTED, linewidth=0.8, label="1 kHz band signal"
    )
    ax_r.axhline(
        drive,
        color=COLOR_FG,
        linestyle=":",
        linewidth=1.2,
        label=f"drive amplitude {drive}",
    )
    ax_r.axhline(
        overshoot,
        color=COLOR_SECONDARY,
        linewidth=1.4,
        label=f"band peak, +{20 * np.log10(overshoot / drive):.2f} dB "
        "over the steady tone",
    )
    ax_r.set_xlim(0, 12.0)
    ax_r.set_xlabel("Time [ms] (onset of a 40-cycle burst)")
    ax_r.set_ylabel("Band signal [digital units]")
    ax_r.set_title("mode='peak' reads the filter's onset transient", pad=10)
    ax_r.grid(color=COLOR_GRID, linestyle="-", alpha=0.5)
    ax_r.set_axisbelow(True)
    ax_r.legend(loc="lower right", fontsize=9)

    plt.tight_layout()
    save_figure(output_dir, "dbfs_versus_spl.png")
    plt.close()


def generate_trend_test(output_dir: str) -> None:
    """Reverse arrangement trend test: B&P Example 4.4 vs a rising drift."""
    print("Generating trend_test...")
    from phonometry import metrology

    # B&P Example 4.4: twenty observations, A = 86, accepted (no trend).
    example = np.array(
        [
            5.2,
            6.2,
            3.7,
            6.4,
            3.9,
            4.0,
            3.9,
            5.3,
            4.0,
            4.6,
            5.9,
            6.5,
            4.3,
            5.7,
            3.1,
            5.6,
            5.2,
            3.9,
            6.2,
            5.0,
        ]
    )
    # The same fluctuations with a slow upward drift: fewer reverse
    # arrangements (A = 38, below the Table A.6 lower bound of 64), rejected.
    drifting = example + np.linspace(0.0, 4.0, example.size)
    res_flat = metrology.trend_test(example)
    res_drift = metrology.trend_test(drifting)

    _fig, ax = plt.subplots(figsize=(10, 6))
    index = np.arange(1, example.size + 1)
    ax.plot(
        index,
        res_flat.values,
        "o-",
        color=COLOR_PRIMARY,
        linewidth=1.2,
        markersize=5,
        label="B&P Example 4.4: $A$ = 86, accepted (no trend)",
    )
    ax.plot(
        index,
        res_drift.values,
        "s-",
        color=COLOR_SECONDARY,
        linewidth=1.2,
        markersize=5,
        label="Added rising drift: $A$ = 38, rejected (trend)",
    )
    ax.set_xticks(index[1::2])
    ax.set_xlabel("Sample index")
    ax.set_ylabel("Sequence value")
    ax.set_title("Nonparametric Trend Test by Reverse Arrangements (B&P 4.5.2)", pad=12)
    ax.grid(color=COLOR_GRID, linestyle="--", alpha=0.5)
    ax.set_axisbelow(True)
    ax.legend(loc="upper left", fontsize=9)
    ax.text(
        0.02,
        0.80,
        "20 observations; the count $A$ of pairs $i < j$ with "
        "$x_i > x_j$\n"
        "must fall in (64, 125] at the 5 % level (Table A.6). A rising\n"
        "trend depresses $A$ below the acceptance region",
        transform=ax.transAxes,
        va="top",
        ha="left",
        fontsize=8.5,
        color=COLOR_FG,
    )
    plt.tight_layout()
    save_figure(output_dir, "trend_test.svg")
    plt.close()


def generate_stationarity_test(output_dir: str) -> None:
    """Reverse arrangement stationarity test: steady noise vs a gain ramp."""
    print("Generating stationarity_test...")
    from phonometry import metrology

    fs = 8192.0
    n = 1 << 16
    steady = np.random.default_rng(42).standard_normal(n)
    # The B&P Example 10.3 scenario: the same noise with a slow +20 % gain
    # increase over the record.
    ramp = np.random.default_rng(42).standard_normal(n) * np.linspace(1.0, 1.2, n)
    res_steady = metrology.stationarity_test(steady, fs)
    res_ramp = metrology.stationarity_test(ramp, fs)

    _fig, ax = plt.subplots(figsize=(10, 6))
    index = np.arange(1, res_steady.n_segments + 1)
    ax.plot(
        index,
        res_steady.segment_values,
        "o-",
        color=COLOR_PRIMARY,
        linewidth=1.2,
        markersize=5,
        label="Steady noise: $A$ = 91, accepted (stationary)",
    )
    ax.plot(
        index,
        res_ramp.segment_values,
        "s-",
        color=COLOR_SECONDARY,
        linewidth=1.2,
        markersize=5,
        label="+20 % gain ramp: $A$ = 7, rejected (nonstationary)",
    )
    ax.set_xticks(index[1::2])
    ax.set_xlabel("Segment index")
    ax.set_ylabel("Segment mean square")
    ax.set_title("Stationarity Test by Reverse Arrangements (B&P 10.3.1.1)", pad=12)
    ax.grid(color=COLOR_GRID, linestyle="--", alpha=0.5)
    ax.set_axisbelow(True)
    ax.legend(loc="upper left", fontsize=9)
    ax.text(
        0.02,
        0.80,
        "20 segment mean squares; the count $A$ of pairs $i < j$ with\n"
        "$x_i > x_j$ must fall in (64, 125] at the 5 % level (Table A.6)",
        transform=ax.transAxes,
        va="top",
        ha="left",
        fontsize=8.5,
        color=COLOR_FG,
    )
    plt.tight_layout()
    save_figure(output_dir, "stationarity_test.svg")
    plt.close()


def _bandlimited_gaussian_figure_record(
    seed: int, fs: float, n: int, f1: float, f2: float
) -> np.ndarray:
    """Exactly bandlimited unit-variance Gaussian noise (FFT synthesis)."""
    rng = np.random.default_rng(seed)
    freqs = np.fft.rfftfreq(n, 1.0 / fs)
    spec = rng.standard_normal(freqs.size) + 1j * rng.standard_normal(freqs.size)
    spec[(freqs < f1) | (freqs > f2)] = 0.0
    x = np.fft.irfft(spec, n)
    return np.asarray(x / np.std(x))


def generate_rice_level_crossings(output_dir: str) -> None:
    """Measured level-crossing rates against the Rice curve."""
    print("Generating rice_level_crossings...")
    from phonometry import metrology

    fs = 20480.0
    x = _bandlimited_gaussian_figure_record(0, fs, 1 << 19, 800.0, 1200.0)
    res = metrology.level_crossing_rate(x, fs, levels=np.linspace(-3.5, 3.5, 29))

    _fig, ax = plt.subplots(figsize=(10, 6))
    order = np.argsort(res.levels)
    ax.plot(
        res.levels[order],
        res.rice_rates[order],
        color=COLOR_SECONDARY,
        linewidth=1.6,
        label=r"Rice: $N_0\,\exp(-a^2/2\sigma_x^2)$ (Eq. 5.196)",
    )
    ax.plot(
        res.levels,
        res.rates,
        "o",
        color=COLOR_PRIMARY,
        markersize=6,
        label="Measured crossing rate",
    )
    ax.set_yscale("log")
    ax.set_xlabel("Level $a$ [signal units]")
    ax.set_ylabel("Crossings per second [1/s]")
    ax.set_title("Level-Crossing Rates of Bandlimited Gaussian Noise (Rice)", pad=12)
    ax.grid(color=COLOR_GRID, linestyle="--", alpha=0.5)
    ax.set_axisbelow(True)
    ax.legend(loc="lower center", fontsize=9)
    ax.text(
        0.975,
        0.965,
        "800-1200 Hz Gaussian band: 2014 zero crossings/s, an\n"
        r"apparent frequency $N_0/2 \approx$ 1007 Hz"
        " (B&P Example 5.13)",
        transform=ax.transAxes,
        va="top",
        ha="right",
        fontsize=8.5,
        color=COLOR_FG,
    )
    plt.tight_layout()
    save_figure(output_dir, "rice_level_crossings.svg")
    plt.close()


def generate_rice_peak_distribution(output_dir: str) -> None:
    """Peak-height exceedance between the Gaussian and Rayleigh limits."""
    print("Generating rice_peak_distribution...")
    from phonometry import metrology
    from phonometry.metrology.data_qualification import _rice_peak_exceedance

    fs = 20480.0
    x = _bandlimited_gaussian_figure_record(3, fs, 1 << 19, 0.0, 2000.0)
    res = metrology.peak_statistics(x, fs)

    _fig, ax = plt.subplots(figsize=(10, 6))
    peaks = res.peak_values
    exceedance = 1.0 - np.arange(1, peaks.size + 1) / peaks.size
    z = np.linspace(-2.5, 4.5, 400)
    ax.plot(
        z,
        _rice_peak_exceedance(z, 1.0),
        color=COLOR_FG,
        linewidth=1.0,
        linestyle="--",
        alpha=0.6,
        label="Rayleigh limit ($r = 1$, narrowband)",
    )
    ax.plot(
        z,
        _rice_peak_exceedance(z, 0.0),
        color=COLOR_FG,
        linewidth=1.0,
        linestyle=":",
        alpha=0.6,
        label="Gaussian limit ($r = 0$, wideband)",
    )
    ax.plot(
        z,
        res.peak_exceedance(z),
        color=COLOR_SECONDARY,
        linewidth=1.7,
        label="Rice mixture at $r = 0.746$ (Eq. 5.223)",
    )
    ax.plot(
        peaks,
        exceedance,
        drawstyle="steps-post",
        color=COLOR_PRIMARY,
        linewidth=1.2,
        label="Empirical peak exceedance (0-2 kHz noise)",
    )
    ax.set_yscale("log")
    ax.set_xlim(-2.5, 4.5)
    ax.set_ylim(1e-5, 1.5)
    ax.set_xlabel(r"Standardized peak height $z = a/\sigma_x$")
    ax.set_ylabel(r"$\mathrm{Prob}[\mathrm{peak} > z]$")
    ax.set_title("Peak-Height Distribution and the Irregularity Factor (Rice)", pad=12)
    ax.grid(color=COLOR_GRID, linestyle="--", alpha=0.5)
    ax.set_axisbelow(True)
    ax.legend(loc="lower left", fontsize=9)
    ax.text(
        0.975,
        0.965,
        r"low-pass noise: $r = N_0/2M = \sqrt{5}/3$;"
        " negative maxima exist,\nso the peak law sits between"
        " Gaussian and Rayleigh (B&P 5.5.4)",
        transform=ax.transAxes,
        va="top",
        ha="right",
        fontsize=8.5,
        color=COLOR_FG,
        # The Spanish note runs a line wider and reaches back into the three
        # exceedance curves as they leave the top of the plot.
        zorder=6,
        bbox={
            "boxstyle": "round,pad=0.4",
            "facecolor": COLOR_PANEL,
            "edgecolor": COLOR_GRID,
        },
    )
    plt.tight_layout()
    save_figure(output_dir, "rice_peak_distribution.svg")
    plt.close()


def generate_uncertainty(output_dir: str) -> None:
    """GUM uncertainty budget and Monte Carlo distribution (Guide 98-3 + S1)."""
    print("Generating uncertainty_budget.png...")
    import phonometry as ph

    # A-weighted level: reading plus calibration, instrument and positional
    # corrections (all zero-mean); the model is their sum.
    quantities = [
        ph.metrology.Quantity(value=74.0, uncertainty=0.0, name="Reading"),
        ph.metrology.rectangular(0.0, 0.20, name="Calibration"),
        ph.metrology.rectangular(0.0, 0.30, name="Instrument"),
        ph.metrology.Quantity(
            value=0.0, uncertainty=0.35, dof=9, name="Position (Type A)"
        ),
    ]

    def model(a: float, b: float, c: float, d: float) -> float:
        return a + b + c + d

    result = ph.metrology.uncertainty_propagation(model, quantities)
    mc = ph.metrology.monte_carlo(
        model, quantities, n_trials=1_000_000, coverage=0.95, seed=1
    )
    expanded = result.expanded(0.95)
    k, big = expanded.coverage_factor, expanded.expanded_uncertainty

    _fig, (ax_b, ax_m) = plt.subplots(1, 2, figsize=(12.5, 5.4))

    # --- Left: uncertainty budget (contributions). ---
    contrib = result.contributions
    names = list(result.names)
    pos = np.arange(len(names))
    ax_b.barh(pos, contrib, color=COLOR_PRIMARY, zorder=2)
    ax_b.axvline(
        result.combined_uncertainty,
        color=COLOR_SECONDARY,
        ls="--",
        label=rf"$u_\mathrm{{c}}$ = {result.combined_uncertainty:.3f} dB",
    )
    ax_b.set_yticks(pos)
    ax_b.set_yticklabels(names)
    ax_b.invert_yaxis()
    ax_b.set_xlabel("Contribution to combined uncertainty [dB]")
    ax_b.set_title("GUM uncertainty budget", pad=10)
    ax_b.grid(which="major", axis="x", color=COLOR_GRID, linestyle="-", alpha=0.5)
    ax_b.set_axisbelow(True)
    ax_b.legend(loc="lower right")

    # --- Right: Monte Carlo output vs the GUM Gaussian. ---
    rng = np.random.default_rng(1)
    samples = (
        74.0
        + rng.uniform(-0.20, 0.20, 200000)
        + rng.uniform(-0.30, 0.30, 200000)
        + rng.normal(0.0, 0.35, 200000)
    )
    ax_m.hist(
        samples,
        bins=120,
        density=True,
        color=COLOR_PRIMARY,
        alpha=0.35,
        label="Monte Carlo (Suppl 1)",
    )
    grid = np.linspace(samples.min(), samples.max(), 400)
    gauss = np.exp(
        -0.5 * ((grid - result.value) / result.combined_uncertainty) ** 2
    ) / (result.combined_uncertainty * np.sqrt(2 * np.pi))
    ax_m.plot(grid, gauss, color=COLOR_SECONDARY, lw=2, label="GUM Gaussian")
    ax_m.axvspan(
        mc.interval[0],
        mc.interval[1],
        zorder=0,
        color=theme_fill(COLOR_PRIMARY, ax_m),
        label="95 % coverage interval",
    )
    ax_m.set_xlabel("A-weighted level [dB]")
    ax_m.set_ylabel("Probability density")
    ax_m.set_title(
        f"$Y$ = {result.value:.2f} dB,  $U$ = {big:.2f} dB ($k$ = {k:.2f})", pad=10
    )
    ax_m.grid(color=COLOR_GRID, linestyle="-", alpha=0.4)
    ax_m.set_axisbelow(True)
    ax_m.legend(loc="upper right")

    plt.tight_layout()
    save_figure(output_dir, "uncertainty_budget.png")
    plt.close()


def generate_stationarity_glide_blind_spot(output_dir: str) -> None:
    """The nonstationary record the full-band mean square cannot see."""
    print("Generating stationarity_glide_blind_spot...")
    from scipy import signal as scipy_signal

    from phonometry import metrology

    fs = 8192.0
    n = 1 << 16
    tt = np.arange(n) / fs
    # Constant-amplitude linear glide, 200 Hz to 2 kHz over the record.
    f0, f1 = 200.0, 2000.0
    glide = np.sin(2 * np.pi * (f0 * tt + (f1 - f0) / (2 * tt[-1]) * tt**2))
    lo, hi = 200.0, 400.0
    sos = scipy_signal.butter(
        6, [lo / (fs / 2), hi / (fs / 2)], btype="band", output="sos"
    )
    banded = scipy_signal.sosfiltfilt(sos, glide)

    full = metrology.stationarity_test(glide, fs)
    band = metrology.stationarity_test(banded, fs)

    _fig, axes = plt.subplots(3, 1, figsize=(10, 11))

    # (a) The instantaneous frequency of the glide, and the band the test
    # of panel (c) looks through. A line rather than a spectrogram: the
    # figures of this project stay vector.
    axes[0].plot(
        tt,
        f0 + (f1 - f0) * tt / tt[-1],
        color=COLOR_PRIMARY,
        linewidth=2.0,
        label="instantaneous frequency",
    )
    axes[0].axhspan(
        lo,
        hi,
        color=theme_fill(COLOR_SECONDARY, axes[0]),
        zorder=0,
        label=f"the {lo:.0f}-{hi:.0f} Hz band of panel (c)",
    )
    axes[0].set_xlim(0, tt[-1])
    axes[0].set_ylim(0, 2200)
    axes[0].set_xlabel("Time [s]")
    axes[0].set_ylabel("Frequency [Hz]")
    axes[0].grid(color=COLOR_GRID, linestyle="-", alpha=0.5)
    axes[0].set_axisbelow(True)
    axes[0].legend(loc="upper left", fontsize=9)
    axes[0].set_title(
        f"(a) The record: a {f0:.0f} Hz to {f1:.0f} Hz glide at constant amplitude",
        pad=8,
    )

    title_full = (
        f"(b) Full band: $A$ = {full.trend_statistic}, inside "
        f"{res_bounds(full)} (accepted and blind)"
    )
    title_band = (
        f"(c) Band-limited {lo:.0f}-{hi:.0f} Hz: $A$ = {band.trend_statistic}, "
        f"outside {res_bounds(band)} (rejected)"
    )
    for ax, res, color, title in (
        (axes[1], full, COLOR_PRIMARY, title_full),
        (axes[2], band, COLOR_SECONDARY, title_band),
    ):
        idx = np.arange(1, res.n_segments + 1)
        ax.plot(idx, res.segment_values, "o-", color=color, linewidth=1.6, markersize=5)
        ax.set_xlabel("Segment index")
        ax.set_ylabel("Segment mean square")
        # Both panels share one scale, so the flat sequence reads as flat
        # rather than as the fifth-decimal noise a zoomed axis would show.
        ax.set_ylim(-0.03, 0.58)
        low, high = float(np.min(res.segment_values)), float(np.max(res.segment_values))
        ax.text(
            0.98,
            0.08,
            f"segment values span {low:.4f} to {high:.4f}",
            transform=ax.transAxes,
            ha="right",
            fontsize=9,
            color=COLOR_MUTED,
        )
        ax.set_title(title, pad=8)
        ax.grid(color=COLOR_GRID, linestyle="-", alpha=0.5)
        ax.set_axisbelow(True)

    plt.tight_layout()
    save_figure(output_dir, "stationarity_glide_blind_spot.png")
    plt.close()


def res_bounds(res: object) -> str:
    """The half-open acceptance region of a qualification result, as text."""
    lo, hi = res.bounds  # type: ignore[attr-defined]
    return f"({lo}, {hi}]"


def generate_rice_nongaussian_screen(output_dir: str) -> None:
    """Crossing rates off the Rice curve, and what an out-of-band floor does."""
    print("Generating rice_nongaussian_screen...")
    from scipy import signal as scipy_signal

    from phonometry import metrology

    fs = 20480.0
    n = 1 << 19
    gauss = _bandlimited_gaussian_figure_record(0, fs, n, 800.0, 1200.0)
    clipped = np.clip(gauss, -2.5, 2.5)
    rng = np.random.default_rng(11)
    impulsive = gauss.copy()
    impulsive[rng.choice(n, 400, replace=False)] += 6.0 * rng.choice([-1.0, 1.0], 400)

    _fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(12.5, 5.6))

    levels = np.linspace(-4.0, 4.0, 33)
    for record, color, marker, size, label in (
        (gauss, COLOR_PRIMARY, "o", 6, "Gaussian reference"),
        (clipped, COLOR_SECONDARY, "s", 4, r"hard-clipped at $2.5\,\sigma$"),
        (impulsive, COLOR_TERTIARY, "^", 4, r"Gaussian + sparse $6\,\sigma$ spikes"),
    ):
        res = metrology.level_crossing_rate(record, fs, levels=levels * np.std(record))
        ax_l.plot(
            res.levels / np.std(record),
            res.rice_rates,
            color=color,
            linestyle="--",
            linewidth=1.2,
            alpha=0.8,
        )
        ax_l.plot(
            res.levels / np.std(record),
            res.rates,
            marker,
            color=color,
            markersize=size,
            linestyle="none",
            label=label,
        )
    # The guides stop above the caption row: full height they ran straight
    # through both sentences, and the dots merged with the glyphs (they share
    # the red of the clipped record). Above the row they still cross every
    # decade the rates occupy, which is all they are there to mark.
    for edge in (-2.5, 2.5):
        ax_l.axvline(
            edge,
            ymin=0.18,
            color=COLOR_SECONDARY,
            linestyle=":",
            linewidth=1.1,
            alpha=0.8,
        )
    # Two rows, not one: side by side at the same height the Spanish pair
    # overlapped mid-panel (the committed asset shows them run together).
    ax_l.text(
        -3.6,
        0.62,
        "spikes lift both tails above the curve",
        fontsize=9,
        color=COLOR_TERTIARY,
        ha="left",
    )
    ax_l.text(
        4.0,
        0.2,
        r"clipping: no crossings past $2.5\,\sigma$",
        fontsize=9,
        color=COLOR_SECONDARY,
        ha="right",
    )
    ax_l.set_yscale("log")
    # A decade of headroom above the highest rate: the three-entry legend is
    # wider in Spanish than in English, and at the old top it sat on the Rice
    # curve and hid the marker groups underneath it.
    ax_l.set_ylim(1e-1, 1e5)
    ax_l.set_xlabel(r"Crossing level $a/\sigma$")
    ax_l.set_ylabel("Crossings per second [1/s]")
    ax_l.set_title("Measured rates against each record's own Rice curve", pad=10)
    ax_l.grid(color=COLOR_GRID, linestyle="-", alpha=0.5)
    ax_l.set_axisbelow(True)
    # Opaque: the guide at $-2.5\,\sigma$ passes behind the legend on its way
    # to the top, and through a translucent frame it printed a dotted trace
    # across the entries.
    ax_l.legend(loc="upper left", fontsize=9, framealpha=1.0)

    # Right: what an out-of-band noise floor does to the irregularity factor.
    fs2 = 51200.0
    n2 = 1 << 20
    rng2 = np.random.default_rng(3)
    freqs = np.fft.rfftfreq(n2, 1.0 / fs2)
    spec = rng2.standard_normal(freqs.size) + 1j * rng2.standard_normal(freqs.size)
    floor = np.where(freqs <= 2000.0, 1.0, 10 ** (-50.0 / 20.0))
    wide = np.fft.irfft(spec * floor, n2)
    cutoffs = np.array(
        [2500.0, 4000.0, 6000.0, 8000.0, 10000.0, 13000.0, 16000.0, 19000.0, 22000.0]
    )
    factors = []
    for cut in cutoffs:
        sos = scipy_signal.butter(8, cut / (fs2 / 2), btype="low", output="sos")
        factors.append(
            metrology.peak_statistics(
                scipy_signal.sosfiltfilt(sos, wide), fs2
            ).irregularity_factor
        )
    ideal = float(np.sqrt(5) / 3)
    ax_r.plot(cutoffs / 1000.0, factors, "o-", color=COLOR_PRIMARY, linewidth=2)
    ax_r.axhline(
        ideal,
        color=COLOR_FG,
        linestyle="--",
        linewidth=1.2,
        label=f"ideal low-pass, $\\sqrt{{5}}/3$ = {ideal:.3f}",
    )
    ax_r.axvline(
        2.0,
        color=COLOR_SECONDARY,
        linestyle=":",
        linewidth=1.4,
        label="the physical band ends at 2 kHz",
    )
    ax_r.set_xlabel("Analysis upper cut-off [kHz]")
    ax_r.set_ylabel("Irregularity factor $r$")
    ax_r.set_title("A floor 50 dB down, and $m_4$ weighting by $f^4$", pad=10)
    ax_r.grid(color=COLOR_GRID, linestyle="-", alpha=0.5)
    ax_r.set_axisbelow(True)
    ax_r.legend(loc="lower left", fontsize=9)

    plt.tight_layout()
    save_figure(output_dir, "rice_nongaussian_screen.png")
    plt.close()


def generate_uncertainty_gum_vs_mc(output_dir: str) -> None:
    """The three regimes in which the GUM interval and Monte Carlo diverge."""
    print("Generating uncertainty_gum_vs_mc...")
    import phonometry as ph

    # The three panels differ in arity and in whether they cap the y axis,
    # so say so: inferring this from the first entry rejects the others.
    panels: list[tuple[str, Callable[..., Any], list[Any], str, float | None]] = []

    # A. One dominant rectangular input: the output is nearly rectangular and
    # the Gaussian interval overcovers it.
    q_a = [
        ph.metrology.rectangular(0.0, 1.0, name="Dominant rectangular"),
        ph.metrology.Quantity(value=0.0, uncertainty=0.1, name="Small Gaussian"),
    ]
    panels.append(
        (
            "A dominant rectangular input",
            lambda a, b: a + b,
            q_a,
            "Correction [dB]",
            None,
        )
    )

    # B. Non-linear model: the energy sum of two levels with wide inputs.
    q_b = [
        ph.metrology.Quantity(value=70.0, uncertainty=3.0, name="L1"),
        ph.metrology.Quantity(value=70.0, uncertainty=3.0, name="L2"),
    ]
    panels.append(
        (
            "A non-linear model (energy sum)",
            lambda l1, l2: 10 * np.log10(10 ** (l1 / 10) + 10 ** (l2 / 10)),
            q_b,
            "Combined level [dB]",
            None,
        )
    )

    # C. An output against a physical bound.
    q_c = [ph.metrology.Quantity(value=0.95, uncertainty=0.06, name="alpha")]
    # The clamp piles a finite probability mass exactly on the bound, so the
    # histogram spike there is cut off to keep the rest of the shape readable.
    panels.append(
        (
            "An output against a physical bound",
            lambda a: np.minimum(a, 1.0),
            q_c,
            "Absorption coefficient",
            9.0,
        )
    )

    _fig, axes = plt.subplots(3, 1, figsize=(10, 11))
    for ax, (title, model, quantities, xlabel, ymax) in zip(axes, panels, strict=True):
        gum = ph.metrology.uncertainty_propagation(model, quantities)
        mc = ph.metrology.monte_carlo(
            model,
            quantities,
            n_trials=400_000,
            coverage=0.95,
            seed=1,
            keep_samples=True,
        )
        expanded = gum.expanded(0.95)
        _k, big = expanded.coverage_factor, expanded.expanded_uncertainty
        # Asked for with `keep_samples=True` above. The type is optional
        # because callers that only want the interval do not pay for them.
        samples = np.asarray(mc.samples if mc.samples is not None else [])
        ax.hist(
            samples,
            bins=160,
            density=True,
            color=COLOR_PRIMARY,
            alpha=0.35,
            label="Monte Carlo (Supplement 1)",
        )
        span = np.linspace(float(np.min(samples)), float(np.max(samples)), 500)
        u_c = gum.combined_uncertainty
        ax.plot(
            span,
            np.exp(-0.5 * ((span - gum.value) / u_c) ** 2) / (u_c * np.sqrt(2 * np.pi)),
            color=COLOR_SECONDARY,
            lw=2,
            label="GUM Gaussian",
        )
        ax.axvspan(
            mc.interval[0],
            mc.interval[1],
            zorder=0,
            color=theme_fill(COLOR_PRIMARY, ax),
            label=f"MC 95 % interval [{_fmt_minus(mc.interval[0], '.2f')}, "
            f"{_fmt_minus(mc.interval[1], '.2f')}]",
        )
        for edge in (gum.value - big, gum.value + big):
            ax.axvline(edge, color=COLOR_SECONDARY, ls="--", lw=1.4)
        ax.axvline(
            gum.value - big,
            color=COLOR_SECONDARY,
            ls="--",
            lw=1.4,
            label=rf"GUM $Y \pm U$  [{_fmt_minus(gum.value - big, '.2f')}, "
            f"{_fmt_minus(gum.value + big, '.2f')}]",
        )
        if ymax is not None:
            ax.set_ylim(0, ymax)
            ax.annotate(
                "all the mass beyond the bound\npiles up on it",
                xy=(1.0, ymax * 0.92),
                xytext=(0.87, ymax * 0.62),
                fontsize=9,
                color=COLOR_FG,
                # It sits on the shoulder of the GUM Gaussian, which runs
                # through both of its lines in the longer Spanish setting.
                zorder=6,
                bbox={
                    "boxstyle": "round,pad=0.3",
                    "facecolor": COLOR_PANEL,
                    "edgecolor": COLOR_GRID,
                },
                arrowprops={"arrowstyle": "->", "color": COLOR_FG, "lw": 1.1},
            )
        ax.set_title(title, pad=8)
        ax.set_xlabel(xlabel)
        ax.set_ylabel("Probability density")
        ax.grid(color=COLOR_GRID, linestyle="-", alpha=0.4)
        ax.set_axisbelow(True)
        ax.legend(loc="upper left", fontsize=8.5)

    plt.tight_layout()
    save_figure(output_dir, "uncertainty_gum_vs_mc.png")
    plt.close()


def generate_uncertainty_correlation(output_dir: str) -> None:
    """What ignoring correlation costs a two-term budget."""
    print("Generating uncertainty_correlation...")
    import phonometry as ph

    u_i = 0.3
    pair = [
        ph.metrology.Quantity(value=0.0, uncertainty=u_i, name="Term 1"),
        ph.metrology.Quantity(value=0.0, uncertainty=u_i, name="Term 2"),
    ]
    rho = np.linspace(-1.0, 1.0, 81)
    same, opposite = [], []
    for r in rho:
        corr = [[1.0, float(r)], [float(r), 1.0]]
        same.append(
            ph.metrology.uncertainty_propagation(
                lambda a, b: a + b, pair, correlation=corr
            ).combined_uncertainty
        )
        opposite.append(
            ph.metrology.uncertainty_propagation(
                lambda a, b: a - b, pair, correlation=corr
            ).combined_uncertainty
        )
    quad = float(np.hypot(u_i, u_i))

    _fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(12.5, 5.4))
    ax_l.plot(
        rho, same, color=COLOR_PRIMARY, lw=2.0, label="sensitivities of the same sign"
    )
    ax_l.plot(
        rho,
        opposite,
        color=COLOR_SECONDARY,
        lw=2.0,
        ls="--",
        label="sensitivities of opposite sign",
    )
    ax_l.axhline(
        quad,
        color=COLOR_FG,
        ls=":",
        lw=1.3,
        label=rf"quadrature value {quad:.3f} dB (assumes $\rho = 0$)",
    )
    ax_l.set_xlabel(r"Correlation coefficient $\rho$ between the two terms")
    ax_l.set_ylabel("Combined standard uncertainty [dB]")
    ax_l.set_title("Two terms of 0.3 dB each", pad=10)
    ax_l.grid(color=COLOR_GRID, linestyle="-", alpha=0.5)
    ax_l.set_axisbelow(True)
    ax_l.legend(loc="upper left", fontsize=9)

    linear = 2 * u_i
    bars = ax_r.bar(
        ["assumed\nindependent", "traceable to the\nsame calibrator"],
        [quad, linear],
        color=[COLOR_PRIMARY, COLOR_SECONDARY],
        width=0.55,
        zorder=2,
    )
    for rect, val in zip(bars, (quad, linear), strict=True):
        ax_r.text(
            rect.get_x() + rect.get_width() / 2,
            val + 0.012,
            f"{val:.3f} dB",
            ha="center",
            fontweight="bold",
        )
    ax_r.annotate(
        f"+{100 * (linear / quad - 1):.0f} % understated",
        xy=(1, linear),
        xytext=(0.28, linear * 0.72),
        fontsize=10,
        color=COLOR_SECONDARY,
        arrowprops={"arrowstyle": "->", "color": COLOR_SECONDARY, "lw": 1.2},
    )
    ax_r.set_ylim(0, linear * 1.22)
    ax_r.set_ylabel("Combined standard uncertainty [dB]")
    ax_r.set_title("The same budget, read two ways", pad=10)
    ax_r.grid(axis="y", color=COLOR_GRID, linestyle="-", alpha=0.5)
    ax_r.set_axisbelow(True)

    plt.tight_layout()
    save_figure(output_dir, "uncertainty_correlation.png")
    plt.close()


def generate_runs_test(output_dir: str) -> None:
    """Runs test about the median: accepted noise vs rejected alternation."""
    print("Generating runs_test...")
    from phonometry import metrology

    rng = np.random.default_rng(3)
    sequences = [rng.standard_normal(40), np.tile([1.0, -1.0], 10)]

    fig, axes = plt.subplots(1, 2, figsize=(12.5, 5.4))
    for ax, seq in zip(axes, sequences, strict=True):
        res = metrology.trend_test(seq, method="runs")
        idx = np.arange(1, seq.size + 1)
        median = float(np.median(seq))
        above = seq > median
        ax.plot(idx, seq, color="#7f7f7f", linewidth=0.7, alpha=0.7, zorder=1)
        ax.scatter(
            idx[above],
            seq[above],
            color=COLOR_PRIMARY,
            s=28,
            zorder=3,
            label="Above the median",
        )
        ax.scatter(
            idx[~above],
            seq[~above],
            color=COLOR_SECONDARY,
            s=28,
            zorder=3,
            label="Below the median",
        )
        ax.axhline(
            median,
            color=COLOR_FG,
            linestyle="--",
            linewidth=1.1,
            alpha=0.7,
            label="Sequence median",
        )
        verdict = "trend-free" if res.trend_free else "rejected"
        ax.set_title(
            f"$r$ = {res.statistic} runs, accept "
            f"({res.bounds[0]}, {res.bounds[1]}]: {verdict}",
            pad=10,
        )
        ax.set_xlabel("Sample index")
        ax.set_ylabel("Sequence value")
        ax.grid(color=COLOR_GRID, linestyle="--", alpha=0.5)
        ax.set_axisbelow(True)
    # One legend for the two panels, over the figure rather than inside an
    # axes. The right panel alternates between the two extremes at every
    # sample, so it has no empty corner at all: a box anywhere inside it sits
    # on a point, and the one that used to sit in the bottom left covered two.
    handles, labels = axes[0].get_legend_handles_labels()
    plt.suptitle("Runs Test About the Median (Wald & Wolfowitz)")
    # Room for the legend under the two x labels, which is the one strip of
    # the figure neither panel draws in.
    plt.tight_layout(rect=(0.0, 0.07, 1.0, 1.0))
    fig.legend(
        handles,
        labels,
        loc="lower center",
        bbox_to_anchor=(0.5, 0.005),
        ncol=len(labels),
        fontsize=8.5,
        frameon=False,
    )
    save_figure(output_dir, "runs_test.svg")
    plt.close()


# ---------------------------------------------------------------------------
# IEC 61183: the random-incidence and diffuse-field sensitivity of a meter
# ---------------------------------------------------------------------------
#
# The three figures of the guide signals/metrology/random-incidence, built with
# the code the guide prints, step for step, so that its "Show the code for
# these figures" block draws them exactly: the synthetic meter at 8 kHz, then
# the same meter at every preferred frequency of Table B.1, then the
# diffuse-field comparison of that meter with a pressure-calibrated LS2aP.

#: The rear floor of the synthetic meter: the squared pressure it picks up
#: from straight behind, 17 dB down (the guide's ``floor``).
_METER_REAR_FLOOR = 0.02

#: How much narrower the X-Z plane of that meter is than its X-Y plane,
#: where the case below the microphone shadows it (the guide's ``1.25``).
_METER_CASE_SHADOW = 1.25

#: The exponents of the guide's 8 kHz example: 0.785 in the X-Y plane, which
#: gives the 2.45 dB Table B.1 prints at 8 kHz, and 1.25 times it, 0.98, in
#: the X-Z plane.
_METER_8K_EXPONENTS = (0.785, 0.98)

#: Where the free-field sensitivity level of the synthetic meter rolls off,
#: as a second-order low-pass, -10 lg[1 + (f/f_c)^4]: flat to 0.05 dB up to
#: 8 kHz, 0.7 dB down at 16 kHz and 1.5 dB at 20 kHz.
_METER_ROLL_OFF_HZ = 25000.0

#: The diffuse field both instruments are placed in, in dB.
_DIFFUSE_FIELD_DB = 80.0


def _pattern_db(phi_deg: np.ndarray, n: float) -> np.ndarray:
    r"""L(phi) - L_rd of the synthetic meter, the guide's ``pattern_db``.

    The squared pressure falls off as :math:`(1 - b)[(1 + \cos\phi)/2]^n + b`,
    whose directivity index over the sphere is :math:`-10\lg[(1 - b)/(n + 1)
    + b]`.
    """
    b = _METER_REAR_FLOOR
    lobe = ((1.0 + np.cos(np.radians(phi_deg))) / 2.0) ** n
    levels: np.ndarray = 10.0 * np.log10((1.0 - b) * lobe + b)
    return levels


def _meter(frequency_hz: float) -> "DirectivityFactor":
    """The synthetic meter at one band, 10° steps in the two planes of Annex A.

    The guide's ``meter``: the X-Y exponent is the one whose directivity index
    is what Table B.1 prints for an LS2aP/LS2F microphone at the band, and the
    case narrows the X-Z plane.
    """
    from phonometry import metrology

    b = _METER_REAR_FLOOR
    target = metrology.IEC61183_TABLE_B1[frequency_hz].directivity_index
    n = (1.0 - b) / (10.0 ** (-target / 10.0) - b) - 1.0
    phi = np.arange(0, 360, 10)
    return metrology.directivity_factor(
        94.0
        + np.vstack((_pattern_db(phi, n), _pattern_db(phi, _METER_CASE_SHADOW * n)))
    )


def _meter_sensitivity() -> "RandomIncidenceSensitivity":
    """The guide's ``r``: G_F and 10 lg gamma of the meter at every band."""
    from phonometry import metrology

    bands = sorted(metrology.IEC61183_TABLE_B1)
    index = [_meter(f).directivity_index for f in bands]
    g_f = -10.0 * np.log10(1.0 + (np.array(bands) / _METER_ROLL_OFF_HZ) ** 4)
    return metrology.random_incidence_sensitivity(
        frequencies=bands, free_field_level=g_f, directivity_index=index
    )


def generate_random_incidence_directivity(output_dir: str) -> None:
    """IEC 61183: the response of a meter in two planes and the weights."""
    print("Generating random_incidence_directivity...")
    from phonometry import metrology

    phi = np.arange(0, 360, 10)
    h_exponent, v_exponent = _METER_8K_EXPONENTS
    levels = 94.0 + np.vstack(
        (_pattern_db(phi, h_exponent), _pattern_db(phi, v_exponent))
    )
    result = metrology.directivity_factor(levels)
    fig = plt.figure(figsize=(13.5, 6.0))
    # matplotlib types a projected subplot as Axes; this one is polar.
    polar = cast("PolarAxes", fig.add_subplot(1, 2, 1, projection="polar"))
    result.plot(polar, language=_LANG)
    result.plot(fig.add_subplot(1, 2, 2), view="weights", language=_LANG)
    fig.tight_layout()
    save_figure(output_dir, "random_incidence_directivity.svg")
    plt.close()


def generate_random_incidence_correction(output_dir: str) -> None:
    """IEC 61183: G_F and G_RI of the meter, and the correction between them."""
    print("Generating random_incidence_correction...")
    result = _meter_sensitivity()
    fig, (ax_levels, ax_correction) = plt.subplots(1, 2, figsize=(13.5, 5.4))
    result.plot(ax_levels, language=_LANG)
    result.plot(ax_correction, view="correction", language=_LANG)
    fig.tight_layout()
    save_figure(output_dir, "random_incidence_correction.svg")
    plt.close()


def generate_diffuse_field_sensitivity(output_dir: str) -> None:
    """IEC 61183 Formula (11): the meter against a pressure-calibrated LS2aP."""
    print("Generating diffuse_field_sensitivity...")
    from phonometry import metrology

    meter = _meter_sensitivity()
    bands = sorted(metrology.IEC61183_TABLE_B1)
    delta_dp = np.array(
        [metrology.IEC61183_TABLE_B1[f].diffuse_pressure_difference_db for f in bands]
    )
    # What the two instruments indicate in the same diffuse field: each reads
    # the field plus its own diffuse-field sensitivity level, the meter's being
    # its random-incidence level (1.2) and the reference's its pressure level
    # of 0 dB plus Delta_DP.
    result = metrology.diffuse_field_sensitivity(
        frequencies=bands,
        indicated_level=_DIFFUSE_FIELD_DB + np.asarray(meter.random_incidence_level),
        reference_indicated_level=_DIFFUSE_FIELD_DB + delta_dp,
        reference_pressure_level=0.0,
    )
    fig, ax = plt.subplots(figsize=(10, 6))
    result.plot(ax, language=_LANG)
    fig.tight_layout()
    save_figure(output_dir, "diffuse_field_sensitivity.svg")
    plt.close()


# ---------------------------------------------------------------------------
# IEC 62585: the corrections that bring a meter to its free-field response
# ---------------------------------------------------------------------------
#
# The four figures of the guide signals/metrology/free-field-corrections, built
# with the code the guide prints, step for step, so that its "Show the code for
# these figures" block draws them exactly: the adjustment value of Annex A for
# a synthetic class 1 meter, its corrections on a multi-frequency calibrator
# (Annex D) and on an electrostatic actuator (Annex F), the budgets of Tables
# I.2 and I.3, and the verdict of clause 12 on the calibrator's corrections.

#: Annex I, Table I.2 (printed folio 38): the value of each component at
#: 1 kHz, which the guide writes out as ``table_i2``.
_TABLE_I2_DB: dict[TableI1Descriptor, float] = {
    "a1": 0.005,
    "a2": 0.005,
    "a3": 0.005,
    "a4": 0.005,
    "a5": 0.05,
    "a6": 0.0,
    "a7": 0.06,
    "a8": 0.025,
    "a9": 0.025,
    "a10": 0.029,
    "a11": 0.013,
    "a12": 0.013,
    "a13": 0.0,
    "a14": 0.005,
    "a15": 0.03,
}

#: Table I.3 (printed folio 39): the four components that change at 8 kHz.
_TABLE_I3_CHANGES_DB: dict[TableI1Descriptor, float] = {
    "a7": 0.17,
    "a11": 0.104,
    "a12": 0.104,
    "a15": 0.06,
}

#: The guide's per-octave budget, 63 Hz to 16 kHz: the expanded uncertainty
#: of C_FF,RM (a7), the field and mountings (a11 and a12) and the
#: repeatability (a15), the rest as Table I.2.
_OCTAVE_A7_DB = (0.06, 0.06, 0.06, 0.06, 0.06, 0.08, 0.10, 0.17, 0.30)
_OCTAVE_A11_DB = (0.013, 0.013, 0.013, 0.013, 0.013, 0.03, 0.06, 0.104, 0.18)
_OCTAVE_A15_DB = (0.03, 0.03, 0.03, 0.03, 0.03, 0.04, 0.05, 0.06, 0.09)


def _meter_octaves() -> dict[str, Any]:
    """The guide's synthetic meter at the nine exact octaves.

    ``c_ff_rm`` is an illustrative free-field correction of the LS2P
    reference, ``free`` and ``pressure`` the meter's response in a free field
    and on the calibrator, and ``spread`` what three microphones of the model
    add to them.
    """
    from phonometry import metrology

    f = metrology.exact_frequencies(63, 16000, fraction=1)
    x = f / 1000
    return {
        "f": f,
        "x": x,
        "c_ff_rm": 0.05 * x**1.3,
        "free": 0.1 * np.sin(np.log(x)) - 0.05 * x**1.2,
        "pressure": -0.1 * x**1.5,
        "spread": np.array([[0.0], [0.02], [-0.03]]) * x**0.8,
    }


def _calibrator_correction() -> "FreeFieldCorrection":
    """The guide's ``c``: Formula (D.7) on the three microphones."""
    from phonometry import metrology

    m = _meter_octaves()
    return metrology.sound_calibrator_correction(
        frequencies=m["f"],
        slm_free_field_level=94.0 + m["free"] + m["spread"],
        reference_free_field_level=94.0 + m["c_ff_rm"],
        slm_calibrator_level=94.0 + m["pressure"] + m["spread"] / 2,
        reference_calibrator_level=94.0,
        reference_free_field_correction=m["c_ff_rm"],
    )


def generate_free_field_adjustment(output_dir: str) -> None:
    """IEC 62585 Annex A: the adjustment value at the calibration check frequency."""
    print("Generating free_field_adjustment...")
    from phonometry import filters, metrology

    f3 = metrology.exact_frequencies(63, 16000, fraction=3)
    limits = filters.weighting_class_limits(1)
    nominal, lower, upper = limits.frequencies, limits.lower, limits.upper
    band = (nominal >= 63) & (nominal <= 16000)
    tolerance = np.minimum(upper, -lower)[band]
    x = f3 / 1000
    response = 0.4 + 0.12 * np.cos(3 * np.log(x)) - 0.3 * (x / 8) ** 2
    result = metrology.adjustment_value(
        frequencies=f3,
        free_field_indicated_level=94.0 + response,
        calibrator_indicated_level_before=94.35,
        calibrator_level=94.0,
        tolerance_db=tolerance,
    )
    fig, ax = plt.subplots(figsize=(10, 6))
    result.plot(ax, language=_LANG)
    fig.tight_layout()
    save_figure(output_dir, "free_field_adjustment.svg")
    plt.close()


def generate_free_field_correction(output_dir: str) -> None:
    """IEC 62585 Formulas (D.7) and (F.13): a calibrator and an actuator."""
    print("Generating free_field_correction...")
    from phonometry import metrology

    m = _meter_octaves()
    calibrator = _calibrator_correction()
    actuator = metrology.electrostatic_actuator_correction(
        frequencies=m["f"],
        slm_free_field_level=94.0 + m["free"] + m["spread"],
        reference_free_field_level=94.0 - 26.0 + m["c_ff_rm"],
        slm_actuator_level=94.0 - 0.08 * m["x"] ** 1.7 + m["spread"] / 2,
        reference_sensitivity_level=-26.0 + m["c_ff_rm"],
    )
    fig, (ax_calibrator, ax_actuator) = plt.subplots(1, 2, figsize=(13.5, 5.6))
    calibrator.plot(ax_calibrator, language=_LANG)
    actuator.plot(ax_actuator, language=_LANG)
    fig.tight_layout()
    save_figure(output_dir, "free_field_correction.svg")
    plt.close()


def generate_free_field_uncertainty(output_dir: str) -> None:
    """IEC 62585 Tables I.2 and I.3: the budgets at 1 kHz and 8 kHz."""
    print("Generating free_field_uncertainty...")
    from phonometry import metrology

    at_1k = metrology.correction_uncertainty_budget(
        _TABLE_I2_DB, repeatability_dof=2, frequency_hz=1000
    )
    at_8k = metrology.correction_uncertainty_budget(
        {**_TABLE_I2_DB, **_TABLE_I3_CHANGES_DB}, repeatability_dof=2, frequency_hz=8000
    )
    fig, (ax_1k, ax_8k) = plt.subplots(1, 2, figsize=(13.5, 6.4))
    at_1k.plot(ax_1k, language=_LANG)
    at_8k.plot(ax_8k, language=_LANG)
    fig.tight_layout()
    save_figure(output_dir, "free_field_uncertainty.svg")
    plt.close()


def generate_free_field_verification(output_dir: str) -> None:
    """IEC 62585 clause 12: the calibrator's corrections against the maxima."""
    print("Generating free_field_verification...")
    from phonometry import metrology

    correction = _calibrator_correction()
    budgets = [
        metrology.correction_uncertainty_budget(
            {**_TABLE_I2_DB, "a7": a7, "a11": a11, "a12": a11, "a15": a15},
            repeatability_dof=2,
            frequency_hz=frequency,
            correction=value,
        )
        for frequency, a7, a11, a15, value in zip(
            correction.frequencies,
            _OCTAVE_A7_DB,
            _OCTAVE_A11_DB,
            _OCTAVE_A15_DB,
            correction.correction,
            strict=True,
        )
    ]
    verdict = metrology.verify_correction_uncertainty(
        frequencies=correction.frequencies,
        expanded_uncertainty_db=[b.expanded_uncertainty_db for b in budgets],
        clause=correction.clause,
        correction=correction.correction,
        coverage_factor=[b.coverage_factor for b in budgets],
        correction_range_db=correction.range_db,
    )
    fig, ax = plt.subplots(figsize=(10, 6))
    verdict.plot(ax, language=_LANG)
    fig.tight_layout()
    save_figure(output_dir, "free_field_verification.svg")
    plt.close()


#: IEC 61094-5 Table D.1, the eight standard uncertainties at 2 kHz, dB.
_TABLE_D1_DB: "dict[PressureComparisonComponent, float]" = {
    "reference": 0.025,
    "capacitance": 0.006,
    "non_linearity": 0.017,
    "impedance": 0.003,
    "polarizing_voltage": 0.005,
    "repeatability": 0.025,
    "drift": 0.017,
    "rounding": 0.003,
}


def _coupler_readings() -> dict[str, Any]:
    """The guide's coupler: the frequencies, the two microphones' levels, the
    gains of the channels, the asymmetry of the field, the readings before and
    after the interchange, and the expanded uncertainty of each frequency.
    """
    from phonometry import metrology

    f = metrology.exact_frequencies(250, 20000, fraction=3)
    x = f / 1000
    l_ref = -38.0 + 0.04 * np.log10(x) - 0.25 * (x / 20) ** 2
    l_true = -38.6 + 0.08 * np.log10(x) + 0.2 * (x / 12) ** 2 - 0.5 * (x / 20) ** 4
    gain_1, gain_2 = 0.35, -0.20
    field_a = 0.03 * np.sqrt(x)
    rng = np.random.default_rng(61094)
    noise = rng.normal(0.0, 0.004, (2, 3, f.size))
    budgets = [
        metrology.comparison_uncertainty_budget(
            {**_TABLE_D1_DB, "impedance": 0.003 + 0.09 * (fx / 20000) ** 2},
            frequency_hz=fx,
        )
        for fx in f
    ]
    return {
        "f": f,
        "l_ref": l_ref,
        "l_true": l_true,
        "gain_1": gain_1,
        "gain_2": gain_2,
        "field_a": field_a,
        "l_c12": (l_ref + gain_1) - (l_true + gain_2) + field_a + noise[0],
        "l_c21": (l_true + gain_1) - (l_ref + gain_2) + field_a + noise[1],
        "u": [b.expanded_uncertainty_db for b in budgets],
    }


def _pressure_comparison() -> "ComparisonCalibration":
    """The guide's ``c``: a WS2P against an LS2P, interchanged in a coupler."""
    from phonometry import metrology

    readings = _coupler_readings()
    f = readings["f"]
    env = metrology.environmental_sensitivity_correction(
        f,
        static_pressure_kpa=99.2,
        temperature_c=21.5,
        relative_humidity_percent=45.0,
        static_pressure_coefficient_db_per_kpa=-0.005,
        temperature_coefficient_db_per_k=0.002,
    )
    return metrology.simultaneous_comparison(
        frequencies=f,
        reference_sensitivity_level=readings["l_ref"],
        channel_difference=readings["l_c12"],
        interchanged_channel_difference=readings["l_c21"],
        reference_environment=env,
        expanded_uncertainty_db=readings["u"],
    )


def _free_field_budget(frequency_hz: float) -> "ComparisonUncertaintyBudget":
    """The guide's free-field budget: the components of IEC 61094-8 Table 2."""
    from phonometry import metrology

    x = frequency_hz / 20000
    return metrology.comparison_uncertainty_budget(
        {
            "reference": 0.06 + 0.14 * x,
            "source_stability": 0.01,
            "positioning": 0.02,
            "alignment": 0.01 + 0.04 * x**2,
            "free_field": 0.03 + 0.12 * x**2,
            "non_linearity": 0.017,
            "rounding": 0.003,
            "repeatability": 0.02,
        },
        frequency_hz=frequency_hz,
        field="free",
    )


def _free_field_comparison() -> "ComparisonCalibration":
    """The guide's ``free``: a WS2F by substitution, with a monitor."""
    from phonometry import metrology

    f = metrology.exact_frequencies(500, 20000, fraction=3)
    x = f / 1000
    c_ff = 0.05 * x**1.3
    l_ref_p = -38.0 + 0.04 * np.log10(x) - 0.25 * (x / 20) ** 2
    l_ws2f = -38.3 + 0.1 * np.log10(x) - 0.3 * (x / 20) ** 3
    field_1 = 74.0 + 0.05 * np.sin(x)
    field_2 = field_1 + 0.25
    monitor = -40.0
    return metrology.sequential_comparison(
        frequencies=f,
        reference_sensitivity_level=l_ref_p,
        reference_output_level=l_ref_p + c_ff + field_1,
        test_output_level=l_ws2f + field_2,
        monitor=metrology.MonitorReadings(
            reference_level=monitor + field_1,
            test_level=monitor + field_2,
        ),
        field="free",
        reference_free_field_difference=c_ff,
        expanded_uncertainty_db=[
            _free_field_budget(fx).expanded_uncertainty_db for fx in f
        ],
    )


def generate_comparison_calibration(output_dir: str) -> None:
    """IEC 61094-5 and IEC 61094-8: a pressure and a free-field calibration."""
    print("Generating comparison_calibration...")
    fig, (ax_pressure, ax_free) = plt.subplots(1, 2, figsize=(13.5, 5.6))
    _pressure_comparison().plot(ax_pressure, language=_LANG)
    _free_field_comparison().plot(ax_free, language=_LANG)
    fig.tight_layout()
    save_figure(output_dir, "comparison_calibration.svg")
    plt.close()


def generate_comparison_budget(output_dir: str) -> None:
    """IEC 61094-5 Table D.1 at 2 kHz and an IEC 61094-8 budget at 8 kHz."""
    print("Generating comparison_budget...")
    from phonometry import metrology

    pressure = metrology.comparison_uncertainty_budget(_TABLE_D1_DB, frequency_hz=2000)
    free = _free_field_budget(8000)
    fig, (ax_pressure, ax_free) = plt.subplots(1, 2, figsize=(13.5, 5.6))
    pressure.plot(ax_pressure, language=_LANG)
    free.plot(ax_free, language=_LANG)
    fig.tight_layout()
    save_figure(output_dir, "comparison_budget.svg")
    plt.close()


def generate_comparison_jig_correction(output_dir: str) -> None:
    """IEC 61094-5 Table A.1: a WS3 microphone in the jig of Figure A.4."""
    print("Generating comparison_jig_correction...")
    from phonometry import metrology

    fig, ax = plt.subplots(figsize=(10, 6))
    metrology.jig_diameter_correction().plot(ax, language=_LANG)
    fig.tight_layout()
    save_figure(output_dir, "comparison_jig_correction.svg")
    plt.close()


#: Table 1 of Barham, Barrera-Figueroa and Avison (2014), the inputs of the
#: model of IEC 61094-5 6.5 for an LS2 reference and a WS3 test microphone.
_WS3_GEOMETRY: dict[str, Any] = {
    "reference_radius_m": 4.650e-3,
    "test_diaphragm_radius_m": 2.065e-3,
    "test_outer_radius_m": 2.975e-3,
    "separation_m": 0.5e-3,
    "reference_resonance_frequency_hz": 22000,
    "test_resonance_frequency_hz": 100000,
}


def generate_comparison_diameter_correction(output_dir: str) -> None:
    """IEC 61094-5 6.5: the model of its reference [1] for a WS3 against an
    LS2 at every twelfth of an octave, with the rows of Table A.1.
    """
    print("Generating comparison_diameter_correction...")
    from phonometry import metrology

    f12 = metrology.exact_frequencies(1000, 20000, fraction=12)
    fine = metrology.diameter_sound_field_correction(f12, **_WS3_GEOMETRY)
    table = metrology.jig_diameter_correction()
    fig, ax = plt.subplots(figsize=(10, 6))
    fine.plot(ax, language=_LANG, marker="none")
    ax.plot(
        table.frequencies,
        table.correction,
        ls="none",
        marker="D",
        ms=5,
        color=COLOR_TERTIARY,
        label="Table A.1",
    )
    place_legend_clear(ax.legend(fontsize="small"))
    fig.tight_layout()
    save_figure(output_dir, "comparison_diameter_correction.svg")
    plt.close()


def _air_gap_ratio() -> "ImpedancePressureRatio":
    """The guide's ``gap``: Appendix B of Jarvis (1996), an LS2P and a high
    sensitivity WS2P in a coupler 2 mm long and 6.35 mm in radius.
    """
    from phonometry import metrology

    fj = np.arange(100.0, 20000.0 + 1.0, 100.0)
    w = 2 * np.pi * fj

    def z_mic(r: float, c: float, m: float) -> np.ndarray:
        return np.asarray(r + 1j * w * m + 1 / (1j * w * c))

    def v_e(z: np.ndarray) -> np.ndarray:
        return np.asarray(1.40 * 101325 / (1j * w * z))

    z_x = metrology.air_gap_series_impedance_pa_s_m3(
        fj, gap_length_m=2e-3, gap_radius_m=6.35e-3
    )
    return metrology.impedance_pressure_ratio(
        fj,
        reference_equivalent_volume_m3=v_e(z_mic(330e6, 48e-15, 1210)),
        test_equivalent_volume_m3=v_e(z_mic(7e7, 2.6e-13, 820)),
        coupling_impedance_pa_s_m3=z_x,
    )


def generate_comparison_air_gap(output_dir: str) -> None:
    """IEC 61094-5 Table D.1 and 7.4: the air between an LS2P and a high
    sensitivity WS2P in series with each, by the circuit of Jarvis (1996).
    """
    print("Generating comparison_air_gap...")
    gap = _air_gap_ratio()
    fig, (ax_level, ax_phase) = plt.subplots(1, 2, figsize=(13.5, 5.6))
    gap.plot(ax_level, language=_LANG, marker="none")
    gap.plot(ax_phase, quantity="phase", language=_LANG, marker="none")
    fig.tight_layout()
    save_figure(output_dir, "comparison_air_gap.svg")
    plt.close()


def _jig_validation() -> "JigCouplerVerification":
    """The guide's ``shared``: a jig from 1 kHz to 20 kHz with a standing wave
    near 6.3 kHz, validated against the coupler up to 10 kHz, the LS2P they
    both take as reference (its row of IEC 61094-5 Table D.1, 0.025 dB)
    taken out of the difference.
    """
    from phonometry import metrology

    r = _coupler_readings()
    f, l_ref, l_true = r["f"], r["l_ref"], r["l_true"]
    fj = f[6:]
    xj = fj / 1000
    mode = 0.5 * np.exp(-(((xj - 6.3) / 0.6) ** 2))
    jitter = np.random.default_rng(42).normal(0.0, 0.01, (2, 3, fj.size))
    j12 = (
        (l_ref[6:] + r["gain_1"])
        - (l_true[6:] + r["gain_2"])
        + r["field_a"][6:]
        + mode
        + jitter[0]
    )
    j21 = (
        (l_true[6:] + r["gain_1"])
        - (l_ref[6:] + r["gain_2"])
        + r["field_a"][6:]
        + jitter[1]
    )
    jig = metrology.simultaneous_comparison(
        frequencies=fj,
        reference_sensitivity_level=l_ref[6:],
        channel_difference=j12,
        interchanged_channel_difference=j21,
        expanded_uncertainty_db=r["u"][6:],
    )
    coupler = metrology.simultaneous_comparison(
        frequencies=f[:17],
        reference_sensitivity_level=l_ref[:17],
        channel_difference=r["l_c12"][:, :17],
        interchanged_channel_difference=r["l_c21"][:, :17],
        expanded_uncertainty_db=r["u"][:17],
    )
    return metrology.verify_jig_or_coupler(
        jig, coupler, shared_standard_uncertainty_db=0.025
    )


def generate_comparison_jig_validation(output_dir: str) -> None:
    """IEC 61094-5 6.7: a jig validated against a coupler with the same
    reference, the band of two independent calibrations dotted around it.
    """
    print("Generating comparison_jig_validation...")
    fig, ax = plt.subplots(figsize=(10, 6))
    _jig_validation().plot(ax, language=_LANG)
    fig.tight_layout()
    save_figure(output_dir, "comparison_jig_validation.svg")
    plt.close()


#: The guide's stepped sine: 0 Hz to 100 kHz in 50 Hz steps (IEC 61094-8 B.2).
_STEP_FREQUENCIES_HZ = np.arange(0.0, 100000.0 + 1.0, 50.0)


def _lumped_microphone(
    frequencies: np.ndarray, level: float, resonance_hz: float, loss: float
) -> np.ndarray:
    """The guide's illustrative microphone, V/Pa: a second-order response."""
    ratio = frequencies / resonance_hz
    response: np.ndarray = 10 ** (level / 20) / (1 - ratio**2 + 1j * loss * ratio)
    return response


def _stepped_sine_pair() -> tuple[Any, Any, float]:
    """The guide's ``ir_ref`` and ``ir_ws2f``: the impulse responses of an
    LS2P and a WS2F 1 m from the source, with the rig's reflection 1.48 m
    away, from a stepped sine of 0 Hz to 100 kHz in 50 Hz steps.
    """
    from phonometry import metrology

    speed = metrology.free_field_region(1.0, 0.005).speed_of_sound
    direct, rig = 1.0 / speed, 1.48 / speed
    f_step = _STEP_FREQUENCIES_HZ

    def heard(response: np.ndarray, off_axis: complex | np.ndarray) -> np.ndarray:
        field = np.exp(-2j * np.pi * f_step * direct) + 0.25 * off_axis * np.exp(
            -2j * np.pi * f_step * rig
        )
        return np.asarray(response * field, dtype=np.complex128)

    ir_ref = metrology.stepped_sine_impulse_response(
        frequencies=f_step,
        response=heard(_lumped_microphone(f_step, -38.0, 22000, 1.1), 1.0),
    )
    ir_ws2f = metrology.stepped_sine_impulse_response(
        frequencies=f_step,
        response=heard(
            _lumped_microphone(f_step, -26.4, 18000, 0.9),
            1 / (1 + 1j * f_step / 6000),
        ),
    )
    return ir_ref, ir_ws2f, direct


def _time_selective_pair() -> tuple[Any, Any, float]:
    """The guide's ``ref`` and ``ws2f``: the stepped-sine responses of the
    LS2P and the WS2F through the longest window that keeps the rig's
    reflection out.
    """
    from phonometry import metrology

    ir_ref, ir_ws2f, direct = _stepped_sine_pair()
    tau = metrology.reflection_free_window_s(1.0, 1.48)
    start, end = direct - 0.0005, direct + tau
    ref = metrology.time_selective_response(
        ir_ref.impulse_response,
        ir_ref.fs,
        window_start_s=start,
        window_end_s=end,
    )
    ws2f = metrology.time_selective_response(
        ir_ws2f.impulse_response,
        ir_ws2f.fs,
        window_start_s=start,
        window_end_s=end,
    )
    return ref, ws2f, direct


def _time_selective_calibration() -> "ComparisonCalibration":
    """The guide's ``tsel``: the WS2F calibrated from the two windowed
    responses, level and phase, 2 kHz to 20 kHz.
    """
    from phonometry import metrology

    ref, ws2f, _ = _time_selective_pair()
    fw = metrology.exact_frequencies(1900, 20000, fraction=3)
    m_ref = _lumped_microphone(fw, -38.0, 22000, 1.1)
    return metrology.sequential_comparison(
        frequencies=fw,
        reference_sensitivity_level=20 * np.log10(np.abs(m_ref)),
        reference_output_level=ref.level_at(fw),
        test_output_level=ws2f.level_at(fw),
        field="free",
        phase=metrology.SequentialComparisonPhase(
            reference_sensitivity_phase_deg=np.degrees(np.angle(m_ref)),
            reference_output_phase_deg=ref.phase_deg_at(fw),
            test_output_phase_deg=ws2f.phase_deg_at(fw),
        ),
    )


def _pressure_phase_comparison() -> "ComparisonCalibration":
    """The guide's ``cp``: the WS2P of the pressure calibration with the phase
    readings of the two channels.
    """
    from phonometry import metrology

    f = metrology.exact_frequencies(250, 20000, fraction=3)
    x = f / 1000
    l_ref = -38.0 + 0.04 * np.log10(x) - 0.25 * (x / 20) ** 2
    l_true = -38.6 + 0.08 * np.log10(x) + 0.2 * (x / 12) ** 2 - 0.5 * (x / 20) ** 4
    gain_1, gain_2 = 0.35, -0.20
    field_a = 0.03 * np.sqrt(x)
    rng = np.random.default_rng(61094)
    noise = rng.normal(0.0, 0.004, (2, 3, f.size))
    l_c12 = (l_ref + gain_1) - (l_true + gain_2) + field_a + noise[0]
    l_c21 = (l_true + gain_1) - (l_ref + gain_2) + field_a + noise[1]
    phi_ref = np.degrees(np.angle(1 / (1 - (f / 22000) ** 2 + 1.1j * f / 22000)))
    phi_true = np.degrees(np.angle(1 / (1 - (f / 18000) ** 2 + 0.9j * f / 18000)))
    shift_1, shift_2 = 1.5 * x, -0.8 * x
    late_a = 0.4 * x
    jitter = np.random.default_rng(5).normal(0.0, 0.02, (2, 3, f.size))
    p12 = (phi_ref + shift_1) - (phi_true + shift_2) + late_a + jitter[0]
    p21 = (phi_true + shift_1) - (phi_ref + shift_2) + late_a + jitter[1]
    return metrology.simultaneous_comparison(
        frequencies=f,
        reference_sensitivity_level=l_ref,
        channel_difference=l_c12,
        interchanged_channel_difference=l_c21,
        phase=metrology.SimultaneousComparisonPhase(
            reference_sensitivity_phase_deg=phi_ref,
            channel_phase_difference_deg=p12,
            interchanged_channel_phase_difference_deg=p21,
        ),
    )


def generate_comparison_phase(output_dir: str) -> None:
    """IEC 61094-5 5.1.1 and IEC 61094-8 5.1: the phase of the sensitivity, in
    a coupler through the interchange and in a free field through a window.
    """
    print("Generating comparison_phase...")
    fig, (ax_pressure, ax_free) = plt.subplots(1, 2, figsize=(13.5, 5.6))
    _pressure_phase_comparison().plot(ax_pressure, quantity="phase", language=_LANG)
    _time_selective_calibration().plot(ax_free, quantity="phase", language=_LANG)
    fig.tight_layout()
    save_figure(output_dir, "comparison_phase.svg")
    plt.close()


def generate_comparison_impedance(output_dir: str) -> None:
    """IEC 61094-5 7.4 and 7.5: a WS2F in the place of an LS2P in a coupler."""
    print("Generating comparison_impedance...")
    from phonometry import metrology

    fi = metrology.exact_frequencies(1000, 20000, fraction=3)
    # The lumped impedance of IEC 61094-2 E.4; the front cavity, that of an
    # LS2aP in Table C.1, does not enter the equivalent volume.
    ls2p, ws2f = (
        metrology.ReciprocityMicrophone(
            equivalent_volume_m3=volume,
            resonance_frequency_hz=resonance,
            loss_factor=loss,
            front_cavity_volume_m3=34e-9,
            front_cavity_depth_m=0.5e-3,
            front_cavity_diameter_m=9.3e-3,
        )
        for volume, resonance, loss in ((10e-9, 22000, 1.1), (30e-9, 16000, 0.5))
    )
    ratio = metrology.impedance_pressure_ratio(
        fi,
        reference_equivalent_volume_m3=ls2p.complex_equivalent_volume_m3(fi),
        test_equivalent_volume_m3=ws2f.complex_equivalent_volume_m3(fi),
        coupling_equivalent_volume_m3=600e-9,
    )
    fig, (ax_level, ax_phase) = plt.subplots(1, 2, figsize=(13.5, 5.6))
    ratio.plot(ax_level, language=_LANG)
    ratio.plot(ax_phase, quantity="phase", language=_LANG)
    fig.tight_layout()
    save_figure(output_dir, "comparison_impedance.svg")
    plt.close()


def generate_stepped_sine_impulse_response(output_dir: str) -> None:
    """IEC 61094-8 B.2: the WS2F's impulse response from the stepped sine,
    the whole record of 1/(50 Hz).
    """
    print("Generating stepped_sine_impulse_response...")
    _ir_ref, ir_ws2f, _direct = _stepped_sine_pair()
    fig, ax = plt.subplots(figsize=(10, 6))
    ir_ws2f.plot(ax, language=_LANG)
    fig.tight_layout()
    save_figure(output_dir, "stepped_sine_impulse_response.svg")
    plt.close()


def generate_time_selective_response(output_dir: str) -> None:
    """IEC 61094-8 B.1.3 and B.2: the WS2F's impulse response through the
    window, and its response with and without the reflection.
    """
    print("Generating time_selective_response...")
    _ref, ws2f, direct = _time_selective_pair()
    fig, (ax_time, ax_response) = plt.subplots(1, 2, figsize=(13.5, 5.6))
    ws2f.plot(ax_time, language=_LANG)
    ax_time.set_xlim(1000.0 * (direct - 0.0015), 1000.0 * (direct + 0.0035))
    ws2f.plot(
        ax_response,
        quantity="response",
        frequencies=np.geomspace(1000.0, 40000.0, 300),
        language=_LANG,
    )
    fig.tight_layout()
    save_figure(output_dir, "time_selective_response.svg")
    plt.close()


def generate_rectangular_pulse(output_dir: str) -> None:
    """IEC 61094-8 B.6: the pulse of Formula (B.10) for a 20 kHz upper limit."""
    print("Generating rectangular_pulse...")
    from phonometry import metrology

    pulse = metrology.rectangular_pulse(
        metrology.rectangular_pulse_duration_s(20000), amplitude_v=10.0
    )
    fig, ax = plt.subplots(figsize=(10, 6))
    pulse.plot(ax, upper_frequency_hz=20000.0, language=_LANG)
    fig.tight_layout()
    save_figure(output_dir, "rectangular_pulse.svg")
    plt.close()


def generate_free_field_region(output_dir: str) -> None:
    """IEC 61094-8 B.1: the effective free-field region of a 5 ms window."""
    print("Generating free_field_region...")
    from phonometry import metrology

    fig, ax = plt.subplots(figsize=(10, 6))
    metrology.free_field_region(1.0, 0.005).plot(ax, language=_LANG)
    fig.tight_layout()
    save_figure(output_dir, "free_field_region.svg")
    plt.close()
