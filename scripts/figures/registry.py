#  Copyright (c) 2026. Jose Manuel Requena Plens
"""The catalogue of every generated asset, and the run that produces it.

:data:`_FIGURE_FUNCS` is the order ``make graphs`` walks and the list
``--figure`` resolves against; :data:`_ANIMATIONS` is the same for the clips.
The registries are also where the run is scheduled from: which figures must
render their four variants in one worker to reuse a memoised analysis, how
expensive each task is so the heavy ones are submitted first, and the
name-consistency assertions that make a rename fail at import instead of
silently degrouping a cached figure or dropping a clip's field builder.
:func:`main` is the command line over the same tables.
"""

import argparse
import os
import subprocess
import sys
import warnings
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any, Literal, NamedTuple

import assets_dir
import clip_placement
import encode_slots
import matplotlib.pyplot as plt

from phonometry._i18n import Language
from phonometry.io import FFmpegNotFoundError
from phonometry.simulation import Compute, ComputeFallbackWarning

from .aircraft import (
    generate_aircraft_atmospheric_absorption,
    generate_airport_contour,
    generate_airport_noise,
    generate_airport_segment_breakdown,
    generate_airport_segment_corrections,
    generate_airport_sor,
    generate_anp_contour,
    generate_anp_npd,
    generate_anp_procedural_profile,
    generate_anp_profile,
    generate_epnl,
    generate_npd_atmosphere_attenuation,
    generate_npd_atmosphere_increment,
    generate_npd_atmosphere_revised,
    generate_npd_atmosphere_spectral_classes,
    generate_rotorcraft_contour,
    generate_rotorcraft_flight_conditions,
    generate_rotorcraft_flyover_event,
    generate_rotorcraft_ground_effect,
    generate_rotorcraft_hemisphere,
    generate_rotorcraft_hover_ring,
    generate_rotorcraft_insertion_loss,
    generate_rotorcraft_kinematics,
    generate_rotorcraft_mean_ground_plane,
    generate_rotorcraft_terrain_screening,
)
from .building import (
    generate_background_corrected_level,
    generate_background_correction_regimes,
    generate_ceiling_plenum_flanking,
    generate_composite_facade_weak_element,
    generate_dbhr_global_index,
    generate_extended_insulation_rating,
    generate_facade_elevation_geometry,
    generate_facade_field_insulation,
    generate_facade_prediction,
    generate_fast_reverberation_correction,
    generate_field_airborne_insulation,
    generate_flanking_level_difference,
    generate_flanking_transmission,
    generate_heavy_impact_sources,
    generate_impact_rating,
    generate_insulation_adaptation_terms,
    generate_insulation_rating,
    generate_insulation_uncertainty_demo,
    generate_intensity_element_insulation,
    generate_intensity_field_indicator,
    generate_intensity_insulation,
    generate_lab_insulation_result,
    generate_lab_versus_field_insulation,
    generate_low_frequency_intensity,
    generate_low_frequency_procedure,
    generate_radiated_power_outdoor,
    generate_service_equipment_background_duration,
    generate_service_equipment_calibration,
    generate_service_equipment_disturbance,
    generate_service_equipment_instrument_agreement,
    generate_service_equipment_level,
    generate_service_equipment_position_spread,
    generate_service_equipment_positions,
    generate_service_equipment_varying_background,
    generate_strong_coupling_check,
    generate_survey_impact_insulation,
    generate_survey_insulation,
)
from .building_design import (
    generate_aperture_slit_geometry,
    generate_coupling_term_regimes,
    generate_detailed_impact_paths,
    generate_detailed_prediction_paths,
    generate_double_wall_geometry,
    generate_floating_floor_prediction,
    generate_floor_covering_improvement,
    generate_impact_prediction_terms,
    generate_installed_structure_borne,
    generate_masonry_wall_ties,
    generate_orthotropic_transmission_loss,
    generate_panel_insulation_concept,
    generate_plateau_transmission_loss,
    generate_prediction_flanking_demo,
    generate_radiation_efficiency_panels,
    generate_single_panel_rating,
    generate_soft_covering_prediction,
    generate_structure_borne_conversion,
    generate_structure_borne_power,
    generate_tapping_force_spectrum,
)
from .building_lab_rules import (
    generate_joint_insulation,
    generate_lab_floor_covering_improvement,
    generate_lab_lining_improvement,
    generate_rainfall_octave_bands,
    generate_rainfall_sound,
)
from .correlation_analysis import (
    generate_cepstrum_echo,
    generate_cepstrum_variants,
    generate_correlation_normalizations,
    generate_envelope_spectrum,
    generate_gcc_phat_delay,
    generate_hilbert_envelope,
    generate_ir_alignment,
    generate_lifter_split,
    generate_synchronous_average,
    generate_tsa_noise_reduction,
)
from .datasheets import (
    generate_datasheet_absorption_rating,
    generate_datasheet_impact_improvement_rating,
    generate_datasheet_sound_reduction_rating,
)
from .devices import (
    generate_channel_weight_map,
    generate_control_valve_noise,
    generate_discrete_point_qualification,
    generate_distortion,
    generate_duct_attenuation_elements,
    generate_duct_mode_cut_on,
    generate_duct_path_cascade,
    generate_duct_regenerated_noise,
    generate_duct_sheet_verification,
    generate_enclosure_cabin_insulation,
    generate_enclosure_insertion_loss,
    generate_enclosure_required_tl,
    generate_expansion_chamber_geometry,
    generate_extended_tube_geometry,
    generate_fan_sound_power,
    generate_feedback_stability,
    generate_field_indicators,
    generate_free_field_check,
    generate_free_field_deviations,
    generate_frequency_response,
    generate_hard_walled_sound_power,
    generate_headphones_characteristic_voltage,
    generate_headphones_coupler_response,
    generate_headphones_impedance,
    generate_headphones_programme_signal,
    generate_headphones_protection_microphone,
    generate_headphones_test_persons,
    generate_helmholtz_branch_geometry,
    generate_high_frequency_air_absorption,
    generate_high_frequency_sound_power,
    generate_hvac_elbow_flow_noise,
    generate_hvac_end_reflection,
    generate_in_duct_flow_correction,
    generate_in_situ_noise_control,
    generate_in_situ_sound_power,
    generate_induction_loop_amplifier,
    generate_induction_loop_combi,
    generate_induction_loop_counter,
    generate_induction_loop_field,
    generate_induction_loop_neck_loop,
    generate_induction_loop_overload,
    generate_induction_loop_verification,
    generate_intensity_class,
    generate_intensity_demo,
    generate_intensity_scan_power,
    generate_intermodulation_tests,
    generate_k1_k2_corrections,
    generate_k_weighting_response,
    generate_loudness_gating,
    generate_loudness_range,
    generate_loudspeaker_directivity,
    generate_loudspeaker_impedance,
    generate_loudspeaker_response,
    generate_loudspeaker_thd,
    generate_microphone_directivity,
    generate_microphone_distortion,
    generate_microphone_noise,
    generate_microphone_noise_weightings,
    generate_microphone_patterns,
    generate_microphone_positions_hemisphere,
    generate_microphone_response,
    generate_modulation_distortion,
    generate_partial_power_map,
    generate_phase_decomposition,
    generate_piston_baffle_geometry,
    generate_piston_directivity,
    generate_piston_radiation_impedance,
    generate_plant_air_absorption,
    generate_plant_measurement_check,
    generate_plant_measurement_contour,
    generate_plant_partial_contributions,
    generate_plant_proximity_uncertainty,
    generate_plant_sound_power,
    generate_plenum_geometry,
    generate_pp_probe_geometry,
    generate_precision_anechoic_power,
    generate_precision_positions_arrays,
    generate_program_loudness,
    generate_quarter_wave_geometry,
    generate_quasi_peak_meter,
    generate_radiation_efficiency,
    generate_radiation_plate_geometry,
    generate_reference_source_calibration,
    generate_reverberation_correction_terms,
    generate_room_to_room_chain,
    generate_room_to_room_partitions,
    generate_silencer_chain_geometry,
    generate_silencer_expansion_chamber,
    generate_silencer_extended_tube,
    generate_silencer_insertion_loss,
    generate_silencer_measurement,
    generate_silencer_selection,
    generate_silencer_side_branch,
    generate_sound_energy_burst,
    generate_sound_power_grades_declaration,
    generate_sound_power_in_duct_result,
    generate_sound_power_intensity_result,
    generate_sound_power_pressure_result,
    generate_sound_power_reverberation_result,
    generate_sound_reinforcement_geometry,
    generate_spacer_bandwidth,
    generate_special_room_reverberation,
    generate_special_room_sound_power,
    generate_special_room_suitability,
    generate_swept_sine_harmonic_responses,
    generate_swept_sine_methods,
    generate_swept_sine_thd,
    generate_true_peak_intersample,
    generate_turbine_background_correction,
    generate_turbine_positions,
    generate_turbine_room_correction,
    generate_turbine_sound_power,
    generate_valve_cavitation_noise,
    generate_vdi2081_chain_cascade,
    generate_vdi2081_fan_assemblies,
    generate_vdi2081_flow_noise,
    generate_vdi2081_room_step,
    generate_vdi2081_section_change,
    generate_vibration_sound_power,
    generate_weighting_bs468,
    generate_workstation_emission,
)
from .environment import (
    generate_air_absorption_alpha,
    generate_atmospheric_attenuation,
    generate_atmospheric_pe_range,
    generate_atmospheric_ray_fan,
    generate_atmospheric_refraction,
    generate_atmospheric_sound_speed_profiles,
    generate_barrier_direct_sound_subtraction,
    generate_barrier_geometry,
    generate_barrier_insertion_loss_methods,
    generate_barrier_reflection_index,
    generate_barrier_reflection_limit,
    generate_barrier_reflection_uncertainty,
    generate_barrier_thickness_gain,
    generate_cnossos_rail_components,
    generate_cnossos_rail_directivity,
    generate_cnossos_rail_emission,
    generate_cnossos_rail_roughness_shift,
    generate_cnossos_road_corrections,
    generate_cnossos_road_emission,
    generate_cnossos_road_gradient,
    generate_cnossos_road_speed_law,
    generate_cnossos_road_surfaces,
    generate_ground_effect_spherical,
    generate_ground_reflection_coefficient,
    generate_impulse_prominence,
    generate_impulsive_sound_onsets,
    generate_iso9613_screening_anatomy,
    generate_iso17534_qa_cases,
    generate_lden_profile,
    generate_outdoor_attenuation_breakdown,
    generate_outdoor_level_cascade,
    generate_pass_by_regression,
    generate_rd1367_activity_assessment,
    generate_rd1367_kf_ki,
    generate_rd1367_tonal_correction,
    generate_rd1367_vs_iso_tonal,
    generate_refraction_homogeneous_check,
    generate_road_device_ratings,
    generate_rolling_stock_pass_by,
    generate_rolling_stock_roughness_methods,
    generate_rolling_stock_small_deviation,
    generate_rolling_stock_test_positions,
    generate_rolling_stock_track_decay,
    generate_rolling_stock_track_decay_grid,
    generate_rolling_stock_track_roughness,
    generate_rolling_stock_uncertainty,
    generate_sel_distribution_density,
    generate_sel_distribution_exceedance,
    generate_shadow_zone_map,
    generate_software_quality_quantiles,
    generate_software_quality_round_robin,
    generate_software_quality_trc,
    generate_soundscape_binaural_indicators,
    generate_soundscape_pleasantness_eventfulness,
    generate_statistical_pass_by,
    generate_tonal_audibility,
    generate_wind_turbine_apparent_power,
    generate_wind_turbine_audibility_criterion,
    generate_wind_turbine_modulation_block,
    generate_wind_turbine_modulation_period,
    generate_wind_turbine_receptor_bins,
    generate_wind_turbine_receptor_low_frequency,
    generate_wind_turbine_receptor_rating,
    generate_wind_turbine_receptor_shear,
    generate_wind_turbine_tonality,
    generate_wind_turbine_tone_search,
)
from .fields import (
    _absorption_placement_fields,
    _aperture_fields,
    _barrier_fields,
    _barrier_reflection_fields,
    _coincidence_fields,
    _diffusion_fields,
    _dispersion_fields,
    _duct_cut_on_fields,
    _ducting_fields,
    _expansion_chamber_fields,
    _ground_effect_fields,
    _halfspace_fields,
    _impedance_tube_fields,
    _lloyd_mirror_fields,
    _metadiffuser_fields,
    _mode_conversion_fields,
    _open_end_fields,
    _pillar_fields,
    _plate_junction_fields,
    _poster_ss_for,
    _radiation_efficiency_fields,
    _refraction_fields,
    _room_mode_fields,
    _seabed_fields,
    _side_branch_fields,
    _slit_absorber_fields,
    _transmission_tube_fields,
    animate_elastic_coincidence,
    animate_elastic_halfspace_waves,
    animate_elastic_mode_conversion,
    animate_elastic_plate_junction,
    animate_elastic_radiation_efficiency,
    animate_fdtd_absorption_placement,
    animate_fdtd_aperture_slit,
    animate_fdtd_barrier,
    animate_fdtd_barrier_reflection,
    animate_fdtd_critical_angle,
    animate_fdtd_diffusion,
    animate_fdtd_dispersion,
    animate_fdtd_duct_cut_on,
    animate_fdtd_ducting,
    animate_fdtd_expansion_chamber,
    animate_fdtd_ground_effect,
    animate_fdtd_impedance_tube,
    animate_fdtd_lloyd_mirror,
    animate_fdtd_metadiffuser,
    animate_fdtd_open_end,
    animate_fdtd_pillar_hall,
    animate_fdtd_refraction,
    animate_fdtd_room_modes,
    animate_fdtd_side_branch,
    animate_fdtd_slit_absorber,
    animate_fdtd_transmission_tube,
    animate_standing_wave_tube,
)
from .fields.boundaries import _boundaries_fields, animate_fdtd_boundaries
from .fields.metadiffuser import _META_PAIR_BYTES, _META_PAIR_MARGIN
from .fields.scholte import _scholte_fields, animate_elastic_scholte
from .i18n import set_lang
from .io import generate_signal_provenance
from .materials import (
    generate_absorber_stack_geometry,
    generate_absorption_rating,
    generate_absorption_uncertainty,
    generate_adrienne_window,
    generate_airflow_resistance,
    generate_base_plate_scattering,
    generate_biot_frame_resonance,
    generate_biot_waves,
    generate_critical_coupling_impedance,
    generate_diffuse_field_absorption,
    generate_diffuser_modulation,
    generate_diffuser_prediction,
    generate_diffusion_goniometer_geometry,
    generate_diffusion_measurement_chain,
    generate_diffusion_polar,
    generate_dynamic_stiffness,
    generate_dynamic_stiffness_rig_geometry,
    generate_effective_kappa,
    generate_enclosed_gas_stiffness,
    generate_floating_floor_transmissibility,
    generate_flow_resistivity_window,
    generate_graded_slit_absorber,
    generate_helmholtz_resonator_geometry,
    generate_impedance_tube,
    generate_impedance_tube_geometry,
    generate_impedance_tube_result,
    generate_insitu_absorption,
    generate_insitu_method_windows,
    generate_insitu_setup_geometry,
    generate_limp_frame_effective_density,
    generate_metadiffuser_absorption,
    generate_metadiffuser_geometry,
    generate_metadiffuser_phase_match,
    generate_metadiffuser_polar,
    generate_metadiffuser_spectrum,
    generate_mpp_absorption_peak,
    generate_oblique_absorption,
    generate_porous_absorber_designs,
    generate_porous_medium_model,
    generate_porous_model_comparison,
    generate_published_diffusion_arrays,
    generate_published_scattering_agreement,
    generate_qrd_geometry,
    generate_qrd_working_band,
    generate_scattering_coefficient,
    generate_sheet_transfer_impedance,
    generate_slit_absorber_geometry,
    generate_slow_sound_absorber,
    generate_slow_sound_dispersion,
    generate_sound_absorption_inversion,
    generate_sound_absorption_measurement,
    generate_standing_wave_envelope,
    generate_transfer_matrix_tl,
    generate_transmission_tube_geometry,
    generate_tube_working_ranges,
)
from .media import CLIP_ENCODER_ENV, _clip_encoder, _clip_options, _extract_poster
from .metrology import (
    generate_calibration_narrowband_bias,
    generate_calibration_stability,
    generate_calibrator_verification,
    generate_comparison_air_gap,
    generate_comparison_budget,
    generate_comparison_calibration,
    generate_comparison_diameter_correction,
    generate_comparison_impedance,
    generate_comparison_jig_correction,
    generate_comparison_jig_validation,
    generate_comparison_phase,
    generate_conformance_rule_examples,
    generate_dbfs_versus_spl,
    generate_diffuse_field_sensitivity,
    generate_free_field_adjustment,
    generate_free_field_correction,
    generate_free_field_region,
    generate_free_field_uncertainty,
    generate_free_field_verification,
    generate_random_incidence_correction,
    generate_random_incidence_directivity,
    generate_rectangular_pulse,
    generate_rice_level_crossings,
    generate_rice_nongaussian_screen,
    generate_rice_peak_distribution,
    generate_runs_test,
    generate_slm_periodic_linearity,
    generate_slm_periodic_toneburst,
    generate_slm_periodic_verdict,
    generate_stationarity_glide_blind_spot,
    generate_stationarity_test,
    generate_stepped_sine_impulse_response,
    generate_time_selective_response,
    generate_trend_test,
    generate_uncertainty,
    generate_uncertainty_correlation,
    generate_uncertainty_gum_vs_mc,
)
from .perception import (
    generate_age_threshold_fractiles,
    generate_age_threshold_sex_and_spread,
    generate_annoyance_weightings,
    generate_audiometric_zero_earphones,
    generate_audiometry_sound_field,
    generate_audiometry_test_room,
    generate_audiometry_threshold_rules,
    generate_equal_loudness_contours,
    generate_erb_bandwidth,
    generate_exposure_budget,
    generate_exposure_uncertainty,
    generate_fluctuation_strength,
    generate_fluctuation_strength_specific,
    generate_hearing_protector_anr,
    generate_hearing_protector_insertion_loss,
    generate_hearing_protector_methods,
    generate_hearing_protector_reat,
    generate_hearing_threshold,
    generate_hms_modulation_bandpass,
    generate_htlan_compression,
    generate_loudness_models_comparison,
    generate_loudness_pattern,
    generate_moore_glasberg_specific_loudness,
    generate_moore_glasberg_time_loudness,
    generate_moore_glasberg_two_ears,
    generate_nipts_audiogram,
    generate_nipts_level_growth,
    generate_noise_induced_hearing_loss,
    generate_prominence_ratio_partition,
    generate_psychoacoustic_annoyance,
    generate_sharpness_pair_and_targets,
    generate_sharpness_weighting,
    generate_sii_band_procedures,
    generate_sii_hearing_loss,
    generate_sii_masking_chain,
    generate_sii_octave_masking_blindness,
    generate_sii_vocal_efforts,
    generate_sottek_specific_fluctuation,
    generate_sottek_specific_loudness,
    generate_sottek_specific_roughness,
    generate_sottek_specific_tonality,
    generate_speech_intelligibility,
    generate_standard_speech_spectrum,
    generate_sti_band_mti,
    generate_sti_curve,
    generate_sti_level_dependence,
    generate_sti_mtf_curves,
    generate_sti_occupancy_adjustment,
    generate_stoi_band_scores,
    generate_stoi_intelligibility,
    generate_stoi_segment_scores,
    generate_tnr_pr_comparison,
    generate_tonality_roughness_demo,
    generate_tonality_spectrum,
    generate_tone_audibility,
    generate_tone_audibility_levels,
    generate_tone_audibility_uncertainty,
    generate_tone_band_window_edge,
    generate_tone_prominence_assessment,
    generate_tone_to_noise_partition,
    generate_two_tone_separation,
    generate_zwicker_time_varying,
)
from .reciprocity import (
    generate_reciprocity_acoustic_centre,
    generate_reciprocity_budgets,
    generate_reciprocity_coupler_physics,
    generate_reciprocity_free_field,
    generate_reciprocity_pressure,
)
from .room import (
    generate_absorption_per_table,
    generate_decay_filter_limits,
    generate_decay_range_bias,
    generate_decay_signatures,
    generate_deconvolution_snr_gain,
    generate_directivity_and_tables,
    generate_enclosed_space_absorption,
    generate_enclosed_space_air_term,
    generate_enclosed_space_objects,
    generate_excitation_robustness,
    generate_excitation_signals,
    generate_image_source_anisotropy,
    generate_image_source_bands,
    generate_image_source_order_convergence,
    generate_image_source_plan,
    generate_image_source_reflectogram,
    generate_impulse_response,
    generate_lateral_energy_measures,
    generate_modal_count_per_band,
    generate_nc_blind_spot,
    generate_open_plan_decay,
    generate_open_plan_line_geometry,
    generate_open_plan_quality,
    generate_rectangular_room_modes,
    generate_restaurant_crowd_noise,
    generate_reverberation_model_absorption,
    generate_reverberation_models,
    generate_room_noise_criteria,
    generate_room_parameters_bands,
    generate_room_parameters_chapel,
    generate_room_proportion_modes,
    generate_schroeder_decay,
    generate_sound_strength_routes,
    generate_source_distance_bias,
    generate_stage_support_windows,
    generate_steady_state_directivity,
    generate_steady_state_field,
    generate_sweep_distortion_separation,
    generate_window_before_filtering,
    generate_workroom_spatial_decay,
)
from .schematics import (
    animate_bearing_load_zone,
    animate_block_vs_exponential,
    animate_comb_filtering,
    animate_dynamic_stiffness_sweep,
    animate_epnl_flyover,
    animate_fan_lobe_patterns,
    animate_feedback_howl,
    animate_flanking_paths,
    animate_image_source_buildup,
    animate_instantaneous_intensity,
    animate_intensity_scan_power,
    animate_iso717_shift,
    animate_loudness_gating,
    animate_modulation_transfer,
    animate_onset_detection,
    animate_porous_air_gap,
    animate_power_two_rooms,
    animate_scattering_average,
    animate_schroeder,
    animate_specific_loudness,
    animate_sweep_deconvolution,
    animate_sweep_harmonics,
    animate_synchronous_averaging,
    animate_time_weighting_ballistics,
)
from .signals import (
    generate_architecture_tradeoff,
    generate_ballistics_vs_duration,
    generate_block_processing_continuity,
    generate_c_minus_a_spectrum,
    generate_class_mask_architectures,
    generate_class_mask_overlay,
    generate_crossover_plot,
    generate_decomposition_plot,
    generate_dose_exchange,
    generate_energy_vs_arithmetic_mean,
    generate_filter_class0_mask,
    generate_filter_periodic_verdict,
    generate_filter_responses,
    generate_filter_summation,
    generate_filter_time_invariance,
    generate_filter_type_comparison,
    generate_fractional_octave_band_ruler,
    generate_g_weighting_response,
    generate_group_delay_comparison,
    generate_leakage_floor,
    generate_level_distribution,
    generate_ln_levels_example,
    generate_multichannel_response,
    generate_octave_band_levels,
    generate_parametric_eq_cascade,
    generate_parametric_eq_family,
    generate_peak_oversampling,
    generate_pole_migration,
    generate_sel_concept,
    generate_signal_responses,
    generate_slm_level_track,
    generate_slm_third_octave,
    generate_special_weighting_responses,
    generate_spectrogram_example,
    generate_streaming_level_seams,
    generate_survey_channel_average,
    generate_time_weighting_plot,
    generate_tone_burst_iec,
    generate_weighting_accuracy_hf,
    generate_weighting_class_mask,
    generate_weighting_responses,
    generate_zero_phase_comparison,
)
from .simulation import (
    generate_elastic_halfspace_waves,
    generate_elastic_probe_traces,
    generate_fdtd_domain_geometry,
    generate_fdtd_plane_wave_launch,
    generate_fdtd_room_modes,
    generate_fdtd_simulation,
    generate_metadiffuser_meshed_panel,
    generate_metadiffuser_ntff_polar,
    generate_scholte_interface_wave,
)
from .spectral_estimation import (
    generate_calibrated_spectrogram,
    generate_coherent_output_snr,
    generate_cross_spectral_density_delay,
    generate_miso_coherence,
    generate_multitaper_psd_confidence,
    generate_noise_colors,
    generate_psd_confidence_smoothing,
    generate_psd_segment_tradeoff,
    generate_window_functions_tradeoff,
    generate_zoom_fft_resolution,
)
from .system_measurement import (
    generate_golay_ir,
    generate_regularized_inversion,
    generate_resampling_antialias,
    generate_shaped_sweep,
    generate_tone_burst_train,
)
from .theme import set_theme
from .underwater import (
    generate_detection_range,
    generate_eigenray_arrivals,
    generate_gaussian_beam_caustic,
    generate_marine_mammal_assessment,
    generate_marine_mammal_audiograms,
    generate_marine_mammal_exposure_functions,
    generate_marine_mammal_weighting,
    generate_normal_modes,
    generate_numerical_propagation,
    generate_ocean_ambient_noise,
    generate_pe_paraxial_error,
    generate_pile_driving,
    generate_piling_campaign_accumulation,
    generate_ray_turning_point,
    generate_seabed_reflection,
    generate_seabed_reflection_coefficient,
    generate_seawater_absorption,
    generate_ship_source_level,
    generate_ship_traffic_noise,
    generate_sonar_budget,
    generate_sonar_detection_terms,
    generate_sonar_equation,
    generate_sound_speed_models,
    generate_underwater_propagation_loss,
    generate_underwater_sound_speed,
    generate_weston_regimes,
)
from .vibration import (
    generate_assessment_weighting,
    generate_bearing_fault_envelope,
    generate_building_frequency_prediction,
    generate_building_transfer_spectra,
    generate_daily_vibration_exposure,
    generate_driving_point_stiffness,
    generate_envelope_chain_steps,
    generate_experimental_sea_clf,
    generate_gear_unit_rating_curves,
    generate_ground_propagation_decay,
    generate_ground_wave_speeds,
    generate_hav_vwf_lifetime,
    generate_impact_a3_first_order,
    generate_impact_double_hit,
    generate_impact_exponential_window,
    generate_impact_force_window,
    generate_industrial_machine_zones,
    generate_infinite_mobilities,
    generate_junction_kij_thickness,
    generate_junction_plate_geometry,
    generate_junction_transmission,
    generate_kb_time_response,
    generate_kb_weighting,
    generate_machine_alarm_trip,
    generate_machine_count_correction,
    generate_machine_fault_families,
    generate_machine_vector_change,
    generate_machine_vibration_trend,
    generate_machine_vibration_zones,
    generate_mechanical_mobility,
    generate_meter_phase_verification,
    generate_meter_running_rms_decay,
    generate_meter_signal_burst_response,
    generate_meter_tolerance_regions,
    generate_meter_uncertainty_allowance,
    generate_meter_weighting_verification,
    generate_mobility_random_error,
    generate_mobility_result_lines,
    generate_multiple_shock,
    generate_people_guide_values,
    generate_people_trains_per_hour,
    generate_railway_change_example,
    generate_railway_passage,
    generate_railway_prediction_chain,
    generate_railway_spectra,
    generate_rigid_mass_calibration,
    generate_seat_vibration_test,
    generate_shock_dose_measures,
    generate_solid_wave_speeds,
    generate_spinal_response_peaks,
    generate_structural_damage_guidelines,
    generate_transfer_stiffness,
    generate_vibration_weighting,
    generate_vibration_weighting_family,
    generate_weighted_acceleration,
)

