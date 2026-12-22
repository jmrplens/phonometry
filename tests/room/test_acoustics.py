#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Tests for ISO 3382-1:2009 / ISO 3382-2:2008 room acoustic parameters.

Validation strategy (closed forms, not self-consistency). For a purely
exponential energy decay p^2(t) = exp(-a*t) with a = 6*ln(10)/T:

- The Schroeder curve is an exact straight line L(t) = -60*t/T dB, so
  EDT = T20 = T30 = T for any evaluation range (ISO 3382-1, 5.3.3 / A.2.2).
- C_te = 10*lg(exp(a*te) - 1) dB (from ISO 3382-1 Eq. A.10),
  e.g. C80 = 10*lg(exp(13.8155*0.08/T) - 1).
- D50 = 1 - exp(-a*0.05)  (Eq. A.11), with C50 = 10*lg(D50/(1-D50))
  (Eq. A.12).
- Ts = 1/a = T/13.8155  (centre of gravity of exp(-a*t), Eq. A.13).

Tolerances are chosen far below the ISO 3382-1 Table A.1 JNDs
(EDT: rel. 5 %; C80: 1 dB; D50: 0.05; Ts: 10 ms).
"""

from __future__ import annotations

import dataclasses
import math
import warnings

import numpy as np
import pytest

from phonometry import room
from phonometry.room import _decay, acoustics

FS = 48000
#: 6*ln(10): decay-rate constant so that exp(-A*t/T) falls 60 dB in T seconds.
A60 = 6.0 * np.log(10.0)


def exponential_ir(t60: float, seconds: float, fs: int = FS) -> np.ndarray:
    """Pressure IR whose energy envelope is exactly exp(-A60*t/t60)."""
    t = np.arange(round(seconds * fs)) / fs
    return np.asarray(np.exp(-0.5 * A60 * t / t60))


def multitone_ir(
    t60: float, seconds: float, freqs: list[float], fs: int = FS
) -> np.ndarray:
    """One sine carrier per octave band, all sharing the same exponential
    energy envelope, so every band-filtered envelope is exp(-A60*t/t60).
    """
    t = np.arange(round(seconds * fs)) / fs
    env = np.exp(-0.5 * A60 * t / t60)
    out = np.zeros_like(t)
    for f in freqs:
        out += np.sin(2.0 * np.pi * f * t)
    return out * env


def c_te_closed_form(t60: float, te: float) -> float:
    """C_te for a pure exponential decay: 10*lg(exp(A60*te/T) - 1) dB."""
    return float(10.0 * np.log10(np.exp(A60 * te / t60) - 1.0))


# --------------------------------------------------------------------------
# decay_curve (Schroeder backward integration, ISO 3382-1 5.3.3)
# --------------------------------------------------------------------------
def test_decay_curve_is_linear_for_exponential() -> None:
    # L(t) = -60*t/T exactly for an exponential decay (5.3.3, Eq. 1).
    t60 = 1.0
    ir = exponential_ir(t60, 3.0)
    decay = room.decay_curve(ir, FS)
    t, level = decay.times, decay.levels
    assert level[0] == pytest.approx(0.0, abs=1e-9)
    # Compare over the first 40 dB of decay.
    mask = level >= -40.0
    np.testing.assert_allclose(level[mask], -60.0 * t[mask] / t60, atol=0.1)


def test_decay_curve_monotone_nonincreasing() -> None:
    rng = np.random.default_rng(7)
    ir = exponential_ir(0.7, 2.0) * rng.standard_normal(int(2.0 * FS))
    level = room.decay_curve(ir, FS).levels
    assert np.all(np.diff(level) <= 1e-12)


def test_decay_curve_single_band() -> None:
    ir = multitone_ir(0.8, 2.5, [500.0])
    decay = room.decay_curve(ir, FS, band=500.0)
    t, level = decay.times, decay.levels
    assert t.shape == level.shape
    assert level[0] == pytest.approx(0.0, abs=1e-9)
    assert np.all(np.isfinite(level))


# --------------------------------------------------------------------------
# Reverberation times: closed form for pure exponential decay
# --------------------------------------------------------------------------
@pytest.mark.parametrize("t60", [0.5, 1.0, 2.0])
def test_rt_exponential_broadband(t60: float) -> None:
    # T20 = T30 = EDT = T within +/-1 % (far below the Table A.1 JND of
    # rel. 5 % for EDT / reverberation).
    ir = exponential_ir(t60, 3.0 * t60)
    res = room.room_parameters(ir, FS, limits=None)
    assert res.frequencies is None
    assert res.edt[0] == pytest.approx(t60, rel=0.01)
    assert res.t20[0] == pytest.approx(t60, rel=0.01)
    assert res.t30[0] == pytest.approx(t60, rel=0.01)
    assert bool(res.edt_valid[0])
    assert bool(res.t20_valid[0])
    assert bool(res.t30_valid[0])
    # Perfectly straight decay: curvature ~ 0 % (ISO 3382-2, B.3).
    assert abs(res.curvature[0]) < 2.0


def test_rt_exponential_per_octave_band() -> None:
    # Each octave band sees the same exponential envelope: T within +/-1 %.
    t60 = 1.0
    centers = [125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0]
    ir = multitone_ir(t60, 3.0, centers)
    res = room.room_parameters(ir, FS)
    assert res.frequencies is not None
    assert len(res.frequencies) == 6
    np.testing.assert_allclose(res.t20, t60, rtol=0.01)
    np.testing.assert_allclose(res.t30, t60, rtol=0.01)
    np.testing.assert_allclose(res.edt, t60, rtol=0.01)
    assert bool(np.all(res.t30_valid))
    # The early part is cut from the broadband response and filtered alone
    # (ISO 3382-1:2009, A.3.4), so no band filter carries early energy past
    # 80 ms: C80 sits within 0.07 dB of the closed form in every band (worst
    # in the 250 Hz octave), where filtering first and cutting afterwards read
    # the 125 Hz octave 0.58 dB low.
    np.testing.assert_allclose(res.c80, c_te_closed_form(t60, 0.080), atol=0.15)


def test_time_reversed_filtering_reads_a_short_decay_the_forward_filter_smears() -> (
    None
):
    """ISO 3382-2:2008, 7.3 and its NOTE, on a 125 Hz mode of T = 0.1 s.

    The octave filter is 89 Hz wide (ISO 3382-1:2009, 7.1), so B T = 8.9:
    above the 4 the time-reversal technique needs and below the 16 the
    forward analysis needs. Time-reversed, the default, T20 and T30 read the
    decay within 0.2 % (0.1001 s, 0.1001 s); forward they read the ringing of
    the filter with it, 12 % and 7 % long, and the result says which limit
    was missed.
    """
    t60, fc = 0.1, 125.89254118
    n = int(1.2 * FS)
    t = np.arange(n) / FS
    # Amplitude decays A60/2 (energy decays A60, i.e. 60 dB) over t60.
    ir = np.exp(-0.5 * A60 * t / t60) * np.sin(2 * np.pi * fc * t)
    reversed_ = room.room_parameters(ir, FS, limits=(112.0, 140.0), fraction=1)
    assert reversed_.t20[0] == pytest.approx(t60, rel=0.005)
    assert reversed_.t30[0] == pytest.approx(t60, rel=0.005)
    assert bool(reversed_.t20_valid[0])
    with pytest.warns(room.RoomAcousticsWarning, match="not above the 16"):
        forward = room.room_parameters(
            ir, FS, limits=(112.0, 140.0), fraction=1, decay_filtering="forward"
        )
    assert forward.t20[0] > 1.10 * t60
    assert forward.t30[0] > 1.05 * t60
    assert not bool(forward.t20_valid[0])


# --------------------------------------------------------------------------
# Energy parameters: closed forms (ISO 3382-1, A.2.3)
# --------------------------------------------------------------------------
@pytest.mark.parametrize("t60", [0.5, 1.0, 2.0])
def test_clarity_closed_form(t60: float) -> None:
    # C80 = 10*lg(exp(13.8155*0.08/T) - 1) dB; tolerance << 1 dB JND.
    ir = exponential_ir(t60, 3.0 * t60)
    res = room.room_parameters(ir, FS, limits=None)
    assert res.c80[0] == pytest.approx(c_te_closed_form(t60, 0.080), abs=0.05)
    assert res.c50[0] == pytest.approx(c_te_closed_form(t60, 0.050), abs=0.05)


@pytest.mark.parametrize("t60", [0.5, 1.0, 2.0])
def test_definition_and_centre_time_closed_form(t60: float) -> None:
    ir = exponential_ir(t60, 3.0 * t60)
    res = room.room_parameters(ir, FS, limits=None)
    # D50 = 1 - exp(-13.8155*0.05/T); tolerance << 0.05 JND.
    d50_expected = 1.0 - np.exp(-A60 * 0.05 / t60)
    assert res.d50[0] == pytest.approx(d50_expected, abs=0.005)
    # Ts = T/13.8155 seconds; tolerance 0.5 ms << 10 ms JND.
    assert res.ts[0] == pytest.approx(t60 / A60, abs=5e-4)


def test_c50_d50_exact_relation() -> None:
    # C50 = 10*lg(D50/(1 - D50)) must hold exactly (Eq. A.12).
    ir = exponential_ir(1.2, 3.5)
    res = room.room_parameters(ir, FS, limits=None)
    d50 = float(res.d50[0])
    assert res.c50[0] == pytest.approx(10.0 * np.log10(d50 / (1.0 - d50)), abs=1e-9)


def test_energy_parameters_shift_invariant() -> None:
    # t = 0 is the start of the direct sound (A.2.1): prepending silence
    # must not change the energy parameters.
    t60 = 1.0
    ir = exponential_ir(t60, 3.0)
    shifted = np.concatenate([np.zeros(int(0.05 * FS)), ir])
    res_a = room.room_parameters(ir, FS, limits=None)
    res_b = room.room_parameters(shifted, FS, limits=None)
    assert res_b.c80[0] == pytest.approx(float(res_a.c80[0]), abs=0.05)
    assert res_b.ts[0] == pytest.approx(float(res_a.ts[0]), abs=5e-4)
    assert res_b.t30[0] == pytest.approx(float(res_a.t30[0]), rel=0.01)


# --------------------------------------------------------------------------
# Double-slope decay: EDT != T30 with the correct direction
# --------------------------------------------------------------------------
def test_double_slope_edt_below_t30() -> None:
    # Fast early decay (T = 0.4 s) with a weak slow tail (T = 2.0 s,
    # -20 dB): the initial 0/-10 dB slope is steep (EDT ~ fast decay)
    # while -5/-35 dB includes the shallow tail, so EDT < T20 < T30.
    fs = FS
    t = np.arange(int(4.0 * fs)) / fs
    p2 = np.exp(-A60 * t / 0.4) + 1e-2 * np.exp(-A60 * t / 2.0)
    ir = np.sqrt(p2)
    res = room.room_parameters(ir, fs, limits=None)
    assert np.isfinite(res.edt[0])
    assert np.isfinite(res.t30[0])
    assert res.edt[0] < res.t20[0] < res.t30[0]
    # Strong curvature indicator (ISO 3382-2, B.3: C > 10 % is suspicious).
    assert res.curvature[0] > 10.0


# --------------------------------------------------------------------------
# Background noise: validity flags (ISO 3382-1, 5.3.3 / 5.2.1)
# --------------------------------------------------------------------------
def test_noise_flips_validity_flags() -> None:
    # Noise floor 40 dB below the IR maximum: EDT needs 35 dB, T20 46 dB and
    # T30 54 dB with the tail compensated, so only EDT stays valid. With the
    # floor 30 dB below, none does.
    ir = exponential_ir(1.0, 3.0)
    rng = np.random.default_rng(11)
    noisy = ir + 10.0 ** (-40.0 / 20.0) * rng.standard_normal(ir.size)
    res = room.room_parameters(noisy, FS, limits=None)
    assert bool(res.edt_valid[0])
    assert not bool(res.t20_valid[0])
    assert not bool(res.t30_valid[0])
    # Reported dynamic range should sit near the constructed 40 dB.
    assert res.dynamic_range[0] == pytest.approx(40.0, abs=3.0)
    rng = np.random.default_rng(11)
    noisier = ir + 10.0 ** (-30.0 / 20.0) * rng.standard_normal(ir.size)
    res = room.room_parameters(noisier, FS, limits=None)
    assert not bool(res.edt_valid[0])
    assert res.dynamic_range[0] == pytest.approx(30.0, abs=3.0)


def test_decay_validity_thresholds_account_for_tail_compensation() -> None:
    """The T20/T30 validity flags must require more dynamic range than the
    bare ISO 3382-1 +15 dB rule (old thresholds 35/45 dB peak-to-noise).
    That rule is derived for finite forward integration with no tail
    compensation (C = 0, which under-estimates T); this module compensates
    the truncated tail (Schroeder Eq. (3), C != 0), whose residual bias is
    positive, so a flagged-valid T20 at dyn=35 / T30 at dyn=45 exceeds the
    5 % JND (ISO 3382-2 Table A.1). Flags must tighten to ~46 dB (T20) and
    ~54 dB (T30), where the bias falls below the JND.
    """

    def noisy_exp(sigma: float, seed: int) -> np.ndarray:
        rng = np.random.default_rng(seed)
        ir = exponential_ir(1.0, 3.0)
        return ir + sigma * rng.standard_normal(ir.size)

    # dyn ~ 40 dB: above the OLD T20 threshold (35 dB, would flag valid),
    # below the NEW one (46 dB) -> must now be flagged INVALID.
    res = room.room_parameters(noisy_exp(0.010, 0), FS, limits=None)
    assert res.dynamic_range[0] == pytest.approx(40.0, abs=2.0)
    assert np.isfinite(res.t20[0])
    assert not bool(res.t20_valid[0])

    # dyn ~ 52 dB: T20 now valid (>= 46) with bias < JND; T30 still below its
    # NEW threshold (54 dB) though above the OLD one (45 dB) -> T30 invalid.
    res = room.room_parameters(noisy_exp(0.0025, 0), FS, limits=None)
    assert res.dynamic_range[0] == pytest.approx(52.0, abs=2.0)
    assert bool(res.t20_valid[0])
    assert abs(res.t20[0] - 1.0) < 0.05
    assert np.isfinite(res.t30[0])
    assert not bool(res.t30_valid[0])

    # dyn ~ 56 dB: T30 now valid (>= 54) with bias < JND.
    res = room.room_parameters(noisy_exp(0.0016, 0), FS, limits=None)
    assert res.dynamic_range[0] == pytest.approx(56.0, abs=2.0)
    assert bool(res.t30_valid[0])
    assert abs(res.t30[0] - 1.0) < 0.05


def test_clean_ir_flags_all_valid() -> None:
    ir = exponential_ir(1.0, 3.0)
    res = room.room_parameters(ir, FS, limits=None)
    assert bool(res.edt_valid[0] and res.t20_valid[0] and res.t30_valid[0])
    assert res.dynamic_range[0] > 45.0


def test_short_ir_yields_nan_and_invalid() -> None:
    # 0.3 s of a T = 2 s decay only covers ~9 dB: T30 (needs -35 dB) is
    # not evaluable. The record starts at its direct sound and ends 9 dB
    # under it, so nothing tells whether that end is background noise; were
    # it, C80 would be 2 dB off, which the result says.
    ir = exponential_ir(2.0, 0.3)
    with pytest.warns(
        room.RoomAcousticsWarning, match="holds nothing before its direct sound"
    ):
        res = room.room_parameters(ir, FS, limits=None)
    assert np.isnan(res.t30[0])
    assert not bool(res.t30_valid[0])


# --------------------------------------------------------------------------
# Band handling and input validation
# --------------------------------------------------------------------------
def test_third_octave_bands_option() -> None:
    rng = np.random.default_rng(3)
    ir = exponential_ir(0.8, 2.0) * rng.standard_normal(int(2.0 * FS))
    res = room.room_parameters(ir, FS, limits=(100.0, 5000.0), fraction=3)
    assert res.frequencies is not None
    assert len(res.frequencies) == 18  # 100 Hz..5 kHz one-third octaves
    assert res.t20.shape == (18,)
    assert isinstance(res, room.RoomAcousticsResult)


def test_default_bands_are_octaves_125_to_4k() -> None:
    rng = np.random.default_rng(5)
    ir = exponential_ir(0.8, 2.0) * rng.standard_normal(int(2.0 * FS))
    res = room.room_parameters(ir, FS)
    assert res.frequencies is not None
    np.testing.assert_allclose(
        res.frequencies,
        [
            125.89254117941672,
            251.188643150958,
            501.18723362727235,
            1000.0,
            1995.2623149688795,
            3981.0717055349724,
        ],
    )


def test_rejects_bad_input() -> None:
    two_dimensional = np.zeros((2, 100))
    silent = np.zeros(100)
    decaying = exponential_ir(1.0, 1.0)
    with pytest.raises(ValueError, match="impulse response must be one-dimensional"):
        room.room_parameters(two_dimensional, FS)  # 2D
    with pytest.raises(ValueError, match="'ir' is silent"):
        room.room_parameters(silent, FS)  # silent
    with pytest.raises(ValueError, match="'fs' must be positive"):
        room.room_parameters(decaying, 0)  # bad fs
    with pytest.raises(ValueError, match="'ir' is silent"):
        room.decay_curve(silent, FS)  # silent


def test_band_above_nyquist_is_refused_by_name() -> None:
    # The bank trims bands above fs/2 with only a warning; the requested band
    # must then be refused by name, not by numpy's empty-argmin message.
    ir = exponential_ir(1.0, 1.0, fs=8000)
    with pytest.raises(ValueError, match=r"'band'.*Nyquist"):
        room.decay_curve(ir, 8000, band=3500.0)


def test_limits_above_nyquist_are_refused_by_name() -> None:
    ir = exponential_ir(1.0, 1.0, fs=8000)
    with pytest.raises(ValueError, match=r"'limits'.*Nyquist"):
        room.room_parameters(ir, 8000, limits=(20000.0, 22000.0))


def test_non_positive_fraction_is_refused() -> None:
    # fraction enters the half-width arithmetic before the bank validates it.
    ir = exponential_ir(1.0, 1.0)
    with pytest.raises(ValueError, match="'fraction' must be positive"):
        room.decay_curve(ir, FS, band=1000.0, fraction=0)


def test_non_finite_fraction_is_refused() -> None:
    # An infinite fraction makes the half-width exactly 1, so the bank would
    # refuse the equal limits by their name instead of fraction's.
    ir = exponential_ir(1.0, 1.0)
    with pytest.raises(ValueError, match="'fraction' must be positive"):
        room.decay_curve(ir, FS, band=1000.0, fraction=float("inf"))
    with pytest.raises(ValueError, match="'fraction' must be positive"):
        room.decay_curve(ir, FS, band=1000.0, fraction=float("nan"))


def test_nan_band_is_refused() -> None:
    # A NaN centre is no positive frequency, though no comparison with zero
    # says it is not one.
    ir = exponential_ir(1.0, 1.0)
    with pytest.raises(ValueError, match="'band' must be positive"):
        room.decay_curve(ir, FS, band=float("nan"))


@pytest.mark.parametrize("energy", [float("nan"), 0.0, -1e-12])
def test_nan_zero_and_negative_energies_hold_none(energy: float) -> None:
    # A record whose squares overflow integrates to NaN, which is no energy
    # for a level to be read from, as zero and what the noise left under it
    # are not.
    assert _decay.holds_no_energy(energy)


@pytest.mark.parametrize("energy", [1e-300, 1.0, float("inf")])
def test_positive_energies_hold_some(energy: float) -> None:
    assert not _decay.holds_no_energy(energy)


def test_a_nan_slope_fits_no_line() -> None:
    # Levels that overflowed to NaN give a NaN slope, which is no decay: the
    # fit is the empty one, its range NaN as well, not a line at NaN slope
    # over the samples it was asked for.
    times = np.arange(10, dtype=np.float64) / FS
    levels = np.full(10, np.nan)
    fit = _decay._fit(times, levels, 0, 9)
    assert math.isnan(fit.start_time)
    assert math.isnan(fit.stop_time)


def test_a_smoothed_response_that_overflowed_has_no_decay_line() -> None:
    # A peak that overflowed to infinity enters the part the line is fitted
    # to, and its slope comes out NaN: no line, rather than one at NaN.
    smoothed = np.array([np.inf, 1e3, 1e2, 1e1, 1.0, 1e-1, 1e-2, 1e-3])
    with np.errstate(invalid="ignore"):
        line = _decay._decay_line(smoothed, 1, FS, 1e-6)
    assert line is None


def test_an_unknown_onset_snr_is_not_warned_of() -> None:
    # A record whose squares overflowed has a peak and a noise that are both
    # infinite, and their ratio is NaN: nothing says the background hides
    # the direct sound, so nothing is warned of, as for an infinite one.
    ir = exponential_ir(1.0, 1.0)
    record = acoustics._Record(
        x=ir,
        size=ir.size,
        fs=FS,
        onset=_decay.Onset(0, 0, math.nan),
        offset=0.0,
        verdict=_decay.Verdict(),
        bank=None,
        time_reversed=False,
        onset_given=False,
    )
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        record.warn_onset()
    low = dataclasses.replace(record, onset=_decay.Onset(0, 0, 10.0))
    with pytest.warns(room.RoomAcousticsWarning, match="could not be told"):
        low.warn_onset()


def test_non_finite_limits_are_refused() -> None:
    ir = exponential_ir(1.0, 1.0)
    with pytest.raises(ValueError, match="'limits' must contain only finite"):
        room.room_parameters(ir, FS, limits=(float("nan"), 4000.0))
    with pytest.raises(ValueError, match="'limits' must contain only finite"):
        room.room_parameters(ir, FS, limits=(125.0, float("inf")))


def test_parameters_off_the_band_axis_are_refused() -> None:
    """Every per-band array is pinned to the band axis when the result is built.

    The ISO 3382 fiche takes its row count from ``t30`` and reads the other
    parameters at that row's index, so a parameter one entry short raises a
    bare index error out of the row builder and one entry long is dropped off
    the end of the table. The band axis is the silent one: with an extra band
    centre at the front of ``frequency`` the whole sheet still renders, and
    the boxed mid-frequency reverberation time, looked up by band centre and
    taken from ``t30`` at the index found, quotes the next band's decay time
    instead. The validity flags share the axis too, where the plot pairs bar
    with flag under a strict zip.
    """
    ir = multitone_ir(1.0, 3.0, [125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0])
    res = room.room_parameters(ir, FS)
    per_band = [f.name for f in dataclasses.fields(res) if f.name != "decay_filtering"]
    assert {"truncation_level", "bandwidth", "early_decay_span"} <= set(per_band)
    assert {"nonlinearity_t20", "nonlinearity_t30"} <= set(per_band)
    for field in per_band:
        band_axis = np.asarray(getattr(res, field))
        slipped = np.insert(band_axis, 0, band_axis[0])
        for value in (band_axis[:-1], slipped):
            with pytest.raises(ValueError, match=rf"'{field}'.*one value per band"):
                dataclasses.replace(res, **{field: value})


def test_decay_curve_halves_of_different_length_are_refused() -> None:
    """The curve is one sampled decay read off by position.

    ``times`` and ``levels`` are paired by index by every fit and by the plot,
    and the dataclass unpacks into two loose arrays that nothing re-pairs, so
    a truncated half is refused here rather than reported as a pair of shapes
    from inside whatever finally drew them.
    """
    curve = room.decay_curve(exponential_ir(1.0, 3.0), FS)
    truncated = curve.levels[:-1]
    with pytest.raises(ValueError, match=r"'levels'.*one value per sample"):
        dataclasses.replace(curve, levels=truncated)


def test_constant_noise_no_decay_is_finite_and_invalid() -> None:
    """A near-constant-noise 'IR' with no decay must not overflow.

    A barely-negative fitted slope (e.g. -1e-16 dB/s) would otherwise make
    the tail-compensation terms overflow to inf; a line that does not fall
    at least 1e-7 dB/s is no decay line, so nothing is cut and nothing is
    added. A record that ends at the level it starts at has no direct sound
    to find either, which is reported, and its broadband curve is that of a
    steady sound that stops, which is reported too, as is what its level
    would do to C80 were it background noise; an overflow would be raised as
    an error out of the block.
    """
    rng = np.random.default_rng(0)
    ir = rng.standard_normal(FS)  # stationary noise, no decay envelope
    with (
        pytest.warns(room.RoomAcousticsWarning, match="holds no decay"),
        pytest.warns(room.RoomAcousticsWarning, match="could not be told"),
        pytest.warns(
            room.RoomAcousticsWarning, match="holds nothing before its direct sound"
        ),
    ):
        res = room.room_parameters(ir, FS, limits=None)
    # No decay is measurable -> the T-parameters are NaN and flagged invalid.
    assert not bool(res.edt_valid[0])
    assert not bool(res.t20_valid[0])
    assert not bool(res.t30_valid[0])
    # Nothing overflowed to +/-inf (energy metrics stay finite).
    for arr in (res.edt, res.t20, res.t30, res.c50, res.c80, res.d50, res.ts):
        assert not np.any(np.isinf(arr))


def test_band_plot_uses_nominal_frequency_labels() -> None:
    """The per-band decay-time plot labels bars with nominal band centres.

    The categorical octave axis must read the IEC 61260 nominal centres
    (125, 250, 500, 1k, 2k, 4k), matching the nominal frequency table a
    report prints, not the exact base-ten filter centres (125.89..., 1.99526k).
    """
    pytest.importorskip("matplotlib")
    import matplotlib as mpl

    mpl.use("Agg")
    import matplotlib.pyplot as plt

    ir = multitone_ir(1.0, 3.0, [125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0])
    res = room.room_parameters(ir, FS)
    fig, ax = plt.subplots()
    try:
        res.plot(ax=ax)
        labels = [tick.get_text() for tick in ax.get_xticklabels()]
    finally:
        plt.close(fig)
    assert labels == ["125", "250", "500", "1k", "2k", "4k"]
