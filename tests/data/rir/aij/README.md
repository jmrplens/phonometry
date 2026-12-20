# AIJ benchmark problems for acoustical parameters: kept locally

Ten of the thirteen benchmark problems that the working group on the
analysis of acoustical parameters of the Architectural Institute of Japan
(AIJ) published to check programs that compute acoustical parameters: the
ten that ask for room parameters, each an impulse response with the values
one to four of its members computed from it. A-21, B-31 and B-32 ask for
STI and are not read. The
site is copyright of the AIJ, all rights reserved, so **none of it is
committed**; the test that reads the responses skips without them, and in CI
it skips by design. The values it compares with are typed in the test, as
facts, each with the page it was read from. The general rules for oracle
data are in `tests/data/README.md`.

## What this folder contains

| File | Kind | Consumed by |
| :--- | :--- | :--- |
| `fetch.py` | script | downloads and checks the responses below for `tests/room/test_rir_aij_benchmark.py` |

Three problems are basic (A-11, A-12 and A-13: exponentially decaying
white noise of 0.5, 1.5 and 3.0 s), five check one hazard each (B-11 and
B-21: a background of white noise; B-12: a record cut after 2 s; B-22: a
strong reflection just before 80 ms; B-23: 9 s of record with noise after
80 ms), and two are measured (C-11: a concert hall of about 500 seats,
unoccupied; C-12: an echoic room of about 500 m3).

## Source and authorship

- Publisher: Architectural Institute of Japan, working group on the
  analysis of acoustical parameters (active April 2009 to March 2021:
  H. Okubo, T. Asakura, M. Kobayashi, Y. Nishikawa, E. Toyoda, K. Hoshi,
  A. Marui, H. Miyazaki, M. Yairi and Y. Yasuda),
  <https://news-sv.aij.or.jp/kankyo/s24/benchmark/>; one page per problem,
  `<problem>/<problem>.html`, and its response, `<problem>/<problem>.fb`.
- Licence: "Copyright(C) Architectural Institute of Japan (AIJ). All rights
  reserved." No reuse licence is stated.
- Retrieved 2026-12-19; pages read 2026-12-20. Some pages hold rows of
  results in HTML comments, withdrawn from what the page shows; the test
  types every row the page shows, and only those.

## Purpose and scope of use

The suite holds the library to the median of the values each page shows,
per octave from 125 Hz to 4 kHz (`tests/room/test_rir_aij_benchmark.py`).
**None of the responses is committed.** **This repository's MIT licence does
not cover them.**

## Getting the full set

- Publisher: the pages above, no registration.
- Licence: all rights reserved.
- Files: the ten responses, fetched one by one.
- Where it goes: `tests/data-local/aij-benchmark/`.
- Download and check: `python -I tests/data/rir/aij/fetch.py` (`--verify`
  checks a copy already there).

| File in `tests/data-local/aij-benchmark/` | SHA-256 |
| :--- | :--- |
| `a11/a11.fb` | `1d894ebf263ccb11cfdfa3534785085719b9604a7d1e66066dbae61cc6cad51a` |
| `a12/a12.fb` | `09ecf69ba8965415212a70bf1ed6af209be70e70f0869baa11c336dfb59b2cb3` |
| `a13/a13.fb` | `dac5d94314696da954b116c7e1145fbf59f0e91109e4aaa9b5d9714272de4b3a` |
| `b11/b11.fb` | `cda872f4b443d170ac9e1a49a241d0e6d2b7a2b873b044d895171bcdac45da4d` |
| `b12/b12.fb` | `c7ff2ea835d8f214e2221280673222cbadc87ed35473c960c2329dbace47f4a9` |
| `b21/b21.fb` | `5751355e7425de899f161c8d05bbb33d3739cd9a3d7190c619a7a62c55a4359f` |
| `b22/b22.fb` | `3b02c9ddc1860b55205a453ff83f99396d089fcb921df8d2841ecfe1a4531804` |
| `b23/b23.fb` | `6b52818692f0d64e7b867e57fa59a3f773817234d0307b5a754560037d746f73` |
| `c11/c11.fb` | `e693c2544e4a4de2c7b18156f0771dd7c4c402dd85d5ead4c6095effcd50c9f3` |
| `c12/c12.fb` | `9774f3c45e16954ff5e2eb16fa888b95222667f1eb2971bd71b431ebc338ba14` |

## Removal policy

Nothing of the benchmark is committed. Should the AIJ object to the fetch
script or to the values typed in the test, please open an issue or contact
the maintainer (see `CITATION.cff`) and they will be removed with the test
that uses them.