_FIGURE_FUNCS: tuple[Callable[[str], None], ...] = (
    generate_filter_type_comparison,
    generate_fractional_octave_band_ruler,
    generate_filter_responses,
    generate_signal_responses,
    generate_multichannel_response,
    generate_decomposition_plot,
    generate_weighting_responses,
    generate_special_weighting_responses,
    generate_g_weighting_response,
    generate_equal_loudness_contours,
    generate_time_weighting_plot,
    generate_crossover_plot,
    generate_parametric_eq_family,
    # Feature documentation plots (levels, spectrogram, zero-phase, weighting accuracy)
    generate_spectrogram_example,
    generate_ln_levels_example,
    generate_zero_phase_comparison,
    generate_weighting_accuracy_hf,
    # Docs-enrichment plots (group delay, IEC toneburst, block continuity, class mask)
    generate_group_delay_comparison,
    generate_tone_burst_iec,
    generate_block_processing_continuity,
    generate_class_mask_overlay,
    generate_filter_class0_mask,
    # IEC 61260-2:2016 and IEC 61260-3:2016: the summation of outputs, the
    # swept test of time-invariant operation and a periodic-test verdict.
    generate_filter_summation,
    generate_filter_time_invariance,
    generate_filter_periodic_verdict,
    generate_weighting_class_mask,
    generate_calibration_stability,
    generate_calibration_narrowband_bias,
    generate_dbfs_versus_spl,
    # IEC 60942:2017 and the conformance rule of the IEC TC 29 instrument
    # standards.
    generate_calibrator_verification,
    generate_conformance_rule_examples,
    # IEC 61672-3:2013: the verdict on a sound level meter's periodic tests.
    generate_slm_periodic_verdict,
    generate_slm_periodic_toneburst,
    generate_slm_periodic_linearity,
    # The audio-files guide: the calibrated waveform a measurement WAV comes
    # back as, next to the bext provenance card that arrived with it.
    generate_signal_provenance,
    generate_sel_concept,
    generate_ballistics_vs_duration,
    # Filter banks: the z-plane behind the multirate design, and the cascade
    # the parametric-EQ snippet builds.
    generate_pole_migration,
    generate_octave_band_levels,
    generate_parametric_eq_cascade,
    generate_architecture_tradeoff,
    generate_class_mask_architectures,
    generate_leakage_floor,
    generate_streaming_level_seams,
    generate_survey_channel_average,
    generate_c_minus_a_spectrum,
    # Integrated and statistical levels: the distribution the percentiles are
    # defined on, the energy-mean rule, the inter-sample peak and the dose.
    generate_level_distribution,
    generate_energy_vs_arithmetic_mean,
    generate_peak_oversampling,
    generate_dose_exchange,
    # The sound level meter walkthrough: the readouts it computes, drawn.
    generate_slm_level_track,
    generate_slm_third_octave,
    generate_lden_profile,
    generate_rd1367_activity_assessment,
    generate_dbhr_global_index,
    generate_tonality_spectrum,
    generate_tone_to_noise_partition,
    generate_tone_band_window_edge,
    generate_prominence_ratio_partition,
    # Psychoacoustics / intensity plots (loudness, STI, p-p intensity)
    generate_loudness_pattern,
    generate_zwicker_time_varying,
    generate_tone_audibility_uncertainty,
    generate_two_tone_separation,
    generate_tnr_pr_comparison,
    generate_sharpness_pair_and_targets,
    generate_sottek_specific_roughness,
    generate_sottek_specific_fluctuation,
    generate_sti_curve,
    generate_intensity_demo,
    # Room / building acoustics plots (ISO 18233 excitations + IR, Schroeder
    # decay, ISO 717-1/-2 ratings)
    generate_excitation_signals,
    generate_impulse_response,
    generate_schroeder_decay,
    generate_workroom_spatial_decay,
    # What the ISO 18233 acquisition buys and what it costs: the effective
    # SNR of a deconvolved sweep, the harmonic packets at negative arrival
    # times, the bias of a microphone inside d_min, the modal count an octave
    # band averages over, and the sweep's tolerance of time variance.
    generate_deconvolution_snr_gain,
    generate_sweep_distortion_separation,
    generate_source_distance_bias,
    generate_modal_count_per_band,
    generate_excitation_robustness,
    generate_insulation_rating,
    generate_impact_rating,
    # Building-acoustics prediction / uncertainty (EN 12354-1, ISO 12999-1)
    generate_prediction_flanking_demo,
    generate_facade_prediction,
    generate_intensity_insulation,
    generate_low_frequency_intensity,
    generate_survey_insulation,
    generate_floor_covering_improvement,
    generate_lab_lining_improvement,
    generate_lab_floor_covering_improvement,
    generate_rainfall_sound,
    generate_rainfall_octave_bands,
    generate_joint_insulation,
    generate_heavy_impact_sources,
    generate_ceiling_plenum_flanking,
    generate_insulation_adaptation_terms,
    generate_background_correction_regimes,
    generate_fast_reverberation_correction,
    generate_lab_versus_field_insulation,
    generate_composite_facade_weak_element,
    generate_intensity_field_indicator,
    generate_masonry_wall_ties,
    generate_floating_floor_prediction,
    generate_soft_covering_prediction,
    generate_flanking_transmission,
    generate_strong_coupling_check,
    generate_background_corrected_level,
    generate_reverberation_models,
    # Rooms/prediction: model behaviour against the mean absorption,
    # the EN 12354-6 air and object terms, the image-source order
    # horizon, anisotropy and bands, room proportion, the steady-state
    # directivity pair, the decay signatures and the decay-range bias.
    generate_reverberation_model_absorption,
    generate_enclosed_space_air_term,
    generate_enclosed_space_objects,
    generate_image_source_order_convergence,
    generate_image_source_anisotropy,
    generate_image_source_bands,
    generate_room_proportion_modes,
    generate_steady_state_directivity,
    generate_decay_signatures,
    generate_decay_range_bias,
    generate_decay_filter_limits,
    generate_window_before_filtering,
    generate_dynamic_stiffness,
    generate_floating_floor_transmissibility,
    generate_enclosed_gas_stiffness,
    generate_mechanical_mobility,
    generate_junction_transmission,
    generate_bearing_fault_envelope,
    # Machine diagnostics (Norton & Karczub 8.4): the gear, motor and fan
    # families as patterns, and the three steps of the envelope route.
    generate_machine_fault_families,
    generate_envelope_chain_steps,
    # Machine vibration evaluation (ISO 20816-1): the zone criterion as a
    # curve, and the vector change a broad-band magnitude cannot express.
    generate_machine_vibration_zones,
    generate_machine_vector_change,
    # Industrial machines (ISO 10816-3): the printed boundaries in both
    # quantities, and the operational limits set from them.
    generate_industrial_machine_zones,
    generate_machine_alarm_trip,
    generate_machine_vibration_trend,
    # Gear units (ISO 20816-9): the two rating curves of Annex A.
    generate_gear_unit_rating_curves,
    # Effects on structures (DIN 4150-3): the guideline values a building,
    # a topmost floor plane and a buried pipe are judged by.
    generate_structural_damage_guidelines,
    # Building response (ISO 4866 Annex D): the four empirical predictors of
    # the frequency those guideline values are read at.
    generate_building_frequency_prediction,
    generate_experimental_sea_clf,
    generate_plateau_transmission_loss,
    generate_orthotropic_transmission_loss,
    generate_transfer_stiffness,
    generate_driving_point_stiffness,
    generate_rigid_mass_calibration,
    # Mobility by impact excitation (ISO 7626-5): the force window, the
    # exponential window with the Annex A correction, a double hit, and how
    # far Formula (A.3) is from the pole shift it approximates.
    generate_impact_force_window,
    generate_impact_exponential_window,
    generate_impact_double_hit,
    generate_impact_a3_first_order,
    generate_vibration_sound_power,
    generate_workstation_emission,
    generate_structure_borne_power,
    generate_installed_structure_borne,
    generate_structure_borne_conversion,
    generate_coupling_term_regimes,
    generate_tapping_force_spectrum,
    generate_detailed_impact_paths,
    generate_radiation_efficiency_panels,
    generate_tone_audibility,
    generate_absorption_uncertainty,
    generate_insulation_uncertainty_demo,
    # Outdoor propagation & occupational exposure (ISO 9613-1/2, ISO 9612)
    generate_air_absorption_alpha,
    generate_atmospheric_attenuation,
    generate_outdoor_attenuation_breakdown,
    generate_cnossos_road_emission,
    generate_cnossos_road_speed_law,
    generate_cnossos_road_corrections,
    generate_cnossos_road_gradient,
    generate_cnossos_road_surfaces,
    # Road surfaces: the ISO 11819-1 statistical pass-by.
    generate_statistical_pass_by,
    generate_pass_by_regression,
    generate_ground_effect_spherical,
    generate_ground_reflection_coefficient,
    generate_barrier_thickness_gain,
    generate_iso9613_screening_anatomy,
    generate_outdoor_level_cascade,
    # The quality-assurance cases ISO/TR 17534-3 prints for ISO 9613-2.
    generate_iso17534_qa_cases,
    # ISO 17534-1, each drawn by its result's own .plot(): the TRC form of
    # ISO/TR 17534-3 test case T03 as this library computes it, the quantiles
    # of the C.4 example and a round robin of four programs.
    generate_software_quality_trc,
    generate_software_quality_quantiles,
    generate_software_quality_round_robin,
    # What a road device is declared by, over the EN 1793-3 spectrum.
    generate_road_device_ratings,
    # EN 1793-5: the sound reflection of a barrier measured where it stands.
    generate_barrier_reflection_index,
    generate_barrier_reflection_uncertainty,
    generate_barrier_direct_sound_subtraction,
    generate_barrier_reflection_limit,
    generate_atmospheric_refraction,
    generate_shadow_zone_map,
    generate_refraction_homogeneous_check,
    generate_wind_turbine_apparent_power,
    generate_wind_turbine_audibility_criterion,
    # IEC TS 61400-11-2: the same turbines heard at a dwelling, with the
    # amplitude modulation of clause 13.
    generate_wind_turbine_receptor_bins,
    generate_wind_turbine_receptor_shear,
    generate_wind_turbine_receptor_low_frequency,
    generate_wind_turbine_modulation_block,
    generate_wind_turbine_modulation_period,
    generate_wind_turbine_receptor_rating,
    generate_wind_turbine_tone_search,
    generate_rd1367_tonal_correction,
    generate_rd1367_kf_ki,
    generate_rd1367_vs_iso_tonal,
    # CNOSSOS-EU railway source emission (Directive 2002/49/EC Annex II, 2.3).
    generate_cnossos_rail_emission,
    generate_cnossos_rail_roughness_shift,
    generate_cnossos_rail_components,
    generate_cnossos_rail_directivity,
    # ISO 3095 rolling stock noise on a track judged by EN 15610 and EN 15461.
    generate_rolling_stock_pass_by,
    generate_rolling_stock_track_roughness,
    generate_rolling_stock_roughness_methods,
    generate_rolling_stock_track_decay,
    generate_rolling_stock_test_positions,
    generate_rolling_stock_track_decay_grid,
    generate_rolling_stock_small_deviation,
    generate_rolling_stock_uncertainty,
    generate_exposure_uncertainty,
    generate_exposure_budget,
    # Materials: absorption rating, airflow resistance, impedance tube
    # (ISO 11654, ISO 9053-1/-2, ISO 10534-1/-2, ASTM E2611)
    generate_absorption_rating,
    generate_airflow_resistance,
    generate_impedance_tube,
    # A data sheet's and a test report's rows rated again from their bands
    # (ISO 11654, ISO 717-1, ISO 717-2), for the guide on reading them.
    generate_datasheet_absorption_rating,
    generate_datasheet_sound_reduction_rating,
    generate_datasheet_impact_improvement_rating,
    # Porous materials & multilayer absorbers (Mechel / Bies / Cox & D'Antonio)
    generate_porous_absorber_designs,
    generate_limp_frame_effective_density,
    generate_biot_frame_resonance,
    generate_absorber_stack_geometry,
    # Slow-sound slit + Helmholtz-resonator perfect absorbers (Jimenez et al.)
    generate_metadiffuser_geometry,
    generate_metadiffuser_polar,
    generate_metadiffuser_absorption,
    generate_metadiffuser_phase_match,
    generate_metadiffuser_spectrum,
    generate_metadiffuser_ntff_polar,
    generate_slow_sound_absorber,
    generate_slow_sound_dispersion,
    generate_critical_coupling_impedance,
    generate_graded_slit_absorber,
    generate_slit_absorber_geometry,
    generate_helmholtz_resonator_geometry,
    # Scattering/diffusion, in-situ road absorption, precision sound power
    # (ISO 17497-1/-2, ISO 13472-1, ISO 3745 / ISO 9614-3)
    generate_scattering_coefficient,
    generate_base_plate_scattering,
    generate_published_scattering_agreement,
    generate_published_diffusion_arrays,
    generate_diffusion_measurement_chain,
    generate_diffusion_polar,
    generate_diffuser_prediction,
    generate_diffuser_modulation,
    generate_qrd_working_band,
    generate_qrd_geometry,
    generate_impedance_tube_geometry,
    generate_tube_working_ranges,
    generate_standing_wave_envelope,
    generate_transmission_tube_geometry,
    generate_insitu_absorption,
    generate_adrienne_window,
    generate_insitu_method_windows,
    generate_precision_anechoic_power,
    generate_intensity_scan_power,
    # Sound power result spectra for the three most-used routes
    # (ISO 3744 enveloping surface, ISO 3741 reverberation room,
    # ISO 9614-2 intensity scanning)
    generate_sound_power_pressure_result,
    generate_sound_energy_burst,
    generate_sound_power_reverberation_result,
    generate_sound_power_intensity_result,
    # ISO 9614-1 discrete points: the criterion-2 position budget per band and
    # the Formula (B.3) interval the same F4 opens.
    # ISO 5136 in-duct method: the sampling-tube correction C3,4 against
    # frequency and flow velocity, and the LW spectrum of a ducted fan.
    generate_in_duct_flow_correction,
    generate_sound_power_in_duct_result,
    generate_discrete_point_qualification,
    # ISO 3747 in situ comparison: the per-position levels of both sources
    # after K1, and the LW they yield with the RSS calibration beside it.
    generate_in_situ_sound_power,
    # ISO 3743-1 and -2 small test rooms: the hard-walled comparison, the
    # special room's reverberation time within its curves, and the survey
    # of 9.4 with the direct and comparison methods, and the suitability
    # evaluation of 6.7 against an ISO 6926 calibration read at the test.
    generate_hard_walled_sound_power,
    generate_special_room_reverberation,
    generate_special_room_sound_power,
    generate_special_room_suitability,
    # ISO 8297 multisource plants: the contour round an example plant, its
    # sound power against the power its sources radiate, Table 3 against the
    # ISO 3891 coefficient, the proximity term and Table 1, the verdict, and
    # two plants of one industrial area against their sum.
    generate_plant_measurement_contour,
    generate_plant_sound_power,
    generate_plant_air_absorption,
    generate_plant_proximity_uncertainty,
    generate_plant_measurement_check,
    generate_plant_partial_contributions,
    # ISO 9295 16 kHz octave: Annex A against the 624 printed cells of
    # Tables 1 and 2, and a direct and a tonal determination.
    generate_high_frequency_air_absorption,
    generate_high_frequency_sound_power,
    # ISO 26101 and ISO 3745 Annex A as amended in 2017: the deviations along
    # six traverses of a hemi-anechoic room and the verdict with the test
    # source directionality; ISO 6926: a reference source calibration.
    generate_free_field_deviations,
    generate_free_field_check,
    generate_reference_source_calibration,
    # IEC 61063 steam turbine sets: the stepped surface and Figure 2, Table 2
    # against ISO 3746 K1A, Figure A.3 and the determination with its report.
    generate_turbine_positions,
    generate_turbine_background_correction,
    generate_turbine_room_correction,
    generate_turbine_sound_power,
    # Human vibration (ISO 8041-1, ISO 2631-1/-2/-4, ISO 5349-1/-2,
    # Directive 2002/44/EC): frequency weighting, weighted a_w, daily A(8)
    generate_vibration_weighting,
    generate_vibration_weighting_family,
    # Vibration immission (DIN 45669-1): the KB weighting of a building
    # vibration meter, what it reduces a record to, and the Annex E
    # weightings against the DIN 4150-3 curve they invert.
    generate_kb_weighting,
    generate_kb_time_response,
    generate_assessment_weighting,
    # Railway vibration (DIN 45672): one passage and its three stretches,
    # the spectra of Figure 6 with Table 1 behind them, and the two printed
    # forms of the compression-wave speed against the continuum.
    generate_railway_passage,
    generate_railway_spectra,
    generate_ground_wave_speeds,
    # Solids: one steel as a beam, a plate and an unbounded solid, with what
    # holds the cross-section in each and the three speeds the library gives.
    generate_solid_wave_speeds,
    # People in buildings (DIN 4150-2): the guide values of Table 1 and
    # Figure D.1, trains an hour against the assessment value.
    generate_people_guide_values,
    generate_people_trains_per_hour,
    generate_railway_prediction_chain,
    generate_building_transfer_spectra,
    generate_railway_change_example,
    generate_ground_propagation_decay,
    generate_machine_count_correction,
    generate_meter_tolerance_regions,
    generate_meter_signal_burst_response,
    generate_meter_running_rms_decay,
    generate_meter_uncertainty_allowance,
    generate_meter_weighting_verification,
    generate_meter_phase_verification,
    generate_weighted_acceleration,
    generate_shock_dose_measures,
    generate_daily_vibration_exposure,
    generate_hav_vwf_lifetime,
    # Speech intelligibility (ANSI S3.5-1997): band audibility and the SII.
    generate_speech_intelligibility,
    generate_sii_vocal_efforts,
    generate_standard_speech_spectrum,
    generate_sii_band_procedures,
    generate_sii_masking_chain,
    generate_sii_octave_masking_blindness,
    generate_impulse_prominence,
    # Room-noise criteria (ANSI S12.2-2019): NC tangency and RC Mark II,
    # and the pair of rooms the NC number cannot tell apart.
    generate_room_noise_criteria,
    generate_nc_blind_spot,
    # Hearing threshold (ISO 7029 age-related, ISO 389-7 reference).
    generate_hearing_threshold,
    generate_age_threshold_sex_and_spread,
    # What 0 dB HL is on an earphone (ISO 389-1).
    generate_audiometric_zero_earphones,
    # Noise-induced hearing loss (ISO 1999 NIPTS and HTLAN).
    generate_noise_induced_hearing_loss,
    generate_nipts_level_growth,
    generate_htlan_compression,
    generate_hearing_protector_methods,
    generate_hearing_protector_reat,
    generate_hearing_protector_anr,
    # ISO 4869-3: the earmuff on its test fixture. ISO 8253-1 and -2: the
    # audiometric test room, the threshold rules and the sound field.
    generate_hearing_protector_insertion_loss,
    generate_audiometry_test_room,
    generate_audiometry_threshold_rules,
    generate_audiometry_sound_field,
    # Multiple-shock whole-body vibration (ISO 2631-5 Clause 5 + Annex C).
    generate_tonal_audibility,
    generate_multiple_shock,
    generate_seat_vibration_test,
    generate_spinal_response_peaks,
    # Sound absorption in enclosed spaces (EN 12354-6 Clause 4).
    generate_enclosed_space_absorption,
    # Measurement uncertainty (GUM Guide 98-3 + Supplement 1 Monte Carlo).
    generate_uncertainty,
    generate_uncertainty_gum_vs_mc,
    generate_uncertainty_correlation,
    # IEC 61183: the random-incidence and diffuse-field sensitivity of a
    # sound level meter, drawn by the results' own .plot().
    generate_random_incidence_directivity,
    generate_random_incidence_correction,
    generate_diffuse_field_sensitivity,
    # IEC 62585: the corrections that bring a meter on a calibrator, a
    # coupler or an actuator to its free-field response.
    generate_free_field_adjustment,
    generate_free_field_correction,
    generate_free_field_uncertainty,
    generate_free_field_verification,
    # IEC 61094-5 and IEC 61094-8: a working standard microphone calibrated
    # by comparison with a reference, in a pressure and in a free field.
    generate_comparison_calibration,
    generate_comparison_budget,
    generate_comparison_jig_correction,
    generate_free_field_region,
    # The phase, the impedance ratio, the time window and the pulse of the
    # direct impulse method.
    generate_comparison_phase,
    generate_comparison_impedance,
    # IEC 61094-5 6.5 and 6.7, and the air between two microphones of
    # Table D.1: the model of [1], the circuit of [2], and the validation of
    # a jig or a coupler.
    generate_comparison_diameter_correction,
    generate_comparison_air_gap,
    generate_comparison_jig_validation,
    generate_stepped_sine_impulse_response,
    generate_time_selective_response,
    generate_rectangular_pulse,
    # IEC 61094-2 and IEC 61094-3: laboratory standard microphones calibrated
    # by reciprocity, in a coupler and in a free field.
    generate_reciprocity_pressure,
    generate_reciprocity_coupler_physics,
    generate_reciprocity_free_field,
    generate_reciprocity_budgets,
    generate_reciprocity_acoustic_centre,
    generate_stationarity_glide_blind_spot,
    generate_rice_nongaussian_screen,
    # Psychoacoustics / open-plan plots (sharpness weighting, spatial decay)
    generate_sharpness_weighting,
    generate_open_plan_decay,
    # The same four quantities read against the two ends of ISO 3382-3
    # Annex A, and the Long Eq. (17.53)-(17.54) absorption-per-table window.
    generate_open_plan_quality,
    generate_absorption_per_table,
    # Rectangular room modes (Long Ch. 8), restaurant crowd self-noise
    # (Long Ch. 17) and the ERB_N / Cam auditory-filter scale.
    generate_rectangular_room_modes,
    generate_restaurant_crowd_noise,
    generate_erb_bandwidth,
    # Advanced psychoacoustics: ECMA-418-2 Sottek model and Moore-Glasberg
    # ISO 532-2/-3 loudness (models, specific loudness, sound quality
    # metrics, time-varying loudness).
    generate_loudness_models_comparison,
    generate_sottek_specific_loudness,
    generate_tonality_roughness_demo,
    # ECMA-418-2 fluctuation strength (Clause 9) vs roughness (Clause 7):
    # the complementary slow/fast modulation band-passes.
    generate_hms_modulation_bandpass,
    generate_moore_glasberg_time_loudness,
    # Fluctuation strength (Fastl & Zwicker Eq. 10.2 + Osses 2016 signal model)
    # and psychoacoustic annoyance (Fastl & Zwicker Eqs 16.2-16.4).
    generate_fluctuation_strength,
    generate_psychoacoustic_annoyance,
    generate_annoyance_weightings,
    # Electroacoustics: distortion metrics (IEC 60268-3) and
    # frequency-response / coherence estimators (Bendat & Piersol).
    generate_distortion,
    generate_frequency_response,
    # The ITU-R BS.468-4 network behind the weighted THD, the AES17 CCIR-RMS
    # noise figures and the dB(468) microphone self-noise, and the products
    # each of the three scalar intermodulation tests counts.
    generate_weighting_bs468,
    generate_intermodulation_tests,
    # Swept-sine harmonic separation: THD(f) by order from one synchronized
    # sweep (Farina 2000 / Novak et al. 2015), the separated harmonic
    # responses themselves, and the synchronized/Farina band and phase.
    generate_swept_sine_thd,
    generate_swept_sine_harmonic_responses,
    generate_swept_sine_methods,
    # Long's gain-before-feedback structure, one open microphone and four.
    generate_feedback_stability,
    # The first-order microphone family and the two self-noise weightings.
    generate_microphone_patterns,
    generate_microphone_noise_weightings,
    # Far-field directivity (beam) pattern of a baffled circular piston.
    generate_piston_directivity,
    # Single-concept rated-characteristic .plot() figures, sharing their panel
    # drawing with the .report() fiches (IEC 60268-5 loudspeaker, IEC 60268-4
    # microphone).
    generate_loudspeaker_response,
    generate_loudspeaker_impedance,
    generate_loudspeaker_thd,
    generate_loudspeaker_directivity,
    generate_microphone_response,
    generate_microphone_directivity,
    generate_microphone_noise,
    generate_microphone_distortion,
    # IEC 60118-4 and IEC 62489-1: an induction loop's field, the meter on the
    # combi signal, the verdicts on a loop and a counter, the overload test,
    # the amplifier and the neck loop.
    generate_induction_loop_field,
    generate_induction_loop_combi,
    generate_induction_loop_verification,
    generate_induction_loop_counter,
    generate_induction_loop_overload,
    generate_induction_loop_amplifier,
    generate_induction_loop_neck_loop,
    # IEC 60268-1 and IEC 60268-7: the programme signal and headphones.
    generate_headphones_programme_signal,
    generate_headphones_impedance,
    generate_headphones_characteristic_voltage,
    generate_headphones_coupler_response,
    generate_headphones_test_persons,
    generate_headphones_protection_microphone,
    # Calibrated spectral analysis: PSD with chi-square confidence interval
    # and 1/3-octave smoothing on exact-slope pink noise (Bendat & Piersol).
    generate_psd_confidence_smoothing,
    generate_psd_segment_tradeoff,
    generate_noise_colors,
    # Thomson multitaper density of a short record with its chi-square
    # band against the single-taper estimate (Percival & Walden 1993).
    generate_multitaper_psd_confidence,
    # Time-frequency analysis: calibrated STFT spectrogram in dB SPL and
    # the zoom FFT resolving sub-bin tone pairs (Bendat & Piersol).
    generate_calibrated_spectrogram,
    generate_zoom_fft_resolution,
    # Signal toolbox: IEC 60268-1 tone bursts (single and repetitive train)
    # and the window figures of merit (Harris 1978).
    generate_tone_burst_train,
    generate_window_functions_tradeoff,
    # Broadcast: programme loudness and true peak (ITU-R BS.1770-5 /
    # EBU R 128 with Tech 3341/3342).
    generate_program_loudness,
    generate_k_weighting_response,
    # Broadcast: the ITU-R BS.468-4 psophometric quasi-peak meter reading
    # the clause 2.2 burst train.
    generate_quasi_peak_meter,
    # Correlation / time-delay estimation: GCC-PHAT vs the direct
    # correlator on a colored signal pair (Knapp & Carter 1976).
    generate_gcc_phat_delay,
    # Cepstral analysis: echo detection on the power cepstrum (Havelock
    # Chs. 27/87) and the envelope spectrum of an AM tone (B&P 13.3).
    generate_cepstrum_echo,
    generate_envelope_spectrum,
    # Time synchronous averaging of a periodic waveform in noise (McFadden 1987).
    generate_synchronous_average,
    # Multiple-input/output coherence (Bendat & Piersol Ch. 7).
    generate_miso_coherence,
    # Data qualification: reverse arrangement trend and stationarity tests
    # level-crossing / peak statistics (Bendat & Piersol 10.3 / 5.5).
    generate_trend_test,
    generate_stationarity_test,
    generate_rice_level_crossings,
    generate_rice_nongaussian_screen,
    generate_rice_peak_distribution,
    # Regularized inversion (Kirkeby) and the Mueller-Massarani shaped sweep.
    generate_regularized_inversion,
    generate_shaped_sweep,
    # Objective intelligibility: STOI vs ESTOI over SNR for stationary and
    # modulated maskers (Taal et al. 2011 / Jensen & Taal 2016).
    generate_stoi_intelligibility,
    # Room acoustics: the synthetic image-source room impulse response as a
    # reflectogram of mirror-image reflections by order (Kuttruff 4.1).
    generate_image_source_reflectogram,
    generate_image_source_plan,
    generate_open_plan_line_geometry,
    generate_sound_reinforcement_geometry,
    # Underwater acoustics: ship radiated noise / monopole source
    # level (ISO 17208) and pile-driving sound exposure (ISO 18406).
    generate_ship_source_level,
    generate_pile_driving,
    # Aircraft noise: ICAO Annex 16 Effective Perceived Noise Level.
    generate_epnl,
    # Wind-turbine noise: IEC 61400-11 tonal audibility.
    generate_wind_turbine_tonality,
    # Underwater propagation: propagation loss, sound-speed profile and the
    # sonar equation.
    generate_underwater_propagation_loss,
    generate_weston_regimes,
    generate_underwater_sound_speed,
    generate_sonar_equation,
    # Underwater fauna: regulatory auditory weighting (NMFS 2024).
    generate_marine_mammal_weighting,
    # Underwater propagation: seabed reflection, ambient noise (Wenz) and
    # ship-traffic source level (JOMOPANS-ECHO).
    generate_seabed_reflection,
    generate_seabed_reflection_coefficient,
    generate_ocean_ambient_noise,
    generate_ship_traffic_noise,
    # Underwater propagation: numerical solvers (modes/rays/PE).
    generate_numerical_propagation,
    generate_normal_modes,
    generate_ray_turning_point,
    generate_eigenray_arrivals,
    generate_gaussian_beam_caustic,
    generate_pe_paraxial_error,
    # Underwater propagation: the model choices and the budget they feed.
    generate_seawater_absorption,
    generate_sound_speed_models,
    generate_detection_range,
    generate_sonar_budget,
    generate_sonar_detection_terms,
    # Underwater fauna: audiograms, exposure functions and the assessment.
    generate_marine_mammal_audiograms,
    generate_marine_mammal_exposure_functions,
    generate_marine_mammal_assessment,
    generate_piling_campaign_accumulation,
    # Aircraft atmospheric absorption: SAE ARP 5534 band method.
    generate_aircraft_atmospheric_absorption,
    # Airport noise: ECAC Doc 29 noise-power-distance curves, the per-segment
    # corrections and the single event they assemble into.
    generate_airport_noise,
    generate_airport_contour,
    generate_airport_sor,
    generate_airport_segment_breakdown,
    generate_airport_segment_corrections,
    # The EASA ANP fleet database that feeds that chain for a real aircraft.
    generate_anp_npd,
    generate_anp_profile,
    generate_anp_procedural_profile,
    generate_anp_contour,
    # ECAC Doc 29 Appendix D: the NPD curves for the air at the airport.
    generate_npd_atmosphere_spectral_classes,
    generate_npd_atmosphere_attenuation,
    generate_npd_atmosphere_increment,
    generate_npd_atmosphere_revised,
    # Rotorcraft: the ECAC Doc 32 hemisphere source and its propagation.
    generate_rotorcraft_hemisphere,
    generate_rotorcraft_hover_ring,
    generate_rotorcraft_ground_effect,
    generate_rotorcraft_flyover_event,
    generate_rotorcraft_contour,
    generate_rotorcraft_flight_conditions,
    generate_rotorcraft_kinematics,
    generate_rotorcraft_mean_ground_plane,
    generate_rotorcraft_insertion_loss,
    generate_rotorcraft_terrain_screening,
    # 2D FDTD wave simulation (public API concept figure), the one-way
    # plane-wave launcher measured on its own scene, and the meshed
    # metadiffuser panel the transfer matrix homogenises.
    generate_fdtd_simulation,
    generate_fdtd_plane_wave_launch,
    generate_metadiffuser_meshed_panel,
    # Elastic P-SV FDTD: half-space snapshot with P/S/Rayleigh fronts,
    # and the water-column probe history the result plots by default.
    generate_elastic_halfspace_waves,
    generate_elastic_probe_traces,
    # Elastic FDTD fluid-solid coupling: the Scholte interface wave.
    generate_scholte_interface_wave,
    # Theoretical panel sound insulation (single/double wall, radiation, slit).
    generate_panel_insulation_concept,
    generate_silencer_expansion_chamber,
    generate_expansion_chamber_geometry,
    # Rooms & materials result plots: ISO 354 measurement, ISO 10534-2 tube
    # result, ASTM E2611 transfer matrix, porous models, MPP peak, Paris
    # integral, Bies steady-state field, ISO 3382 per-band parameters and the
    # rigid-box FDTD mode oracle.
    generate_sound_absorption_measurement,
    generate_sound_absorption_inversion,
    generate_impedance_tube_result,
    generate_transfer_matrix_tl,
    generate_porous_medium_model,
    generate_porous_model_comparison,
    generate_mpp_absorption_peak,
    generate_sheet_transfer_impedance,
    generate_diffuse_field_absorption,
    generate_oblique_absorption,
    generate_biot_waves,
    generate_effective_kappa,
    generate_flow_resistivity_window,
    generate_steady_state_field,
    generate_room_parameters_bands,
    # ISO 3382-1 on a measured chapel, against its authors' published row.
    generate_room_parameters_chapel,
    # ISO 3382-1 A.2.1: the three printed routes to the free-field reference
    # of the sound strength, and what G does with distance in a hall. A.2.4,
    # A.2.5 and Annex B: the two angular weightings of the lateral energy
    # fraction and the window the interaural coefficient is read off.
    generate_sound_strength_routes,
    generate_lateral_energy_measures,
    # Annex C and Clause 7: the three windows the stage supports divide, and
    # what the randomness of an interrupted-noise excitation costs a T30.
    generate_stage_support_windows,
    # Table 1 and Table A.1: qualifying a source against the printed
    # directivity limits, and which bands each single number averages.
    generate_directivity_and_tables,
    generate_fdtd_room_modes,
    # Building & structure-borne result figures (guide figure coverage):
    # ISO 717 enlarged range, ISO 16283 field chains, ISO 10052 survey impact,
    # ISO 10140 laboratory quantities, ISO 15186-1 small elements, ISO 10848
    # flanking descriptors, EN 12354-2/-4 predictions, the rated Sharp panel,
    # the wave-approach junction Kij and the ISO 7626 mobility lines.
    generate_extended_insulation_rating,
    generate_field_airborne_insulation,
    generate_low_frequency_procedure,
    generate_facade_field_insulation,
    generate_survey_impact_insulation,
    generate_service_equipment_level,
    generate_service_equipment_position_spread,
    generate_service_equipment_positions,
    generate_service_equipment_calibration,
    generate_service_equipment_background_duration,
    generate_service_equipment_varying_background,
    generate_service_equipment_disturbance,
    generate_service_equipment_instrument_agreement,
    generate_lab_insulation_result,
    generate_intensity_element_insulation,
    generate_flanking_level_difference,
    generate_impact_prediction_terms,
    generate_detailed_prediction_paths,
    generate_radiated_power_outdoor,
    generate_single_panel_rating,
    generate_junction_kij_thickness,
    generate_mobility_result_lines,
    # ISO 7626: the reference mobilities of infinite structures and the
    # Annex A averaging cost of the random-error criterion.
    generate_infinite_mobilities,
    generate_mobility_random_error,
    # Perception, hearing and speech: single-concept result figures drawn by
    # the results' own .plot() (ECMA-418-1 tone prominence, ISO/PAS 20065 tone
    # levels, ISO/PAS 1996-3 onsets, ISO 532-2 and ECMA-418-2 patterns, the
    # Osses fluctuation strength, ANSI S3.5 audibility with hearing loss,
    # ISO 7029 / ISO 1999 thresholds, STOI band scores and the STI MTI bars).
    generate_tone_prominence_assessment,
    generate_tone_audibility_levels,
    generate_impulsive_sound_onsets,
    # ISO 13474: the statistical distribution of a blast's sound exposure
    # level, the TOW launcher of Annex A drawn by the result's own .plot().
    generate_sel_distribution_density,
    generate_sel_distribution_exceedance,
    # ISO/TS 12913-3: how people hear a place. Eleven London sites of the
    # International Soundscape Database on Figure A.1, and the level and
    # loudness rows of Table D.1 at both ears of a synthetic street recording.
    generate_soundscape_pleasantness_eventfulness,
    generate_soundscape_binaural_indicators,
    generate_moore_glasberg_specific_loudness,
    generate_moore_glasberg_two_ears,
    generate_sottek_specific_tonality,
    generate_fluctuation_strength_specific,
    generate_sii_hearing_loss,
    generate_age_threshold_fractiles,
    generate_nipts_audiogram,
    generate_stoi_band_scores,
    generate_stoi_segment_scores,
    generate_sti_band_mti,
    generate_sti_mtf_curves,
    generate_sti_level_dependence,
    generate_sti_occupancy_adjustment,
    # Atmospheric refraction (profiles, ray fan, GFPE range cut) and
    # wave-theoretic barrier insertion loss.
    generate_atmospheric_sound_speed_profiles,
    generate_atmospheric_ray_fan,
    generate_atmospheric_pe_range,
    generate_barrier_insertion_loss_methods,
    generate_barrier_geometry,
    generate_facade_elevation_geometry,
    generate_double_wall_geometry,
    generate_junction_plate_geometry,
    generate_insitu_setup_geometry,
    generate_dynamic_stiffness_rig_geometry,
    generate_diffusion_goniometer_geometry,
    generate_radiation_plate_geometry,
    generate_pp_probe_geometry,
    # Emission & electroacoustics: modulation sidebands, piston radiation
    # impedance, ISO 9614-1 field indicators, side-branch silencers, HVAC end
    # reflection, machine enclosures, phase decomposition and R 128 loudness.
    generate_modulation_distortion,
    generate_piston_radiation_impedance,
    generate_piston_baffle_geometry,
    generate_microphone_positions_hemisphere,
    generate_aperture_slit_geometry,
    generate_fdtd_domain_geometry,
    generate_field_indicators,
    # The emission practice figures: the two ISO 3744 corrections and their
    # caps, the ISO 3745 arrays, the per-segment partial powers of an
    # ISO 9614-2 scan, the p-p spacer trade, the radiation factor behind
    # ISO/TS 7849, the accuracy grades against an ISO 4871 declaration, and
    # the two BS.1770 quantities that are geometry rather than algebra.
    generate_k1_k2_corrections,
    generate_precision_positions_arrays,
    generate_partial_power_map,
    generate_reverberation_correction_terms,
    generate_spacer_bandwidth,
    generate_radiation_efficiency,
    generate_sound_power_grades_declaration,
    generate_true_peak_intersample,
    generate_channel_weight_map,
    generate_intensity_class,
    generate_silencer_side_branch,
    generate_silencer_insertion_loss,
    generate_control_valve_noise,
    generate_valve_cavitation_noise,
    generate_silencer_measurement,
    generate_enclosure_cabin_insulation,
    generate_in_situ_noise_control,
    generate_silencer_selection,
    generate_silencer_extended_tube,
    generate_extended_tube_geometry,
    generate_silencer_chain_geometry,
    generate_helmholtz_branch_geometry,
    generate_quarter_wave_geometry,
    generate_plenum_geometry,
    generate_hvac_end_reflection,
    generate_hvac_elbow_flow_noise,
    generate_fan_sound_power,
    generate_duct_attenuation_elements,
    generate_duct_regenerated_noise,
    generate_duct_sheet_verification,
    generate_duct_path_cascade,
    # The German method beside it (VDI 2081): the fan its assembly type
    # describes, the worked sheet element by element, and the room step.
    generate_vdi2081_fan_assemblies,
    generate_vdi2081_chain_cascade,
    generate_vdi2081_section_change,
    generate_vdi2081_flow_noise,
    generate_vdi2081_room_step,
    generate_room_to_room_chain,
    generate_room_to_room_partitions,
    generate_duct_mode_cut_on,
    generate_enclosure_insertion_loss,
    generate_enclosure_required_tl,
    generate_phase_decomposition,
    generate_loudness_gating,
    generate_loudness_range,
    # Core-metrology figures (resampling, cepstral analysis, correlation,
    # cross-spectra, Golay recovery, synchronous averaging, runs test).
    generate_resampling_antialias,
    generate_cepstrum_variants,
    generate_lifter_split,
    generate_correlation_normalizations,
    generate_ir_alignment,
    generate_hilbert_envelope,
    generate_cross_spectral_density_delay,
    generate_coherent_output_snr,
    generate_golay_ir,
    generate_tsa_noise_reduction,
    generate_runs_test,
)


