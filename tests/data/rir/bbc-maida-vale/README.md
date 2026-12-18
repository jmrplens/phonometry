# BBC Maida Vale studios: kept locally while the licence is in doubt

Impulse responses of studio MV5 of the BBC Maida Vale studios, measured to
ISO 3382 (dodecahedron to the reference omnidirectional microphone). **None
of them is committed**; the tests that read them skip without them, and in
CI they skip by design. The general rules for oracle data are in
`tests/data/README.md`.

## What this folder contains

| File | Kind | Consumed by |
| :--- | :--- | :--- |
| `fetch.py` | script | downloads and checks the responses below for `tests/room/test_rir_local_consistency.py` |

## Source and authorship

- Deposit: G. Kearney, H. Daffern, P. Cairns, A. Hunt, B. Lee, J. Cooper,
  P. Tsagkarakis, T. Rudzki and D. Johnston, "BBC Maida Vale Impulse
  Response Dataset", version 2.01, Zenodo, 2023,
  <https://doi.org/10.5281/zenodo.10020866>.
- Described in G. Kearney et al., "Measuring the Acoustical Properties of
  the BBC Maida Vale Recording Studios for Virtual Reality", Acoustics
  4(3), 783-799, 2022.
- Licence: the Zenodo record states CC BY 3.0
  (<https://creativecommons.org/licenses/by/3.0/>); a noncommercial
  condition stated for the same material elsewhere has not been resolved.
- Retrieved 2026-12-17; licence read 2026-12-18.

## Purpose and scope of use

The authors publish no per-response room parameter; the suite checks the
library's consistency on these real studios. **None of the responses is
committed** while the licence is in doubt. **This repository's MIT licence
does not cover the data of the deposit.**

## Getting the full set

- Publisher: Zenodo, <https://zenodo.org/records/10020866>, version 2.01,
  no registration.
- Licence: CC BY 3.0 on the record (in doubt, above).
- Files: `MV5.zip` (543 MB), of which four responses of setup AS3 are kept.
- Where it goes: `tests/data-local/bbc-maida-vale/`.
- Download and check: `python -I tests/data/rir/bbc-maida-vale/fetch.py`
  (`--verify` checks a copy already there).

| File in `tests/data-local/bbc-maida-vale/` | SHA-256 |
| :--- | :--- |
| `MV5/AS3/AS3/Reference Lav/MV5_AS3_Ref_Lav_R_PA-04_S_PA-06.wav` | `334266d59f1508db791001670b888c9e2a3b280944c5f3b2a433cd93f2732c48` |
| `MV5/AS3/AS3/Reference Lav/MV5_AS3_Ref_Lav_R_PA-05_S_PA-06.wav` | `d55e40a03d52d305a230194b3256dc0c987ad1fe48977f1b0d7ef3edbfb472f9` |
| `MV5/AS3/AS3/Reference Lav/MV5_AS3_Ref_Lav_R_PA-3A_S_PA-06.wav` | `4a72309d81d06959898411927ab22932ae68c97762996b96c151a08aa9a8f0e3` |
| `MV5/AS3/AS3/Reference Lav/MV5_AS3_Ref_Lav_R_PA-7B_S_PA-06.wav` | `9e9528f1ec83a4ec1252499872e0ad3b128bf8f6ef579e18bf0595eb2078ebf0` |

## Removal policy

Nothing of the deposit is committed. Should its rights holders object to
the fetch script, please open an issue or contact the maintainer (see
`CITATION.cff`) and it will be removed with the tests that use it.
