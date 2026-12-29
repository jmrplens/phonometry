# Measured room impulse responses: the collections and how they are kept

Room impulse responses other people measured and published, and the values
some of them published with them, against which the suite holds
`phonometry.room` (and the speech transmission index of
`phonometry.speech`) on real rooms, in CI. They are test data, not part of
the `phonometry` package; each folder's README names the licence that
covers its files, and **this repository's MIT licence does not cover
them**. The general rules for committed oracle data are in
`tests/data/README.md`.

## What this folder contains

Each folder is one collection; its README gives the provenance file by
file, the attribution, the terms and how to get the full set.

| Folder | Class | Size | What the suite does with it |
| :--- | :--- | ---: | :--- |
| `stnicholas/` | true oracle | 12.6 MB | EDT, T20, T30, C50, C80, D50, Ts, LF, LFC, ξ and STI of seven positions from all three sources, and LF and LFC of two more in the gallery, against the authors' IRIS values (`tests/room/test_rir_stnicholas_oracle.py`, `tests/speech/test_sti_stnicholas_rir_oracle.py`) |
| `bras/` | true oracle + regression | 14.0 MB | EDT, T20, C80 and D50 of the seminar room CR2 and the auditorium CR4 against the benchmark's evaluation, and of the chamber music hall CR3 where the full set is at hand (`tests/room/test_rir_bras_oracle.py`); two hazards of the coupled rooms CR1 |
| `ace/` | true oracle | 2.0 MB | T20 and T30 of fourteen responses of seven rooms against the authors' values (`tests/room/test_rir_ace_oracle.py`) |
| `detmold/` | true oracle + regression + consistency | 7.5 MB | T20 and T30 of a stage position, six capsules, against the depositors' values, the EDT, T20, T30, C80 and Ts of their sheet reproduced and accounted for, and the bands the sweep's images cost (`tests/room/test_rir_detmold_oracle.py`); strength, lateral fractions and IACC of another, frozen; IACC and lateral consistency |
| `churchir/` | regression | 0.7 MB | a long decay with a constant offset, frozen |
| `air/` | consistency + regression | 0.5 MB | one position measured with an MLS and a sweep, held to each other |
| `openair/` | consistency + regression | 11.0 MB | Theatre@41's sweep deconvolved and held to the authors' response; three faded or noisy decays |
| `derived/` | derived (our own measurements) | 2 kB | the hazards of fifteen MIT IR Survey responses, from which CI builds a surrogate (`tests/room/test_rir_hazards.py`) |
| `pori-concert-hall/` | local only: published values transcribed | 21 kB | 875 octave values of the Pori concert hall (T30, EDT, G, C80, 1 - IACC, LF) against the library, where the responses are at hand (`tests/room/test_rir_pori_oracle.py`) |
| `pori-concert-hall-extra/` | local only | 9 kB | the dummy head and cardioid pair that test also reads |
| `aij/` | local only: published values typed in the test | 6 kB | the ten benchmark problems of the Architectural Institute of Japan (T30, T20, EDT, C80, Ts) against the median of their implementers (`tests/room/test_rir_aij_benchmark.py`) |
| `bbc-maida-vale/`, `c4dm-isophonics/`, `3d-marco-st-pauls/`, `ely-lady-chapel/`, `mit-ir-survey/`, `openair-local/` | local only | 4 to 82 kB each | consistency of the library on real rooms, where the responses are at hand (`tests/room/test_rir_local_consistency.py`); OpenAIR's own tables of thirty-nine spaces reproduced from the response each matches (`tests/room/test_rir_openair_tables.py`) |

The classes: a **true oracle** has values its authors published, which the
suite holds the library to within one just-noticeable difference (ISO
3382-1:2009 Table A.1 for EDT, G, C80, D50, Ts, JLF and JLFC; C50 borrows
the 1 dB of C80; T20 and T30 by ISO 3382-2:2008, 4.3.4: 5 % in
one-third-octave bands, 2.5 % in octave bands and for a single number that
stands for an octave; 0.02 for the STI and 0.03 for STIPA by IEC
60268-16:2011, 5.4); a **consistency** check holds the library to itself on
real data (two methods, two ears, two slopes); a **regression** record has
no published value and the suite freezes what the library measures on it
(`snapshots.json`). A **local-only** collection may not be committed: its
folder holds a README, a `fetch.py` and at most published values
transcribed as facts, and its tests read the full set or skip.

The values of the four committed true oracles are also rows of the
conformance report, `docs/CONFORMANCE.md`: one per collection and quantity,
each saying how many cells it compares, how many lie within one
just-noticeable difference, 5 % of a reverberation time or 0.02 STI, and which
do not (`scripts/conformance/domains/measured_rooms.py`, and the STI in
`speech.py`). The gallery positions of the chapel are counted there from the
start IRIS took, as in the tests, and the rows give the count from the start
the library finds too. The rows and the tests read the values and the cells named as
lying beyond from one module, `tests/rir_published.py`. A local-only
collection has no row, since CI could not run it.

Beside the folders:

