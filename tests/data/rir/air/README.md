# AIR database: one stairway position, measured with two signals

Measured impulse responses of the Aachen Impulse Response database,
included in this repository **for validation**: the same room and position
measured twice, which the suite holds to each other. They are test data,
not part of the `phonometry` package; the MIT License of the database,
below, covers them, with its own copyright holder.

## What this folder contains

| File | Kind | Consumed by |
| :--- | :--- | :--- |
| `air_stairway_1_1_1_90_mls.wav` | byte-identical copy of `AIR_1_4/wav/` | `tests/data/rir/snapshots.json`; `tests/room/test_rir_consistency.py` |
| `air_stairway_1_1_1_90_logsweep.wav` | the same | the same |
| `LICENSE` | byte-identical copy of `AIR_1_4/license.txt` | the MIT notice the licence asks to keep |

24-bit PCM, 48 kHz: the stairway of the institute, one position, measured
with a maximum length sequence (65,535 samples) and with an exponential
sweep.

## Source and authorship

Attribution: **"Stairway impulse responses from the Aachen Impulse Response
(AIR) database, release 1.4, Copyright (c) 2011 RWTH Aachen University,
Institute of Communication Systems and Data Processing (IND), MIT License.
Changes: none."**

- Publisher: <https://www.iks.rwth-aachen.de/forschung/tools-downloads/databases/aachen-impulse-response-database/>.
- Described in M. Jeub, M. Schäfer and P. Vary, "A Binaural Room Impulse
  Response Database for the Evaluation of Dereverberation Algorithms",
  Proc. DSP 2009, and M. Jeub et al., ICA 2010.
- Licence: MIT (`LICENSE`, the database's own text).
- Retrieved 2026-12-17; licence read 2026-12-18.

## Purpose and scope of use

Two measurement methods of one room must give the same room parameters
within a just-noticeable difference; the suite checks that, cell by cell,
and freezes both records. The MIT License permits redistribution with its
notice, which `LICENSE` is. **This repository's MIT licence does not cover
these files**: the database's own MIT License does, with RWTH Aachen
University as the copyright holder. Deliberately excluded: the binaural and the
other rooms' responses.

## Getting the full set

- Publisher: RWTH Aachen University, IKS (formerly IND), the page above.
- Licence: MIT.
- Files: `air_database_release_1_4.zip`, of which the licence is kept, and
  the `AIR_1_4/AIR_wav_files.zip` inside it, of which the two recordings
  are kept.
- Where it goes: `tests/data-local/air-aachen/`.
- Download and check: `python -I tests/data/rir/air/fetch.py`.
- Rebuild this folder from it, or check it: `python -I
  tests/data/rir/air/make_extract.py [--check]`.

| File in `tests/data-local/air-aachen/` | SHA-256 |
| :--- | :--- |
| `AIR_1_4/license.txt` | `576e14bfd0215f50085d9980f8586f2cd3e69b0db43cbf1cb12aa49807406347` |
| `AIR_1_4/wav/air_stairway_1_1_1_90_logsweep.wav` | `d6e684b9fee94e86abf6df8b278c12ee6238bdf0707399b979993843939e37a6` |
| `AIR_1_4/wav/air_stairway_1_1_1_90_mls.wav` | `f6ee137c3d3c24b278d401d6bfa513587bf996c3bbf53444a63d5a273199261d` |

## Removal policy

If you are a rights holder of the database and consider that this
redistribution exceeds the intended use, please open an issue or contact the
maintainer (see `CITATION.cff`) and the files will be removed promptly,
together with the checks that read them, their records in
`tests/rir_records.py` (`RECORDS`) and their snapshots in `snapshots.json`,
their rows in `FORMATS` of `tests/room/test_rir_hazards.py` (which lists
every committed WAV) and a rerun of `python -I tests/data/rir/rirdata.py
manifest`.
