# Detmold Konzerthaus: one stage position, three microphones

Measured impulse responses of the Konzerthaus of the Detmold University of
Music, included in this repository **for validation** as regression records
and consistency checks. They are test data, not part of the `phonometry`
package, and this repository's MIT licence does **not** cover them: CC BY
4.0 does, as below. The general rules for committed oracle data are in
`tests/data/README.md`; this collection's place among the others is in
`tests/data/rir/README.md`.

## What this folder contains

| File | Kind | Consumed by |
| :--- | :--- | :--- |
| `S2R10_omni.wav` | byte-identical (renamed) copy of `SetC_DenseKH_LSOrchestra/Data/Omni/S2R10.wav` | `tests/data/rir/snapshots.json` (sound strength, lateral fractions); `tests/room/test_rir_consistency.py` |
| `S2R10_fig8.wav` | byte-identical (renamed) copy of `.../Data/Fig8/S2R10.wav` | the same |
| `S2R10_dummyhead.wav` | byte-identical (renamed) copy of `.../Data/DummyHead/S2R10.wav` | `tests/data/rir/snapshots.json` (IACC); `tests/room/test_rir_consistency.py` |

Set C of the deposit sampled the stage densely with three receivers at
each position: an omnidirectional microphone, a true figure-of-eight
(Schoeps CCM 8) and a Neumann KU 100 dummy head. Position S2R10 is kept
with all three: 32-bit float, 48 kHz, 1.5 s, with the longest initial time
gap of the set (13 ms). The deposit publishes no room parameter for Set C.

## Source and authorship

Attribution: **"Impulse responses of position S2R10, Set C, from S. V.
Amengual Garí, B. Sahin, D. Eddy and M. Kob, 'Open Database of Spatial Room
Impulse Responses at Detmold University of Music', Zenodo, 2020, DOI
10.5281/zenodo.4116247, licensed CC BY 4.0. Change: files renamed; bytes
unmodified."**

- Deposit: <https://doi.org/10.5281/zenodo.4116247> (version 0.2; concept
  DOI 10.5281/zenodo.4007387).
- Described in S. V. Amengual Garí, B. Sahin, D. Eddy and M. Kob, AES 149th
  Convention, 2020.
- Licence: CC BY 4.0, <https://creativecommons.org/licenses/by/4.0/>
  (`LICENSE.md`).
- Retrieved 2026-12-17; licence read 2026-12-18.

## Purpose and scope of use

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
- Files: `DetmoldSRIR_v01.zip` (986 MB), of which the three recordings above
  are kept.
- Where it goes: `tests/data-local/detmold-srir/`.
- Download and check: `python -I tests/data/rir/detmold/fetch.py`.
- Rebuild this folder from it, or check it: `python -I
  tests/data/rir/detmold/make_extract.py [--check]`.

| File in `tests/data-local/detmold-srir/` | SHA-256 |
| :--- | :--- |
| `SetC_DenseKH_LSOrchestra/Data/DummyHead/S2R10.wav` | `544f873e15c42e883422a6616500c0d219845f3353be621fba1e7680eb4fae33` |
| `SetC_DenseKH_LSOrchestra/Data/Fig8/S2R10.wav` | `78038d74b78056c7e37345746f95f74409cca11ba639169d7b39d3881b08e06b` |
| `SetC_DenseKH_LSOrchestra/Data/Omni/S2R10.wav` | `65a8ca2d0c60f7d366caaa6634caa183ef3a3375176b3ba7a9f12895b588bf2f` |

## Removal policy

If you are an author or rights holder of the deposit and consider that this
redistribution exceeds the intended use, please open an issue or contact the
maintainer (see `CITATION.cff`) and the files will be removed promptly,
together with their snapshots and consistency checks. Nothing else in the
suite reads them.
