#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Rebuild ``tests/data/rir/openair`` from four spaces of the OpenAIR library.

OpenAIR (Audiolab, University of York) states the licence of each space at
the foot of its page, today CC BY 4.0 for all four kept here. Two spaces have
been CC BY 4.0 since the first archived capture of their page (tier A, an
extract is committed where whole channels suffice); two were relicensed from
CC BY-SA 3.0 (tier B, whole files only, byte for byte):

- ``theatre41/`` (tier A): the exponential sweep the space was measured with
  (``Sweep_20_to_20000_48000.wav``, 20 Hz to 20 kHz over 15.2 s, 24-bit), the
  W channel of a raw B-format take of that sweep in the room
  (``houseCenter02_W.wav``) and the W channel of the authors' impulse
  response of the same take (``C02_W.wav``);
- ``terrys-factory-warehouse/`` (tier B): an omnidirectional response of
  22.7 s whose decay runs into a plateau of noise and then a fade;
- ``creswell-crags/`` (tier B): a four-channel B-format response, 96 kHz,
  16-bit, 1 s long, faded while the decay goes on;
- ``pl001/`` (tier A): the W channel of a B-format response, faded while the
  decay goes on.

None of these spaces publishes room parameters the suite can hold the library
to; they are regression records, and the Theatre@41 files a consistency check
of ``impulse_response``.

    python -I tests/data/rir/openair/make_extract.py [--check] [deposit]
"""

from __future__ import annotations

import pathlib
import sys

_PATH = str(pathlib.Path(__file__).resolve().parent.parent)
if _PATH not in sys.path:
    sys.path.insert(0, _PATH)

import rirdata

_THEATRE = "extracted/Theatre41/Theatre41/{}"

COLLECTION = rirdata.Collection(
    folder="openair",
    directory="openair",
    licence="CC-BY-4.0",
    recordings=(
        rirdata.Recording(
            "theatre41/Sweep_20_to_20000_48000.wav",
            _THEATRE.format("ESS_20_20000/Sweep_20_to_20000_48000.wav"),
            "1a96a05839865532b2d5ec7dd2e81bda943f1d70d0eefde17a7fa64925983bc9",
            "copy",
            "CC-BY-4.0",
            tier="A",
        ),
        rirdata.Recording(
            "theatre41/houseCenter02_W.wav",
            _THEATRE.format("Room_Sweeps/theatre41_bformat_houseCenter02.wav"),
            "3379d674e1352a62f91f6bf030bb5347e9fecf52ace6c2c7f4f53cd1b29a1d28",
            "extract",
            "CC-BY-4.0",
            channels=(0,),
            tier="A",
        ),
        rirdata.Recording(
            "theatre41/C02_W.wav",
            _THEATRE.format("Individual_IR_Takes/theatre41_C02_bformatIR_48k.wav"),
            "a42ab7497c651b0a9187ff5b733e0d5ed0f529f2dfe47643ce4ab569f0f17646",
            "extract",
            "CC-BY-4.0",
            channels=(0,),
            tier="A",
        ),
        rirdata.Recording(
            "terrys-factory-warehouse/terrys_warehouse_omni.wav",
            "extracted/terrys-factory-warehouse/terrys-factory-warehouse/"
            "terrys-factory-warehouse/mono/terrys_warehouse_omni.wav",
            "2c0f61619e8a66ffa526f6b27bf76773e5896fe43d7408c413abf3a6f7b42cf0",
            "copy",
            "CC-BY-4.0",
            tier="B",
        ),
        rirdata.Recording(
            "creswell-crags/6_r_pinholemouth_s_pinholepath.wav",
            "extracted/creswell-crags/creswell-crags/creswell-crags/b-format/"
            "6_r_pinholemouth_s_pinholepath.wav",
            "cf7fd03bd2f2d62c93453930bcbfb5d3d2815e3bc224921a31cff2852f4af676",
            "copy",
            "CC-BY-4.0",
            tier="B",
        ),
        rirdata.Recording(
            "pl001/PL001F2_W.wav",
            "extracted/PL001/PL001-UoY/PL001-UoY/PL001-bformat/"
            "IR_EigenmikePL001F2_processed_Bformat.wav",
            "4f2d04ddf1048133b0c1abcea5ec669ce58ac16a35e6aa44c7e6667055f8e758",
            "extract",
            "CC-BY-4.0",
            channels=(0,),
            tier="A",
        ),
    ),
    tables={
        # Read by the local tests, not committed: the B-format responses of
        # the first position of P/L/001, of Creswell Crags across the water
        # and from the boathouse, of the fourth site of Koli National Park
        # in winter and of Terry's Factory Warehouse, whose W channel is the
        # committed omnidirectional response before its gate.
        "extracted/PL001/PL001-UoY/PL001-UoY/PL001-bformat/"
        "IR_EigenmikePL001F1_processed_Bformat.wav": (
            "de84ca1199326f9987d328b660d173adefe4df291ce762177f7fba24ad63280b"
        ),
        "extracted/creswell-crags/creswell-crags/creswell-crags/b-format/"
        "3_r_rhcbottom_s_acrosswater.wav": (
            "710b4f815a95d5f185412507b35d5613398cf671c6bbcb99663818c7ae90e983"
        ),
        "extracted/creswell-crags/creswell-crags/creswell-crags/b-format/"
        "4_r_cragent_s_boathouse2.wav": (
            "f0dac9bc18add982bd09f548d97658e6459c373a22e0d8c69b0635a13d4fb56b"
        ),
        "extracted/terrys-factory-warehouse/terrys-factory-warehouse/"
        "terrys-factory-warehouse/b-format/terrys_warehouse_b_format.wav": (
            "d6b49f407013d7430df95beb4c3444721474645e62c2e037565c4595cb1dc18a"
        ),
        "extracted/koli-national-park-winter/koli-national-park-winter/"
        "koli-national-park-winter/b-format/koli_snow_site4_1way_bformat.wav": (
            "3ec942e4e4ca40f7faeac7f304c4bdfcc4a3c07504d20bd7111a70c634cedad4"
        ),
        # A second position of P/L/001 and the third site of Koli National
        # Park, whose decays have two slopes.
        "extracted/PL001/PL001-UoY/PL001-UoY/PL001-bformat/"
        "IR_EigenmikePL001L2_processed_Bformat.wav": (
            "88231c58b0e70e86c1f9bc23b7ada6c008f28743f74304fa12cd232e1d0ce24d"
        ),
        "extracted/koli-national-park-winter/koli-national-park-winter/"
        "koli-national-park-winter/b-format/koli_snow_site3_4way_bformat.wav": (
            "8cbb8c509640dda21a705189e80d647a50848466299c2b4b6c3727953539749d"
        ),
    },
)

if __name__ == "__main__":
    raise SystemExit(rirdata.main_extract(COLLECTION))
