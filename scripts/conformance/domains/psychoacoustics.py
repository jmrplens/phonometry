#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Domain 3 - Psychoacoustics.

Loudness, sharpness and the equal-loudness contours: ISO 532-1 (Zwicker),
ISO 532-2 (Moore-Glasberg), ISO 532-3 (Moore-Glasberg-Schlittenlacher), the
Sottek Hearing Model of ECMA-418-2, DIN 45692 sharpness and the ISO 226
contours.

The expected values are the fixtures the standards themselves ship. ISO 532-1
Annex B publishes both the expected loudness of its test signals and the
signals, so these checks read the committed Annex B tables and WAV files
rather than a number typed out of the text.
"""

from __future__ import annotations

import dataclasses
import json
import math
from typing import Literal, cast

import numpy as np
import reference_data as ref

import phonometry as ph
from phonometry.psychoacoustics.loudness import moore_glasberg_time as _mgt
from phonometry.psychoacoustics.quality.sharpness import _reference_sound

from ..registry import _DATA, Basis, Outcome, exact, numeric, record, register
from .levels import _FS


def _iso532_stationary_expected() -> tuple[float, float, float]:
    data = json.loads(
        (_DATA / "iso532_1" / "iso532_1_annexB_expected.json").read_text()
    )
    entry = data["Test signal 1.txt"]
    return entry["N"], entry["Nmin"], entry["Nmax"]


def _iso532_levels() -> np.ndarray:
    path = _DATA / "iso532_1" / "iso532_1_test_signal_1_levels.txt"
    levels = [
        float(line.split(":")[1])
        for line in path.read_text().splitlines()
        if ":" in line and not line.strip().startswith("#")
    ]
    return np.array(levels)


@register(
    "Psychoacoustics",
    "Moore, Psychology of Hearing 6e, p. 77 (Glasberg & Moore 1990)",
    "ERB_N number of 1000 Hz = 15.59 Cam",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_cam_of_1_khz() -> Outcome:
    cam = float(np.asarray(ph.psychoacoustics.cam_from_frequency(1000.0))[()])
    return numeric(15.59, cam, 0.005, unit="Cam", places=4)


@register(
    "Psychoacoustics",
    "Moore, Psychology of Hearing 6e, p. 76 (Glasberg & Moore 1990)",
    "ERB_N at 1 kHz vs the printed 24.7(4.37F + 1), Hz",
    basis=Basis.PROPAGATED,
    terms=2,
)
def _chk_erb_bandwidth_1_khz() -> Outcome:
    published = 24.7 * (4.37 * 1.0 + 1.0)
    erb = float(np.asarray(ph.psychoacoustics.erb_bandwidth(1000.0))[()])
    # Half a unit of each printed constant carried through 24.7 (4.37 F + 1)
    # at F = 1 kHz: 0.05 x 5.37 + 24.7 x 0.005 = 0.392 Hz.
    return numeric(published, erb, 0.05 * 5.37 + 24.7 * 0.005, unit="Hz", places=4)


@register(
    "Psychoacoustics",
    "ISO 532-1:2017 Annex B.2",
    "Zwicker loudness N, stationary test signal 1",
    basis=Basis.CLAUSE,
)
def _chk_iso532_stationary() -> Outcome:
    expected_n, nmin, nmax = _iso532_stationary_expected()
    res = ph.psychoacoustics.loudness_zwicker_from_spectrum(
        _iso532_levels(), field="free"
    )
    computed = float(res.loudness)
    out = numeric(expected_n, computed, 0.001, unit="sone", rel=True, places=4)
    within_band = nmin <= computed <= nmax
    return dataclasses.replace(out, passed=out.passed and within_band)


def _iso532_b5_signal(
    num: int,
) -> tuple[np.ndarray, int, float, Literal["free", "diffuse"]]:
    """Load a recorded ISO 532-1 Annex B.5 technical signal and its expected values.

    Returns the pressure signal, its sample rate, the expected maximum loudness
    Nmax (sone) and the sound field the ISO results workbook was computed in.
    The 16-bit WAV is scaled per Annex B.1 (full scale = 100 dB SPL, so one
    full-scale unit is 2*sqrt(2) Pa peak).
    """
    import wave

    data = json.loads(
        (_DATA / "iso532_1" / "iso532_1_annexB_expected.json").read_text()
    )
    entry = data[f"Test signal {num}"]
    matches = sorted(
        (_DATA / "iso532_1" / "Annex B.5").glob(f"Test signal {num} *.wav")
    )
    if not matches:
        msg = (
            f"No ISO 532-1 Annex B.5 WAV found for Test signal {num} "
            "(see tests/data/iso532_1/README.md)."
        )
        raise FileNotFoundError(msg)
    # WAV/RIFF is little-endian, so the dtype is fixed to '<i2'; a multi-channel
    # file keeps only channel 0.
    with wave.open(str(matches[0])) as handle:
        fs = handle.getframerate()
        n_channels = handle.getnchannels()
        raw = np.frombuffer(handle.readframes(handle.getnframes()), dtype="<i2")
    if n_channels > 1:
        raw = raw.reshape(-1, n_channels)[:, 0]
    signal = raw.astype(np.float64) / 32768.0 * (2.0 * math.sqrt(2.0))
    field = str(entry["field"])
    if field not in ("free", "diffuse"):
        msg = f"unexpected sound field {field!r} in the workbook"
        raise ValueError(msg)
    return (
        signal,
        int(fs),
        float(entry["Nmax"]),
        cast("Literal['free', 'diffuse']", field),
    )


@register(
    "Psychoacoustics",
    "ISO 532-1:2017 Annex B.5",
    "Time-varying loudness Nmax, technical signal 14 (aircraft, free field)",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_iso532_b5_free() -> Outcome:
    signal, fs, nmax, field = _iso532_b5_signal(14)
    res = ph.psychoacoustics.loudness_zwicker(signal, fs, field=field)
    # Half a unit of the fourth decimal the published value carries.
    return numeric(nmax, float(res.loudness), 5e-5, unit="sone", places=6)


@register(
    "Psychoacoustics",
    "ISO 532-1:2017 Annex B.5",
    "Time-varying loudness Nmax, technical signal 15 (vehicle interior, diffuse field)",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_iso532_b5_diffuse() -> Outcome:
    signal, fs, nmax, field = _iso532_b5_signal(15)
    res = ph.psychoacoustics.loudness_zwicker(signal, fs, field=field)
    # Half a unit of the fourth decimal the published value carries.
    return numeric(nmax, float(res.loudness), 5e-5, unit="sone", places=6)


@register(
    "Psychoacoustics",
    "DIN 45692:2009-08 Clause 6",
    "Sharpness of the standard 1 kHz reference signal",
    basis=Basis.CLOSED_FORM,
)
def _chk_sharpness_reference() -> Outcome:
    # Definitional: the clause 5.2 constant k is derived so this very signal
    # reads 1.00 acum. The independent Table A.2 oracle is checked below.
    computed = float(ph.psychoacoustics.sharpness_din(_reference_sound(), _FS))
    return exact(1.0, computed, unit="acum", places=6)


@register(
    "Psychoacoustics",
    "DIN 45692:2009-08 Table A.2",
    "Sharpness of critical-band noise at 2.5 kHz (2320-2700 Hz, 4 sone)",
    basis=Basis.CLAUSE,
)
def _chk_sharpness_table_a2() -> Outcome:
    # Independent (non-definitional) oracle: the hearing-test Sollwert for
    # the 2.5 kHz critical-band noise is 1.78 acum at the clause 6 loudness
    # of 4 sone; permitted deviation 5 % or 0.05 acum.
    from scipy import signal as sp_signal

    def narrowband(level: float) -> np.ndarray:
        rng = np.random.default_rng(7)
        white = rng.standard_normal(_FS * 2)
        sos = sp_signal.butter(8, [2320.0, 2700.0], btype="band", fs=_FS, output="sos")
        nb = sp_signal.sosfilt(sos, white)
        return np.asarray(nb / np.sqrt(np.mean(nb**2)) * 2e-5 * 10 ** (level / 20))

    lo, hi = 30.0, 90.0
    for _ in range(13):  # set the clause 6 loudness of 4 sone
        mid = (lo + hi) / 2
        n = ph.psychoacoustics.loudness_zwicker(
            narrowband(mid), _FS, stationary=True
        ).loudness
        lo, hi = (mid, hi) if n < 4.0 else (lo, mid)
    computed = float(ph.psychoacoustics.sharpness_din(narrowband((lo + hi) / 2), _FS))
    return numeric(1.78, computed, 0.05, unit="acum", rel=True, places=3)


@register(
    "Psychoacoustics",
    "ISO 226:2023 Table B.1",
    "Equal-loudness contour, 60 phon @ 100 Hz",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_iso226_contour() -> Outcome:
    # Anchored off 1 kHz (where SPL == phon is a trivial identity) at a
    # tabulated point that exercises the Table 1 contour formula.
    phon, freq, spl_ref = ref.ISO226_2023_TABLE_B1_ANCHOR
    contour = ph.psychoacoustics.equal_loudness_contour(phon)
    freqs, spl = contour.frequencies, contour.levels
    computed = float(spl[np.asarray(freqs) == freq][0])
    return numeric(spl_ref, computed, 0.05, unit="dB SPL", places=3)


# --- Block-A psychoacoustics: calibrated tones (pressure in pascals) --------
def _spl_tone(freq: float, level: float, seconds: float) -> np.ndarray:
    """Pure tone whose RMS is ``level`` dB re 20 uPa (pressure in Pa)."""
    t = np.arange(int(_FS * seconds)) / _FS
    amp = math.sqrt(2.0) * 2e-5 * 10.0 ** (level / 20.0)
    return np.asarray(amp * np.sin(2.0 * np.pi * freq * t))


def _am_tone(
    fc: float, fmod: float, depth: float, level: float, seconds: float
) -> np.ndarray:
    """Amplitude-modulated tone at an OVERALL RMS level (pressure in Pa).

    ECMA-418-2 Clause 7 states the calibration level as the sound pressure
    level of the signal, i.e. the overall RMS level of the modulated waveform.
    """
    t = np.arange(int(_FS * seconds)) / _FS
    x = (1.0 + depth * np.cos(2.0 * np.pi * fmod * t)) * np.sin(2.0 * np.pi * fc * t)
    return np.asarray(x * (2e-5 * 10.0 ** (level / 20.0)) / np.sqrt(np.mean(x**2)))


@register(
    "Psychoacoustics",
    "ECMA-418-2:2025 Clause 5.1.8",
    "HMS loudness of a 1 kHz / 40 dB tone (c_N=0.0211964)",
    basis=Basis.CLAUSE,
    clause="ECMA-418-2:2025 5.1.8 footnote 9",
)
def _chk_ecma_loudness() -> Outcome:
    # Footnote 9 lets an implementation adjust c_N by 0.25 % to reach the
    # 1 sone_HMS of the calibration tone; with the tabulated c_N the result
    # must therefore lie within 0.25 % of it (0.25 % of c_N moves this
    # tone's loudness by 0.27 %, so 0.25 % of N is the stricter reading).
    computed = float(
        ph.psychoacoustics.loudness_ecma(_spl_tone(1000.0, 40.0, 0.6), _FS).loudness
    )
    return numeric(
        ref.ECMA418_2_LOUDNESS_1KHZ_40DB_SONE,
        computed,
        0.0025,
        unit="sone_HMS",
        places=4,
    )


@register(
    "Psychoacoustics",
    "ECMA-418-2:2025 Clause 6.2.8",
    "HMS tonality of a 1 kHz / 40 dB tone (c_T=2.8758615)",
    basis=Basis.CLAUSE,
)
def _chk_ecma_tonality() -> Outcome:
    computed = float(
        ph.psychoacoustics.tonality_ecma(_spl_tone(1000.0, 40.0, 0.7), _FS).tonality
    )
    return numeric(
        ref.ECMA418_2_TONALITY_1KHZ_40DB_TU,
        computed,
        # The clause lets c_T be adjusted by 0.25 %, which moves the result
        # by as much.
        0.0025,
        unit="tu_HMS",
        rel=True,
        places=4,
    )


@register(
    "Psychoacoustics",
    "ECMA-418-2:2025 Clause 7",
    "HMS roughness of a 1 kHz / 70 Hz / m=1 / overall 60 dB tone (c_R=0.0180685)",
    basis=Basis.CLAUSE,
)
def _chk_ecma_roughness() -> Outcome:
    # Clause 7 calibration: the reference signal at an overall sound pressure
    # level of 60 dB SPL is 1 asper (computed: 0.9999 with the tabulated c_R),
    # and the clause lets c_R be adjusted by 0.25 %, which moves it as much.
    sig = _am_tone(1000.0, 70.0, 1.0, 60.0, 2.0)
    computed = float(ph.psychoacoustics.roughness_ecma(sig, _FS).roughness)
    return numeric(
        ref.ECMA418_2_ROUGHNESS_1KHZ_70HZ_60DB_ASPER,
        computed,
        0.0025,
        unit="asper",
        rel=True,
        places=4,
    )


@register(
    "Psychoacoustics",
    "ISO 532-2:2017 Clause 3.17 / Annex B.1",
    "Moore-Glasberg loudness of a 1 kHz / 40 dB tone (C=0.0617)",
    basis=Basis.PROPAGATED,
    terms=1,
)
def _chk_mg_loudness() -> Outcome:
    computed = float(
        ph.psychoacoustics.loudness_moore_glasberg_from_spectrum(
            [(1000.0, 40.0)]
        ).loudness
    )
    # The loudness is proportional to C, printed to three figures as 0.0617:
    # half a unit of its last digit carries into the sone it calibrates.
    return numeric(
        ref.ISO532_2_ANCHOR_1KHZ_40DB_SONE,
        computed,
        0.00005 / 0.0617,
        unit="sone",
        rel=True,
        places=5,
    )


@register(
    "Psychoacoustics",
    "ISO 532-2:2017 Clause 8.1 / Annex C",
    "Moore-Glasberg loudness of 1 kHz in one ear and 3 kHz in the other, 60 dB each",
    basis=Basis.PROPAGATED,
    terms=1,
)
def _chk_mg_two_ears() -> Outcome:
    # No example of the standard has a different sound at each ear; the
    # expected value is what the program published with it computes. The
    # program carries the binaural C as 0.06169745 where the standard prints
    # 0.0617: half a unit of that print, 0.00005 of 0.0617, is 8.1e-4 of the
    # loudness.
    _, left, right, field, (expected, _, _) = ref.ISO532_2_PROGRAM_TWO_EARS[-1]
    computed = float(
        ph.psychoacoustics.loudness_moore_glasberg_from_spectrum(
            left, components_right=right, field=cast("Literal['free']", field)
        ).loudness
    )
    return numeric(expected, computed, 8.1e-4, rel=True, unit="sone", places=6)


def _annex_c_tone(
    freqs: tuple[float, ...], level: float, seconds: float = 5.0
) -> np.ndarray:
    """Sound pressure in Pa of tones of ISO 532-3:2023 Annex C, at 32 kHz.

    One tone at each frequency of ``freqs``, in Hz, each at ``level`` in dB re
    20 µPa, lasting ``seconds``, in s.  The annex gives every signal as 5 s
    with raised-cosine rise and fall times of 100 ms each, as clause 7.10 says
    Table 5 was computed.
    """
    fs = 32000.0
    t = np.arange(round(seconds * fs)) / fs
    ends = np.clip(np.minimum(t, seconds - t) / 0.1, 0.0, 1.0)
    envelope = 0.5 - 0.5 * np.cos(np.pi * ends)
    amplitude = math.sqrt(2.0) * 2e-5 * 10.0 ** (level / 20.0)
    tones = sum(np.sin(2.0 * np.pi * f * t) for f in freqs)
    return np.asarray(envelope * amplitude * tones)


def _ear_filter_gain(frequency: float, field: str) -> float:
    """Gain in dB at ``frequency``, in Hz, of the outer and middle ear at 32 kHz.

    The filter of ISO 532-3:2023, 7.2.1, with the magnitude of Table 1 for
    ``field``.
    """
    fs = 32000.0
    response = _mgt._ear_filter(fs, field)
    turns = np.exp(-2j * np.pi * frequency * np.arange(response.size) / fs)
    return float(20.0 * np.log10(abs(turns @ response)))


@register(
    "Psychoacoustics",
    "ISO 532-3:2023 Annex C.1",
    "Moore-Glasberg-Schlittenlacher peak LTL, steady 1 kHz / 40 dB",
    basis=Basis.CLOSED_FORM,
    bound="the model's filter bank and time averaging, which approach the 1 sone of its anchor",
)
def _chk_mg_time_loudness() -> Outcome:
    computed = float(
        ph.psychoacoustics.loudness_moore_glasberg_time(
            _annex_c_tone((1000.0,), 40.0), 32000.0
        ).n_max
    )
    return numeric(
        ref.ISO532_3_ANCHOR_1KHZ_40DB_SONE, computed, 1e-4, unit="sone", places=4
    )


@register(
    "Psychoacoustics",
    "ISO 532-3:2023 Annex C.1.4",
    "Moore-Glasberg-Schlittenlacher peak loudness level, steady 100 Hz / 50 dB",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_mg_time_low_tone() -> Outcome:
    result = ph.psychoacoustics.loudness_moore_glasberg_time(
        _annex_c_tone((100.0,), 50.0), 32000.0
    )
    # Half a unit of the tenth Annex C prints.
    return numeric(
        ref.ISO532_3_C1_4_100HZ_50DB_PHON,
        float(result.loudness_level_max),
        0.05,
        unit="phon",
        places=2,
    )


@register(
    "Psychoacoustics",
    "ISO 532-3:2023 Annex C.1, Example 2",
    "Moore-Glasberg-Schlittenlacher peak loudness level, steady 3 kHz / 60 dB",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_mg_time_3_khz_tone() -> Outcome:
    result = ph.psychoacoustics.loudness_moore_glasberg_time(
        _annex_c_tone((3000.0,), 60.0), 32000.0
    )
    return numeric(
        ref.ISO532_3_C1_EXAMPLE_2_3KHZ_60DB_PHON,
        float(result.loudness_level_max),
        0.05,
        unit="phon",
        places=2,
    )


def _chk_mg_time_complex(index: int) -> Outcome:
    # Annex C.3 prints the three levels to a tenth of a phon and no tolerance.
    # The program published with the standard computes them, and run on the
    # same signal it gives the value the print rounds: the row compares with
    # it, held to half a unit of the tenth of a phon its Annex C script prints
    # a level to, as the two-ear row of clause 7.8 is.
    freqs, level, _ = ref.ISO532_3_C3_COMPLEXES_PHON[index]
    _, phon = ref.ISO532_3_PROGRAM_C3_COMPLEXES[index]
    result = ph.psychoacoustics.loudness_moore_glasberg_time(
        _annex_c_tone(freqs, level), 32000.0
    )
    return numeric(phon, float(result.loudness_level_max), 0.05, unit="phon", places=3)


@register(
    "Psychoacoustics",
    "ISO 532-3:2023 Annex C.3, Example 1",
    "Moore-Glasberg-Schlittenlacher peak loudness level, 1.5, 1.6 and 1.7 kHz at 60 dB",
    basis=Basis.REFERENCE_IMPLEMENTATION,
    clause="the program published with ISO 532-3:2023, run in GNU Octave",
)
def _chk_mg_time_complex_1() -> Outcome:
    return _chk_mg_time_complex(0)


@register(
    "Psychoacoustics",
    "ISO 532-3:2023 Annex C.3, Example 2",
    "Moore-Glasberg-Schlittenlacher peak loudness level, 1, 1.6 and 2.4 kHz at 60 dB",
    basis=Basis.REFERENCE_IMPLEMENTATION,
    clause="the program published with ISO 532-3:2023, run in GNU Octave",
)
def _chk_mg_time_complex_2() -> Outcome:
    return _chk_mg_time_complex(1)


@register(
    "Psychoacoustics",
    "ISO 532-3:2023 Annex C.3, Example 3",
    "Moore-Glasberg-Schlittenlacher peak loudness level, 100 Hz to 1 kHz every 100 Hz at 30 dB",
    basis=Basis.REFERENCE_IMPLEMENTATION,
    clause="the program published with ISO 532-3:2023, run in GNU Octave",
)
def _chk_mg_time_complex_3() -> Outcome:
    return _chk_mg_time_complex(2)


@register(
    "Psychoacoustics",
    "ISO 532-3:2023 Clause 7.10",
    "Moore-Glasberg-Schlittenlacher loudness level of a 1 kHz tone at 60 dB",
    basis=Basis.CLOSED_FORM,
    bound="the model's filter bank and time averaging, which approach the definition of loudness level",
)
def _chk_mg_time_loudness_level_definition() -> Outcome:
    # The level of a 1 kHz tone, binaural in a free field, is its loudness
    # level: the definition Table 5 samples. The tone is the 5 s of Table 5.
    # The definition is exact, so the model is held to a numerical tolerance.
    result = ph.psychoacoustics.loudness_moore_glasberg_time(
        _annex_c_tone((1000.0,), 60.0), 32000.0
    )
    return numeric(
        ref.ISO532_3_CLAUSE_7_10_1KHZ_60DB_PHON,
        float(result.loudness_level_max),
        0.005,
        unit="phon",
        places=3,
    )


@register(
    "Psychoacoustics",
    "ISO 532-3:2023 Clause 7.2 / ISO 532-2:2017 Clause 7.2.6",
    "Outer and middle ear between two rows of Table 1, 7 099.30 Hz, free field",
    basis=Basis.PROPAGATED,
    terms=2,
)
def _chk_mg_time_ear_filter_between_rows() -> Outcome:
    # ISO 532-3 gives no rule between the rows of Table 1; clause 7.2.1 sends
    # to ISO 532-2:2017, 7.3, whose clause 7.2.6 reads the table linearly in dB
    # over linear frequency: -3.8 dB at 6 300 Hz and -10.4 dB at 8 000 Hz, read
    # at 7 099.30 Hz, which the reference data rounds to -6.903 dB.
    # The two printed rows are each good to half a unit of their tenth of a
    # decibel, and their weights sum to 1, so the reading is good to 0.05 dB.
    between = -3.8 + (-10.4 + 3.8) * (7099.30 - 6300.0) / (8000.0 - 6300.0)
    return numeric(
        between,
        _ear_filter_gain(7099.30, "free"),
        0.05,
        unit="dB",
        places=3,
    )


@register(
    "Psychoacoustics",
    "ISO 532-3:2023 Table 1",
    "Outer and middle ear at the row of 25 Hz, free field",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_mg_time_ear_filter_25_hz() -> Outcome:
    return numeric(
        ref.ISO532_3_TABLE_1_25HZ_DB,
        _ear_filter_gain(25.0, "free"),
        0.05,
        unit="dB",
        places=3,
        printed="-32.0",
    )


@register(
    "Psychoacoustics",
    "ISO 532-3:2023 Clause 7.8 / Annex A",
    "Peak LTL of 0.3 s of 1 kHz in one ear and 3 kHz in the other, 60 dB each",
    basis=Basis.REFERENCE_IMPLEMENTATION,
    clause="the program published with ISO 532-3:2023, run in GNU Octave",
)
def _chk_mg_time_two_ears() -> Outcome:
    # No example of the standard has a different sound at each ear: the
    # expected value is computed by the program published with it. The
    # tolerance is half a unit of the tenth of a phon the program prints a
    # level to, carried into sone by 10 phon a doubling: N (2^0.005 - 1).
    fs = 32000.0
    left, right, field, (expected, _, _) = ref.ISO532_3_PROGRAM_TWO_EARS[3]
    k = np.arange(1, 9601)
    ears = [
        math.sqrt(2.0)
        * 2e-5
        * 10.0 ** (level / 20.0)
        * np.sin(2.0 * np.pi * frequency * k / fs)
        for frequency, level in (left, right)
    ]
    computed = float(
        ph.psychoacoustics.loudness_moore_glasberg_time(
            np.stack(ears), fs, field=cast("Literal['free']", field)
        ).n_max
    )
    return numeric(
        expected, computed, expected * (2.0**0.005 - 1.0), unit="sone", places=6
    )


#: Numerical tolerance of the fluctuation strength row, vacil_HMS. The row
#: compares with the PySQA-web port of ecma418-torch run as the text reads, on
#: the same signal: the two front ends agree on the envelope power of every
#: band to about 2e-6 of it, and the single values differ by 6.5e-7. 1e-5
#: keeps fifteen times that and sits far inside the 0.2 % an epsilon of
#: 1e-12 in place of the printed machine epsilon moves the value, and the
#: 0.42 % by which the text misses its calibration.
_ECMA_FLUCTUATION_TOLERANCE = 1e-5


@register(
    "Psychoacoustics",
    "ECMA-418-2:2025 Clause 9",
    "HMS fluctuation strength of the calibration signal, 1 kHz / 4 Hz / m=1 / "
    "overall 60 dB, 12 s, with the tabulated c_F=0.003840572, vs the PySQA-web "
    "port of ecma418-torch",
    basis=Basis.REFERENCE_IMPLEMENTATION,
    clause=(
        "PySQA-web port of ecma418-torch, Formulae (127) and (144) corrected, "
        "(152), (158) and 9.1.8 as printed"
    ),
)
def _chk_ecma_fluctuation_strength() -> Outcome:
    """The Clause 9 calibration signal in its steady state.

    The signal is 12 s long because the single value is the 90th percentile
    of F(l50) after the smoothing of Formula (168), whose time constant is
    0.75 s: on 5 s that percentile still sits on the rise and reads 0.9931,
    on 8 s 0.99572, and from 12 s on the steady 0.99579, which 20 s moves by
    1.5e-6. Clause 9.1.11 says c_F brings this signal to 1 vacil_HMS, and the
    text as printed with the tabulated c_F gives 0.99579, 0.42 % low, beyond
    the 0.25 % footnote 47 lets an implementation adjust c_F by: the errata
    registry records the miss. No limit round 1 vacil_HMS is a figure of the
    standard, so the row holds the library to what another implementation of
    the same text gives on the same signal: the PySQA-web port of
    ecma418-torch, with Formulae (127) and (144) as the errata registry
    corrects them, Formulae (152), (158) and clause 9.1.8 as printed, and
    three of its defaults set to follow the text (newton_cap,
    require_fundamental=False and eps=MACHINE_EPS).
    """
    sig = _am_tone(1000.0, 4.0, 1.0, 60.0, 12.0)
    computed = float(
        ph.psychoacoustics.fluctuation_strength_ecma(sig, _FS).fluctuation_strength
    )
    return numeric(
        ref.ECMA418_2_FLUCTUATION_CALIBRATION_INDEPENDENT_VACIL,
        computed,
        _ECMA_FLUCTUATION_TOLERANCE,
        unit="vacil_HMS",
        places=7,
    )


def _one_silent_channel(metric: str, sig: np.ndarray) -> Outcome:
    """The value of a sound in one channel over its value in both."""
    analyze = getattr(ph.psychoacoustics, f"{metric}_ecma")
    diotic = getattr(analyze(sig, _FS), metric)
    one_ear = getattr(analyze(np.stack([sig, np.zeros_like(sig)]), _FS), metric)
    # The clause prints the value itself: "√0,5 lower than that of the diotic
    # presentation", for a channel that is negligible.
    return exact(math.sqrt(0.5), one_ear / diotic, places=6)


@register(
    "Psychoacoustics",
    "ECMA-418-2:2025 Clause 8.1.5 (Formula 118)",
    "Binaural loudness with one silent channel, over the diotic value",
    basis=Basis.CLOSED_FORM,
)
def _chk_ecma_binaural_loudness() -> Outcome:
    return _one_silent_channel("loudness", _spl_tone(1000.0, 60.0, 0.6))


@register(
    "Psychoacoustics",
    "ECMA-418-2:2025 Clause 7.1.11 (Formula 112)",
    "Binaural roughness with one silent channel, over the diotic value",
    basis=Basis.CLOSED_FORM,
)
def _chk_ecma_binaural_roughness() -> Outcome:
    return _one_silent_channel("roughness", _am_tone(1000.0, 70.0, 1.0, 60.0, 1.0))


@register(
    "Psychoacoustics",
    "ECMA-418-2:2025 Clause 9.1.15 (Formula 170)",
    "Binaural fluctuation strength with one silent channel, over the diotic value",
    basis=Basis.CLOSED_FORM,
)
def _chk_ecma_binaural_fluctuation_strength() -> Outcome:
    return _one_silent_channel(
        "fluctuation_strength", _am_tone(1000.0, 4.0, 1.0, 60.0, 1.5)
    )


# ---------------------------------------------------------------------------
# ECMA-418-2:2025 decision criteria. Oracle: the number each clause prints,
# read on the page (Clause 5.1.9 on PDF page 23, folio 13; 6.3 on page 34,
# folio 24; 7.2 on page 46, folio 36; 9.2 on page 61, folio 51). No function
# applies them: a caller compares a result with the published constant, so
# the comparison is exact, the float published has to be the float the
# printed decimal is.
# ---------------------------------------------------------------------------
def _ecma_criterion(name: str, expected: float, held: float, unit: str) -> Outcome:
    """One printed ECMA-418-2 criterion against the constant published for it."""
    return record(
        {name: expected},
        {name: held},
        unit=unit,
        label=f"{expected:g} {unit}",
        computed_label=f"{held:g} {unit} (psychoacoustics.{name})",
    )


@register(
    "Psychoacoustics",
    "ECMA-418-2:2025 Clause 5.1.9",
    "Audibility criterion on the total basis loudness (0.01 sone_HMS)",
    basis=Basis.RECORD,
)
def _chk_ecma_audibility_criterion() -> Outcome:
    return _ecma_criterion(
        "AUDIBILITY_THRESHOLD_SONE_HMS",
        ref.ECMA418_2_AUDIBILITY_THRESHOLD_SONE,
        ph.psychoacoustics.AUDIBILITY_THRESHOLD_SONE_HMS,
        "sone_HMS",
    )


@register(
    "Psychoacoustics",
    "ECMA-418-2:2025 Clause 6.3",
    "Prominent tonality criterion (0.4 tu_HMS)",
    basis=Basis.RECORD,
)
def _chk_ecma_prominent_tonality() -> Outcome:
    return _ecma_criterion(
        "PROMINENT_TONALITY_TU_HMS",
        ref.ECMA418_2_PROMINENT_TONALITY_TU,
        ph.psychoacoustics.PROMINENT_TONALITY_TU_HMS,
        "tu_HMS",
    )


@register(
    "Psychoacoustics",
    "ECMA-418-2:2025 Clause 7.2",
    "Prominent roughness criterion (0.2 asper)",
    basis=Basis.RECORD,
)
def _chk_ecma_prominent_roughness() -> Outcome:
    return _ecma_criterion(
        "PROMINENT_ROUGHNESS_ASPER",
        ref.ECMA418_2_PROMINENT_ROUGHNESS_ASPER,
        ph.psychoacoustics.PROMINENT_ROUGHNESS_ASPER,
        "asper",
    )


@register(
    "Psychoacoustics",
    "ECMA-418-2:2025 Clause 9.2",
    "Prominent fluctuation strength criterion (0.2 vacil_HMS)",
    basis=Basis.RECORD,
)
def _chk_ecma_prominent_fluctuation_strength() -> Outcome:
    return _ecma_criterion(
        "PROMINENT_FLUCTUATION_STRENGTH_VACIL_HMS",
        ref.ECMA418_2_PROMINENT_FLUCTUATION_VACIL,
        ph.psychoacoustics.PROMINENT_FLUCTUATION_STRENGTH_VACIL_HMS,
        "vacil_HMS",
    )
