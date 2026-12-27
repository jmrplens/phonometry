# C4DM room impulse responses: kept locally (CC BY-NC-SA 4.0)

Omnidirectional impulse responses of the Great Hall and the Octagon of
Queen Mary University of London, from the Centre for Digital Music. **None
of them is committed**; the tests that read them skip without them, and in
CI they skip by design. The general rules for oracle data are in
`tests/data/README.md`.

## What this folder contains

| File | Kind | Consumed by |
| :--- | :--- | :--- |
| `fetch.py` | script | downloads and checks the responses below for `tests/room/test_rir_local_consistency.py`, `tests/room/test_rir_decay_to_t1.py` and `tests/room/test_rir_end_over_background.py` |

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
  which two responses of each room are kept, seven more that
  `tests/room/test_rir_decay_to_t1.py` reads, four of the Great Hall
  (`x05y10`, `x05y11`, `x07y10` and `x08y08`) and three of the
  Octagon (`x04y12`, `x06y08` and `x09y10`), and four of the Great Hall
  that `tests/room/test_rir_end_over_background.py` reads (`x04y11`,
  `x07y02`, `x07y04` and `x09y00`).
- Where it goes: `tests/data-local/c4dm-isophonics/`.
- Download and check: `python -I tests/data/rir/c4dm-isophonics/fetch.py`
  (`--verify` checks a copy already there).

| File in `tests/data-local/c4dm-isophonics/` | SHA-256 |
| :--- | :--- |
| `greathall/Omni/x00y00.wav` | `e59d0943eaf50d84624aa5fa4cc2e109f29c6b579f0cd76978287091b5b21c3b` |
| `greathall/Omni/x04y11.wav` | `8754ce8b202b6fe7ec8b63606bbfc273285c95b543ba629f5fbb90f6c8dd4d38` |
| `greathall/Omni/x05y10.wav` | `77863069bd817ab64361cdcf02da4435b48b53adc273167820c7c230db6d1368` |
| `greathall/Omni/x05y11.wav` | `2dd2ab6eb813e7139197588401b8bde27758184635833fdfbfdc77559812f2b0` |
| `greathall/Omni/x06y06.wav` | `0a44d55024fb41345b99111c282cc2ce26437405de8566fade56883e2bd93ad2` |
| `greathall/Omni/x07y02.wav` | `05723f1e60f0fab3bef201df1d03f9e12f27c3a2d035acb0965e0778a17275dd` |
| `greathall/Omni/x07y04.wav` | `dccab52bf1f5d59b1ff97ec862b421ee1cc80f7a414423b3e6088c8ecabe627b` |
| `greathall/Omni/x07y10.wav` | `ae0926a15efb2d173c75d6a584801a4bf1ddce06a59551c22f406d068edcbf79` |
| `greathall/Omni/x08y08.wav` | `6f79b627ed01981acaac2d5551b3b38231716234b345ef2aaa0e3046b7c152ba` |
| `greathall/Omni/x09y00.wav` | `5bb3751f91f8450aa644985b523129d3b01ddd05ffa48f795a00f25f47274ea4` |
| `octagon/Omni/x00y00.wav` | `a65ebd537c2888d36185c29ae86d534a6e04512b3f57a504495d8305e73ac183` |
| `octagon/Omni/x04y12.wav` | `28f6d3154809bfe4da8918916621f7369be42fc3deb8b4f435d5493577132628` |
| `octagon/Omni/x06y06.wav` | `a982b991f1197372a374d333b2b6b5e580edcd426ecb992c5dba9599cf93a98b` |
| `octagon/Omni/x06y08.wav` | `c28b7ecb1fda38c7a81093e908ca9ebcb0f709dea8518fb6a6e8fbbe3b55c481` |
| `octagon/Omni/x09y10.wav` | `7275204a1dcd19bb4cebf1d17ccc7519c6c8e3722b7c7a475afc478eee976b80` |

## Removal policy

Nothing of the data set is committed. Should its rights holders object to
the fetch script, please open an issue or contact the maintainer (see
`CITATION.cff`) and it will be removed with the tests that use it.
