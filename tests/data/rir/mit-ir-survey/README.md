# MIT IR Survey: kept locally (no licence stated)

Fifteen of the 271 impulse responses of everyday spaces that J. Traer and J. H.
McDermott recorded. The survey's page states no licence, so the audio is
all rights reserved and **none of it is committed**. What is committed is
our own measurement of the hazards they carry,
`tests/data/rir/derived/mit_hazards.json`, from which CI builds a surrogate;
the tests that read the audio skip without it, and in CI they skip by
design. The general rules for oracle data are in `tests/data/README.md`.

## What this folder contains

| File | Kind | Consumed by |
| :--- | :--- | :--- |
| `fetch.py` | script | downloads and checks the responses below for `tests/room/test_rir_hazards.py`, `tests/room/test_rir_local_consistency.py`, `tests/room/test_rir_decay_to_t1.py` and `tests/room/test_rir_two_slopes.py` |

Six carry the hazards of the survey: the largest constant offsets (20.6
standard deviations of the tail in `h057`), the latest maximum, a level that
holds before its maximum, the shortest record. The seventh, `h039`, a
classroom, sounds again 0.45 s after its direct sound, and its bands from
125 Hz to 315 Hz meet their background before 50 ms. The last three, a
living room (`h176`), a dining room (`h202`) and a second classroom
(`h245`), sound again once their decay has met its background, and what
they hold from there withholds a T30
(`tests/room/test_rir_decay_to_t1.py`). A driveway (`h088`), a restaurant
(`h093`), a street (`h139`) and an atrium (`h267`) decay in two slopes, and
lose a value read up to where the first meets the noise
(`tests/room/test_rir_two_slopes.py`). `derived/mit_hazards.json`
holds only what the suite measured on them (`rir_records.hazards`), none of
the authors' values.

## Source and authorship

- Publisher: <https://mcdermottlab.mit.edu/Reverb/IR_Survey.html>
  (`Audio.zip`, dated 2016-11-11).
- Reference: J. Traer and J. H. McDermott, "Statistics of natural
  reverberation enable perceptual separation of sound and space", PNAS
  113(48), E7856-E7865, 2016.
- Licence: none stated by the publisher (all rights reserved). Mirrors that
  assert a licence cite no statement of the authors.
- Retrieved 2026-12-17; page read 2026-12-18.

## Purpose and scope of use

**None of the audio is committed**: without a licence, no copy may be
redistributed. Our own measurements of it are facts and are committed in
`derived/`. **This repository's MIT licence does not cover the audio.**

## Getting the full set

- Publisher: the page above, no registration.
- Licence: none stated.
- Files: `Reverb/IRMAudio/Audio.zip`, of which fifteen responses are kept.
- Where it goes: `tests/data-local/mit-ir-survey/`.
- Download and check: `python -I tests/data/rir/mit-ir-survey/fetch.py`
  (`--verify` checks a copy already there).
- Write `derived/mit_hazards.json` again from it:
  `PYTHONPATH=src:tests python tests/data/rir/derived/make_mit_hazards.py`.

| File in `tests/data-local/mit-ir-survey/` | SHA-256 |
| :--- | :--- |
| `Audio/h023_Bedroom_9txts.wav` | `135236ed53d00ca1a5906e8a290343b6943c2447ea345d2aecc1b12e6cd91bb1` |
| `Audio/h039_Classroom_5txts.wav` | `97dbb619a6eb4dfd5660ab5aab24b0e708c07c80de450bea89e57540b9fd7cbb` |
| `Audio/h057_Outside_SuburbanDriveway_3txts.wav` | `119d8add9836501b1026c3c1768f8e5d8093ff4f46b28f247418cbc676f14082` |
| `Audio/h055_Hallway_House_3txts.wav` | `4a843c8035f5d22da369b0f34c29478144de977757443867c7126d983f0ecf1a` |
| `Audio/h108_MITCampus_ComputerRoom_1txts.wav` | `f2010a93da0f60c19c2543a2e0f403db8a26d4c1cbad72b013cc62d9102beb43` |
| `Audio/h136_SamdwichShop_1txts.wav` | `ce03adf63f13df6bb6dd3ccaba9a13de0d1bc0ea66268214e1c8e84dcd64e504` |
| `Audio/h176_LivingRoom_1txts.wav` | `215f844f179d70795a2445ef0b5d2d6b40e217be44f2936da76ff962824f98d4` |
| `Audio/h202_Diningroom_1txts.wav` | `137abf62517ae78051a4f2751b50b64e43c8e53322333b27558ead31f232d1c0` |
| `Audio/h213_SubwayStation_CentralSquareCambridge_1txts.wav` | `e7abf49e40312800a377a1be795074787e5a7d3900e15df02f43320484085102` |
| `Audio/h227_Outside_ParkingLot_1txts.wav` | `d7110ade28722b92e89437a7f285f5d4bdf9f835eaab0bfcc5aa8b816a549c15` |
| `Audio/h245_Classroom_1txts.wav` | `1391546f7084e5aa305c2588b3dbcab5052c8fac3c85d7530cf8afc9514731c5` |
| `Audio/h088_Outside_SuburbanDriveway_2txts.wav` | `1d26315e0d65e829eb4d2aa6aeb0f6fbb4c92854603dc53c3b1b7a3a05b7d4f8` |
| `Audio/h093_Restaurant_2txts.wav` | `c2ca8a07002943409d31a2c6d6d07ba826aa428fe6ef6cecf2c4ff33d7d4a8a8` |
| `Audio/h139_OutsideStreetsOfBoston_1txts.wav` | `fa9cda5e957bfebd6773fc41e41d2951c95a423064596c59aaca667f161fb876` |
| `Audio/h267_MITCampus_Atrium_1txts.wav` | `df6f647575a90d0efd716c4ca9d4c16cb1fdd7694737f1972593accc0fd9749a` |

## Removal policy

Nothing of the survey's audio is committed. Should its authors object to
the fetch script or to the derived measurements, please open an issue or
contact the maintainer (see `CITATION.cff`) and they will be removed with
the tests that use them.
