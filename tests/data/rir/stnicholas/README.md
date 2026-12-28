# St. Nicholas Chapel, Aachen Cathedral: nine measured impulse responses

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
| `S3-Do_R3_WXY.wav`, `S3-Do_R4_WXY.wav` | bit-exact extracts: the first 0.5 s of channels W, X and Y (0, 1 and 2) of `S3-Do_R3.wav` and `S3-Do_R4.wav` | `tests/room/test_rir_stnicholas_oracle.py` (the steered lateral fractions, which IRIS counts from an arrival 18.7 and 14.2 ms after the start the library finds) |
| `S3-Do_R7_WY.wav` | bit-exact extract: channels W and Y (0 and 2) of `S3-Do_R7.wav` | the two oracle tests; `tests/data/rir/snapshots.json` (lateral fractions) and its record in `tests/rir_records.py`; `tests/room/test_rir_hazards.py` (maximum 125.3 ms after the onset) |
| `S3-Do_R7_X.wav` | bit-exact extract: the first 0.5 s of channel X (index 1) of `S3-Do_R7.wav` | `tests/room/test_rir_stnicholas_oracle.py` (the steered lateral fractions) |
| `S3-Do_R8_W.wav` | bit-exact extract: channel W (index 0) of `S3-Do_R8.wav` | the two oracle tests (the onset the balustrade hides); `tests/room/test_rir_hazards.py` |
| `S3-Do_R8_XY.wav` | bit-exact extract: the first 0.5 s of channels X and Y (1 and 2) of `S3-Do_R8.wav` | `tests/room/test_rir_stnicholas_oracle.py` (the steered lateral fractions) |
| `S3-Do_R11_W.wav` | bit-exact extract: channel W (index 0) of `S3-Do_R11.wav` | the two oracle tests (T30 that an earlier version read near twice the published value at 125 Hz and 1 kHz, and that now reads none there); `tests/room/test_rir_hazards.py` |
| `expected.json` | transcribed | the two oracle tests |
| `LICENSE.txt` | byte-identical | the deposit's licence notice |

The recordings are four-channel B-format in FuMa order (W, X, Y, Z), 32-bit
float, 48 kHz. An extract keeps channels of the `data` chunk, byte for
byte, in a minimal `fmt ` + `fact` + `data` RIFF: no sample is decoded or
rescaled. The channels are whole but in the four files only the steered
lateral fractions read, which hold the first 24,000 samples: the fractions
are cut at 80 ms after a start that falls at 55.5 ms at the latest, before
any filter. Only the estimates of the background noise and of the offset read
the end of the record, and the cut moves no third octave by more than 5e-5.
`expected.json` transcribes, for the nine positions, the sheets
"Parameters" (EDT, T20, T30, C50, C80, D50, Ts, LF, LFC, ξ and curvature
per third octave, 100 Hz to 5 kHz) and "Speech" (STI) of the three results
workbooks, each value with its sheet and cell, and the source-receiver
distances of `source_receiver_distances.csv`, each with its line. The
workbook of source 2 names the position `S2-Do_R-6`; the recording and
`expected.json` name it `S2-Do_R6`.

## Source and authorship

