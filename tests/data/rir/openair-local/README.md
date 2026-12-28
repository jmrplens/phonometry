# OpenAIR spaces kept locally

Impulse responses of forty-three spaces of the OpenAIR library that are not
committed: three whose licence does not allow it, two whose files are
larger than a committed file may be, Hendrix Hall and St Matthew's Church,
Walsall, whose responses are read only beside those, and R1 Nuclear Reactor
Hall, St. Patrick's Church, Patrington, and York Minster, whose responses,
like one of All Saints North Street, are read only beside OpenAIR's own
tables for them, and six spaces (the T2 Hangar of the Yorkshire Air Museum,
Alcuin College, Clifford's Tower, the Ron Cooke Hub, the Tyndall Bruce
Monument and Saint Lawrence Church, Molenbeek-Wersbeek) read only for the
bands whose decay starts too close to its noise for a valid EDT or T30, and
three more (the Innocent Railway Tunnel, St. Paul's Cathedral and Wheldrake
Wood) read only for bands whose decay has two slopes, or whose first 10 dB no
line stands for, one more response of the Ron Cooke Hub, whose record ends over
its background with digital silence after it, and twenty-four more spaces
whose one response is read only beside OpenAIR's own table for the space.
**None of them is committed**; the tests that
read them skip without them, and in CI they skip by design. They live in
`tests/data-local/openair/`, beside the spaces `tests/data/rir/openair/` is
built from. The general rules for oracle data are in `tests/data/README.md`.

## What this folder contains

