# OpenAIR: four spaces of the University of York's library

Measured impulse responses of four spaces of the OpenAIR library, included
in this repository **for validation** as regression records and a
consistency check of `impulse_response`. They are test data, not part of
the `phonometry` package, and this repository's MIT licence does **not**
cover them: CC BY 4.0 does, as below. The general rules for committed
oracle data are in `tests/data/README.md`; this collection's place among
the others is in `tests/data/rir/README.md`.

## What this folder contains

| File | Kind | Consumed by |
| :--- | :--- | :--- |
| `theatre41/Sweep_20_to_20000_48000.wav` | byte-identical copy of `ESS_20_20000/` | `tests/room/test_rir_consistency.py` |
| `theatre41/houseCenter02_W.wav` | bit-exact extract: channel W (index 0) of `Room_Sweeps/theatre41_bformat_houseCenter02.wav` | `tests/room/test_rir_consistency.py` |
| `theatre41/C02_W.wav` | bit-exact extract: channel W (index 0) of `Individual_IR_Takes/theatre41_C02_bformatIR_48k.wav` | `tests/room/test_rir_consistency.py`; `tests/data/rir/snapshots.json` |
| `terrys-factory-warehouse/terrys_warehouse_omni.wav` | byte-identical copy of `mono/` | `tests/room/test_rir_consistency.py`; `tests/room/test_rir_edited_end_local.py` (against the W channel of `b-format/terrys_warehouse_b_format.wav`, where it is at hand); `tests/data/rir/snapshots.json` (room parameters) |
| `creswell-crags/6_r_pinholemouth_s_pinholepath.wav` | byte-identical copy of `b-format/` | `tests/room/test_rir_consistency.py`; `tests/data/rir/snapshots.json` (room parameters) |
| `pl001/PL001F2_W.wav` | bit-exact extract: channel W (index 0) of `PL001-bformat/IR_EigenmikePL001F2_processed_Bformat.wav` | `tests/data/rir/snapshots.json` (room parameters) |
| `LICENSE.md` | notice | CC BY 4.0, space by space |

Theatre@41 gives the exponential sweep the space was measured with (20 Hz
to 20 kHz over 15.2 s, 24-bit), the W channel of a raw take of that sweep in
the room, and the W channel of the authors' impulse response of the same
take: the suite deconvolves the take and holds the result to the authors'.
Terry's Factory Warehouse is 22.7 s whose decay meets a level some 44 dB
under its maximum about 7 s on, holds it to about 18.5 s and then falls 40 dB
under it: the library reads it as the record that ends before that fall
(ISO 3382-1:2009, 4.2.2.3); the W channel of the B-format response is its
first 11.8 s, sample for sample, and ends before it; Creswell Crags (96 kHz, 16-bit, four channels, five
single full-scale samples) and P/L/001 are faded while the decay goes on.

## Source and authorship

OpenAIR states the licence of each space at the foot of its page, today
CC BY 4.0 for all four, and asks for the attribution on its "Attribute this
work to:" line; each page names its measurement team, credited below as the
page gives it. Theatre@41 and P/L/001 have been CC BY 4.0 since the first
archived capture of their page (tier A: an extract may be committed); Terry's
Factory Warehouse and Creswell Crags were relicensed to CC BY 4.0 from CC
BY-SA 3.0 (tier B: whole files only, byte for byte). The library's site is
offline; the files are served from `webfiles.york.ac.uk/OPENAIR/IRs/` and
the licence of each page is read from the Internet Archive.