Attribution: **"Channels of the S1-Do_R1, S1-Do_R2, S1-Do_R17, S2-Do_R6,
S3-Do_R3, S3-Do_R4, S3-Do_R7, S3-Do_R8 and S3-Do_R11 impulse responses,
and room parameters, from M. Zerwas and S. Kayku, 'Room acoustic
measurement and decay analysis data of the St. Nicholas Chapel, Aachen
Cathedral', Zenodo, 2026, DOI 10.5281/zenodo.20428705 (version 1.2:
10.5281/zenodo.23312556), licensed CC BY 4.0
(https://creativecommons.org/licenses/by/4.0/); see M. Zerwas and S.
Kayku, Acta Acustica, 2026, doi:10.1051/aacus/2026136. Changes: one to
three channels of four extracted bit-exactly and repackaged, some of them
cut to their first 0.5 s; values transcribed from the deposit's result
workbooks."**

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
CC BY 4.0 does. Deliberately excluded: the 37 other positions, the
channels no test reads, and the audio of the speech tests.

## Getting the full set

- Publisher: Zenodo, <https://zenodo.org/records/23312556>, version 1.2.
- Licence: CC BY 4.0.
- Files: `impulse_responses.zip` (271 MB), with the nine recordings above
  and the other 37 positions, which only the local tests read
  (`tests/room/test_rir_stnicholas_oracle.py`, the centre time and the early
  decay time of every position, and the early support of `S1-Do_R20` and
  `S1-Do_R22` at 63 Hz) and which are not committed, and the five files below.
- Where it goes: `tests/data-local/st-nicholas-aachen-rir/`.
- Download and check: `python -I tests/data/rir/stnicholas/fetch.py`.
- Rebuild this folder from it, or check it: `python -I
  tests/data/rir/stnicholas/make_extract.py [--check]`.

| File in `tests/data-local/st-nicholas-aachen-rir/` | SHA-256 |
| :--- | :--- |
| `LICENSE.txt` | `819330daec31cb0ecad71d2d305bd6276e1286af59472daa71f3792318216848` |
| `Nikolauskapelle-Source2_Results_20260205.xlsx` | `315d1a2d98366faa51066d80f4c8b2a335ffc500754d90a6137fe39a9f13272c` |
| `Nikolauskapelle_Source1_BRIR/S1-Do_R1.wav` | `3b235d106febae979de60d2efa74bd830565570efe122f664670d3687635c06a` |
| `Nikolauskapelle_Source1_BRIR/S1-Do_R10.wav` | `e6adbfc747ad6e6324f4f3b51708cdff0ac4e97658d8f5b0f7bb6b445541b9c1` |
| `Nikolauskapelle_Source1_BRIR/S1-Do_R11.wav` | `587fe66eb633d48841da258e951fa29772dd6e8a77526dcbd5fc932af6ff1f4a` |
| `Nikolauskapelle_Source1_BRIR/S1-Do_R12.wav` | `b0df0cf359e3242b5c2c3c7215bb793e175b33391b59172c9c7c28d7c386f0e7` |
| `Nikolauskapelle_Source1_BRIR/S1-Do_R13.wav` | `b84d9a22e50791b03265cb0344d3b8dc1e8ee463bc489e05dbc3e318fbba0811` |
| `Nikolauskapelle_Source1_BRIR/S1-Do_R14.wav` | `d50df9e8159995b8736cec5152e1f303a0369ecb9401df418e92eef2e24df7a6` |
| `Nikolauskapelle_Source1_BRIR/S1-Do_R15.wav` | `51a30e9c628544a2e791f999f24fa738ce85fdc74571e2295465b477891bfe67` |
| `Nikolauskapelle_Source1_BRIR/S1-Do_R16.wav` | `6d7d8c7fa64b1ba0f94ef05c8cf9b0be87bfbbce0ba1fb0b71a7cfa3ba76644d` |
| `Nikolauskapelle_Source1_BRIR/S1-Do_R17.wav` | `0f91332dc07f69edd25fbb94998f75da659261035433979809b43a019016b2a7` |
| `Nikolauskapelle_Source1_BRIR/S1-Do_R18.wav` | `67e167a17f9d47c1ddd0aedf816320c36f9d9608540c7741eb072ae5bb991ff6` |
| `Nikolauskapelle_Source1_BRIR/S1-Do_R19.wav` | `7a0b0fb8dd8cfb14d203260a0b75955049c2893f216599f52db301f11d01811a` |
| `Nikolauskapelle_Source1_BRIR/S1-Do_R2.wav` | `ff281c5e691038747ecd1549a6ccc51b658e3e2253c922e90d3f3d168fe4d17e` |
| `Nikolauskapelle_Source1_BRIR/S1-Do_R20.wav` | `1c3d980558e56a4331ce080b49214e5bab856185cc36568ee7c1ef84ae8f10b4` |
| `Nikolauskapelle_Source1_BRIR/S1-Do_R21.wav` | `ad78e20cf919d4492f1ceb3dc4f099ce65ebfcabd507f3f2ccbf7bf1ee65982e` |
| `Nikolauskapelle_Source1_BRIR/S1-Do_R22.wav` | `8a5ddde3b18c987901df38b1ef609e0fc6334f57cd969df4a3b11c3ee4d2d234` |
| `Nikolauskapelle_Source1_BRIR/S1-Do_R23.wav` | `0bf5871bed261e66a02cf9990c340c84aa5eeb13db6773c188f445b2dd5e1200` |
| `Nikolauskapelle_Source1_BRIR/S1-Do_R3.wav` | `270d9799295db60fbaef495a18d183f049f07b92633413df2fc9c55c684095b5` |
| `Nikolauskapelle_Source1_BRIR/S1-Do_R4.wav` | `fe4849a425129377f2f6c509cdd7cdbd3897b62cab14e1b09467df384800dae5` |
| `Nikolauskapelle_Source1_BRIR/S1-Do_R6.wav` | `75aa257739891ab33aa422f320af42964015bb29861f85e52c2b4fcaf502d7fb` |
| `Nikolauskapelle_Source1_BRIR/S1-Do_R7.wav` | `873e30f87f9cb05a02322902c9fe3e41f59f7b80013b81e32139944a243b0f85` |
| `Nikolauskapelle_Source1_BRIR/S1-Do_R8.wav` | `ee72847e922882fd220fe41138933a810d01e63b3ec54bc2315afa69b25e3095` |
| `Nikolauskapelle_Source1_BRIR/S1-Do_R9.wav` | `70d4d12f8050e1ac8904f8804f0317f6ef8756c217534ffd40b7faba14bce4db` |
| `Nikolauskapelle_Source1_Results_20260205.xlsx` | `7535f3599766b5b1a96ea95e13ccc2ccfe497427a2ad5ffa27ade7e061497af8` |
| `Nikolauskapelle_Source2_BRIR/S2-Do_R1.wav` | `346b0906d08b3d1e129cda25094e18a53976f8071006a634820c21bc3f1bab49` |
| `Nikolauskapelle_Source2_BRIR/S2-Do_R10.wav` | `3d854ba748bbba007f91c611df92acfb8826808cc480a57e98aa7eabd82f352f` |
| `Nikolauskapelle_Source2_BRIR/S2-Do_R11.wav` | `f32c16ce77a48f8f119cf03818fb4e63d4322244fe553aaf2c266477599212f5` |
| `Nikolauskapelle_Source2_BRIR/S2-Do_R12.wav` | `51350345ae2fb60018a145e7ce32cae6d31653888ac96b8be5cfdf222b69729d` |
| `Nikolauskapelle_Source2_BRIR/S2-Do_R2.wav` | `9064f58e58d8c843facd6f2fdc856dfff2b174b478f58c45684701729a4eb500` |
| `Nikolauskapelle_Source2_BRIR/S2-Do_R3.wav` | `8d982b53eefde2d3f0777c5d8bb5ff9d02625bcd63e21e2b2aaaa588cd981418` |
| `Nikolauskapelle_Source2_BRIR/S2-Do_R4.wav` | `205b54afe5c88e1459f13b87de4f93f44ecb6c52aa970b0fb6fd241c0f32218e` |
| `Nikolauskapelle_Source2_BRIR/S2-Do_R5.wav` | `a7bada29bb25ac93002229a3b91d8391e0b581184291b38535826aacd547b6fb` |
| `Nikolauskapelle_Source2_BRIR/S2-Do_R6.wav` | `329d089048d3a67cf3714734ad9ae52123de5a05f419582c6f8c46c18b6da592` |
| `Nikolauskapelle_Source2_BRIR/S2-Do_R7.wav` | `81c749021f2e361627185eb5d8b362e4f480cc1181e7b8a3f76d806c934282b5` |
| `Nikolauskapelle_Source2_BRIR/S2-Do_R8.wav` | `9fdcf8028d5c95b21077ff3a26f54931783bc3646002db8059378f98faad4c3a` |
| `Nikolauskapelle_Source2_BRIR/S2-Do_R9.wav` | `64aaef04c10d7a080b603d2d96ae4668b676cd48ece7a71350ce0477423c2bc0` |
| `Nikolauskapelle_Source3_BRIR/S3-Do_R1.wav` | `4e0057a11eb54b5d3b3f8599837e1d7b1a404c7ab7b0e5bc4ae693b55f554e12` |
| `Nikolauskapelle_Source3_BRIR/S3-Do_R10.wav` | `a83799dac61e1808b76e194d8dfeb2cbc83bda0a3d589e4788327dcfdb43786d` |
| `Nikolauskapelle_Source3_BRIR/S3-Do_R11.wav` | `be252173e3560f55d7d57e74d0f5c18ab65abed238153236470891d5809e16e5` |
| `Nikolauskapelle_Source3_BRIR/S3-Do_R12.wav` | `6017d68c2f453bcf4e820dfde672b7ba626fbc7acf17f8134656f6cce72e1cdc` |
| `Nikolauskapelle_Source3_BRIR/S3-Do_R2.wav` | `d60a1716dd0202db2eef24ace06bb89ad7cfeb8fa5772bb2c63b9d19090fb66c` |
| `Nikolauskapelle_Source3_BRIR/S3-Do_R3.wav` | `58ddbc705c27c51a7e2fe6c97e39616523dfee34431e84d1e5d96d44669ef91d` |
| `Nikolauskapelle_Source3_BRIR/S3-Do_R4.wav` | `6b4fccaa724eaccaa7a01cbaaa19a559592d3afa6bbab2864fe89d889a6c11e2` |
| `Nikolauskapelle_Source3_BRIR/S3-Do_R5.wav` | `63b159301c3b125ecf809a422183308d0a5739b570adb0a0035963e797a31648` |
| `Nikolauskapelle_Source3_BRIR/S3-Do_R6.wav` | `821a3e9260c06e03563d03bfda6b36c2b10cedd3e5869554e37d7fd07e242a15` |
| `Nikolauskapelle_Source3_BRIR/S3-Do_R7.wav` | `43929c24f6f61fe7bbcc24c6415415e5c092a544ef0661568ae41f3619a56962` |
| `Nikolauskapelle_Source3_BRIR/S3-Do_R8.wav` | `1d2aff057d2c455d1d9ea476f6abe03d8d6558f64b41157d0b074ee39af63598` |
| `Nikolauskapelle_Source3_BRIR/S3-Do_R9.wav` | `9eca6eac25bc791f498977be34bfc836c76c71fccbf8e288c1ae3c1fb2a97eb9` |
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