| File | Kind | Consumed by |
| :--- | :--- | :--- |
| `fetch.py` | script | downloads and checks the responses below for `tests/room/test_rir_local_consistency.py` (channel W of the B-format files), `tests/room/test_rir_band_sounds_again.py`, `tests/room/test_rir_decay_to_t1.py` and `tests/room/test_rir_openair_other_receivers.py`, and one response of each of thirty-nine spaces, with the table of the thirty-three that publish it as a workbook, for `tests/room/test_rir_openair_tables.py` (those of P/L/001 and Terry's Factory Warehouse are pinned in `tests/data/rir/openair`); fourteen responses of the six spaces from the T2 Hangar to Saint Lawrence Church, and those of the others whose flags turned, for `tests/room/test_rir_decay_range_cells.py`; five responses of the T2 Hangar, Alcuin College and the last three spaces, and those of the others whose decay has two slopes, for `tests/room/test_rir_two_slopes.py`; one more of St. Paul's Cathedral, and one of St. Margaret's Church and that of the Tyndall Bruce Monument, for `tests/room/test_rir_early_line.py`; one more of the Ron Cooke Hub for `tests/room/test_rir_end_over_background.py` |

## Source and authorship

OpenAIR library (www.openairlib.net), Audiolab, University of York; files
served from `https://webfiles.york.ac.uk/OPENAIR/IRs/`.

| Space | Page | Licence, and why not committed |
| :--- | :--- | :--- |
| The Dixon Studio Theatre, University of York | `?page_id=452`, <https://web.archive.org/web/20260610185221/https://www.openair.hosted.york.ac.uk/?page_id=452> | CC BY 4.0 today, CC BY-NC-SA 3.0 on its first archived capture; attribute to www.openairlib.net, Ben Lavin, Darren Robinson, Ya-Hsin Chou, University of York. The noncommercial grant cannot be told apart from the later one for copies in circulation. |
| Usina del Arte Symphony Hall | `?page_id=770`, <https://web.archive.org/web/20260717052204/https://www.openair.hosted.york.ac.uk/?page_id=770> | The page shows a CC BY-SA 3.0 badge beside its CC BY 4.0 line; attribute to www.untref.edu.ar. |
| Live Room, Physics and Electronic Engineering buildings (`LiveRoom_PEEB`) | no page | No licence stated: all rights reserved. |
| St. Margaret's Church, National Centre for Early Music, York | `?page_id=696` | CC BY 4.0 today, CC BY-SA 3.0 in 2019: whole files only, and each B-format response holds 18 MB to 19.4 MB, over the 8 MB a committed file may hold (`tests/data/README.md`). |
| Hendrix Hall (D/L/028, Derwent College), University of York | `?page_id=1346` | CC BY 4.0; kept beside St. Margaret's Church, as the tests that read it read OpenAIR's tables for spaces against responses kept here. |
| The Shrine and Parish Church of All Saints North Street, York | `?page_id=644` | CC BY 4.0 today, CC BY-SA 3.0 on its first archived capture: whole files only, and the B-format response read here holds 16.8 MB, over the 8 MB a committed file may hold; attribute to www.openairlib.net, Gerardo de J. Cabrera Morán, Shuang Feng and Li Yin. The mono response beside it is kept with OpenAIR's table for the space, which its test reads. |
| St Matthew's Church, Walsall | `?page_id=715` | CC BY 4.0 today, CC BY-SA 3.0 on its first archived capture; kept beside the others, for one test that only reads local records. |
| R1 Nuclear Reactor Hall | `?page_id=626` | CC BY 4.0 today, CC BY-SA 3.0 on its first archived capture (whole files only); attribute to www.openairlib.net, Damian T. Murphy. Kept with OpenAIR's table for the space, which its test reads. |
| St. Patrick's Church, Patrington | `?page_id=722` | As R1; attribute to www.openairlib.net, Aglaia Foteinou and Damian T. Murphy. |
| York Minster | `?page_id=797` | As R1; attribute to www.openairlib.net, Damian T. Murphy. |
| T2 Hangar, Yorkshire Air Museum | `?page_id=1274` | CC BY 4.0; kept beside the others, for one test that only reads local records. |
| Alcuin College, University of York | `?page_id=416` | CC BY 4.0 today, CC BY-SA 3.0 in 2019; attribute to www.openairlib.net. Kept as the T2 Hangar. |
| Clifford's Tower, York | `?page_id=1413` | CC BY 4.0; kept as the T2 Hangar. |
| Ron Cooke Hub, University of York | `?page_id=632` | CC BY 4.0; attribute to www.openairlib.net. Kept as the T2 Hangar. |
| Tyndall Bruce Monument | `?page_id=764` | CC BY 4.0 today, CC BY-SA 3.0 in 2019; attribute to www.openairlib.net, Audiolab, University of York, Damian T. Murphy. Kept as the T2 Hangar. |
| Saint Lawrence Church, Molenbeek-Wersbeek | `?page_id=638` | CC BY 4.0 today, public domain on its first archived capture; attribute to www.openairlib.net. Kept as the T2 Hangar. |
| Innocent Railway Tunnel, Edinburgh | `?page_id=525` | CC BY 4.0 today, CC BY-SA 3.0 in 2019; attribute to www.openairlib.net, Andrew Chadwick and Simon Shelley. Kept as the T2 Hangar. |
| St. Paul's Cathedral, London | `?page_id=1516` | CC BY 4.0; the two B-format responses read here hold 23 MB each, over the 8 MB a committed file may hold. |
| Abies Grandis Forest, Wheldrake Wood | `?page_id=1293` | CC BY 4.0; attribute to www.openairlib.net, Sinuo Feng, Frank Stevens, Andrew Chadwick and Richie Cully. Kept as the T2 Hangar. |

Read only beside OpenAIR's table for the space, in
`tests/room/test_rir_openair_tables.py`, whole files of these twenty-four
spaces. Attribute each to www.openairlib.net, Audiolab, University of York, and
to the team the page names:

| Space | Page | Licence today, and on the first archived capture where it was another | Team |
| :--- | :--- | :--- | :--- |
| 1st Baptist Church, Nashville | `?page_id=406` | CC BY 4.0, public domain | not named |
| Theatre@41, York | `?page_id=1543` | CC BY 4.0 | Michael Jordan, Nathaniel Dee, Seán McMillan |
| Creswell Crags | `?page_id=441` | CC BY 4.0, CC BY-SA 3.0 | Francis Stevens, Joe Rees-Jones |
| Elveden Hall, Suffolk | `?page_id=459` | CC BY 4.0, CC BY-NC-ND 3.0 | Matt Rogalsky |
| Falkland Palace Bottle Dungeon | `?page_id=468` | CC BY 4.0, CC BY-SA 3.0 | Damian T. Murphy |
| Falkland Palace Royal Tennis Court | `?page_id=476` | CC BY 4.0, CC BY-SA 3.0 | Damian T. Murphy |
| Gill Heads Mine | `?page_id=494` | CC BY 4.0, CC BY-SA 3.0 | Andrew Chadwick, Simon Shelley |
| Holy Trinity Church, Goodramgate, York | `?page_id=1565` | CC BY 4.0 | Michael Jordan, Nathaniel Dee, Seán McMillan |
| Koli National Park, summer | `?page_id=577` | CC BY 4.0, CC BY-SA 3.0 | Andrew Chadwick, Simon Shelley |
| Koli National Park, winter | `?page_id=584` | CC BY 4.0, CC BY-SA 3.0 | Andrew Chadwick, Simon Shelley |
| Lady Chapel, St Albans Cathedral | `?page_id=595` | CC BY 4.0, CC BY-SA 3.0 | Marcin Gorzel, Gavin Kearney, Aglaia Foteinou, Sorrel Hoare, Simon Shelley |
| Slinky IR (a plucked spring) | `?page_id=652` | CC BY 4.0, CC BY-SA 3.0 | not named |
| Spokane Woman's Club | `?page_id=659` | CC BY 4.0, CC BY 3.0 | James Cadwallader |
| Sports Centre, University of York | `?page_id=665` | CC BY 4.0, CC BY-SA 3.0 | Aglaia Foteinou, Simon Shelley |
| St. George's Episcopal Church | `?page_id=688` | CC BY 4.0, public domain | not named |
| St. Margaret's Church, five-piece band | `?page_id=702` | CC BY 4.0, CC BY-SA 3.0 | Jack Hallybone |
| St. Mary's Abbey (a computer model) | `?page_id=709` | CC BY 4.0, CC BY-SA 3.0 | Steve Oxnard, Damian Murphy |
| St. Patrick's Church, Patrington (a computer model) | `?page_id=729` | CC BY 4.0, CC BY-SA 3.0 | Aglaia Foteinou, Damian T. Murphy |
| Stairway, University of York | `?page_id=678` | CC BY 4.0, CC BY-SA 3.0 | Simon Shelley |
| Terry's Factory Warehouse (the table; its response is in `openair/`) | `?page_id=735` | CC BY-SA 3.0 | not named |
| Terry's Typing Room | `?page_id=740` | CC BY-SA 3.0 | not named |
| Troller's Gill | `?page_id=745` | CC BY 4.0, CC BY-SA 3.0 | Andrew Chadwick, Simon Shelley |
| Tvísöngur Sound Sculpture (a computer model) | `?page_id=752` | CC BY 4.0 | Oliver McIntyre |
| Virtual Membranes (a synthesis) | `?page_id=776` | CC BY 4.0 | Simon Shelley |

Retrieved 2026-12-17; licences read 2026-12-18. The files of R1, All
Saints, St. Patrick's and York Minster were checked against the server
byte for byte on 2026-12-20, and that of Saint Lawrence Church on 2026-12-23.
The thirteen responses of the five spaces above it, and the six read for a
decay of two slopes, were found on the server at the same size that day, and
the files of the twenty-four spaces of the second table on 2026-12-26 and the
response of the Whispering Gallery of St. Paul's Cathedral on 2026-12-27.

## Purpose and scope of use

No per-response value is published; the suite checks the library's
consistency on these rooms. For St. Margaret's Church OpenAIR publishes one
table for the space, which names no response; the suite holds the bands
that move against it (`tests/room/test_rir_band_sounds_again.py`,
`tests/room/test_rir_openair_other_receivers.py`).
For thirty-nine spaces the suite ties OpenAIR's table to the one response it
matches, with chains written from what the tables hold, and holds the library
to the table where the two read the same quantity
(`tests/room/test_rir_openair_tables.py`).
For the six spaces from the T2 Hangar to Saint Lawrence Church it holds
which bands a flag withholds, beside the value of the table for the space
(`tests/room/test_rir_decay_range_cells.py`), and for five responses which
decay times of two slopes a later t1 withholds (`tests/room/test_rir_two_slopes.py`).
For three responses it holds which early decay times are not flagged valid
because no line stands for them and, for that of the Whispering Gallery, the
T20 a resonance beside the band gives its one-third octave at 50 Hz
(`tests/room/test_rir_early_line.py`). **None of the responses is committed.**
**This repository's MIT licence does not cover them.**

## Getting the full set

- Publisher: `https://webfiles.york.ac.uk/OPENAIR/IRs/<space>/`, no
  registration.
- Licence: as above, space by space.
- Files: two responses of each of the first two spaces, three of the Live
  Room, forty-eight of St. Margaret's Church, two of Hendrix Hall and of All
  Saints North Street, one each of St Matthew's Church, R1, St. Patrick's,
  York Minster, Clifford's Tower, the Tyndall Bruce Monument, Saint Lawrence
  Church, the Innocent Railway Tunnel and Wheldrake Wood, two of St. Paul's
  Cathedral and of the T2 Hangar, five of Alcuin College and six of the Ron
  Cooke Hub; one more of the Usina del Arte, of St. Margaret's Church, of the
  Innocent Railway Tunnel, of Wheldrake Wood, of the T2 Hangar and of Alcuin
  College, and one of each space of the second table but Terry's Factory
  Warehouse, for OpenAIR's tables; and the table (`Data Tables/<space>.xlsx`) of
  each of the thirty-three spaces that have one, fetched one by one.
- Where it goes: `tests/data-local/openair/`.
- Download and check: `python -I tests/data/rir/openair-local/fetch.py`
  (`--verify` checks a copy already there).

| File in `tests/data-local/openair/` | SHA-256 |
| :--- | :--- |
| `extracted/LiveRoom_PEEB/B-Format/S1R1_LiveRoom_IR_1.wav` | `7f78c729b373b775b0831ae969bcef00f4f00bbacf0bc8d1273dafacaa3a8836` |
| `extracted/LiveRoom_PEEB/B-Format/S2R1_LiveRoom_IR_1.wav` | `b994a67dc89d3e9a0f4dbb4ee99e70c253dedf0b554e35fce507658d2e9a1a16` |
| `extracted/LiveRoom_PEEB/B-Format/S2R3_LiveRoom_IR_1.wav` | `f8b9722e28b42c539841ea9b4d2178aecab0556f713d320c7ea569628a3b287c` |
| `extracted/dixon-studio-theatre-university-york/dixon-studio-theatre-university-york/dixon-studio-theatre-university-york/b-format/r1_rir_bformat.wav` | `c8291a400c8c46f470dd2960fcaec09d56ac3c5ec3b9fb91059265200fd967e2` |
| `extracted/dixon-studio-theatre-university-york/dixon-studio-theatre-university-york/dixon-studio-theatre-university-york/b-format/r3_rir_bformat.wav` | `6ec536726ced62837d435b20ad6926d4973d5ddd5e222bc1892d1c29ed446011` |
| `extracted/usina-del-arte-symphony-hall/usina-del-arte-symphony-hall/usina-del-arte-symphony-hall/mono/ir_posic2-pb.wav` | `fd9edf5eaebcfea7de855bd866f1dc4ae0fac7d64bcd40f7adf27a9bd6331600` |
| `extracted/usina-del-arte-symphony-hall/usina-del-arte-symphony-hall/usina-del-arte-symphony-hall/mono/ir_stage_-_sfdc.wav` | `63b808070d7d70d22b1606de2a942a719090dd0d5667e457f723daa71410f2de` |
| `extracted/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/b-format/r3_1st_configuration.wav` | `15515a52b5a2f33823e1e5f6e37b331bf8d9bea94ebafa0483bfa578f3632443` |
| `extracted/hendrix-hall/Hendrix-Hall-UoY/Hendrix-Hall-UoY/HH-Bformat/IR_EigenmikeHHR1_processed_Bformat.wav` | `8b5d37456ec23faff9661704c99fc7f5c561038936c817695097d3d9b2246ad3` |
| `extracted/hendrix-hall/Hendrix-Hall-UoY/Hendrix-Hall-UoY/HH-Bformat/IR_EigenmikeHHR2_processed_Bformat.wav` | `84526ce190311b4bfab23c8acad9b38c750d3ac05d5792b6c5fbdf3c24cd0f52` |
| `extracted/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/b-format/r1_1st_configuration.wav` | `6bb25ae9f7cfe1804219eb7e2b4af8803be1e3db5e76b26aa9b5f51f98b3ab98` |
| `extracted/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/b-format/r26_3rd_configuration.wav` | `4f59a34e5bdf5a67b00d7475b6c592f9a55bba1f5357702ee7bb5899decdc4f8` |
| `extracted/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/b-format/r4_3rd_configuration.wav` | `6a3a9da92976547a95252627bc5e01c6a826cf6f4d788181b2148c434316d6b7` |
| `extracted/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/b-format/r9_3rd_configuration.wav` | `80fc1837d37a1f0aeca53f75b9656949918268b9b496e9d28d91e216ae65816a` |
| `extracted/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/b-format/r20_2nd_configuration.wav` | `5a1d80b378ec757b65d7fa612a6230369b68e6fb0c0337fee31475acef72b532` |
| `extracted/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/b-format/r18_1st_configuration.wav` | `5d3ad643edafe0c052b4197971667dbadd936f97b117dfb562beec263d5a681e` |
| `extracted/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/b-format/r26_2nd_configuration.wav` | `0a1139eb5966a7cea7fac7cc9d46e8e390ebceab0bf8a84cd46b783f47c282b3` |
| `extracted/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/b-format/r11_1st_configuration.wav` | `351f91c127bf0798cf3810c9d1de8340f1db8aecb525a661f8986d5a704b5a32` |
| `extracted/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/b-format/r14_1st_configuration.wav` | `991b2b791dbf19deb150b17d25845711ca4cfcff37c15c49d0dc1e3705415248` |
| `extracted/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/b-format/r25_1st_configuration.wav` | `a8ff49bc22577f6b203510ebb1b79ba5dd92c78a17f0300ea583e43fd52a84ac` |
| `extracted/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/b-format/r20_3rd_configuration.wav` | `fbb50c32c826e5f0d3658b02bb327a23252f59292a4c7a966c45c2c03f77c305` |
| `extracted/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/b-format/r20_1st_configuration.wav` | `4b7736fc745845cf4b2e378dd85a7405515ca147325ca9dc23bed94d093e1072` |
| `extracted/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/b-format/r24_1st_configuration.wav` | `19876b2bf76010652f8dcd812aeb61130019ef31c5edca7b400d03cc9a092a6f` |
| `extracted/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/b-format/r2_1st_configuration.wav` | `ec5f45d01753baa93acc9b6691d1723e4b9c06d88760ae1705ba7243c5ba284a` |
| `extracted/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/b-format/r2_3rd_configuration.wav` | `3dd8020b3cca76b11f71ebd207ec8ee585fdb1b0ee1b6426ba7f549c9f14f5ed` |
| `extracted/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/b-format/r12_1st_configuration.wav` | `1b3817fcb89436556ed76fd370d543e79f9d725a3393028fb17cb8a1a340c127` |
| `extracted/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/b-format/r12_2nd_configuration.wav` | `3dc153555da0a88ab1235df9b285d62c38597803d661e791e81715a7acdb6192` |
| `extracted/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/b-format/r15_2nd_configuration.wav` | `c08ca8bed1b7aa5352bfd3c88fad7c180db02fecee205a44caff856b73a042e3` |
| `extracted/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/b-format/r16_3rd_configuration.wav` | `a27b47c15ea0a5b55d4d7896488764eae8ca46587a05e09a21e752afbed94b10` |
| `extracted/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/b-format/r17_2nd_configuration.wav` | `ed497c453399d02abbd7195dd5b5b0f226ebc3277d41da252e3a5fa536f29017` |
| `extracted/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/b-format/r18_2nd_configuration.wav` | `b94e532d4ead6fc0f5f25c1644ee6b56f240ff47e69b55efce54f66af5b97a39` |
| `extracted/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/b-format/r19_2nd_configuration.wav` | `4dd47378a3c606b2d4bb1673bfe0a7c04773c8e603132086b6a384f91ec438eb` |
| `extracted/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/b-format/r19_3rd_configuration.wav` | `db869d99a0d2816fb2b82d0a0072af6d1488d4d9df61c25125d57db6863cd710` |
| `extracted/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/b-format/r1_2nd_configuration.wav` | `6dc62b3a203fa92ebd30d5edb4595502c6363d6eebacd8e26462832d596e3852` |
| `extracted/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/b-format/r25_2nd_configuration.wav` | `6989d001bcc2a2e6ced7f2bc614ce847de83a3334c9b46b05e4b5786289c1b73` |
| `extracted/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/b-format/r6_2nd_configuration.wav` | `05b20b57bb547c7d586f10f82d8cadb1a0b91b72966e0d779e0caf552c84fc79` |
| `extracted/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/b-format/r8_2nd_configuration.wav` | `0bc64537dad0aa4107a06cbab4054f4701088e5f647f7bb166b13fde9316c68b` |
| `extracted/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/b-format/r9_2nd_configuration.wav` | `63d3791f6f20e016cd91937631dc7cff8fc0e8c75d93d9929862203500744e66` |
| `extracted/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/b-format/r3_3rd_configuration.wav` | `0ca626ef07bc46e54d2711afcc2b1a1893ea85d7101eaf03bc0cd7e14553e2d1` |
| `extracted/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/b-format/r4_2nd_configuration.wav` | `10e7f9e1965eec554cad5945ad7e621903e5077b4073c75992b2ca63c7fb246e` |
| `extracted/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/b-format/r5_1st_configuration.wav` | `91eb10e6724d1dd1c4e684670ee29ad8c7b1ca39005d85692c5de7c1115018b2` |
| `extracted/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/b-format/r5_2nd_configuration.wav` | `d1e9291461d34246f2f05a58f21d552756ab89aad0cfcf5612bfe16de2974f15` |
| `extracted/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/b-format/r6_1st_configuration.wav` | `c84468323549d8f833981e6832b65234fc3c92ea810ccf432a7e28b11651c71f` |
| `extracted/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/b-format/r7_1st_configuration.wav` | `3c08a513428648bb235c8364a35189ebd53b2907b7d8b07a4d6409b1a8495b3e` |
| `extracted/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/b-format/r7_2nd_configuration.wav` | `07de42b6465deafaa5c9fbd90475527b65e6728fc1fdb1c086231998fc9614e9` |
| `extracted/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/b-format/r9_1st_configuration.wav` | `67c8995a00d4bfb78e6c73d982be4126b520c2b391d74415df6b4dd1e04d1cca` |
| `extracted/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/b-format/r10_1st_configuration.wav` | `167c799c24be13c5c286511a049e7e5e23165f9e56eb33830d9a24911af756c5` |
| `extracted/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/b-format/r11_3rd_configuration.wav` | `78bc57ed9ec7d2505db3c1ec7a21bb4be3bed3dce051fd29cf8604b849b00fff` |
| `extracted/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/b-format/r13_2nd_configuration.wav` | `72da8403b3ca5acaa3d3130759e275c0c4e2df6446f4cc8174c439e18125b16c` |
| `extracted/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/b-format/r13_3rd_configuration.wav` | `b4583182182266db3eee7c25aa8316382b40480530322245d80bfb7929f997db` |
| `extracted/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/b-format/r15_3rd_configuration.wav` | `a8170225d8d789594fe0f958b4fc13b7891a11cfdc5037808a8e161e5eda1512` |
| `extracted/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/b-format/r16_2nd_configuration.wav` | `008c412d50ddc44143170b1be6bb0f180852b86c485d47dc438be886d18b7136` |
| `extracted/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/b-format/r19_1st_configuration.wav` | `6b8e48defc600029d96193c96c0311bb205b00cdc5d7bce77c5d84abe9b69edb` |
| `extracted/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/b-format/r23_1st_configuration.wav` | `8b4cfdae3d47c1e74216999114b36c8b7f7a5998b4944a973862db0ddd9a48d5` |
| `extracted/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/b-format/r24_3rd_configuration.wav` | `0c63201b190bbfa68747aa0502a09e7d3d4bd6401225610cd30d8fba9ab7fc8d` |
| `extracted/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/b-format/r26_1st_configuration.wav` | `f7747435d475dc9ef83c1b18277337ee20256e20aac8aa0a80840115dfad5ccf` |
| `extracted/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/b-format/r17_3rd_configuration.wav` | `f1ccc866d2a289534ffdc3660b5da386130e8b756ed540fc43007961b7013468` |
| `extracted/shrine-and-parish-church-all-saints-north-street-_/shrine-and-parish-church-all-saints-north-street-_/shrine-and-parish-church-all-saints-north-street-_/b-format/r4_90_bformat.wav` | `0d402d05d52cac9770a9962a8367034a941fa7640dbc227eb87c3f7beb5c3fd0` |
| `extracted/st-matthews-church-walsall/st-matthews-church-walsall/st-matthews-church-walsall/mono/ir_-_location_2_s1_-_r2.wav` | `9d88cf115c2372e065228d82b7eaea35bd430ab15cc7d050c3d605024349ae68` |
| `extracted/r1-nuclear-reactor-hall/r1-nuclear-reactor-hall/r1-nuclear-reactor-hall/b-format/r1_bformat-48k.wav` | `1531ca1b38d00be4615c38da7d0f24b96de5f599f1d7886fd792c665a4cf32e8` |
| `files/r1-nuclear-reactor-hall/Data Tables/r1-nuclear-reactor-hall.xlsx` | `4a17a050d1b31ecf204b93c8d34501164fb0acf2fa6cd058ce3fd4a1a1c4ff7d` |
| `extracted/shrine-and-parish-church-all-saints-north-street-_/shrine-and-parish-church-all-saints-north-street-_/shrine-and-parish-church-all-saints-north-street-_/mono/r1.wav` | `67fb914052c087e6a76e126824b8cb7e09678f6e1a8c771be77ab5cf2bfe0747` |
| `files/shrine-and-parish-church-all-saints-north-street-_/Data Tables/shrine-and-parish-church-all-saints-north-street-_.xlsx` | `fa2b69f5a5a74697779517b9fb1497f70d2e70a905542058df97aca3bc7acc8a` |
| `extracted/st-patricks-church-patrington/st-patricks-church-patrington/st-patricks-church-patrington/b-format/soundfield_s1r1.wav` | `fb680ed6f61bc6d624335397fae60dfc92746a9c35b73c57734585886bd64aa9` |
| `files/st-patricks-church-patrington/Data Tables/st-patricks-church-patrington.xlsx` | `1715d439c248c915210584e2f040fd86565308d753109bbc6f1ad963f8392748` |
| `extracted/york-minster/york-minster/york-minster/b-format/minster1_bformat_48k.wav` | `3c5b080d2bbbb37432ebc41de851af76f720e0df2e4707f9c6664fc9d53542b3` |
| `files/york-minster/Data Tables/york-minster.xlsx` | `33845482aeede19205aa31d51724f5a1f94ac54ca7c1bfecf178bc7d37f31e46` |
| `extracted/air-museum/air-museum/b-format/AM_spist_S3R1.wav` | `be78799d524ac86871b6fd2a0650482f1281078d3163200741d96fc156e88afb` |
| `extracted/air-museum/air-museum/b-format/AR_bformat_S1R1_4.wav` | `e9127dd956426c227746bd62f4c46af3642867360b47f004fb93eb872af6d263` |
| `extracted/alcuin-college-university-york/alcuin-college-university-york/alcuin-college-university-york/b-format/alcuin_s4r1_bformat.wav` | `41dde05ceb9bde56b39d2febc3ef3577a0d3df63ea31552c9e70b7d81b52766d` |
| `extracted/alcuin-college-university-york/alcuin-college-university-york/alcuin-college-university-york/b-format/s1r3_spist_bform.wav` | `24479f9e1d8e76eebf310a84f3882935d52dd25bc9ab96b659e8dcfa9583cefa` |
| `extracted/alcuin-college-university-york/alcuin-college-university-york/alcuin-college-university-york/b-format/s3r1_spist_bform.wav` | `693440e7a29889b4b99efcd6de8bc02699f99f9d1b1314660f350335d392a33b` |
| `extracted/alcuin-college-university-york/alcuin-college-university-york/alcuin-college-university-york/b-format/s4r1_spist_bform.wav` | `82230d42ca291bbcfee3aec5caecf1d02bfe4ec0d750bae50ba73a4028b0e15c` |
| `extracted/alcuin-college-university-york/alcuin-college-university-york/alcuin-college-university-york/b-format/s4r2_spist_bform.wav` | `fd700288d699f72345aabf944c66e48d00e4e8746c5c6939e63147093aba51ea` |
| `extracted/cliffords-tower/clifford-tower/clifford-tower-IR-Bformat/clifford_tower_S1R1_Bformat.wav` | `63595813718e78258f1aa8483dc0e02f3ad2319e472d87a90ed913e09fe92826` |
| `extracted/ron-cooke-hub-university-york/ron-cooke-hub-university-york/ron-cooke-hub-university-york/b-format/fsfr.wav` | `3402aef6467661da00a651c99805979b9578d66d64870ec8f843510390553f47` |
| `extracted/ron-cooke-hub-university-york/ron-cooke-hub-university-york/ron-cooke-hub-university-york/b-format/fssr.wav` | `52b6e01d0d2e4359d24a76d2bc33755d8c84a049c0c76bfc4a4fa0e5b1c34584` |
| `extracted/ron-cooke-hub-university-york/ron-cooke-hub-university-york/ron-cooke-hub-university-york/b-format/fstr.wav` | `45894d452b47e22f82c2586b6af16b66d38c00e8088215fd5487599a9aa39faf` |
| `extracted/ron-cooke-hub-university-york/ron-cooke-hub-university-york/ron-cooke-hub-university-york/b-format/ssfr.wav` | `5efdd4b0e54a65b12bc281403fa557ca8a7d187a6428da54e92090b51457abb5` |
| `extracted/ron-cooke-hub-university-york/ron-cooke-hub-university-york/ron-cooke-hub-university-york/b-format/sssr.wav` | `756ad39675a197fd52a206b1a47352f57ebc97f8abe52fe1839d232f54a7cca6` |
| `extracted/ron-cooke-hub-university-york/ron-cooke-hub-university-york/ron-cooke-hub-university-york/b-format/tsfthr.wav` | `0049ababf3530eab8c05e9ab366233ee68330a11aad302f177b057f35a3e300c` |
| `extracted/ron-cooke-hub-university-york/ron-cooke-hub-university-york/ron-cooke-hub-university-york/b-format/tstr_ir.wav` | `b483b4c14f3f62cf9b417acdecc1ba3930ca6c72f99522393fe9bac11edf2838` |
| `extracted/tyndall-bruce-monument/tyndall-bruce-monument/tyndall-bruce-monument/b-format/tyndall_bruce_b_format.wav` | `7466e3792792dad698bf840285a69cea11cdf8aeefb6b02db63541e1d6bb200b` |
| `extracted/saint-lawrence-church-molenbeek-wersbeek-belgium/saint-lawrence-church-molenbeek-wersbeek-belgium/saint-lawrence-church-molenbeek-wersbeek-belgium/stereo/ir_church_saint-laurentius_molenbeek_bekkevoort_belgium.wav` | `c2139088eea63e076bb905db30800d5600435b5dbdac9dc58241d5fa9277e6e4` |
| `extracted/innocent-railway-tunnel/innocent-railway-tunnel/innocent-railway-tunnel/b-format/tunnel_entrance_b_1way_bformat.wav` | `9717ae8dea8a5985870a7341d31e3c01c97ea127b40834b0075b8b918089626b` |
| `extracted/st-pauls-cathedral/st-pauls-cathedral/b-format/bformat_P4T1 - S Choir R Choir .wav` | `f514b88452072f68d800d04e3a6a8cf2f7e43f4d5b852ab00b1db05ed2c13cee` |
| `extracted/st-pauls-cathedral/st-pauls-cathedral/b-format/bformat_P7T1 - WG Facing (33).wav` | `ccd25b5c43e4c6f4d5d45ddc1501ff4297a31ab3bb812a17d8caebfdf19ed1c2` |
| `extracted/wheldrake-wood/Forest-in-WheldrakeWood/Forest-in-WheldrakeWood/IR_M30/S2R1_M30.wav` | `448b321ecfc6098c5dc48032639b4fe69f351face224b2c768ca6f3ffdf044bc` |
| `extracted/1st-baptist-nashville/1st-baptist-nashville/1st-baptist-nashville/stereo/1st_baptist_nashville_balcony.wav` | `2fb3f2fb3ec5a9db2e27428b7fd96ed14b28688073390ac099b08d57828584c8` |
| `files/1st-baptist-nashville/Data Tables/1st-baptist-nashville.xlsx` | `66a2d6859d7eb17b9882948a3a3cfdf276bbacecf6dd85f82efb7452dd565b85` |
| `extracted/Theatre41/Theatre41/Averaged_Theatre41_IRs/theatre41_CenterAVG_32_48.wav` | `90ff0f2efdfde67436b3b6cf050a063f15c420c4d41433cf633cba8116b3e9ef` |
| `extracted/air-museum/air-museum/b-format/AR_bformat_S1R1_1.wav` | `2de5e6472f1d8741e1b16cbec8e1815114310c3fff9a7b34aad65efabfa70e29` |
| `extracted/alcuin-college-university-york/alcuin-college-university-york/alcuin-college-university-york/b-format/alcuin_s1r1_bformat.wav` | `8318d5d77a2fb8b806a62be06fdf7bb1018b12a87e95d95f6890a7a1e4297935` |
| `files/alcuin-college-university-york/Data Tables/alcuin-college-university-york.xlsx` | `6332cc4a6641391e66e709e87b18c3d1ca59d24d0cbb06c1d1c7f945a1c99936` |
| `extracted/creswell-crags/creswell-crags/creswell-crags/b-format/1_s_mainlevel_r_mainlevel2.wav` | `1ac38337fcfa98a9c5bc35a93821f8c60e66e0fffa3b9ccb8e1665713268dda9` |
| `files/creswell-crags/Data Tables/creswell-crags.xlsx` | `5cef27a43b62ab5a740377b18adb27de94dd69868a17df0c993fe0a34b83d5cd` |
| `files/dixon-studio-theatre-university-york/Data Tables/dixon-studio-theatre-university-york.xlsx` | `82f29e3eeb3819627c7107bf252d6372d852df6007a43cf8d447c20f1cd7c70b` |
| `extracted/elveden-hall-suffolk-england/elveden-hall-suffolk-england/elveden-hall-suffolk-england/stereo/1a_marble_hall.wav` | `951b9c4dcac29421787211cb99ba75c8e792d7727f63dc4579755f70f5bad000` |
| `files/elveden-hall-suffolk-england/Data Tables/elveden-hall-suffolk-england.xlsx` | `3a3266213a3cb7ac2ca6ebe6db108867ff816b5561c0e7256cdf6e4b594758fd` |
| `extracted/falkland-palace-bottle-dungeon/falkland-palace-bottle-dungeon/falkland-palace-bottle-dungeon/b-format/bottledungeon1_sf_edited.wav` | `af72968f633060f6acf96252f760ce461121c02412c532f83d342e2ecfa0f775` |
| `files/falkland-palace-bottle-dungeon/Data Tables/falkland-palace-bottle-dungeon.xlsx` | `064e189b0f23a85b85c908d2560ee2f30057d7eef0fb3ffc5be009fd966eda97` |
| `extracted/falkland-palace-royal-tennis-court/falkland-palace-royal-tennis-court/falkland-palace-royal-tennis-court/b-format/falkland_tennis_court_b_format.wav` | `9b27aca70fbedd328f8c6a9ecd81efaebad5b4d45176b6517186c1d6672a17de` |
| `files/falkland-palace-royal-tennis-court/Data Tables/falkland-palace-royal-tennis-court.xlsx` | `8c3d10af4dba3fd1eb7f08a4f379b84b9e43994b949ab00ba648b02f6a03f457` |
| `extracted/gill-heads-mine/gill-heads-mine/gill-heads-mine/b-format/mine_site2_2way_bformat.wav` | `172ce09fcc0135e748aa7aa093f0b89bb96352f3457d7d9ef3790837ebde8b17` |
| `files/gill-heads-mine/Data Tables/gill-heads-mine.xlsx` | `923394bd2f19a61ac7bd1899071dbcb6191f323663f093b4a7640e979dc75dee` |
| `extracted/holy-trinity-church/Holy_Trinity_Goodramgate/IRs_AVG/AVG_bformat_IR_holyTp1_32_48.wav` | `0b06eb96db59389b52a52c92a84779293fbe4c9235dd5985dbfdf58d66807221` |
| `extracted/innocent-railway-tunnel/innocent-railway-tunnel/innocent-railway-tunnel/b-format/tunnel_entrance_f_1way_bformat.wav` | `88449aa30df71ffa41e91b2790f8f1f3cc337b2b9eb4aae8f7f6b2bfcf880a96` |
| `files/innocent-railway-tunnel/Data Tables/innocent-railway-tunnel.xlsx` | `6819c58a643a553342c4c15518991f84890f8e5518695cbb7640c31779615240` |
| `extracted/koli-national-park-summer/koli-national-park-summer/koli-national-park-summer/b-format/koli_summer_site1_4way_bformat.wav` | `5f137751ecadcdc5fa1680c259c19c97a698ba51373e75a11ed65ea563090fc2` |
| `files/koli-national-park-summer/Data Tables/koli-national-park-summer.xlsx` | `e1de149178f1f5d0d53c06decf1bd7d9ab592c729d1c57a8161be0d16226619f` |
| `extracted/koli-national-park-winter/koli-national-park-winter/koli-national-park-winter/b-format/koli_snow_site1_4way_bformat.wav` | `35c448f4193cd51d003d89f9707fbcefcc2ebecb9443230b5014f78db1849d78` |
| `files/koli-national-park-winter/Data Tables/koli-national-park-winter.xlsx` | `ff146830beca1679f154fadd0c50cb17f0b6c8569b2dc5fc42411bce44078a51` |
| `extracted/lady-chapel-st-albans-cathedral/lady-chapel-st-albans-cathedral/lady-chapel-st-albans-cathedral/b-format/stalbans_a_wxyz.wav` | `fb80483d70473109cd687498bbd1ab69e5ab267935bf2a23461d908ca59b5435` |
| `files/lady-chapel-st-albans-cathedral/Data Tables/lady-chapel-st-albans-cathedral.xlsx` | `bba65174e9d2f992abde8a99e8b9ae20d93b855eb0a0b3f0883d3ff19dbe2d56` |
| `files/saint-lawrence-church-molenbeek-wersbeek-belgium/Data Tables/saint-lawrence-church-molenbeek-wersbeek-belgium.xlsx` | `47c646cf0f244fca90c6bf8346e335b6818e2ea415698137cb06021184be9e39` |
| `extracted/slinky-ir/slinky-ir/slinky-ir/mono/slinky_ir.wav` | `cad790a7e990d789623af4573c668cdf21f6c9099a2b1636747d5a08c30895c8` |
| `files/slinky-ir/Data Tables/slinky-ir.xlsx` | `a7726a1243ee0761577c05feb5ebddb8798aabda53f2aaee1590965639e8ed64` |
| `extracted/spokane-womans-club/spokane-womans-club/spokane-womans-club/stereo/spokane_womans_club_ir.wav` | `75414f9e4ca34839f809932f877c82ea46363502ca6e291360afe551fb9e0c90` |
| `files/spokane-womans-club/Data Tables/spokane-womans-club.xlsx` | `6f634160ca81b068cea40795b6abd94397bb00cf6116c8c806dff54812532a5c` |
| `extracted/sports-centre-university-york/sports-centre-university-york/sports-centre-university-york/mono/sportscentre_cardioid.wav` | `4557925f826ad628a88a0686b3ff427efb5316139b604e20253d5d831b98b5c6` |
| `files/sports-centre-university-york/Data Tables/sports-centre-university-york.xlsx` | `39859e18640f9ed71d5a96fa056e0cea681bc2226c4f40e401bbcf3cf2bd744c` |
| `extracted/st-georges-episcopal-church/st-georges-episcopal-church/st-georges-episcopal-church/stereo/st_georges_far.wav` | `52be0b9341433365626449fcf1ad2ad4f366c7b0820267d41f5b555047eaf5f7` |
| `files/st-georges-episcopal-church/Data Tables/st-georges-episcopal-church.xlsx` | `16f15021be3896bbca49aa7477227058e75955f0e58ce2f3414aa36633d4b5e8` |
| `extracted/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/st-margarets-church-national-centre-early-music/b-format/r17_1st_configuration.wav` | `0f3bd6b69ecb5b8dff5df158954435fa2a4b1a6aea35fbb79a150906bd2faf75` |
| `files/st-margarets-church-national-centre-early-music/Data Tables/st-margarets-church-national-centre-early-music.xlsx` | `327e92c4dee99a57e8a41c78b2a74c3b7da96a8dc45c464736b1d6423047aae0` |
| `extracted/st-margarets-church-ncem-5-piece-band-spatial-measurements/st-margarets-church-ncem-5-piece-band-spatial-measurements/st-margarets-church-ncem-5-piece-band-spatial-measurements/stereo/5_nt1_r.wav` | `ceb4d40dafc5e0c295916bd651acb60d768a996fea14dbf80a1b8fd01e22b94c` |
| `files/st-margarets-church-ncem-5-piece-band-spatial-measurements/Data Tables/st-margarets-church-ncem-5-piece-band-spatial-measurements.xlsx` | `b86f6073228b0dee8fed48c7d5cbcaff31eed42c1f5196170e4c1f327da8cb73` |
| `extracted/st-marys-abbey-reconstruction/st-marys-abbey-reconstruction/st-marys-abbey-reconstruction/b-format/phase2_bformat.wav` | `bbacd8647f618c75e39a222fed22b4a052d262a2469cb139c812665fa8a36bcc` |
| `files/st-marys-abbey-reconstruction/Data Tables/st-marys-abbey-reconstruction.xlsx` | `9e1d30bf12fdc551379809fa13d8f5783515d39fbcfedad24e5e4530abb9f781` |
| `extracted/st-patricks-church-patrington-model/st-patricks-church-patrington-model/st-patricks-church-patrington-model/b-format/stpatricks_s1r1.wav` | `b55c62a992d7ca35411ea1e57bf323afccc25e5f36ff56311cf0d0e507958572` |
| `files/st-patricks-church-patrington-model/Data Tables/st-patricks-church-patrington-model.xlsx` | `f4e839284c06284c42c64aa5327a90237909ac5b88f1dc223e000069647cce08` |
| `extracted/stairway-university-york/stairway-university-york/stairway-university-york/stereo/stairwell_ortf.wav` | `d2a405f0c22091731495845462fc5545b0551b7821598235f40895f4e353cbce` |
| `files/stairway-university-york/Data Tables/stairway-university-york.xlsx` | `8511ee7bdf6dce2986877d9f290eb03a2a416f1add1e7624b50341df9375b05f` |
| `files/terrys-factory-warehouse/Data Tables/terrys-factory-warehouse.xlsx` | `2119d9eeb0a89050c53734b188c080e7986b8dd5f257d0441dcd8e165d23c162` |
| `extracted/terrys-typing-room/terrys-typing-room/terrys-typing-room/b-format/terrys_typing_b_format.wav` | `507c939f39f7398d0bcfd5414a9664d536d7385a8bb95a4469b85141cbe5a2f6` |
| `files/terrys-typing-room/Data Tables/terrys-typing-room.xlsx` | `10e40bb1b21f29c0bfeb3999a4127b3fdeb94bfd359aa1a0565fb1f8728a7f51` |
| `extracted/trollers-gill/trollers-gill/trollers-gill/b-format/dales_site2_4way_bformat.wav` | `32b7960e98e3ae5f7f67f29e2e493029374b94da77fc8e6100570c9fa7157de0` |
| `files/trollers-gill/Data Tables/trollers-gill.xlsx` | `b2acfe76911cafe5a4f76adcb537bc4bfcdbeeaebde0b2ee8644192f2b557468` |
| `extracted/tvisongur-sound-sculpture-iceland-model/tvisongur-sound-sculpture-iceland-model/tvisongur-sound-sculpture-iceland-model/stereo/source1domefareceiver4domedobinaural.wav` | `34fb9f297232ec913962ac330d85a30ed8a95bd04400886bea534ee4d27a5fa0` |
| `files/tvisongur-sound-sculpture-iceland-model/Data Tables/tvisongur-sound-sculpture-iceland-model.xlsx` | `dd8f00c9dd729a47f4140963d4320d6d69189d06c75131780df263b56380956b` |
| `files/tyndall-bruce-monument/Data Tables/tyndall-bruce-monument.xlsx` | `18b3f62d2be928380491a7637c67369f97136f9101282ef8ef471cc737cb2d8f` |
| `extracted/usina-del-arte-symphony-hall/usina-del-arte-symphony-hall/usina-del-arte-symphony-hall/stereo/usina_main_s1_p5.wav` | `8368cee92e3c27fb0cf246ad0bad0a4a79520d10b8084e20b47c0de4e1872a4d` |
| `files/usina-del-arte-symphony-hall/Data Tables/usina-del-arte-symphony-hall.xlsx` | `db1e31633e24087c30baa84998de806898937853598775c86bcf91d1cbf6e6d0` |
| `extracted/virtual-membranes/virtual-membranes/virtual-membranes/mono/circularoutput.wav` | `7aa967113bdecd878d361ff75369bfbbe97734964fa79758ee38138947612bde` |
| `files/virtual-membranes/Data Tables/virtual-membranes.xlsx` | `fafcc75c40a1030524c796b3e853c840d4637d35d327b4bdb79738796e9c37b5` |
| `extracted/wheldrake-wood/Forest-in-WheldrakeWood/Forest-in-WheldrakeWood/IR_M30/S1R2_M30.wav` | `aa7a8c86f3838ad030a5a050b279fa8a2882217153727bc3cb334776f3bfcc81` |

## Removal policy

Nothing of these spaces is committed. Should their rights holders object to
the fetch script, please open an issue or contact the maintainer (see
`CITATION.cff`) and it will be removed with the tests that use it.
