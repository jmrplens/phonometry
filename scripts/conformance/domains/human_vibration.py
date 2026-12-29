#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Human vibration (ISO 8041-1 / ISO 2631 / ISO 5349 / Directive 2002/44/EC).

Vibration as a person receives it: the ISO 8041-1 frequency weightings and
their tolerance bands, the whole-body quantities of ISO 2631, the hand-arm
quantities of ISO 5349-1/-2, and the daily exposure A(8) that Directive
2002/44/EC sets its action and limit values on.
"""

from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING, Literal

import numpy as np
import reference_data as ref

import phonometry as ph

from ..registry import (
    Basis,
    Outcome,
    numeric,
    printed_share,
    register,
    shortest_spelling,
)

if TYPE_CHECKING:
    from phonometry.vibration.human.exposure import WeightingName

_HUMAN_VIB = "Human vibration (ISO 8041 / 2631 / 5349)"


def _true_centre(n: int) -> float:
    """True IEC 61260 one-third-octave centre ``10^(n/10)`` Hz."""
    return float(10.0 ** (n / 10.0))


@register(
    _HUMAN_VIB,
    "ISO 8041-1:2017 Table B.8",
    "Wk design-goal factor at 6.31 Hz",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_iso8041_wk_annex_b() -> Outcome:
    factor = float(ph.vibration.weighting_factors("Wk", _true_centre(8)))
    return numeric(ref.ISO8041_1_WK_FACTOR_6P31HZ, factor, 5e-4, places=6)


@register(
    _HUMAN_VIB,
    "ISO 8041-1:2017 Table B.9",
    "Wm design-goal factor at 1.585 Hz",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_iso8041_wm_annex_b() -> Outcome:
    factor = float(ph.vibration.weighting_factors("Wm", _true_centre(2)))
    return numeric(ref.ISO8041_1_WM_FACTOR_1P585HZ, factor, 5e-5, places=6)


@register(
    _HUMAN_VIB,
    "ISO 8041-1:2017 Table 1",
    "Wh factor at the 500 rad/s reference",
    basis=Basis.PROPAGATED,
    terms=1,
)
def _chk_iso8041_wh_reference() -> Outcome:
    factor = float(ph.vibration.weighting_factors("Wh", ref.ISO8041_1_WH_REF_FREQ_HZ))
    return numeric(ref.ISO8041_1_WH_REF_FACTOR, factor, 1.5e-3, rel=True, places=4)


@register(
    _HUMAN_VIB,
    "ISO 8041-1:2017 Table B.1",
    "Wb design-goal factor at 6.31 Hz",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_iso8041_wb_annex_b() -> Outcome:
    factor = float(ph.vibration.weighting_factors("Wb", _true_centre(8)))
    return numeric(ref.ISO8041_1_WB_FACTOR_6P31HZ, factor, 5e-4, places=6)


@register(
    _HUMAN_VIB,
    "ISO 8041-1:2017 Table B.1",
    "Wb design-goal factors at 1 / 100 Hz",
    basis=Basis.WORST_OF_CELLS,
)
def _chk_iso8041_wb_annex_b_edges() -> Outcome:
    """Each factor within half a unit of the last digit the table prints it to."""
    return printed_share(
        {
            "1 Hz": shortest_spelling(ref.ISO8041_1_WB_FACTOR_1HZ),
            "100 Hz": shortest_spelling(ref.ISO8041_1_WB_FACTOR_100HZ),
        },
        {
            "1 Hz": float(ph.vibration.weighting_factors("Wb", _true_centre(0))),
            "100 Hz": float(ph.vibration.weighting_factors("Wb", _true_centre(20))),
        },
    )


@register(
    _HUMAN_VIB,
    "ISO 8041-1:2017 Table 1",
    "Wc factor at the 100 rad/s reference",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_iso8041_wc_reference() -> Outcome:
    factor = float(ph.vibration.weighting_factors("Wc", ref.ISO8041_1_WBV_REF_FREQ_HZ))
    return numeric(ref.ISO8041_1_WC_REF_FACTOR, factor, 5e-5, places=6)


@register(
    _HUMAN_VIB,
    "ISO 8041-1:2017 Table 1 + Table B.3",
    "Wd factors at the 100 rad/s reference and 1 Hz",
    basis=Basis.WORST_OF_CELLS,
)
def _chk_iso8041_wd_reference_and_annex_b() -> Outcome:
    """Each factor within half a unit of the last digit the table prints it to."""
    return printed_share(
        {
            "100 rad/s": shortest_spelling(ref.ISO8041_1_WD_REF_FACTOR),
            "1 Hz": shortest_spelling(ref.ISO8041_1_WD_FACTOR_1HZ),
        },
        {
            "100 rad/s": float(
                ph.vibration.weighting_factors("Wd", ref.ISO8041_1_WBV_REF_FREQ_HZ)
            ),
            "1 Hz": float(ph.vibration.weighting_factors("Wd", _true_centre(0))),
        },
    )


@register(
    _HUMAN_VIB,
    "ISO 8041-1:2017 Table B.4",
    "We design-goal factor at 8 Hz",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_iso8041_we_annex_b() -> Outcome:
    factor = float(ph.vibration.weighting_factors("We", _true_centre(9)))
    return numeric(ref.ISO8041_1_WE_FACTOR_8HZ, factor, 5e-5, places=6)


@register(
    _HUMAN_VIB,
    "ISO 8041-1:2017 Table B.5",
    "Wf design-goal factors at 0.1585 / 0.1 Hz",
    basis=Basis.WORST_OF_CELLS,
)
def _chk_iso8041_wf_annex_b() -> Outcome:
    """Each factor within half a unit of the last digit the table prints it to."""
    return printed_share(
        {
            "0.1585 Hz": shortest_spelling(ref.ISO8041_1_WF_FACTOR_0P1585HZ),
            "0.1 Hz": shortest_spelling(ref.ISO8041_1_WF_FACTOR_0P1HZ),
        },
        {
            "0.1585 Hz": float(ph.vibration.weighting_factors("Wf", _true_centre(-8))),
            "0.1 Hz": float(ph.vibration.weighting_factors("Wf", _true_centre(-10))),
        },
    )


@register(
    _HUMAN_VIB,
    "ISO 8041-1:2017 Table B.7",
    "Wj design-goal factors at 6.31 / 8 Hz",
    basis=Basis.WORST_OF_CELLS,
)
def _chk_iso8041_wj_annex_b() -> Outcome:
    """Each factor within half a unit of the last digit the table prints it to."""
    return printed_share(
        {
            "6.31 Hz": shortest_spelling(ref.ISO8041_1_WJ_FACTOR_6P31HZ),
            "8 Hz": shortest_spelling(ref.ISO8041_1_WJ_FACTOR_8HZ),
        },
        {
            "6.31 Hz": float(ph.vibration.weighting_factors("Wj", _true_centre(8))),
            "8 Hz": float(ph.vibration.weighting_factors("Wj", _true_centre(9))),
        },
    )


@register(
    _HUMAN_VIB,
    "ISO 8041-1:2017 Table 5 + Annex B",
    "All nine weightings inside the tolerance envelope (318 printed bands)",
    basis=Basis.RECORD,
)
def _chk_iso8041_table5_envelope() -> Outcome:
    violations = 0
    for name, rows in ref.ISO8041_1_ANNEX_B_FACTORS.items():
        ft1, ft2, ft3, ft4 = ref.ISO8041_1_TABLE4_TRANSITIONS[name]
        for n, printed in rows:
            freq = _true_centre(n)
            if freq <= ft1:
                region = 0
            elif freq < ft2:
                region = 1
            elif freq <= ft3:
                region = 2
            elif freq < ft4:
                region = 3
            else:
                region = 4
            upper, lower = ref.ISO8041_1_TABLE5_TOLERANCES[region]
            ratio = float(ph.vibration.weighting_factors(name, freq)) / printed - 1.0
            if not -lower <= ratio <= upper:
                violations += 1
    return numeric(
        0.0,
        float(violations),
        0.0,
        places=0,
        expected_label="0 bands outside the Table 5 tolerances",
    )


@register(
    _HUMAN_VIB,
    "ISO 5349-2:2001 Example E.2.1",
    "Single-tool daily exposure A(8)",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_iso5349_e21() -> Outcome:
    a8 = ph.vibration.daily_exposure(7.4, 2.5 * 3600.0)
    return numeric(ref.ISO5349_2_E21_A8, a8, 0.05, unit="m/s^2", places=2)


@register(
    _HUMAN_VIB,
    "ISO 5349-2:2001 Example E.3",
    "Forestry three-task A(8)",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_iso5349_e3() -> Outcome:
    a8 = ph.vibration.hav_daily_exposure(
        [4.6, 6.0, 3.6], [2 * 3600.0, 1 * 3600.0, 2 * 3600.0]
    )
    return numeric(ref.ISO5349_2_E3_A8, a8, 0.05, unit="m/s^2", places=2)


@register(
    _HUMAN_VIB,
    "ISO 5349-1:2001 Eq. (C.1)",
    "VWF 10 % lifetime Dy at A(8)=7",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_iso5349_vwf() -> Outcome:
    from scipy.optimize import brentq

    lifetime = ph.vibration.hav_vwf_lifetime_years
    # The bracket keeps to the 1 to 10 years C.3 gives values for.
    a8 = brentq(
        lambda a: lifetime(a) - ref.ISO5349_1_VWF_DY_YEARS,
        3.0,
        26.0,
        xtol=1e-12,
    )
    return numeric(ref.ISO5349_1_VWF_A8, a8, 0.5, unit="m/s^2", places=3)


@register(
    _HUMAN_VIB,
    "Directive 2002/44/EC Art. 3",
    "HAV/WBV action & limit values",
    basis=Basis.RECORD,
)
def _chk_directive_2002_44() -> Outcome:
    hav = ph.vibration.exposure_assessment(1.0, kind="hav")
    wbv = ph.vibration.exposure_assessment(0.1, kind="wbv")
    ok = (
        hav.action_value == ref.DIRECTIVE_2002_44_HAV_EAV
        and hav.limit_value == ref.DIRECTIVE_2002_44_HAV_ELV
        and wbv.action_value == ref.DIRECTIVE_2002_44_WBV_EAV
        and wbv.limit_value == ref.DIRECTIVE_2002_44_WBV_ELV
    )
    exp = (
        f"HAV {ref.DIRECTIVE_2002_44_HAV_EAV}/{ref.DIRECTIVE_2002_44_HAV_ELV}, "
        f"WBV {ref.DIRECTIVE_2002_44_WBV_EAV}/{ref.DIRECTIVE_2002_44_WBV_ELV} m/s^2"
    )
    got = (
        f"HAV {hav.action_value}/{hav.limit_value}, "
        f"WBV {wbv.action_value}/{wbv.limit_value} m/s^2"
    )
    return Outcome(expected=exp, computed=got, delta="0", passed=ok)


# ---------------------------------------------------------------------------
# The band-limiting weighting: Annex B's own three columns (5.6.6).
# ---------------------------------------------------------------------------
#: Sampled band-limiting factors, one per printed corner shape: the shared
#: 0.4 Hz / 100 Hz pair (Table B.8), and the three weightings whose corners
#: differ (Tables B.5, B.6 and B.9).
#: ``(weighting, band number, printed label, printed factor)``.
_BAND_LIMITING_SAMPLES: tuple[tuple[WeightingName, int, str, float], ...] = (
    ("Wk", -2, "0.631", 0.9279),
    ("Wf", -4, "0.3981", 0.9279),
    ("Wh", 10, "10", 0.9291),
    ("Wm", 1, "1.259", 0.9291),
)


@register(
    _HUMAN_VIB,
    "ISO 8041-1:2017 5.6.6 + Annex B",
    "All nine band-limiting responses inside the Table 5 envelope (318 bands)",
    basis=Basis.RECORD,
)
def _chk_iso8041_band_limiting_envelope() -> Outcome:
    violations = 0
    for name, rows in ref.ISO8041_1_ANNEX_B_BAND_LIMITING.items():
        ft1, ft2, ft3, ft4 = ref.ISO8041_1_TABLE4_TRANSITIONS[name]
        for n, printed in rows:
            freq = _true_centre(n)
            if freq <= ft1:
                region = 0
            elif freq < ft2:
                region = 1
            elif freq <= ft3:
                region = 2
            elif freq < ft4:
                region = 3
            else:
                region = 4
            upper, lower = ref.ISO8041_1_TABLE5_TOLERANCES[region]
            factor = float(ph.vibration.band_limiting_factors(name, freq))
            if not -lower <= factor / printed - 1.0 <= upper:
                violations += 1
    return numeric(
        0.0,
        float(violations),
        0.0,
        places=0,
        expected_label="0 bands outside the Table 5 tolerances",
    )


def _register_band_limiting_samples() -> None:
    """One row per sampled band-limiting factor of Annex B."""
    for weighting, band, label, printed in _BAND_LIMITING_SAMPLES:

        def _check(
            weighting: WeightingName = weighting,
            band: int = band,
            printed: float = printed,
        ) -> Outcome:
            factor = float(
                ph.vibration.band_limiting_factors(weighting, _true_centre(band))
            )
            return numeric(printed, factor, 5e-5, places=6)

        register(
            _HUMAN_VIB,
            "ISO 8041-1:2017 Annex B",
            f"{weighting} band-limiting factor at {label} Hz",
            basis=Basis.PRINTED_DIGIT,
        )(_check)


_register_band_limiting_samples()


@register(
    _HUMAN_VIB,
    "ISO 8041-1:2017 Table B.5",
    "Wf design-goal factor at 0.3981 Hz, the cell Table 2 row 2 turns on",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_iso8041_wf_annex_b_reference_band() -> Outcome:
    factor = float(ph.vibration.weighting_factors("Wf", _true_centre(-4)))
    return numeric(0.3884, factor, 5e-5, places=6)


# ---------------------------------------------------------------------------
# Tables 10 and 11: the decay of the running r.m.s. after the signal stops.
# ---------------------------------------------------------------------------
def _measured_decay_time_s(
    integration_time_s: float, method: Literal["linear", "exponential"]
) -> float:
    """5.13 applied to :func:`running_rms`: hold, cut, time down to 10 %."""
    fs = 5000.0
    frequency = ph.vibration.REFERENCE_FREQUENCY_HZ["Wk"]
    steady = (
        5.0 * integration_time_s if method == "linear" else 20.0 * integration_time_s
    )
    decay = 1.5 * integration_time_s if method == "linear" else 6.0 * integration_time_s
    held = int(round(steady * fs))
    total = held + int(round(decay * fs))
    t = np.arange(total) / fs
    signal = np.where(np.arange(total) < held, np.sin(2.0 * np.pi * frequency * t), 0.0)
    indicated = ph.vibration.running_rms(
        signal, fs, integration_time=integration_time_s, method=method
    )
    after = indicated[held - 1 :]
    # ``argmax`` on an all-false mask is 0, which would report a decay of
    # 0.000 s and, in the rate row that divides 20 dB by it, end the whole
    # report on a ZeroDivisionError instead of failing this one row. The
    # simulated tail is long enough for every printed time constant, so a
    # crossing that never happens means the tail is too short.
    below = after < 0.1 * after[0]
    if not below.any():
        msg = (
            f"the {method} running r.m.s. of tau = {integration_time_s} s did "
            f"not fall to 10 % inside the {decay:.3g} s simulated after the cut."
        )
        raise AssertionError(msg)
    return float(np.argmax(below)) / fs


def _register_decay_times() -> None:
    """One row per printed decay time of Tables 10 and 11."""
    tables: tuple[
        tuple[
            Literal["linear", "exponential"],
            str,
            tuple[tuple[float, float, float], ...],
        ],
        ...,
    ] = (
        ("linear", "Table 10", ref.ISO8041_1_TABLE10_DECAY_S),
        ("exponential", "Table 11", ref.ISO8041_1_TABLE11_DECAY_S),
    )
    for method, table, rows in tables:
        for tau, printed, tolerance in rows:

            def _check(
                method: Literal["linear", "exponential"] = method,
                tau: float = tau,
                printed: float = printed,
                tolerance: float = tolerance,
            ) -> Outcome:
                measured = _measured_decay_time_s(tau, method)
                return numeric(printed, measured, tolerance, unit="s", places=3)

            register(
                _HUMAN_VIB,
                f"ISO 8041-1:2017 {table}",
                f"Running r.m.s. decay to 10 %, {method} averaging, tau = {tau:g} s",
                basis=Basis.CLAUSE,
            )(_check)


_register_decay_times()


def _register_decay_rates() -> None:
    """One row per printed decay rate of Table 11, as its own interval."""
    for tau, lower, upper in ref.ISO8041_1_TABLE11_DECAY_RATE_DB_PER_S:

        def _check(
            tau: float = tau, lower: float = lower, upper: float = upper
        ) -> Outcome:
            # The decay runs 20 dB down, from the initial value to 10 % of it,
            # so the rate the table prints is that 20 dB over the time the
            # library's running r.m.s. actually takes to get there.
            rate = 20.0 / _measured_decay_time_s(tau, "exponential")
            # The centre and half width of the printed interval, taken in
            # decimal so the published limit is the printed one.
            low, high = Decimal(repr(lower)), Decimal(repr(upper))
            return numeric(
                float((low + high) / 2),
                rate,
                float((high - low) / 2),
                unit="dB/s",
                places=2,
                expected_label=f"{lower:g} to {upper:g} dB/s",
            )

        register(
            _HUMAN_VIB,
            "ISO 8041-1:2017 Table 11",
            f"Equivalent decay rate, exponential averaging, tau = {tau:g} s",
            basis=Basis.CLAUSE,
        )(_check)


_register_decay_rates()
