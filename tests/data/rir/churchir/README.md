# ChurchIR: one omnidirectional response of a church in Cremona

A measured impulse response of a church in Cremona, included in this
repository **for validation** as a regression record. It is test data, not
part of the `phonometry` package, and this repository's MIT licence does
**not** cover it: CC BY 4.0 does, as below. The general rules for committed
oracle data are in `tests/data/README.md`; this collection's place among
the others is in `tests/data/rir/README.md`.

## What this folder contains

| File | Kind | Consumed by |
| :--- | :--- | :--- |
| `SL_MC_OMNI_1.wav` | byte-identical copy of `OMNI/SL_MC_OMNI_1.wav` | `tests/data/rir/snapshots.json`; `tests/room/test_rir_consistency.py`; `tests/room/test_rir_hazards.py` (constant offset) |
| `LICENSE.md` | notice | CC BY 4.0 |

16-bit PCM, 48 kHz, 7 s, in a church whose decay lasts about 4.5 s. Its
tail carries the largest constant offset of the committed records, 0.81 of
its standard deviation. The deposit publishes no room parameter, so the
suite freezes what the library measures on it.

## Source and authorship

Attribution: **"Omnidirectional impulse response SL_MC_OMNI_1 from R.
Giampiccolo, S. Parrinelli and F. Antonacci, 'ChurchIR: A Dataset of
Multichannel Church Impulse Responses for Spatial Audio Applications',
Zenodo, 2025, DOI 10.5281/zenodo.14901751, licensed CC BY 4.0. Changes:
none."**

- Deposit: <https://doi.org/10.5281/zenodo.14901751> (Politecnico di
  Milano; presented at EUSIPCO 2025).
- Licence: CC BY 4.0, <https://creativecommons.org/licenses/by/4.0/>.
- Retrieved 2026-12-17; licence read 2026-12-18.

## Purpose and scope of use

A long record of a long decay with an offset: the suite freezes the room
parameters the library reads from it, checks that T30 stays within 1.5
T20 where both are valid, and holds the centre time of its weak low bands to
that of an independent filter run both ways. **This repository's MIT licence does not cover
this file**; CC BY 4.0 does. Deliberately excluded: the other 89 omni
responses and the spherical-array recordings.

## Getting the full set

- Publisher: Zenodo, <https://zenodo.org/records/14901751>.
- Licence: CC BY 4.0.
- Files: `ChurchIR.zip` (797 MB), of which the one recording is kept.
- Where it goes: `tests/data-local/churchir-cremona/`.
- Download and check: `python -I tests/data/rir/churchir/fetch.py`.
- Rebuild this folder from it, or check it: `python -I
  tests/data/rir/churchir/make_extract.py [--check]`.

| File in `tests/data-local/churchir-cremona/` | SHA-256 |
| :--- | :--- |
| `OMNI/SL_MC_OMNI_1.wav` | `9f6a337b37f6dcef17565ce660dce96787891696a9c309256d73f6314b4a7cb6` |

## Removal policy

If you are an author or rights holder of the deposit and consider that this
redistribution exceeds the intended use, please open an issue or contact the
maintainer (see `CITATION.cff`) and the file will be removed promptly,
together with the checks that read it, its record in `tests/rir_records.py`
(`RECORDS`) and its snapshot in `snapshots.json`, its row in `FORMATS` of
`tests/room/test_rir_hazards.py` (which lists every committed WAV) and its
hazard pin there, and a rerun of `python -I tests/data/rir/rirdata.py
manifest`.