def generate_all(img_dir: str) -> None:
    """Generate every documentation figure for the currently active theme."""
    for func in _FIGURE_FUNCS:
        func(img_dir)


def generate_posters(output_dir: str) -> None:
    """Re-extract every animation poster from the already-rendered WebMs.

    Used by ``--posters`` (`make posters`) to refresh the stills without the
    slow re-encode of the clips themselves, and it stamps the clips it
    touched the way a render does: the poster extractor is inside the
    fingerprint, so a change to it marks every clip stale, and this is the
    target that brings them back without rendering a frame. It cannot tell a
    poster change from a frame change, so it is run after the former and is
    not a way to silence the check after the latter.
    """
    # `_extract_poster` trims the `.webm` off the text it is handed and returns
    # the poster path the same way, so the clips are named as text from here on.
    webms = sorted(str(webm) for webm in Path(output_dir).glob("anim_*.webm"))
    if not webms:
        msg = f"no anim_*.webm files found in {output_dir}; run `make animations` first"
        raise RuntimeError(msg)
    for webm in webms:
        poster = _extract_poster(webm, _poster_ss_for(webm))
        print(f"  {Path(webm).name} -> {Path(poster).name}")
    clips = sorted({_clip_of(Path(webm).stem) for webm in webms})
    _stamp_clips(clips, output_dir, keep_encoder=True)


