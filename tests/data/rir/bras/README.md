# BRAS: the seminar room, the auditorium and the coupled rooms of the benchmark

Measured impulse responses of the Benchmark for Room Acoustical Simulation
and the room parameters its authors computed from them, included in this
repository **for validation**: the suite computes EDT, T20, C80 and D50
through the library and holds them to the authors' values. They are test
data, not part of the `phonometry` package, and this repository's MIT
licence does **not** cover them: CC BY-SA 4.0 does, as below. The general
rules for committed oracle data are in `tests/data/README.md`; this
collection's place among the others is in `tests/data/rir/README.md`.

## What this folder contains

| File | Kind | Consumed by |
| :--- | :--- | :--- |
| `CR2_RIR_LS<1-2>_MP<1-5>_Dodecahedron.wav` (10 files) | byte-identical copies of `scenes/CR2 small room (seminar room)/RIRs/wav/` | `tests/room/test_rir_bras_oracle.py` |
| `CR4_RIR_LS<1-2>_MP<1-5>_Dodecahedron.wav` (10 files) | byte-identical copies of `scenes/CR4 large room (auditorium)/RIRs/wav/` | `tests/room/test_rir_bras_oracle.py` |
| `CR1_RIR_DoorAngle3_LS1_MP4_Genelec8020c_LSorientation-02.wav` | byte-identical copy of `scenes/CR1 coupled rooms (laboratory and reverberation chamber)/RIRs/wav/` | `tests/data/rir/snapshots.json` (room parameters) |
| `CR1_RIR_DoorAngle1_LS1_MP4_Genelec8020c_LSorientation-04.wav` | the same | `tests/room/test_rir_consistency.py`; `tests/room/test_rir_hazards.py` (maximum 175.6 ms after the onset); `tests/data/rir/snapshots.json` (room parameters) |
| `expected.json` | transcribed | `tests/room/test_rir_bras_oracle.py` |
| `LICENSE.md` | notice | CC BY-SA 4.0 |

The ten CR2 responses are the two dodecahedron positions to the five
receivers of the seminar room, and the ten CR4 responses the same for the
auditorium, 32-bit float, 44.1 kHz: the ten of a scene that the deposit's
script `calculateRoomAcousticParameters.m` reads, whose mean per third
octave the files `Evaluation_<scene>_<parameter>.txt` publish for EDT,
T20, C80 and D50 (D50 in percent). `expected.json` transcribes those eight
files, by scene, each value with its file and column. The ten of a scene
are kept together because the published value is their mean. The two CR1
responses carry hazards: a decay with two slopes and a level that rises
again at 3.35 s (door angle 3), and a maximum long after the onset (door
angle 1).

## Source and authorship

Attribution: **"Impulse responses of scenes CR1, CR2 and CR4, and the
evaluation of CR2 and CR4, from L. Aspöck, F. Brinkmann, D. Ackermann, S.
Weinzierl and M. Vorländer, 'BRAS - Benchmark for Room Acoustical
Simulation', Technische Universität Berlin, DepositOnce, 2020, DOI
10.14279/depositonce-6726.3, licensed CC BY-SA 4.0. Changes: none to the
recordings; values transcribed from the evaluation files."**

- Deposit: <https://doi.org/10.14279/depositonce-6726.3> (version 3,
  issued 2020-10-06).
- The deposit is the supplement to F. Brinkmann et al., Applied Acoustics,
  doi:10.1016/j.apacoust.2020.107867.
- Licence: CC BY-SA 4.0, <https://creativecommons.org/licenses/by-sa/4.0/>.
- Retrieved 2026-12-17; licence read 2026-12-18.

## Purpose and scope of use

