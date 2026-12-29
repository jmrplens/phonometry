#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Shared normative reference data (single source of truth).

Tables transcribed verbatim from the published standards. Both the test
suite (``tests/test_*.py``) and the CI conformance report
(``scripts/conformance_report.py``) import these constants, so the report's
expected values can never drift from what the tests assert. Test modules
either import a constant directly where they assert it, or - where the
oracle lives inside a larger inline table (e.g. the ISO 1999 Annex D or
ANSI S12.2 Table D.1 transcriptions) - pin the inline copy to the shared
constant with an explicit consistency assertion. The PR-B building-acoustics
and PR-F human-vibration oracles are additionally pinned to their published
values by dedicated tests in ``tests/test_conformance_report.py``
(``test_building_reference_data_matches_published_oracles`` and
``test_human_vibration_reference_data_matches_oracles``).

The tables live in one submodule per subject, laid out like the ``tests/``
tree and the library itself, and every constant keeps the banner comment
naming the table and the edition it was transcribed from: that citation is
the reason the number can be trusted. This file re-exports every one of them
by name - never through a star import - so ``import reference_data as ref``
and ``from reference_data import X`` resolve exactly as they did while this
was a single module.

These modules are deliberately dependency-free (stdlib only) so they can be
imported in the ``pr-comment`` CI job, which installs nothing beyond the
Python it sets up, not even ``pytest``.
"""

from .absorption import ABSORPTION_BANDS_OF_SIX as ABSORPTION_BANDS_OF_SIX
from .absorption import ABSORPTION_MISPRINTED_CELLS as ABSORPTION_MISPRINTED_CELLS
from .absorption import ARAU_6_1_ABSORPTION as ARAU_6_1_ABSORPTION
from .absorption import ARAU_6_1_BANDS_HZ as ARAU_6_1_BANDS_HZ
from .absorption import AREA as AREA
from .absorption import BIES_6_2_ABSORPTION as BIES_6_2_ABSORPTION
from .absorption import BIES_6_2_BANDS_HZ as BIES_6_2_BANDS_HZ
from .absorption import COEF as COEF
from .absorption import COX_A_ABSORPTION as COX_A_ABSORPTION
from .absorption import COX_A_BANDS_HZ as COX_A_BANDS_HZ
from .absorption import COX_A_REFERENCES as COX_A_REFERENCES
from .absorption import EVEREST_ABSORPTION as EVEREST_ABSORPTION
from .absorption import EVEREST_BANDS_HZ as EVEREST_BANDS_HZ
from .absorption import GRAVEL_LOOSE_AND_MOIST as GRAVEL_LOOSE_AND_MOIST
from .absorption import LONG_7_1_ABSORPTION as LONG_7_1_ABSORPTION
from .absorption import LONG_7_1_BANDS_HZ as LONG_7_1_BANDS_HZ
from .absorption import RANGE_ACROSS_COLUMNS as RANGE_ACROSS_COLUMNS
from .absorption import SOIL_ROUGH as SOIL_ROUGH
from .absorption import SPRAYED_CELLULOSE_1IN as SPRAYED_CELLULOSE_1IN
from .audiometry import ISO4869_3_B4_EXPANDED_DB as ISO4869_3_B4_EXPANDED_DB
from .audiometry import ISO4869_3_ISOLATION as ISO4869_3_ISOLATION
from .audiometry import ISO4869_3_TABLE_1 as ISO4869_3_TABLE_1
from .audiometry import ISO4869_3_TABLE_A1 as ISO4869_3_TABLE_A1
from .audiometry import (
    ISO4869_3_TABLE_B1_COMPONENTS_DB as ISO4869_3_TABLE_B1_COMPONENTS_DB,
)
from .audiometry import ISO4869_3_TABLE_B1_U_DB as ISO4869_3_TABLE_B1_U_DB
from .audiometry import ISO8253_1_A33_EQUIPMENT_DB as ISO8253_1_A33_EQUIPMENT_DB
from .audiometry import ISO8253_1_A34_TRANSDUCER_DB as ISO8253_1_A34_TRANSDUCER_DB
from .audiometry import ISO8253_1_BANDS_HZ as ISO8253_1_BANDS_HZ
from .audiometry import ISO8253_1_CROSS_HEARING_DB as ISO8253_1_CROSS_HEARING_DB
from .audiometry import ISO8253_1_FOREHEAD_OFFSET_DB as ISO8253_1_FOREHEAD_OFFSET_DB
from .audiometry import ISO8253_1_RELAXED_ALLOWANCE_DB as ISO8253_1_RELAXED_ALLOWANCE_DB
from .audiometry import ISO8253_1_RETEST_AGREEMENT_DB as ISO8253_1_RETEST_AGREEMENT_DB
from .audiometry import (
    ISO8253_1_RETEST_DISAGREEMENT_DB as ISO8253_1_RETEST_DISAGREEMENT_DB,
)
from .audiometry import ISO8253_1_TABLE_2 as ISO8253_1_TABLE_2
from .audiometry import ISO8253_1_TABLE_3 as ISO8253_1_TABLE_3
from .audiometry import ISO8253_1_TABLE_4 as ISO8253_1_TABLE_4
from .audiometry import (
    ISO8253_1_TABLE_A2_COMPONENTS_DB as ISO8253_1_TABLE_A2_COMPONENTS_DB,
)
from .audiometry import ISO8253_1_TABLE_A2_EXPANDED_DB as ISO8253_1_TABLE_A2_EXPANDED_DB
from .audiometry import ISO8253_1_TABLE_A2_U_DB as ISO8253_1_TABLE_A2_U_DB
from .audiometry import ISO8253_1_VIBROTACTILE_DB as ISO8253_1_VIBROTACTILE_DB
from .audiometry import ISO8253_2_BANDS_HZ as ISO8253_2_BANDS_HZ
from .audiometry import ISO8253_2_BINAURAL_OFFSET_DB as ISO8253_2_BINAURAL_OFFSET_DB
from .audiometry import ISO8253_2_TABLE_1 as ISO8253_2_TABLE_1
from .audiometry import ISO8253_2_TABLE_2 as ISO8253_2_TABLE_2
from .audiometry import ISO8253_2_TABLE_B1 as ISO8253_2_TABLE_B1
from .audiometry import ISO8253_2_TABLE_B1_HZ as ISO8253_2_TABLE_B1_HZ
from .broadcast import BS468_BURST_HZ as BS468_BURST_HZ
from .broadcast import BS468_CALIBRATION_V as BS468_CALIBRATION_V
from .broadcast import BS468_OVERLOAD_BURST_MS as BS468_OVERLOAD_BURST_MS
from .broadcast import BS468_OVERLOAD_RANGE_DB as BS468_OVERLOAD_RANGE_DB
from .broadcast import BS468_OVERLOAD_TOL_DB as BS468_OVERLOAD_TOL_DB
from .broadcast import BS468_OVERSWING_TOL_DB as BS468_OVERSWING_TOL_DB
from .broadcast import BS468_REVERSIBILITY_TOL_DB as BS468_REVERSIBILITY_TOL_DB
from .broadcast import BS468_TABLE2_SINGLE_BURSTS as BS468_TABLE2_SINGLE_BURSTS
from .broadcast import BS468_TABLE3_BURST_TRAINS as BS468_TABLE3_BURST_TRAINS
from .broadcast import BS1770_ANCHOR_997_LKFS as BS1770_ANCHOR_997_LKFS
from .broadcast import EBU_TECH3341_CASE6_EXPECTED as EBU_TECH3341_CASE6_EXPECTED
from .broadcast import EBU_TECH3341_CASE6_LEVELS as EBU_TECH3341_CASE6_LEVELS
from .broadcast import EBU_TECH3341_INTEGRATED_CASES as EBU_TECH3341_INTEGRATED_CASES
from .broadcast import EBU_TECH3341_TOL_LU as EBU_TECH3341_TOL_LU
from .broadcast import (
    EBU_TECH3341_TP_OFFSET_EXPECTED as EBU_TECH3341_TP_OFFSET_EXPECTED,
)
from .broadcast import EBU_TECH3341_TP_TOL_DOWN as EBU_TECH3341_TP_TOL_DOWN
from .broadcast import EBU_TECH3341_TP_TOL_UP as EBU_TECH3341_TP_TOL_UP
from .broadcast import EBU_TECH3341_TRUE_PEAK_CASES as EBU_TECH3341_TRUE_PEAK_CASES
from .broadcast import EBU_TECH3342_LRA_CASES as EBU_TECH3342_LRA_CASES
from .broadcast import EBU_TECH3342_TOL_LU as EBU_TECH3342_TOL_LU
from .broadcast_wave import BS2088_BW64_FOURCC as BS2088_BW64_FOURCC
from .broadcast_wave import BS2088_DS64_FIELDS as BS2088_DS64_FIELDS
from .broadcast_wave import BS2088_DS64_MIN_SIZE as BS2088_DS64_MIN_SIZE
from .broadcast_wave import BS2088_SIZE_SENTINEL as BS2088_SIZE_SENTINEL
from .broadcast_wave import (
    EBU_R98_EXAMPLE1_PCM_PREFIX as EBU_R98_EXAMPLE1_PCM_PREFIX,
)
from .broadcast_wave import (
    EBU_R98_EXAMPLE2_PRIOR_LINE as EBU_R98_EXAMPLE2_PRIOR_LINE,
)
from .broadcast_wave import EBU_R98_MODES as EBU_R98_MODES
from .broadcast_wave import EBU_R98_PCM_PARAMETERS as EBU_R98_PCM_PARAMETERS
from .broadcast_wave import TECH3285_BEXT_FIELDS as TECH3285_BEXT_FIELDS
from .broadcast_wave import (
    TECH3285_BEXT_FIXED_SIZE as TECH3285_BEXT_FIXED_SIZE,
)
from .broadcast_wave import (
    TECH3285_LOUDNESS_BYTES as TECH3285_LOUDNESS_BYTES,
)
from .broadcast_wave import (
    TECH3285_LOUDNESS_EXAMPLES as TECH3285_LOUDNESS_EXAMPLES,
)
from .broadcast_wave import (
    TECH3285_LOUDNESS_UNSET as TECH3285_LOUDNESS_UNSET,
)
from .broadcast_wave import TECH3285_UMID_SIZE as TECH3285_UMID_SIZE
from .broadcast_wave import TECH3285_V0_RESERVED as TECH3285_V0_RESERVED
from .broadcast_wave import TECH3285_V1_RESERVED as TECH3285_V1_RESERVED
from .broadcast_wave import TECH3285_V2_RESERVED as TECH3285_V2_RESERVED
from .broadcast_wave import TECH3285_VERSION_1 as TECH3285_VERSION_1
from .broadcast_wave import TECH3285_VERSION_2 as TECH3285_VERSION_2
from .building import EN12354_1_ANNEX_H3_DNT_W as EN12354_1_ANNEX_H3_DNT_W
from .building import (
    EN12354_1_ANNEX_H3_DNT_W_PRINTED as EN12354_1_ANNEX_H3_DNT_W_PRINTED,
)
from .building import EN12354_1_ANNEX_H3_DNT_W_SECOND as EN12354_1_ANNEX_H3_DNT_W_SECOND
from .building import EN12354_1_ANNEX_H3_ELEMENTS as EN12354_1_ANNEX_H3_ELEMENTS
from .building import EN12354_1_ANNEX_H3_NUM_PATHS as EN12354_1_ANNEX_H3_NUM_PATHS
from .building import EN12354_1_ANNEX_H3_PATH_RW as EN12354_1_ANNEX_H3_PATH_RW
from .building import EN12354_1_ANNEX_H3_R_DIRECT as EN12354_1_ANNEX_H3_R_DIRECT
from .building import EN12354_1_ANNEX_H3_RPRIME_W as EN12354_1_ANNEX_H3_RPRIME_W
from .building import (
    EN12354_1_ANNEX_H3_SEPARATING_AREA as EN12354_1_ANNEX_H3_SEPARATING_AREA,
)
from .building import EN12354_1_ANNEX_H3_VOLUME as EN12354_1_ANNEX_H3_VOLUME
from .building import EN12354_2_ANNEX_E3_DELTA_LW as EN12354_2_ANNEX_E3_DELTA_LW
from .building import (
    EN12354_2_ANNEX_E3_FLANKING_MEAN_MASS as EN12354_2_ANNEX_E3_FLANKING_MEAN_MASS,
)
from .building import EN12354_2_ANNEX_E3_K as EN12354_2_ANNEX_E3_K
from .building import EN12354_2_ANNEX_E3_LPRIME_N_W as EN12354_2_ANNEX_E3_LPRIME_N_W
from .building import EN12354_2_ANNEX_E3_MASS as EN12354_2_ANNEX_E3_MASS
from .building import EN12354_3_ANNEX_C_DLFS as EN12354_3_ANNEX_C_DLFS
from .building import EN12354_3_ANNEX_F_AREA as EN12354_3_ANNEX_F_AREA
from .building import EN12354_3_ANNEX_F_BANDS as EN12354_3_ANNEX_F_BANDS
from .building import EN12354_3_ANNEX_F_CTR as EN12354_3_ANNEX_F_CTR
from .building import EN12354_3_ANNEX_F_D2MNT_W as EN12354_3_ANNEX_F_D2MNT_W
from .building import EN12354_3_ANNEX_F_ELEMENTS as EN12354_3_ANNEX_F_ELEMENTS
from .building import EN12354_3_ANNEX_F_INLET_DNE as EN12354_3_ANNEX_F_INLET_DNE
from .building import EN12354_3_ANNEX_F_RPRIME_LOW as EN12354_3_ANNEX_F_RPRIME_LOW
from .building import EN12354_3_ANNEX_F_RTRS_W as EN12354_3_ANNEX_F_RTRS_W
from .building import EN12354_3_ANNEX_F_VOLUME as EN12354_3_ANNEX_F_VOLUME
from .building import EN12354_4_ANNEX_G_ATTENUATION as EN12354_4_ANNEX_G_ATTENUATION
from .building import EN12354_4_ANNEX_G_BANDS as EN12354_4_ANNEX_G_BANDS
from .building import EN12354_4_ANNEX_G_CD as EN12354_4_ANNEX_G_CD
from .building import EN12354_4_ANNEX_G_CONCRETE_R as EN12354_4_ANNEX_G_CONCRETE_R
from .building import EN12354_4_ANNEX_G_DOOR_AREA as EN12354_4_ANNEX_G_DOOR_AREA
from .building import EN12354_4_ANNEX_G_DOOR_R as EN12354_4_ANNEX_G_DOOR_R
from .building import EN12354_4_ANNEX_G_LP_IN as EN12354_4_ANNEX_G_LP_IN
from .building import EN12354_4_ANNEX_G_LP_SIDE1_D5 as EN12354_4_ANNEX_G_LP_SIDE1_D5
from .building import EN12354_4_ANNEX_G_LP_SIDE1_D25 as EN12354_4_ANNEX_G_LP_SIDE1_D25
from .building import EN12354_4_ANNEX_G_LP_SIDE4_D5 as EN12354_4_ANNEX_G_LP_SIDE4_D5
from .building import EN12354_4_ANNEX_G_LP_SIDE4_D25 as EN12354_4_ANNEX_G_LP_SIDE4_D25
from .building import EN12354_4_ANNEX_G_RPRIME_CAP as EN12354_4_ANNEX_G_RPRIME_CAP
from .building import EN12354_4_ANNEX_G_SEGMENT_AREA as EN12354_4_ANNEX_G_SEGMENT_AREA
from .building import EN12354_4_ANNEX_G_SIDE1_LW_LOW as EN12354_4_ANNEX_G_SIDE1_LW_LOW
from .building import EN12354_4_ANNEX_G_SIDE1_LWA as EN12354_4_ANNEX_G_SIDE1_LWA
from .building import (
    EN12354_4_ANNEX_G_SIDE1_RPRIME_LOW as EN12354_4_ANNEX_G_SIDE1_RPRIME_LOW,
)
from .building import EN12354_4_ANNEX_G_SIDE4_LWA as EN12354_4_ANNEX_G_SIDE4_LWA
from .building import EN12354_5_ANNEX_I_BANDS as EN12354_5_ANNEX_I_BANDS
from .building import EN12354_5_ANNEX_I_TOL as EN12354_5_ANNEX_I_TOL
from .building import EN12354_5_I6A_DSA_FLOOR as EN12354_5_I6A_DSA_FLOOR
from .building import EN12354_5_I6A_LNS_11 as EN12354_5_I6A_LNS_11
from .building import EN12354_5_I6A_LWSN_FLOOR as EN12354_5_I6A_LWSN_FLOOR
from .building import EN12354_5_I6A_LWSN_INST_FLOOR as EN12354_5_I6A_LWSN_INST_FLOOR
from .building import EN12354_5_I6A_R11 as EN12354_5_I6A_R11
from .building import EN12354_5_I6A_Y_FLOOR as EN12354_5_I6A_Y_FLOOR
from .building import EN12354_5_I8_FLOOR_INSTALLED as EN12354_5_I8_FLOOR_INSTALLED
from .building import EN12354_5_I8_FLOOR_LWS as EN12354_5_I8_FLOOR_LWS
from .building import EN12354_5_I8_FLOOR_LWSC as EN12354_5_I8_FLOOR_LWSC
from .building import EN12354_5_I8_PLATE_MOBILITY as EN12354_5_I8_PLATE_MOBILITY
from .building import EN12354_5_I8_WALL_INSTALLED as EN12354_5_I8_WALL_INSTALLED
from .building import EN12354_5_I8_WALL_LWS as EN12354_5_I8_WALL_LWS
from .building import EN12354_5_I8_WALL_LWSC as EN12354_5_I8_WALL_LWSC
from .building import EN12354_5_I8_Y_FLOOR as EN12354_5_I8_Y_FLOOR
from .building import EN12354_5_I8_Y_SOURCE as EN12354_5_I8_Y_SOURCE
from .building import EN12354_5_I8_Y_WALL as EN12354_5_I8_Y_WALL
from .building import EN12354_5_I9_DC_FLOOR as EN12354_5_I9_DC_FLOOR
from .building import EN12354_5_I9_DC_WALL as EN12354_5_I9_DC_WALL
from .building import EN12354_5_I9_DSA_FLOOR as EN12354_5_I9_DSA_FLOOR
from .building import EN12354_5_I9_DSA_WALL as EN12354_5_I9_DSA_WALL
from .building import EN12354_5_I9_LNS_FLOOR_FLOOR as EN12354_5_I9_LNS_FLOOR_FLOOR
from .building import EN12354_5_I9_LNS_FLOOR_WALL as EN12354_5_I9_LNS_FLOOR_WALL
from .building import EN12354_5_I9_LNS_TOTAL as EN12354_5_I9_LNS_TOTAL
from .building import EN12354_5_I9_LNS_TOTAL_A as EN12354_5_I9_LNS_TOTAL_A
from .building import EN12354_5_I9_LNS_WALL_FLOOR as EN12354_5_I9_LNS_WALL_FLOOR
from .building import EN12354_5_I9_LNS_WALL_WALL as EN12354_5_I9_LNS_WALL_WALL
from .building import EN12354_5_I9_R_FLOOR_FLOOR as EN12354_5_I9_R_FLOOR_FLOOR
from .building import EN12354_5_I9_R_FLOOR_WALL as EN12354_5_I9_R_FLOOR_WALL
from .building import EN12354_5_I9_R_WALL_FLOOR as EN12354_5_I9_R_WALL_FLOOR
from .building import EN12354_5_I9_R_WALL_WALL as EN12354_5_I9_R_WALL_WALL
from .building import EN12354_5_I9_S_FLOOR as EN12354_5_I9_S_FLOOR
from .building import EN12354_5_I9_S_WALL as EN12354_5_I9_S_WALL
from .building import FORET2011_CARPET_FREQ as FORET2011_CARPET_FREQ
from .building import (
    FORET2011_CARPET_ISO16251_DELTA_L as FORET2011_CARPET_ISO16251_DELTA_L,
)
from .building import (
    FORET2011_CARPET_ISO16251_DELTA_LW as FORET2011_CARPET_ISO16251_DELTA_LW,
)
from .building import HOPKINS_TABLE_A2_H_FC as HOPKINS_TABLE_A2_H_FC
from .building import ISO717_1_ANNEX_C2_EXPECTED as ISO717_1_ANNEX_C2_EXPECTED
from .building import ISO717_1_ANNEX_C2_R_50_5000 as ISO717_1_ANNEX_C2_R_50_5000
from .building import ISO717_1_ANNEX_C_EXPECTED as ISO717_1_ANNEX_C_EXPECTED
from .building import ISO717_1_ANNEX_C_R as ISO717_1_ANNEX_C_R
from .building import ISO717_1_DIPPED_DELTA_R as ISO717_1_DIPPED_DELTA_R
from .building import ISO717_1_DIPPED_EXPECTED as ISO717_1_DIPPED_EXPECTED
from .building import ISO717_1_MEASURED_WALL_DIRECT as ISO717_1_MEASURED_WALL_DIRECT
from .building import ISO717_1_MEASURED_WALL_R as ISO717_1_MEASURED_WALL_R
from .building import ISO717_1_SLOPED_DELTA_R as ISO717_1_SLOPED_DELTA_R
from .building import ISO717_1_SLOPED_EXPECTED as ISO717_1_SLOPED_EXPECTED
from .building import ISO717_1_TABLE_E1_BANDS as ISO717_1_TABLE_E1_BANDS
from .building import ISO717_1_TABLE_E1_CURVES as ISO717_1_TABLE_E1_CURVES
from .building import ISO717_1_TABLE_E1_PRINTED as ISO717_1_TABLE_E1_PRINTED
from .building import (
    ISO717_2_ANNEX_C1_COVERED_EXPECTED as ISO717_2_ANNEX_C1_COVERED_EXPECTED,
)
from .building import ISO717_2_ANNEX_C1_COVERED_LN as ISO717_2_ANNEX_C1_COVERED_LN
from .building import ISO717_2_ANNEX_C1_EXPECTED as ISO717_2_ANNEX_C1_EXPECTED
from .building import ISO717_2_ANNEX_C1_LN as ISO717_2_ANNEX_C1_LN
from .building import ISO717_2_ANNEX_C2_CI_DELTA as ISO717_2_ANNEX_C2_CI_DELTA
from .building import ISO717_2_ANNEX_C2_DELTA_L as ISO717_2_ANNEX_C2_DELTA_L
from .building import ISO717_2_ANNEX_C2_DELTA_LW as ISO717_2_ANNEX_C2_DELTA_LW
from .building import ISO717_2_REFERENCE_FLOOR_CI as ISO717_2_REFERENCE_FLOOR_CI
from .building import ISO717_2_REFERENCE_FLOOR_FREQ as ISO717_2_REFERENCE_FLOOR_FREQ
from .building import (
    ISO717_2_REFERENCE_FLOOR_LN_R0_W as ISO717_2_REFERENCE_FLOOR_LN_R0_W,
)
from .building import ISO717_2_SLOPED_DELTA_L as ISO717_2_SLOPED_DELTA_L
from .building import ISO717_2_SLOPED_EXPECTED as ISO717_2_SLOPED_EXPECTED
from .building import ISO717_2_TABLE4_CURVES as ISO717_2_TABLE4_CURVES
from .building import ISO717_2_TABLE4_PRINTED as ISO717_2_TABLE4_PRINTED
from .building import ISO9611_FREE_VELOCITY_REFERENCE as ISO9611_FREE_VELOCITY_REFERENCE
from .building import ISO9611_MEAN_EXPECTED as ISO9611_MEAN_EXPECTED
from .building import ISO9611_MEAN_LEVELS as ISO9611_MEAN_LEVELS
from .building import (
    ISO10140_1_J1_EXAMPLE_MINIMUM_DB as ISO10140_1_J1_EXAMPLE_MINIMUM_DB,
)
from .building import (
    ISO10140_1_J1_LIMIT_CORRECTION_DB as ISO10140_1_J1_LIMIT_CORRECTION_DB,
)
from .building import ISO10140_1_J1_LIMIT_MARGIN_DB as ISO10140_1_J1_LIMIT_MARGIN_DB
from .building import ISO10140_1_TABLE_K1 as ISO10140_1_TABLE_K1
from .building import ISO10140_1_TABLE_K2_CJ as ISO10140_1_TABLE_K2_CJ
from .building import ISO10140_2_REF_AIRBORNE_R as ISO10140_2_REF_AIRBORNE_R
from .building import ISO10140_2_REF_AIRBORNE_RW as ISO10140_2_REF_AIRBORNE_RW
from .building import ISO10140_2_TABLE_A1_R_F as ISO10140_2_TABLE_A1_R_F
from .building import ISO10140_2_TABLE_A1_RATING as ISO10140_2_TABLE_A1_RATING
from .building import ISO10140_5_H1_TOLERANCES as ISO10140_5_H1_TOLERANCES
from .building import ISO10140_5_TABLE_I1 as ISO10140_5_TABLE_I1
from .building import ISO10140_5_TABLES_H1_H2 as ISO10140_5_TABLES_H1_H2
from .building import ISO10848_ABS_AREA as ISO10848_ABS_AREA
from .building import ISO10848_ABS_C0 as ISO10848_ABS_C0
from .building import ISO10848_ABS_LENGTH_AT_FREF as ISO10848_ABS_LENGTH_AT_FREF
from .building import ISO10848_ABS_TS as ISO10848_ABS_TS
from .building import ISO10848_KIJ_AREA as ISO10848_KIJ_AREA
from .building import ISO10848_KIJ_DBAR as ISO10848_KIJ_DBAR
from .building import ISO10848_KIJ_LIJ as ISO10848_KIJ_LIJ
from .building import ISO10848_KIJ_SIMPLIFIED as ISO10848_KIJ_SIMPLIFIED
from .building import ISO10848_LOSS_FACTOR as ISO10848_LOSS_FACTOR
from .building import ISO12354_2_TABLE_B1 as ISO12354_2_TABLE_B1
from .building import ISO12354_2_TABLE_B2 as ISO12354_2_TABLE_B2
from .building import ISO12354_2_TABLE_B2_BANDS as ISO12354_2_TABLE_B2_BANDS
from .building import ISO12354_ANNEX_G1_CI as ISO12354_ANNEX_G1_CI
from .building import ISO12354_ANNEX_G1_L_PRIME_N as ISO12354_ANNEX_G1_L_PRIME_N
from .building import ISO12354_ANNEX_G1_L_PRIME_N_W as ISO12354_ANNEX_G1_L_PRIME_N_W
from .building import ISO12354_ANNEX_G1_PATHS as ISO12354_ANNEX_G1_PATHS
from .building import ISO12354_ANNEX_G3_LN_SITU as ISO12354_ANNEX_G3_LN_SITU
from .building import ISO12354_ANNEX_G4_DELTA_L as ISO12354_ANNEX_G4_DELTA_L
from .building import ISO12354_ANNEX_G4_LN_DD as ISO12354_ANNEX_G4_LN_DD
from .building import ISO12354_ANNEX_G4_LN_DF as ISO12354_ANNEX_G4_LN_DF
from .building import ISO12354_ANNEX_G10_DELTA_LW as ISO12354_ANNEX_G10_DELTA_LW
from .building import ISO12354_ANNEX_G10_L_PRIME_N_W as ISO12354_ANNEX_G10_L_PRIME_N_W
from .building import ISO12354_ANNEX_G10_LN_EQ_0_W as ISO12354_ANNEX_G10_LN_EQ_0_W
from .building import ISO12354_ANNEX_G10_PATH_LN_W as ISO12354_ANNEX_G10_PATH_LN_W
from .building import ISO12354_ANNEX_L1_PATHS as ISO12354_ANNEX_L1_PATHS
from .building import ISO12354_ANNEX_L1_R_PRIME as ISO12354_ANNEX_L1_R_PRIME
from .building import ISO12354_ANNEX_L1_R_PRIME_W as ISO12354_ANNEX_L1_R_PRIME_W
from .building import ISO12354_ANNEX_L2_SIGMA as ISO12354_ANNEX_L2_SIGMA
from .building import ISO12354_ANNEX_L2_SIGMA_F as ISO12354_ANNEX_L2_SIGMA_F
from .building import ISO12354_ANNEX_L3_ETA as ISO12354_ANNEX_L3_ETA
from .building import (
    ISO12354_ANNEX_L3_PRINTED_EXT_ETA_INT as ISO12354_ANNEX_L3_PRINTED_EXT_ETA_INT,
)
from .building import (
    ISO12354_ANNEX_L3_PRINTED_PERIMETER as ISO12354_ANNEX_L3_PRINTED_PERIMETER,
)
from .building import ISO12354_ANNEX_L3_R_SITU as ISO12354_ANNEX_L3_R_SITU
from .building import ISO12354_ANNEX_L4_ABSORPTION as ISO12354_ANNEX_L4_ABSORPTION
from .building import ISO12354_ANNEX_L4_DELTA as ISO12354_ANNEX_L4_DELTA
from .building import ISO12354_ANNEX_L4_DV as ISO12354_ANNEX_L4_DV
from .building import ISO12354_ANNEX_L10_DELTA_RW as ISO12354_ANNEX_L10_DELTA_RW
from .building import ISO12354_ANNEX_L10_PATH_RW as ISO12354_ANNEX_L10_PATH_RW
from .building import ISO12354_ANNEX_L10_R_PRIME_W as ISO12354_ANNEX_L10_R_PRIME_W
from .building import ISO12354_ANNEX_L10_RW as ISO12354_ANNEX_L10_RW
from .building import ISO12354_ANNEX_L_BANDS as ISO12354_ANNEX_L_BANDS
from .building import ISO12354_ANNEX_L_ELEMENTS as ISO12354_ANNEX_L_ELEMENTS
from .building import ISO12354_ANNEX_L_FLOATING_F0 as ISO12354_ANNEX_L_FLOATING_F0
from .building import ISO12354_ANNEX_L_FLOATING_MASS as ISO12354_ANNEX_L_FLOATING_MASS
from .building import (
    ISO12354_ANNEX_L_FLOATING_STIFFNESS as ISO12354_ANNEX_L_FLOATING_STIFFNESS,
)
from .building import ISO12354_ANNEX_L_FLOOR_ETA_INT as ISO12354_ANNEX_L_FLOOR_ETA_INT
from .building import ISO12354_ANNEX_L_KIJ as ISO12354_ANNEX_L_KIJ
from .building import ISO12354_LIGHTWEIGHT_AREA as ISO12354_LIGHTWEIGHT_AREA
from .building import ISO12354_LIGHTWEIGHT_COUPLING as ISO12354_LIGHTWEIGHT_COUPLING
from .building import ISO12354_TABLE_G11_LN_DD as ISO12354_TABLE_G11_LN_DD
from .building import ISO12354_TABLE_G11_LN_DF as ISO12354_TABLE_G11_LN_DF
from .building import ISO12354_TABLE_G11_LN_TOTAL as ISO12354_TABLE_G11_LN_TOTAL
from .building import ISO12354_TABLE_G11_RATINGS as ISO12354_TABLE_G11_RATINGS
from .building import ISO12354_TABLE_G12_DELTA_LDI as ISO12354_TABLE_G12_DELTA_LDI
from .building import ISO12354_TABLE_G12_DELTA_LI as ISO12354_TABLE_G12_DELTA_LI
from .building import ISO12354_TABLE_G12_LN_BARE as ISO12354_TABLE_G12_LN_BARE
from .building import ISO12354_TABLE_G13_DV as ISO12354_TABLE_G13_DV
from .building import ISO12354_TABLE_G13_R_BARE as ISO12354_TABLE_G13_R_BARE
from .building import ISO12354_TABLE_G13_R_WALL as ISO12354_TABLE_G13_R_WALL
from .building import ISO12354_TABLE_L11_R_DF as ISO12354_TABLE_L11_R_DF
from .building import ISO12354_TABLE_L11_R_FF as ISO12354_TABLE_L11_R_FF
from .building import ISO12354_TABLE_L11_R_PRIME as ISO12354_TABLE_L11_R_PRIME
from .building import ISO12354_TABLE_L11_RATINGS as ISO12354_TABLE_L11_RATINGS
from .building import ISO12354_TABLE_L12_DV_FF as ISO12354_TABLE_L12_DV_FF
from .building import ISO12354_TABLE_L12_R_STAR_WALL as ISO12354_TABLE_L12_R_STAR_WALL
from .building import ISO12354_TABLE_L12_R_WALL as ISO12354_TABLE_L12_R_WALL
from .building import ISO12354_TABLE_L12_RD_FLOOR as ISO12354_TABLE_L12_RD_FLOOR
from .building import ISO12354_TABLE_L13_DELTA_R as ISO12354_TABLE_L13_DELTA_R
from .building import ISO12354_TABLE_L13_DV_DF as ISO12354_TABLE_L13_DV_DF
from .building import ISO12354_TABLE_L13_R_BARE as ISO12354_TABLE_L13_R_BARE
from .building import ISO12354_TABLE_L13_R_STAR_BARE as ISO12354_TABLE_L13_R_STAR_BARE
from .building import ISO12354_TABLE_L14_COUPLING as ISO12354_TABLE_L14_COUPLING
from .building import ISO12354_TABLE_L14_LAB_COUPLING as ISO12354_TABLE_L14_LAB_COUPLING
from .building import (
    ISO12354_TABLE_L14_SEPARATING_AREA as ISO12354_TABLE_L14_SEPARATING_AREA,
)
from .building import ISO12354_TABLE_L15_DNF as ISO12354_TABLE_L15_DNF
from .building import ISO12354_TABLE_L15_R13 as ISO12354_TABLE_L15_R13
from .building import ISO12354_TABLE_L16_DV as ISO12354_TABLE_L16_DV
from .building import ISO12354_TABLE_L16_R13_PRED as ISO12354_TABLE_L16_R13_PRED
from .building import ISO12354_TABLE_L16_R_SITU as ISO12354_TABLE_L16_R_SITU
from .building import ISO12999_1_ANNEX_B_FREQ as ISO12999_1_ANNEX_B_FREQ
from .building import ISO12999_1_ANNEX_B_RI as ISO12999_1_ANNEX_B_RI
from .building import ISO12999_1_ANNEX_B_RW as ISO12999_1_ANNEX_B_RW
from .building import ISO12999_1_ANNEX_B_RW_C50_5000 as ISO12999_1_ANNEX_B_RW_C50_5000
from .building import (
    ISO12999_1_ANNEX_B_RW_CTR50_5000 as ISO12999_1_ANNEX_B_RW_CTR50_5000,
)
from .building import ISO12999_1_ANNEX_B_U_CORR_C as ISO12999_1_ANNEX_B_U_CORR_C
from .building import ISO12999_1_ANNEX_B_U_CORR_CTR as ISO12999_1_ANNEX_B_U_CORR_CTR
from .building import ISO12999_1_ANNEX_B_U_CORR_RW as ISO12999_1_ANNEX_B_U_CORR_RW
from .building import ISO12999_1_ANNEX_B_U_UNCORR_C as ISO12999_1_ANNEX_B_U_UNCORR_C
from .building import ISO12999_1_ANNEX_B_U_UNCORR_CTR as ISO12999_1_ANNEX_B_U_UNCORR_CTR
from .building import ISO12999_1_ANNEX_B_UI as ISO12999_1_ANNEX_B_UI
from .building import ISO12999_1_COVERAGE_K_95 as ISO12999_1_COVERAGE_K_95
from .building import (
    ISO12999_1_RW_A_STANDARD_UNCERTAINTY as ISO12999_1_RW_A_STANDARD_UNCERTAINTY,
)
from .building import (
    ISO12999_1_TABLE2_AIRBORNE_A_1000HZ as ISO12999_1_TABLE2_AIRBORNE_A_1000HZ,
)
from .building import ISO15186_1_KC_B1_PRINTED as ISO15186_1_KC_B1_PRINTED
from .building import ISO15186_1_KC_BANDS as ISO15186_1_KC_BANDS
from .building import ISO15186_1_KC_TABLE_B1 as ISO15186_1_KC_TABLE_B1
from .building import ISO15186_1_REF_LP1 as ISO15186_1_REF_LP1
from .building import ISO15186_1_REF_RI as ISO15186_1_REF_RI
from .building import ISO15186_1_REF_RIW as ISO15186_1_REF_RIW
from .building import ISO15186_1_REF_S as ISO15186_1_REF_S
from .building import ISO15186_1_REF_SM as ISO15186_1_REF_SM
from .building import ISO15186_3_ANNEX_A_BANDS as ISO15186_3_ANNEX_A_BANDS
from .building import ISO15186_3_ANNEX_A_PRESSURE as ISO15186_3_ANNEX_A_PRESSURE
from .building import ISO15186_3_ANNEX_A_TEMPERATURE as ISO15186_3_ANNEX_A_TEMPERATURE
from .building import ISO15186_3_PLASTER_AREA as ISO15186_3_PLASTER_AREA
from .building import ISO15186_3_PLASTER_SURFACE_MASS as ISO15186_3_PLASTER_SURFACE_MASS
from .building import ISO15186_3_PLASTER_TABLE_A1 as ISO15186_3_PLASTER_TABLE_A1
from .building import ISO16283_3_R45_AREA_M2 as ISO16283_3_R45_AREA_M2
from .building import ISO16283_3_R45_EXPECTED_DB as ISO16283_3_R45_EXPECTED_DB
from .building import (
    ISO16283_3_R45_LOUDSPEAKER_CORRECTION_DB as ISO16283_3_R45_LOUDSPEAKER_CORRECTION_DB,
)
from .building import ISO16283_3_R45_RECEIVE_LEVEL_DB as ISO16283_3_R45_RECEIVE_LEVEL_DB
from .building import ISO16283_3_R45_REVERB_TIME_S as ISO16283_3_R45_REVERB_TIME_S
from .building import ISO16283_3_R45_SURFACE_LEVEL_DB as ISO16283_3_R45_SURFACE_LEVEL_DB
from .building import ISO16283_3_R45_VOLUME_M3 as ISO16283_3_R45_VOLUME_M3
from .building import ISO16283_LF_BANDS_HZ as ISO16283_LF_BANDS_HZ
from .building import ISO16283_LF_CORNER_LEVELS as ISO16283_LF_CORNER_LEVELS
from .building import ISO16283_LF_CORNER_MAXIMA as ISO16283_LF_CORNER_MAXIMA
from .building import ISO16283_LF_DEFAULT_LEVELS as ISO16283_LF_DEFAULT_LEVELS
from .building import ISO16283_LF_T63_OCTAVE_S as ISO16283_LF_T63_OCTAVE_S
from .building import ISO16283_LF_TRIGGER_CASES as ISO16283_LF_TRIGGER_CASES
from .building import ISO16283_LF_VOLUME_LIMIT_M3 as ISO16283_LF_VOLUME_LIMIT_M3
from .calibrators import (
    IEC60942_ABBREVIATED_FREQUENCY as IEC60942_ABBREVIATED_FREQUENCY,
)
from .calibrators import (
    IEC60942_ABBREVIATED_REDUCTIONS as IEC60942_ABBREVIATED_REDUCTIONS,
)
from .calibrators import IEC60942_FIELD_IMMUNITY as IEC60942_FIELD_IMMUNITY
from .calibrators import IEC60942_FIELD_IMMUNITY_MAX_U as IEC60942_FIELD_IMMUNITY_MAX_U
from .calibrators import IEC60942_SUPPLY_VOLTAGE_MAX_U as IEC60942_SUPPLY_VOLTAGE_MAX_U
from .calibrators import IEC60942_TABLE2 as IEC60942_TABLE2
from .calibrators import IEC60942_TABLE3 as IEC60942_TABLE3
from .calibrators import IEC60942_TABLE4 as IEC60942_TABLE4
from .calibrators import IEC60942_TABLE5 as IEC60942_TABLE5
from .calibrators import IEC60942_TABLE6 as IEC60942_TABLE6
from .calibrators import IEC60942_TABLE7 as IEC60942_TABLE7
from .calibrators import IEC60942_TABLE_A1 as IEC60942_TABLE_A1
from .calibrators import IEC60942_TABLE_A2 as IEC60942_TABLE_A2
from .calibrators import IEC60942_TABLE_A3 as IEC60942_TABLE_A3
from .calibrators import IEC60942_TABLE_A4 as IEC60942_TABLE_A4
from .calibrators import IEC60942_TABLE_A5 as IEC60942_TABLE_A5
from .calibrators import IEC60942_TABLE_E1 as IEC60942_TABLE_E1
from .calibrators import IEC61672_1_TABLE_C1 as IEC61672_1_TABLE_C1
from .calibrators import TC29_REASONS as TC29_REASONS
from .comparison_calibration import (
    BARHAM_2014_SPEED_OF_SOUND as BARHAM_2014_SPEED_OF_SOUND,
)
from .comparison_calibration import (
    BARHAM_2014_TABLE_1 as BARHAM_2014_TABLE_1,
)
from .comparison_calibration import (
    BARHAM_2014_TABLE_2_CALCULATED_DB as BARHAM_2014_TABLE_2_CALCULATED_DB,
)
from .comparison_calibration import (
    GUM_F123_EXAMPLE_2_CORRELATION as GUM_F123_EXAMPLE_2_CORRELATION,
)
from .comparison_calibration import (
    GUM_F123_EXAMPLE_2_STANDARD_RELATIVE as GUM_F123_EXAMPLE_2_STANDARD_RELATIVE,
)
from .comparison_calibration import (
    IEC61094_1_KAPPA_REFERENCE as IEC61094_1_KAPPA_REFERENCE,
)
from .comparison_calibration import (
    IEC61094_5_D3_COMBINED_DB as IEC61094_5_D3_COMBINED_DB,
)
from .comparison_calibration import (
    IEC61094_5_D3_EXPANDED_DB as IEC61094_5_D3_EXPANDED_DB,
)
from .comparison_calibration import (
    IEC61094_5_D3_LINEAR_COMBINED_DB as IEC61094_5_D3_LINEAR_COMBINED_DB,
)
from .comparison_calibration import (
    IEC61094_5_D3_PRINTED_COMBINED_DB as IEC61094_5_D3_PRINTED_COMBINED_DB,
)
from .comparison_calibration import (
    IEC61094_5_D3_PRINTED_EXPANDED_DB as IEC61094_5_D3_PRINTED_EXPANDED_DB,
)
from .comparison_calibration import (
    IEC61094_5_TABLE_A1_DB as IEC61094_5_TABLE_A1_DB,
)
from .comparison_calibration import (
    IEC61094_5_TABLE_A1_RELATIVE_EXPANDED as IEC61094_5_TABLE_A1_RELATIVE_EXPANDED,
)
from .comparison_calibration import (
    IEC61094_5_TABLE_D1_STANDARD_DB as IEC61094_5_TABLE_D1_STANDARD_DB,
)
from .comparison_calibration import (
    IEC61094_5_TABLE_D1_STATED as IEC61094_5_TABLE_D1_STATED,
)
from .comparison_calibration import (
    IEC61094_8_B22_LARGE_ROOM_STEP_HZ as IEC61094_8_B22_LARGE_ROOM_STEP_HZ,
)
from .comparison_calibration import (
    IEC61094_8_B22_SMALL_ROOM as IEC61094_8_B22_SMALL_ROOM,
)
from .comparison_calibration import (
    IEC61094_8_B61_ZERO_RATIO as IEC61094_8_B61_ZERO_RATIO,
)
from .comparison_calibration import IEC61094_8_TABLE_1_DB as IEC61094_8_TABLE_1_DB
from .comparison_calibration import (
    IEC61094_8_TABLE_1_TEXT as IEC61094_8_TABLE_1_TEXT,
)
from .comparison_calibration import (
    IEC61094_8_TABLE_2_SOURCES as IEC61094_8_TABLE_2_SOURCES,
)
from .comparison_calibration import (
    IEC61094_8_TABLE_2_SUBCLAUSES as IEC61094_8_TABLE_2_SUBCLAUSES,
)
from .comparison_calibration import (
    IEC61094_REFERENCE_CONDITIONS as IEC61094_REFERENCE_CONDITIONS,
)
from .comparison_calibration import (
    JARVIS_1996_AIR as JARVIS_1996_AIR,
)
from .comparison_calibration import (
    JARVIS_1996_GRAPH_AT_20KHZ_DB as JARVIS_1996_GRAPH_AT_20KHZ_DB,
)
from .comparison_calibration import (
    JARVIS_1996_GRAPH_DIP as JARVIS_1996_GRAPH_DIP,
)
from .comparison_calibration import (
    JARVIS_1996_GRAPH_PHASE_AT_20KHZ_DEG as JARVIS_1996_GRAPH_PHASE_AT_20KHZ_DEG,
)
from .comparison_calibration import (
    JARVIS_1996_GRAPH_PHASE_PEAK as JARVIS_1996_GRAPH_PHASE_PEAK,
)
from .comparison_calibration import (
    JARVIS_1996_LS2P as JARVIS_1996_LS2P,
)
from .comparison_calibration import (
    JARVIS_1996_TUBE as JARVIS_1996_TUBE,
)
from .comparison_calibration import (
    JARVIS_1996_VOLUME_M3 as JARVIS_1996_VOLUME_M3,
)
from .comparison_calibration import (
    JARVIS_1996_WS2P as JARVIS_1996_WS2P,
)
from .damping import VER_BERANEK_14_1 as VER_BERANEK_14_1
from .damping import VER_BERANEK_14_1_COLUMNS as VER_BERANEK_14_1_COLUMNS
from .diffusion import COX_B_BANDS_HZ as COX_B_BANDS_HZ
from .diffusion import COX_B_DIFFUSION as COX_B_DIFFUSION
from .din45672_3_annex_a import DIN45672_3_TABLE_A1 as DIN45672_3_TABLE_A1
from .din45672_3_annex_a import DIN45672_3_TABLE_A2 as DIN45672_3_TABLE_A2
from .din45672_3_annex_a import DIN45672_3_TABLE_A3 as DIN45672_3_TABLE_A3
from .din45672_3_annex_a import DIN45672_3_TABLE_A4 as DIN45672_3_TABLE_A4
from .din45672_3_annex_a import DIN45672_3_TABLE_A5 as DIN45672_3_TABLE_A5
from .din45672_3_annex_a import DIN45672_3_TABLE_A6 as DIN45672_3_TABLE_A6
from .din45672_3_annex_a import (
    TABLE_A1_A2_FLOOR_FREQUENCIES as TABLE_A1_A2_FLOOR_FREQUENCIES,
)
from .duct_walls import ASHRAE_49_BANDS_HZ as ASHRAE_49_BANDS_HZ
from .duct_walls import ASHRAE_49_CREDITS as ASHRAE_49_CREDITS
from .duct_walls import ASHRAE_49_DUCT_WALLS as ASHRAE_49_DUCT_WALLS
from .duct_walls import (
    ASHRAE_49_INHERITED_DIAMETERS as ASHRAE_49_INHERITED_DIAMETERS,
)
from .duct_walls import ASHRAE_49_TABLE_40 as ASHRAE_49_TABLE_40
from .duct_walls import (
    ASHRAE_49_TABLE_40_BANDS_HZ as ASHRAE_49_TABLE_40_BANDS_HZ,
)
from .duct_walls import ASHRAE_49_TABLE_TITLES as ASHRAE_49_TABLE_TITLES
from .electroacoustics import CLIPPED_SINE_B1 as CLIPPED_SINE_B1
from .electroacoustics import CLIPPED_SINE_B3 as CLIPPED_SINE_B3
from .electroacoustics import CLIPPED_SINE_B5 as CLIPPED_SINE_B5
from .electroacoustics import CLIPPED_SINE_B7 as CLIPPED_SINE_B7
from .electroacoustics import CLIPPED_SINE_B9 as CLIPPED_SINE_B9
from .electroacoustics import CLIPPED_SINE_THD_F as CLIPPED_SINE_THD_F
from .electroacoustics import COHERENCE_EXPECTED as COHERENCE_EXPECTED
from .electroacoustics import COHERENCE_SNR as COHERENCE_SNR
from .electroacoustics import DISTORTION_D2 as DISTORTION_D2
from .electroacoustics import DISTORTION_HARMONICS as DISTORTION_HARMONICS
from .electroacoustics import DISTORTION_THD_F as DISTORTION_THD_F
from .electroacoustics import DISTORTION_THD_R as DISTORTION_THD_R
from .electroacoustics import ITU_R_468_AES17_OFFSET_DB as ITU_R_468_AES17_OFFSET_DB
from .electroacoustics import ITU_R_468_AES17_ROWS as ITU_R_468_AES17_ROWS
from .electroacoustics import ITU_R_468_AES17_TOL_DB as ITU_R_468_AES17_TOL_DB
from .electroacoustics import (
    ITU_R_468_NETWORK_VS_TABLE1_DB as ITU_R_468_NETWORK_VS_TABLE1_DB,
)
from .electroacoustics import ITU_R_468_TABLE1 as ITU_R_468_TABLE1
from .electroacoustics import (
    ITU_R_468_TABLE1_ROUNDING_DB as ITU_R_468_TABLE1_ROUNDING_DB,
)
from .emission import IEC61043_PHASE_FREQUENCY_HZ as IEC61043_PHASE_FREQUENCY_HZ
from .emission import IEC61043_PHASE_INDEX_DB as IEC61043_PHASE_INDEX_DB
from .emission import IEC61043_PHASE_MISMATCH_DEG as IEC61043_PHASE_MISMATCH_DEG
from .emission import IEC61043_PHASE_SPACING_M as IEC61043_PHASE_SPACING_M
from .emission import IEC61043_TABLE2 as IEC61043_TABLE2
from .emission import ISO3745_C1_REFERENCE as ISO3745_C1_REFERENCE
from .emission import ISO3745_K1_EDGE_BACKGROUND as ISO3745_K1_EDGE_BACKGROUND
from .emission import ISO3745_K1_EDGE_FLOOR as ISO3745_K1_EDGE_FLOOR
from .emission import ISO3745_K1_EDGE_FREQUENCY as ISO3745_K1_EDGE_FREQUENCY
from .emission import ISO3745_K1_EDGE_LEVEL as ISO3745_K1_EDGE_LEVEL
from .emission import ISO3745_U_COVERAGE as ISO3745_U_COVERAGE
from .emission import ISO3745_U_EXPANDED as ISO3745_U_EXPANDED
from .emission import ISO3745_U_SIGMA_OMC as ISO3745_U_SIGMA_OMC
from .emission import ISO3745_U_SIGMA_R0 as ISO3745_U_SIGMA_R0
from .emission import ISO5136_ANNEX_D_A0 as ISO5136_ANNEX_D_A0
from .emission import ISO5136_ANNEX_D_A1 as ISO5136_ANNEX_D_A1
from .emission import ISO5136_ANNEX_D_DIAMETER as ISO5136_ANNEX_D_DIAMETER
from .emission import ISO5136_ANNEX_D_FREQUENCY as ISO5136_ANNEX_D_FREQUENCY
from .emission import ISO5136_ANNEX_D_INLET as ISO5136_ANNEX_D_INLET
from .emission import ISO5136_ANNEX_D_OUTLET as ISO5136_ANNEX_D_OUTLET
from .emission import ISO5136_BANDS as ISO5136_BANDS
from .emission import ISO5136_C_NORMAL as ISO5136_C_NORMAL
from .emission import ISO5136_COVERAGE_FACTOR as ISO5136_COVERAGE_FACTOR
from .emission import ISO5136_DUCT_DIAMETER_RANGE as ISO5136_DUCT_DIAMETER_RANGE
from .emission import ISO5136_MAX_VELOCITY as ISO5136_MAX_VELOCITY
from .emission import ISO5136_RHO_C_0 as ISO5136_RHO_C_0
from .emission import ISO5136_S0 as ISO5136_S0
from .emission import (
    ISO5136_SAMPLING_TUBE_INFORMATIVE_VELOCITY as ISO5136_SAMPLING_TUBE_INFORMATIVE_VELOCITY,
)
from .emission import ISO5136_TABLE_2_SIGMA_R as ISO5136_TABLE_2_SIGMA_R
from .emission import ISO5136_TABLE_3_SIGMA_R as ISO5136_TABLE_3_SIGMA_R
from .emission import ISO5136_TABLE_C1 as ISO5136_TABLE_C1
from .emission import ISO5136_TABLE_D1 as ISO5136_TABLE_D1
from .emission import ISO5136_TABLE_D1_TOLERANCE_DB as ISO5136_TABLE_D1_TOLERANCE_DB
from .emission import ISO5136_TABLE_D1_VELOCITIES as ISO5136_TABLE_D1_VELOCITIES
from .emission import ISO8297_NOTE_11_DB as ISO8297_NOTE_11_DB
from .emission import ISO8297_NOTE_11_RATIOS as ISO8297_NOTE_11_RATIOS
from .emission import ISO8297_TABLE_1 as ISO8297_TABLE_1
from .emission import ISO8297_TABLE_2 as ISO8297_TABLE_2
from .emission import ISO8297_TABLE_3 as ISO8297_TABLE_3
from .emission import ISO9295_FREQUENCIES_HZ as ISO9295_FREQUENCIES_HZ
from .emission import ISO9295_HUMIDITIES_PERCENT as ISO9295_HUMIDITIES_PERCENT
from .emission import ISO9295_MISPRINT_COUNT as ISO9295_MISPRINT_COUNT
from .emission import ISO9295_MISPRINTED_CELLS as ISO9295_MISPRINTED_CELLS
from .emission import ISO9295_TABLE_1_NP_PER_M as ISO9295_TABLE_1_NP_PER_M
from .emission import ISO9295_TABLE_1_TEMPERATURES_C as ISO9295_TABLE_1_TEMPERATURES_C
from .emission import ISO9295_TABLE_2_NP_PER_M as ISO9295_TABLE_2_NP_PER_M
from .emission import ISO9295_TABLE_2_TEMPERATURES_C as ISO9295_TABLE_2_TEMPERATURES_C
from .emission import ISO9295_TABLE_KELVIN_OFFSET as ISO9295_TABLE_KELVIN_OFFSET
from .emission import ISO9614_1_BAND_ROWS as ISO9614_1_BAND_ROWS
from .emission import ISO9614_1_TABLE_1_K as ISO9614_1_TABLE_1_K
from .emission import ISO9614_1_TABLE_2_S as ISO9614_1_TABLE_2_S
from .emission import ISO9614_1_TABLE_2_S_A_WEIGHTED as ISO9614_1_TABLE_2_S_A_WEIGHTED
from .emission import ISO9614_1_TABLE_B1_A_WEIGHTED as ISO9614_1_TABLE_B1_A_WEIGHTED
from .emission import ISO9614_1_TABLE_B1_ALL_BANDS as ISO9614_1_TABLE_B1_ALL_BANDS
from .emission import ISO9614_1_TABLE_B2_C as ISO9614_1_TABLE_B2_C
from .emission import ISO9614_1_TABLE_B2_C_A_WEIGHTED as ISO9614_1_TABLE_B2_C_A_WEIGHTED
from .emission import ISO9614_1_TABLE_B3 as ISO9614_1_TABLE_B3
from .emission import ISO9614_3_UNIFORM_AREAS as ISO9614_3_UNIFORM_AREAS
from .emission import ISO9614_3_UNIFORM_LW as ISO9614_3_UNIFORM_LW
from .emission import ISO9614_3_UNIFORM_POWER as ISO9614_3_UNIFORM_POWER
from .environment import BIES_GROUND_CLASSES as BIES_GROUND_CLASSES
from .environment import CNOSSOS_A_WEIGHTING_TABLE as CNOSSOS_A_WEIGHTING_TABLE
from .environment import CNOSSOS_RAIL_2015_WAVELENGTHS as CNOSSOS_RAIL_2015_WAVELENGTHS
from .environment import CNOSSOS_RAIL_BANDS as CNOSSOS_RAIL_BANDS
from .environment import CNOSSOS_RAIL_G1A_CAST_IRON as CNOSSOS_RAIL_G1A_CAST_IRON
from .environment import CNOSSOS_RAIL_G1A_COMPOSITE as CNOSSOS_RAIL_G1A_COMPOSITE
from .environment import CNOSSOS_RAIL_G1A_NON_TREAD as CNOSSOS_RAIL_G1A_NON_TREAD
from .environment import CNOSSOS_RAIL_G1B_E as CNOSSOS_RAIL_G1B_E
from .environment import CNOSSOS_RAIL_G1B_M as CNOSSOS_RAIL_G1B_M
from .environment import CNOSSOS_RAIL_G2 as CNOSSOS_RAIL_G2
from .environment import CNOSSOS_RAIL_G3A as CNOSSOS_RAIL_G3A
from .environment import CNOSSOS_RAIL_G3B as CNOSSOS_RAIL_G3B
from .environment import CNOSSOS_RAIL_G3C as CNOSSOS_RAIL_G3C
from .environment import CNOSSOS_RAIL_G4 as CNOSSOS_RAIL_G4
from .environment import CNOSSOS_RAIL_G5 as CNOSSOS_RAIL_G5
from .environment import CNOSSOS_RAIL_G6_A as CNOSSOS_RAIL_G6_A
from .environment import CNOSSOS_RAIL_G6_ALPHA as CNOSSOS_RAIL_G6_ALPHA
from .environment import CNOSSOS_RAIL_G6_B as CNOSSOS_RAIL_G6_B
from .environment import CNOSSOS_RAIL_G7 as CNOSSOS_RAIL_G7
from .environment import CNOSSOS_RAIL_WAVELENGTHS as CNOSSOS_RAIL_WAVELENGTHS
from .environment import (
    CNOSSOS_RAIL_WHEEL_WAVELENGTHS as CNOSSOS_RAIL_WHEEL_WAVELENGTHS,
)
from .environment import CNOSSOS_ROAD_BANDS as CNOSSOS_ROAD_BANDS
from .environment import CNOSSOS_ROAD_TABLE_F1 as CNOSSOS_ROAD_TABLE_F1
from .environment import CNOSSOS_ROAD_TABLE_F2 as CNOSSOS_ROAD_TABLE_F2
from .environment import CNOSSOS_ROAD_TABLE_F3 as CNOSSOS_ROAD_TABLE_F3
from .environment import CNOSSOS_ROAD_TABLE_F4 as CNOSSOS_ROAD_TABLE_F4
from .environment import (
    CNOSSOS_ROAD_TABLE_F4_SPEED_RANGE as CNOSSOS_ROAD_TABLE_F4_SPEED_RANGE,
)
from .environment import (
    CNOSSOS_ROAD_TEMPERATURE_COEFFICIENTS_DB_PER_C as CNOSSOS_ROAD_TEMPERATURE_COEFFICIENTS_DB_PER_C,
)
from .environment import DIN45681_A1_BANDWIDTHS as DIN45681_A1_BANDWIDTHS
from .environment import DIN45681_I3_KT as DIN45681_I3_KT
from .environment import DIN45681_I3_MEAN_AUDIBILITY as DIN45681_I3_MEAN_AUDIBILITY
from .environment import DIN45681_I6_6FG as DIN45681_I6_6FG
from .environment import DIN45681_I6_6FG_TONE_LEVELS as DIN45681_I6_6FG_TONE_LEVELS
from .environment import DIN45681_I9_FREQUENCIES as DIN45681_I9_FREQUENCIES
from .environment import DIN45681_I9_LEVELS as DIN45681_I9_LEVELS
from .environment import DIN45681_I10_5FG as DIN45681_I10_5FG
from .environment import DIN45681_I10_DECISIVE as DIN45681_I10_DECISIVE
from .environment import DIN45681_I10_K4 as DIN45681_I10_K4
from .environment import DIN45681_I10_K5 as DIN45681_I10_K5
from .environment import DIN45681_I11_J45 as DIN45681_I11_J45
from .environment import DIN45681_I11_J48 as DIN45681_I11_J48
from .environment import DIN45681_LINE_SPACING as DIN45681_LINE_SPACING
from .environment import EMBLETON_SHARED_GROUND as EMBLETON_SHARED_GROUND
from .environment import ISO1996_2_G2_COMBINED as ISO1996_2_G2_COMBINED
from .environment import ISO1996_2_G2_CONTRIBUTIONS as ISO1996_2_G2_CONTRIBUTIONS
from .environment import ISO1996_2_G2_EXPANDED as ISO1996_2_G2_EXPANDED
from .environment import ISO1996_2_TONAL_EXAMPLE3 as ISO1996_2_TONAL_EXAMPLE3
from .environment import ISO1996_2_TONAL_EXAMPLES as ISO1996_2_TONAL_EXAMPLES
from .environment import ISO1996_3_RAMP_ADJUSTMENT as ISO1996_3_RAMP_ADJUSTMENT
from .environment import (
    ISO1996_3_RAMP_LEVEL_DIFFERENCE as ISO1996_3_RAMP_LEVEL_DIFFERENCE,
)
from .environment import ISO1996_3_RAMP_ONSET_RATE as ISO1996_3_RAMP_ONSET_RATE
from .environment import ISO1996_3_RAMP_PROMINENCE as ISO1996_3_RAMP_PROMINENCE
from .environment import ISO9613_1_TABLE1 as ISO9613_1_TABLE1
from .environment import ISO9613_1_TABLE1_CORNER as ISO9613_1_TABLE1_CORNER
from .environment import ISO9613_1_TABLE1_MID as ISO9613_1_TABLE1_MID
from .environment import ISO9613_2_ADIV_100M as ISO9613_2_ADIV_100M
from .environment import ISO9613_2_BARRIER_CAP_DOUBLE as ISO9613_2_BARRIER_CAP_DOUBLE
from .environment import ISO9613_2_BARRIER_CAP_SINGLE as ISO9613_2_BARRIER_CAP_SINGLE
from .environment import (
    ISO9613_2_GROUND_AGR_250_POROUS as ISO9613_2_GROUND_AGR_250_POROUS,
)
from .environment import ISO9613_2_GROUND_BPRIME_ZERO as ISO9613_2_GROUND_BPRIME_ZERO
from .environment import ISO9613_2_TABLE2 as ISO9613_2_TABLE2
from .environment import ISO9613_2_TABLE2_BANDS as ISO9613_2_TABLE2_BANDS
from .environment import ISO20065_ANNEX_E_TONES as ISO20065_ANNEX_E_TONES
from .environment import ISO20065_AV_137 as ISO20065_AV_137
from .environment import ISO20065_AV_592 as ISO20065_AV_592
from .environment import (
    ISO20065_DECISIVE_AUDIBILITIES as ISO20065_DECISIVE_AUDIBILITIES,
)
from .environment import ISO20065_E1_FREQUENCIES as ISO20065_E1_FREQUENCIES
from .environment import ISO20065_E1_LEVELS as ISO20065_E1_LEVELS
from .environment import ISO20065_E1_LS as ISO20065_E1_LS
from .environment import ISO20065_E1_LT as ISO20065_E1_LT
from .environment import ISO20065_E1_LT_FG as ISO20065_E1_LT_FG
from .environment import ISO20065_E1_NOTE1_LS as ISO20065_E1_NOTE1_LS
from .environment import ISO20065_E1_TONE_FREQUENCIES as ISO20065_E1_TONE_FREQUENCIES
from .environment import ISO20065_E1_TONE_LS as ISO20065_E1_TONE_LS
from .environment import ISO20065_E2_AV as ISO20065_E2_AV
from .environment import ISO20065_E2_BAND_LIMITS as ISO20065_E2_BAND_LIMITS
from .environment import ISO20065_E2_FG_TONE_LEVELS as ISO20065_E2_FG_TONE_LEVELS
from .environment import ISO20065_E2_FG_U as ISO20065_E2_FG_U
from .environment import ISO20065_E2_LG as ISO20065_E2_LG
from .environment import ISO20065_E2_U as ISO20065_E2_U
from .environment import ISO20065_E3_FG as ISO20065_E3_FG
from .environment import ISO20065_E3_TONES as ISO20065_E3_TONES
from .environment import ISO20065_E4_DECISIVE_ROWS as ISO20065_E4_DECISIVE_ROWS
from .environment import ISO20065_E4_MEAN_UNCERTAINTY as ISO20065_E4_MEAN_UNCERTAINTY
from .environment import ISO20065_FD_137 as ISO20065_FD_137
from .environment import ISO20065_FD_212 as ISO20065_FD_212
from .environment import ISO20065_LG_137 as ISO20065_LG_137
from .environment import ISO20065_LINE_SPACING as ISO20065_LINE_SPACING
from .environment import ISO20065_MEAN_AUDIBILITY as ISO20065_MEAN_AUDIBILITY
from .environment import NTACOU112_ADJUSTMENT_P10 as NTACOU112_ADJUSTMENT_P10
from .environment import NTACOU112_PROMINENCE as NTACOU112_PROMINENCE
from .environment import (
    cnossos_rail_2015_frequency_tables as cnossos_rail_2015_frequency_tables,
)
from .environment import cnossos_rail_2015_vehicles as cnossos_rail_2015_vehicles
from .environment import (
    cnossos_rail_2015_wavelength_tables as cnossos_rail_2015_wavelength_tables,
)
from .environment import cnossos_rail_workbook_cases as cnossos_rail_workbook_cases
from .environment import (
    cnossos_road_2015_coefficients as cnossos_road_2015_coefficients,
)
from .environment import cnossos_road_2015_surfaces as cnossos_road_2015_surfaces
from .environment import cnossos_road_workbook_cases as cnossos_road_workbook_cases
from .filters import ANSIS14_F5 as ANSIS14_F5
from .filters import ANSIS14_K2 as ANSIS14_K2
from .filters import ANSIS14_TABLE4_B as ANSIS14_TABLE4_B
from .filters import ANSIS14_TABLE5 as ANSIS14_TABLE5
from .filters import IEC537_NASA_TABLE_SLD1 as IEC537_NASA_TABLE_SLD1
from .filters import IEC651_TABLE5 as IEC651_TABLE5
from .filters import IEC61012_AU_HF as IEC61012_AU_HF
from .filters import IEC61012_TABLE1 as IEC61012_TABLE1
from .filters import IEC61012_TABLE2_POLES_HZ as IEC61012_TABLE2_POLES_HZ
from .filters import IEC61260_1_BANDWIDTH_LIMITS_DB as IEC61260_1_BANDWIDTH_LIMITS_DB
from .filters import IEC61260_1_LINEARITY_LIMITS_DB as IEC61260_1_LINEARITY_LIMITS_DB
from .filters import IEC61260_1_SUMMATION_LIMITS_DB as IEC61260_1_SUMMATION_LIMITS_DB
from .filters import IEC61260_1_TABLE_B1_ATTENUATION as IEC61260_1_TABLE_B1_ATTENUATION
from .filters import IEC61260_1_TABLE_B1_LINEARITY as IEC61260_1_TABLE_B1_LINEARITY
from .filters import IEC61260_1_TABLE_C1 as IEC61260_1_TABLE_C1
from .filters import (
    IEC61260_1_TIME_INVARIANCE_LIMITS_DB as IEC61260_1_TIME_INVARIANCE_LIMITS_DB,
)
from .filters import IEC61260_3_C2 as IEC61260_3_C2
from .filters import IEC61260_3_TABLE_1 as IEC61260_3_TABLE_1
from .filters import IEC61260_3_TABLE_C1 as IEC61260_3_TABLE_C1
from .filters import (
    IEC61260_1995_INTEGRATED_RESPONSE_LIMITS_DB as IEC61260_1995_INTEGRATED_RESPONSE_LIMITS_DB,
)
from .filters import (
    IEC61260_1995_INTEGRATION_SPAN_BANDWIDTHS as IEC61260_1995_INTEGRATION_SPAN_BANDWIDTHS,
)
from .filters import IEC61260_1995_PASSBAND_MAX as IEC61260_1995_PASSBAND_MAX
from .filters import IEC61260_1995_PASSBAND_MIN as IEC61260_1995_PASSBAND_MIN
from .filters import IEC61260_1995_STOPBAND_MIN as IEC61260_1995_STOPBAND_MIN
from .filters import (
    IEC61260_1995_SUMMATION_LIMITS_DB as IEC61260_1995_SUMMATION_LIMITS_DB,
)
from .filters import IEC61260_A35_INPUTS as IEC61260_A35_INPUTS
from .filters import IEC61260_A35_PRINTED as IEC61260_A35_PRINTED
from .filters import IEC61260_B5 as IEC61260_B5
from .filters import IEC61260_E34_EXAMPLES as IEC61260_E34_EXAMPLES
from .filters import IEC61260_TABLE_F1 as IEC61260_TABLE_F1
from .filters import IEC61672_TABLE3 as IEC61672_TABLE3
from .filters import INF as INF
from .filters import ISO7196_G_TOLERANCE_DB as ISO7196_G_TOLERANCE_DB
from .filters import ISO7196_TABLE2 as ISO7196_TABLE2
from .filters import LIBROSA_D_WEIGHTING_CONSTS as LIBROSA_D_WEIGHTING_CONSTS
from .free_field_corrections import IEC62585_MAXIMA as IEC62585_MAXIMA
from .free_field_corrections import (
    IEC62585_REPEATABILITY_DOF as IEC62585_REPEATABILITY_DOF,
)
from .free_field_corrections import (
    IEC62585_STATIC_PRESSURE_EXPANDED_DB as IEC62585_STATIC_PRESSURE_EXPANDED_DB,
)
from .free_field_corrections import (
    IEC62585_STATIC_PRESSURE_LIMIT_KPA as IEC62585_STATIC_PRESSURE_LIMIT_KPA,
)
from .free_field_corrections import IEC62585_TABLE_H1_KHZ as IEC62585_TABLE_H1_KHZ
from .free_field_corrections import (
    IEC62585_TABLE_I2_COMBINED_DB as IEC62585_TABLE_I2_COMBINED_DB,
)
from .free_field_corrections import (
    IEC62585_TABLE_I2_EFFECTIVE_DOF as IEC62585_TABLE_I2_EFFECTIVE_DOF,
)
from .free_field_corrections import (
    IEC62585_TABLE_I2_EXPANDED_DB as IEC62585_TABLE_I2_EXPANDED_DB,
)
from .free_field_corrections import (
    IEC62585_TABLE_I2_PRINTED_EXPANDED_DB as IEC62585_TABLE_I2_PRINTED_EXPANDED_DB,
)
from .free_field_corrections import (
    IEC62585_TABLE_I2_PRINTED_K as IEC62585_TABLE_I2_PRINTED_K,
)
from .free_field_corrections import (
    IEC62585_TABLE_I2_STANDARD_DB as IEC62585_TABLE_I2_STANDARD_DB,
)
from .free_field_corrections import (
    IEC62585_TABLE_I2_VALUES_DB as IEC62585_TABLE_I2_VALUES_DB,
)
from .free_field_corrections import (
    IEC62585_TABLE_I3_COMBINED_DB as IEC62585_TABLE_I3_COMBINED_DB,
)
from .free_field_corrections import (
    IEC62585_TABLE_I3_DOF_ABOVE as IEC62585_TABLE_I3_DOF_ABOVE,
)
from .free_field_corrections import (
    IEC62585_TABLE_I3_EXPANDED_DB as IEC62585_TABLE_I3_EXPANDED_DB,
)
from .free_field_corrections import IEC62585_TABLE_I3_K as IEC62585_TABLE_I3_K
from .free_field_corrections import (
    IEC62585_TABLE_I3_STANDARD_DB as IEC62585_TABLE_I3_STANDARD_DB,
)
from .free_field_corrections import (
    IEC62585_TABLE_I3_VALUES_DB as IEC62585_TABLE_I3_VALUES_DB,
)
from .gases import BIES_C2_GASES as BIES_C2_GASES
from .gases import BIES_C2_MISPRINTED as BIES_C2_MISPRINTED
from .gases import FORMULA_MASS_TOLERANCE as FORMULA_MASS_TOLERANCE
from .gases import FORMULA_MASSES_G_MOL as FORMULA_MASSES_G_MOL
from .gases import HOPKINS_A1_COMPRESSIBILITY_GAP as HOPKINS_A1_COMPRESSIBILITY_GAP
from .gases import HOPKINS_A1_GASES as HOPKINS_A1_GASES
from .gases import HOPKINS_A1_IDEAL_DENSITY_GASES as HOPKINS_A1_IDEAL_DENSITY_GASES
from .gases import HOPKINS_A1_STATIC_PRESSURE_PA as HOPKINS_A1_STATIC_PRESSURE_PA
from .gases import HOPKINS_A1_TEMPERATURE_C as HOPKINS_A1_TEMPERATURE_C
from .gases import SHARED_GAS_TOLERANCE as SHARED_GAS_TOLERANCE
from .gases import SHARED_GASES as SHARED_GASES
from .headphones import (
    IEC60268_1_FIGURE2_MIN_LOAD_OHM as IEC60268_1_FIGURE2_MIN_LOAD_OHM,
)
from .headphones import IEC60268_1_FIGURE2_OHM_FARAD as IEC60268_1_FIGURE2_OHM_FARAD
from .headphones import (
    IEC60268_1_FULL_RANGE_EXCESS_DB as IEC60268_1_FULL_RANGE_EXCESS_DB,
)
from .headphones import (
    IEC60268_1_STANDARD_REFERENCE_FREQUENCY_HZ as IEC60268_1_STANDARD_REFERENCE_FREQUENCY_HZ,
)
from .headphones import IEC60268_1_TABLE_II as IEC60268_1_TABLE_II
from .headphones import IEC60268_7_ANNEX_B as IEC60268_7_ANNEX_B
from .headphones import (
    IEC60268_7_DIFFERENCE_FREQUENCY_HZ as IEC60268_7_DIFFERENCE_FREQUENCY_HZ,
)
from .headphones import IEC60268_7_FORMULA3_PRINTED_HZ as IEC60268_7_FORMULA3_PRINTED_HZ
from .headphones import (
    IEC60268_7_IEC61938_SOURCE_EMF_V as IEC60268_7_IEC61938_SOURCE_EMF_V,
)
from .headphones import (
    IEC60268_7_IEC61938_SOURCE_IMPEDANCE_OHM as IEC60268_7_IEC61938_SOURCE_IMPEDANCE_OHM,
)
from .headphones import IEC60268_7_IMPEDANCE_CODES as IEC60268_7_IMPEDANCE_CODES
from .headphones import IEC60268_7_IMPEDANCE_RANGE_HZ as IEC60268_7_IMPEDANCE_RANGE_HZ
from .headphones import IEC60268_7_LEVEL_MATCH_DB as IEC60268_7_LEVEL_MATCH_DB
from .headphones import (
    IEC60268_7_LIMITING_PEAK_TO_RMS as IEC60268_7_LIMITING_PEAK_TO_RMS,
)
from .headphones import (
    IEC60268_7_MAX_FITTING_DIFFERENCE_DB as IEC60268_7_MAX_FITTING_DIFFERENCE_DB,
)
from .headphones import IEC60268_7_MIN_PERSONS as IEC60268_7_MIN_PERSONS
from .headphones import (
    IEC60268_7_MIN_REFERENCE_PERSONS as IEC60268_7_MIN_REFERENCE_PERSONS,
)
from .headphones import IEC60268_7_MODULATION_HZ as IEC60268_7_MODULATION_HZ
from .headphones import (
    IEC60268_7_MODULATION_LEVELS_DB as IEC60268_7_MODULATION_LEVELS_DB,
)
from .headphones import IEC60268_7_PROTECTION_STEP_DB as IEC60268_7_PROTECTION_STEP_DB
from .headphones import (
    IEC60268_7_RATED_IMPEDANCE_FRACTION as IEC60268_7_RATED_IMPEDANCE_FRACTION,
)
from .headphones import IEC60268_7_SECOND_ORDER_HZ as IEC60268_7_SECOND_ORDER_HZ
from .headphones import (
    IEC60268_7_STANDARD_FREQUENCY_HZ as IEC60268_7_STANDARD_FREQUENCY_HZ,
)
from .headphones import IEC60268_7_STANDARD_LEVEL_DB as IEC60268_7_STANDARD_LEVEL_DB
from .headphones import IEC60268_7_THIRD_ORDER_HZ as IEC60268_7_THIRD_ORDER_HZ
from .headphones import IEC60268_7_WORKING_POWER_W as IEC60268_7_WORKING_POWER_W
from .hearing import ISO389_1_DT48_1KHZ as ISO389_1_DT48_1KHZ
from .hearing import ISO389_1_OTHER_6300HZ as ISO389_1_OTHER_6300HZ
from .hearing import ISO389_1_TDH39_1KHZ as ISO389_1_TDH39_1KHZ
from .hearing import ISO389_1_TDH39_125HZ as ISO389_1_TDH39_125HZ
from .hearing import ISO389_7_REF_FREE_1KHZ as ISO389_7_REF_FREE_1KHZ
from .hearing import (
    ISO1999_ANNEX_C_COMPRESSION_FENCE as ISO1999_ANNEX_C_COMPRESSION_FENCE,
)
from .hearing import ISO1999_ANNEX_C_H as ISO1999_ANNEX_C_H
from .hearing import ISO1999_ANNEX_C_H_MEAN as ISO1999_ANNEX_C_H_MEAN
from .hearing import ISO1999_ANNEX_C_HTLAN as ISO1999_ANNEX_C_HTLAN
from .hearing import ISO1999_ANNEX_C_N as ISO1999_ANNEX_C_N
from .hearing import ISO1999_ANNEX_C_N_4K_COMPRESSED as ISO1999_ANNEX_C_N_4K_COMPRESSED
from .hearing import ISO1999_ANNEX_C_N_MEAN as ISO1999_ANNEX_C_N_MEAN
from .hearing import ISO1999_N10_3K_100_40 as ISO1999_N10_3K_100_40
from .hearing import ISO1999_N10_4K_90_20 as ISO1999_N10_4K_90_20
from .hearing import ISO1999_N50_4K_90_20 as ISO1999_N50_4K_90_20
from .hearing import ISO4869_1_FREQUENCIES as ISO4869_1_FREQUENCIES
from .hearing import ISO4869_1_MINIMUM_DIFFERENCES as ISO4869_1_MINIMUM_DIFFERENCES
from .hearing import ISO4869_1_TABLE_1 as ISO4869_1_TABLE_1
from .hearing import ISO4869_1_TABLE_A2 as ISO4869_1_TABLE_A2
from .hearing import ISO4869_1_TABLE_A3 as ISO4869_1_TABLE_A3
from .hearing import ISO4869_1_TABLE_A3_MEAN as ISO4869_1_TABLE_A3_MEAN
from .hearing import ISO4869_1_TABLE_A3_SIGMA as ISO4869_1_TABLE_A3_SIGMA
from .hearing import ISO4869_1_TABLE_A3_U as ISO4869_1_TABLE_A3_U
from .hearing import ISO4869_1_TABLE_A3_U95 as ISO4869_1_TABLE_A3_U95
from .hearing import ISO4869_1_TABLE_B1_CRITERION as ISO4869_1_TABLE_B1_CRITERION
from .hearing import ISO4869_1_TABLE_B1_DIFFERENCE as ISO4869_1_TABLE_B1_DIFFERENCE
from .hearing import ISO4869_1_TABLE_B1_MEAN_2 as ISO4869_1_TABLE_B1_MEAN_2
from .hearing import ISO4869_1_TABLE_B1_SIGMA_2 as ISO4869_1_TABLE_B1_SIGMA_2
from .hearing import ISO4869_1_TABLE_B1_SIGNIFICANT as ISO4869_1_TABLE_B1_SIGNIFICANT
from .hearing import ISO4869_1_TABLE_B1_U95_2 as ISO4869_1_TABLE_B1_U95_2
from .hearing import ISO4869_1_TABLE_B2 as ISO4869_1_TABLE_B2
from .hearing import ISO4869_2_ANNEX_B_A_WEIGHTING as ISO4869_2_ANNEX_B_A_WEIGHTING
from .hearing import ISO4869_2_ANNEX_B_EFFECTIVE as ISO4869_2_ANNEX_B_EFFECTIVE
from .hearing import ISO4869_2_ANNEX_B_LPA as ISO4869_2_ANNEX_B_LPA
from .hearing import ISO4869_2_ANNEX_B_LPC as ISO4869_2_ANNEX_B_LPC
from .hearing import ISO4869_2_ANNEX_B_NET as ISO4869_2_ANNEX_B_NET
from .hearing import ISO4869_2_ANNEX_B_NOISE as ISO4869_2_ANNEX_B_NOISE
from .hearing import ISO4869_2_ANNEX_B_REPORTED as ISO4869_2_ANNEX_B_REPORTED
from .hearing import ISO4869_2_ANNEX_C_DEVIATIONS as ISO4869_2_ANNEX_C_DEVIATIONS
from .hearing import ISO4869_2_ANNEX_C_EFFECTIVE as ISO4869_2_ANNEX_C_EFFECTIVE
from .hearing import ISO4869_2_ANNEX_C_H as ISO4869_2_ANNEX_C_H
from .hearing import ISO4869_2_ANNEX_C_HML84 as ISO4869_2_ANNEX_C_HML84
from .hearing import ISO4869_2_ANNEX_C_L as ISO4869_2_ANNEX_C_L
from .hearing import ISO4869_2_ANNEX_C_M as ISO4869_2_ANNEX_C_M
from .hearing import ISO4869_2_ANNEX_C_MEANS as ISO4869_2_ANNEX_C_MEANS
from .hearing import ISO4869_2_ANNEX_C_PNR84 as ISO4869_2_ANNEX_C_PNR84
from .hearing import ISO4869_2_ANNEX_C_PNR_NOISE6 as ISO4869_2_ANNEX_C_PNR_NOISE6
from .hearing import ISO4869_2_ANNEX_C_REPORTED as ISO4869_2_ANNEX_C_REPORTED
from .hearing import ISO4869_2_ANNEX_D_DEVIATION as ISO4869_2_ANNEX_D_DEVIATION
from .hearing import ISO4869_2_ANNEX_D_MEAN as ISO4869_2_ANNEX_D_MEAN
from .hearing import ISO4869_2_ANNEX_D_REPORTED as ISO4869_2_ANNEX_D_REPORTED
from .hearing import ISO4869_2_ANNEX_D_SNR as ISO4869_2_ANNEX_D_SNR
from .hearing import ISO4869_2_ANNEX_D_SNR84 as ISO4869_2_ANNEX_D_SNR84
from .hearing import ISO4869_2_APV84_PRINTED as ISO4869_2_APV84_PRINTED
from .hearing import ISO4869_2_ATTENUATION as ISO4869_2_ATTENUATION
from .hearing import ISO4869_2_MEAN as ISO4869_2_MEAN
from .hearing import ISO4869_2_STANDARD_DEVIATION as ISO4869_2_STANDARD_DEVIATION
from .hearing import ISO4869_2_TABLE_C1_NOISE6 as ISO4869_2_TABLE_C1_NOISE6
from .hearing import ISO4869_6_TABLE_A2 as ISO4869_6_TABLE_A2
from .hearing import ISO4869_6_TABLE_A3 as ISO4869_6_TABLE_A3
from .hearing import ISO4869_6_TABLE_A3_MEAN as ISO4869_6_TABLE_A3_MEAN
from .hearing import ISO4869_6_TABLE_A3_SIGMA as ISO4869_6_TABLE_A3_SIGMA
from .hearing import ISO4869_6_TABLE_A3_U as ISO4869_6_TABLE_A3_U
from .hearing import ISO4869_6_TABLE_A3_U95 as ISO4869_6_TABLE_A3_U95
from .hearing import (
    ISO4869_6_TABLE_A3_U95_ROUNDED_FROM_U as ISO4869_6_TABLE_A3_U95_ROUNDED_FROM_U,
)
from .hearing import (
    ISO4869_6_TABLE_A3_U_ROUNDED_FROM_SIGMA as ISO4869_6_TABLE_A3_U_ROUNDED_FROM_SIGMA,
)
from .hearing import ISO4869_6_THIRD_OCTAVES as ISO4869_6_THIRD_OCTAVES
from .hearing import (
    ISO4869_6_WORKBOOK_ACTIVE_LEVELS as ISO4869_6_WORKBOOK_ACTIVE_LEVELS,
)
from .hearing import ISO4869_6_WORKBOOK_APV84 as ISO4869_6_WORKBOOK_APV84
from .hearing import ISO4869_6_WORKBOOK_LOWER_EAR as ISO4869_6_WORKBOOK_LOWER_EAR
from .hearing import ISO4869_6_WORKBOOK_MEAN as ISO4869_6_WORKBOOK_MEAN
from .hearing import (
    ISO4869_6_WORKBOOK_PASSIVE_LEVELS as ISO4869_6_WORKBOOK_PASSIVE_LEVELS,
)
from .hearing import ISO4869_6_WORKBOOK_REAT as ISO4869_6_WORKBOOK_REAT
from .hearing import ISO4869_6_WORKBOOK_REAT_THIRDS as ISO4869_6_WORKBOOK_REAT_THIRDS
from .hearing import ISO4869_6_WORKBOOK_SD as ISO4869_6_WORKBOOK_SD
from .hearing import (
    ISO4869_6_WORKBOOK_TOTAL_OCTAVES as ISO4869_6_WORKBOOK_TOTAL_OCTAVES,
)
from .hearing import ISO4869_6_WORKBOOK_TOTAL_THIRDS as ISO4869_6_WORKBOOK_TOTAL_THIRDS
from .hearing import (
    ISO7029_B2_MEDIAN_MALE_60_4KHZ_DB as ISO7029_B2_MEDIAN_MALE_60_4KHZ_DB,
)
from .hearing import ISO7029_B2_SU_MALE_60_4KHZ_DB as ISO7029_B2_SU_MALE_60_4KHZ_DB
from .hearing import ISO7029_MEDIAN_MALE_60_4KHZ as ISO7029_MEDIAN_MALE_60_4KHZ
from .hearing import ISO9612_ANNEX_D_LEX_8H as ISO9612_ANNEX_D_LEX_8H
from .hearing import ISO9612_ANNEX_D_TASKS as ISO9612_ANNEX_D_TASKS
from .hearing import ISO9612_ANNEX_D_U as ISO9612_ANNEX_D_U
from .hearing import ISO9612_ANNEX_E_LEX_8H as ISO9612_ANNEX_E_LEX_8H
from .hearing import ISO9612_ANNEX_E_SAMPLES as ISO9612_ANNEX_E_SAMPLES
from .hearing import ISO9612_ANNEX_E_TE_HOURS as ISO9612_ANNEX_E_TE_HOURS
from .hearing import ISO9612_ANNEX_E_U as ISO9612_ANNEX_E_U
from .hearing import ISO9612_ANNEX_F_LEX_8H as ISO9612_ANNEX_F_LEX_8H
from .hearing import ISO9612_ANNEX_F_SAMPLES as ISO9612_ANNEX_F_SAMPLES
from .hearing import ISO9612_ANNEX_F_TE_HOURS as ISO9612_ANNEX_F_TE_HOURS
from .hearing import ISO9612_ANNEX_F_U as ISO9612_ANNEX_F_U
from .impact_insulation import HARRIS_32_8 as HARRIS_32_8
from .impact_insulation import HARRIS_32_8_COLUMNS as HARRIS_32_8_COLUMNS
from .impact_insulation import HARRIS_32_DENSITIES as HARRIS_32_DENSITIES
from .impact_insulation import HARRIS_32_DRAWINGS as HARRIS_32_DRAWINGS
from .impact_insulation import HARRIS_32_FLOOR_COLUMNS as HARRIS_32_FLOOR_COLUMNS
from .impact_insulation import HARRIS_32_FLOORS as HARRIS_32_FLOORS
from .impact_insulation import (
    HARRIS_32_MISPRINTED_PAIRS as HARRIS_32_MISPRINTED_PAIRS,
)
from .impact_insulation import HARRIS_32_REFERS_TO as HARRIS_32_REFERS_TO
from .impact_insulation import HARRIS_32_TABLE_OF_ROW as HARRIS_32_TABLE_OF_ROW
from .impulsive_sel import (
    ISO13474_ANNEX_A_DAY_FRACTION as ISO13474_ANNEX_A_DAY_FRACTION,
)
from .impulsive_sel import (
    ISO13474_ANNEX_A_NIGHT_FRACTION as ISO13474_ANNEX_A_NIGHT_FRACTION,
)
from .impulsive_sel import (
    ISO13474_ANNEX_A_PRINTED_SHIFT_DB as ISO13474_ANNEX_A_PRINTED_SHIFT_DB,
)
from .impulsive_sel import ISO13474_ANNEX_A_SIGMA_DB as ISO13474_ANNEX_A_SIGMA_DB
from .impulsive_sel import ISO13474_ANNEX_A_SUBCLASSES as ISO13474_ANNEX_A_SUBCLASSES
from .impulsive_sel import (
    ISO13474_FIGURE_A3_EXCEEDANCE_DB as ISO13474_FIGURE_A3_EXCEEDANCE_DB,
)
from .impulsive_sel import (
    ISO13474_FIGURE_A3_LOWER_LIMIT_DB as ISO13474_FIGURE_A3_LOWER_LIMIT_DB,
)
from .impulsive_sel import ISO13474_FIGURE_A3_LT1_DB as ISO13474_FIGURE_A3_LT1_DB
from .impulsive_sel import ISO13474_FIGURE_A3_LT2_DB as ISO13474_FIGURE_A3_LT2_DB
from .impulsive_sel import ISO13474_TABLE_A3 as ISO13474_TABLE_A3
from .impulsive_sel import ISO13474_TABLE_A4 as ISO13474_TABLE_A4
from .induction_loop import IEC60028_COPPER_ALPHA_PER_K as IEC60028_COPPER_ALPHA_PER_K
from .induction_loop import (
    IEC60028_COPPER_OHM_MM2_PER_M as IEC60028_COPPER_OHM_MM2_PER_M,
)
from .induction_loop import (
    IEC60118_4_A1_COMMISSIONING_MA_PER_M as IEC60118_4_A1_COMMISSIONING_MA_PER_M,
)
from .induction_loop import (
    IEC60118_4_A1_COMMISSIONING_UPPER_ERRATUM_MA_PER_M as IEC60118_4_A1_COMMISSIONING_UPPER_ERRATUM_MA_PER_M,
)
from .induction_loop import (
    IEC60118_4_A1_COUNTER_HEIGHTS_M as IEC60118_4_A1_COUNTER_HEIGHTS_M,
)
from .induction_loop import IEC60118_4_A1_FIGURE2A_MM as IEC60118_4_A1_FIGURE2A_MM
from .induction_loop import IEC60118_4_A1_FIGURE2B_MM as IEC60118_4_A1_FIGURE2B_MM
from .induction_loop import IEC60118_4_A1_FIGURE3_MM as IEC60118_4_A1_FIGURE3_MM
from .induction_loop import (
    IEC60118_4_A1_OVERLOAD_OFFSET_DB as IEC60118_4_A1_OVERLOAD_OFFSET_DB,
)
from .induction_loop import (
    IEC60118_4_A1_REFUGE_HEIGHTS_M as IEC60118_4_A1_REFUGE_HEIGHTS_M,
)
from .induction_loop import (
    IEC60118_4_A1_SMALL_VOLUME_RANGE_DB as IEC60118_4_A1_SMALL_VOLUME_RANGE_DB,
)
from .induction_loop import (
    IEC60118_4_A1_STANDING_AREA_MAX_DB as IEC60118_4_A1_STANDING_AREA_MAX_DB,
)
from .induction_loop import (
    IEC60118_4_A1_SYSTEM_NOISE_CEILING_DB as IEC60118_4_A1_SYSTEM_NOISE_CEILING_DB,
)
from .induction_loop import (
    IEC60118_4_A1_SYSTEM_NOISE_RISE_DB as IEC60118_4_A1_SYSTEM_NOISE_RISE_DB,
)
from .induction_loop import IEC60118_4_A1_TABLE4 as IEC60118_4_A1_TABLE4
from .induction_loop import (
    IEC60118_4_BAND_LIMIT_COMPUTED_DB as IEC60118_4_BAND_LIMIT_COMPUTED_DB,
)
from .induction_loop import IEC60118_4_BAND_LIMIT_HZ as IEC60118_4_BAND_LIMIT_HZ
from .induction_loop import (
    IEC60118_4_BAND_LIMIT_PRINTED_DB as IEC60118_4_BAND_LIMIT_PRINTED_DB,
)
from .induction_loop import IEC60118_4_COMBI_MIN_NOISE_S as IEC60118_4_COMBI_MIN_NOISE_S
from .induction_loop import IEC60118_4_COMBI_MIN_SINE_S as IEC60118_4_COMBI_MIN_SINE_S
from .induction_loop import (
    IEC60118_4_COMBI_NOISE_RELATIVE_DB as IEC60118_4_COMBI_NOISE_RELATIVE_DB,
)
from .induction_loop import IEC60118_4_COMBI_RAMP_MS as IEC60118_4_COMBI_RAMP_MS
from .induction_loop import IEC60118_4_COMBI_SINE_HZ as IEC60118_4_COMBI_SINE_HZ
from .induction_loop import (
    IEC60118_4_COMBI_SINE_PEAK_BELOW_NOISE_PEAK_DB as IEC60118_4_COMBI_SINE_PEAK_BELOW_NOISE_PEAK_DB,
)
from .induction_loop import IEC60118_4_E3_CORNER_FACTOR as IEC60118_4_E3_CORNER_FACTOR
from .induction_loop import (
    IEC60118_4_E3_INDUCTANCE_UH_PER_M_SIDE as IEC60118_4_E3_INDUCTANCE_UH_PER_M_SIDE,
)
from .induction_loop import (
    IEC60118_4_E6_MICROTESLA_PER_A_PER_M as IEC60118_4_E6_MICROTESLA_PER_A_PER_M,
)
from .induction_loop import (
    IEC60118_4_E6_MICROTESLA_PER_A_PER_M_CORRECTED as IEC60118_4_E6_MICROTESLA_PER_A_PER_M_CORRECTED,
)
from .induction_loop import (
    IEC60118_4_E6_OERSTED_A_PER_M as IEC60118_4_E6_OERSTED_A_PER_M,
)
from .induction_loop import IEC60118_4_FIELD_TOL_DB as IEC60118_4_FIELD_TOL_DB
from .induction_loop import IEC60118_4_FIGURE_E2B_DB as IEC60118_4_FIGURE_E2B_DB
from .induction_loop import IEC60118_4_FIGURE_E2B_LOOP as IEC60118_4_FIGURE_E2B_LOOP
from .induction_loop import (
    IEC60118_4_FIGURE_E2B_READ_DB as IEC60118_4_FIGURE_E2B_READ_DB,
)
from .induction_loop import (
    IEC60118_4_FIGURE_E2B_READ_PERCENT as IEC60118_4_FIGURE_E2B_READ_PERCENT,
)
from .induction_loop import (
    IEC60118_4_FIGURE_H1_AT_10_M_A as IEC60118_4_FIGURE_H1_AT_10_M_A,
)
from .induction_loop import IEC60118_4_LONG_TERM_A_PER_M as IEC60118_4_LONG_TERM_A_PER_M
from .induction_loop import (
    IEC60118_4_LONG_TERM_LEVEL_DB as IEC60118_4_LONG_TERM_LEVEL_DB,
)
from .induction_loop import (
    IEC60118_4_NOISE_PEAK_TO_PEAK_DB as IEC60118_4_NOISE_PEAK_TO_PEAK_DB,
)
from .induction_loop import IEC60118_4_REFERENCE_A_PER_M as IEC60118_4_REFERENCE_A_PER_M
from .induction_loop import IEC60118_4_RESPONSE_BAND_HZ as IEC60118_4_RESPONSE_BAND_HZ
from .induction_loop import IEC60118_4_RESPONSE_TOL_DB as IEC60118_4_RESPONSE_TOL_DB
from .induction_loop import IEC60118_4_SNR_IDEAL_DB as IEC60118_4_SNR_IDEAL_DB
from .induction_loop import IEC60118_4_SNR_MINIMUM_DB as IEC60118_4_SNR_MINIMUM_DB
from .induction_loop import (
    IEC60118_4_SNR_SHORT_PERIODS_DB as IEC60118_4_SNR_SHORT_PERIODS_DB,
)
from .induction_loop import IEC60118_4_TABLE3 as IEC60118_4_TABLE3
from .induction_loop import IEC60118_4_TELECOIL_DB as IEC60118_4_TELECOIL_DB
from .induction_loop import (
    IEC62489_1_A2_DRAFT_MAX_INPUT_V as IEC62489_1_A2_DRAFT_MAX_INPUT_V,
)
from .induction_loop import (
    IEC62489_1_A2_DRAFT_TYPE1_OHM as IEC62489_1_A2_DRAFT_TYPE1_OHM,
)
from .induction_loop import (
    IEC62489_1_A2_DRAFT_TYPE1_TOL_PERCENT as IEC62489_1_A2_DRAFT_TYPE1_TOL_PERCENT,
)
from .induction_loop import (
    IEC62489_1_A2_DRAFT_TYPE2_MIN_OHM as IEC62489_1_A2_DRAFT_TYPE2_MIN_OHM,
)
from .induction_loop import (
    IEC62489_1_AGC_OUTPUT_CHANGE_DB as IEC62489_1_AGC_OUTPUT_CHANGE_DB,
)
from .induction_loop import IEC62489_1_AGC_RANGE_DB as IEC62489_1_AGC_RANGE_DB
from .induction_loop import IEC62489_1_FIELD_HEIGHT_M as IEC62489_1_FIELD_HEIGHT_M
from .induction_loop import (
    IEC62489_1_NECK_LOOP_IMPEDANCES_OHM as IEC62489_1_NECK_LOOP_IMPEDANCES_OHM,
)
from .induction_loop import (
    IEC62489_1_NOISE_PEAK_TO_PEAK_TOL_DB as IEC62489_1_NOISE_PEAK_TO_PEAK_TOL_DB,
)
from .induction_loop import (
    IEC62489_1_QUADRATURE_EXAMPLE_COS as IEC62489_1_QUADRATURE_EXAMPLE_COS,
)
from .induction_loop import (
    IEC62489_1_QUADRATURE_EXAMPLE_DB as IEC62489_1_QUADRATURE_EXAMPLE_DB,
)
from .induction_loop import (
    IEC62489_1_QUADRATURE_EXAMPLE_DEG as IEC62489_1_QUADRATURE_EXAMPLE_DEG,
)
from .induction_loop import (
    IEC62489_1_QUADRATURE_RISE_CORRECTED_DB as IEC62489_1_QUADRATURE_RISE_CORRECTED_DB,
)
from .induction_loop import (
    IEC62489_1_STANDARD_MEASURING_DB as IEC62489_1_STANDARD_MEASURING_DB,
)
from .induction_loop import IEC62489_1_TABLE_B1 as IEC62489_1_TABLE_B1
from .induction_loop import (
    IEC62489_1_TABLE_B1_INDUCTANCE_REPRODUCED as IEC62489_1_TABLE_B1_INDUCTANCE_REPRODUCED,
)
from .materials import ALLARD_AIR_VISCOSITY_PA_S as ALLARD_AIR_VISCOSITY_PA_S
from .materials import ALLARD_JCA_CARPET_ROWS as ALLARD_JCA_CARPET_ROWS
from .materials import ALLARD_JCA_SPECIMENS as ALLARD_JCA_SPECIMENS
from .materials import ALLARD_POROUS_ROWS as ALLARD_POROUS_ROWS
from .materials import (
    ALLARD_SECT_6_5_4_FIBRE_DIAMETER as ALLARD_SECT_6_5_4_FIBRE_DIAMETER,
)
from .materials import (
    ALLARD_SECT_6_5_4_THERMAL_LENGTH_M as ALLARD_SECT_6_5_4_THERMAL_LENGTH_M,
)
from .materials import (
    ALLARD_SECT_6_5_4_VISCOUS_LENGTH_M as ALLARD_SECT_6_5_4_VISCOUS_LENGTH_M,
)
from .materials import (
    ALLARD_TABLE_6_1_FLOW_RESISTIVITY as ALLARD_TABLE_6_1_FLOW_RESISTIVITY,
)
from .materials import ALLARD_TABLE_6_1_FRAME_DENSITY as ALLARD_TABLE_6_1_FRAME_DENSITY
from .materials import ALLARD_TABLE_6_1_POISSON_RATIO as ALLARD_TABLE_6_1_POISSON_RATIO
from .materials import ALLARD_TABLE_6_1_POROSITY as ALLARD_TABLE_6_1_POROSITY
from .materials import ALLARD_TABLE_6_1_ROW as ALLARD_TABLE_6_1_ROW
from .materials import (
    ALLARD_TABLE_6_1_SHEAR_MODULUS_N_PER_CM2 as ALLARD_TABLE_6_1_SHEAR_MODULUS_N_PER_CM2,
)
from .materials import ALLARD_TABLE_6_1_TORTUOSITY as ALLARD_TABLE_6_1_TORTUOSITY
from .materials import (
    ALLARD_TABLE_11_2_FLOW_RESISTIVITY as ALLARD_TABLE_11_2_FLOW_RESISTIVITY,
)
from .materials import (
    ALLARD_TABLE_11_2_FRAME_DENSITY as ALLARD_TABLE_11_2_FRAME_DENSITY,
)
from .materials import ALLARD_TABLE_11_2_POROSITY as ALLARD_TABLE_11_2_POROSITY
from .materials import (
    ALLARD_TABLE_11_2_THERMAL_LENGTH_UM as ALLARD_TABLE_11_2_THERMAL_LENGTH_UM,
)
from .materials import ALLARD_TABLE_11_2_THICKNESS_MM as ALLARD_TABLE_11_2_THICKNESS_MM
from .materials import ALLARD_TABLE_11_2_TORTUOSITY as ALLARD_TABLE_11_2_TORTUOSITY
from .materials import (
    ALLARD_TABLE_11_2_VISCOUS_LENGTH_UM as ALLARD_TABLE_11_2_VISCOUS_LENGTH_UM,
)
from .materials import (
    ALLARD_TABLE_11_8_FLOW_RESISTIVITY as ALLARD_TABLE_11_8_FLOW_RESISTIVITY,
)
from .materials import (
    ALLARD_TABLE_11_8_FRAME_DENSITY as ALLARD_TABLE_11_8_FRAME_DENSITY,
)
from .materials import ALLARD_TABLE_11_8_LOSS_FACTOR as ALLARD_TABLE_11_8_LOSS_FACTOR
from .materials import (
    ALLARD_TABLE_11_8_POISSON_RATIO as ALLARD_TABLE_11_8_POISSON_RATIO,
)
from .materials import ALLARD_TABLE_11_8_POROSITY as ALLARD_TABLE_11_8_POROSITY
from .materials import (
    ALLARD_TABLE_11_8_THERMAL_LENGTH_UM as ALLARD_TABLE_11_8_THERMAL_LENGTH_UM,
)
from .materials import ALLARD_TABLE_11_8_THICKNESS_MM as ALLARD_TABLE_11_8_THICKNESS_MM
from .materials import ALLARD_TABLE_11_8_TORTUOSITY as ALLARD_TABLE_11_8_TORTUOSITY
from .materials import (
    ALLARD_TABLE_11_8_VISCOUS_LENGTH_UM as ALLARD_TABLE_11_8_VISCOUS_LENGTH_UM,
)
from .materials import (
    ALLARD_TABLE_11_8_YOUNGS_MODULUS as ALLARD_TABLE_11_8_YOUNGS_MODULUS,
)
from .materials import COX3E_APPENDIX_B_QRD_BANDS as COX3E_APPENDIX_B_QRD_BANDS
from .materials import COX3E_APPENDIX_B_QRD_DN as COX3E_APPENDIX_B_QRD_DN
from .materials import COX_MECHEL_JUDGEMENT_CALLS as COX_MECHEL_JUDGEMENT_CALLS
from .materials import COX_MECHEL_SHARED_POROSITY as COX_MECHEL_SHARED_POROSITY
from .materials import (
    DIFFUSER_FLAT_NORMALIZED_DIFFUSION as DIFFUSER_FLAT_NORMALIZED_DIFFUSION,
)
from .materials import DIFFUSER_QRD7_MAX_DEPTH as DIFFUSER_QRD7_MAX_DEPTH
from .materials import (
    DIFFUSER_QRD7_NORMALIZED_DIFFUSION_2K as DIFFUSER_QRD7_NORMALIZED_DIFFUSION_2K,
)
from .materials import (
    HOPKINS_ROCK_WOOL_FIBRE_DENSITY as HOPKINS_ROCK_WOOL_FIBRE_DENSITY,
)
from .materials import (
    HOPKINS_ROCK_WOOL_FIBRE_DIAMETER_UM as HOPKINS_ROCK_WOOL_FIBRE_DIAMETER_UM,
)
from .materials import HOPKINS_ROCK_WOOL_LATERAL_FIT as HOPKINS_ROCK_WOOL_LATERAL_FIT
from .materials import (
    HOPKINS_ROCK_WOOL_LONGITUDINAL_FIT as HOPKINS_ROCK_WOOL_LONGITUDINAL_FIT,
)
from .materials import (
    HOPKINS_ROCK_WOOL_POROSITY_RANGE as HOPKINS_ROCK_WOOL_POROSITY_RANGE,
)
from .materials import (
    HOPKINS_TABLE_A3_BLANK_DENSITY as HOPKINS_TABLE_A3_BLANK_DENSITY,
)
from .materials import (
    HOPKINS_TABLE_A3_FIRST_HAND_ROWS as HOPKINS_TABLE_A3_FIRST_HAND_ROWS,
)
from .materials import HOPKINS_TABLE_A3_MN_PER_M3 as HOPKINS_TABLE_A3_MN_PER_M3
from .materials import (
    ISO9053_2_ANNEX_A_BOUNDARY_LAYER as ISO9053_2_ANNEX_A_BOUNDARY_LAYER,
)
from .materials import ISO9053_2_ANNEX_A_FREQUENCY as ISO9053_2_ANNEX_A_FREQUENCY
from .materials import ISO9053_2_ANNEX_A_KAPPA_PRIME as ISO9053_2_ANNEX_A_KAPPA_PRIME
from .materials import (
    ISO9053_2_ANNEX_A_PRINTED_AIR as ISO9053_2_ANNEX_A_PRINTED_AIR,
)
from .materials import ISO9053_2_ANNEX_A_SURFACE as ISO9053_2_ANNEX_A_SURFACE
from .materials import ISO9053_2_ANNEX_A_VOLUME as ISO9053_2_ANNEX_A_VOLUME
from .materials import (
    ISO9053_2_ANNEX_A_WAVELENGTH as ISO9053_2_ANNEX_A_WAVELENGTH,
)
from .materials import ISO10534_1_ABSORPTION as ISO10534_1_ABSORPTION
from .materials import (
    ISO10534_1_REFLECTION_MAGNITUDE as ISO10534_1_REFLECTION_MAGNITUDE,
)
from .materials import ISO10534_1_SWR as ISO10534_1_SWR
from .materials import ISO11654_ANNEX_A1_ALPHA_P as ISO11654_ANNEX_A1_ALPHA_P
from .materials import ISO11654_ANNEX_A1_ALPHA_W as ISO11654_ANNEX_A1_ALPHA_W
from .materials import ISO11654_ANNEX_A1_CLASS as ISO11654_ANNEX_A1_CLASS
from .materials import ISO11654_ANNEX_A1_INDICATOR as ISO11654_ANNEX_A1_INDICATOR
from .materials import ISO11654_ANNEX_A2_ALPHA_P as ISO11654_ANNEX_A2_ALPHA_P
from .materials import ISO11654_ANNEX_A2_ALPHA_W as ISO11654_ANNEX_A2_ALPHA_W
from .materials import ISO11654_ANNEX_A2_INDICATOR as ISO11654_ANNEX_A2_INDICATOR
from .materials import ISO12999_2_ALPHA_W_EXAMPLE as ISO12999_2_ALPHA_W_EXAMPLE
from .materials import ISO12999_2_ALPHA_W_U_K2 as ISO12999_2_ALPHA_W_U_K2
from .materials import ISO12999_2_DLALPHA_EXAMPLE as ISO12999_2_DLALPHA_EXAMPLE
from .materials import ISO12999_2_DLALPHA_U_K2 as ISO12999_2_DLALPHA_U_K2
from .materials import ISO12999_2_TABLE4_ALPHA_S as ISO12999_2_TABLE4_ALPHA_S
from .materials import ISO12999_2_TABLE4_FREQ as ISO12999_2_TABLE4_FREQ
from .materials import ISO12999_2_TABLE4_U_K2 as ISO12999_2_TABLE4_U_K2
from .materials import ISO12999_2_TABLE5_ALPHA_P as ISO12999_2_TABLE5_ALPHA_P
from .materials import ISO12999_2_TABLE5_FREQ as ISO12999_2_TABLE5_FREQ
from .materials import ISO12999_2_TABLE5_U_K2 as ISO12999_2_TABLE5_U_K2
from .materials import ISO13472_1_KR as ISO13472_1_KR
from .materials import ISO13472_1_MSA_RADIUS as ISO13472_1_MSA_RADIUS
from .materials import ISO13472_1_MSA_WINDOW as ISO13472_1_MSA_WINDOW
from .materials import ISO13472_2_SPOT_DIAMETER as ISO13472_2_SPOT_DIAMETER
from .materials import ISO13472_2_SPOT_FU as ISO13472_2_SPOT_FU
from .materials import ISO13472_2_SPOT_SPEED as ISO13472_2_SPOT_SPEED
from .materials import ISO17497_1_A5_ALPHA_S as ISO17497_1_A5_ALPHA_S
from .materials import ISO17497_1_A5_ALPHA_SPEC as ISO17497_1_A5_ALPHA_SPEC
from .materials import ISO17497_1_A5_U_ALPHA_S as ISO17497_1_A5_U_ALPHA_S
from .materials import ISO17497_1_A5_U_ALPHA_SPEC as ISO17497_1_A5_U_ALPHA_SPEC
from .materials import ISO17497_1_A5_U_SCATTERING as ISO17497_1_A5_U_SCATTERING
from .materials import ISO17497_1_CHAIN_ALPHA_S as ISO17497_1_CHAIN_ALPHA_S
from .materials import ISO17497_1_CHAIN_ALPHA_SPEC as ISO17497_1_CHAIN_ALPHA_SPEC
from .materials import ISO17497_1_CHAIN_C as ISO17497_1_CHAIN_C
from .materials import ISO17497_1_CHAIN_S as ISO17497_1_CHAIN_S
from .materials import ISO17497_1_CHAIN_SCATTERING as ISO17497_1_CHAIN_SCATTERING
from .materials import ISO17497_1_CHAIN_T as ISO17497_1_CHAIN_T
from .materials import ISO17497_1_CHAIN_V as ISO17497_1_CHAIN_V
from .materials import ISO17497_1_SPEED_OF_SOUND_20C as ISO17497_1_SPEED_OF_SOUND_20C
from .materials import ISO17497_2_AREA_FACTOR_ZENITH as ISO17497_2_AREA_FACTOR_ZENITH
from .materials import ISO17497_2_FLAT_DIFFUSION as ISO17497_2_FLAT_DIFFUSION
from .materials import ISO17497_2_FLAT_LEVELS as ISO17497_2_FLAT_LEVELS
from .materials import (
    ISO17497_2_NORMALIZED_DIFFUSION as ISO17497_2_NORMALIZED_DIFFUSION,
)
from .materials import (
    ISO17497_2_PREDICTION_FREQUENCY as ISO17497_2_PREDICTION_FREQUENCY,
)
from .materials import (
    ISO17497_2_QRD_DESIGN_FREQUENCY as ISO17497_2_QRD_DESIGN_FREQUENCY,
)
from .materials import ISO17497_2_QRD_DIFFUSION as ISO17497_2_QRD_DIFFUSION
from .materials import ISO17497_2_QRD_LEVELS as ISO17497_2_QRD_LEVELS
from .materials import ISO17497_2_QRD_MAX_DEPTH as ISO17497_2_QRD_MAX_DEPTH
from .materials import ISO17497_2_QRD_N as ISO17497_2_QRD_N
from .materials import ISO17497_2_QRD_PERIODS as ISO17497_2_QRD_PERIODS
from .materials import ISO17497_2_QRD_TOTAL_WIDTH as ISO17497_2_QRD_TOTAL_WIDTH
from .materials import ISO17497_2_QRD_WELL_WIDTH as ISO17497_2_QRD_WELL_WIDTH
from .materials import ISO17497_2_SPEED_OF_SOUND as ISO17497_2_SPEED_OF_SOUND
from .materials import MAA_FIG5_CAVITY as MAA_FIG5_CAVITY
from .materials import MAA_FIG5_DIAMETER as MAA_FIG5_DIAMETER
from .materials import MAA_FIG5_SEPARATION as MAA_FIG5_SEPARATION
from .materials import MAA_FIG5_THICKNESS as MAA_FIG5_THICKNESS
from .materials import MAA_TABLE_I_ALPHA0 as MAA_TABLE_I_ALPHA0
from .materials import MAA_TABLE_I_BANDWIDTH as MAA_TABLE_I_BANDWIDTH
from .materials import MAA_TABLE_I_R as MAA_TABLE_I_R
from .materials import POROUS_DB_K_EXPECTED as POROUS_DB_K_EXPECTED
from .materials import POROUS_DB_X_POINT as POROUS_DB_X_POINT
from .materials import POROUS_DB_ZC_EXPECTED as POROUS_DB_ZC_EXPECTED
from .materials import POROUS_MIKI_K_EXPECTED as POROUS_MIKI_K_EXPECTED
from .materials import POROUS_MIKI_Y_POINT as POROUS_MIKI_Y_POINT
from .materials import POROUS_MIKI_ZC_EXPECTED as POROUS_MIKI_ZC_EXPECTED
from .materials import POROUS_STATISTICAL_ALPHA_MAX as POROUS_STATISTICAL_ALPHA_MAX
from .metrology import GUM_ADDITIVE_UC as GUM_ADDITIVE_UC
from .metrology import GUM_COVERAGE_K99_16 as GUM_COVERAGE_K99_16
from .metrology import GUM_H1_CONTRIBUTIONS as GUM_H1_CONTRIBUTIONS
from .metrology import GUM_H1_INPUTS as GUM_H1_INPUTS
from .metrology import GUM_H1_U99 as GUM_H1_U99
from .metrology import GUM_H1_U99_PRINTED_NM as GUM_H1_U99_PRINTED_NM
from .metrology import GUM_H1_UC as GUM_H1_UC
from .metrology import GUM_H1_UC_PRINTED_NM as GUM_H1_UC_PRINTED_NM
from .metrology import GUM_H1_VALUE as GUM_H1_VALUE
from .metrology import GUM_H1_VEFF as GUM_H1_VEFF
from .metrology import GUM_H2_OBSERVATIONS as GUM_H2_OBSERVATIONS
from .metrology import GUM_H2_RESULTS as GUM_H2_RESULTS
from .metrology import GUM_WELCH_VEFF as GUM_WELCH_VEFF
from .metrology import GUMS1_TABLE2_INTERVAL_95 as GUMS1_TABLE2_INTERVAL_95
from .metrology import GUMS1_TABLE3_INTERVAL_95 as GUMS1_TABLE3_INTERVAL_95
from .metrology import GUMS1_TABLE3_U as GUMS1_TABLE3_U
from .predicted_scattering import COX_C1_SCATTERING as COX_C1_SCATTERING
from .predicted_scattering import COX_C2_SCATTERING as COX_C2_SCATTERING
from .predicted_scattering import COX_C3_SCATTERING as COX_C3_SCATTERING
from .predicted_scattering import COX_C_FLAT_BANDS_HZ as COX_C_FLAT_BANDS_HZ
from .predicted_scattering import COX_C_WIDE_BANDS_HZ as COX_C_WIDE_BANDS_HZ
from .psychoacoustics import ECMA418_1_DFC_1KHZ as ECMA418_1_DFC_1KHZ
from .psychoacoustics import ECMA418_1_DFC_500HZ as ECMA418_1_DFC_500HZ
from .psychoacoustics import ECMA418_1_F1_1KHZ as ECMA418_1_F1_1KHZ
from .psychoacoustics import ECMA418_1_F2_1KHZ as ECMA418_1_F2_1KHZ
from .psychoacoustics import ECMA418_1_PROX_150HZ as ECMA418_1_PROX_150HZ
from .psychoacoustics import ECMA418_1_PROX_850HZ as ECMA418_1_PROX_850HZ
from .psychoacoustics import (
    ECMA418_2_AUDIBILITY_THRESHOLD_SONE as ECMA418_2_AUDIBILITY_THRESHOLD_SONE,
)
from .psychoacoustics import ECMA418_2_BANDWIDTH_C as ECMA418_2_BANDWIDTH_C
from .psychoacoustics import ECMA418_2_DELTA_F0_HZ as ECMA418_2_DELTA_F0_HZ
from .psychoacoustics import ECMA418_2_DZ as ECMA418_2_DZ
from .psychoacoustics import (
    ECMA418_2_EAR_FILTER_FREE_FIELD as ECMA418_2_EAR_FILTER_FREE_FIELD,
)
from .psychoacoustics import ECMA418_2_FILTER_E as ECMA418_2_FILTER_E
from .psychoacoustics import ECMA418_2_FILTER_ORDER as ECMA418_2_FILTER_ORDER
from .psychoacoustics import (
    ECMA418_2_FLUCTUATION_1KHZ_4HZ_60DB_VACIL as ECMA418_2_FLUCTUATION_1KHZ_4HZ_60DB_VACIL,
)
from .psychoacoustics import ECMA418_2_FLUCTUATION_C_F as ECMA418_2_FLUCTUATION_C_F
from .psychoacoustics import (
    ECMA418_2_FLUCTUATION_CALIBRATION_INDEPENDENT_VACIL as ECMA418_2_FLUCTUATION_CALIBRATION_INDEPENDENT_VACIL,
)
from .psychoacoustics import (
    ECMA418_2_LOUDNESS_1KHZ_40DB_SONE as ECMA418_2_LOUDNESS_1KHZ_40DB_SONE,
)
from .psychoacoustics import ECMA418_2_LOUDNESS_C_N as ECMA418_2_LOUDNESS_C_N
from .psychoacoustics import ECMA418_2_LTQ as ECMA418_2_LTQ
from .psychoacoustics import (
    ECMA418_2_NONLINEARITY_ALPHA as ECMA418_2_NONLINEARITY_ALPHA,
)
from .psychoacoustics import (
    ECMA418_2_NONLINEARITY_EXPONENTS as ECMA418_2_NONLINEARITY_EXPONENTS,
)
from .psychoacoustics import (
    ECMA418_2_NONLINEARITY_LEVELS_DB as ECMA418_2_NONLINEARITY_LEVELS_DB,
)
from .psychoacoustics import (
    ECMA418_2_PROMINENT_FLUCTUATION_VACIL as ECMA418_2_PROMINENT_FLUCTUATION_VACIL,
)
from .psychoacoustics import (
    ECMA418_2_PROMINENT_ROUGHNESS_ASPER as ECMA418_2_PROMINENT_ROUGHNESS_ASPER,
)
from .psychoacoustics import (
    ECMA418_2_PROMINENT_TONALITY_TU as ECMA418_2_PROMINENT_TONALITY_TU,
)
from .psychoacoustics import (
    ECMA418_2_ROUGHNESS_1KHZ_70HZ_60DB_ASPER as ECMA418_2_ROUGHNESS_1KHZ_70HZ_60DB_ASPER,
)
from .psychoacoustics import ECMA418_2_ROUGHNESS_C_R as ECMA418_2_ROUGHNESS_C_R
from .psychoacoustics import (
    ECMA418_2_TONALITY_1KHZ_40DB_TU as ECMA418_2_TONALITY_1KHZ_40DB_TU,
)
from .psychoacoustics import ECMA418_2_TONALITY_C_T as ECMA418_2_TONALITY_C_T
from .psychoacoustics import FS_AM_BBN_60DB_LITERATURE as FS_AM_BBN_60DB_LITERATURE
from .psychoacoustics import FS_AM_TONE_70DB_LITERATURE as FS_AM_TONE_70DB_LITERATURE
from .psychoacoustics import FS_AM_TONE_FMOD_HZ as FS_AM_TONE_FMOD_HZ
from .psychoacoustics import FS_BBN_60_1_4 as FS_BBN_60_1_4
from .psychoacoustics import FS_CALIBRATION_VACIL as FS_CALIBRATION_VACIL
from .psychoacoustics import FS_CARRIER_SWEEP_HZ as FS_CARRIER_SWEEP_HZ
from .psychoacoustics import FS_CARRIER_SWEEP_VACIL as FS_CARRIER_SWEEP_VACIL
from .psychoacoustics import ISO226_2023_TABLE_B1_ANCHOR as ISO226_2023_TABLE_B1_ANCHOR
from .psychoacoustics import (
    ISO532_2_ANCHOR_1KHZ_40DB_SONE as ISO532_2_ANCHOR_1KHZ_40DB_SONE,
)
from .psychoacoustics import ISO532_2_B1_5_PHON as ISO532_2_B1_5_PHON
from .psychoacoustics import ISO532_2_B1_5_SONE as ISO532_2_B1_5_SONE
from .psychoacoustics import ISO532_2_C as ISO532_2_C
from .psychoacoustics import ISO532_2_PROGRAM_DIOTIC as ISO532_2_PROGRAM_DIOTIC
from .psychoacoustics import (
    ISO532_2_PROGRAM_ONE_BAND_80DB as ISO532_2_PROGRAM_ONE_BAND_80DB,
)
from .psychoacoustics import ISO532_2_PROGRAM_TWO_EARS as ISO532_2_PROGRAM_TWO_EARS
from .psychoacoustics import (
    ISO532_2_PROGRAM_TWO_EARS_BANDS as ISO532_2_PROGRAM_TWO_EARS_BANDS,
)
from .psychoacoustics import (
    ISO532_2_PROGRAM_TWO_EARS_NOISE as ISO532_2_PROGRAM_TWO_EARS_NOISE,
)
from .psychoacoustics import ISO532_2_TDH39_RESPONSE as ISO532_2_TDH39_RESPONSE
from .psychoacoustics import (
    ISO532_3_ANCHOR_1KHZ_40DB_SONE as ISO532_3_ANCHOR_1KHZ_40DB_SONE,
)
from .psychoacoustics import (
    ISO532_3_C1_4_100HZ_50DB_PHON as ISO532_3_C1_4_100HZ_50DB_PHON,
)
from .psychoacoustics import (
    ISO532_3_C1_EXAMPLE_2_3KHZ_60DB_PHON as ISO532_3_C1_EXAMPLE_2_3KHZ_60DB_PHON,
)
from .psychoacoustics import ISO532_3_C3_COMPLEXES_PHON as ISO532_3_C3_COMPLEXES_PHON
from .psychoacoustics import (
    ISO532_3_CLAUSE_7_10_1KHZ_60DB_PHON as ISO532_3_CLAUSE_7_10_1KHZ_60DB_PHON,
)
from .psychoacoustics import (
    ISO532_3_PROGRAM_C3_COMPLEXES as ISO532_3_PROGRAM_C3_COMPLEXES,
)
from .psychoacoustics import ISO532_3_PROGRAM_LOW_TONES as ISO532_3_PROGRAM_LOW_TONES
from .psychoacoustics import (
    ISO532_3_PROGRAM_TONES_AT_ROWS as ISO532_3_PROGRAM_TONES_AT_ROWS,
)
from .psychoacoustics import (
    ISO532_3_PROGRAM_TONES_BELOW_50_HZ as ISO532_3_PROGRAM_TONES_BELOW_50_HZ,
)
from .psychoacoustics import (
    ISO532_3_PROGRAM_TONES_BETWEEN_ROWS as ISO532_3_PROGRAM_TONES_BETWEEN_ROWS,
)
from .psychoacoustics import ISO532_3_PROGRAM_TWO_EARS as ISO532_3_PROGRAM_TWO_EARS
from .psychoacoustics import ISO532_3_TABLE_1_25HZ_DB as ISO532_3_TABLE_1_25HZ_DB
from .psychoacoustics import (
    ISO532_3_TABLE_1_FREE_7099HZ_DB as ISO532_3_TABLE_1_FREE_7099HZ_DB,
)
from .psychoacoustics import (
    MOORE_GLASBERG_2007_INTERAURAL_DIFFERENCE as MOORE_GLASBERG_2007_INTERAURAL_DIFFERENCE,
)
from .psychoacoustics import PA_WORKED_INPUT as PA_WORKED_INPUT
from .psychoacoustics import PA_WORKED_VALUE as PA_WORKED_VALUE
from .psychoacoustics import PA_WORKED_WFR as PA_WORKED_WFR
from .psychoacoustics import PA_WORKED_WS as PA_WORKED_WS
from .random_incidence import (
    IEC61183_A16_LIMIT_PERCENT as IEC61183_A16_LIMIT_PERCENT,
)
from .random_incidence import (
    IEC61183_A17_LARGEST_PERCENT as IEC61183_A17_LARGEST_PERCENT,
)
from .random_incidence import IEC61183_A17_SUB_AREAS as IEC61183_A17_SUB_AREAS
from .random_incidence import (
    IEC61183_EQUAL_AREA_ELEMENT_PERCENT as IEC61183_EQUAL_AREA_ELEMENT_PERCENT,
)
from .random_incidence import (
    IEC61183_EQUAL_AREA_ERRATA_DEG as IEC61183_EQUAL_AREA_ERRATA_DEG,
)
from .random_incidence import (
    IEC61183_EQUAL_AREA_HORIZONTAL_DEG as IEC61183_EQUAL_AREA_HORIZONTAL_DEG,
)
from .random_incidence import IEC61183_TABLE_A1 as IEC61183_TABLE_A1
from .random_incidence import (
    IEC61183_TABLE_A1_STEP_DEG as IEC61183_TABLE_A1_STEP_DEG,
)
from .random_incidence import (
    IEC61183_TABLE_B1_PRINTED as IEC61183_TABLE_B1_PRINTED,
)
from .reciprocity_calibration import IEC61094_2_A3_LOWEST_HZ as IEC61094_2_A3_LOWEST_HZ
from .reciprocity_calibration import IEC61094_2_TABLE_1_TEXT as IEC61094_2_TABLE_1_TEXT
from .reciprocity_calibration import IEC61094_2_TABLE_A1 as IEC61094_2_TABLE_A1
from .reciprocity_calibration import (
    IEC61094_2_TABLE_A1_RATIOS as IEC61094_2_TABLE_A1_RATIOS,
)
from .reciprocity_calibration import IEC61094_2_TABLE_B as IEC61094_2_TABLE_B
from .reciprocity_calibration import (
    IEC61094_2_TABLE_B1_BEYOND_PRINT as IEC61094_2_TABLE_B1_BEYOND_PRINT,
)
from .reciprocity_calibration import (
    IEC61094_2_TABLE_B2_BEYOND_PRINT as IEC61094_2_TABLE_B2_BEYOND_PRINT,
)
from .reciprocity_calibration import (
    IEC61094_2_TABLE_B_TUBES as IEC61094_2_TABLE_B_TUBES,
)
from .reciprocity_calibration import IEC61094_2_TABLE_C1_MM as IEC61094_2_TABLE_C1_MM
from .reciprocity_calibration import IEC61094_2_TABLE_C2_MM as IEC61094_2_TABLE_C2_MM
from .reciprocity_calibration import (
    IEC61094_2_TABLE_C2_TOLERANCE_MM as IEC61094_2_TABLE_C2_TOLERANCE_MM,
)
from .reciprocity_calibration import IEC61094_2_TABLE_C3_DB as IEC61094_2_TABLE_C3_DB
from .reciprocity_calibration import IEC61094_3_TABLE_1_TEXT as IEC61094_3_TABLE_1_TEXT
from .reciprocity_calibration import IEC61094_3_TABLE_B1 as IEC61094_3_TABLE_B1
from .reciprocity_calibration import (
    IEC61094_3_TABLE_B1_CONDITIONS as IEC61094_3_TABLE_B1_CONDITIONS,
)
from .reciprocity_calibration import (
    IEC61094_RECIPROCITY_REFERENCE_CONDITIONS as IEC61094_RECIPROCITY_REFERENCE_CONDITIONS,
)
from .resistive_sheets import VER_BERANEK_8_5 as VER_BERANEK_8_5
from .resistive_sheets import VER_BERANEK_8_5_COLUMNS as VER_BERANEK_8_5_COLUMNS
from .resistive_sheets import VER_BERANEK_8_6 as VER_BERANEK_8_6
from .resistive_sheets import VER_BERANEK_8_6_COLUMNS as VER_BERANEK_8_6_COLUMNS
from .resistive_sheets import VER_BERANEK_8_7 as VER_BERANEK_8_7
from .resistive_sheets import VER_BERANEK_8_7_COLUMNS as VER_BERANEK_8_7_COLUMNS
from .room import ANSIS12_2_NC40_SELF as ANSIS12_2_NC40_SELF
from .room import ANSIS12_2_NC_TABLE_1 as ANSIS12_2_NC_TABLE_1
from .room import ANSIS12_2_NC_TABLE_1_BANDS_HZ as ANSIS12_2_NC_TABLE_1_BANDS_HZ
from .room import ANSIS12_2_RC31_63HZ as ANSIS12_2_RC31_63HZ
from .room import ANSIS12_2_RC35_LMF as ANSIS12_2_RC35_LMF
from .room import EN12354_6_A_BARE as EN12354_6_A_BARE
from .room import EN12354_6_A_OBJECTS as EN12354_6_A_OBJECTS
from .room import EN12354_6_ANNEX_E_BARE_SURFACES as EN12354_6_ANNEX_E_BARE_SURFACES
from .room import EN12354_6_ANNEX_E_VOLUME as EN12354_6_ANNEX_E_VOLUME
from .room import EN12354_6_T_BARE as EN12354_6_T_BARE
from .room import EVEREST_EX1_BANDS as EVEREST_EX1_BANDS
from .room import EVEREST_EX1_FLOOR_ALPHA as EVEREST_EX1_FLOOR_ALPHA
from .room import EVEREST_EX1_FLOOR_AREA as EVEREST_EX1_FLOOR_AREA
from .room import EVEREST_EX1_RT as EVEREST_EX1_RT
from .room import EVEREST_EX1_SHELL_ALPHA as EVEREST_EX1_SHELL_ALPHA
from .room import EVEREST_EX1_SHELL_AREA as EVEREST_EX1_SHELL_AREA
from .room import EVEREST_EX1_VOLUME as EVEREST_EX1_VOLUME
from .scattering import COX_D_BANDS_HZ as COX_D_BANDS_HZ
from .scattering import COX_D_FIRST_AUTHORS as COX_D_FIRST_AUTHORS
from .scattering import COX_D_SCATTERING as COX_D_SCATTERING
from .software_quality import (
    ISO17534_1_EXAMPLE_DIFFERENCES_DB as ISO17534_1_EXAMPLE_DIFFERENCES_DB,
)
from .software_quality import (
    ISO17534_1_EXAMPLE_QUANTILES_DB as ISO17534_1_EXAMPLE_QUANTILES_DB,
)
from .software_quality import ISO17534_1_EXAMPLE_RANKS as ISO17534_1_EXAMPLE_RANKS
from .software_quality import ISO17534_1_TABLE_B2 as ISO17534_1_TABLE_B2
from .software_quality import ISO17534_1_TABLE_C1 as ISO17534_1_TABLE_C1
from .software_quality import ISO17534_3_TABLE_69 as ISO17534_3_TABLE_69
from .software_quality import VDI3723_1_TABLE_5_K as VDI3723_1_TABLE_5_K
from .software_quality import VDI3723_1_TABLE_6_K as VDI3723_1_TABLE_6_K
from .solids import ARAU_4_1_PRODUCTS as ARAU_4_1_PRODUCTS
from .solids import ARAU_AGAINST_HOPKINS as ARAU_AGAINST_HOPKINS
from .solids import (
    BIES_C1_LOSS_FACTOR_IS_TWO_QUANTITIES as BIES_C1_LOSS_FACTOR_IS_TWO_QUANTITIES,
)
from .solids import BIES_C1_SPEED_DEFECTS as BIES_C1_SPEED_DEFECTS
from .solids import BIES_C1_SPEED_TOLERANCE as BIES_C1_SPEED_TOLERANCE
from .solids import BIES_C1_SPOT_ROWS as BIES_C1_SPOT_ROWS
from .solids import BIES_CLOSING_NOTE_CASE as BIES_CLOSING_NOTE_CASE
from .solids import CREMER_4_3_ATTRIBUTIONS as CREMER_4_3_ATTRIBUTIONS
from .solids import (
    CREMER_4_3_CONSISTENCY_TOLERANCE as CREMER_4_3_CONSISTENCY_TOLERANCE,
)
from .solids import CREMER_4_3_ROWS as CREMER_4_3_ROWS
from .solids import CREMER_4_3_VARIANTS as CREMER_4_3_VARIANTS
from .solids import (
    CREMER_BAR_TO_BULK_AT_NU_0_3 as CREMER_BAR_TO_BULK_AT_NU_0_3,
)
from .solids import HOPKINS_A2_ATTRIBUTIONS as HOPKINS_A2_ATTRIBUTIONS
from .solids import HOPKINS_A2_ESTIMATED_LOSS_FACTOR as HOPKINS_A2_ESTIMATED_LOSS_FACTOR
from .solids import HOPKINS_A2_MEASURED_POISSON as HOPKINS_A2_MEASURED_POISSON
from .solids import HOPKINS_A2_PLATE_SPEED_AND_HFC as HOPKINS_A2_PLATE_SPEED_AND_HFC
from .solids import HOPKINS_A2_RANGES as HOPKINS_A2_RANGES
from .solids import HOPKINS_A2_ROWS as HOPKINS_A2_ROWS
from .solids import (
    HOPKINS_A2_ROWS_WITHOUT_A_DERIVED_SPEED as HOPKINS_A2_ROWS_WITHOUT_A_DERIVED_SPEED,
)
from .solids import HOPKINS_A2_SPEED_OF_SOUND_M_S as HOPKINS_A2_SPEED_OF_SOUND_M_S
from .solids import HOPKINS_A2_STEEL as HOPKINS_A2_STEEL
from .solids import HOPKINS_A2_UPPER_BOUNDS as HOPKINS_A2_UPPER_BOUNDS
from .solids import LONG_DOTTED_SPEED_CELL as LONG_DOTTED_SPEED_CELL
from .solids import LONG_ROWS_WITHOUT_A_SPEED as LONG_ROWS_WITHOUT_A_SPEED
from .solids import LONG_STEEL_SPEED_M_S as LONG_STEEL_SPEED_M_S
from .solids import LONG_UNQUANTIFIED_LOSS_FACTOR as LONG_UNQUANTIFIED_LOSS_FACTOR
from .solids import MECHEL_3_DENSITY_RANGES as MECHEL_3_DENSITY_RANGES
from .solids import MECHEL_3_PRINTED_WALL_IMPEDANCE as MECHEL_3_PRINTED_WALL_IMPEDANCE
from .solids import MECHEL_3_SCALAR_ROWS as MECHEL_3_SCALAR_ROWS
from .solids import MECHEL_3_WALL_IMPEDANCE_DEFECT as MECHEL_3_WALL_IMPEDANCE_DEFECT
from .solids import (
    MECHEL_3_WALL_IMPEDANCE_TOLERANCE as MECHEL_3_WALL_IMPEDANCE_TOLERANCE,
)
from .solids import (
    MECHEL_AND_HOPKINS_SHARED_PRODUCT as MECHEL_AND_HOPKINS_SHARED_PRODUCT,
)
from .solids import (
    MECHEL_REFERENCE_IMPEDANCE_N_S_M3 as MECHEL_REFERENCE_IMPEDANCE_N_S_M3,
)
from .solids import SOLID_TABLE_SIZES as SOLID_TABLE_SIZES
from .solids import (
    STRUCTURAL_STEEL_YOUNGS_MODULUS_BAND_PA as STRUCTURAL_STEEL_YOUNGS_MODULUS_BAND_PA,
)
from .sound_level_meters import (
    IEC61672_1_TABLE_3_TEST_LIMITS as IEC61672_1_TABLE_3_TEST_LIMITS,
)
from .sound_level_meters import IEC61672_1_TABLE_4_F_AND_E as IEC61672_1_TABLE_4_F_AND_E
from .sound_level_meters import IEC61672_1_TABLE_4_S as IEC61672_1_TABLE_4_S
from .sound_level_meters import IEC61672_1_TABLE_5 as IEC61672_1_TABLE_5
from .sound_level_meters import IEC61672_1_TABLE_B1 as IEC61672_1_TABLE_B1
from .sound_level_meters import IEC61672_1_TEXT_LIMITS as IEC61672_1_TEXT_LIMITS
from .sound_level_meters import IEC61672_3_STATEMENT_R as IEC61672_3_STATEMENT_R
from .sound_level_meters import IEC61672_3_STATEMENT_S as IEC61672_3_STATEMENT_S
from .sound_level_meters import IEC61672_3_STATEMENT_T as IEC61672_3_STATEMENT_T
from .soundscape import ISD_LOCATION_MEDIANS as ISD_LOCATION_MEDIANS
from .soundscape import ISD_REGENTS_PARK_JAPAN_ANSWERS as ISD_REGENTS_PARK_JAPAN_ANSWERS
from .soundscape import (
    ISO12913_2_FIGURE_C4_ATTRIBUTES as ISO12913_2_FIGURE_C4_ATTRIBUTES,
)
from .soundscape import (
    ISO12913_2_METHOD_A_CATEGORIES as ISO12913_2_METHOD_A_CATEGORIES,
)
from .soundscape import (
    ISO12913_3_COORDINATE_RANGE_PRINTED as ISO12913_3_COORDINATE_RANGE_PRINTED,
)
from .soundscape import (
    ISO12913_3_TABLE_A1_SCALE_VALUES as ISO12913_3_TABLE_A1_SCALE_VALUES,
)
from .soundscape import ISO12913_3_TABLE_B1_RANKS as ISO12913_3_TABLE_B1_RANKS
from .soundscape import ISO12913_3_TABLE_D1 as ISO12913_3_TABLE_D1
from .speech import ANSIS3_5_ANNEX_C1 as ANSIS3_5_ANNEX_C1
from .speech import (
    ANSIS3_5_ANNEX_C1_LEVEL_DISTORTION_I5 as ANSIS3_5_ANNEX_C1_LEVEL_DISTORTION_I5,
)
from .speech import ANSIS3_5_ANNEX_C1_NOISE as ANSIS3_5_ANNEX_C1_NOISE
from .speech import ANSIS3_5_ANNEX_C1_SPEECH as ANSIS3_5_ANNEX_C1_SPEECH
from .speech import ANSIS3_5_ANNEX_C2 as ANSIS3_5_ANNEX_C2
from .speech import ANSIS3_5_ANNEX_C2_MASKING as ANSIS3_5_ANNEX_C2_MASKING
from .speech import ANSIS3_5_BAND_IMPORTANCE_SUM as ANSIS3_5_BAND_IMPORTANCE_SUM
from .speech import ANSIS3_5_CRITICAL_IMPORTANCE_SUM as ANSIS3_5_CRITICAL_IMPORTANCE_SUM
from .speech import ANSIS3_5_CRITICAL_TABLE1 as ANSIS3_5_CRITICAL_TABLE1
from .speech import ANSIS3_5_DISTURBANCE_5000HZ as ANSIS3_5_DISTURBANCE_5000HZ
from .speech import ANSIS3_5_EQUAL_IMPORTANCE_SUM as ANSIS3_5_EQUAL_IMPORTANCE_SUM
from .speech import ANSIS3_5_LOUD_1KHZ as ANSIS3_5_LOUD_1KHZ
from .speech import ANSIS3_5_MASKING_Z_200HZ as ANSIS3_5_MASKING_Z_200HZ
from .speech import ANSIS3_5_NOISE_PLUS_LOSS as ANSIS3_5_NOISE_PLUS_LOSS
from .speech import ANSIS3_5_OCTAVE_IMPORTANCE_SUM as ANSIS3_5_OCTAVE_IMPORTANCE_SUM
from .speech import ANSIS3_5_OCTAVE_TABLE4 as ANSIS3_5_OCTAVE_TABLE4
from .speech import ANSIS3_5_OCTAVE_TABLE4_SHARED as ANSIS3_5_OCTAVE_TABLE4_SHARED
from .speech import ANSIS3_5_STANDARD_QUIET as ANSIS3_5_STANDARD_QUIET
from .speech import ANSIS3_5_THIRD_OCTAVE_TABLE3 as ANSIS3_5_THIRD_OCTAVE_TABLE3
from .speech import ANSIS3_5_WG_CB1_IMPORTANCE as ANSIS3_5_WG_CB1_IMPORTANCE
from .speech import ANSIS3_5_WG_CB1_SII as ANSIS3_5_WG_CB1_SII
from .speech import ANSIS3_5_WG_CB1_SII_EXACT as ANSIS3_5_WG_CB1_SII_EXACT
from .speech import ANSIS3_5_WG_CB_NOISE as ANSIS3_5_WG_CB_NOISE
from .speech import ANSIS3_5_WG_CB_SII as ANSIS3_5_WG_CB_SII
from .speech import ANSIS3_5_WG_CB_SII_EXACT as ANSIS3_5_WG_CB_SII_EXACT
from .speech import ANSIS3_5_WG_CB_SPEECH as ANSIS3_5_WG_CB_SPEECH
from .speech import ANSIS3_5_WG_CB_THRESHOLD as ANSIS3_5_WG_CB_THRESHOLD
from .speech import ANSIS3_5_WG_ECB1_IMPORTANCE as ANSIS3_5_WG_ECB1_IMPORTANCE
from .speech import ANSIS3_5_WG_ECB1_SII as ANSIS3_5_WG_ECB1_SII
from .speech import ANSIS3_5_WG_ECB1_SII_EXACT as ANSIS3_5_WG_ECB1_SII_EXACT
from .speech import ANSIS3_5_WG_ECB_NOISE as ANSIS3_5_WG_ECB_NOISE
from .speech import ANSIS3_5_WG_ECB_SII as ANSIS3_5_WG_ECB_SII
from .speech import ANSIS3_5_WG_ECB_SII_EXACT as ANSIS3_5_WG_ECB_SII_EXACT
from .speech import ANSIS3_5_WG_ECB_SPEECH as ANSIS3_5_WG_ECB_SPEECH
from .speech import ANSIS3_5_WG_ECB_THRESHOLD as ANSIS3_5_WG_ECB_THRESHOLD
from .speech import ANSIS3_5_WG_FLAT_CASES as ANSIS3_5_WG_FLAT_CASES
from .speech import ANSIS3_5_WG_OCTAVE1_IMPORTANCE as ANSIS3_5_WG_OCTAVE1_IMPORTANCE
from .speech import ANSIS3_5_WG_OCTAVE1_SII as ANSIS3_5_WG_OCTAVE1_SII
from .speech import ANSIS3_5_WG_OCTAVE1_SII_EXACT as ANSIS3_5_WG_OCTAVE1_SII_EXACT
from .speech import ANSIS3_5_WG_OCTAVE_NOISE as ANSIS3_5_WG_OCTAVE_NOISE
from .speech import ANSIS3_5_WG_OCTAVE_SII as ANSIS3_5_WG_OCTAVE_SII
from .speech import ANSIS3_5_WG_OCTAVE_SII_EXACT as ANSIS3_5_WG_OCTAVE_SII_EXACT
from .speech import ANSIS3_5_WG_OCTAVE_SPEECH as ANSIS3_5_WG_OCTAVE_SPEECH
from .speech import ANSIS3_5_WG_OCTAVE_THRESHOLD as ANSIS3_5_WG_OCTAVE_THRESHOLD
from .speech import ANSIS3_5_WG_TO1_IMPORTANCE as ANSIS3_5_WG_TO1_IMPORTANCE
from .speech import ANSIS3_5_WG_TO1_SII as ANSIS3_5_WG_TO1_SII
from .speech import ANSIS3_5_WG_TO1_SII_EXACT as ANSIS3_5_WG_TO1_SII_EXACT
from .speech import ANSIS3_5_WG_TO_NOISE as ANSIS3_5_WG_TO_NOISE
from .speech import ANSIS3_5_WG_TO_SII as ANSIS3_5_WG_TO_SII
from .speech import ANSIS3_5_WG_TO_SII_EXACT as ANSIS3_5_WG_TO_SII_EXACT
from .speech import ANSIS3_5_WG_TO_SPEECH as ANSIS3_5_WG_TO_SPEECH
from .speech import ANSIS3_5_WG_TO_THRESHOLD as ANSIS3_5_WG_TO_THRESHOLD
from .speech import IEC60268_16_ANNEX_M_ART_DB as IEC60268_16_ANNEX_M_ART_DB
from .speech import (
    IEC60268_16_ANNEX_M_EFFECTIVE_SNR as IEC60268_16_ANNEX_M_EFFECTIVE_SNR,
)
from .speech import (
    IEC60268_16_ANNEX_M_INTENSITY_SCALE as IEC60268_16_ANNEX_M_INTENSITY_SCALE,
)
from .speech import (
    IEC60268_16_ANNEX_M_INTENSITY_THRESHOLD as IEC60268_16_ANNEX_M_INTENSITY_THRESHOLD,
)
from .speech import (
    IEC60268_16_ANNEX_M_MEASURED_AMBIENT as IEC60268_16_ANNEX_M_MEASURED_AMBIENT,
)
from .speech import (
    IEC60268_16_ANNEX_M_MEASURED_COMBINED_ADJUSTMENT as IEC60268_16_ANNEX_M_MEASURED_COMBINED_ADJUSTMENT,
)
from .speech import (
    IEC60268_16_ANNEX_M_MEASURED_COMBINED_LEVEL as IEC60268_16_ANNEX_M_MEASURED_COMBINED_LEVEL,
)
from .speech import (
    IEC60268_16_ANNEX_M_MEASURED_INTENSITY as IEC60268_16_ANNEX_M_MEASURED_INTENSITY,
)
from .speech import (
    IEC60268_16_ANNEX_M_MEASURED_INTENSITY_MASKING as IEC60268_16_ANNEX_M_MEASURED_INTENSITY_MASKING,
)
from .speech import (
    IEC60268_16_ANNEX_M_MEASURED_LEVEL as IEC60268_16_ANNEX_M_MEASURED_LEVEL,
)
from .speech import (
    IEC60268_16_ANNEX_M_MEASURED_MASKING_DB as IEC60268_16_ANNEX_M_MEASURED_MASKING_DB,
)
from .speech import (
    IEC60268_16_ANNEX_M_MEASURED_MASKING_MILLI as IEC60268_16_ANNEX_M_MEASURED_MASKING_MILLI,
)
from .speech import (
    IEC60268_16_ANNEX_M_MEASURED_MASKING_THRESHOLD_ADJUSTMENT as IEC60268_16_ANNEX_M_MEASURED_MASKING_THRESHOLD_ADJUSTMENT,
)
from .speech import IEC60268_16_ANNEX_M_MEASURED_MTF as IEC60268_16_ANNEX_M_MEASURED_MTF
from .speech import (
    IEC60268_16_ANNEX_M_MEASURED_NOISE_ADJUSTMENT as IEC60268_16_ANNEX_M_MEASURED_NOISE_ADJUSTMENT,
)
from .speech import (
    IEC60268_16_ANNEX_M_MEASURED_NOISE_TRANSFER as IEC60268_16_ANNEX_M_MEASURED_NOISE_TRANSFER,
)
from .speech import IEC60268_16_ANNEX_M_MEASURED_SNR as IEC60268_16_ANNEX_M_MEASURED_SNR
from .speech import IEC60268_16_ANNEX_M_MTI as IEC60268_16_ANNEX_M_MTI
from .speech import (
    IEC60268_16_ANNEX_M_OPERATIONAL_AMBIENT as IEC60268_16_ANNEX_M_OPERATIONAL_AMBIENT,
)
from .speech import (
    IEC60268_16_ANNEX_M_OPERATIONAL_COMBINED_ADJUSTMENT as IEC60268_16_ANNEX_M_OPERATIONAL_COMBINED_ADJUSTMENT,
)
from .speech import (
    IEC60268_16_ANNEX_M_OPERATIONAL_COMBINED_LEVEL as IEC60268_16_ANNEX_M_OPERATIONAL_COMBINED_LEVEL,
)
from .speech import (
    IEC60268_16_ANNEX_M_OPERATIONAL_INTENSITY as IEC60268_16_ANNEX_M_OPERATIONAL_INTENSITY,
)
from .speech import (
    IEC60268_16_ANNEX_M_OPERATIONAL_INTENSITY_MASKING as IEC60268_16_ANNEX_M_OPERATIONAL_INTENSITY_MASKING,
)
from .speech import (
    IEC60268_16_ANNEX_M_OPERATIONAL_LEVEL as IEC60268_16_ANNEX_M_OPERATIONAL_LEVEL,
)
from .speech import (
    IEC60268_16_ANNEX_M_OPERATIONAL_MASKING_DB as IEC60268_16_ANNEX_M_OPERATIONAL_MASKING_DB,
)
from .speech import (
    IEC60268_16_ANNEX_M_OPERATIONAL_MASKING_MILLI as IEC60268_16_ANNEX_M_OPERATIONAL_MASKING_MILLI,
)
from .speech import (
    IEC60268_16_ANNEX_M_OPERATIONAL_MASKING_THRESHOLD_TRANSFER as IEC60268_16_ANNEX_M_OPERATIONAL_MASKING_THRESHOLD_TRANSFER,
)
from .speech import (
    IEC60268_16_ANNEX_M_OPERATIONAL_MTF as IEC60268_16_ANNEX_M_OPERATIONAL_MTF,
)
from .speech import (
    IEC60268_16_ANNEX_M_OPERATIONAL_NOISE_TRANSFER as IEC60268_16_ANNEX_M_OPERATIONAL_NOISE_TRANSFER,
)
from .speech import (
    IEC60268_16_ANNEX_M_OPERATIONAL_SNR as IEC60268_16_ANNEX_M_OPERATIONAL_SNR,
)
from .speech import IEC60268_16_ANNEX_M_SOURCE_MTF as IEC60268_16_ANNEX_M_SOURCE_MTF
from .speech import IEC60268_16_ANNEX_M_STI as IEC60268_16_ANNEX_M_STI
from .transmission_loss import BIES_7_6_BANDS_HZ as BIES_7_6_BANDS_HZ
from .transmission_loss import (
    BIES_7_6_TRANSMISSION_LOSS as BIES_7_6_TRANSMISSION_LOSS,
)
from .underwater import UW_REFERENCE_OFFSET_DB as UW_REFERENCE_OFFSET_DB
from .vibration import DIRECTIVE_2002_44_HAV_EAV as DIRECTIVE_2002_44_HAV_EAV
from .vibration import DIRECTIVE_2002_44_HAV_ELV as DIRECTIVE_2002_44_HAV_ELV
from .vibration import DIRECTIVE_2002_44_WBV_EAV as DIRECTIVE_2002_44_WBV_EAV
from .vibration import DIRECTIVE_2002_44_WBV_ELV as DIRECTIVE_2002_44_WBV_ELV
from .vibration import ISO2631_5_ANNEX_D_A as ISO2631_5_ANNEX_D_A
from .vibration import ISO2631_5_ANNEX_D_B as ISO2631_5_ANNEX_D_B
from .vibration import ISO2631_5_ANNEX_D_FS as ISO2631_5_ANNEX_D_FS
from .vibration import ISO2631_5_DZD_MALE as ISO2631_5_DZD_MALE
from .vibration import ISO2631_5_PI_MALE as ISO2631_5_PI_MALE
from .vibration import ISO2631_5_R_FEMALE as ISO2631_5_R_FEMALE
from .vibration import ISO2631_5_R_FEMALE_CORRECTED as ISO2631_5_R_FEMALE_CORRECTED
from .vibration import ISO2631_5_R_MALE as ISO2631_5_R_MALE
from .vibration import ISO2631_5_SD_FEMALE as ISO2631_5_SD_FEMALE
from .vibration import ISO5349_1_VWF_A8 as ISO5349_1_VWF_A8
from .vibration import ISO5349_1_VWF_DY_YEARS as ISO5349_1_VWF_DY_YEARS
from .vibration import ISO5349_2_E3_A8 as ISO5349_2_E3_A8
from .vibration import ISO5349_2_E21_A8 as ISO5349_2_E21_A8
from .vibration import ISO7626_1_DECADE_COMPLIANCE as ISO7626_1_DECADE_COMPLIANCE
from .vibration import ISO7626_1_DECADE_FREQ_HZ as ISO7626_1_DECADE_FREQ_HZ
from .vibration import ISO7626_1_DECADE_MOBILITY as ISO7626_1_DECADE_MOBILITY
from .vibration import ISO7626_2_CAL_ACCELERANCE as ISO7626_2_CAL_ACCELERANCE
from .vibration import ISO7626_2_CAL_MASS_KG as ISO7626_2_CAL_MASS_KG
from .vibration import ISO7626_2_CAL_MOBILITY_100HZ as ISO7626_2_CAL_MOBILITY_100HZ
from .vibration import ISO7626_2_RANDOM_ERROR_PCT as ISO7626_2_RANDOM_ERROR_PCT
from .vibration import ISO7626_5_CHANNEL_MAGNITUDE as ISO7626_5_CHANNEL_MAGNITUDE
from .vibration import ISO7626_5_CHANNEL_PHASE_DEG as ISO7626_5_CHANNEL_PHASE_DEG
from .vibration import ISO7626_5_COHERENCE_RECORDS as ISO7626_5_COHERENCE_RECORDS
from .vibration import ISO7626_5_FIGURE10_FINAL_VALUE as ISO7626_5_FIGURE10_FINAL_VALUE
from .vibration import ISO7626_5_FS_HZ as ISO7626_5_FS_HZ
from .vibration import ISO7626_5_HIGH_COHERENCE as ISO7626_5_HIGH_COHERENCE
from .vibration import ISO7626_5_MASS_KG as ISO7626_5_MASS_KG
from .vibration import ISO7626_5_NATURAL_FREQUENCY_HZ as ISO7626_5_NATURAL_FREQUENCY_HZ
from .vibration import ISO7626_5_PEAK_N as ISO7626_5_PEAK_N
from .vibration import ISO7626_5_PULSE_SIGMA_S as ISO7626_5_PULSE_SIGMA_S
from .vibration import ISO7626_5_PULSE_TIME_S as ISO7626_5_PULSE_TIME_S
from .vibration import ISO7626_5_RESPONSE_END_RATIO as ISO7626_5_RESPONSE_END_RATIO
from .vibration import (
    ISO7626_5_RESPONSE_MIDPOINT_RATIO as ISO7626_5_RESPONSE_MIDPOINT_RATIO,
)
from .vibration import ISO7626_5_SAMPLES as ISO7626_5_SAMPLES
from .vibration import ISO7626_5_WINDOWED_END_RATIO as ISO7626_5_WINDOWED_END_RATIO
from .vibration import (
    ISO8041_1_ANNEX_B_BAND_LIMITING as ISO8041_1_ANNEX_B_BAND_LIMITING,
)
from .vibration import ISO8041_1_ANNEX_B_FACTORS as ISO8041_1_ANNEX_B_FACTORS
from .vibration import ISO8041_1_ANNEX_B_PHASES_DEG as ISO8041_1_ANNEX_B_PHASES_DEG
from .vibration import (
    ISO8041_1_BURST_WBV_ANGULAR_FREQUENCY_RAD_S as ISO8041_1_BURST_WBV_ANGULAR_FREQUENCY_RAD_S,
)
from .vibration import ISO8041_1_BURST_WBV_DURATION_S as ISO8041_1_BURST_WBV_DURATION_S
from .vibration import ISO8041_1_BURST_WBV_REPEAT_S as ISO8041_1_BURST_WBV_REPEAT_S
from .vibration import ISO8041_1_BURST_WBV_START_S as ISO8041_1_BURST_WBV_START_S
from .vibration import (
    ISO8041_1_RUNNING_RMS_CONSISTENCY_PERCENT as ISO8041_1_RUNNING_RMS_CONSISTENCY_PERCENT,
)
from .vibration import ISO8041_1_TABLE4_TRANSITIONS as ISO8041_1_TABLE4_TRANSITIONS
from .vibration import ISO8041_1_TABLE5_TOLERANCES as ISO8041_1_TABLE5_TOLERANCES
from .vibration import ISO8041_1_TABLE8_ONE_CYCLE as ISO8041_1_TABLE8_ONE_CYCLE
from .vibration import (
    ISO8041_1_TABLE8_TOLERANCE_PERCENT as ISO8041_1_TABLE8_TOLERANCE_PERCENT,
)
from .vibration import ISO8041_1_TABLE10_DECAY_S as ISO8041_1_TABLE10_DECAY_S
from .vibration import (
    ISO8041_1_TABLE11_DECAY_RATE_DB_PER_S as ISO8041_1_TABLE11_DECAY_RATE_DB_PER_S,
)
from .vibration import ISO8041_1_TABLE11_DECAY_S as ISO8041_1_TABLE11_DECAY_S
from .vibration import ISO8041_1_WB_FACTOR_1HZ as ISO8041_1_WB_FACTOR_1HZ
from .vibration import ISO8041_1_WB_FACTOR_6P31HZ as ISO8041_1_WB_FACTOR_6P31HZ
from .vibration import ISO8041_1_WB_FACTOR_100HZ as ISO8041_1_WB_FACTOR_100HZ
from .vibration import ISO8041_1_WBV_REF_FREQ_HZ as ISO8041_1_WBV_REF_FREQ_HZ
from .vibration import ISO8041_1_WC_REF_FACTOR as ISO8041_1_WC_REF_FACTOR
from .vibration import ISO8041_1_WD_FACTOR_1HZ as ISO8041_1_WD_FACTOR_1HZ
from .vibration import ISO8041_1_WD_REF_FACTOR as ISO8041_1_WD_REF_FACTOR
from .vibration import ISO8041_1_WE_FACTOR_8HZ as ISO8041_1_WE_FACTOR_8HZ
from .vibration import (
    ISO8041_1_WEIGHTING_CONSISTENCY_PERCENT as ISO8041_1_WEIGHTING_CONSISTENCY_PERCENT,
)
from .vibration import ISO8041_1_WF_FACTOR_0P1HZ as ISO8041_1_WF_FACTOR_0P1HZ
from .vibration import ISO8041_1_WF_FACTOR_0P1585HZ as ISO8041_1_WF_FACTOR_0P1585HZ
from .vibration import ISO8041_1_WH_REF_FACTOR as ISO8041_1_WH_REF_FACTOR
from .vibration import ISO8041_1_WH_REF_FREQ_HZ as ISO8041_1_WH_REF_FREQ_HZ
from .vibration import ISO8041_1_WJ_FACTOR_6P31HZ as ISO8041_1_WJ_FACTOR_6P31HZ
from .vibration import ISO8041_1_WJ_FACTOR_8HZ as ISO8041_1_WJ_FACTOR_8HZ
from .vibration import ISO8041_1_WK_FACTOR_6P31HZ as ISO8041_1_WK_FACTOR_6P31HZ
from .vibration import ISO8041_1_WM_FACTOR_1P585HZ as ISO8041_1_WM_FACTOR_1P585HZ
from .vibration import ISO8041_2_COVERAGE_FACTOR as ISO8041_2_COVERAGE_FACTOR
from .vibration import (
    ISO8041_2_MAX_EXPANDED_UNCERTAINTY_PERCENT as ISO8041_2_MAX_EXPANDED_UNCERTAINTY_PERCENT,
)
from .vibration import (
    ISO8041_2_TABLE2_INDICATION_PERCENT as ISO8041_2_TABLE2_INDICATION_PERCENT,
)
from .vibration import (
    ISO8041_2_TABLE2_LOW_FREQUENCY_INDICATION_PERCENT as ISO8041_2_TABLE2_LOW_FREQUENCY_INDICATION_PERCENT,
)
from .vibration import (
    ISO8041_2_TABLE2_WEIGHTING_CONSISTENCY_PERCENT as ISO8041_2_TABLE2_WEIGHTING_CONSISTENCY_PERCENT,
)
from .vibration import ISO8041_2_TABLE6 as ISO8041_2_TABLE6
from .vibration import ISO8041_2_TABLE7 as ISO8041_2_TABLE7
from .vibration import ISO8041_2_TABLE7_COLUMNS as ISO8041_2_TABLE7_COLUMNS
from .vibration import ISO8041_2_TABLE8 as ISO8041_2_TABLE8
from .vibration import ISO8041_2_TABLE8_COLUMNS as ISO8041_2_TABLE8_COLUMNS
from .vibration import ISO8041_2_TABLE9 as ISO8041_2_TABLE9
from .vibration import ISO8041_2_TABLE9_COLUMNS as ISO8041_2_TABLE9_COLUMNS
from .vibration import ISO10846_1_EQ6_FORCE_RATIO as ISO10846_1_EQ6_FORCE_RATIO
from .vibration import ISO10846_3_ACCURACY_DB as ISO10846_3_ACCURACY_DB
from .vibration import ISO10846_3_ACCURACY_FRACTION as ISO10846_3_ACCURACY_FRACTION
from .vibration import ISO10846_3_LIMIT_BIAS_RATIO as ISO10846_3_LIMIT_BIAS_RATIO
from .vibration import ISO10846_3_LIMIT_DELTA_L_DB as ISO10846_3_LIMIT_DELTA_L_DB
from .vibration import (
    ISO10846_4_EFFECTIVE_MASS_TOL_DB as ISO10846_4_EFFECTIVE_MASS_TOL_DB,
)
from .vibration import ISO10846_4_NOTE1_BIAS_DB as ISO10846_4_NOTE1_BIAS_DB
from .vibration import ISO10846_4_OUTPUT_MASS_FACTOR as ISO10846_4_OUTPUT_MASS_FACTOR
from .vibration import ISO10846_5_BLOCKED_OUTPUT_DB as ISO10846_5_BLOCKED_OUTPUT_DB
from .vibration import ISO10846_5_COVERAGE_FACTOR as ISO10846_5_COVERAGE_FACTOR
from .vibration import (
    ISO10846_5_DRIVING_POINT_TOL_DB as ISO10846_5_DRIVING_POINT_TOL_DB,
)
from .vibration import ISO10846_5_TABLE_B1_U_DB as ISO10846_5_TABLE_B1_U_DB
from .vibration import ISO10846_5_UNWANTED_INPUT_DB as ISO10846_5_UNWANTED_INPUT_DB
from .vibration import ISO10846_LINEARITY_STEP_DB as ISO10846_LINEARITY_STEP_DB
from .vibration import ISO10846_LINEARITY_TOL_DB as ISO10846_LINEARITY_TOL_DB
from .vibration import (
    ISO10846_MIN_FREQUENCIES_PER_BAND as ISO10846_MIN_FREQUENCIES_PER_BAND,
)
from .vibration import sdof_gaussian_impact as sdof_gaussian_impact
from .wave3_solids import NORTON_KARCZUB_3_1 as NORTON_KARCZUB_3_1
from .wave3_solids import NORTON_KARCZUB_6_1 as NORTON_KARCZUB_6_1
from .wave3_solids import NORTON_KARCZUB_APPENDIX_4A as NORTON_KARCZUB_APPENDIX_4A
from .wave3_solids import NORTON_KARCZUB_APPENDIX_4B as NORTON_KARCZUB_APPENDIX_4B
from .wave3_solids import NORTON_KARCZUB_APPENDIX_4C as NORTON_KARCZUB_APPENDIX_4C
from .wave3_solids import ROSSING_15_5 as ROSSING_15_5
from .wave3_solids import VIGRAN_3_1 as VIGRAN_3_1
from .wave4_building import HARRIS_31_2 as HARRIS_31_2
from .wave4_building import HARRIS_31_3 as HARRIS_31_3
from .wave4_building import HARRIS_31_5 as HARRIS_31_5
from .wave4_building import HARRIS_31_6 as HARRIS_31_6
from .wave4_building import HARRIS_31_7 as HARRIS_31_7
from .wave4_building import HARRIS_31_8 as HARRIS_31_8
from .wave4_building import HARRIS_31_9 as HARRIS_31_9
from .wave4_building import HARRIS_1977_19_2 as HARRIS_1977_19_2
from .wave4_building import HARRIS_1977_19_3 as HARRIS_1977_19_3
from .wave4_building import HARRIS_1977_19_4 as HARRIS_1977_19_4
from .wave4_building import ROSSING_11_4 as ROSSING_11_4
from .wave4_fluids import ROSSING_8_1 as ROSSING_8_1
from .wave4_fluids import ROSSING_8_2 as ROSSING_8_2
from .wave4_fluids import ROSSING_8_3 as ROSSING_8_3
from .wave4_fluids import ROSSING_8_4 as ROSSING_8_4
from .wave4_materials import HARRIS_30_2 as HARRIS_30_2
from .wave4_materials import HARRIS_30_3 as HARRIS_30_3
from .wave4_materials import HARRIS_1977_14_2 as HARRIS_1977_14_2
from .wave4_materials import ROSSING_6_5 as ROSSING_6_5
from .wave4_materials import VIGRAN_8_3 as VIGRAN_8_3