def _clip_of(stem: str) -> str:
    """``anim_x`` for ``anim_x``, ``anim_x_dark``, ``anim_x_es`` or ``anim_x_es_dark``."""
    for suffix in ("_es_dark", "_dark", "_es"):
        if stem.endswith(suffix):
            return stem[: -len(suffix)]
    return stem


_ANIMATIONS: dict[str, Callable[[str], None]] = {
    "anim_time_weighting": animate_time_weighting_ballistics,
    "anim_onset_detection": animate_onset_detection,
    "anim_instantaneous_intensity": animate_instantaneous_intensity,
    "anim_schroeder": animate_schroeder,
    "anim_scattering_average": animate_scattering_average,
    "anim_fdtd_room_modes": animate_fdtd_room_modes,
    "anim_fdtd_barrier": animate_fdtd_barrier,
    "anim_fdtd_critical_angle": animate_fdtd_critical_angle,
    "anim_fdtd_ground_effect": animate_fdtd_ground_effect,
    "anim_fdtd_ducting": animate_fdtd_ducting,
    "anim_fdtd_diffusion": animate_fdtd_diffusion,
    "anim_fdtd_dispersion": animate_fdtd_dispersion,
    "anim_fdtd_duct_cut_on": animate_fdtd_duct_cut_on,
    "anim_fdtd_metadiffuser": animate_fdtd_metadiffuser,
    "anim_fdtd_pillar_hall": animate_fdtd_pillar_hall,
    "anim_fdtd_impedance_tube": animate_fdtd_impedance_tube,
    "anim_fdtd_transmission_tube": animate_fdtd_transmission_tube,
    "anim_standing_wave_tube": animate_standing_wave_tube,
    "anim_porous_air_gap": animate_porous_air_gap,
    "anim_flanking_paths": animate_flanking_paths,
    "anim_intensity_scan_power": animate_intensity_scan_power,
    "anim_sweep_deconvolution": animate_sweep_deconvolution,
    "anim_sweep_harmonics": animate_sweep_harmonics,
    "anim_specific_loudness": animate_specific_loudness,
    "anim_power_two_rooms": animate_power_two_rooms,
    "anim_comb_filtering": animate_comb_filtering,
    "anim_dynamic_stiffness_sweep": animate_dynamic_stiffness_sweep,
    "anim_fdtd_slit_absorber": animate_fdtd_slit_absorber,
    "anim_fdtd_expansion_chamber": animate_fdtd_expansion_chamber,
    "anim_fdtd_open_end": animate_fdtd_open_end,
    "anim_fdtd_side_branch": animate_fdtd_side_branch,
    "anim_fdtd_absorption_placement": animate_fdtd_absorption_placement,
    "anim_fdtd_aperture_slit": animate_fdtd_aperture_slit,
    "anim_fdtd_refraction": animate_fdtd_refraction,
    "anim_elastic_plate_junction": animate_elastic_plate_junction,
    "anim_elastic_coincidence": animate_elastic_coincidence,
    "anim_elastic_halfspace_waves": animate_elastic_halfspace_waves,
    "anim_elastic_mode_conversion": animate_elastic_mode_conversion,
    "anim_fdtd_lloyd_mirror": animate_fdtd_lloyd_mirror,
    "anim_fdtd_barrier_reflection": animate_fdtd_barrier_reflection,
    "anim_elastic_radiation_efficiency": animate_elastic_radiation_efficiency,
    "anim_elastic_scholte": animate_elastic_scholte,
    "anim_fdtd_boundaries": animate_fdtd_boundaries,
    "anim_modulation_transfer": animate_modulation_transfer,
    "anim_loudness_gating": animate_loudness_gating,
    "anim_epnl_flyover": animate_epnl_flyover,
    "anim_image_source_buildup": animate_image_source_buildup,
    "anim_iso717_shift": animate_iso717_shift,
    "anim_block_vs_exponential": animate_block_vs_exponential,
    "anim_feedback_howl": animate_feedback_howl,
    "anim_synchronous_averaging": animate_synchronous_averaging,
    "anim_bearing_load_zone": animate_bearing_load_zone,
    "anim_fan_lobe_patterns": animate_fan_lobe_patterns,
}


