# ACE challenge corpus: fourteen single-channel responses of seven rooms

Measured impulse responses of seven rooms of Imperial College London and
the reverberation times their authors measured from them, included in this
repository **for validation**: the suite computes T20 and T30 through the
library and holds them to the authors' values. They are test data, not part
of the `phonometry` package, and this repository's MIT licence does **not**
cover them: the licences below do. The general rules for committed oracle
data are in `tests/data/README.md`; this collection's place among the
others is in `tests/data/rir/README.md`.

## What this folder contains

| File | Kind | Consumed by |
| :--- | :--- | :--- |
| `Single_<room>_<configuration>_RIR.wav` (14 files) | byte-identical copies of `Single/<room name>/<configuration>/` | `tests/room/test_rir_ace_oracle.py`; `tests/room/test_rir_hazards.py` (single full-scale samples) |
| `expected.json` | transcribed | `tests/room/test_rir_ace_oracle.py` |
| `LICENSE.md` | notice | the two licences, below |

Seven rooms (offices 502 and 803, meeting rooms 503 and 611, lecture rooms
508 and 403a, the lobby of the EE building), each measured in two
configurations of source and microphones: 16-bit PCM, 48 kHz, 0.5 to 5 s.
Three files hold a single sample at digital full scale (403a_1, 508_2,
EE_lobby_2), which is a single peak and no clipping. `expected.json`
transcribes the authors' ISO 3382 T20 and T30 of each file, per third
octave from 100 Hz to 5 kHz, from
`Data/20150225T195903_test_t60_DRR_measurement_results.csv`, each value with
its line. **Single = cruciform channel 1**: the results table has no row for
the single-channel set, which the Zenodo record describes as
"Single-channel (based on cruciform channel 1)", so the rows read are those
of configuration `Crucif`, channel 1, and `make_extract.py` asserts that
mapping against the authors' per-configuration table.

## Source and authorship

