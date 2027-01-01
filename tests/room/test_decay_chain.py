#  Copyright (c) 2026. Jose Manuel Requena Plens
"""The decay analysis of an impulse response, against closed forms.

ISO 3382-1:2009 and ISO 3382-2:2008 print no worked example of the analysis
of an impulse response, so every number here is tested against a closed form
that does not come from the code under test:

- **A damped mode at the centre of a band**, ``sin(2 pi fc t + phi)
  10^(-3 t / T)``, decays 60 dB in T whatever the filter does to it, so T is
  the oracle of the decay times. ISO 3382-2:2008, 7.3 gives the product of
  bandwidth and decay time a filter can resolve: above 16 for the traditional
  forward analysis, above 4 with the time-reversal technique of its NOTE. The
  tolerance at each product covers the larger of the deviations measured in
  the two bands, the octave's: the one-third octave is inside it with room
  to spare (T20 1.62 % against 5 % at B T = 4, 0.01 % against 0.5 % at 16).
- **Two impulses**, 1 at the direct sound and 0.5 after 100 ms, split their
  energy 1 to 0.25 in every band: C80 = C50 = 20 lg 2 dB and D50 = 0.8
  (ISO 3382-1:2009, Equations (A.10) and (A.11)). The centre of gravity of
  what a band holds of them, Ts of Equation (A.13), follows from the
  autocorrelation of its filter, and is 20 ms where the two answers of the
  filter do not overlap.
- **A decaying tone** has its energy before and after any instant in closed
  form (the integral of ``sin^2(w t + phi) e^(-a t)``), which gives its
  clarity and its definition. The centre of gravity of what a band passes of
  it follows from its spectrum and the modulus of the filter's response.
- **An exponential decay**, analysed broadband: T20 = T30 = EDT = T,
  ``C_te = 10 lg(e^(13.8155 te / T) - 1)``, ``D50 = 1 - e^(-13.8155 0.05 / T)``
  and ``Ts = T / 13.8155``.

Where a test compares two runs of the library (a record against the same
record with zeros after it, a draw with noise against the draw without), the
claim is the invariance, and the docstring of the test says so.
"""

from __future__ import annotations

import dataclasses
import math
import warnings

import numpy as np
import pytest
from scipy import signal
from signal_contract import assert_same

from phonometry import room
from phonometry.filters import OctaveFilterBank
from phonometry.io import Signal
from phonometry.room import _decay, acoustics
from phonometry.room._shared import BandBank
from phonometry.room._untailed import Shift, UntailedBand, untailed_text

FS = 48000
#: 6 ln 10: an energy that falls as exp(-A60 t / T) falls 60 dB in T seconds.
A60 = 6.0 * math.log(10.0)
#: The octave ratio of IEC 61260-1:2014, 10^(3/10).
G = 10.0**0.3

#: (fraction, limits that hold the one band, its exact centre, its bandwidth
#: as ISO 3382-1:2009, 7.1 prints it: 0.71 fc and 0.23 fc).
OCTAVE_125 = (1, (120.0, 130.0), 1000.0 * G**-3, 0.71 * 1000.0 * G**-3)
THIRD_100 = (3, (99.0, 101.0), 100.0, 23.0)
BANDS = [OCTAVE_125, THIRD_100]
BAND_IDS = ["125 Hz octave", "100 Hz third"]

Band = tuple[int, tuple[float, float], float, float]


def damped_mode(
    fc: float, t60: float, phase: float, *, pre_s: float = 0.05, seconds: float = 0.0
) -> np.ndarray:
    """A tone at ``fc`` whose energy falls 60 dB in ``t60``, after silence."""
    n = round(max(seconds, 3.0 * t60, 0.5) * FS)
    t = np.arange(n) / FS
    tone = np.sin(2.0 * np.pi * fc * t + phase) * 10.0 ** (-3.0 * t / t60)
    return np.concatenate([np.zeros(round(pre_s * FS)), tone])


def decaying_noise(
    t60: float, seconds: float, seed: int, *, pre_s: float = 0.0, fs: int = FS
) -> np.ndarray:
    """Gaussian noise whose energy falls 60 dB in ``t60``, after silence."""
    rng = np.random.default_rng(seed)
    n = round(seconds * fs)
    decay = rng.standard_normal(n) * 10.0 ** (-3.0 * np.arange(n) / fs / t60)
    return np.concatenate([np.zeros(round(pre_s * fs)), decay])


def exponential(t60: float, seconds: float) -> np.ndarray:
    """A response whose squared samples are exactly exp(-A60 t / t60)."""
    t = np.arange(round(seconds * FS)) / FS
    return np.asarray(np.exp(-0.5 * A60 * t / t60))


def tone_energy(fc: float, t60: float, phase: float, t: float) -> float:
    """Energy of ``sin(w t + phase) e^(-a t / 2)`` from 0 to ``t``, in closed form."""
    a, w = A60 / t60, 2.0 * np.pi * fc

    def antiderivative(u: float) -> float:
        swing = -a * math.cos(2 * w * u + 2 * phase) + 2 * w * math.sin(
            2 * w * u + 2 * phase
        )
        return -math.exp(-a * u) / (2 * a) - 0.5 * math.exp(-a * u) * swing / (
            a * a + 4 * w * w
        )

    return antiderivative(t) - antiderivative(0.0)


def band_impulse(limits: tuple[float, float], fraction: int) -> np.ndarray:
    """The impulse response of the one band filter in ``limits``, rung out."""
    bank = BandBank(FS, limits, fraction)
    trail = math.ceil(60.0 / float(bank.bandwidths[0]) * FS)
    return bank.filter(0, np.ones(1), lead=bank.pad(0), trail=trail)


def pair_centre_s(g: np.ndarray, lag: int, amplitude: float) -> float:
    """Centre of gravity of 1 and ``amplitude``, ``lag`` samples later, in a band.

    With r the autocorrelation of the filter g, the pair holds
    (1 + a²) r(0) + 2 a r(d) in the band: r(0) at the first impulse, a² r(0)
    at the second, and the product of the two answers midway between them.
    """
    r0 = float(np.dot(g, g))
    rd = float(np.dot(g[:-lag], g[lag:]))
    a, spacing_s = amplitude, lag / FS
    moment = a * a * r0 * spacing_s + 2.0 * a * rd * 0.5 * spacing_s
    return moment / ((1.0 + a * a) * r0 + 2.0 * a * rd)


def spectral_centre_s(x: np.ndarray, g: np.ndarray) -> float:
    """Centre of gravity of the squared response of a band, from the spectra.

    The band signal filtered with the modulus of the filter's response and no
    phase has the spectrum |H| X, and the first moment of its square is
    sum |H|² Re(conj(X) D) by Parseval's theorem, with D the transform of
    n x[n].
    """
    size = 2 * (x.size + g.size)
    spectrum = np.fft.rfft(x, size)
    moment = np.fft.rfft(np.arange(x.size) * x, size)
    weight = 2.0 * np.abs(np.fft.rfft(g, size)) ** 2
    weight[[0, -1]] *= 0.5
    energy = float(np.sum(weight * np.abs(spectrum) ** 2))
    return float(np.sum(weight * np.real(np.conj(spectrum) * moment))) / energy / FS


def worst_error_percent(values: list[float], truth: float) -> float:
    """The relative error, in percent, furthest from zero."""
    errors = [100.0 * (value / truth - 1.0) for value in values]
    return max(errors, key=abs)


# ---------------------------------------------------------------------------
# T20, T30 and EDT of a damped mode (ISO 3382-2:2008, 7.3 and its NOTE)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("band", BANDS, ids=BAND_IDS)
@pytest.mark.parametrize(
    ("product", "t20_percent", "t30_percent"),
    [(4.0, 5.0, 2.5), (5.0, 1.5, 1.0), (8.0, 1.0, 0.5), (16.0, 0.5, 0.5)],
)
def test_time_reversed_analysis_reads_a_mode_from_bt_4(
    band: Band, product: float, t20_percent: float, t30_percent: float
) -> None:
    """The default analysis is reliable from B T > 4 (ISO 3382-2:2008, 7.3 NOTE).

    Measured, worst of the two phases, octave and third: T20 +3.72 % and
    +1.62 % at B T = 4, +0.97 % and +0.42 % at 5, +0.39 % and +0.04 % at 8,
    +0.13 % and +0.01 % at 16; T30 +1.85 % and +0.76 % at 4, +0.47 % and
    +0.22 % at 5.
    """
    fraction, limits, fc, bandwidth = band
    t60 = product / bandwidth
    results = [
        room.room_parameters(
            damped_mode(fc, t60, phase), FS, limits=limits, fraction=fraction
        )
        for phase in (0.0, np.pi / 2)
    ]
    t20 = worst_error_percent([float(r.t20[0]) for r in results], t60)
    t30 = worst_error_percent([float(r.t30[0]) for r in results], t60)
    assert abs(t20) < t20_percent
    assert abs(t30) < t30_percent
    assert all(r.decay_filtering == "time_reversed" for r in results)
    assert all(bool(r.t20_valid[0]) and bool(r.t30_valid[0]) for r in results)


@pytest.mark.parametrize("band", BANDS, ids=BAND_IDS)
def test_forward_analysis_is_the_traditional_one(band: Band) -> None:
    """``decay_filtering="forward"`` needs B T > 16 (ISO 3382-2:2008, 7.3).

    At B T = 16 it reads the mode within 2 % (measured +1.18 % and +0.51 %);
    at B T = 5 the ringing of the filter is what it reads, more than 25 % long
    (measured +62.5 % and +29.2 %), and the result says so.
    """
    fraction, limits, fc, bandwidth = band
    for phase in (0.0, np.pi / 2):
        resolved = room.room_parameters(
            damped_mode(fc, 16.0 / bandwidth, phase),
            FS,
            limits=limits,
            fraction=fraction,
            decay_filtering="forward",
        )
        assert resolved.t20[0] == pytest.approx(16.0 / bandwidth, rel=0.02)
        assert resolved.decay_filtering == "forward"
    t60 = 5.0 / bandwidth
    short = damped_mode(fc, t60, 0.0)
    with pytest.warns(
        room.RoomAcousticsWarning,
        match=r"not above the 16 .* decay_filtering='time_reversed' is reliable",
    ):
        smeared = room.room_parameters(
            short, FS, limits=limits, fraction=fraction, decay_filtering="forward"
        )
    assert smeared.t20[0] > 1.25 * t60
    assert not bool(smeared.t20_valid[0])


@pytest.mark.parametrize("band", BANDS, ids=BAND_IDS)
def test_a_mode_below_bt_4_is_reported(band: Band) -> None:
    """Under B T = 4 not even the time-reversed analysis resolves the decay."""
    fraction, limits, fc, bandwidth = band
    ir = damped_mode(fc, 2.0 / bandwidth, 0.0)
    with pytest.warns(
        room.RoomAcousticsWarning, match=r"not above the 4 .* time-reversed analysis"
    ):
        result = room.room_parameters(ir, FS, limits=limits, fraction=fraction)
    assert not bool(result.t20_valid[0])
    assert not bool(result.t30_valid[0])


@pytest.mark.parametrize("band", BANDS, ids=BAND_IDS)
@pytest.mark.parametrize(("product", "percent"), [(8.0, 2.5), (16.0, 1.0)])
def test_early_decay_time_of_a_mode(band: Band, product: float, percent: float) -> None:
    """EDT of a straight decay is T (ISO 3382-1:2009, A.2.2).

    Measured, worst of the two phases, octave and third: +1.68 % and +0.11 %
    at B T = 8, +0.05 % and +0.05 % at 16.
    """
    fraction, limits, fc, bandwidth = band
    t60 = product / bandwidth
    edt = [
        float(
            room.room_parameters(
                damped_mode(fc, t60, phase), FS, limits=limits, fraction=fraction
            ).edt[0]
        )
        for phase in (0.0, np.pi / 2)
    ]
    assert abs(worst_error_percent(edt, t60)) < percent


# ---------------------------------------------------------------------------
# Clarity, definition and centre time (ISO 3382-1:2009, A.2.3 and A.3.4)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("limits", "fraction", "ts_ms"),
    [
        ((60.0, 66.0), 1, 19.879884),
        ((120.0, 130.0), 1, 20.010197),
        ((990.0, 1010.0), 1, 20.000000),
        ((99.0, 101.0), 3, 21.326018),
    ],
    ids=["63 Hz octave", "125 Hz octave", "1 kHz octave", "100 Hz third"],
)
@pytest.mark.parametrize("start", [2400, 48], ids=["50 ms in", "1 ms in"])
@pytest.mark.parametrize("offset", [0, 1, 5, 7])
def test_two_impulses_split_their_energy_exactly(
    limits: tuple[float, float], fraction: int, ts_ms: float, start: int, offset: int
) -> None:
    """1 at the onset and 0.5 after 100 ms: C = 20 lg 2 dB, D50 = 0.8, and Ts.

    The early part is cut from the broadband response and filtered alone, so
    no band filter moves energy across the limit (ISO 3382-1:2009, A.3.4). The
    pair is also placed off the grid the bank decimates the low bands on, and
    1 ms after the record starts, where the 1 ms the integrals open before the
    onset is all the record holds. Measured: 6.0206 dB and 0.80000 in every
    case. Ts is the centre of gravity of what the band holds of the pair
    (:func:`pair_centre_s`), 20 ms where the two answers of the filter do not
    overlap and 21.33 ms in the 100 Hz third, where they do: exact to 1e-14 s.
    """
    ir = np.zeros(round(1.5 * FS))
    ir[start + offset] = 1.0
    ir[start + offset + round(0.1 * FS)] = 0.5
    result = room.room_parameters(ir, FS, limits=limits, fraction=fraction)
    exact = 20.0 * math.log10(2.0)
    assert result.c80[0] == pytest.approx(exact, abs=1e-3)
    assert result.c50[0] == pytest.approx(exact, abs=1e-3)
    assert result.d50[0] == pytest.approx(0.8, abs=1e-4)
    exact_ts = pair_centre_s(band_impulse(limits, fraction), round(0.1 * FS), 0.5)
    assert exact_ts == pytest.approx(ts_ms * 1e-3, abs=1e-9)
    assert result.ts[0] == pytest.approx(exact_ts, abs=1e-9)
    # Two impulses are no decay: there is no line to fit, so no decay time.
    assert np.isnan(result.t20[0])
    assert np.isnan(result.t30[0])
    assert not bool(result.edt_valid[0])