#: Cached field builders of the clips whose simulation dominates their cost,
#: keyed by clip name. Calling one fills its ``lru_cache`` in the current
#: process, which is what lets :func:`_render_anim_variants` fork the four
#: language/theme variants off a single field computation: the frame stacks
#: are never written after they are built, so the children share them
#: copy-on-write instead of paying for the simulation (or the memory) again.
_ANIM_FIELDS: dict[str, Callable[[], Any]] = {
    "anim_fdtd_open_end": _open_end_fields,
    "anim_fdtd_room_modes": _room_mode_fields,
    "anim_fdtd_barrier": _barrier_fields,
    "anim_fdtd_critical_angle": _seabed_fields,
    "anim_fdtd_ground_effect": _ground_effect_fields,
    "anim_fdtd_ducting": _ducting_fields,
    "anim_fdtd_diffusion": _diffusion_fields,
    "anim_fdtd_dispersion": _dispersion_fields,
    "anim_fdtd_duct_cut_on": _duct_cut_on_fields,
    "anim_fdtd_metadiffuser": _metadiffuser_fields,
    "anim_fdtd_impedance_tube": _impedance_tube_fields,
    "anim_fdtd_transmission_tube": _transmission_tube_fields,
    "anim_fdtd_slit_absorber": _slit_absorber_fields,
    "anim_fdtd_expansion_chamber": _expansion_chamber_fields,
    "anim_fdtd_side_branch": _side_branch_fields,
    "anim_fdtd_absorption_placement": _absorption_placement_fields,
    "anim_fdtd_aperture_slit": _aperture_fields,
    "anim_fdtd_refraction": _refraction_fields,
    "anim_elastic_plate_junction": _plate_junction_fields,
    "anim_elastic_coincidence": _coincidence_fields,
    "anim_elastic_halfspace_waves": _halfspace_fields,
    "anim_elastic_mode_conversion": _mode_conversion_fields,
    "anim_fdtd_lloyd_mirror": _lloyd_mirror_fields,
    "anim_fdtd_barrier_reflection": _barrier_reflection_fields,
    "anim_elastic_radiation_efficiency": _radiation_efficiency_fields,
    "anim_elastic_scholte": _scholte_fields,
    "anim_fdtd_boundaries": _boundaries_fields,
    # The banner's field is a CPU run held in its own cache: registered, it is
    # computed once before the four variants fork, instead of once in each.
    "anim_fdtd_pillar_hall": _pillar_fields,
}

# A clip rename must not silently drop its field builder; fail fast.
if not _ANIM_FIELDS.keys() <= _ANIMATIONS.keys():
    _unknown_field = sorted(_ANIM_FIELDS.keys() - _ANIMATIONS.keys())
    msg = f"animation names not in _ANIMATIONS: {_unknown_field}"
    raise RuntimeError(msg)


def _render_anim_variant(
    clip: str, output_dir: str, lang: Language, *, dark: bool
) -> None:
    """Render one language/theme variant of *clip* (fork child entry)."""
    set_lang(lang)
    set_theme(dark=dark)
    try:
        _ANIMATIONS[clip](output_dir)
    finally:
        plt.close("all")


def _audited_first(clip: str, render: Callable[[], None]) -> None:
    """Run *render* (all four variants of *clip*) so that it encodes all or none.

    The frame audit (``scripts/clip_frame_audit.py``) inspects one variant
    at a time, and a finding can belong to one variant alone: a stroke the
    dark page swallows, a Spanish label wider than the English one. Audited
    as each is encoded, the variants before a failing one would already be
    written. So a render is two passes. The first renders the four variants
    with :data:`clip_frame_audit.GATE_ENV` set, which inspects each up to its
    first finding and encodes nothing, and :func:`clip_frame_audit.verdict`
    stops the clip if any of them failed. The second encodes them, with
    :data:`clip_frame_audit.AUDITED_ENV` naming the clip so its frames are
    not drawn a second time. The drawing is the same both times: the same
    code from the same state, the field of a field clip computed before
    either. An audit-only run is the first pass alone.
    """
    import tempfile

    import clip_frame_audit

    if clip_frame_audit.audit_only():
        render()
        return
    with tempfile.TemporaryDirectory(prefix="clip-gate-") as gate:
        os.environ[clip_frame_audit.GATE_ENV] = gate
        try:
            render()
        finally:
            del os.environ[clip_frame_audit.GATE_ENV]
        clip_frame_audit.verdict(Path(gate), clip)
    os.environ[clip_frame_audit.AUDITED_ENV] = clip
    try:
        render()
    finally:
        del os.environ[clip_frame_audit.AUDITED_ENV]


def _render_anim_variants(clip: str, output_dir: str) -> None:
    """Render all four language/theme variants of one clip.

    Where the platform can fork, the four variants render concurrently in
    forked children: the encoding of a 600-frame field clip is the long
    pole, and so is the frame audit every render runs before it encodes,
    and four of either cost about as much wall time as one. A clip with a
    registered field builder has its field computed once here first, so the
    children share it instead of each simulating it. Where the platform
    cannot fork, the variants render one after another in this process,
    which is what the pool workers of a full run do. Either way the four are
    inspected before any is encoded (:func:`_audited_first`).
    """
    import multiprocessing as mp

    builder = _ANIM_FIELDS.get(clip)
    if "fork" not in mp.get_all_start_methods():

        def in_turn() -> None:
            for lang, dark in _VARIANTS:
                _render_anim_variant(
                    clip=clip, output_dir=output_dir, lang=lang, dark=dark
                )

        _audited_first(clip, in_turn)
        return
    if builder is not None:
        builder()
        # The field is on the host now; give its device blocks back before
        # four children inherit a claim on them.
        clip_placement.release_device()
    ctx = mp.get_context("fork")

    def side_by_side() -> None:
        procs = [
            ctx.Process(
                target=_render_anim_variant,
                args=(clip, output_dir, lang),
                kwargs={"dark": dark},
            )
            for lang, dark in _VARIANTS
        ]
        for proc in procs:
            proc.start()
        for proc in procs:
            proc.join()
        failed = [p.exitcode for p in procs if p.exitcode]
        if failed:
            msg = f"{clip}: {len(failed)} variant(s) failed (exit codes {failed})"
            raise RuntimeError(msg)

    _audited_first(clip, side_by_side)


def _stamp_clips(
    clips: list[str], output_dir: str, *, keep_encoder: bool = False
) -> None:
    """Record the fingerprint of every clip whose four variants were written.

    Both render paths end here -- the sequential one and the process pool of
    a full ``make animations`` -- because a stamp that only the one-clip path
    writes would leave the whole batch unstamped and the freshness check
    complaining about clips that were just re-rendered.

    Only a run that wrote into the published clips directory stamps: the
    renderer takes any output directory, and a render into a scratch one is
    for looking at, not a statement about what is published. A scratch run
    (``--scratch-dir``, a node's lane) never comes here, wherever its
    directory is: its renders are told not to stamp. An audit-only run
    (``--audit-only``) writes no clip at all, so it never stamps.

    Each stamp names the encoder this run writes the WebM with
    (:func:`figures.media._clip_encoder`). With *keep_encoder* the WebM was
    not written here (``--posters`` cuts its stills from the one already
    published), so the encoder recorded for it stays.

    :raises ValueError: when the encoder named for the run is not a clip
        encoder, when *keep_encoder* is set and a clip has none recorded, or
        when a clip steps an FDTD engine and ``engine-digests.json`` does not
        hold the engines' digests (the stamp takes the fingerprints here).
    :raises FileNotFoundError: when a clip steps an FDTD engine and there
        is no ``engine-digests.json``.
    """
    import pathlib

    import animation_fingerprint
    import clip_frame_audit

    if (
        not clips
        or clip_frame_audit.audit_only()
        or pathlib.Path(output_dir).resolve() != assets_dir.clips_dir().resolve()
    ):
        return
    animation_fingerprint.stamp(
        clips, encoder=None if keep_encoder else _clip_encoder()
    )


#: The checkout this generator belongs to, whose ``engine-digests.json`` the
#: stamps read.
_REPO_ROOT = Path(__file__).resolve().parents[2]

#: Why a render that encodes clips cannot start without ffmpeg.
_NO_FFMPEG = (
    "ffmpeg was not found on PATH; it is required to encode the "
    "animation WebM/GIF outputs. Install ffmpeg and retry."
)


def generate_animations(
    output_dir: str,
    names: list[str] | None = None,
    *,
    variants: bool = False,
    stamp: bool = True,
) -> None:
    """Render the Tier-1 animations, by default in the active language/theme.

    ``names`` (clip stems, e.g. ``anim_schroeder``) restricts the run to a
    subset, used by ``--anim`` to re-render a single clip after review
    fixes without paying for the whole batch. With ``variants`` each clip is
    rendered in all four language x theme variants off one field
    computation (:func:`_render_anim_variants`) instead of once in whatever
    language and theme the caller has set.

    A four-variant render also stamps the clip's fingerprint into
    ``scripts/animation_fingerprints.txt``, which is how
    ``scripts/check_animation_freshness.py`` can later tell that the code
    drawing a committed clip has moved on without it. The stamp is written
    here, with the files it describes, so a re-render cannot forget it; a
    single-variant render does not stamp, because it leaves the other three
    variants of that clip as they were, and nor does one told not to
    (*stamp* false: a scratch run's).

    The stamping is in a ``finally`` because a batch does not fail as a
    whole: a clip that raises halfway through leaves the ones before it
    complete on disk, and dropping their stamps with the error would have
    the freshness check call finished clips stale until somebody re-rendered
    them for nothing. The pool path already stamps what succeeded before it
    reports the failures (:func:`_generate_animations_parallel`); this is the
    same bargain for the sequential one, and the render error still leaves.
    """
    import shutil

    import clip_frame_audit

    if shutil.which("ffmpeg") is None and not clip_frame_audit.audit_only():
        raise RuntimeError(_NO_FFMPEG)
    if names:
        unknown = sorted(set(names) - _ANIMATIONS.keys())
        if unknown:
            available = ", ".join(sorted(_ANIMATIONS))
            msg = f"unknown animation(s) {unknown}; available: {available}"
            raise SystemExit(msg)
        clips = list(names)
    else:
        clips = list(_ANIMATIONS)
    stamped: list[str] = []
    try:
        for clip in clips:
            if variants:
                print(f"--- Generating {clip} (4 variants) ---")
                _render_anim_variants(clip, output_dir)
                stamped.append(clip)
            else:
                _ANIMATIONS[clip](output_dir)
    finally:
        if stamp:
            _stamp_clips(stamped, output_dir)


# ====================================================================# Command line / parallel figure generation
# ---------------------------------------------------------------------------
# Every asset is produced four times: light/dark theme x English/Spanish
# ("_dark" / "_es" / "_es_dark" suffixes) so both site languages follow the
# user's mode. The figures are independent (each renders from its own seeded
# data into its own per-variant files), so the (figure, language, theme)
# tasks are distributed over a process pool. Language and theme are applied
# inside the worker before each figure runs, exactly as the sequential loop
# did, so the output bytes are identical either way.
# ====================================================================
_VARIANTS: tuple[tuple[Language, bool], ...] = (
    ("en", False),
    ("en", True),
    ("es", False),
    ("es", True),
)

# Figures whose expensive signal analysis is memoised with ``lru_cache``
# across the four language/theme variants (the ECMA-418-2 / ISO 532
# psychoacoustic computations). The caches live per process, so these render
# all four variants as ONE task in a single worker -- four separate tasks
# would recompute the same analysis in four workers (~150 s of duplicated
# CPU). Every other figure is cheap to recompute and parallelises per
# variant.
_GROUPED_FIGURES = frozenset(
    {
        "loudness_models_comparison",
        "sottek_specific_loudness",
        "tonality_roughness_demo",
        "moore_glasberg_time_loudness",
        "fluctuation_strength",
        "metadiffuser_ntff_polar",
    }
)