Attribution: **"Impulse responses of Theatre@41 (York), Terry's Factory
Warehouse, Creswell Crags and P/L/001 (Physics, University of York), from
the OpenAIR library (www.openairlib.net), Audiolab, University of York;
Theatre@41 measured by Michael Jordan, Nathaniel Dee and Seán McMillan (the
archive's README: George McMillan); Creswell Crags measured by Francis
Stevens and Joe Rees-Jones; P/L/001 measured by Richie Cully, Frank Stevens
and Sinuo Feng; Terry's Factory Warehouse attributed to Audiolab,
University of York, Dr. Damian T. Murphy; licensed CC BY 4.0
(https://creativecommons.org/licenses/by/4.0/). Changes: the W channel of
three B-format files extracted bit-exactly and repackaged; the other files
unmodified."**

| Space | Page | Licence read on | Tier |
| :--- | :--- | :--- | :--- |
| Theatre@41, York | `?page_id=1543` | <https://web.archive.org/web/20260311190302/https://www.openair.hosted.york.ac.uk/?page_id=1543> | A |
| Terry's Factory Warehouse | `?page_id=735` | <https://web.archive.org/web/20260331080517/https://www.openair.hosted.york.ac.uk/?page_id=735> | B |
| Creswell Crags | `?page_id=441` | <https://web.archive.org/web/20260610185704/https://www.openair.hosted.york.ac.uk/?page_id=441> | B |
| P/L/001 Physics, University of York | `?page_id=1361` | <https://web.archive.org/web/20260419212643/https://www.openair.hosted.york.ac.uk/?page_id=1361> | A |

- Licence: CC BY 4.0, <https://creativecommons.org/licenses/by/4.0/>.
- Retrieved 2026-12-17; licences read 2026-12-18.

## Purpose and scope of use

None of these spaces publishes room parameters to hold the library to. The
suite deconvolves the Theatre@41 take and compares it with the authors'
response, and freezes or checks the others for the hazards they carry.
**This repository's MIT licence does not cover these files**; CC BY 4.0
does. Deliberately excluded: every other channel and space, and three
spaces whose licence does not allow committing them (the Dixon Studio
Theatre, the Usina del Arte, the Live Room of the Physics and Electronic
Engineering buildings: `tests/data/rir/openair-local/README.md`).

## Getting the full set

- Publisher: the University of York, `https://webfiles.york.ac.uk/OPENAIR/IRs/<space>/`.
- Licence: CC BY 4.0, space by space as above.
- Files: one archive per space (Theatre@41 398 MB, Terry's Factory
  Warehouse 19 MB, Creswell Crags 8 MB, P/L/001 37 MB), of which the
  recordings above are kept, and seven B-format responses that only the
  local tests read (`tests/room/test_rir_decay_to_t1.py`,
  `tests/room/test_rir_edited_end_local.py`,
  `tests/room/test_rir_two_slopes.py`) and that are not committed: the
  first position of P/L/001 (`IR_EigenmikePL001F1_processed_Bformat.wav`)
  and its position L2 (`IR_EigenmikePL001L2_processed_Bformat.wav`),
  Creswell Crags across the water (`3_r_rhcbottom_s_acrosswater.wav`) and
  from the boathouse (`4_r_cragent_s_boathouse2.wav`), the B-format
  response of Terry's Factory Warehouse, whose W channel is the first 11.8 s
  of the committed one (`terrys_warehouse_b_format.wav`), and the third
  and fourth sites of Koli National Park in winter
  (`koli_snow_site3_4way_bformat.wav`, `koli_snow_site4_1way_bformat.wav`, from its
  space's archive of 33 MB; page `?page_id=584`, CC BY 4.0 today and CC
  BY-SA 3.0 in 2019, attributed to www.openairlib.net, Audio Lab,
  University of York, Andrew Chadwick and Simon Shelley).
- Where it goes: `tests/data-local/openair/`.
- Download and check: `python -I tests/data/rir/openair/fetch.py`.
- Rebuild this folder from it, or check it: `python -I
  tests/data/rir/openair/make_extract.py [--check]`.

| File in `tests/data-local/openair/` | SHA-256 |
| :--- | :--- |
| `extracted/PL001/PL001-UoY/PL001-UoY/PL001-bformat/IR_EigenmikePL001F1_processed_Bformat.wav` | `de84ca1199326f9987d328b660d173adefe4df291ce762177f7fba24ad63280b` |
| `extracted/PL001/PL001-UoY/PL001-UoY/PL001-bformat/IR_EigenmikePL001F2_processed_Bformat.wav` | `4f2d04ddf1048133b0c1abcea5ec669ce58ac16a35e6aa44c7e6667055f8e758` |
| `extracted/PL001/PL001-UoY/PL001-UoY/PL001-bformat/IR_EigenmikePL001L2_processed_Bformat.wav` | `88231c58b0e70e86c1f9bc23b7ada6c008f28743f74304fa12cd232e1d0ce24d` |
| `extracted/Theatre41/Theatre41/ESS_20_20000/Sweep_20_to_20000_48000.wav` | `1a96a05839865532b2d5ec7dd2e81bda943f1d70d0eefde17a7fa64925983bc9` |
| `extracted/Theatre41/Theatre41/Individual_IR_Takes/theatre41_C02_bformatIR_48k.wav` | `a42ab7497c651b0a9187ff5b733e0d5ed0f529f2dfe47643ce4ab569f0f17646` |
| `extracted/Theatre41/Theatre41/Room_Sweeps/theatre41_bformat_houseCenter02.wav` | `3379d674e1352a62f91f6bf030bb5347e9fecf52ace6c2c7f4f53cd1b29a1d28` |
| `extracted/creswell-crags/creswell-crags/creswell-crags/b-format/3_r_rhcbottom_s_acrosswater.wav` | `710b4f815a95d5f185412507b35d5613398cf671c6bbcb99663818c7ae90e983` |
| `extracted/creswell-crags/creswell-crags/creswell-crags/b-format/6_r_pinholemouth_s_pinholepath.wav` | `cf7fd03bd2f2d62c93453930bcbfb5d3d2815e3bc224921a31cff2852f4af676` |
| `extracted/creswell-crags/creswell-crags/creswell-crags/b-format/4_r_cragent_s_boathouse2.wav` | `f0dac9bc18add982bd09f548d97658e6459c373a22e0d8c69b0635a13d4fb56b` |
| `extracted/terrys-factory-warehouse/terrys-factory-warehouse/terrys-factory-warehouse/b-format/terrys_warehouse_b_format.wav` | `d6b49f407013d7430df95beb4c3444721474645e62c2e037565c4595cb1dc18a` |
| `extracted/koli-national-park-winter/koli-national-park-winter/koli-national-park-winter/b-format/koli_snow_site3_4way_bformat.wav` | `8cbb8c509640dda21a705189e80d647a50848466299c2b4b6c3727953539749d` |
| `extracted/koli-national-park-winter/koli-national-park-winter/koli-national-park-winter/b-format/koli_snow_site4_1way_bformat.wav` | `3ec942e4e4ca40f7faeac7f304c4bdfcc4a3c07504d20bd7111a70c634cedad4` |
| `extracted/terrys-factory-warehouse/terrys-factory-warehouse/terrys-factory-warehouse/mono/terrys_warehouse_omni.wav` | `2c0f61619e8a66ffa526f6b27bf76773e5896fe43d7408c413abf3a6f7b42cf0` |

## Removal policy

If you are an author or rights holder of one of these spaces and consider
that this redistribution exceeds the intended use, please open an issue or
contact the maintainer (see `CITATION.cff`) and the files will be removed
promptly, together with the checks that read them, their records in
`tests/rir_records.py` (`RECORDS`) and their snapshot in
`snapshots.json`, their rows in `FORMATS` of
`tests/room/test_rir_hazards.py` (which lists every committed WAV) and a
rerun of `python -I tests/data/rir/rirdata.py manifest`.