@pytest.mark.parametrize("band", BANDS, ids=BAND_IDS)
@pytest.mark.parametrize("sign", [1.0, -1.0], ids=["alike", "opposed"])
@pytest.mark.parametrize(
    "spacing_ms", [1.0, 2.0, 3.0, 4.0, 5.0, 8.0, 10.0, 15.0, 20.0, 40.0]
)
def test_two_equal_impulses_read_half_their_distance(
    spacing_ms: float, sign: float, band: Band
) -> None:
    """Ts of two equal impulses d apart is d / 2 in every band, of either sign.

    Their squared response is symmetrical about the middle whatever their two
    answers do to each other in the filter, so its centre of gravity (ISO
    3382-1:2009, Equation (A.13)) is there: within 1e-16 s. 4.1.0
    read the filtered band with its delay in it: 59.2 ms and 59.8 ms in the
    100 Hz third for 5 ms and 15 ms apart, and 15.1 ms in the 125 Hz octave for
    4 ms. The area under the curve of the response windowed before the filter
    is no centre of gravity of the band either: it gives 103.6 ms, 36.9 ms and
    8.6 ms there, where the two answers nearly cancel and the energy that area
    is divided by is small.
    """
    fraction, limits, _, _ = band
    lag = round(spacing_ms * 1e-3 * FS)
    ir = np.zeros(round(1.5 * FS))
    ir[2400] = 1.0
    ir[2400 + lag] = sign
    result = room.room_parameters(ir, FS, limits=limits, fraction=fraction)
    assert result.ts[0] == pytest.approx(0.5 * lag / FS, abs=1e-9)


def opposed_pair(amplitude: float) -> np.ndarray:
    """1 and, 10 ms later, minus ``amplitude``: one period of 100 Hz apart."""
    ir = np.zeros(round(1.5 * FS))
    ir[2400] = 1.0
    ir[2400 + round(0.01 * FS)] = -amplitude
    return ir


@pytest.mark.parametrize("decay_filtering", ["time_reversed", "forward"])
@pytest.mark.parametrize(
    ("amplitude", "ts_ms"), [(0.5, -5.9), (0.88, -1.3), (0.89, -0.8), (0.95, 2.3)]
)
def test_a_centre_time_before_its_integral_opens_is_told_and_kept(
    amplitude: float, ts_ms: float, decay_filtering: str
) -> None:
    """Ts of two arrivals that nearly cancel in the band lies before them.

    With r the autocorrelation of the filter at the lag d of the two, the
    centre of gravity of 1 and -a is a d (a - r)/(1 + a^2 - 2 a r), which is
    under zero for a < r. Here r is that of a Butterworth band of sixth order
    between the edges of the third at 100 Hz, |H|^2 = 1/(1 + ((f^2 - fc^2)/(B f))^12),
    integrated over f. The integral of Ts opens 1 ms before the direct sound: a
    value earlier than that is named in a warning, and it is given either way.
    """
    f = np.linspace(20.0, 500.0, 200_000)
    width = 100.0 * (G ** (1.0 / 6.0) - G ** (-1.0 / 6.0))
    power = 1.0 / (1.0 + ((f * f - 1e4) / (width * f)) ** 12)
    r = float(np.sum(power * np.cos(2.0 * np.pi * f * 0.01)) / np.sum(power))
    held = 1.0 + amplitude**2 - 2.0 * amplitude * r
    gravity = amplitude * 0.01 * (amplitude - r) / held
    assert 1000.0 * gravity == pytest.approx(ts_ms, abs=0.06)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        result = room.room_parameters(
            opposed_pair(amplitude),
            FS,
            limits=(99.0, 101.0),
            fraction=3,
            decay_filtering=decay_filtering,
        )
    assert result.ts[0] == pytest.approx(gravity, abs=5e-5)
    named = [
        str(warning.message)
        for warning in caught
        if "Ts in the 100 Hz band is" in str(warning.message)
    ]
    assert len(named) == (gravity < -1e-3)
    assert all(f"is {1000.0 * gravity:.1f} ms" in text for text in named)


@pytest.mark.parametrize(
    ("ts", "told"),
    [(-0.001, False), (math.nextafter(-0.001, -1.0), False), (-0.001001, True)],
    ids=["on the limit", "one bit under it", "a microsecond under it"],
)
def test_a_centre_time_on_the_limit_is_not_told(
    monkeypatch: pytest.MonkeyPatch, ts: float, *, told: bool
) -> None:
    """Where the integral of Ts opens, 1 ms before the direct sound, is not before it.

    Ts is the ratio of two sums, and its last bit is theirs and not of the band: the
    value is settled to be compared with the limit, and given as it is.
    """
    monkeypatch.setattr(_decay, "_centre_time", lambda *_, **__: ts)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        result = room.room_parameters(
            opposed_pair(0.5), FS, limits=(99.0, 101.0), fraction=3
        )
    assert result.ts.tolist() == [ts]
    assert any("Ts in the 100 Hz" in str(w.message) for w in caught) is told


def test_the_centre_times_before_their_integral_opens_are_told_once() -> None:
    """One message names the lowest band and counts the others.

    Opposed and 10 ms apart, one period of 100 Hz and two of 200 Hz, the two
    arrivals cancel in part in those two thirds and not in the four others of
    the range (:func:`pair_centre_s`).
    """
    centres = 1000.0 * G ** (np.arange(-11, -5) / 3.0)
    exact = np.array(
        [
            pair_centre_s(
                band_impulse((0.99 * centre, 1.01 * centre), 3), round(0.01 * FS), -0.5
            )
            for centre in centres
        ]
    )
    assert np.flatnonzero(exact < -1e-3).tolist() == [1, 4]
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        result = room.room_parameters(
            opposed_pair(0.5), FS, limits=(75.0, 255.0), fraction=3
        )
    np.testing.assert_allclose(result.ts, exact, atol=1e-8)
    texts = [str(w.message) for w in caught if "Ts in the" in str(w.message)]
    assert len(texts) == 1
    assert texts[0].startswith(
        "Ts in the 100 Hz band is -5.9 ms: it lies before its integral opens, 1 ms "
        "ahead of the direct sound (ISO 3382-1:2009, A.2.3). So does that of 1 more "
        "band. That is earlier than any arrival counted in it: the band filter "
        "spreads each arrival to both sides of its instant"
    )


@pytest.mark.parametrize("band", BANDS, ids=BAND_IDS)
def test_a_band_whose_arrivals_cancel_has_its_centre_before_the_start(
    band: Band,
) -> None:
    """Ts is negative where a reflection takes the direct sound out of the band.

    1 at the onset and 0.5 half a period of the band centre later. The two
    answers of the filter are opposed, and the product of the two, midway
    between them, takes more out of the band than the second puts in after it:
    the centre of gravity of what is left (:func:`pair_centre_s`) lies 1.14 ms
    before the first in the 125 Hz octave and 4.34 ms in the 100 Hz third. The
    result gives it as it is, to 1e-9 s, and names the band: the integral opens
    1 ms before the first.
    """
    fraction, limits, fc, _ = band
    lag = round(0.5 * FS / fc)
    ir = np.zeros(round(1.5 * FS))
    ir[2400] = 1.0
    ir[2400 + lag] = 0.5
    exact = pair_centre_s(band_impulse(limits, fraction), lag, 0.5)
    assert exact < -0.001
    with pytest.warns(
        room.RoomAcousticsWarning, match=rf"^Ts in the .* is {1000.0 * exact:.1f} ms"
    ):
        result = room.room_parameters(ir, FS, limits=limits, fraction=fraction)
    assert result.ts[0] == pytest.approx(exact, abs=1e-9)


@pytest.mark.parametrize("fraction", [1, 3], ids=["octaves", "one-third octaves"])
def test_a_lone_impulse_has_its_centre_at_its_own_instant(fraction: int) -> None:
    """Ts of one impulse is 0 in every band: no delay of a filter is left in it.

    "Filters create signal delays" (ISO 3382-1:2009, A.3.4), and the 100 Hz
    third delays the centre of an impulse by 64 ms.
    """
    ir = np.zeros(round(1.5 * FS))
    ir[2400] = 1.0
    result = room.room_parameters(ir, FS, limits=(50.0, 10000.0), fraction=fraction)
    np.testing.assert_allclose(result.ts, 0.0, atol=1e-9)


@pytest.mark.parametrize(
    ("band", "t60", "c80_db", "c50_db", "d50", "later_ms"),
    [
        (OCTAVE_125, 0.3, 0.05, 0.12, 0.003, 1.3),
        (THIRD_100, 2.0, 0.5, 1.0, 0.05, 4.7),
    ],
    ids=BAND_IDS,
)
@pytest.mark.parametrize("phase", [0.0, np.pi / 4, np.pi / 2])
def test_a_decaying_tone_against_its_own_energy_split(
    band: Band,
    t60: float,
    c80_db: float,
    c50_db: float,
    d50: float,
    later_ms: float,
    phase: float,
) -> None:
    """C80, C50, D50 and Ts of a tone at the band centre, in closed form.

    The start is given, since this is about the windows: a sine that starts
    at a zero crossing reaches the threshold of the onset rule some samples
    late. The early part of a tone cut at 50 ms or 80 ms is wider than the
    tone, and a filter as narrow as the 100 Hz third passes less of it, which
    is the deviation measured: C80 -0.013 dB and C50 -0.054 dB in the octave,
    -0.34 dB and -0.74 dB in the third (D50 -0.034). The centre time is that
    of what the band passes of the tone, exact to 1e-4 ms. It lies after the
    centre of the unfiltered tone for the same reason: the band passes less of
    the onset, 1.21 ms later in the octave and 4.57 ms in the third.
    """
    fraction, limits, fc, _ = band
    ir = damped_mode(fc, t60, phase, seconds=4.0 * t60)
    result = room.room_parameters(
        ir, FS, limits=limits, fraction=fraction, onset_time_s=0.05
    )
    total = tone_energy(fc, t60, phase, 50.0 * t60)
    for limit, value, tolerance in (
        (0.080, result.c80[0], c80_db),
        (0.050, result.c50[0], c50_db),
    ):
        early = tone_energy(fc, t60, phase, limit)
        expected = 10.0 * math.log10(early / (total - early))
        assert value == pytest.approx(expected, abs=tolerance)
    assert result.d50[0] == pytest.approx(
        tone_energy(fc, t60, phase, 0.050) / total, abs=d50
    )
    t = np.arange(round(8.0 * t60 * FS)) / FS
    power = (np.sin(2.0 * np.pi * fc * t + phase) * np.exp(-0.5 * A60 * t / t60)) ** 2
    held = spectral_centre_s(ir[round(0.05 * FS) :], band_impulse(limits, fraction))
    assert result.ts[0] == pytest.approx(held, abs=1e-6)
    later = 1000.0 * (result.ts[0] - float(np.sum(t * power) / np.sum(power)))
    assert 0.0 < later < later_ms


@pytest.mark.parametrize("t60", [1.0, 0.3])
def test_broadband_exponential_closed_forms(t60: float) -> None:
    """``limits=None`` on an exponential: every parameter in closed form.

    Measured at T = 1 s: T20, T30 and EDT 1.000000 s, C80 3.0534 dB, C50
    -0.0206 dB, D50 0.49881 and Ts 72.372 ms, which is the 72.382 ms of the
    continuous decay less half a sample.
    """
    result = room.room_parameters(exponential(t60, 3.0 * t60), FS, limits=None)
    assert result.frequencies is None
    for times in (result.t20, result.t30, result.edt):
        assert times[0] == pytest.approx(t60, rel=1e-5)
    assert result.c80[0] == pytest.approx(
        10.0 * math.log10(math.exp(A60 * 0.080 / t60) - 1.0), abs=1e-3
    )
    assert result.c50[0] == pytest.approx(
        10.0 * math.log10(math.exp(A60 * 0.050 / t60) - 1.0), abs=1e-3
    )
    assert result.d50[0] == pytest.approx(1.0 - math.exp(-A60 * 0.050 / t60), abs=1e-4)
    assert result.ts[0] == pytest.approx(t60 / A60, abs=2e-5)
    assert math.isinf(float(np.asarray(result.bandwidth)[0]))
    assert bool(result.edt_valid[0] and result.t20_valid[0] and result.t30_valid[0])


# ---------------------------------------------------------------------------
# Background noise (ISO 3382-1:2009, 5.3.3)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("limits", "fraction"),
    [((990.0, 1010.0), 1), ((99.0, 101.0), 3)],
    ids=["1 kHz octave", "100 Hz third"],
)
def test_noise_46_and_54_db_down_moves_the_mean_within_the_tolerance(
    limits: tuple[float, float], fraction: int
) -> None:
    """Noise 46 dB and 54 dB under the peak of a band leaves the mean in place.

    Thirty draws of decaying noise (T = 1 s) with stationary noise added at a
    band dynamic range of 46 dB and of 54 dB; the error of each draw is taken
    against the same draw without noise, so what is measured is what the
    truncation, the tail and the noise subtraction leave. Measured means,
    octave and third: T20 at 46 dB +0.21 % and -0.34 %, T30 at 54 dB +0.06 %
    and +0.03 %, C80 at 46 dB -0.006 dB and +0.016 dB, Ts +0.03 ms and
    -0.13 ms. At 54 dB the tail starts within 10 dB of the -35 dB that T30
    reaches in 8 of the 30 draws of the octave, which are NaN.
    """
    fs, t60, pre_s = 16000, 1.0, 0.1
    bank = OctaveFilterBank(fs, fraction=fraction, order=6, limits=list(limits))
    pre = round(pre_s * fs)
    errors: dict[tuple[str, float], list[float]] = {}
    for draw in range(30):
        clean = decaying_noise(t60, 3.0, 77 * draw + 3, pre_s=pre_s, fs=fs)
        noise = np.random.default_rng(1000 + draw).standard_normal(clean.size)
        band_peak = float(np.max(np.square(bank.filter(clean, sigbands=True).bands[0])))
        band_noise = float(
            np.mean(np.square(bank.filter(noise, sigbands=True).bands[0][pre:]))
        )
        reference = room.room_parameters(
            clean, fs, limits=limits, fraction=fraction, onset_time_s=pre_s
        )
        for dynamic_range in (46.0, 54.0):
            gain = math.sqrt(band_peak / band_noise * 10.0 ** (-dynamic_range / 10.0))
            noisy = room.room_parameters(
                clean + gain * noise,
                fs,
                limits=limits,
                fraction=fraction,
                onset_time_s=pre_s,
            )
            for name in ("t20", "t30"):
                ratio = float(getattr(noisy, name)[0] / getattr(reference, name)[0])
                errors.setdefault((name, dynamic_range), []).append(100 * (ratio - 1))
            errors.setdefault(("c80", dynamic_range), []).append(
                float(noisy.c80[0] - reference.c80[0])
            )
            errors.setdefault(("ts", dynamic_range), []).append(
                1e3 * float(noisy.ts[0] - reference.ts[0])
            )

    def mean(name: str, dynamic_range: float, *, at_least: int) -> float:
        values = np.array(errors[name, dynamic_range])
        finite = values[np.isfinite(values)]
        assert finite.size >= at_least
        return float(np.mean(finite))

    assert abs(mean("t20", 46.0, at_least=25)) < 1.5
    assert abs(mean("t30", 54.0, at_least=20)) < 1.5
    assert abs(mean("c80", 46.0, at_least=30)) < 0.05
    assert abs(mean("ts", 46.0, at_least=30)) < 0.3


