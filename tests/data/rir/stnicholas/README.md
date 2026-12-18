# St. Nicholas Chapel, Aachen Cathedral: seven measured impulse responses

Measured impulse responses of the St. Nicholas Chapel of Aachen Cathedral
and the room parameters their authors computed from them, included in this
repository **for validation**: the suite computes those parameters through
the library and holds them to the authors' values. They are test data, not
part of the `phonometry` package, and this repository's MIT licence does
**not** cover them: CC BY 4.0 does, as below. The general rules for
committed oracle data are in `tests/data/README.md`; this collection's place
among the others is in `tests/data/rir/README.md`.

## What this folder contains

| File | Kind | Consumed by |
| :--- | :--- | :--- |
| `S1-Do_R1_Y.wav` | bit-exact extract: channel Y (index 2) of `S1-Do_R1.wav` | `tests/room/test_rir_stnicholas_oracle.py` (lateral fractions, with the W channel of `tests/data/audio/nikolauskapelle/`) |
| `S1-Do_R2_W.wav` | bit-exact extract: channel W (index 0) of `S1-Do_R2.wav` | `tests/room/test_rir_stnicholas_oracle.py` (T30 withheld from 200 to 500 Hz), `tests/speech/test_sti_stnicholas_rir_oracle.py` |
| `S1-Do_R17_W.wav` | bit-exact extract: channel W (index 0) of `S1-Do_R17.wav` | the two tests above |
| `S2-Do_R6_W.wav` | bit-exact extract: channel W (index 0) of `S2-Do_R6.wav` | the two tests above (the second source and its workbook) |
| `S3-Do_R7_WY.wav` | bit-exact extract: channels W and Y (0 and 2) of `S3-Do_R7.wav` | the two tests above; `tests/data/rir/snapshots.json` (lateral fractions) and its record in `tests/rir_records.py`; `tests/room/test_rir_hazards.py` (maximum 125.3 ms after the onset) |
| `S3-Do_R8_W.wav` | bit-exact extract: channel W (index 0) of `S3-Do_R8.wav` | the two tests above (the onset the balustrade hides); `tests/room/test_rir_hazards.py` |
| `S3-Do_R11_W.wav` | bit-exact extract: channel W (index 0) of `S3-Do_R11.wav` | the two tests above (T30 marked valid near twice the published value); `tests/room/test_rir_hazards.py` |
| `expected.json` | transcribed | the two tests above |
| `LICENSE.txt` | byte-identical | the deposit's licence notice |

The recordings are four-channel B-format in FuMa order (W, X, Y, Z), 32-bit
float, 48 kHz. An extract keeps whole channels of the `data` chunk, byte for
byte, in a minimal `fmt ` + `fact` + `data` RIFF: no sample is decoded or
rescaled. `expected.json` transcribes, for the seven positions, the sheets
"Parameters" (EDT, T20, T30, C50, C80, D50, Ts, LF, LFC, ξ and curvature
per third octave, 100 Hz to 5 kHz) and "Speech" (STI) of the three results
workbooks, each value with its sheet and cell, and the source-receiver
distances of `source_receiver_distances.csv`, each with its line. The
workbook of source 2 names the position `S2-Do_R-6`; the recording and
`expected.json` name it `S2-Do_R6`.

## Source and authorship

Attribution: **"Channels of the S1-Do_R1, S1-Do_R2, S1-Do_R17, S2-Do_R6,
S3-Do_R7, S3-Do_R8 and S3-Do_R11 impulse responses, and room parameters,
from M. Zerwas and S. Kayku, 'Room acoustic measurement and decay analysis
data of the St. Nicholas Chapel, Aachen Cathedral', Zenodo, 2026, DOI
10.5281/zenodo.20428705 (version 1.2: 10.5281/zenodo.23312556), licensed
CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/); see M. Zerwas
and S. Kayku, Acta Acustica, 2026, doi:10.1051/aacus/2026136. Changes: one
or two channels of four extracted bit-exactly and repackaged; values
transcribed from the deposit's result workbooks."**

- Copyright: © 2026 Martin Zerwas and Selin Kayku (`LICENSE.txt`).
- Deposit: <https://doi.org/10.5281/zenodo.23312556> (version 1.2; concept
  DOI 10.5281/zenodo.20428704; the impulse response archive is the same,
  byte for byte, as in version 1.0, 10.5281/zenodo.20428705).
- Article: M. Zerwas and S. Kayku, Acta Acustica, 2026,
  doi:10.1051/aacus/2026136.