The authors computed the room parameters of the seminar room and of the
auditorium with the ITA-Toolbox from these responses, ten per room. The
suite computes the mean of the same ten with `phonometry.room` and holds
each third octave to one just-noticeable difference (ISO 3382-1:2009 Table
A.1 for EDT, C80 and D50; 5 % for T20 in one-third-octave bands by ISO
3382-2:2008, 4.3.4), except for the nine cells that `_BEYOND_ONE_JND` in
`tests/room/test_rir_bras_oracle.py` lists, which the test holds beyond one
JND and within an outer bound: EDT at 100 Hz in CR2, within three JNDs, and
in CR4 C80 at 100 and 125 Hz and D50 at 100, 125, 400, 500, 630 and 1000 Hz,
within four. The toolbox filters before it windows and drops what its filter
rings before the start of the response; the same module runs that chain, which
gives the published values within 0.003 JND, and the chain with its windows cut
first, which gives the library's EDT, C80 and D50 within 0.3 JND in the mean of
each room. The chamber music hall, scene CR3, is read the same way where the
full set is at hand: its ten responses are pinned here and not committed. The
recordings are committed whole, byte for byte, so each file
is the licensed material itself and no adaptation; the transcribed table
stays under CC BY-SA 4.0 in its own file, apart from the MIT test code.
**This repository's MIT licence does not cover these files**; CC BY-SA 4.0
does. Deliberately excluded: every other scene, the other CR1 responses, the
loudspeaker responses of CR2, CR3 and CR4, and the simulation inputs.

## Getting the full set

- Publisher: DepositOnce, TU Berlin, <https://doi.org/10.14279/depositonce-6726.3>.
- Licence: CC BY-SA 4.0.
- Files: the scene archives of CR1 (371 MB), CR2 (587 MB), CR3 (706 MB) and
  CR4 (749 MB), of which the twenty-two recordings above and the ten of CR3 are
  kept, and `4_additional_data.zip` (22.5 MB), of which the twelve evaluation
  files.
- Where it goes: `tests/data-local/bras/`.
- Download and check: `python -I tests/data/rir/bras/fetch.py`.
- Rebuild this folder from it, or check it: `python -I
  tests/data/rir/bras/make_extract.py [--check]`.