def _decay_on_a_floor(floor_db: float) -> tuple[np.ndarray, float]:
    """A record whose squared samples are exp(-A60 t) plus a constant floor.

    Three seconds of a 1 s decay from 0 dB, on a floor ``floor_db`` under it,
    and the first moment of the whole of it in closed form: with a = A60,
    N the floor and D the length, ((1 - e^(-a D) (1 + a D)) / a^2 +
    N D^2 / 2) over ((1 - e^(-a D)) / a + N D).
    """
    seconds, floor = 3.0, 10.0 ** (floor_db / 10.0)
    t = np.arange(round(seconds * FS)) / FS
    record = np.sqrt(np.exp(-A60 * t) + floor)
    moment = (1.0 - math.exp(-A60 * seconds) * (1.0 + A60 * seconds)) / A60**2
    energy = (1.0 - math.exp(-A60 * seconds)) / A60
    whole = (moment + floor * seconds**2 / 2.0) / (energy + floor * seconds)
    return np.asarray(record), whole


def test_a_sliver_of_a_decay_gives_no_decay_line() -> None:
    """A line is fitted only where the response falls 0.5 dB along it.

    The decay line runs from 5 dB under the smoothed peak to 10 dB over the
    noise (ISO 3382-1:2009, 5.3.3: "a representative part of the squared
    impulse response"). With the floor 15.5 dB under the start of the decay
    that part is 0.3 dB deep, which is no part to read a slope from: no line
    is taken, nothing is truncated and the centre time is the first moment
    of the whole record, 0.8415 s in closed form (measured 0.841480 s
    against 0.841542 s). With the floor at 17 dB the part is 1.8 dB deep, the
    line is taken and the centre time is the decay's own, T / 13.8155 =
    72.4 ms, within 2 ms (measured 73.99 ms), on a tail the result reports.
    """
    record, whole = _decay_on_a_floor(-15.5)
    # The record starts at its sound, so its floor cannot be told from a
    # background, and the result says what C80 would be were it one.
    with pytest.warns(
        room.RoomAcousticsWarning, match="holds nothing before its direct sound"
    ):
        result = room.room_parameters(record, FS, limits=None)
    assert result.truncation_level[0] == math.inf
    assert np.isnan(result.t20[0])
    assert result.ts[0] == pytest.approx(whole, abs=2e-4)

    record, whole = _decay_on_a_floor(-17.0)
    with pytest.warns(room.RoomAcousticsWarning, match="rest on an extrapolated tail"):
        result = room.room_parameters(record, FS, limits=None)
    assert result.truncation_level[0] == pytest.approx(-17.0, abs=0.1)
    assert result.ts[0] == pytest.approx(1.0 / A60, abs=2e-3)
    assert result.ts[0] < 0.2 * whole


@pytest.mark.parametrize(
    ("limits", "fraction"),
    [((99.0, 101.0), 3), ((990.0, 1010.0), 1), (None, 1)],
    ids=["100 Hz third", "1 kHz octave", "broadband"],
)
def test_zeros_after_the_record_change_nothing_but_its_tail(
    limits: tuple[float, float] | None, fraction: int
) -> None:
    """Zeros after the last sample are digital silence, not background noise.

    Version 4.1.0 read the zeros as noise and reported an infinite dynamic
    range. Invariance, every field to the bit: 15 zeros after the record
    change nothing, and 16 give what 3 s of them give.

    At least 16 zeros also say that the record was recorded whole, so its
    C50, C80, D50 and Ts are those of its samples, without the tail that
    continues the decay line past the last one; every other field is the
    record's to the bit. This record decays to its last sample, and that
    tail lies some 180 dB under the energy of each band (measured: 179.7 dB
    to 180.6 dB). It is under half a step of the late energies, so C and D
    keep every bit. Its first moment, at some 3 s against a centre time
    under 0.1 s, is under one step of the first moment of the band (three
    quarters of one in the 100 Hz third, measured). Ts can then move by that
    step carried through the division, ``ts * eps``, and by the rounding of
    the quotient, one step of ``ts``. Whether it moves depends on how the
    platform rounds the sums: by one step on the Linux and macOS runners of
    the CI, and without the AVX2 kernels of numpy, by none with them.
    """
    ir = decaying_noise(1.0, 3.0, 1, pre_s=0.02)

    def padded(zeros: int) -> room.RoomAcousticsResult:
        record = np.concatenate([ir, np.zeros(zeros)])
        return room.room_parameters(record, FS, limits=limits, fraction=fraction)

    result = room.room_parameters(ir, FS, limits=limits, fraction=fraction)
    assert_same(padded(15), result)
    whole = padded(3 * FS)
    assert_same(padded(16), whole)
    for field in dataclasses.fields(whole):
        if field.name != "ts":
            assert_same(
                getattr(whole, field.name),
                getattr(result, field.name),
                f"result.{field.name}",
            )
    step = result.ts * np.finfo(np.float64).eps + np.spacing(result.ts)
    assert np.all(np.abs(whole.ts - result.ts) <= step)
    assert np.all(np.isfinite(result.dynamic_range))


