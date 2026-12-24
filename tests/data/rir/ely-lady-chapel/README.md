# Ely Cathedral, the Lady Chapel: kept locally (CC BY-NC-SA 4.0)

Measured B-format impulse responses of the Lady Chapel of Ely Cathedral.
**None of them is committed**; the tests that read them skip without them,
and in CI they skip by design. The general rules for oracle data are in
`tests/data/README.md`.

## What this folder contains

| File | Kind | Consumed by |
| :--- | :--- | :--- |
| `fetch.py` | script | downloads and checks the responses below for `tests/room/test_rir_local_consistency.py` and `tests/room/test_rir_two_slopes.py` (channel W) |

## Source and authorship

- Deposit: L. Alvarez-Morales, M. Lopez, A. Alvarez-Corbacho and P.
  Bustamante, "The Acoustics of Ely Cathedral's Lady Chapel: a study of its
  changes throughout history", version 1.0, Zenodo, 2021,
  <https://doi.org/10.5281/zenodo.5150020>.
- Licence: the deposit's `LICENCE.txt`, its `METADATA.txt` and the record's
  description say CC BY-NC-SA 4.0
  (<https://creativecommons.org/licenses/by-nc-sa/4.0/>); the record's
  metadata field says CC BY 4.0. The licensor's own documents are followed.
- Retrieved 2026-12-17; licence read 2026-12-18.

## Purpose and scope of use

No per-response value is used; the suite checks the library's consistency
on a reverberant chapel, one of whose responses has a start the library
cannot tell from its background, and that the noise of two of them, which
steps down 2.5 s after the direct sound, is not read as a slower part of
their decay. **None of the responses is committed**:
the noncommercial and share-alike conditions would travel with each file
into every clone of this MIT repository. **This repository's MIT licence
does not cover the data of the deposit.**

## Getting the full set

- Publisher: Zenodo, <https://zenodo.org/records/5150020>, version 1.0, no
  registration.
- Licence: CC BY-NC-SA 4.0 (above).
- Files: `CA-PUB-EC-LC-DataSet-v1.0.zip` (125 MB), of which three measured
  responses are kept.
- Where it goes: `tests/data-local/ely-lady-chapel/`.
- Download and check: `python -I tests/data/rir/ely-lady-chapel/fetch.py`
  (`--verify` checks a copy already there).

| File in `tests/data-local/ely-lady-chapel/` | SHA-256 |
| :--- | :--- |
| `CA-PUB-EC-LC-DataSet-v1.0/CA-MRIR-EC-LC/MRIR_EC_S0_DO_Sw_R01_Bformat.wav` | `fe79ef05e1e3b20ce88b1c0eb66a5384a0e1e450351ca0b34bad6fe5f76a58d8` |
| `CA-PUB-EC-LC-DataSet-v1.0/CA-MRIR-EC-LC/MRIR_EC_S0_DO_Sw_R02_Bformat.wav` | `fd6d16021608cd05a0890310c9667e44cc0bf3138419cd77aa932f520432ef9e` |
| `CA-PUB-EC-LC-DataSet-v1.0/CA-MRIR-EC-LC/MRIR_EC_S0_DO_Sw_R05_Bformat.wav` | `989db5d0e51918dd3de57b1c682393cce5ff5795c2f312d5792f115c2ce26288` |

## Removal policy

Nothing of the deposit is committed. Should its rights holders object to
the fetch script, please open an issue or contact the maintainer (see
`CITATION.cff`) and it will be removed with the tests that use it.
