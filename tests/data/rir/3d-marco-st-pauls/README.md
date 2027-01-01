# 3D-MARCo, St Paul's Hall: kept locally (CC BY-NC 3.0)

Impulse responses of St Paul's Hall, University of Huddersfield, from the
3D Microphone Array Recording Comparison. **None of them is committed**;
the tests that read them skip without them, and in CI they skip by design.
The general rules for oracle data are in `tests/data/README.md`.

## What this folder contains

| File | Kind | Consumed by |
| :--- | :--- | :--- |
| `fetch.py` | script | downloads and checks the responses below for `tests/room/test_rir_local_consistency.py`, `tests/room/test_rir_two_slopes.py` and `tests/room/test_cut_ears.py` |

## Source and authorship

- Deposit: H. Lee and D. Johnson (Applied Psychoacoustics Lab, University
  of Huddersfield), "3D Microphone Array Recording Comparison (3D-MARCo)",
  version 1.0.1, Zenodo, 2019, <https://doi.org/10.5281/zenodo.3477602>;
  © 2019 Hyunkook Lee and Dale Johnson.
- Reference: H. Lee and D. Johnson, "An Open-Access Database of 3D
  Microphone Array Recordings", AES 147th Convention, e-Brief, 2019.
- Licence: CC BY-NC 3.0
  (<https://creativecommons.org/licenses/by-nc/3.0/>); the authors' README
  restates it: research and education, no commercial purpose.
- Retrieved 2026-12-17; licence read 2026-12-18.

## Purpose and scope of use

No per-response value is published; the suite checks the library's
consistency on a concert hall. **None of the responses is committed**: the
noncommercial condition would travel with each file into every clone of
this MIT repository. **This repository's MIT licence does not cover the
data of the deposit.**

## Getting the full set

- Publisher: Zenodo, <https://zenodo.org/records/3477602>, version 1.0.1,
  no registration.
- Licence: CC BY-NC 3.0.
- Files: `03 3D-MARCo Impulse Responses.zip` (741 MB), of which the front
  centre omnidirectional microphone of the 2L-Cube array is kept for the
  sources at 0 and +90 degrees, its front right one for the source at -30
  degrees, the two rear left ones of the Decca Cuboid, one of them 2 m high,
  for the source at +15 degrees, and the two ears of the dummy head for the
  source at -15 degrees.
- Where it goes: `tests/data-local/3d-marco-st-pauls/`.
- Download and check: `python -I tests/data/rir/3d-marco-st-pauls/fetch.py`
  (`--verify` checks a copy already there).

| File in `tests/data-local/3d-marco-st-pauls/` | SHA-256 |
| :--- | :--- |
| `3D-MARCo Impulse Responses/01_Speaker_+90deg_3m/+90deg_021_2LCube_3_FC.wav` | `c11f20dda434db12e1f3a2c9c4d1c478a42256aebbe7f56a5592facc255b12c0` |
| `3D-MARCo Impulse Responses/07_Speaker_0deg_3m/0deg_021_2LCube_3_FC.wav` | `7bd5efc137a43997a986ed2c9d4f610601c9de359bdf1b199388962d93d09786` |
| `3D-MARCo Impulse Responses/06_Speaker_+15deg_4m/+15deg_031_DeccaCuboid_4_RL.wav` | `0cef47489c8f6cca5026c7e15b50b90ba34ba14dfcee88e4ef56919d4f356150` |
| `3D-MARCo Impulse Responses/06_Speaker_+15deg_4m/+15deg_035_DeccaCuboid_8_RLh_2m.wav` | `5254b1845fc00078956ade9c15545e3fede759b06418d747ad9b053ddd229e70` |
| `3D-MARCo Impulse Responses/09_Speaker_-30deg_3m/-30deg_020_2LCube_2_FR.wav` | `458e175a4bbdc5d7bbb3f5713298301f868a9a19b735929a1d8221e8c14ab3b4` |
| `3D-MARCo Impulse Responses/08_Speaker_-15deg_4m/-15deg_057_KU100_1_L.wav` | `11783a84b5b6f8d48efec341a0cd857fc4dc7d69a895bd45348c457e93973b9c` |
| `3D-MARCo Impulse Responses/08_Speaker_-15deg_4m/-15deg_058_KU100_2_R.wav` | `c24295f9b836ef2051a0d74d3b865c0be993d4b3d99863303909501dbaef3f70` |

## Removal policy

Nothing of the deposit is committed. Should its rights holders object to
the fetch script, please open an issue or contact the maintainer (see
`CITATION.cff`) and it will be removed with the tests that use it.