def _advised(
    x: np.ndarray,
    limits: tuple[float, float] | None,
    fraction: int = 1,
    onset_time_s: float | None = None,
) -> tuple[room.RoomAcousticsResult, list[str]]:
    """The parameters of ``x``, and the text of every advisory given of them."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        result = room.room_parameters(
            x, FS, limits=limits, fraction=fraction, onset_time_s=onset_time_s
        )
    assert all(item.category is room.RoomAcousticsWarning for item in caught)
    return result, [str(item.message) for item in caught]


def _cut_record() -> np.ndarray:
    """Decaying noise (T = 1 s) after 10 ms of silence, noise some 70 dB down."""
    rng = np.random.default_rng(3)
    n = 3 * FS
    decay = rng.standard_normal(n) * 10.0 ** (-3.0 * np.arange(n) / FS)
    base = np.concatenate([np.zeros(480), decay])
    return np.asarray(base + 0.3e-3 * rng.standard_normal(base.size))


#: What an advisory says of a record that ends over the background it holds
#: before its direct sound: of the band it names, and of a band with no line.
NOT_SHOWN = "so the level this decay meets is not shown to be background noise"
NO_FINAL_LEVEL = "it does not show the final background level of the band"


@pytest.mark.parametrize(
    ("limits", "fraction", "cuts"),
    [
        (
            (99.0, 101.0),
            3,
            (
                (
                    0.3,
                    ("stands 7 dB above", "where nothing of the band stands over it"),
                ),
                (0.5, ("stands 22 dB above", "where C80 is 1 dB off")),
            ),
        ),
        (
            (990.0, 1010.0),
            1,
            (
                (0.3, ("under 15 dB of decay no tail is added",)),
                (0.5, ("rest on an extrapolated tail",)),
            ),
        ),
    ],
    ids=["100 Hz third", "1 kHz octave"],
)
def test_a_record_cut_during_the_decay_gives_no_time_it_cannot_hold(
    limits: tuple[float, float],
    fraction: int,
    cuts: tuple[tuple[float, tuple[str, ...]], ...],
) -> None:
    """A decay time whose range reaches the extrapolated tail is NaN.

    A record of a 1 s decay cut 0.3 s, 0.5 s and 0.75 s after the direct
    sound holds 18 dB, 30 dB and 45 dB of it. T20 and T30 are NaN at the
    first two and T30 at the third, where T20 stays within 1.5 % of what the
    whole record gives (measured 1.0236 s against 1.0166 s in the third and
    0.9922 s against 0.9919 s in the octave). Where a line could be fitted
    and the band decays less than 30 dB before the cut, C, D and Ts rest on
    the tail and the result says so; under 15 dB, as the octave does 0.3 s
    in (8 dB), no tail is added and they are read from the samples up to the
    cut, which the result says too. The third shows no line at the first two
    and is read whole: C80 4.30 dB and 4.11 dB and Ts 76.9 ms and 80.8 ms for
    the 4.10 dB and 81.1 ms of the whole record.

    The record holds a background before its direct sound and ends over it, so
    it does not show the final background level that ISO 3382-1:2009, 4.2.2.3
    asks of it, and the one warning says so of the level the band with no line
    ends at. The decay of the band with a line has met no level at the cut, so
    there is none to doubt.
    """
    record = _cut_record()
    whole = room.room_parameters(record, FS, limits=limits, fraction=fraction)
    for seconds, said in cuts:
        cut = record[: 480 + round(seconds * FS)]
        result, (text,) = _advised(cut, limits, fraction)
        for part in said:
            assert part in text
        assert NOT_SHOWN not in text
        if fraction == 3:
            assert NO_FINAL_LEVEL in text
            assert result.c80[0] == pytest.approx(
                {0.3: 4.2965, 0.5: 4.1063}[seconds], abs=1e-3
            )
            assert result.ts[0] == pytest.approx(
                {0.3: 0.0769, 0.5: 0.0808}[seconds], abs=1e-4
            )
            assert whole.c80[0] == pytest.approx(4.098, abs=2e-3)
            assert whole.ts[0] == pytest.approx(0.0811, abs=1e-4)
        assert np.isnan(result.t20[0])
        assert np.isnan(result.t30[0])
        assert not bool(result.t20_valid[0])
    result = room.room_parameters(
        record[: 480 + round(0.75 * FS)], FS, limits=limits, fraction=fraction
    )
    assert np.isnan(result.t30[0])
    assert result.t20[0] == pytest.approx(float(whole.t20[0]), rel=0.015)


def test_a_band_that_decays_under_fifteen_decibels_adds_no_tail() -> None:
    """Under 15 dB of decay C, D and Ts are read from the samples, no tail added.

    ISO 3382-1:2009, 5.3.3, Equation (3), continues a decay cut at its noise
    by the line fitted to it, and A.3.4 and A.3.5 read C and Ts from the
    whole decay; a line through less than 15 dB of a decay, from 5 dB under
    its peak, is too short to carry a tail of 10 % or more of its energy.
    The 1 kHz octave of a 1 s decay cut 0.3 s after its direct sound
    falls 8 dB, and with the tail read C80 1.26 dB and Ts 138 ms for the
    3.28 dB and 71 ms of the whole record. Without it they read 3.49 dB and
    66 ms, within the just noticeable differences of Table A.1 (1 dB and
    10 ms). Cut 0.5 s in, the band falls 28 dB, keeps its tail and reads
    3.27 dB and 71.3 ms.
    """
    record = _cut_record()
    limits = (990.0, 1010.0)
    whole = room.room_parameters(record, FS, limits=limits, fraction=1)
    with pytest.warns(room.RoomAcousticsWarning, match="no tail is added"):
        cut = room.room_parameters(
            record[: 480 + round(0.3 * FS)], FS, limits=limits, fraction=1
        )
    assert -15.0 < cut.truncation_level[0] < -5.0
    assert cut.c80[0] == pytest.approx(float(whole.c80[0]), abs=0.3)
    assert cut.ts[0] == pytest.approx(float(whole.ts[0]), abs=0.006)
    with pytest.warns(room.RoomAcousticsWarning, match="extrapolated tail"):
        kept = room.room_parameters(
            record[: 480 + round(0.5 * FS)], FS, limits=limits, fraction=1
        )
    assert kept.truncation_level[0] < -15.0
    assert kept.c80[0] == pytest.approx(float(whole.c80[0]), abs=0.05)
    assert kept.ts[0] == pytest.approx(float(whole.ts[0]), abs=0.001)


@pytest.mark.parametrize(
    ("seconds", "message", "c80", "ts"),
    [
        (0.38, "no tail is added", 3.353, 0.0691),
        (0.39, "rest on an extrapolated tail", 3.054, 0.0784),
    ],
    ids=["tail at -14.7 dB", "tail at -16.6 dB"],
)
def test_the_tail_is_left_out_only_within_fifteen_decibels(
    seconds: float, message: str, c80: float, ts: float
) -> None:
    """The tail is left out where it stands within 15 dB, and kept under it.

    The 1 kHz octave of the same 1 s decay, cut 0.38 s after its direct
    sound, is truncated 14.7 dB under its energy: C80 and Ts are read from
    its samples, 3.35 dB and 69 ms for the 3.28 dB and 71 ms of the whole
    record, where the tail read 2.92 dB and 83 ms, 12 ms off. Cut 0.39 s in,
    16.6 dB under, the band keeps its tail and reads 3.05 dB and 78 ms, as
    before.
    """
    record = _cut_record()
    limits = (990.0, 1010.0)
    whole = room.room_parameters(record, FS, limits=limits, fraction=1)
    with pytest.warns(room.RoomAcousticsWarning, match=message):
        cut = room.room_parameters(
            record[: 480 + round(seconds * FS)], FS, limits=limits, fraction=1
        )
    assert cut.c80[0] == pytest.approx(c80, abs=1e-3)
    assert cut.ts[0] == pytest.approx(ts, abs=1e-4)
    assert abs(cut.c80[0] - whole.c80[0]) < 1.0
    assert abs(cut.ts[0] - whole.ts[0]) < 0.010


def _curves(
    x: np.ndarray, limits: tuple[float, float], index: int, onset_time_s: float | None
) -> tuple[_decay.EarlyCurve, _decay.EarlyCurve, tuple[float, float], float]:
    """The curve of a band with its tail, the one it is read from, and its noise.

    Between them, its early and late energy at 80 ms on the curve it is read
    from; and last, the energy a sample of the level it ends at holds.
    """
    record = acoustics._record(x, FS, limits, 1, "time_reversed", onset_time_s)
    analysis = record.analyse(index)
    assert analysis.early is not None
    assert analysis.energies is not None
    pairs = acoustics._early_energies(record, index, analysis.energies, whole=False)
    return analysis.early, analysis.energies, pairs[1], analysis.integration.noise / FS


def _with_its_tail(
    x: np.ndarray,
    limits: tuple[float, float],
    index: int,
    onset_time_s: float | None = None,
) -> Shift:
    """What its tail would move an untailed band by, in closed form.

    The tail is a constant added to its late part and to its whole, and brings
    the first moment of the decay it stands for: Ts is read from the curve that
    carries it.
    """
    tailed, read, (_, late), _ = _curves(x, limits, index, onset_time_s)
    tail = float(tailed.energy[0] - read.energy[0])
    return Shift(
        10.0 * math.log10(late / (late + tail)), tailed.centre_time - read.centre_time
    )


def _less_its_noise(x: np.ndarray, limits: tuple[float, float], index: int) -> Shift:
    """What the level it ends at, taken off, would move an untailed band by.

    In closed form: that power times the length of each part comes off each
    part, and off the moment of the whole that of a constant power over the same
    samples.
    """
    _, read, (early, late), noise = _curves(x, limits, index, None)
    limit = read.onset + round(0.080 * FS)
    span, whole = read.stop - read.start, float(read.energy[0])
    middle = ((read.start + read.stop - 1) / 2.0 - read.onset) / FS
    centre = (read.centre_time * whole - noise * span * middle) / (whole - noise * span)
    early_left = early - noise * (limit - read.start)
    late_left = late - noise * (read.stop - limit)
    return Shift(
        10.0 * math.log10(early_left / late_left * late / early),
        centre - read.centre_time,
    )


def _way(value: float) -> str:
    return "lower" if value < 0.0 else "higher"


def _figures(shift: Shift, would: str = "would read ") -> str:
    """The clause an advisory gives of what a reading would move a band by."""
    return (
        f"C80 {would}{abs(shift.c80):.1f} dB {_way(shift.c80)} and Ts "
        f"{1000.0 * abs(shift.ts):.0f} ms {_way(shift.ts)}"
    )


#: How the advisory of a band read without its tail ends.
LEVEL_ASKED = (
    " ISO 3382-1:2009, 5.3.3 gives the tail as an optional correction, and A.2.1 "
    "asks the integrals of sound strength to reach 30 dB of decay; this library "
    "holds C, D and Ts to the same."
)


def test_a_band_read_to_the_end_with_no_noise_met_is_told_both_ways() -> None:
    """A band with no tail and no noise taken off can be off either way.

    The 1 kHz octave of the 1 s decay cut 0.3 s in falls 8 dB before the end of
    the record, where its line has not met the noise. It lacks the rest of its
    decay, as here, or it holds a noise it met before, and the record tells
    neither: with the tail C80 would read 2.23 dB lower and Ts 72 ms higher, and
    with the power of its last tenth taken off every sample 0.52 dB higher and
    5 ms lower. The advisory gives both, and nothing in it is a value: C80 stays
    3.494 dB and Ts 66.4 ms.
    """
    cut, limits = _cut_record()[: 480 + round(0.3 * FS)], (990.0, 1010.0)
    result, (text,) = _advised(cut, limits)
    tail, noise = _with_its_tail(cut, limits, 0), _less_its_noise(cut, limits, 0)
    assert tail == pytest.approx((-2.2311, 0.0718), abs=1e-3)
    assert noise == pytest.approx((0.5210, -0.0049), abs=1e-3)
    assert text.startswith(
        "The 1k Hz band decays 8 dB before the end of the record, where its decay "
        "line has not yet met the noise: under 15 dB of decay no tail is added, and "
        "no noise was taken off, so C, D and Ts are those of every sample up to "
        "there. If the band still decays there, they lack the rest of the decay: "
        f"with the tail its decay line gives, {_figures(tail)}. If it met its noise "
        "before, they hold that noise: with the power of its last tenth taken off "
        f"every sample, {_figures(noise)}. Nothing here tells which of the two it "
        f"is.{LEVEL_ASKED}"
    )
    assert result.c80[0] == pytest.approx(3.4938, abs=1e-3)
    assert result.ts[0] == pytest.approx(0.0664, abs=1e-4)


def test_a_band_with_no_noise_estimate_is_held_against_what_it_ends_at() -> None:
    """The level a band ends at bounds it where no noise was estimated of it.

    Read as a band with no line, the 1 kHz octave of the same cut record would
    move by 0.521 dB of C80 with its noise estimate taken off every sample, and with
    no estimate the last tenth of the curve C80 is read from stands for it. A band
    whose noise was taken off has no bound: it was not read whole.
    """
    cut = _cut_record()[: 480 + round(0.3 * FS)]
    record = acoustics._record(cut, FS, (990.0, 1010.0), 1, "time_reversed", None)
    analysis = record.analyse(0)
    energies = analysis.energies
    assert energies is not None
    pair = acoustics._early_energies(record, 0, energies, whole=False)[1]

    def bound(**changed: float) -> float:
        integration = dataclasses.replace(
            analysis.integration, truncation_level=math.inf, **changed
        )
        lineless = dataclasses.replace(analysis, integration=integration)
        return acoustics._background_bound(record, lineless, energies, pair)

    assert bound() == pytest.approx(0.521, abs=0.005)
    assert bound(noise=0.0) == pytest.approx(0.482, abs=0.005)
    assert math.isnan(bound(noise_used=analysis.integration.noise))


def test_an_untailed_band_counts_the_others_with_their_figures() -> None:
    """One more band read the same way is counted, with its own figures.

    Over the octaves 250 Hz to 4 kHz of the same cut record the 2 kHz octave
    decays 9 dB and is read as the 1 kHz octave is: 1.26 dB lower and 32 ms
    higher with its tail, 0.92 dB higher and 8 ms lower less the noise.
    """
    cut, limits = _cut_record()[: 480 + round(0.3 * FS)], (250.0, 4000.0)
    _, (text,) = _advised(cut, limits)
    tail, noise = _with_its_tail(cut, limits, 3), _less_its_noise(cut, limits, 3)
    assert tail == pytest.approx((-1.2567, 0.0319), abs=1e-3)
    assert noise == pytest.approx((0.9163, -0.0079), abs=1e-3)
    assert text.startswith("The 1k Hz band decays 8 dB before the end of the record,")
    assert (
        f"Nothing here tells which of the two it is. 1 other band is read so, "
        f"{_figures(tail, '')} with its tail, {_figures(noise, '')} with that power "
        f"taken off.{LEVEL_ASKED}"
    ) in text


def test_a_band_read_without_its_tail_is_told_beside_a_lower_one_that_keeps_it() -> (
    None
):
    """A lower band under 30 dB does not hide a band read without its tail.

    A 1 s decay over white noise 30 dB down and noise above 1.4 kHz 15 dB down:
    the 1 kHz octave decays 25 dB and rests on its tail, and the 2 kHz octave
    decays 8 dB to its noise and is read without one, which its own advisory
    says with what the tail would move: C80 1.95 dB lower, Ts 251 ms higher. Its
    noise was taken off, so no other reading is given, and the text says the
    difference is no bound. The record ends in the noise it holds before its
    direct sound, so nothing doubts the level these decays meet.
    """
    rng, n = np.random.default_rng(5), 3 * FS
    decay = rng.standard_normal(n) * 10.0 ** (-3.0 * np.arange(n) / FS)
    base = np.concatenate([np.zeros(480), decay])
    low = 10.0**-1.5 * rng.standard_normal(base.size)
    above = signal.butter(8, 1400.0, "high", fs=FS, output="sos")
    high = 10.0**-0.75 * signal.sosfilt(above, rng.standard_normal(base.size))
    x, limits, onset = base + low + high, (250.0, 4000.0), 480 / FS
    result, texts = _advised(x, limits, onset_time_s=onset)
    tail = _with_its_tail(x, limits, 3, onset)
    assert tail == pytest.approx((-1.9455, 0.2506), abs=1e-3)
    assert texts[0].startswith("The 1k Hz band decays 25 dB before its noise floor or")
    assert "rest on an extrapolated tail" in texts[0]
    assert texts[1] == (
        "The 2k Hz band decays 8 dB before its noise floor, too little to continue "
        "it by: under 15 dB of decay no tail is added, and C, D and Ts are read from "
        "the samples up to that point, less the noise. With the tail its decay line "
        f"gives, {_figures(tail)}; a tail fitted to so short a decay is too long "
        "more often than not, and the difference is no bound on the error of either "
        f"reading.{LEVEL_ASKED}"
    )
    assert texts[2].startswith("No decay could be told from the background noise in")
    assert len(texts) == 3
    assert not any(NOT_SHOWN in text for text in texts), texts
    assert result.c80[3] == pytest.approx(2.8283, abs=1e-3)


def _direct_and_short_decay(diffuse_db: float, seed: int) -> np.ndarray:
    """A direct sound and, 20 ms after it, a 0.2 s decay, over noise 45 dB down."""
    rng = np.random.default_rng([seed, 20, int(diffuse_db + 20), 20])
    size, start = round(1.5 * FS), 2400 + round(0.02 * FS) + 1
    x = np.zeros(size)
    x[2400] = 1.0
    times = np.arange(size - start) / FS
    tail = rng.standard_normal(times.size) * np.exp(-6.907755 * times / 0.2)
    x[start:] += tail * math.sqrt(10.0 ** (-diffuse_db / 10.0) / np.sum(tail**2))
    return np.asarray(x + rng.standard_normal(size) * 10.0 ** (-45.0 / 20.0))


def test_the_other_untailed_bands_give_the_largest_figures_among_them() -> None:
    """With two more bands the advisory gives the largest of each figure.

    A direct sound and a decay of 0.2 s as strong, 20 ms after it: the octaves 1
    to 4 kHz fall 8 to 10 dB to their noise. With its tail the 1 kHz octave would
    read C80 8.2 dB lower and Ts 58 ms higher, and of the other two the 4 kHz
    octave moves C80 the most, 15.9 dB, and the 2 kHz octave Ts, 91 ms.
    """
    x, limits = _direct_and_short_decay(0.0, 7), (1000.0, 4000.0)
    _, (text,) = _advised(x, limits, onset_time_s=0.05)
    named, *rest = (_with_its_tail(x, limits, i, 0.05) for i in range(3))
    most = Shift(min(each.c80 for each in rest), max(each.ts for each in rest))
    assert named == pytest.approx((-8.2, 0.058), abs=0.05)
    assert most == pytest.approx((-15.9, 0.091), abs=0.05)
    assert text.startswith("The 1k Hz band decays 9 dB before its noise floor,")
    assert f"With the tail its decay line gives, {_figures(named)};" in text
    assert (
        f" 2 other bands are read so, C80 up to {-most.c80:.1f} dB lower and Ts up "
        f"to {1000.0 * most.ts:.0f} ms higher with their tails.{LEVEL_ASKED}"
    ) in text


def test_a_figure_an_untailed_band_does_not_have_is_left_out() -> None:
    """A band with no C80 is told what the tail moves of Ts alone.

    With the decay 5 dB weaker nothing over the noise is left after 80 ms in any
    of the three octaves, and C80 is NaN: the tail would give it one, and there
    is no difference to state.
    """
    x = _direct_and_short_decay(5.0, 1)
    result, texts = _advised(x, (1000.0, 4000.0), onset_time_s=0.05)
    assert np.all(np.isnan(result.c80))
    (text,) = (each for each in texts if "no tail is added" in each)
    assert "With the tail its decay line gives, Ts would read 128 ms higher;" in text
    assert "C80" not in text


#: A band read to its end with nothing taken off, with a figure of each value.
UNTAILED = UntailedBand(
    label="1k Hz band",
    decay=12.0,
    met=False,
    own=False,
    shortened=False,
    tail=Shift(-1.0, 0.02),
    less_noise=Shift(0.5, -0.004),
)


def test_a_band_read_to_an_end_short_of_the_record_says_where() -> None:
    """A record faded out, or a background that fell, ends a band before its end."""
    assert "decays 12 dB before the point the record is read to, where its" in (
        untailed_text([UNTAILED._replace(shortened=True)])
    )
    assert "decays 12 dB before the end of the record, where its" in (
        untailed_text([UNTAILED])
    )


def test_an_untailed_band_that_met_its_own_decay_is_not_said_to_have_met_nothing() -> (
    None
):
    """Its line met a level, which is read as its decay: the band still decays.

    The record tells which of the two it is, so the reading less that level is one
    the text gives of a noise the band did not meet.
    """
    text = untailed_text([UNTAILED._replace(own=True)])
    assert text == (
        "The 1k Hz band decays 12 dB before the end of the record, and the level its "
        "decay line met before is read as its own decay: under 15 dB of decay no "
        "tail is added, and no noise was taken off, so C, D and Ts are those of every "
        "sample up to there. They lack the rest of the decay: with the tail its decay "
        "line gives, C80 would read 1.0 dB lower and Ts 20 ms higher. Were that level "
        "a noise, they would hold it: with the power of its last tenth taken off "
        f"every sample, C80 would read 0.5 dB higher and Ts 4 ms lower.{LEVEL_ASKED}"
    )


def test_the_words_of_an_untailed_band_follow_the_sign_of_its_figures() -> None:
    """Nothing says beforehand which way a reading moves a band."""
    text = untailed_text(
        [UNTAILED._replace(tail=Shift(1.0, -0.02), less_noise=Shift(-0.5, 0.004))]
    )
    assert "C80 would read 1.0 dB higher and Ts 20 ms lower." in text
    assert "C80 would read 0.5 dB lower and Ts 4 ms higher." in text


def test_an_untailed_band_with_no_figure_says_what_it_rests_on() -> None:
    """A clause with nothing to give is left out, and its sentence stands.

    A band met has no second sentence then. One that met no noise keeps both, and
    where it has no noise estimate to take off, the second goes, and with it the
    sentence on which of the two it is.
    """
    none = Shift(math.nan, math.inf)
    met = untailed_text([UNTAILED._replace(met=True, tail=none, less_noise=None)])
    assert met == (
        "The 1k Hz band decays 12 dB before its noise floor, too little to continue "
        "it by: under 15 dB of decay no tail is added, and C, D and Ts are read from "
        f"the samples up to that point, less the noise.{LEVEL_ASKED}"
    )
    unmet = untailed_text([UNTAILED._replace(tail=none, less_noise=none)])
    assert (
        "they lack the rest of the decay. If it met its noise before, they hold that "
        f"noise. Nothing here tells which of the two it is.{LEVEL_ASKED}"
    ) in unmet
    silent = untailed_text(
        [UNTAILED._replace(less_noise=None), UNTAILED._replace(label="2k Hz band")]
    )
    assert (
        "with the tail its decay line gives, C80 would read 1.0 dB lower and Ts 20 ms "
        "higher. 1 other band is read so, C80 1.0 dB lower and Ts 20 ms higher with "
        f"its tail.{LEVEL_ASKED}"
    ) in silent


def test_the_other_untailed_bands_leave_out_what_none_of_them_has() -> None:
    """The largest of what they have; with no figure at all, how many they are."""
    none = Shift(math.nan, math.nan)
    bands = [UNTAILED, UNTAILED._replace(tail=none, less_noise=none)]
    assert " 1 other band is read so. ISO" in untailed_text(bands)
    some = [
        UNTAILED,
        UNTAILED._replace(tail=Shift(math.nan, 0.03), less_noise=None),
        UNTAILED._replace(tail=Shift(math.nan, 0.09), less_noise=Shift(0.7, math.nan)),
    ]
    assert (
        " 2 other bands are read so, Ts up to 90 ms higher with their tails, C80 up "
        "to 0.7 dB higher with that power taken off. ISO"
    ) in untailed_text(some)


def _corridor(noise_db: float) -> np.ndarray:
    """An image-source corridor, 50 ms of silence before it, white noise under its peak."""
    ir = room.image_source_rir(
        (20.0, 2.5, 3.0), (1.5, 1.2, 1.5), (15.0, 1.3, 1.5), 0.1, fs=FS, max_order=4
    ).ir
    record = np.concatenate([np.zeros(2400), np.asarray(ir, dtype=float), np.zeros(FS)])
    peak = float(np.max(record**2))
    noise = np.random.default_rng(7).standard_normal(record.size)
    return np.asarray(record + math.sqrt(peak * 10.0 ** (noise_db / 10.0)) * noise)


@pytest.mark.parametrize(
    ("decay_filtering", "c50", "c80", "ts"),
    [
        ("forward", 10.689, 10.578, 0.0264),
        ("time_reversed", 10.109, 10.027, 0.0312),
    ],
)
def test_a_band_read_without_its_tail_can_leave_c50_past_its_difference(
    decay_filtering: str, c50: float, c80: float, ts: float
) -> None:
    """Declared: C50 of one band 1.07 dB over the quiet record, its Ts right.

    The 630 Hz one-third octave of an image-source corridor under white noise
    50 dB below its peak is truncated 14.9 dB under its energy (14.7 dB
    time-reversed), so C, D and Ts are read from its samples. Against the
    same corridor with the noise 90 dB down (C50 9.619 dB, C80 9.619 dB,
    Ts 30.6 ms), the forward analysis reads C50 1.07 dB high, just past the
    1 dB just noticeable difference of ISO 3382-1:2009, Table A.1, where the
    tail gave 9.131 dB; its C80 stays within it and Ts comes to 26 ms, where
    the tail gave 51 ms. Time-reversed, all three are within their
    differences, where the tail gave Ts 68 ms. The quiet record shows where the
    four orders of images run out: its T20 is over twice its T30, and neither is
    flagged valid.
    """
    record, silent = _corridor(-50.0), _corridor(-90.0)
    with pytest.warns(room.RoomAcousticsWarning, match="falls faster further down"):
        quiet = room.room_parameters(
            silent,
            FS,
            limits=(600.0, 660.0),
            fraction=3,
            decay_filtering=decay_filtering,  # type: ignore[arg-type]
        )
    with pytest.warns(room.RoomAcousticsWarning, match="no tail is added"):
        result = room.room_parameters(
            record,
            FS,
            limits=(600.0, 660.0),
            fraction=3,
            decay_filtering=decay_filtering,  # type: ignore[arg-type]
        )
    assert result.c50[0] == pytest.approx(c50, abs=1e-3)
    assert result.c80[0] == pytest.approx(c80, abs=1e-3)
    assert result.ts[0] == pytest.approx(ts, abs=1e-4)
    assert quiet.c50[0] == pytest.approx(9.619, abs=1e-3)
    assert abs(result.c80[0] - quiet.c80[0]) < 1.0
    assert abs(result.ts[0] - quiet.ts[0]) < 0.010


def test_a_long_decay_read_without_its_tail_can_leave_its_ratios_past_theirs() -> None:
    """Declared: C50, C80, D50 and Ts of a band whose tail happened to be right.

    A direct sound and, 10 ms after it, a diffuse decay of 3 s with as much
    energy, under white noise 50 dB below the peak: the 2.5 kHz one-third
    octave is truncated 12.5 dB under its energy. Against the same record
    with the noise 90 dB down, the tail gave all four within their just
    noticeable differences (ISO 3382-1:2009, Table A.1), and the samples
    alone read C50, C80 and D50 1.4 dB, 1.5 dB and 0.07 high and Ts 44 ms
    low: a tenth of the energy of a decay this long arrives after the band
    meets its noise. Over halls of this kind the reading without a tail
    brings many more values within their differences than it takes out.
    """
    size, start = 5 * FS, 2400 + FS // 100
    rate = 3.0 * math.log(10.0) / 3.0
    clean = np.zeros(size)
    clean[2400] = 1.0
    times = np.arange(size - start) / FS
    clean[start:] = (
        math.sqrt(1.0 - math.exp(-2.0 * rate / FS))
        * np.random.default_rng(40).standard_normal(times.size)
        * np.exp(-rate * times)
    )
    noise = np.random.default_rng(17).standard_normal(size)
    peak = float(np.max(clean**2))

    def read(noise_db: float) -> room.RoomAcousticsResult:
        return room.room_parameters(
            clean + math.sqrt(peak * 10.0 ** (noise_db / 10.0)) * noise,
            FS,
            limits=(2400.0, 2600.0),
            fraction=3,
            decay_filtering="forward",
        )

    quiet = read(-90.0)
    with pytest.warns(room.RoomAcousticsWarning, match="no tail is added"):
        result = read(-50.0)
    assert quiet.c50[0] == pytest.approx(1.809, abs=1e-3)
    assert quiet.c80[0] == pytest.approx(2.651, abs=1e-3)
    assert quiet.d50[0] == pytest.approx(0.6026, abs=1e-4)
    assert quiet.ts[0] == pytest.approx(0.1166, abs=1e-4)
    assert result.c50[0] == pytest.approx(3.175, abs=1e-3)
    assert result.c80[0] == pytest.approx(4.184, abs=1e-3)
    assert result.d50[0] == pytest.approx(0.6750, abs=1e-4)
    assert result.ts[0] == pytest.approx(0.0727, abs=1e-4)


@pytest.mark.parametrize(
    ("decay_s", "gap_s", "diffuse_db", "noise_db", "seed", "clean", "read"),
    [
        (0.3, 0.02, 10.0, -40.0, 2, (4.977, 10.910), (5.244, 14.599)),
        (0.6, 0.0, 5.0, -45.0, 0, (4.887, 8.872), (6.113, 11.249)),
    ],
    ids=["0.3 s under noise 40 dB down", "0.6 s under noise 45 dB down"],
)
def test_a_clear_band_read_without_its_tail_can_read_its_clarity_high(
    decay_s: float,
    gap_s: float,
    diffuse_db: float,
    noise_db: float,
    seed: int,
    clean: tuple[float, float],
    read: tuple[float, float],
) -> None:
    """Declared: C80 up to 3.7 dB high where the noise is met soon after 80 ms.

    A direct sound and a diffuse decay with 10 dB or 5 dB more energy, from
    20 ms after it or at once, under white noise: the 1 kHz octave is
    truncated 13.6 dB or 11.7 dB under its energy. What it holds from there
    on is about as much as all it held after 80 ms until then, so C80 read
    from its samples alone is 3.7 dB and 2.4 dB high, where the tail happened
    to leave it 0.02 dB and 0.70 dB low. Neither the decay time nor a gap
    after the direct sound makes it so. Of 201 such bands of decays of 0.2 s
    to 0.6 s under noise 30 dB to 45 dB down, the reading without a tail
    takes 4 values of C80 past the 1 dB just noticeable difference of ISO
    3382-1:2009, Table A.1, and brings 82 within it.
    """
    rng = np.random.default_rng(
        [seed, int(decay_s * 100), int(20 - diffuse_db), int(gap_s * 1000)]
    )
    size, start = round(1.5 * FS), 2400 + round(gap_s * FS) + 1
    record = np.zeros(size)
    record[2400] = 1.0
    times = np.arange(size - start) / FS
    tail = rng.standard_normal(times.size) * np.exp(-6.907755 * times / decay_s)
    record[start:] += tail * math.sqrt(10.0 ** (diffuse_db / 10.0) / np.sum(tail**2))
    noise = rng.standard_normal(size) * 10.0 ** (noise_db / 20.0)

    def ratios(x: np.ndarray) -> tuple[float, float]:
        result = room.room_parameters(
            x, FS, limits=(990.0, 1010.0), fraction=1, onset_time_s=0.05
        )
        return float(result.c50[0]), float(result.c80[0])

    assert ratios(record) == pytest.approx(clean, abs=1e-3)
    with pytest.warns(room.RoomAcousticsWarning, match="no tail is added"):
        found = ratios(record + noise)
    assert found == pytest.approx(read, abs=1e-3)


def test_a_band_read_without_its_tail_can_hold_no_late_energy() -> None:
    """Declared: no C80 where nothing over the noise is left after 80 ms.

    The 500 Hz octave of the image-source response of a 7 m by 5 m by 3 m
    room (order 6) under white noise 40 dB below its peak, read
    time-reversed, falls 13 dB before its noise, so C, D and Ts are read
    from its samples up to there. The bare response reads C50 8.270 dB, C80
    19.75 dB and Ts 25.3 ms: what it holds after 80 ms lies under the noise,
    so C80 is NaN, where the tail gave 14.46 dB; C50 reads 9.321 dB, 1.05 dB
    high, just past its 1 dB difference, where the tail gave 7.700 dB; and Ts
    reads 21.2 ms, where the tail gave 34.7 ms.
    """
    ir = np.asarray(
        room.image_source_rir(
            (7.0, 5.0, 3.0), (2.0, 1.6, 1.5), (5.2, 3.4, 1.7), 0.12, fs=FS, max_order=6
        ).ir,
        dtype=float,
    )
    record = np.concatenate([np.zeros(2400), ir, np.zeros(FS)])
    peak = float(np.max(record**2))
    noise = np.random.default_rng(99).standard_normal(record.size)
    record = record + math.sqrt(peak * 1e-4) * noise
    bare = room.room_parameters(ir, FS, limits=(450.0, 550.0), fraction=1)
    with pytest.warns(room.RoomAcousticsWarning, match="no tail is added"):
        result = room.room_parameters(record, FS, limits=(450.0, 550.0), fraction=1)
    assert bare.c80[0] == pytest.approx(19.750, abs=1e-3)
    assert np.isnan(result.c80[0])
    assert result.c50[0] == pytest.approx(9.321, abs=1e-3)
    assert result.ts[0] == pytest.approx(0.0212, abs=1e-4)
    assert abs(result.ts[0] - bare.ts[0]) < 0.010


@pytest.mark.parametrize(
    ("limits", "fraction"),
    [((99.0, 101.0), 3), ((990.0, 1010.0), 1)],
    ids=["100 Hz third", "1 kHz octave"],
)
def test_a_record_that_starts_at_the_direct_sound(
    limits: tuple[float, float], fraction: int
) -> None:
    """Invariance: 10 ms of zeros in front of a record change nothing.

    The time-reversed filter rings before the direct sound, into zeros the
    analysis supplies when the record has none.
    """
    ir = decaying_noise(1.0, 3.0, 3)
    result = room.room_parameters(ir, FS, limits=limits, fraction=fraction)
    led = room.room_parameters(
        np.concatenate([np.zeros(480), ir]), FS, limits=limits, fraction=fraction
    )
    for name in ("edt", "t20", "t30", "c50", "c80", "d50", "ts"):
        assert getattr(result, name)[0] == pytest.approx(
            float(getattr(led, name)[0]), abs=1e-4
        )


def test_single_precision_and_signal_inputs() -> None:
    """A float32 record and a ``Signal`` give the result of the float64 array."""
    ir = decaying_noise(1.0, 3.0, 4, pre_s=0.01)
    result = room.room_parameters(ir, FS)
    single = room.room_parameters(ir.astype(np.float32), FS)
    for name in ("edt", "t20", "t30", "c50", "c80", "d50", "ts"):
        np.testing.assert_allclose(
            getattr(single, name), getattr(result, name), rtol=1e-6
        )
    assert_same(room.room_parameters(Signal(ir, FS)), result)
    assert_same(room.decay_time(Signal(ir, FS)), room.decay_time(ir, FS))


@pytest.mark.parametrize("limits", [None, (125.0, 4000.0)], ids=["broadband", "bands"])
def test_a_unit_impulse_has_no_decay_time(limits: tuple[float, float] | None) -> None:
    """One impulse is no decay: the times are NaN and no flag is raised.

    Version 4.1.0 fitted the ringing of its own filters: T20 from 0.12 s in
    the 125 Hz octave to 4 ms at 4 kHz, every flag true. With no decay line
    the truncation level of the reverberation curve is +inf. The early curve
    is the whole record with no tail added, and its one arrival, the level
    it holds no decay under, is all of it: 0 dB.
    """
    ir = np.zeros(FS)
    ir[100] = 1.0
    result = room.room_parameters(ir, FS, limits=limits)
    for times in (result.edt, result.t20, result.t30):
        assert np.all(np.isnan(times))
    for flags in (result.edt_valid, result.t20_valid, result.t30_valid):
        assert not np.any(flags)
    assert result.truncation_level is not None
    assert np.all(np.isposinf(result.truncation_level))
    early = room.decay_time(ir, FS, limits=limits, evaluation_range=(0.0, -10.0))
    assert np.all(np.isnan(early.times))
    np.testing.assert_allclose(early.truncation_level, 0.0, atol=1e-9)
    assert not np.any(early.valid)


@pytest.mark.parametrize(
    ("limits", "fraction"),
    [((99.0, 101.0), 3), ((120.0, 130.0), 1)],
    ids=["100 Hz third", "125 Hz octave"],
)
def test_a_dominant_direct_sound_leaves_edt_unflagged(
    limits: tuple[float, float], fraction: int
) -> None:
    """With the direct sound 10 dB over the reverberation, EDT is not a decay time.

    The early curve falls its first 10 dB in one sample, so the line through
    it says nothing of the room: the median EDT over twenty draws is 0.0001 T
    and the flag is false in every one, because the band cannot resolve a
    10 dB fall that fast (bandwidth times six times its span is under 16).
    The same range asked of ``decay_time`` gives the same time, the same
    span and the same verdict, also in the draws whose EDT, read through the
    noise of the curve, comes out longer than 16 over the bandwidth.
    """
    t60 = 1.0
    ratios = []
    for draw in range(20):
        ir = decaying_noise(t60, 3.0, 31 * draw + 5, pre_s=0.02)
        ir[round(0.02 * FS)] += math.sqrt(10.0 * float(np.sum(ir**2)))
        result = room.room_parameters(ir, FS, limits=limits, fraction=fraction)
        assert not bool(result.edt_valid[0])
        ratios.append(float(result.edt[0]) / t60)
        early = room.decay_time(
            ir, FS, limits=limits, fraction=fraction, evaluation_range=(0.0, -10.0)
        )
        np.testing.assert_array_equal(early.times, result.edt)
        np.testing.assert_array_equal(early.early_decay_span, result.early_decay_span)
        np.testing.assert_array_equal(early.valid, result.edt_valid)
    assert float(np.nanmedian(ratios)) < 0.01


# ---------------------------------------------------------------------------
# Validity flags and bandwidths (ISO 3382-2:2008, 7.3; ISO 3382-1:2009, 7.1)
# ---------------------------------------------------------------------------


def _result(**fields: object) -> room.RoomAcousticsResult:
    """A one-band result with 60 dB of dynamic range and decay times of 1 s."""
    values: dict[str, object] = {
        "frequencies": np.array([100.0]),
        "edt": np.array([1.0]),
        "t20": np.array([1.0]),
        "t30": np.array([1.0]),
        "c50": np.array([0.0]),
        "c80": np.array([0.0]),
        "d50": np.array([0.5]),
        "ts": np.array([0.07]),
        "dynamic_range": np.array([60.0]),
        "curvature": np.array([0.0]),
    }
    values.update(fields)
    return room.RoomAcousticsResult(**values)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("decay_filtering", "limit"), [("time_reversed", 4.0), ("forward", 16.0)]
)
def test_flags_hold_the_bandwidth_time_product_of_the_analysis(
    decay_filtering: str, limit: float
) -> None:
    """T20 and T30 are valid above B T = 4 (time-reversed) or 16 (forward)."""
    for product, valid in ((limit - 0.1, False), (limit + 0.1, True)):
        result = _result(bandwidth=np.array([product]), decay_filtering=decay_filtering)
        assert bool(result.t20_valid[0]) is valid
        assert bool(result.t30_valid[0]) is valid


def test_edt_flag_holds_the_span_of_its_first_10_db() -> None:
    """EDT is valid when B times six times the 10 dB span exceeds 16."""
    for product, valid in ((15.9, False), (16.1, True)):
        result = _result(
            bandwidth=np.array([product]), early_decay_span=np.array([1.0 / 6.0])
        )
        assert bool(result.edt_valid[0]) is valid


def test_flags_of_a_result_without_bandwidths_rest_on_the_dynamic_range() -> None:
    """Built by hand without the new fields, a result is judged as before."""
    result = _result(dynamic_range=np.array([50.0]))
    assert result.bandwidth is None
    assert bool(result.edt_valid[0])
    assert bool(result.t20_valid[0])
    assert not bool(result.t30_valid[0])
    for name, threshold in (("edt", 35.0), ("t20", 46.0), ("t30", 54.0)):
        below = _result(dynamic_range=np.array([threshold - 0.1]))
        at = _result(dynamic_range=np.array([threshold]))
        assert not bool(getattr(below, f"{name}_valid")[0])
        assert bool(getattr(at, f"{name}_valid")[0])


def test_decay_filtering_of_a_result_is_one_of_the_two() -> None:
    with pytest.raises(ValueError, match="'decay_filtering'"):
        _result(decay_filtering="zero_phase")


@pytest.mark.parametrize(
    ("fraction", "limits", "fc"),
    [
        (2, (835.0, 848.0), 1000.0 * G ** (-1 / 4)),
        (6, (940.0, 948.0), 1000.0 * G ** (-1 / 12)),
        (12, (970.0, 973.0), 1000.0 * G ** (-1 / 24)),
        (24, (985.0, 986.5), 1000.0 * G ** (-1 / 48)),
        (12, (122.0, 122.6), 1000.0 * G ** (-73 / 24)),
    ],
    ids=["1 kHz 1/2", "1 kHz 1/6", "1 kHz 1/12", "1 kHz 1/24", "125 Hz 1/12"],
)
def test_narrower_fractions_take_the_width_of_their_band(
    fraction: int, limits: tuple[float, float], fc: float
) -> None:
    """Outside the two fractions 7.1 prints, B is the width of the band.

    ``fc (G^(1/(2b)) - G^(-1/(2b)))``, and the constants in 1/B hold there:
    the damped mode reads T20 within 2.5 % and T30 within 1.5 % from B T = 4
    up (measured worst +1.97 % and +0.91 %, both in the half-octave band).
    """
    bandwidth = fc * (G ** (1 / (2 * fraction)) - G ** (-1 / (2 * fraction)))
    t20, t30 = [], []
    for product in (4.0, 5.0, 8.0, 16.0):
        t60 = product / bandwidth
        for phase in (0.0, np.pi / 2):
            result = room.room_parameters(
                damped_mode(fc, t60, phase), FS, limits=limits, fraction=fraction
            )
            assert result.frequencies is not None
            assert result.frequencies == pytest.approx([fc], rel=1e-9)
            assert result.bandwidth == pytest.approx([bandwidth], rel=1e-9)
            t20.append(100.0 * (float(result.t20[0]) / t60 - 1.0))
            t30.append(100.0 * (float(result.t30[0]) / t60 - 1.0))
    assert max(map(abs, t20)) < 2.5
    assert max(map(abs, t30)) < 1.5


def test_printed_bandwidths_of_the_octave_and_the_third() -> None:
    """ISO 3382-1:2009, 7.1: B = 0.71 fc in octaves and 0.23 fc in thirds."""
    ir = decaying_noise(1.0, 2.0, 8, pre_s=0.01)
    octaves = room.room_parameters(ir, FS)
    thirds = room.room_parameters(ir, FS, limits=(100.0, 5000.0), fraction=3)
    assert octaves.frequencies is not None
    assert thirds.frequencies is not None
    np.testing.assert_allclose(octaves.bandwidth, 0.71 * octaves.frequencies)
    np.testing.assert_allclose(thirds.bandwidth, 0.23 * thirds.frequencies)


# ---------------------------------------------------------------------------
# The start of the direct sound (ISO 3382-1:2009, A.3.4)
# ---------------------------------------------------------------------------


def _with_background(level_db: float) -> np.ndarray:
    """A decay after 0.5 s of background noise ``level_db`` under its maximum."""
    rng = np.random.default_rng(3)
    n = 3 * FS
    decay = rng.standard_normal(n) * 10.0 ** (-3.0 * np.arange(n) / FS)
    record = np.concatenate([np.zeros(FS // 2), decay])
    scale = float(np.abs(decay).max()) * 10.0 ** (level_db / 20.0)
    return np.asarray(record + scale * rng.standard_normal(record.size))


def test_onset_is_exact_with_the_background_40_db_down() -> None:
    """Found on the record, the start gives what the true start gives."""
    record = _with_background(-40.0)
    assert_same(
        room.room_parameters(record, FS, limits=(990.0, 1010.0)),
        room.room_parameters(record, FS, limits=(990.0, 1010.0), onset_time_s=0.5),
    )


def test_onset_that_cannot_be_told_from_the_background_is_reported() -> None:
    """With the background 30 dB down the threshold is met by the noise.

    The rule needs the maximum 35 dB over the noise before it; under that the
    start it finds is the first peak of the noise (0.5 s early here), and the
    result says so. Given the start, nothing is searched and nothing is said
    about it.
    """
    record = _with_background(-30.0)
    tail = pytest.warns(room.RoomAcousticsWarning, match="extrapolated tail")
    onset = pytest.warns(
        room.RoomAcousticsWarning,
        match=r"start of the direct sound could not be told.*pass onset_time_s",
    )
    with tail, onset:
        searched = room.room_parameters(record, FS, limits=None)
    # Only the tail is reported: a second advisory would be raised as an error.
    with pytest.warns(room.RoomAcousticsWarning, match="extrapolated tail"):
        given = room.room_parameters(record, FS, limits=None, onset_time_s=0.5)
    # Counted from half a second early, the centre time is half a second late.
    assert searched.ts[0] - given.ts[0] == pytest.approx(0.5, abs=0.02)


@pytest.mark.parametrize("silence_s", [0.02, 0.12, 2.0])
def test_digital_silence_before_the_background_does_not_hide_it(
    silence_s: float,
) -> None:
    """Zeros in front of a record are not its background.

    A record padded or aligned with exact zeros still holds its noise between
    them and the sound: 30 dB down, the start is no easier to find than
    without the zeros, and the result says so, whether the zeros are shorter
    or longer than the noise. Zeros alone before the sound are no background
    at all, and nothing is reported.
    """
    padded = np.concatenate([np.zeros(round(silence_s * FS)), _with_background(-30.0)])
    tail = pytest.warns(room.RoomAcousticsWarning, match="extrapolated tail")
    onset = pytest.warns(room.RoomAcousticsWarning, match="could not be told")
    with tail, onset:
        room.room_parameters(padded, FS, limits=None)
    silent = np.concatenate([np.zeros(round(silence_s * FS)), exponential(1.0, 3.0)])
    room.room_parameters(silent, FS, limits=None)


def test_a_record_that_starts_at_its_sound_is_not_taken_for_noise() -> None:
    """Sound that is not at its maximum when the record starts is not background.

    Decaying noise from the first sample has its maximum some samples in, and
    what comes before it is the sound itself: nothing is reported. Stationary
    noise, which ends at the level it starts at, is, and so is the steady
    sound it is, and what its level would do to C80 were it background noise.
    """
    room.room_parameters(decaying_noise(0.7, 2.0, 7), FS, limits=None)
    noise = np.random.default_rng(0).standard_normal(FS)
    with (
        pytest.warns(room.RoomAcousticsWarning, match="holds no decay"),
        pytest.warns(room.RoomAcousticsWarning, match="could not be told"),
        pytest.warns(
            room.RoomAcousticsWarning, match="holds nothing before its direct sound"
        ),
    ):
        room.room_parameters(noise, FS, limits=None)


@pytest.mark.parametrize(
    ("lead_s", "inside"), [(0.0005, True), (0.0009, True), (0.0015, False)]
)
def test_the_integrals_open_one_millisecond_before_the_onset(
    lead_s: float, *, inside: bool
) -> None:
    """Sound up to 1 ms before the start of the direct sound is early energy.

    The onset is the first sample within 20 dB of the maximum
    (ISO 3382-1:2009, A.3.4), so an impulse of 0.05, 26 dB down, is before
    it. Up to a millisecond ahead it is counted with the direct sound, at its
    own negative time; further ahead it is left out. With a reflection of 0.5
    at 100 ms the energies are 0.0025, 1 and 0.25.
    """
    ir = np.zeros(FS)
    start = 4800
    lead = round(lead_s * FS)
    ir[start - lead] = 0.05
    ir[start] = 1.0
    ir[start + round(0.1 * FS)] = 0.5
    result = room.room_parameters(ir, FS, limits=None)
    early = 1.0025 if inside else 1.0
    moment = 0.25 * 0.1 - (0.0025 * lead / FS if inside else 0.0)
    np.testing.assert_allclose(
        result.c80, 10.0 * math.log10(early / 0.25), rtol=0, atol=1e-9
    )
    np.testing.assert_allclose(result.d50, early / (early + 0.25), rtol=1e-12)
    np.testing.assert_allclose(result.ts, moment / (early + 0.25), rtol=1e-9)


def test_given_onset_is_where_time_starts() -> None:
    """Three impulses: the start decides which of them are early.

    0.2 at 0.2 s, 1 at 0.5 s and 0.5 at 0.6 s. Found on the record, the start
    is the first impulse, 14 dB under the maximum, so everything else is
    late: C80 = 10 lg(0.04 / 1.25) dB. Given at 0.5 s, the pair splits 1 to
    0.25 and Ts is 20 ms.
    """
    ir = np.zeros(FS)
    ir[round(0.2 * FS)] = 0.2
    ir[round(0.5 * FS)] = 1.0
    ir[round(0.6 * FS)] = 0.5
    searched = room.room_parameters(ir, FS, limits=None)
    assert searched.c80[0] == pytest.approx(10.0 * math.log10(0.04 / 1.25), abs=1e-6)
    given = room.room_parameters(ir, FS, limits=None, onset_time_s=0.5)
    assert given.c80[0] == pytest.approx(20.0 * math.log10(2.0), abs=1e-6)
    assert given.ts[0] == pytest.approx(0.020, abs=1e-9)


def test_onset_outside_the_record_is_refused() -> None:
    ir = exponential(1.0, 1.0)
    with pytest.raises(ValueError, match="'onset_time_s' must fall inside the record"):
        room.room_parameters(ir, FS, onset_time_s=-0.1)
    with pytest.raises(ValueError, match="'onset_time_s' must fall inside the record"):
        room.room_parameters(ir, FS, onset_time_s=1.0)
    with pytest.raises(ValueError, match="'onset_time_s' must fall inside the record"):
        room.decay_curve(ir, FS, onset_time_s=2.0)
    with pytest.raises(ValueError, match="'onset_time_s' must fall inside the record"):
        room.decay_time(ir, FS, onset_time_s=2.0)
    with pytest.raises(ValueError, match="'onset_time_s'"):
        room.room_parameters(ir, FS, onset_time_s=float("nan"))


def test_onset_is_accepted_from_zero_to_the_last_sample() -> None:
    """A negative time is refused however small; the last sample is the bound."""
    ir = exponential(1.0, 1.0)
    with pytest.raises(ValueError, match=r"from 0 s up to its last non-zero sample"):
        room.decay_curve(ir, FS, onset_time_s=-1e-6)
    first = room.decay_curve(ir, FS, onset_time_s=0.0)
    assert first.times[0] == 0.0
    last = room.decay_curve(ir, FS, onset_time_s=(ir.size - 1) / FS)
    assert last.times[-1] == 0.0
    with pytest.raises(ValueError, match=r"last non-zero sample at 0\.999979 s"):
        room.decay_curve(ir, FS, onset_time_s=ir.size / FS)


@pytest.mark.parametrize("burst_db", [-45.0, -35.0, -30.0])
def test_an_artefact_before_the_direct_sound_is_not_the_onset(burst_db: float) -> None:
    """A burst more than 20 dB under the maximum, 200 ms early, is background.

    ISO 3382-1:2009, A.3.4 puts the start where the signal "first rises
    significantly above the background but is more than 20 dB below the
    maximum". A burst 15 dB under the maximum is within the threshold and
    does become the start: C80 of the 1 kHz octave falls 18 dB, and the
    early decay time, read from that start through the 200 ms of background
    before the direct sound, is twice as long. The record cannot tell the
    burst from the direct sound of a hall whose first reflections come
    200 ms later, so it is read as that response: T20 and T30, which start
    5 dB down, stay where the true start puts them.
    """
    rng = np.random.default_rng(5)
    n, pre = 3 * FS, FS // 2
    record = np.zeros(pre + n)
    record[pre] = 1.0
    record[pre:] += (
        0.05 * rng.standard_normal(n) * 10.0 ** (-3.0 * np.arange(n) / FS / 1.2)
    )
    record += 10.0 ** (-70.0 / 20.0) * rng.standard_normal(record.size)
    shape = np.hanning(48) * rng.standard_normal(48)
    early = pre - round(0.2 * FS)
    burst = record.copy()
    burst[early : early + 48] += 10.0 ** (burst_db / 20.0) * shape
    reference = room.room_parameters(
        burst, FS, limits=(990.0, 1010.0), onset_time_s=pre / FS
    )
    assert_same(room.room_parameters(burst, FS, limits=(990.0, 1010.0)), reference)
    loud = record.copy()
    loud[early : early + 48] += 10.0 ** (-15.0 / 20.0) * shape / np.abs(shape).max()
    moved = room.room_parameters(loud, FS, limits=(990.0, 1010.0))
    assert moved.c80[0] < reference.c80[0] - 10.0
    assert float(moved.edt[0]) == pytest.approx(2.0 * float(reference.edt[0]), rel=0.02)
    assert float(moved.t20[0]) == pytest.approx(float(reference.t20[0]), rel=0.001)
    assert float(moved.t30[0]) == pytest.approx(float(reference.t30[0]), rel=0.001)


# ---------------------------------------------------------------------------
# The curves the numbers are read from
# ---------------------------------------------------------------------------


def _first_at_or_below(levels: np.ndarray, level: float) -> int:
    return int(np.argmax(levels <= level))


@pytest.mark.parametrize("band", BANDS, ids=BAND_IDS)
def test_reverberation_curve_is_the_one_t20_is_read_from(band: Band) -> None:
    """The curve starts 6/B before the direct sound at 0 dB, and holds T20.

    A least-squares line through the returned curve, from its first sample at
    or below -5 dB to its first at or below -25 dB, is the T20 of
    ``room_parameters``: what is drawn and what is reported cannot disagree.
    """
    fraction, limits, fc, bandwidth = band
    ir = decaying_noise(1.0, 3.0, 12, pre_s=0.02)
    curve = room.decay_curve(ir, FS, band=fc, fraction=fraction)
    assert curve.quantity == "reverberation"
    assert curve.band == fc
    assert curve.times[0] == pytest.approx(-6.0 / bandwidth, abs=1.0 / FS)
    assert curve.levels[0] == pytest.approx(0.0, abs=1e-12)
    result = room.room_parameters(ir, FS, limits=limits, fraction=fraction)
    assert curve.truncation_level == pytest.approx(float(result.truncation_level[0]))
    for name, lower in (("t20", -25.0), ("t30", -35.0)):
        first = _first_at_or_below(curve.levels, -5.0)
        last = _first_at_or_below(curve.levels, lower)
        slope = np.polyfit(
            curve.times[first : last + 1], curve.levels[first : last + 1], 1
        )[0]
        assert -60.0 / slope == pytest.approx(float(getattr(result, name)[0]), rel=1e-9)


@pytest.mark.parametrize("band", BANDS, ids=BAND_IDS)
def test_early_decay_curve_is_the_one_edt_is_read_from(band: Band) -> None:
    """The early curve starts 1 ms before the direct sound and holds EDT.

    The line runs from the direct sound (time zero) to the first sample at or
    below -10 dB, that sample included (ISO 3382-1:2009, A.2.2).
    """
    fraction, limits, fc, _ = band
    ir = decaying_noise(1.0, 3.0, 12, pre_s=0.02)
    curve = room.decay_curve(ir, FS, band=fc, fraction=fraction, quantity="early_decay")
    assert curve.quantity == "early_decay"
    assert curve.times[0] == pytest.approx(-0.001, abs=0.5 / FS)
    assert curve.levels[0] == pytest.approx(0.0, abs=1e-12)
    result = room.room_parameters(ir, FS, limits=limits, fraction=fraction)
    first = int(np.argmin(np.abs(curve.times)))
    last = _first_at_or_below(curve.levels, -10.0)
    slope = np.polyfit(
        curve.times[first : last + 1], curve.levels[first : last + 1], 1
    )[0]
    assert -60.0 / slope == pytest.approx(float(result.edt[0]), rel=1e-9)
    assert curve.times[last] == pytest.approx(
        float(result.early_decay_span[0]), abs=1e-12
    )


def test_broadband_curve_starts_at_the_direct_sound() -> None:
    """With no filter nothing rings before the sound: the curve starts at 0 s."""
    curve = room.decay_curve(exponential(1.0, 3.0), FS)
    assert curve.band is None
    assert curve.times[0] == pytest.approx(0.0, abs=1e-12)
    assert curve.levels[0] == pytest.approx(0.0, abs=1e-12)


def test_curve_quantity_is_one_of_the_two() -> None:
    ir = exponential(1.0, 1.0)
    with pytest.raises(ValueError, match="'quantity'"):
        room.decay_curve(ir, FS, quantity="schroeder")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="'decay_filtering'"):
        room.decay_curve(ir, FS, decay_filtering="zero_phase")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="'decay_filtering'"):
        room.room_parameters(ir, FS, decay_filtering="zero_phase")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="'decay_filtering'"):
        room.decay_time(ir, FS, decay_filtering="zero_phase")  # type: ignore[arg-type]


def test_a_curve_built_by_hand_keeps_its_defaults() -> None:
    """``times`` and ``levels`` alone still make a curve, with nothing added."""
    curve = room.DecayCurve(times=np.array([0.0, 1.0]), levels=np.array([0.0, -60.0]))
    assert curve.quantity == "reverberation"
    assert curve.truncation_level == -math.inf
    with pytest.raises(ValueError, match="'quantity'"):
        dataclasses.replace(curve, quantity="schroeder")


# ---------------------------------------------------------------------------
# The non-linearity parameter (ISO 3382-2:2008, B.2)
# ---------------------------------------------------------------------------


def test_nonlinearity_is_zero_on_a_straight_decay() -> None:
    result = room.room_parameters(exponential(1.0, 3.0), FS, limits=None)
    assert result.nonlinearity_edt is not None
    assert abs(float(result.nonlinearity_edt[0])) < 0.01
    assert result.nonlinearity_t20 is not None
    assert result.nonlinearity_t30 is not None
    assert abs(float(result.nonlinearity_t20[0])) < 0.01
    assert abs(float(result.nonlinearity_t30[0])) < 0.01


def test_nonlinearity_of_a_double_slope_is_1000_times_1_minus_r_squared() -> None:
    """Equation (B.3) of ISO 3382-2:2008, from numpy's own correlation.

    A fast decay (0.4 s) over a slow one (2 s) 20 dB down bends the curve:
    more than 10 permille over the range of T30, "far from being a straight
    line" in the words of B.2.
    """
    t = np.arange(4 * FS) / FS
    ir = np.sqrt(np.exp(-A60 * t / 0.4) + 1e-2 * np.exp(-A60 * t / 2.0))
    curve = room.decay_curve(ir, FS)
    result = room.room_parameters(ir, FS, limits=None)
    for name, lower in (("nonlinearity_t20", -25.0), ("nonlinearity_t30", -35.0)):
        first = _first_at_or_below(curve.levels, -5.0)
        last = _first_at_or_below(curve.levels, lower)
        r = np.corrcoef(curve.times[first : last + 1], curve.levels[first : last + 1])[
            0, 1
        ]
        assert getattr(result, name)[0] == pytest.approx(
            1000.0 * (1.0 - r * r), rel=1e-6
        )
    assert result.nonlinearity_t30 is not None
    assert float(result.nonlinearity_t30[0]) > 10.0


# ---------------------------------------------------------------------------
# decay_time: any evaluation range
# ---------------------------------------------------------------------------


def test_decay_time_over_the_ranges_of_room_parameters() -> None:
    """(-5, -25) is T20, (-5, -35) T30 and (0, -10) the early decay time."""
    ir = decaying_noise(1.0, 3.0, 9, pre_s=0.02)
    result = room.room_parameters(ir, FS)
    t20 = room.decay_time(ir, FS)
    t30 = room.decay_time(ir, FS, evaluation_range=(-5.0, -35.0))
    edt = room.decay_time(ir, FS, evaluation_range=(0.0, -10.0))
    np.testing.assert_array_equal(t20.times, result.t20)
    np.testing.assert_array_equal(t30.times, result.t30)
    np.testing.assert_array_equal(edt.times, result.edt)
    np.testing.assert_array_equal(t20.valid, result.t20_valid)
    np.testing.assert_array_equal(t30.valid, result.t30_valid)
    np.testing.assert_array_equal(edt.valid, result.edt_valid)
    np.testing.assert_array_equal(edt.early_decay_span, result.early_decay_span)
    assert t20.early_decay_span is None
    np.testing.assert_array_equal(t20.frequencies, result.frequencies)
    np.testing.assert_array_equal(t20.nonlinearity, result.nonlinearity_t20)
    np.testing.assert_array_equal(t30.nonlinearity, result.nonlinearity_t30)
    np.testing.assert_array_equal(edt.nonlinearity, result.nonlinearity_edt)
    np.testing.assert_array_equal(t20.bandwidth, result.bandwidth)
    np.testing.assert_array_equal(t20.truncation_level, result.truncation_level)
    assert t20.evaluation_range == (-5.0, -25.0)
    assert t20.decay_filtering == "time_reversed"


def test_decay_time_over_10_db_of_a_structural_decay() -> None:
    """The -5 dB to -15 dB of ISO 10848-1:2017, 7.3.4 on a damped mode.

    7.3.5 states the limit of the time-reversal technique for
    one-third-octave bands, "approximately four times lower" than the
    ``Ts > 70/f`` of forward analysis. At B T = 5 in the 100 Hz one-third
    octave, worst of the two phases: +1.50 %, inside the 5 % just noticeable
    difference of ISO 3382-1:2009, Table A.1, and the result is flagged
    valid. A 10 dB range is the shortest the standards evaluate, and the one
    the ringing of the filter weighs most on.
    """
    fraction, limits, fc, bandwidth = THIRD_100
    t60 = 5.0 / bandwidth
    results = [
        room.decay_time(
            damped_mode(fc, t60, phase),
            FS,
            limits=limits,
            fraction=fraction,
            evaluation_range=(-5.0, -15.0),
        )
        for phase in (0.0, np.pi / 2)
    ]
    times = [float(result.times[0]) for result in results]
    assert abs(worst_error_percent(times, t60)) < 3.0
    assert all(bool(result.valid[0]) for result in results)


@pytest.mark.parametrize(
    ("band", "evaluation_range", "least_percent"),
    [
        (OCTAVE_125, (-1.0, -11.0), 20.0),
        (OCTAVE_125, (-3.0, -13.0), 5.0),
        (THIRD_100, (-1.0, -11.0), 20.0),
        (THIRD_100, (-3.0, -13.0), 5.0),
    ],
    ids=["octave -1 to -11", "octave -3 to -13", "third -1 to -11", "third -3 to -13"],
)
def test_a_range_that_starts_above_minus_5_db_needs_bt_16_in_reverse_too(
    band: Band, evaluation_range: tuple[float, float], least_percent: float
) -> None:
    """The B T > 4 of the time-reversal technique is not that of every range.

    The curve of a band filtered in reverse is already below 0 dB when the
    direct sound arrives, so a range that starts above -5 dB begins in the
    ringing of the filter. At B T = 5, worst of the two phases, the mode
    reads +32.7 % and +8.3 % long in the octave over -1 dB to -11 dB and
    -3 dB to -13 dB, and +24.0 % and +6.4 % in the one-third octave; the
    result is not flagged valid and the warning names the range. At
    B T = 17 the same ranges read within 1 % (measured +0.91 % at most) and
    nothing is said.
    """
    fraction, limits, fc, bandwidth = band
    upper, lower = evaluation_range
    t60 = 5.0 / bandwidth
    times = []
    for phase in (0.0, np.pi / 2):
        mode = damped_mode(fc, t60, phase)
        with pytest.warns(
            room.RoomAcousticsWarning,
            match=rf"not above the 16 that the range {upper:g} dB to {lower:g} dB "
            r"keeps in this band\. .*ISO 10848-1:2017, 7\.3\.5",
        ):
            short = room.decay_time(
                mode,
                FS,
                limits=limits,
                fraction=fraction,
                evaluation_range=evaluation_range,
            )
        assert not bool(short.valid[0])
        times.append(float(short.times[0]))
    assert worst_error_percent(times, t60) > least_percent
    t60 = 17.0 / bandwidth
    resolved = [
        room.decay_time(
            damped_mode(fc, t60, phase),
            FS,
            limits=limits,
            fraction=fraction,
            evaluation_range=evaluation_range,
        )
        for phase in (0.0, np.pi / 2)
    ]
    assert all(bool(result.valid[0]) for result in resolved)
    assert abs(worst_error_percent([float(r.times[0]) for r in resolved], t60)) < 1.5


@pytest.mark.parametrize(
    ("evaluation_range", "percent"),
    [((-5.0, -15.0), 5.0), ((-5.0, -20.0), 2.5)],
    ids=["-5 to -15", "-5 to -20"],
)
def test_a_short_range_needs_bt_16_in_an_octave_band(
    evaluation_range: tuple[float, float], percent: float
) -> None:
    """Under 20 dB of range, B T > 4 is kept to one-third-octave bands.

    ISO 10848-1:2017, 7.3.5 states the limit of the time-reversal technique
    for one-third-octave bands. In the 125 Hz octave at B T = 5, -5 dB to
    -15 dB reads +3.30 % long and -5 dB to -20 dB +1.35 %, but +10.7 % and
    +5.9 % at B T = 4.01, over the 5 % just noticeable difference of
    ISO 3382-1:2009, Table A.1; the one-third octave reads +5.2 % and
    +2.6 % there. The octave band is therefore held to 16 and the
    one-third octave to 4.
    """
    upper, lower = evaluation_range
    for band, flagged in ((OCTAVE_125, False), (THIRD_100, True)):
        fraction, limits, fc, bandwidth = band
        t60 = 5.0 / bandwidth
        ir = damped_mode(fc, t60, 0.0)
        if flagged:
            result = room.decay_time(
                ir,
                FS,
                limits=limits,
                fraction=fraction,
                evaluation_range=evaluation_range,
            )
        else:
            with pytest.warns(
                room.RoomAcousticsWarning,
                match=rf"the range {upper:g} dB to {lower:g} dB keeps in this band",
            ):
                result = room.decay_time(
                    ir,
                    FS,
                    limits=limits,
                    fraction=fraction,
                    evaluation_range=evaluation_range,
                )
        assert bool(result.valid[0]) is flagged
        assert abs(100.0 * (float(result.times[0]) / t60 - 1.0)) < percent


def test_forward_analysis_of_a_short_range_is_not_told_to_reverse() -> None:
    """The advice to analyse in reverse is given only where it would help.

    Forward analysis of -1 dB to -11 dB at B T = 5 fails the 16 of
    ISO 3382-2:2008, 7.3, and the time-reversed analysis of that range needs
    16 too, so the warning stops at the clause. Over -10 dB to -30 dB the
    time-reversed analysis would resolve the decay, and the warning says so.
    """
    fraction, limits, fc, bandwidth = OCTAVE_125
    ir = damped_mode(fc, 5.0 / bandwidth, 0.0)
    with pytest.warns(
        room.RoomAcousticsWarning, match=r"7\.3 asks of forward analysis\.$"
    ):
        room.decay_time(
            ir,
            FS,
            limits=limits,
            fraction=fraction,
            evaluation_range=(-1.0, -11.0),
            decay_filtering="forward",
        )
    with pytest.warns(
        room.RoomAcousticsWarning, match=r"'time_reversed' is reliable from B T > 4"
    ):
        room.decay_time(
            ir,
            FS,
            limits=limits,
            fraction=fraction,
            evaluation_range=(-10.0, -30.0),
            decay_filtering="forward",
        )


@pytest.mark.parametrize("t60", [0.5, 1.0])
def test_integration_limit_stops_the_integral_with_no_tail(t60: float) -> None:
    """The -30 dB limit and -5 dB to -20 dB range of ISO 17497-1:2004, 7.5.

    The backward integral of exp(-a t) stopped at t_L is proportional to
    exp(-a t) - exp(-a t_L), which bends down towards t_L; its least-squares
    line over the range is computed here. The limit is counted along the
    decay from the start of the direct sound, and a decay of 60 dB in T has
    fallen 30 dB at t_L = T / 2. The line reads 2 % short of T (0.4887 s for
    0.5 s, 0.9775 s for 1 s), which the whole integral, compensated for its
    tail, does not.
    """
    ir = exponential(t60, 3.0 * t60)
    limited = room.decay_time(
        ir, FS, limits=None, evaluation_range=(-5.0, -20.0), integration_limit=-30.0
    )
    stop = round(t60 / 2.0 * FS)
    t = np.arange(stop) / FS
    a = A60 / t60
    energy = np.exp(-a * t) - math.exp(-a * stop / FS)
    levels = 10.0 * np.log10(energy / energy[0])
    first = _first_at_or_below(levels, -5.0)
    last = _first_at_or_below(levels, -20.0)
    slope = np.polyfit(t[first : last + 1], levels[first : last + 1], 1)[0]
    assert limited.times[0] == pytest.approx(-60.0 / slope, rel=1e-9)
    assert limited.times[0] < 0.99 * t60
    assert limited.truncation_level[0] == -math.inf
    whole = room.decay_time(ir, FS, limits=None, evaluation_range=(-5.0, -20.0))
    assert whole.times[0] == pytest.approx(t60, rel=1e-5)


@pytest.mark.parametrize("t60", [0.5, 1.0])
def test_integration_limit_stops_the_early_curve_too(t60: float) -> None:
    """A range from 0 dB is read from the early curve, cut at the same limit.

    The curve of exp(-a t) stopped at t_L = T / 2 is proportional to
    exp(-a t) - exp(-a t_L); the line through its samples from 0 dB to the
    first one at or below -10 dB reads 0.4982 s for 0.5 s and 0.9964 s for
    1 s, and the whole curve reads T.
    """
    ir = exponential(t60, 3.0 * t60)
    limited = room.decay_time(
        ir, FS, limits=None, evaluation_range=(0.0, -10.0), integration_limit=-30.0
    )
    stop = round(t60 / 2.0 * FS)
    t = np.arange(stop) / FS
    a = A60 / t60
    energy = np.exp(-a * t) - math.exp(-a * stop / FS)
    levels = 10.0 * np.log10(energy / energy[0])
    last = _first_at_or_below(levels, -10.0)
    slope = np.polyfit(t[: last + 1], levels[: last + 1], 1)[0]
    assert limited.times[0] == pytest.approx(-60.0 / slope, rel=1e-9)
    assert limited.times[0] < 0.998 * t60
    whole = room.decay_time(ir, FS, limits=None, evaluation_range=(0.0, -10.0))
    assert whole.times[0] == pytest.approx(t60, rel=1e-9)


@pytest.mark.parametrize("band", BANDS, ids=BAND_IDS)
def test_integration_limit_of_a_band_is_counted_from_the_direct_sound(
    band: Band,
) -> None:
    """In a band too, the -30 dB limit falls T / 2 after the direct sound.

    A damped mode at B T = 32 has an early curve proportional to
    exp(-a t) - exp(-a t_L), whose line over its first 10 dB reads 0.9964 T
    with t_L = T / 2. The library reads 0.9954 T to 0.9978 T in the octave
    and 0.9963 T to 0.9966 T in the third. Counted from where the integral
    of the time-reversed band starts, six reciprocal bandwidths earlier, the
    limit would give 0.955 T.
    """
    fraction, limits, fc, bandwidth = band
    t60 = 32.0 / bandwidth
    stop = round(t60 / 2.0 * FS)
    t = np.arange(stop) / FS
    energy = np.exp(-A60 * t / t60) - math.exp(-A60 * stop / FS / t60)
    levels = 10.0 * np.log10(energy / energy[0])
    last = _first_at_or_below(levels, -10.0)
    slope = np.polyfit(t[: last + 1], levels[: last + 1], 1)[0]
    assert -60.0 / slope == pytest.approx(0.9964 * t60, rel=1e-4)
    for phase in (0.0, np.pi / 2):
        limited = room.decay_time(
            damped_mode(fc, t60, phase),
            FS,
            limits=limits,
            fraction=fraction,
            evaluation_range=(0.0, -10.0),
            integration_limit=-30.0,
        )
        assert limited.times[0] == pytest.approx(-60.0 / slope, rel=3e-3)
        assert limited.truncation_level[0] == -math.inf


def test_decay_time_refuses_a_range_that_does_not_run_down() -> None:
    ir = exponential(1.0, 1.0)
    with pytest.raises(ValueError, match="'evaluation_range' must run downwards"):
        room.decay_time(ir, FS, evaluation_range=(-25.0, -5.0))
    with pytest.raises(ValueError, match="'evaluation_range' must run downwards"):
        room.decay_time(ir, FS, evaluation_range=(5.0, -25.0))
    with pytest.raises(ValueError, match="'integration_limit' must lie below"):
        room.decay_time(ir, FS, evaluation_range=(-5.0, -20.0), integration_limit=-20.0)


def _decay_time_record(evaluation_range: object) -> room.DecayTimeResult:
    return room.DecayTimeResult(
        frequencies=np.array([100.0]),
        times=np.array([1.0]),
        evaluation_range=evaluation_range,  # type: ignore[arg-type]
        dynamic_range=np.array([46.0]),
        truncation_level=np.array([-60.0]),
        bandwidth=np.array([23.0]),
        nonlinearity=np.array([0.0]),
    )


def test_a_record_refuses_the_range_decay_time_refuses() -> None:
    """A record built by hand holds the range to what ``decay_time`` takes.

    The pair is written upper level first, as the standards print a range,
    so the reversed pair is refused where the record is built and cannot be
    judged as another range: (-25, -5) would otherwise ask for 26 dB of
    dynamic range where T20 asks for 46 dB. (The record carries no decay
    range, which is what it is judged on otherwise.)
    """
    with pytest.raises(ValueError, match="'evaluation_range' must run downwards"):
        _decay_time_record((-25.0, -5.0))
    with pytest.raises(ValueError, match="'evaluation_range' must run downwards"):
        _decay_time_record((5.0, -25.0))
    with pytest.raises(ValueError, match="'evaluation_range' must be a pair"):
        _decay_time_record((-5.0,))
    with pytest.raises(TypeError, match="'evaluation_range' must be a pair"):
        _decay_time_record(("upper", "lower"))


@pytest.mark.parametrize(
    "evaluation_range",
    [[-5.0, -25.0], np.array([-5.0, -25.0]), (-5, -25)],
    ids=["list", "array", "integers"],
)
def test_a_record_keeps_its_range_as_a_pair_of_floats(evaluation_range: object) -> None:
    """Whatever sequence holds the range, ``valid`` reads the 46 dB of a T20.

    The record is built with no decay range, so its dynamic range is judged.
    """
    record = _decay_time_record(evaluation_range)
    assert record.evaluation_range == (-5.0, -25.0)
    assert all(type(level) is float for level in record.evaluation_range)
    assert bool(record.valid[0])
    lower = dataclasses.replace(record, dynamic_range=np.array([45.9]))
    assert not bool(lower.valid[0])


def test_decay_time_validity_follows_its_range_and_its_analysis() -> None:
    """With no decay range: 46 dB, 54 dB and 35 dB; 21 dB more than any other."""

    def result(
        evaluation_range: tuple[float, float], dynamic_range: float, **fields: object
    ) -> room.DecayTimeResult:
        values: dict[str, object] = {
            "frequencies": np.array([100.0]),
            "times": np.array([1.0]),
            "evaluation_range": evaluation_range,
            "dynamic_range": np.array([dynamic_range]),
            "truncation_level": np.array([-60.0]),
            "bandwidth": np.array([23.0]),
            "nonlinearity": np.array([0.0]),
        }
        values.update(fields)
        return room.DecayTimeResult(**values)  # type: ignore[arg-type]

    for evaluation_range, needed in (
        ((-5.0, -25.0), 46.0),
        ((-5.0, -35.0), 54.0),
        ((0.0, -10.0), 35.0),
        ((-5.0, -15.0), 36.0),
        ((0.0, -15.0), 40.0),
    ):
        assert not bool(result(evaluation_range, needed - 0.1).valid[0])
        assert bool(result(evaluation_range, needed).valid[0])
    narrow = {"bandwidth": np.array([10.0])}
    assert bool(result((-5.0, -25.0), 60.0, **narrow).valid[0])
    assert not bool(
        result((-5.0, -25.0), 60.0, decay_filtering="forward", **narrow).valid[0]
    )
    assert not bool(result((0.0, -10.0), 60.0, **narrow).valid[0])
    assert not bool(result((-5.0, -25.0), 60.0, times=np.array([np.nan])).valid[0])


def test_decay_time_validity_takes_bt_4_only_over_the_ranges_it_holds_for() -> None:
    """B T > 4 in reverse: from -5 dB over 20 dB, or over 10 dB in a narrow band.

    A band of 10 Hz and a decay time of 1 s make B T = 10, between the two
    limits. At 100 Hz that band is narrower than a one-third octave
    (0.23 x 100 Hz = 23 Hz) and at 20 Hz it is wider than one.
    """

    def valid(
        evaluation_range: tuple[float, float],
        frequency: float | None,
        decay_filtering: str = "time_reversed",
    ) -> bool:
        record = room.DecayTimeResult(
            frequencies=None if frequency is None else np.array([frequency]),
            times=np.array([1.0]),
            evaluation_range=evaluation_range,
            dynamic_range=np.array([90.0]),
            truncation_level=np.array([-80.0]),
            bandwidth=np.array([10.0]),
            nonlinearity=np.array([0.0]),
            decay_filtering=decay_filtering,  # type: ignore[arg-type]
        )
        return bool(record.valid[0])

    for evaluation_range in ((-5.0, -25.0), (-5.0, -35.0), (-10.0, -30.0)):
        assert valid(evaluation_range, 100.0)
        assert valid(evaluation_range, 20.0)
        assert valid(evaluation_range, None)
        assert not valid(evaluation_range, 100.0, "forward")
    for evaluation_range in ((-5.0, -15.0), (-5.0, -20.0), (-10.0, -20.0)):
        assert valid(evaluation_range, 100.0)
        assert not valid(evaluation_range, 20.0)
        assert not valid(evaluation_range, None)
        assert not valid(evaluation_range, 100.0, "forward")
    for evaluation_range in (
        (-1.0, -11.0),
        (-3.0, -13.0),
        (-4.9, -40.0),
        (-5.0, -14.0),
    ):
        assert not valid(evaluation_range, 100.0)
        assert not valid(evaluation_range, 20.0)
    third = room.DecayTimeResult(
        frequencies=np.array([100.0]),
        times=np.array([0.3]),
        evaluation_range=(-5.0, -15.0),
        dynamic_range=np.array([90.0]),
        truncation_level=np.array([-80.0]),
        bandwidth=np.array([0.23 * 100.0]),
        nonlinearity=np.array([0.0]),
    )
    assert bool(third.valid[0])
    octave = dataclasses.replace(
        third, bandwidth=np.array([0.71 * 100.0]), times=np.array([0.1])
    )
    assert not bool(octave.valid[0])


def test_decay_time_from_0_db_is_judged_on_the_span_of_its_fit() -> None:
    """A range from 0 dB is valid when B times 60/depth times its span exceeds 16.

    In a band of 23 Hz the first 10 dB must take more than 16 / (6 x 23) s =
    0.1159 s and the first 15 dB more than 16 / (4 x 23) s = 0.1739 s,
    whatever decay time the line through them gives; the span says nothing
    of a range that starts below 0 dB.
    """

    def result(
        evaluation_range: tuple[float, float], span: float, decay_time: float
    ) -> room.DecayTimeResult:
        return room.DecayTimeResult(
            frequencies=np.array([100.0]),
            times=np.array([decay_time]),
            evaluation_range=evaluation_range,
            dynamic_range=np.array([60.0]),
            truncation_level=np.array([-60.0]),
            bandwidth=np.array([23.0]),
            nonlinearity=np.array([0.0]),
            early_decay_span=np.array([span]),
        )

    for evaluation_range, least in (((0.0, -10.0), 0.1159), ((0.0, -15.0), 0.1739)):
        assert not bool(result(evaluation_range, least - 0.001, 9.0).valid[0])
        assert bool(result(evaluation_range, least + 0.001, 0.1).valid[0])
    assert bool(result((-5.0, -25.0), 0.001, 1.0).valid[0])
    with pytest.raises(ValueError, match="early_decay_span"):
        room.DecayTimeResult(
            frequencies=np.array([100.0]),
            times=np.array([1.0]),
            evaluation_range=(0.0, -10.0),
            dynamic_range=np.array([60.0]),
            truncation_level=np.array([-60.0]),
            bandwidth=np.array([23.0]),
            nonlinearity=np.array([0.0]),
            early_decay_span=np.array([0.2, 0.2]),
        )


# ---------------------------------------------------------------------------
# min_reliable_reverberation_time (ISO 3382-2:2008, 7.3 and its NOTE)
# ---------------------------------------------------------------------------


def test_min_reliable_reverberation_time_of_the_time_reversed_analysis() -> None:
    """NOTE to 7.3: "BT > 4 and T > Tdet/4" with the time-reversal technique."""
    assert room.min_reliable_reverberation_time(
        23.0, time_reversed=True
    ) == pytest.approx(4.0 / 23.0)
    assert room.min_reliable_reverberation_time(23.0) == pytest.approx(16.0 / 23.0)
    assert room.min_reliable_reverberation_time(
        1000.0, detector_time=0.2, time_reversed=True
    ) == pytest.approx(0.05)
    np.testing.assert_allclose(
        room.min_reliable_reverberation_time(
            np.array([23.0, 71.0]), time_reversed=True
        ),
        [4.0 / 23.0, 4.0 / 71.0],
    )


# ---------------------------------------------------------------------------
# What the options publish
# ---------------------------------------------------------------------------


def test_published_options() -> None:
    assert room.DECAY_FILTERINGS == ("time_reversed", "forward")
    assert room.DECAY_CURVE_QUANTITIES == ("reverberation", "early_decay")
    assert issubclass(room.RoomAcousticsWarning, UserWarning)


@pytest.mark.parametrize("zero_phase", [True, False])
def test_zero_phase_is_deprecated_and_does_nothing(*, zero_phase: bool) -> None:
    """Either value warns, and the analysis is the one ``decay_filtering`` names.

    Forward-backward filtering, which True asked for up to 4.1.0, was not the
    time-reversed filtering of the NOTE to ISO 3382-2:2008, 7.3.
    """
    ir = decaying_noise(1.0, 2.0, 6, pre_s=0.01)
    with pytest.warns(
        DeprecationWarning,
        match=r"'zero_phase' of room_parameters\(\) is deprecated since "
        r"phonometry 4\.2\.0 and will be removed in 5\.0\.0",
    ):
        result = room.room_parameters(ir, FS, zero_phase=zero_phase)
    assert_same(result, room.room_parameters(ir, FS))
    with pytest.warns(
        DeprecationWarning,
        match=r"'zero_phase' of decay_curve\(\) is deprecated since phonometry 4\.2\.0",
    ):
        curve = room.decay_curve(ir, FS, band=1000.0, zero_phase=zero_phase)
    assert_same(curve, room.decay_curve(ir, FS, band=1000.0))
    with pytest.warns(DeprecationWarning, match="deprecated since phonometry 4.2.0"):
        forward = room.room_parameters(
            ir, FS, decay_filtering="forward", zero_phase=zero_phase
        )
    assert_same(forward, room.room_parameters(ir, FS, decay_filtering="forward"))


def test_factory_with_one_unresolved_band_flags_that_band_alone() -> None:
    """The hand-built result the plot tests draw says what its docstring says."""
    from result_factories import _room_with_one_unresolved_band

    result = _room_with_one_unresolved_band()
    for flags in (result.edt_valid, result.t20_valid, result.t30_valid):
        assert flags.tolist() == [False, True, True]
