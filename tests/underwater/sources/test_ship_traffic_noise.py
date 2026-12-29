#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Tests for predicted ship-traffic source-level spectra.

Oracle for JOMOPANS-ECHO: the authors' own Excel reference implementation
(File S1 of MacGillivray & de Jong 2021), cached values for a Bulker sailing at
13.5 kt with length 211 m, in decidecade bands. RANDI is pinned against the
printed Table 2 of the RANDI 3.1 physics report, and Wales-Heitmeyer against
the mean-spectrum equation and asymptote statements printed in the 2002 paper.
"""

from __future__ import annotations

import matplotlib as mpl

mpl.use("Agg")
import numpy as np
import pytest

from phonometry import underwater

# Excel File S1 cached values: (frequency Hz, source PSD, decidecade band SL)
# for a Bulker, V = 13.5 kt, l = 211 m.
_ECHO_ORACLE = [
    (10.0, 157.234, 160.870),
    (12.5893, 158.4025, 163.0386),
    (39.8107, 166.8859, 176.5221),  # hump rising edge
    (50.119, 167.282, 177.918),  # low-frequency cargo hump peak
    (63.0957, 164.2368, 175.8729),  # hump falling edge
    (100.0, 155.736, 169.372),
    (158.4893, 153.3360, 168.9722),
    (1000.0, 137.758, 161.394),
    (3162.2777, 127.5927, 156.2288),
    (19952.6231, 111.5170, 148.1531),  # high-frequency tail
    (31622.777, 107.512, 146.148),
]


def _at(spectrum: underwater.ShipTrafficSpectrum, freq: float) -> tuple[float, float]:
    idx = int(np.argmin(np.abs(spectrum.frequencies - freq)))
    return float(spectrum.source_psd[idx]), float(spectrum.band_level[idx])


def test_jomopans_echo_matches_reference_calculator() -> None:
    s = underwater.ship_source_spectrum(
        13.5, length_m=211.0, vessel_class="bulker", model="jomopans-echo"
    )
    assert isinstance(s, underwater.ShipTrafficSpectrum)
    for freq, psd_o, band_o in _ECHO_ORACLE:
        psd, band = _at(s, freq)
        assert psd == pytest.approx(psd_o, abs=1e-2)
        assert band == pytest.approx(band_o, abs=1e-2)


def test_jomopans_echo_faster_ship_is_louder() -> None:
    slow = underwater.ship_source_spectrum(
        10.0, length_m=200.0, vessel_class="containership"
    )
    fast = underwater.ship_source_spectrum(
        20.0, length_m=200.0, vessel_class="containership"
    )
    # 60*log10(V/Vc): +60*log10(2) ~ 18 dB louder at double the speed.
    assert np.all(fast.source_psd > slow.source_psd)
    assert float(np.mean(fast.source_psd - slow.source_psd)) == pytest.approx(
        60.0 * np.log10(2.0), abs=1e-6
    )


def test_cargo_low_frequency_hump_present() -> None:
    # Cargo vessels have an extra LF peak below 100 Hz; a tug (non-cargo) does not.
    bulker = underwater.ship_source_spectrum(
        13.9, length_m=200.0, vessel_class="bulker"
    )
    # Peak of the spectrum sits below 100 Hz for the cargo hump.
    peak_f = float(bulker.frequencies[int(np.argmax(bulker.source_psd))])
    assert peak_f < 100.0


def test_randi_and_wales_heitmeyer_run() -> None:
    r = underwater.ship_source_spectrum(15.0, length_m=250.0, model="randi")
    w = underwater.ship_source_spectrum(model="wales-heitmeyer")
    assert r.vessel_class is None
    assert w.speed_kt is None
    assert w.length_m is None
    # Both give physically plausible source PSD near 100-160 dB at 1 kHz.
    assert 100.0 < _at(r, 1000.0)[0] < 200.0
    assert 100.0 < _at(w, 1000.0)[0] < 200.0


# Wales & Heitmeyer, J. Acoust. Soc. Am. 111 (3), 2002: the printed ensemble
# mean-spectrum equation S(f) = 230.0 - 10 lg(f^3.594)
# + 10 lg((1 + (f/340)^2)^0.917), dB re 1 uPa^2/Hz at 1 m, valid 30-1200 Hz
# (factual reference values). Anchors below are hand-evaluated from that
# printed closed form at frequencies spanning the validity band.
_WALES_HEITMEYER_EQ = [
    (30.0, 176.9431),
    (50.0, 169.0242),
    (100.0, 158.4504),
    (200.0, 148.4844),
    (340.0, 141.7791),  # printed breakpoint frequency
    (400.0, 139.9420),
    (600.0, 135.7862),
    (1000.0, 131.2083),
    (1200.0, 129.6866),
]


def test_wales_heitmeyer_printed_equation_values() -> None:
    freqs = [f for f, _ in _WALES_HEITMEYER_EQ]
    s = underwater.ship_source_spectrum(model="wales-heitmeyer", frequencies=freqs)
    for (_, psd_ref), psd in zip(_WALES_HEITMEYER_EQ, s.source_psd, strict=True):
        assert float(psd) == pytest.approx(psd_ref, abs=1e-3)


def test_wales_heitmeyer_printed_asymptotes() -> None:
    # The paper states the low-frequency power-law exponent is -3.6, the
    # high-frequency exponent -1.76 (= 3.594 - 2 x 0.917) and the breakpoint
    # between the asymptotes 340 Hz.
    lo = underwater.ship_source_spectrum(
        model="wales-heitmeyer", frequencies=[30.0, 60.0]
    )
    lo_exp = float(lo.source_psd[1] - lo.source_psd[0]) / (10.0 * np.log10(2.0))
    assert lo_exp == pytest.approx(-3.6, abs=0.05)
    # The high-frequency asymptote lies above the measurements, so it warns.
    with pytest.warns(underwater.ShipTrafficNoiseWarning, match="6800 Hz and 13600 Hz"):
        hi = underwater.ship_source_spectrum(
            model="wales-heitmeyer", frequencies=[6800.0, 13600.0]
        )
    hi_exp = float(hi.source_psd[1] - hi.source_psd[0]) / (10.0 * np.log10(2.0))
    assert hi_exp == pytest.approx(-1.76, abs=0.01)
    # At the 340 Hz breakpoint the correction term lifts the pure power law
    # by 10 lg(2^0.917) = 2.7604 dB.
    at = underwater.ship_source_spectrum(model="wales-heitmeyer", frequencies=[340.0])
    power_law_only = 230.0 - 10.0 * 3.594 * np.log10(340.0)
    assert float(at.source_psd[0]) - power_law_only == pytest.approx(
        10.0 * np.log10(2.0**0.917), abs=1e-9
    )


def test_wales_heitmeyer_answers_the_bands_it_was_measured_in() -> None:
    # "for frequencies between 30 Hz and 1200 Hz", from 54 spectra (Wales &
    # Heitmeyer 2002, abstract, printed p. 1211). The decidecade bands of that
    # interval are those of 10^(n/10) Hz for n = 15 to 30.
    s = underwater.ship_source_spectrum(model="wales-heitmeyer")
    np.testing.assert_allclose(s.frequencies, 10.0 ** (np.arange(15, 31) / 10.0))
    # The printed equation over those sixteen bands, summed with the width of each.
    f = s.frequencies
    psd = 230.0 - 35.94 * np.log10(f) + 9.17 * np.log10(1.0 + (f / 340.0) ** 2)
    width = f * (10.0**0.05 - 10.0**-0.05)
    total = 10.0 * np.log10(np.sum(width * 10.0 ** (psd / 10.0)))
    assert total == pytest.approx(188.30, abs=0.01)
    assert 10.0 * np.log10(np.sum(10.0 ** (s.band_level / 10.0))) == pytest.approx(
        total, abs=0.01
    )


@pytest.mark.parametrize("model", ["jomopans-echo", "randi"])
def test_the_other_ship_models_keep_their_bands(model: str) -> None:
    f = underwater.ship_source_spectrum(model=model).frequencies
    np.testing.assert_allclose(f, 10.0 ** (np.arange(10, 46) / 10.0))


@pytest.mark.parametrize(
    ("asked", "named"),
    [
        ([10.0, 100.0], r"30 to 1200 Hz \(asked for 10 Hz\)"),
        ([100.0, 1250.0], r"30 to 1200 Hz \(asked for 1250 Hz\)"),
        ([10.0, 100.0, 2000.0], r"\(asked for 10 Hz and 2000 Hz\)"),
    ],
)
def test_wales_heitmeyer_outside_its_measurements_warns_once(
    asked: list[float], named: str
) -> None:
    with pytest.warns(underwater.ShipTrafficNoiseWarning, match=named) as caught:
        s = underwater.ship_source_spectrum(model="wales-heitmeyer", frequencies=asked)
    assert len(caught) == 1
    # The level is still that of the printed equation.
    at = asked[0]
    printed = 230.0 - 35.94 * np.log10(at) + 9.17 * np.log10(1.0 + (at / 340.0) ** 2)
    assert float(s.source_psd[0]) == pytest.approx(printed, abs=1e-9)


def test_wales_heitmeyer_at_the_printed_ends_is_silent() -> None:
    # A warning is an error in this suite, so the call is the check.
    s = underwater.ship_source_spectrum(
        model="wales-heitmeyer", frequencies=[30.0, 1200.0]
    )
    assert np.all(np.isfinite(s.source_psd))


def test_wales_heitmeyer_ignores_speed_and_length() -> None:
    a = underwater.ship_source_spectrum(5.0, length_m=100.0, model="wales-heitmeyer")
    b = underwater.ship_source_spectrum(25.0, length_m=400.0, model="wales-heitmeyer")
    assert np.allclose(a.source_psd, b.source_psd)


def test_vessel_classes_exposed() -> None:
    assert "bulker" in underwater.VESSEL_CLASSES
    assert "containership" in underwater.VESSEL_CLASSES
    assert len(underwater.VESSEL_CLASSES) == 13


def test_unknown_class_and_model_rejected() -> None:
    with pytest.raises(ValueError, match=r"'vessel_class' must be one of"):
        underwater.ship_source_spectrum(12.0, length_m=100.0, vessel_class="submarine")
    with pytest.raises(ValueError, match=r"'model' must be one of"):
        underwater.ship_source_spectrum(12.0, length_m=100.0, model="urick")


def test_a_frequency_that_is_not_positive_is_named_by_its_parameter() -> None:
    with pytest.raises(ValueError, match=r"'frequencies' must be"):
        underwater.ship_source_spectrum(12.0, length_m=100.0, frequencies=[100.0, -1.0])


def test_ship_traffic_plot_smoke() -> None:
    s = underwater.ship_source_spectrum(
        18.0, length_m=300.0, vessel_class="containership"
    )
    assert s.plot() is not None


# RANDI 3.1 Physics Description (Breeding et al., NRL/FR/7176--95-9628,
# approved for public release; Table 2): representative source levels, dB re
# 1 uPa at 1 m, computed from Eq. (2)-(5) with the average length and speed of
# each Table 1 class. The module reproduces the Large Tanker and Super Tanker
# rows to 0.06 dB at every tabulated frequency, and the Merchant/Tanker rows
# at all but one cell each (25 Hz and 300 Hz respectively, where the printed
# table deviates ~1-3 dB from its own equations; those cells and the Fishing
# row, whose assumed average is not reproducible, are excluded).
_RANDI_TABLE2 = [
    # (length ft, speed kt, {frequency: level})
    (337.5, 12.5, {10.0: 160.9, 50.0: 162.6, 100.0: 153.5, 300.0: 137.1}),  # Merchant
    (450.0, 14.0, {10.0: 167.0, 25.0: 170.8, 50.0: 168.6, 100.0: 159.2}),  # Tanker
    (
        600.0,
        16.5,
        {10.0: 174.8, 25.0: 178.6, 50.0: 176.0, 100.0: 166.3, 300.0: 149.3},
    ),  # Large Tanker
    (
        1000.0,
        18.5,
        {10.0: 185.0, 25.0: 188.8, 50.0: 185.4, 100.0: 174.6, 300.0: 156.8},
    ),  # Super Tanker
]


@pytest.mark.parametrize(("length_ft", "speed_kn", "levels"), _RANDI_TABLE2)
def test_randi_reproduces_report_table_2(
    length_ft: float,
    speed_kn: float,
    levels: dict[float, float],
) -> None:
    from phonometry.underwater.sources.ship_traffic_noise import _randi

    f = np.array(sorted(levels))
    got = _randi(f, speed_kn, length_ft * 0.3048)
    for idx, (freq, ref) in enumerate(sorted(levels.items())):
        assert float(got[idx]) == pytest.approx(ref, abs=0.1), freq


# ---------------------------------------------------------------------------
# JOMOPANS-ECHO vs the classic Overseas Harriette measurement
# ---------------------------------------------------------------------------

# Ainslie, Principles of Sonar Performance Modelling (2010), Table 8.16
# (p. 421): third-octave dipole source levels of the cargo ship M/V Overseas
# Harriette (173 m bulk carrier) at three speeds, from the Arveson &
# Vendittis (2000) measurements — the classic single-ship anchor for
# class-average source-level models. dB re uPa2 m2.
_HARRIETTE_FREQS = [50.0, 100.0, 200.0, 500.0, 1000.0, 2000.0]
_HARRIETTE_LEVELS = {
    16.0: [185.0, 180.0, 174.0, 168.0, 166.0, 163.0],
    12.0: [178.0, 169.0, 164.0, 161.0, 159.0, 155.0],
    8.0: [163.0, 154.0, 156.0, 157.0, 156.0, 152.0],
}


@pytest.mark.parametrize("speed_kn", [16.0, 12.0])
def test_jomopans_echo_tracks_overseas_harriette_at_speed(
    speed_kn: float,
) -> None:
    # At the vessel's service speeds the class-average bulker prediction must
    # track the measured individual ship within the model's own class spread:
    # MacGillivray & de Jong (2021) report within-class standard deviations of
    # roughly 5 dB per band, so 8 dB per band (< 2 sigma) and
    # 4 dB on the six-band mean are the tolerance. This is a cross-check
    # anchor for the speed/length scaling and band conversion, not a digit
    # oracle.
    res = underwater.ship_source_spectrum(
        speed_kn,
        length_m=173.0,
        vessel_class="bulker",
        frequencies=_HARRIETTE_FREQS,
    )
    diff = res.band_level - np.asarray(_HARRIETTE_LEVELS[speed_kn])
    assert float(np.max(np.abs(diff))) <= 8.0
    assert float(np.mean(np.abs(diff))) <= 4.0


def test_jomopans_echo_overseas_harriette_low_speed_mean() -> None:
    # At 8 kt the v^6 speed law of the class average under-predicts the
    # machinery-dominated high bands of this particular ship (a documented
    # limitation of speed-scaled class averages at low speed), so only the
    # six-band mean deviation is constrained, at 6 dB (about one class
    # standard deviation).
    res = underwater.ship_source_spectrum(
        8.0,
        length_m=173.0,
        vessel_class="bulker",
        frequencies=_HARRIETTE_FREQS,
    )
    diff = res.band_level - np.asarray(_HARRIETTE_LEVELS[8.0])
    assert float(np.mean(np.abs(diff))) <= 6.0