# Approximate task cost in seconds (measured sequentially on a 12-core dev
# box; for the grouped figures the value is the whole four-variant task).
# Used only to submit the heaviest tasks to the pool first so none of them
# lands at the tail and stretches the run; unlisted figures are treated as
# fast and staleness is harmless.
_FIGURE_WEIGHTS: dict[str, float] = {
    "metadiffuser_ntff_polar": 260.0,
    "loudness_models_comparison": 25.5,
    "tonality_roughness_demo": 19.7,
    "sottek_specific_loudness": 4.1,
    "filter_responses": 2.8,
    "moore_glasberg_time_loudness": 2.6,
    "numerical_propagation": 2.5,
    "gaussian_beam_caustic": 8.0,
    "fluctuation_strength": 2.2,
    "weighting_responses": 1.1,
    "special_weighting_responses": 2.6,
    "sti_curve": 1.7,
    "schroeder_decay": 1.3,
    "source_distance_bias": 9.0,
    "excitation_signals": 1.2,
    "crossover_plot": 1.1,
    "fdtd_room_modes": 2.0,
}

# A registry rename must not silently degroup a cached figure (a 4x
# recompute) or drop its scheduling weight; fail fast on import instead.
_REGISTRY_NAMES = frozenset(f.__name__.removeprefix("generate_") for f in _FIGURE_FUNCS)
if not (_GROUPED_FIGURES | _FIGURE_WEIGHTS.keys()) <= _REGISTRY_NAMES:
    _unknown = sorted((_GROUPED_FIGURES | _FIGURE_WEIGHTS.keys()) - _REGISTRY_NAMES)
    msg = f"figure names not in _FIGURE_FUNCS: {_unknown}"
    raise RuntimeError(msg)


def _run_figure_task(
    func_name: str, variants: tuple[tuple[Language, bool], ...], img_dir: str
) -> str:
    """Render one figure in the given language/theme variants (worker entry).

    The prologue applies each variant's language and theme to this worker's
    module globals, exactly like the sequential loop does before calling the
    generator; the epilogue closes every figure so a task cannot leak pyplot
    state (or figure memory) into the next task that reuses the process.
    """
    func: Callable[[str], None] = getattr(sys.modules[__name__], func_name)
    try:
        for lang, dark in variants:
            set_lang(lang)
            set_theme(dark=dark)
            func(img_dir)
    finally:
        plt.close("all")
    return func_name


def _default_jobs() -> int:
    """Default worker count: the available cores minus two, capped at 8.

    Two cores are left free so the machine (or the CI runner's other duties)
    stays responsive, and the cap bounds peak memory: every worker holds one
    figure's data arrays plus a matplotlib canvas (~a few hundred MB for the
    heaviest compute figures).
    """
    # The cores this process may run on, where the interpreter can say
    # (os.process_cpu_count is new in Python 3.13); the machine's count before.
    if sys.version_info >= (3, 13):
        cpus = os.process_cpu_count() or 2
    else:
        cpus = os.cpu_count() or 2
    return max(1, min(cpus - 2, 8))


def _generate_figures_parallel(
    img_dir: str, funcs: list[Callable[[str], None]], jobs: int
) -> None:
    """Render ``funcs`` in all four variants on a ``jobs``-wide process pool.

    Workers are spawned (not forked) so each starts from a pristine
    interpreter: a fresh import of this module pins the numerical thread
    pools and leaves no inherited pyplot/rcParams state, keeping every task
    bit-reproducible regardless of scheduling order.
    """
    import multiprocessing as mp
    from concurrent.futures import FIRST_EXCEPTION, ProcessPoolExecutor, wait

    tasks: list[tuple[str, tuple[tuple[Language, bool], ...]]] = []
    for func in funcs:
        if func.__name__.removeprefix("generate_") in _GROUPED_FIGURES:
            tasks.append((func.__name__, _VARIANTS))
        else:
            tasks.extend((func.__name__, (variant,)) for variant in _VARIANTS)
    # Heaviest tasks first: they hit idle workers immediately instead of
    # serialising the tail of the run.
    tasks.sort(key=lambda t: -_FIGURE_WEIGHTS.get(t[0].removeprefix("generate_"), 0.0))

    ctx = mp.get_context("spawn")
    with ProcessPoolExecutor(max_workers=jobs, mp_context=ctx) as pool:
        futures = {
            pool.submit(_run_figure_task, name, variants, img_dir): (name, variants)
            for name, variants in tasks
        }
        _done, not_done = wait(futures, return_when=FIRST_EXCEPTION)
        for future in not_done:
            future.cancel()
    # The pool has drained here (the `with` block shut it down), so every
    # non-cancelled future is settled; scanning them all also aggregates
    # failures from tasks that were still running when wait() returned on
    # the first exception.
    failures: list[str] = []
    cancelled = 0
    for future, (name, variants) in futures.items():
        if future.cancelled():
            cancelled += 1
            continue
        if (exc := future.exception()) is not None:
            labels = ", ".join(
                f"{lang} {'dark' if dark else 'light'}" for lang, dark in variants
            )
            # The executor chains the worker's formatted traceback as
            # __cause__; keep it, or a failure only says what raised, not
            # where in the generators.
            detail = f"{exc!r}"
            if exc.__cause__ is not None:
                detail += f"\n{exc.__cause__}"
            failures.append(f"{name} [{labels}]: {detail}")
    if failures:
        skipped = (
            f"\n  ({cancelled} queued tasks cancelled, not attempted)"
            if cancelled
            else ""
        )
        raise RuntimeError(
            "figure generation failed:\n  " + "\n  ".join(sorted(failures)) + skipped
        )


# Approximate per-clip render cost (all four variants, the FDTD simulation
# amortised once per clip through the ``lru_cache``). Used only to submit the
# heaviest clips to the pool first so a long-pole FDTD clip does not land at
# the tail; the exact values are irrelevant to correctness. The wave-field
# clips dominate (a full 2D simulation plus four WebM encodes each) and the
# weights track their captured frame counts and mesh sizes -- the SOFAR duct
# at 3 793 frames and the sub-millimetre slit absorber, whose simulation
# alone runs three quarters of an hour, are the long poles. The schematics
# are cheap and unlisted clips are treated as light.
_ANIM_WEIGHTS: dict[str, float] = {
    "anim_fdtd_room_modes": 1500.0,
    "anim_fdtd_barrier": 1000.0,
    "anim_fdtd_critical_angle": 1200.0,
    "anim_fdtd_ground_effect": 700.0,
    "anim_fdtd_ducting": 1600.0,
    "anim_fdtd_diffusion": 750.0,
    "anim_fdtd_dispersion": 480.0,
    "anim_fdtd_metadiffuser": 540.0,
    "anim_fdtd_pillar_hall": 200.0,
    "anim_standing_wave_tube": 130.0,
    "anim_sweep_deconvolution": 90.0,
    "anim_sweep_harmonics": 90.0,
    "anim_power_two_rooms": 80.0,
    "anim_specific_loudness": 80.0,
    "anim_comb_filtering": 70.0,
    "anim_dynamic_stiffness_sweep": 70.0,
    "anim_flanking_paths": 70.0,
    "anim_instantaneous_intensity": 65.0,
    "anim_intensity_scan_power": 60.0,
    "anim_onset_detection": 55.0,
    "anim_time_weighting": 55.0,
    "anim_schroeder": 55.0,
    "anim_fdtd_impedance_tube": 300.0,
    "anim_fdtd_transmission_tube": 200.0,
    "anim_fdtd_slit_absorber": 1500.0,
    "anim_fdtd_aperture_slit": 800.0,
    "anim_fdtd_refraction": 900.0,
    "anim_fdtd_expansion_chamber": 250.0,
    "anim_fdtd_side_branch": 780.0,
    "anim_fdtd_absorption_placement": 2100.0,
    "anim_fdtd_duct_cut_on": 260.0,
    "anim_elastic_plate_junction": 420.0,
    "anim_elastic_coincidence": 640.0,
    "anim_elastic_halfspace_waves": 320.0,
    "anim_elastic_mode_conversion": 820.0,
    "anim_fdtd_lloyd_mirror": 900.0,
    "anim_fdtd_barrier_reflection": 700.0,
    "anim_elastic_radiation_efficiency": 700.0,
    "anim_elastic_scholte": 900.0,
    "anim_fdtd_boundaries": 320.0,
    "anim_modulation_transfer": 95.0,
    "anim_loudness_gating": 90.0,
    "anim_epnl_flyover": 85.0,
    "anim_image_source_buildup": 110.0,
    "anim_iso717_shift": 60.0,
    "anim_block_vs_exponential": 75.0,
    "anim_feedback_howl": 65.0,
    "anim_synchronous_averaging": 70.0,
    "anim_bearing_load_zone": 150.0,
    "anim_fan_lobe_patterns": 120.0,
}

# A clip rename must not silently drop its scheduling weight; fail fast.
if not _ANIM_WEIGHTS.keys() <= _ANIMATIONS.keys():
    _unknown_anim = sorted(_ANIM_WEIGHTS.keys() - _ANIMATIONS.keys())
    msg = f"animation names not in _ANIMATIONS: {_unknown_anim}"
    raise RuntimeError(msg)

# Where each clip's field is computed (scripts/clip_placement.py), measured
# on the GPU node (an RTX 4060 shared with other services): the wall time of
# the field alone on CuPy against NumPy, taken on 2026-10-21, a clip going to
# the GPU when it saves a fifth or more and its whole field on CuPy agrees
# with its NumPy field, output by output, compared on 2026-10-24 and
# 2026-10-26 with both fields computed in one image (NumPy's float32 log10
# changed bits between releases on the same CPU). Every output keeps its NaN
# and infinities in the same places; a float64 output stays within 1e-9 of
# its peak; a float32 output, a frame among them, within 1e-9 of its peak or
# within one float32 step of every value, since a bound below a float32
# value's own resolution would demand bit identity and neither result is
# more accurate than the other.
# The metadiffuser goes there in float64 by choice: its lockstep pairs fit
# the card only with the card to themselves, so a node runs it alone and
# refuses it while other programs hold the memory. "cpu" steps a clip's
# field on NumPy, where every clip stays until a measurement sends it to the
# GPU; "gpu" shares the GPU with the other render lane, "gpu-whole" takes
# all the GPU memory that is free and runs alone. Kept here beside the
# scheduling weights, and out of every clip's fingerprint: the engines step
# bit for bit on CuPy (gpu-parity.lock), and a clip goes to the GPU only once
# its whole field, the scene's own arithmetic on the device included, has
# been measured against its NumPy field.
_ANIM_DEVICES: dict[str, clip_placement.ClipDevice] = {
    "anim_fdtd_open_end": "gpu",
    "anim_fdtd_room_modes": "gpu",
    "anim_fdtd_barrier": "gpu",
    "anim_fdtd_critical_angle": "gpu",
    "anim_fdtd_ground_effect": "gpu",
    "anim_fdtd_ducting": "gpu",
    "anim_fdtd_diffusion": "gpu",
    "anim_fdtd_dispersion": "cpu",
    "anim_fdtd_duct_cut_on": "gpu",
    "anim_fdtd_metadiffuser": "gpu",
    "anim_fdtd_impedance_tube": "cpu",
    "anim_fdtd_transmission_tube": "cpu",
    "anim_fdtd_slit_absorber": "gpu",
    "anim_fdtd_expansion_chamber": "gpu",
    "anim_fdtd_side_branch": "gpu",
    "anim_fdtd_absorption_placement": "gpu",
    "anim_fdtd_aperture_slit": "gpu",
    "anim_fdtd_refraction": "gpu",
    "anim_elastic_plate_junction": "gpu",
    "anim_elastic_coincidence": "gpu",
    "anim_elastic_halfspace_waves": "gpu",
    "anim_elastic_mode_conversion": "gpu",
    "anim_fdtd_lloyd_mirror": "cpu",
    "anim_fdtd_barrier_reflection": "cpu",
    "anim_elastic_radiation_efficiency": "cpu",  # CuPy: two values two float32 steps off
    "anim_elastic_scholte": "cpu",  # not measured on a GPU yet
    "anim_fdtd_boundaries": "cpu",  # not measured on a GPU yet
    "anim_fdtd_pillar_hall": "gpu",
}


def _require_the_same_clips(
    first: Iterable[str], second: Iterable[str], tables: str
) -> None:
    """Stop the import when two clip tables name different clips, naming each of them.

    :raises RuntimeError: listing the clips one of the tables names and the
        other does not.
    """
    mismatch = sorted(set(first) ^ set(second))
    if mismatch:
        msg = f"{tables} name different clips: {mismatch}"
        raise RuntimeError(msg)


# Every clip with a field has a device, and nothing else does; fail fast.
_require_the_same_clips(_ANIM_DEVICES, _ANIM_FIELDS, "_ANIM_DEVICES and _ANIM_FIELDS")

# The most bytes CuPy's pool held in use while each GPU clip's field was
# computed, measured on the GPU node on 2026-10-24, the metadiffuser's on
# 2026-10-26 with the card to itself. A node gives a clip a lane's share of
# the GPU memory it has free, runs it alone when its peak
# needs more, and refuses it when even all that is free would not hold it
# (scripts/clip_node.py).
_ANIM_GPU_BYTES: dict[str, int] = {
    "anim_fdtd_open_end": 38270976,
    "anim_fdtd_room_modes": 29363712,
    "anim_fdtd_barrier": 33558528,
    "anim_fdtd_critical_angle": 18462720,
    "anim_fdtd_ground_effect": 32513024,
    "anim_fdtd_ducting": 80566272,
    "anim_fdtd_diffusion": 75966976,
    "anim_fdtd_duct_cut_on": 51883008,
    "anim_fdtd_slit_absorber": 101320704,
    "anim_fdtd_expansion_chamber": 7155200,
    "anim_fdtd_side_branch": 22141952,
    "anim_fdtd_absorption_placement": 10107392,
    "anim_fdtd_aperture_slit": 147385344,
    "anim_fdtd_refraction": 111309312,
    "anim_elastic_plate_junction": 100576256,
    "anim_elastic_coincidence": 196166144,
    "anim_elastic_halfspace_waves": 170378240,
    "anim_elastic_mode_conversion": 15355904,
    "anim_fdtd_pillar_hall": 84403200,
    "anim_fdtd_metadiffuser": 6143398400,
}

# The least RAM a clip's field steps in on NumPy, recorded for the one clip
# that can outgrow a lane's share of a node's RAM there: the metadiffuser
# steps one float64 lockstep pair at the least (fields/metadiffuser.py). It
# counts in every render that shares out lanes (a node's, or one on this
# machine's GPU) wherever the clip steps on NumPy there: always for a "cpu"
# clip, and for a clip on a GPU only with no GPU named; where its pairs step
# on a GPU it does not count (clip_placement.lane_fit).
_ANIM_HOST_BYTES: dict[str, int] = {
    "anim_fdtd_metadiffuser": int(_META_PAIR_BYTES * _META_PAIR_MARGIN),
}

# Every GPU clip has a measured peak, and nothing else has one; fail fast.
_require_the_same_clips(
    _ANIM_GPU_BYTES,
    {clip for clip, device in _ANIM_DEVICES.items() if device != "cpu"},
    "_ANIM_GPU_BYTES and the clips _ANIM_DEVICES puts on a GPU",
)


def _run_anim_task(clip: str, img_dir: str) -> str:
    """Render one clip in all four language/theme variants (worker entry).

    All four variants render in the SAME worker so a clip's expensive FDTD
    simulation -- memoised with ``lru_cache`` -- is computed once and reused
    across the variants, exactly as the sequential loop's per-process cache
    did. Splitting the variants across workers would recompute the field
    four times. Each variant applies its language/theme to this worker's
    module globals before rendering, and the epilogue closes every figure so
    pyplot state cannot leak into the next clip that reuses the process.
    """
    func = _ANIMATIONS[clip]

    def in_turn() -> None:
        for lang, dark in _VARIANTS:
            set_lang(lang)
            set_theme(dark=dark)
            func(img_dir)

    try:
        # Inspected, all four, before any is encoded; see _audited_first.
        _audited_first(clip, in_turn)
    finally:
        plt.close("all")
        # The banner's 2.5 mm frame stack is ~2.5 GB; do not let it stay
        # pinned in this worker while it renders the next clip.
        _pillar_fields.cache_clear()
        clip_placement.release_device()
    return clip