- `rirdata.py`: the standard-library module every `make_extract.py` and
  `fetch.py` calls (rebuild, check, fetch, manifest);
- `MANIFEST.json`: one row per file of this folder, with its kind, licence,
  source and SHA-256, written by `python -I tests/data/rir/rirdata.py
  manifest` and checked by `tests/test_rir_data.py`;
- `snapshots.json` and `make_snapshots.py`: the regression records' frozen
  values, below.

## Source and authorship

Each folder's README. In brief: St. Nicholas Chapel (M. Zerwas and S.
Kayku, CC BY 4.0), BRAS (L. Aspöck et al., TU Berlin, CC BY-SA 4.0), ACE
(J. Eaton et al., CC BY 4.0 and CC BY-ND 4.0), Detmold (S. V. Amengual
Garí et al., CC BY 4.0), ChurchIR (R. Giampiccolo et al., CC BY 4.0), AIR
(RWTH Aachen, MIT License), OpenAIR (University of York, CC BY 4.0).

## Purpose and scope of use

Synthetic decays test what they were built to test; real rooms carry what
no one built in: noise plateaus, fades, late onsets, constant offsets,
single full-scale samples, short records. Only the files a test reads are
committed, byte for byte or as channels, whole or cut to the opening a test
reads (an extract is never made of
material under CC BY-ND or CC BY-SA, nor of an OpenAIR space relicensed
from CC BY-SA). Nothing under a noncommercial licence, or under none, is
committed. **This repository's MIT licence does not cover these files.**

### The size budget

This dataset, like every dataset of `tests/data`, stays under 50,000,000
bytes and every file under 8,000,000 bytes; `tests/test_rir_data.py` holds
both. Audio does not
delta-compress and the history keeps every byte, so a file is added only
when a test reads it, and a channel no test reads is left out.

### The snapshots, and when to write them again

`snapshots.json` freezes, for each regression record of
`tests/rir_records.py` (`RECORDS`), the values the library measured on it,
with the library version and a digest of `src/phonometry/room` they were
written with, as a record of where they come from.
`tests/room/test_rir_snapshots.py` compares a run with them at the
tolerances of `rir_records.TOLERANCES`, measured to cover the platforms CI
runs on.

A snapshot is written again, with `PYTHONPATH=src:tests python
tests/data/rir/make_snapshots.py`, only by the pull request that moves it on
purpose, and that pull request names in the CHANGELOG each record and
quantity that moved, from what to what, and why the new value is the right
one. A value that moves without that is a regression.

Snapshots of Ts that have moved by more than one just noticeable difference
(10 ms), when the centre time became the centre of gravity of its band:

- `churchir/SL_MC_OMNI_1`, 100 Hz from 245.1 ms to 200.1 ms and 125 Hz from
  312.8 ms to 282.5 ms, held against an independent filter in
  `tests/room/test_rir_consistency.py`;
- `bras/CR1 door 1 orientation 04`, 100 Hz from 444.9 ms to 431.8 ms, where
  a sixth-order Butterworth filter of SciPy run forward and in reverse reads
  430.4 ms in the mean of the two.

## Getting the full set

Every folder's README says where its deposit is, under which licence, and
which of its files the tests read, each with its SHA-256; its `fetch.py`
downloads those files into `tests/data-local/<directory>/` (gitignored)
and checks them, with nothing but the standard library and no credentials:

```text
python -I tests/data/rir/<folder>/fetch.py [--verify] [--dest DIR]
python -I tests/data/rir/<folder>/make_extract.py [--check]
```

`make_extract.py` rebuilds a committed folder from its deposit, or with
`--check` compares the rebuild with what is committed, byte for byte. Run
both with `python -I` from the repository root: the deposits are read only
as bytes, and no code of theirs is ever run. `tests/oracle_data.py` lists
every collection, and the pytest header says, for each, whether this run
reads the full set or skips its local tests.

## Removal policy

If you are an author or rights holder of one of these collections and
consider that this redistribution exceeds the intended use, please open an
issue or contact the maintainer (see `CITATION.cff`) and its files will be
removed promptly, together with:

- the tests its README names; where a test module serves two collections,
  as `tests/room/test_rir_pori_oracle.py` serves both Pori folders, only the
  cases of the removed one go;
- its rows of the conformance report, the checks of
  `scripts/conformance/domains/measured_rooms.py` that name it (and the STI of
  the chapel in `speech.py`), its part of `tests/rir_published.py` and its
  quantities in `tests/test_conformance_measured_rooms.py`, with a rerun of
  `make conformance`;
- its rows in `FORMATS` of `tests/room/test_rir_hazards.py`, which lists
  every committed WAV;
- its dataset in `tests/oracle_data.py`, the `RIR_<FOLDER>` assignment and
  its entry in `RIR_COMMITTED` or `RIR_LOCAL_ONLY`: that module reads every
  folder it names when pytest starts, so a folder it still names stops the
  whole run;
- a rerun of `python -I tests/data/rir/rirdata.py manifest`.

The other collections do not depend on it.
