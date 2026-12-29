# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/).

## [Unreleased]

This release changes how a measured impulse response is analysed in frequency
bands. Decay times are read with the time-reversal technique of ISO 3382,
which is reliable down to B T > 4 where the forward analysis of earlier
versions needed B T > 16, and the energy ratios follow ISO 3382-1:2009, A.3.4:
the start of the direct sound is found once, on the broadband response, and
each time window is cut before it is filtered. No name was removed or renamed.

Some numbers change. Recompute anything read in a band below about 500 Hz or
from a short decay, any insertion loss of
`barrier_insertion_loss(method="exact")`, any level of
`atmospheric_parabolic_equation`, any loss below 500 Hz of a rectangular duct
whose perimeter over area is 3 ft^-1 or more, any level of
`fan_sound_power(model="ashrae")` at a static pressure other than 249 Pa,
any level or contour flown from an aerodrome for an aircraft whose NPD power
is a percent of thrust, any `ship_source_spectrum(model="wales-heitmeyer")` taken
without `frequencies`, any loudness of `loudness_ecma`, any response of
`impulse_response` outside the range of its reference, any measure of `room`
read from the result of `impulse_response` and any level of the rotorcraft
chain, whose `atmospheric_method` now defaults to `"sae"`; the
upgrading guide lists every one with its size.

- T20 and T30 from `room_parameters`: lower wherever B T is under 16. A damped
  mode with B T = 5 read T20 up to 63 % long in an octave band and up to 30 %
  long in a one-third-octave band, depending on the phase it starts with, and
  now reads within 1.2 %; with B T = 16 the two analyses agree within 1.2 %.
- EDT: no longer stretched by the band filter at low frequencies (41 % to
  65 % long at B T = 8 in an octave band before, depending on the phase the
  mode starts with, within 2 % now), and up to 4.6 % higher in the
  one-third-octave bands of a measured chapel with a 4 s decay.
- C50, C80 and D50: higher at low frequencies, by 1.5 dB (C50) and 0.95 dB
  (C80) in the 100 Hz one-third-octave band of that chapel, and by about 9 dB
  (C80) in the same band of decaying noise with T = 0.3 s, which read 9.1 dB
  low in the mean of 10 000 records taken in decibels and now reads 0.06 dB
  low, with a standard error of 0.05 dB; one record scatters by about 5 dB in
  both versions.
- Ts: shorter by the delay of the band filter, 28 ms in the 100 Hz
  one-third-octave band of the chapel, 16 ms at 250 Hz and 4 ms at 1 kHz.
  Decaying noise with T = 1 s reads it 6 ms long in the 100 Hz one-third
  octave and 4 ms long in the 63 Hz octave, in the mean of 10 000 records,
  where it read 35 ms and 19 ms long.
- `stage_support`: on synthetic platform responses ST_Early falls by 1.3 dB in
  the 250 Hz octave band and by 8.8 dB at 125 Hz, to within 1 dB of the closed
  form. `late_lateral_sound_level` falls by 1.2 dB at 63 Hz and 0.4 dB at
  125 Hz; the cosine-weighted lateral fraction falls from 0.22 to 0.14 at
  125 Hz. `sound_strength` moves by 0.002 dB when its reference is long enough
  and no longer depends on the length of a reference that stands clear of its
  noise when it is not. With stationary noise 50 dB under the direct sound,
  ST_Late reads 0.9 dB to 1.1 dB lower from 500 Hz to 2 kHz, the noise of its
  900 ms window taken out.
- STI from `sti_from_impulse_response`: 0.0016 higher on the chapel. Decaying
  noise that starts at the first sample of its record reads 0.002 to 0.004
  lower in the mean of 20 records, for reverberation times from 0.125 s to
  4 s, and up to 0.019 lower in a single record. `stipa` moves according to
  the noise of the signal: on ideal loopbacks of `stipa_signal` with seeds 0
  to 19, by 0.026 down to 0.007 up at 5 s (0.005 down in the mean) and by
  0.010 down to 0.003 up at 10 s (0.001 down in the mean).
- Any measure of `room` on a record with a constant offset that ends in its
  background: the offset is taken off, and the record reads as it does
  without it. With an offset 40 dB under the peak of a 1 s decay, 4.1.0 read
  its broadband EDT 16.1 s, flagged valid, for 1.00 s.
- EDT, T20 and T30 of a record that holds no decay, such as bursts or a steady
  sound that stops: NaN, with a `RoomAcousticsWarning` that names the cause,
  where 4.1.0 read numbers and flagged them valid. A decay followed by a
  second sound, or gated above its background, reads NaN, with the same
  warning, only over the ranges that come within 10 dB of that sound or of
  the decay the record lacks. C50, C80, D50, Ts, `decay_curve` and the
  auditorium measures read the record's own integrals.
- Any measure of `room` read from the result of `impulse_response` itself:
  each band only as far as the recording holds what the reference played in
  it. A room of 1 s, a 6 s sweep, 1.6 s recorded after it and noise 30 dB
  under read T30 2.74 s at 4 kHz and 3.44 s at 8 kHz, flagged valid, and now
  reads every octave from 125 Hz to 8 kHz within 1.5 %. The array, a slice or
  a file read as before.
- C50, C80, D50 and Ts of a band that decays less than 15 dB before its noise
  floor or the end of the record: read from its samples, with no tail added.
  The 1 kHz octave of a 1 s decay cut 0.3 s after its direct sound read C80
  1.44 dB and Ts 131 ms in 4.1.0, for the 3.26 dB and 72 ms of the whole
  record, and reads 3.49 dB and 66 ms, for 3.28 dB and 71 ms.
- C50, C80, D50 and Ts of a band that shows no decay line and whose record
  shows it lies in its noise: read up to where it meets that noise, less its
  power. With white noise 30 dB under the peak of a measured chapel, the 4 kHz
  octave of two seeds in four read C80 -12.8 dB and -13.1 dB and Ts 4.72 s
  in 4.1.0, and reads 6.04 dB and 5.24 dB and 42 ms, for 4.25 dB and 67 ms
  without the noise. The lateral fraction and `stage_support` take that noise
  out of their windows too.
- EDT, C50, C80, D50, Ts and the auditorium measures of a band that holds too
  little beside the rest of the response, as above a source that plays no high
  frequencies: NaN, with a warning, where the cuts of their windows deliver more
  than half of what the band holds. In a band that decays Ts asks the cut at the
  start alone, where neither that one nor the step the record ends on delivers
  more than a tenth.
- A fractile of `hearing.age_threshold` and `hearing.htlan` past 80 years, at a
  frequency where the extrapolated spread is negative: NaN, with a warning,
  where 4.1.0 read the worst-hearing tenth of 90-year-old men at 8 kHz at
  73.4 dB for a median of 106.7 dB.
- The flags `edt_valid`, `t20_valid` and `t30_valid`, though no value: they
  read the decay range of the band, 35 dB for EDT and T20 and 45 dB for T30,
  and more in a narrow band, instead of the peak of the band over its noise.
  Those of T20 and T30 also ask that a straight line stand for the curve, with
  300 permille of non-linearity at most, and so does that of an EDT over twice
  a valid T20 of its band.

### Highlights

- **Decay times down to B T > 4.** `room_parameters` filters each band over
  the response reversed in time, the technique of ISO 3382-1:2009, 4.2.2.3 and
  of the NOTE to ISO 3382-2:2008, 7.3.
- **Windows before filters.** C50, C80, D50 and every auditorium measure
  cut their time windows on the broadband response, as A.3.4 asks, and Ts is
  the centre of gravity of its band with the delay of the filter taken out.
- **Any evaluation range.** `room.decay_time` reads a decay over the range
  another standard asks for.
- **Flags that test the filter too.** `t20_valid`, `t30_valid` and `edt_valid`
  hold a decay time to the limit of 7.3 as well as to the level its decay
  starts at over the background noise, 35 dB and for T30 45 dB (ISO
  3382-1:2009, 5.3.2).
- **An offset of the background is taken off.** A record that ends in its
  background has the constant offset of that background removed before any
  energy is measured.
- **No decay time where there is no decay.** A record of bursts or of a steady
  sound that stops reads its decay times as NaN, one of a decay with a second
  sound after it or of a gated decay those whose range comes within 10 dB of
  that sound or of the decay it lacks, and a warning names the cause.
- **Fifteen more defects of standards** are recorded in the errata registry.

### Added

- **`hearing.HearingThresholdWarning`**, the advisory of an age-related
  threshold past the ages ISO 7029:2017 specifies it for.
- **The decay range of each band, and whether the record only bounds it.**
  `RoomAcousticsResult` carries `decay_range`, how far the decay curve of T20
  and T30 starts over the background noise, `early_decay_range`, the same of
  the curve of EDT, and `decay_range_is_lower_bound`, true where the record
  ends before the band is seen to meet that noise. The two ranges are then
  taken over the most the noise can be, the mean of the last tenth of the
  record, and the band has at least that range where the record ends within the
  decay; where it ends past the point at which the band meets its noise, that
  mean is an estimate of few values and the range given can stand over the true
  one, by more than 3 dB in fewer than 1 of 100 such bands where the record
  ends with the decay line 5 dB under the noise and in 2 to 5 of 100 with it
  10 dB under; `DecayTimeResult` carries the first and the last. The fiche
  prints the range in a column of its own, R, as "≥ 47" where it is a bound,
  and says why where a band has none.
- **How much of a reading the cuts of its window deliver.**
  `RoomAcousticsResult` carries `edt_cut_share`, `c50_cut_share` (that of C50 and
  of D50), `c80_cut_share` and `ts_cut_share`, per band and against what the band
  holds of the response. A reading whose share is over 0.5 is NaN.
- **A decay time over any evaluation range.** `room.decay_time` evaluates the
  decay of an impulse response between two levels, for the 5 dB to 15 dB of
  ISO 10848-1:2017, 7.3.4, the −5 dB to −20 dB of ISO 17497-1 (with
  `integration_limit=-30.0`) and the first 10 dB or 15 dB of ISO 3741. It
  returns a `room.DecayTimeResult` with the times, the decay range, the
  dynamic range, the bandwidth, the non-linearity of each fit and one `valid`
  flag per band. The flag takes the B T > 4 of the time-reversal technique only over the ranges
  it was stated and measured for, from 5 dB down over 20 dB or more, and over
  10 dB or more in a one-third-octave band (ISO 10848-1:2017, 7.3.5); any
  other range is held to B T > 16. A range that starts 1 dB down read 46 %
  long on a damped mode at B T = 4.2 in an octave band.
- **The analysis of a decay is chosen by name.** `room_parameters`,
  `decay_curve` and `decay_time` take `decay_filtering`, `"time_reversed"` by
  default and `"forward"` for the traditional analysis
  (`room.DECAY_FILTERINGS` holds the two), and `onset_time_s`, the start of
  the direct sound, for a record where it cannot be found against the
  background.
- **The auditorium measures take the start of the direct sound.**
  `sound_pressure_exposure_level`, `sound_strength`,
  `early_lateral_energy_fraction`, `late_lateral_sound_level`,
  `interaural_cross_correlation` and `stage_support` take `onset_time_s`, the
  one start `room_parameters` takes, refused outside the record in the same
  words; without it the start is found as before and no value moves. It times
  the response of the hall, and with it the lateral record or both ears,
  because ISO 3382-1:2009 counts them from one t = 0. The free-field reference
  keeps the start found on it: `sound_pressure_exposure_level(reference_ir, fs,
  limits=..., fraction=..., onset_time_s=...)`, with the limits and fraction of
  the call, passed as `reference_level` gives it another. The
  `AuditoriumWarning` for a start that cannot be told from the background says
  which of the two to use, and a start that was given raises none. In the
  gallery of a measured chapel the authors' software counted J_LF of three
  positions from an arrival 14 ms to 19 ms after the start the library finds.
  From that arrival the library reads every third octave from 250 Hz to 5 kHz
  within one just-noticeable difference of theirs over 8, 28 and 24 degrees of
  the direction the null of the figure-of-eight points; from its own start no
  direction does, and the best leave 3, 4 and 3 bands beyond.
- **The curve the early decay time is fitted on.** `decay_curve` takes
  `quantity`: `"reverberation"`, the curve T20 and T30 come from, or
  `"early_decay"`, the curve of the response windowed from the start of the
  direct sound, which EDT comes from (`room.DECAY_CURVE_QUANTITIES`). The
  `DecayCurve` it returns carries `quantity` and `truncation_level`.
- **`RoomAcousticsResult` says what each decay time rests on.** It carries
  `truncation_level`, `bandwidth`, `early_decay_span`, `decay_filtering` and
  the non-linearity of each fit, `nonlinearity_edt`, `nonlinearity_t20` and
  `nonlinearity_t30` (ISO 3382-2:2008, Equation (B.3)).
- **`room.RoomAcousticsWarning`.** `room_parameters`, `decay_curve` and
  `decay_time` warn when the peak stands less than 35 dB above the noise
  before it, so that the start of the direct sound cannot be found.
  `room_parameters` and `decay_time` warn when a decay time is shorter than
  its band can resolve (7.3), naming the lowest band that fails. `room_parameters` alone warns when a band decays
  less than 30 dB before its noise floor or the end of the record, so that
  C, D and Ts rest on an extrapolated tail, and when no decay can be told
  from the background noise of a band, so that nothing is truncated there.
- **The limit of the time-reversal technique.**
  `room.min_reliable_reverberation_time(..., time_reversed=True)` returns
  B T > 4 and T > T_det/4, the limits of the NOTE to ISO 3382-2:2008, 7.3:
  45 ms in the 125 Hz octave band, where the forward limit is 180 ms.
- **A reverberation time its band filter cannot resolve is named.** The
  building functions that take a reverberation time with its bands
  (`airborne_insulation`, `impact_insulation`, `facade_insulation`,
  `standardized_max_impact_level`, `apply_low_frequency_procedure`,
  `rainfall_sound`, `service_equipment_level`) and those that take a
  structural reverberation time (`total_loss_factor`,
  `equivalent_absorption_length`, `vibration_reduction_index`,
  `plate_loss_factor`, `reception_plate_power`,
  `rainfall_reference_correction`) emit the new
  `building.ReverberationTimeWarning` when a value is at or under the lowest
  limit its standard gives, B T = 4 for a room and 70/(4 f) for a structure in
  a one-third-octave band (ISO 10848-1:2017, 7.3.5). The result is returned
  all the same.
- **The ISO 3382 fiche states how the decay was evaluated.** `.report()` of a
  `RoomAcousticsResult` prints the least-squares fit, as ISO 3382-2:2008,
  9.2 k) asks, the analysis technique with its B T limit (7.3), the noise
  subtracted before the truncation point, a non-linearity column for T20 and
  T30, and a letter beside each value that does not pass
  its flag: a for the decay range, b for a band too narrow for the decay.
- **Two figures on what a band filter does to a decay.** The room acoustics
  guide draws the error of T20 against B T for the two analyses, and the two
  parts of a windowed response filtered whole and apart.
- **Five entries in the errata registry**, in English and Spanish: Figures
  A.1 and A.2 of ISO 3382-2:2008, whose curves stand a factor of √2 below the
  equation they draw; Equation (C.3) of its Annex C, which counts with an m
  the annex never defines; G.4.3.7 of ISO 3741:2010, whose worst-case
  contribution the formula above it does not give; Formula (3) of
  ISO 10326-1:2016, where all four symbols carry the asterisk; and Clause 5.2
  against Table 3 of IEC 60534-8-3:2010 on where regime V opens.
- **Three entries on textbooks in the errata registry**, in English and
  Spanish: Long (2014), Table 7.1; Bies, Hansen and Howard (2017), Table 6.2;
  and Arau-Puchades (1999), Table 6.1, for the absorption coefficients that the
  other prints of their rows contradict.
- **The auditorium measures say when their start cannot be trusted.**
  `sound_strength`, `sound_pressure_exposure_level`,
  `early_lateral_energy_fraction`, `late_lateral_sound_level`,
  `stage_support` and `interaural_cross_correlation` emit an
  `AuditoriumWarning` that names the response whose peak stands less than
  35 dB above the noise before it, so that the start of its direct sound,
  which every window is counted from, cannot be told from the background.
  With the peak 32 dB over the noise the start was found 0.4 s early, J_LF at
  125 Hz read 0.22 where it is 0.37, and nothing was said.
- **The conformance report checks the decay analysis band by band.** Decay
  times, clarity, definition, centre time and the stage supports are held to
  closed forms in each band, the spread of T20 and T30 on decaying noise to
  Equations (4) and (5) of ISO 3382-1:2009, 7.1, and the STI to the Schroeder
  modulation transfer function of IEC 60268-16.
- **The conformance report reads measured rooms.** Eighteen rows compare the
  library with the values other people published for the recordings of the
  repository: EDT, T20, T30, C50, C80, D50, Ts, J_LF, J_LFC and the STI of the
  St. Nicholas Chapel of Aachen Cathedral, EDT, T20, C80 and D50 of two rooms of
  the BRAS benchmark, and T20 and T30 of seven rooms of the ACE corpus and of
  the stage of the Detmold Konzerthaus. Each row says how many cells it compares
  and how many lie within a figure taken from a standard as the yardstick: the
  just noticeable difference ISO 3382-1:2009, Table A.1 gives for an octave
  mean, asked of each one-third octave; the 5 % ISO 3382-2:2008, 4.3.4 assumes
  of a reverberation time by the precision method; or the 0.02 IEC 60268-16:2011,
  5.4 gives between repeated measurements of the STI. It names every other cell
  with what is known of its cause: of the 126 centre times of the chapel 95 are
  within 10 ms, and the other 31 are shorter here by the delay and the width of
  the band filter of the program that published them. The gallery positions of
  the chapel are counted from the start of the sound that program took, up to
  19 ms after the one the library finds, and each row gives both counts: C80
  agrees in 126 of 126 cells from the first and in 106 from the second. The
  published values are what another program read from the same recording, not
  values of a standard.
- **Ten more entries in the errata registry**, in English and Spanish: C.2 of
  ISO 9053-2:2020, which prints the corrected ratio of specific heats as
  1.307; Formula (5b) of EN 12354-1:2000 against its Annex H.3; Formula (163)
  of ECMA-418-2:2025, whose calibration factor leaves the fluctuation
  strength of the reference sound 0.42 % below the 1 vacil_HMS it defines;
  the mean audibility of Annex E, Step 3 of ISO/PAS 20065:2016 and the
  expanded uncertainties of its Table E.2, both shared with DIN 45681:2005-03;
  entries of Tables B.1 and B.2 of IEC 61094-2:2009 that the formulas do not
  give with the air of Table F.1; Example 5.14 of Bendat and Piersol, Random
  Data 4e, which prints e^-8 as 0.00033; the 4 kHz transmission loss of
  problem 4.16 of Norton and Karczub 2e; the lower bound of KB_FTr in C.8.3 of
  DIN 4150-2:1999-06, rounded twice; and three results of Tables C.7 and C.9
  of ISO 14257:2001 outside the rounding of their tables. Eight entries
  already there are amended.
- **The lateral measures say what to do with two lobes that differ.** The
  docstrings of `early_lateral_energy_fraction` and `late_lateral_sound_level`
  and the spatial impression guide say how to take out of J_LF, J_LFC and L_J
  what a real figure-of-eight microphone adds where one of its lobes is more
  sensitive than the other: measure in two orientations, 180 degrees apart with
  the null on the source, and average the fractions, or the energies of the
  levels. With lobes 3.5 dB apart whose mean gain is the calibrated one, 1.2
  and 0.8 of it, and all the lateral energy on one side, J_LF reads 44 % high
  or 36 % low in one orientation and 4 % high in the mean, and J_LFC 20 % high
  or low and then right. Where sounds of the two sides overlap in time the mean
  of J_LF still reads high, by more where the two cancel, and that of J_LFC can
  read high, never low, and they say by how much. The guide said that J_LF does
  not need the relative sensitivity of the two microphones, and now says that
  it does, as ISO 3382-1:2009, A.3.2 asks: a factor on the figure-of-eight
  alone scales it.
- **The lateral measures say how to take them from a B-format recording.**
  The docstrings of `early_lateral_energy_fraction`,
  `late_lateral_sound_level` and `sound_strength`, and the spatial
  impression guide, give the gains each first-order Ambisonic convention
  records (FuMa W 3 dB down, SN3D at unit gain, N3D dipoles at the square
  root of 3), how to steer the figure-of-eight from X, Y and Z so that its
  null points at the source, and what the channels read when they are passed
  as recorded: J_LF twice its value and J_LFC the square root of 2 times it
  in FuMa, three times and the square root of 3 times it in N3D, G 3.01 dB
  low from FuMa W and L_J 4.77 dB high from N3D dipoles.
- **The STIPA(IR) of an impulse response.** `STIResult.stipa_ir` reads, from
  the matrix `sti_from_impulse_response` returns, the index at the two
  modulation frequencies per octave band of STIPA, under the name IEC
  60268-16:2020, B.1 gives a STIPA derived by the indirect method. The
  standard limits its use to predicting the deviation between STIPA and full
  STI, so it stands beside `sti` in the result and has no function of its own;
  on a result of `stipa` it is `None`. The 6.25 Hz of the 2 kHz band, which is
  not among the fourteen frequencies of the full method, is read from the
  response at its own frequency.
- **A wall tie says when it was measured across another cavity.**
  `wall_tie_stiffness_per_area` and `wall_tie_coupling_loss_factor` take
  `cavity_width_m`, the width of the cavity the ties cross, and a named tie
  whose stiffness Hopkins (2007), Table A4 prints at another width brings a
  `BuildingPredictionWarning` with both widths and the sign of the error. The
  50 mm vertical twist in a 100 mm cavity between two leaves of 150 kg/m² puts
  the mass-spring-mass resonance at 283 Hz where the row measured at 100 mm
  puts it at 193 Hz, and nothing said so. The stiffness is the printed one
  either way, and a call without the width reads as before.
- **A noise-reducing valve trim is held to its own Mach number.** `ValveTrim`
  takes `trim_type`, `"standard"` or `"noise_reducing"`, and
  `valve_aerodynamic_noise` warns of an outlet or a pipe past Mach 0.2 for the
  second, the limit of IEC 60534-8-3:2010, Clause 1, published as
  `MACH_LIMIT_NOISE_REDUCING_TRIM`. Past 0.2 and up to 0.3 such a trim passed
  in silence, where NOTE 4 of 6.4 says that the errors may exceed 5 dB at 0.3.
  The default is `"standard"`, and no level moves.
- **`valve_aerodynamic_noise` holds the pipe to its Mach number too.** The table
  of IEC 60534-8-3:2010, Clause 1, limits the Mach number in the downstream pipe
  as well as at the valve outlet, and only the outlet was read: a pipe narrower
  than the outlet ran at Mach 0.42 in silence, against a limit of 0.3. A
  `ValveNoiseWarning` now names whichever of the two is past it. With an
  `expander` the limits are those of Clause 7, 1.0 at the outlet and 0.8 in the
  pipe, which were applied to the flow and not said. The message writes the Mach
  number with enough figures to tell it from the limit. No level moves.
- **A valve on a liquid line says when its x_Fz is an estimate.** `LiquidTrim`
  takes `incipient_ratio_source`, `"measured"` (the default) or
  `"calculated"`, and `valve_hydrodynamic_noise` warns where x_F lies within
  0.1 of a calculated one: IEC 60534-8-4:2005, Clause 1, leaves that range out
  of the 5 dB(A) it states. No level moves.

### Changed

- **A level read at powers far outside its NPD table says so.** ECAC Doc 29
  extrapolates a noise-power-distance table to any power, and its 5th edition
  asks users to be cautious where that takes the level more than 5 dB from the
  table (Vol. 2, section 4.2, p. 28). `npd_level`, `npd_curve`,
  `ANPNPDCurves.level`, and the `event_level` and `noise_contour` of `aircraft`
  and of the ANP database, extrapolated without a word: a table in percent of
  thrust read in pounds gave an event level of 1 396 dB. They now give an
  `aircraft.AirportNoiseWarning`, once per call, when the level returned is more
  than 5 dB from the one with every power held at the nearest end of the table.
  It names the aircraft and the unit of its table where they are known, the
  power, the range of the table and the decibels, and for a contour how many grid
  points moved and the furthest. A segment far outside its table that adds little
  to the event is not told of. No value moves. In the bundled database an SEL
  contour with the default arguments gives it for 55 aircraft and operations on a
  grid fine enough to settle the list, the arrivals of the piston types with a
  rollout at 1 000 rpm (up to 34 dB below) and of the DHC-8 (up to 28 dB below)
  before any other; the guide of the ANP database lists them. None is there for a
  thrust read at one pound per engine. An SEL contour or an `event_level` takes up
  to about a fifth longer for a flight wholly outside its table, and as long as
  before for one that stays near it.
- **`ship_source_spectrum(model="wales-heitmeyer")` answers the bands its model
  was fitted to.** Wales & Heitmeyer (2002, p. 1211) average 54 measured spectra
  from 30 Hz to 1200 Hz. Without `frequencies` the function gave the 36 decidecade
  bands from 10 Hz to 31.6 kHz of the other two models, and 20 of them lie outside
  that range: at 10 Hz it returned 194.1 dB re 1 uPa^2/Hz, 34.6 dB over RANDI and
  48.4 dB over JOMOPANS-ECHO for a ship of 100 m at 12 kt, and the band levels
  added up to 201.2 dB. It now gives the 16 bands from 31.6 Hz to 1 kHz, whose sum
  is 188.3 dB. Pass `frequencies` for any other band: the levels are those of
  before, and outside 30 Hz to 1200 Hz they come with the new
  `ShipTrafficNoiseWarning`.
- **Fits read outside their range say so.** Each of these returned an
  extrapolation in silence. No value changes, and a call inside the range gives
  no warning.
  - `fluids.sea_water_sound_speed`, and what calls it, gives a `FluidWarning`
    outside the temperature, the salinity and the depth or pressure of its
    equation: 0 to 40 degC, 0 to 40 and 1000 bar for `"unesco"`, 0 to 35 degC, 29
    to 43 and 1000 kg/cm2 for `"del_grosso"`, -2 to 30 degC, 25 to 40 and 8000 m
    for `"mackenzie"`, 0 to 35 degC, 0 to 45 and 1000 m for `"medwin"`. Sea water
    below 0 degC is outside the default and inside `"mackenzie"`.
  - `underwater.seawater_absorption`, and what calls it, gives a `FluidWarning`
    from 50 kHz up for `"thorp"` (39.8 dB/km at 200 kHz, where Francois-Garrison
    gives 54.5, and 43 for 125 at 500 kHz), and for the other two above 1 MHz or
    in water they do not cover: -2 to 30 degC, salinity 30 to 41 and 5000 m for
    `"francois-garrison"` (or, where every frequency is above 500 kHz, the
    fresher and deeper water of 0 to 30 degC, salinity 0 to 40 and 10 000 m),
    -6 to 35 degC, salinity 5 to 50, pH 7.7 to 8.3 and 7000 m for
    `"ainslie-mccolm"`.
  - `aircraft.attenuation_arp866a`, and what calls it, gives an
    `AtmosphericAbsorptionWarning` outside -10 to 40 degC or 10 % to 100 % of
    relative humidity, the tables of ISO 3891:1978, Annex A, as
    `band_attenuation_arp5534` already did outside its own.
    `emission.plant_sound_power` gives it when it is handed the weather, for any
    band from 63 Hz up.
  - The CNOSSOS-EU road functions give the new `RoadEmissionWarning` for a speed
    outside the range declared for the surface, by Table F-4 (50 km/h to 130 km/h
    for a one-layer porous asphalt) or by the caller's own row, for a vehicle
    category the row corrects.
  - `vibration.hav_vwf_lifetime_years` gives a `HumanVibrationWarning` for a
    lifetime outside the 1 to 10 years of ISO 5349-1:2001, C.3. The 12 years at
    the exposure action value of 2.5 m/s2 are one.
- **`valve_hydrodynamic_noise` warns of an inlet over 15 bar.** IEC
  60534-8-4:2005, Clause 1, validated the method on tests with water at inlet
  pressures of up to 15 bar, and neither the function nor the guide said it. A
  `ValveNoiseWarning` now does; the level is the same. The guides of both valve
  parts say what their standard was validated on and how far it is accurate.
- **A band read without its tail has a warning of its own.** Under 15 dB of
  decay C, D and Ts are read with no tail added, and that was said only where the
  lowest band under 30 dB was such a band. `room_parameters` now gives it beside
  the warning of a lower band that keeps its tail, and apart for two classes: the
  bands whose decay line met the noise, read less that noise, and those read to
  the end with nothing taken off, which can lack the rest of their decay or hold
  their noise. Each warning says what the readings not given would move C80 and
  Ts by: the one with the tail and, for the second class, the one with the power
  of the last tenth of the band taken off every sample. Neither is a bound on the
  error. No value moves.
- **The 30 dB warning of `sound_strength` names the band.** It says which is the
  lowest band that decays less than the 30 dB ISO 3382-1:2009, A.2.1 asks and how
  many there are. The docstring of `sound_pressure_exposure_level`, which gives
  no such warning because it reads a free-field response as well, says how far
  off a room response cut short can be.
- **The documentation says what a sweep of about 1 s from 20 Hz does to the
  broadband response.** It has no lower edge, and with noise that rises towards
  the low frequencies its broadband T20 can read long and valid: 3.58 s for
  1.00 s in the worst of 144 takes. The octaves from 63 Hz read right, and so
  does `method="farina"`.
- **`sti_from_impulse_response` warns of a response shorter than 1.6 s.** IEC
  60268-16:2011 (Edition 4), 6.2 b) and 8.3 a), asks for an impulse response
  of at least 1.6 s and of no less than half of the reverberation time. A
  response cut while it still decays reads high, 0.502 for 0.437 with a
  reverberation time of 2 s cut at 0.3 s, and nothing said so. It now comes
  with a `speech.STIWarning`, which does not matter if the response had
  already died out before the end of the record. The half of the
  reverberation time is for the caller to check, as the function does not know
  it. No value changes.
- **The documentation says what two functions leave to the caller.** `stoi`
  compares its two signals sample by sample and does not align them: on noise
  modulated at 4 Hz, a delay of 10 ms and nothing else takes 1.0 to 0.78, so
  speech convolved with a room response is advanced to its direct sound
  first. `impulse_response_delay` without a reference gives the strongest
  arrival, which in a room may be a reflection, and its page shows how to find
  the start of the direct sound, and when a click before the direct sound
  moves that start before it and `onset_time_s` has to give it.
- **The spectral division of `impulse_response` no longer enhances the noise
  outside the reference's range.** ISO 18233:2006, B.5, asks that the
  division not enhance the extraneous noise where the excitation has little
  energy, close to the boundary of the sweep range, and the division did:
  below the start of a sweep it raised the noise of the recording by up to
  54 dB over the strongest frequency. On a 15 s sweep from 20 Hz with brownian
  noise 60 dB under the recording, the broadband tail of the response read
  70.6 dB under its peak, where the Farina filter reads 123.4 dB, and takes of
  a 6 s or 15 s sweep with pink or 1/f² noise 20 dB to 30 dB under read a
  broadband T20 of 1.404 s or 3.145 s, flagged valid, for 0.997 s and 2.514 s,
  or nothing. Outside the reference's range the division now never divides by
  less than the least the reference plays inside it on that side: that tail
  reads 108.2 dB under the peak, and those takes within 0.6 % of their
  noise-free decay times. The range ends where the reference plays, beyond a
  frequency, less than a fraction of what it would play there had it gone on
  as it goes just inside, level or with the slope of the two octaves just
  inside, whichever leaves less; the fraction is the new keyword
  `edge_fraction` (default 0.05, `0` for the plain division, bit for bit). A
  fade and the skirt of a steep filter are edges; the emphasis slope of
  6.2.2.1 is not, however steep. What moves: the default sweep of
  `sweep_signal`, 20 Hz to 20 kHz in 6 s, loses 0.1 dB below 17 Hz and 3 dB
  above 19.05 kHz, its loopback peak goes from 0.8256 to 0.7988, and no
  one-third octave from 25 Hz to 16 kHz moves by 0.01 dB; the highest band of
  an exponential sweep that ends exactly on its upper edge reads low, 0.8 dB
  for a one-third octave and 0.3 dB for an octave, which one twelfth of an
  octave of margin avoids. What does not: white, pink and two-level noise and
  an MLS, but for the 0 Hz bin where they play next to nothing (an MLS always,
  a noise draw rarely), the end of a sweep that reaches 0 Hz or the Nyquist
  frequency with no fade, and sweeps with emphasis, however steep, whose covered one-third
  octaves move by 0.03 dB at most. A spectrum that bends as an edge does reads
  as one: a rise steeper than about 12 dB per octave that levels off inside
  the range, a fall steeper than about 18 dB per octave that starts inside it,
  as the skirt of a fourth-order filter does, and a step in level within a
  third of an octave, from about 13 dB, and from less when little of the range
  lies beyond it (7 dB with a third of an octave); `edge_fraction=0.02` reads
  rises of 18 dB and falls of 24 dB per octave, and no longer finds the fade
  of a sweep into the Nyquist frequency nor the lower edge of a sweep from
  20 Hz shorter than 2 s. A sweep of about 1 s from 20 Hz has no lower edge,
  and neither has one that fades in over several octaves, so the noise below
  their start is enhanced as before. `remove_dc=True`, a new keyword of both
  methods, subtracts the mean of the recording before deconvolving: an offset
  of 1 % of the peak left the 63 Hz octave of a 5 s sweep 57 dB of dynamic
  range and no T30, reads 91 dB with the new division alone and 133 dB with
  `remove_dc`, for 128 dB with no offset. It is off by default, since the mean
  of a recording is also what the system passes at 0 Hz.
- **The room functions read a deconvolved sweep only as far as it was
  recorded.** A linear deconvolution returns as many samples as were
  recorded, and past the lag `len(recorded) - len(reference) + 1` each band
  holds the response to a part of the reference only, scaled by the share of
  it the recording holds: of a sweep, a share that falls band after band, the
  highest first. ISO 18233:2006, B.2, has the recording run past the sweep
  until the reverberation has decayed under the noise floor, the gap after a
  long sweep holding the reverberation at the highest frequencies alone, and
  read whole the tail past it looks like a decay. The result of `impulse_response` now carries
  its `reference` and `n_recorded_samples`, and `decay_curve`,
  `room_parameters`, `decay_time`, the energy ratios and the measures of
  ISO 3382-1, Annex A, handed the result itself, read each band, filtered
  from the whole response, only as far as the recording holds nine tenths of
  what the reference played in it, and the broadband response only as far as
  the recording holds the whole reference. A room of 1 s, a 6 s sweep, 1.6 s
  recorded after it and noise 30 dB under read T30 2.74 s at 4 kHz and
  3.44 s at 8 kHz, flagged valid, and read every octave from 125 Hz to 8 kHz
  within 1.5 % of the room's; a recording stopped with the sweep keeps every
  octave from 125 Hz to 4 kHz within 1.3 %, and the one-third octaves from
  50 Hz to 10 kHz of the first take, noise 20 dB under, read within 3 % where
  the array read to its end gave 21 T30 over 5 % off, flagged valid. The record
  is judged as a whole on the part the recording holds whole if that part ends in its
  background, and is otherwise read as one decay, unless the whole record
  holds none (a steady sound, separate arrivals). A band whose decay has not
  met its background where it is read to has its line fitted down to there
  and continued past it, as ISO 3382-1, 5.3.3, continues a decay that ends
  before the noise: after a 1 s sweep, a room of 2 s and 0.3 s recorded after
  it, C50, C80, D50 and Ts read within one just-noticeable difference of the
  room's in every octave from 125 Hz to 8 kHz, where the array read Ts 114 ms
  at 8 kHz for 143 ms, and a band too short for a line is named by the
  advisory on C, D and Ts. Where the recording ran too short after the reference
  for the broadband response, or for any band, to read a decay time, a
  `RoomAcousticsWarning` says how long it ran; a window of `stage_support`,
  `interaural_cross_correlation` or `early_lateral_energy_fraction` that
  closes past where a band was recorded reads NaN there with an
  `AuditoriumWarning`, and so do `late_lateral_sound_level` and a window of
  `interaural_cross_correlation` that runs to the end where the band stops
  being recorded before the window opens: what the room gave from there on is
  unknown, not minus infinity. What does not move: `np.asarray(ir)`, `ir.ir`, a slice
  or a file, which carry the samples alone, and the results of
  `mls_impulse_response`, `golay_impulse_response` and `return_full=True`,
  which carry no reference. What is lost, and the tests declare: the EDT,
  T20 or T30 of a band whose decay, as far as the recording holds it, falls
  short of the range and of the 10 dB kept under the point it is read to,
  which the array read from the tail within 5 %, as the 8 kHz octave of a
  recording stopped soon after the sweep and, after a 1 s sweep stopped with
  its recording, the T20 of the octaves from 63 Hz to 250 Hz, the T30 of those
  of 125 Hz and 250 Hz and the EDT of those from 250 Hz to 1 kHz (the array read every octave above them
  7 % to 80 % short, flagged valid); the broadband decay times,
  EDT included, of a recording stopped less than the decay range after the
  sweep, and its C50, C80, D50 and Ts where it stops within a tenth of the
  reverberation time after it; and the decay times read after a reference that is no sweep, such as
  noise, from a recording that holds less than the whole decay after it. A later sound past the part the recording holds whole is not
  looked for, a known limit the tests hold: the bands read the decay before
  it, or both as one, where the array read the tail as a long decay.
- **Every row of the conformance report says how wide its window is and
  why.** Each row prints the range its value has to fall in, the share of it
  the row spends, as a figure and as a bar, and its basis: half a unit of the
  last digit the source prints, a tolerance a clause states, a closed form,
  a limit propagated from rounded printed inputs, the worst of so many
  printed cells, a simulation at the error of its method, a mask, a record,
  or a reference implementation, which the row names. Every limit is one of
  these; none is set to what a run measured. A closed form whose computation
  has no error of method is held to machine rounding, 32 times the spacing
  of doubles at the size of its operands, instead of a tolerance such as
  1e-12 that no derivation gives, and reads exact (machine rounding) with
  its value alone as the range; one with an error of method (a quadrature, a
  truncated series, a limit taken at a finite parameter, an estimator) states
  its bound and where the bound comes from. The report on the site shows the
  same in English and Spanish, and `docs/conformance.json` moves to schema 5,
  which carries the range, the basis with the bound of a closed form, the
  operand scale of an exact one, the number of cells a row judges at once
  and the source's spelling of a printed value.
- **A closed form with an error of method is held to the bound it states.**
  The row derives the size of that bound (the term a limit neglects, the next
  term of a series, the target of a quadrature, the stopping rule of a
  solver, the rounding of an FFT by Higham's Theorem 24.2) and is judged at
  that size plus machine rounding, so no tolerance stands beside a bound that
  says otherwise; the basis prints the size and its source, in Spanish on the
  Spanish site. Where the term a limit neglects has a closed form, the row
  keeps it and reads exact, and an estimate through a window, a filter or a
  model is a simulation. An exact row prints the closed-form value as its
  computed value too, as its range does.
- **Every example fiche says where it is explained.** The PDF examples of
  `.report()` named phonometry and gave no address, so one opened on its own led
  nowhere. Each links the guide that shows it at the foot of the page, and
  names phonometry as its author instead of "(anonymous)". The reports you
  print are as they were.
- **Decay times are read with the time-reversal technique.** `room_parameters`
  and `decay_curve` filtered each band forward. They now filter it in one pass
  over the response reversed in time, so the filter rings before each sound
  and not into its decay. A damped mode with B T = 4 read T20 up to 118 %
  long in an octave band and reads at most 3.7 % long, over the phases it can
  start with; `decay_filtering="forward"` gives the earlier analysis.
- **Time windows are cut before the band filter.** C50, C80 and D50, and
  `sound_strength`, `late_lateral_sound_level`,
  `early_lateral_energy_fraction`, `interaural_cross_correlation` and
  `stage_support`, cut their windows on the broadband response, counted from
  one start of the direct sound, and filter each part alone
  (ISO 3382-1:2009, A.3.4). Each band used to find its own start after its
  filter and split there, which counted the ringing of the filter as early or
  late sound. A direct sound and one reflection of half its pressure 100 ms
  later read C50 = 2.03 dB in the 100 Hz one-third-octave band and now read
  the 6.02 dB of the two impulses.
- **The centre time of a band is the centre of gravity of its energy.** Ts of
  Equation (A.13) of ISO 3382-1:2009 is read in each band as the first moment
  of the squared response filtered with the modulus of the filter's response
  and no phase, over its energy, counted from the start of the direct sound:
  the mean of the centres the filter gives run forward and run backward, with
  none of its delay. Two equal impulses read half the distance between them in
  every band, and a single one 0 ms. 4.1.0 read it on the filtered band, with
  the delay in it: two equal impulses 5 ms and 15 ms apart read 59.2 ms and
  59.8 ms in the 100 Hz one-third octave and now read 2.5 ms and 7.5 ms, and
  the 100 Hz and 125 Hz one-third octaves of a ChurchIR response
  (`SL_MC_OMNI_1`), the first 28 dB under its 400 Hz one, read 243.9 ms and
  311.7 ms and now read 200.1 ms and 282.5 ms, within 1 ms of an independent
  sixth-order Butterworth filter run both ways. A weak band whose arrivals
  nearly cancel can have its centre of gravity before the direct sound, and
  reads a negative Ts. The area under the early curve, from which EDT and the
  late energy of C50 and C80 are read, is not that centre of gravity: it
  counts every two samples at the time of the first and not midway between
  them, and gives 103.6 ms and 36.9 ms for those impulses and 245.1 ms and
  312.8 ms for those bands. Ten regression records of
  `tests/data/rir/snapshots.json` were frozen with that area, and Ts alone
  moves in them, each in its 100 Hz one-third octave unless another is named,
  and by less in the rest: `churchir/SL_MC_OMNI_1` from the 245.1 ms and
  312.8 ms above; `bras/CR1 door 1 orientation 04` from
  444.9 ms to 431.8 ms, where the independent filter reads 430.4 ms;
  `bras/CR1 door 3 orientation 02` from 226.0 ms to 219.1 ms;
  `openair/creswell crags pinhole` from 23.4 ms to 15.6 ms at 125 Hz;
  `detmold/S2R10 omni` from 92.9 ms to 88.3 ms; `openair/pl001 F2 W` from
  43.6 ms to 39.5 ms at 160 Hz; `openair/terrys warehouse omni` from 206.4 ms
  to 210.1 ms at 125 Hz; `air/stairway MLS` from 32.4 ms to 29.6 ms;
  `air/stairway sweep` from 32.4 ms to 29.6 ms; and `openair/theatre41 C02 W`
  from 57.9 ms to 59.4 ms at 200 Hz. Against the IRIS values of the St.
  Nicholas Chapel, whose filter of six poles leaves its delay in, the gap is
  now accounted for within one just noticeable difference in all 1104 bands of
  the 46 positions. With nothing added for that delay, 738 of them lie within
  one, where the area under the early curve put 753: 20 leave it and 5 enter,
  each named in `tests/room/test_rir_stnicholas_oracle.py`. Of the 324 bands of
  the six capsules of three Detmold stages against their sheet, 207 lie within
  one, where 197 did: 5 leave it and 15 enter, and one mean of the six capsules
  leaves it and three enter, named in `tests/room/test_rir_detmold_oracle.py`.
- **The start of the direct sound is found once.** It is the first sample
  within 20 dB of the maximum of the broadband response, for every band, and
  the windows open 1 ms before it. A record whose peak stands less than 35 dB
  above what precedes it brings a `RoomAcousticsWarning`.
- **The validity flags ask the level ISO 3382-1 asks.** Clause 5.3.2 asks for
  "a decay curve starting at least 35 dB above the background noise in the
  corresponding frequency band", and for "a level at least 45 dB above the
  background level" to measure T30. The flags asked 25 dB (EDT), 46 dB (T20)
  and 54 dB (T30) of the peak of the band over its noise, a level a strong
  direct sound lifts by 1 dB to 30 dB without adding to the decay. They now
  read `decay_range`, how far the start of the decay curve stands over the
  tail C it was compensated with (5.3.3, Equation (3)), and ask 35 dB for EDT
  and T20 and 45 dB for T30, which are also the 10 dB kept between a fit and
  its truncation. A band of low B T is asked for 10 lg(P/(B T)) more, with P =
  250 for T20 and 100 for T30, measured on this analysis so that the noise
  leaves 95 % of straight decays within the 5 % just noticeable difference; it
  comes to 45.4 dB, 51.4 dB and 37.2 dB for T20, T30 and EDT in the 100 Hz
  one-third octave with a decay of 1 s. No value changes, only its flag. A
  band whose curve carries no tail that is its noise (separate arrivals, a
  record that sounds again or stops) has no such range and is judged on the
  peak, with 35 dB, 46 dB and 54 dB.
  Over 2346 measured responses, read in octaves with each filtering of the
  decay and once in broadband, and 429 of them in one-third octaves with each
  filtering too, reading the decay range where the peak was read at 35 dB,
  46 dB and 54 dB takes the flag from 1200 EDT, 601 T20 and 339 T30, and gives
  it to 270 T20 and 394 T30. An EDT that loses its flag is kept, and is not
  thereby wrong: `edt_valid` asks the 35 dB that 5.3.2 asks of the curve, and
  the fit of the first 10 dB holds from about 30 dB in a wide band. Of the
  1200, 178 are one-third octaves and 1022 octaves and broadband. Of these, 684
  are of bands: 578 with 30 dB to 35 dB of `early_decay_range`, 443 of them
  with a product of bandwidth and EDT from 120, where 99 of 100 EDT of measured
  responses stayed within 5 % under added noise, and 135 under it, where 89 of
  100 did; and 92 with 25 dB to 30 dB (94 and 72 of 100). The other 338 are
  broadband, 145 with 30 dB to 35 dB and 180 with 25 dB to 30 dB, where the
  same responses gave 76 of 76 and 75 of 80 within 5 % and synthetic ones 95
  and 90 of 100. Such a value is reported with its range. The one-third octaves
  whose own value a deposit prints lose it in 24 readings within one just
  noticeable difference of that value (T20 of ACE 8, BRAS 3 and the St.
  Nicholas Chapel 3; T30 of ACE 6, the chapel 3 and Detmold 1) and gain it in
  35, all of the chapel. Against the one table OpenAIR prints for each space,
  in octaves, 33 EDT and three T30 within one lose it, their decay starting
  under the range asked, and 15 T30 within one gain it.
  `tests/data/rir/derived/decay_range_cells.json` lists the 708 readings of 114
  records whose flag turned, and `tests/room/test_rir_decay_range_cells.py`
  holds them.
  The regression records of `tests/data/rir/snapshots.json` keep every value
  and lose four flags, each by the decay range of its one-third octave:
  `air/stairway MLS` that of T20 at 100 Hz (44.4 dB, 46.4 dB asked) and of T30
  at 125 Hz and 160 Hz (49.6 dB of 49.8 dB and 47.6 dB of 49.1 dB), and
  `bras/CR1 door 1 orientation 04` that of EDT at 100 Hz (34.8 dB of 35 dB).
- **The validity flags also test the band filter.** Besides the decay range,
  `t20_valid` and `t30_valid` ask B T above the limit of the analysis
  (ISO 3382-2:2008, 7.3: 4 time-reversed, 16 forward), and `edt_valid` asks
  that `bandwidth` times six times `early_decay_span` exceed 16, so a band
  that passed on its range alone can now be marked unreliable.
- **The noise is subtracted before the truncation point.** The mean noise
  power of a band is taken off its squared response before the backward
  integration, which Clause 6 of ISO 3382-2 leaves open ("other algorithms").
  With it a flagged T20 at 35.5 dB of decay range moves by 0.4 % in the mean
  of 24 records of the 1 kHz octave band and a flagged T30 at 45.3 dB by 0.1 %.
- **A decay that does not reach its range gives NaN.** A decay time whose fit
  would end within 10 dB of the compensated tail is NaN and not valid. A unit
  impulse gives NaN in every band, where it gave the ring-down of the band
  filter (0.124 s in the 125 Hz octave band) marked as valid. A band whose
  response falls less than 0.5 dB between 5 dB under its smoothed peak and
  10 dB over its noise gets no decay line: T20 and T30 are NaN, and nothing
  is truncated or added there.
- **Digital silence after a record is left out.** Zeros appended to a
  response made its dynamic range infinite. They are ignored now, and the
  dynamic range is that of the record. They still say that the record was
  recorded whole: where at least 16 of them follow it, a band is taken to
  end in its background only when the record holds one before its direct
  sound, ends no more than 10 dB above it, and the band does too, or, with
  nothing before the direct sound, when the tail cut off at its noise lies
  more than 30 dB under its whole energy. The end of a window laid over a
  decay is not that background, and any other band holds the energy of its
  samples in C50, C80, D50, Ts and the auditorium measures, as it did in
  4.1.0, but for what the entry on digital silence after a record that ends over
  its background says; the decay times keep their truncation. A record trimmed
  at its direct
  sound, padded with zeros and ending in noise less than 30 dB under its decay
  keeps the noise of the whole record: with the noise 20 dB under the direct
  sound, about 1 dB of exposure level for 3 s of a 1.5 s decay, 2 dB for
  6 s, and 2 dB to 5 dB for 2 s to 6 s of a 0.5 s decay.
- **`decay_curve` of a band starts before the direct sound.** With the
  time-reversed analysis the curve starts six times the reciprocal of the
  bandwidth before the start of the direct sound, and its 0 dB is the whole
  energy of the band, so the level at time zero is below 0 dB: on 20 records
  of decaying noise with T = 1 s, by 0.2 dB to 3.1 dB in the 125 Hz octave
  band and by under 0.3 dB in the 1 kHz octave band.
- **`sound_strength` no longer depends on the length of its reference.** Every
  record is filtered with silence after it, so the band filter rings down
  inside the integral. A free-field reference cut 20 ms after its arrival read
  0.7 dB light at 125 Hz and one cut after 10 ms 11 dB light; both now give
  the value of a long reference to 0.01 dB, and the `AuditoriumWarning` about a
  response too short for its filter is gone. A band of the reference that
  stands less than 30 dB above its noise shows no decay to truncate: its mean
  noise power is taken out of the whole integral, and an `AuditoriumWarning`
  names `reference_ir`. A short pulse in white noise 45 dB under its peak
  read 1.7 dB high at 125 Hz from 0.5 s of record and 4.9 dB high from 2 s;
  the mean of 16 records now lands within 0.3 dB at either length, and one
  record still scatters by decibels.
- **Closed windows leave the noise out, as the clarity does.** `stage_support`
  takes the mean noise power of a band that meets its noise out of each of
  its three windows, and `early_lateral_energy_fraction` with
  `weighting="squared"` out of both of its windows, where both responses meet
  theirs. With stationary noise 50 dB under the direct sound, ST_Late read
  0.9 dB to 1.1 dB high from 500 Hz to 2 kHz and reads within 0.02 dB in the
  mean of 12 records. The cosine-weighted J_LFC is a sum of products of
  pressures, and nothing is taken out of it.
- **The octave bands of the STI are a pair that crosses 3 dB down.**
  `sti_from_impulse_response` and `stipa` analyse each band forward and
  backward with a pair of order 5 (order 6 in the 8 kHz band below about
  27 kHz) that is 3.01 dB down at the band edges and, at 48 kHz, 53.0 dB down
  at the adjacent centre it rejects least (the 8 kHz band at 4 kHz), as
  IEC 60268-16:2020, A.3.2 asks; the pair
  used before was 6 dB down at the edges. The exponential decays of C.3.3 come
  out within 0.0094 of their closed form.
- **The guides no longer call forward-backward filtering the technique of
  ISO 3382.** The room acoustics, stage support, filter bank and theory pages
  said that `zero_phase=True` was the filtering of the NOTE to
  ISO 3382-2:2008, 7.3. Two passes are another filter, 6.02 dB down at the
  band edges, which is outside the 5.3 dB that IEC 61260-1:2014, Table 1
  allows a class 1 filter there. `OctaveFilterBank.filter` keeps the option
  for band signals that must line up with the input.
- **The guide says what an EDT without its flag is worth, and names the decay
  range as Hak et al. do.** It called `dynamic_range` the impulse-to-noise
  ratio, INR; in Hak, Wenmaekers & van Luxemburg (2012) the INR is the decay
  range, and the peak over the noise is the peak-to-noise ratio, PNR. It tells
  an EDT the band filter cannot follow, which is not the room's, from one that
  only lacks range, and gives how often the second is right. "Fall back to EDT"
  now says where EDT keeps its flag: over the 2346 measured responses, in 633
  of 1130 bands of B T under 250 whose T20 lost its flag for want of range, and
  in none of 747 wider ones. The lower bound of a record that ends just past
  its noise is described as the estimate it is, where the guide gave the worst
  of eight draws, 3.4 dB, as the worst there is.
- **The published tables the measured responses are compared with are accounted
  for one by one.** The chain of the ITA-Toolbox gives the published values of
  three rooms of BRAS, and not of two as the guide said, and of three halls of
  Detmold the EDT, the T20 and all but a few T30, besides their C80 and Ts; the
  EDT of Detmold follows the order of that chain, which filters first and cuts
  afterwards, and with the windows cut first it moves by up to 18 just
  noticeable differences. OpenAIR's tables follow several methods and not one:
  a response at hand gives the C80 of 39 of its 57 tables, the EDT of 26 is
  counted in blocks of 10.67 ms (205 of their 208 octaves take the block in
  which the curve of the chain crosses -10 dB or the next), and that of four is
  the regression line of A.2.2, which `room_parameters` reads within one just
  noticeable difference in 28 of 32 octaves. The tests hold each of these, and
  the library against its own definition written apart from it.
- **The decay-range figure of the room acoustics guide draws what the noise
  still moves.** With the noise subtracted the bias it drew is gone, and the
  figure now shows the shift of a flagged T20 and T30 against the same record
  without noise, in the 1 kHz octave band and the 100 Hz one-third-octave
  band.
- **The analysis of many bands takes a little longer.** A 10 s response at
  48 kHz in 24 one-third-octave bands takes 1.19 s where it took 0.99 s; 3 s
  in eight octave bands take the same 0.19 s. Both use less memory.
- **A 1 kHz tone reads its own loudness level in
  `loudness_moore_glasberg_time`.** Table 5 of ISO 532-3 prints the loudness
  of a 1 kHz tone at each level and no rule between the rows, and the library
  drew straight lines between them in phon over lg N. A 1 kHz tone binaural in
  a free field, whose level is its loudness level by the definition of
  clause 7.10, then missed it by up to 0.23 phon at 11.9 dB. The rows are now
  read with a monotone cubic in phon over lg N, which keeps every printed
  pair: the tone reads its level within 0.09 phon from 5 dB to 120 dB, where
  the table ends: a louder tone reads 120 phon too. A loudness
  level between two rows moves by up to 0.15 phon from 5 phon up and by up to
  0.05 phon below; the loudness in sone does not move. The program published
  with ISO 532-3 converts with a finer table of its own, so no level the
  standard prints was read on straight lines through its rows, and the cubic
  is the closer of the two to that table. `loudness_moore_glasberg` keeps
  straight lines through Table 5 of ISO 532-2: the levels its Annex B prints,
  the worked example of that standard, were computed on straight lines, and a
  cubic would take some of them off their last digit, the 12.5 phon of B.1.5
  to 12.4 among them. There a 1 kHz tone reads its level within 0.194 phon
  from 5 dB to 120 dB, at 12.6 dB the worst.
- **The calibration of `fluctuation_strength_ecma` is judged in its steady
  state, and its residual is stated.** The conformance report read the
  Clause 9 reference sound of ECMA-418-2:2025 on 5 s, where the 90th
  percentile still sits on the rise of the smoothing of Formula (168) and
  reads 0.9931 vacil_HMS. It now reads 12 s, 0.99579 vacil_HMS against the
  defined 1: 0.42 % low, outside the 0.25 % by which footnote 47 lets an
  implementation adjust c_F, which the row says. No step departs from the
  text. Other open implementations read 0.9937 because they add 1e-12 to the
  denominator of the centre of gravity of Formula (158), where the text
  prints the machine epsilon; the module and the sound quality guide say so.
  No result changes.

### Deprecated

- **`zero_phase` in `room_parameters` and `decay_curve`.** The keyword is
  still accepted, has no effect, emits a `DeprecationWarning` and will be
  removed in 5.0.0. Forward-backward filtering is not the time-reversal
  technique of the standards: for a damped mode with B T = 4 in a
  one-third-octave band it read T20 31 % to 32 % short and T30 42 % to 46 %
  long, depending on the phase the mode starts with. A call with
  `zero_phase=True` now gets the default analysis, so its T20 moves by up to
  50 % at B T = 4, 6.3 % at B T = 8 and 0.6 % at B T = 16, and its EDT comes
  down by 23 % to 55 % at B T = 8 and by 4 % to 9 % at B T = 16.
  No setting returns the forward-backward values of 4.1.0; remove the
  argument, or pass `decay_filtering="forward"` for the forward analysis.

### Fixed

- **An arrival with a negative thrust has a level.** The performance model of
  ECAC Doc 29 gives a negative corrected net thrust on the default arrival of 14
  aircraft of the bundled database at a sea-level aerodrome: at idle on 13 jets
  (`737800`, `7378MAX`, `A300-622R`, `A310-304`, `A319-131`, `A320-211`,
  `A320-232`, `A321-232`, `A330-301`, `A340-211`, `A340-642`, `A380-841` and
  `A380-861`, down to -1862 lb per engine), and on the `ATR72` where a step
  slows it faster than it would slow with no thrust. `event_level` and
  `noise_contour` with an `aerodrome` refused them with a `ValueError`. They now
  read the NPD tables at one pound per engine where the power is lower, as Doc
  29, 5th ed., Vol. 2, section 4.2 (p. 28) prescribes, or at the percentage that
  pound is for a table in percent of thrust. The power is first interpolated
  along the segment with its sign, by Eq. 3-2d to 3-2g (p. 20). Below the
  approach, 4 km before the threshold, the SEL reads from 82.3 dB (ATR72) to
  93.8 dB (A300-622R). This change moves no level that was given before for the
  bundled database, and `flight_profile` and `procedural_profile` keep the
  negative thrust.

  A fixed-point profile of an export of your own is read the same way, without an
  `aerodrome` too: one with a negative power was refused and now has a level,
  where the `Power Parameter` of the aircraft says what a pound is, and is
  refused with that cell named where it does not. One with a power between zero
  and one pound is read at the pound, and its level moves by what the table
  changes over that difference (0.0009 dB at most on the 707, 2 km short of its
  first point).

  For a path of your own, `aircraft.event_level` and `aircraft.noise_contour`
  take `min_power`, one pound of thrust per engine in the unit of `powers`.
  Without it a negative power is still refused, since the functions do not know
  that unit, and the message now says what to pass.

- **The plant functions of ISO 8297 refuse an impossible weather whatever the
  bands.** `emission.plant_air_absorption_db_per_m` returned 0 dB/m in the 31.5 Hz
  band alone for a humidity outside 0 % to 100 % or a temperature at or below
  absolute zero, which its docstring says it refuses, and `PlantSoundPowerResult`
  held such a weather until its air absorption was read. Both now raise a
  `ValueError` at once.
- **`vibration.hav_vwf_lifetime_years` answers an exposure next to zero.** Below
  about 1e-290 m/s2 it raised an `OverflowError`. The lifetime is now infinite,
  with the warning given for any other outside 1 to 10 years.
- **A road surface of your own needs one `alpha` for each band.** A
  `environment.RoadSurfaceCoefficients` row with a single value in `alpha` was
  added to all eight octave bands by the CNOSSOS-EU road functions, and one with
  any other wrong count failed as two shapes that cannot be added. Both are now a
  `ValueError` that names the surface, the category and the two counts.
- **An age past those of ISO 7029 no longer gives fractiles in the wrong order,
  and is told.** ISO 7029:2017 gives its values from 18 to 80 years, and those
  from 3000 Hz to 8000 Hz above 70 years for information only (clause 4.1).
  `hearing.age_threshold` and `hearing.htlan` took any age from 18 and said
  nothing. Past 80 years the polynomials of the spreads fall through zero, the
  upper one of men at 80.6 years at 8 kHz, 81.9 at 6 kHz, 85.5 at 4 kHz and 88.0
  at 3 kHz, the lower one of women from 90.0 years at 8 kHz: the worst-hearing
  tenth of 90-year-old men came out 33 dB better than their median at 8 kHz,
  24 dB at 6 kHz and 9 dB at 4 kHz. From the age a spread reaches zero on, that
  spread and every fractile on its side of the median are now NaN, in
  `threshold` and in the `htla` and `threshold` of `HTLANResult`. The other
  values are the same as before, with a `HearingThresholdWarning` above 80 years,
  and above 70 for a call that asks for a frequency from 3000 Hz up. The HTLAN
  fiche says when the listener's age is past those limits and prints a dash for a
  value that is not given; where the 2/3/4 kHz mean rests on one, it prints no
  representative value and no verdict. An age that is NaN or infinite, which
  `age_threshold` took, is refused.
- **A duct outside the sizes its table or its regression was drawn from says
  so.** The functions of `noise_control.hvac` took any size and returned a
  number with no word. `lined_circular_duct_attenuation` is a cubic in the
  diameter that Long, Architectural Acoustics (2nd ed.), Eq. 14.13 (p. 536)
  states for 6 to 60 in and for linings of 1 to 3 in: at 1 kHz, 3 m of duct with
  50 mm of lining read 0.9 dB at 1.5 m of diameter, 18.2 dB at 2 m and the 40 dB
  limit at 2.5 m, where the largest duct ASHRAE prints, of 1520 mm, takes 1 dB.
  Each call outside its span now gives one `HVACWarning` that names the input,
  the span and what it does to the result. The values do not change. The spans
  are:
  - `lined_rectangular_duct_attenuation` and `splitter_silencer_insertion_loss`:
    a perimeter over area of 1.1667 to 6 ft⁻¹ (square ducts of 200 mm to
    1.04 m) and linings of 25 to 52 mm, so splitters of 50 to 104 mm (Long
    Eq. 14.12, p. 535);
  - `lined_circular_duct_attenuation`: diameters of 150 mm to 1.524 m and
    linings of 25 to 76.2 mm;
  - `flexible_duct_insertion_loss`: diameters of 100 to 406 mm and lengths of
    0.9 to 3.7 m (Long Table 14.4, pp. 538 and 539). The edge is held, so a run
    of 0.3 m returns the 8 dB at 500 Hz of one of 0.9 m;
  - `end_reflection_loss(method="bies")`: diameters of 150 to 1830 mm and bands
    of 63 Hz to 2 kHz (Bies Table 8.14, p. 501). The edge is held, so a duct of
    100 mm at 63 Hz gets 18 dB where the closed form of `method="long"` gives
    21.5 dB. An edge that holds 0 dB gives no warning;
  - `air_terminal_damper_correction`: pressure ratios of 1.5 to 6 (ASHRAE HVAC
    Applications 2019, Chapter 49, Table 10, p. 49.15);
  - VDI 2081-1:2001: `relative_flow` of 0.5 to 1.5 in `fan_sound_power`
    (Figures 13 and 14, p. 25), a ratio of approach to branch velocity of 0.8 to
    5 and a `rounding_ratio` up to 0.20 in `flow_noise_bend` (Figures 17 and 18,
    p. 29), an `aspect_ratio` of 1 to 30 in `end_reflection_loss` (Figure 28,
    p. 41), and straight ducts under 0.10 m, which get the first row of Table 5
    (p. 37).
- **The guides give the Mackenzie sound speed from -2 degC.** They said 2 degC,
  as some reprints do. Etter (2003, Table 2.1, p. 26) and Ainslie (2010, Eq.
  4.22, p. 144) print -2 degC, and at -1.8 degC and a salinity of 35 the equation
  is within 0.3 m/s of the UNESCO one down to 1000 m. The docstring now gives the
  domain of `"medwin"` too, and for `"del_grosso"` the one Etter prints for the
  equation, 0 to 35 degC and 29 to 43, where it gave the 0 to 30 degC and 30 to 40
  its ITS-90 coefficients were refitted on. The absorption of Francois & Garrison
  is given from 200 Hz, as the paper does (Part II, p. 1888), and not from 100 Hz.
- **Twenty-three misprinted absorption coefficients are no longer served.**
  `materials.absorbers.PUBLISHED_ABSORPTION` handed over what its books print
  in five cells of Long (2014), Table 7.1, three of Bies, Hansen and Howard
  (2017), Table 6.2, and fifteen of Arau-Puchades (1999), Table 6.1, where
  every other book with the same row prints another figure or the table itself
  shows the slip. A heavy carpet on concrete read 0.57 at 1 kHz from Long where
  six books print 0.37, so 60 m² of it as the only absorption of a 200 m³ room
  gave 0.94 s for 1.45 s; painted block at 125 Hz read 0.01 from Bies for the
  0.10 of eight books; and the gravel and the rough soil of Arau-Puchades
  carried the six figures of other rows. Those bands are now empty:
  `absorption_coefficient` and `values_at` raise a `ValueError` that quotes the
  page and the other books, and `spectrum()` leaves the band out. A CSV file
  holds no misprinted cell, so `io.write_catalogue` now refuses any of these
  three tables whole as CSV: write it as JSON, or pass the rows with
  `not row.misprinted`. Eight rows whose figure is only doubtful keep it and
  gained a `note`, among them the Thermalite blocks of Bies, Table 7.6, at
  4 kHz, and the class of 37 of the joist floor of Rossing (2014), Table 11.4,
  which its bands do not give. The upgrading guide lists every cell.
- **A type whose NPD tables are indexed on percent of thrust is flown in that
  unit.** `ANPDatabase.procedural_profile`, and so `event_level` and
  `noise_contour` with an `aerodrome`, handed the lookup the corrected net
  thrust in pounds also for the 17 aircraft of the bundled database whose
  `Power Parameter` is `CNT (% of Max Static Thrust)` (the DHC-6, DHC-7,
  DHC-8, SF340, C130, DC-3 and other propeller types). The lookup extrapolated
  far past the table. At a sea-level aerodrome in the standard atmosphere, the
  departure SEL at (3 000, 300, 4) m read 14 dB (CNA172) to 1 315 dB (SF340)
  too high, and the arrival SEL at (-3 000, 300, 4) m from 1.3 dB too low
  (SD330) to 914 dB too high (DHC-8-300). Recompute every level and contour of
  these types flown from an aerodrome. The power of the flown path is now 100
  times the thrust over the maximum sea-level static thrust, which is ECAC Doc 29,
  5th ed., Vol. 2, Eq. B-79 (p. B-47), solved for the percentage.
  `flight_profile` still reports pounds. Reported and corrected by Grammy Jiang
  (#1292, #1293).

  In a database you load yourself, a flown procedure takes the `Power Parameter`
  as Doc 29 Vol. 2, Table G-1 (p. G-11) prints it, `CNT (lb)` or
  `CNT (% of Max Static Thrust)`, capitals and spaces aside. A cell left blank,
  a column left out and any other parameter or unit (`Other (RPM)`, `CNT (N)`),
  all read as pounds before, now raise a `ValueError` that names the cell; the
  NPD curves and the fixed-point profiles of such an aircraft are read as they
  were. In the bundled database no such type has procedural steps. The
  conformance report now holds the power and the level of a departure of the
  SF340 of Tables G-1 and G-3, and checks over all the aircraft and operations
  that publish steps that the power flown is in the unit of the NPD table.

- **A flight at a weight the aircraft does not have, or from a field too hot or
  too high, says so.** `weight_lb` of `ANPDatabase.flight_profile` and
  `procedural_profile` is in pounds, and a weight in kilograms flew in silence
  at less than half the weight: 6.5 km along the track a departure at the
  stage 1 weight reads 0.1 dB to 15.3 dB low, 10.8 dB in the median of 139
  types, and 6.5 km before the threshold an arrival reads 8.4 dB low to 0.6 dB
  high, 1.7 dB low in the median. ECAC Doc 29, 5th ed., Vol. 2, B1 (p. B-4)
  calls the coefficients adequate up to 43 °C, up to 6 000 ft and "across the
  range of weights specified in the ANP database". A profile flown outside that
  now comes with a `FlightProfileWarning`, for `departure_profile` and
  `approach_profile` too, and for `event_level` and `noise_contour`, which take
  no weight, of the aerodrome alone. The range runs from the lightest of the
  default take-off weights and 90 % of the maximum landing weight to the
  heaviest take-off weight for a departure, and to the maximum landing weight
  for an arrival. No default of the bundled database warns; every one of them in
  kilograms does, except the stage 1 weights of the CVR580, the L188 and the
  SF340, which are refused: the thrust exceeds the drag by the whole of that
  weight, and the message now says the weight is too light, where it said that
  the thrust must exceed the drag. `PerformanceAircraft` has a new optional field,
  `takeoff_weights_lb`; an aircraft built without it departs at any weight, and
  its approach is checked against the maximum landing weight alone. No number
  changes.

- **The ANP thrust rating `General` is computed with the engine setting it is a
  function of.** ECAC Doc 29, 5th ed., Vol. 2, B4.1, footnote 34 (p. B-11) adds
  `K1 EPR + K2 EPR^2` (Eq. B-9a) or `K3 (N1/sqrt(theta)) + K4 (N1/sqrt(theta))^2`
  (Eq. B-9b) to the thrust of a `General` row, and the four coefficients were
  dropped when the table was read. The 737-300 gave 9 006 lb at 200 kt and
  2 000 ft at any fan speed, where it gives 14 888 lb at a corrected 90 %. No
  published procedure uses the rating, so nothing of the bundled database moves.
  `DepartureStep` and `JetEngineCoefficients.corrected_net_thrust_lb` take
  `engine_pressure_ratio` or `fan_speed_percent`, and `JetEngineCoefficients`
  holds `k1` to `k4`. A `General` step without the setting its row reads, a
  setting given to any other rating or to a `Level` step, whose thrust is solved
  and which needs none, and a setting at which more of it would give less thrust
  are refused by name.
  The last leaves the A310-304 without a `General` thrust, since the database has
  the coefficients of its fan speed in the columns of the pressure ratio.

- **An engine mounting the ANP reader does not know is refused, not read as
  `"wing"`.** In a database you load yourself, a blank or misspelt
  `Lateral Directivity Identifier`, and also `Fuselage-mounted`, which is how
  Doc 29 Vol. 2, G2 (p. G-3) writes it, took the installation term of an engine on
  the wing, up to 1.9 dB from that of one on the fuselage. `Wing-mounted` and
  `Fuselage-mounted` are now read beside `Wing`, `Fuselage` and `Prop`;
  `load_anp_database` refuses any other label with its line and column, and
  `ANPDatabase.aircraft`, `event_level` and `noise_contour` refuse a table without
  the column, whose NPD curves and profiles are still read. The 155 bundled
  aircraft are read as they were. The documentation no longer calls the weight
  class of the table, `Small`, `Large` or `Heavy`, the one of ICAO.

- **The records of the ANP performance model refuse a list or an array where one
  number goes.** `Aerodrome`, `JetEngineCoefficients`,
  `PropellerEngineCoefficients`, `AerodynamicCoefficients`,
  `PerformanceAircraft`, `DepartureStep`, `ApproachStep` and `ProfilePoint` took
  one in most of their fields, and it came out later as an error that named no
  field, or as a thrust in an array. It is a `TypeError` that names the field
  now, and so is `None` in a field that needs a number.

- **The ASHRAE fan model scales the static pressure by 20 log, as the fan
  laws do.** `fan_sound_power(model="ashrae")` used 10 log, so doubling the
  pressure at the same flow added 3 dB in place of 6 dB, and a fan run at twice
  its speed gained 30 lg 2 in place of 50 lg 2. Long's Eq. 13.1 prints 10 log
  (p. 504), a defect of the book that is now in the errata register: Harris
  (1995) prints 20 log with the same constants on another reference, and
  UFC 3-450-01 (2022), Equation B-5, prints 20 log too. Every level moves by 10 lg(P / 249 Pa): higher above 249 Pa, lower
  below it. Recompute fan levels and the duct paths that start from them. The
  level is the total of intake and discharge, which the documentation did not
  say: subtract 3 dB for one of the two. Found and fixed by Grammy Jiang.

- **An unlined rectangular duct with `P / S` of 3 ft^-1 or more no longer
  overstates its low-band loss.** `unlined_rectangular_duct_attenuation`
  (`model="ashrae"`) evaluated Long Eq. 14.9 with `(P/S)^0.25` where the
  Reynolds regression has `(P/S)^-0.25`, so a duct above the split lost
  `(P/S)^0.5` times too much in the 63, 125 and 250 Hz bands: a factor of
  1.7 at the split, 2 for a 12 x 12 in duct and 2.8 for a 6 x 6 in one. The
  two fits now meet at the split, and the 18 x 12 in lined run of Long
  Table 14.9 reads 3/3/5 dB below 500 Hz, the printed row.
  `lined_rectangular_duct_attenuation` with `include_unlined=True` carries
  the same correction. Recompute any loss of a rectangular duct whose
  perimeter over area is 3 ft^-1 or more (a square duct of 16 in or less).
  Reported and corrected by Grammy Jiang (#1267, #1268). The corrected function
  is also held to the 63, 125 and 250 Hz columns of Table 16 of ASHRAE HVAC
  Applications 2019, Chapter 49, within 0.05 dB/ft at the inch sizes of its
  ducts, and `room_effect` cites its relation as Long Eq. 8.85, where it
  named Eq. 14.40.

- **A band that holds too little beside the rest of the response reads no
  early decay time, C50, C80, D50 or Ts.** The windows of ISO 3382-1:2009,
  A.3.4 are cut before the band filter, and a cut puts a step into every band.
  Above a source that plays no high frequencies, or under the lowest frequency
  of a sweep, that step is most of what the filter delivers, and the value read
  is of the cut: from a source that plays nothing over 250 Hz, a decay of 1.8 s
  read C80 -1.1 dB to -2.4 dB in the octaves from 1 kHz to 8 kHz, where the room
  gives -0.5 dB to -0.9 dB. `room_parameters` measures what
  each cut delivers against what the band holds, gives it in the new
  fields `edt_cut_share`, `c50_cut_share` (C50 and D50), `c80_cut_share` and
  `ts_cut_share` of `RoomAcousticsResult`, and withholds a reading (NaN, with
  one `RoomAcousticsWarning`) where its cuts deliver more than half, and an EDT
  also where, over more than half of its span, the cut at each sample delivers
  more than half of what the band holds from there on. What the cuts at 50 ms and
  80 ms deliver cancels in Ts, the centre of gravity of the band filtered whole,
  so in a band that shows a decay line, and where neither the cut at the start nor
  the step the record ends on delivers more than a tenth, Ts asks the cut at the
  start alone and is given whatever the other two deliver; elsewhere it asks the
  cut at the start and the larger of the two, as in a band whose sound stops with
  no line to follow, though it has a `truncation_level`.
  `decay_time` from 0 dB does the same, `decay_curve(quantity="early_decay")`
  warns, and so do `sound_pressure_exposure_level`, `sound_strength`,
  `early_lateral_energy_fraction`, `late_lateral_sound_level`,
  `interaural_cross_correlation` and `stage_support` with the cuts of their own
  windows, which they withhold with an `AuditoriumWarning`. T20 and T30 are read
  from the band filtered whole and do not change. The level of one half is this
  library's, and it takes readings that were right by chance with the rest: on
  324 synthetic records of sources that roll off, 33 of the 281 C80 withheld lay
  within 1 dB of the record not rolled off, 71 of the 304 C50, 28 of the 54 EDT
  within 10 % and 8 of the 215 Ts within 10 ms. Under the level a share is not a
  test of accuracy: with 0.2 to 0.5, a quarter to a third of the C80 were within
  1 dB. An early support near its published value is taken as well: in the 63 Hz
  one-third octave of two positions of the St. Nicholas chapel, 12.90 m and 6.85
  m from the source, the window from 20 ms to 100 ms holds, filtered alone, 1.02
  and 1.33 times what the band holds of the whole response, and ST_Early is NaN
  where it would read 12.71 dB and 9.99 dB and the authors' sheet, whose windows
  are cut first too, prints 14.04 dB and 10.48 dB. Annex C defines it in octaves
  from 250 Hz to 2 kHz at 1 m. J_LFC is asked the same of the omnidirectional
  response cut from 5 ms to 80 ms, as the product of its numerator is taken: of
  the 31 readings of measured pairs withheld for those cuts alone, 13 were over
  1, and of the 11 read again with the band filtered whole 10 moved by more than
  0.05. The responses of `image_source_rir` are touched too: their arrivals all
  have one sign, so they hold most of their energy under the lowest octaves, and
  of 34 computed rooms of 5 m to 14 m, 23 read no EDT at 63 Hz and 15 no C80,
  and three no EDT at 125 Hz; all of them read Ts. A high-pass filter at 20 Hz
  before the analysis gives the others back.

- **A T20 or a T30 whose curve no straight line stands for is not flagged
  valid.** ISO 3382-1:2009 and ISO 3382-2:2008, Clause 6, specify a
  reverberation time from a curve that follows approximately a straight line.
  `t20_valid`, `t30_valid` and `DecayTimeResult.valid` over the ranges of the two
  are now false where the line leaves more than 300 permille of non-linearity
  (ISO 3382-2:2008, Equation (B.3)), a level of this library: a decay of 0.5 s
  over a background that fades by 12 dB between 3.0 s and 3.6 s of a record of
  4 s read T30 of 3.0 s to 8.2 s, flagged valid, in the octaves from 125 Hz to
  4 kHz. The value is kept,
  no warning is given for it, and the fiche marks it with the letter "c". What is
  lost with it: the flag of a few values that were right by chance under a direct
  sound 20 dB or more over the reverberation (5 of 32 synthetic T30 between 300
  and 400 permille lay within 5 % of the true time), and that of a coupled room
  whose second decay is 15 times or more longer than its first. What it leaves
  flagged is a straight line that is not of the room: in the Whispering Gallery
  of St Paul's Cathedral a resonance at 60.7 Hz gives the 50 Hz one-third octave,
  which does not hold it, T20 of 24.2 s to 25.0 s or T30 of 24.1 s to 24.7 s
  through the skirt of its filter, 78 % to 98 % of what the filter delivers along
  that decay. Any band filter of that order reads it; the warning that the band
  holds too little beside the rest of the response, which takes its EDT, C50, D50
  and Ts, is what tells of it. A result built without `nonlinearity_t20` and
  `nonlinearity_t30` keeps its flags.

- **An EDT over twice the T20 of its band is not flagged valid where no
  straight line stands for it.** A direct sound that falls shortens the EDT and
  bends its line, and that is the EDT of ISO 3382-1:2009, A.2.2, near a source.
  An EDT over twice the late decay on a line that is not straight is a
  regression over a shelf and a step: after the direct sound too little follows
  for the curve to fall, until more of it comes and goes. `edt_valid` is now
  false where the EDT is over twice a valid T20 of its band and its line leaves
  more than 300 permille of non-linearity, two levels of this library, and
  `RoomAcousticsResult.nonlinearity_edt` gives that of the line. In the
  Whispering Gallery of St Paul's Cathedral seven one-third octaves of three
  responses read EDT of 15.3 s to 16.8 s, flagged valid, where T20 is 2.2 s to
  4.5 s, on lines of 753 to 826 permille. The value is kept, no warning is given,
  and the fiche marks it with the letter "c". Of 2346 measured records, read with
  the default analysis, 29 lose 29 of 16 426 flags in octaves, 106 lose 137 of
  43 654 in one-third octaves, 98 of those from 5 kHz to 10 kHz, and none loses
  one broadband. No EDT read within one just noticeable difference of a published
  value loses its flag: the highest is 1.95 times its T20, on a line of 61 permille. The rule
  leaves flagged an EDT over twice its T20 on a straighter line, which in a low
  band can be a slow build-up of the sound (8 bands in octaves and 88 in
  one-third octaves of those records, 2.0 to 3.9 times T20), and one that starts
  on a shelf and stays under twice T20, as in the same gallery the 10.3 s to
  12.3 s of its one-third octaves at 400 Hz, 500 Hz and 800 Hz beside a T20 of
  6.4 s to 7.4 s. A synthetic direct sound 9 dB over the rest of a decay of 2 s,
  most of which comes 0.3 s later, reads 26.8 s in the 500 Hz octave beside a T20
  of 2.59 s on a line of 251 permille, flagged valid. An EDT beside a T20 that
  is not flagged valid, or is not given, is compared with nothing: 2 bands in
  octaves and 19 in one-third octaves of those records keep the flag of an EDT
  over twice such a T20 on a line over 300 permille. A result built without
  `nonlinearity_edt` keeps its flags.
- **A room fiche lowers its figure where its footnotes leave no room for it.**
  The figure of decay times had one height, and a fiche whose footnotes took more
  lines than that left raised a `ValueError` for being longer than the sheet: six,
  seven or eight octaves with eight footnotes, and eighteen one-third octaves in
  Spanish with six, the letter "c" among them. The figure is now drawn again,
  lower, until the fiche fits. With a full header and a requirement, octaves and
  up to eighteen one-third octaves take every footnote, but for eighteen in Spanish
  with all nine. A longer one-third-octave range can still raise: nineteen bands
  with eight footnotes in English and with six in Spanish, and 50 Hz to 10 kHz
  with four in either.

- **A constant offset of the background is no longer read as sound.** A
  microphone or an interface can add a constant offset to every sample. The
  time-reversal technique starts its band filter from rest on the last
  sample of the record, where the offset is a step, and the response of the
  filter to that step stood over the noise the truncation reads from the
  last tenth; broadband, the offset was squared into the noise. A record
  that ends in its background, its last tenth within 10 dB of the noise
  before its direct sound and holding nothing of its own over the offset,
  now has the mean of that last tenth taken from every sample whose energy
  is measured, in `room_parameters`, `decay_curve`, `decay_time` and the
  auditorium measures. A lateral record, and each ear of a binaural one, reads
  its background up to the direct sound of the omnidirectional record or of
  the first ear. On a record stored on a grid, as a 16-bit file is, the noise
  before the direct sound is read no lower than one step rms, the step being
  the smallest distance between the values of that stretch when the whole
  record lies on a grid of that step, however few steps the peak stands over
  it: up to that noise, more than half of the samples there can sit on an
  offset of one step, and a noise read as zero left the offset in. A stretch
  that holds the offset alone shows no step, and its noise is read as zero.
  Exact zeros put before the record are no value of its background and are
  left out.
  With an offset 40 dB under the peak of a 1 s decay and noise 80 dB under it,
  4.1.0 read the broadband EDT 16.1 s, flagged valid, where the same record
  without the offset reads 1.00 s, and Ts 0.882 s where it reads 0.066 s; in
  the 100 Hz one-third octave it read Ts 0.106 s, where it read 0.067 s
  without the offset. In octave bands it read ST_Early 17.2 dB high at 500 Hz,
  and L_J 3.1 dB high and G 1.0 dB low at 125 Hz. Each now reads as the record
  without the offset, in every band. A record that ends in sound, or holds no
  background before its sound, is read as it was given: the mean of its end is
  sound there, and an offset is not told from it. So is an offset within about
  20 dB of the peak, which can be taken for the direct sound, and stays. A
  record with no offset loses the mean of the noise of its last tenth, which
  is small but not zero: over 365 analyses of decays of 0.3 s to 2.5 s, with
  noise 25 dB to 80 dB under their peak or none, and of a measured chapel,
  decay times flagged valid read within 0.07 % of what they read without the
  subtraction, Ts within 0.9 %, and C50 and C80 within 0.30 dB, more than
  0.05 dB off only in bands with no more than 35.1 dB of dynamic range. On a
  decay with a 50 Hz hum 40 dB under its peak, whose mean over the last tenth
  is not zero, EDT reads up to 12 % either way from what it reads without the
  subtraction in a one-third octave, and its mean error moves by less than
  half a percentage point.
- **A record that holds no decay reads no decay time, and the warning says
  why.** ISO 3382-1:2009 defines the decay curve as the decay after the source
  has stopped (3.1), and asks the record to run on into the background that
  follows it (4.2.2.3). `room_parameters`, `decay_time`, `decay_curve` and the
  auditorium measures now read the broadband response of each record once, and
  where it holds no decay, or not only one, `room_parameters` and `decay_time`
  name the cause in a `RoomAcousticsWarning`: a steady sound that stops,
  separate arrivals with no decay between them, a sound that starts again after
  the decay has met its background, or a decay that stops above its background,
  read as a record that ends there with its tail continued from the stop. The
  first two read no decay time in any band, T20 and T30 included; the other two
  read none within 10 dB of the later sound or of the decay the record lacks.
  4.1.0 read a value and flagged it valid: three 30 ms noise bursts read EDT up
  to 14 s and T20 up to 2.85 s in octave bands; a 1 kHz tone of 1 s stopped
  into its background read EDT 6.34 s, T20 1.56 s and T30 1.47 s broadband,
  6.34, 1.56 and 1.47 times its length, as any steady sound that stops does; a
  calibrator tone read EDT in 18 one-third-octave bands and T20 in 10; a decay
  followed by a second sound read EDT up to 26 s and T20 up to 14.5 s; noise of
  3 s heard in a room of T = 2 s read T20 3.69 s; and a decay of T = 1 s gated
  20 dB down into a background 70 dB down read T20 0.76 s and T30 0.69 s. C50,
  C80, D50 and Ts of such a record are its own integrals: the bursts in a
  background 60 dB down read Ts 24.6 s and D50 0.031 in the 2.5 kHz one-third
  octave, where the record holds 0.068 s and 0.762, and the stopped tone Ts
  21.1 s in the 2 kHz octave, where it holds 0.80 s; each now reads Ts within
  0.0005 s and D50 within 0.001 of what the record holds. `decay_curve` and the
  auditorium measures read the same integrals: a decay of T = 1 s gated 20 dB
  down reads G within 0.031 dB of the same decay never gated, where 4.1.0 read
  it 0.024 dB to 0.058 dB low. Each band also reads no decay time where its own
  T20 or T30 range is that of a steady sound that stops, and the tail of 5.3.3
  is added only where the band still follows its decay line where the record
  ends; where it does not, as where the record is faded out at its end, no
  decay time is read within 10 dB of the tail it would have added, the decay
  the record lacks. A direct sound held flat reads as a steady sound, and a
  record that starts a few milliseconds before its direct sound, whose curve
  falls its first 10 dB within the 10 ms window, does not. In a band the 5.3.3
  line ends where the band meets its background before it rises 10 dB over it
  again, however briefly, once the decay of the record has met its own noise: a
  click, or the distortion products ISO 18233:2006, B.5 places in the noise of
  a deconvolved sweep "where they can be safely discarded by windowing", is no
  part of the decay either. Only a rise no longer than the window that starts
  less than half a window before the end of the band is read through, in both
  filterings: a reversed band filter starts there on the record's last sample.
  A decay of T = 1 s followed by two clicks reads in every octave the T20 it
  reads without them, 1.093 s at 250 Hz, where 4.1.0 read 1.191 s with them and
  1.113 s without. Over the 2346 measured records of the catalogue, ending the
  line at any such rise, and not only at one longer than the window, reads 43
  T20, 66 T30, 2 EDT and one C80 more, 105 of them in stage records of Detmold
  measured with a sweep, and takes four T20, named below. A broadband response
  has no band filter to run either way, so here and below its reading counts
  once. Where the last tenth of a band stands 10 dB or more over the background
  its decay meets, that background is its noise, found by fitting the line and
  reading the noise
  after it in turn, as Lundeby et al. (1995) do, for the point where ISO
  18233:2006, 6.3.5.2 asks the integral to end. A measured chapel read T30
  15.06 s at 4 kHz and 19.98 s at 5 kHz in one-third octaves, flagged valid,
  where its authors read 1.99 s and 1.59 s, and none at 800 Hz and 1.6 kHz; it
  now reads every EDT, T20 and T30 from 100 Hz to 5 kHz within 1.1 just
  noticeable differences of theirs, all flagged valid. That takes one value out of agreement with a published one, under
  both filterings: the T30 of the 2.5 kHz one-third octave of an ACE office
  (`Single_502_1`), whose last tenth holds more than the background its decay
  falls to, reads 0.366 s where it read 0.395 s and the authors' T30 ISO is
  0.391 s, with a curvature of 8 % for 16 %, nearer to the 0.339 s and 0.340 s
  of their own T20 ISO and T60 AHM there, held in
  `tests/room/test_rir_ace_oracle.py`. The background is the noise before the
  direct sound, whether the analysis finds where that starts or `onset_time_s`
  gives it: from a start its authors gave, a gallery position of the chapel
  read no T30 at 500 Hz to 800 Hz, where they read 4.48 s, 4.45 s and 4.41 s,
  and now reads 4.61 s, 4.67 s and 4.58 s. The
  stage of a concert hall measured with a sweep, read whole with the harmonic
  images of the sweep in its last second, read in 4.1.0, in the one-third
  octaves from 100 Hz to 5 kHz, no T30 in six bands of each of its six capsules
  and no T20 in three or four, and the front capsule read T20 0.65 s at 100 Hz
  where its authors read 1.50 s; it now reads there, time-reversed, every T20
  and T30 of every capsule within 0.5 % of what the first 4 s of the same
  capsule read, and raises no warning. The 100 Hz band of the front capsule
  reads C80 14.6 dB, Ts 10.3 ms, T20 1.275 s and T30 1.552 s, what the first 4
  s read, where 4.1.0 read C80 10.5 dB and Ts 44.5 ms and the authors' sheet
  reads 12.5 dB and 22 ms, beyond one just noticeable difference of both
  readings; its 1.25 kHz band reads Ts 23.6 ms, what the first 4 s read, where
  4.1.0 read 30.9 ms and the sheet reads 34.7 ms. Both are held in
  `tests/room/test_rir_detmold_oracle.py`. The regression record of a stairway
  measured with a sweep (`air/stairway sweep` in
  `tests/data/rir/snapshots.json`) moves in its 125 Hz, 160 Hz and 250 Hz
  one-third octaves: at 125 Hz and 160 Hz, whose background is read again under
  a last tenth 10 dB or more over it, T30 from 1.079 s to 1.093 s and from
  1.016 s to 1.045 s, T20 from 0.706 s to 0.707 s and from 0.841 s to 0.844 s,
  EDT from 0.4037 s to 0.4038 s and from 0.2184 s to 0.2182 s, C50 from 11.591
  dB to 11.588 dB and from 10.446 dB to 10.441 dB, C80 from 15.458 dB to 15.451
  dB and from 13.186 dB to 13.176 dB, D50 from 0.93516 to 0.93512 and from
  0.91724 to 0.91714, Ts, with the centre time above, from 17.24 ms to 17.59 ms
  and from 16.18 ms to 15.90 ms, ξ20 from 62.8 ‰ to 62.3 ‰ and from 51.3 ‰ to
  49.9 ‰, ξ30 from 74.1 ‰ to 75.5 ‰ and from 23.1 ‰ to 25.3 ‰, and the
  curvature from 52.8 % to 54.6 % and from 20.9 % to 23.9 %; at 250 Hz, whose
  line now ends at a short rise after it meets its background, T30 from 1.059 s
  to 1.108 s, T20 from 0.847 s to 0.857 s, EDT from 1.2863 s to 1.2873 s, C50
  from 7.908 dB to 7.904 dB, C80 from 8.533 dB to 8.528 dB, D50 from 0.86067 to
  0.86055, Ts from 21.94 ms to 22.43 ms, ξ20 from 27.7 ‰ to 28.2 ‰, ξ30 from
  29.9 ‰ to 32.8 ‰ and the
  curvature from 25.1 % to 29.4 %. The three bands are curved past the 10 ‰ and
  10 % of ISO 3382-2:2008, Annex B, before and after, and each T30 moves less
  than one just noticeable difference; the T30 of its 2 kHz to 5 kHz one-third
  octaves moves by 0.06 % or less, and no flag or warning changes. The sound
  strength of the Detmold record frozen there (`detmold/S2R10 omni strength`)
  moves in its 1.25 kHz one-third octave from 30.486884 dB to 30.486876 dB, a
  hundred-thousandth of a just noticeable difference. A decay of T = 0.8 s
  whose last 15 % holds noise 15 dB or 25 dB over its background read no T30 in
  any octave, and now reads 0.79 s to 0.87 s from 125 Hz to 4 kHz and 0.80 s
  broadband, flagged valid. A band of a record that sounds again keeps 10 dB
  clear of all it holds from where the record sounds again, a sound of that
  band alone under the broadband background included, unless the band meets its
  own background before that point: it then has the point t1 where 5.3.3 has
  its decay meet the background, is integrated up to it as 5.3.3 reads a decay,
  and what it holds after t1 enters neither its integral nor its clarity; its
  decay times still keep 10 dB clear of the energy it holds of the record's
  later sounds, on both curves. A decay of T = 1 s that sounds again 3 s on,
  with half a second of the 1 kHz octave at its end, read T30 12.4 s to 12.8 s
  in the octaves from 500 Hz to 4 kHz in 4.1.0, flagged valid, and reads none
  now; its 1 kHz octave, which meets its background before the record sounds
  again, reads T20 1.015 s, flagged valid, and no T30: the share of the burst
  at 3 s in that octave holds its curve 35.6 dB under its start. Against
  keeping every band clear, this reads, on the 52 measured records that sound
  again, 15 T20, 18 T30, 2 EDT and 2 each of C50, C80 and D50 more in one-third
  octaves, and 4 T20 and 12 T30 more in octaves and 2 T30 broadband, and takes
  three things away, each held in a test
  (`tests/room/test_rir_decay_to_t1.py`): C50 and D50 of an MIT classroom
  (`h039`), time-reversed, in the five one-third octaves from 125 Hz to 315 Hz
  and the octaves of 125 Hz and 250 Hz, where the band lies under the noise
  taken off it between 50 ms and 80 ms and the late part of C50 holds less than
  nothing; the T30 of the 125 Hz octave of OpenAIR P/L/001 F1, 1.064 s under
  both filterings as before either reading, where keeping clear read 1.228 s
  (1.22 s published); and Ts of the 80 Hz one-third octave of a Detmold stage
  record (`C1S1R1`, Sommertheater), 7.8 ms under both filterings, what the
  record cut at 3.5 s before the images of its sweep reads, where 22.4 ms is
  published by a chain that drops what its filter puts before the start. The
  T20 of the 50 Hz one-third octave of a Detmold stage record with artificial
  reverberation (`C1S1R1_RevC7`, forward) reads 1.388 s, whose product with its
  bandwidth, 16.003, lies within 0.01 of the 16 of ISO 3382-2:2008, 7.3, where
  it read 1.383 s before either reading, flagged invalid. The band's clarity is
  read up to t1 too: of synthetic records of a response followed by a burst or
  another response as loud or louder, it brings 14132 to 14897 values of each
  of C50, C80, D50 and Ts within one just noticeable difference of what the
  response alone reads, and loses none that lay within one; two C80 of a
  response of T = 0.15 s heard again 0.8 s or 1.2 s on, which read -0.01 dB and
  -0.17 dB out of the second response, read none, as the response alone reads
  none. An echo of the response that comes back after the band has met its
  background is left out the same way: a corridor of image sources 50 dB over
  its background reads C50 4 dB to 24 dB high in its one-third octaves from 315
  Hz to 500 Hz, and 12 of the 16 values of C50, C80, D50 and Ts of those bands
  lie beyond one just noticeable difference of the corridor without the
  background, held in `tests/room/test_no_decay_records.py`. Its decay times
  keep clear of that echo too, as of any sound after the decay, and the record
  cannot tell the two apart: the corridor, of 20 m by 2.5 m by 3 m, reads no
  T20 and no T30 over a background 50 dB, 70 dB or 90 dB down. Nine records of
  image sources whose echo, or whose next cluster of images, comes back after
  the background, the corridor with 7 and 11 orders over those three
  backgrounds and with 20 over the last two, and a hall of 30 m by 20 m by 12 m
  with 2 orders 50 dB over its own, read 84 early decay times and no T20 or T30
  in octaves, one-third octaves and broadband, held in the same file, where
  read as one decay they gave 424 EDT, 317 T20 and 281 T30 flagged valid;
  without their background they give 473, 74 and none. A decay of T = 20 ms
  followed by a burst 0.4 s on, over a background 80 dB down, reads in its
  bands from 200 Hz up, time-reversed, C50, C80 and D50 of the decay alone or
  none, as forward, where C50 and C80 read 13 dB to 27 dB out of a noise burst
  and -21 dB to 17 dB out of a tone burst; two or three such decays one after
  another, which read 6.0 dB and 5.0 dB out of the later ones, read none there
  either: 45 C50, 49 C80 and 45 D50 of the four records, in octaves and
  one-third octaves. Within the same reading, stage records of Detmold measured
  with a sweep meet their background before its images, which make the record
  sound again, and read up to t1 what each record cut before its images reads
  where that cut ends in the same background (ISO 18233:2006, B.5), save the
  63 Hz one-third octave of the Konzerthaus with condition 7, which meets a
  background its images raised and is read 3 s early, its T30 withheld as
  below, all held in
  `tests/room/test_rir_decay_to_t1.py` and
  `tests/room/test_rir_detmold_oracle.py`: the Sommertheater (`C1S1R1`) reads
  T30 0.921 s and 0.899 s at 315 Hz, where the analysis before these rules read
  0.964 s and 0.935 s against the 0.974 s of the authors' sheet, C80 17.98 dB
  at 125 Hz, where it read 15.18 dB and 15.45 dB against 16.11 dB, and Ts 13.1
  ms at 158 Hz, where it read 22.9 ms and 22.8 ms against 23.3 ms; and the
  front capsule of the Konzerthaus (`C1S1R1_RevC1`) Ts 23.6 ms at 1.25 kHz
  against 30.1 ms and the sheet's 34.7 ms. What a band of those records holds
  of the images from where the record sounds again, less its noise, is its
  later floor. Over the measured records of the catalogue, 22 T20 and 33 T30
  that the analysis before these rules flagged valid lose their range under the
  later floor, in 19 records: 20 T20 and 24 T30 in twelve Detmold stage
  records, the rest in three MIT rooms (`h176`, `h202` and `h245`), one BRAS
  coupled room and three OpenAIR spaces (Hendrix Hall, All Saints North Street
  and St Matthew's Church). The record cut before its later sound reads 53 of
  them, 48 within 5 % of the earlier value. Five differ: the T30 of the 63 Hz
  one-third octave of the Konzerthaus with condition 7, from two sources under
  both filterings, read 1.775 s to 1.923 s where the cut record reads 2.444 s
  to 2.504 s, and the one at 1.25 kHz from the second source, forward, read
  5.600 s for 4.725 s. Two do not come back: the broadband T30 of the BRAS
  coupled room (scene CR1, door 3), read 3.994 s, whose cut record is itself
  truncated 43.4 dB down, and the forward T30 of the 63 Hz one-third octave of
  All Saints North Street (`r4_90`), read 1.198 s, which the cut record reads
  1.108 s, flagged invalid. Three of the withheld T30 lay within one just
  noticeable difference of the sheet: the 158 Hz one-third octave of the
  Brahmssaal (`C1S1R1`, time-reversed) and the 1.6 kHz one of the
  Sommertheater, 37.2 dB and 43.5 dB under it, short of the 45 dB that ISO
  3382-1:2009, 5.3.3 gives as the evaluation range plus 15 dB, read no T30,
  where the analysis before these rules read 1.380 s and 0.968 s against the
  sheet's 1.427 s and 0.954 s and the records cut before their images read
  1.417 s, 0.941 s and 0.942 s. Four of the withheld T20 miss their range by
  0.05 dB: the 63 Hz octave of the Konzerthaus with condition 7 from two
  sources, 34.95 dB and 34.96 dB under it, short of the 35 dB that clause
  gives, reads no T20, where that analysis read 1.581 s and 1.335 s (1.580 s
  and 1.336 s) and the records cut at 4.0 s read 1.632 s and 1.388 s (1.633 s
  and 1.387 s). A band of a record that sounds again, integrated whole to its
  last sample, keeps clear of what it holds from where
  the record sounds again less what its own decay, continued, holds there,
  where it still follows its 5.3.3 line from its maximum down to 10 dB over its
  noise, and of no less than the tail C that line adds where it meets its
  noise: a decay of T = 2 s followed 1.5 s on by a rumble in its 125 Hz octave
  reads T30 within 2 % of 2.0 s from 500 Hz to 4 kHz, and over the measured
  records of the catalogue this reads 20 T20 and 89 T30 that keeping clear of
  the band's own decay withheld, in the Great Hall and the Octagon of C4DM, a
  coupled room of BRAS and Hendrix Hall of OpenAIR, 107 of them within 5 % of
  the reading of each record as one decay and two, the T20 of the 630 Hz
  one-third octave of the Octagon (`x06y08`), 6.2 % and 6.5 % under it. It
  keeps clear as well of the tail C it has read as one decay of the whole
  record, as a band of a record that does not sound again does, the decay it
  lacks included where it leaves its line at the end of the record, so that a
  band that falls through its line and holds a plateau over its noise until the
  later sound does not read that plateau as its decay: the 63 Hz octave of an
  outdoor site of OpenAIR's Koli National Park reads no T20 or T30 (OpenAIR
  prints T30 0.18 s for the space), and nor do the 125 Hz octave of an MIT
  living room (`h176`) and the 160 Hz one-third octave of All Saints North
  Street, York (`r4_90`). Where a band adds no tail because it no longer
  follows its line where the record ends, its early decay time keeps 10 dB
  clear of the decay it lacks, as its T20 and T30 do: a decay of T = 1 s under
  a 50 Hz hum 50 dB down reads no EDT at 100 Hz and 126 Hz, and three records
  of Creswell Crags read none at 63 Hz and 125 Hz, where OpenAIR prints 1.02 s.
  A band of a record that stops takes the mean of its last tenth off as noise
  only where that is its background, no more than 10 dB over what the band
  holds before the direct sound: the 100 Hz and 126 Hz one-third octaves of a
  decay faded out over a background 70 dB down read C50, C80, D50 and Ts within
  0.1 dB, 0.003 and 1 ms of the record whole. A band of a record that holds no
  single decay, integrated whole to its last sample, has its noise taken off
  where the record and the band both end in their background; a band that ends
  in a sound of its own, more than 10 dB over what it holds before the direct
  sound, and is not shown to hold a later sound (below), keeps every sample,
  its decay times still kept 10 dB clear of the later sounds less the level the
  band ends at, and `stage_support` and the squared early lateral energy
  fraction carry no noise through their windows there. A band that sounds again
  before it meets its background, rising 10 dB or more over the lowest level it
  has fallen to and over the line it followed, for longer than the window, has
  no point where 5.3.3 has its decay meet the noise: it reads no decay time within
  10 dB of all it holds from where it falls lowest, on either curve, and a
  `RoomAcousticsWarning` names the band, that time and the level there. Three
  one-third octaves of the gallery of the St. Nicholas chapel read T30 7.03 s,
  8.75 s and 8.14 s, flagged valid, where its authors read 4.48 s, 4.47 s and
  4.36 s, and read none now, nor T20; a decay of T = 1 s whose 1 kHz octave
  rises 13 dB over its decay 0.6 s on read T20 2.15 s and T30 1.91 s there, and
  reads none. The record cannot tell such a sound from a slower second decay
  that takes over from the first a few decibels over a dip of the band, and the
  rule withholds both: over the 2346 measured records of the catalogue it
  withholds, in 48 of them, 194 values read before and flagged valid, 171 in
  octaves, 9 broadband and, of the 143 read in one-third octaves, 14 in those.
  Four agreed with a published value under both filterings, each held in a
  test: the T20 of the 200 Hz one-third octave of that gallery position
  (`S3-Do_R8`), 4.69 s where
  its authors read 4.53 s; the T30 of the 6.3 kHz one-third octave of an ACE
  lecture room (`Single_403a_1`), 0.956 s where the authors' T30 ISO is 0.953
  s, in columns they say hold outliers; the T30 of the 2 kHz octave of OpenAIR
  P/L/001 F2, 1.270 s where the page prints 1.23 s for the space, a band that
  falls 53 dB and then holds a slower decay, curvature 173 %; and the T30 of
  the 125 Hz octave of St. Margaret's Church, York, receiver 3, 1.815 s where
  the data tables print 1.82 s, whose later rise holds 44.6 dB under its whole
  energy, 0.4 dB short of the 45 dB a T30 keeps clear of; that band of
  receiver 3 reads its T30 again once the gated end of its record is left
  out (below), and the records that end so hold no band that sounds again,
  leaving 116 of the 180 values in octaves and broadband withheld, in 17
  records. A sweep measured through 20 dB of distortion folds its harmonics
  over half the sample rate after the direct sound, and its 1 kHz and 1.6 kHz
  one-third octaves, which they rise in 25 dB and more, read no T30 where
  they read 1.054 s and 1.028 s for T = 1 s. The six regression records of
  `tests/data/rir` whose room parameters waited for these rules are frozen in
  `snapshots.json`: two
  coupled-room records of BRAS, Terry's Factory Warehouse, Creswell Crags and
  P/L/001 F2 of OpenAIR, and the omnidirectional receiver of Detmold's S2R10. A
  start found on an artefact before the direct sound, within the reverberation
  time of the response, reads, as in 4.1.0, as the direct sound of a hall whose
  first reflections come that much later, which the record cannot tell it from:
  pass `onset_time_s`. Over 365 analyses of decays of 0.3 s to 2.5 s with noise
  from 25 dB to 80 dB under their peak or none, cut decays, damped modes and
  image-source responses with no background, and a measured chapel, these rules
  leave every decay time flagged valid as it was and turn 148 flagged invalid
  into NaN. They do take decay times flagged valid from some sound decays,
  which now read none: the broadband T20 and T30 of a direct sound held flat
  for 12 ms; T20 of a decay gated less than 35 dB down and T30 of one gated
  less than 50 dB down; and T20 and T30 of a response of 3 orders of image
  sources heard over a background, which ends on its last reflection far over
  it and is read as a decay that stops: 4.1.0 read T20 0.110 s and T30 0.108 s
  broadband, flagged valid, with the background or without it, and 4.2.0 reads
  neither in either case. A decay shorter than the 10 ms the broadband response
  is smoothed over is no set of separate arrivals: one sound that falls within
  that window and keeps its rate, the line fitted to its fall within a factor
  of two of its first 5 dB, is read, so T = 10 ms over a background 60 dB down
  reads EDT 0.0103 s, T20 0.0102 s and T30 0.0101 s broadband, and a damped
  mode with B T = 4.2 in the 1 kHz octave reads T20 6.0 ms for its 5.9 ms. Nor
  are the reflections of a response computed from image sources a steady sound,
  or a decay that stops while more of them follow, when they are heard over a
  background: they leave the record at that background between them, and 12
  orders over a background 80 dB down read EDT 0.552 s, T20 0.286 s and T30
  0.275 s broadband, as without it and as in 4.1.0. A gate leaves the
  background alone after it, and 12 orders gated 120 ms after the direct sound
  read no T20 and no T30, where read as one decay they gave 0.193 s and 0.174
  s. Decays of T = 10 ms to 50 ms over backgrounds 40 dB to 80 dB down, damped
  modes with B T from 4 to 16 in the 1 kHz octave and one-third octave, and
  image-source responses of 2 and 4 to 20 orders over backgrounds 40 dB to 100
  dB down keep every decay time flagged valid, and clicks of uneven heights
  held for 0.3 s read none. A part of the response that stands 25 dB or more
  over its background and offers no 5.3.3 line is separate arrivals, as a decay
  that stands that far over its noise always offers one: clicks of uneven
  heights every 7 ms or 10 ms, held for 50 ms or 100 ms, read broadband EDT
  0.29 s to 0.79 s in 4.1.0, flagged valid, and now read none. The sound that
  holds the most energy is itself a later sound when it starts after an earlier
  sound has decayed along its own line into the background: a response that
  stands 50 dB or more over its background, followed 0.3 s to 1.2 s later, once
  it has met that background, by a burst as loud as it or up to 15 dB louder
  read broadband EDT 10 s to 400 s in 4.1.0, flagged valid, and now reads none.
  A burst 20 dB or more louder can be taken for the direct sound, and its own
  decay is read then. The decay is a later sound too when it starts later than
  its own reverberation time, 60 dB over the slope of its 5.3.3 line, after an
  earlier arrival or sound, from the maximum of the one to that of the other:
  the first reflection of a room arrives within 1.5 mean free times of its
  direct sound, and by Sabine's formula its reverberation time is 13.8 mean
  free times or more, so no room of any size answers that late. A click of one
  sample or of 1 ms followed 0.3 s or 1.2 s later by a burst that falls 60 dB
  in 42 ms, as loud as it or 15 dB louder, through a measuring chain or not,
  read broadband EDT 28 s to 660 s in 4.1.0, flagged valid, with T20 0.042 s or
  0.043 s in 15 of 16 such records, and now reads none. Nor does that click
  through the high-pass filter of an interface, of the second order at 5 Hz or
  the eighth at 20 Hz, with the burst 0.3 s later, before what the click rings
  has met a background 90 dB under it, which read EDT 28 s to 42 s and T20
  0.042 s to 0.044 s; nor a response of T = 0.6 s followed, 0.1 s after it has
  fallen 60 dB and before it has met a background 90 dB down, by that burst as
  loud or 10 dB louder, which read EDT 135 s and 146 s and T20 0.042 s. Nor
  does a response too weak to offer a line of its own, 8 orders of image
  sources 35 dB over their background, followed 0.3 s to 1.2 s later by that
  burst 15 dB louder, which read EDT 23 s to 278 s; nor a start found on an
  artefact more than a reverberation time before the response, as a click 10 dB
  under the direct sound of a hall of T = 1 s, 1.5 s before it, which read EDT
  37 s and T20 1.00 s: pass `onset_time_s`. The direct sound of a hall, the gap
  before its first reflections, a ninth of its reverberation time or less, and
  its reverberation are one response. A measuring chain leaves the direct sound
  ringing at the edges of the band it passes, 60 dB in 72 ms for the 40 Hz edge
  of a band-pass of the fourth order and in 0.28 s to 0.31 s for the high-pass
  filter of an interface at 5 Hz to 20 Hz, into the background or up to the
  first reflections; it is told from a decay by its 5.3.3 line, which passes 10
  dB or more under its maximum, and in the octave at 1 kHz, where such a chain
  does not ring and it is an arrival alone, while the reverberation of a room
  falls in every band. A response of T = 1 s through a 40 Hz to 16 kHz
  band-pass, with 80 ms of silence after its direct sound, over a background 80
  dB down, reads T20 1.02 s broadband, as 4.1.0 did, and one of T = 0.5 s
  through a high-pass filter of the eighth order at 20 Hz, 150 ms after its
  direct sound and over a background 90 dB down, T20 0.491 s. A response close
  to its source, whose direct sound holds 4 to 100 times what its reverberation
  does, is no such direct sound: T = 0.4 s with its direct sound 6 dB over its
  reverberation, followed by a decay of T = 1 s as loud, sounds again. Clicks
  that only follow one another through a measuring chain, each with what it
  rings, are separate arrivals. The gap is no steady sound either: where the
  record falls silent inside the first 10 dB of its curve, the question is
  asked of the sound that follows the silence. Nor is the reverberation of a
  hall heard 10 dB to 15 dB over its background after a strong direct sound a
  set of separate arrivals. Of 960 responses of T = 0.5 s to 3 s with 10 ms to
  200 ms between the direct sound and a tail that holds a tenth to a hundred
  times its energy, through that band-pass or not, over backgrounds 50 dB to 90
  dB down, each reads every decay time as without the reading of its broadband
  response, and each of 270 more, of T = 0.5 s to 2 s through high-pass filters
  of the eighth order at 20 Hz, the fourth at 10 Hz and the second at 5 Hz, 20
  ms to 300 ms after the direct sound, is read as one decay. Of 400 records of
  noise falling 60 dB in 5 ms, 6 to 8 fall their first 5 dB over twice as fast
  as the rest and read as separate arrivals. `decay_curve` gives on its early
  curve the level the early decay time keeps clear of. Some records are still
  read wrong: three impulses deconvolved from a sweep with no noise read a
  broadband T20 of 0.96 s, flagged valid, and an EDT of 20.9 s, because what the
  deconvolution leaves after the third, 150 dB under them, falls like a decay
  (a pair, which read 18.2 s in 4.1.0, is read as separate arrivals); and a
  single arrival seen through a band filter reads as a decay, as a direct sound
  held flat for 2 ms to 30 ms before a decay of T = 1 s does in the 125 Hz and
  250 Hz octaves, where T20 and T30 read as short as 0.13 s and 0.12 s, flagged
  valid; an arrival, or a response that stands too little over its background
  to fall through the part a 5.3.3 line is fitted to, is not told from the
  early part of a louder sound that starts within its own reverberation time of
  it, as 8 orders of image sources followed 0.3 s or 0.8 s later by a decay of
  T = 1 s 15 dB louder, over a background 50 dB under that decay, show, reading
  broadband EDT 3.5 s and 12.9 s and T20 1.00 s, that flagged valid, and as 210 of
  216 records of a click followed within that time by a decay of T = 0.3 s or 1
  s do, with a broadband EDT of 3.5 s to 8.8 s, and where the arrival holds
  more energy than the response that follows it T20 is that of the gap too, as
  a click of 1 ms and, 0.3 s or 0.6 s later, the response of a hall of T = 1 s
  whose direct sound is as loud show, reading broadband T20 2.1 s to 5.0 s in 6
  of 8 records, with an EDT of 0.03 s or of 180 s to 740 s, as in 4.1.0, the
  one of 727 s flagged valid because its T20 is not;
  a response whose reverberation does not reach the octave at 1 kHz
  over the noise of that octave is not told from a direct sound with what a
  chain rings at its low edge, as a direct sound, a reverberation of T = 0.4 s
  under 250 Hz that holds a tenth of its energy and, 0.3 s after that has
  fallen 60 dB, a decay of T = 1 s as loud show over a background 70 dB down,
  reading broadband T20 1.00 s and T30 1.00 s, flagged valid, and EDT 10.3 s, as 19
  of 216 such records do, with a broadband EDT of 3.5 s to 15.7 s; clicks heard
  through a measuring chain 30 ms apart or closer, over a background 80 dB or
  more under them, are not told from a decay, because the ringing of the octave
  filter fills the time between them at 1 kHz, as 48 of 240 trains of uneven
  clicks through four chains show, four clicks 15 ms apart through a 40 Hz to
  16 kHz band-pass over a background 90 dB down reading broadband EDT 0.78 s,
  T20 1.29 s and T30 0.089 s; a hall measured through a chain that does not
  pass the octave at 1 kHz reads no decay time where its direct sound has met
  the background before its reverberation arrives, as one of 36 responses
  through a 20 Hz to 250 Hz band-pass does; a source or a microphone that rings
  inside the octave at 1 kHz for longer than the 10 ms window, as a resonance
  of Q = 12 there does for 26 ms, makes the direct sound of a hall a decay of
  its own, which its reverberation sounds again after, so that 8 of 24
  responses of T = 1 s with 80 ms or 150 ms after the direct sound, heard
  through resonances of Q = 3, 6 and 12, read no decay time, 6 of the 8 of Q =
  12 and 2 of the 8 of Q = 6, where 4.1.0 read T20 0.99 s to 1.00 s; the tail
  of the copy that the harmonic distortion of a sweep leaves ahead of the
  response fills the gap after the direct sound, so that of 32 responses of T =
  1 s and 2 s with 80 ms or 200 ms after the direct sound, deconvolved from a
  sweep of 4 s whose second harmonic lies 20 dB or 30 dB under it, two read as
  a decay that stops and give no T30 broadband, where 4.1.0 read 1.01 s, and
  one sounds again; and two more classes of record, not single records, still
  read as a decay, or as a decay that stops: a response of separate impulses
  repeated and stopped, as 18 of 24 responses of image sources repeated every 3
  ms or 5 ms do, 4 orders every 3 ms for 0.3 s reading EDT 1.98 s and T20 0.370
  s broadband; and decays of noise of T = 15 ms to 40 ms that follow one
  another 20 ms to 50 ms apart, with less than one 10 ms window of background
  between them, as 24 of 40 such records do, four of T = 40 ms 20 ms apart
  reading EDT 0.392 s and T20 0.109 s broadband, flagged valid.
- **The warning of a later sound says when to cut the record, and promises
  nothing of the cut.** Where that sound is not part of the response, as a
  distortion image of a swept sine or a second shot is not, `room_parameters`
  and `decay_time` say that the record can be cut before it and read again, and
  that the cut record need not read what was withheld, can lose decay times the
  whole one reads, as in a band that still decays at the cut, and can sound
  again itself. Of 74 measured records that sound again, each cut 50 ms before
  the instant its warning gives, 32 gain valid decay times in the octaves from
  63 Hz to 8 kHz, 75 in all, 12 lose 55 and six still sound again; in one-third
  octaves 136 are gained and 258 lost. The warning of a single band that sounds
  again says nothing of a cut: over the 38 records with such a band in octaves,
  one-third octaves or broadband, one before that band gives 11 valid decay
  times in the octaves from 63 Hz to 8 kHz and takes 194.
- **A band shown to hold a later sound is read as the record cut before it.**
  Where a record sounds again, `sound_strength` and `late_lateral_sound_level`
  left the later sound out of a band that ends in it, and `room_parameters`,
  `decay_curve`, `stage_support` and `interaural_cross_correlation` kept it.
  One rule now serves them all, asked of each band where the record first
  sounds again after one decay. A band is shown to hold that sound where the
  level it ends at stands over twice the level the record cut there ends at and
  over twice all it holds after its decay (over its last fifth, where its decay
  meets no background), or where it shows no decay over the whole record, meets
  its background in the cut one, and holds from the cut on over twice that
  background, each with 99 % confidence. It is then read as the cut record
  reads it (ISO 3382-1:2009, 5.3.3), what it holds after the cut is a level its
  decay times keep 10 dB clear of, and a `RoomAcousticsWarning` names the band
  and that level. The 125 Hz octave of a decay of T = 1 s that sounds again 2 s
  on, and ends in a noise of that octave 12 dB under its start, reads C80 6.68
  dB and Ts 51.5 ms, what the record cut before that sound reads, where 4.1.0
  read -26.1 dB and 47.2 s. A record that sounds again twice is cut at the
  first. Zeros after a record change nothing of this, unless the cut record
  holds no background either, as a computed response does not. `decay_time`
  reads the same bands so with an `integration_limit` or without one. An open
  window of `interaural_cross_correlation` closes where the cut record meets
  its background: two ears that share a direct sound and a later sound alone
  read 0.23 from 80 ms on in that octave, where 4.1.0 read 0.65, with an
  `AuditoriumWarning`. Where the cut record shows no decay to fit in such a
  band, or less than 30 dB of it, the warning says what C, D and Ts rest on. Of
  2346 measured records 74 sound again, and 23 of them hold such a band under
  one filtering or both, 56 bands in octaves and one-third octaves: 38 under
  both filterings, 13 time-reversed only and 5 forward only. No C50, C80 or D50
  of theirs moves by one just noticeable difference, C80 by 0.78 dB at most,
  and thirteen Ts do: twelve of the 158 Hz one-third octave of six records of
  the C4DM halls, such as 0.300 s to 0.193 s, and one of a 125 Hz octave there,
  0.369 s to 0.140 s. Two T20 and five T30 of two Detmold stage records,
  flagged valid with the later sound in the band, are withheld, and the record
  cut before it reads all seven within 1.8 % of them: the T20 of the 63 Hz
  octave of the Sommertheater from receiver R6 under both filterings (0.965 s
  and 0.961 s), its T30 at 316 Hz under both (1.150 s and 1.135 s) and at 251
  Hz forward (1.326 s), and the T30 at 63 Hz from receiver R3 under both (1.017
  s and 1.174 s).
  Four things stay as they were. The broadband response is not asked. A band
  shown to end only over what it holds before the direct sound is cut by
  `sound_pressure_exposure_level`, `sound_strength` and
  `late_lateral_sound_level` alone. A record that gets quieter after its later
  sound is read whole, and the cut record can read its bands differently: the
  50 Hz one-third octave of an outdoor record of Koli reads C80 15.1 dB whole
  and 24.8 dB cut. And a later sound inside a window that closes is still in
  it where its record goes back to its background; an entry below says which are
  told.
- **A record that ends under the background its decay met is read before that
  end.** A record faded out or gated at its end holds in its last tenth no
  background (ISO 3382-1:2009, 4.2.2.3) but what the edit leaves, 10 dB or
  more under the level the record held before it, and the analysis read that
  tenth as the background: the decay times of 5.3.3 then ran on over the level
  the record held, or a later sound was found where none was.
  `room_parameters`, `decay_time`, `decay_curve` and the auditorium measures
  now look for that fall on the broadband response, in half tenths from the
  end, and where the decay of the record cut before it has met its background
  before the level the record held starts, read the record to where that level
  falls, followed in 10 ms windows, on the offset of the record read to there;
  every band ends there, and earlier where its own level falls the same way,
  and a `RoomAcousticsWarning` (an `AuditoriumWarning` from the auditorium
  measures) says where the record is read to end. Two readings take only the
  offset of the record so read and say nothing: the cosine-weighted J_LFC and
  an IACC whose window is given its end, which integrate what their window
  holds. A decay of T = 1 s over a
  background 55 dB down, gated 40 dB at 6.5 s, read T30 5.67 s at 125 Hz and
  17 % to 74 % long in the other octaves, flagged valid, and 3.91 s and 14 %
  to 40 % in 4.1.0; gated, faded over its last 15 % or 40 %, or gated and
  followed by digital silence, it now reads in every octave as the record
  never edited, its 125 Hz T30 1.051 s to 1.053 s against 1.052 s. Gated after
  a later sound, or after it stops, it reads as that record unedited, which
  4.1.0 read with T30 of 22 s to 31 s flagged valid. Terry's Factory
  Warehouse, whose committed response holds its background for 11 s and then
  falls 40 dB under it, read in 4.1.0 T20 of 138 s and 101 s at 63 Hz and 125
  Hz, a 125 Hz T30 of 81.7 s and a broadband T30 of 30.6 s, flagged valid, and
  T30 5 % to 11 % over what its own first 11.8 s read, the W channel of the
  B-format response of the space; it now reads that channel within 0.5 % from
  250 Hz to 2 kHz and 1.0 % at 4 kHz. Problem C-12 of the benchmark of the
  Architectural Institute of Japan, a room of T30 11.4 s at 125 Hz measured on
  an offset of -130 and gated with it 9.6 s on, would read as a decay that
  stops above its background, and no T20 or T30: read to 9.533 s on that
  offset, it reads T20 and T30 in every octave, and T30, EDT, C80 and Ts
  within one just noticeable difference of the median of its implementers. St.
  Margaret's Church in York, whose bands end in gates one after another, read
  83 T20 and T30 over 3 s flagged valid in its 78 responses, and 152 in
  one-third octaves, read on the level the gates leave: none remains.
  The broadband response of two edited ends holds no such fall, and is still
  read to the end of the record: a record whose bands are gated one after
  another so that it never falls under a level it held, and the tail a linear
  deconvolution of a sweep leaves at the end of a response handed over as a
  bare array (ISO 18233:2006, B.5). Each of their bands is read to where the
  level it holds falls at once, as an entry below says.
  Values that move or are no longer read, each held in the tests: in St.
  Margaret's Church, six decay times under 3 s of three responses, whose
  record read before its gates sounds again, and seven T30 that move out of
  one just noticeable difference of OpenAIR's table for the space, the table
  of another receiver, where eight more move into it; the T30 at 250 Hz, 500
  Hz, 2 kHz and 4 kHz and the 63 Hz EDT of Terry's warehouse, 5 % to 15 %
  under OpenAIR's table for the space, which its gated end wrote; the 63 Hz
  and 125 Hz EDT, 250 Hz T20 and 500 Hz T30 of Creswell Crags from the
  boathouse, faded while it decays, and its C50, C80, D50 and Ts at 125 Hz and
  250 Hz, read with the background its bands hold and not the fade; the 63 Hz
  EDT of a hallway of the MIT IR Survey; and 141 values of EDT, C50, C80, D50
  and Ts in 32 of these records that move by more than one just noticeable
  difference, 64 of them the Ts of the church at 100 Hz and under, read with
  the level its gates leave as part of the decay.
- **A decay of two slopes is truncated where its slower part meets the
  noise.** ISO 3382-1:2009, 5.3.3 takes the point t1 where the background
  meets "a sloping line through a representative part of the squared impulse
  response". The line fitted from 5 dB under the maximum follows the first
  slope of a decay of two, and meets the noise while the band still stands
  over it: the integration stopped there, a tail at the first slope was added,
  and T20 and T30 read short, flagged valid. Where the band holds, from 10 dB
  over the noise to 10 dB under it along that line, more than twice what the
  line holds, and all it holds over the noise falls along a line that meets
  it before the last tenth of the record, the line is now drawn again through
  the slower part until two successive lines agree within 1 dB, as Lundeby et
  al. (1995) iterate that point, and gives t1 and the rate of the tail where
  it is 10 dB under the noise before that tenth begins. A band seen to rest on
  a background that steps down while the record runs keeps the line of its
  decay, and is read to the step, as the next entry says. A decay of T = 1 s
  and, from 25 dB down, of T = 4 s, whose 1 kHz octave reads T30 1.94 s with
  no noise, read 1.73 s over a steady noise 50 dB under its
  start in 4.1.0, and reads 1.89 s. `integration_limit` of `decay_time` is
  counted from the first line at the direct sound and reached where the later
  of the two lines falls to it: a limit under the noise is not reached on a
  decay of two slopes either. The regression records of a
  stairway in `tests/data/rir/snapshots.json` move with it, one position
  measured with two signals: in `air/stairway MLS` the T20 at 250 Hz from
  0.851 s to 0.862 s, the T30 at 800 Hz from 1.015 s to 1.033 s and at 1 kHz
  from 0.960 s to 0.985 s, and the T20 of those two by 2 ms; in `air/stairway
  sweep` the T30 at 1 kHz from 1.026 s to 1.034 s and four more by less than
  2 ms. The two T30 at 1 kHz lay 6.4 % apart, and lie 4.7 % apart.
  Over 2346 measured responses, read in octaves with each filtering of the
  decay and once in broadband, and 429 of them in one-third octaves with each
  filtering too, 74 values move by more than one just noticeable difference, 29
  are read that were not and 23 flagged valid no more: 21 EDT, T20 and T30
  whose decay, read up to its own t1, stands less over its noise than 5.3.2
  asks, and two C80 of 64 dB. `tests/room/test_rir_two_slopes.py` holds the 23.
  Of the values deposits
  print for a record in one-third octaves none changes sides of one just
  noticeable difference. Of the tables OpenAIR prints for a space, the 125 Hz
  T30 of the Live Room comes within one (0.492 s to 0.513 s, for 0.520 s) and
  a 1 kHz T30 of Koli National Park leaves by 0.0002 of one (1.5741 s to
  1.5750 s, for 1.5 s). The 125 Hz octave and the 250 Hz one-third octave of
  the second position in the ACE building lobby are two of the 23, their T30
  0.821 s and 1.078 s.
  What the record does not show is not read: a slower part it does not follow
  down to 10 dB under its noise before its last tenth, as in the first 2 s of
  the decay above over noise 3 dB weaker (T30 1.64 s, flagged valid); a slower
  part that holds less than twice what the line of the first slope does where
  that line meets the noise, 8 of 96 synthetic records of a decay that bends
  30 dB down reading a valid T30 6 % to 13 % short; and a noise that falls
  steadily while the band decays, which passes for a slower part: over one
  6 dB louder than in the last tenth, stepping down near the end of the record
  or fading, the 125 Hz
  octave of a decay of 1 s reads T30 1.15 s for 1.04 s, over one 10 dB louder that fades for 3 s the
  4 kHz octave of a decay of 0.5 s reads 0.67 s for 0.49 s, and a louder or
  longer fade reads longer still.
  `tests/room/test_no_decay_records.py` holds each. Of the measured records,
  the 63 Hz octave of St Paul's Hall holds such a fall in five of its
  microphones, some 15 dB over the 3 s after a decay of 29 dB with the source
  at +15 degrees. Two microphones of that source read T20 3.50 s and 3.65 s
  for 2.99 s and 2.85 s (the second 3.73 s for 2.89 s forward), one of the
  source at +45 degrees 3.38 s for 3.04 s, and two of the source at -30
  degrees T30 2.74 s for 2.45 s and, forward, 2.69 s for 2.44 s, where the
  sources at 0 and -15 degrees read T20 1.9 s to 2.5 s.
- **A band whose background stood and then fell at once is read to where it
  falls.** ISO 3382-1:2009, 5.3.3 has the line of the decay meet "a horizontal
  line through the background noise", and 4.2.2.3 asks for "the final background
  level following the decay". A noise that stands after the decay and falls
  while the record runs, as when a machine stops, or as the noise of each band
  of a response deconvolved linearly from a sweep and given as an array does
  (ISO 18233:2006, B.5), leaves in the last tenth of the record a level the
  decay never met, and the band was integrated over the louder noise down to it.
  `room_parameters`, `decay_curve`, `decay_time` and the auditorium measures now
  read such a filtered band to where that noise falls, and the level it held is
  its background, from which the validity flags count too. The band has to show
  the fall: in up to 64 cells, a level of four or more that falls by 5 dB near
  where the decay met it, or a steady one of eight or more that falls by 10 dB
  anywhere after the decay, with the decay 10 dB under it at the fall, 35 dB
  under the maximum of the band, or 15 dB under it and scattered no more than
  noise. A decay of T = 0.5 s over a noise 60 dB under its start, 10 dB louder
  until 3.4 s of 4 s, read T30 10.6 s in the 500 Hz octave, flagged valid, and
  reads 0.51 s. Six seconds of sweep, 1.6 s recorded after it, a room of 1 s and
  noise 30 dB under read as an array gave T30 up to 3.4 s in the octaves from
  125 Hz to 8 kHz, all flagged valid, and gives each within 2 % of the room's.
  In the Ely Lady Chapel, whose noise falls by 5 dB to 10 dB, the 8 kHz
  one-third octave of one position read T30 1.90 s, and reads 1.63 s. A band of
  a record that sounds again, read as the record cut before the later sound, is
  read to a fall before that cut too: with a decay of 0.3 s, a noise 34 dB under
  its start that falls 12 dB at 1.6 s, and a burst at 2.1 s with a louder noise
  after it, the octaves from 1 kHz to 4 kHz read Ts within 0.5 ms of the 20 ms
  to 23 ms of the decay alone, and C80 within 0.1 dB of it. Against the level
  just before the burst Ts would read 47 ms to 61 ms, and C80 3.2 dB to 3.5 dB
  low. A band read to such an end, its own or that of the whole record, ends in
  its background also where digital silence follows the record: the 1 kHz octave
  of a decay of 0.6 s over a noise 25 dB under it that falls 12 dB, with zeros
  after it, read Ts 0.20 s in 4.1.0 and reads 43 ms, as without them. Of 2346
  measured responses in octaves, and in one-third octaves too where a band of
  them shows such a fall, 25 change with one filtering of the decay or both: 61
  values move by more than one just noticeable difference, 27 are read valid
  that were not read and 15 get their flag. No broadband value moves. In 57 of
  the measured responses with a lateral or a second ear channel the auditorium
  measures move by 0.02 dB at most, but in three where the 4 kHz or the 3.15 kHz
  band loses a noise that falls: ST_late by up to 2.4 dB and L_J by 0.7 dB in a
  mine. Seven T30 of one-third octaves are no longer read, with either
  filtering, because their decay starts less than 45 dB over the level it rests
  on: two of Ely (2.82 s and 3.45 s), three of the ACE corpus (1.12 s, 1.39 s
  and 2.35 s) and two of BBC Maida Vale (0.70 s and 0.76 s). One of them agreed
  with a published value, the 5 kHz T30 of the first response of ACE room 403a
  (1.124 s, for the authors' 1.125 s), by half a decibel of range; the others
  lay 66 % to 181 % over the T20 their band reads now. On synthetic records,
  right T30 are withheld for the same reason: 32 of 1944, 28 of 3888 and 5 of 72
  readings of three families. A table that was read with the noise left in moves
  away: the 1 kHz octave of St. Margaret's Church from its receiver 5 reads T30
  1.330 s, 1.01 just noticeable differences under OpenAIR's 1.40 s, for 1.355 s.
  Others end further from their published value too, all shorter than before.
  Four of them were already over three of those differences under it: the 63 Hz
  octave of St. Margaret's receiver 14, third configuration, goes from 8.5 to
  9.5 of them under it and that of receiver 8 from 5.9 to 7.2, and the 8 kHz
  octaves of Terry's Factory Warehouse from 3.4 to 4.7 and of York Minster from
  3.8 to 4.1. Four more move by 0.6 of one at most: the 1.25 kHz one-third
  octave of St. Nicholas receiver 19, which stays within one, and in All Saints
  North Street the 8 kHz octaves of receivers 2 and 3 and the 500 Hz octave of
  receiver 4. Read to the end of the record as before: the broadband response,
  which the same 10 dB step still makes read T30 11.8 s; a band not shown to
  hold the later sound of a record judged to sound again, as the end of a
  deconvolved array can be, and every band of one that stops over its
  background; a noise that falls in two steps, by less than 5 dB or inside the
  last tenth of the record, or that is not steady; one that falls steadily in
  decibels; and one that fades slowly beside the cells: 10 dB lost over 0.4 s of
  a record of 4 s are read as a fall in the octaves from 250 Hz to 4 kHz, and
  over 0.6 s in two of the five. `nonlinearity_t30` over 10 permille and
  `curvature` over 10 % show most of these.
  `tests/room/test_no_decay_records.py` and
  `tests/room/test_deconvolution_tail.py` hold the rule and its limits.
- **A response made of separate arrivals reads its own energy ratios.** A
  response computed from image sources, or a direct sound and a few
  reflections with digital silence between them and after the last, holds
  no background noise to truncate at and no decay to continue past its end.
  `room_parameters`, `decay_curve` and `decay_time` integrate each of its
  bands whole, nothing taken out and nothing added, as the auditorium
  measures do, and C50, C80, D50 and Ts are those of the record in every
  band and with either `decay_filtering`, whether the record ends on its
  last arrival or zeros follow it, as long as it runs past 50 ms or 80 ms.
  A direct sound and a reflection of half its pressure 200 ms later read
  Ts = 40 ms and D50 = 0.8 in every octave band. 4.1.0 read such a response
  right only with zeros after it: on image-source responses of orders 1 to
  5 as `image_source_rir` returns them, its Ts was up to 670 ms off
  broadband and 4.3 s off in the octave bands. No decay time, EDT included,
  is read within 10 dB of the energy of the last arrival, so a pair gives
  no T20 or T30, and no EDT while its reflection lies within 20 dB of the
  whole energy, while the long train of an image-source response keeps
  its T30.
  Where the last arrival comes before 50 ms or 80 ms and zeros follow it
  past that limit, the late part is none: D50 is 1, and C50 or C80, the
  ratio of the early part to none, is NaN. A record that ends on its last arrival before 50 ms or 80 ms says
  nothing of what follows, and D50 and C50, or C80, are NaN. A record
  stored on integers whose background noise lies under half a step rounds
  most of its last tenth to zero as well; the one-step scatter left there
  is read as its noise, which is subtracted and truncated at as before.
- **A band that decays less than 15 dB reads its energy ratios from its
  samples.** ISO 3382-1:2009, 5.3.3, Equation (3), continues a decay cut at
  its noise by the line fitted to it, and a band that falls less than 30 dB
  before its noise floor or the end of the record already had C50, C80, D50
  and Ts flagged as resting on that tail. Under 15 dB the line runs from 5 dB
  under the peak through less than 10 dB of decay, too short to carry a tail
  that holds a tenth or more of the energy, and the tail sent C80 low and Ts
  long by more than their just noticeable differences of Table A.1: the
  1 kHz octave of a 1 s decay cut 0.3 s after its direct sound read C80
  1.26 dB and Ts 138 ms for the 3.28 dB and 71 ms of the whole record. Such a
  band now reads C50, C80, D50 and Ts from its samples up to its noise floor
  or the end of the record, as 5.3.3 reads a decay up to its point t1, and
  reads 3.49 dB and 66 ms; EDT, T20 and T30 keep the line, and a
  `RoomAcousticsWarning` of its own says no tail was added. A band
  read to a stop short of its record, its line drawn down to the stop, keeps
  its tail.
- **A band buried in its noise has the noise taken out where the record shows
  it.** A band that stands too little over its noise to fit a decay line was
  integrated whole, the noise of all the record in, which is right for a band
  whose record ends in its own decay and wrong for one that lies in its noise.
  `room_parameters` now reads a band with no line as lying in its noise where
  its record shows it, by four premises, two of them held to the 1 dB just
  noticeable difference of C80: it meets the level the record ends at within
  the first half of what is read of it; what it holds after that meeting, less
  the power of that level, would change its energy by less than 1 dB; its
  second half keeps that level within 1 dB at two standard errors, falling or
  rising; and its maximum stands 15 dB or more over it. A record that holds its
  background before the direct sound must end in it as well. C50, C80, D50 and
  Ts are then read up to where the band meets its noise, less its power, with
  nothing added, and a warning says so of the lowest such band, apart from the
  one that names the lowest other band with no line. With white noise 30 dB
  under the peak of the Nikolauskapelle, the 4 kHz octave of two seeds in four
  read C80 -12.8 dB and -13.1 dB, D50 0.043 and 0.041 and Ts 4.72 s in 4.1.0,
  and reads 6.04 dB and 5.24 dB, 0.709 and 0.719, and 42 ms, for 4.25 dB, 0.650
  and 67 ms without the noise; the other two keep their values. A record that
  holds nothing before its direct sound cannot tell the level its band ends at
  from a background: a band that passes the four premises is read less its
  noise there too, nothing is taken off the others, and a
  `RoomAcousticsWarning` names the lowest of them where that level, were it
  noise, would move C80 by more than 1 dB, and by how much. With noise 7 dB under the start
  of a 1 s decay, the four lowest octaves of such a record read C80 some 13 dB
  low and said nothing, and now the 125 Hz one is named.
- **A record that ends over its background is no longer read as if it ended in
  it.** A record that holds a background before its direct sound and ends over it
  does not show the final background level that ISO 3382-1:2009, 4.2.2.3 asks of
  it, and what it ends at is the response still decaying, a later sound or a
  louder background. Its bands took that level for their noise, or held it whole,
  with nothing said. A band that rises to that level from a lower stretch is now
  read as the record cut there reads it, as a decay does not rise: a decay of T =
  0.8 s with a low-frequency sound over the end of the record reads C80 10.15 dB
  in the 125 Hz octave, for the 10.14 dB of the decay alone, where it read -0.18
  dB. It is cut only where that moves its C80 or its Ts by more than a just
  noticeable difference (Table A.1), no decay time of it is read within 10 dB of
  what was left out, and a warning says where the cut is. A band whose decay line
  met that level while the band goes on falling after it is read to its last
  sample with nothing taken off: a decay of T = 2 s cut 0.5 s after a direct
  sound 10 dB stronger reads C80 12.4 dB in the 250 Hz octave, for 12.5 dB in the
  record not cut, where it read 28.5 dB. The standard prints no reading of such a
  record: these, and the levels they are held to, are this library's. A constant
  offset that runs through the record does not hide that it ends over its
  background: the two powers are compared about it where it stands 10 dB or more
  over the noise. `decay_time`, `decay_curve`, `sound_pressure_exposure_level`,
  `sound_strength`, `late_lateral_sound_level`, `early_lateral_energy_fraction`,
  `stage_support` and `interaural_cross_correlation` read the bands the same way.
  What a band met is told with no `integration_limit`, and the limit of
  `decay_time` then stops that reading of it: asked from where the limit stops the
  integral, a band still decays, and a noise louder than the one before the direct
  sound would be read as its decay.

  Any other band says that the record does not show the level: `room_parameters`
  names the lowest one with no decay line where that level would move C80 by
  more than 1 dB, `decay_curve` says it of the curve of such a band, and the
  warning of the lowest band that decays less than 30 dB says that the level it
  meets is not shown to be background noise, or that it was read as the decay.
  `sound_pressure_exposure_level`, `sound_strength` and
  `late_lateral_sound_level` give an `AuditoriumWarning` for a band that was cut
  where what was left out would add more than 1 dB to its level, and say nothing
  of one cut for its C80 or Ts alone; they give one too where the level a band
  ends at, taken from every sample, would move its own by as much. Only
  `room_parameters` says that a band was read to its last sample, though the
  levels, the decay times and the curve move with it: the late lateral level of
  the 250 Hz octave above goes from 1.1 dB to 17.3 dB, for 17.1 dB in the record
  not cut. `decay_curve` also says when it reads a band as the record cut before
  a later sound, which it did without a word. The warning of a record of
  separate arrivals, which said that the C, D and Ts of a band on a decay line
  of its own were those of the record, now names it, and that of `decay_time`,
  which gives none of the three, no longer speaks of them. The bound given for a
  band of a record that holds nothing before its direct sound is no longer given
  for one whose noise was taken off.

  Over synthetic records of that kind in octaves and one-third octaves, C80 within
  1 dB of the record not cut goes from 4602 to 5488 of 6144 bands of decays cut
  short, and from 7411 to 8636 of 8640 with a later sound over the end; none of
  these that was within 1 dB is lost. Of 2346 measured responses it moves four
  125 Hz octaves of the C4DM Great Hall, whose Ts goes from between 477 ms and
  652 ms to between 106 ms and 198 ms, and one-third octaves up to 250 Hz in 21
  responses, by up to 7.5 dB of C80; no validity flag changes and no value with a
  published one beside it comes within one just noticeable difference of it or
  leaves it. In two of those four octaves `stage_support` moves too, by 0.25 dB at
  most early and 0.7 dB late, and `decay_curve` ends 0.79 s and 0.37 s after the
  direct sound, for 1.94 s. Of the octave curves from 125 Hz to 4 kHz of the 139
  responses that end over their background or hold a later sound, 30 of 834 gain a
  warning.

  Declared: a late sound of the response itself, a strong reflection or the
  energy of a coupled space, is left out as a later sound is where the record is
  cut soon after it, and C80 can then read more than 10 dB high (in 320 readings
  of 160 synthetic responses with such a sound, 43 of 1662 octave C80 within 1 dB
  are lost and 59 gained, and 79 of 5034 and 171 in one-third octaves); a steady
  sound louder than the background before the direct sound can be read as the
  decay of a band cut while it falls into it (2 of 167 octave C80 within 1 dB are
  lost in 32 synthetic readings, and 1 of 459 in one-third octaves); a narrow
  band can be read as still decaying by its own scatter (one T20 and one T30 flag
  in 72 synthetic readings in one-third octaves of a noise that steps up, and a
  C80 of 9.7 dB for 17.7 dB in the 125 Hz one-third octave of a record with a
  later sound); an EDT of a band read to its last sample can lose its flag and
  keep its value, as its `early_decay_range` is then a lower bound (18 of 202
  right octave EDT in 80 synthetic readings of two slopes cut short, where the
  wrong T20 flagged valid go from 122 to 56); and the two filterings can answer
  apart for one band. Where every band decays 30 dB or more and none rises
  nothing is said, though a band can still be read as its own decay. Nothing is
  asked of a record whose broadband response ends within 10 dB of what it holds
  before its direct sound, whatever one band ends in, nor of one that starts at
  its direct sound: the decay of 2 s above, read from half a millisecond before
  that sound, gives C80 15.9 dB and 27.8 dB in its two lowest octaves, for 13.8 dB
  and 12.5 dB in the record not cut. What a record lost when it was cut does not
  come back: of the 6144 bands above 656 stay more than 1 dB off in C80, 8 of them
  with none and 16 by more than 3 dB, 12.6 dB at most, and 2052 more than 10 ms off
  in Ts, all in results that carry a warning. No measured record has a truth to
  hold the readings to: the four octaves of the Great Hall come nearer to those of
  the same hall that show a decay line, which does not prove the cut.
  `stage_support` and `early_lateral_energy_fraction` say nothing of the cut: an
  entry below says what the first does with a sound inside its windows.
- **A stage support that holds a sound beside the decay is not read.** The
  windows of ISO 3382-1:2009, Equations (C.1) and (C.2), close at 0.1 s and 1 s,
  and `stage_support` counted as support whatever the record held between their
  limits. It is now NaN in a band that holds inside the window a sound that is
  not shown to be its decay, where that sound moves the level of the window by
  more than 1 dB, and an `AuditoriumWarning` names the bands. A band holds it
  from where its record is cut, if `room_parameters` reads it as the record cut
  before a later sound; or, in a record that ends over the background it held
  before its direct sound, from the lowest stretch of a band whose decay met a
  background 10 dB or more under the level it ends at. The standard says
  neither: 4.2.2.3 asks for a record that reaches its background. A decay of T =
  0.4 s with a sound under 400 Hz held from 0.8 s after its direct sound on read
  ST_Late -4.8 dB, -4.1 dB and -11.3 dB in the 125 Hz, 250 Hz and 500 Hz
  octaves, for the -19.4 dB, -20.6 dB and -18.6 dB of the decay, and reads none
  of the three; the 1 kHz octave reads -20.1 dB, for -20.5 dB. Digital silence
  after the record changes nothing of it. What the sound adds is the energy of
  the window as it is read, cut and then filtered, less that of the window
  closed where the sound starts and less the level the band held just before.
  In 2736 synthetic records with a later sound, 2032 late supports more than 1
  dB from the decay alone are not read, and none within 1 dB of it is lost. One
  can be, where the sound adds about 1 dB: of 1800 random records in octaves
  and 350 in one-third octaves two supports are, 0.9 dB off with that sound in.
  Of the octave supports of the 1871 measured responses long enough for the late
  window (of 2346) none is withheld for it. In one-third octaves, read of the
  117 of them that a later sound or their end can reach, two late supports of
  the 125 Hz band, 3.97 dB and 1.93 dB, are not read: one record of the Great
  Hall and one of the Octagon of C4DM, whose records end in a low-frequency
  sound.

  **A late support in a band that shows no decay to fit** is given as before,
  and an `AuditoriumWarning` names the bands where the record ends over the
  background it held before its direct sound and the level the band ends at
  would move the window by more than 1 dB. A low sound louder than the decay
  leaves no line, and no point it starts at: such a sound 6 dB over the first
  50 ms of the decay reads ST_Late 11.3 dB, 12.0 dB and 3.9 dB in those three
  octaves. That level can also be the response still decaying: of the 1800
  random records it names 1196 supports that are wrong and 194 that are not.
  The 125 Hz octave of 16 measured responses of those two halls gains it.

  `interaural_cross_correlation` with a window that closes still correlates it
  whole, and warns where such a sound moves the coefficient by more than 0.075,
  the difference B.4 assumes, whatever it adds to the level of an ear, or, in a
  window that opens after that sound and has nothing to compare with, where it
  moves that level by more than 1 dB. In 1728 synthetic readings of windows that
  close at 0.5 s and 1 s, 336 lie further than 0.075 from the two decays alone,
  183 of them are told, and none of the rest is: 19 of the 183 move the level of
  either ear by less than 1 dB. Withholding them by the rule of the supports
  would lose 47 coefficients that lie within it.

  Declared: not every sound inside a window is told. It is read with nothing
  said in a record that goes back to its background after it; in one whose
  broadband level ends less than 10 dB over the one before the direct sound, or
  that holds nothing before it; in a band whose decay line met no level that was
  taken off it; in the early support and the correlation of a band that shows no
  decay to fit; and within the first 80 ms, where `early_lateral_energy_fraction`
  and the C80 and D50 of `room_parameters` close: of 2268 synthetic readings of T
  = 0.05 s to 0.15 s none is shown to hold a sound that early. One that comes in
  before the decay has met a background can be taken for that background and off
  the whole window: with a sound under 400 Hz from 0.4 s on in a decay of T = 1.2
  s, the late support of the 125 Hz octave reads -20.8 dB for -11.8 dB in one
  realisation, and is NaN in another, with nothing said.
- **A window that closes is asked the cuts of the samples it is cut from.** A
  cut puts a step into every band (ISO 3382-1:2009, A.3.4), and in a band read
  as the record cut before a later sound `stage_support`,
  `interaural_cross_correlation` and `early_lateral_energy_fraction` asked those
  of that cut record, which has no cut where the window closes later. A decay of
  T = 0.4 s with a sound under 100 Hz that runs through the end of the late
  window read ST_Late -0.45 dB in the 250 Hz octave, for the -20.36 dB of the
  decay, 94 % of it what the cut at 1 s delivers there. It is now NaN, with the
  warning of a band that holds little but the cuts of its window. The 500 Hz
  octave of that record read -7.3 dB for -20.2 dB, where the cut delivers less
  than half of what the band holds: that step is part of what the later sound
  adds, and the support is not read for it. In a band not shown to hold a later
  sound, a cut that delivers less than half is still not told.
- **Digital silence after such a record no longer hides what it ends in.** Zeros
  after a record say that it was recorded whole, and each band held the energy
  of its samples with nothing asked: half a second of zeros after the record of
  the low-frequency sound above brought the C80 of its 125 Hz octave back to
  -0.18 dB with no warning, and an EDT read on what a band ended in was flagged
  valid. A window laid over a measured decay is such a record too, so its bands
  still hold their samples, but for what can be told apart from a window. A band
  that rises to the level it ends at is read as the record cut before it where
  that cut record ends in the background held before the direct sound (10.15 dB,
  as without the zeros). A band whose decay met a background inside the record,
  10 dB or more under the level it ends at, is read up to there. A band whose
  line met a level within 10 dB of what it holds before the direct sound, and
  that is shown to keep it, ends in that background, which is taken off: a sound
  under 250 Hz over the end left the noise of the whole record in the 1 kHz
  octave, C80 12.8 dB for 16.0 dB, and it reads 15.9 dB. No EDT is read within
  10 dB of what the band holds over its last tenth, and `truncation_level` of
  the early curve of `decay_curve` is that level where it is the higher one
  (-17.8 dB for -42.8 dB in the 4 kHz octave of a 2 s decay cut at 0.3 s). Three
  things the record cannot tell are said, once a call, of the lowest band of
  each: that a band rises to a sound it keeps; that its decay line met the level
  it ends at, which is kept and can be a background; and that it is read up to a
  background it met before, where what it holds after that would move C80 by
  more than 1 dB, Ts by more than 10 ms or a level by more than 1 dB.
  `room_parameters`, `decay_time`, with an integration limit or none, and
  `decay_curve` say it in a `RoomAcousticsWarning`, and the auditorium measures
  in an `AuditoriumWarning`. The broadband response with no decay line has the
  warning of the record that no silence follows. The warning of a record of
  separate arrivals with zeros after it no longer says that the level a band
  ends at was taken off, as it was not.

  Over synthetic records with a later sound over the end and 0.5 s of zeros, C80
  within 1 dB of the record without that sound goes from 6459 to 8625 of 8640
  bands, none that was within 1 dB is lost, and the readings with one further off
  and no warning go from 310 of 1152 to none. The EDT flagged valid and more than
  5 % off go from 814 to 26, and those within 5 % from 3712 to 4334. Of 2346
  measured responses 219 end in zeros, 24 end over their background and one does
  both: it gains the warning of a level met, and one of its bands moves, by
  0.0003 dB of C80 in the 10 kHz one-third octave.

  Declared: a window laid on purpose keeps its C, D, Ts, T20 and T30 and its
  levels unless it closes just after an echo that comes in once the decay has
  met its background. That echo reads as a later sound: over 120 synthetic
  windows of dry rooms that close 20 ms to 60 ms into one, C80 stays within 1 dB
  of the whole response in 144 of 480 octaves and 63 of 120 broadband responses,
  where all did before, and each loss is said. A window can carry the
  second warning (30 of 229 windows of 50 ms to 500 ms laid over 59 measured
  responses). 31 EDT of those windows are no longer read, 7 of them flagged
  valid, and in 512 synthetic windows cut while the sound decays so are 100 that
  were within 5 % and not flagged. A filtered band with no decay line that does
  not rise is read from its samples and nothing is said of it: 18 of those 512
  have a C80 more than 1 dB off with no warning, as before. In the records with
  a later sound above, 2 right T20 are no longer read, and 27 right EDT lose
  their flag: the band is read as it is without the zeros, and has none there
  either. A later sound that starts before the decay has met the background
  stays in the values with zeros after the record, and is said: with sounds of
  that kind 263 of 432 octave C80 are within 1 dB, for 234 before.
- **The lateral fraction says when noise moves it.**
  `early_lateral_energy_fraction` takes the noise of a band out of its two
  windows where it is known in both records, and now knows it as well in a band
  with no line whose record shows it lies in it, as `room_parameters` reads it;
  `stage_support` takes it out of its three windows the same way. Where the
  noise moves J_LF by more than its 0.05 just noticeable difference (ISO
  3382-1:2009, Table A.1), an `AuditoriumWarning` says whether it was taken out
  of both windows, was told in one record only and left in both, or, with the
  cosine weighting, could not be taken out; and where a record cannot tell the
  level a band with no line ends at from background noise, whether that level,
  were it noise, would move J_LF that much. With the cosine weighting the
  warning also comes where the noise moves J_LFC that much and J_LF less, as a
  noise that holds the same share of two responses in proportion does: with
  noise 7 dB under the start of one decay in both records the 1 kHz octave
  reads J_LFC 0.423 for 0.509. Each case is said apart, of its
  lowest band, and none of a record that ends above the background it holds
  before its direct sound. With noise 7 dB under the start of a 1 s decay,
  every one of six records tried held a band more than that difference off, up
  to 5.8 times with nothing before the direct sound and 4.1 times with 50 ms of
  it in 4.1.0 (3.5 and 5.2 times now), and nothing was said; all six are now
  warned of, and none of them with the noise 25 dB, 40 dB or 60 dB under.
- **`late_lateral_sound_level` truncates its integral at the noise floor.**
  The late lateral energy was integrated to the end of the record, so the
  level grew with the length of the recording. It is truncated where the
  fitted decay meets the noise and the tail compensated, as the integral of
  the sound strength is.
- **Sound strength and the late lateral level ask a band with no decay what it
  ends at.** The mean noise power is taken out of a band that shows no decay to
  fit where the record ends in its background, and the record can do so while
  the band does not. `sound_pressure_exposure_level`, `sound_strength` and
  `late_lateral_sound_level` now ask the band. In a record that sounds again
  after its decay, a band shown to hold the later sound (above), or to end over
  the level it holds before the direct sound, is read up to where the record
  sounds again (ISO 3382-1:2009, 5.3.3): a 1 s decay with a noise in its
  125 Hz octave from 2 s on reads L_pE 30.54 dB and L_J 16.94 dB there, what
  the record cut before that noise reads, where 4.1.0 read 55.41 dB and 23.75
  dB. A band that ends over the first of the two and not over the second, and
  that the record cut before the later sound finds buried in its noise, has the
  level taken out instead: its background is louder after the direct sound. In
  a record of one decay, a band shown to end over what it holds before the
  direct sound, and to decay all the way to that end, keeps every sample:
  the St. Nicholas Chapel with 0.5 s of noise before it, cut 0.51 s after its
  direct sound, reads 43.41 dB to 43.51 dB in its 125 Hz octave over four draws
  of the noise, for 43.90 dB of the whole response, where 4.1.0 read 43.50 dB
  to 50.34 dB. A level is shown to stand over the other where it exceeds twice
  it with 99 % confidence on the scatter of the two. A band that keeps its
  level, goes flat or comes up to its end finds there a background louder than
  the one before its direct sound, as in a record whose pre-roll was cleaned,
  and has it taken out. An `AuditoriumWarning` names the band wherever the
  later sound left out, or the level kept, is worth more than 1 dB, and one
  that kept a later sound as well. A record with nothing before its direct
  sound gives no background to ask a band of one decay against, and the same
  chapel then reads 2.1 dB to 2.4 dB low.
  The three functions read each band up to the t1 the room functions do, so
  the rules of t1 above move their levels too. Read before its fade, Terry's
  Factory Warehouse no longer adds 18 s of its background to its 100 Hz
  one-third octave, L_pE 34.62 dB for 35.38 dB, and the 63 Hz octave of
  Creswell Crags from the boathouse, whose noise alone holds 34.12 dB of the
  35.14 dB it read, reads 26.11 dB and no L_J. Read down to its slower part,
  the 125 Hz octave of two positions of the C4DM Octagon reads 26.90 dB and
  24.02 dB for 26.18 dB and 23.13 dB, where all the band holds over its noise
  is 26.98 dB and 24.57 dB.
- **The decay line a plot draws is the fit the decay time comes from.**
  `.plot()` of a `DecayCurve` drew a line fitted apart from the analysis; it
  now draws the line each decay time is read from, and none where the decay
  time is NaN.
- **`stipa` no longer reads the cuts of a record as modulation.** A record
  cut out of a signal that does not stop switches every out-of-band tone on
  and off in the eyes of the analysis filters, and the ringing of the two
  cuts entered the modulation sums. On the signal of the filter test of
  IEC 60268-16:2020, C.4.2, a tone 41 dB above the carrier one octave below
  it, a record that starts 4 ms into the signal read 2.07 and 1.71, limited
  to 1, and one that starts on a zero of the tone 0.98 and 0.88. The time
  each band takes to ring out, 30 reciprocal bandwidths (0.34 s in the 125 Hz
  band, 5 ms in the 8 kHz band), is left off both ends of the band before its
  envelope is smoothed, and both read within 0.008 of the 0.969 the slope of
  the filter gives, wherever the record is cut. The same test in the 8 kHz
  band reads 0.869 to 0.871 against the 0.871 of its slope. The shortest record accepted is 1.76 s, where it was
  1.59 s.
- **Stage support below 250 Hz is the stage's and not the filter's.** With the
  windows cut after the band filter, the 10 ms of direct sound rang into the
  early window: the 125 Hz octave band read ST_Early 7.9 dB high and ST_Late
  4.7 dB high on synthetic responses, and the 63 Hz band 21 dB and 12 dB.
- **`loudness_moore_glasberg_time` passes through the rows of Table 1 below
  100 Hz.** The rows below 100 Hz, from 20 Hz to 80 Hz, stand 5 to 20 Hz
  apart, and the corners of the straight lines between them are sharper than
  the 128 ms of the filter of clause 7.2.1 follow: a filter designed on those
  lines missed the row of 20 Hz by 0.35 dB and that of 25 Hz by 0.27 dB. The
  filter is now designed again until it passes through each of those rows
  within 1e-6 dB, at every sampling rate and with an
  `eardrum_transfer_function`; nothing moves from 100 Hz up, nor the 1 sone of
  a 1 kHz tone at 40 dB. Rows of an `eardrum_transfer_function` too close
  together for 128 ms to hold them all, such as a dip a few hertz wide, are
  not forced: the design kept is the one that departs least from the straight
  lines between them. A free-field tone of 25 Hz at 90 dB read 3.7 % below the
  program published with ISO 532-3 and now reads 0.31 % below it, and one of
  31.5 Hz within 0.05 %, where it read 2.0 % below. One of 20 Hz at
  100 dB goes the other way, from 0.95 % to 5.2 % below the program, whose own
  filter leaves the table there: it falls steeply below its first row and
  stands 0.37 dB above the straight line at 22.5 Hz, which the old miss of
  0.35 dB at 20 Hz imitated by accident.
- **The row at 10 lg G = -19.0 of Table 4 in `loudness_moore_glasberg_time` is
  the printed 7.3366.** The parameter A of that row of ISO 532-3 Table 4 was
  held as 7.3360. No result changes at the precision of any output.
- **`barrier_insertion_loss(method="exact")` takes the argument of
  Attenborough's Eq. (9.19d) as printed.** The factor 2 under its square root
  was left out, so the argument of the diffraction integral was a factor
  sqrt(2) too small and each frequency read the insertion loss that
  Eq. (9.19) gives one octave lower. The rigid thin screen now agrees with
  that equation to 1e-9 dB and tends to the edge-diffracted asymptote of
  Eq. (9.13) deep in the shadow. The insertion loss of a screen with no
  ground rises, the more the deeper the receiver is in the shadow, towards
  10 lg 2 = 3.01 dB: with the edge 1 mm above the sight line midway along
  100 m it rises by 0.02 dB to 0.2 dB in the octave bands from 63 Hz to
  8 kHz. For a 4 m screen 50 m from a source 1 m high, the receiver 1.5 m
  high at 100 m, the octave bands from 63 Hz to 8 kHz rise by 1.0 dB to
  3.0 dB and their mean from 12.9 dB to 15.0 dB; with a 4 m top width
  (`thickness_m`) they move the same, and the coherent four-path model over
  grassland moves by -2.0 dB to +3.0 dB. The Kurze-Anderson method does not
  change.
- **The directivity index of `radiating_piston` is the closed form of Beranek
  & Mellow.** It was integrated over the hemisphere on a grid of 2001 angles,
  which read 2.2e-7 dB high at low ka and 1.1e-3 dB high at ka = 100. It is
  now Q = (ka)^2 / R1(2ka), Eq. (4.143) with the radiation resistance of
  Eq. (13.117), and agrees with an adaptive quadrature of the hemisphere
  integral within 4e-13 dB from ka = 1.8e-4 to 100. `piston_resistance` sums
  R1 from its power series up to x = 2: the difference 1 - 2 J1(x)/x lost
  its digits as x shrank, 1.3e-8 of the value at x = 3.66e-4, and came out
  negative at x = 1e-8.
- **`atmospheric_parabolic_equation` integrates the pole of the ground
  reflection.** The pole of the reflection coefficient
  R(kz) = (kz Z - k0)/(kz Z + k0) of Salomons Eq. (H.28) was sampled with the
  rest of it, and R(0) = -1 for any finite impedance: wherever the pole came
  near the spacing of the wavenumber grid, that sample and its neighbours
  moved the level, more with every step. At 500 Hz, source and receiver 2 m
  high, the level at 500 m over a rigid ground (Z = 10^6) read 0.40 dB low
  with a 150 m grid and 2.18 dB low with a 20 m one, over Z = 100 + 100i
  4.8 dB low with a 40 m grid, and over Z = 1000 + 1000i it grew without
  bound, to 187 dB; at 343 Hz with a 150 m grid a ground of Z = 3 read 34 dB
  high at 250 m. The pole is now integrated in closed form by the residue
  theorem of Eqs. (H.32) to (H.37), where it cancels the surface wave of
  Eq. (H.49), and the transform integrates what is left, which has no pole:
  the first four read within 0.01 dB of the closed form, the range step no
  longer moves them, and the last reads within 0.01 dB of Weyl-Van der Pol.
- **`AtmosphericPEResult.level_at_height` reads the height it is given.** The
  field was thinned to about 400 heights and the level was that of the
  nearest one: with a 600 m grid at 250 Hz a receiver at 1 m read the level
  at 1.44 m, 0.34 dB off. Every height of the grid is kept, and between two
  the relative amplitude, the pressure over the free-field pressure, is
  interpolated; over grassland at 250 Hz and 500 m the level is within
  0.01 dB of Weyl-Van der Pol for grid tops from 80 m to 1200 m. The field
  takes more memory with it, and on the default grid, whose steps follow the
  wavelength, the memory grows with the square of the frequency: about 70 MB
  at 1 kHz where it took 10 MB, 1.1 GB at 4 kHz and 4.4 GB at 8 kHz where it
  took 75 MB. A smaller `max_range` or `max_height_m` bounds it.
- **The rotorcraft chain attenuates each band by the SAE method and weights it
  with the A values of IEC 61672-1 Table 3, as ECAC Doc 32 states.**
  `atmospheric_adjustment` and the event chain took the pure-tone attenuation
  of the excess path, α(f) (r − 60) of Doc 32 Eq. 15, as the attenuation of
  the band. Section 5.2 infers the band attenuation from it by the SAE method
  of Rickley et al. (ARP 5534), and both now apply it: over 1 km at 1 kHz the
  attenuation goes from 6.19 dB to 6.27 dB, and at 10 kHz from 98.9 dB to
  88.2 dB. `RotorcraftAtmosphere(atmospheric_method="sae")` is now the
  default and maps the attenuation of the excess path, where it took the
  difference of the mapping over r and over 60 m; `"iso9613"` keeps the pure
  tone. The A-weighting of Eq. 25 was the analytic curve at the nominal band
  frequency, up to 0.28 dB from the Table 3 value (at 16 Hz). The two errors
  almost cancelled: beyond 1.5 km, the R22 approach over hard ground of the
  NORAH2 verification cases read 0.011 dB above its printed history on
  average, and either fix alone would have moved it to 0.045 dB above or
  0.032 dB below. With both it reads 0.001 dB above, with an rms of 0.004 dB,
  against levels printed to 0.01 dB.
- **`loudness_ecma` gives the 1 sone_HMS of its calibration tone.** The
  autocorrelation of each band of ECMA-418-2:2025 was normalized with the
  constant of Formula (29) under the square root of the two block energies,
  where the formula adds it to the root. In a quiet band the 1e-12 outweighed
  the product of energies, so the flanks of a tone lost their tonal loudness:
  the 1 kHz tone at 40 dB SPL read 0.9845 sone_HMS, 1.55 % short of the value
  the tabulated c_N is defined to give and outside the 0.25 % footnote 9
  allows, and now reads 1.0000 (0.99976 for 0.6 s). A 1 kHz tone reads more
  at every level, most at low levels: 4.9 % more at 20 dB, 2.4 % at 30 dB,
  1.6 % at 40 dB, 1.7 % at 50 dB, 1.5 % at 60 dB, 1.1 % at 70 dB and 0.2 %
  at 80 dB.
  `tonality_ecma`, which shares the split, moves by less than 0.01 % on the
  same tone and on a 1 kHz tone in noise at 50 dB.
- **`swept_sine_distortion` refuses a record that does not start with the
  sweep.** Each distortion order is cut at a time counted from the first
  sample of `recorded`, so silence or playback latency before the sweep, or a
  record that misses its start, by half a window or more, put every order
  outside its window and the result meant nothing: 0.5 s of silence turned a THD of 0.5 % into 27.6 %
  with `method="farina"` and 38.3 % with `"synchronized"`, with no warning. The
  function now finds where the linear response starts and raises `ValueError`
  with that time when it lies outside the window of H1. It checks the start it
  reads and does not prove the record aligned: a 2 s sweep from 20 Hz to
  20 kHz read in 2048 samples and cut by 974 is still read, with H1 moved by
  up to 1 dB. The acoustic path from
  the source to the microphone may stay in the record, up to half a window,
  but it is taken off what each window keeps after the arrival: past a
  quarter of the window an `electroacoustics.SweptSineWarning` says how much is
  kept. A 3 ms response 42 ms late keeps 0.7 ms in a window of 4096 samples,
  and its H1 and THD moved with nothing to show it. A reflection stronger than
  the direct sound leaves the start at the direct sound while it comes less
  than the second-order advance less half a window after it: for a 2 s sweep
  from 20 Hz to 20 kHz read with five orders, 0.179 s with `"farina"` and
  0.187 s with `"synchronized"`. A later one is read as the start and the record
  is refused, since nothing in the window of H1 then tells the direct sound
  from a harmonic image: with `ir_length` held, a longer sweep moves that
  limit later, 0.1 s for each added second of that sweep, in steps of
  0.035 s with `"synchronized"`, whose rate is rounded to whole periods of
  20 Hz, and a shorter `ir_length` by the half window it gives up. The
  default window grows with the sweep, so a 4 s sweep, read in 4096 samples,
  takes a reflection up to 0.359 s with `"farina"` and 0.373 s with
  `"synchronized"`. A reflection more than 20 dB above the direct sound is
  the start wherever it comes, because the direct sound is below the level the
  start is read at: within half a window it is read as a delay of the record,
  and past that the record is refused, and the message says so. A record
  delayed past half a window is refused for a narrow sweep band too: the band
  spread the direct sound back up to 2571 samples (50 Hz to 100 Hz at 48 kHz),
  which hid the delay. When half the window does not exceed that spread, the
  refusal now says so and names the shortest `ir_length` that reads the start
  of that record inside its window and leaves a frequency to the THD, checked
  on the record itself, or says to widen the band or lengthen the sweep when
  no window the sweep leaves room for does; and a start
  read within the spread is moved to the arrival it comes from: an octave
  sweep from 1 kHz to 2 kHz 96 to 160 samples late, read with a window of 128
  samples, gave a THD of 0.02 to 0.15 for 0.1 and an H1 of 0.02 to 0.10 for
  1, with no warning, and is now refused; so is a record whose direct sound
  is followed by a stronger reflection, in that window. A harmonic stronger
  than the fundamental no longer lets a delayed record be read with H2 taken
  for H1: `x - 36x^2 + 32x^4` swept from 20 Hz to 6 kHz in 2 s and recorded
  11000 to 12500 samples late was read with an H1 of 2. Such a record is
  refused when the window of H1 holds an arrival with something within 20 dB
  of it one advance later, and the message says that it may be the image of
  a direct sound that late. An aligned record whose reflections or
  reverberation within 20 dB of the direct sound reach that advance cannot be
  told from it and is refused as well: `x + 3x^2` in a room of 2 s whose
  reverberation holds ten times the energy of the direct sound is refused with
  a 2 s sweep and read with a 4 s one. A silent or constant record is refused
  too, and so is a sweep band that holds no frequency of the deconvolution.
  With an odd `ir_length`, the warning now comes only once each window keeps
  less than half of what it holds from the first sample on.

## [4.1.0] - 2026-12-12

4.1.0 gives the loudness of a different sound at each ear, by the
Moore-Glasberg method of ISO 532-2 and by the hearing model of ECMA-418-2, and
corrects the Moore-Glasberg loudness of complex and time-varying sounds, which
now follows the programs ISO publishes with ISO 532-2 and ISO 532-3. No name
was removed or renamed.

Some numbers change. Recompute a loudness from
`loudness_moore_glasberg_time` (22 % for a 50 Hz tone at 90 dB, and more below
it: 48 % at 40 Hz), from `loudness_moore_glasberg_from_third_octave` (up to
21 % for a sound in one low band) and from `loudness_moore_glasberg` or
`loudness_moore_glasberg_from_spectrum` when several components lie close
together (up to about 5 %). A single tone in ISO 532-2 does not move. Some
calls that gave a wrong result without a word, or the right one under a wrong
label, now raise `ValueError` or warn; each is listed under Changed or Fixed.

### Highlights

- **Two ears, two sounds.** `loudness_moore_glasberg` and its spectrum and
  one-third-octave variants take a sound for each ear and return the loudness
  of both and of each one after binaural inhibition (#1210).
- **Earphones and head simulators.** The Moore-Glasberg functions take the
  response at the eardrum of the device the sound is heard or recorded with.
- **ECMA-418-2 in stereo.** Loudness, roughness and fluctuation strength
  combine the two channels of a binaural recording as the standard says.
- **Recordings of several channels are kept apart or refused by name**, from
  the calibration take to onset detection and the in situ absorption of
  ISO 13472-1.
- **Six defects of the ISO 532 texts** are recorded in the errata registry.

### Added

- **ECMA-418-2 loudness, roughness and fluctuation strength of two ears.**
  `loudness_ecma`, `roughness_ecma` and `fluctuation_strength_ecma` refused a
  recording of two channels. They now combine its ears by the quadratic mean of
  the time-dependent specific values (Formulae 118, 112 and 170 of
  ECMA-418-2:2025), with the result of each channel in the new `left_ear` and
  `right_ear`, and `.plot()` draws both. The standard defines no binaural
  tonality, so `tonality_ecma` still takes one channel.
- **The response of an earphone or of a head and torso simulator in
  Moore-Glasberg loudness.** ISO 532-2 clauses 7.2.3 and 7.2.5 take it from a
  correction file, which the library had no way to receive. The three functions
  of ISO 532-2 and `loudness_moore_glasberg_time` take it as
  `eardrum_transfer_function`, with `field="eardrum"`: the difference in decibels
  between the level at the eardrum and the level given, at each frequency, read
  as clause 7.2.6 says. The result keeps it for the report of clause 10.
  Example B.1.5, a tone through TDH-39 earphones, comes out as printed,
  0.048 sone, and 0.7 % below the unrounded value of the program ISO publishes.
- **Moore-Glasberg loudness of a different sound at each ear** (#1210).
  `loudness_moore_glasberg` takes a recording of two channels, the left ear
  first, as `loudness_moore_glasberg_time` already did;
  `loudness_moore_glasberg_from_spectrum` takes `components_right` and
  `loudness_moore_glasberg_from_third_octave` takes `band_levels_right`. The
  result holds the pattern of the right ear in `specific_right` and the loudness
  of each ear after binaural inhibition in `loudness_left` and
  `loudness_right`, and `.plot()` draws both. The result of
  `loudness_moore_glasberg_time` holds the short-term and the long-term
  loudness of each ear. Neither standard prints an example with two different
  ears, so the values are checked against the programs ISO publishes with
  ISO 532-2 and ISO 532-3 and against the paper their binaural model comes from.
- **The documentation says what it records about its readers.** A Privacy
  page, in English and Spanish and linked from every footer, lists each field
  the page-view report and the request records keep, where they are kept and
  for how long, what the site stores in the browser (no cookies), the one
  report a browser may send elsewhere (a blocked-content report to the
  maintainer's server) and how to ask for one's own records or their deletion.
- **phonometry.dev answers the files clients look for at fixed addresses.**
  `/.well-known/security.txt` (RFC 9116, signed with the maintainer's key,
  with the same contacts as SECURITY.md), `/.well-known/tdmrep.json`,
  `/.well-known/gpc.json`, `/.well-known/traffic-advice` (served with the type
  Chrome's prefetch proxy reads), `/ai.txt`, `/humans.txt`, `/ads.txt` and
  `/apple-touch-icon-precomposed.png`, each of which crawlers, browsers or
  security scanners had asked for and got a 404. Neither the pages the build
  hands to the deploy nor the upload kept a name that starts with a dot, so
  both now keep `/.well-known/`; the deploy refuses a build that lacks a file
  of `site/public/`, and checks four of them live. A test holds
  robots.txt, ai.txt and tdmrep.json to one AI policy, and fails 30 days
  before security.txt expires.
- **The documentation build holds its software node to what jmrp.io states
  about it.** jmrp.io publishes the same SoftwareApplication node as every
  page of the documentation, under the same `@id`, and the two had come to
  state different licences. The docs job now reads the record jmrp.io
  publishes for the project and fails when the name, either description, the
  licence, the language, the category, the systems or the repository differs
  between the two, where both state it and jmrp.io does not list the
  difference as one it accepts. It compares them by jmrp.io's own rules,
  copied here and held to jmrp.io's on every run, so the two sites change
  such a value together, jmrp.io first.
- **phonometry installs from conda-forge.** `conda install -c conda-forge
  phonometry` installs it with NumPy and SciPy, and each extra installs as
  its own conda-forge package. The README carries the conda-forge badge and
  the command; [conda and mamba](https://phonometry.dev/start/environments/conda/)
  now installs phonometry from conda-forge, checked with 4.0.1 on Python 3.12,
  3.13 and 3.14, and keeps the pip route for a release that has not reached
  conda-forge yet. The software node of every page lists the conda-forge
  package beside PyPI, and so do the project links in `pyproject.toml`, which
  PyPI shows from this release on. CONTRIBUTING says what to compare in the update
  conda-forge's bot opens after each release, and SECURITY.md which files the
  attestations cover and that the conda package is not among them.
- **The errata registry covers ISO 532.** Six entries, in English and Spanish,
  on the loudness standards. ISO 532-3:2023 prints the smoothing sum of
  Formulae (14) and (15) with an index and limits that do not go together, so
  that followed to the letter it is empty from 20 Cam up; row 2 of its Table B.1
  is the loudness of a 166.7 Hz tone, not of the 250 Hz tone it names, because
  the file kept the samples of the 48 kHz original under a 32 kHz header; and
  its B.1 describes durations, ramps and channels the files do not have.
  ISO 532-2:2017 prints "and" for "or" in the condition under Formula (10),
  and 0.0004 sone in B.2.5 where the procedure gives 0.0007. Test signal 9 of
  ISO 532-1:2017 and ISO 532-3:2023 is stated at two levels, neither of them
  the file's. The library already implemented the intended readings, so no result
  changes.

### Changed

- **`loudness_moore_glasberg_time` refuses two channels with `"monaural"` or
  `"diotic"`.** With `"monaural"` it dropped the right channel without a word,
  so a sound recorded in the right ear alone read 0 sone, and with `"diotic"`
  it computed two different sounds and labelled the result as one sound at both
  ears. Both raise `ValueError` now. A call that said `"diotic"` gets its
  number with `presentation="binaural"`, and one that said `"monaural"` by
  passing the left channel alone. It also refuses a list of `Signal` objects,
  whose calibration factors it used to drop.
- **The documentation says what one ear and two mean for the STI and the SII.**
  The STI models one ear: with an artificial head each ear is rated on its own
  and the best one kept (IEC 60268-16:2011, clause 7.10), and the refusal of a
  two-channel record in `speech.stipa` and `speech.sti_from_impulse_response`
  now says so. The threshold of `speech.speech_intelligibility_index` is that
  of one ear, and listening with both lowers it by 1.7 dB, the figure of the
  MATLAB program of the working group that maintains ANSI S3.5.
- **A page of phonometry.dev runs its own inline scripts and no other.** Each
  page now allows its inline scripts by hash instead of all of them, so a script
  injected into a page does not run. The policy also lets a browser fetch a clip
  from the host it is redirected to, which Safari on iOS had blocked.
- **The software node check follows the properties jmrp.io added on 21
  November.** jmrp.io's decision added `alternateName`,
  `applicationSubCategory`, `disambiguatingDescription` and `keywords` (the
  last two in English and Spanish) and two accepted divergences of other
  projects on 21 November, and the docs build failed on every pull request
  until its copy of the decision was the same. The copy is jmrp.io's again;
  the docs build reads the bilingual properties as jmrp.io reads a docs site
  and compares `alternateName` and `applicationSubCategory` with the record
  jmrp.io publishes, which agrees on both. That record carries neither
  `disambiguatingDescription` nor the `keywords` jmrp.io compares, so the
  check names those four on every run instead of passing them as agreement.
- **Every pull request installs the release's attestation verifier and
  verifies the newest release with it.** A release checks the PEP 740
  attestation of its wheel on PyPI with the verifier
  `requirements-attestations.txt` pins, a step no rehearsal reaches. A
  Dependabot update moved `sigstore-models` to 0.0.7 while `sigstore` 4.5.1
  requires 0.0.6 exactly: every check of that pull request passed, and the
  next release would have been the first run to find that the file cannot be
  installed. Python CI now installs the file on the Python and the system the
  release uses and verifies the newest release on PyPI with it, so such a
  change fails on its own pull request.
- **Only the beacon runs code on phonometry.dev.** The Markdown copies, the
  llms files and the sitemaps are served as plain files, like every page, so a
  fault in the Worker, a spent daily quota or a broken deploy of its code can
  no longer answer them with anything but the file. The Worker now runs for
  the page-view beacon alone; reads of those files are counted from the zone's
  own request analytics instead of Worker records. A 404 page reports wherever
  it stands, since no Worker logs a missing copy any more.
- **phonometry.dev switches its own beacon off before the day's Workers quota
  runs out.** The quota guard, which had only logged what it would do since
  18 November, now acts: at 95 000 of the day's 100 000 Workers requests it
  blocks the beacon and rolls the site to its version without code, and
  after 00:00 UTC it switches both back. The pages, their Markdown copies
  and the llms files are plain files and stay up either way.
- **robots.txt speaks the Content Signals vocabulary as it is defined, to
  every crawler.** It declared `ai-retrieval`, a key neither contentsignals.org
  nor the IETF draft defines, and declared the signal only under `*`, which a
  crawler with a group of its own (GPTBot, ClaudeBot and the rest) never reads.
  Every group now carries `search=yes, ai-input=yes, ai-train=yes`, and the
  file names more search and AI crawlers.
- **A pull request runs the jobs of Python CI its files reach.** Python CI
  ran every job on every pull request, some nine hours of runners, whatever it
  changed. A new scope job reads the files a pull request changes and skips
  each job none of them reaches: a page runs one leg of the tests and the
  snippets and fiches beside the jobs that always run; a test runs every leg
  and the engines but not the figures; a guard runs the suite, and the
  figures or fiches too when they run it; the
  site's code and the other workflows reach no job that can skip. Each job's
  reach names the paths it reads and the scripts it runs, with every module
  they import. One leg of the tests, lint, the guard groups, the release
  builds, SonarCloud and the comment run on every pull request, and the
  library, the dependencies, `VERSION`, the Makefile and the workflow itself
  run everything, as do a push, a run dispatched by hand, a file the map does
  not know and an answer the scope job could not give.
- **About says when 4.0.0 came out and where the documentation was before
  phonometry.dev.** The History of About, in English and Spanish, now dates
  4.0.0 (17 November 2026) and the move of the documentation to phonometry.dev
  (20 November 2026), naming the address it was published at until then in
  plain text, and says that the PyOctaveBand transition package is pinned to
  phonometry 3.x (`phonometry>=3.0.0,<4`). `llms.txt` names the former address
  beside the former package name. The base-path check allows the old address
  on those two lines only, so any other mention, and any link to the old host,
  still fails it.
- **Four hub pages say in their first sentences what they hold, and the
  filter-bank guide answers first.** Reference, the published catalogues,
  Support the project and Start, in English and Spanish, open with a
  paragraph that names what the page is for and what it gathers, where they
  opened on a remark that left the page's purpose to the second or third
  paragraph. The filter-bank guide opens on its answer to "How do I compute
  octave or one-third-octave band levels in Python?", with the filter types
  and the map of the page after it.
- **The railway-emission and impact-mobility guides answer first.** The
  CNOSSOS-EU railway source guide and the ISO 7626-5 impact guide, in English
  and Spanish, open with their answer to "How do I compute CNOSSOS-EU railway
  noise emission in Python?" and "How do I compute a mobility from impact
  hammer measurements in Python?": the calls in order and one run whose
  printed values the snippet gate checks, 93.2 dB(A) per metre for the main
  line and 0.1588 m/(N·s) at the resonance once Annex A has taken the
  exponential window out, against an exact 0.1592. The source-code node of the
  site's structured data gives as its runtime platform the Python it needs
  (`Python >= 3.12`, read from `pyproject.toml`), where it listed operating
  systems, which the application node already states. The Spanish simulation
  overview says plainly how many of the documentation's animations the two
  schemes produce and where they are.
- **The PyOctaveBand transition package moves to 2.2.2 and links the
  documentation at <https://phonometry.dev/>.** Its PyPI page, its project
  links and the `FutureWarning` that `import pyoctaveband` raises send
  readers to the new address of the upgrading guide, where 2.2.1 named the
  old host. It is still pinned below phonometry 4.
- **A page of the documentation no longer says it changed after the latest
  release.** A page whose text had changed since the release on PyPI carried
  a notice under its title, and an `Unreleased:` line in its Markdown copy,
  saying it might describe code that release did not have yet. Any change to
  the page set it off, so a correction or an addition to the text alone marked
  the page as ahead of the release when the code it describes was the same.
  The notice and the line are gone; what is new since the release is listed
  under Unreleased in this changelog.

### Fixed

- **Moore-Glasberg loudness weighs the sound around each component as the
  standard asks.** ISO 532-2 and ISO 532-3 set the slope of an auditory filter
  from the level X around each component, and clause 7.4 forms it with a
  rounded-exponential filter and rules out a rectangular one. The library used
  the rectangular band: two tones 0.45 ERB apart at 250 Hz and 95 dB read
  3.7 % too loud, five tones 0.6 ERB apart centred on 500 Hz at 95 dB 4.3 %
  too soft, and a band of noise 100 Hz wide 0.6 % too loud.
  `loudness_moore_glasberg`, `loudness_moore_glasberg_from_spectrum` and
  `loudness_moore_glasberg_time` now use the filter of the clause. The noises
  and tones of Annex B come out within 0.03 % of the program ISO publishes with
  ISO 532-2, except the 100 Hz tone of B.1.4, 0.3 % below it. A single tone
  does not move in ISO 532-2.
- **`loudness_moore_glasberg_time` passes the sound through the ear before it
  takes the spectrum.** Clause 7.2.1 of ISO 532-3 models the outer and middle
  ear with a filter of 4097 coefficients, and clause 7.3 takes the spectrum at
  its output. The library added the same response to the lines of the spectrum
  instead. The short windows of clause 7.3 spread a low tone over the lines
  above it, and those lines took the attenuation of their own frequency, which
  is smaller than that of the tone. Against the program published with the
  standard, a free-field tone of 50 Hz at 90 dB read 22 % too loud, 3 phon, and
  one of 6 kHz at 60 dB 5 %; steady tones at the frequencies of Table 1 from
  50 Hz to 10 kHz now agree within 0.5 % in sone (0.07 phon). Between two rows
  of the table the two differ in reading: the library reads the table linearly,
  as ISO 532-2 does, and the program with a cubic spline over the logarithm of
  frequency. A tone between rows reads, library minus program, up to
  +0.78 phon at 7.1 kHz and -1.40 phon at 13.2 kHz in a free field, +0.91 phon
  at the eardrum and +0.55 phon in a diffuse field, both at 7.1 kHz, and a band
  of noise from 6.3 kHz to 8 kHz +0.45 phon. Lines 80 dB below the strongest
  one were dropped as well, audible or not; only those below the threshold of
  hearing are now. The calibration of clause 7.3 is fitted again to 1 sone for
  a steady tone of 1 kHz at 40 dB, and is now 3.30 dB in the terms of the
  clause, for the 3.32 dB it states.
- **A one-third-octave band keeps its level in
  `loudness_moore_glasberg_from_third_octave`.** The bands were replaced by
  components on the multiples of 10 Hz (1 Hz up to 125 Hz), whose number did
  not match the width of the band: the 160 Hz band lost 0.92 dB and a sound
  confined to the 25 Hz band read 21 % too loud at 80 dB. The spectra of Annex
  B.2.4 hid it, because there the errors of neighbouring bands cancel within
  0.1 % from 10 dB per band up. The components of a band now share its level
  exactly and the bands meet without gaps. Every value of Annex B.2.4 comes out
  as printed, and those of B.2.5 within one unit of the last digit, except the
  row the annex calls inaudible.
- **`loudness_moore_glasberg_time` takes the same spectral lines at every
  rate.** The 2048 points of ISO 532-3 at 32 kHz last 64 ms, which puts a line
  every 15.625 Hz. At other rates the library counted points and not time, so
  the lines moved and the loudness with them: a 500 Hz tone at 60 dB read
  3.57 sone at 32 kHz and 3.69 at 44.1 kHz, where it now reads 3.54 at both.
  The line at 78 Hz is now taken from the 32 ms segment, as in the published
  program, because only so does the 100 Hz tone of Annex C.1.4 read the
  28.2 phon the annex prints.
- **The frames of `loudness_moore_glasberg_time` stay 1 ms apart at 44.1 kHz.**
  The step was a whole number of samples, 0.9977 ms at 44.1, 22.05 and
  11.025 kHz, while `times` counted milliseconds: a two-second signal ended at
  2.004 s on its own axis. Frame k is now centred on the sample nearest to k ms.
- **A calibration take of several channels no longer gives a wrong factor in
  silence.** `metrology.sensitivity` returns one factor, that of the pooled
  power of the take, and a stereo recording with the calibrator on one
  microphone came back 3.01 dB too high with nothing said. It now emits a
  `CalibrationWarning` when the channels differ by more than the fluctuation
  limit or any of them is silent, with or without `fs` and `validate`, and says
  how to calibrate each, on the take in which the calibrator was coupled to it.
  The factor returned is still the pooled one, which is right for channels at
  one level, and those get no warning.
- **`metrology.sensitivity` reads a `(samples, channels)` take along time.**
  `narrowband=True` was ignored for a stereo take laid out by columns, as many
  file readers return one, and the stability check called a long tone too
  short. Both now run along the samples in either layout.
- **`environment.detect_onsets` refuses the level histories of several
  channels.** It laid them end to end and returned onsets neither channel had.
  A row or a column of one history is still read as that history.
- **The in situ absorption functions of ISO 13472-1 read stacked responses on
  their own grid.** `materials.in_situ_reflection_factor`,
  `power_reflection_coefficient` and `in_situ_absorption_coefficient` took the
  default FFT length from the size of the whole stack, so two responses came
  back with twice the bins that each has alone, against the documented default,
  the longer response. Each row of `(responses, samples)` now gives the spectrum
  it gives alone, and an explicit `n` is read as before. A stack laid out by
  columns, which ran out of memory or returned thousands of meaningless rows, is
  refused by name: one of more responses than samples, with under 32 samples
  each, too few to span the 250 Hz to 4 kHz of the method. So is any stack
  given to `in_situ_absorption_spectrum`, whose message named parameters the
  caller never passed.
- **The soundscape correlations refuse two grids that do not pair.**
  `environment.pearson_correlation` and `spearman_rank_correlation` checked only
  the number of values, so a grid against a transposed one paired every value
  with another's and returned a coefficient. Two grids whose axes do not match
  are refused now. Equal shapes, lists, and a grid against the same one with
  neighbouring axes joined work as before.
- **`phonometry[report]` installs in JupyterLite again.** reportlab 5.1.1 and
  later require Pillow 13, which Pyodide 314.0.8 does not ship, and micropip
  takes the newest reportlab without going back to one that fits. The
  JupyterLite guide now constrains reportlab before the install, and the
  Pyodide check in CI does the same and says when the constraint can go.
- **Every Dataset the documentation publishes carries a description, a
  creator and a licence.** Search Console reported Dataset structured data on
  phonometry.dev without a description, which keeps a page out of Dataset
  results, and without a creator or a licence. The overview of the catalogues
  listed its 24 datasets by name and address alone, a guide named the data set
  it reads with a short node that left both to the bibliography, and each
  catalogue claimed no licence. The overview now lists each catalogue as its
  page describes it, a cited data set carries the page's note and its
  creators, and a catalogue is published under the library's MIT, the licence
  the package ships the same rows under, with the printed works its values
  come from still named as its sources. The build fails on any Dataset of any
  page without the four fields.
- **The coverage report reads every file it measured.** A test of the warning
  attribution compiles a module named as a file inside the package so that its
  frames count as the package's own, and coverage measured it: every test job
  then warned that it could not parse `src/phonometry/_attribution_probe.py`,
  which does not exist. Coverage now leaves that one name out.
- **Why phonometry describes pyfar's weighting filters as pyfar documents
  them.** The page said pyfar's A and C weighting filters approximate
  IEC 61672-1; since pyfar 0.8 its documentation states that, designed with
  the default settings, they meet the class 1 limits at 48, 44.1 and 16 kHz
  and at those rates multiplied or divided by 2, 4 or 8, and warn when a
  design does not. The page says so in English and Spanish.
- **The software node and the landing page state the licences the package
  declares.** The structured data of every page listed MIT and the EASA ANP
  terms from a literal that nothing held to `pyproject.toml`, and the landing
  page said "published under the MIT licence" alone, while PyPI declares
  `MIT AND LicenseRef-EASA-ANP`. The node now reads the `license` expression
  and the `license-files` of `pyproject.toml`, as it reads the requirements,
  and links each licence to its page or to its text in the repository; the
  structured-data check holds both software nodes to that list, and the
  landing page, in English and Spanish, names MIT and the EASA ANP tables the
  package bundles under EASA's terms, which a test holds to every licence
  `pyproject.toml` declares.
- **The run record the compute guide prints is the one the proof machine
  printed.** It named phonometry 4.0.0 while the CuPy proof of 9 November ran
  4.0.0rc1. `gpu-parity.lock` now records the phonometry version of the run
  (`scripts/gpu_parity.py` writes it from the run's own record), and a test
  holds the `phonometry_version` and `numpy_version` both languages print to
  the lock, beside the CuPy, CUDA and GPU it already held.
- **Every EU directive the documentation cites names the European Union as
  its publisher.** Directives 2003/10/EC and 2002/44/EC were cited as reports
  from an anonymous "Official Journal of the European Union", one Spanish page
  spelling it "Diario Oficial de la Unión Europea", while the four CNOSSOS-EU
  directives named the EU's identity in the structured data. A test and the
  structured-data check now refuse a publisher that writes a known body out
  inside a longer name, and list with their reason the organizations whose
  names hold a body's and are not it.
- **A page is dated by a change a reader can see.** Both landing pages, the
  index of report fiches and the bibliography, in both languages, and the
  Spanish guides index carried the date of a commit that changed nothing they
  show: a doc comment of `home.ts`, a base path written another way in
  `reports.mjs`, the old base path taken out of a link in `bibliography.mjs`,
  one `inLanguage` taken out of the structured data a page's head carries. A
  commit to a data source now dates its pages only when it changes what they
  show: one that only takes the old base path or host out of its links, or
  changes only the comments or the layout of a JavaScript or TypeScript
  module, moves no date. The landing pages read the Python floor and the
  install line from `pyproject.toml`, and no other key of it dates them; the
  index of fiches is dated by what it reads off the guides, not by the module
  that reads them. A page's `head` holds only what machines read (its title,
  meta tags, structured data and links to the page elsewhere), so a change to
  it moves no date either, and a test refuses an entry in it that a reader
  would see.
- **No address in the files written for agents runs into the punctuation
  after it.** A crawler that reads an address up to the next space took the
  full stop, comma or closing parenthesis after a bare address for part of
  it: two asked phonometry.dev for 24 agent files with the full stop of a
  sentence on their names, every one a 404. The llms files and the Markdown
  copies now write each address as a link or an autolink (`<https://...>`):
  the head of every shard and of every part, the sentences of `llms.txt`
  that named shard files, the upgrade guide, the errata and catalogue
  indexes and a copy, the author's ORCID and the licence in the header of
  every copy, the addresses in the notes of the references, and the pointer
  of the Spanish conformance copy to the English rows. The check of the
  build's copies and llms files fails on a bare address the punctuation after
  it would join.
- **A page address written without its trailing slash answers a permanent
  redirect.** `https://phonometry.dev/signals` answered a 307 Temporary
  Redirect to `/signals/`, the asset server's own answer, which tells a search
  engine the move may not last. A zone rule now answers first, with a 301 to
  the address with its slash, the query string kept, for any address that ends
  in no slash and holds no dot, Cloudflare's own `/cdn-cgi/` aside; files,
  pages with their slash and the home page are left as they were.
  `apply-rules.mjs --print` writes the exact rules the zone receives, with no
  credential, and the staging of a build refuses a file whose address holds no
  dot or a page under a folder whose name holds one, the two things the rule
  takes for granted.
- **robots.txt answers whatever the day's Worker count.** phonometry.dev ran
  its Worker for robots.txt, to log who read it, so on a day the free Workers
  quota ran out it would have answered 429 until midnight UTC, which Google
  reads as a server error and holds the crawl of the whole site for. It is
  served as a plain file now, like the pages, and Cloudflare's analytics of
  the zone still count every read of it.
- **Every link of the documentation names where it goes.** The topic list
  above the sidebar linked the Start topic with the word "Start" on every
  English page, which Lighthouse's SEO audit "Links do not have descriptive
  text" fails; the topic is called "Start here" now. A new check of the
  site's build runs that audit itself, with Lighthouse's own code, on every
  page in Chrome as a phone and as a desktop, and fails on a link it would
  fail, leaving out the links the audit leaves out (same-page, `nofollow`,
  `mailto:` and `javascript:` links, and text the browser does not show).

## [4.0.1] - 2026-11-20

### Changed

- **The documentation lives at <https://phonometry.dev/>.** Every page is
  served at the root of phonometry.dev, and every address under
  <https://docs.jmrp.io/phonometry/> answers a permanent redirect to the same
  page there, the query string kept: a page, its Markdown copy, the llms
  files, and every address the site had retired before, in one hop to the
  page that replaced it. Links, bookmarks and citations that name the old
  address keep working.
- **The package declares the licence of the data it bundles.** The EASA
  Aircraft Noise and Performance (ANP) tables under
  `phonometry/aircraft/data/anp/` keep EASA's terms, while 4.0.0 declared MIT
  alone. The metadata now declares `MIT AND LicenseRef-EASA-ANP`, and the
  wheel and the sdist carry `LICENSES/LicenseRef-EASA-ANP.txt`, the text of
  those terms and the acknowledgement they ask for, as a licence file beside
  `LICENSE`. The code is MIT as before, and the tables' terms are unchanged:
  reproduction is authorised provided the source is acknowledged. The
  provenance note beside the tables points to that file. The release refuses
  a wheel or an sdist that does not declare both or does not carry both as
  the repository holds them.

### Fixed

- **The SBOM of a release carries a serial number, so the release attests
  it.** GitHub's SBOM attestation takes a CycloneDX document only when it
  gives `bomFormat`, `specVersion` and `serialNumber`, and the SBOM the
  release wrote had no serial number: 4.0.0 reached PyPI and its four files
  have their build provenance, but it has no SBOM attestation. The serial
  number is now a UUID derived from `pkg:pypi/phonometry@<version>` and the
  content of the document, so one SBOM of a release always gets the same one
  and two different SBOMs never share one. The tools that write the SBOM are
  pinned with everything they install, so the SBOM of a release written again
  differs only in what pip resolves that day. The release refuses an SBOM the
  attestation would refuse, for a missing field or for its size, before it
  uploads anything, in a rehearsal too. `SECURITY.md` says which releases
  carry the SBOM attestation.

## [4.0.0] - 2026-11-17

4.0.0 is the release where phonometry says what it is: a library of acoustics
in which every method is implemented from the text of its governing standard
and checked in CI against that standard's own tables and worked examples, with
a public API reorganised so that a name says what it is, in what unit, and
where it lives. It breaks on purpose and keeps no compatibility shims. Almost
every change fails at the import or at the call, and
[Upgrading from 3.3 to 4.0](https://docs.jmrp.io/phonometry/start/upgrading/)
is the map, including the few places where the obvious fix is the wrong one;
each breaking item below points to its section there. Every rename returns
what its predecessor returned, and the numbers that did move are listed under
Changed and Fixed. phonometry 4.0.0 needs Python 3.12 or later (3.3.0 needed
3.13) and NumPy 2.0.2 or later.

The latest 4.x release is the supported one: 3.x and the 4.0.0rc1
pre-release get no further fixes. After 4.0.0, a name a release renames
keeps working, with a `DeprecationWarning` that names its replacement, until
the next major release.

### Highlights

- **One address per name.** The root publishes the 21 domain packages and four
  other names; everything else is imported from the package that owns it.
- **A name carries its unit, and a condition is written by name.** Units sit
  in the names (`temperature_c`, `static_pressure_kpa`, `thickness_m`,
  `duration_s`), and every condition with a default and every flag is
  keyword-only.
- **Answers are records and verdicts are objects.** No tuple of different
  quantities to unpack, and a verdict says `passes` and refuses to be a
  `bool`.
- **A choice means one thing.** Every fixed option is a `Literal`, matched as
  it is written, checked on every path and, in a record, when the record is
  built; a type checker and the running code accept the same spellings.
- **Measurement audio is an input like any other.** `io.read` returns a
  calibrated `Signal` that the filters, levels and estimators take as it is.
- **Simulations run on a GPU, on another machine and straight into a video**,
  and an elastic solver joins the acoustic one.
- **Many more standards**, in building and room acoustics, sound power,
  calibration, vibration, environmental noise, noise control and hearing.
- **Published catalogues of materials**, read cell by cell from the books, and
  catalogues of your own from JSON or a spreadsheet.

### Breaking changes

#### Imports and packages

- **Imports move down one level.** The root exports the 21 subpackages,
  `Signal`, `ReportMetadata`, `PhonometryWarning` and `__version__`: write
  `from phonometry import signals`, then `signals.leq`. See [the one
  rule][upgrade-imports].
- **Domains were regrouped.** `phonometry.environmental` is
  `phonometry.environment`; `metrology` split into `filters`, `signals` and
  `metrology`; STI, STIPA, SII and STOI moved from `hearing` to the new
  `phonometry.speech`; `sea_water_sound_speed` and `characteristic_impedance`
  moved to `fluids`, and `underwater.depth_to_pressure` is
  `fluids.depth_to_gauge_pressure_mpa`, with the same number. See [one
  address][upgrade-address].
- **Module paths changed, and the old ones do not import.** Most packages
  regrouped or renamed their modules (`building.measurement`,
  `materials.absorbers`, `room.acoustics`, ...); a 3.3.0 module path raises
  `ImportError` and a pickle whose classes moved does not load. The module
  moves do not change where a name is read from its package. See [modules
  that split][upgrade-split].
- **A module is never hidden behind a function of its own name**, and every
  public module lists what it publishes; the constants and type aliases a
  module kept for itself are private or published elsewhere (`room.NC_*`,
  `metrology.REFERENCE_VALUES`). See [modules and functions][upgrade-modules].

#### Names

- **A parameter that names a quantity carries its unit.** `temperature_c`,
  `relative_humidity_percent`, `static_pressure_kpa`, `thickness_m`,
  `distances_m`, `phase_rad`, `absorption_db_per_km`, `speed_kt`, and
  constants such as `REFERENCE_AREA_M2`. See [units in names][upgrade-units].
- **One spelling per concept.** `speed_of_sound`, `frequencies`, `fs`,
  `n_<plural>`, `min_` and `max_`, `x` for a time signal, `reference`,
  `coverage`, `fraction=1` or `3`, `"free"` and `"diffuse"`,
  `weighting="Z"`, American English (`center`), `in_situ`, acronyms in
  capitals (`ANPDatabase`), and a standard's designation written one way
  (`band_attenuation_arp5534`, `weighting_bs468`). A duration ends in its
  unit: `materials.adrienne_window` takes `flat_duration_s=`,
  `leading_duration_s=` and `trailing_duration_s=`,
  `StationarityTestResult.segment_duration_s` and
  `PileStrikeResult.pulse_duration_s` are in seconds, and `hearing.Task`
  holds `duration_range_hours` and `duration_observations_hours`. See [one
  spelling][upgrade-spelling].
- **A function is named for what it returns.** `combine_uncertainties` is
  `metrology.combined_standard_uncertainty`, `air_attenuation_m` is
  `environment.air_power_attenuation_per_m`, and
  `environmental.expanded_uncertainty` is
  `environment.environmental_expanded_uncertainty` (with `coverage=`). See
  [what it returns][upgrade-returns].
- **A level carries no unit suffix, and a name says the quantity it holds.**
  `sensitivity_level_db` is `sensitivity_level`, `criterion_db` is
  `prominence_limit_db`. See [no suffix][upgrade-suffix] and [the
  quantity][upgrade-quantity].

#### Where the obvious fix is the wrong one

- **Two renames take another unit or fail late.** The ISO 10534-2 air
  helpers took kelvin and their successors take Celsius, and
  `underwater.transmission_loss` is `propagation_loss`, whose result
  (`PropagationLossResult`) has `.pl` where `.tl` was, so the old field fails
  only where it is read; the normal-mode, parabolic-equation and sonar
  results and the sonar equations' `transmission_loss=` follow it. The
  ISO 17497-1 `materials.speed_of_sound` is
  `materials.speed_of_sound_iso17497` and returns the same number;
  `fluids.air()` is another model, 343.99 m/s at 20 °C against 343.20 m/s,
  so switch to it only on purpose. Read [this section][upgrade-traps] first.
- **The air is one `fluid=` argument.** The visco-thermal absorber models
  (Johnson-Champoux-Allard, Delany-Bazley, Miki, slits, Helmholtz resonators,
  perforated plates, `layered_absorber`), `ground_effect`,
  `barrier_insertion_loss`, `atmospheric_parabolic_equation` and the building
  panel functions take a `fluids.Fluid` instead of `speed_of_sound=`,
  `air_density=`, `viscosity=`, `prandtl_number=`, `heat_capacity_ratio=` and
  `atmospheric_pressure=`. The default, `materials.ABSORBER_AIR`, gives
  3.3.0's numbers. See [one `fluid=`][upgrade-fluid].

#### Calls

- **Conditions, flags and frequency axes are written by name.** A
  temperature, humidity, pressure, speed of sound, density, ground factor or
  calibration factor with a default, every boolean flag, a frequency axis
  beside its values and the fields of the records you build and pass in are
  keyword-only. See [written by name][upgrade-keywords].
- **Signal-processing functions take their defining argument by name.**
  `linkwitz_riley(..., *, frequency)`, `parametric_eq(..., *, sections)`,
  `zoom_fft(..., *, f_min, f_max)`, `lifter(..., *, cutoff)`,
  `time_synchronous_average(..., *, period_s)` and
  `resample_signal(..., *, fs_new)`; `fs` may be left out for a `Signal`.
  See [written by name][upgrade-keywords].
- **The longest signatures take their options in records**, so a 3.3.0
  keyword is not renamed but gone: `octave_filter(x, fs, calibration_factor=k)`
  raises `TypeError`. `octave_filter` and `OctaveFilterBank` take
  `design=FilterDesign(filter_type=, ripple=, attenuation=, resample=)`,
  `calibration=LevelCalibration(factor=, dbfs=)`,
  `response_plot=ResponsePlot(show=, file=)` and, on the bank,
  `block_processing=BlockProcessing(stateful=, steady_ic=)`.
  `microphone_characteristics` takes `MicrophoneDirectivity`,
  `MicrophoneNoise`, `MicrophoneOverload` and `MicrophoneElectrical`, and a
  noise weighting that was a free label is `"A"` or `"468"` (ITU-R BS.468-4):
  `"CCIR"` or any other text raises `ValueError`. `loudspeaker_characteristics`
  takes `LoudspeakerDirectivity` and `LoudspeakerRatings`,
  `sound_power_pressure` its room as `RoomEnvironment`, and
  `predicted_receiver_level` `PropagationGeometry`, `GroundFactors`,
  `AtmosphericConditions` and `DirectivityCorrection`. `aircraft.event_level`
  and `noise_contour` take `AerodromeAtmosphere` and `FlightSegmentState`, and
  the rotorcraft ones `RotorcraftAtmosphere`, `RotorcraftGround`,
  `RotorcraftTrackState` and `FlightConditionInterpolation`. See [the option
  records][upgrade-options] and [the environment][upgrade-environment].
- **An FDTD run is one record, written by name.** `fdtd_simulation` takes
  one `FDTDRun(*, c, dx, duration_s, sources, ...)`, its probes and
  snapshots in `recording=FDTDRecording(...)` and its sides and absorbing
  layer in `boundaries=FDTDBoundaries(sides=, absorbing_layer_cells=)`, where
  3.3.0 took `fdtd_simulation(c, dx, duration, *, sources, probes=,
  boundaries=, absorbing_layer_cells=, snapshot_every=)`.
  `FDTD2D` names its absorbing layer as the runs do, `absorbing_layer_cells=`,
  `absorbing_sides=` and `absorbing_layer_reflection=` where it took
  `sponge_width=`, `sponge_sides=` and `sponge_reflection=`, and
  `FDTD2D.run(n_steps, *, snapshot_every=, snapshot_decimation=)` takes by
  name what `run(steps, record_every, decimate)` took by position. See [one
  spelling][upgrade-spelling].
- **The FDTD engines take every argument by name, as the runs do.**
  `simulation.FDTD2D(*, c, dx, rho=1.2, ...)` and
  `simulation.ElasticFDTD2D(*, c_p, c_s, dx, rho, ...)`: `FDTD2D(343.0,
  0.01, shape=(200, 300))` is now `FDTD2D(c=343.0, dx=0.01, shape=(200,
  300))`, and a call that gives them by position raises `TypeError`. A speed
  and a spacing written in the wrong order built an engine:
  `FDTD2D(0.01, 343.0, shape=...)` stepped cells 343 m wide with a time step
  of about four hours. `ElasticFDTD2D.from_regions(shape, dx, ...)` keeps its
  order, and refuses a shape and a spacing given the other way round with a
  `TypeError` naming `shape`. See [written by name][upgrade-keywords].
- **Every `.plot()` takes the axes first.** See [plots][upgrade-plots].

#### Results and verdicts

- **The verifiers return records, not dictionaries.**
  `verify_filter_class(bank).overall_class`, and the same for
  `verify_weighting_class` and `verify_aircraft_noise_system`, which moved to
  `aircraft`. See [verdicts are objects][upgrade-verdicts].
- **A verdict says `passes`, refuses a truth value, and comes from a verb.**
  `if verdict:` raises `TypeError`; `rigid_mass_calibration_check` is
  `verify_rigid_mass_calibration`. See [passes][upgrade-passes].
- **A verdict reads its limit, its flags and its regime from what it holds**,
  so a result built by hand takes only the measured values. See
  [limits][upgrade-limits], [flags][upgrade-flags] and
  [regimes][upgrade-regimes].
- **The filter bank returns a result.** `octave_filter` and
  `OctaveFilterBank.filter` return an `OctaveFilterResult`, which holds its
  band centres and band waveforms as tuples,
  `OctaveFilterBank.spectrogram` an `OctaveSpectrogramResult`, and the bank's
  `freq` and `num_bands` are `frequencies` and `n_bands`. See [the filter
  bank][upgrade-filter-bank].
- **Other answers that were tuples are records.** `nominal_frequencies`,
  `coherence`, `decay_curve`, `sound_pressure_level_history`,
  `background_corrected_level`, `epnl_from_pnlt` and others; none unpacks.
  See [records][upgrade-records].
- **A multi-panel `.plot()` returns a tuple of its axes.** Without `ax`, the
  27 plots that draw several panels return a tuple of exactly their axes, the
  top panel first, where they returned a NumPy array of them, so indexing,
  unpacking and `len()` work and `.shape`, `.flat` and `.ravel()` do not;
  with `ax` they draw one panel and return that axes. The polar plots return
  a `PolarAxes`, and `DiffuserPolarResponse.plot()` refuses a cartesian axes
  with `ValueError`. See [a tuple of axes][upgrade-panels].
- **A function of a number or an array returns a number for numbers and an
  array for an array, a zero-dimensional one included.** 352 public
  functions and methods follow the rule and say so in their signatures.
  `room.room_constant(100.0, np.array(0.2))` returns `array(25.)` where it
  returned the `float` `25.0`, and a one-element list gives a one-element
  array where the ISO 11200 corrections gave a `float`. The other way,
  functions that gave a zero-dimensional array, a NumPy scalar or a
  one-element array for numbers (in `building`, `emission`, `vibration`,
  `materials`, `aircraft` and the induction loops of `electroacoustics`,
  among others) give a Python `float` now, or a `complex` where the result
  is complex, with the same bits; `piston_resistance`, `piston_reactance`
  and `piston_directivity` give a `float` where they gave a `numpy.float64`.
  `noise_control.duct_matrix` and `shunt_matrix` give the `(2, 2)` matrix
  for one frequency, where they gave a `(1, 2, 2)` stack. See
  [zero-dimensional arrays][upgrade-zero-d].
- **A record's fields are required.** See [required fields][upgrade-required].
- **Results keep read-only copies of their arrays, and published tables refuse
  writes.** Copy before editing. See [own copies][upgrade-copies] and
  [read-only tables][upgrade-tables].
- **A record you build holds what its fields say.** The records a caller
  builds convert what they are given: a list becomes a read-only array of
  the field's dtype, so `levels * 2` doubles it instead of repeating it, a
  tuple field a tuple and a pair a pair of numbers, refused when built
  (`TypeError` for a number or a text, `ValueError` for the wrong count)
  instead of failing when read. `materials.TransferMatrix` holds each entry
  as a read-only `complex128` array, so a scalar entry is a
  zero-dimensional array, no longer a `complex` and no longer hashable
  (`complex(m.t11)` gives the number), and `hearing.Task` holds its samples
  and its duration range as tuples of floats. A result that held a `dict`
  holds a read-only mapping, a spectral result holds the weights of its
  window as a tuple, and a record that comes back from `pickle` or
  `copy.deepcopy` holds its arrays read-only. See [what its fields
  say][upgrade-record-fields].

#### Choices

- **A choice is matched as it is written.** 198 parameters and record fields
  folded the case, stripped the spaces or mapped aliases of their own before
  they looked a choice up, so `filters.WeightingFilter(48000, "a")`,
  `time_weighting(..., mode="FAST")` and `ln_levels(..., weighting="z")` ran
  although a type checker refused them. Each takes only the spellings its
  `Literal` lists: another case, padding or an alias raises `ValueError`, and
  a value that is not text `TypeError`. The ANP lookups no longer take
  `"approach"`, `"landing"`, `"takeoff"`, `"departures"` and the other
  aliases for an operation, and `environment.detect_onsets` and
  `impulsive_sound_adjustment` no longer fit any `onset_rate_method` but
  `"upper_half"` as least squares. Text the library reads from a file is
  still read as the file writes it. See [matched as
  written][upgrade-choice-spelling].
- **A record refuses an unknown choice when it is built, and every choice is
  checked on every path.** The records a caller builds, among them
  `filters.FilterDesign`, `noise_control.DesignCriterion` and `hearing.Task`,
  check their choices when they are built, where they stored any value and
  failed later or not at all. A choice read on one path only
  (`environment.ground_effect(model=)` without a flow resistivity,
  `signals.time_delay(weighting=)` outside `"gcc"`, the `fan_type=` of
  `noise_control.fan_sound_power` with the VDI 2081 model, and the others
  the guide lists) is refused whatever else is given, and each key of a
  mapping and each item of a sequence is checked one by one. See [a record
  refuses a choice][upgrade-choice-records].

#### Errors and removed names

- **A wrong type raises `TypeError` instead of `ValueError`**, a text that
  reads as a number and a `bytearray` read as the codes of its characters
  included, and an array or a one-element list where one
  number belongs is a `TypeError` that names the parameter. A complex value
  where a real one belongs, a NumPy complex scalar included, which the
  checks read as its real part, is a `TypeError` too, and so is a value that
  is not text where a choice belongs. A choice beside numbers (the
  `termination` of `materials.layered_absorber` and
  `diffuse_field_absorption`, the `initial_state` of
  `filters.time_weighting`, the `coefficients` of `materials.delany_bazley`,
  the `speech_spectrum` of `speech.speech_intelligibility_index` and the
  others the guide lists) refuses a text in any form but a `str`:
  `layered_absorber(termination=["400", "400"])` closed the stack with an
  impedance of 400 Pa s/m and `delany_bazley(coefficients=b"12345678")`
  took the codes of the characters, where both are a `TypeError` now. Code
  that caught `ValueError` for any bad input catches
  `(TypeError, ValueError)`. See [errors][upgrade-errors].
- **A count is a whole number and a sample rate a `float`.** A fractional
  count is a `ValueError` and a flag a `TypeError`, where 3.3.0 truncated it
  or read `True` as 1 (`n_points=100.6` drew 100 points,
  `OctaveFilterBank(order=2.5)` and `room.mls_signal(10.5)` ran); a band
  fraction that names octaves or thirds only, 1 or 3, as the `fraction` of
  `emission.sound_intensity` does, refuses `1.0` with a `TypeError`. The
  sample rates that run at any value are typed `float`, where a type checker
  read an `int`. See [rates and counts][upgrade-rates].
- **Every warning is shown at the line of your code that made the call, and
  a filter by module no longer reaches it.** 33 warnings reached by a second
  route were shown at a line of the library, so the same call in a later
  notebook cell said nothing; every warning now skips the package's own
  frames, and the fourteen published warnings that were written in private
  modules name the package that exports them. A filter written as
  `module="phonometry"` reaches none of them: filter by
  `category=phonometry.PhonometryWarning` or by topic. See [the line of your
  code][upgrade-warning-line].
- **Some names exist nowhere any more.** Each has its replacement in [the
  names that are gone][upgrade-gone].

[upgrade-imports]: https://docs.jmrp.io/phonometry/start/upgrading/#the-one-rule-imports-move-down-one-level
[upgrade-address]: https://docs.jmrp.io/phonometry/start/upgrading/#every-public-name-has-one-address
[upgrade-split]: https://docs.jmrp.io/phonometry/start/upgrading/#modules-that-split-rather-than-moved
[upgrade-modules]: https://docs.jmrp.io/phonometry/start/upgrading/#a-module-is-never-hidden-behind-a-function-of-its-own-name
[upgrade-units]: https://docs.jmrp.io/phonometry/start/upgrading/#a-parameter-that-names-a-quantity-carries-its-unit
[upgrade-spelling]: https://docs.jmrp.io/phonometry/start/upgrading/#one-spelling-per-concept
[upgrade-returns]: https://docs.jmrp.io/phonometry/start/upgrading/#a-function-is-named-for-what-it-returns-once
[upgrade-suffix]: https://docs.jmrp.io/phonometry/start/upgrading/#a-level-or-a-level-difference-carries-no-unit-suffix
[upgrade-quantity]: https://docs.jmrp.io/phonometry/start/upgrading/#a-name-says-the-quantity-it-holds
[upgrade-traps]: https://docs.jmrp.io/phonometry/start/upgrading/#four-where-the-obvious-fix-is-the-wrong-one
[upgrade-fluid]: https://docs.jmrp.io/phonometry/start/upgrading/#the-air-of-a-model-is-one-fluid
[upgrade-options]: https://docs.jmrp.io/phonometry/start/upgrading/#the-longest-signatures-take-their-options-in-records
[upgrade-environment]: https://docs.jmrp.io/phonometry/start/upgrading/#the-environment-moved-into-a-dataclass
[upgrade-keywords]: https://docs.jmrp.io/phonometry/start/upgrading/#conditions-and-flags-are-written-by-name
[upgrade-plots]: https://docs.jmrp.io/phonometry/start/upgrading/#every-plot-takes-the-axes-first
[upgrade-panels]: https://docs.jmrp.io/phonometry/start/upgrading/#a-multi-panel-plot-returns-a-tuple-of-axes
[upgrade-zero-d]: https://docs.jmrp.io/phonometry/start/upgrading/#a-zero-dimensional-array-gives-a-zero-dimensional-array
[upgrade-rates]: https://docs.jmrp.io/phonometry/start/upgrading/#a-sample-rate-is-a-float-and-a-count-takes-a-numpy-integer
[upgrade-verdicts]: https://docs.jmrp.io/phonometry/start/upgrading/#verdicts-are-result-objects-not-dictionaries
[upgrade-passes]: https://docs.jmrp.io/phonometry/start/upgrading/#a-verdict-says-passes-refuses-a-truth-value-and-comes-from-a-verb
[upgrade-limits]: https://docs.jmrp.io/phonometry/start/upgrading/#a-verdict-reads-its-printed-limit-from-the-standard
[upgrade-flags]: https://docs.jmrp.io/phonometry/start/upgrading/#a-verdict-is-read-from-the-values-it-holds
[upgrade-regimes]: https://docs.jmrp.io/phonometry/start/upgrading/#a-result-reads-its-regime-from-the-values-it-holds
[upgrade-filter-bank]: https://docs.jmrp.io/phonometry/start/upgrading/#the-filter-bank-returns-a-result-not-a-tuple
[upgrade-records]: https://docs.jmrp.io/phonometry/start/upgrading/#other-answers-that-were-tuples-are-records
[upgrade-required]: https://docs.jmrp.io/phonometry/start/upgrading/#a-records-fields-are-required
[upgrade-copies]: https://docs.jmrp.io/phonometry/start/upgrading/#a-result-keeps-its-own-copy-of-the-arrays-it-was-given
[upgrade-tables]: https://docs.jmrp.io/phonometry/start/upgrading/#published-tables-refuse-writes
[upgrade-record-fields]: https://docs.jmrp.io/phonometry/start/upgrading/#a-record-a-caller-builds-holds-what-its-fields-say
[upgrade-choice-spelling]: https://docs.jmrp.io/phonometry/start/upgrading/#a-choice-is-matched-as-it-is-written
[upgrade-choice-records]: https://docs.jmrp.io/phonometry/start/upgrading/#a-record-refuses-a-choice-when-it-is-built
[upgrade-errors]: https://docs.jmrp.io/phonometry/start/upgrading/#a-wrong-type-raises-typeerror-a-missing-key-keyerror-and-every-warning-has-a-topic
[upgrade-readers]: https://docs.jmrp.io/phonometry/start/upgrading/#a-reader-refuses-a-name-that-holds-no-regular-file
[upgrade-gone]: https://docs.jmrp.io/phonometry/start/upgrading/#the-seventy-eight-names-that-are-gone
[upgrade-numbers]: https://docs.jmrp.io/phonometry/start/upgrading/#a-parameter-that-takes-numbers-refuses-a-text-before-the-call-runs
[upgrade-warning-line]: https://docs.jmrp.io/phonometry/start/upgrading/#a-warning-names-the-line-of-your-code-that-caused-it
[upgrade-writer]: https://docs.jmrp.io/phonometry/start/upgrading/#a-writer-puts-its-file-at-the-name-only-once-it-is-whole
[upgrade-lobes]: https://docs.jmrp.io/phonometry/start/upgrading/#the-lobe-patterns-of-a-ducted-fan-are-speeds-of-rotation-not-lines
[upgrade-filter-class]: https://docs.jmrp.io/phonometry/start/upgrading/#a-filter-banks-class-reads-every-requirement-of-iec-61260-1

### Added

#### Signals and files

- **`phonometry.io` reads and writes measurement audio.** `io.read` returns a
  `Signal` (samples, rate, calibration, channels, the EBU Tech 3285 `bext`
  record) from any linear WAV, RF64 or BW64, and FLAC, AIFF, Ogg and MP3 with
  `[audio]`; `info`, `read_blocks`, `write`, `convert` and a calibration
  sidecar come with it.
- **A `Signal` goes wherever an array went.** The filters, weightings, levels,
  spectral, correlation, envelope and cepstrum estimators and the
  psychoacoustic models read its rate and calibration, and a transform of a
  pressure record returns a `Signal`.
- **`io.Signal.pipe(func, *args, **kwargs)` writes a chain of steps in the
  order it runs**, as the `pipe` of pandas does:
  `sig.pick(0).pipe(filters.weighting_filter, weighting="A").crop(10.0, 30.0).pipe(signals.leq)`.
  A type checker reads the arguments and the result from `func` itself.
- **Any matplotlib animation writes to WebM, MP4 or GIF through ffmpeg, on a
  GPU encoder when one works.** `io.write_video` takes the container from the
  suffix and tries NVENC, Quick Sync, VAAPI and VideoToolbox first, each on
  one black frame of the video's size, then the CPU; a GIF is written with a
  palette of up to 256 colours. `io.VideoOptions` holds the settings, its
  `vaapi_device` naming the GPU VAAPI encodes on when it is not
  `/dev/dri/renderD128`, the first one. The file appears only when ffmpeg has
  finished it, and a write that fails says why, with the path and the
  encoder (`io.FFmpegNotFoundError`, `io.VideoEncoderError`).

#### Filters and weightings

- **Filter banks by IEC 61260-2:2016 and IEC 61260-3:2016.**
  `filters.verify_time_invariance` (the swept test) and
  `filters.verify_filter_periodic` (periodic tests).
- **Weighting class against IEC 651:1979.** `verify_weighting_class(...,
  edition="1979")` grades A, B and C against Table V, Type 0 included.
- **`time_weighting` of a `Signal` returns a `TimeWeightedEnvelope`**, with a
  `.plot()` of the level trace.

#### Calibration and metrology

- **Reciprocity calibration (IEC 61094-2:2009, IEC 61094-3:2016).** Coupler and
  free-field primary calibration of laboratory standard microphones.
- **Comparison calibration (IEC 61094-5:2016, IEC 61094-8:2012).** Magnitude
  and phase, impedance and jig corrections, the 6.5 diameter correction, jig
  and coupler validation by 6.7, and the Annex B time window.
- **Sound level meters**: free-field corrections on a calibrator, coupler or
  actuator (IEC 62585:2012), the random-incidence response (IEC 61183:1994)
  and the periodic tests of IEC 61672-3:2013, with a verdict.
- **Sound calibrators (IEC 60942:2017)**, graded by the IEC TC 29 conformance
  rule of `metrology.verify_conformance`.
- **ISO 1683:2015 reference values** as `metrology.REFERENCE_VALUES`, read by
  every level.

#### Simulation

- **The FDTD engines step on an NVIDIA GPU through CuPy, or on PyTorch, and
  every result records where it ran.** `simulation.Compute`, passed as
  `compute=`, set by a `with simulation.use(...)` block or by
  `PHONOMETRY_COMPUTE`, runs `FDTD2D`, `ElasticFDTD2D` and both simulation
  functions on NumPy, CuPy or torch in float64 or float32, and `.provenance`
  says where: the device, the dtype, the phonometry, NumPy and array library
  versions. The NumPy path did not move. On CuPy in float64 the fields came
  out bit-identical to NumPy's on an NVIDIA GeForce RTX 4060 with CuPy 14.2.0,
  the energy within 1.79e-16; torch on a CPU stays within 9e-16 in float64 and
  2e-06 in float32, and NumPy in float32 within 3e-06 of float64, over grids of
  up to 64 by 48 cells, up to 120 steps.
- **A simulation runs on another machine over SSH.** `Compute(host=...)` or
  `PHONOMETRY_COMPUTE=cupy@nas` sends a whole run to a node named in
  `hosts.toml`, as data and never as code, and returns the same result.
- **An FDTD run writes straight to a video, here or on a node.**
  `simulation.write_fdtd_animation` and `write_elastic_fdtd_animation` draw
  each frame as it is computed, 960 by 540 pixels by default and at least
  479 by 245 pixels; a run whose last frame comes at ten seconds or later has
  a wider floor, which its error names. `simulation.AnimationFrame` holds how
  a frame is drawn, its colour limit refusing a flag, and ffmpeg and ssh are
  found by one rule on every system.
- **An elastic P-SV solver.** `ElasticFDTD2D` and `elastic_fdtd_simulation` on
  the Virieux staggered grid, with `Material` (`STEEL`, `ALUMINUM`,
  `CONCRETE`, `WATER`, `AIR`), explosive and force sources, fluid-solid
  interfaces and `scholte_speed`.
- **Plane waves, impedance tubes and the far field.** `FDTD2D.add_plane_wave`
  and `PlaneWaveSource`, per-cell damping maps, and `far_field_from_contour`.
- **`fdtd_simulation` can keep every d-th cell of its snapshots**
  (`FDTDRecording(snapshot_decimation=)`), as `FDTD2D.run` could, and
  `pip install "phonometry[torch]"` installs the torch backend.

#### Fluids and solids

- **`phonometry.fluids`, the medium sound travels through.** `fluids.air()`
  computes humid air by IEC 61094-2:2009 Annex F; `sea_water()`,
  `sea_water_density()`, `ideal_gas()`, the absolute pressure at a depth and
  a Medwin sound-speed model join it.
- **`phonometry.solids`.** Beam, plate and bulk longitudinal speeds, their
  inverses and the thickness-coincidence product.

#### Materials

- **Biot poroelastic layers (Allard and Atalla)** in `layered_absorber`, and the
  limp-frame model with `check_limp_frame`.
- **Metadiffusers (Jimenez, Cox, Romero-Garcia and Groby, 2017).**
  `MetadiffuserWell` and `metadiffuser_polar_response`.
- **Suspended ceilings in a reverberation room (EN 16487:2014).**
- **Impedance tubes of any section in the ASTM E2611 branch**, and a square
  section in both branches.
- **Porous-material estimates from what a table prints**: porosity and flow
  resistivity from bulk density, characteristic lengths.

#### Published catalogues

- **Catalogues of materials read from the books.** Solids, fluids and gases,
  porous materials, absorption, scattering and diffusion, transmission loss,
  impact insulation, duct walls, resilient layers and ground surfaces, each
  row naming its table and saying what its source claims for each cell.
- **Catalogues of your own.** `io.read_catalogue` reads JSON or a spreadsheet
  saved as CSV into the same row classes, every `*_named` lookup takes
  `catalogue=`, and `io.catalogue_schema` returns a JSON Schema for editors.

#### Building acoustics

- **ISO 10140-1:2021 Annexes G, H, J and K.** Linings, floor coverings, sealed
  joints and rain noise in the laboratory, with the Figure H.4 and J.7 forms.
- **ISO 16032 (from the ISO/DIS 16032:2023 draft).** Service-equipment noise in
  buildings, with its on-site checks.
- **ISO 15186-3:2002**, insulation by intensity down to 50 Hz, and **the
  ISO 16283 low-frequency procedure** for rooms under 25 m³.
- **Heavy and soft impact sources** (ISO 16283-2 Annex A, ISO 10140-5 Annex F,
  JIS A 1418-2, ISO 717-2 Annex D).
- **The detailed ISO 12354-1/-2:2017 model**, band by band and path by path,
  with the EN 12354-5:2009 Annex D and F tables.
- **Prediction from material data**: resilient layers, floating floors and
  linings, ceiling plenum flanking (ISO 140-9, ASTM E1414, ASTM E413), wall
  ties, orthotropic panels and the plateau method.
- **The Spanish building code CTE DB-HR**: its A-weighted indices and
  requirements.

#### Room acoustics

- **ISO 3382-1 completed.** Sound strength G, lateral energy (J_LF, L_J), IACC,
  stage support, the reverberation-time uncertainty and the printed tables.
- **Workrooms: ISO 14257:2001** (spatial sound distribution) **and
  ISO 11690-3:1998** (choosing a prediction method).
- **Room modes and crowd noise (Long)**, and `steady_state_spl` with an
  absorption area, a per-band directivity or the reverberant field alone.

#### Sound power and emission

- **ISO 3743-1 and ISO 3743-2** (small sources in a hard-walled or a special
  reverberation room) and **ISO 3747:2010** (in situ, against a reference
  source).
- **ISO 26101:2017 room qualification and ISO 6926:2016 reference sources**,
  with ISO 3745 Annex A as amended in 2017.
- **ISO 8297** (a whole plant), **IEC 61063** (a steam turbine), **ISO 9295**
  (the 16 kHz octave) and **ISO 5136** (a fan in its duct).
- **The sound energy level L_J of a burst** (ISO 3744, ISO 3746, ISO 3741) and
  the emission level at a work station (ISO 11201, ISO 11202, ISO 11204).
- **ISO 9614-1 at discrete points**, its F1 indicator, the ISO 9614-3 fiche,
  and the IEC 61043 grading of intensity probes.
- **ISO 3746 survey positions beside three reflecting planes**, which raised
  `NotImplementedError`.

#### Noise control

- **Enclosures and cabins as built** (ISO 11546-1/-2:1995, ISO 11957:1996).
- **Silencers and screens**: ISO 7235, ISO 11691 and ISO 5135 in the
  laboratory, ISO 11820:1996 in situ, ISO 11821:1997 removable screens.
- **Control-valve noise**: IEC 60534-8-3 (gas, with low-noise trims and
  expanders) and IEC 60534-8-4 (liquid).
- **HVAC duct-borne noise from fan to room** (Long, ASHRAE, AHRI 885), with
  the VDI 2081 Parts 1 and 2 models beside the ASHRAE ones.
- **Room-to-room transmission, enclosure design and duct modes with flow**
  (Norton and Karczub), and `SilencerChain` for a silencer built by hand.

#### Environmental noise

- **Road noise barriers**: EN 1793-1, -2 and -3 ratings, EN 1793-5:2016
  reflection in situ, and the railway spectrum of EN 16272-3-1.
- **Railway rolling stock (ISO 3095:2013)** on a track judged by EN 15610 and
  EN 15461.
- **CNOSSOS-EU road and railway source emission** (Directive 2002/49/EC
  Annex II), checked against the Commission's workbooks.
- **Soundscape (ISO/TS 12913-2, ISO/TS 12913-3)**, road surfaces by
  statistical pass-by (ISO 11819-1) and distant blasts (ISO 13474).
- **Wind turbines at a dwelling (IEC TS 61400-11-2:2024)**, with the
  amplitude-modulation rating.
- **Outdoor sound software (ISO 17534-1, ISO/TR 17534-3)** and barriers
  measured in situ (ISO 10847:1997).
- **The Spanish noise regulation RD 1367/2007**: corrected levels, limits and
  the Article 25 assessment, with a fiche.

#### Aircraft

- **ECAC Doc 29 Vol. 2 Appendix B flight profiles** from a published ANP
  procedure (`approach_profile`, `departure_profile`), and **Appendix D NPD
  curves** for the airport's own air.
- **Rotorcraft hover and idle sources** derived from the ground hover ring
  (NORAH2 Table 3).

#### Vibration

- **Vibration in buildings by the DIN family**: DIN 45669-1/-2 (the meter and
  its mounting), DIN 45672-1/-2 (railways), DIN 4150-1, -2 and -3, and the
  E DIN 4150-2:2023 and E DIN 45672-3:2023 drafts.
- **Vibration meters (ISO 8041-1, ISO 8041-2)**, seats (ISO 10326-1:2016) and
  building frequencies (ISO 4866 Annex D).
- **Machines**: ISO 20816-1, ISO 20816-9 and ISO 10816-3 zones and limits, and
  bearing, gear and blade fault frequencies.
- **Structures**: mobility by impact hammer (ISO 7626-5:2019), the ISO 10846
  band average, driving-point method and adequacy checks, and experimental
  SEA.

#### Hearing and speech

- **Audiometric test methods (ISO 8253-1, ISO 8253-2)** and supra-aural
  earphone reference levels (ISO 389-1).
- **Hearing protectors (ISO 4869-1, -2, -3 and -6)**: real-ear attenuation,
  HML and SNR, earmuffs on a fixture, active noise reduction.
- **STI adjusted to other speech and noise levels (IEC 60268-16 Annex M)**,
  and the critical-band, equally-contributing and octave-band SII procedures
  of ANSI S3.5-1997.
- **The ERB_N bandwidth and the Cam scale (Glasberg and Moore 1990)** in
  `psychoacoustics`: `erb_bandwidth`, `cam_from_frequency` and
  `frequency_from_cam`.
- **The four decision criteria of ECMA-418-2 are published.**
  `psychoacoustics.AUDIBILITY_THRESHOLD_SONE_HMS` (0.01 sone_HMS, clause
  5.1.9), `PROMINENT_TONALITY_TU_HMS` (0.4 tu_HMS, clause 6.3),
  `PROMINENT_ROUGHNESS_ASPER` (0.2 asper, clause 7.2) and
  `PROMINENT_FLUCTUATION_STRENGTH_VACIL_HMS` (0.2 vacil_HMS, clause 9.2),
  each held to its printed page. No function applies them.
  `EcmaLoudness.basis_loudness_vs_time` holds the total basis loudness of
  Formula 26 in sone_HMS that the audibility criterion reads, block by block
  at the `times` of `loudness_vs_time`, and
  `EcmaLoudness.last_evaluated_block` the last block that holds the signal
  (l_end of Formula 40). The fluctuation criterion was
  `PROMINENT_FLUCTUATION_STRENGTH_VACIL` in 3.3.0; see [modules and
  functions][upgrade-modules].

#### Electroacoustics and broadcast

- **Headphones and earphones (IEC 60268-7:2010)** with the programme signal of
  IEC 60268-1:1985.
- **Induction loops (IEC 60118-4, IEC 62489-1)** and gain before feedback.
- **The ITU-R BS.468-4 quasi-peak meter**: `broadcast.quasi_peak_meter` and
  `verify_quasi_peak_dynamics`.

#### Underwater

- **Gaussian beams, eigenrays and sloping bottoms**, and `ray_trace` returns
  travel times, arc lengths and bounce counts.
- **Weston's shallow-water regimes, marine-mammal weighting and exposure
  criteria** (Southall 2019, NMFS 2018 and 2024), and the detection
  threshold, array gain and detection range of the sonar equation.

#### Results and figures

- **Results read well in a notebook**, as a table of their fields, and the
  wheel runs in Pyodide.
- **Every domain draws its set-ups.** 23 `plot_*` helpers draw a measurement
  or model geometry (impedance tube, barrier, plate, double wall, silencer,
  QRD and more), each with `ax=` and `language=`.

### Changed

- **A filter bank's class reads every requirement of its edition.**
  `verify_filter_class` grades the effective bandwidth and summation of
  IEC 61260-1:2014 (or 4.5.3 and 4.9 of IEC 61260:1995) beside the Table 1
  mask, each band at the input rate. See [the filter class][upgrade-filter-class].
- **The ISO 9053-2 thermal correction defaults to the air of IEC 61094-2**, not
  to the five values of Annex A.3; the printed Annex A.3 results stand.
- **A room under 25 m³ measured without the ISO 16283 low-frequency procedure
  warns** with `building.LowFrequencyWarning`.
- **Silencer results carry their plane-wave limit**
  (`ReactiveSilencerResult.plane_wave_limit`) and warn with
  `noise_control.PlaneWaveWarning` when the analysis runs past it, so a
  3.3.0 call can warn now.
- **Every warning has a topic of its own**, a `PhonometryWarning` subclass that
  is still a `UserWarning`, so existing filters keep working.
- **Records refuse at construction** a NaN, a per-band column of the wrong
  length and a field of the wrong kind, instead of drawing it wrong later.
  `aircraft.RotorcraftGround` refuses, when it is built, a flow resistivity
  that is neither a class letter nor numbers (`b"G"`, `None`, a complex
  value), where it stored any of them as given and left it to the event that
  read it.
- **The types say what a call takes and what it returns.** pyright's
  `--verifytypes` reads every public name as known, and every NumPy type the
  package annotates names its dtype. Every fixed choice is a `Literal`, a
  collection of choices and a mapping keyed by one included, the published
  tables are keyed by their vocabulary, and `help()` names the values each
  choice takes; a parameter whose body converts its argument takes any
  array-like, and one that takes numbers refuses a text; a count and a flag
  take the NumPy scalar their check takes, and a mapping of band values
  integer keys; a function of a number or an array, a filter object and a
  plot of one panel or several are overloaded on what decides their return;
  a record a caller builds declares the constructor a type checker reads; a
  choice beside numbers refuses a text to a type checker as at run time; and
  a misspelt root name is a type error. Nothing that ran stops running for
  this, but a variable annotated `ArrayLike`, or a `memoryview`, handed where
  numbers go is now a type error: annotate what it holds, or pass
  `np.asarray(view)`. See [a text before the call runs][upgrade-numbers].
- **Faster where it was slow.** `import phonometry` loads lazily (about 4 ms),
  a minute of 44.1 kHz audio is weighted in about 18 ms instead of 377 ms, and
  a large FDTD run no longer holds its snapshots twice. A weighting design
  now costs a few hundred milliseconds the first time for each curve, rate
  and mode in a process, where 3.3.0 took a few milliseconds; it is cached,
  and `high_accuracy=False` stays instant.
- **Installs on Python 3.12**, with floors measured in CI on each Python it
  supports: on 3.12 NumPy 2.0.2, SciPy 1.14.0, numba 0.60.0 and torch 2.3.0,
  on 3.13 and 3.14 the first releases with a wheel for them, and matplotlib
  3.10.7, reportlab 4.3.0, svglib 0.9.1 and soundfile 0.12.0 everywhere. The
  torch floor on Python 3.13, 2.5.0, has a wheel for Linux on x86-64 only;
  macOS on ARM, Windows on x86-64 and Linux on ARM take torch 2.6.0, the
  oldest release with a wheel there.
- **The conformance claim counts normative designations and further
  sources.** The README, the badge, the conformance report and the
  documentation say that the checks run across 111 domains, against 230
  normative designations and 121 further published sources, read from
  `docs/conformance.json`, where they counted groups of citations as
  standards.
- **The documentation lives at https://docs.jmrp.io/phonometry/**, organised by
  topic in English and Spanish, and every address the site published before
  redirects to where the page is now. The `docs/` markdown mirror follows the
  same topic layout, so its 3.3.0 file paths are gone, and the `llms.txt`
  shards are served by the site under topic names. The errata register cites
  each defect by edition, PDF page and printed folio. Every install line a
  reader with 3.x may follow says to upgrade with `pip install -U phonometry`,
  with the extras they use. A new Environments section says how
  to install and run phonometry with pip and uv, conda, Jupyter,
  JupyterLite and Pyodide, Docker and a type checker. The API reference
  shows the tables its docstrings hold as tables, `help()` of every domain
  opens with what it holds, and no docstring writes a hyphen or a double
  hyphen as a dash.
- **The bundled EASA ANP tables carry EASA's terms and no condition of
  ours**, quoted in `aircraft/data/anp/PROVENANCE.md` beside the
  acknowledgement, where they were said to be redistributed for
  non-commercial use. The PyOctaveBand transition package moves to 2.2.1,
  still pinned below phonometry 4, and declares and carries the MIT licence.
- **A weighting design gives the same bytes on every platform.** It takes
  its transcendentals, the BS.468-4 poles and the second-order sections from
  the package's own arithmetic instead of the C library, LAPACK and the
  BLAS, so macOS, Windows, Linux on ARM and musl design the Linux bytes. On
  Linux six of the 133 designs CI checks move by their last bits (A and C at
  44.1 and 88.2 kHz, D at 88.2 kHz, G at 1.5 kHz), the nineteen BS.468-4
  designs by at most 0.0072 dB of response and the AU weighting at 100 and
  200 Hz by up to two units in the last place;
  `electroacoustics.weighting_bs468` moves by at most 4e-14 dB. A design
  costs about 270 ms where it cost about 200.
- **A sample rate need not be a whole number.**
  `vibration.evaluate_train_passage`, `signals.resample_signal` handed a
  `Signal` and the EN 15610 Method B bank run at a fractional rate, where
  they refused one, and the functions that hand their rate to a filter
  (`electroacoustics.weighted_thd`, `environment.sound_pressure_level_history`,
  `broadcast.quasi_peak_meter` and the others) hand it on as it is, where
  they rounded it.
- **English text writes the decimal point**, a value restated from a
  standard that prints a comma included, and Spanish keeps the comma: the
  warnings and messages that quote a number, the catalogue rows written in
  English, the `reference` of IEC 61672-1 Table B.1 above 8 kHz and the
  ISO 17534-1 quantile symbols `q_{0.1}` and `q_{0.9}` change their text. No
  value changes.
- **A missing extra names the conda command beside pip's, a domain offers
  only what it publishes, and a record's table shows its units.** Each
  install hint ends with both commands; `dir()` and tab completion of each
  of the 21 domains list its `__all__` alone; and a record's notebook table
  shows the unit of every field that has one.
- **Since 4.0.0rc1.** `vibration.blade_pass_frequencies` returns a
  `BladePassResult` that holds the lobe patterns of a ducted fan apart from
  its lines, as signed speeds of rotation, where rc1 listed them as lines at
  those speeds; the ± 50 % of ISO 4866 D.2 is
  `vibration.EMPIRICAL_FREQUENCY_ERROR`, not `EMPIRICAL_FREQUENCY_TOLERANCE`;
  `ElasticFDTD2D.from_regions` takes the engine's options by name;
  `noise_control.cascade` multiplies matrices alone; a record that holds a
  read-only mapping pickles and deep-copies, and every record comes back
  from `pickle` or `copy.deepcopy` holding its arrays read-only; and a
  `Signal` or a `SignalOrigin` pickled under rc1 no longer unpickles, since
  their module is `phonometry._internal.signal`. See [the lobe
  patterns][upgrade-lobes].

### Removed

- **The aliases deprecated in 3.1 and 3.2**: `octavefilter`,
  `getansifrequencies`, `normalizedfreq`, `calculate_sensitivity`, the
  ISO 12999-1 `coverage_factor` and `expanded_uncertainty`, `ExposureWarning`,
  the keywords `sample_rate`, `humidity` and `room_volume`, and the flat
  module paths such as `phonometry.levels`.
- **Duplicate and superseded functions**: `partial_exposure`,
  `combine_uncertainties`, `satisfies_lower_requirement`,
  `strong_coupling_satisfied`, `tonal_seeking_survey`,
  `filter_class_compliance` and the rest of [the names that are
  gone][upgrade-gone].
- **`BandUncertainty.to_arrays()`**, the public type aliases and the private
  `phonometry._plotting` re-export; `filters.compliance` no longer answers
  for the weighting transcriptions by their old private names, which
  `filters.weighting_compliance` holds.

### Fixed

- **The default filter banks are class 1 of IEC 61260-1:2014.** Alias images
  sat 68.9 dB down in the octave bank and the decimated summation broke 5.16;
  band levels move by up to 0.07 dB.
- **A and C weightings meet IEC 61672-1 class 1 at every rate from 8 kHz.**
  In 3.3.0 the default weighting lost up to 16 dB at the Table 3 rows within
  a tenth of the Nyquist frequency: A and C at fs = 16 kHz met no class at
  the 8 kHz row, and A at 32 kHz met class 2, while `verify_weighting_class`
  reported class 1, because it graded the designed sections and not the path
  a signal takes. The filter is now designed at the input rate, AU verifies
  too, and weighted levels move in the top octaves: at 48 kHz by about 0.1 dB
  at 10 kHz, 0.4 dB at 16 kHz and 0.9 dB at 20 kHz. `stateful=True` ran the
  plain bilinear design in 3.3.0 and runs the accurate one now, so stateful
  output changes, and a stateful G weighting reads 0 dB at its 10 Hz
  reference.
- **The ITU-R BS.468-4 curve comes from the printed network**, not from an
  interpolated Table 1, which was 0.61 dB off near 11 kHz.
- **SAE ARP 5534 band attenuation uses the ARP's own saturation vapour
  pressure**, so ECAC Doc 29 Table D-3c reproduces to the last digit.
- **A value exactly on a printed limit is judged by its decimal value**, the
  same on every machine; NC and RC ratings round half to even.
- **`room.open_plan_metrics` returns NaN for a distraction or privacy
  distance the STI never reaches**, where 3.3.0 returned a distance of the
  order of 1e16 m.
- **The ISO 3382 fiche takes the single-number reverberation time over 400 Hz
  to 1250 Hz** for a third-octave analysis, as Clause 9.1 prints.
- **ISO 3746 survey positions over one reflecting plane** are those of
  ISO 3746 Table B.1, whatever `tones` says.
- **The ray solvers reflect exactly at a boundary**, and `ray_trace` takes the
  gradient of the segment a ray is entering.
- **`extended_tube_chamber` models the straight section over L - L_a - L_b**,
  reproducing Bies Figure 8.20.
- **`installed_dynamic_stiffness` no longer reads a missing gas term as zero**
  below 100 kPa·s/m².
- **A temperature at or below absolute zero is refused** across the tree.
- **The impulsive-sound analysis refuses a multichannel signal** instead of
  reading it as one channel twice as long.
- **The ISO 10846 fiche reads its headline at the lowest valid line.**
- **An ISO 9612 instrument that Table C.5 does not list raises `ValueError`**,
  not a `KeyError` from a table lookup.
- **Plots accept matplotlib's short aliases and `label=`**, write the Spanish
  decimal comma on every axis, keep their legend off a second scale, draw a
  band with no reading as no bar, stay visible on a dark theme, and close
  the figure they opened when they raise.
- **Fiches keep their size under any `savefig` setting**, refuse a table that
  does not fit one page, write the Spanish decimal comma in band columns, and
  the IEC 61400-11 tonality fiche shows the spectrum under its critical band
  on every svglib the `report` extra admits.
- **`emission.grade_from_local_correction` grades a method A.2 correction
  by Condition (A.6) of ISO 11202:2010** when given `largest_dimension_m=`:
  a correction above 3.34 dB, 2.82 dB or 2.41 dB, by the largest dimension
  of the source, is grade 3, where it came out grade 2.
- **ISO 9295 keeps its digits where a reflection or an absorption rounds to
  one.** `materials.standing_wave_normalized_impedance` lost up to 4e-6 of
  its result at large standing-wave ratios and gave inf + nan j past about
  1e16, and `emission.room_constant_from_reverberation_time` lost every
  digit once its exponent passed about 37.
- **A half-octave band is labelled with three significant digits**, as
  Annex E.2 of IEC 61260-1 asks: the bands at 595.7 Hz and 841.4 Hz read
  `596` and `841`, not `600` and `840`, and a band finer than 1/36 octave
  takes the digits that keep its labels apart. Centres, edges and levels do
  not move.
- **A filter bank on its default span says nothing at 44.1 kHz.** The span
  is trimmed to the bands the rate holds, the ones the bank kept before;
  limits the caller gives still warn and name the bands left out, and a
  rate that holds no band at all raises `ValueError`.
- **A documented refusal comes before any warning**, so under
  `python -W error` a call raises its refusal and not the advisory before
  it.
- **An FDTD run refuses by name what it cannot step**: a run longer than
  its record can hold, a time step that rounds to zero or to infinity, and a
  time or a waveform sample that is not one real number. A `Decimal` or a
  `Fraction` steps as the float it reads as, and a `ContourProbe` built
  through its class samples.
- **A writer puts its file at the name only once it is whole.** `io.write`,
  `io.convert`, every `.report()`, the response plot of a filter bank and
  the video writers write beside the target and rename over it, keeping the
  old file's permission bits, so a write stopped half way leaves the file
  that was there. `.report()` takes a `pathlib.Path`, and a path object of
  another library reaches the file it names. See [once it is
  whole][upgrade-writer].
- **Two threads importing two domains no longer deadlock**, and with
  `[perf]` every package imports where numba can write no cache.
- **Missing matplotlib, an overflowing record and a saturating tangent are
  handled.** Seventeen plots and fiches that raised a bare
  `ModuleNotFoundError` give the install hint; `signals.envelope_spectrum`
  returns the same result past the floating-point range on every SciPy
  without a NumPy warning; the tangents of the layered absorber, the slits,
  the couplers, Maekawa's barrier and the Biot and capillary models
  saturate quietly on Windows too; and a WAV reads from a file system that
  cannot be memory-mapped, such as JupyterLite's.

### Security

- **A reader refuses a name that holds no regular file.** `io.read`,
  `io.info`, `io.read_blocks`, `io.convert` and
  `aircraft.load_anp_database` refuse a named pipe, a device, a socket or a
  directory with a `ValueError` naming the file, before they open it, where a
  pipe no one wrote to kept the call waiting and a link to `/dev/zero` was
  read without end. The ANP reader reads a table of at most 32 MiB and
  refuses a cell that holds no finite number, or a count that is no whole
  number, with its table, line and column. A message that names a file
  writes its control characters and its marks that reorder text as escapes.
  See [a reader refuses a name][upgrade-readers].
- **A remote run starts your own ssh, and nothing crosses as code.** ssh runs
  with no terminal and no agent, X11 or port forwarding, the run travels as
  data and is checked again on the node, every byte the node sends is checked
  before it is read, its text reaches you with its control characters and
  marks that reorder text escaped, and a warning class the node names is
  imported only from phonometry's own modules. ffmpeg and ssh run by their
  full path, with every argument checked before they start.
- **Releases go out by trusted publishing**, each file with a Sigstore
  attestation, and the GitHub Release carries the checksum file
  `phonometry-<version>.sha256` and a CycloneDX SBOM, every one of its four
  files with build provenance. The release publishes only from a commit on
  which Python CI succeeded and refuses a wheel or an sdist that does not
  declare the MIT licence or carry its text. `PyOctaveBand` stays on the 3.x
  line.
- **A release rebuilds from its tag to the same bytes** on Linux and macOS
  with `scripts/build_release.py`, which the release checks by building twice
  and by rebuilding the tag on macOS after it publishes; the sdist of
  4.0.0rc1 carried the build time and the builder's user, and its wheel the
  builder's umask.
- **`SECURITY.md` says what is supported, how to report a vulnerability in
  private and how to verify and rebuild a release**, and zizmor audits every
  workflow in CI.

### For contributors

- **One written style guide.** `docs/contributing/` gives every rule an
  identifier and names the check that enforces it; `AGENTS.md` sends coding
  agents there first.
- **Guards close classes of defect**: em dashes and a spaced double hyphen,
  breakable digit groups, units in parameter names, mutable published
  tables, float equality and figure legibility, each a `scripts/check_*.py`
  or a test that CI runs.
- **Ruff formats and lints, a bare `mypy` checks `src`, `scripts`,
  `stub/src`, `tests/static_typing` and the conformance scripts against the
  oracle tables they read, and the development requirements are pinned.**
- **CI tests the dependency floors, the GPU parity record, notebooks in
  Pyodide and the MPS backend**, builds the release twice on Linux and once
  more on macOS on every pull request, and builds the site on every pull
  request that touches it.
- **The documentation clips live in the phonometry-assets repository.**
- **The test suite runs from a source archive**, skipping with a reason the
  tests that ask git about the repository, and **fails on a warning a test
  did not ask for**.

## [4.0.0rc1] - 2026-09-10

The first release candidate of 4.0.0, published as a pre-release: `pip` leaves
it alone without `--pre`, and it does not become the repository's latest
release.

4.0.0 is a hard break with no compatibility layer. What it removes, moves and
renames is written above under `[4.0.0]`, and
[Upgrading from 3.3 to 4.0](https://docs.jmrp.io/phonometry/start/upgrading/)
is the short version: the one rule for imports, the five modules that split
rather than moved, the three places where the obvious fix is the wrong one,
and the table of what each name became.

This is also where the `PyOctaveBand` transition package stops. Its pin has
capped phonometry below the next major since it was published, so `pip install
-U PyOctaveBand` keeps resolving the 3.x line and nothing an installed user has
breaks. What changes is what the published page says: PyOctaveBand 2.2.0 states
that the bridge ends at 3.x, why a stub that followed 4.0 could not keep its
promise, and where the map out is, and the shim's own `FutureWarning` now
carries that link too. The test that used to fail the build when the tree left
the pin is replaced by the ones that hold the page to the decision taken: the
requirement it prints has to be the requirement the resolver reads, and once
the tree is outside it the page may no longer say that renaming the import is
the whole of the migration.

## [3.3.0] - 2026-07-27

### Added

- Documentation site: a "Quick answers" section (Spanish mirror: "Respuestas
  rápidas") at the end of ten core guides (levels, filter banks, weighting,
  calibration, loudness, room acoustics, sound power, field insulation, speech
  intelligibility, FDTD), three question-formed headings each whose one-
  paragraph answers are self-contained restatements of the guide's own
  load-bearing facts. Question-shaped headings are what conversational
  assistants match against user queries; the site had two across 45 sampled
  pages.
- Documentation site: a visible byline under the H1 of every guide and of
  Getting Started ("By José M. Requena Plens · Published … , updated …",
  localized on the Spanish pages), surfacing as text what each page already
  asserted in its JSON-LD, with the author name linking to the About page.
- Documentation site: the About page states the maintainer's education on the
  record (Telecommunications Engineer in Sound and Image, Universidad de
  Alicante, 2011-2018; MSc in Acoustics Engineering, Universitat Politècnica
  de València, 2018-2019; acoustics researcher at the UPV 2020-2023, the
  degrees on the public ORCID record) and adds a direct contact address for
  readers who cannot use the issue tracker.
- Documentation site: the `#person` entity now carries `alumniOf` and
  `hasCredential`. The claim lives in the canonical identity document on
  jmrp.io (published there for every consumer of the entity, not restated
  per site); this site picks it up through its build-time fetch, and the
  committed offline snapshot was refreshed to match.
- Documentation site: a `Content-Security-Policy` meta tag on every page
  (GitHub Pages cannot send it as a header): everything the site loads is
  first-party, and the policy pins that fact.
- Documentation site structured data: the home pages carry a `WebPage` node
  with a `speakable` pointer (title and tagline), the guides and reference
  hubs are dual-typed `CollectionPage` (the guides hub linking its existing
  areas `ItemList` as `mainEntity`), and every article node states
  `wordCount` and `articleSection`.
- The documentation site now renders the numerical conformance report itself:
  `/reference/conformance/` and its Spanish mirror carry every conformance
  table, collapsible section by collapsible section, instead of describing the
  report and linking out to GitHub.
- New page `/reference/errata/` (and `/es/reference/errata/`) publishing the
  registry of defects found in the published sources the library implements
  from: misprints, worked examples that contradict their own normative
  clauses, broken cross-references, each with its evidence, the reading the
  library implements and the test pinning it. Linked from the conformance page
  and from the reference index.
- `make site-reports` (`scripts/generate_site_reports.py`) transplants the
  bodies of `docs/CONFORMANCE.md` and `docs/ERRATA.md` into those four pages,
  below the hand-written introduction each one keeps, rewriting the
  repository-relative links to their GitHub targets. Nothing is hand-copied,
  and a CI job fails the build if a page drifts from its source document.
- Documentation site: an **About** page (English and Spanish) naming who
  maintains the library, with the ORCID, Google Scholar, ResearchGate, GitHub
  and personal-site identities as visible links, how each metric is built from
  the text of its governing standard and checked in CI, how to report an error
  (including the errata registry for defects found in published standards), a
  "Cite this software" block with the Zenodo DOI plus APA and BibTeX entries
  derived from `CITATION.cff`, and the MIT licence.
- Packaging metadata: `Documentation`, `Source`, `Changelog` and `DOI` entries
  in `[project.urls]`, and a `keywords` list covering the domains the library
  spans and the designations of the standards it implements, so a PyPI search
  for a standard number finds the package.
- A conventional `/sitemap.xml` entry point alongside the generated
  `sitemap-index.xml`, for crawlers that probe the default path.
- A clean markdown copy of every page, published next to its HTML as
  `index.md` and advertised with `<link rel="alternate" type="text/markdown">`.
  A rendered page is roughly 90% chrome (the sidebar alone is about 76 kB on
  every page), and the only clean alternative was a single file far too large
  to fetch; `/guides/levels/index.md` is 31 kB against 388 kB of HTML.
- `scripts/check_conformance_claims.py`, run by `make conformance` and by CI:
  it fails the build if any page states a conformance count that disagrees with
  the generated report. The counts had been typed out in several places and two
  of them were a release behind, so the landing page and the page arguing for
  the library's verifiability gave different numbers.
- `ExtendedWeightedRatingResult.plot()` and `ExtendedImpactRatingResult.plot()`
  (ISO 717-1 Annex B / ISO 717-2 A.2.1): the enlarged-range results now carry
  the full measured band curve (`band_centers`, `measured`) and draw it
  against the shifted reference on the 16 core bands, with the unfavourable
  deviations shaded, the enlarged-range bands marked and every covered
  adaptation term in the title (English and Spanish labels).
- Building and structure-borne documentation figures: twelve new deterministic
  figures across the field/laboratory/prediction insulation guides and the
  structure-borne pages (enlarged-range rating, ISO 16283-1 field chain,
  ISO 16283-3 facade quantities, ISO 10052 survey impact, ISO 10140
  laboratory quantities, ISO 15186-1 small elements, ISO 10848 flanking
  Dn,f, EN 12354-2 impact terms, EN 12354-4 radiated power, the rated Sharp
  panel, the wave-approach junction Kij design chart and the ISO 7626
  driving-point mobility reading), each embedded next to its snippet in the
  English guide, the Spanish mirror and the docs mirror with the dual
  one-line `.plot()` / hand-written matplotlib code blocks, plus one-line
  `res.plot()` mentions throughout the building and vibration guides.
- Junction-transmission guide: a worked example feeding the wave-approach
  `K12` of a 100/200 mm concrete X-junction into the EN 12354-1 flanking
  model, and a See-also section; the EN 12354-5 guide cites Hopkins (2007)
  Section 2.8 for the point-excited-plate power input behind the coupling
  term and links the mobility chain. The docs mirrors regain their missing
  ISO 10052 survey-report, ISO 16283-3 facade-report, ISO 10846 fiche and
  panel concept sections.
- `ModulationDistortionResult.plot()` (IEC 60268-3 14.12.7): the result now
  carries the measured carrier amplitude and the four modulation-sideband
  frequencies/amplitudes, and its new `.plot()` draws the carrier (0 dB
  reference) and the `f2 ± f1` / `f2 ± 2f1` sidebands with the per-order
  `d2`/`d3` and the SMPTE combined RMS annotated, the modulation counterpart
  of `HarmonicDistortionResult.plot()`.
- `field_indicators` (ISO 9614-1:1993 Annex A) now accepts 2D
  `(positions, bands)` arrays plus band centre `frequencies` and returns the
  per-band `F2`/`F3`/`F4` arrays; the `FieldIndicators` result gains a
  `frequency` field and a `.plot(dynamic_capability=...)` that draws `F2` and
  `F3` per band against the criterion-1 dynamic capability `Ld` with the
  non-uniformity `F4` on a twin axis. Scalar 1D behaviour is unchanged.
- Documentation figures for the emission and electroacoustics guides
  (four variants each, EN/ES x light/dark): modulation sidebands, baffled
  piston radiation impedance `R1`/`X1`, ISO 9614-1 field indicators vs `Ld`,
  side-branch silencer transmission loss, ASHRAE duct end reflection loss,
  machine-enclosure insertion loss `R − C`, minimum-phase/all-pass
  decomposition, BS.1770 gating and the EBU Tech 3342 loudness range, each
  embedded with its one-line `.plot()` and by-hand matplotlib snippet in the
  English guide, the Spanish mirror and the GitHub docs page.
- `docs/electroacoustics.md` gains the IEC 60268-5 loudspeaker and
  IEC 60268-4 microphone rated-characteristics report sections, and
  `docs/sound-power.md` the measurement-report (`.report()`) and ISO 4871
  noise-emission-declaration sections, matching the site guides.
- `ResampledSignalResult.plot()`: the anti-alias filter the resampler
  actually delivered, drawn against its design specification (passband and
  stopband edges, design attenuation, the rejected band shaded), with
  English and Spanish labels.
- Core metrology documentation figures: eleven new deterministic figures
  across the signal-analysis guides (the resampling anti-alias filter
  against its spec, real/power/complex cepstrum variants, low-time
  liftering, correlation normalizations, cross-correlation impulse-response
  alignment, the Hilbert envelope with instantaneous frequency, the
  cross-spectral density of a delayed path, the coherent output spectrum
  with its SNR, Golay exact recovery, the sqrt(N) noise law of synchronous
  averaging and the reverse-arrangements runs test), each embedded next to
  its snippet in the English guide, the Spanish mirror and the docs mirror
  with the dual one-line `.plot()` / hand-written matplotlib code blocks,
  plus one-line `res.plot()` mentions throughout the metrology guides.
- Core metrology guide prose: the multichannel guide is rewritten around a
  concrete array-measurement story with per-channel guarantees and Bendat &
  Piersol citations; the levels, time-weighting and calibration guides gain
  real introductions (descriptor families and when to use each, detector
  history behind Fast/Slow/Impulse, the field versus laboratory calibration
  workflow); the time-frequency, synchronous-averaging, MISO-coherence,
  GUM-uncertainty and test-signals guides gain See-also sections, practical
  guidance (conditioning order, diagnostics tool choice, window choice) and
  the references behind them.
- Per-guide scope disclosure: 58 English guides and their Spanish mirrors gain
  a "Covered / Not covered" section naming the clauses, formulae, tables and
  annexes of the governing standard that are implemented, and the ones that
  are not, pointing at the page where a missing piece lives when the library
  provides it elsewhere. The eight guides that already stated their negative
  scope in prose keep it as written, so the whole guide set now backs the
  landing-page claim that each guide says what it does not do.
- Query-shaped openers on six guides (field insulation ratings, loudness,
  frequency weighting, occupational exposure, the speech transmission index
  and EN 12354 prediction): a question heading followed by a direct answer
  with the function call and the worked value from the example below it, in
  English and Spanish, with the existing narrative left untouched.
- Getting Started opens with a lead paragraph saying what phonometry is and
  what the first minute of use produces, in English and Spanish, so the page
  no longer starts on an installation tab label.
- New page `/guides/` (and `/es/guides/`), the landing page for the largest
  cluster on the site. It groups the 66 guides into the nine documented areas,
  each with what the area is for, the standards implemented in it and a
  one-line summary of every guide, linking both to the area overview and to
  the guides themselves. The URL was cited as a breadcrumb ancestor and
  referenced from the navigation while returning 404 and staying out of the
  sitemap; it is now a real page, carrying `ItemList` structured data for the
  nine areas.
- New page `/reference/glossary/` (and `/es/reference/glossary/`): a reference
  glossary of every acoustic quantity the guides compute, one row per symbol
  with a one-sentence definition, the unit, the standard and clause that
  defines it and the guide that implements it, across levels, environmental
  and occupational descriptors, weighting, room acoustics, speech, sound
  insulation, materials, vibration, psychoacoustics, electroacoustics,
  aircraft, underwater acoustics and measurement uncertainty. Marked up as a
  `DefinedTermSet` with one `DefinedTerm` per quantity, each carrying its
  symbol as `termCode` and pointing at the implementing guide, so the
  vocabulary is dereferenceable rather than prose. Definitions and clause
  citations are taken from the standards the guides implement; where the
  defining clause is not established, the entry names the standard only.

### Changed

- Documentation site: each KaTeX formula now serialises exactly once for text
  extractors. The MathML block (whose text a DOM walker emitted alongside the
  visual layer, so quoted formulas came out doubled and garbled) is removed
  and the original TeX travels as an `aria-label` on the formula root with
  `role="math"`, the same pattern GitHub uses for rendered math. Screen
  readers announce the TeX source; the visual rendering is unchanged.
- Documentation site: WebP figures now carry intrinsic `width`/`height`
  attributes like the SVG ones already did (the dimensions are read from the
  RIFF header at build time), so the browser reserves the right box before
  the bytes arrive and the page no longer shifts as they load.
- Documentation site: display formulas and collapsible code sections use CSS
  `content-visibility: auto`, so the heaviest guides (the two insulation ones
  run past 10k words) skip layout of what is far below the fold.
- Documentation site: three guide titles that exceeded 65 characters with the
  site suffix (atmospheric refraction, data qualification, dynamic stiffness)
  were shortened so they no longer truncate in search and AI answer snippets.
- The Zenodo deposition metadata (`.zenodo.json`) describes the library as it
  is. Its title, description and keywords were the octave-band ones: a 323
  character summary and six keywords, none of them naming building acoustics,
  psychoacoustics, vibration, environmental, aircraft or underwater noise. The
  record is a top-tier source for scholarly grounding and it was advertising a
  fraction of the package. `scripts/check_conformance_claims.py` now covers
  this file too, since its description states the conformance counts and, like
  the landing page, has no build step to interpolate them through.

- The documentation site serves its own figures, animations and example
  fiches instead of hotlinking `raw.githubusercontent.com`. That host is not a
  CDN, caches for half as long as the Pages origin, is rate limited, is one
  GitHub explicitly asks people not to use as an asset host, and the URLs were
  pinned to `main`, so renaming a figure silently broke every published page
  showing it. A prebuild step stages the media from `.github/images` and
  `.github/reports`: SVG is copied verbatim, the rasters are recompressed with
  the existing image step (36 MB down to 21.7 MB), the WebM animations are
  copied as they are, and the GIFs are skipped since they exist only for the
  markdown mirror, which cannot play WebM. The mirror under `docs/` and the
  README keep their absolute URLs, since GitHub renders those with no build
  step.
- Every page now carries one JSON-LD `@graph` instead of a script per node.
  Google merged the separate blocks before evaluating them, but a plain
  JSON-LD processor expands each `<script>` as its own document, and in that
  reading the `@id` references to the site-wide Person, WebSite and
  SoftwareApplication nodes pointed at nodes with no properties.
- Breadcrumbs are derived from the navigation tree rather than from URL path
  segments. The segment-based trails named grouping prefixes that are not
  routes (`/guides/`, `/guides/sections/`, `/reference/api/<domain>/`), so 414
  of 442 pages advertised a hierarchy that did not resolve, and the labels were
  machine-titlecased in both locales ("Api", "Building"). Labels now come from
  the sidebar, translations included, and a crumb is emitted only where a page
  exists.
- `datePublished` in the per-page structured data is the commit that added the
  page, not the commit that last touched it. The two were the same value, so
  every page claimed it had been published on the day it was last edited, and a
  typo fix moved a guide's publication date forward.
- The `SoftwareApplication` and `WebSite` nodes describe what the library
  covers now. Their description, `featureList` and `keywords` still described
  the fractional octave filter bank the project began as, contradicting the
  visible meta description on the same page; all three are derived from the
  nine documented areas in `src/data/home.ts`, so they follow the landing page.
  The node also declares `alternateName: PyOctaveBand`.
- The `Person` node matches its canonical definition at jmrp.io: the ORCID is
  present as an `identifier`, `knowsAbout` entries are Wikidata-grounded rather
  than free text, and the Bluesky profile is included.
- Guides are typed `TechArticle` + `LearningResource`, and the generated API
  pages use `APIReference`, which is the exact schema.org type for what they
  document. Each page also links its counterpart in the other language through
  `workTranslation` / `translationOfWork`.
- Each page's typed bibliography reaches the structured data: `citation` for
  every entry, `isBasedOn` and `about` for the standards the page implements,
  with one stable `@id` per work minted on the bibliography page so a standard
  is a single entity cited by many pages rather than a repeated string.
- The generated API reference pages lead with what the module does. All 120
  opened with the "auto-generated, do not edit by hand" provenance note, so a
  maintenance instruction was the search snippet and the `speakable` target on
  every one of them; the note now follows the module summary.
- The conformance report page carries `Dataset` structured data, with its
  column schema, its download URL and the DOI. It is the most citable object
  the project has and it was typed as an article about a report rather than as
  the report.
- The generated API reference pages describe themselves with the module's own
  docstring summary. They previously all read "Public API of
  phonometry.<module> (auto-generated)", which restates the URL, while the page
  body already opened with a precise summary naming the standards implemented.
- `llms.txt` is generated from the documentation tree instead of a hand-kept
  list. The list had been written for the original filter-bank library and
  never extended, so it named 42 of 221 English pages and left whole domains
  (aircraft noise, underwater propagation, FDTD simulation, the entire API
  reference) invisible, under a summary that still described a filter bank.
  The generator now fails if a page cannot be placed. The full text is also
  published as one file per area, each small enough to fetch whole, since
  `llms-full.txt` is far past the size most clients will read.
- The documentation `robots.txt` served under the site subpath now declares the
  same four `Content-Signal` keys as the authoritative file at the domain root
  (`search`, `ai-train`, `ai-input`, `ai-retrieval`), and says in a comment
  which of the two is authoritative.
- The docs deploy workflow also triggers on `docs/` and on the llms.txt
  generator, so a change to the markdown mirror republishes the site instead of
  leaving the published `llms.txt` behind the docs.

### Fixed

- Formulas no longer serialize twice into the page text. KaTeX emits the
  original TeX in an `<annotation>` inside the MathML, which is not
  `aria-hidden`, so a text extractor read `L_eq` as `LeqL_{eq}Leq`. The
  annotation is dropped and the MathML kept, on the standards formulas that
  carry most of the documentation's value.
- Figures declare their intrinsic size, read from the SVG at build time, so the
  browser reserves the right box instead of reflowing the page as each lazy
  image arrives. Almost none carried dimensions before (0 of 12 on one sampled
  guide, 2 of 50 on another).
- A figure pair no longer downloads the palette the reader will not see.
  `display: none` suppresses a lazy fetch but not an eager one, so an
  above-the-fold figure fetched both variants and discarded one, about 37 kB on
  the landing page and in either theme. Both variants are lazy now, with
  `fetchpriority="high"` preserving the head start.
- The landing page has a title of its own. Both locales rendered
  "phonometry | phonometry", spending the highest-weighted element on the entry
  page on nothing, and the two splash pages are typed `og:type: website` rather
  than `article`.
- The 404 page no longer emits article structured data headlined "404".
- `.report()` fiches: consecutive lines of wrapped prose no longer collide
  vertically when the text carries `<sub>`/`<super>` markup (e.g. the
  EN 12354-5 formula strip, where the subscripts of `L_n,s,ij` overprinted
  the next line). reportlab shifts a script by half the font size but spaces
  lines by the style's fixed leading alone (its `autoLeading` modes ignore
  the script rise), so every fiche paragraph is now built through a shared
  factory that moderates the shift to the typographic quarter-em, which fits
  inside the fixed leading of every fiche style; the committed example fiches
  are regenerated accordingly.
- Restore the `phonometry._plotting` compatibility re-exports that were lost
  during the lint modernization: the module is again a silent re-export of
  every plot renderer moved to `phonometry._plot` (kept for one deprecation
  cycle, removed in 4.0), now with an explicit `__all__` so the lint fixers
  keep it, and the deprecation test suite asserts the full re-export surface.
- `sound_power_reverberation` / `sound_power_comparison` (ISO 3741:2010): with
  per-position levels the background correction is now applied at each
  microphone position, as clauses 9.1.2/9.1.3 prescribe: `K1i` per position
  (Eq. 14), position levels corrected first (Eq. 15), then energy-averaged
  (Eq. 16). The previous single `K1` from the position-averaged spectra could
  sit up to ~0.2 dB off when positions had spread margins around the 6/10 dB
  criteria, and missed per-position clamps. Pre-averaged 1D spectra keep the
  single-`K1` path, now documented as an approximation.
- `sound_power_intensity` (ISO 9614-2:1996): the A-weighted total now omits
  the bands in which criteria 1 and/or 2 are not satisfied, as clause 10.6 b
  requires, whenever the criteria are evaluable (`pressure_levels` and
  `pressure_residual_index` supplied); the omitted bands are flagged in the
  new `a_weighting_omitted_bands` result field and named in the `.report()`
  basis strip (English and Spanish). Without the criteria inputs the previous
  behavior is kept and a `SoundPowerWarning` notes the missing screening.
- `precision_qualification` (ISO 9614-3:2002): a band whose doubled-density
  scan satisfies criterion 5 now qualifies as a final result even where
  `FS(2) >= 2` fails criterion 4 (C.1.6.2).
- `sound_power_anechoic` (ISO 3745:2012): one-third-octave bands above 10 kHz
  (which the sigma_R0 tables cover up to 20 kHz) no longer abort the whole
  determination because the ISO 3744 Annex E A-weighting table stops at
  10 kHz; the per-band levels and uncertainties stay defined and only the
  A-weighted total is `NaN`.
- `background_noise_correction` (ISO 3744:2010 / ISO 3746:2010): `K1 = 0` only
  strictly above the upper criterion; at exactly `dLp = 15 dB` (engineering,
  8.2.3) or `10 dB` (survey, 8.3.3) Equation (16) still applies, restoring the
  0.14 dB / 0.46 dB correction at the boundary.
- `OperatingModeDeclaration` (ISO 4871:1996): dual-number verification per
  clause 6.2 now compares `L_1` against the sum of the separately rounded
  declared values (`round(L_WA) + round(K_WA)`, clause 3.16) through the new
  `verified_dual` / `dual_number_verification_limit` members, and the
  dual-number `.report()` fiche follows the Annex B.2 layout exactly (the
  derived `L_WAd` row, which mixed the two rounding rules, is dropped and the
  verification row states the dual-number limit).

### Fixed

- `room.noise_criterion` no longer fabricates out-of-family NC designations:
  a spectrum above the NC-70 curve (or entirely below NC-15) used to clamp
  the interpolation to a nonexistent "NC-71"/"NC-14" with an arbitrary
  governing band; it now returns `rating = nan` with an `out_of_range` flag
  (`"above"`/`"below"`), a `label` reading `">NC-70 (band)"`/`"<NC-15"`, and
  the governing band chosen by the maximum exceedance over the NC-70 curve.
  The fiche and the plot render the flagged designation (English and
  Spanish) and the verdict fails above the family and passes below it.
- The room-acoustics fiche (ISO 3382-1/-2) labels the mid-frequency
  descriptor honestly for one-third-octave data: only the 500 Hz and 1 kHz
  one-third-octave bands are averaged, so the box no longer claims the
  octave "500-1000 Hz" span; a band range without both mid bands names the
  band the boxed T30/EDT came from, and the "EDT_mid" vs "EDT" label now
  follows EDT's own band coverage instead of T30's.
- Room fiche verdicts (ISO 3382-1/-2 and ANSI/ASA S12.2) compare the values
  rounded exactly as displayed, so a printed `T_mid = 1.15 s` can no longer
  fail a `1.15 s` requirement on an invisible third decimal.
- Docstring citations corrected: the 5 % reverberation-time JND is
  ISO 3382-1:2009 Table A.1 (ISO 3382-2:2008 Table A.1 tabulates the
  uncertainty constants G and H), and the -20 dB onset trigger of the
  impulse-response onset detector is ISO 3382-1:2009 A.3.4, not A.2.1.
- English fiche strings and docstrings for ISO 3382-3 use point decimals
  ("STI = 0.50"/"0.20"); the Spanish strings keep the comma.
- `metrology.time_synchronous_average`: the result's `times` axis now
  reports the true `1/fs` sampling grid the averaged samples sit on,
  instead of a `T/M` spacing that drifted across the period when
  `fs*period` is not an integer (noiseless recovery read against the old
  axis was wrong by up to ~9e-2 for a 100.37-sample period; on the true
  grid the error is the fractional-delay interpolation level, ~3e-6).
- `metrology.echo_detection`: the peak is now picked on `|cepstrum|`, so
  an inverting reflection (negative reflection coefficient), whose first
  rahmonic is negative, is detected at its true delay instead of being
  silently missed; the signed cepstrum value at the peak is returned as
  the reflection coefficient, and the reported delay is refined by
  three-point parabolic interpolation so off-sample delays are estimated
  to a fraction of a sample (with the bin-splitting caveat on the
  coefficient documented). Note that `delay_samples` stays the whole
  peak-sample index, so `delay == delay_samples/fs` no longer holds
  exactly when the interpolated offset is nonzero.
- `metrology.EQSection`/`ParametricEQ`: informative `ValueError`s replace
  a raw `OverflowError` (bandwidth-derived alpha overflowing near
  Nyquist), a bare `math domain error` (shelf slope beyond the
  gain-dependent bound `(A + 1/A)/(A + 1/A - 2)`) and two silent
  failures (sections whose rounded poles land exactly on the unit
  circle, and non-finite `f0`/`gain_db`/`q`/`bw`/`slope` values passing
  validation).
- `metrology.tone_burst`: warns when `frequency` is incommensurate with
  `fs`, in which case the gate cannot close exactly at the tone's final
  zero crossing (the "integral number of full periods" of IEC 60268-1
  Clause A2.1 is then sample-exact only to the nearest sample) and the
  waveform carries a small residual step at the gate edge.

### Fixed

- `intensity_element_normalized_difference()` (ISO 15186-1): return the
  derivable per-unit value with `+10 lg N` for `N` element units measured
  together. The printed Formula (8) subtracts its `10 lg(N)` term, which
  contradicts ISO 10140-2:2010 Formula (6) and ISO 15186-2:2010 Formula (12)
  (registered in `docs/ERRATA.md`); `n > 1` now warns about the deviation
  from the print.
- ISO 16283-3 façade fiche: a road-traffic measurement is now labelled with
  its own quantity `R'tr,s` (Clause 3.13) instead of the loudspeaker `R'45`
  basis line; `FacadeInsulationResult` carries the measurement `method`.
- ISO 10848 `Dn,f` / `Ln,f` fiches: the basis line names the ISO 10848 part
  governing the tested construction via the new `part` argument (2, 3 or 4)
  instead of hardcoding ISO 10848-2:2006.
- `junction_vibration_reduction()` (EN 12354-1 Annex E): the E.7 double-leaf
  branch (K24) now uses the same per-path `mass_ratio = m'⊥,i/m'i` as every
  other branch (validity `m2/m1 > 3` reads `mass_ratio < 1/3`), evaluating
  `3.0 + 14.1 M + 5.7 M²` as ISO 12354-1:2017 E.3.5 prints it; the 2000
  edition's `−14.1 M` line is the same relation recast in its figure's
  x-axis variable (the K24 errata entry is rewritten accordingly; the
  earlier reading of the 2017 print as a sign misprint was wrong).
- `installed_source_prediction()` (EN 12354-5): a single-number
  characteristic power level with per-band path data now broadcasts across
  the path bands instead of raising or producing a one-element
  `installed_power_level` that crashed the fiche table.
- EN 12354-1/-2/-3/-5 prediction fiches: the footer disclaimer now reads
  "Predicted result: the values relate only to the modelled configuration,
  not to a tested specimen." instead of the measurement wording, and the
  2000 editions are cited as `EN 12354-x:2000` (not `EN/ISO`).
- ISO 10052 survey fiches: the basis line declares the band set the
  reported curve actually carries (octave or one-third-octave) instead of
  hardcoding "octave bands".
- ISO 16251-1 fiche: a result with bands at the 1.3 dB limit of measurement
  is qualified as a lower bound (`≥` on the boxed `ΔLw` plus a note), and a
  hand-built result without `CI,Δ` no longer prints a fabricated `(+0)`.
- ISO 15186-1 intensity fiches: the method statement states the test-object
  and measurement-surface areas `S` / `Sm` (Clause 8 g) and `report()`
  accepts optional per-band `FpI` / `δpI0` spectra (Clause 8 i); the
  Table B.1 `Kc` oracle now pins all 21 printed rows (3150/4000/5000 Hz
  added), and the 6.4.2 qualification wording is "must not exceed 10 dB".
- Spanish impact terminology aligned with the UNE editions: the
  ISO 16283-2 / ISO 10052 basis lines use "nivel de presión acústica
  estandarizado/normalizado de ruido de impactos" (UNE-EN ISO 16283-2:2016,
  3.13/3.14).
- Citation and docstring corrections: `Kij,min` is Formula (29)
  (Clause 4.4.2), the ISO 10140 test report is Clause 9, the ISO 717-1:2020
  band-set statement is Clause 5.3, the ISO 12354-1:2017 both-negative
  lining rule is documented next to `combine_linings()`, and the EN 12354-5
  coupling term `D_C` is documented as not guaranteed non-negative (mounting
  resonance counterexample). New errata entries: ISO 15186-1:2000
  Formula (8), ISO 10848-1:2006 Formula (20) (spurious π), and the extended
  ISO 717-2:2020 Annex C.2 chain (the printed `Ln,sum = 75,2527` is the
  energy sum of the wrong column over the wrong range).

### Changed

- `room.noise_criterion` now follows the full two-step rating procedure of
  ANSI/ASA S12.2-2019, 5.2.2: the speech interference level (clause 3.2,
  average of the 500/1000/2000/4000 Hz bands) selects the NC-(SIL) curve
  and, when no octave band exceeds it, the spectrum is designated NC-(SIL);
  the tangency method (5.2.3) applies otherwise. `NCResult` gains `sil`,
  `tangency_rating`, `method`, `out_of_range` and a `label` property; the
  tangency rating remains available on every in-family result.
- `room.room_criterion` warns when the clause D.4 minimum band set
  (31.5 Hz through 4000 Hz) is incomplete, flags ratings outside the
  tabulated RC-25 to RC-50 family via `RCResult.out_of_family` (the fiche
  adds an extrapolation note), and documents the combined "RH" tag as a
  diagnostic extension beyond the clause D.3.5 letters (N, R, H, RV; the
  RV vibration/rattle tag needs the Table 6 test and is not implemented).
- ISO 1999 `nipts()`/`htlan()` now warn (`NoiseInducedHearingLossWarning`) when
  the exposure conditions leave the domain the standard validates: exposure
  durations outside 1-40 years (clause 6.3.1), fractiles in the distribution
  tails the standard says "should not be estimated" (Q below 5 % or above
  95 %, clause 6.3.2), and exposure levels above the 100 dB its data cover.
  Previously a 130 dB / 60-year / Q = 1 % request returned a 357.9 dB
  threshold shift with no indication that it was an extrapolation; the
  prediction still runs, and both fiches now print the caveat.
- The HVAC elbow insertion loss picked the wrong row of Bies Table 8.11 for a
  `W/lambda` ratio landing exactly on a bin edge (0.14 / 0.28 / 0.55 / 1.11 /
  2.22). The table's rows read "a <= W/lambda < b", so an edge opens its row:
  at W/lambda = 0.14 a square unlined bend is now 1 dB, not 0 dB.
- The STI and SII fiches printed the requirement with one decimal while
  showing the measured value at full precision, so a verdict could contradict
  itself ("STI = 0.50, required >= 0.5 -> FAIL" for a 0.52 requirement) and an
  SII minimum of 0.75 printed as "0.8". Both now print the requirement at the
  quantity's own display precision.
- The ISO 1999 fiches printed the library's fractile as ISO 1999's percentage
  `Q`, inverting its meaning: the standard's `Q` (6.3.2, Formulae (4)/(5)) is
  the fraction of the population with *worse* hearing, so the
  most-susceptible tenth is Q = 10 %, not 0.9. The fiches now print ISO's `Q`
  with its own definition and cite the clause correctly.
- The ISO/PAS 1996-3 fiche justified a zero adjustment with "governing
  P <= 5" even when the adjustment was withheld by the onset-rate gate
  instead, contradicting its own boxed P. The note now states whichever gate
  governs, and the assessment period reflects the interval analysed rather
  than a hardcoded 30 min (the standard's Clause 5 default, now the default of
  the new `assessment_period_min` argument).
- The wind-turbine tonality fiche cited "subclauses 9.5.2-9.5.5" of
  IEC 61400-11 for a chain that runs through 9.5.6 to 9.5.8 (Formulae 31-34);
  the citation now spans 9.5.2 to 9.5.8.
- The noise-control fiches decided verdicts on the half-away-from-zero display
  rounding but printed the value with Python's round-half-to-even formatting,
  which could disagree at a boundary (0.25 printed as 0.2 against a verdict
  taken on 0.3). Both now use the display rounding.
- The shared 10-90 % fractile band of the hearing plots carried a hardcoded
  English legend entry in Spanish figures.

### Added

- `TransferMatrix.plot(frequency, characteristic_impedance)` (ASTM E2611-19):
  the four-pole entries read out as the two spectra a transmission-tube
  laboratory quotes, the normal-incidence transmission loss `TLn(f)`
  (Eq. (26)) with the hard-backed absorption coefficient (Eq. (28)) on a
  companion axis, in English and Spanish like every other result `.plot()`.
- Nine result figures across the rooms & materials documentation (EN and ES
  guides plus the `docs/` mirrors), each generated from a realistic example
  through the public API and its `.plot()`: the ISO 354 reverberation-room
  `alpha_s` spectrum, the ISO 10534-2 two-microphone tube result, the
  ASTM E2611 transfer-matrix transmission loss, the Miki porous-medium
  characteristic values, the Maa microperforated-panel absorption peak, the
  Paris-integral diffuse-field versus normal-incidence absorption, the Bies
  steady-state room field with its critical distance, the ISO 3382 per-band
  decay-time/clarity summary, and the rigid-box FDTD probe spectrum against
  the analytic room modes. Every snippet whose result exposes a `.plot()` now
  mentions the one-liner next to its figure.
- The rooms & materials `docs/` mirrors regain section parity with the site
  guides: the EN 12354-6 enclosed-space report fiche, the reverberation-time
  prediction report fiche and the Schroeder-diffuser prediction section
  (with its figure) are now documented in `docs/` too, and the image-source
  guide gains the Validation summary in both site languages.
- `ToneAssessment.plot()` (ECMA-418-1 tone-to-noise and prominence ratios):
  the assessed tone drawn against the frequency-dependent prominence criterion
  of its own method over the 89.1 Hz to 11.2 kHz range of interest, with the
  margin that decides the verdict marked. The criterion family is recovered
  from `criterion_db`, so the same result object plots correctly whether it
  came from `tone_to_noise_ratio()` or `prominence_ratio()`.
- `ToneAudibilityResult.plot(view="levels")` exposes the level-versus-frequency
  view of an ISO/PAS 20065 assessment (tone levels above their critical-band
  masking noise) that until now only the `.report()` fiche could draw; the
  default `view="audibility"` keeps the per-tone bars.
- Eleven documentation figures for the perception, hearing and speech guides,
  each a single-concept result drawn by its own `.plot()`: the ECMA-418-1 tone
  prominence verdict, the ISO/PAS 20065 tone levels, the ISO/PAS 1996-3 onset
  detection on a level history, the ISO 532-2 specific loudness, the
  ECMA-418-2 specific tonality, the specific fluctuation strength, the SII
  band audibility with a hearing loss, the ISO 7029 fractile band, the
  ISO 1999 NIPTS audiogram, the STOI per-band correlation and the IEC 60268-16
  per-band MTI.
- Environment and underwater documentation: four new figures with their
  reproducible code blocks (the log-linear effective sound-speed profiles,
  the downward-refraction ray fan and the GFPE level-versus-range cut of the
  atmospheric-refraction guide, and the Kurze-Anderson / exact half-plane /
  coherent-ground barrier insertion-loss comparison of the ground-and-barriers
  guide), in English, Spanish, light and dark variants. New prose: a
  "when does refraction matter" introduction (Attenborough & Van Renterghem
  2021, Ch. 11), a "Choosing a model" section in the underwater-propagation
  guide (sound-speed and absorption validity ranges, spreading-law guidance,
  the ray/mode/PE selection table after Jensen et al. 2011 Ch. 1, and a worked
  sonar budget), and the ISO 17208-1 measurement-discipline and ISO 18406
  regulatory-context paragraphs of the underwater-acoustics guide. The
  outdoor-propagation docs mirror gains the missing "Prediction reports"
  section and all six pages are re-synced across the site guides, the Spanish
  mirrors and the `docs/*.md` tree, with `.plot()` one-liners added next to
  every plottable snippet.
- ISO 1999 `combine_age_and_noise()` applies Formula (1)
  (`H' = H + N - H*N/120`) to an age component the caller supplies, which
  clause 6.2 explicitly allows (a database B of the country under
  consideration). It is the composition `htlan()` uses internally, and it
  carries the new ISO 1999 Annex C conformance oracle: the annex's worked
  example (90 dB, 30 years, 1/2/4 kHz at Q = 10 %) reproduces its printed
  13.3 dB compressed shift at 4 kHz and its 31.1 dB combined threshold.
- An independent IEC 60268-16 Annex M conformance oracle: the annex's printed
  MTF matrix, speech spectrum and ambient noise reproduce its published MTI
  row and STI = 0.76 end to end, exercising the whole A.5.3 to A.5.6 chain.
- `docs/ERRATA.md` records two further defects: ISO/PAS 1996-3:2022 Clause 5
  swaps the 3.4/3.5 cross-references of the onset rate and level difference,
  and ISO 9613-2:1996 Table 2 prints 4.1 dB/km at 15 °C / 80 % / 1 kHz where
  ISO 9613-1 gives 4.15 (the library computes the coefficient directly, so it
  is unaffected).

### Changed

- Perception, hearing and speech guides (EN, ES and the `docs/` mirrors): the
  new result figures are embedded next to the snippets that produce them with
  the usual dual-snippet block, every plottable snippet on those pages names
  its `.plot()`, the tone-prominence guide gains a "which tonality metric, and
  when" comparison of the four tonality assessments the library implements
  (ECMA-418-1, ISO/PAS 20065 via ISO 1996-2 Annex J, ECMA-418-2 and
  IEC 61400-11), the hearing-threshold guide explains how the ISO 7029
  fractiles feed the ISO 1999 age component and gains a See-also section, and
  the objective-intelligibility guide gains the "which measure, and when"
  section that until now existed only in the `docs/` mirror, extended with the
  STOI/ESTOI against STI against SII choice.
- The STOI band-score plot labels the one-third-octave band centres at
  whole-hertz resolution (150, 189, 238 Hz) instead of printing the generating
  floats, and the ISO/PAS 20065 levels plot shades the decisive critical band
  in a lightness that follows the figure background, so it reads on both the
  white report page and a dark-theme figure.
- The machine-enclosure, reactive-silencer and HVAC duct-noise fiches now read
  as the model predictions they are, following the EN/ISO 12354 prediction
  exemplar: a prediction-basis line, a prediction statement naming what the
  model does not represent, and a prediction-scoped footer in place of "the
  results relate only to the tested specimen". The committed examples drop
  their measurement framing accordingly.
- The ISO 1999 fiches state the ISO 7029:2017 source of their age component
  `H` (which diverges from the illustrative Table A.3 selection), carry the
  Scope NOTE 1 caveat that the 2/3/4 kHz combination is the user's own choice,
  and close with a population-appropriate scope statement.
- The ISO 1996-2 tonal fiche notes that Table J.1 is defined on the mean
  audibility of the J assessed spectra (ISO/PAS 20065 Clause 5.3.9), which a
  single-spectrum assessment stands in for.
- The Spanish silencer and HVAC fiches translate the device kind and the duct
  element label ("Dispositivo: cámara de expansión", "Codo (rectangular, con
  absorbente, W = 300 mm)"), keeping symbols, numbers and units as written.

- Adopt ruff 0.16 and its broadened default rule set: modernize type
- ISO 17497-2 diffusion oracle: replace the in-house COMSOL simulation arc
  with a fully published-provenance scheme. The committed 37-receiver polar
  levels in `tests/reference_data.py` are now generated by the library's own
  Fraunhofer far-field model (`materials.diffuser_design`) for a published
  geometry, the N = 7 QRD, 6 periods, 3.6 m wide, 0.2 m deep array of
  Cox & D'Antonio, *Acoustic Absorbers and Diffusers*, 3rd ed., Appendix B
  (the commercial N = 7 QRD of Hargreaves, Cox, Lam & D'Antonio, JASA 108(4),
  1710-1720, 2000, Table I), and serve as an arithmetic oracle for
  Formulas (5)/(7) (`d = 0.1099`, flat reference `0.0049`, `d_n = 0.1055`).
  A new external third-party anchor pins the model's one-third-octave
  band-averaged normalised diffusion to the published Appendix B 2D BEM
  values for that row at normal incidence in the 200-400 Hz bands (agreement
  within 0.01, asserted at +/-0.015, in the tests and four new conformance
  rows); across the full published 100-5000 Hz range the model-vs-BEM mean
  absolute deviation is about 0.09, documented as a low-band anchor. The
  surface-scattering guide (EN/ES), the theory pages and the
  `diffusion_polar` figure now use the same published-geometry prediction. modernize type
  annotations (PEP 585 built-in generics, unquoted annotations), sort imports
  and apply the new lint fixes across the tree. No runtime behavior changes.

### Added
- `vibration.wbv_exposure_basis()`: the whole-body daily-exposure basis of
  Directive 2002/44/EC (Annex, Part B, point 1), the highest of the
  frequency-weighted axis values `1,4*a_wx`, `1,4*a_wy`, `a_wz` for a seated
  or standing worker. `daily_vibration_exposure` now documents which magnitude
  each kind must be fed with for a Directive-conforming assessment: the Part A
  vector total `a_hv` for hand-arm, the Part B dominant-axis value for
  whole-body (not the ISO 2631-1 Eq. (10) vector total `a_v`).
- `metrology.envelope_spectrum`: optional `band=(low, high)` zero-phase
  band-pass pre-filter ahead of the envelope detector: the band-pass
  front end of Bendat & Piersol Figure 13.11 and the classical
  bearing-envelope chain; the band travels with the result. The
  amplitude-calibration docs now state the on-bin condition and the
  taper scalloping loss for off-bin modulation lines.
- `materials.diffuser_design`: far-field polar-response and diffusion-coefficient
  prediction of a Schroeder phase-grating diffuser from its surface design,
  complementing the measurement-only `materials.scattering_diffusion`.
  `predict_diffuser_polar_response()` evaluates the single-plane Fraunhofer
  (Fourier) far-field model of Cox and D'Antonio (Eqs. (5.8)/(9.32)): each
  rigid-bottom well of depth `d_n` contributes a pressure reflection
  coefficient `R_n = exp(-2 j k d_n)` and the scattered pressure at each
  reflection angle is the sum over the wells of the periodic surface, reduced
  to the ISO 17497-2 directional diffusion coefficient through the existing
  `directional_diffusion_coefficient`. `predicted_diffusion_spectrum()` returns
  a `DiffusionSpectrum` of the predicted diffusion `d(f)`, normalised band by
  band against the same-footprint flat reference (Formula (7)). Quadratic
  residue diffuser geometry is provided by `quadratic_residue_sequence()`
  (Eq. (10.2), `s_n = n^2 mod N`) and `qrd_well_depths()` (Eq. (10.3),
  `d_n = s_n * lambda_0 / (2 N)`); an arbitrary user depth sequence or an
  explicit complex per-well `reflection` sequence (for admittance or
  resonator-loaded surfaces) is accepted directly. The `DiffuserPolarResponse`
  result exposes the per-angle predicted levels, the directional diffusion
  coefficient and `.plot()` (a semicircular polar diagram, English and Spanish).
  This is a far-field design estimate, not a substitute for an ISO 17497-2
  measurement.
- Slow-sound slit + Helmholtz-resonator perfect absorbers
  (`materials.slow_sound_absorber`), a clean-room implementation of the
  transfer-matrix model of Jimenez, Groby, Pagneux and Romero-Garcia
  (Appl. Sci. 2017, 7, 618) with the resonator impedance and radiation end
  corrections of Jimenez et al. (Appl. Phys. Lett. 2016, 109, 121902).
  `slit_helmholtz_absorber` predicts the oblique-incidence absorption of a
  periodic slit panel loaded by an array of Helmholtz resonators, including
  the visco-thermal losses of the slit and of the square resonator necks and
  cavities (Stinson 1991), returning a `SlitResonatorAbsorberResult` with the
  surface impedance, reflection factor, absorption, retrieved effective
  parameters and the full chain matrix, plus a `.plot()` of `alpha(f)` with
  `|R|` overlaid. `critical_coupling_design` solves the inverse problem: it
  tunes the cavity length and slit height so the reflection zero sits on the
  real-frequency axis, giving perfect absorption (`alpha = 1`) at a chosen
  frequency and angle. The building blocks `slit_effective_properties`,
  `rectangular_duct_properties` and `helmholtz_resonator_impedance` and the
  `HelmholtzResonator` geometry are exported too. Pinned to the exact analytic
  anchors: perfect absorption at the design frequency, the Poiseuille
  resistivity limits `12 eta / h^2` (slit) and `28.454 eta / w^2` (square
  duct), and the loss-free effective-parameter limits.
- `StaticAirflowResult.report()`: a one-page PDF material airflow-resistance
  test report (ISO 9053-1:2018, static/direct airflow method). The fiche
  carries a standard-basis line, an optional metadata header (client,
  manufacturer, specimen, specimen thickness, test facility, date, climate), a
  two-panel body with a metrics table (the evaluation velocity, the fitted
  pressure difference, the airflow resistance `R`, the specific airflow
  resistance `R_s`, the airflow resistivity `sigma` when a thickness is
  available, and the through-origin fit coefficients `a` and `b`) beside the
  fitted `dp(u)` curve, and a boxed specific airflow resistance `R_s` with the
  airflow resistance `R` and the resistivity `sigma` alongside, all read at the
  clause 7.5 reference velocity of 0.5 mm/s. ISO 9053-1 is a material
  characterisation, so the fiche carries no pass/fail verdict. `language="es"`
  renders the Spanish fiche.
- `WindTurbineTonalityResult.report()`: a one-page PDF wind-turbine
  tonal audibility assessment fiche (IEC 61400-11:2012+A1:2018, subclauses
  9.5.2-9.5.5). The sheet carries a standard-basis line, an optional metadata
  header (source/situation, client, measurement position, instrumentation,
  date), a two-panel body with the critical-band and masking analysis in a
  metrics table (tone frequency, critical bandwidth, tone level `L_pt`,
  masking-noise level `L_pn`, tonality `dL_tn`, audibility criterion `L_a` and
  tonal audibility `dL_a`) beside the narrowband-spectrum plot with the
  critical band, masking level and tone marked, and a boxed decisive tonal
  audibility `dL_a` with the tone frequency and the audibility decision (a
  tone is audible when `dL_a` exceeds 0 dB). A maximum acceptable tonal
  audibility supplied via the metadata `requirement` adds a PASS/FAIL verdict
  (a lower audibility is better). `language="es"` renders the Spanish fiche.
- `IntensityElementNormalizedResult.report()`: a one-page PDF
  element-normalized sound-intensity insulation fiche (ISO 15186-1:2000). It
  reports the element-normalized level difference `DI,n,e` (Clause 3.9,
  Formula (8)) of a small building element measured with sound intensity: a
  standard-basis line, an optional metadata header, the per-band table (16
  one-third-octave or 5 octave bands) beside the measured-versus-shifted-
  reference curve, and the boxed rating `DI,n,e,w (C; Ctr)` (rated by the
  ISO 717-1 airborne machinery). `verbose=True` shows the ISO 717 evaluation
  per band (the reported value, the shifted reference and the unfavourable
  deviation). A target supplied via the metadata `requirement` adds a
  PASS/FAIL verdict (the element insulation passes at or above the target).
  `language="es"` renders the Spanish fiche. The renderer is shared with the
  sibling intensity sound reduction index `RI` fiche.
- `NiptsResult.report()` and `HtlanResult.report()`: one-page PDF
  noise-induced hearing-loss **prediction** fiches (ISO 1999:2013). Both sheets
  are clearly labelled statistical predictions for a noise-exposed population,
  not clinical diagnoses. The NIPTS fiche (clause 6.3) carries a
  prediction-basis line, an optional metadata header (company, worker(s)/group,
  workplace, date), a per-audiometric-frequency table of the median `N50` and
  the NIPTS at the chosen population fractile beside the shift spectrum, and a
  boxed representative shift averaged over the 2/3/4 kHz hearing-handicap set
  with the exposure conditions (`LEX,8h`, exposure years, fractile);
  `verbose=True` adds the upper/lower spread columns. The HTLAN fiche
  (clause 6.1) tables the age component `H`, the noise component `N` and the
  combined threshold `H' = H + N - H*N/120` beside the plot, boxing the
  representative combined threshold; `verbose=True` adds the `H*N/120`
  compression term. A maximum acceptable representative value supplied via the
  metadata `requirement` adds a PASS/FAIL verdict (a lower value is better);
  without it neither fiche prints a verdict. `language="es"` renders the
  Spanish fiches.
- `ReverberationModelResult.report()`: a one-page PDF reverberation-time
  **prediction** fiche. The sheet is clearly labelled a design-stage
  prediction, not a measurement: its basis line names the five classical
  statistical-acoustics models (Sabine, Eyring, Millington-Sette, Fitzroy and
  Arau-Puchades), it carries an optional metadata header (client, room,
  description, room volume, total surface area, climate, date), a per-band
  table with one reverberation-time column per model beside the model
  comparison plot, and a boxed mid-frequency reverberation time from
  Arau-Puchades (the recommended model for a non-uniform absorption
  distribution) with the per-model spread alongside. The five models bracket
  the reverberation time likely to occur. A target reverberation time supplied
  via the metadata `requirement` is printed as a reference line without a
  PASS/FAIL verdict, since a room reverberation time is a target range rather
  than a strictly higher/lower-is-better quantity. `language="es"` renders the
  Spanish fiche.
- `ReverberationResult.report()`: a one-page PDF enclosed-space characterisation
  fiche (EN 12354-6:2003). It carries a basis line naming EN 12354-6:2003, an
  optional metadata header (client, room, description, room volume, object
  fraction, climate, date), a per-band table of the equivalent sound absorption
  area `A` and the reverberation time `T` beside the reverberation-time plot,
  and a boxed mid-frequency reverberation time with the mid-frequency absorption
  area alongside. EN 12354-6 gives a diffuse-field estimate; a target
  reverberation time supplied via the metadata `requirement` is printed as a
  reference line without a PASS/FAIL verdict. `language="es"` renders the
  Spanish fiche.
- `MobilityResult.report()`: a one-page PDF mechanical-mobility measurement
  fiche (ISO 7626-1:2011 frequency-response-function definitions; measurement
  per ISO 7626-2:2015). Mechanical mobility is a continuous frequency-response
  function, not an octave-band quantity, so the sheet presents it honestly as
  the mobility magnitude spectrum `|Y(f)|` plus a compact table of the FRF's
  characteristic points (the FRF type, driving-point or transfer, the frequency
  range, the peak frequency, the peak mobility magnitude and the phase there),
  with a boxed peak mobility `|Y|` at the frequency it occurs at (for a
  driving-point FRF a resonance, where `|Y| = 1/c` measures the damping). It is
  a characterisation, so there is no pass/fail verdict. `language="es"` renders
  the Spanish fiche.
- `TransferStiffnessResult.report()`: a one-page PDF dynamic-transfer-stiffness
  characterisation fiche for a resilient element (ISO 10846-1:2008 definition;
  determined by the direct method, ISO 10846-2:2008, or the indirect
  blocking-mass method, ISO 10846-3:2002). The dynamic transfer stiffness is a
  continuous frequency-response function, so the sheet presents it as the
  transfer-stiffness level spectrum `Lk(f)` plus a compact table of the FRF's
  characteristic points (the determination method, the blocking mass for the
  indirect method, the frequency range, and the low-frequency stiffness plateau
  `|k2,1|`, its level `Lk` and the loss factor there), with a boxed
  low-frequency `Lk` (the plateau that characterises the element below its
  internal resonances). It is a characterisation, so there is no pass/fail
  verdict. `language="es"` renders the Spanish fiche.
- `.report()` for the field and survey building-insulation results: a one-page
  PDF field test report for each. `SurveyAirborneResult`, `SurveyImpactResult`
  and `SurveyFacadeResult` (ISO 10052:2021 survey/control method, octave or
  one-third-octave bands) render the standardized level difference `DnT` (or the
  apparent sound reduction index `R'`), the standardized impact level `L'nT` and
  the standardized facade level difference `D2m,nT`, each with its ISO 717
  weighted single number and the survey-method statement; `FacadeInsulationResult`
  (ISO 16283-3:2016 field facade, one-third-octave bands) renders `D2m,nT`
  (default), `D2m,n` or `R'45` with the ISO 717 weighted rating of the reported
  quantity (`D2m,nT,w`, `D2m,n,w` or `R'45,w`, each with `C; Ctr`) and the
  engineering-method statement. Each sheet carries the standard-basis line, an
  optional metadata header, the per-band table beside the measured-versus-
  shifted-ISO 717-reference curve, the boxed single number, an optional
  requirement verdict (level differences and reduction indices pass at or above
  the target, the impact level at or below it) and a footer; `verbose=True`
  annexes the ISO 717 evaluation per band, and both English and Spanish render.
- `OutdoorAttenuation.report()`: a one-page PDF outdoor sound propagation
  **prediction** fiche (ISO 9613-2:1996, general method of calculation). The
  sheet is clearly labelled a prediction, not a measurement. It carries a
  prediction-basis line naming ISO 9613-2:1996 and the conditions favourable to
  propagation, an optional metadata header (source/situation, client, receiver
  position, meteorological conditions, date, with the propagation distance
  recovered from the divergence term), a per-band table of the divergence,
  atmospheric, ground and barrier attenuation terms with the total attenuation
  `A`, the attenuation-breakdown plot, and a boxed octave-band range of the
  total attenuation. Passing a new `SourceEmission` (the source sound power
  level `Lw` and directivity, plus an optional meteorological correction) to
  `report(..., source_emission=...)` adds the source power and the downwind
  level `LfT(DW)` to the table and boxes the A-weighted downwind level
  `LAT(DW)` at the receiver instead; a declared limit level supplied via the
  metadata `requirement` then adds a PASS/FAIL verdict (a lower level is
  better), and `verbose=True` adds the A-weighted band-level column.
  `language="es"` renders the Spanish fiche.
- `BarrierInsertionLoss.report()`: a one-page PDF barrier insertion-loss
  **prediction** fiche. The sheet is clearly labelled a prediction, not a
  measurement, and its basis line names the actual diffraction model used (the
  wave-theoretic rigid-screen solution or the Kurze-Anderson closed form), a
  wave-acoustics complement to the tabulated ISO 9613-2 screening term. It
  carries an optional metadata header (source/situation, client, receiver
  position, ground model, date), a per-band table of the insertion loss `IL`,
  the insertion-loss spectrum plot and a boxed mean insertion loss over the
  octave bands. A declared minimum required insertion loss supplied via the
  metadata `requirement` adds a PASS/FAIL verdict (a higher insertion loss is
  better). `verbose=True` adds the Fresnel-number column. `language="es"`
  renders the Spanish fiche.
- `NCResult.report()` and `RCResult.report()`: one-page PDF room-noise
  assessment fiches for the two ANSI/ASA S12.2-2019 ratings. Each sheet carries
  the standard-basis line, an optional metadata header (client, room,
  description, room volume, floor area, instrumentation, climate, date), the
  measured octave-band levels beside the measured spectrum plotted against the
  NC/RC curve family (the result's own `plot`), and a boxed rating: `NC-nn`
  with its governing octave band (tangency method, Table 1) or `RC-nn(tag)`
  with the mid-frequency average `LMF` and the neutral/rumble/hiss spectral
  quality (Annex D). A target rating on the metadata `requirement` adds a
  PASS/FAIL verdict, where a lower rating passes. With `verbose=True` the table
  gains the per-band NC contour value read by the tangency method, or the
  reference RC Mark II curve and the measured deviation from it. The fiches
  render in English and Spanish (`language="es"`).
- `STIResult.report()`: a one-page PDF speech-transmission-index fiche
  (IEC 60268-16:2020) for verifying voice-alarm and public-address
  intelligibility. The sheet carries a standard-basis line stating the
  measurement method (the full STI indirect method from an impulse response, or
  the direct STIPA method on a recorded signal), an optional metadata header
  (client, system, manufacturer, test room, date), a per-octave-band table of
  the modulation transfer index `MTI` beside the per-band MTI bars (the
  result's own plot), and a boxed `STI = X` single number with the Annex F
  qualification band. A minimum STI supplied via the metadata `requirement`
  adds a PASS/FAIL verdict (a higher STI passes). `language="es"` renders the
  Spanish fiche.
- `SIIResult.report()`: a one-page PDF speech-intelligibility-index fiche
  (ANSI S3.5-1997, one-third-octave-band method) for a speech-audibility
  assessment. The sheet carries a standard-basis line, an optional metadata
  header (client, listening condition, test room, date), a
  per-one-third-octave-band table of the equivalent speech spectrum `Ei'`, the
  Table 3 band-importance function `Ii` and the band-audibility function `Ai`
  beside the audibility and importance-weighted contribution bars (the result's
  own plot), and a boxed `SII = X` single number. A minimum SII supplied via
  the metadata `requirement` adds a PASS/FAIL verdict (a higher SII passes).
  `verbose=True` adds the equivalent disturbance spectrum level `Di` column;
  `language="es"` renders the Spanish fiche.
- Noise-control performance reports via `.report()` on the three
  `noise_control` result types, each a one-page PDF laid out with a per-band
  table beside the result's own plot, a boxed single-number performance figure
  and an optional PASS/FAIL verdict:
  - `EnclosureResult.report()`: a machine-enclosure insertion-loss fiche (Bies,
    Hansen & Howard, Engineering Noise Control 5th ed., section 7.4.2). The
    per-band table lists the supplied panel transmission loss `R`, the interior
    build-up correction `C` and the net insertion loss `IL = R - C`; the boxed
    figure is the mean insertion loss over the analysis bands with the external
    and internal surface areas. A declared minimum via the metadata
    `requirement` passes when the mean insertion loss meets it (more is
    better); `verbose=True` adds the interior room constant `R_i` column.
  - `ReactiveSilencerResult.report()`: a reactive-silencer transmission-loss
    fiche (Munjal, Acoustics of Ducts and Mufflers 2nd ed., Eq. (3.27); Bies,
    Hansen & Howard, sections 8.8-8.9). The per-band table lists the
    transmission loss `TL` and, when end impedances were supplied, the
    insertion loss `IL`; the boxed figure is the mean transmission loss with
    the peak transmission loss and the device kind. A declared minimum passes
    when the mean transmission loss meets it (more is better).
  - `HvacSpectrumResult.report()`: an HVAC duct-noise-spectrum fiche (Bies,
    Hansen & Howard, Chapter 8; VDI 2081-1). A regenerated-noise spectrum boxes
    the A-weighted sound power level `L_WA` (dB(A) re 1 pW) with the overall
    unweighted total, and a declared limit passes at or below it (lower is
    better); an attenuation spectrum boxes the mean attenuation, and a declared
    minimum passes at or above it. `verbose=True` adds the A-weighting
    correction and A-weighted band-level columns for a regenerated-noise
    spectrum.

  All three accept an optional metadata header (client, equipment, test
  environment, instrumentation, climate, date), state their method basis, and
  render in English or Spanish (`language="es"`).
- `StructureBornePowerResult.report()`: a one-page PDF structure-borne sound
  power characterization fiche for the power a piece of building service
  equipment injects into a reception plate (EN 15657:2018 reception-plate
  method, Formula 14), rendered through the shared sound-power report engine.
  The sheet carries the standard-basis line naming the reception-plate method,
  an optional metadata header (client, source equipment, test environment,
  instrumentation, climate, date), a per-band table of the spatial mean plate
  velocity level `Lv` and the injected structure-borne sound power level
  `L_Ws`, the `L_Ws(f)` spectrum with a nominal band axis, and a boxed
  band-summed total `L_Ws` (dB re 1 pW) with the plate mass per area `m` and
  area `S`. A declared upper limit supplied via the metadata `requirement`
  adds a PASS/FAIL verdict (lower is better). `verbose=True` adds the plate
  loss factor `eta` column; the basis strip states Formula 14 and the
  conversion to the plate-independent source quantities (Formulae 15/17)
  required before EN 12354-5. `language="es"` renders the Spanish fiche.
- `InstalledSourceResult.report()`: a one-page PDF installed structure-borne
  sound **prediction** fiche (EN 12354-5:2009): the normalised structure-borne
  sound pressure level `L_n,s` estimated in a receiving room from building
  service equipment. The sheet is clearly labelled a prediction from the
  characteristic source power and the transmission paths, not a measurement.
  It carries a prediction-basis line naming EN 12354-5:2009, an optional
  metadata header (client, source equipment, receiving room, instrumentation,
  climate, date), a per-band table of the installed structure-borne power
  level `L_Ws,inst`, each transmission path's normalised SPL `L_n,s,ij` and the
  combined total `L_n,s`, the per-path and total `L_n,s(f)` spectra, and a
  boxed band-summed total `L_n,s` (dB) with the installed power total and the
  path count. A declared upper limit supplied via the metadata `requirement`
  adds a PASS/FAIL verdict (lower is better). `verbose=True` adds one column
  per transmission path (up to five); the basis strip states Formulae 18a/17
  and the prediction disclaimer. `language="es"` renders the Spanish fiche.
  Both fiches reuse the shared sound-power report body (per-band table,
  spectrum, boxed result and flow assembly) already used by the
  ISO 3744/3745/3741/9614/7849 fiches.
- `.report()` on the three ISO 10848 laboratory flanking-transmission results,
  each writing a one-page PDF fiche:
  - `VibrationReductionResult.report()`: a junction-characterization report of
    the vibration reduction index `Kij` (ISO 10848-1:2006). The sheet carries
    the standard-basis line, an optional metadata header, the per-band `Kij`
    table beside the `Kij(f)` curve, and a boxed single-number mean `Kij` over
    the Annex A band range (200 Hz to 1250 Hz for one-third-octave bands,
    125 Hz to 1000 Hz for octave bands) with the count of averaged and
    bracketed bands. Bands bracketed for poor modal overlap (`M < 0,25`,
    ISO 10848-4:2010 Clause 9) are printed in brackets and excluded from the
    mean. `verbose=True` adds a column stating whether each band enters the
    mean.
  - `FlankingLevelDifferenceResult.report()`: an airborne measurement report of
    the normalized flanking level difference `Dn,f` (ISO 10848-2:2006), with
    the per-band `Dn,f` table beside the measured-versus-shifted-reference curve
    and the boxed single number `Dn,f,w (C; Ctr)` rated per ISO 717-1.
  - `FlankingImpactLevelResult.report()`: an impact measurement report of the
    normalized flanking impact level `Ln,f` (ISO 10848-2:2006, tapping
    machine), with the per-band `Ln,f` table beside the reference curve and the
    boxed single number `Ln,f,w (CI)` rated per ISO 717-2.

  The two overall descriptors reuse the shared two-panel insulation report
  skeleton; `verbose=True` shows the ISO 717 evaluation per band (the value,
  the shifted reference and the unfavourable deviation). A `requirement`
  supplied via the metadata adds a PASS/FAIL verdict (higher is better for
  `Dn,f,w`, lower for `Ln,f,w`). `language="es"` renders every fiche in Spanish.
- `VibrationSoundPowerResult.report()`: a one-page PDF
  sound-power-from-vibration determination fiche for the airborne sound power a
  machine radiates through its surface vibration (ISO/TS 7849-1/-2:2009),
  rendered through the shared sound-power report engine. The sheet carries the
  standard-basis line naming the applied method (the ISO/TS 7849-1 survey
  method with a fixed radiation factor `ε = 1`, or the ISO/TS 7849-2
  engineering method with a determined radiation factor), an optional metadata
  header (client, machine/source, test environment, instrumentation, climate,
  date), a per-band table of the surface vibratory velocity level `Lv` and the
  radiated band sound-power level `LW`, the sound-power spectrum `LW(f)` with a
  nominal band axis, and a boxed A-weighted sound power level `LWA` (dB re
  1 pW) with the total `LW`, the radiating area `S` and the applied method. A
  declared A-weighted sound-power limit supplied via the metadata `requirement`
  adds a PASS/FAIL verdict (lower is better). `verbose=True` adds the radiation
  factor `ε` column; the basis strip states the sound-power relation
  `LW = Lv + 10 lg(S/S0) + 10 lg(ε) + 10 lg(411/400)` with its fixed impedance
  term and the radiation-factor model. `language="es"` renders the Spanish
  fiche. `VibrationSoundPowerResult` gains a `sound_power_level_a` property (the
  A-weighted total). The fiche reuses the shared sound-power body (per-band
  table, `LW(f)` spectrum, boxed `LWA` and flow assembly) already used by the
  ISO 3744/3745/3741/9614 fiches.
- `FacadePredictionResult.report()`: a one-page PDF **prediction** report for
  the predicted façade sound insulation (EN/ISO 12354-3 standardized level
  difference of a façade `D2m,nT`), computed by energetically combining the
  envelope elements' transmission factors and the room geometry (Formula 13).
  The sheet is clearly labelled a prediction, never a measurement: a
  standard-basis line naming EN/ISO 12354-3 and the ISO 717-1 rating, an
  optional metadata header (façade element set, exposed area, receiving-room
  volume, traffic/outdoor situation, calculator/laboratory, date), a two-panel
  body with the façade-element table on the left (each element's weighted
  partial index `Rp,w`) beside the result's own per-element / `R'` / `D2m,nT`
  plot, the boxed predicted single number `D2m,nT,w` (with `R'tr,s,w` and
  `Ctr`) and a statement reporting the model's ~2 dB standard deviation. A
  supplied requirement adds a PASS/FAIL verdict (the level difference passes at
  or above it); `verbose=True` annexes each element's share of the transmitted
  sound energy, which singles out the limiting element; `language="es"` renders
  the Spanish fiche. The fiche reuses the shared EN/ISO 12354 prediction report
  layout (`phonometry[report]` extra).
- `ReverberationSoundPowerResult.report()`: a one-page PDF reverberation-room
  sound-power determination fiche for the precision method in a qualified
  hard-walled reverberation test room (ISO 3741:2010, accuracy grade 1),
  rendered through the shared sound-power report engine. The sheet carries the
  standard-basis line naming the reverberation-room method (the direct method
  using the room equivalent absorption area, Eq. 20, or the comparison method
  using a reference sound source, Eq. 21) and the precision accuracy grade, an
  optional metadata header (client, noise source, reverberation test room,
  instrumentation, climate, date), a per-band table of the mean room
  sound-pressure level `Lp` and the band sound-power level `LW`, the
  sound-power spectrum `LW(f)` with a nominal band axis, and a boxed A-weighted
  sound power level `LWA` (dB re 1 pW) with the total `LW` and the
  determination method. A declared A-weighted sound-power limit supplied via
  the metadata `requirement` adds a PASS/FAIL verdict (lower is better).
  `verbose=True` adds the background correction `K1` and, for the direct
  method, the equivalent absorption area `A` and the Waterhouse boundary
  correction `Cw`; the basis strip states the correction model (Eq. 20 or
  Eq. 21), the applied meteorological corrections `C1`/`C2` and the speed of
  sound, and cites the Annex F A-weighting. `language="es"` renders the Spanish
  fiche. The fiche reuses the shared sound-power body (per-band table, `LW(f)`
  spectrum, boxed `LWA` and flow assembly) already used by the ISO 3744/3745
  pressure fiche and the ISO 9614-2 intensity fiche.
- `AirbornePredictionResult.report()` and `ImpactPredictionResult.report()`: a
  one-page PDF **prediction** report for the predicted building sound insulation
  between rooms (EN/ISO 12354-1 apparent sound reduction index `R'`) and of
  floors (EN/ISO 12354-2 apparent normalized impact sound pressure level
  `L'n`), computed by the simplified single-number model (direct plus flanking
  transmission). Each sheet is clearly labelled a prediction, never a
  measurement: a standard-basis line naming EN/ISO 12354-1/-2 and the ISO 717
  rating part, an optional metadata header (separating element, area, room
  geometry, bare-floor mass, calculator/laboratory, date), a two-panel body with
  the model-term table on the left (the direct path and each flanking path's
  weighted index `Rij,w` for airborne, or the Formula (21) terms `Ln,w,eq`,
  `ΔLw` and `K` for impact) beside the result's own plot, the boxed predicted
  single number (`R'w` / `L'n,w`) and a statement reporting the model's ~2 dB
  standard deviation. A supplied requirement adds a PASS/FAIL verdict (airborne
  passes at or above it, impact at or below it); `verbose=True` annexes each
  airborne path's share of the transmitted energy; `language="es"` renders the
  Spanish fiche. The fiche reuses the shared report layout toolkit
  (`phonometry[report]` extra).
- `SoundPowerIntensityResult.report()`: a one-page PDF sound-power-by-intensity
  determination fiche for the sound-intensity scanning method
  (ISO 9614-2:1996, engineering grade 2 or survey grade 3), rendered through
  the shared sound-power report engine. The sheet carries the standard-basis
  line naming the scanning method and its measurement grade, an optional
  metadata header (client, noise source, test environment, instrumentation,
  climate, date), a per-band table of the intensity-derived band sound-power
  level `LW` (net-negative, non-determinable bands shown as an em dash), the
  sound-power spectrum `LW(f)` with a nominal band axis, and a boxed A-weighted
  sound power level `LWA` (dB re 1 pW) with the total `LW`, the measurement
  surface area `S` and the determination grade. A declared A-weighted
  sound-power limit supplied via the metadata `requirement` adds a PASS/FAIL
  verdict (lower is better). `verbose=True` adds the field indicators `FpI`
  (surface pressure-intensity) and `F+/-` (negative partial power) and the
  per-band achieved grade; the basis strip states the partial-power model and
  the Annex B qualification criteria. `language="es"` renders the Spanish
  fiche. The shared sound-power body (per-band table, `LW(f)` spectrum, boxed
  `LWA` and flow assembly) is now factored into a common renderer used by both
  the ISO 3744/3745 pressure fiche and this ISO 9614-2 intensity fiche.
- `DynamicStiffnessResult.report()`: a one-page PDF dynamic-stiffness
  test-report fiche rendered through the shared accredited-report engine
  (EN 29052-1:1992, identical to ISO 9052-1:1989, the load-plate resonance
  method for the dynamic stiffness of resilient materials under floating
  floors). The sheet carries the standard-basis line, an optional metadata
  header (client, specimen, the total mass per unit area `m't` used during the
  test, the loaded specimen thickness `d`, test facility, climate), a metrics
  table (the resonant frequency `fr`, the apparent dynamic stiffness `s't` of
  Formula 4, the enclosed-gas term `s'a` of Formula 7 when it applies, the
  installed dynamic stiffness `s'` of Clause 8.2 and the supported-floor natural
  frequency `f0` of Formula 2) beside the `f0(s')` design curve, and a boxed
  apparent dynamic stiffness `s't` with the installed `s'` and the resonance
  `fr` alongside. Clause 9 rounds every dynamic stiffness to the nearest MN/m³;
  it is a characterisation, so there is no pass/fail verdict. `language="es"`
  renders the Spanish fiche. `ReportMetadata` gains a `thickness` field (the
  loaded specimen thickness, EN 29052-1:1992 Clause 9 b).
- `ImpulseProminenceResult.report()`: a one-page PDF impulsive-sound prominence
  assessment fiche rendered through the shared accredited-report engine
  (NT ACOU 112:2002, carried into ISO/PAS 1996-3:2022). The sheet carries the
  standard-basis line, an optional metadata header (source/situation, client,
  measurement position, instrumentation, date, with the 30-minute assessment
  period always shown), a per-impulse table of the onset rate, level difference,
  predicted prominence `P` and the onset-rate qualification beside the `KI(P)`
  adjustment-curve plot with the candidate impulses marked, and the boxed
  governing prominence `P` together with the derived `LAeq` adjustment `KI`
  (Formula 2), with a prominence-category note (prominent / not). A maximum
  acceptable governing prominence supplied via the metadata `requirement` adds a
  PASS/FAIL verdict (a less prominent impulse passes); `language="es"` renders
  the Spanish fiche.
- `IntensityReductionResult.report()`: a one-page PDF intensity
  sound-insulation test-report fiche rendered through the shared
  accredited-report engine (ISO 15186-1:2000, laboratory measurement of sound
  insulation using sound intensity). The sheet carries the standard-basis line,
  an optional metadata header (client, specimen, sample area `S`, room volumes,
  test room, climate), the one-third-octave table of the intensity sound
  reduction index `RI` beside the measured-versus-shifted-reference curve, and
  the boxed single-number rating `RI,w (C; Ctr)` (evaluated per ISO 717-1:2020),
  followed by the statement that the transmitted sound power was measured
  directly over the measurement surface. A minimum rating supplied via the
  metadata `requirement` adds a PASS/FAIL verdict (a higher rating passes).
  `verbose=True` annexes the `Kc`-modified index `RI,M` beside `RI` when an
  Annex B adaptation term is present; `language="es"` renders the Spanish fiche.
- `FloorCoveringImprovementResult.report()`: a one-page PDF floor-covering
  impact-improvement test-report fiche rendered through the shared
  accredited-report engine (BS EN ISO 16251-1:2014, the small-mock-up
  laboratory method for the reduction of transmitted impact sound by soft floor
  coverings). The sheet carries the standard-basis line, an optional metadata
  header (client, floor-covering description, mounting, mass per unit area, the
  measured frequency range, climate), the one-third-octave table of the
  reduction of impact sound pressure level `ΔL` (bands at the 1.3 dB limit of
  measurement prefixed `>`) beside the `ΔL(f)` improvement curve, and the boxed
  single-number weighted improvement `ΔLw (CI,Δ)` (the ISO 16251-1 Clause 8 e)
  statement of results, rated per ISO 717-2:2020; a characterisation headline
  replaces it when the spectrum lacks the 16 rating bands 100 Hz to 3150 Hz). A
  minimum weighted improvement supplied via the metadata `requirement` adds a
  PASS/FAIL verdict (a higher weighted improvement passes). `verbose=True` adds
  the reference-floor-with-covering column `Ln,r = Ln,r,0 - ΔL` (the ISO 717-2
  derivation basis of `ΔLw`); `language="es"` renders the Spanish fiche.
- `ScatteringResult.report()`, `DiffusionSpectrum.report()` and
  `DiffusionResult.report()`: one-page PDF surface-scattering and diffusion
  test-report fiches rendered through the shared accredited-report engine
  (ISO 17497-1:2004+A1:2014 and ISO 17497-2:2012). The scattering fiche carries
  the standard-basis line, an optional metadata header (client, specimen,
  sample area `S`, room volume `V`, test room, climate), a per-one-third-octave
  table of the random-incidence absorption `alpha_s` and the scattering
  coefficient `s` beside the `s(f)` curve on a categorical band axis, and a
  boxed characterisation headline; `verbose=True` adds the specular absorption
  `alpha_spec` column. The diffusion-spectrum fiche tabulates the diffusion
  coefficient `d` per band beside the `d(f)` band-axis curve (the per-band
  random-incidence coefficient being the average of the directional coefficients
  over the source positions, Clause 8.4); `verbose=True` adds the normalised
  `d_n` column. The polar-response fiche tabulates the corrected reflected level
  `L` per receiver angle beside the semicircular polar plot, boxing the
  directional diffusion coefficient. ISO 17497 is a characterisation, so there
  is no pass/fail verdict. `language="es"` renders the Spanish fiche. A new
  `DiffusionSpectrum` result (and its `diffusion_spectrum` constructor) carries
  the diffusion coefficient across the measured bands, with `.plot()` and
  `.report()`.
- `ToneAudibilityResult.report()`: a one-page PDF tonal audibility assessment
  fiche rendered through the shared accredited-report engine, following the
  ISO 1996-2:2017 Annex J engineering method (ISO/PAS 20065:2016). The sheet
  carries the standard-basis line, an optional metadata header (source/situation,
  client, measurement position, instrumentation and date, with the analysis line
  spacing `Δf` read from the result), a full-width table of the key quantities for
  every detected tone (tone frequency `fT`, entry type, tone level `Lpt`,
  critical-band masking-noise level `Lpn`, critical bandwidth `Δfc` and the
  audibility `ΔLta`) above a level-versus-frequency analysis plot with the tones
  and their critical-band masking noise marked, and a boxed decisive audibility
  `ΔLta` with the derived tonal adjustment `K` (ISO 1996-2:2017 Table J.1). A
  maximum-audibility limit supplied via the metadata `requirement` adds a
  PASS/FAIL verdict (a quieter tone passes), and a prominence note states whether
  a prominent tone is present. `verbose=True` adds the per-tone extended
  uncertainty column; `language="es"` renders the Spanish fiche.
- `ImpedanceTubeResult.report()`: a one-page PDF impedance-tube test-report
  fiche rendered through the shared accredited-report engine (BS EN ISO
  10534-2:2001, two-microphone transfer-function method). The sheet carries the
  standard-basis line, an optional metadata header (client, specimen, tube
  diameter `d`, microphone spacing `s`, the measured frequency range, mounting,
  climate), a per-frequency table of the normal-incidence absorption
  coefficient `alpha` with the real and imaginary parts of the normalised
  surface impedance `z = Z/(rho c0)` beside the `alpha(f)` curve on a continuous
  logarithmic frequency axis, and a boxed characterisation headline (ISO 10534-2
  is a characterisation, so there is no pass/fail verdict and no single-number
  rating). `verbose=True` adds the reflection-factor magnitude `|r|` column, and
  `language="es"` renders the Spanish fiche. `ReportMetadata` gains the
  `tube_diameter` and `mic_spacing` geometry fields (in metres, printed in
  millimetres). The `ImpedanceTubeResult.plot()` absorption spectrum now uses a
  continuous logarithmic frequency axis with band-centre labels.
- `SoundPowerResult.report()` and `PrecisionSoundPowerResult.report()`: a
  one-page PDF sound-power determination fiche rendered through the shared
  accredited-report engine. The sheet carries the standard-basis line naming
  the applied method and accuracy grade (ISO 3744:2010 engineering grade 2 /
  ISO 3746:2010 survey grade 3 / ISO 3745:2012 precision grade 1), an optional
  metadata header, a per-band table (nominal octave/one-third-octave frequency,
  the surface sound-pressure level `Lp` and the band sound-power level `LW`,
  grouped by octave for a one-third-octave set), the sound-power spectrum
  `LW(f)` with a nominal band axis, and a boxed A-weighted sound power level
  `LWA` (dB re 1 pW) with the total `LW`, the expanded uncertainty `U` and the
  measurement surface area `S`. A declared limit supplied via the metadata
  `requirement` adds a PASS/FAIL verdict (lower is better). `verbose=True` adds
  the energy-averaged level `Lp'`, and for the ISO 3744/3746 surface result it
  also adds the background (`K1`) and environmental (`K2`) correction columns;
  the ISO 3745 precision result carries no `K1`/`K2`, so its basis strip states
  the meteorological corrections (`C1`/`C2`/`C3`) instead. `language="es"`
  renders the Spanish fiche.
- `LabAirborneInsulationResult.report()` and `LabImpactInsulationResult.report()`:
  the one-page laboratory sound-insulation test report of ISO 10140-2:2010
  (airborne sound reduction index `R`) and ISO 10140-3:2010 (normalized impact
  sound pressure level `Ln`), rendered to PDF and laid out like the accredited
  laboratory reports rated per ISO 717. The sheet carries the standard-basis
  line, an optional metadata header (client, specimen, mounting, sample area,
  room volumes, climatic conditions), the one-third-octave (or octave) table
  beside the measured-versus-shifted-reference curve, the boxed laboratory
  rating `Rw (C; Ctr)` (ISO 717-1) or `Ln,w (CI)` (ISO 717-2) evaluated by the
  existing weighted-rating engine, the statement that the evaluation rests on a
  laboratory precision method, and a footer with the fixed disclaimer.
  `verbose=True` annexes the per-band equivalent absorption area `A = 0.16 V/T`
  (ISO 10140-4:2010) beside the reported quantity. A verdict row appears only
  when a target is supplied through `metadata.requirement` (airborne passes at
  or above it, impact at or below it). `language="es"` renders the Spanish
  fiche with a comma decimal separator.
- `standard_speech_spectra()` and the `StandardSpeechSpectrum` result: a thin,
  plottable wrapper around `standard_speech_spectrum()` (ANSI S3.5-1997 Table 3)
  that carries the 18 one-third-octave band centre frequencies and the standard
  speech spectrum level of one or more vocal efforts (`normal`, `raised`,
  `loud`, `shout`). Its `.plot()` draws the standard speech spectrum level (dB
  SPL) over the categorical one-third-octave band axis, one labelled line per
  vocal effort, so the whole spectrum lifting with vocal effort reads at a
  glance. The band levels are unchanged; `standard_speech_spectrum()` still
  returns the bare per-band array. `language="es"` renders the Spanish labels.
- `seabed_reflection()` and the `SeabedReflection` result: a thin, plottable
  wrapper around `reflection_coefficient()` (fluid-fluid Rayleigh seabed) that
  carries the grazing-angle grid, the complex reflection coefficient, its
  magnitude `|R|`, the bottom loss in dB, the critical angle and the interface
  parameters (`rho1`, `c1`, `rho2`, `c2`). Its `.plot()` draws the
  reflection-coefficient magnitude `|R|` on a linear grazing-angle axis, marking
  the critical angle; `language="es"` renders the Spanish labels. The underlying
  `reflection_coefficient()` maths is unchanged.
- `k_weighting_response()` and `KWeightingResponse`: the K-weighting pre-filter
  of ITU-R BS.1770-5 (Annex 1) evaluated as a magnitude frequency response. The
  constructor evaluates the same Table 1-2 biquads that `k_weighting` applies
  (from `k_weighting_coefficients`, so nothing is re-derived) and returns a
  frozen result carrying the combined magnitude in dB, each of the two stages
  (the +4 dB spherical-head shelf and the RLB high-pass) and the frequency
  grid. Its `.plot()` draws the response on a logarithmic frequency axis, the
  combined curve with the two stages as light companions; `language="es"`
  renders the Spanish labels.
- `piston_directivity_pattern()` and the `PistonDirectivity` result: the
  far-field directivity of a rigid baffled circular piston
  (`D(theta) = 2 J1(ka sin theta)/(ka sin theta)`, Beranek & Mellow Eq. (4.42))
  is now a plottable result carrying the polar-angle grid, the linear
  directivity and its dB form and the `ka` value(s). Its `.plot()` draws the
  classic polar beam pattern in dB over the front hemisphere; passing several
  `ka` shows them as one family, so the main lobe narrowing and the emergence
  of the side lobes read at a glance. `language="es"` renders the Spanish
  labels. The underlying `piston_directivity()` maths is unchanged.
- `atmospheric_attenuation()` and the `AtmosphericAttenuation` result: a thin,
  plottable wrapper around `air_attenuation()` (ISO 9613-1:1993) that carries the
  frequency grid, the pure-tone attenuation coefficient `alpha` and the
  atmospheric conditions (temperature, relative humidity, pressure). Its
  `.plot()` draws the classic `alpha`-versus-frequency curve in dB/km on a
  logarithmic frequency axis, and an optional `distance` exposes the total
  attenuation `A = alpha * d` over the path (`total_attenuation`, the ISO 9613-2
  `Aatm`). The maths is unchanged; `air_attenuation()` still returns the bare
  coefficient array. `language="es"` renders the Spanish labels.
- `TrendTestResult.plot()`: a one-line canonical figure for the nonparametric
  trend test (Bendat & Piersol, *Random Data* Sec. 4.5.2), mirroring the
  companion `StationarityTestResult.plot()`. It draws the tested sequence
  against its sample index and states the outcome in the legend: the
  reverse-arrangement count `A` (or the run count `r`), the Table A.6
  acceptance region and whether the no-trend hypothesis is accepted; for
  `method="runs"` it also marks the sequence median that classifies each
  value. `language="es"` renders the Spanish labels.
- `RigidMassCalibrationResult.plot()`: the ISO 7626-2 (7.5.2) operational
  rigid-mass calibration check as a single-concept, two-panel figure. The upper
  panel draws the measured driving-point FRF magnitude against the known
  rigid-mass line (`|A| = 1/m` for accelerance, `|Y| = 1/(2πf·m)` for mobility)
  with its ±5 % tolerance band; the lower panel draws the relative deviation
  against the same band, where a few-percent tolerance is actually readable.
  Frequencies outside the band are drawn in the out-of-tolerance colour and the
  title carries the overall verdict. Passing an existing axes draws only the
  deviation diagnostic on it; `language="es"` renders Spanish labels.
- `MultipleShockResult.report()`: a one-page PDF whole-body multiple-shock
  health-risk assessment fiche (ISO 2631-5:2018), laid out like a health-risk
  assessment sheet. The sheet carries the standard-basis line (Clause 5 spinal
  response and the Annex C risk model), an optional metadata header (client,
  subject, workplace/vehicle, instrumentation, calibration), the
  exposure-scenario grid (subject sex, the age `b` at which the exposure
  started, the number of exposure years `n`, the number of exposure days per
  year `N` and the number of counted response shocks), the dose-and-stress
  analysis table (the acceleration dose `Dz` of Formula 3, the daily dose `Dzd`
  of Formula 4, the daily compressive stress `Sd` of Formula C.1, the
  cumulative stress variable `R` of Formula C.3 and the probability of lumbar
  injury `P` of Formula C.5), the result's own injury-probability chart, the
  boxed `R` and `P` with the Annex C risk classification, and a classification
  table against the Table C.2 stress variables for 10 / 50 / 90 % risk of
  injury (low / moderate / high / very high probability of an adverse health
  effect) with a risk-band zone row. Because ISO 2631-5:2018 defines no
  exposure limit, the fiche carries the informative risk-band classification
  rather than a PASS/FAIL verdict. `language="es"` renders the Spanish fiche
  with a comma decimal separator.
- `equal_loudness_contours()` and the `EqualLoudnessContours` result type for
  the ISO 226:2023 normal equal-loudness-level contours. The function bundles a
  family of contours (20 phon to 90 phon in 10 phon steps by default) with the
  threshold of hearing over a shared frequency grid, reusing the existing
  `equal_loudness_contour()` and `hearing_threshold()` for all maths. The
  result exposes `.plot()`, which draws the iconic ISO 226 chart (sound
  pressure level versus a logarithmic frequency axis, one line per loudness
  level plus the threshold) in English or Spanish. The bare-array functions are
  unchanged.
- `LoudspeakerCharacteristics.plot(quantity=...)`: single-concept IEC 60268-5
  rated-characteristic figures selected by `quantity`: `"response"` (the on-axis
  SPL response with its tolerance band and effective-range markers, the
  default), `"impedance"` (the modulus `|Z|` with the rated and 80 %-of-rated
  lines), `"thd"` (total harmonic distortion against frequency) and
  `"directivity"` (the polar response on the 25 dB reference circle). Each call
  returns a single Axes and shares its panel drawing with the `.report()` fiche,
  so the plot and the report never diverge. An unknown `quantity` raises
  `ValueError`; `language="es"` labels the figure in Spanish.
- `MicrophoneCharacteristics.plot(quantity=...)`: single-concept IEC 60268-4
  rated-characteristic figures selected by `quantity`: `"response"` (the
  free-field response with its tolerance band, reference-frequency and
  effective-range markers, the default), `"directivity"` (the polar directional
  pattern on the 25 dB reference circle), `"noise"` (the inherent-noise band
  spectrum) and `"distortion"` (total harmonic distortion against sound pressure
  level). Each call returns a single Axes and shares its panel drawing with the
  `.report()` fiche. An unknown `quantity` raises `ValueError`; `language="es"`
  labels the figure in Spanish.
- `OpenPlanResult.report()`: a one-page PDF open-plan office acoustics fiche
  (ISO 3382-3:2012), laid out like a speech-privacy measurement report. The
  sheet carries the standard-basis line, an optional metadata header (client,
  office/zone, description, floor area, source and measurement positions,
  climate), a metrics table of the four single-number quantities of Clause 4
  (the spatial decay rate of A-weighted speech `D2,S`, the nominal 4 m speech
  level `Lp,A,S,4m`, the distraction distance `rD` and the privacy distance
  `rP`), the result's own spatial-decay plot (the Clause 6.2 regression on the
  logarithmic distance axis with the 4 m read-off and the `rD` / `rP`
  crossings), the boxed `D2,S` with the remaining quantities alongside, and a
  footer with the fixed disclaimer. A verdict row appears only when a target
  spatial decay rate is supplied through `metadata.requirement` (read as the
  minimum acceptable `D2,S`, per the informative quality ranges of Annex A; the
  room passes at or above it). `language="es"` renders the Spanish fiche with a
  comma decimal separator.
- `DailyVibrationExposure.report()`: a one-page PDF daily vibration exposure
  assessment fiche for hand-arm (ISO 5349-1/-2:2001) and whole-body
  (ISO 2631-1:1997) exposure, laid out like the hand-arm and whole-body
  exposure calculators of occupational-hygiene practice. The sheet carries the
  standard-basis line naming the applied ISO method and the assessment
  directive, an optional metadata header (company, operator/worker, workplace,
  instrumentation, calibration), the per-operation exposure analysis (each
  operation's vibration total value, its daily exposure time `T_i` and the
  partial exposure `A_i(8)` of ISO 5349-1/-2 Eq. (2), closed by the daily total
  and the combined `A(8)` of Eq. (3)) with the contribution chart, the boxed
  `A(8)` with its exposure zone, and an assessment table against the exposure
  action value (EAV) and exposure limit value (ELV) of Directive 2002/44/EC
  (Article 3): hand-arm 2.5 / 5 m/s², whole-body 0.5 / 1.15 m/s², each marked
  exceeded / not exceeded on the value rounded exactly as displayed, with a
  PASS/FAIL verdict against the limit value and a footer note that the ISO
  standards define no safe exposure limit. `verbose=True` adds each operation's
  share of the daily vibration energy, and `language="es"` renders the Spanish
  fiche (comma decimals). The committed example reproduces the ISO 5349-2:2001
  Annex E.3 forestry worker's day (A(8) = 3.6 m/s², action zone). Rendering
  needs the optional `phonometry[report]` extra (reportlab), plus matplotlib
  for the contribution chart.
- `time_synchronous_average`: extraction of a periodic waveform of known
  period from asynchronous noise by time domain averaging (P. D. McFadden,
  "A revised model for the extraction of periodic waveforms by time domain
  averaging", Mechanical Systems and Signal Processing 1(1), 1987, 83-95).
  Ensemble-averaging N successive periods (Eq. 5) reinforces every component
  synchronous with the period and suppresses the rest, with the residual
  asynchronous-noise standard deviation falling as 1/sqrt(N). The frozen
  `SynchronousAverageResult` carries the averaged one-period waveform, the
  residual and its RMS, the noise reduction in dB (10*log10(N)) with the
  sqrt(N) amplitude gain, the comb-filter response over the first harmonics,
  and a `.plot()` (EN/ES). When the sample rate does not divide the period
  the blocks are aligned to a common integer grid by the band-limited
  fractional delay of `fractional_delay`; an integer number of samples per
  period is recovered to machine precision. `comb_filter_response` evaluates
  the closed-form comb magnitude (Eq. 8/9), a Dirichlet kernel with unit
  teeth at the harmonics k/T and nodes at j/(N*T), so an interfering order is
  best rejected by choosing N to place a node on it (McFadden's 32.05-order
  example: N = 20 beats the power-of-two N = 32).
- `miso_coherence`: multiple and partial coherence of a multiple-input,
  single-output system (Bendat & Piersol, Random Data 4e, Chapter 7). From the
  Welch cross-spectral matrix of several partially correlated inputs and
  one output it reports the ordinary coherence of each input (Eq. 7.109), the
  multiple coherence explained by all inputs jointly (Eq. 7.35), and the
  partial coherences (Eq. 7.87) obtained by the Gaussian-elimination
  conditioning of Section 7.3, so a source that only correlates with the true
  cause is no longer credited for it. The frozen `MISOCoherenceResult` also
  carries the partial coherent output spectra that decompose the output power
  source by source (Eq. 7.86, with `sum(Gvi) + noise = Gyy`), the Section 9.3
  random errors, a `.dominant_input()` helper for the strongest source per
  band, and a `.plot()` (EN/ES). The conditioning is pinned to the exact
  rational values of Problem 7.2 and to the multiple-coherence SNR relation.
- `ExposureResult.report(path)` renders the ISO 9612:2009 Clause 15
  occupational noise-exposure measurement report as a one-page PDF fiche laid
  out like a prevention-service measurement sheet: the standard-basis line
  naming the applied strategy (task-based, job-based or full-day, Clauses
  9-11), a header grid with the new `ReportMetadata.instrumentation` and
  `ReportMetadata.calibration` free-text fields, the work-analysis table (per
  task the mean duration, sample count, task level of Formula 7 and
  contribution of Formula 8, or the Annex C sampling budget for the job-based
  and full-day strategies, with `verbose=True` adding the per-task uncertainty
  columns), the boxed LEX,8h with its expanded uncertainty U at the coverage
  factor k = 1.65, and the assessment against Directive 2003/10/EC (the 80/85
  dB(A) action values and the 87 dB(A) limit value, each marked on the value
  rounded exactly as displayed). English and Spanish. `ReportMetadata` gains
  the optional `instrumentation` and `calibration` fields.
- `metrology.equalizer`: parametric-equalizer biquads implementing the
  closed-form recipes of the RBJ Audio EQ Cookbook (republished as a W3C
  Working Group Note). `EQSection` specifies one biquad with the cookbook's
  exact parameterization (`peaking`, `lowshelf`, `highshelf`, `lowpass`,
  `highpass`, `bandpass`, `bandpass_skirt`, `notch`, `allpass`; `f0`,
  `gain_db`, and exactly one of `q`, `bw` in octaves or shelf `slope`), and
  `ParametricEQ` designs the sections and runs them as a normalized SOS cascade
  in the `WeightingFilter` house style (reusable `.sos`, 1D/2D multichannel
  `filter()`, optional stateful block processing). `ParametricEQ.response()`
  returns a frozen `EQResponseResult` with the per-section and cascade
  magnitude and phase and an i18n `.plot()`, and `parametric_eq(x, fs, sections)`
  is the one-shot helper. Verified against the cookbook's own closed forms (a
  hand-worked coefficient set pinned to 1e-15 and the exact type anchors at
  f0, DC and Nyquist).
- Three system-measurement front ends for the transfer-function toolbox, each
  returning a rich result with a `.plot()` and reusing the existing
  acquisition and deconvolution machinery. `golay_pair(order)` builds a
  complementary binary code pair of length `2**order` whose periodic
  autocorrelations sum to an exact `2L`-delta (Golay 1961; Xiang in Havelock,
  Handbook of Signal Processing in Acoustics, Part I Ch. 6), and
  `golay_impulse_response()` recovers the `ImpulseResponseResult`
  (`method="golay"`) exactly for a noiseless linear time-invariant system.
  `shaped_sweep_signal(...)` synthesizes a swept sine whose group delay grows
  in proportion to a target spectral power (`"pink"`, `"white"` or a
  `(frequencies_hz, magnitude_db)` pair) while keeping a swept sine's crest
  factor (Mueller & Massarani, JAES 49(6), 2001). `regularized_inverse_filter()`
  computes the frequency-dependent Tikhonov inverse of Kirkeby & Nelson
  (JAES 47(7/8), 1999), `H_inv = conj(H) / (|H|^2 + eps(f))`, small in-band and
  large outside, with the out-of-band gain capped at `1 / (2*sqrt(eps))` and a
  modeling delay that makes the mixed-phase inverse causal; `.apply()`
  equalizes a recording with the delay removed.
- `multitaper_psd`: Thomson multitaper spectral density (Thomson 1982;
  Percival & Walden 1993, Chapter 7) as the whole-record alternative to the
  Welch estimator for records too short to segment. K orthogonal Slepian
  (dpss) tapers - computed by `scipy.signal.windows.dpss`, their
  concentrations verified against Percival & Walden's quadruple-precision
  Table 382 - yield K nearly uncorrelated eigenspectra whose adaptively
  weighted average (P&W Eqs. 368a/370a, iterated to convergence) carries
  about 2K chi-square degrees of freedom from a single record. The frozen
  `MultitaperSpectralDensityResult` reports the per-frequency equivalent
  degrees of freedom (Eq. 370b), the chi-square confidence interval, the
  normalized random error, the combination weights and the taper
  concentrations, with `.plot()` (EN/ES) drawing the density and its
  confidence band; calibration (density/spectrum scaling, no detrending)
  matches the Welch estimators exactly.
- Random-data qualification module `phonometry.metrology.random_data`
  (Bendat & Piersol, Random Data 4e, Secs. 4.5.2, 10.3 and 5.5).
  `trend_test()` runs the nonparametric reverse arrangement test with the
  Table A.6 acceptance regions (reproduced exactly at alpha = 0.05 for
  N = 10 to 100, pinned in the conformance suite together with the book's
  Example 4.4) and an exact Mahonian p-value up to N = 100, or the classical
  runs test about the median with the exact Wald-Wolfowitz conditional
  distribution at any N. `stationarity_test()` applies either test to
  per-segment mean squares (or rms/mean/variance) of a single record, the
  Sec. 10.3.1.1 procedure, with a `.plot()` of the segment sequence and the
  verdict. `level_crossing_rate()` counts level crossings (both slopes) and
  compares them with the Rice expectations N0 = 2 sqrt(m2/m0) and
  Na = N0 exp(-a^2/2 sigma^2) from the record's own Welch autospectrum
  moments (Examples 5.12-5.14 verified as conformance rows), and
  `peak_statistics()` measures the rate of local maxima against
  M = sqrt(m4/m2), derives the irregularity factor r = N0/2M and exposes
  the Rice peak-height distribution (`peak_exceedance()`/`peak_density()`)
  that interpolates Rayleigh (r = 1) and Gaussian (r -> 0); both with
  EN/ES `.plot()` renderers. New "Data qualification" guide (EN/ES) under
  Calibration and uncertainty, linked from the GUM and levels guides, with
  three SVG figures; the API section "Uncertainty" is now "Uncertainty and
  data quality".
- B, D and AU frequency weightings in `WeightingFilter` / `weighting_filter`
  (`curve="B"|"D"|"AU"`), joining A/C/G/Z with the same 1 kHz normalization,
  `high_accuracy` oversampling, multichannel and stateful block processing.
  B follows ANSI S1.4-1983 Appendix C (the historical curve dropped from the
  IEC sound-level-meter standards); AU follows IEC 61012:1990 (the A
  weighting cascaded with the Table 2 U low-pass for measuring audible sound
  in the presence of ultrasound, designed toward an internal 288 kHz rate for
  the steep roll-off); D implements the withdrawn IEC 537:1976 aircraft-noise
  weighting from its published rational transfer function, cross-checked
  against SQAT (identical zeros/poles) and librosa (independent closed form,
  agreement within 0.002 dB) and pinned against the IEC 537 table republished
  in NASA CR-3406 (Table SLD-I).
- `verify_weighting_class` now also verifies `B` against ANSI S1.4-1983
  (Table IV design goals, Table V Type 1/2 tolerance masks) and `AU` against
  IEC 61012:1990 Table 1 (nominal A + nominal U with the separate-unit
  tolerances and the subclause 2.2 explicit AU values at 25/31.5/40 kHz),
  including the between-nominals sweep against the analytic design goals.
  The conformance report pins B against the strictest Type 0 mask, AU over
  the full 10 Hz-40 kHz Table 1 range at 96 kHz, and D against the published
  tabulated curve.
- `building.AirborneInsulationResult.report()` and
  `building.ImpactInsulationResult.report()` render the ISO 16283 field
  sound-insulation test report to a one-page PDF: the airborne fiche states
  the standardized level difference DnT (or, with `quantity="r_prime"`, the
  apparent sound reduction index R') per ISO 16283-1:2014 Clause 14 in the
  layout of the recommended Annex B results form, and the impact fiche the
  standardized L'nT (or normalized L'n) per ISO 16283-2:2020 Clause 14 /
  Annex C, each with the quantity tabulated to one decimal place beside the
  curve against the shifted reference (Clause 12), the boxed ISO 717-1 /
  ISO 717-2 field rating evaluated over the 16 core one-third-octave bands,
  the mandatory statement that the evaluation is based on field measurement
  results obtained by an engineering method, an optional requirement verdict
  and the shared metadata header/footer, localised in English and Spanish.
  `verbose=True` swaps the table for the per-band measurement chain (the
  energy-average room levels and the reverberation time beside the reported
  quantity); to support it, `airborne_insulation()` and `impact_insulation()`
  now retain their energy-averaged inputs on the results (`l1`, `l2`/`li`,
  `t2`, `t0`, all defaulting to `None` for backward-compatible construction).
- `metrology.spectrogram` and `metrology.SpectrogramResult`: a calibrated
  STFT power spectrogram (Bendat & Piersol, Random Data 4e, Section
  12.6.4.2) built on the exact segmentation and scaling of
  `power_spectral_density`, so a signal in pascals reads Pa²/Hz or Pa² per
  cell (a tone shows its mean square A²/2, i.e. its dB SPL, in every
  'spectrum' column), the column mean over time reproduces the Welch
  estimate bin by bin, and with a squared-COLA taper (Hann at 75 % overlap)
  the time-integrated 'density' power equals the record energy exactly. The
  result reports the time resolution T_B, the effective noise bandwidth Be,
  the hop, and the per-cell random error of the unaveraged estimate, and
  renders through `.plot()` (single-raster dB image, English and Spanish).
- `metrology.zoom_fft` and `metrology.ZoomFFTResult`: the zoom transform of
  Bendat & Piersol Section 11.5.4 (Eqs. 11.122-11.130) computed as its exact
  single-pass digital equivalent, the chirp-Z evaluation of the tapered
  record's DFT on the zoom grid, verified at machine precision against the
  book's demodulate-decimate-DFT chain. Amplitudes are calibrated per taper
  coherent gain (a sine of peak amplitude A on an analysis frequency reads
  amplitude A and power A²/2 exactly), and the result distinguishes the
  freely chosen `bin_spacing` from the record-and-taper-set
  `resolution_bandwidth`, with a `.plot()` renderer over the zoom band.
  Three conformance rows pin the tone calibration, the Parseval/COLA energy
  identity and the zoom demodulation chain; a new "Time-frequency analysis"
  guide (English and Spanish) documents both estimators.
- `metrology.tone_burst` and `metrology.ToneBurstResult` generate the gated
  sine burst of IEC 60268-1:1985 (Appendix A, Clause A2): the tone starts at a
  zero crossing and lasts an integral number of full periods, as a single
  burst or as the repetitive train of Clause A2.2 with a stated repetition
  rate. The result carries the rectangular gating envelope and the exact
  sample bookkeeping (burst samples, onset, repetition period, duty cycle),
  a `.plot()` of the waveform with its envelope (EN/ES), and the closed-form
  gate energy `A^2 N/2` anchors the tests and a conformance row.
- `metrology.resample_signal` and `metrology.ResampledSignalResult` perform
  rational polyphase resampling behind an explicit anti-alias specification:
  the lowpass FIR is designed inside the function by the Kaiser window
  method from the stopband attenuation in dB (default 120) and the
  transition-band fraction of the smaller Nyquist frequency (default 0.05),
  and the designed taps travel with the result so the spec is verifiable
  against the filter itself. The tests measure the returned filter and
  assert the passband deviation and stopband leakage against the design's
  own ripple bound `10^(-A/20)`.
- `metrology.fractional_delay` delays a record by an arbitrary fractional
  number of samples via a frequency-domain phase ramp, with a `linear`
  boundary (zero-padded, bit-identical to the alignment kernel of
  `align_impulse_responses`, now shared) or a `circular` one (exact to
  machine precision on bin-centered tones: each component's phase changes
  by exactly `-2*pi*f*D/fs`).
- `metrology.window_metrics` and `metrology.WindowMetricsResult` compute the
  Harris (1978) figures of merit of any scipy window sampled DFT-even as the
  Welch estimators apply it: equivalent noise bandwidth (exactly 1, 3/2,
  1987/1458 and 1523/882 for rectangular/Hann/Hamming/Blackman), coherent
  gain, scalloping loss, worst-case processing loss, highest sidelobe level
  and the -3 dB main-lobe width, with a `.plot()` of the window and its
  spectrum (EN/ES) and an `enbw_hz()` bridge to the PSD estimator's
  resolution bandwidth.
- New "Test signals and sample-rate tools" guide (EN/ES) under Signals and
  spectra, a "Choosing the window" section in the spectral-analysis guide
  (EN/ES) with the window trade-off figure, and two documentation figures
  (`tone_burst_train`, `window_functions_tradeoff`).
- `metrology.cepstrum` brings cepstral analysis to the signal toolbox
  (Havelock, *Handbook of Signal Processing in Acoustics*, Chs. 27/87/75, and
  Bendat & Piersol Sec. 13.1.4): `cepstrum` computes the power, real or
  complex cepstrum over the quefrency axis (the complex kind unwraps the
  phase, removes and stores its linear component, and `CepstrumResult.invert`
  runs the homomorphic round trip back to the record); `lifter` splits a log
  spectrum into its smooth envelope and its fine structure with exactly
  complementary lowpass/highpass quefrency windows; and `echo_detection`
  reads a reflection's delay and coefficient off the power-cepstrum peak,
  whose height for an in-record echo is analytically the reflection
  coefficient itself (the n = 1 term of the ln(1 + a·e^(-j·theta)) series;
  the rahmonic amplitudes (-1)^(n+1)·a^n/n and the liftered-ripple extrema
  20·lg(1 ± a) dB are pinned as closed-form oracles in the tests and the
  conformance report). All three return frozen results with localised
  `.plot()` renderers. `minimum_phase` now folds its real cepstrum through
  the module's shared core; the refactor is verified bit-exact against the
  previous implementation on fixed responses.
- `metrology.envelope_spectrum` transforms the detected envelope itself,
  following the envelope-detector -> DC-remover chain of Bendat & Piersol
  Sec. 13.3 (Fig. 13.11) with either the Hilbert magnitude envelope or the
  book's square-law detector, scaled (window coherent-gain corrected) so a
  sinusoidal amplitude modulation reads out as a line at its exact
  amplitude: an AM tone (A0, m) puts A0·m at fm for the magnitude detector
  and 2·A0²·m at fm plus A0²·m²/2 at 2·fm for the squared one, the
  closed forms the tests and the conformance report pin. The frozen
  `EnvelopeSpectrumResult` keeps the removed mean level and offers a
  localised `.plot()` with the envelope and its spectrum.
- New "Cepstrum, echoes and the envelope spectrum" guide (English and
  Spanish) in the Signals and spectra section, with the echo-detection and
  envelope-spectrum figures.
- `electroacoustics.loudspeaker_characteristics` and
  `electroacoustics.LoudspeakerCharacteristics` gather the rated loudspeaker
  characteristics of IEC 60268-5:2003+A1:2007 around a measured on-axis
  response: the characteristic sensitivity level referred to 1 W into the rated
  impedance at 1 m (clauses 20.3/20.4) and the effective frequency range against
  the -10 dB band in the region of maximum sensitivity (clause 21.2) are
  computed from the response, alongside the rated impedance, rated frequency
  range, rated powers, resonance frequency, the impedance modulus curve, the
  total-harmonic-distortion curve and the directional/polar response. A
  `.report()` method renders the IEC 60268-5 rated-characteristics fiche: the
  rated-characteristics table beside the on-axis response with its tolerance
  band and effective-range markers, plus the impedance, THD and polar panels,
  the frequency and polar graphs drawn to the IEC 60263:1982 scale conventions
  (one frequency decade equal to 25 dB, and the 25 dB polar reference circle),
  localised in English and Spanish.
- `electroacoustics.microphone_characteristics` and
  `electroacoustics.MicrophoneCharacteristics` gather the rated microphone
  characteristics of IEC 60268-4:2014 around a measured free-field frequency
  response: the sensitivity level `20 lg(M / 1 V/Pa)` of the rated free-field
  sensitivity (clauses 11.1/11.3), the effective frequency range against the
  response tolerance limits (clause 12.2), the directivity index from a
  rotationally symmetric directional pattern through the clause 11.2.2 a)
  diffuse-field integral (clause 13.2.2) and the equivalent sound pressure
  level due to inherent noise from the weighted noise voltage over the rated
  sensitivity (clause 17.2) are computed from the standard's definitions,
  alongside the rated and minimum permitted load impedances (clauses
  10.2/10.3), the overload sound pressure level at a stated THD limit
  (clauses 14.2/15.2), the derived signal-to-noise ratio re 1 Pa and
  diffuse-field sensitivity level, and the rated power supply (clause 9.1). A
  `.report()` method renders the IEC 60268-4 rated-characteristics fiche: the
  rated-characteristics table beside the free-field response with its
  tolerance band, reference-frequency and effective-range markers, plus the
  directional-pattern, inherent-noise-spectrum and distortion-against-level
  panels, the frequency and polar graphs drawn to the IEC 60263:1982 scale
  conventions, localised in English and Spanish.
- `emission.NoiseEmissionDeclaration` and `emission.OperatingModeDeclaration`
  model the ISO 4871:1996 declaration of noise emission values of machinery and
  equipment: the dual-number form (a measured A-weighted sound power level
  `L_WA` and its uncertainty `K_WA`, optionally an emission sound pressure level
  `L_pA` at a work station) and the derived single-number value
  `L_WAd = L_WA + K_WA` (clause 3.15), with the single-machine verification
  verdict of clause 6.2 (`L_1 <= L_WAd`). `SoundPowerResult.declare()` builds a
  declaration straight from a measured sound power. A `.report()` method renders
  the ISO 4871 declaration fiche (the Annex B dual/single-number table across
  the operating-mode columns, the basic-standard and noise-test-code footnote
  and the verification table), localised in English and Spanish.
- `vibration.junction_transmission` implements the wave-approach bending-wave
  transmission coefficients for rigid plate junctions (Cremer et al. 1973;
  Craik 1981/1996; Hopkins 2007, Section 5.2.1.3). `junction_wave_parameters`
  returns the dimensionless wave parameters `chi` and `psi` of a plate pair
  (Eqs 5.10/5.11); `corner_transmission_coefficient` (Eq. 5.12) and
  `straight_transmission_coefficient` (Eq. 5.13) give the frequency-independent
  angle-resolved coefficients `tau12(theta)` (around a corner) and
  `tau13(theta)` (across a straight section) for X, T-junction (1)/(2) and L
  junctions, `inline_transmission_coefficient` gives the normal-incidence
  in-line coefficient (Eq. 5.14), and `angular_average_transmission_coefficient`
  integrates the diffuse-field average (Eq. 5.6). `coupling_loss_factor`
  (Eq. 2.154) and `wave_vibration_reduction_index` (Eq. 5.116) derive the SEA
  coupling loss factor and the wave-approach junction `Kij`. The
  `junction_transmission` builder returns a frozen `JunctionTransmissionResult`
  (corner and straight curves, their angular averages and a `corner_reduction_index`)
  with a `.plot()` of `tau` versus incidence angle.
- `environmental.impulsive_sound` implements the objective impulsive-sound
  prominence method of ISO/PAS 1996-3:2022. `impulsive_sound_adjustment` reads a
  calibrated pressure signal, computes the A-weighted, F time-weighted level
  history `LpAF`, detects onsets (gradient above 10 dB/s, merging events under
  50 ms apart), measures each onset's level difference and least-squares onset
  rate, and returns the governing prominence `P`, the adjustment `KI` and the
  clause 7 source category (not impulsive / regular impulsive / highly
  impulsive) plus the adjusted `LAeq`, in an `ImpulsiveSoundResult` with a
  `.plot()`. `sound_pressure_level_history` and `detect_onsets` expose the
  level-history and onset-analysis stages, the latter accepting an
  `"upper_half"` onset-rate variant for pass-bys.
- EASA ANP fleet database bridge in `phonometry.aircraft.anp_fleet`:
  `load_anp_database` reads the Aircraft Noise and Performance (ANP) CSV tables
  and exposes, for a real aircraft type and operation, its Noise-Power-Distance
  curves (`AnpNpdCurves`, `LAmax`/`SEL` versus distance per power setting) and
  its default fixed-point trajectory (`AnpProfile`, a ready Doc 29 flight path
  with the takeoff/landing ground-roll masks). `AnpDatabase`/`AnpAircraft` feed
  both straight into the existing `event_level`/`noise_contour` chain, so noise
  levels and contours can be computed from actual aircraft instead of only
  synthetic NPD input. Called without a path the loader uses the full EASA ANP
  database (archive version 2.3, 155 aircraft types) bundled with the package;
  pointed at a directory it reads any other ANP CSV export. Result objects
  expose `.plot()`.
- Every `.report()` fiche accepts a `language` argument (`'en'` default, `'es'`):
  Spanish strings and a comma decimal separator.
- The `.plot()` renderers of the building, noise-control and emission result
  objects accept a `language` keyword (`"en"` by default, or `"es"`). Spanish
  renders the axis labels, titles and legends with building-acoustics
  terminology and a comma decimal separator, while English stays exactly as
  before. A shared `phonometry._i18n` helper module backs the locale-aware
  number formatting and tick localisation.
- The `.plot()` methods of the aircraft, underwater and environmental result
  objects accept a `language` keyword (`"en"`, the default, or `"es"`). Spanish
  renders localised axis labels, titles and legends with comma decimal
  separators; English output is unchanged.
- The `.plot()` methods of the psychoacoustics, hearing and vibration results
  accept a `language` keyword (`"en"`, the default, or `"es"`). Spanish renders
  the axis labels, titles and legends in Spanish and switches the decimal
  separator to a comma; English output is unchanged.
- The `.plot()` methods of the metrology, electroacoustics, simulation and
  broadcast results accept a `language` keyword (`"en"`, the default, or
  `"es"`). Spanish renders localised axis labels, titles and legends and uses a
  comma decimal separator; English is unchanged. An unsupported language raises
  a clear `ValueError`.
- The room and materials `.plot()` renderers accept a `language` keyword
  (`"en"` default, `"es"` for Spanish). Passing `language="es"` renders the
  axis labels, titles and legends in Spanish and switches linear-axis tick
  decimals to a comma; the English output is unchanged. An unsupported code
  raises a clear `ValueError`.
- The frequency/band axes, the shifted-reference rating figure, the
  band-level bar chart, the façade x-axis, the ISO 717-2 500 Hz annotation
  and the time axis shared by every domain's `.plot()` renderers now
  localise their own axis labels and legend entries for `language="es"`
  ("Frequency [Hz]" to "Frecuencia [Hz]", "Measured" to "Medido", "Band" to
  "Banda", and so on), instead of leaving them in English whenever a domain
  renderer relied on the shared helper for that label. English output is
  unchanged.
- IEC 61260-1 filter class compliance can now be exported as a one-page PDF
  fiche. A new `filter_class_compliance(bank, *, num_points=..., edition=...)`
  runs the same verification as `verify_filter_class` and returns a frozen
  `FilterComplianceResult` that packages the verdict with the bank's
  second-order sections, mid-band frequencies, per-band decimation factors and
  sampling rate, so it can redraw the measured relative attenuation without
  keeping a reference to the (possibly stateful) bank. The result exposes the
  standard pair: `.plot()` draws the worst-margin band's measured relative
  attenuation over the class acceptance corridor (the pass region shaded green
  and any out-of-tolerance segment marked red), and `.report(path)` renders the
  accredited fiche laid out like an electroacoustic type-test report: a
  standard-basis line naming the IEC 61260 edition, a metadata header block, a
  per-band classification table (mid-band frequency, achieved class and binding
  margin) beside the mask-overlay plot, and the boxed `Class n - COMPLIES`
  result with its binding margin (or a non-compliance statement). `ReportMetadata`
  gains an optional `required_class` field (0, 1 or 2); when supplied, the fiche
  adds a PASS/FAIL verdict row that passes when the achieved overall class is at
  least as strict as the required one. `verify_filter_class` keeps its existing
  dictionary return unchanged. Selecting `edition="1995"` verifies against the
  IEC 61260:1995 / ANSI S1.11-2004 mask, which keeps the stricter class 0 that
  the 2014 edition dropped, so a high-order bank can be certified to class 0.
  Two rendered example fiches (2014-edition class 1 and 1995-edition class 0)
  are kept under `.github/reports/`, regenerated with `make reports`
  (`scripts/generate_reports.py`), and linked from the filter-banks guide.
- ISO 717 sound-insulation ratings can now be exported as a one-page PDF fiche
  through a `report(path)` method, laid out like an accredited-laboratory test
  report: a standard-basis line, a metadata header block, the one-third-octave
  table beside the measured-versus-shifted-reference plot, a boxed single-number
  result and a footer with a fixed disclaimer. `WeightedRatingResult.report()`
  renders the airborne ISO 717-1 fiche (the `Rw (C; Ctr)` result), and
  `ImpactRatingResult.report()` renders the impact ISO 717-2 counterpart with
  the `Ln,w (CI)` result and the opposite deviation sign.
  `SoundReductionResult.report()` is a convenience that rates the predicted
  `R(f)` and writes its fiche in one call. The report metadata is supplied as a
  new `ReportMetadata` frozen dataclass (specimen, client, room and climatic
  conditions, laboratory identity and an optional requirement); every field is
  optional and only the supplied ones are rendered, so the same object drives a
  full accredited fiche or, with `metadata=None`, a lightweight prediction
  fiche. When a requirement is given, the fiche adds a PASS/FAIL verdict row
  (airborne passes at or above the target, impact at or below it). Passing
  `verbose=True` swaps the two-column `f | value` table for the ISO 717 Annex C
  columns (frequency, measured value, shifted reference, unfavourable
  deviation). Rendering uses reportlab, added as the optional
  `phonometry[report]` extra so it stays out of the runtime dependencies; a
  missing reportlab raises a clear `ImportError` with the install command,
  mirroring the matplotlib guard behind `.plot()`. The rating results gain a
  `quantity` field ("airborne" or "impact") that selects the report labels and
  standard reference. Rendered example fiches (airborne and impact) are kept
  under `.github/reports/`, regenerated with `make reports`
  (`scripts/generate_reports.py`), and linked from the documentation.
- ISO 11654 weighted sound absorption ratings can now be exported as a one-page
  PDF fiche through `AbsorptionRatingResult.report(path)`, laid out like an
  accredited ISO 354 absorption certificate: a standard-basis line, a metadata
  header, the octave-band practical-coefficient table beside the
  practical-versus-shifted-reference plot, the boxed `alpha_w` result with its
  shape indicator and absorption class, an optional minimum-`alpha_w` verdict
  and the fixed disclaimer. A new `weighted_absorption_from_third_octave`
  convenience rates the one-third-octave `alpha_s` spectrum and retains it on
  the result, so the fiche can also show the full one-third-octave `alpha_s`
  table (`Frequency | alpha_s | alpha_p`) that accredited certificates carry.
  It reuses the shared `ReportMetadata` and reportlab back end of the ISO 717
  fiche.
- ISO 532-1 Zwicker loudness results can now be exported as a one-page PDF fiche
  through `ZwickerLoudness.report(path)`: a standard-basis line, a metadata
  header, a compact metrics table (total loudness `N`, loudness level `LN`, and
  the `N5`/`N10` percentiles for a time-varying result) beside the
  specific-loudness pattern plot, the boxed `N (LN)` result, an optional
  maximum-loudness verdict and the fixed disclaimer.
- Programme-loudness measurements can now be exported as a one-page EBU R128
  compliance fiche through `ProgramLoudnessResult.report(path)`: a standard-basis
  line (EBU R128 / ITU-R BS.1770-5), a metadata header, a compliance table
  (integrated loudness, loudness range, maximum true peak, and the maximum
  momentary/short-term levels, each with its target/limit and a PASS/FAIL or
  informational result), the loudness-versus-time plot, the boxed integrated
  result, a combined verdict (integrated within the target tolerance and true
  peak at or below -1 dBTP) and a measurement-basis strip. The verdict is driven
  only by the integrated loudness and the true peak; loudness range and the
  momentary/short-term maxima are shown as informational characterising
  measures. `ReportMetadata.requirement` now accepts any finite value, since a
  programme-loudness target in LUFS is negative.
- Aircraft-noise EPNL results can now be exported as a one-page ICAO Annex 16
  certification fiche through `EPNLResult.report(path)`: a standard-basis line
  (ICAO Annex 16 Vol. I Appendix 2), a TCDSN-style metadata header (aircraft,
  manufacturer / type-certificate holder, applicant, measurement point), a
  metrics table of the informational intermediate quantities (the peak `PNLTM`,
  the duration correction `D`, the 10 dB-down record window and, when non-zero,
  the bandsharing adjustment) above the result's own landscape
  `PNLT`-versus-time plot, the boxed `EPNL = X EPNdB` result, a
  Level | Limit | Margin verdict row when a certification limit is supplied
  (the EPNL passes at or below it), a static reference-conditions strip and a
  footer noting the result is computational and not an official State noise
  certificate. It reuses the shared `ReportMetadata` and reportlab back end of
  the other fiches, and does not reproduce any type-certificate data sheet. A
  rendered example fiche is kept under `.github/reports/`, regenerated with
  `make reports`, and linked from the documentation.
- `enclosure_insertion_loss` now accepts a panel prediction result directly for
  its `panel_transmission_loss` argument, in addition to a per-band array or a
  callable. A `SoundReductionResult` or `ApertureTransmissionResult` (from the
  panel and aperture models) is matched structurally, so its per-band `R` and
  band centres feed the enclosure calculation without any dependency of
  `noise_control` on `building`. The predicted panel `R` and a measured `R`
  are therefore interchangeable at the enclosure input.
- Atmospheric refraction: ray tracing and the parabolic equation
  (`phonometry.environmental.atmospheric_refraction`, also re-exported at the
  top level). The module is the refracting-atmosphere counterpart of the ocean
  solvers in `phonometry.underwater.numerical_propagation` and is clean-room
  from Salomons, *Computational Atmospheric Acoustics* (2001) and Attenborough
  & Van Renterghem, *Predicting Outdoor Sound* 2e (2021, Ch. 11). Vertical
  gradients of the effective sound speed `c_eff(z) = c(z) + wind` are built with
  `linear_sound_speed_profile` and `log_linear_sound_speed_profile` (Salomons
  Eq. (4.5)). `atmospheric_ray_paths` integrates Snell's law for sound rays
  (Eq. (4.3)) with a fourth-order Runge-Kutta scheme, reflecting at the ground,
  and returns the curved ray paths, turning points, travel times and ground
  reflections; for a linear gradient every ray is an exact circular arc of
  radius `ray_curvature_radius` and an upward-refracting profile has the
  closed-form `shadow_zone_distance`. `atmospheric_parabolic_equation` solves
  the Green's Function Parabolic Equation (GFPE, Salomons Appendix H) with the
  split-step Fourier algorithm, a Gaussian starter (Eq. (G.64)), a
  finite-impedance ground condition (Eq. (H.28)) and an absorbing top layer, and
  returns the relative sound level (dB re free field) over the range-height
  plane. In a homogeneous atmosphere the GFPE reproduces the exact
  spherical-wave ground effect (`ground_effect`) to about 0.1 dB; it is
  reciprocal and, over an upward-refracting profile, resolves the acoustic
  shadow. Ground impedance is taken directly, from a `PorousMediumResult`, or
  from an effective flow resistivity via the porous models of
  `phonometry.materials`. The results expose `.plot()` (the profile, the ray
  paths and the relative-level field).
- Theoretical panel sound insulation, predicting the airborne sound reduction
  index `R(f)` from physical properties (`phonometry.building.panel_transmission`
  and `phonometry.building.aperture_transmission`, re-exported at the top level).
  `single_panel_transmission_loss` implements the mass law and coincidence dip by
  Sharp's method (Bies, Hansen & Howard 2017, *Engineering Noise Control* 5e,
  Section 7.2.4): the field-incidence mass law `TL = 10 lg(1 + (pi f m''/rho0 c0)^2)
  - 5.5` (rising 6 dB per octave and 6 dB per doubling of mass), the closed-form
  coincidence frequency `fc = (c0^2/2pi) sqrt(m''/B')`, and the loss-factor-
  controlled dip. `double_wall_transmission_loss` adds the mass-spring-mass
  double wall (Section 7.2.6): the resonance `f0 = 60 sqrt((m1+m2)/(m1 m2 d))`,
  the total-mass law below it and the cavity-boosted sum above, with an optional
  porous `cavity_medium` (a `materials.PorousMediumResult`) that lowers `f0`.
  `slit_transmission_coefficient`, `circular_aperture_transmission_coefficient`
  and `composite_transmission_loss` predict transmission through slits (Gomperts)
  and holes (Wilson & Soroka) and combine them with the wall in the area-weighted
  energy sum (Hopkins 2007, *Sound insulation*, Section 4.3.10, Eq. 4.92), so a
  bare opening of relative area `Sa/S` caps the result at `10 lg(S/Sa)`. Every
  prediction returns a `SoundReductionResult` / `ApertureTransmissionResult` with
  `.rating()` (ISO 717-1) and `.plot()`, and is clean-room from the cited books.
- Plate radiation efficiency and theoretical point mobilities
  (`phonometry.vibration.radiation_efficiency` and
  `phonometry.vibration.point_mobility`, also re-exported at the top level).
  `radiation_efficiency` predicts the frequency-averaged radiation efficiency
  `sigma(f)` of a bending plate by Leppington/Maidanik "method no. 1" (Hopkins
  2007, Section 2.9.4, Eqs 2.227-2.230), tending to `(1 - fc/f)^-0.5` above the
  coincidence frequency `coincidence_frequency`, so it supplies the ISO 7849
  radiation factor of `sound_power_from_vibration` without a power measurement.
  `infinite_plate_impedance` / `infinite_beam_mobility` (and the rod, moment and
  bundled-`MobilityResult` variants) give the closed-form point impedances and
  mobilities of infinite structures and the injected power
  `W = 0.5 |F|^2 Re{Y}` (Cremer, Heckl & Petersson 2005, *Structure-Borne Sound*
  3e, Table 5.1), the theoretical companions of the measured ISO 7626 mobilities.
- Industrial noise control: silencers, HVAC and machine enclosures, a new
  `phonometry.noise_control` domain (Bies, Hansen & Howard, *Engineering Noise
  Control* 5th ed.; Munjal, *Acoustics of Ducts and Mufflers*). `expansion_chamber`,
  `helmholtz_resonator`, `quarter_wave_resonator` and `extended_tube_chamber`
  build **reactive silencers** by the one-dimensional four-pole
  (transmission-matrix) method, returning a `ReactiveSilencerResult` with the
  transmission loss, the insertion loss for configurable source/radiation
  impedances, the compound transfer matrix and `.plot()`; the expansion-chamber
  transmission loss matches the closed form `10 lg[1 + (1/4)(m - 1/m)^2 sin^2 kL]`
  (Bies Eq. (8.111)) exactly, and the four-pole machinery is available under
  `phonometry.noise_control` (`duct_matrix`, `shunt_matrix`, `cascade`,
  `transmission_loss`, `insertion_loss`, `helmholtz_impedance`,
  `quarter_wave_impedance`). The
  `noise_control.hvac` module adds the duct end reflection (`end_reflection_loss`,
  ASHRAE Table 8.14), bend insertion loss (`elbow_insertion_loss`, Table 8.11),
  the plenum transmission loss by Wells' method (`plenum_attenuation`) and the
  flow-generated (self) noise of straight ducts and mitred bends
  (`flow_noise_straight_duct`, `flow_noise_bend`, VDI 2081). `enclosure_insertion_loss`
  gives the machine-enclosure insertion loss `IL = R - C` (Bies Eqs. (7.103),
  (7.111)) from a **caller-supplied** panel transmission loss `R` (array or
  callable; never predicted here) and the interior room constant reused from
  `phonometry.room.room_constant`. The four-pole expansion chamber is
  cross-checked against the independent 2D FDTD solver.
- Radiation of a rigid circular piston in an infinite baffle
  (`phonometry.electroacoustics.piston`, re-exported at the top level). `radiating_piston`
  computes the radiation impedance `rho c S (R1 + j X1)` from the piston
  resistance `R1 = 1 - 2 J1(2ka)/2ka` and reactance `X1 = 2 H1(2ka)/2ka`
  (Beranek & Mellow, *Acoustics* 2nd ed., Eqs. (13.117), (13.118)), the
  low-frequency radiation mass `8 rho a^3 / 3` (Eq. (4.151)), the far-field
  directivity `2 J1(ka sin theta)/(ka sin theta)` and the directivity index,
  returning a `RadiatingPistonResult` with `.plot()`; the building blocks
  `piston_resistance`, `piston_reactance` and `piston_directivity` are exposed
  directly.
- Objective speech intelligibility STOI and ESTOI
  (`phonometry.hearing.objective_intelligibility.stoi`, also `phonometry.stoi`).
  `stoi(clean, degraded, fs)` computes the short-time objective intelligibility
  (Taal, Hendriks, Heusdens & Jensen 2011, *An Algorithm for Intelligibility
  Prediction of Time-Frequency Weighted Noisy Speech*, IEEE TASLP 19(7); short
  version Taal et al. 2010, ICASSP): both signals are resampled to 10 kHz, split
  into 256-sample Hann frames at 50 % overlap, cleared of the clean frames more
  than 40 dB below the loudest, grouped into 15 one-third-octave bands from
  150 Hz, and compared over 384 ms segments by a per-band envelope correlation
  after a per-segment normalisation and a `-15` dB signal-to-distortion
  clipping. With `extended=True` it computes ESTOI (Jensen & Taal 2016, IEEE/ACM
  TASLP 24(11)), which mean- and variance-normalises the short-time spectrogram
  over both its rows and columns so the intermediate index is a spectral
  correlation that tracks modulated maskers. The measures return a `STOIResult`
  with the index `value`, the per-segment and (for STOI) per-band intermediate
  scores, and a `.plot()`. The implementation is clean-room from the papers and
  matches `pystoi` (a test-only cross-check, never a runtime dependency) to well
  under `1e-3`.
- AES17-2015 noise measurements for audio equipment
  (`phonometry.electroacoustics.dynamic_range` and `idle_channel_noise`, also
  re-exported at the top level). `dynamic_range` implements clause 6.4.1 (a
  997 Hz, -60 dBFS test tone, the standard notch, and the CCIR-RMS weighting of
  5.2.7, expressed as the ratio of the full-scale sine to the weighted residual)
  and `idle_channel_noise` implements clause 6.4.2 (the CCIR-RMS-weighted output
  with the device idle, in dBFS). Both reuse the standard notch and the ITU-R
  BS.468-4 weighting of the existing THD+N chain; the CCIR-RMS filter is that
  curve with the standard `-5.63` dB offset (unity at 2 kHz).
- Image-source room impulse response and the steady-state room field
  (`phonometry.room.image_source` and `phonometry.room.steady_field`).
  `image_source_rir` synthesises the room impulse response of a rectangular
  room by mirroring the source in its walls (Kuttruff *Room Acoustics* 4.1,
  Equations (4.4)-(4.6); Vorländer *Auralization* 11.4; Allen & Berkley 1979):
  the direct sound plus one delayed, attenuated impulse per image, with the
  `1/(4 pi r)` spreading, the wall pressure reflection factors `R = sqrt(1 -
  alpha)` (Vorländer Equation (11.39)) raised to the per-wall reflection counts,
  and an optional per-band air attenuation `exp(-m r / 2)`. It returns broadband
  or per-octave-band RIRs plus an exact sub-sample reflection table (times,
  distances, orders, amplitudes, image positions) and a `.plot()` reflectogram;
  `audible_image_count` and `reflection_density` give the shoebox image count
  (Equation (9.23)) and the temporal density `4 pi c^3 t^2 / V` (Equation
  (4.6)). `steady_state_field` and its parts `room_constant`,
  `critical_distance`, `schroeder_frequency` and `steady_state_spl` predict the
  steady-state level `Lp = Lw + 10 lg(Q/(4 pi r^2) + 4/R)` with the room
  constant `R = S alpha/(1 - alpha)`, the critical distance and the Schroeder
  frequency `2000 sqrt(T/V)` (Bies *Engineering Noise Control* 6.4, Equations
  (6.43)-(6.44); Kuttruff 5.6 and Equations (3.44), (5.44)). Anchored by the
  exact reflection geometry, the audible-image count, the Eyring reverberation
  time recovered from the synthetic decay (near-cubic limit) and an independent
  2D FDTD cross-check of the rigid-wall echo and the uniform-damping T60, plus
  the closed-form steady-field relations, with a new EN/ES guide and GitHub
  theory page.
- Spherical-wave ground effect and advanced barrier diffraction
  (`phonometry.environmental.ground_barriers`). `ground_effect` predicts the
  excess attenuation over a finite-impedance ground from the Weyl-Van der Pol
  spherical-wave reflection coefficient `Q = Rp + (1 - Rp) F(w)` (Attenborough
  & Van Renterghem 2021 Eq. 2.40; Salomons 2001 Eqs. D.57-D.60), with the
  boundary-loss factor through the scaled complementary error function
  (`scipy.special.wofz`) and the ground impedance taken either directly or from
  the Delany-Bazley / Miki porous models of `phonometry.materials`.
  `barrier_insertion_loss` adds wave-theoretic screening beyond the ISO 9613-2
  `Dz` term: the Kurze-Anderson closed form in the Fresnel number (Bies 2017
  Eq. 5.138), the exact rigid half-plane (the flat-wedge limit of the MacDonald
  / Hadden & Pierce solution, Attenborough Eqs. 9.19-9.20), thick barriers by
  double-edge diffraction (Bies Eq. 5.157) and the coherent four-path barrier
  on the ground combining the source/receiver images with the spherical-wave
  `Q`. Both results expose `.plot()` (excess attenuation and insertion loss vs
  frequency). Anchored by the analytic limits (hard ground `Q -> 1` and the
  `+6 dB` enhancement, grazing `Rp -> -1`, Kurze-Anderson `5 dB` at `N = 0`,
  the exact half-plane `6 dB` at the shadow boundary) as tests and conformance
  checks, with a new EN/ES guide and GitHub theory page.
- Docs site: unified per-page references. Guides can declare a typed
  bibliography in the page frontmatter (standard, book, article, web and
  report entries with DOI and publisher-catalogue links) and the site renders
  one localized, alphabetized APA-7 "References" section at the end of the
  article, wired into the "On this page" panel. After the loudness, aircraft
  noise and psychoacoustic annoyance pilots, every remaining guide and the
  five theory chapters (EN + ES) migrated their manual References and
  Standards sections into the typed bibliography, with a verified
  publisher-catalogue URL or DOI for every entry.
- Docs site: accessible animation embed (`Video.astro`). Wraps the existing
  four-variant WebM convention (EN/ES, light/dark, lazy poster) and adds a
  required accessible name and textual description, a visible localized
  download link, an in-element textual fallback and keyboard-operable
  controls. Every guide animation now embeds through it, each with a real
  textual description of what the clip shows.
- Docs site: theme-aware figure embed (`ThemeImage.astro`). Takes the light
  variant URL and one alt text, derives the `_dark` twin and emits the same
  light-only/dark-only pair the theme switch and the responsive width tiers
  key on, with native lazy-loading (the page hero opts into eager). All
  guide, getting-started and why-phonometry figure pairs (EN + ES) embed
  through it, and the pages became MDX along the way.
- Docs: media placement pass from the documentation audit. Thirty-eight
  figure, animation and code-block moves reunite each medium with the prose,
  formula or snippet that explains it (including the whole inverted
  underwater-propagation layout and a leftover duplicated code block in the
  levels guide), applied in lockstep to the GitHub docs and both site
  languages, with new introductory sentences where a clip had none.
- Correlation, time-delay estimation and Hilbert envelope (Bendat & Piersol,
  Random Data 4e; Knapp & Carter 1976): `correlation` (auto/cross via
  zero-padded FFT with the biased, unbiased and coefficient normalizations,
  the coefficient always carried, and the per-lag random error of
  Eqs. 8.109/8.112 as `.random_error()` / `correlation_random_error`),
  `time_delay` (the direct correlator of Section 5.1.4, the Eq. 5.101b
  cross-spectrum phase slope and the generalized cross-correlation with the
  Knapp & Carter Table I weightings Roth/SCOT/PHAT/ML over the shared Welch
  core, sub-sample peak refinement by parabolic interpolation with optional
  band-limited local upsampling, and the Eq. 8.129 peak-location uncertainty
  with its Eq. 8.130 interval), `impulse_response_delay` and
  `align_impulse_responses` (sub-sample IR arrival/pair delay and exact
  fractional-shift alignment) and `envelope` (analytic-signal envelope,
  unwrapped instantaneous phase and frequency per Chapter 13, with optional
  anti-aliased or ECMA-convention plain decimation), each returning a frozen
  result with `.plot()`. Anchored on exact integer and synthetic fractional
  delays (accuracy pinned from a few hundredths of a sample for the
  parabola alone to 1e-5 at 32x upsampling), the closed-form sine and
  bandwidth-limited-white
  autocorrelations, the Example 8.5 published numbers, the ideal-delta
  GCC-PHAT of a noiseless delay and the exact AM envelope; seven new
  conformance checks.
- Swept-sine harmonic-distortion separation (Farina 2000; Novak, Lotton &
  Simon 2015): `synchronized_sweep_signal` (the synchronized exponential
  sweep of Novak Eqs. 47/49, whose rounded rate makes a `L*ln(n)` time
  shift exactly equivalent to the nth harmonic) and `swept_sine_distortion`
  in `phonometry.electroacoustics`, which deconvolves a recorded sweep
  response (closed-form analytic inverse spectrum for the synchronized
  sweep, extending every harmonic band to `[n*f1, n*f2]`; the classical
  Farina inverse filter for plain ESS recordings) and windows each
  distortion order at its exact `L*ln(n)` advance with sub-sample
  alignment, returning a frozen `SweptSineDistortionResult` with the
  harmonic frequency responses `H1..HN`, their impulse responses, THD as a
  function of the excitation frequency, per-order distortion ratios and
  `.plot()`. With the synchronized sweep the harmonic phases are system
  properties; with `method="farina"` the magnitudes are exact and the
  phases are documented as excitation-dependent. Anchored on the Chebyshev
  identities of a memoryless cubic polynomial (`|H1| = 1+3a3/4`,
  `|H2| = a2/2` at phase -pi/2, `|H3| = a3/4` at phase pi, and the
  closed-form THD), the pure-linear THD floor, a delayed/gained Hammerstein
  composition, and agreement with the tone-by-tone `thd` analyzer on the
  same nonlinearity.
- Phase utilities in `phonometry.metrology` (Bendat & Piersol Sec. 13.1.4):
  `minimum_phase` (the minimum-phase response of a magnitude via the real
  cepstrum, with trigonometric-interpolation oversampling against cepstral
  aliasing and documented sampling/zero-floor precautions), `group_delay`
  (central-difference `-(1/2pi) dphi/df` of an unwrapped one-sided
  response), `excess_phase` (measured minus minimum phase: the all-pass
  part no stable causal equalizer can remove) and `phase_decomposition`
  (frozen result bundling magnitude, the three phases and the total and
  excess group delays, with `.plot()`). Anchored on a strictly
  minimum-phase biquad reconstructed to better than 1e-12 rad, the exact
  first-order-allpass group delay `(1-a^2)/(1+2a*cos(w)+a^2)`, and the
  exact `-2*pi*f*t0` excess phase and constant excess group delay of a
  pure fractional latency. Seven new conformance checks across both
  features (306 total).
- 2D FDTD wave simulation as a public API (new `phonometry.simulation`
  domain, promoting the engine behind the documentation animations):
  `fdtd_simulation` (deterministic staggered-grid pressure-velocity leapfrog
  solver per Attenborough & Van Renterghem 2021 chapter 4, Eqs. 4.11-4.14,
  returning a frozen `FDTDResult` with per-probe pressure histories, optional
  field snapshots and `.plot()` for probe traces and field frames), the
  stepping engine `FDTD2D` (now with rasterised rigid `obstacle_mask`
  geometry and per-side locally reacting real-impedance boundaries,
  Eqs. 4.32-4.35, alongside the existing sponge layers), and the sources
  `GaussianPulse`, `CWSource` and the new arbitrary-waveform `SignalSource`.
  Validated against analytic oracles: rigid-box and 1D-tube
  eigenfrequencies, free-field arrival delay and cylindrical `1/sqrt(r)`
  decay, the rigid-wall image echo, the normal-incidence impedance
  reflection coefficient `(Z - rho c)/(Z + rho c)`, the scheme's discrete
  dispersion relation and second-order convergence under grid refinement;
  two new conformance checks. The figure/animation scripts now import the
  library engine (bit-identical fields, committed clips unchanged).
- Porous-material models and multilayer absorber prediction
  (`phonometry.materials.porous_absorber`): the Delany-Bazley one-parameter
  power law (with the Bies Table D.1 presets for polyester and foams and
  the published 0.01 < X < 1 fit-range warning), Miki's positive-real
  revision and the five-parameter Johnson-Champoux-Allard model, each
  returning a frozen `PorousMediumResult` (characteristic impedance,
  wavenumber, effective density/bulk modulus, `.plot()`); a declarative
  transfer-matrix multilayer solver (`layered_absorber`) over porous, air,
  perforated-plate, microperforated-plate (Maa's exact Bessel impedance
  with the Eq. 5 end corrections) and limp-membrane layers at any incidence
  angle with rigid/free/impedance terminations, evaluated through a
  numerically robust admittance recursion and exposing the reciprocal chain
  matrix; the random-incidence Paris integral
  (`diffuse_field_absorption`) and the locally reacting closed form
  (`statistical_absorption`, maximum 0.951); and the closed-form
  Helmholtz/membrane resonance helpers. Anchored digit-exact on the printed
  coefficient tables (Bies 5e Table D.1 / Mechel 2e G.11; Miki 1990
  Eqs. 30-34), on the Johnson et al. 1987 asymptotic limits, on the
  hard-backed-layer and lossless-cavity closed forms, on Maa 1998 (the
  Eq. 4 approximation, Eq. 9/23 absorption identities, Eq. 11 resonance,
  Table I and the Fig. 5 design example) and cross-checked against the
  ASTM E2611 `TransferMatrix` machinery; ten new conformance checks. Three
  source misprints recorded in the errata registry (Maa 1998 Eq. 5b;
  Attenborough & Van Renterghem 2021 Table 5.1 and Eq. 5.13).
- Programme loudness and true peak (ITU-R BS.1770-5, EBU R 128 with Tech
  3341/3342), a new `phonometry.broadcast` domain: `program_loudness` (the
  full EBU Mode measurement set as a frozen `ProgramLoudnessResult` with
  `.plot()`: integrated loudness with the two-stage -70 LKFS / -10 LU gate,
  ungated momentary and short-term series with their maxima, the Tech 3342
  loudness range with its cascaded -20 LU gate and 10th-95th percentile
  spread, and per-channel true peaks), `integrated_loudness`,
  `loudness_range`, `true_peak_level` (Annex 2 oversampling to 192 kHz,
  sharing the inter-sample-peak machinery of `lc_peak`), `k_weighting` /
  `k_weighting_coefficients` (the Annex 1 biquads, verbatim at 48 kHz and
  redesigned through the analog prototype elsewhere, response within
  0.02 dB at 32 kHz and above) and `channel_weight` (the Annex 3 position-dependent weights,
  Table 4). Validated against every synthesizable EBU Tech 3341 minimum
  requirements signal (cases 1-6 and 9-23) and Tech 3342 LRA signal (cases
  1-4) at their official tolerances, the 997 Hz / -3.01 LKFS anchor and the
  Annex 2 under-read bound; eight new conformance checks and a new
  programme-loudness guide (EN/ES) with a metering figure.
- Calibrated spectral analysis (Bendat & Piersol, Random Data 4e):
  `power_spectral_density` and `cross_spectral_density` (Welch estimators
  that report the effective number of independent averages under overlap,
  the normalized random errors of Eqs. 8.158/9.33/9.52 and the chi-square
  confidence interval of Eq. 8.163), `coherent_output_spectrum` (the
  Gvv = γ²·Gyy / Gnn split with the spectral SNR and the Eq. 9.73 random
  error), `resolution_bias_error` (the Eq. 8.141 first-order peak bias),
  `fractional_octave_smoothing` (constant-power 1/n-octave kernel, exact
  flat-spectrum invariance) and `noise_signal` (seeded white/pink/red/blue/
  violet noise with an exact power-law PSD slope), each estimator returning
  a frozen result with `.plot()`. The random errors and interval coverage
  are pinned by seeded Monte Carlo against the closed forms, and the
  slopes/levels by exact oracles; six new conformance checks.
- The `transfer_function`/`coherence` estimators, the p-p `sound_intensity`
  probe and the ECMA-418-1 tonality spectrum now compute their spectra
  through the shared Welch core in `phonometry.metrology.spectra`
  (bit-identical outputs, verified array-for-array against the previous
  implementations).
- Rotorcraft terrain and screening (NORAH2 guidance §A.4.4-A.4.5, completing
  the ECAC Doc 32 domain): `mean_ground_plane` (the closed-form continuous
  least-squares plane of a terrain section, Eq. 36-40, with orthogonal
  equivalent heights), `mean_flow_resistivity` (the log-mean of Eq. 41),
  `diffraction_attenuation` (Eq. 42-44 with the multiple-edge coefficient and
  the 25 dB bound) and `terrain_screening_adjustment` (the full vertical
  section: mean-plane ground effect on clear paths, rubber-band diffraction
  combined with side ground effects per Eq. 45-47 when terrain blocks the
  line of sight), plus digital-elevation-model support in
  `rotorcraft_event_level`/`rotorcraft_noise_contour` (`terrain`,
  `terrain_resolution`) and per-receiver `flow_resistivity`/`ground_elevation`
  arrays on the contour grid. Anchored on closed-form oracles (flat and
  inclined sections reproduce the flat-ground model exactly, hand-checked
  rubber-band geometry, classical grazing 10·lg 3) and end to end on the
  NORAH2 ARP Case 3 per-receiver elevations (187 microphones, SEL/LASmax to
  0.05 dB) and the mixed-ground Case 2 grid in a single call; four new
  conformance checks. Two further guidance defects recorded in the errata
  registry (the Eq. 46 subscript and the §A.4.5 cross-references).
- Rotorcraft single-event method (ECAC Doc 32 §4.3/§5-6, NORAH2 guidance
  §A.3-A.5) completing the hemisphere chain:
  `flight_condition_weights`/`interpolated_source_level` (the distance-scaled
  Delaunay interpolation across a hemisphere database, Eq. 3-10, with nearest
  neighbour outside the envelope and optional database lookup triangulations),
  `flight_path_kinematics` (ground speed, airspeed, heading, curvature, bank
  and path angle by central differences, Eq. 16-21), `rotorcraft_event_level`
  (the received one-third-octave time history at recorded time and its
  `LASmax`, full-history and 10 dB-down `SEL` and ICAO Annex 16 `EPNL`, with
  per-point overrides for radar-track workflows, bank-tilted emission frames
  and per-point class-substitution level offsets) and `rotorcraft_noise_contour`
  (vectorised single-event `SEL`/`LASmax` ground grids), each result frozen
  with `.plot()`. `RotorcraftHemisphere.mirrored()` handles mirrored-rotor
  class substitutions (Eq. 2). Validated end to end against the NORAH2
  reference implementation's ARP verification cases (emission angles 0.01°,
  hard-ground step levels 0.08 dB(A) out to 18 km, `LASmax` 0.03 dB, `SEL`
  0.05-0.4 dB, `PNLTM` 0.1 dB, 187-microphone contour grid 0.7 dB worst case) and against
  hand-checked interpolation, kinematics and Lorentzian-flyover closed forms;
  four new conformance checks. Two guidance defects recorded in the errata
  registry (Eq. 21 path angle; §A.3.1 triangulation plane).
- Four new physics-based 2D FDTD documentation animations (WebM + poster
  for the site, GIF for the GitHub docs, EN + ES, light + dark), each
  simulated with `scripts/fdtd2d.py` and annotated on canvas:
  `anim_fdtd_barrier` (a thin rigid screen on reflecting ground driven at
  100 Hz vs 500 Hz side by side, with the measured insertion loss at a
  shadow-zone receiver, embedded in the outdoor-propagation guide),
  `anim_fdtd_ground_effect` (a 400 Hz source over a rigid plane forming
  the direct + image-source interference lobes, with the level on an 8 m
  arc converging to the two-path model and its predicted nulls, embedded
  in the outdoor-propagation and aircraft-noise guides),
  `anim_fdtd_ducting` (a low-frequency pulse trapped by a SOFAR-like
  sound-speed channel vs a near-surface source that leaks to depth, with
  the c(z) profile inset, embedded in the underwater-propagation guide)
  and `anim_fdtd_diffusion` (a plane wavefront onto a flat panel vs an
  N = 7 quadratic-residue Schroeder diffuser, with the scattered field
  and the ISO 17497-2 arc diffusion coefficients, embedded in the
  surface-scattering guide).
- Seven new mechanism animations (WebM + poster for the site, GIF for the
  GitHub docs, EN + ES, light + dark): the ISO 10534-2 standing wave in the
  impedance tube (rigid vs porous termination), the EN 12354-1 flanking
  paths Dd/Ff/Fd/Df, the ISO 9614-2 intensity scan accumulating partial
  powers into L_W, the ISO 18233 sweep deconvolution into the impulse
  response, the ISO 532-1 specific-loudness pattern and its integral, the
  same source measured in an anechoic and a reverberation room converging
  to one L_W, and comb filtering from a single floor reflection; embedded
  in the materials, insulation-prediction, sound-power, intensity,
  room-acoustics and loudness guides (EN + ES) with deferred loading, plus
  a `--anim NAME` flag on `scripts/generate_graphs.py` to re-render a
  single clip.
- `scripts/fdtd2d.py`: a small deterministic 2D acoustic FDTD engine
  (staggered-grid pressure-velocity leapfrog, heterogeneous c/rho maps,
  rigid walls, sponge absorbing layers, Gaussian-pulse and CW sources,
  frame subsampling for animation rendering) with physics and determinism
  tests, backing the physics-based documentation animations.
- `anim_fdtd_room_modes`: a 2D FDTD documentation clip driving a rigid
  5 m × 3.5 m room on its (2,1) mode and between modes, showing the
  standing-wave pattern and the RMS mode map growing to dominance on
  resonance while the off-mode response stays weak and disorganised;
  embedded in the room-acoustics and reverberation-prediction guides
  (EN + ES).
- Clause 5.3.8 Step 3 inside `analyze_spectrum` (DIN 45681 / ISO PAS 20065):
  audible tones sharing a critical band are energy-summed (Formula (17),
  shared lines counted once) into a combined FG entry rated at the most
  audible member, with the exactly-two-tones-below-1000-Hz separation
  exception (Formulae (18)/(19)); the new `group_sizes` field on
  `ToneAudibilityResult` tells single tones from FG entries and the decisive
  audibility now follows Step 4 as printed.
- DIN 45681:2005-03 Anhang I oracle: the Tabelle I.9 wind-energy-plant
  spectrum reproduces the decisive Tabelle I.10 row end to end (LS 41.71 /
  LT 68.10 / dL 12.52 / u 3.18 dB), Tabelle I.11 rows j = 45/48 pin the
  Formulae (12)-(14) chain, the printed 5 FG row pins the two-tone
  combination decision, and Tabelle A.1 pins Formula (2) at 24 printed
  bandwidths.
- `verify_weighting_class`: a dense IEC 61672-1 5.5.7 sweep between the
  nominal frequencies (analytic Annex E design goal, larger of the adjacent
  limits) so a resonance or notch between nominals can no longer pass, and a
  `range_limited` flag when Table 3 rows with finite lower limits fall
  beyond Nyquist.
- `Barrier(line_of_sight_clear=True)`: the ISO 9613-2 negative-z sign
  convention when the sight line passes above the top edge; Eq. (14) is
  evaluated with Kmet = 1 and Dz decays continuously from 10 lg 3 at grazing
  to 0, never granting screening credit below the sight line.
- `wind_turbine_tonality`: the IEC 61400-11 9.5.2 possible-tone screening
  and a `has_identified_tone` flag (spectra without an identified tone must
  be excluded from the 9.5.1 bin averaging); `slant_distance` gains the
  vertical-axis Formula 2 (`rotor_axis="vertical"`, R0 = H + D).
- `uncertainty_from_repeated_measurements`: the primary ISO 1996-2
  Formulae (17)+(19) energy-domain route as `standard_uncertainty`, with the
  Note 2 substitute kept as `approximate_uncertainty` and a spread warning.
- `ResidualCorrectionResult.reportable_upper_bound`: the uncorrected
  measured level, the value 10.4 permits reporting when the margin is 3 dB
  or less; `ImpulseProminenceResult.qualifies`: the NT ACOU 112 clause 4.5
  onset-rate qualification mask.
- Published-oracle promotions: GUM Annex H.1 end to end through
  `combine_uncertainty` (uc = 31.71 nm, U99 = 92.1 nm), GUM Annex H.2 as the
  correlated Equation (16) oracle (uc(R/X/Z) = 0.071/0.295/0.236 ohm),
  GUM-S1 Tables 2 and 3 coverage intervals (+/-3.92 Gaussian, +/-3.88
  rectangular with a seeded Monte Carlo conformance entry), the full
  ISO 9613-2 Table 2 grid (6 conditions x 8 octave bands at exact midbands)
  and the IEC 61260-1 Table F.1 breakpoints with both E.3.4 rounding
  examples.
- New warning classes: `WindTurbineNoiseWarning`, `UncertaintyWarning` and
  `ImpulseProminenceWarning`.
- `itu_r_468_weighting`: the ITU-R BS.468-4 Table 1 weighting-network
  response (identical to the IEC 60268-1 Appendix A network that
  IEC 60268-3 14.12.11 requires), interpolated per the recommendation's own
  log-frequency rule; `weighted_thd` now defaults to it (`'468'`), keeps
  `'A'`/`'C'` as labelled options and documents the 31.5 Hz - 400 Hz
  fundamental validity range.
- AES17 measurement-bandwidth chain for `thd_plus_noise`, `sinad` and
  `harmonic_analysis`: both the residual and the total signal are measured
  through a 20 Hz high-pass plus the standard low-pass (clauses 5.2.5 /
  6.3.1) with a configurable `bandwidth` (default 20 kHz;
  `bandwidth=None` keeps the full-Nyquist measurement).
- `ModulationDistortionResult`: `modulation_distortion` now returns the
  IEC 60268-3 14.12.7 per-order values `d2`/`d3` together with the
  SMPTE-analyzer combined RMS as the explicitly labelled `smpte` field.
- Hearing and electroacoustics oracle expansion: the SII quiet condition at
  the official worksheet full precision plus a discriminating
  noise-plus-hearing-loss case and the independent R package Example C.2;
  the IEC 60268-16 Ed.5 C.3.2 STIPA direct-method staircase (m = 0 to 1
  through the full audio path, tolerance 0.05); the clipped-sine THD
  Fourier constants; a full-signal DIM regression (1.536 MHz synthesis of
  the standard test signal through a weak polynomial nonlinearity,
  FIR-decimated to 192 kHz, checked against an exact-bin FFT oracle); the
  H1 input-noise bias SNR/(1+SNR); the printed ITU-R 468 response values
  with the AES17 CCIR-RMS cross-check; and the effective notch-Q
  validation on the applied zero-phase response.
- ISO 532-1 Annex B.4 level-ramp oracles (Test signals 6-9): the tone and
  pink-noise ramps are regenerated from parameters measured on the official
  electronic-attachment WAVs and pinned to the workbook Nmax/N5 with
  tolerances calibrated against those WAVs; the sub-1-sone phon conversion
  and the NX percentile are now confirmed line by line against the
  attachment's Annex A.4 reference program source.
- `docs/ERRATA.md` entry for IEC 60268-3:2013 clause 14.12.9.2 f): the
  printed DIM denominator ("U2") contradicts the 14.12.9.1 definition
  (the output amplitude at f_s), which the library follows.
- ISO/PAS 20065:2016 extended uncertainty of the audibility (Clauses 5.4/6):
  `audibility_uncertainty` propagates the uniform 3 dB narrow-band level
  uncertainty through the audibility chain to the extended uncertainty U
  (90 % bilateral coverage, k = 1.645) and `mean_audibility_uncertainty`
  combines the per-spectrum values through the Formula (20) mean;
  `analyze_spectrum` reports the per-tone U on its result. Verified against
  the printed Table E.2 U column (decisive tone to 0.006 dB), the 2 FG row
  and the Annex E Step 4 mean uncertainty (1.38 dB).
- ISO 532-1 stationary `time_skip` parameter (Annex B.1's TimeSkip: the
  stationary calculation starts from 0.2 s when validating against the
  official recordings, excluding leading silence and the filterbank
  transient from the mean square).
- Psychoacoustics oracle expansion: the shipped ISO 532-1 Annex B.4 Test
  signal 13 and a B.3 pink-noise bounds check; all 21 DIN 45692 Table A.2
  rows and all 20 Table A.3 broadband rows at the normative 5 % / 0.05 acum
  tolerance (plus a non-definitional Table A.2 conformance row at 2.5 kHz);
  the ISO 532-2 Annex B phon columns; the ISO 532-3 Annex C.3 multi-tone
  complexes, the C.1.2/C.1.3 sone columns and the Annex C.1 anchor pinned at
  32/44.1/48 kHz native rates; the ECMA-418-2 decision thresholds as
  constants-tests (audibility 0.01 sone_HMS, prominent tonality 0.4 tu_HMS,
  prominent roughness 0.2 asper); a loudness/tonality N'_tonal
  cross-consistency test on the shared Clause 6.2 intermediate; the
  fluctuation-strength carrier sweep (F&Z Fig. 10.5 trend) and the Osses
  Table 1 AM-broadband-noise row as a trend cross-check; and the full
  ISO/PAS 20065 Tables E.2/E.3/E.4 columns (LG, av, band limits, per-tone
  and mean uncertainties, all-spectra tone records).
- ECMA-418-1 TNR/PR degenerate-input warnings: peaks within one bin of the
  89.1 Hz / 11.2 kHz range edge (bin snapping can flip the prominence
  verdict) and critical bands at numeric-noise power (silence, DC) now warn;
  the `prominent` verdict is documented as the numeric criterion only (the
  clause 11.8/12.8 aural examination and clause 8/9 hearing-threshold screen
  are the caller's responsibility).
- `docs/ERRATA.md` entries for the review findings: the ECMA-418-1 clause
  4.1.2 "11 220 Hz" range misprint, the internally inconsistent
  ECMA-418-2 clause 5.1.5.2 last-block formula, the ISO/PAS 20065 clause
  5.3.4 edge-steepness print that contradicts the executable DIN 45681
  Annex J program, and the Osses 2016 Eq. (3) Bark-constant exponent typo.
- Underwater printed-source oracles promoted to tests and the conformance
  report: the Wong & Zhu (1995) ITS-90 check tables pin the UNESCO and
  Del Grosso sound-speed refits at 17 printed grid points each (agreement
  within the printed 0.001 m/s resolution), the Francois & Garrison (1982,
  Part II) Table IV pins the total seawater absorption at 21 printed points
  spanning 0.4 kHz-1 MHz (within half a unit of the last printed digit), and
  the Wales & Heitmeyer (2002) ensemble merchant-ship mean spectrum is pinned
  against the paper's printed closed form and asymptote statements
  (exponents -3.6/-1.76, 340 Hz breakpoint).
- `docs/ERRATA.md`: a versioned registry of the defects found in published
  standards and guidance documents during implementation (misprints, worked
  examples contradicting their own normative text, ambiguous wording), each
  with the evidence, the library's disposition and a report status.
- ISO 7626-2:2015 measurement-side acceptance criteria:
  `rigid_mass_calibration_check` implements the 7.5.2 operational calibration
  on a rigid block of known mass (|A| = 1/m or |Y| = 1/(2 pi f m) within
  +/-5 %, per-band pass flags in a `RigidMassCalibrationResult`) and
  `random_error_percent` the Annex A normalized random error
  eps = sqrt((1-gamma^2)/(2 n gamma^2)) with the 8.1.3 < 5 % averaging
  criterion; measured-FRF processing per 8.1.3 (H1) and coherence checks are
  documented through the existing `transfer_function`/`coherence` estimators.
- ISO 10846-1:2008 Equation (6): `blocking_force_ratio` quantifies the
  blocking-force approximation F2/F2,b = 1/(1 + k2,2/kt) (within 10 % for
  |k2,2| < 0.1 |kt|, Eq. (7)).
- Vibration oracles promoted to tests and the conformance report: the nine
  printed ISO 8041-1:2017 Annex B design-goal tables (318 bands) with a
  Table 5 tolerance-envelope check and the Wb/Wc/Wd/We/Wf/Wj design-goal
  points, the ISO 2631-5:2018 Annex C NOTE 5 female worked example
  (Sd = 1.40 MPa, R = 0.97) and the Annex D Table D.1 digital-filter
  cross-check of Formula 1, the ISO 7626-2 rigid-mass calibration values and
  Annex A random-error example, the omega = 1000 rad/s rigid-mass decade
  identity, the ISO 10846-3 validity anchors (|T| = 0.1 <->
  DeltaL1,2 = 20 dB, model bias 1.1 within 1 dB / 12 %), the ISO 10846-1
  Eq. (6) force ratio 1/1.1 and the 7.6 linearity criterion (10 dB input
  step within 1.5 dB).
- ISO 717 enlarged frequency ranges: `weighted_rating_extended` computes the
  Annex B spectrum adaptation terms (C50-3150, C50-5000, C100-5000 and the
  Ctr counterparts, Table B.1 spectra) and `weighted_impact_rating_extended`
  the CI,50-2500 term of ISO 717-2:2020 A.2.1; both offer the 0.1 dB
  reference-curve shift and one-decimal reductions for uncertainty statements
  (ISO 12999-1:2020 Annex B), reproducing the printed Rw = 57.4 dB example
  and the A.2.2 constants Ln,r,0,w = 77.6 dB / CI,r,0 = -10.3 dB.
- ISO 16251-1 statement of results: the floor-covering improvement now rates
  any spectrum containing the 16 bands 100-3150 Hz (the clause 6.3 18-band
  range included) and exposes the spectrum adaptation term CI,delta
  (ISO 717-2:2020 Formula (A.4)) as `ci_delta` /
  `impact_improvement_adaptation_term`.
- EN 15657:2018 source-quantity chain: `equivalent_blocked_force_level`
  (Formula 15), `characteristic_reception_plate_power` (Formula 17,
  Y_R,inf,low = 5e-6 m/(N s)), `equivalent_free_velocity_level` (Formula 18)
  and `source_mobility_from_levels` (Formula 19), plus the EN 12354-5 Annex I
  mobility correction `installed_power_from_reception_plate`; the raw
  Formula (14) level is re-documented as the plate-injected power.
- ISO 9611:1996 `mean_free_velocity_level` (equation (9) energy mean over
  contact points, v0 = 5e-8 m/s) with a conformance check.
- EN 12354-1 Annex E junction families E.7 (lightweight double leaf with
  homogeneous elements), E.8 (coupled double-leaf walls) and E.9 (corner and
  thickness change), and the E.5 K24 double-leaf branch (clamp read as
  -4 dB <= K24 <= 0 dB; the 2000 print's "0 <= K24 <= -4 dB" is a misprint).
- EN 12354-1 Formula (5b) `standardized_level_difference` (DnT,w from R'w,
  exact 0.32 V/Ss form) closing both Annex H.3 examples to 54 dB.
- EN 12354-3 Annex C facade-shape term lookup
  `facade_shape_level_difference` (Figure C.2, all nine shapes, alpha_w
  interpolation).
- ISO 10848-4 Clause 9 modal-overlap bracketing: `vibration_reduction_index`
  accepts the per-band modal overlap factor, flags M < 0.25 bands as
  `bracketed` and excludes them from the single-number Kij.
- ISO 15186-1 Clause 6.4.6 negative-direction subareas: `combine_subareas`
  accepts signed subarea areas (minus sign for reverse energy flow) with
  Sm = sum(|Smi|), raising when the signed energy sum is not positive.
- Oracles promoted to tests and the conformance report: ISO 717-1:2020
  Annex C Table C.2 (enlarged 50-5000 Hz range), ISO 717-2 Annex C Table C.1
  covered floor (64, -3, 30.0 dB) and Table C.2 improvement (15 dB,
  CI,delta = -9 dB), ISO 12999-1:2020 Annex B single numbers and
  uncorrelated/correlated uncertainties, all 12 printed EN 12354-1 Annex H.3
  path values with the DnT,w closures, the remaining EN 12354-4 Table G.9
  reception cells, ISO 10140-5 Tables B.1/C.1 reference elements and floors
  end-to-end, the printed ISO 15186-1 Table B.1 Kc rows, and the EN 12354-5
  Annex I whirlpool (Table I.6a) and flushing cistern (Tables I.8/I.9)
  worked examples replacing the former formula-restatement checks.
- Underwater validation: independent image-source absolute TL anchors for the
  normal-mode and parabolic-equation solvers, the published UNESCO EOS-80
  canonical sound-speed check value (Fofonoff & Millard 1983), six additional
  JOMOPANS File S1 oracle rows, the Ainslie-McColm Table I reference oceans
  against Francois-Garrison, Wenz-chart graphical anchors for the wind noise,
  and the RANDI 3.1 report's representative source levels (Table 2) for the
  ship-spectrum model; two new conformance checks (198 total).
- ECAC Doc 32 rotorcraft: `reference_distance` parameter on
  `spherical_spreading_adjustment` and `atmospheric_adjustment` for hemispheres
  recorded at a non-standard polar distance, and an end-to-end propagation-chain
  oracle against the NORAH2 prototype single-event histories (0.1 dB(A) over
  hard ground) plus off-node bilinear spot checks on the reference hemispheres
  of all eleven rotorcraft types.
- ECAC Doc 29 airport noise: landing-rollout modelling (`landing_roll` mask;
  reduced noise fraction Eq. 4-21b, nearest-end geometry, no directivity term)
  and per-segment bank angle (`bank`, §4.5.2 sign convention). ICAO Annex 16
  EPNL: the bandsharing adjustment ΔB (App. 2 §4.4.2/4.4.3), exposed as
  `EPNLResult.bandsharing_adjustment`, and a `start_band` parameter on
  `tone_correction` for the helicopter 50 Hz procedure.
- STIPA certified-bench verification: the IEC 60268-16 rev 5 verification
  test-bench signals from stipa.info (Embedded Acoustics BV) run as a local
  end-to-end oracle over `stipa` / `sti_from_impulse_response` (49 WAVs
  across Annexes C.3.2 modulation-depth staircase, C.3.3 exponential decays,
  C.4.2 filter slope, A.2.2 weighting factors and A.3.1.2 phase distortion;
  the suite skips cleanly when the local data is absent), plus seven synthetic
  conformance checks that re-derive the same constructions in CI (one of them
  replacing the previous C.3.2 m = 0.5 check, so the total grows by six): the
  C.3.2 staircase at m = 0.2/0.5/0.8 (±0.01 STI), the C.3.3 RT60 = 1 s decay
  against the closed-form Schroeder MTF (±0.005), the C.4.2 slope criterion
  (m ≥ 0.5 under a +41 dB unmodulated adjacent-octave tone) and the
  A.2.2/A.3.1.2 audio-path checks (257 checks total).
- `fluctuation_strength_ecma`: the normative psychoacoustic fluctuation
  strength of ECMA-418-2:2025 Clause 9 (Sottek Hearing Model, vacil_HMS),
  completing the standard's metric set next to `loudness_ecma`,
  `tonality_ecma` and `roughness_ecma`. Implements the High-resolution
  Spectral Analysis of the critical-band envelopes (least-squares
  window-kernel line-pair fits, Formulae 121-142), the envelope-dependent
  analysis windows with quieter-period detection (Clause 9.1.3), the
  band-pass modulation-rate weighting, damped-Newton rate fine tuning and
  harmonic-complex analysis (Clauses 9.1.5-9.1.9) and the HSA-based loudness
  scaling (Clause 9.1.10), reusing the shared Clause 5 auditory front-end.
  The frozen `EcmaFluctuationStrength` result exposes `.plot()` (F(l50)
  trace plus specific-fluctuation-strength heatmap). Reproduces the Clause 9
  calibration signal (1 kHz, 100 % AM at 4 Hz, overall 60 dB SPL) to
  0.9958 vacil_HMS converged with the tabulated `c_F` (no reverse fitting), pinned in CI
  together with closed-form HSA recovery anchors and the standard's
  qualitative band-pass behaviours; `docs/ERRATA.md` records four confirmed
  Clause 9 print defects (the Formula (127) kernel phase, the Formula (144)
  bin offset, the unit-less Newton constants of Clause 9.1.7 and a broken
  cross-reference).
- `SoundAbsorptionMeasurement` and `measure_sound_absorption`: a public
  reverberation-room sound absorption measurement result type (BS EN
  ISO 354:2003). It carries the one-third-octave reverberation times of the
  empty room and of the room with the specimen, the room volume, the specimen
  area and the climate, and derives the equivalent sound absorption areas `A1`
  (Eq. (5)) and `A2` (Eq. (7)) and the sound absorption coefficient `alpha_s`
  (Eq. (8)/(9)) by reusing the existing `absorption_area`/`absorption_coefficient`
  functions; `alpha_s` may exceed 1.0 (Clause 3.7 NOTE 2) and is never clamped.
  The result exposes `.plot()` (`alpha_s` versus one-third-octave frequency) and
  `.report()`, which renders a one-page accredited reverberation-room test-report
  PDF (metadata header, the `alpha_s` table beside the curve, `verbose=True`
  adding the `T1`/`T2` and `A1`/`A2` detail columns). ISO 354 is a
  characterisation, so the fiche has no single-number rating and no pass/fail
  verdict; the weighted `alpha_w` remains the separate ISO 11654 rating.
- `RoomAcousticsResult.report()`: a one-page PDF room acoustic parameters
  measurement fiche (ISO 3382-1:2009 performance spaces, ISO 3382-2:2008
  ordinary rooms, both by the integrated impulse-response method). It renders
  the standard-basis line, an optional metadata header, the full-width per-band
  parameter table (T20, T30, EDT, C50, C80, D50 and Ts, one row per octave or
  one-third-octave band) above the result's own per-band decay-time plot, and
  the boxed mid-frequency reverberation time T_mid (the mean of the 500 Hz and
  1000 Hz octave T30). ISO 3382-1/-2 are characterisation standards with no
  intrinsic pass/fail, so the verdict row appears only when a target T_mid is
  supplied through `ReportMetadata.requirement` (read as the maximum acceptable
  T_mid). Uses the same `ReportMetadata` container and reportlab engine as the
  ISO 717 / ISO 11654 fiches, in English or Spanish (`language="es"`). The
  committed example fiche renders an auditorium octave-band measurement whose
  synthetic single-slope decay fixes the reverberation-time columns at their
  closed-form values (T20 = T30 = EDT = T per band, since a pure exponential
  energy decay gives the straight Schroeder line L(t) = -60 t / T of
  ISO 3382-1:2009, 5.3.3).
- `ReportMetadata`: three room-acoustics fields, `room_volume` (the volume of
  the single room under test, in m^3; ISO 3382-2:2008 Clause 9), and the
  `source_positions` / `receiver_positions` counts (ISO 3382-1:2009 Table 1 and
  ISO 3382-2:2008 Clause 8), populating the room fiche header. `room_volume` is
  validated as a finite positive number and the position counts as positive
  integers, matching the existing field-validation style.

### Changed
- Docs materials reference: the Materials and Surfaces theory page now cites
  three open-access works by Jiménez and co-workers alongside Cox & D'Antonio,
  the metadiffuser paper (Jiménez, Cox, Romero-García and Groby, 2017,
  Scientific Reports) on the surface-diffusion section and the two
  critical-coupling perfect-absorption papers (Jiménez, Groby, Pagneux and
  Romero-García, 2017, Applied Sciences; Jiménez, Romero-García and Groby,
  2018, Acta Acustica) on the material-characterisation section, and the
  `scattering_diffusion` and `porous_absorber` module docstrings reference the
  same works. The bibliography page gains the edited volume Acoustic Waves in
  Periodic Structures, Metamaterials, and Porous Media (Jiménez, Umnova and
  Groby, Eds., 2021, Springer) as a metamaterials companion to Cox & D'Antonio.
  Mirrored in the Spanish pages.
- ISO 16251-1 floor-covering impact improvement is now anchored on a real
  measurement. The conformance report and the laboratory-insulation guide use
  the improvement of a textile carpet on the CSTB heavyweight mock-up, taken
  from Foret, Chéné and Guigou-Carter (Forum Acusticum 2011): the per-band ΔL
  was read from the figure's vector chart to +/- 0.5 dB and rates to the
  paper's published ΔLw = 29 dB (the companion ISO 140-8 series reads back to
  its published ΔLw = 30 dB, confirming the calibration). A new conformance
  row and a clean-room test assert the rating, the worked example and its
  figure and example report now show the measured carpet, and the guide cites
  the source (mirrored in Spanish).
- ISO 17497-2 directional diffusion coefficient: the conformance suite and the
  Surface Scattering guide now use a real polar response instead of the former
  hand-made four-level pattern. The oracle is a boundary-element (COMSOL)
  free-field prediction of an N = 7 quadratic-residue diffuser and its flat
  reference panel at 1000 Hz, normal incidence, reduced to the standard
  37-receiver single-plane semicircle (5 deg spacing) in the plane of maximum
  diffusion. It gives the directional diffusion coefficient d_theta = 0.7572
  (QRD) and 0.1391 (flat), and the normalised d_theta,n = 0.7180 (Formula (7)),
  reproduced to 1e-6, with clean-room tests re-deriving Formula (5) from the
  levels independently.
- Docs theory reference: the Vibration page now lists in its `references`
  frontmatter the four structure-borne sources cited on the point-mobility and
  radiation-efficiency section (Cremer, Heckl and Petersson, Structure-borne
  sound, 3rd ed.; Hopkins, Sound insulation; ISO 7626-1:2011; and
  ISO/TS 7849-1:2009 and ISO/TS 7849-2:2009), and the theory index gains the
  two missing table-of-contents anchors for that page (the point-mobility
  section and the multiple-shock subsection). Both changes are mirrored in the
  Spanish pages.
- Raised the `scipy` floor in `pyproject.toml` to `scipy>=1.18.0`, the minimum
  supported scipy version, matching the floor `requirements.txt` already
  carried. The
  `numpy` floor stays at `>=2.4.4` because the optional `perf` extra pulls
  numba, which still requires NumPy 2.4 or older; the pure-Python matrix and the
  figure stack already run on the latest NumPy through their own pins.
- Spanish acoustics terminology in the figure generators now matches the
  official UNE-EN wording used by the `.plot()` string tables: "reducción
  sonora" becomes "reducción acústica" (sound reduction index R, UNE-EN
  ISO 717-1), "reducción vibracional" becomes "reducción de vibraciones"
  (vibration reduction index Kij, UNE-EN ISO 10848), and "potencia sonora"
  becomes "potencia acústica" (sound power level LW, UNE-EN ISO 3740 series).
  The affected Spanish figures and the Spanish guide prose describing them
  were regenerated and corrected to match.
- Plot readability: continuous logarithmic frequency axes now label the octave
  band centres present in the data range (16 Hz, 31.5 Hz, ..., 16 kHz shown as
  `1k`, `2k`, ...) with unlabelled one-third-octave minor ticks, replacing the
  `10^2` / `10^3` power-of-ten ticks that read poorly in acoustics. A shared
  `format_frequency_axis` helper drives the change across every `.plot()`
  renderer and the documentation figures; time, distance, harmonic-order,
  Fresnel-number, flow-resistivity, modulation-frequency and normalized-
  frequency axes are unaffected.
- Docs prose: swept the remaining em-dashes out of the editorial text across
  the GitHub guides, the EN and ES site guides, theory chapters, landings and
  frontmatter descriptions, rewriting each sentence with standard punctuation
  while preserving em-dashes inside official standard titles, citations and
  table placeholders.
- Docs site build and assets: a postbuild step recompresses the raster images
  the site serves (the social card drops from 663 KiB to 337 KiB, sources
  untouched), prerendered pages render four at a time, the pa11y audit covers
  the six migrated guide URLs, and the programme-loudness page titles were
  shortened to satisfy the html-validate long-title gate.
- The multiple-shock whole-body vibration module (ISO 2631-5:2018) now
  documents its axis scope: the spinal-response model is vertical-axis only by
  design (clause 4a neglects the horizontal contributions to spinal
  compression), and horizontal whole-body exposure should be assessed with the
  ISO 2631-1 weighted r.m.s. and VDV metrics already in the vibration domain.
  Docstrings and the guide (EN + ES) gain the clarification; no behaviour
  change.
- Dependency refresh across the toolchains: the development tools move to
  ruff >=0.15.21, mypy >=2.3.0 and types-setuptools >=83.0.0.20260716; the
  docs site moves to Astro 7.0.9 and html-validate 11.5.6; the docs deploy
  workflow moves to actions/setup-node v7. The pinned figure-rendering stack
  (`requirements-figures.txt`) was already at the current releases, so the
  committed figures are unchanged (verified with a full regeneration), and
  the runtime floors (numpy/scipy, optional matplotlib/numba) stay put since
  no newer APIs are required.
- The raster documentation figures (the seven `_PNG_FIGURES`: spectrogram,
  excitation signals, Schroeder decay, calibration stability, impulse
  response, numerical propagation and airport contour, across the EN/ES x
  light/dark variants) now render at 300 DPI instead of 150, doubling their
  pixel dimensions so they stay crisp on high-density displays and when
  zoomed. The docs embeds size them by percentage width, so no layout change
  was needed. Each PNG is also losslessly recompressed at save time with a
  deterministic `oxipng` pass (via the pinned `pyoxipng==9.1.1`), which
  shrinks the files ~25-30% without changing a single pixel; because the
  optimization is a pure function of the input, `make graphs` stays
  byte-reproducible and `scripts/check_figures.py` still matches a fresh
  regeneration.
- The documentation animations now render at 300 DPI (2400x1350, from
  800x450) for crisp playback on high-density displays, keeping the same
  8x4.5 figure so no layout re-tuning is needed. The VP9 WebM encode gains
  screen-content tuning and row multithreading (`-tune-content screen
  -row-mt 1 -deadline good -cpu-used 4`), which roughly halves the encode
  time at the same file size; the GitHub GIF fallback stays at 640 px. All
  16 clips (four language x theme variants each) now render on a spawned
  process pool, one grouped task per clip so each FDTD field is simulated
  once and reused across its variants; `make animations` and the `--jobs`
  flag drive it, while `--anim NAME` keeps the single-clip re-render
  sequential. The site `<video>` embeds and posters follow the new intrinsic
  size. A handful of on-canvas readability fixes ride along: Spanish decimal
  commas in the FDTD time readouts, repositioned time and caption labels so
  they clear tick labels and legends, a legible dark pill behind the ducting
  channel-axis label, a mathtext `L_W` subscript in the two-rooms readout,
  and the onset magnifier kept fully inside its panel.
- The four Tier-1 documentation animations are redesigned as mechanism
  infographics instead of line-plot reveals: `anim_time_weighting` shows the
  tone burst driving the IEC 61672-1 RC detector (square-law rectifier,
  capacitor charging/draining, F/S/I meter needles), `anim_onset_detection`
  scans L_AF with a magnifier and lights the NT ACOU 112 OR/LD/P/KI decision
  chain, `anim_instantaneous_intensity` animates a two-microphone p-p probe
  with p/u phasors and a flipping intensity arrow (active vs reactive), and
  `anim_schroeder` fills the tail energy of the squared impulse response
  while the decay curve and T20/T30 fits emerge on a companion axis. A
  shared scaffold (schematic axes, mic symbols, meter gauges, pipeline
  boxes, updatable arrows) backs all clips; filenames and the WebM/GIF
  variant pipeline are unchanged. Every animation embed now loads deferred
  with its space pre-reserved: `_save_animation` exports a poster still per
  WebM variant (`anim_<name>[_es][_dark]_poster.jpg`, a frame inside the
  closing hold; JPEG so the posters stay outside the SVG/PNG `make graphs` /
  `check_figures.py` pipeline, refreshable via `make posters` /
  `--posters`), the site `<video>` embeds use `preload="none"` plus the
  poster and explicit `width`/`height` (no `autoplay`), and the GitHub-docs
  GIF embeds carry `loading="lazy"` with their intrinsic size, so no clip
  fetches eagerly and none shifts the layout while loading. Future clips
  inherit the convention automatically.
- `scripts/generate_graphs.py` renders the documentation figures on a
  process pool: each (figure, language, theme) combination is an independent
  task (spawned workers, language/theme applied per task), except the five
  psychoacoustic figures whose `lru_cache`-memoised ECMA-418-2 / ISO 532
  analyses render their four variants grouped in one worker so the cache
  reuse of the sequential run is preserved. Output is byte-identical to the
  sequential run (all 624 committed assets hash-equal on the same machine);
  the full four-variant regeneration drops from 196 s to 53 s on a 12-core
  dev box. New CLI flags: `--jobs N` (default: cores minus two, capped at 8;
  `--jobs 1` keeps the old in-process sequential path) and `--figure NAME`
  (repeatable single-figure filter); `--animations` / `--all` are unchanged
  and the clips still render sequentially.
- ECMA-418-2 chain: the per-lag Python loop of the unbiased ACF
  normalization (Formulae 27-29) is now column-vectorised, the Clause 6.2.3
  neighbour-band averaging accumulates without the stacked copy, the ACF
  normalization reuses the block-RMS energy array, and the roughness
  Clause 7.1.7 pchip
  interpolation runs all 53 bands in one call. Outputs are bit-identical
  (guarded by bitwise equivalence tests against retained reference loops and
  the golden baseline); on the 0.5 s bench signal `loudness_ecma` drops from
  2.78 s to 2.00 s, `tonality_ecma` from 2.74 s to 2.01 s and
  `roughness_ecma` from 0.24 s to 0.23 s. The remaining runtime is the
  standard-mandated 16384-point DFTs, which no bit-preserving reformulation
  (rfft, one-sided magnitudes, batched or alternative FFT backends) can
  reduce.
- ECAC Doc 29 `noise_contour` now evaluates the grid with one vectorised pass
  per flight-path segment instead of a per-point Python loop; numerically
  identical (guarded by the golden baseline and a scalar-equivalence test)
  and ~45x faster on small grids, several hundred times on production-size
  grids (30 000 points in ~0.2 s).
- The test suite now runs in parallel: `make test`, `make coverage` and the CI
  test job invoke `pytest -n auto` (pytest-xdist, added to the dev
  requirements) so the 3241 tests fan out across every CPU core. Each worker
  pins its numerical thread pools to a single thread
  (`OMP_NUM_THREADS=1` and the MKL/OpenBLAS/NumExpr/Accelerate equivalents) so
  the per-core workers do not oversubscribe the machine with nested BLAS
  pools. On a 12-core host the full suite drops from 508 s to 138 s wall-clock
  (about 3.7x); pytest-cov combines the per-worker coverage so the Codecov
  upload is unchanged (identical 96% line coverage, same 13914 statements).
  Two supporting test changes: the Annex C.1 Moore-Glasberg time-varying
  loudness checks share one memoised result per distinct tone (the phon and
  sone suites analysed the same signals independently), and the ECMA-418-2
  roughness peak/depth checks reuse the module calibration result instead of
  recomputing it - no oracle, tolerance or covered line changes. The pink-noise
  flatness test no longer writes a throwaway debug PNG to a fixed path (it
  raced under parallel workers and left an untracked file); its numerical
  assertion is untouched.

### Fixed
- The whole-body daily vibration exposure fiche labels its per-operation
  magnitude `a_w,max` per Directive 2002/44/EC Annex Part B point 1 (the
  highest frequency-weighted axis value `max(1,4*a_wx, 1,4*a_wy, a_wz)`)
  instead of presenting it as the ISO 2631-1 Eq. (10) vector total `a_v`, and
  a printed note states that basis (EN/ES). The measurement-chain diagram and
  the human-vibration guide (EN/ES) state the same Part B basis; the hand-arm
  side keeps the Part A vector total `a_hv`.
- The boxed exposure zone of the daily vibration exposure fiche is now derived
  from the same displayed-rounded comparisons as the assessment rows and the
  verdict, so an `A(8)` that prints exactly at a threshold (for example 4.997
  displaying as 5.00) can no longer show a boxed zone one step below its own
  Exceeded row.
- The ISO 10848 `Kij` fiche distinguishes an empty single-number mean caused
  by every in-range band being bracketed for poor modal overlap (M < 0.25)
  from a spectrum with no bands in the Annex A range (EN/ES).
- Spanish ISO 2631-5 outputs: the injury-probability plot title translates the
  subject sex ("hombre"/"mujer") and the fiche's clause references print
  "Fórmula (n)" instead of the untranslated "Formula (n)".
- `shaped_sweep_signal()` no longer returns a NaN or infinite crest factor
  when a very small `seconds` next to a dominant `start_delay` rounds the two
  edges of the constant-envelope window onto the same sample and leaves an
  empty core slice: it now falls back to the whole retained sweep in that
  degenerate case.
- The shaped-sweep spectrum plot no longer crashes when the Welch grid,
  resolved independently of the synthesis grid, leaves no bin inside a narrow
  `(f1, f2)` band on a short signal: the Welch magnitude now falls back to its
  overall positive-frequency maximum as the normalization reference so the plot
  still renders.
- The `regularized_inverse_filter()` result documents `max_gain_db` as the
  achieved peak-normalized out-of-band gain the code actually returns (the
  computation is unchanged and stays conformance-pinned), and its `plot()`
  return type is narrowed to a single `Axes`.
- The documentation figures now render every text run in the viewer's native
  sans-serif font: I normalise all `font-family` declarations in the generated
  SVGs to the generic `sans-serif`, so viewers without DejaVu Sans no longer
  fall back to a serif for the mathtext labels while the surrounding prose
  stays sans. Text remains selectable.
- The EBU R 128 programme-loudness fiche no longer passes the verdict on the
  obsolete blanket ±0.5 LU tolerance (the June 2014 V3 rule, superseded in
  the August 2020 V4 revision and absent from R 128-2023).
  `ProgramLoudnessResult.report()` now selects the tolerance explicitly via a
  `tolerance` keyword: the default `"qc"` applies the ±0.2 LU
  measurement-error allowance of R 128 item i) (loudness workflows such as
  Quality Control) and `"live"` applies the ±1.0 LU tolerance of item h),
  permitted only where the Target Level is not achievable practically; the
  fiche prints the applied rule and its R 128 item. A non-live programme at
  −23.5 LUFS, previously rendered PASS, now correctly fails the default rule.
- Fiche verdicts are now evaluated on the value rounded exactly as displayed,
  so the printed numbers can no longer contradict the pass/fail at a
  tolerance boundary: the programme-loudness delta is compared at the 0.1 LU
  display precision of EBU Tech 3341, the EPNL is determined once to one
  decimal place (as Annex 16 states it) before the level, margin and status
  are derived, and the ISO 532-1 loudness verdict compares the one-decimal
  displayed value. Tiny negative values no longer print as "-0.0".
- `effective_perceived_noise_level()` gains a `procedure` keyword
  (`"aeroplane"` default, `"helicopter"`) that plumbs the tone-correction
  start band of ICAO Annex 16 Vol I App. 2, 4.3.1 Step 1 through the public
  EPNL chain: helicopters and tilt-rotors start the slope analysis at the
  50 Hz band, so rotor tones in the 50-80 Hz bands are no longer silently
  outside the analysis when the spectrum is processed with the default
  aeroplane procedure.
- The ISO 717 fiche now declares the band set actually rated (an octave-band
  rating was captioned "One-third-octave", contradicting the clause 4.4
  statement requirement) and can name the reported single-number quantity via
  a `symbol` keyword on `report()` (e.g. `"DnT,w"`, `"L'nT,w"`), so a field
  measurement is no longer mislabelled with the laboratory `Rw` / `Ln,w`
  descriptor; spectrum-adaptation terms print a sign only when negative,
  matching the standard's own examples.
- The ISO 532-1 fiche now reports the items clause 7 makes mandatory: the
  method used (stationary, clause 5, or time-varying, clause 6), the sound
  field (`ZwickerLoudness` gains a `field` attribute set by the
  constructors), the loudness-versus-time function N(t) for time-varying
  sounds and the "maximum loudness Nmax" labelling of the reported maximum.
- `verify_filter_class()` / `filter_class_compliance()` now report when the
  verification is range-limited: the stop-band mask beyond each band's
  processing Nyquist cannot be exercised at the decimated rate (the
  `range_limited` flag and per-band `checked_to_omega` record it), and the
  IEC 61260-1 fiche qualifies its COMPLIES statement accordingly instead of
  asserting unqualified full-mask conformance. The fiche also labels bands
  with the nominal mid-band frequencies both editions identify filters by
  (125 Hz, not the exact 125.89.. Hz), cites the 1995 edition's own
  relative-attenuation definition instead of a 2014-only formula number, and
  rejects a `required_class` that does not exist in the verified edition
  (class 0 against a 2014 result previously rendered a meaningless FAIL).
- Spanish fiches (`language="es"`) now localise the embedded chart too: the
  fiche language is forwarded to the result's own `plot()`, so axis labels
  and legends render in Spanish instead of English.
- Fiche header grids reprint client-supplied metadata verbatim instead of
  display-rounding it (an area of 1.23 m² was printed as "1.2"), and the
  ISO 11654 fiche writes the shape indicator in the clause 5.3 style
  (`0.60(M)`, no space) with the 5.3 NOTE recommendation printed when an
  indicator applies.
- `LoudspeakerCharacteristics.minimum_impedance` now evaluates the lowest
  impedance modulus over the rated frequency range when
  `rated_frequency_range` is supplied, as IEC 60268-5 clause 16.1 requires
  ("the lowest value of the modulus of the impedance in the rated frequency
  range shall be not less than 80 % of the rated impedance"), falling back to
  the computed effective frequency range only when no rated range is stated.
  The property previously always scanned the effective range, which clause
  19.1 NOTE 2 warns may differ from the rated range (particularly for woofers
  and tweeters), so an impedance dip below 80 % of the rated impedance inside
  the rated range but outside the effective range went undetected.
- `vibration.wave_vibration_reduction_index` now implements Hopkins (2007)
  Eq. 5.116 exactly: `Kij = 10 lg(1/tau_ij) + 5 lg(fc_j/f_ref)` with the
  reference frequency `f_ref = 1000 Hz`, instead of the previous
  `5 lg(fc_j/fc_i)` correction term. The old form broke the required symmetry
  of the junction descriptor (`Kij = Kji`, guaranteed by the Eq. 5.7
  reciprocity of the angular-average transmission coefficients): an L-junction
  of 100 mm and 215 mm concrete plates returned 6.81 dB in one direction and
  8.09 dB in the other where the correct symmetric value is 2.97 dB. The
  function signature changed accordingly (it now takes the receiving plate's
  `critical_frequency_receiver` instead of the optional source/receiver pair),
  `junction_transmission` computes both plates' thin-plate critical frequencies
  (`fc = sqrt(12) c0^2 / (2 pi h cL)`, `c0 = 343 m/s`) and stores them on
  `JunctionTransmissionResult.critical_frequency1`/`critical_frequency2`, and
  `corner_reduction_index` uses the receiving plate's value.
- The ISO 4871 declared single-number values
  (`OperatingModeDeclaration.declared_sound_power_level` and
  `.declared_emission_pressure_level`) now round the sum `L + K` once to the
  nearest decibel, as clause 3.15 defines (`L_d = L + K`, the sum of the
  unrounded quantities rounded to the nearest decibel), instead of adding the
  separately rounded `L` and `K` of the dual-number form (clause 3.16). The
  previous behaviour could understate the declared value by 1 dB (for example
  `L_WA = 91.4`, `K_WA = 2.4` gave 93 dB instead of 94 dB) and thereby flip
  the clause 6.2 verification verdict at the boundary.
- `aircraft.load_anp_database` no longer interleaves distinct fixed-point
  profiles: the parser now keys each trajectory on the full ANP identity
  (aircraft, operation, profile identifier, stage length) instead of dropping
  `Profile_ID`, so aircraft shipping several profiles for the same operation
  and stage length (e.g. `CNA206`/`CNA20T` departures with `DEFAULT` and
  `3000LB` weight variants) load each profile whole instead of a physically
  impossible 18-point merge. `AnpDatabase.profile` and `AnpAircraft.profile`
  gained an optional `profile_id=` keyword; without it the `DEFAULT` profile is
  selected when present, a single available profile is used, and an ambiguous
  request raises listing the identifiers. Duplicate or non-consecutive point
  numbers within a profile now raise instead of silently corrupting the path.
- `aircraft.event_level` and `aircraft.noise_contour` apply the ECAC Doc 29
  Vol 2 §4.5.2 bank-angle sign to the correct observer side: the depression
  angle is now `φ = β + ε` for observers to starboard (right of the flight
  direction) and `φ = β − ε` for observers to port. The sign was inverted, so
  the lateral-directivity (engine-installation) correction of every banked
  segment was mirrored between the inside and outside of a turn.
- `noise_control.silencers.transmission_loss` had the four-pole prefactor
  inverted (`Z1/Zn` instead of `Zn/Z1`), overstating the transmission loss by
  `20 lg(S_out/S_in)` whenever the inlet and outlet port areas differed: a
  zero-length element between 0.01 and 0.02 m2 (a sudden expansion, classic
  `TL = 10 lg[(1+m)^2/(4m)] = 0.512 dB`) came out as 6.532 dB, and the TL of
  an unequal-port chamber was not reciprocal (11.34 vs -0.70 dB, a negative
  loss for a passive element). The formula now follows Munjal, *Acoustics of
  Ducts and Mufflers* 2e, Eq. (3.27), reproduces the sudden-expansion limit
  exactly in both directions and is reciprocal; regression tests pin both.
  The four shipped silencer builders call it with equal port areas, so their
  results are unchanged. Bies 5e Eq. (8.141) as printed also fails the
  sudden-expansion limit (1.938 dB) and is now registered in
  `docs/ERRATA.md`.
- `environmental.ground_effect`, `environmental.spherical_reflection_coefficient`,
  the ground-reflected paths of `environmental.barrier_insertion_loss` and the
  ground condition of `environmental.atmospheric_parabolic_equation` now
  conjugate the impedance obtained from the porous models of
  `phonometry.materials` (the `flow_resistivity=` path and any
  `PorousMediumResult`). The materials domain works in the `e^{+jωt}` time
  convention (`Im(Z) < 0` for a passive medium) while the Salomons formulas
  behind these functions require `e^{-iωt}` (`Im(Z) > 0`); the impedance used
  to cross that boundary unconjugated, so the phase of the spherical-wave
  reflection coefficient `Q` was wrong and the soft-ground interference dip
  almost vanished (Salomons Fig. D.3 geometry, grassland
  `σ = 200 kPa·s/m²`, `hs = hr = 2 m`, `r = 100 m`: the library gave a
  `-0.55 dB` minimum where the correct dip is `-12.7 dB` near `395 Hz`, now
  pinned by test and conformance oracle). User-supplied `impedance=` values are
  now documented as `e^{-iωt}` with `Im(Z) > 0` for a passive ground (the
  docstrings previously asserted the opposite sign), matching the convention of
  `aircraft.rotorcraft_noise.ground_effect_adjustment`.
- `environmental.atmospheric_parabolic_equation` adds the surface-wave term of
  the GFPE range step (the residue of the ground-reflection pole at
  `kz = -k0/Z`, third term of Salomons Eq. (H.49)), which is active for a
  passive finite-impedance ground; without it the homogeneous-atmosphere field
  drifted by up to about 1 dB from the Weyl-Van der Pol oracle once the
  impedance convention was corrected.
- `building.critical_frequency` (flanking, ISO 12354-1:2017 Formula (20)) dropped
  a spurious factor of pi that made the thin-plate critical frequency about 3.14
  times too low (for example roughly 670 Hz instead of about 2100 Hz for 6 mm
  glass). The value now matches the closed-form plate coincidence frequency
  `coincidence_frequency` to within the rounding of the 1.8 constant.
- Reverberation-time prediction no longer rejects absorption coefficients
  at or above 1 for every model with a blanket `[0, 1)` validator; each
  model now enforces its own mathematical domain. Sabine accepts measured
  ISO 354 coefficients at or above 1 (its linear absorption area stays
  finite), including the exact 1.0 of the ISO 11654 practical-coefficient
  cap, up to a unit-error guard at 2 that catches percentages passed
  where fractions are expected. Eyring accepts individual coefficients at
  or above 1 as long as the mean absorption entering `ln(1 - mean)` stays
  below 1, and Millington-Sette keeps the strict per-surface requirement
  (every coefficient below 1) that its per-surface logarithm demands;
  Fitzroy and Arau-Puchades keep requiring each wall-pair mean below 1,
  since their inputs enter the axial logarithm directly. NaN inputs, which
  the old range comparisons silently let through both as coefficients and
  as `air_attenuation`, are now rejected with explicit finiteness checks.
- Documentation site rendering on phones: wide parameter tables (4+
  columns with a long-text notes column) no longer crush every column to a
  few characters per line with enormously tall cells; on narrow screens
  their cells keep a readable minimum width (16rem for the trailing notes
  column) and the table scrolls horizontally inside Starlight's scroll
  container instead (new `site/src/styles/theme-tables.css`, desktop
  rendering unchanged); these wide tables also get `tabindex="0"` and a
  visible focus outline so the scroll container stays keyboard-reachable
  on Safari/WebKit, which unlike Chrome and Firefox does not focus
  scrollable regions by default. Figure widths on phones now cover the whole
  authored tier inventory with a generic selector: every
  `<img style="width:NN%">` and video spans the full reading column on
  screens up to 50rem, where tiers such as 60/70/72/75/78/82/86/90/94/96%
  previously kept wasted side margins and left axis labels illegible.
- G-weighting (ISO 7196) digital design is now sample-rate aware: at the low
  sample rates common for infrasound recordings, 315 Hz approaches Nyquist
  and the un-prewarped bilinear design warped the upper response; the design
  now oversamples toward 48 kHz so the response at 315 Hz stays within a few
  hundredths of a dB of the 48 kHz design at any rate (at 48 kHz and above
  the design is unchanged).
- STI analysis filter bank is now zero-phase (forward-backward filtering):
  the single-pass bank failed two normative verification criteria of
  IEC 60268-16:2020 on the certified test bench - the C.4.2 filter-slope
  test (an unmodulated tone one octave below the observed band, 41 dB
  louder, leaked with only ~31 dB attenuation and dragged the measured m
  down to ~0.1 against the m ≥ 0.5 criterion) and the A.3.1.2
  phase-distortion limit (STI bias reached -0.020 at TI = 0.9 against the
  < 0.01 criterion). Zero-phase filtering removes the phase bias by
  construction and doubles the effective skirt attenuation to ~63 dB one
  octave out; all 49 certified bench signals now pass (worst slope-test
  m = 0.937, worst edge-carrier bias -0.0029). STI values on ordinary
  signals of the recommended >= 15 s duration shift by at most ~0.003
  (larger only below the minimum-duration warning threshold; the
  sti_vs_t60 figures are regenerated accordingly).
- `stipa` no longer raises when an octave band of the recording carries no
  energy: dead bands read m = 0 (TI = 0, the worst-case reading of a real
  meter) under an `STIWarning`, so component-level verification signals
  that deliberately occupy only some bands (IEC 60268-16 C.4.2) remain
  measurable.
- DIN 45681 / ISO PAS 20065 single-line tones: the tone level of a K = 1 run
  is the line level itself (Formula (7)); the Hanning bandwidth correction
  applies only to K > 1 sums (Formula (8)). The unconditional -1.76 dB
  understated every single-line audibility and could flip weak
  near-bin-centred tones to inaudible.
- `verify_weighting_class` and the conformance report's A/C branch evaluate
  the SOS at the exact base-10 frequencies behind the Table 3 nominal labels
  (Table 3 NOTE; IEC 61672-3 13.3), removing a pairing bias of up to
  0.27 dB; `verify_filter_class` evaluates the Table 1 breakpoints exactly
  with `sosfreqz` instead of interpolating off the grid (the 16-point floor
  now reproduces the dense-grid verdict).
- IEC 61400-11 tone classification anchors the 10 dB cut, the reported tone
  frequency and the Formula 34 criterion to the highest classified tone
  line (9.5.3/9.5.4), not the probed candidate; truncated critical bands
  warn and candidates below 20 Hz are rejected.
- ISO 1996-2 residual correction: with a margin of 3 dB or less no
  correction is allowed and the uncorrected level is the reportable upper
  bound (the previous wording inverted the bound);
  `gaussian_residual_level` rejects inverted percentile orderings.
- ISO 9613-2 `atmospheric_absorption` evaluates alpha at the exact base-10
  midbands (the Table 2 convention; ~1.3 % high at 8 kHz before); grazing
  barrier geometry (z = 0) now yields Dz = 10 lg 3 instead of 0.
- GUM `combine_uncertainty`: a correlated budget with finite input degrees
  of freedom carries undefined effective dof (the GUM defines no correlated
  Welch-Satterthwaite form; r = 0.999 with nu = 5 previously produced
  k95 ~ 2e151) and `expanded()` then requires an explicit coverage factor;
  the finite-difference step is the input uncertainty with a 64-ULP floor,
  preserving locality for large-magnitude inputs while a tiny uncertainty
  on a large value no longer underflows to uc = 0; `monte_carlo` rejects
  trials < 2.
- NT ACOU 112: level rises with onset rates at or below 10 dB/s no longer
  produce a KI adjustment (clauses 4.5/8).
- `sensitivity()` rejects non-finite reference samples (a NaN propagated
  silently to a NaN calibration factor); docstring thresholds aligned with
  IEC 60942:2017 Table 2 and the plain-bilinear weighting class notes with
  the measured behaviour (class 1 holds at 44.1/48 kHz, degrades at
  fs <= 32 kHz).
- SII (ANSI S3.5-1997): the equivalent disturbance spectrum level is the
  clause 5.6 maximum of the equivalent masking and internal noise levels,
  not their energy sum; the index for a hearing-impaired listener in
  moderate noise was underestimated by up to 0.042 (0.1841 vs the
  standard's 0.2185 for normal speech in flat 30 dB noise with a flat
  40 dB loss). Confirmed against the official worksheet (=MAX in every
  band) and the R CRAN worked example.
- IEC 60268-3 intermodulation reworked to the clause-exact quantities:
  `modulation_distortion` reports the per-order arithmetic sideband sums
  over the f2 output (14.12.7.2 g-h) instead of one combined RMS;
  `difference_frequency_distortion` references U_2,ref = 2 U_2,f2 and sums
  the third-order products arithmetically (14.12.8.1) instead of halving
  the reference (+6 dB on d2, +3 dB on d3); and
  `total_difference_frequency_distortion` implements 14.12.10.1 directly
  (only the two in-band products over the tone-amplitude sum, standard
  8 kHz / 11.95 kHz tones as defaults) instead of sqrt(d2^2 + d3^2).
- Intermodulation product search windows no longer swallow neighbouring
  components: octave-spaced clean tones read 0 instead of d2 = 1.0, DC
  offsets no longer leak into d3, out-of-band products clamp to
  (0, Nyquist), and the two TDFD products can no longer double-count.
- THD+N/SINAD measured noise over the full Nyquist band: at fs = 192 kHz
  white noise read +7 dB versus the AES17 band-limited value and a DC
  offset was counted as noise; both now pass through the AES17
  measurement-bandwidth chain by default.
- The AES17 standard notch was designed at the nominal Q but applied
  zero-phase (filtfilt squares the response), so the applied quality
  factor was 0.644x nominal (a requested 2.0 acted as 1.29; requests below
  ~1.87 silently fell outside the AES17 [1.2, 3] range). The design Q is
  now compensated by sqrt(1 + sqrt(2)) so the applied response has the
  requested quality factor.
- `thd` returned 0.0 when no harmonic of the fundamental fitted below
  Nyquist (for example a 20 kHz fundamental at fs = 48 kHz); it now raises,
  and captures shorter than 64 samples are rejected.
- THD/SINAD documentation labelled both THD conventions as the
  IEC 60268-3 14.12.2-3 quantity and cited AES17 for SINAD; the R
  convention is now identified as the 14.12.3.2 formula and SINAD as
  derived from the AES17 THD+N (AES17 does not define SINAD).
- Psychoacoustic annoyance combined the weightings as
  N5*sqrt(1 + wS^2 + wFR^2) where Fastl & Zwicker Eq. (16.2) prints
  PA = N5*(1 + sqrt(wS^2 + wFR^2)); every PA with a nonzero
  sharpness/fluctuation/roughness contribution was 13-29 % low, and the
  worked reference value had been hand-computed with the same wrong form.
  The worked tuple now anchors PA = 37.0478.
- ECMA-418-2 roughness omitted the mandatory Clause 5.1.2 5 ms fade-in and
  its calibration signal was synthesized with the carrier (not the overall
  signal) at 60 dB SPL. With both corrected the chain reproduces the
  Clause 7 reference to 0.99990 asper with the tabulated c_R; the former
  "+7,35 % clean-room methodology variance" narrative was wrong and is
  removed everywhere.
- ECMA-418-2 loudness skipped the cross-block-size-group ACF recomputation
  of Clause 6.2.3 (tonal content near the block-size boundaries was
  mis-stated by up to -9.5 %); loudness and tonality now share one full
  Clause 6.2.3 tonal/noise split and report identical N'_tonal. The 1 kHz /
  40 dB calibration computes 0.9845 sone_HMS with the verbatim c_N; the
  residual's origin is documented in the module. The common time grid is
  sized from the 1024-sample stage (no more trailing edge-held samples) and
  the tonality band-range arguments are validated per Formulae 56/57.
- Fluctuation strength transcribed the misprinted Bark constant 0.76e-4 from
  Osses 2016 Eq. (3); the Zwicker-Terhardt formula and the paper's own
  anchors require 0.76e-3. The 47 filter centres now span 50 Hz-13.2 kHz
  (was 491 Hz-20 kHz with 12 duplicate edge bands) and carrier-frequency
  behaviour matches F&Z Fig. 10.5 (C_FS = 0.279, near the paper's 0.2490).
- ISO 532-1 Annex B validation tests had silently skipped since the test
  tree reorganization (broken relative fixtures path behind a skip guard);
  the path is fixed and an in-repo presence assertion prevents a recurrence.
- DIN 45692 Aures/von Bismarck sharpness variants used self-derived
  normalization constants where Formulas (B.1)/(B.2) print the literal
  k = 0.11 (every Aures result was +4.2 % against the published formula);
  the reference sound now lands near, not exactly at, 1 acum
  (0.96/1.02 acum) and is asserted non-circularly.
- ISO 532-1 filterbank tables were mislabelled (Table A.1 is the reference
  section; the per-band deviations and gains are Table A.2), and the
  sone-to-phon mapping documents the reference-program provenance of its
  exact 10/lg 2 factor and 3 phon floor.
- Underwater Francois-Garrison absorption used the Medwin & Clay textbook
  transcription of the boric-acid factor (8.68/c); the original paper prints
  8.86/c and only that value reproduces the paper's own Table IV (the
  transcription biased boric-dominated bands at 0.6-30 kHz by up to 1.7 %).
- ISO 10846-3 indirect method returned out-of-validity results silently:
  `transfer_stiffness_indirect` now computes the per-band transmissibility
  magnitude and emits a `PhonometryWarning` where |T| > 0.1 (Inequality (2):
  DeltaL1,2 < 20 dB, outside the 1 dB / 12 % accuracy of Formula (1)),
  exposes the limit as `TRANSMISSIBILITY_LIMIT`, and documents the
  blocking-mass rigidity criterion 10 lg(m2,eff^2/m2^2) <= 1 dB
  (Inequality (3)) with the Formula (4) effective-mass measurement.
- SDOF clause attributions for ISO 7626-1: the closed-form resonator
  (H = 1/(k - w^2 m + jwc), peak mobility 1/c) was cited as "Annex A", which
  covers matrix impedance/mobility relations; module, tests, docs and
  conformance now cite it as closed form consistent with the Table 1 / 3.1.2
  definitions, and the mobility definition citation is corrected from 3.1 to
  3.1.2.
- Zero-denominator edges in the vibration FRF modules raise an explicit
  ValueError instead of propagating inf/NaN: `transfer_stiffness_direct`
  with a zero input displacement, `transfer_stiffness_level` of a zero
  magnitude, `loss_factor` of a purely imaginary stiffness, and
  `convert_frf` of a zero value through a force-per-motion reciprocal.
- Documentation: `convert_frf`/`MobilityResult.to` reciprocals are the free
  quantities of ISO 7626-1 3.1.4 (blocked matrix quantities do not invert
  element-wise; Table 1 names F/a the effective mass), the ISO 2631-5 input
  record must be conditioned (DC-removed) since the seat-to-spine transfer
  is unity at 0 Hz, and `weighted_acceleration` notes that ISO tables
  tabulate at true one-third-octave centres 10^(n/10), not nominal labels.
- ISO 10848 octave-band single-number Kij averaged the wrong range: the
  one-third-octave 200-1250 Hz mask was reused on octave centres, dropping
  the 125 Hz octave (a +0.5 dB bias per dB/octave of Kij slope); octave
  results now average 125-1000 Hz per Annex A, and `octave_bands()` validates
  that the input groups into whole octave triples.
- EN 12354-2 Formula (3) standardization used the Annex E.3 rounding
  10 lg(V/30); `standardized_impact_level` now applies the exact
  10 lg(0.032 V) form (the E.3 rounding stays documented), removing a
  constant -0.18 dB bias.
- `flanking_element` never applied the mandatory Kij,min floor of EN 12354-1
  Clause 4.4.2 / Formula (29); passing the flanking-element area now clamps
  each path automatically.
- EN 12354-4 `radiated_sound_power` no longer caps R' at 40 dB by default:
  the cap is an Annex G worked-example footnote, not part of Formula (2)/(3)
  (pass `r_prime_cap=40.0` to reproduce Annex G).
- `equivalent_impact_level` warns outside the 100-600 kg/m2 envelope of the
  EN 12354-2 Annex B relation; `structure_borne_power_level` validates the
  loss factor; the EN 12354-5 coupling terms validate source/receiver
  mobilities instead of silently returning NaN/inf;
  `single_number_uncertainty_uncorrelated` validates finiteness of both
  inputs.
- Documentation corrections: the EN 15657 Formula (14) level is the
  reception-plate injected power (not the characteristic source level; the
  EN 12354-5 chain needs the Formula (15)/(17) conversion), the EN 12354-4
  Annex E (E.2a)/(E.2b) branches do not "meet within rounding" (about
  -0.7 dB step for a square side), the `modal_overlap_factor` docstring no
  longer claims an exclusion the code did not apply, and
  `materials/dynamic_stiffness` no longer points to ISO 16251-1 (whose scope
  excludes floating floors).
#### Previously in Unreleased
- Underwater Wenz wind noise was referenced to the historical 20 µPa
  (0.0002 dyn/cm²) pressure while labelled dB re 1 µPa: every wind spectrum
  level (and the ambient composite) was 26.02 dB low and the wind/thermal
  crossover appeared at ~12 kHz instead of ~63 kHz. The rule-of-fives anchor
  is now 25 + 20·lg(20) = 51.02 dB re 1 µPa²/Hz at 1 kHz / 5 kn, matching the
  published Wenz chart; slopes unchanged, figures regenerated.
- Underwater `normal_modes` derives its default depth grid from the physics,
  restricts the eigensolve to the propagating band, discards eigenvalues
  inside the finite-difference error band about cutoff (previously a spurious
  extra mode could appear at under-resolved settings) and warns when a
  retained near-cutoff mode needs a finer grid.
- Underwater `ray_trace` evaluates the sound-speed gradient exactly per
  profile segment instead of smoothing kinks through an interpolated fine
  grid (turning-depth errors of metres on thermocline profiles).
- Underwater documentation accuracy: ISO 17208-2 uncertainty band edges and
  the standard's 16-20 kHz gap, Ainslie-McColm ~10 % agreement caveat at
  domain corners, the inherent Francois-Garrison A3 step at 20 °C, published
  validity domains of the sound-speed equations, wind-speed validity of the
  Wenz law, the paraxial (~±15-20°) validity of the standard PE, and stale
  cross-references; `sound_speed_profile` now evaluates in a single
  vectorised pass.
- ECAC Doc 32 rotorcraft: hemisphere gap-fill now fills the grid first and
  interpolates over all four corners (Eq. 14/15 before Eq. 13), so cells with
  some missing corners keep their measured corners instead of snapping to the
  single nearest bin; nearest-bin ties are compared through dot products
  (well-conditioned near zero angular distance); single-row/column grids are
  handled explicitly; the low-band advisory warning is no longer emitted for
  the standard 10-40 Hz NORAH bands; and the atmospheric docstring states the
  pure-tone choice and its deviation from the guidance's SAE band mapping
  (up to 2.2 dB/km at 8-10 kHz) instead of overclaiming Table 4.
- ECAC Doc 29: behind takeoff ground-roll segments the lateral attenuation and
  installation effect now use the §4.5.5 nearest-end geometry (previously the
  track perpendicular, which zeroed both terms on the extended centreline and
  overpredicted behind-the-runway levels by up to about 10 dB); runway segments
  use the Eq. 4-13b average speed (V = 0 start-of-roll waypoints are now
  accepted); the exposure elevation angle on inclined segments follows the
  equivalent-level-path convention (Fig. 4-6); maximum-level metrics use the
  nearest-end lateral geometry behind/ahead; NPD lookups clamp to the
  recommended 30 m floor (also fixes a crash for receivers exactly under the
  path). Validated against seven branch-covering receptor events of the ECAC
  Doc 29 Vol 3 Part 1 reference workbook.

## [3.2.0] - 2026-07-13

### Added

- Twelve domain namespaces: `phonometry.metrology`, `.psychoacoustics`,
  `.hearing`, `.emission`, `.room`, `.materials`, `.building`, `.vibration`,
  `.environmental`, `.aircraft`, `.underwater` and `.electroacoustics`, each a
  curated subpackage usable as `from phonometry import aircraft as air`. The
  flat top-level API is unchanged and remains the primary surface.

### Changed

- The internal package layout is reorganized into the domain subpackages
  above; every pre-3.2 flat module path (for example `phonometry.insulation`,
  `phonometry.underwater_acoustics`) keeps importing for one deprecation
  cycle and warns on attribute access. They are removed in 4.0.

### Deprecated

- The pre-3.2 flat module paths (see Changed). Pickles created with 3.2
  reference the new module paths and will not unpickle under 3.1.

## [3.1.0] - 2026-07-13

### Added

- `air_attenuation()` and `air_attenuation_m()` (with the
  `AtmosphericAbsorptionWarning`): pure-tone atmospheric absorption coefficient
  α per ISO 9613-1:1993 (Eq. 3–5) from frequency, temperature, humidity and
  pressure; reproduces Table 1 to under 0.4 % and exposes the ISO 354 power
  attenuation coefficient m = α/(10 lg e). `exact_midband=True` snaps onto the
  Table 1 midbands.
- ISO 9613-2:1996 outdoor sound propagation: `outdoor_propagation_attenuation()`
  and `predicted_receiver_level()` with the `OutdoorAttenuation` per-term
  breakdown, plus the individual terms `geometric_divergence()`,
  `atmospheric_absorption()`, `ground_attenuation()` (general 7.3.1),
  `ground_attenuation_alternative()` / `directivity_omega()` (alternative 7.3.2),
  `barrier_attenuation()` with the `Barrier` geometry dataclass, and
  `meteorological_correction()`. `DEFAULT_FREQUENCIES` gives the nominal octave
  bands.
- `task_based_exposure()`, `job_based_exposure()` and `full_day_exposure()`
  (with `Task`, `ExposureResult` and `OccupationalExposureWarning`): ISO 9612:2009 daily
  noise exposure LEX,8h by the three measurement strategies and the normative
  Annex C uncertainty budget (k = 1.65 one-sided 95 %, the C.6 I(I−1) vs
  C.12 N−1 sampling asymmetry, Table C.4 and the LEX,8h + U upper limit); the
  Annex D/E/F worked examples reproduce to the standard's printed precision.
- Documentation: new **Outdoor Sound Propagation** guide (ISO 9613-1/2, EN + ES),
  an **ISO 9612 occupational exposure** section in the Levels guide, theory and
  API-reference sections, four new figures each (air absorption α(f), the
  per-term attenuation breakdown and the exposure-uncertainty example) and the
  source–barrier–receiver geometry diagram. Conformance report adds seven
  ISO 9613-2 / ISO 9612 checks (41 total).

- `loudness_moore_glasberg()`, `loudness_moore_glasberg_from_spectrum()` and
  `loudness_moore_glasberg_from_third_octave()` with the `MooreGlasbergLoudness`
  result and its `.plot()`: stationary Moore-Glasberg loudness per
  ISO 532-2:2017 (level-dependent roex excitation pattern on the ERB-number/Cam
  scale, compressive specific loudness and binaural inhibition), anchored so a
  1 kHz / 40 dB SPL tone is 1.000 sone.
- `loudness_moore_glasberg_time()` and `MooreGlasbergTimeVaryingLoudness` (with
  `.plot()`): time-varying Moore-Glasberg-Schlittenlacher loudness per
  ISO 532-3:2023: the short-term S′(t) and long-term S″(t) loudness traces, the
  peak long-term loudness N_max and percentile long-term loudness.
- `loudness_ecma()` and `EcmaLoudness` (with `.plot()`): Sottek Hearing Model
  loudness per ECMA-418-2:2025 (sone_HMS) on the 53-band Bark_HMS auditory
  front-end; a 1 kHz / 40 dB SPL tone calibrates to ≈ 1 sone_HMS.
- `tonality_ecma()` and `EcmaTonality` (with `.plot()`): ECMA-418-2:2025
  tonality (tu_HMS) from the autocorrelation of the band signal, with the
  time-dependent tonality T(l), the average specific tonality T′(z) and the
  per-band tonal frequency; a 1 kHz / 40 dB tone calibrates to ≈ 1 tu_HMS.
- `roughness_ecma()` and `EcmaRoughness` (with `.plot()`): ECMA-418-2:2025
  roughness (asper), a new capability, from the band-envelope modulation
  analysis; the reference 1 kHz carrier 100 %-AM at 70 Hz, 60 dB SPL calibrates
  to ≈ 1 asper.

- One-line canonical `.plot()` method on every public result object
  (`ZwickerLoudness`, `STIResult`, `RoomAcousticsResult`, `DecayCurve`,
  `WeightedRatingResult`, `ImpactRatingResult`, `SoundPowerResult`,
  `ReverberationSoundPowerResult`, `SoundPowerIntensityResult` and
  `IntensityResult`), reproducing each result's documentation figure in a
  single call (`res.plot()`). matplotlib stays a soft dependency: importing
  and computing work without it, and `.plot()` raises a clear `ImportError`
  with `pip install "phonometry[plot]"` guidance when it is missing. The
  renderers create their own figure when `ax` is `None`, always return the
  Matplotlib `Axes` (an array for multi-panel figures) and never call
  `plt.show()`, so they compose into larger layouts. To feed those
  figures, `WeightedRatingResult` and `ImpactRatingResult` now also carry
  `band_centers`, `measured` and `shifted_reference`, exposing the ISO 717
  measured curve and shifted reference behind each single-number rating.
- `sweep_signal()`, `inverse_filter()`, `impulse_response()`, `mls_signal()`
  and `mls_impulse_response()`: deterministic-excitation impulse-response
  acquisition per ISO 18233:2006 (exponential sine sweep with spectral and
  Farina deconvolution, maximum-length sequences), verified by recovering
  known impulse responses at the correct sample lags.
- `decay_curve()`, `room_parameters()` and `RoomAcousticsResult`: room
  acoustic parameters per ISO 3382-1:2009 / 3382-2:2008 (Schroeder backward
  integration with noise truncation and tail compensation; EDT/T20/T30,
  C50/C80, D50, Ts with dynamic-range validity flags and curvature),
  verified against the exponential-decay closed forms within their JNDs.
- `open_plan_metrics()` and `OpenPlanResult`: open-plan-office spatial
  speech metrics per ISO 3382-3:2012 (spatial decay rate D2,S and Lp,A,S,4m
  from the log-distance regression, distraction distance rD and privacy
  distance rP from the STI-vs-distance line).
- `airborne_insulation()`, `weighted_rating()`, `energy_average_level()`
  and the `AirborneInsulationResult` / `WeightedRatingResult` dataclasses:
  field airborne sound insulation per ISO 16283-1:2014 (D, DnT, R') and
  single-number weighted ratings with C/Ctr per ISO 717-1 (reference-curve
  method), verified against the ISO 717-1 Annex C worked example.
- `impact_insulation()`, `weighted_impact_rating()` and the
  `ImpactInsulationResult` / `ImpactRatingResult` dataclasses: field impact
  sound insulation per ISO 16283-2 (standardized L'nT and normalized L'n from
  the tapping-machine impact level) and single-number weighted impact ratings
  with the CI adaptation term per ISO 717-2 (reference-curve method, octave
  −5 dB rule), verified against the ISO 717-2 Annex C examples (Ln,w = 79,
  CI = −11; octave 54, CI = 0).
- `facade_insulation()` and `FacadeInsulationResult` (with `.plot()`): field
  façade sound insulation per ISO 16283-3:2016: the level difference D2m from
  the level 2 m in front of the façade, its standardized D2m,nT and normalized
  D2m,n forms, and the apparent element-method sound reduction index R′45°
  (loudspeaker, −1.5 dB) / R′tr,s (road traffic, −3 dB), rated to a single
  number with the ISO 717-1 airborne engine.
- `lab_airborne_insulation()`, `lab_impact_insulation()`,
  `background_correction()` and the `LabAirborneInsulationResult` /
  `LabImpactInsulationResult` dataclasses (with `.plot()`) plus the
  `LabInsulationWarning`: laboratory sound insulation per ISO 10140: the direct
  sound reduction index R (Part 2) and normalized impact level Ln (Part 3) with
  the Sabine absorption area A = 0.16 V/T (Part 4), background-noise correction
  with the 6/15 dB limit-of-measurement rule, and single-number ratings via the
  reused ISO 717-1/2 engines.
- `predicted_airborne_insulation()`, `predicted_impact_insulation()`,
  `junction_vibration_reduction()`, `junction_min_vibration_reduction()`,
  `flanking_path()`, `flanking_element()`, `combine_linings()`,
  `equivalent_impact_level()`, `impact_flanking_correction()`,
  `standardized_impact_level()` and the `AirbornePredictionResult` /
  `ImpactPredictionResult` / `FlankingPath` / `PathContribution` dataclasses:
  building acoustic performance prediction per EN 12354-1/-2:2000 (simplified
  single-number model): the apparent R′w from the direct path and the twelve
  flanking paths of four elements (Ff/Df/Fd each) with the Annex E junction
  vibration reduction index Kij and the Kij,min
  floor, and the apparent L′n,w from the bare-floor equivalent level, covering
  improvement and Table 1 flanking correction. Verified against the EN 12354-1
  Annex H.3 (R′w = 52 dB) and EN 12354-2 Annex E.3 (L′n,w = 45 dB) worked
  examples.
- `band_uncertainty()`, `single_number_uncertainty()`,
  `single_number_uncertainty_uncorrelated()`,
  `maximum_repeatability_standard_deviation()`, `coverage_factor()`,
  `expanded_uncertainty()`, `uncertain_value()`, `combine_uncertainties()`,
  `prediction_input_uncertainty()`, `reduce_by_independent_measurements()`,
  `satisfies_lower_requirement()`, `satisfies_upper_requirement()`, the
  `BandUncertainty` / `UncertainValue` dataclasses and the `COVERAGE_FACTORS`
  mapping: measurement uncertainty in building acoustics per ISO 12999-1:2020:
  the tabulated standard uncertainties for the three measurement situations
  (A/B/C, Tables 1–7 and Annex D), the expanded uncertainty U = k·u with the
  Table 8 coverage factors, and the combination, reduction and conformity rules
  (Annexes A/B/C, one-sided and two-sided).
- `absorption_area()`, `absorption_coefficient()`, `attenuation_from_alpha()`
  and `AbsorptionWarning`: sound absorption in a reverberation room per
  ISO 354:2003 (equivalent absorption area from the empty and with-specimen
  reverberation times via Sabine's equation with the air-attenuation term, and
  the plane-absorber coefficient αs, left unclamped per Clause 3.7), with
  room-volume and sample-area qualification advisories.
- `sound_power_pressure()`, `measurement_positions()`,
  `background_noise_correction()`, `environmental_correction()` and
  `SoundPowerResult` / `SoundPowerWarning`: sound power level from surface
  sound pressure per ISO 3744:2010 (engineering) and ISO 3746:2010 (survey):
  hemisphere and box measurement surfaces, background (K1) and environmental
  (K2) corrections, A-weighted total, directivity index and expanded
  uncertainty.
- `sound_power_reverberation()`, `sound_power_comparison()` and
  `ReverberationSoundPowerResult`: precision-grade sound power in a
  reverberation room per ISO 3741:2010 (direct method with Sabine absorption
  area, Waterhouse boundary correction and C1/C2 meteorological corrections;
  comparison method against a reference sound source), with room-qualification
  advisories.
- `sound_power_intensity()` and `SoundPowerIntensityResult`: sound power by
  sound-intensity scanning per ISO 9614-2:1996 (partial powers over the
  measurement surface, FpI and F+/− field indicators, per-segment
  repeatability and the per-band achieved engineering/survey grade).
- `loudness_zwicker()` / `loudness_zwicker_from_spectrum()`: Zwicker
  loudness per ISO 532-1:2017 (stationary and time-varying), a clean-room
  port of the normative reference program with the full Annex B validation
  set in CI (25 test cases, per-sample tolerance bands).
- `sharpness_din()`: sharpness in acum per DIN 45692:2009 with the Aures
  and von Bismarck variants, verified against the Table A.2 targets.
- `sti_from_impulse_response()`, `stipa()` and `stipa_signal()`: Speech
  Transmission Index per IEC 60268-16 Ed. 5 (indirect and direct STIPA
  methods, Ed. 5 male spectrum, Annex F ratings), verified against the
  standard's weighting-pair and m-mapping vectors and the Schroeder
  closed form.
- `sound_intensity()`, `field_indicators()`, `dynamic_capability_index()`:
  two-microphone p-p sound intensity per IEC 61043 (cross-spectral
  estimator, finite-difference bias correction validated against Table 3)
  with the ISO 9614-1 Annex A field indicators.
- `weighting_filter(..., curve="G")`: G frequency weighting for infrasound
  (ISO 7196:1995), verified against every Table 2 nominal response value.
- `equal_loudness_contour()`, `loudness_level()`, `hearing_threshold()`:
  ISO 226:2023 normal equal-loudness-level contours (Formulae 1-2, Table 1),
  verified against the Annex B tables.
- `tone_to_noise_ratio()` and `prominence_ratio()`: prominent discrete tone
  assessment per ECMA-418-1:2024 (clauses 10-12), including proximate-tone
  combination and the low-frequency truncated band.
- `lden()`, `ldn()`, `composite_rating_level()`: environmental noise
  descriptors per ISO 1996-1:2016 (3.6.4/3.6.5 and clause 6.5).
- `calculate_sensitivity(..., narrowband=True)`: opt-in coherent
  single-frequency (Goertzel) tone estimator that locks to the calibrator
  tone near `frequency` and rejects broadband hum/noise in the reference
  take, which otherwise inflates the RMS and biases the sensitivity by
  `-10*lg(1 + 1/SNR)` (about -0.42 dB at 10 dB SNR). The default keeps the
  legacy broadband-RMS behaviour.
- `decay_curve(..., zero_phase=...)` and `room_parameters(..., zero_phase=...)`:
  optional forward-backward (time-reversed) octave filtering permitted by
  ISO 3382-2:2008 Clause 7.3 NOTE (relaxing B*T > 16 to B*T > 4). It removes
  the octave filter's group delay before the backward integration, roughly
  halving the 125 Hz short-decay T30 bias. Default off (causal).
- `sound_intensity(..., bias_correct=True)`: optional per-bin
  finite-difference correction `(k*dr)/sin(k*dr)` (IEC 61043:1994, 7.3)
  applied to the band and broadband intensity totals so they no longer
  under-read toward `max_valid_frequency`. Default off (legacy totals).
- **STIPA (IEC 60268-16):** `stipa()` now emits a `UserWarning` for
  recordings shorter than the recommended 15 s, where the recovered
  modulation depths (and STI) are biased low.
- `tone_to_noise_ratio()` / `prominence_ratio()` (ECMA-418-1) now warn when
  the FFT resolution is too coarse to resolve the tone band (fewer than
  ~3 bins across the 15 % tone half-width), which biases TNR/PR at low
  frequencies.
- `mls_impulse_response()` (ISO 18233) now warns when the recovered impulse
  response still carries energy at the end of the MLS period, the symptom of
  an impulse response longer than one period aliasing circularly (choose a
  higher MLS order).
- `practical_absorption_coefficient()`, `weighted_absorption()` and
  `absorption_class()`: practical sound-absorption coefficient and the weighted
  rating αw with shape indicators (L/M/H) and class A–E per ISO 11654:1997.
- Impedance-tube absorption, surface impedance and transmission loss
  (`impedance_tube` module) per ISO 10534-1/-2:1998 (standing-wave and
  transfer-function methods) and the four-microphone transmission-loss method of
  ASTM E2611, with the ISO/ASTM speed-of-sound and air-density models.
- `airflow_resistance()`, `specific_airflow_resistance()`, `airflow_resistivity()`
  and `static_airflow_resistance()`: airflow resistance of porous materials by
  the steady (ISO 9053-1:2018) and alternating (ISO 9053-2:2020) methods.
- `random_incidence_absorption()`, `specular_absorption_coefficient()`,
  `directional_diffusion()` and the ISO 17497-1/-2 scattering/diffusion
  coefficients: scattering and diffusion of surfaces (ISO 17497-1:2004 random-
  incidence scattering, ISO 17497-2:2012 directional diffusion).
- In-situ road-surface absorption (`road_absorption` module) per
  ISO 13472-1/-2 (extended surface and Adrienne temporal-windowing methods) with
  the geometric-spreading and reflection-factor machinery.
- Precision sound power in an anechoic/hemi-anechoic room (ISO 3745:2012) and by
  discrete-point intensity scanning (ISO 9614-3:2002).
- Human vibration exposure (`human_vibration` module) per ISO 8041-1:2017 /
  ISO 2631-1:1997 (whole-body) and ISO 5349-1:2001 (hand-arm): the frequency
  weightings, running RMS/MTVV, vibration dose value (VDV), motion-sickness dose,
  daily exposure A(8), HAV daily exposure and lifetime VWF, and the
  Directive 2002/44/EC action/limit-value assessment.
- `spinal_response()`, `acceleration_dose()`, `daily_dose()` and `daily_dose_multi()`
  (`multiple_shock_vibration` module): adverse health effect of multiple shocks
  on the lumbar spine per ISO 2631-5:2018 (seat-to-spine models, the Se dose and
  daily equivalent static compressive stress Sed).
- `verify_weighting_class()`: frequency-weighting (A/C/Z) conformance to the
  IEC 61672-1:2013 Table 3 class-1/2 acceptance limits.
- `verify_filter_class()`: one-third-octave and octave band-filter conformance
  to IEC 61260-1:2014 / ANSI S1.11-2004, including class 0.
- `speech_intelligibility_index()` and `standard_speech_spectrum()`: the Speech
  Intelligibility Index per ANSI S3.5-1997 (critical-band, one-third-octave and
  octave procedures) with the standard normal/raised/loud/shout vocal-effort
  speech spectra.
- `noise_criterion()` / `room_criterion()`: NC and RC Mark II room-noise ratings
  per ANSI/ASA S12.2-2019.
- `age_threshold()` and `reference_threshold()`: age-associated hearing threshold
  (median and percentiles) per ISO 7029:2017 with the ISO 389-7:2019 free/diffuse-
  field reference threshold of hearing.
- `nipts()` and `htlan()`: noise-induced permanent threshold shift and the
  hearing threshold level associated with age and noise per ISO 1999:2013.
- Measurement uncertainty (`uncertainty` module): `rectangular()`, `triangular()`,
  `u_shaped()`, `combine_uncertainty()`, `coverage_factor()`,
  `expanded_uncertainty()` and `monte_carlo()`: the GUM framework (ISO/IEC
  Guide 98-3:2008) law-of-propagation-of-uncertainty and the Supplement 1 Monte
  Carlo method.
- `impulse_prominence()`, `impulse_adjustment()` and `rating_level()`: impulsive-
  sound prominence and the LAeq adjustment/rating level per Nordtest NT ACOU 112.
- Environmental-noise determination per ISO 1996-2:2017: the tonal-audibility
  adjustment (engineering method) and the associated measurement uncertainty.
- Reverberation-time prediction from room geometry and surface absorption by the
  Sabine, Eyring, Millington-Sette, Fitzroy and Arau-Puchades models.
- Façade sound insulation and indoor→outdoor radiation prediction per
  EN 12354-3:2000 and EN 12354-4:2000.
- Sound absorption in enclosed spaces (`enclosed_space_absorption` module):
  `equivalent_absorption_area()` and `enclosed_space_reverberation()` per
  EN 12354-6:2003 (surface and object absorption, air absorption, reverberation
  time).
- Sound insulation by the intensity method per ISO 15186-1:2000
  (intensity-based sound reduction index).
- Field survey method per ISO 10052:2021, including the Table 3 reverberation-
  time estimator.
- Sound-absorption measurement uncertainty (`absorption_uncertainty` module) per
  ISO 12999-2:2020.
- Impact-sound improvement of floor coverings on a lightweight mock-up per
  ISO 16251-1:2014.
- Laboratory flanking transmission per ISO 10848 (the vibration reduction index
  Kij from velocity-level differences).
- `apparent_dynamic_stiffness()`, `installed_dynamic_stiffness()`,
  `natural_frequency()` and `floating_floor_resonance()`: dynamic stiffness of
  resilient materials per EN 29052-1:1992.
- `sdof_mobility()`, `sdof_accelerance()`, `sdof_receptance()`, `convert_frf()`
  and `resonance_frequency()`: mechanical mobility and the frequency-response-
  function family per ISO 7626-1:2011.
- `transfer_stiffness_direct()`, `transfer_stiffness_indirect()`,
  `transfer_stiffness_level()`, `loss_factor()` and `base_transmissibility()`:
  dynamic transfer stiffness of resilient elements per ISO 10846 (direct and
  indirect/transmissibility methods).
- `radiated_sound_power_level()`, `radiation_factor()`, `mean_velocity_level()`
  and `velocity_level_from_acceleration()`: sound power radiated from a vibrating
  surface per ISO/TS 7849-1/-2:2009.
- `structure_borne_power_level()`, `reception_plate_power()` and
  `spatial_mean_velocity_level()`: structure-borne sound power of building
  equipment by the reception-plate method per EN 15657:2017.
- `installed_structure_borne_power_level()`, `installed_source_prediction()` and
  the coupling-term functions: installed structure-borne sound from building
  equipment per EN 12354-5:2009.
- `tonal_audibility()` (`tone_audibility` module): objective audibility of tones
  in noise by the Aures method per ISO/PAS 20065:2016 (tonal audibility ΔL and
  the tonal adjustment K).
- `psychoacoustic_annoyance()` and `psychoacoustic_annoyance_from_signal()`:
  Fastl & Zwicker psychoacoustic annoyance from loudness, sharpness, roughness
  and fluctuation strength.
- `thd()`, `thd_plus_noise()`, `sinad()`, `weighted_thd()` and
  `modulation_distortion()`: harmonic and intermodulation distortion per
  IEC 60268-3 / AES17, and `transfer_function()` / `coherence()`: H1/H2 frequency-
  response and coherence estimators (Bendat & Piersol).
- Underwater acoustics reference levels and metrics (`underwater_acoustics`):
  `sound_pressure_level()`, `sound_exposure_level()`, `peak_sound_pressure_level()`
  and the in-air↔underwater conversions per ISO 18405:2017; ship radiated-noise
  source levels (`ship_radiated_noise`) per ISO 17208-1/-2 with the ISO 18406
  hydrophone-depth and uncertainty machinery; and pile-driving SEL metrics
  (`pile_driving_noise`), single-strike and cumulative.
- Underwater sound propagation: `transmission_loss()`, `spreading_loss()` and
  `seawater_absorption()` (`underwater_propagation`); `sea_water_sound_speed()`
  and `sound_speed_profile()` (`underwater_sound_speed`); and the passive/active
  `sonar_equation`.
- Underwater seabed reflection (`seabed_reflection`: `critical_angle()`,
  `reflection_coefficient()`, `bottom_reflection_loss()`), ambient noise, and
  shipping-traffic source spectra (`ship_traffic_noise`, JOMOPANS-ECHO).
- Numerical underwater propagation solvers (`numerical_propagation`):
  `normal_modes()`, `ray_trace()` and `parabolic_equation()`.
- Aircraft noise (`aircraft_noise`): `perceived_noisiness()`,
  `perceived_noise_level()`, `tone_correction()`, `epnl_from_pnlt()` and
  `effective_perceived_noise_level()` (the Effective Perceived Noise Level per
  ICAO Annex 16 Vol. I Appendix 2) plus `verify_aircraft_noise_system()`
  (IEC 61265 measurement-system tolerances).
- Wind-turbine noise (`wind_turbine_noise`): `apparent_sound_power_level()`,
  `slant_distance()` and `wind_turbine_tonality()` per IEC 61400-11.
- `sae_band_attenuation()`: one-third-octave-band atmospheric absorption by the
  SAE Method of SAE ARP 5534:2021 (pure-tone coefficient from ISO 9613-1).
- Airport noise (`airport_noise`, ECAC Doc 29): `npd_level()` / `npd_curve()`
  noise-power-distance interpolation; the single-event `event_level()` and
  ground-grid `noise_contour()` with the segment corrections
  `impedance_adjustment()`, `lateral_attenuation()`,
  `engine_installation_correction()`, `duration_correction()`,
  `noise_fraction()` and `start_of_roll_directivity()`.
- Rotorcraft noise (`rotorcraft_noise`, ECAC Doc 32 / NORAH2): the
  `RotorcraftHemisphere` source with `hemisphere_source_level()`, and the
  propagation adjustments `spherical_spreading_adjustment()`,
  `atmospheric_adjustment()` and `ground_effect_adjustment()` (Chien-Soroka).

### Changed

- Library-wide audit: shared input-validation and energy-summation helpers,
  consistent numeric types and a common warning base; the `.plot()` convention
  completed on every public result object; concept-based renames of the public
  API carried through a deprecation cycle; the three overloaded guides split by
  topic; and full EN/ES bilingual documentation with a complete API reference.
- Documentation figures migrated to deterministic, byte-reproducible SVG (with a
  tolerance-based CI check), new explanatory diagrams and Tier-1 animations added.

- `decay_curve()` now returns a `DecayCurve` dataclass (`time`, `level`,
  `band`) with a `.plot()` method instead of a bare `(time, level)` tuple.
  Backward compatible: `time, level = decay_curve(ir, fs)` still unpacks
  because `DecayCurve` iterates as `(time, level)`.
- `lc_peak()` now polyphase-oversamples the C-weighted signal (new
  `oversample` parameter, default 8) before peak detection, recovering the
  true inter-sample peak. Sustained high-frequency tones previously
  under-read by up to ~1.15 dB at fs = 48 kHz (e.g. an 8 kHz tone, 6.0
  samples/cycle); LCpeak now tracks the analytic peak within about +/-0.5 dB.
  Reported LCpeak values shift upward for HF-rich signals; pass
  `oversample=1` for the legacy on-grid behaviour.
- `OctaveFilterBank` / `octavefilter` default `attenuation` raised from 60 to
  72 dB. scipy's `cheby2` pins the equiripple deep-stopband floor at exactly
  `attenuation`, so the former 60 dB default sat 10 dB inside the IEC
  61260-1:2014 class 1 deep-stopband limit; 72 dB makes the default cheby2
  bank class 1 (same +0.400 dB passband margin as `butter`). Numerical
  outputs change for cheby2 users, and for elliptic (`ellip`) banks, which
  consume `attenuation` as their stopband attenuation `rs`, who relied on
  the previous default.
- Weighting-filter `high_accuracy` internal oversample target raised from
  96 to 144 kHz, so fs = 48 kHz now oversamples x3 (was x2). This halves the
  high-frequency residual vs the analytic A/C curves (48 kHz: -1.11 -> -0.44
  dB @16k, -2.10 -> -0.85 dB @20k) and removes the 48k-worse-than-44.1k
  asymmetry. High-accuracy weighting outputs shift for all rates below
  144 kHz (48/96/128 kHz included), e.g. 96 kHz by +0.86 dB @16k / +1.63 dB
  @20k, always toward the analytic curve.
- Calibrator stability validation updated from IEC 60942:2003 to
  IEC 60942:2017 (Ed. 4): the deviations |max − mean| and |min − mean| are
  each compared against the limit, using the
  frequency-dependent Table 2 class 1 limits (0.07 dB in 160 Hz - 1.25 kHz);
  `calculate_sensitivity()` gains a `frequency` parameter.
- `ln_levels()` now discards 5*tau (was 2*tau) of the time-weighting
  integrator attack before computing the percentiles. At 2*tau the F
  integrator is only 86 % settled, so the leading ramp dragged the low
  percentiles down (~0.15 dB L10-L90 spread on a steady 2 s tone); 5*tau
  cuts that ~12x and matches the skip already used by the calibration
  stability check. Percentile values on short records shift slightly.

### Fixed

- **Sharpness (DIN 45692):** the informative Aures and von Bismarck variants
  are now anchored to exactly 1.00 acum on the clause 6 reference sound via
  per-variant normalization constants (previously 0.959 / 1.019 from a
  shared hard-coded factor).
- **Loudness (ISO 532-1):** N5/N10 percentiles are now computed on the
  full-rate 2000 Hz weighted-loudness series instead of the 4x-decimated
  500 Hz trace, removing an up-to-3% decimation-phase ambiguity. The
  500 Hz `time`/`loudness_vs_time` output and Nmax are unchanged.
- **Room acoustics (ISO 3382):** T20/T30 reverberation-time validity flags
  now require 46 dB / 54 dB of dynamic range (was 35 dB / 45 dB) to
  absorb the positive bias of the tail compensation and keep a flagged-valid
  decay time within the 5% JND (ISO 3382-2 Table A.1).
- **Impulse-response (ISO 18233):** `impulse_response(method="farina")` now
  raises `ValueError` when handed a zero-padded reference sweep (which
  silently produced a wrong inverse filter) instead of returning garbage;
  pass the unpadded sweep or use `method="spectral"`.

## [3.0.0] - 2026-07-06

### ⚠️ Breaking changes

- **The library is now `phonometry`** (formerly `PyOctaveBand`). Install with
  `pip install phonometry` and `import phonometry`. The API is unchanged: a
  plain rename of the import is a complete migration. The `PyOctaveBand 2.1.0`
  release on PyPI is a transition stub that depends on
  `phonometry` and re-exports it under the old `pyoctaveband` module name with
  a `FutureWarning`, so `pip install -U PyOctaveBand` keeps existing code
  working. The last state under the old name is preserved in the locked
  [`pyoctaveband-v2`](https://github.com/jmrplens/phonometry/tree/pyoctaveband-v2) branch.
- **Python >= 3.13 required** (was >= 3.11). CI now tests 3.13 and 3.14
  (3.15 will be added once it reaches a stable release).

### Added

- `lc_peak()`: C-weighted peak level (IEC 61672-1 §5.13), verified against
  the Table 5 one-cycle/half-cycle tone-burst responses.
- `sel()`: sound exposure level (SEL/LAE), with class 1 conformance tests for
  the Table 4 LAE tone-burst column.
- `sound_exposure()` and `lex_8h()`: occupational noise dose (Pa²·h and
  normalized 8 h exposure level, IEC 61252).
- `calculate_sensitivity(..., validate=True)`: calibration-tone stability
  validation per IEC 60942 (short-term level fluctuation, class 1 limit),
  emitting `CalibrationWarning` on unstable or too-short recordings.

## [2.0.0] - 2026-07-06

### ⚠️ Numerical behavior changes

Results differ from 1.2.x for the following cases (all of them bring the
output in line with the governing standards):

- **Chebyshev II banks** now place their −3 dB points on the ANSI S1.11 band
  edges. Previously the band edges received the full stopband `attenuation`
  (−60 dB by default), underestimating broadband band levels by ~2.8 dB
  vs Butterworth. ([#58](https://github.com/jmrplens/PyOctaveBand/pull/58))
- **Bessel banks** are designed with `norm="mag"`: −3 dB lands on the band
  edges (previously ~−10 dB, a ~2.2 dB broadband error). ([#58](https://github.com/jmrplens/PyOctaveBand/pull/58))
- **A/C frequency weighting** defaults to `high_accuracy=True`: the filter is
  designed and run at an internally oversampled rate (≥ 96 kHz), keeping the
  response within IEC 61672-1 class 1 tolerances up to 16 kHz at common audio
  rates (previously −2.67 dB at 12.5 kHz for fs = 48 kHz, outside class 1).
  Stateful weighting keeps the legacy design; `high_accuracy=True` with
  `stateful=True` raises. ([#58](https://github.com/jmrplens/PyOctaveBand/pull/58))

### Added

- `verify_filter_class()`: verify a bank against the IEC 61260-1:2014
  class 1/2 acceptance limits (Table 1, transcribed from the official text)
  with per-band margins; `class_limits()` exposes the limit curves. ([#64](https://github.com/jmrplens/PyOctaveBand/pull/64))
- Standards-compliance test layer transcribed from the official texts:
  IEC 61672-1:2013 Table 4 tone-burst suite (F/S, 1 s to 1 ms) and Table 3
  full 34-frequency A/C weighting sweep within class 1 limits. ([#64](https://github.com/jmrplens/PyOctaveBand/pull/64))
- `CITATION.cff` and `.zenodo.json` metadata; Codecov coverage upload and
  quality badges. ([#64](https://github.com/jmrplens/PyOctaveBand/pull/64))
- Documentation: four new auto-generated figures (group delay, IEC
  toneburst, block continuity, IEC class mask), Mermaid diagrams, more
  equations, and a full SEO/GEO layer for the docs site (JSON-LD,
  llms.txt, AI-crawler opt-in, WCAG2AA gates). ([#66](https://github.com/jmrplens/PyOctaveBand/pull/66))
- `leq()`, `laeq()` and `ln_levels()` (L10/L50/L90 statistical levels from the
  Fast/Slow/Impulse envelope, with optional A/C weighting). ([#60](https://github.com/jmrplens/PyOctaveBand/pull/60))
- `OctaveFilterBank.spectrogram()`: short-time band levels (bands × frames),
  multichannel-aware, with bounded-memory windowing. ([#60](https://github.com/jmrplens/PyOctaveBand/pull/60))
- `zero_phase=True` option in `OctaveFilterBank.filter()` and `spectrogram()`:
  forward-backward filtering (no group delay) for offline analysis. ([#60](https://github.com/jmrplens/PyOctaveBand/pull/60))
- `TimeWeighting` stateful class for block processing (block outputs match a
  single continuous call exactly). ([#60](https://github.com/jmrplens/PyOctaveBand/pull/60))
- `weighting_filter(..., high_accuracy=...)` and
  `WeightingFilter(..., high_accuracy=...)` parameter. ([#58](https://github.com/jmrplens/PyOctaveBand/pull/58))
- PEP 561 `py.typed` marker: downstream type checkers now receive the
  library's strict annotations.
- Documentation website (English/Español) at
  https://jmrplens.github.io/phonometry/ with theme-aware auto-generated
  figures, plus topic pages under `docs/`. ([#61](https://github.com/jmrplens/PyOctaveBand/pull/61))

### Fixed

- Integer input (e.g. int16 audio from `scipy.io.wavfile.read`) no longer
  overflows silently: `time_weighting` returned negative energies and
  `calculate_sensitivity` produced factors ~315× off. All inputs are converted
  to float64. ([#58](https://github.com/jmrplens/PyOctaveBand/pull/58))
- `cheby2` with `attenuation <= 3.01 dB` now raises instead of silently
  producing NaN coefficients. ([#58](https://github.com/jmrplens/PyOctaveBand/pull/58))
- `zero_phase` no longer crashes on heavily decimated bands shorter than the
  default `sosfiltfilt` padding. ([#60](https://github.com/jmrplens/PyOctaveBand/pull/60))
- The weighting-curves documentation figure measured a truncated impulse
  response through the resampling path (~2.4 dB low); the measurement is now
  guarded by tests. ([#63](https://github.com/jmrplens/PyOctaveBand/pull/63))

### Performance

- `octavefilter()` reuses cached filter-bank designs across calls (~3.3×
  faster in loops). ([#59](https://github.com/jmrplens/PyOctaveBand/pull/59))
- `numba` and `matplotlib` are optional extras (`[perf]`, `[plot]`, `[full]`);
  a pure-Python impulse kernel and lazy plotting imports keep full
  functionality without them. ([#59](https://github.com/jmrplens/PyOctaveBand/pull/59))

## [1.2.3] - 2026-05-30

### Fixed

- Importing the package no longer forces the matplotlib Agg backend. ([#53](https://github.com/jmrplens/PyOctaveBand/pull/53))

## [1.2.2] - 2026-05-09

### Added

- Configurable time weighting initial state (`initial_state`: `'zero'`,
  `'first'`, scalar or per-channel array). ([#49](https://github.com/jmrplens/PyOctaveBand/pull/49))

## [1.2.1] - 2026-03-08

### Added

- IEC 61260-1 nominal frequency labels (`nominal=True`). ([#46](https://github.com/jmrplens/PyOctaveBand/pull/46))

## [1.1.5] - 2026-03-08

### Fixed

- Overloads, `WeightingFilter` multichannel state, version sync and SonarCloud
  CI. ([#45](https://github.com/jmrplens/PyOctaveBand/pull/45))

## [1.1.4] - 2026-03-08

### Added

- Stateful block-wise processing for `OctaveFilterBank` and
  `WeightingFilter`. ([#42](https://github.com/jmrplens/PyOctaveBand/pull/42))
- macOS and Windows in the CI test matrix. ([#40](https://github.com/jmrplens/PyOctaveBand/pull/40))

## [1.1.1] - 2026-01-07

### Changed

- DSP core enhancements: vectorization, IEC standards alignment and
  precision. ([#35](https://github.com/jmrplens/PyOctaveBand/pull/35))

## [1.0.0] - 2026-01-06

Initial PyPI release: fractional octave filter banks (Butterworth,
Chebyshev I/II, Elliptic, Bessel), A/C/Z weighting, Fast/Slow/Impulse time
weighting, Linkwitz-Riley crossover, calibration and dBFS modes,
multichannel support.

[Unreleased]: https://github.com/jmrplens/phonometry/compare/v4.1.0...HEAD
[4.1.0]: https://github.com/jmrplens/phonometry/compare/v4.0.1...v4.1.0
[4.0.1]: https://github.com/jmrplens/phonometry/compare/v4.0.0...v4.0.1
[4.0.0]: https://github.com/jmrplens/phonometry/compare/v3.3.0...v4.0.0
[4.0.0rc1]: https://github.com/jmrplens/phonometry/compare/v3.3.0...v4.0.0rc1
[3.3.0]: https://github.com/jmrplens/phonometry/compare/v3.2.0...v3.3.0
[3.2.0]: https://github.com/jmrplens/phonometry/compare/v3.1.0...v3.2.0
[3.1.0]: https://github.com/jmrplens/phonometry/compare/v3.0.0...v3.1.0
[3.0.0]: https://github.com/jmrplens/phonometry/compare/v2.0.0...v3.0.0
[2.0.0]: https://github.com/jmrplens/phonometry/compare/v1.2.3...v2.0.0
[1.2.3]: https://github.com/jmrplens/PyOctaveBand/compare/v1.2.2...v1.2.3
[1.2.2]: https://github.com/jmrplens/PyOctaveBand/compare/v1.2.1...v1.2.2
[1.2.1]: https://github.com/jmrplens/PyOctaveBand/compare/v1.1.5...v1.2.1
[1.1.5]: https://github.com/jmrplens/PyOctaveBand/compare/v1.1.4...v1.1.5
[1.1.4]: https://github.com/jmrplens/PyOctaveBand/compare/v1.1.1...v1.1.4
[1.1.1]: https://github.com/jmrplens/PyOctaveBand/compare/v1.0.0...v1.1.1
[1.0.0]: https://github.com/jmrplens/PyOctaveBand/releases/tag/v1.0.0
