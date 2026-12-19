# OpenAIR spaces kept locally

Impulse responses of three spaces of the OpenAIR library whose licence does
not allow committing them. **None of them is committed**; the tests that
read them skip without them, and in CI they skip by design. They live in
`tests/data-local/openair/`, beside the spaces `tests/data/rir/openair/` is
built from. The general rules for oracle data are in `tests/data/README.md`.

## What this folder contains

| File | Kind | Consumed by |
| :--- | :--- | :--- |
| `fetch.py` | script | downloads and checks the responses below for `tests/room/test_rir_local_consistency.py` (channel W of the B-format files) |

## Source and authorship

OpenAIR library (www.openairlib.net), Audiolab, University of York; files
served from `https://webfiles.york.ac.uk/OPENAIR/IRs/`.

| Space | Page | Licence, and why not committed |
| :--- | :--- | :--- |
| The Dixon Studio Theatre, University of York | `?page_id=452`, <https://web.archive.org/web/20260610185221/https://www.openair.hosted.york.ac.uk/?page_id=452> | CC BY 4.0 today, CC BY-NC-SA 3.0 on its first archived capture; attribute to www.openairlib.net, Ben Lavin, Darren Robinson, Ya-Hsin Chou, University of York. The noncommercial grant cannot be told apart from the later one for copies in circulation. |
| Usina del Arte Symphony Hall | `?page_id=770`, <https://web.archive.org/web/20260717052204/https://www.openair.hosted.york.ac.uk/?page_id=770> | The page shows a CC BY-SA 3.0 badge beside its CC BY 4.0 line; attribute to www.untref.edu.ar. |
| Live Room, Physics and Electronic Engineering buildings (`LiveRoom_PEEB`) | no page | No licence stated: all rights reserved. |

Retrieved 2026-12-17; licences read 2026-12-18.

## Purpose and scope of use

No per-response value is published; the suite checks the library's
consistency on these rooms. **None of the responses is committed.** **This
repository's MIT licence does not cover them.**

## Getting the full set

- Publisher: `https://webfiles.york.ac.uk/OPENAIR/IRs/<space>/`, no
  registration.
- Licence: as above, space by space.
- Files: two responses of each space, fetched one by one.
- Where it goes: `tests/data-local/openair/`.
- Download and check: `python -I tests/data/rir/openair-local/fetch.py`
  (`--verify` checks a copy already there).

| File in `tests/data-local/openair/` | SHA-256 |
| :--- | :--- |
| `extracted/LiveRoom_PEEB/B-Format/S1R1_LiveRoom_IR_1.wav` | `7f78c729b373b775b0831ae969bcef00f4f00bbacf0bc8d1273dafacaa3a8836` |
| `extracted/LiveRoom_PEEB/B-Format/S2R3_LiveRoom_IR_1.wav` | `f8b9722e28b42c539841ea9b4d2178aecab0556f713d320c7ea569628a3b287c` |
| `extracted/dixon-studio-theatre-university-york/dixon-studio-theatre-university-york/dixon-studio-theatre-university-york/b-format/r1_rir_bformat.wav` | `c8291a400c8c46f470dd2960fcaec09d56ac3c5ec3b9fb91059265200fd967e2` |
| `extracted/dixon-studio-theatre-university-york/dixon-studio-theatre-university-york/dixon-studio-theatre-university-york/b-format/r3_rir_bformat.wav` | `6ec536726ced62837d435b20ad6926d4973d5ddd5e222bc1892d1c29ed446011` |
| `extracted/usina-del-arte-symphony-hall/usina-del-arte-symphony-hall/usina-del-arte-symphony-hall/mono/ir_posic2-pb.wav` | `fd9edf5eaebcfea7de855bd866f1dc4ae0fac7d64bcd40f7adf27a9bd6331600` |
| `extracted/usina-del-arte-symphony-hall/usina-del-arte-symphony-hall/usina-del-arte-symphony-hall/mono/ir_stage_-_sfdc.wav` | `63b808070d7d70d22b1606de2a942a719090dd0d5667e457f723daa71410f2de` |

## Removal policy

Nothing of these spaces is committed. Should their rights holders object to
the fetch script, please open an issue or contact the maintainer (see
`CITATION.cff`) and it will be removed with the tests that use it.