def _generate_animations_parallel(
    img_dir: str, clips: list[str], jobs: int, *, stamp: bool = True
) -> None:
    """Render ``clips`` (all four variants each) on a ``jobs``-wide pool.

    Mirrors :func:`_generate_figures_parallel`: spawned workers each import a
    pristine module (numerical thread pools pinned to one thread), one grouped
    task per clip, heaviest clips submitted first so the long-pole FDTD field
    clips are not left to serialise at the tail of the run. The clips that
    finished are stamped, unless *stamp* is false (a scratch run).
    """
    import multiprocessing as mp
    from concurrent.futures import FIRST_EXCEPTION, ProcessPoolExecutor, wait

    tasks = sorted(clips, key=lambda c: -_ANIM_WEIGHTS.get(c, 0.0))
    ctx = mp.get_context("spawn")
    with ProcessPoolExecutor(max_workers=jobs, mp_context=ctx) as pool:
        futures = {pool.submit(_run_anim_task, clip, img_dir): clip for clip in tasks}
        _done, not_done = wait(futures, return_when=FIRST_EXCEPTION)
        for future in not_done:
            future.cancel()
    failures: list[str] = []
    cancelled = 0
    for future, clip in futures.items():
        if future.cancelled():
            cancelled += 1
            continue
        if (exc := future.exception()) is not None:
            detail = f"{exc!r}"
            if exc.__cause__ is not None:
                detail += f"\n{exc.__cause__}"
            failures.append(f"{clip}: {detail}")
    if stamp:
        _stamp_clips(
            [
                clip
                for future, clip in futures.items()
                if not future.cancelled() and future.exception() is None
            ],
            img_dir,
        )
    if failures:
        skipped = (
            f"\n  ({cancelled} queued clips cancelled, not attempted)"
            if cancelled
            else ""
        )
        raise RuntimeError(
            "animation generation failed:\n  " + "\n  ".join(sorted(failures)) + skipped
        )


def _select_figures(names: list[str] | None) -> list[Callable[[str], None]]:
    """Resolve ``--figure`` names (with or without the ``generate_`` prefix)."""
    if not names:
        return list(_FIGURE_FUNCS)
    by_name = {f.__name__.removeprefix("generate_"): f for f in _FIGURE_FUNCS}
    selected = []
    for raw in names:
        name = raw.removeprefix("generate_")
        if name not in by_name:
            available = ", ".join(sorted(by_name))
            msg = f"unknown figure {raw!r}; available: {available}"
            raise SystemExit(msg)
        selected.append(by_name[name])
    return selected


def _audit_animations(
    parser: argparse.ArgumentParser,
    args: argparse.Namespace,
    jobs: int,
    placement: Compute,
) -> None:
    """Hold every frame of the clips asked for (every clip by default) to the figure gates.

    The clips are rendered as for an encode, through the same
    ``_render_clip``, with :data:`clip_frame_audit.AUDIT_ENV` naming the
    directory each variant writes its findings to: while it is set a clip is
    inspected and not encoded, and :func:`_stamp_clips` stamps nothing. The
    findings go to ``DIR/audit`` of ``--scratch-dir DIR``, emptied first, or
    to :data:`clip_frame_audit.DEFAULT_DIR`. The clips are walked as a
    render walks them (:func:`_dispatch_clips`): one clip, or ``--jobs 1``,
    in this process (a field clip's four variants fork off one simulation),
    otherwise on the process pool of a full render, and on this machine's
    GPU under a node's rules, which are settled before the directory is
    emptied. Exits with the status of :func:`clip_frame_audit.report`, after
    every clip has been inspected.

    :raises SystemExit: through :meth:`argparse.ArgumentParser.error`, before
        anything is emptied, when a clip does not fit this machine's GPU
        even alone or its free memory cannot be read; with the status of the
        audit when it ends.
    :warns ComputeFallbackWarning: where CuPy does not work here (it does
        not import, CUDA refuses the GPU, or the probe answers no count) and
        the placement falls back, so the clips are drawn on NumPy.
    """
    import shutil

    import clip_frame_audit

    clips = list(args.anim or _ANIMATIONS)
    lanes = _clip_lanes(parser, args, placement)
    scratch = _scratch(args, "audit")
    directory = (
        Path(clip_frame_audit.DEFAULT_DIR) if scratch is None else scratch
    ).resolve()
    shutil.rmtree(directory, ignore_errors=True)
    directory.mkdir(parents=True)
    os.environ[clip_frame_audit.AUDIT_ENV] = str(directory)
    print(f"--- Inspecting the frames of {len(clips)} clip(s) x 4 variants ---")
    try:
        _dispatch_clips(args, str(directory), jobs, lanes)
    finally:
        status = clip_frame_audit.report(directory, clips)
    raise SystemExit(status)


def _name_clip_encoder(encoder: str | None) -> None:
    """Hand ``--clip-encoder`` to every process of the run through the environment.

    The pool workers and the forked variants of a clip read the encoder from
    :data:`figures.media.CLIP_ENCODER_ENV`, so it is set before any of them
    starts. Without the option the environment is left as it is: a variable
    already set there still names the encoder, and with neither the run names
    SVT-AV1 (:func:`figures.media._clip_encoder`).
    """
    if encoder is not None:
        os.environ[CLIP_ENCODER_ENV] = encoder


def _require_a_clip_encoder(
    parser: argparse.ArgumentParser, args: argparse.Namespace
) -> None:
    """Stop a run that renders clips when its encoder cannot write them.

    A field can take an hour; an encoder that cannot write the clip is found
    before the first one is computed, and before the GPU is asked what it
    has free: an encoder that is not a clip encoder, an SVT-AV1 of a major
    the clips were not calibrated on, one that does not say its version, or
    no ffmpeg to ask; and, for NVENC as well, no ffmpeg on ``PATH`` to cut
    the posters and the GIFs. An audit-only run encodes nothing, and is not
    stopped.

    :raises SystemExit: through :meth:`argparse.ArgumentParser.error`, with
        the reason, when the encoder cannot write the clips.
    """
    import shutil

    if not (args.animations or args.do_all) or args.audit_only:
        return
    try:
        _clip_options(_clip_encoder())
    except (ValueError, RuntimeError, FFmpegNotFoundError) as exc:
        parser.error(str(exc))
    if shutil.which("ffmpeg") is None:
        parser.error(_NO_FFMPEG)


#: Why ``--force`` stops a run it does nothing for.
_FORCE_GOES_WITH = "--force goes with --animations and a host in PHONOMETRY_COMPUTE"


def _check_arguments(parser: argparse.ArgumentParser, args: argparse.Namespace) -> None:
    """Stop a run with an option that goes with nothing else it asks for.

    An option is never ignored in silence: ``--anim`` and ``--clip-encoder``
    go with the clips, ``--audit-only`` and ``--scratch-dir`` with
    ``--animations``; ``--force``, which goes with a node run, is checked
    with the placement (:func:`_local_run_refusal`). Checked before the run
    writes anything, a directory included.

    :raises SystemExit: through :meth:`argparse.ArgumentParser.error`,
        naming the option.
    """
    do_anim = args.animations or args.do_all
    if args.anim and not do_anim:
        parser.error("--anim requires --animations (or --all)")
    if args.clip_encoder is not None and not do_anim:
        parser.error("--clip-encoder requires --animations (or --all)")
    if args.audit_only and (not args.animations or args.do_all or args.posters):
        parser.error("--audit-only goes with --animations alone")
    _require_animations_for_a_scratch_dir(parser, args)
    if args.jobs is not None and args.jobs < 1:
        parser.error("--jobs must be >= 1")
    _require_known_clips(parser, args.anim)


def _require_known_clips(
    parser: argparse.ArgumentParser, names: list[str] | None
) -> None:
    """Stop a run that names a clip the registry does not have.

    :raises SystemExit: through :meth:`argparse.ArgumentParser.error`,
        naming the clips that are not registered and those that are.
    """
    unknown = sorted(set(names or ()) - _ANIMATIONS.keys())
    if unknown:
        available = ", ".join(sorted(_ANIMATIONS))
        parser.error(f"unknown animation(s) {unknown}; available: {available}")


def _require_animations_for_a_scratch_dir(
    parser: argparse.ArgumentParser, args: argparse.Namespace
) -> None:
    """Stop a run that names a scratch directory and renders no clips.

    :raises SystemExit: through :meth:`argparse.ArgumentParser.error` when
        ``--scratch-dir`` comes without ``--animations``.
    """
    if args.scratch_dir is not None and not args.animations:
        parser.error("--scratch-dir goes with --animations")


def _scratch(args: argparse.Namespace, name: Literal["clips", "audit"]) -> Path | None:
    """``DIR/name`` of ``--scratch-dir DIR``, or ``None`` when the run names none."""
    return None if args.scratch_dir is None else args.scratch_dir / name


def _clips_directory(scratch: Path | None, *, needed: bool) -> str:
    """The directory this run writes its clips and posters into.

    The clips and their posters are binary and live in a repository of their
    own; see scripts/assets_dir.py. Its checkout is resolved only when the
    run is about to write one (*needed*), so a figures-only run needs none.
    A *scratch* directory needs none either, and is made if missing: what is
    written there is not published, and a scratch run stamps nothing
    (:func:`_render_clips`). ``""`` when nothing is written.

    :raises FileNotFoundError: when the run writes clips, names no scratch
        directory, and the clips directory is not inside an assets checkout.
    """
    if scratch is not None:
        scratch.mkdir(parents=True, exist_ok=True)
        return str(scratch)
    return str(assets_dir.require_clips_dir()) if needed else ""


def _placement() -> Compute:
    """Where ``PHONOMETRY_COMPUTE`` asks the clips to step, read once per run.

    :raises ValueError: when ``PHONOMETRY_COMPUTE`` does not parse.
    """
    from phonometry.simulation.compute import _requested

    return _requested(None)


def _node_run(args: argparse.Namespace, placement: Compute) -> bool:
    """Whether this run sends the clips to the node *placement* names.

    A render into a scratch directory is a node's own lane, rendered where
    it runs.
    """
    return placement.host is not None and args.scratch_dir is None


def _node_run_refusal(args: argparse.Namespace, placement: Compute) -> str | None:
    """Why a node run cannot take what this run asks for; None when it can.

    The clips are computed in float64 on a node too, which the node run
    would refuse only once the checkout is archived and fingerprinted.
    """
    if not args.animations or args.do_all or args.posters:
        return "a host in PHONOMETRY_COMPUTE goes with --animations alone"
    if args.jobs is not None:
        return (
            "--jobs does not go with a host in PHONOMETRY_COMPUTE: "
            "the node renders two clips at a time"
        )
    if placement.dtype != "float64":
        return "the clips are computed in float64; PHONOMETRY_COMPUTE asks for float32"
    return None


def _local_run_refusal(
    args: argparse.Namespace, placement: Compute, jobs: int
) -> str | None:
    """Why a run here cannot take what it asks for; None when it can.

    A run that draws a clip placed on a GPU (one ``_ANIM_DEVICES`` does not
    put on ``"cpu"``, among the clips asked for) is refused a placement that
    clip's field would refuse (:func:`clip_placement.placement_refusal`: a
    GPU other than the first, float32, a library other than CuPy, a host in
    a node's own lane), before it asks the GPU anything or draws a clip, a
    schematic one included. A run whose clips all step on NumPy is not: no
    field of theirs reads the placement. The figures step their engines
    wherever ``PHONOMETRY_COMPUTE`` says. A GPU budget given by hand to a
    pool of every clip is refused too (:func:`_budget_by_hand`).
    """
    if args.force:
        return _FORCE_GOES_WITH
    if not (args.animations or args.do_all):
        return None
    refusal = None
    if any(
        _ANIM_DEVICES.get(clip, "cpu") != "cpu" for clip in args.anim or _ANIMATIONS
    ):
        refusal = clip_placement.placement_refusal(placement)
    if refusal is None and _budget_by_hand(args, placement, jobs):
        refusal = (
            f"{clip_placement.GPU_BYTES_ENV} is one lane's budget, as a node gives "
            "each of its lanes; with no budget, a render of every clip on this "
            "machine's GPU divides what it has free itself, two clips at a time: "
            f"unset {clip_placement.GPU_BYTES_ENV}, or render one clip at a time "
            "(--anim, or --jobs 1)"
        )
    return refusal


def _budget_by_hand(args: argparse.Namespace, placement: Compute, jobs: int) -> bool:
    """Whether a lane's GPU budget was given by hand to a pool of every clip on this machine's GPU.

    Such a run would take the plain pool of :func:`_dispatch_clips`, with
    no two-lane cap, no NVENC slots and no clip held back to run alone, and
    a lane's budget cannot hold a pool of workers to anything; so it is
    refused rather than read another way. A node's lane (a scratch
    directory) keeps the budget its node gave it, one clip at a time keeps
    one given by hand (it is the whole of what that clip may hold), and a
    run with no GPU named never uses one.
    """
    return (
        placement.device == "cupy"
        and args.scratch_dir is None
        and not args.anim
        and jobs > 1
        and bool(os.environ.get(clip_placement.GPU_BYTES_ENV, "").strip())
    )


def _placement_of_run(
    parser: argparse.ArgumentParser, args: argparse.Namespace, jobs: int
) -> Compute:
    """:func:`_placement`, or a stop naming what does not go with it.

    :raises SystemExit: through :meth:`argparse.ArgumentParser.error` when
        ``PHONOMETRY_COMPUTE`` does not parse, when a host there comes with
        anything but ``--animations``, with ``--jobs`` or in float32, when
        ``--force`` comes without a host, when the clips this run draws here
        could not step on the placement, or when a GPU budget given by hand
        comes with a pool of every clip on this machine's GPU.
    """
    try:
        placement = _placement()
    except ValueError as exc:
        parser.error(str(exc))
    if _node_run(args, placement):
        refusal = _node_run_refusal(args, placement)
    else:
        refusal = _local_run_refusal(args, placement, jobs)
    if refusal is not None:
        parser.error(refusal)
    return placement


def _send_to_a_node(
    parser: argparse.ArgumentParser, args: argparse.Namespace, placement: Compute
) -> None:
    """With a host in ``PHONOMETRY_COMPUTE``, render the clips on that node and end the run.

    The node asks its own ffmpeg before it renders, never this machine's, so
    this comes before :func:`_require_a_clip_encoder`. A render into a
    scratch directory is a node's own, and is rendered where it runs
    (:func:`_node_run`); what a node run takes was checked with the
    placement (:func:`_placement_of_run`), and the clips asked for with the
    arguments (:func:`_check_arguments`). What stops the node run is named
    in one line: a host the hosts file does not name, or a hosts file that
    does not parse, both looked up before the run (:func:`_require_a_host`);
    a checkout with changes or a node that refuses the job (a
    ``RuntimeError``); no ``ssh``, no assets checkout or no engine digests
    (a ``FileNotFoundError``); an archive over the node's limit, an
    ``engine-digests.json`` that does not hold the engines' digests or a
    frame of the node's the run did not ask for (a
    ``clip_transport.NodeRunError``, a ``RuntimeError``, as the node run
    documents them). The node run's ``ValueError`` is for what was checked
    before it (an unknown clip or encoder, a float32 placement, a missing
    host), so one that comes out of it keeps its traceback, as any other
    error of the run does.

    :raises SystemExit: with the node run's status when it ends; through
        :meth:`argparse.ArgumentParser.error` with what stopped the node run.
    :raises OSError: when a clip's files cannot be written.
    :raises tarfile.TarError: when the archive sent does not unpack here.
    :raises subprocess.CalledProcessError: when this is not a checkout.
    :raises subprocess.TimeoutExpired: when git does not answer in time.
    """
    if not _node_run(args, placement):
        return
    import clip_transport

    _require_a_host(parser, placement)
    encoder = args.clip_encoder or clip_transport.default_encoder(placement)
    try:
        status = clip_transport.main_on_host(
            placement,
            requested=args.anim,
            force=args.force,
            audit_only=args.audit_only,
            encoder=encoder,
        )
    except (RuntimeError, FileNotFoundError) as exc:
        parser.error(str(exc))
    raise SystemExit(status)


def _stamps_clips(args: argparse.Namespace, placement: Compute) -> bool:
    """Whether this run fingerprints clips to stamp them.

    A render here into the published clips and the posters re-extracted
    from them stamp what they write; a node run fingerprints the archive it
    sends and stamps what comes back. An audit here, a node's lane (a
    scratch directory) and the figures stamp nothing.
    """
    if _node_run(args, placement):
        return True
    renders = (args.animations or args.do_all) and not args.audit_only
    return (renders or args.posters) and args.scratch_dir is None


def _require_engine_digests(
    parser: argparse.ArgumentParser, args: argparse.Namespace, placement: Compute
) -> None:
    """Stop a run that stamps clips when ``engine-digests.json`` cannot stamp a field clip.

    A field clip's fingerprint holds the engines' digests
    (:func:`animation_fingerprint.engine_digest`), and the stamp is taken
    after the render: a digest file that is missing or holds no digests is
    named in one line before anything runs, not after an hour of fields.

    :raises SystemExit: through :meth:`argparse.ArgumentParser.error`,
        naming the file and ``make engine-digests``.
    """
    if not _stamps_clips(args, placement):
        return
    import animation_fingerprint

    try:
        animation_fingerprint.engine_digest(_REPO_ROOT)
    except (FileNotFoundError, ValueError) as exc:
        parser.error(str(exc))


def _require_a_host(parser: argparse.ArgumentParser, placement: Compute) -> None:
    """Stop a node run whose host the hosts file does not name, before anything is archived.

    :raises SystemExit: through :meth:`argparse.ArgumentParser.error` for a
        host the hosts file does not name, no hosts file, or a hosts file
        that cannot be read or does not parse.
    """
    import clip_link

    host = str(placement.host)
    try:
        clip_link.host_entry(host)
    except KeyError as exc:
        # A KeyError prints its key quoted; the message is the key itself.
        parser.error(str(exc.args[0]) if exc.args else f"no host {host!r}")
    except ValueError as exc:
        parser.error(str(exc))


