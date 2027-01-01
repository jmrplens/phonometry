#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Measured responses that may not be committed, checked where they are at hand.

BBC Maida Vale (licence in doubt), the C4DM Great Hall and Octagon (CC BY-NC-SA
4.0), 3D-MARCo (CC BY-NC 3.0), the Ely Lady Chapel (CC BY-NC-SA 4.0 in the
deposit's own licence file), forty-two OpenAIR spaces (most of them beside
OpenAIR's own table for the space, the others for the flags of their decay
times or beside a committed response), and the MIT IR Survey (no licence): each
folder of ``tests/data/rir`` says where to get them and pins every file read
here by its SHA-256. None of their authors
printed values and named the response they belong to, so the checks are the
library's own consistency on real rooms: the advisories each response raises
(measured on main, so a change is seen), D50 within [0, 1],
C50 = 10 lg(D50 / (1 - D50)) to rounding, decay times positive, and T30
within 1.5 T20 where both are valid, the stated exceptions apart.

Without the full set each test skips and its reason says where to get it;
in CI they skip by design.
"""

from __future__ import annotations

import functools
from typing import TYPE_CHECKING

import numpy as np
import oracle_data
import pytest
import rir_records

if TYPE_CHECKING:
    from phonometry import room

pytestmark = pytest.mark.xdist_group("rir-local")

_TAIL = "RoomAcousticsWarning: The # Hz band decays # dB before its noise floor or the end of the record"
_UNTAILED = (
    "RoomAcousticsWarning: The # Hz band decays # dB before the end of the record"
)
_NO_DECAY = "RoomAcousticsWarning: No decay could be told from the background noise in the # Hz band"
_OWN_SOUND = "RoomAcousticsWarning: No decay could be told in the # Hz band"
_ONSET = "RoomAcousticsWarning: The start of the direct sound could not be told from the background"
_SHORT = "RoomAcousticsWarning: T# in the # Hz band is # s"
_EARLY = "RoomAcousticsWarning: Ts in the # Hz band is # ms"
_AGAIN = "RoomAcousticsWarning: The response sounds again # s after its direct sound"
_ENDS_IN_IT = "RoomAcousticsWarning: The # Hz band ends in a later sound"
_RISES = "RoomAcousticsWarning: The # Hz band rises to the level it ends at from a stretch it holds lower"
_EDITED = "RoomAcousticsWarning: The record ends under the background its decay met"
_BAND_AGAIN = "RoomAcousticsWarning: The # Hz band sounds again before its decay meets its background"

_CUTS = (
    "RoomAcousticsWarning: The {} Hz band holds too little beside the rest of the "
    "response to read {}"
)

#: Each response, its set, and the advisories the library raises on it over
#: the third octaves 100 Hz to 5 kHz (channel 0: W of the B-format files).
RESPONSES: dict[str, tuple[oracle_data.LocalDataset, tuple[str, ...]]] = {
    **{
        f"MV5/AS3/AS3/Reference Lav/MV5_AS3_Ref_Lav_R_{p}_S_PA-06.wav": (
            oracle_data.RIR_BBC_MAIDA_VALE,
            (),
        )
        for p in ("PA-04", "PA-05", "PA-3A", "PA-7B")
    },
    "greathall/Omni/x00y00.wav": (oracle_data.RIR_C4DM, (_NO_DECAY,)),
    # Four that end over the background they hold before their direct sound,
    # with a band that rises to that end and is read before it
    # (tests/room/test_rir_end_over_background.py).
    "greathall/Omni/x04y11.wav": (oracle_data.RIR_C4DM, (_RISES,)),
    "greathall/Omni/x07y02.wav": (oracle_data.RIR_C4DM, (_TAIL, _RISES)),
    "greathall/Omni/x07y04.wav": (oracle_data.RIR_C4DM, (_OWN_SOUND, _TAIL, _RISES)),
    "greathall/Omni/x09y00.wav": (oracle_data.RIR_C4DM, (_RISES,)),
    "greathall/Omni/x05y10.wav": (
        oracle_data.RIR_C4DM,
        (_NO_DECAY, _ENDS_IN_IT, _AGAIN),
    ),
    # Its lowest band with no decay line ends in a sound of its own, more
    # than 10 dB over what it holds before the direct sound
    # (tests/room/test_rir_decay_to_t1.py).
    "greathall/Omni/x05y11.wav": (
        oracle_data.RIR_C4DM,
        (_OWN_SOUND, _ENDS_IN_IT, _AGAIN),
    ),
    # Five more whose 158 Hz one-third octave ends in the later sound, and is
    # read as the record cut before it (tests/room/test_rir_decay_to_t1.py).
    "greathall/Omni/x07y10.wav": (
        oracle_data.RIR_C4DM,
        (_OWN_SOUND, _ENDS_IN_IT, _AGAIN),
    ),
    "greathall/Omni/x08y08.wav": (
        oracle_data.RIR_C4DM,
        (_NO_DECAY, _ENDS_IN_IT, _AGAIN),
    ),
    "octagon/Omni/x04y12.wav": (
        oracle_data.RIR_C4DM,
        (_NO_DECAY, _ENDS_IN_IT, _AGAIN),
    ),
    "octagon/Omni/x06y08.wav": (oracle_data.RIR_C4DM, (_NO_DECAY, _ENDS_IN_IT, _AGAIN)),
    "octagon/Omni/x09y10.wav": (
        oracle_data.RIR_C4DM,
        (_OWN_SOUND, _ENDS_IN_IT, _AGAIN),
    ),
    # A third that decays under 15 dB with no noise met, read with no tail.
    "greathall/Omni/x06y06.wav": (oracle_data.RIR_C4DM, (_NO_DECAY, _UNTAILED)),
    "octagon/Omni/x00y00.wav": (oracle_data.RIR_C4DM, (_NO_DECAY,)),
    "octagon/Omni/x06y06.wav": (oracle_data.RIR_C4DM, (_NO_DECAY,)),
    "3D-MARCo Impulse Responses/07_Speaker_0deg_3m/0deg_021_2LCube_3_FC.wav": (
        oracle_data.RIR_3D_MARCO,
        (),
    ),
    "3D-MARCo Impulse Responses/01_Speaker_+90deg_3m/+90deg_021_2LCube_3_FC.wav": (
        oracle_data.RIR_3D_MARCO,
        (),
    ),
    "CA-PUB-EC-LC-DataSet-v1.0/CA-MRIR-EC-LC/MRIR_EC_S0_DO_Sw_R01_Bformat.wav": (
        oracle_data.RIR_ELY,
        (),
    ),
    # Three more microphones of the hall, a third position of the chapel and,
    # below, four rooms of the survey with a band whose noise, or whose slower
    # part, moves its t1 (tests/room/test_rir_two_slopes.py).
    "3D-MARCo Impulse Responses/06_Speaker_+15deg_4m/+15deg_031_DeccaCuboid_4_RL.wav": (
        oracle_data.RIR_3D_MARCO,
        (),
    ),
    "3D-MARCo Impulse Responses/06_Speaker_+15deg_4m/"
    "+15deg_035_DeccaCuboid_8_RLh_2m.wav": (oracle_data.RIR_3D_MARCO, ()),
    "3D-MARCo Impulse Responses/09_Speaker_-30deg_3m/-30deg_020_2LCube_2_FR.wav": (
        oracle_data.RIR_3D_MARCO,
        (),
    ),
    # The two ears of its dummy head (tests/room/test_cut_ears.py).
    **{
        f"3D-MARCo Impulse Responses/08_Speaker_-15deg_4m/-15deg_05{ear}.wav": (
            oracle_data.RIR_3D_MARCO,
            (),
        )
        for ear in ("7_KU100_1_L", "8_KU100_2_R")
    },
    "CA-PUB-EC-LC-DataSet-v1.0/CA-MRIR-EC-LC/MRIR_EC_S0_DO_Sw_R02_Bformat.wav": (
        oracle_data.RIR_ELY,
        (),
    ),
    "CA-PUB-EC-LC-DataSet-v1.0/CA-MRIR-EC-LC/MRIR_EC_S0_DO_Sw_R05_Bformat.wav": (
        oracle_data.RIR_ELY,
        (_ONSET,),
    ),
    "Audio/h023_Bedroom_9txts.wav": (oracle_data.RIR_MIT, (_NO_DECAY, _SHORT)),
    # A sound 0.453 s after the direct sound, after the bands from 125 Hz to
    # 315 Hz have met their background (tests/room/test_rir_decay_to_t1.py).
    "Audio/h039_Classroom_5txts.wav": (oracle_data.RIR_MIT, (_AGAIN, _SHORT)),
    # It starts at its direct sound, so the level its 100 Hz band ends at
    # cannot be told from a background; were it one, nothing of the band
    # would stand over it, and the result says so.
    "Audio/h057_Outside_SuburbanDriveway_3txts.wav": (
        oracle_data.RIR_MIT,
        (_OWN_SOUND, _SHORT),
    ),
    "Audio/h108_MITCampus_ComputerRoom_1txts.wav": (oracle_data.RIR_MIT, (_SHORT,)),
    "Audio/h136_SamdwichShop_1txts.wav": (oracle_data.RIR_MIT, ()),
    # A sound 1.45 s after the direct sound, once the decay has met its
    # background: no decay time comes within 10 dB of it, and every value
    # reads as it did before the library told it.
    "Audio/h213_SubwayStation_CentralSquareCambridge_1txts.wav": (
        oracle_data.RIR_MIT,
        (_AGAIN,),
    ),
    # Three rooms that sound again after their decay has met its background,
    # with a T30 withheld by what they hold from there
    # (tests/room/test_rir_decay_to_t1.py).
    "Audio/h176_LivingRoom_1txts.wav": (
        oracle_data.RIR_MIT,
        (_ENDS_IN_IT, _AGAIN, _SHORT),
    ),
    "Audio/h202_Diningroom_1txts.wav": (oracle_data.RIR_MIT, (_AGAIN,)),
    "Audio/h245_Classroom_1txts.wav": (oracle_data.RIR_MIT, (_AGAIN, _SHORT)),
    "Audio/h227_Outside_ParkingLot_1txts.wav": (
        oracle_data.RIR_MIT,
        (_NO_DECAY, _SHORT),
    ),
    # Its 100 Hz one-third octave has its centre of gravity before the integral
    # of Ts opens.
    "Audio/h088_Outside_SuburbanDriveway_2txts.wav": (
        oracle_data.RIR_MIT,
        (_NO_DECAY, _SHORT, _EARLY),
    ),
    "Audio/h093_Restaurant_2txts.wav": (oracle_data.RIR_MIT, ()),
    "Audio/h139_OutsideStreetsOfBoston_1txts.wav": (oracle_data.RIR_MIT, (_NO_DECAY,)),
    "Audio/h267_MITCampus_Atrium_1txts.wav": (oracle_data.RIR_MIT, (_NO_DECAY,)),
    # The other files OpenAIR's folder pins are its tables, one for each space
    # (tests/room/test_rir_openair_tables.py).
    **{
        path: (oracle_data.RIR_OPENAIR_LOCAL, ())
        for path in oracle_data.RIR_OPENAIR_LOCAL.markers
        if path.endswith(".wav")
    },
}
# Records that sound again: the two of Hendrix Hall with or without the fade
# that ends them (tests/room/test_rir_openair_other_receivers.py), and All
# Saints North Street and St Matthew's Church over what follows their decay
# (tests/room/test_rir_decay_to_t1.py).
for _again in (
    "extracted/hendrix-hall/Hendrix-Hall-UoY/Hendrix-Hall-UoY/HH-Bformat/"
    "IR_EigenmikeHHR1_processed_Bformat.wav",
    "extracted/hendrix-hall/Hendrix-Hall-UoY/Hendrix-Hall-UoY/HH-Bformat/"
    "IR_EigenmikeHHR2_processed_Bformat.wav",
    "extracted/shrine-and-parish-church-all-saints-north-street-_/"
    "shrine-and-parish-church-all-saints-north-street-_/"
    "shrine-and-parish-church-all-saints-north-street-_/b-format/"
    "r4_90_bformat.wav",
    "extracted/st-matthews-church-walsall/st-matthews-church-walsall/"
    "st-matthews-church-walsall/mono/ir_-_location_2_s1_-_r2.wav",
):
    RESPONSES[_again] = (oracle_data.RIR_OPENAIR_LOCAL, (_AGAIN,))
# Records of St. Margaret's Church whose bands end in gates one after
# another, read before the fall they end with
# (tests/room/test_rir_openair_other_receivers.py,
# tests/room/test_rir_band_sounds_again.py,
# tests/room/test_rir_edited_end_local.py); seventeen of them, read so,
# sound again after their decay has met its background, and in two a band
# sounds again before it meets its own. The 160 Hz third of receiver 12 of
# the first configuration, which sounded again 7.5 s on, falls under the
# level it holds at its own gate, and read before that fall its decay meets
# that level before the sound. The record of receiver 20 of the third
# configuration holds no fall to find.
_CHURCH = (
    "extracted/st-margarets-church-national-centre-early-music/"
    "st-margarets-church-national-centre-early-music/"
    "st-margarets-church-national-centre-early-music/b-format/"
    "{}_configuration.wav"
)
for _receiver in (
    "r1_2nd",
    "r3_1st",
    "r3_3rd",
    "r4_2nd",
    "r4_3rd",
    "r5_2nd",
    "r7_1st",
    "r7_2nd",
    "r9_1st",
    "r9_3rd",
    "r10_1st",
    "r11_3rd",
    "r12_1st",
    "r13_2nd",
    "r13_3rd",
    "r15_3rd",
    "r17_3rd",
    "r18_1st",
    "r18_2nd",
    "r19_2nd",
    "r19_3rd",
    "r20_2nd",
    "r23_1st",
    "r24_3rd",
    "r25_2nd",
    "r26_1st",
    "r26_2nd",
    "r26_3rd",
):
    RESPONSES[_CHURCH.format(_receiver)] = (oracle_data.RIR_OPENAIR_LOCAL, (_EDITED,))
for _receiver in (
    "r1_1st",
    "r2_1st",
    "r2_3rd",
    "r6_1st",
    "r6_2nd",
    "r8_2nd",
    "r9_2nd",
    "r11_1st",
    "r12_2nd",
    "r14_1st",
    "r15_2nd",
    "r16_3rd",
    "r17_2nd",
    "r19_1st",
    "r20_1st",
    "r24_1st",
    "r25_1st",
):
    RESPONSES[_CHURCH.format(_receiver)] = (
        oracle_data.RIR_OPENAIR_LOCAL,
        (_EDITED, _AGAIN),
    )
RESPONSES[_CHURCH.format("r5_1st")] = (
    oracle_data.RIR_OPENAIR_LOCAL,
    (_BAND_AGAIN, _EDITED),
)
RESPONSES[_CHURCH.format("r16_2nd")] = (
    oracle_data.RIR_OPENAIR_LOCAL,
    (_BAND_AGAIN, _BAND_AGAIN.replace("# Hz", "#k Hz"), _EDITED),
)
# A hallway and a live room whose records end under their background
# (tests/room/test_rir_edited_end_local.py).
RESPONSES["Audio/h055_Hallway_House_3txts.wav"] = (oracle_data.RIR_MIT, (_EDITED,))
RESPONSES["extracted/LiveRoom_PEEB/B-Format/S2R3_LiveRoom_IR_1.wav"] = (
    oracle_data.RIR_OPENAIR_LOCAL,
    (_SHORT, _EDITED),
)
# Records whose decays start close to their noise, and lose flags by it
# (tests/room/test_rir_decay_range_cells.py): in their lowest third octaves
# they decay less than 15 dB or not at all.
_ALCUIN = (
    "extracted/alcuin-college-university-york/alcuin-college-university-york/"
    "alcuin-college-university-york/b-format/{}.wav"
)
_COOKE = (
    "extracted/ron-cooke-hub-university-york/ron-cooke-hub-university-york/"
    "ron-cooke-hub-university-york/b-format/{}.wav"
)
for _path in (
    *(_ALCUIN.format(_name) for _name in ("alcuin_s4r1_bformat", "s1r3_spist_bform")),
    *(
        _COOKE.format(_name)
        for _name in ("fsfr", "fssr", "fstr", "ssfr", "sssr", "tsfthr")
    ),
):
    RESPONSES[_path] = (oracle_data.RIR_OPENAIR_LOCAL, (_TAIL,))
# One that ends over the background it holds before its direct sound, with 231
# zeros after it (tests/room/test_rir_end_over_background.py).
RESPONSES[_COOKE.format("tstr_ir")] = (
    oracle_data.RIR_OPENAIR_LOCAL,
    ("RoomAcousticsWarning: The decay line of the # Hz band",),
)
RESPONSES[_ALCUIN.format("s3r1_spist_bform")] = (
    oracle_data.RIR_OPENAIR_LOCAL,
    (_NO_DECAY,),
)
for _name in ("s4r1_spist_bform", "s4r2_spist_bform"):
    RESPONSES[_ALCUIN.format(_name)] = (
        oracle_data.RIR_OPENAIR_LOCAL,
        (_NO_DECAY, _TAIL),
    )

# Responses read beside OpenAIR's table for their space
# (tests/room/test_rir_openair_tables.py).
_KOLI = (
    "extracted/koli-national-park-{0}/koli-national-park-{0}/"
    "koli-national-park-{0}/b-format/koli_{1}_site1_4way_bformat.wav"
)
_SUMMER, _WINTER = _KOLI.format("summer", "summer"), _KOLI.format("winter", "snow")
_FOREST = (
    "extracted/wheldrake-wood/Forest-in-WheldrakeWood/"
    "Forest-in-WheldrakeWood/IR_M30/{}_M30.wav"
)
_MARBLE_HALL = (
    "extracted/elveden-hall-suffolk-england/elveden-hall-suffolk-england/"
    "elveden-hall-suffolk-england/stereo/1a_marble_hall.wav"
)
_SLINKY = "extracted/slinky-ir/slinky-ir/slinky-ir/mono/slinky_ir.wav"
_MEMBRANE = (
    "extracted/virtual-membranes/virtual-membranes/virtual-membranes/mono/"
    "circularoutput.wav"
)
_DIGITAL_SILENCE = (
    "RoomAcousticsWarning: The # Hz band decays # dB before the digital silence "
    "after the record"
)
for _path, _advisories in (
    (_MARBLE_HALL, (_AGAIN,)),
    (_SUMMER, (_SHORT,)),
    (_WINTER, (_SHORT,)),
    (_SLINKY, (_BAND_AGAIN, _BAND_AGAIN.replace("# Hz", "#k Hz"))),
    (
        _CHURCH.format("r17_1st"),
        (_ENDS_IN_IT.replace("# Hz", "#k Hz"), _EDITED, _AGAIN),
    ),
    (_MEMBRANE, (_DIGITAL_SILENCE,)),
):
    RESPONSES[_path] = (oracle_data.RIR_OPENAIR_LOCAL, _advisories)

#: The bands of a simulated membrane that hold too little beside the rest of it.
#: All but the one at 630 Hz show no decay line. That one shows one, and most of
#: what it holds is the step the record ends on.
_MEMBRANE_CUTS = (100, 125, 160, 200, 250, 315, 400, 630)

#: The one-third octaves whose reading rests on the cuts of its window more than
#: on the response (``edt_cut_share`` and the rest over 0.5), by response and
#: reading, with the advisory of the lowest: the early decay of a survey record
#: or of the live room that lies inside the direct pulse of the band, and what
#: two records hold at 100 Hz beside the rest of them.
READ_FROM_THE_CUTS: dict[str, tuple[str, dict[str, tuple[int, ...]]]] = {
    "Audio/h023_Bedroom_9txts.wav": (_CUTS.format("#k", "EDT"), {"edt": (1250, 3150)}),
    "Audio/h039_Classroom_5txts.wav": (
        _CUTS.format("#", "EDT"),
        {"edt": (250, 315, 400)},
    ),
    "Audio/h055_Hallway_House_3txts.wav": (_CUTS.format("#k", "EDT"), {"edt": (3150,)}),
    "Audio/h088_Outside_SuburbanDriveway_2txts.wav": (
        _CUTS.format("#", "EDT"),
        {"edt": (100, 125, 160, 200, 1250)},
    ),
    "Audio/h093_Restaurant_2txts.wav": (
        _CUTS.format("#", "EDT"),
        {"edt": (160, 250, 400)},
    ),
    "Audio/h139_OutsideStreetsOfBoston_1txts.wav": (
        _CUTS.format("#", "EDT"),
        {"edt": (160, 400, 630, 2000, 3150)},
    ),
    "Audio/h176_LivingRoom_1txts.wav": (_CUTS.format("#", "EDT"), {"edt": (100,)}),
    "extracted/LiveRoom_PEEB/B-Format/S1R1_LiveRoom_IR_1.wav": (
        _CUTS.format("#", "EDT"),
        {"edt": (100, 200)},
    ),
    "extracted/LiveRoom_PEEB/B-Format/S2R3_LiveRoom_IR_1.wav": (
        _CUTS.format("#", "EDT"),
        {"edt": (125,)},
    ),
    _ALCUIN.format("alcuin_s4r1_bformat"): (
        _CUTS.format("#", "C#"),
        {"c80": (100,)},
    ),
    _COOKE.format("fsfr"): (_CUTS.format("#", "EDT"), {"edt": (100,)}),
    _MEMBRANE: (
        _CUTS.format("#", "C#"),
        dict.fromkeys(("c50", "d50", "c80", "ts"), _MEMBRANE_CUTS),
    ),
}
for _path, (_advisory, _) in READ_FROM_THE_CUTS.items():
    _dataset, _others = RESPONSES[_path]
    RESPONSES[_path] = (_dataset, (*_others, _advisory))

#: The local-only sets whose authors printed values for each response, read
#: against them in ``test_rir_pori_oracle`` and ``test_rir_aij_benchmark``.
_HELD_TO_PUBLISHED_VALUES = {
    dataset.key
    for dataset in (
        oracle_data.RIR_PORI,
        oracle_data.RIR_PORI_EXTRA,
        oracle_data.RIR_AIJ,
    )
}

#: Where T30 exceeds 1.5 T20 with both valid, measured on main, with the
#: ratio; each is held to an outer bound of 1.2 times that. The MIT records
#: are left out of this check: kept for their hazards, most are short records
#: of small or open spaces, where the two ranges are of different decays.
TWO_SLOPES: dict[tuple[str, int], float] = {
    ("extracted/LiveRoom_PEEB/B-Format/S1R1_LiveRoom_IR_1.wav", 125): 4.96,
    # A record that fades by some 22 dB over its last 60 %: its 250 Hz
    # one-third octave reads T20 1.58 s and, over the level that fade leaves,
    # a T30 of 10.2 s.
    (
        "extracted/shrine-and-parish-church-all-saints-north-street-_/"
        "shrine-and-parish-church-all-saints-north-street-_/"
        "shrine-and-parish-church-all-saints-north-street-_/b-format/"
        "r4_90_bformat.wav",
        250,
    ): 6.46,
    # A record of the Ron Cooke Hub whose decay has two slopes in this band.
    (_COOKE.format("tstr_ir"), 125): 2.08,
    # The entrance of a railway tunnel and a forest, whose decays have two
    # slopes in these bands.
    **{
        (
            "extracted/innocent-railway-tunnel/innocent-railway-tunnel/"
            "innocent-railway-tunnel/b-format/tunnel_entrance_b_1way_bformat.wav",
            band,
        ): ratio
        for band, ratio in (
            (315, 9.11),
            (400, 7.51),
            (500, 5.98),
            (1250, 3.44),
            (1600, 2.43),
            (2000, 1.76),
            (2500, 1.67),
        )
    },
    **{
        (_FOREST.format("S2R1"), band): ratio
        for band, ratio in (
            (100, 2.12),
            (160, 1.52),
            (200, 1.85),
            (315, 3.08),
            (400, 4.07),
            (500, 3.09),
            (630, 2.12),
        )
    },
    # Two places outdoors, the park of Koli in summer and in winter, and another
    # position of the forest.
    **{
        (_SUMMER, band): ratio
        for band, ratio in (
            (200, 1.56),
            (500, 10.51),
            (630, 6.41),
            (800, 3.35),
            (1000, 3.17),
            (1250, 3.02),
            (1600, 2.42),
            (2000, 1.75),
            (2500, 1.63),
        )
    },
    **{
        (_WINTER, band): ratio
        for band, ratio in (
            (400, 6.06),
            (800, 5.97),
            (1000, 2.89),
            (1250, 2.68),
            (1600, 2.25),
            (2000, 1.9),
            (2500, 1.54),
            (3150, 1.53),
        )
    },
    **{
        (_FOREST.format("S1R2"), band): ratio
        for band, ratio in (
            (125, 1.69),
            (200, 1.97),
            (250, 2.62),
            (315, 1.82),
            (400, 3.52),
            (500, 2.99),
            (630, 2.36),
            (2000, 1.53),
            (2500, 1.63),
            (3150, 1.51),
        )
    },
    # A hall read through a stereo pair, a coiled spring and a gorge.
    (_MARBLE_HALL, 125): 2.59,
    (_SLINKY, 3150): 1.76,
    (
        "extracted/trollers-gill/trollers-gill/trollers-gill/b-format/"
        "dales_site2_4way_bformat.wav",
        100,
    ): 1.63,
}


@functools.cache
def _measure(path: str) -> tuple[room.RoomAcousticsResult, list[str]]:
    """The room parameters and advisories of ``path``, computed once."""
    dataset, _ = RESPONSES[path]
    samples, fs = rir_records.read_local(dataset, path)
    return rir_records.room_measured(samples if samples.ndim == 1 else samples[0], fs)


def test_every_pinned_response_is_checked() -> None:
    """Every response the local-only folders pin, and no other, is listed."""
    pinned = {
        path
        for dataset in oracle_data.RIR_LOCAL_ONLY
        if dataset.key not in _HELD_TO_PUBLISHED_VALUES
        for path in dataset.markers
        if not path.endswith(".xlsx")
    }
    assert set(RESPONSES) == pinned


@pytest.mark.parametrize("path", sorted(RESPONSES))
def test_the_advisories_are_the_measured_ones(path: str) -> None:
    """The advisories each response raises, as measured on main."""
    _, advisories = _measure(path)
    assert tuple(advisories) == tuple(sorted(RESPONSES[path][1]))


@pytest.mark.parametrize("path", sorted(RESPONSES))
def test_the_readings_of_the_cuts_are_the_measured_ones(path: str) -> None:
    """The bands and readings withheld for the cuts of the window, and no other."""
    result, _ = _measure(path)
    _, stated = READ_FROM_THE_CUTS.get(path, ("", {}))
    for name, share in (
        ("edt", result.edt_cut_share),
        ("c50", result.c50_cut_share),
        ("d50", result.c50_cut_share),
        ("c80", result.c80_cut_share),
        ("ts", result.ts_cut_share),
    ):
        assert share is not None
        cut = np.nan_to_num(share) > 0.5
        bands = tuple(np.asarray(rir_records.BANDS)[cut].tolist())
        assert bands == stated.get(name, ()), name
        assert np.all(np.isnan(np.asarray(getattr(result, name))[cut])), name


@pytest.mark.parametrize("path", sorted(RESPONSES))
def test_the_parameters_are_consistent(path: str) -> None:
    """D50 in [0, 1], C50 from D50, positive decay times, one slope."""
    result, _ = _measure(path)
    d50 = np.asarray(result.d50)
    c50 = np.asarray(result.c50)
    assert np.all((d50[np.isfinite(d50)] >= 0.0) & (d50[np.isfinite(d50)] <= 1.0))
    inside = np.isfinite(d50) & (d50 > 0.0) & (d50 < 1.0)
    np.testing.assert_allclose(
        c50[inside], 10.0 * np.log10(d50[inside] / (1.0 - d50[inside])), atol=1e-8
    )
    for name in ("edt", "t20", "t30"):
        values = np.asarray(getattr(result, name))
        assert np.all(values[np.isfinite(values)] > 0.0), name
    if RESPONSES[path][0] is oracle_data.RIR_MIT:
        return
    both = np.asarray(result.t20_valid) & np.asarray(result.t30_valid)
    ratio = np.asarray(result.t30) / np.asarray(result.t20)
    for band, value, valid in zip(rir_records.BANDS, ratio, both, strict=True):
        stated = TWO_SLOPES.get((path, band))
        if not valid:
            continue
        if stated is None:
            assert value <= 1.5, (band, value)
        else:
            assert 1.5 < value <= 1.2 * stated, (band, value)
