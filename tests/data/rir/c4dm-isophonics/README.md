# C4DM room impulse responses: kept locally (CC BY-NC-SA 4.0)

Omnidirectional impulse responses of the Great Hall and the Octagon of
Queen Mary University of London, from the Centre for Digital Music. **None
of them is committed**; the tests that read them skip without them, and in
CI they skip by design. The general rules for oracle data are in
`tests/data/README.md`.

## What this folder contains

| File | Kind | Consumed by |
| :--- | :--- | :--- |
| `fetch.py` | script | downloads and checks the responses below for `tests/room/test_rir_local_consistency.py` and `tests/room/test_rir_decay_to_t1.py` |

## Source and authorship

- Publisher: Centre for Digital Music, Queen Mary University of London,
  <https://isophonics.net/content/room-impulse-response-data-set>.
- Reference: R. Stewart and M. Sandler, "Database of omnidirectional and
  B-format room impulse responses", ICASSP 2010.
- Licence: CC BY-NC-SA 4.0
  (<https://creativecommons.org/licenses/by-nc-sa/4.0/>), the `LICENSE`
  file of each room's archive; attribution to the Centre for Digital
  Music, Queen Mary University of London.
- Retrieved 2026-12-17; licence read 2026-12-18.

## Purpose and scope of use

No per-response value is published; the suite checks the library's
consistency on two large halls. **None of the responses is committed**: the
noncommercial and share-alike conditions would travel with each file into
every clone of this MIT repository. **This repository's MIT licence does not
cover the data of the deposit.**

## Getting the full set

- Publisher: the Isophonics page above, no registration.
- Licence: CC BY-NC-SA 4.0.
- Files: `files/irs/greathallOmni.zip` and `files/irs/octagonOmni.zip`, of
  which two responses of each room are kept, and two more of the Great
  Hall (`x05y10` and `x05y11`), which `tests/room/test_rir_decay_to_t1.py`
  reads.
- Where it goes: `tests/data-local/c4dm-isophonics/`.
- Download and check: `python -I tests/data/rir/c4dm-isophonics/fetch.py`
  (`--verify` checks a copy already there).

| File in `tests/data-local/c4dm-isophonics/` | SHA-256 |
| :--- | :--- |
| `greathall/Omni/x00y00.wav` | `e59d0943eaf50d84624aa5fa4cc2e109f29c6b579f0cd76978287091b5b21c3b` |
| `greathall/Omni/x05y10.wav` | `77863069bd817ab64361cdcf02da4435b48b53adc273167820c7c230db6d1368` |
| `greathall/Omni/x05y11.wav` | `2dd2ab6eb813e7139197588401b8bde27758184635833fdfbfdc77559812f2b0` |
| `greathall/Omni/x06y06.wav` | `0a44d55024fb41345b99111c282cc2ce26437405de8566fade56883e2bd93ad2` |
| `octagon/Omni/x00y00.wav` | `a65ebd537c2888d36185c29ae86d534a6e04512b3f57a504495d8305e73ac183` |
| `octagon/Omni/x06y06.wav` | `a982b991f1197372a374d333b2b6b5e580edcd426ecb992c5dba9599cf93a98b` |

## Removal policy

Nothing of the data set is committed. Should its rights holders object to
the fetch script, please open an issue or contact the maintainer (see
`CITATION.cff`) and it will be removed with the tests that use it.
