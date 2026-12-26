# Detmold Konzerthaus: a stage position with its reverberation times, and one with three microphones

Measured impulse responses of the Konzerthaus of the Detmold University of
Music, and the room parameters its authors computed from one of them,
included in this repository **for validation**: the suite computes T20,
T30, C80 and Ts through the library and compares them with the authors'
values, and keeps
the other recordings as regression records and consistency checks. They
are test data, not part of the `phonometry` package, and this repository's
MIT licence does **not** cover them: CC BY 4.0 does, as below. The general
rules for committed oracle data are in `tests/data/README.md`; this
collection's place among the others is in `tests/data/rir/README.md`.

## What this folder contains

| File | Kind | Consumed by |
| :--- | :--- | :--- |
| `KH_C1S1R1_RevC1.wav` | byte-identical (renamed) copy of `SetA_SingleSources/Data/KonzertHaus/OpenArray/C1S1R1_RevC1.wav` | `tests/room/test_rir_detmold_oracle.py`; `tests/room/test_rir_hazards.py` (format) |
| `S2R10_omni.wav` | byte-identical (renamed) copy of `SetC_DenseKH_LSOrchestra/Data/Omni/S2R10.wav` | `tests/data/rir/snapshots.json` (room parameters, sound strength, lateral fractions); `tests/room/test_rir_consistency.py`; `tests/room/test_rir_hazards.py` (format) |
| `S2R10_fig8.wav` | byte-identical (renamed) copy of `.../Data/Fig8/S2R10.wav` | `tests/data/rir/snapshots.json` (lateral fractions); `tests/room/test_rir_consistency.py`; `tests/room/test_rir_hazards.py` (format) |
| `S2R10_dummyhead.wav` | byte-identical (renamed) copy of `.../Data/DummyHead/S2R10.wav` | `tests/data/rir/snapshots.json` (IACC); `tests/room/test_rir_consistency.py`; `tests/room/test_rir_hazards.py` (format) |
| `expected.json` | transcribed | `tests/room/test_rir_detmold_oracle.py` |
| `LICENSE.md` | notice | CC BY 4.0 |

`KH_C1S1R1_RevC1.wav` is Set A of the Konzerthaus with no artificial
reverberation: receiver R1 on the stage, 62 cm behind the source, the six
capsules of the open array (32-bit float, 48 kHz, 5.46 s), whose last
second carries the harmonic images of the sweep. The deposit's
`SetA_SingleSources/Documentation/StageParameters.xlsx` publishes, in the
sheet named for the original condition (no artificial reverberation) at
receiver R1, `KHoriginalR1`, one value per third octave, which this suite
takes to be this response's (the deposit does not name the file; its
measurement software is "Matlab + ITA Toolbox", `KH_Measurement_Info.txt`);
`expected.json` transcribes its columns EDT, T20, T30, C80 and TS, each
value with its cell.

Set C of the deposit sampled the stage densely with three receivers at
each position: an omnidirectional microphone, a true figure-of-eight
(Schoeps CCM 8) and a Neumann KU 100 dummy head. Position S2R10 is kept
with all three: 32-bit float, 48 kHz, 1.5 s, with the longest initial time
gap of the set (13 ms). The deposit publishes no room parameter for Set C.

## Source and authorship

Attribution: **"Impulse responses of position C1S1R1_RevC1, Set A, and of
position S2R10, Set C, and room parameters of position KHoriginalR1,
from S. V. Amengual Garí, B. Sahin, D. Eddy and M. Kob, 'Open Database of
Spatial Room Impulse Responses at Detmold University of Music', Zenodo,
2020, DOI 10.5281/zenodo.4116247, licensed CC BY 4.0
(https://creativecommons.org/licenses/by/4.0/). Changes: files renamed,
bytes unmodified; values transcribed from StageParameters.xlsx."**

- Deposit: <https://doi.org/10.5281/zenodo.4116247> (version 0.2; concept
  DOI 10.5281/zenodo.4007387).