Attribution: **"Single-channel impulse responses and T20 and T30 values
from J. Eaton, N. D. Gaubitch, A. H. Moore and P. A. Naylor, 'Data Corpus
for the IEEE-AASP Challenge on the Acoustic Characterization of
Environments (ACE)', Zenodo, DOI 10.5281/zenodo.6257551, licensed CC BY 4.0
(the authors' page: CC BY-ND 4.0). Changes: none to the recordings; values
transcribed from the results table."**

- Deposit: <https://doi.org/10.5281/zenodo.6257551>, deposited 2022-02-24.
- Described in J. Eaton, N. D. Gaubitch, A. H. Moore and P. A. Naylor,
  "Estimation of room acoustic parameters: The ACE Challenge", IEEE/ACM
  Transactions on Audio, Speech, and Language Processing 24(10), 1681-1693,
  2016.
- Licence: the Zenodo record grants CC BY 4.0
  (<https://creativecommons.org/licenses/by/4.0/>); the authors' ACE
  Challenge page at Imperial College grants CC BY-ND 4.0
  (<https://creativecommons.org/licenses/by-nd/4.0/>). The stricter reading
  is followed: the recordings are committed byte for byte, never adapted.
- Retrieved 2026-12-17; licences read 2026-12-18.

## Purpose and scope of use

The authors measured T20 and T30 of every recording with their own ISO 3382
implementation. The suite computes the same with `phonometry.room` on the
145 cells where the authors' own T20 and T30 agree within 10 % (a decay
with one slope) and holds them to one just-noticeable difference, 5 %.
Both licences permit verbatim redistribution with credit; numbers computed
from the recordings are no adaptation. **This repository's MIT licence does
not cover these files**; the licences above do. Deliberately excluded: the
multichannel sets, the noise recordings and the speech.

## Getting the full set

- Publisher: Zenodo, <https://zenodo.org/records/6257551>.
- Licence: CC BY 4.0 (record), CC BY-ND 4.0 (authors' page).
- Files: `ACE_Corpus_RIRN_Single.tbz2` (417 MB), of which the fourteen
  recordings are kept, and `ACE_Corpus_Data.tbz2`, of which the two tables.
- Where it goes: `tests/data-local/ace-corpus/`.
- Download and check: `python -I tests/data/rir/ace/fetch.py`.
- Rebuild this folder from it, or check it: `python -I
  tests/data/rir/ace/make_extract.py [--check]`.

| File in `tests/data-local/ace-corpus/` | SHA-256 |
| :--- | :--- |
| `Data/20150225T195903_test_t60_DRR_measurement_results.csv` | `7ebdf911dd9f74a0f6d0e4054f414a32d636cb944b8f7c04b34f533cad99dcd8` |
| `Data/20150814T154139_Corpus_Mean_DRRs_and_T60s.csv` | `abb904c14885b788990d0b3045b53d7dd99ea9b20d72d20e35fd7b59047cf6b7` |
| `Single/Building_Lobby/1/Single_EE_lobby_1_RIR.wav` | `2410fee5d320ae538364ff0d6920de2f987f69e9d2a15bff27ca90a48a539cb2` |
| `Single/Building_Lobby/2/Single_EE_lobby_2_RIR.wav` | `472f36294aae44f4981c198b861700c94ef1b7063783e76317c0294b0bb17804` |
| `Single/Lecture_Room_1/1/Single_508_1_RIR.wav` | `617b40262a6ae7f82eef86ae082e2766004d1d68d528baa5529d9eb3a651b870` |
| `Single/Lecture_Room_1/2/Single_508_2_RIR.wav` | `0a0713d42156a831abd2fb3336bb4412a17727fb75cf9e9bea29ed84394943d4` |
| `Single/Lecture_Room_2/1/Single_403a_1_RIR.wav` | `4e5ce69f0af2cc337b07ec509a9e8e42326e7c30c65a5ac6966fa94b8bc4c47f` |
| `Single/Lecture_Room_2/2/Single_403a_2_RIR.wav` | `298fe51ea9a70a592cf6f3a25cd84b23443c11fa10692d9706549060aecaa28b` |
| `Single/Meeting_Room_1/1/Single_503_1_RIR.wav` | `05cad454230d30acbed657c7760615a1e79961d68f858b89e0331be4d950f484` |
| `Single/Meeting_Room_1/2/Single_503_2_RIR.wav` | `be9a20a9d82f3ba690cccaf5ffead0dc85b1a9c9cdd8d564b0c0d4f7be41493d` |
| `Single/Meeting_Room_2/1/Single_611_1_RIR.wav` | `127b3b49d87c48642d86aefb998c29da190fd020979e5a12bae3a40c9c1e44ca` |
| `Single/Meeting_Room_2/2/Single_611_2_RIR.wav` | `21b8a5b4530cd6acfdfb51323f9d59d15c35ce53c8af141f695716f3b6d5c85f` |
| `Single/Office_1/1/Single_502_1_RIR.wav` | `65b5c5ee8d6b0819796bab8d04e39694c732a8921a22ad79d162c039bc7f7683` |
| `Single/Office_1/2/Single_502_2_RIR.wav` | `752fe27d244329f35f3490eaa4db395a4cb4ddb08235e0d2b615efa4ea178935` |
| `Single/Office_2/1/Single_803_1_RIR.wav` | `6bffec943cafa07694d64894eccc0c993bc545436bc7930b005c62b07d516213` |
| `Single/Office_2/2/Single_803_2_RIR.wav` | `c8c0a48c4c44ce215d8319362dbc7396c567aadcb8d494d54ec61bcc8d737d50` |

## Removal policy

If you are an author or rights holder of the corpus and consider that this
redistribution exceeds the intended use, please open an issue or contact the
maintainer (see `CITATION.cff`) and the files will be removed promptly,
together with the oracle module and the hazard checks that read them, their
rows in `FORMATS` of `tests/room/test_rir_hazards.py` (which lists every
committed WAV) and a rerun of `python -I tests/data/rir/rirdata.py
manifest`.
