#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Filter class and weighting deviation, computed once for two readers.

The registry checks of :mod:`conformance.domains.filters` and the "Numerical
validation - filters & weightings" showcase at the head of the report need the
same two things: the IEC 61260-1 class verdict of a designed filter bank, and
how far a designed weighting curve sits from the normative one. They are
computed here so the two can never disagree - a showcase that computed its own
numbers could print a class-1 table above a failing check row.

Each returns a small frozen record carrying not just the verdict and the
margin but the *binding* band or frequency behind it, with the measured value
and the acceptance limit it is compared against, so the report can show the
number and the range it must sit in rather than a margin alone.
"""

from __future__ import annotations

import math
import os
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

import numpy as np
import reference_data as ref

from phonometry import filters
from phonometry.filters.compliance import (
    _FILTER_EDITIONS,
    _band_relative_attenuation,
    _BandGrid,
    _map_breakpoint,
    class_limits,
    verify_filter_class,
)
from phonometry.filters.weighting import _runtime_frequency_response

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

_FILTER_ARCHS: list[Literal["butter", "cheby1", "cheby2", "ellip", "bessel"]] = [
    "butter",
    "cheby1",
    "cheby2",
    "ellip",
    "bessel",
]


@dataclass(frozen=True)
class FilterClass:
    """IEC 61260-1 class verification summary for one architecture.

    Beyond the pass/fail verdict and margins, this captures the *binding*
    band and point - the measured relative attenuation there and the class-1
    acceptance limit it is compared against - so the report can show the
    number and the range it must sit in, not just the margin.
    """

    overall_class: int | None
    min_margin1: float
    min_margin2: float
    bind_freq: float
    bind_measured_db: float
    bind_limit_db: float
    bind_side: str  # "ceil" (upper limit), "floor" (pass-band min) or
    # "stop" (stop-band min) - the side of the acceptance band that binds


@dataclass(frozen=True)
class WeightingDeviation:
    """Weighting deviation split into an informational maximum and the
    compliance margin evaluated at the *binding* frequency.

    ``worst_*`` is the largest |designed - nominal| across the band (usually
    at a frequency extreme, where the class-1 tolerance is widest and
    asymmetric). ``bind_*`` is taken at the frequency with the least headroom
    to its acceptance band - where deviation, the +/- tolerance and the
    headroom are co-located, so "value vs range" is unambiguous.
    """

    worst_freq: float
    worst_dev: float
    bind_freq: float
    bind_dev: float
    bind_lower: float
    bind_upper: float
    min_headroom: float


def _filter_class(
    arch: Literal["butter", "cheby1", "cheby2", "ellip", "bessel"], fraction: float
) -> FilterClass:
    """IEC 61260-1 Table 1 class verification summary for one architecture.

    The pass/fail verdict and margins come from the library's
    ``verify_filter_class`` (authoritative), read on the Table 1 mask alone:
    the rows this feeds cite Table 1, and the effective bandwidth and the
    summation of outputs have rows of their own in ``filter_tests``. The binding measured value and
    limit are re-derived here with the same public ``class_limits`` on the
    same response the verifier reads, the alias images of a decimated band
    included, so they cannot disagree with the library margin (a smoke-test
    guard asserts the re-derived margin equals the library's).
    """
    bank = filters.OctaveFilterBank(
        48000,
        fraction=fraction,
        order=6,
        limits=[100, 10000],
        design=filters.FilterDesign(filter_type=arch),
    )
    result = verify_filter_class(bank)
    bands = result.bands
    worst = min(bands, key=lambda b: b["margin_class1_db"])
    idx = [b["frequency"] for b in bands].index(worst["frequency"])
    fm = float(bank.frequencies[idx])
    # The points the verifier reads: the band's response at the input rate on
    # its decimated half-band, on the Table 1 breakpoints and on every alias
    # image up to half the input rate.
    grid = _BandGrid(
        np.asarray(bank.sos[idx], dtype=np.float64),
        int(bank.factor[idx]),
        float(bank.fs),
        fm,
        2**15,
    )
    freqs, delta = grid.baseband()
    spec = _FILTER_EDITIONS["2014"]
    exponents = [row[0] for row in (*spec["passband_max"], *spec["stopband_min"])]
    ratios = np.array([_map_breakpoint(x, bank.fraction) for x in exponents])
    breakpoints = fm * np.concatenate([1.0 / ratios, ratios])
    breakpoints = breakpoints[breakpoints < bank.fs / 2.0]
    parts = [
        (freqs, delta),
        (
            breakpoints,
            _band_relative_attenuation(
                grid.sos, grid.factor, grid.fs_hz, fm, breakpoints
            ),
        ),
        *grid.images(0, grid.n_points),
    ]
    omega = np.concatenate([f for f, _ in parts]) / fm
    delta = np.concatenate([d for _, d in parts])
    minimum, maximum = class_limits(bank.fraction, 1, omega)
    low_margin = delta - minimum
    finite = np.isfinite(maximum)
    high_margin = np.where(finite, maximum - delta, np.inf)
    point_margin = np.minimum(low_margin, high_margin)
    j = int(np.argmin(point_margin))
    omega_h = 1.0 / omega[j] if omega[j] < 1.0 else omega[j]
    if high_margin[j] < low_margin[j]:
        bind_side, bind_limit = "ceil", float(maximum[j])
    else:
        bind_side = "floor" if omega_h <= _pass_edge(bank.fraction) else "stop"
        bind_limit = float(minimum[j])
    return FilterClass(
        overall_class=result.requirement_class("relative_attenuation"),
        min_margin1=min(b["margin_class1_db"] for b in bands),
        min_margin2=min(b["margin_class2_db"] for b in bands),
        bind_freq=fm,
        bind_measured_db=float(delta[j]),
        bind_limit_db=bind_limit,
        bind_side=bind_side,
    )


def _pass_edge(fraction: float) -> float:
    """Normalized pass-band edge G**(1/(2b)) for the given bandwidth b."""
    return float((10.0 ** (3.0 / 10.0)) ** (1.0 / (2.0 * fraction)))


def _weighting_deviation(
    curve: Literal["A", "C", "B", "D", "G", "AU", "468", "Z"], fs: int
) -> WeightingDeviation:
    """Weighting deviation vs the normative curve, informational maximum plus
    the binding-frequency compliance margin.

    The weighting filter is evaluated over the whole path a signal travels
    through ``filter()``, which the default mode now designs at the input rate
    as one cascade of second-order sections, against the standard's nominal
    response. For A/C the normative band is the IEC 61672-1 Table 3 class-1
    acceptance limits; for G it is the ISO 7196 Annex A.3 +/-1 dB
    instrumentation tolerance.
    """
    wf = filters.WeightingFilter(fs, curve)
    if curve == "G":
        rows_g = [r for r in ref.ISO7196_TABLE2 if r[0] < fs / 2]
        # Table 2 lists nominal one-third-octave labels; evaluate at the
        # exact base-10 frequencies 10**(n/10) as IEC 61672-1 Annex D does.
        freqs = np.array([10 ** (round(10 * math.log10(r[0])) / 10) for r in rows_g])
        nominal = np.array([r[1] for r in rows_g])
        upper = np.full(nominal.shape, ref.ISO7196_G_TOLERANCE_DB)
        lower = np.full(nominal.shape, -ref.ISO7196_G_TOLERANCE_DB)
    elif curve == "B":
        # ANSI S1.4-1983: Table IV design goals (B column) against the
        # strictest Table V mask (Type 0, laboratory grade).
        rows_b = [
            (t4, t5)
            for t4, t5 in zip(ref.ANSIS14_TABLE4_B, ref.ANSIS14_TABLE5, strict=True)
            if t4[0] < fs / 2
        ]
        freqs = np.array(
            [10 ** (round(10 * math.log10(t4[0])) / 10) for t4, _ in rows_b]
        )
        nominal = np.array([t4[1] for t4, _ in rows_b])
        upper = np.array([t5[1] for _, t5 in rows_b])
        lower = np.array([t5[2] for _, t5 in rows_b])
    elif curve == "AU":
        # IEC 61012:1990: nominal AU = nominal A + nominal U (Table 1), with
        # the subclause 2.2 explicit values above 20 kHz, against the Table 1
        # separate-unit tolerances. The 1 kHz reference row carries zero
        # tolerance and the normalized deviation there is identically zero,
        # so it is skipped to keep the binding-frequency row informative.
        a_nom = {r[0]: r[1] for r in ref.IEC61672_TABLE3}
        rows_u = [r for r in ref.IEC61012_TABLE1 if r[0] < fs / 2 and r[0] != 1000]
        freqs = np.array([10 ** (round(10 * math.log10(r[0])) / 10) for r in rows_u])
        nominal = np.array(
            [ref.IEC61012_AU_HF.get(r[0], a_nom.get(r[0], 0.0) + r[1]) for r in rows_u]
        )
        upper = np.array([r[2] for r in rows_u])
        lower = np.array([r[3] for r in rows_u])
    else:
        col = 1 if curve == "A" else 2
        rows = [r for r in ref.IEC61672_TABLE3 if r[0] < fs / 2]
        # Table 3 NOTE: the design goals are computed at the exact base-10
        # frequencies 1000 * 10^(0.1 (n - 30)) behind the nominal labels
        # (15 848.9 Hz for "16 k"); evaluate the filter there, as the G
        # branch above and IEC 61672-3:2013 subclause 13.3 do.
        freqs = np.array([10 ** (round(10 * math.log10(r[0])) / 10) for r in rows])
        nominal = np.array([r[col] for r in rows])
        upper = np.array([r[3] for r in rows])
        lower = np.array([r[4] for r in rows])

    response = 20.0 * np.log10(np.abs(_runtime_frequency_response(wf, freqs)))
    deviation = response - nominal
    worst_idx = int(np.argmax(np.abs(deviation)))
    headroom = np.minimum(upper - deviation, deviation - lower)
    bind_idx = int(np.argmin(headroom))
    return WeightingDeviation(
        worst_freq=float(freqs[worst_idx]),
        worst_dev=float(deviation[worst_idx]),
        bind_freq=float(freqs[bind_idx]),
        bind_dev=float(deviation[bind_idx]),
        bind_lower=float(lower[bind_idx]),
        bind_upper=float(upper[bind_idx]),
        min_headroom=float(headroom[bind_idx]),
    )


#: The most threads the rows on recordings analyse at once.
_MAX_THREADS = 8


def in_threads[T, R](call: Callable[[T], R], items: Sequence[T]) -> list[R]:
    """``call`` of each item, several at once, in the order of the items.

    For the rows that analyse tens of recordings of several seconds: each
    analysis spends its time in transforms and array arithmetic that release
    the interpreter lock, and one does not depend on another, so the results
    are those of a loop. The warning filters of the caller hold in the
    threads, which share them.

    :param call: A function of one item.
    :param items: The items.
    :return: The results.
    """
    workers = max(1, min(len(items), os.cpu_count() or 1, _MAX_THREADS))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(call, items))