- Licence: CC BY 4.0, <https://creativecommons.org/licenses/by/4.0/>.
- Retrieved 2026-12-17; licence read 2026-12-18.

## Purpose and scope of use

The authors published, for every position, the room parameters of ISO 3382
computed with IRIS from these recordings. The suite computes the same
parameters with `phonometry.room` and holds each to one just-noticeable
difference (ISO 3382-1:2009 Table A.1 for EDT, C80, D50, Ts, JLF and JLFC;
C50 borrows the 1 dB of C80; T20 and T30 by ISO 3382-2:2008, 4.3.4: 5 % in
one-third-octave bands, 2.5 % in octave bands and for a single number that
stands for an octave), the cells beyond it named in the test with their
reasons. CC BY 4.0 permits redistribution and adaptation with credit, a
link to the licence and a statement of the changes, which the attribution
above gives. **This repository's MIT licence does not cover these files**;
CC BY 4.0 does. Deliberately excluded: the 39 other positions, the
channels no test reads, and the audio of the speech tests.

## Getting the full set

- Publisher: Zenodo, <https://zenodo.org/records/23312556>, version 1.2.
- Licence: CC BY 4.0.
- Files: `impulse_responses.zip` (271 MB), of which the seven recordings
  above are kept, and the five files below.
- Where it goes: `tests/data-local/st-nicholas-aachen-rir/`.
- Download and check: `python -I tests/data/rir/stnicholas/fetch.py`.
- Rebuild this folder from it, or check it: `python -I
  tests/data/rir/stnicholas/make_extract.py [--check]`.

| File in `tests/data-local/st-nicholas-aachen-rir/` | SHA-256 |
| :--- | :--- |
| `LICENSE.txt` | `819330daec31cb0ecad71d2d305bd6276e1286af59472daa71f3792318216848` |
| `Nikolauskapelle-Source2_Results_20260205.xlsx` | `315d1a2d98366faa51066d80f4c8b2a335ffc500754d90a6137fe39a9f13272c` |
| `Nikolauskapelle_Source1_BRIR/S1-Do_R1.wav` | `3b235d106febae979de60d2efa74bd830565570efe122f664670d3687635c06a` |
| `Nikolauskapelle_Source1_BRIR/S1-Do_R17.wav` | `0f91332dc07f69edd25fbb94998f75da659261035433979809b43a019016b2a7` |
| `Nikolauskapelle_Source1_BRIR/S1-Do_R2.wav` | `ff281c5e691038747ecd1549a6ccc51b658e3e2253c922e90d3f3d168fe4d17e` |
| `Nikolauskapelle_Source1_Results_20260205.xlsx` | `7535f3599766b5b1a96ea95e13ccc2ccfe497427a2ad5ffa27ade7e061497af8` |
| `Nikolauskapelle_Source2_BRIR/S2-Do_R6.wav` | `329d089048d3a67cf3714734ad9ae52123de5a05f419582c6f8c46c18b6da592` |
| `Nikolauskapelle_Source3_BRIR/S3-Do_R11.wav` | `be252173e3560f55d7d57e74d0f5c18ab65abed238153236470891d5809e16e5` |
| `Nikolauskapelle_Source3_BRIR/S3-Do_R7.wav` | `43929c24f6f61fe7bbcc24c6415415e5c092a544ef0661568ae41f3619a56962` |
| `Nikolauskapelle_Source3_BRIR/S3-Do_R8.wav` | `1d2aff057d2c455d1d9ea476f6abe03d8d6558f64b41157d0b074ee39af63598` |
| `Nikolauskapelle_Source3_Results_20260205.xlsx` | `e8faf3f4ccacdf9481cde7f177bddd36158d894ad5fb4b71ab39ca95b8a278c9` |
| `source_receiver_distances.csv` | `e02e79d143bff9ccba5ce72ef528e1f3ae1f6a2f87c1729edefe86a17d627649` |

## Removal policy

If you are an author or rights holder of the deposit and consider that this
redistribution exceeds the intended use, please open an issue or contact the
maintainer (see `CITATION.cff`) and the files will be removed promptly,
together with everything the table above lists for them: the two oracle
modules, the record in `tests/rir_records.py` (`RECORDS`) and its snapshot
in `snapshots.json`, the hazard pins, their rows in `FORMATS` of
`tests/room/test_rir_hazards.py` (which lists every committed WAV) and a
rerun of `python -I tests/data/rir/rirdata.py manifest`.