- Described in S. V. Amengual Garí, B. Sahin, D. Eddy and M. Kob, AES 149th
  Convention, 2020.
- Licence: CC BY 4.0, <https://creativecommons.org/licenses/by/4.0/>
  (`LICENSE.md`).
- Retrieved 2026-12-17; licence read 2026-12-18.

## Purpose and scope of use

The authors published room parameters of the stage position from the six
capsules, in the sheet this suite takes to be this response's (above).
The suite computes T20 and T30 of
each capsule with `phonometry.room`, over the first 4 s, and holds their
mean to one just-noticeable difference per third octave (5 % by ISO
3382-2:2008, 4.3.4), the cells beyond it named in the test; the deposit
does not say how its value combines the capsules, and the mean and the
window are the suite's choices, stated in the test. The sheet is that of a
chain that filters with no phase and drops what the filter puts before
t = 0: the suite rebuilds that chain, reads the five columns of the sheet
with it, and holds the library's C80 and Ts to the same chain with that
energy kept. The EDT of the sheet is not asked of the library: filtered
first and cut afterwards, it lies up to 18 just-noticeable differences from
the same chain cut first. On the whole record the sweep's images cost the
library bands, and the test pins which.

The three microphones at one point are what the lateral energy fractions
(omni with figure-of-eight) and the interaural cross-correlation (dummy
head) need from one room. With no published value, the suite freezes what
the library measures on them and checks properties that hold whatever the
room: IACC unchanged when the ears are swapped, the late IACC below the
early one from 500 Hz, the fractions within [0, 1]. **This repository's MIT
licence does not cover these files**; CC BY 4.0 does. Deliberately
excluded: every other position, and the PDFs under the deposit's
`Documentation/Publications/`, which are third-party papers under their own
copyright.

## Getting the full set

- Publisher: Zenodo, <https://zenodo.org/records/4116247>, version 0.2.
- Licence: CC BY 4.0.
- Files: `DetmoldSRIR_v01.zip` (986 MB), of which the four recordings above,
  `StageParameters.xlsx` and fourteen more recordings are kept, thirteen of Set A:
  receiver R1 of the Konzerthaus with the artificial reverberation of
  condition 7 from source positions C1 and C2, receivers R1 to R3 and R6 of
  the Sommertheater, receivers R1 and R3 of the Brahmssaal and its receiver R1
  from source positions C2 to C6; and source 6 of the wave field synthesis
  of Set B at receiver R1. Only the local tests read them
  (`tests/room/test_rir_detmold_oracle.py`,
  `tests/room/test_rir_decay_to_t1.py`, `tests/room/test_rir_two_slopes.py`), and they are not committed.
- Where it goes: `tests/data-local/detmold-srir/`.
- Download and check: `python -I tests/data/rir/detmold/fetch.py`.
- Rebuild this folder from it, or check it: `python -I
  tests/data/rir/detmold/make_extract.py [--check]`.

