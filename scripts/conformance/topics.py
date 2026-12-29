#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Which topic of the documentation each conformance domain belongs to.

The site is organised by topic, one sidebar per area of acoustics
(``site/src/data/topics.mjs``), and the conformance report is published as
one page per topic under an index. Which page a domain's rows sit on is a fact
about the domain, and it cannot be derived from anything else the registry
holds: a quarter of the domains are linked by no guide, since they check a
book or a paper rather than a standard, and a third are linked by guides of
more than one topic, because several share IEC 61672-1 with every guide on
levels. So the topic is declared here, beside the registry, and travels in
``docs/conformance.json`` as ``domains[].topic``.

Building the artefact fails on a domain this table does not name and on a
title it names that no check registers, so a new domain is placed the day it
is added and a renamed one cannot leave a dead line behind.
``scripts/check_conformance_vocabulary.py`` holds :class:`Topic` equal to the
content topics of ``topics.mjs``.
"""

from __future__ import annotations

import enum
import types
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping


class Topic(enum.StrEnum):
    """A content topic of the site, by the id ``topics.mjs`` gives it."""

    SIGNALS = "signals"
    FLUIDS = "fluids"
    SOLIDS = "solids"
    IO = "io"
    PERCEPTION = "perception"
    BUILDINGS = "buildings"
    MATERIALS = "materials"
    VIBRATION = "vibration"
    ENVIRONMENT = "environment"
    AIRCRAFT = "aircraft"
    UNDERWATER = "underwater"
    DEVICES = "devices"
    SIMULATION = "simulation"


#: The topic of every domain, by the title the domain registers its checks
#: under. A domain sits with the guides that document the functions it
#: checks, which is where a reader who arrives from one of those guides looks
#: for it; where no guide links it, with the area its subject belongs to.
DOMAIN_TOPICS: Mapping[str, Topic] = types.MappingProxyType(
    {
        # signals
        "Filters & weightings": Topic.SIGNALS,
        "Band-filter pattern evaluation and periodic tests (IEC 61260-2, IEC 61260-3)": Topic.SIGNALS,
        "Levels & dosimetry": Topic.SIGNALS,
        "Sound calibrators and the conformance rule (IEC 60942, IEC 61672-1)": Topic.SIGNALS,
        "Sound level meter periodic tests (IEC 61672-3, IEC 61672-1)": Topic.SIGNALS,
        "System measurement (Golay / Kirkeby / Mueller-Massarani)": Topic.SIGNALS,
        "Measurement uncertainty (GUM / Supplement 1)": Topic.SIGNALS,
        "Calibrated spectral analysis (Bendat & Piersol)": Topic.SIGNALS,
        "Multiple-input coherence (Bendat & Piersol)": Topic.SIGNALS,
        "Time-frequency analysis (Bendat & Piersol)": Topic.SIGNALS,
        "Correlation, time delay and envelope (B&P / Knapp & Carter)": Topic.SIGNALS,
        "Cepstrum, liftering and envelope spectrum (Havelock / B&P)": Topic.SIGNALS,
        "Time synchronous averaging (McFadden 1987)": Topic.SIGNALS,
        "Data qualification and Rice statistics (Bendat & Piersol)": Topic.SIGNALS,
        "Random-incidence and diffuse-field sensitivity (IEC 61183)": Topic.SIGNALS,
        "Free-field corrections of a sound level meter (IEC 62585)": Topic.SIGNALS,
        "Microphone calibration by comparison (IEC 61094-5, IEC 61094-8)": Topic.SIGNALS,
        "Microphone calibration by reciprocity (IEC 61094-2, IEC 61094-3)": Topic.SIGNALS,
        # fluids
        "Humid air (IEC 61094-2:2009 Annex F)": Topic.FLUIDS,
        "Sea water (Ainslie 2010)": Topic.FLUIDS,
        # io
        "Broadcast Wave metadata (EBU Tech 3285 / ITU-R BS.2088)": Topic.IO,
        # perception
        "Psychoacoustics": Topic.PERCEPTION,
        "Speech transmission (IEC 60268-16)": Topic.PERCEPTION,
        "Speech intelligibility (ANSI S3.5-1997)": Topic.PERCEPTION,
        "Objective intelligibility (STOI / ESTOI)": Topic.PERCEPTION,
        "Hearing threshold (ISO 7029 / ISO 389-7)": Topic.PERCEPTION,
        "Noise-induced hearing loss (ISO 1999)": Topic.PERCEPTION,
        "Hearing protector attenuation (ISO 4869-1)": Topic.PERCEPTION,
        "Hearing protectors (ISO 4869-2)": Topic.PERCEPTION,
        "Active noise reduction earmuffs (ISO 4869-6)": Topic.PERCEPTION,
        "Audiometric test methods (ISO 8253)": Topic.PERCEPTION,
        "Earmuff insertion loss on a test fixture (ISO 4869-3)": Topic.PERCEPTION,
        "Prominent discrete tones (ECMA-418-1)": Topic.PERCEPTION,
        "Tonal audibility (ISO/PAS 20065)": Topic.PERCEPTION,
        "Psychoacoustic annoyance & fluctuation strength (Fastl & Zwicker)": Topic.PERCEPTION,
        # buildings
        "Room & building acoustics": Topic.BUILDINGS,
        "Room acoustics": Topic.BUILDINGS,
        "Error of the ISO 3382 band analysis against a known decay": Topic.BUILDINGS,
        "Measured room impulse responses": Topic.BUILDINGS,
        "Service-equipment sound in buildings (ISO/DIS 16032:2023)": Topic.BUILDINGS,
        "Building prediction & uncertainty": Topic.BUILDINGS,
        "Room noise (ANSI S12.2-2019)": Topic.BUILDINGS,
        "Sound absorption in enclosed spaces (EN 12354-6)": Topic.BUILDINGS,
        "Panel & aperture sound insulation (Bies / Hopkins / Cremer)": Topic.BUILDINGS,
        "Spatial sound decay and prediction in workrooms": Topic.BUILDINGS,
        # materials
        "Materials: absorption, airflow & impedance": Topic.MATERIALS,
        "Scattering & diffusion (ISO 17497)": Topic.MATERIALS,
        "In-situ road absorption (ISO 13472)": Topic.MATERIALS,
        "Porous & multilayer absorbers (Mechel / Bies / Cox & D'Antonio)": Topic.MATERIALS,
        "Slow-sound perfect absorbers (Jimenez et al. Appl. Sci. 2017)": Topic.MATERIALS,
        "Suspended ceilings in a reverberation room (EN 16487)": Topic.MATERIALS,
        # vibration
        "Human vibration (ISO 8041 / 2631 / 5349)": Topic.VIBRATION,
        "Human-vibration meter verification (ISO 8041-1)": Topic.VIBRATION,
        "Seat vibration transmission (ISO 10326-1)": Topic.VIBRATION,
        "Saw-tooth signal burst (ISO 8041-1 5.9)": Topic.VIBRATION,
        "Personal vibration exposure meters (ISO 8041-2)": Topic.VIBRATION,
        "Machine vibration evaluation (ISO 20816)": Topic.VIBRATION,
        "Vibration effects on structures (DIN 4150-3)": Topic.VIBRATION,
        "Building response prediction (ISO 4866)": Topic.VIBRATION,
        "Vibration immission measurement (DIN 45669)": Topic.VIBRATION,
        "Railway vibration evaluation (DIN 45672)": Topic.VIBRATION,
        "Vibration and people in buildings (DIN 4150-2)": Topic.VIBRATION,
        "Predicting vibration before it is measured (DIN 4150-1)": Topic.VIBRATION,
        "Railway vibration predicted from third-octave spectra (E DIN 45672-3:2023-02)": Topic.VIBRATION,
        "Railway vibration by category of train (E DIN 4150-2:2023-08)": Topic.VIBRATION,
        "Multiple-shock whole-body vibration (ISO 2631-5)": Topic.VIBRATION,
        "Bending-wave plate-junction transmission (Cremer / Craik / Hopkins)": Topic.VIBRATION,
        # environment
        "Outdoor propagation & occupational exposure": Topic.ENVIRONMENT,
        "Outdoor propagation quality assurance (ISO/TR 17534-3)": Topic.ENVIRONMENT,
        "Outdoor sound software quality assurance (ISO 17534-1)": Topic.ENVIRONMENT,
        "Impulsive-sound prominence (NT ACOU 112)": Topic.ENVIRONMENT,
        "Impulsive-sound prominence (ISO/PAS 1996-3)": Topic.ENVIRONMENT,
        "Impulsive sound exposure distribution (ISO 13474)": Topic.ENVIRONMENT,
        "Soundscape analysis (ISO/TS 12913-3:2019; the 2025 edition revises Annex A)": Topic.ENVIRONMENT,
        "CNOSSOS-EU road source (Directive 2002/49/EC Annex II)": Topic.ENVIRONMENT,
        "Wind-turbine noise (IEC 61400-11)": Topic.ENVIRONMENT,
        "Road-surface influence on traffic noise (ISO 11819-1)": Topic.ENVIRONMENT,
        "Wind turbine sound at a receptor (IEC TS 61400-11-2)": Topic.ENVIRONMENT,
        "Wind turbine amplitude modulation (IEC TS 61400-11-2 clause 13)": Topic.ENVIRONMENT,
        "Spherical ground & barriers (Attenborough / Salomons / Bies)": Topic.ENVIRONMENT,
        "Road traffic noise reducing devices (EN 1793)": Topic.ENVIRONMENT,
        "Railway noise reducing devices (EN 16272)": Topic.ENVIRONMENT,
        "Atmospheric refraction (Salomons rays / GFPE)": Topic.ENVIRONMENT,
        "CNOSSOS-EU railway source (Directive 2002/49/EC Annex II)": Topic.ENVIRONMENT,
        "Railway rolling stock noise and its reference track (ISO 3095)": Topic.ENVIRONMENT,
        # aircraft
        "Aircraft noise (ICAO Annex 16 / IEC 61265)": Topic.AIRCRAFT,
        "Rotorcraft noise (ECAC Doc 32 / NORAH2)": Topic.AIRCRAFT,
        # underwater
        "Underwater acoustics (ISO 18405/17208/18406)": Topic.UNDERWATER,
        "Underwater sound propagation (propagation loss)": Topic.UNDERWATER,
        "Underwater propagation regimes (Weston flux theory)": Topic.UNDERWATER,
        "Marine-mammal auditory weighting (NMFS / Southall)": Topic.UNDERWATER,
        "Underwater numerical propagation (modes / rays / PE)": Topic.UNDERWATER,
        "Sonar processing gain and detection (Ainslie 2010)": Topic.UNDERWATER,
        # devices
        "Intensity & sound power": Topic.DEVICES,
        "Emission sound pressure level (ISO 11200 group)": Topic.DEVICES,
        "Free-field qualification & reference sound sources": Topic.DEVICES,
        "Precision sound power (ISO 3745 / 9614-3)": Topic.DEVICES,
        "Electroacoustics: distortion & frequency response": Topic.DEVICES,
        "Program loudness (ITU-R BS.1770 / EBU R 128)": Topic.DEVICES,
        "Quasi-peak meter (ITU-R BS.468-4)": Topic.DEVICES,
        "Swept-sine distortion & phase utilities (Farina / Novak)": Topic.DEVICES,
        "Electroacoustics": Topic.DEVICES,
        "Audio-frequency induction loops (IEC 60118-4:2014+A1, IEC 62489-1:2010+A1)": Topic.DEVICES,
        "Headphones and the programme signal (IEC 60268-7:2010, IEC 60268-1:1985)": Topic.DEVICES,
        "Industrial noise control": Topic.DEVICES,
        "Enclosure and cabin insulation": Topic.DEVICES,
        "In-situ measurement of silencers, screens and barriers": Topic.DEVICES,
        "Steam turbine sets (IEC 61063)": Topic.DEVICES,
        "Control valve noise (IEC 60534-8-3)": Topic.DEVICES,
        "Control valve noise (IEC 60534-8-4)": Topic.DEVICES,
        "Ducted silencer measurement (ISO 7235, ISO 11691)": Topic.DEVICES,
        "HVAC noise (VDI 2081)": Topic.DEVICES,
        # simulation
        "2D FDTD wave simulation (Attenborough & Van Renterghem 2021, Ch. 4)": Topic.SIMULATION,
    }
)


def topic_of(title: str) -> Topic:
    """The topic of the domain registered under *title*.

    :param title: A domain title, as a check registers it.
    :return: The topic its rows are published under.
    :raises KeyError: If the table names no topic for it, with what to do.
    """
    try:
        return DOMAIN_TOPICS[title]
    except KeyError:
        msg = (
            f"the conformance domain {title!r} has no topic; add it to "
            f"DOMAIN_TOPICS in scripts/conformance/topics.py with the topic of "
            f"the guides that document the functions it checks."
        )
        raise KeyError(msg) from None


def unused_titles(titles: Iterable[str]) -> list[str]:
    """Titles :data:`DOMAIN_TOPICS` names that no domain in *titles* has.

    :param titles: The domain titles the registry produces.
    :return: The stale lines of the table, sorted.
    """
    return sorted(frozenset(DOMAIN_TOPICS) - frozenset(titles))