| File in `tests/data-local/bras/` | SHA-256 |
| :--- | :--- |
| `additional/4 Additional data/Room acoustic parameters/data/Evaluation_CR2_C80.txt` | `5e80259aa7f3ca80246847494b6b65695b68bf8b2b6cfe767a604dbc9e64ce6b` |
| `additional/4 Additional data/Room acoustic parameters/data/Evaluation_CR2_D50.txt` | `c69170c96741661832561a5fca3a0c2dea8db6e0279d0ab70afc7264625e2560` |
| `additional/4 Additional data/Room acoustic parameters/data/Evaluation_CR2_EDT.txt` | `9ba8ef4e1209c9556b9dc553a755c3639abacbe62f3b7b384367d6241821902a` |
| `additional/4 Additional data/Room acoustic parameters/data/Evaluation_CR2_T20.txt` | `34fbeaddb055f28ae550c23781d9fbfe8c7f5f7dc728c4e4baa3e2f7a55b42c2` |
| `additional/4 Additional data/Room acoustic parameters/data/Evaluation_CR3_C80.txt` | `d7127d6ddbd6a57011ff7954cdd70744b8cf8b7182fbc7da94b40b3b7cf875d2` |
| `additional/4 Additional data/Room acoustic parameters/data/Evaluation_CR3_D50.txt` | `30382c5e875b4d59060d2337368adb99e32205deb694f1dd21de64bb6282d6c7` |
| `additional/4 Additional data/Room acoustic parameters/data/Evaluation_CR3_EDT.txt` | `083649f2d967b26aa71edb3352eb93b6cd6b35dedca20c2745d7d7043099e604` |
| `additional/4 Additional data/Room acoustic parameters/data/Evaluation_CR3_T20.txt` | `03fad0e5f4d7896f23f477a37a1c989328bd20678f78411ca1a3560eac738881` |
| `additional/4 Additional data/Room acoustic parameters/data/Evaluation_CR4_C80.txt` | `a89317a5ff4ef3251d1f15deddf94e23da464ec7f5dc37434fe8f050d82c012a` |
| `additional/4 Additional data/Room acoustic parameters/data/Evaluation_CR4_D50.txt` | `35d58307c5b4892bfe32c0268bc885171ad6117f18c764701c6f9338af658b17` |
| `additional/4 Additional data/Room acoustic parameters/data/Evaluation_CR4_EDT.txt` | `8644e9ce9dc34621ac4b5d8a132d48f764d473afe85822ad860b4cd4618877af` |
| `additional/4 Additional data/Room acoustic parameters/data/Evaluation_CR4_T20.txt` | `4a7aa28d806627f0b2e59a2499f992ff5a9947ce5a0d960a86e250b893b36a1b` |
| `scenes/CR1 coupled rooms (laboratory and reverberation chamber)/RIRs/wav/CR1_RIR_DoorAngle1_LS1_MP4_Genelec8020c_LSorientation-04.wav` | `9cc0837a99d7d719f5692c3a3c8138ed4320aeddc944f8d599c590b2f1735132` |
| `scenes/CR1 coupled rooms (laboratory and reverberation chamber)/RIRs/wav/CR1_RIR_DoorAngle3_LS1_MP4_Genelec8020c_LSorientation-02.wav` | `1f8be6489cc434572f46aa2839118275bcd74b44df4845a7a393da5e17bba893` |
| `scenes/CR2 small room (seminar room)/RIRs/wav/CR2_RIR_LS1_MP1_Dodecahedron.wav` | `3a820f428a755e70e4b43785e2f135280ad9a415201c47498e4a38c0f0c0f9ee` |
| `scenes/CR2 small room (seminar room)/RIRs/wav/CR2_RIR_LS1_MP2_Dodecahedron.wav` | `9795901a277a19f1abb2015dcb79a5a2ab4c6f627cd844a5f49971a16e03f88b` |
| `scenes/CR2 small room (seminar room)/RIRs/wav/CR2_RIR_LS1_MP3_Dodecahedron.wav` | `b78e0ed15b0678c8a696ef5f8f78a4b0896defb509f33f7336c8680a81f239c4` |
| `scenes/CR2 small room (seminar room)/RIRs/wav/CR2_RIR_LS1_MP4_Dodecahedron.wav` | `52ace43828dda6f102d521dc1f4db67658a5b46e90b4928664c7dfb635b9c304` |
| `scenes/CR2 small room (seminar room)/RIRs/wav/CR2_RIR_LS1_MP5_Dodecahedron.wav` | `018632f093965ea8fbd1dcc8027eb9b38858b3724702ccbf0e61658c339c0360` |
| `scenes/CR2 small room (seminar room)/RIRs/wav/CR2_RIR_LS2_MP1_Dodecahedron.wav` | `90039db8ea791fd404bac37c34afc4662597d2e5fe3b9f7b6e9a0a20ec708970` |
| `scenes/CR2 small room (seminar room)/RIRs/wav/CR2_RIR_LS2_MP2_Dodecahedron.wav` | `50e961daf8f24cc3ad28f714d7264e8812d5ed890b6808511105711b65debe75` |
| `scenes/CR2 small room (seminar room)/RIRs/wav/CR2_RIR_LS2_MP3_Dodecahedron.wav` | `0a094cc4e809e3e259e8ef090bea2044cef9a0ff9ca1c50e1ef220a999b11512` |
| `scenes/CR2 small room (seminar room)/RIRs/wav/CR2_RIR_LS2_MP4_Dodecahedron.wav` | `22de25be557686f763177da733d79307f9d959d7ffb9d952a730e2c7623c9c0c` |
| `scenes/CR2 small room (seminar room)/RIRs/wav/CR2_RIR_LS2_MP5_Dodecahedron.wav` | `ea589a9ad9ce40c532d872903ea1b14500fd6cde8b405a8c6f8c2e7abbdddd76` |
| `scenes/CR3 medium room (chamber music hall)/RIRs/wav/CR3_RIR_LS1_MP1_Dodecahedron.wav` | `72c8544af7bb84ab581c423d2ea6e598a42fc8356ce4237d578d6841f2e96f35` |
| `scenes/CR3 medium room (chamber music hall)/RIRs/wav/CR3_RIR_LS1_MP2_Dodecahedron.wav` | `7296c188279b0e7aed0f0578d8a20023fc0fc652b3c5fdba65519d59c5b7c535` |
| `scenes/CR3 medium room (chamber music hall)/RIRs/wav/CR3_RIR_LS1_MP3_Dodecahedron.wav` | `4f7f9a43eadd2be501cbad65de9f954783a71786bf17e8c5bd08931999e13fd4` |
| `scenes/CR3 medium room (chamber music hall)/RIRs/wav/CR3_RIR_LS1_MP4_Dodecahedron.wav` | `19e5523fd1919ce56104cdfd5bdeebbf9cdcd1fe713c157a8a01be99ca08def8` |
| `scenes/CR3 medium room (chamber music hall)/RIRs/wav/CR3_RIR_LS1_MP5_Dodecahedron.wav` | `1edd81bb1858a96243721dbb6a4b07c304cc8b793d2f44620984d2a7fcf4f675` |
| `scenes/CR3 medium room (chamber music hall)/RIRs/wav/CR3_RIR_LS2_MP1_Dodecahedron.wav` | `fc973f9afeaac110b437c380590790cfa77f690aff146bef164dc19aeab63679` |
| `scenes/CR3 medium room (chamber music hall)/RIRs/wav/CR3_RIR_LS2_MP2_Dodecahedron.wav` | `052281c3293c959fb3520168d88b74af052f41b188d00af7a0e29732d7a0e745` |
| `scenes/CR3 medium room (chamber music hall)/RIRs/wav/CR3_RIR_LS2_MP3_Dodecahedron.wav` | `29b3cbbcefe29d10e833d66bc4ad2648c7d7c9b5be7afa1448ecf801cd70587f` |
| `scenes/CR3 medium room (chamber music hall)/RIRs/wav/CR3_RIR_LS2_MP4_Dodecahedron.wav` | `83018001da590dd6a02fee8ca266eed3e5a93cfc9d46864626a1786ce0b28f8f` |
| `scenes/CR3 medium room (chamber music hall)/RIRs/wav/CR3_RIR_LS2_MP5_Dodecahedron.wav` | `b763b2ffa4f8c2e4ee6c50284fa3d3ee079b05c2aec82a5ef90d19fcaf551a39` |
| `scenes/CR4 large room (auditorium)/RIRs/wav/CR4_RIR_LS1_MP1_Dodecahedron.wav` | `2f7a71f412513fd4fb1b665274c5ba4fe713e95b40f6a0bfd13083ad93009c1d` |
| `scenes/CR4 large room (auditorium)/RIRs/wav/CR4_RIR_LS1_MP2_Dodecahedron.wav` | `a4adf3f952a017fa7b03a02696f3df32b522e76d0ae03bf638f892cb80fd991e` |
| `scenes/CR4 large room (auditorium)/RIRs/wav/CR4_RIR_LS1_MP3_Dodecahedron.wav` | `27a6696e0400a9f8dba28aea53528f05776c522a146a255926454525a7a4b270` |
| `scenes/CR4 large room (auditorium)/RIRs/wav/CR4_RIR_LS1_MP4_Dodecahedron.wav` | `b97144d51a876507250d93228e6c67c6e065e9898818687ca968c38ccb73e27d` |
| `scenes/CR4 large room (auditorium)/RIRs/wav/CR4_RIR_LS1_MP5_Dodecahedron.wav` | `a129a50ef029678ea7d7a36063ecccbc4cef19b24ead0ca0f1797e64009dfe36` |
| `scenes/CR4 large room (auditorium)/RIRs/wav/CR4_RIR_LS2_MP1_Dodecahedron.wav` | `6890c2ead99dd048283da7d5479d57659731cfad4e4cdbbc2bd104424c5c9052` |
| `scenes/CR4 large room (auditorium)/RIRs/wav/CR4_RIR_LS2_MP2_Dodecahedron.wav` | `425725841784e08b1fabf3cb670e594c8999a1466e9b7608bf9cfaa1baac1e96` |
| `scenes/CR4 large room (auditorium)/RIRs/wav/CR4_RIR_LS2_MP3_Dodecahedron.wav` | `289c9dcc1b773ce7ca0fc38277aad19be0e135e34beef3d44ff347c01c50a733` |
| `scenes/CR4 large room (auditorium)/RIRs/wav/CR4_RIR_LS2_MP4_Dodecahedron.wav` | `dd7d1a3d2e7bc45021b9755f4f6eccd79fe1845fe980683db01a2171dda48889` |
| `scenes/CR4 large room (auditorium)/RIRs/wav/CR4_RIR_LS2_MP5_Dodecahedron.wav` | `7451c2b6fa514be67cc13c0c54cfbe80a502e39bfb4af730e629f39c6948a747` |

## Removal policy

If you are an author or rights holder of the benchmark and consider that
this redistribution exceeds the intended use, please open an issue or
contact the maintainer (see `CITATION.cff`) and the files will be removed
promptly, together with the oracle module and the checks that read them,
their records in `tests/rir_records.py` (`RECORDS`) and their snapshots in
`snapshots.json`, the hazard pins, their
rows in `FORMATS` of `tests/room/test_rir_hazards.py` (which lists every
committed WAV) and a rerun of `python -I tests/data/rir/rirdata.py
manifest`.