def _lane_env_here(free_gpu: int, available: int | None, *, alone: bool) -> None:
    """Give the render's workers a lane's budgets and the NVENC slots, as a node's lanes get them."""
    os.environ[clip_placement.GPU_BYTES_ENV] = str(
        clip_placement.gpu_budget(free_gpu, alone=alone)
    )
    if available is not None:
        os.environ[clip_placement.HOST_BYTES_ENV] = str(
            clip_placement.host_share(available, alone=alone)
        )
    if os.name == "posix":
        os.environ.setdefault(
            encode_slots.SLOTS_ENV,
            f"{encode_slots.shared_directory()}:{encode_slots.NVENC_SESSIONS}",
        )


def _split_for_gpu_here(
    clips: list[str], free_gpu: int, available: int | None
) -> tuple[list[str], list[str]]:
    """The clips that share this machine's GPU two at a time, and those that run alone.

    :raises ValueError: naming every clip whose recorded needs do not fit even alone.
    """
    shared: list[str] = []
    alone: list[str] = []
    reasons: list[str] = []
    for clip in clips:
        runs_alone, why = clip_placement.lane_fit(
            clip,
            _ANIM_DEVICES.get(clip, "cpu"),
            gpu_need=_ANIM_GPU_BYTES.get(clip, 0),
            host_need=_ANIM_HOST_BYTES.get(clip, 0),
            free_gpu=free_gpu,
            available=available,
        )
        reasons.extend(why)
        (alone if runs_alone else shared).append(clip)
    if reasons:
        raise ValueError("; ".join(reasons))
    return shared, alone


def _unreadable_gpu(index: int, exc: subprocess.SubprocessError | OSError) -> str:
    """Why the free memory of GPU *index* could not be read, in CuPy's last words.

    A probe that could not even start (no memory left to fork it) has no
    words of its own, and its error stands in for them.
    """
    # A probe that timed out keeps its output as bytes, whatever it was asked.
    said = getattr(exc, "stderr", None) or b""
    text = said.decode("utf-8", "replace") if isinstance(said, bytes) else str(said)
    lines = text.strip().splitlines()
    return (
        f"the free memory of GPU {index} could not be read through CuPy: "
        f"{lines[-1] if lines else exc}"
    )


class _Lanes(NamedTuple):
    """This machine's GPU and RAM divided between a run's clips, as a node divides its own."""

    #: The bytes free on the GPU when the run asked.
    free_gpu: int
    #: The bytes of RAM the run may hold; None off Linux.
    available: int | None
    #: The clips that share the GPU two at a time, a lane's share each.
    shared: list[str]
    #: The clips that need more than a lane's share, rendered after them alone.
    alone: list[str]


#: The frames a fallback warning skips, so it points at the run's caller.
_FIGURES_PREFIX = f"{__file__.rsplit(os.sep, 1)[0]}{os.sep}"


def _without_the_gpu(
    parser: argparse.ArgumentParser, placement: Compute, reason: str
) -> None:
    """Render the clips on NumPy when *placement* may fall back; stop the run with *reason* otherwise.

    As an engine falls back: with a warning that says why, and on NumPy in
    every worker (``PHONOMETRY_COMPUTE`` is ``cpu`` from here on), with no
    lane budget, since nothing steps on the GPU.

    :raises SystemExit: through :meth:`argparse.ArgumentParser.error`, with
        *reason*, when the placement does not fall back.
    :warns ComputeFallbackWarning: when it does, with *reason*.
    """
    if not placement.fallback:
        parser.error(reason)
    warnings.warn(
        f"{reason}; rendering the clips on NumPy instead (fallback)",
        ComputeFallbackWarning,
        skip_file_prefixes=(_FIGURES_PREFIX,),
    )
    os.environ["PHONOMETRY_COMPUTE"] = "cpu"


def _gpu_lanes_here(
    parser: argparse.ArgumentParser, clips: list[str], placement: Compute
) -> _Lanes | None:
    """What this machine's GPU and RAM have free, the clips that share them and those that run alone.

    Asked before any field is computed, so a GPU whose free memory cannot be
    read (a probe that fails, hangs or cannot start), RAM that cannot be
    read (a memory file this run may not read, or one, or
    ``PHONOMETRY_CLIP_HOST_BYTES``, that holds no count), or a clip that
    does not fit even alone, stops the run first. A placement that may fall
    back (``cupy,fallback``) renders on NumPy instead where CuPy does not
    work here: it does not import, CUDA refuses the GPU (the probe fails),
    or the probe answers no count; None says so (:func:`_without_the_gpu`).
    A probe that hangs or cannot start says nothing about CuPy, and stops
    the run whatever the placement.

    :raises SystemExit: through :meth:`argparse.ArgumentParser.error`, with
        the reason, in each case.
    :warns ComputeFallbackWarning: for a CuPy that does not work here, when
        the placement may fall back.
    """
    try:
        free_gpu = clip_placement.free_gpu_bytes(placement.device_index)
    except subprocess.CalledProcessError as exc:
        _without_the_gpu(
            parser, placement, _unreadable_gpu(placement.device_index, exc)
        )
        return None
    except (subprocess.TimeoutExpired, OSError) as exc:
        parser.error(_unreadable_gpu(placement.device_index, exc))
    except ValueError as exc:
        _without_the_gpu(parser, placement, str(exc))
        return None
    try:
        available = clip_placement.host_bytes()
    except (OSError, ValueError) as exc:
        parser.error(f"the RAM free here could not be read: {exc}")
    try:
        shared, alone = _split_for_gpu_here(clips, free_gpu, available)
    except ValueError as exc:
        parser.error(str(exc))
    return _Lanes(free_gpu, available, shared, alone)


def _gpu_here(placement: Compute, args: argparse.Namespace) -> bool:
    """Whether this run divides this machine's GPU between its clips itself, as a node does.

    Only with CuPy named here and no budget given. A node's lane renders
    into a scratch directory with the share of the GPU its node gave it
    (``PHONOMETRY_CLIP_GPU_BYTES``), or none for a clip that steps on NumPy;
    it keeps what it was given and asks the GPU nothing more, as does a run
    of one clip at a time given a budget by hand (a pool of every clip given
    one is refused, :func:`_budget_by_hand`).
    """
    return (
        placement.host is None
        and placement.device == "cupy"
        and args.scratch_dir is None
        and not os.environ.get(clip_placement.GPU_BYTES_ENV, "").strip()
    )


def _clip_lanes(
    parser: argparse.ArgumentParser, args: argparse.Namespace, placement: Compute
) -> _Lanes | None:
    """This machine's GPU divided between the clips asked for, when the run divides it itself.

    None where it does not (:func:`_gpu_here`): no GPU named here, a node's
    lane, a budget given by hand; and where CuPy does not work here (it does
    not import, CUDA refuses the GPU, or the probe answers no count) and the
    placement falls back to NumPy.

    :raises SystemExit: through :meth:`argparse.ArgumentParser.error`, before
        any field is computed, for a clip that does not fit even alone, or a
        GPU or RAM whose free memory cannot be read.
    :warns ComputeFallbackWarning: where CuPy does not work here (it does
        not import, CUDA refuses the GPU, or the probe answers no count), when
        the placement may fall back.
    """
    if not _gpu_here(placement, args):
        return None
    return _gpu_lanes_here(parser, list(args.anim or _ANIMATIONS), placement)


def _run_line(args: argparse.Namespace, what: str, out_dir: str) -> str:
    """The log line a pool of clips starts with: an audit inspects, a render generates."""
    if args.audit_only:
        return f"--- Inspecting the frames ({what}), findings into {out_dir} ---"
    return f"--- Generating animations ({what}) into {out_dir} ---"


def _render_on_gpu_here(
    args: argparse.Namespace, out_dir: str, jobs: int, lanes: _Lanes
) -> None:
    """Render every clip on this machine's GPU under a node's rules.

    At most two clips at a time (``clip_placement.LANES``), each worker's CuPy
    pool held to a lane's share of what the GPU has free now and its RAM to a
    lane's share of what is available, the NVENC sessions shared through
    ``encode_slots``; a clip whose recorded needs do not fit a lane's share
    renders after them, one at a time, with all of it.

    The log says what runs: the clips that share the GPU and how many at a
    time, and how many run alone after them, never the workers asked for;
    in an audit-only run, that they are inspected (:func:`_run_line`).

    :raises RuntimeError: when a clip fails to render on the pool; a clip
        that runs alone raises what its render raises.
    """
    at_once = min(jobs, clip_placement.LANES)
    after = f", then {len(lanes.alone)} alone" if lanes.alone else ""
    what = f"{len(lanes.shared)} clips x 4 variants, {at_once} at a time on the GPU"
    print(_run_line(args, what + after, out_dir))
    if lanes.shared:
        _lane_env_here(lanes.free_gpu, lanes.available, alone=False)
        _generate_animations_parallel(out_dir, lanes.shared, at_once)
    if lanes.alone:
        _lane_env_here(lanes.free_gpu, lanes.available, alone=True)
        generate_animations(out_dir, lanes.alone, variants=True)


def _dispatch_clips(
    args: argparse.Namespace, out_dir: str, jobs: int, lanes: _Lanes | None
) -> None:
    """Walk the clips asked for into *out_dir*: one at a time, or on a process pool.

    A targeted re-render (``--anim``) and an explicit ``--jobs 1`` walk the
    clips one at a time: each clip's field is simulated once and its four
    language/theme variants then render off that single computation (see
    :func:`_render_anim_variants`). With *lanes*, this machine's GPU divided
    as a node divides its own, one clip at a time has all of what the GPU
    has free, and a pool renders as a node does (:func:`_render_on_gpu_here`).
    A scratch run's renders stamp nothing. A render and an audit-only run
    both walk the clips here.

    :raises RuntimeError: when a clip fails to render on the pool.
    """
    stamp = args.scratch_dir is None
    if args.anim or jobs == 1:
        if lanes is not None:
            _lane_env_here(lanes.free_gpu, lanes.available, alone=True)
        generate_animations(out_dir, args.anim, variants=True, stamp=stamp)
        return
    if lanes is not None:
        _render_on_gpu_here(args, out_dir, jobs, lanes)
        return
    clips = list(_ANIMATIONS)
    print(_run_line(args, f"{len(clips)} clips x 4 variants, {jobs} jobs", out_dir))
    _generate_animations_parallel(out_dir, clips, jobs, stamp=stamp)


def _render_clips(
    parser: argparse.ArgumentParser,
    args: argparse.Namespace,
    clip_dir: str,
    jobs: int,
    placement: Compute,
) -> None:
    """Render the clips here into *clip_dir* (:func:`_dispatch_clips`).

    On this machine's GPU (``PHONOMETRY_COMPUTE=cupy``) the run divides the
    GPU as a node does (:func:`_clip_lanes`); a node's lane keeps the budget
    its node gave it (:func:`_gpu_here`). The clips asked for, ffmpeg and
    the encoder were checked before this is called
    (:func:`_check_arguments`, :func:`_require_a_clip_encoder`), so the GPU
    is asked what it has free only once nothing else can stop the run.

    :raises SystemExit: through :meth:`argparse.ArgumentParser.error`, before
        any field is computed, when a clip does not fit this machine's GPU
        even alone or its free memory cannot be read.
    :raises RuntimeError: when a clip fails to render on the pool.
    :warns ComputeFallbackWarning: where CuPy does not work here (it does
        not import, CUDA refuses the GPU, or the probe answers no count) and
        the placement falls back, so the clips render on NumPy.
    """
    _dispatch_clips(args, clip_dir, jobs, _clip_lanes(parser, args, placement))


def _parser() -> argparse.ArgumentParser:
    """The command line of :func:`main`."""
    import animation_fingerprint

    parser = argparse.ArgumentParser(
        description="Regenerate the documentation figures (and animations) "
        "in all four language x theme variants."
    )
    parser.add_argument(
        "--animations",
        action="store_true",
        help="render only the Tier-1 animation clips (slow ffmpeg encoding, "
        "kept out of the default figure run)",
    )
    parser.add_argument(
        "--posters",
        action="store_true",
        help="re-extract only the animation poster stills from the "
        "already-rendered WebM files (no clip re-encoding)",
    )
    parser.add_argument(
        "--anim",
        action="append",
        default=None,
        metavar="NAME",
        help="with --animations, render only this clip (repeatable; use "
        "the output stem, e.g. --anim anim_schroeder)",
    )
    parser.add_argument(
        "--clip-encoder",
        choices=animation_fingerprint.CLIP_ENCODERS,
        default=None,
        help="with --animations, the ffmpeg encoder that writes each WebM: "
        "libsvtav1 (a CPU; the default here) or av1_nvenc (an NVIDIA GPU)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="with --animations and a host in PHONOMETRY_COMPUTE, render the "
        "clips that are fresh too (by default a node run renders only the stale ones)",
    )
    parser.add_argument(
        "--audit-only",
        action="store_true",
        help="with --animations, draw every frame of each clip and hold it to "
        "the figure gates (scripts/clip_frame_audit.py) without encoding, "
        "stamping or publishing anything; exit 1 on any finding",
    )
    parser.add_argument(
        "--all",
        dest="do_all",
        action="store_true",
        help="render both the figures and the animations",
    )
    parser.add_argument(
        "--jobs",
        type=int,
        default=None,
        metavar="N",
        help="worker processes for the figures (default: cores minus two, "
        "capped at 8; 1 renders sequentially in-process)",
    )
    parser.add_argument(
        "--figure",
        action="append",
        default=None,
        metavar="NAME",
        help="render only this figure (repeatable; the generate_ prefix is "
        "optional, e.g. --figure loudness_models_comparison)",
    )
    parser.add_argument(
        "--scratch-dir",
        type=Path,
        default=None,
        metavar="DIR",
        help="with --animations, write the clips into DIR/clips and the audit "
        "findings into DIR/audit, without the assets checkout and without "
        "stamping a fingerprint (how a render node works); an audit-only run "
        "empties DIR/audit first",
    )
    return parser


def _render_figures(img_dir: str, names: list[str] | None, jobs: int) -> None:
    """Render the figures *names* (every figure by default) in all four variants.

    ``jobs`` 1 renders them one variant after another in this process;
    otherwise they go to a ``jobs``-wide process pool. *img_dir* is made
    here, when there is a figure to write into it.
    """
    funcs = _select_figures(names)
    Path(img_dir).mkdir(parents=True, exist_ok=True)
    if jobs == 1:
        for lang, dark in _VARIANTS:
            set_lang(lang)
            set_theme(dark=dark)
            print(
                f"--- Generating {lang} {'dark' if dark else 'light'} theme figures ---"
            )
            for func in funcs:
                func(img_dir)
    else:
        print(f"--- Generating figures ({len(funcs)} x 4 variants, {jobs} jobs) ---")
        _generate_figures_parallel(img_dir, funcs, jobs)


def main(argv: list[str] | None = None) -> None:
    """CLI entry point: figures by default, clips behind ``--animations``.

    :raises SystemExit: through :meth:`argparse.ArgumentParser.error` for
        arguments that do not go together, an unknown clip, a
        ``PHONOMETRY_COMPUTE`` that does not parse or that the clips cannot
        step on, a GPU budget given by hand to a pool of every clip, an
        ``engine-digests.json`` that cannot stamp a field clip, an encoder
        that cannot write the clips, no ffmpeg on ``PATH``, or a clip that
        cannot fit this machine's GPU; with the status of a node run or an
        audit-only run when it ends.
    :raises RuntimeError: when a clip fails to render.
    :raises FileNotFoundError: when the run writes clips, names no scratch
        directory, and the clips directory is not inside an assets checkout.
    :warns ComputeFallbackWarning: where CuPy does not work on this machine
        (it does not import, CUDA refuses the GPU, or the probe answers no
        count) and ``PHONOMETRY_COMPUTE`` falls back, so the clips render on
        NumPy.
    """
    parser = _parser()
    args = parser.parse_args(argv)
    _name_clip_encoder(args.clip_encoder)
    _check_arguments(parser, args)

    do_figs = not (args.animations or args.posters) or args.do_all
    do_anim = args.animations or args.do_all

    jobs = args.jobs if args.jobs is not None else _default_jobs()
    placement = _placement_of_run(parser, args, jobs)
    _require_engine_digests(parser, args, placement)
    _send_to_a_node(parser, args, placement)
    _require_a_clip_encoder(parser, args)

    if args.audit_only:
        _audit_animations(parser, args, jobs, placement)
        return
    clip_dir = _clips_directory(_scratch(args, "clips"), needed=do_anim or args.posters)
    if args.posters and not do_anim:
        print(f"--- Re-extracting animation posters into {clip_dir} ---")
        generate_posters(clip_dir)

    if do_figs:
        _render_figures(".github/images", args.figure, jobs)

    if do_anim:
        _render_clips(parser, args, clip_dir, jobs, placement)

    print("Graphics generated successfully.")


if __name__ == "__main__":
    main()