| File in `tests/data-local/detmold-srir/` | SHA-256 |
| :--- | :--- |
| `SetA_SingleSources/Data/Brahmssaal/OpenArray/C1S1R1.wav` | `c0a441add80588024de32d586a729310840f38f4cb03c1d11dbaf9ba1fde7b42` |
| `SetA_SingleSources/Data/Brahmssaal/OpenArray/C1S1R3.wav` | `9f2c2b175f10f82903da1e341b12913a7976b111856157b1bbff90cb951bddb2` |
| `SetA_SingleSources/Data/Brahmssaal/OpenArray/StandOnStage/C2S1R1.wav` | `ab8053d0ee1e27a071aeab839d797514f5421f734f0a787b7b2a4288e025025b` |
| `SetA_SingleSources/Data/Brahmssaal/OpenArray/StandOnStage/C3S1R1.wav` | `4715a48d622033c48571e273221ec77396d931d94da6f9b47748fc84d60a2500` |
| `SetA_SingleSources/Data/Brahmssaal/OpenArray/StandOnStage/C4S1R1.wav` | `29e2376223403d1e0c28f748ca136f17150d986be45340e6d1e403656c5c1543` |
| `SetA_SingleSources/Data/Brahmssaal/OpenArray/StandOnStage/C5S1R1.wav` | `6e2606a73000a1634aa4f3fe874e1c6c33f88fb8061da6fa42aa9f9634daf1ab` |
| `SetA_SingleSources/Data/Brahmssaal/OpenArray/StandOnStage/C6S1R1.wav` | `37901e00142231ed6d31ae006c77d64c4b6fda3d0efc6f634c4faa64983d1347` |
| `SetA_SingleSources/Data/KonzertHaus/OpenArray/ArtificialReverb/C1S1R1_RevC7.wav` | `504e3e7846d10b08fb1da8f4e3eb4dc017144399790889db8f7ceccfcd97c519` |
| `SetA_SingleSources/Data/KonzertHaus/OpenArray/C1S1R1_RevC1.wav` | `bc873041b688806124a6236da7b992482ee0fb383c8c50f46e2c129b11723e10` |
| `SetA_SingleSources/Data/KonzertHaus/OpenArray/StandOnStage/C2S1R1_RevC7.wav` | `b9abf1f7919e3052be6030bbf320f83989402a60f33d4f97f12da11c343c4e08` |
| `SetA_SingleSources/Data/SommerTheater/OpenArray/C1S1R1.wav` | `aab16d5577d8c7bf4b5eab8f0cfa0a764658543ae70f2fd290830a6c79908304` |
| `SetA_SingleSources/Data/SommerTheater/OpenArray/C1S1R2.wav` | `813e5c9641476bed393075138f28ef44555ee20dacc09a642ad015e575762f2f` |
| `SetA_SingleSources/Data/SommerTheater/OpenArray/C1S1R3.wav` | `d26cdd184f697525e0609e64f4ed281a14b0cb78907decccd598e9fb8683385a` |
| `SetA_SingleSources/Data/SommerTheater/OpenArray/C1S1R6.wav` | `7d0e43d27f1c03570931983eba5a1c7d8a58938958a9f15047808aa3488aac23` |
| `SetA_SingleSources/Documentation/StageParameters.xlsx` | `b1404d50f77b67171ebb137800ba0c89c916b9691543e877019f2f8137956282` |
| `SetB_LSandWFSOrchestra/Data/OpenArray/wfs_R1/S6.wav` | `05801dfb0b88021528302f9c6c21786fb44e4ed83baf67d4f6bd0492d06f2c8a` |
| `SetC_DenseKH_LSOrchestra/Data/DummyHead/S2R10.wav` | `544f873e15c42e883422a6616500c0d219845f3353be621fba1e7680eb4fae33` |
| `SetC_DenseKH_LSOrchestra/Data/Fig8/S2R10.wav` | `78038d74b78056c7e37345746f95f74409cca11ba639169d7b39d3881b08e06b` |
| `SetC_DenseKH_LSOrchestra/Data/Omni/S2R10.wav` | `65a8ca2d0c60f7d366caaa6634caa183ef3a3375176b3ba7a9f12895b588bf2f` |

## Removal policy

If you are an author or rights holder of the deposit and consider that this
redistribution exceeds the intended use, please open an issue or contact the
maintainer (see `CITATION.cff`) and the files will be removed promptly,
together with the oracle module and the checks that read them, their records
in `tests/rir_records.py` (`RECORDS`) and their snapshots in
`snapshots.json`, their rows in `FORMATS` of
`tests/room/test_rir_hazards.py` (which lists every committed WAV) and a
rerun of `python -I tests/data/rir/rirdata.py manifest`.
