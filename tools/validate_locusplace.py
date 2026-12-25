#!/usr/bin/env python3
"""Validate a .locusplace archive without installing it.

This standard-library tool mirrors the shipping v1 transport, integrity,
Package-v2, provenance, image, and USDZ security checks closely enough for
authors and CI. The visionOS importer remains the installation authority.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import re
import shutil
import stat
import struct
import subprocess
import sys
import tempfile
import unicodedata
import urllib.parse
import zipfile
import zlib
from pathlib import Path, PurePosixPath
from typing import Any, BinaryIO, Callable

from content_localization import LocalizationError, validate_localizations
import decor_lights_track

# Sibling scripts/ modules (panorama_media) are imported lazily below; make
# sure they're importable even when this file is loaded by path (e.g. via
# importlib from the test suite) rather than run as `scripts/validate_locusplace.py`,
# which would otherwise put scripts/ on sys.path automatically.
_SCRIPTS_DIRECTORY = str(Path(__file__).resolve().parent)
if _SCRIPTS_DIRECTORY not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIRECTORY)

import room_bindings  # noqa: E402  (sibling module; needs the path above)


ARCHIVE_BYTES = 1_073_741_824
ENTRY_COUNT = 4_096
MANIFEST_BYTES = 1_048_576
FILE_BYTES = 805_306_368
TOTAL_BYTES = 2_147_483_648
COMPRESSION_RATIO = 200
PATH_BYTES = 512
COMPONENT_BYTES = 128
JSON_BYTES = 1_048_576
# A `sky.stars.catalog` file's own cap (procedural_sky.STAR_CATALOG_MAX_BYTES);
# one under a `.json` name is bound by JSON_BYTES like every JSON member.
STAR_CATALOG_BYTES = 1024 * 1024
PROVENANCE_BYTES = 65_536
IMAGE_DIMENSION = 32_768
IMAGE_PIXELS = 150_000_000
TOTAL_IMAGE_PIXELS = 500_000_000
MODEL_ENTRIES = 4_096
MODEL_BYTES = 805_306_368
MODEL_EXPANDED_BYTES = 1_610_612_736
MODEL_TEXTURE_PIXELS = 500_000_000
MODEL_TEXTURE_DIMENSION = 16_384
TRIANGLES = 5_000_000
MATERIALS = 1_024
ENTITIES = 100_000
EXR_HEADER_BYTES = 1_048_576
MODEL_FLATTENED_BYTES = 268_435_456
MP4_MOOV_BYTES = 8_388_608
VISUAL_SAMPLE_ENTRY_FIXED_BYTES = 78  # SampleEntry(8) + VisualSampleEntry extension(70)

COLLECTIONS = {
    "destinations": ("destinationIDs", "destination.json"),
    "spaces": ("spaceIDs", "space.json"),
    "experiences": ("experienceIDs", "experience.json"),
    "scenes": ("sceneIDs", "scene.json"),
}
SCENE_MINIMUM_APP = (1, 6, 3)
SCENE_TITLE_MAX = 80
SCENE_DESCRIPTION_MAX = 200
SCENE_MAX_CUSTOM_SEATS = 16
SCENE_MAX_CUSTOM_AUDIO_BYTES = 32 * 1024 * 1024
SCENE_AUDIO_EXTENSIONS = frozenset({"m4a", "aac", "mp3", "wav", "caf"})
# Decor Lights a Scene hangs on its Room (`scene.json` `decorLights`): an
# `LDEC v1` track beside the manifest, read by App 1.7.1 and later.
SCENE_DECOR_LIGHTS_MINIMUM_APP = (1, 7, 1)
SCENE_DECOR_LIGHTS_FIELDS = frozenset({"title", "path", "yardViewIDs", "localizations"})
SCENE_DECOR_LIGHTS_MAX_YARD_VIEWS = 16
SCENE_SHOW_MINIMUM_APP = (2, 0, 1)
SCENE_DRONE_SHOW_MAX_BYTES = 12 * 1024 * 1024
SCENE_SHOW_AUDIO_MAX_BYTES = 16 * 1024 * 1024
SCENE_DRONE_SHOW_FIELDS = frozenset({
    "id", "title", "localizations", "builtInShowID", "path",
    "placement", "brightness", "repeatMode", "repeatIntervalMinutes", "soundtrack",
})
SCENE_FIREWORKS_FIELDS = frozenset({
    "version", "programID", "revision", "title", "localizedTitles", "seed",
    "durationSeconds", "repeatMode", "defaultIntermissionSeconds", "stage",
    "palette", "soundtrack", "cues",
})
SCENE_FIREWORKS_REPEAT_MODES = frozenset({"once", "intermission", "continuous"})
SCENE_FIREWORKS_CUE_KINDS = frozenset({"shell", "volley", "starmine", "soloSequence"})
SCENE_FIREWORKS_SHELL_FORMS = frozenset({
    "peony", "chrysanthemum", "kamuro", "willow", "ring", "palm",
    "crossette", "strobe", "doubleRing", "senrin", "brocade",
    "cometWall", "mineWall",
})
SCENE_FIREWORKS_CALIBERS = frozenset({"small", "medium", "large", "giant"})
SCENE_FIREWORKS_COLORS = frozenset({
    "gold", "crimson", "sapphire", "emerald", "silver", "violet", "peach", "mint", "amber",
})
SCENE_FIREWORKS_PALETTES = frozenset({"classic", "gold", "pastel"})
SCENE_RAIN_LEVELS = frozenset({"off", "light", "moderate", "heavy", "storm"})
SCENE_SNOW_LEVELS = frozenset({"off", "light", "moderate", "heavy", "blizzard"})
SCENE_RAIN_SOUND_STYLES = frozenset({"gentle", "glass", "roof"})
SCENE_LIGHTNING_RANGES = {"frequency": (0.0, 1.0), "distanceKilometers": (0.5, 5.0), "flashBrightness": (0.0, 1.0)}
SCENE_DRONE_REPEAT_MODES = frozenset({"once", "loop", "interval"})
SCENE_DRONE_STAGE_MODES = frozenset({"sky", "courtyard"})
SCENE_DRONE_RANGES = {"brightness": (0.25, 1.5), "repeatIntervalMinutes": (1.0, 60.0)}
SCENE_DRONE_PLACEMENT_RANGES = {
    "azimuthDegrees": (-180.0, 180.0), "headingDegrees": (-180.0, 180.0),
    "distanceMeters": (40.0, 600.0), "altitudeOffsetMeters": (-40.0, 80.0), "worldScale": (0.1, 8.0),
}
SCENE_VIEW_BOGUS_ALIASES = {
    "exposureOffsetEV": "use visibleSkyOffsetEV and/or roomLightingOffsetEV",
    "nightSky": "use viewAdjustments sky fields and individual capabilityOverrides.groups entries",
}
SCENE_CAPABILITY_BOGUS_GROUPS = {
    "nightSky": "use viewAdjustments sky fields and individual groups (stars, moon, aurora, twilight, meteors, fireworks, skyBody)",
}
SCENE_CAPABILITY_BOGUS_FIELDS = {
    "fireworks": {
        "visible": "use flags.enabled", "soundLevel": "use numbers.sound",
        "distanceMeters": "use numbers.distance", "directionDegrees": "use numbers.direction",
        "heightOffsetDegrees": "use numbers.height", "programID": "use choices.program",
    },
    "meteors": {
        "visible": "use flags.enabled",
        "meanIntervalMinutes": "use numbers.interval", "intervalMinutes": "use numbers.interval",
    },
    "cloudSea": {
        "altitudeMeters": "use numbers.altitude", "reach": "use numbers.horizonReach",
        "horizonReachKilometers": "use numbers.horizonReach", "windMetersPerSecond": "use numbers.wind",
        "windTowardDegrees": "use numbers.direction", "solidLayer": "omit this obsolete cloud layer flag",
    },
    "mist": {
        "visible": "use flags.enabled", "distance": "use numbers.startDistance",
        "startDistanceMeters": "use numbers.startDistance", "heightFalloffMeters": "use numbers.heightFalloff",
        "maxOpacity": "use numbers.density",
    },
    "skyBody": {
        "visible": "use choices.mode ('off', 'moon', 'blackHole', or 'planet')",
        "enabled": "use choices.mode ('off', 'moon', 'blackHole', or 'planet')",
        "azimuthDegrees": "use numbers.azimuth", "elevationDegrees": "use numbers.elevation",
        "angularDiameterDegrees": "use numbers.size", "rollDegrees": "use numbers.roll",
        "skyDriftDegreesPerSecond": "use numbers.driftSpeed", "sunAzimuthDegrees": "use numbers.sunAzimuth",
        "sunElevationDegrees": "use numbers.sunElevation", "sourceViewID": "use choices.planetID",
    },
    "eclipse": {
        "enabled": "use choices.kind ('solar' or 'lunar')",
        "visible": "use choices.kind ('solar' or 'lunar')",
        "duration": "use numbers.durationSeconds",
        "tilt": "use numbers.trajectoryTiltDegrees",
    },
}
SCENE_CAPABILITY_RANGES = {
    "underwater": {"visibility": (8.0, 25.0)},
    "aurora": {"north": (-180, 180), "period": (120, 3600), "onset": (0, 3600),
               "strength": (0, 1.5), "speedup": (0, 2)},
    "stars": {"twinkle": (0, 1.5), "density": (4.5, 7), "size": (0, 2), "color": (0, 1.5)},
    "twilight": {"direction": (-180, 180), "strength": (0, 2), "height": (0.5, 3)},
    "moon": {"cap": (0, 1)},
    "clouds": {"wind": (0, 30), "direction": (-360, 360), "evolution": (0, 5), "breathing": (0, 0.15),
               "cycle": (5, 120), "fade": (0, 1), "altitude": (200, 12000), "seaDepth": (0, 5000)},
    "celestial": {
        "period": (120, 86400), "longitude": (-360, 360), "direction": (-360, 360), "sunDirection": (-360, 360),
        "tilt": (-180, 180), "elevation": (-90, 90), "sunElevation": (-90, 90), "size": (1, 60),
        "night": (0, 2), "atmosphere": (0, 1), "discSize": (0.001, 5), "discIntensity": (0, 20),
        "cloudDrift": (0.5, 2), "cloudEvolution": (0, 1), "cloudShadow": (0, 1),
    },
    "blackHole": {"driftSpeed": (0, 2), "flowSpeed": (0.25, 3), "doppler": (0, 1), "glow": (0, 2),
                  "flares": (0, 2), "detail": (0.5, 2), "brightness": (0.5, 2)},
    "orbit": {"period": (3600, 86400), "cloudDrift": (0.5, 2)},
    "sunCycle": {
        "duration": (60, 86400), "hour": (0, 24), "latitude": (-90, 90), "season": (0, 360),
        "elevation": (10, 85), "direction": (-180, 180),
        "sunElevation": (-18, 85), "dayPhaseElevation": (-18, 60), "goldenHour": (0, 2), "haze": (0, 1),
        "skyExposure": (0.25, 4), "night": (0, 1000), "discSize": (0.001, 5), "discIntensity": (0, 20),
    },
    "pointLights": {"brightness": (0, 2), "speed": (0, 2)},
    "shore": {"height": (0.35, 1.65), "chop": (0, 1.6), "curl": (0, 1.6),
              "clarity": (0.5, 1.6), "foam": (0.25, 1.6), "sparkle": (0, 1.8)},
    "breeze": {"amount": (0, 15), "period": (0.5, 30), "direction": (-360, 360)},
    "aurora-band/": {"elevationDegrees": (2, 178), "brightness": (0, 2), "thicknessKm": (0.8, 12),
                     "raySpeedKmPerSecond": (0, 8), "rayWidthKm": (2, 40), "rayContrast": (0, 15), "waviness": (0, 2)},
    "water/": {
        "height": (0, 20), "length": (0.05, 1000), "speed": (-100, 100), "flowX": (-100, 100),
        "flowZ": (-100, 100), "direction": (-360, 360), "roughness": (0, 1), "density": (0, 1),
        "halo": (0, 1), "patchiness": (0, 1), "absorptionR": (0, 50), "absorptionG": (0, 50),
        "absorptionB": (0, 50), "reflection": (0, 8), "glint": (0, 20), "caustics": (0, 4),
        "foam": (0, 4), "glow": (0, 4), "sparkle": (0, 4), "swash": (0, 0.5), "shorePeriod": (0.5, 60),
        "pulse": (0.02, 2), "patchSize": (2, 50), "bedTile": (0.25, 100), "particleTile": (0.25, 100),
        "sparkleTile": (0.25, 100), "bedScale": (0.1, 1000), "glowNear": (0, 5), "glowFar": (0, 5),
        "bedGlow": (0, 2), "particles": (0, 2), "sparkleWave": (0, 2), "flashes": (0, 2),
    },
    "flowingWater/": {"whiteness": (0, 1.5)},
    "animation/": {"speed": (0.25, 2), "intervalMin": (0, 3600), "intervalMax": (0, 3600)},
    "fireflies/": {"density": (0, 1), "size": (1, 20), "period": (1.5, 20),
                   "duty": (0.05, 0.8), "jitter": (0, 1), "drift": (0, 0.5)},
    "fireworks": {
        "sound": (0.0, 1.0), "distance": (12.0, 1_200.0), "repeatIntervalMinutes": (1.0, 60.0),
        "intervalScale": (0.25, 4.0), "brightness": (0.25, 1.0),
        "direction": (-180.0, 180.0), "height": (-45.0, 15.0),
    },
    "meteors": {"interval": (1.0, 60.0), "brightness": (0.25, 2.0)},
    "cloudSea": {
        "wind": (0.0, 40.0), "direction": (-360.0, 360.0), "altitude": (-250.0, 250.0),
        "coverage": (0.0, 1.0), "opacity": (0.2, 1.0), "horizonReach": (1.5, 15.0), "detail": (0.4, 1.5),
    },
    "mist": {
        "density": (0.0, 1.0), "sunScattering": (0.0, 1.0),
        "startDistance": (0.0, 1_000.0), "heightFalloff": (1.0, 2_000.0),
    },
    "skyBody": {
        "azimuth": (-180.0, 180.0), "elevation": (-20.0, 85.0), "brightness": (0.25, 2.0),
        "flowSpeed": (0.25, 3.0), "doppler": (0.0, 1.0), "glow": (0.0, 2.0), "flares": (0.0, 2.0),
        "roll": (-180.0, 180.0), "driftSpeed": (0.0, 0.25), "size": (3.0, 28.0),
        "rotationSpeed": (0.0, 4.0), "sunAzimuth": (-180.0, 180.0), "sunElevation": (-60.0, 60.0),
    },
    "eclipse": {
        "progress": (0.0, 1.0), "durationSeconds": (30.0, 600.0),
        "trajectoryTiltDegrees": (-45.0, 45.0), "solarRadiusRatio": (1.03, 1.05),
        "danjon": (0.0, 4.0), "timelineVersion": (1.0, 2.0), "anchorHour": (0.0, 24.0),
        "eventDayOffset": (-365.0, 365.0), "savedWorldHour": (-8784.0, 8784.0),
        "resolvedSolarHour": (0.0, 24.0), "resolvedSolarElevationDegrees": (8.0, 85.0),
        "resolvedMoonAzimuthDegrees": (-180.0, 180.0), "resolvedMoonElevationDegrees": (0.0, 85.0),
        "visualSkyBiasHours": (-48.0, 48.0),
    },
}
SCENE_CAPABILITY_CHOICES = {
    ("sunCycle", "horizon"): frozenset({"terrainRidge", "seaLevel"}),
    ("eclipse", "kind"): frozenset({"solar", "lunar"}),
    ("eclipse", "playbackMode"): frozenset({"cinematic", "realTime"}),
    ("aurora", "palette"): frozenset({"classic", "storm", "low-latitude"}),
    ("shore", "palette"): frozenset({"olive", "jade", "turquoise", "pacific"}),
    ("fireworks", "program"): frozenset({"golden-cascade", "quiet-evening", "scene"}),
    ("fireworks", "repeatMode"): frozenset({"once", "loop", "interval"}),
    ("skyBody", "mode"): frozenset({"off", "moon", "blackHole", "planet"}),
}
IDENTIFIER_CHARS = frozenset(
    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-"
)
IDENTIFIER_MAX = 128
SHA256_CHARS = frozenset("0123456789abcdef")
USDZ_EXTENSIONS = frozenset(
    {"usd", "usda", "usdc", "png", "jpg", "jpeg", "exr", "m4a", "wav", "mp3"}
)
AUTHORING_SOURCE_EXTENSIONS = frozenset(
    {"blend", "blend1", "blend2", "fbx", "obj", "mtl", "gltf", "glb"}
)
SOF_MARKERS = frozenset(
    {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
     0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}
)
HEVC_VISUAL_SAMPLE_ENTRY_TYPES = frozenset({b"hvc1", b"hev1"})
AVC_VISUAL_SAMPLE_ENTRY_TYPES = frozenset({b"avc1", b"avc3"})
VISUAL_SAMPLE_ENTRY_TYPES = HEVC_VISUAL_SAMPLE_ENTRY_TYPES | AVC_VISUAL_SAMPLE_ENTRY_TYPES
AVC_EXTENDED_CHROMA_PROFILES = frozenset({100, 110, 122, 144})


class ValidationError(ValueError):
    pass


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValidationError(message)


def is_finite_number(value: Any) -> bool:
    return type(value) in {int, float} and math.isfinite(value)


def object_without_duplicate_keys(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValidationError(f"duplicate JSON key: {key}")
        value[key] = item
    return value


def decode_json(data: bytes, path: str) -> dict[str, Any]:
    require(len(data) <= JSON_BYTES, f"{path} exceeds the JSON byte budget")
    def reject_nonstandard_number(value):
        raise ValidationError(f"{path} contains non-standard number {value}")

    try:
        value = json.loads(
            data.decode("utf-8"),
            object_pairs_hook=object_without_duplicate_keys,
            parse_constant=reject_nonstandard_number,
        )
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValidationError(f"{path} is not valid UTF-8 JSON: {error}") from error
    require(isinstance(value, dict), f"{path} root must be an object")
    return value


def exact_keys(
    value: dict[str, Any],
    *,
    required: set[str],
    optional: set[str] = frozenset(),
    context: str,
) -> None:
    keys = set(value)
    unknown = keys - required - optional
    missing = required - keys
    if unknown:
        raise ValidationError(
            f"{context} has unknown field {sorted(unknown)[0]}"
        )
    if missing:
        raise ValidationError(
            f"{context} is missing field {sorted(missing)[0]}"
        )


def valid_identifier(value: Any) -> bool:
    return (
        isinstance(value, str)
        and bool(value)
        and len(value) <= IDENTIFIER_MAX
        and value[0].isascii()
        and value[0].isalnum()
        and all(character in IDENTIFIER_CHARS for character in value)
    )


# Room View ground fields (`locus.room.view-ground.v1`,
# `locus.room.view-ground-keepout.v1`): their shared App floor and the
# authored floor-offset range, mirrored by SpacePackage in the viewer.
VIEW_GROUND_MINIMUM_APP = (1, 4, 4)
VIEW_GROUND_MAXIMUM_FLOOR_OFFSET_METERS = 100
VIEW_GROUND_FOOTPRINT_MINIMUM_APP = (1, 4, 5)
VIEW_MIDGROUND_VISIBILITY_MINIMUM_APP = (1, 4, 4)
VIEW_MIDGROUND_VISIBILITIES = {"all", "terrainOnly", "hidden"}
# Optional Room `destinationOpenings` and Experience `destinationOpeningID`,
# mirrored by SpacePackage.optionalViewOpeningsMinimumAppVersion. Earlier
# readers decode the openings key as required, reject a Room with no opening
# or with several unless an authored virtual-space Experience names one, and
# require every virtual-space Experience to name an opening.
OPTIONAL_VIEW_OPENINGS_MINIMUM_APP = (1, 4, 5)
# Room `textureFlow` (`locus.room.texture-flow.v1`), mirrored by
# SpacePackage.textureFlowMinimumAppVersion and PackageV2Store's
# `validate(_ textureFlow:)`. Count and speed limits are the View field's.
ROOM_TEXTURE_FLOW_MINIMUM_APP = (1, 4, 5)
# Room `tvs` (`locus.room.tv.v1`), mirrored by SpacePackage.tvMinimumAppVersion
# and PackageV2Store's `validate(_ tvs:)`. Takes precedence over every earlier
# floor (`videoSurfaces` 1.2.1, seat groups 1.2.0, sound 1.1.4).
ROOM_TV_MINIMUM_APP = (1, 4, 9)
ROOM_TV_MAXIMUM = 4
# Room `interactiveStates` (`locus.room.interactive-states.v1`), mirrored by
# SpacePackage.interactiveStatesMinimumAppVersion and runtime validation.
ROOM_INTERACTIVE_STATES_MINIMUM_APP = (1, 5, 1)
ROOM_INTERACTIVE_STATES_MAXIMUM_CONTROLS = 16
ROOM_INTERACTIVE_STATES_MAXIMUM_STATES = 8
ROOM_INTERACTIVE_STATES_KINDS = frozenset({"opening", "fire", "louvers", "mechanism"})
ROOM_INTERACTIVE_STATES_TIMINGS = frozenset({"easeInOut", "easeOut", "linear"})
ROOM_INTERACTIVE_IDENTIFIER_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}\Z")
# Flowing water, a View's `midground.flowingWater` and a Room's
# `flowingWater` (`locus.view.midground.flowing-water.v1`,
# `locus.room.flowing-water.v1`). Mirrors FlowingWaterDefinition in
# viewer/LocusViewer/Models/FlowingWaterDefinition.swift; keep both in sync.
FLOWING_WATER_MINIMUM_APP = (1, 4, 9)
FLOWING_WATER_MAXIMUM_ENTRIES = 16
FLOWING_WATER_MAXIMUM_WHITENESS = 1.5
FLOWING_WATER_MAXIMUM_SHELLS = 2
# Optional author multipliers of one entry: (field, lower, upper).
FLOWING_WATER_AMOUNTS = (
    ("ripple", 0.0, 1.0),
    ("speed", 0.25, 2.0),
    ("brightness", 0.0, 4.0),
    ("mist", 0.0, 2.0),
    ("spray", 0.0, 2.0),
)
FLOWING_WATER_MAXIMUM_PLUNGES = 8
FLOWING_WATER_PLUNGE_WIDTH_RANGE = (0.2, 20.0)
FLOWING_WATER_PLUNGE_HEIGHT_RANGE = (0.3, 30.0)
FLOWING_WATER_MAXIMUM_COORDINATE = 10000
FLOWING_WATER_MAXIMUM_YAW_DEGREES = 360
# View `ambientAnimations` (`locus.view.ambient-animations.v1`). Mirrors
# DestinationManifest.ambientAnimationsMinimumAppVersion and runtime validation.
VIEW_AMBIENT_ANIMATIONS_MINIMUM_APP = (1, 5, 2)
# View `interactiveStates` (`locus.view.interactive-states.v1`). Mirrors
# DestinationManifest.interactiveStatesMinimumAppVersion and runtime validation.
VIEW_INTERACTIVE_STATES_MINIMUM_APP = (1, 5, 2)
# Room `repeatableModules` (`locus.room.repeatable-modules.v1`, App 1.6.3+).
# Mirrors SpacePackage.repeatableModulesMinimumAppVersion and runtime validation.
REPEATABLE_MODULES_MINIMUM_APP = (1, 6, 3)
REPEATABLE_MODULES_MAXIMUM = 16
REPEATABLE_MODULE_MAX_POSES_PER_MODULE = 256
REPEATABLE_MODULE_MAX_TOTAL_POSES = 512
REPEATABLE_MODULE_MAX_SHADOW_CUTOFF_METERS = 1000.0
REPEATABLE_MODULE_MAX_POSITION_METERS = 2000.0
REPEATABLE_MODULE_MAX_SCALE = 100.0
# Room `atmosphericMist` (`locus.room.atmospheric-mist.v1`, App 1.6.3+) and
# View `midground.atmosphericMist` (`locus.view.midground.atmospheric-mist.v1`, App 1.7.1+).
# Mirrors SpacePackage / DestinationManifest.Midground and runtime validation.
ATMOSPHERIC_MIST_MINIMUM_APP = (1, 6, 3)
VIEW_MIDGROUND_ATMOSPHERIC_MIST_MINIMUM_APP = (1, 7, 1)
VIEW_MIDGROUND_SUN_SHADOW_MAP_MINIMUM_APP = (1, 7, 1)
VIEW_MIDGROUND_SHADOW_CASTERS_MINIMUM_APP = (1, 7, 1)
VIEW_SUN_SHADOW_MAP_MAX_SPAN_METERS = 4000.0
VIEW_SUN_SHADOW_MAP_BASE_HEIGHT_RANGE = (-1000.0, 1000.0)
VIEW_SUN_SHADOW_MAP_MAX_HEIGHT_METERS = 1000.0
VIEW_SUN_SHADOW_MAP_SOFTNESS_RANGE = (0.1, 50.0)
MIDGROUND_SHADOW_CASTERS_MAXIMUM_PREFIXES = 32
# Room `ambientAnimations[].luminaireGroupID` (App 1.6.3+).
LUMINAIRE_LINKED_ANIMATION_MINIMUM_APP = (1, 6, 3)
ATMOSPHERIC_MIST_MAX_START_METERS = 1000.0
ATMOSPHERIC_MIST_MAX_END_METERS = 2000.0
VIEW_ATMOSPHERIC_MIST_MAX_END_METERS = 4000.0
ATMOSPHERIC_MIST_CURVE_EXPONENT_RANGE = (0.25, 4.0)
ATMOSPHERIC_MIST_HORIZON_HEIGHT_RANGE = (-500.0, 500.0)
ATMOSPHERIC_MIST_MAX_HEIGHT_FALLOFF_METERS = 500.0
VIEW_ATMOSPHERIC_MIST_MAX_HEIGHT_FALLOFF_METERS = 2000.0
ATMOSPHERIC_MIST_TINT_RANGE = (0.0, 2.0)


def requires_optional_view_openings_reader(spaces, experiences) -> bool:
    """Whether an App below 1.4.5 would refuse these Rooms/Experiences."""
    virtual = [
        experience for experience in experiences
        if "virtual-space" in (experience.get("supportedModes") or [])
    ]
    if any(
        (experience.get("composition") or {}).get("destinationOpeningID") is None
        for experience in virtual
    ):
        return True
    authored = {experience.get("spaceID") for experience in virtual}
    for space_id, space in spaces.items():
        openings = space.get("destinationOpenings", [])
        if not openings or (len(openings) > 1 and space_id not in authored):
            return True
    return False


def parse_version(value: Any, field: str) -> tuple[int, int, int]:
    require(isinstance(value, str), f"{field} must be a semantic version")
    parts = value.split(".")
    require(
        len(parts) == 3 and all(part and part.isascii() and part.isdigit() for part in parts),
        f"{field} must contain exactly three numeric components",
    )
    return tuple(int(part) for part in parts)


def canonical_sha256(value: Any) -> bool:
    return isinstance(value, str) and len(value) == 64 and set(value) <= SHA256_CHARS


def safe_path(raw: str, *, allow_manifest: bool, directory: bool = False) -> str:
    require(isinstance(raw, str), "ZIP paths must be strings")
    value = raw[:-1] if directory and raw.endswith("/") else raw
    components = value.split("/")
    require(value, f"unsafe archive path: {raw!r}")
    require(unicodedata.normalize("NFC", value) == value, f"non-NFC path: {raw}")
    require(len(value.encode("utf-8")) <= PATH_BYTES, f"path is too long: {raw}")
    require(not value.startswith("/") and "\\" not in value, f"unsafe archive path: {raw}")
    require(not any(ord(character) < 32 or ord(character) == 127 for character in value),
            f"control character in path: {raw!r}")
    require(
        all(
            component not in {"", ".", ".."}
            and len(component.encode("utf-8")) <= COMPONENT_BYTES
            for component in components
        ),
        f"unsafe archive path: {raw}",
    )
    require(
        (allow_manifest and value == "locusplace.json") or components[0] == "catalog",
        f"path is outside the .locusplace namespace: {raw}",
    )
    return value


def collision_key(path: str) -> str:
    return unicodedata.normalize("NFC", path).casefold()


def is_symlink(info: zipfile.ZipInfo) -> bool:
    return stat.S_IFMT(info.external_attr >> 16) == stat.S_IFLNK


def stream_member(
    archive: zipfile.ZipFile,
    info: zipfile.ZipInfo,
    *,
    maximum: int,
    capture: int = 0,
) -> tuple[str, bytes]:
    digest = hashlib.sha256()
    size = 0
    prefix = bytearray()
    try:
        with archive.open(info, "r") as source:
            while chunk := source.read(1024 * 1024):
                size += len(chunk)
                require(size <= maximum, f"{info.filename} expanded past its budget")
                digest.update(chunk)
                if len(prefix) < capture:
                    prefix.extend(chunk[: capture - len(prefix)])
    except (RuntimeError, zipfile.BadZipFile, NotImplementedError) as error:
        raise ValidationError(f"cannot read {info.filename}: {error}") from error
    require(size == info.file_size, f"{info.filename} size changed while reading")
    return digest.hexdigest(), bytes(prefix)


def calculate_content_hash(records: list[dict[str, Any]]) -> str:
    """Return the v1 envelope hash for normalized file records."""
    canonical = bytearray()
    for record in sorted(records, key=lambda item: item["path"]):
        canonical.extend(record["path"].encode("utf-8"))
        canonical.append(0)
        canonical.extend(str(record["byteCount"]).encode("ascii"))
        canonical.append(0)
        canonical.extend(record["sha256"].encode("ascii"))
        canonical.append(0)
    return hashlib.sha256(canonical).hexdigest()


def validate_envelope(data: bytes, current_app_version: str) -> dict[str, Any]:
    manifest = decode_json(data, "locusplace.json")
    exact_keys(
        manifest,
        required={
            "formatVersion", "packageID", "contentVersion", "minimumAppVersion",
            "contents", "files", "contentHash",
        },
        context="locusplace.json",
    )
    require(type(manifest["formatVersion"]) is int and manifest["formatVersion"] == 1,
            "unsupported .locusplace formatVersion")
    require(valid_identifier(manifest["packageID"]), "invalid packageID")
    parse_version(manifest["contentVersion"], "contentVersion")
    minimum = parse_version(manifest["minimumAppVersion"], "minimumAppVersion")
    current = parse_version(current_app_version, "currentAppVersion")
    require(minimum <= current, f"package requires Locus {manifest['minimumAppVersion']}")

    contents = manifest["contents"]
    require(isinstance(contents, dict), "contents must be an object")
    exact_keys(
        contents,
        required={"destinationIDs", "spaceIDs", "experienceIDs"},
        optional={"sceneIDs"},
        context="contents",
    )
    all_ids = []
    for field in ("destinationIDs", "spaceIDs", "experienceIDs", "sceneIDs"):
        if field == "sceneIDs" and field not in contents:
            continue
        values = contents[field]
        require(isinstance(values, list), f"contents.{field} must be an array")
        require(all(valid_identifier(item) for item in values), f"contents.{field} has invalid ID")
        all_ids.extend(values)
    require(all_ids, "a .locusplace must contain content")
    require(len(set(all_ids)) == len(all_ids), "content IDs must be unique")

    records = manifest["files"]
    require(isinstance(records, list), "files must be an array")
    seen = set()
    normalized_records = []
    for index, record in enumerate(records):
        require(isinstance(record, dict), f"files[{index}] must be an object")
        exact_keys(
            record,
            required={"path", "byteCount", "sha256"},
            context=f"files[{index}]",
        )
        path = safe_path(record["path"], allow_manifest=False)
        key = collision_key(path)
        require(key not in seen, f"duplicate or colliding file path: {path}")
        seen.add(key)
        require(type(record["byteCount"]) is int and record["byteCount"] >= 0,
                f"invalid byteCount for {path}")
        require(canonical_sha256(record["sha256"]), f"invalid SHA-256 for {path}")
        normalized_records.append(record)

    calculated = calculate_content_hash(normalized_records)
    require(canonical_sha256(manifest["contentHash"]), "invalid contentHash")
    require(calculated == manifest["contentHash"], "contentHash mismatch")
    return manifest


def read_exact(source: BinaryIO, count: int, message: str) -> bytes:
    data = source.read(count)
    require(len(data) == count, message)
    return data


def png_filtered_layout(
    width: int, height: int, bit_depth: int, channels: int, interlace: int
) -> tuple[int, list[int]]:
    bits_per_pixel = bit_depth * channels
    filters: list[int] = []
    total = 0

    def add_pass(pass_width: int, pass_height: int) -> None:
        nonlocal total
        if pass_width <= 0 or pass_height <= 0:
            return
        row_bytes = (pass_width * bits_per_pixel + 7) // 8
        for _ in range(pass_height):
            filters.append(total)
            total += 1 + row_bytes

    if interlace == 0:
        add_pass(width, height)
    else:
        starts_x = (0, 4, 0, 2, 0, 1, 0)
        starts_y = (0, 0, 4, 0, 2, 0, 1)
        steps_x = (8, 8, 4, 4, 2, 2, 1)
        steps_y = (8, 8, 8, 4, 4, 2, 2)
        for start_x, start_y, step_x, step_y in zip(
            starts_x, starts_y, steps_x, steps_y
        ):
            pass_width = (
                0 if width <= start_x
                else (width - start_x + step_x - 1) // step_x
            )
            pass_height = (
                0 if height <= start_y
                else (height - start_y + step_y - 1) // step_y
            )
            add_pass(pass_width, pass_height)
    return total, filters


def png_dimensions(source: BinaryIO, file_size: int, path: str) -> tuple[int, int]:
    require(
        read_exact(source, 8, f"malformed PNG: {path}") == b"\x89PNG\r\n\x1a\n",
        f"malformed PNG: {path}",
    )
    width = height = None
    decompressor = zlib.decompressobj()
    decompressed = 0
    expected = None
    saw_idat = False
    saw_iend = False
    saw_palette = False
    filter_positions: list[int] = []
    next_filter = 0

    def validate_filters(decoded: bytes, starting_at: int) -> None:
        nonlocal next_filter
        ending_at = starting_at + len(decoded)
        while (next_filter < len(filter_positions)
               and filter_positions[next_filter] < ending_at):
            position = filter_positions[next_filter]
            require(position >= starting_at and decoded[position - starting_at] <= 4,
                    f"PNG scanline filter is invalid: {path}")
            next_filter += 1

    while source.tell() < file_size:
        length, = struct.unpack(">I", read_exact(source, 4, f"truncated PNG: {path}"))
        kind = read_exact(source, 4, f"truncated PNG: {path}")
        require(length <= FILE_BYTES, f"PNG chunk is too large: {path}")
        data = read_exact(source, length, f"truncated PNG: {path}")
        declared_crc, = struct.unpack(
            ">I", read_exact(source, 4, f"truncated PNG: {path}")
        )
        require(
            zlib.crc32(data, zlib.crc32(kind)) & 0xFFFFFFFF == declared_crc,
            f"PNG checksum mismatch: {path}",
        )
        if width is None:
            require(kind == b"IHDR" and length == 13, f"malformed PNG: {path}")
            width, height, bit_depth, color_type, compression, filtering, interlace = (
                struct.unpack(">IIBBBBB", data)
            )
            allowed_depths = {
                0: {1, 2, 4, 8, 16}, 2: {8, 16}, 3: {1, 2, 4, 8},
                4: {8, 16}, 6: {8, 16},
            }
            require(
                width > 0 and height > 0
                and color_type in allowed_depths
                and bit_depth in allowed_depths[color_type]
                and compression == 0 and filtering == 0 and interlace in {0, 1},
                f"unsupported PNG encoding: {path}",
            )
            require(
                width <= IMAGE_DIMENSION
                and height <= IMAGE_DIMENSION
                and width * height <= IMAGE_PIXELS,
                f"image budget exceeded: {path}",
            )
            channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[color_type]
            expected, filter_positions = png_filtered_layout(
                width, height, bit_depth, channels, interlace
            )
            continue
        if kind == b"PLTE":
            require(not saw_idat and length > 0 and length % 3 == 0,
                    f"malformed PNG palette: {path}")
            saw_palette = True
        elif kind == b"IDAT":
            saw_idat = True
            remaining = expected - decompressed + 1
            try:
                decoded = decompressor.decompress(data, max(1, remaining))
            except zlib.error as error:
                raise ValidationError(f"PNG pixel payload is malformed: {path}") from error
            validate_filters(decoded, decompressed)
            decompressed += len(decoded)
            require(
                decompressed <= expected and not decompressor.unconsumed_tail,
                f"PNG pixel payload exceeds dimensions: {path}",
            )
        elif kind == b"IEND":
            require(length == 0 and saw_idat, f"malformed PNG ending: {path}")
            try:
                decoded = decompressor.flush(max(1, expected - decompressed + 1))
            except zlib.error as error:
                raise ValidationError(f"PNG pixel payload is malformed: {path}") from error
            validate_filters(decoded, decompressed)
            decompressed += len(decoded)
            require(
                decompressor.eof and decompressed == expected
                and not decompressor.unused_data
                and next_filter == len(filter_positions),
                f"PNG pixel payload is incomplete: {path}",
            )
            saw_iend = True
            break
        elif 65 <= kind[0] <= 90:
            raise ValidationError(f"unsupported critical PNG chunk {kind!r}: {path}")
    require(saw_iend and source.tell() == file_size, f"truncated or trailing PNG: {path}")
    if color_type == 3:
        require(saw_palette, f"indexed PNG has no palette: {path}")
    return width, height


def jpeg_dimensions(source: BinaryIO, file_size: int, path: str, components=None) -> tuple[int, int]:
    require(read_exact(source, 2, f"malformed JPEG: {path}") == b"\xff\xd8",
            f"malformed JPEG: {path}")
    width = height = None
    while source.tell() < file_size:
        prefix = read_exact(source, 1, f"truncated JPEG: {path}")
        require(prefix == b"\xff", f"malformed JPEG marker stream: {path}")
        marker = 0xFF
        while marker == 0xFF:
            marker = read_exact(source, 1, f"truncated JPEG: {path}")[0]
        require(marker not in {0x00, 0xD8, 0xD9}, f"malformed JPEG marker: {path}")
        if marker in {0x01, *range(0xD0, 0xD8)}:
            continue
        length, = struct.unpack(">H", read_exact(source, 2, f"truncated JPEG: {path}"))
        require(length >= 2, f"malformed JPEG segment: {path}")
        segment = read_exact(source, length - 2, f"truncated JPEG: {path}")
        if marker in SOF_MARKERS:
            require(len(segment) >= 6, f"malformed JPEG frame: {path}")
            height, width = struct.unpack(">HH", segment[1:5])
            if components is not None:
                components.append(segment[5])
            require(width > 0 and height > 0, f"malformed JPEG frame: {path}")
        if marker == 0xDA:
            require(width is not None, f"JPEG dimensions unavailable: {path}")
            # The first FF D9 after SOS must be the last two bytes of the file.
            # bytes.find replaces a per-byte Python loop (the hot spot of a
            # cold publication, #1426); the byte carried over from the previous
            # chunk keeps a pair split across a chunk boundary visible.
            previous = b""
            while chunk := source.read(64 * 1024):
                found = (previous + chunk).find(b"\xff\xd9")
                if found >= 0:
                    require(
                        found + 2 - len(previous) == len(chunk) and not source.read(1),
                        f"JPEG has trailing bytes: {path}",
                    )
                    return width, height
                previous = chunk[-1:]
            raise ValidationError(f"JPEG pixel payload is incomplete: {path}")
    raise ValidationError(f"JPEG pixel payload is incomplete: {path}")


def opaque_grayscale_image(archive, info, path):
    """ImageIO's one-channel admission for near-orbit cloud/region masks."""
    with archive.open(info) as source:
        signature = source.read(8)
        source.seek(0)
        if signature != b'\x89PNG\r\n\x1a\n':
            components = []
            jpeg_dimensions(source, info.file_size, path, components)
            return bool(components) and components[-1] == 1
        _, _, _, color_type = png_ihdr(archive, info, path)
        if color_type != 0:
            return False
        source.seek(8)
        while source.tell() < info.file_size:
            length, kind = struct.unpack('>I4s', read_exact(source, 8, path))
            if kind == b'tRNS':
                return False
            source.seek(length + 4, 1)
        return True


def require_imageio_decode(source: BinaryIO, path: str, suffix: str) -> None:
    """Force macOS ImageIO to decode pixels, matching the shipping importer."""
    sips = shutil.which("sips")
    require(sips is not None, "macOS sips is required for complete image validation")
    try:
        source.seek(0)
    except (OSError, ValueError) as error:
        raise ValidationError(f"image payload cannot be reread: {path}") from error
    with tempfile.TemporaryDirectory(prefix="locusplace-image-") as directory:
        root = Path(directory)
        input_path = root / f"source{suffix}"
        output_path = root / "decoded.png"
        with input_path.open("wb") as output:
            shutil.copyfileobj(source, output, length=1024 * 1024)
        try:
            decoded = subprocess.run(
                [
                    sips,
                    "-s", "format", "png",
                    "-z", "1", "2",
                    str(input_path),
                    "--out", str(output_path),
                ],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=180,
                check=False,
            )
        except subprocess.TimeoutExpired as error:
            raise ValidationError(f"image decode exceeded its time budget: {path}") from error
        require(
            decoded.returncode == 0
            and output_path.is_file()
            and output_path.stat().st_size > 0,
            f"ImageIO could not decode the complete pixel payload: {path}",
        )


def raster_image_dimensions(data: bytes, path: str) -> tuple[int, int]:
    """Validate a complete public JPEG/PNG and return its decoded dimensions."""
    source = io.BytesIO(data)
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        dimensions = png_dimensions(source, len(data), path)
        suffix = ".png"
    elif data.startswith(b"\xff\xd8"):
        dimensions = jpeg_dimensions(source, len(data), path)
        suffix = ".jpg"
    else:
        raise ValidationError(f"unsupported image content: {path}")
    require_imageio_decode(source, path, suffix)
    return dimensions


def exr_channel_names(value: bytes, path: str) -> set[str]:
    offset = 0
    channels: set[str] = set()
    while offset < len(value):
        end = value.find(b"\0", offset)
        require(end >= 0, f"EXR channel list is incomplete: {path}")
        raw_name = value[offset:end]
        offset = end + 1
        if not raw_name:
            require(offset == len(value), f"EXR channel list has trailing data: {path}")
            break
        try:
            name = raw_name.decode("ascii")
        except UnicodeDecodeError as error:
            raise ValidationError(f"EXR channel name is malformed: {path}") from error
        require(name not in channels and offset + 16 <= len(value),
                f"EXR channel list is malformed: {path}")
        pixel_type, = struct.unpack("<I", value[offset:offset + 4])
        p_linear = value[offset + 4]
        reserved = value[offset + 5:offset + 8]
        x_sampling, y_sampling = struct.unpack("<II", value[offset + 8:offset + 16])
        require(
            name in {"R", "G", "B", "A"} and pixel_type == 1
            and p_linear in {0, 1} and reserved == b"\0\0\0"
            and x_sampling == 1 and y_sampling == 1,
            f"EXR must contain only full-resolution half-float RGB(A): {path}",
        )
        channels.add(name)
        offset += 16
    require({"R", "G", "B"} <= channels and channels <= {"R", "G", "B", "A"},
            f"EXR must contain half-float RGB channels: {path}")
    return channels


EXR_LINES_PER_CHUNK = {0: 1, 2: 1, 3: 16}
EXR_CHUNK_DECODE_BYTES = 16 * 1024 * 1024


def exr_stream_dimensions(
    source: BinaryIO, file_size: int, path: str
) -> tuple[int, int]:
    require(read_exact(source, 4, f"malformed EXR: {path}") == b"v/1\x01",
            f"malformed EXR: {path}")
    version_word, = struct.unpack("<I", read_exact(source, 4, f"truncated EXR: {path}"))
    require(version_word == 2, f"unsupported EXR version or layout: {path}")
    attributes: dict[str, tuple[str, bytes]] = {}

    def cstring() -> str:
        value = bytearray()
        while source.tell() < min(file_size, EXR_HEADER_BYTES):
            byte = read_exact(source, 1, f"EXR header is incomplete: {path}")
            if byte == b"\0":
                try:
                    return value.decode("utf-8")
                except UnicodeDecodeError as error:
                    raise ValidationError(f"EXR header is malformed: {path}") from error
            value.extend(byte)
        raise ValidationError(f"EXR header exceeds its byte budget: {path}")

    while source.tell() < min(file_size, EXR_HEADER_BYTES):
        name = cstring()
        if not name:
            break
        kind = cstring()
        size, = struct.unpack("<I", read_exact(source, 4, f"EXR header is incomplete: {path}"))
        require(name not in attributes and source.tell() + size <= EXR_HEADER_BYTES,
                f"EXR header is malformed: {path}")
        attributes[name] = (kind, read_exact(source, size, f"EXR header is incomplete: {path}"))
    else:
        raise ValidationError(f"EXR header is incomplete: {path}")

    channels_type, channels_value = attributes.get("channels", (None, None))
    compression_type, compression_value = attributes.get("compression", (None, None))
    window_type, window_value = attributes.get("dataWindow", (None, None))
    require(channels_type == "chlist" and channels_value is not None,
            f"EXR channels are missing: {path}")
    channel_names = exr_channel_names(channels_value, path)
    require(compression_type == "compression" and compression_value is not None
            and len(compression_value) == 1,
            f"EXR compression is missing: {path}")
    compression = compression_value[0]
    require(compression in EXR_LINES_PER_CHUNK, f"unsupported EXR compression: {path}")
    require(window_type == "box2i" and window_value is not None and len(window_value) == 16,
            f"EXR dataWindow is missing: {path}")
    min_x, min_y, max_x, max_y = struct.unpack("<iiii", window_value)
    require(max_x >= min_x and max_y >= min_y, f"invalid EXR dataWindow: {path}")
    width, height = max_x - min_x + 1, max_y - min_y + 1
    lines_per_chunk = EXR_LINES_PER_CHUNK[compression]
    chunk_count = (height + lines_per_chunk - 1) // lines_per_chunk
    require(chunk_count > 0 and source.tell() + 8 * chunk_count <= file_size,
            f"EXR chunk table is incomplete: {path}")
    offsets = [
        struct.unpack("<Q", read_exact(source, 8, f"EXR chunk table is incomplete: {path}"))[0]
        for _ in range(chunk_count)
    ]
    data_start = source.tell()
    require(len(set(offsets)) == chunk_count and min(offsets) >= data_start,
            f"EXR chunk table is malformed: {path}")
    expected_y = {min_y + index * lines_per_chunk for index in range(chunk_count)}
    actual_y = set()
    final_end = data_start
    sorted_offsets = sorted(offsets)
    for index, chunk_offset in enumerate(sorted_offsets):
        require(chunk_offset + 8 <= file_size, f"EXR chunk offset is invalid: {path}")
        try:
            source.seek(chunk_offset)
        except (OSError, ValueError) as error:
            raise ValidationError(f"EXR chunk offset is unreadable: {path}") from error
        y, packed_size = struct.unpack(
            "<iI", read_exact(source, 8, f"EXR chunk is incomplete: {path}")
        )
        chunk_end = chunk_offset + 8 + packed_size
        next_offset = sorted_offsets[index + 1] if index + 1 < chunk_count else file_size
        require(
            packed_size > 0 and chunk_end <= next_offset and chunk_end <= file_size,
            f"EXR chunk payload is incomplete or overlapping: {path}",
        )
        rows = min(lines_per_chunk, max_y - y + 1)
        expected_size = rows * width * len(channel_names) * 2
        require(rows > 0 and expected_size <= EXR_CHUNK_DECODE_BYTES,
                f"EXR decoded chunk exceeds its byte budget: {path}")
        payload = read_exact(
            source, packed_size, f"EXR chunk payload is incomplete: {path}"
        )
        if compression == 0 or packed_size == expected_size:
            require(packed_size == expected_size,
                    f"EXR raw chunk has the wrong size: {path}")
        else:
            decoder = zlib.decompressobj()
            try:
                decoded = decoder.decompress(payload, expected_size + 1)
                decoded += decoder.flush(expected_size + 1 - len(decoded))
            except zlib.error as error:
                raise ValidationError(
                    f"EXR ZIP chunk is malformed: {path}"
                ) from error
            require(
                decoder.eof and not decoder.unconsumed_tail
                and not decoder.unused_data and len(decoded) == expected_size,
                f"EXR ZIP chunk is malformed: {path}",
            )
        actual_y.add(y)
        final_end = max(final_end, chunk_end)
    require(actual_y == expected_y and final_end == file_size,
            f"EXR scanline chunks are incomplete: {path}")
    return width, height


def exr_dimensions(data: bytes, path: str) -> tuple[int, int]:
    source = io.BytesIO(data)
    dimensions = exr_stream_dimensions(source, len(data), path)
    require_imageio_decode(source, path, ".exr")
    return dimensions


def image_dimensions(data: bytes, path: str) -> tuple[int, int]:
    """Validate a complete supported USDZ texture."""
    if data.startswith(b"v/1\x01"):
        return exr_dimensions(data, path)
    return raster_image_dimensions(data, path)


def stream_image_dimensions(
    source: BinaryIO, file_size: int, path: str, *, allow_exr: bool
) -> tuple[int, int]:
    signature = read_exact(source, min(8, file_size), f"image is empty: {path}")
    source.seek(0)
    if signature.startswith(b"\x89PNG\r\n\x1a\n"):
        dimensions = png_dimensions(source, file_size, path)
        suffix = ".png"
    elif signature.startswith(b"\xff\xd8"):
        dimensions = jpeg_dimensions(source, file_size, path)
        suffix = ".jpg"
    elif allow_exr and signature.startswith(b"v/1\x01"):
        dimensions = exr_stream_dimensions(source, file_size, path)
        suffix = ".exr"
    else:
        raise ValidationError(f"unsupported image content: {path}")
    require_imageio_decode(source, path, suffix)
    return dimensions


def archive_image_dimensions(
    archive: zipfile.ZipFile,
    info: zipfile.ZipInfo,
    path: str,
    *,
    allow_exr: bool,
) -> tuple[int, int]:
    with archive.open(info) as source:
        return stream_image_dimensions(
            source, info.file_size, path, allow_exr=allow_exr
        )


def add_pixels(
    total: int, dimensions: tuple[int, int], path: str, *, maximum_dimension: int,
    maximum_total: int,
) -> int:
    width, height = dimensions
    pixels = width * height
    require(
        width > 0 and height > 0
        and width <= maximum_dimension and height <= maximum_dimension
        and pixels <= IMAGE_PIXELS and total + pixels <= maximum_total,
        f"image budget exceeded: {path}",
    )
    return total + pixels


def skip_mp4_payload(source: BinaryIO, count: int, path: str) -> None:
    """Discard `count` bytes from an MP4 box payload in bounded chunks.

    Used for boxes we don't need to inspect — notably 'mdat', which can be
    up to the 128 MiB media asset limit and must never be materialized.
    """
    remaining = count
    while remaining > 0:
        chunk = source.read(min(remaining, 1024 * 1024))
        require(chunk, f"truncated MP4 payload: {path}")
        remaining -= len(chunk)


def mp4_box_header(
    source: BinaryIO, remaining: int, path: str
) -> tuple[bytes, int, int]:
    """Read one MP4 box header, handling 32-bit and 64-bit `largesize`.

    `remaining` bounds the enclosing region so a size==0 "extends to the end
    of the enclosing box" header can be resolved. Returns
    (box_type, payload_size, header_size).
    """
    require(remaining >= 8, f"truncated MP4 box header: {path}")
    head = read_exact(source, 8, f"truncated MP4 box header: {path}")
    size, box_type = struct.unpack(">I4s", head)
    header_size = 8
    if size == 1:
        require(remaining >= 16, f"truncated MP4 64-bit box size: {path}")
        size, = struct.unpack(
            ">Q", read_exact(source, 8, f"truncated MP4 64-bit box size: {path}")
        )
        header_size = 16
    if size == 0:
        payload_size = remaining - header_size
    else:
        require(size >= header_size, f"malformed MP4 box size: {path}")
        payload_size = size - header_size
    require(header_size + payload_size <= remaining, f"MP4 box exceeds its container: {path}")
    return box_type, payload_size, header_size


def mp4_moov_payload(archive: zipfile.ZipFile, info: zipfile.ZipInfo, path: str) -> bytes:
    """Return the raw payload of an MP4's top-level 'moov' box.

    Walks the top-level box list with bounded, forward-only reads, skipping
    every other box (notably 'mdat', which is never materialized) whether it
    falls before or after 'moov'. The structural 'moov' subtree itself is
    small by construction, so it is capped and read fully into memory for
    simple in-memory parsing of its children.
    """
    moov_payload: bytes | None = None
    with archive.open(info) as source:
        remaining = info.file_size
        while remaining > 0:
            box_type, payload_size, header_size = mp4_box_header(source, remaining, path)
            remaining -= header_size
            if box_type == b"moov" and moov_payload is None:
                require(payload_size <= MP4_MOOV_BYTES, f"MP4 moov box is too large: {path}")
                moov_payload = read_exact(source, payload_size, f"truncated MP4 moov box: {path}")
            else:
                skip_mp4_payload(source, payload_size, path)
            remaining -= payload_size
    require(moov_payload is not None, f"media video has no MP4 moov box: {path}")
    return moov_payload


def mp4_child_boxes(data: bytes, path: str):
    """Yield (box_type, payload) for each box in an in-memory MP4 container.

    Only used on already-bounded content (the 'moov' subtree and its
    descendants), so it is safe to slice `data` directly.
    """
    offset = 0
    total = len(data)
    while offset < total:
        require(offset + 8 <= total, f"truncated MP4 box header: {path}")
        size, box_type = struct.unpack_from(">I4s", data, offset)
        header_size = 8
        if size == 1:
            require(offset + 16 <= total, f"truncated MP4 64-bit box size: {path}")
            size, = struct.unpack_from(">Q", data, offset + 8)
            header_size = 16
        require(size == 0 or size >= header_size, f"malformed MP4 box size: {path}")
        end = total if size == 0 else offset + size
        require(offset + header_size <= end <= total, f"MP4 box exceeds its container: {path}")
        yield box_type, data[offset + header_size:end]
        offset = end


def mp4_first_child(data: bytes | None, wanted: bytes, path: str) -> bytes | None:
    if data is None:
        return None
    for box_type, payload in mp4_child_boxes(data, path):
        if box_type == wanted:
            return payload
    return None


def mp4_visual_sample_entry(moov_payload: bytes, path: str) -> tuple[bytes, bytes] | None:
    """Return (sample_entry_type, sample_entry_payload) for the first
    HEVC/H.264 visual sample entry found in any 'trak' of `moov_payload`, in
    document order, or None if there isn't one (e.g. an audio-only file).
    """
    for box_type, trak in mp4_child_boxes(moov_payload, path):
        if box_type != b"trak":
            continue
        mdia = mp4_first_child(trak, b"mdia", path)
        minf = mp4_first_child(mdia, b"minf", path)
        stbl = mp4_first_child(minf, b"stbl", path)
        stsd = mp4_first_child(stbl, b"stsd", path)
        if stsd is None:
            continue
        require(len(stsd) >= 8, f"malformed MP4 stsd box: {path}")
        for entry_type, entry in mp4_child_boxes(stsd[8:], path):
            if entry_type in VISUAL_SAMPLE_ENTRY_TYPES:
                return entry_type, entry
    return None


def require_hevc_pixel_format(entry_payload: bytes, path: str) -> None:
    """Enforce 8-bit 4:2:0 from an HEVCDecoderConfigurationRecord ('hvcC').

    Field layout is ISO/IEC 14496-15 8.3.3.1.2: chromaFormat is the low 2
    bits of byte 16 (after configurationVersion, the profile/tier/level
    fields, and the reserved+min_spatial_segmentation_idc/parallelismType
    bytes); bitDepthLumaMinus8 and bitDepthChromaMinus8 are the low 3 bits
    of bytes 17 and 18 respectively.
    """
    require(len(entry_payload) >= VISUAL_SAMPLE_ENTRY_FIXED_BYTES,
            f"malformed MP4 visual sample entry: {path}")
    config = mp4_first_child(
        entry_payload[VISUAL_SAMPLE_ENTRY_FIXED_BYTES:], b"hvcC", path
    )
    require(config is not None, f"media video has no hvcC box: {path}")
    require(len(config) >= 19, f"malformed MP4 hvcC box: {path}")
    chroma_format = config[16] & 0x03
    bit_depth_luma = config[17] & 0x07
    bit_depth_chroma = config[18] & 0x07
    require(
        chroma_format == 1,
        "media video must be 8-bit 4:2:0 limited-range HEVC/H.264: "
        f"{path} (chromaFormat {chroma_format})",
    )
    require(
        bit_depth_luma == 0 and bit_depth_chroma == 0,
        "media video must be 8-bit 4:2:0 limited-range HEVC/H.264: "
        f"{path} (bitDepth {bit_depth_luma + 8}/{bit_depth_chroma + 8})",
    )


def require_avc_pixel_format(entry_payload: bytes, path: str) -> None:
    """Enforce 8-bit 4:2:0 from an AVCDecoderConfigurationRecord ('avcC').

    Baseline/Main-profile records (ISO/IEC 14496-15 5.2.4.1.1) have no
    chroma/bit-depth fields at all and are 4:2:0 8-bit by definition; only
    the High-profile family (100/110/122/144) carries the trailing
    chroma_format/bit_depth_* bytes, which sit after the variable-length SPS
    and PPS NALU lists.
    """
    require(len(entry_payload) >= VISUAL_SAMPLE_ENTRY_FIXED_BYTES,
            f"malformed MP4 visual sample entry: {path}")
    config = mp4_first_child(
        entry_payload[VISUAL_SAMPLE_ENTRY_FIXED_BYTES:], b"avcC", path
    )
    require(config is not None, f"media video has no avcC box: {path}")
    require(len(config) >= 6, f"malformed MP4 avcC box: {path}")
    profile_idc = config[1]
    offset = 6
    for _ in range(config[5] & 0x1F):  # numOfSequenceParameterSets
        require(offset + 2 <= len(config), f"malformed MP4 avcC box: {path}")
        length, = struct.unpack_from(">H", config, offset)
        offset += 2 + length
        require(offset <= len(config), f"malformed MP4 avcC box: {path}")
    require(offset < len(config), f"malformed MP4 avcC box: {path}")
    num_pps = config[offset]
    offset += 1
    for _ in range(num_pps):
        require(offset + 2 <= len(config), f"malformed MP4 avcC box: {path}")
        length, = struct.unpack_from(">H", config, offset)
        offset += 2 + length
        require(offset <= len(config), f"malformed MP4 avcC box: {path}")
    if profile_idc not in AVC_EXTENDED_CHROMA_PROFILES:
        return  # baseline/main: 4:2:0 8-bit by definition, nothing more to check
    require(offset + 3 <= len(config), f"malformed MP4 avcC box: {path}")
    chroma_format = config[offset] & 0x03
    bit_depth_luma = config[offset + 1] & 0x07
    bit_depth_chroma = config[offset + 2] & 0x07
    require(
        chroma_format == 1 and bit_depth_luma == 0 and bit_depth_chroma == 0,
        "media video must be 8-bit 4:2:0 limited-range HEVC/H.264: "
        f"{path} (chromaFormat {chroma_format}, "
        f"bitDepth {bit_depth_luma + 8}/{bit_depth_chroma + 8})",
    )


def require_limited_range_color(entry_payload: bytes, path: str) -> None:
    """Reject a full-range 'colr' box of type 'nclx' if present.

    ISO/IEC 14496-12: the full_range_flag is the top bit of the byte after
    the three colour-description fields. A 'colr' box is optional and any
    non-'nclx' colour_type is left alone.
    """
    colr = mp4_first_child(
        entry_payload[VISUAL_SAMPLE_ENTRY_FIXED_BYTES:], b"colr", path
    )
    if colr is None:
        return
    require(len(colr) >= 4, f"malformed MP4 colr box: {path}")
    if colr[0:4] != b"nclx":
        return
    require(len(colr) >= 11, f"malformed MP4 colr box: {path}")
    require(
        colr[10] & 0x80 == 0,
        "media video must be 8-bit 4:2:0 limited-range HEVC/H.264: "
        f"{path} (full-range color)",
    )


def require_media_video_pixel_format(
    archive: zipfile.ZipFile, info: zipfile.ZipInfo, path: str
) -> None:
    """Reject a media video asset that is not 8-bit 4:2:0 limited-range.

    Regression guard for #157-adjacent-2026-09-11: an animated View's
    main.mp4 was encoded by feeding rgb24 raw frames to libx265 without
    `format=yuv420p`, producing HEVC 4:4:4 (gbrp) full-range video. That
    passed the container-signature-only check below and imported, but
    visionOS decoded it with wrong colours. The repo's own encoders
    (cut_media_loop.py, stitch_sector_tiles.py) already force yuv420p and
    tv range; this enforces the same contract on import.
    """
    moov_payload = mp4_moov_payload(archive, info, path)
    entry = mp4_visual_sample_entry(moov_payload, path)
    require(
        entry is not None,
        "media video must be 8-bit 4:2:0 limited-range HEVC/H.264: "
        f"{path} (no HEVC/H.264 sample entry)",
    )
    entry_type, entry_payload = entry
    if entry_type in HEVC_VISUAL_SAMPLE_ENTRY_TYPES:
        require_hevc_pixel_format(entry_payload, path)
    else:
        require_avc_pixel_format(entry_payload, path)
    require_limited_range_color(entry_payload, path)


def media_video_dimensions(archive: zipfile.ZipFile, info: zipfile.ZipInfo, path: str) -> tuple[int, int]:
    """Return the stored display extent for a validated media-video track.

    `media.dayNight` uses the decoded video extent as the exact image-pair
    extent. The media profile already admits only one H.264/HEVC visual track;
    reject a rotated track rather than silently swapping its authored maps.
    """
    moov = mp4_moov_payload(archive, info, path)
    for box_type, trak in mp4_child_boxes(moov, path):
        if box_type != b"trak":
            continue
        mdia = mp4_first_child(trak, b"mdia", path)
        minf = mp4_first_child(mdia, b"minf", path)
        stbl = mp4_first_child(minf, b"stbl", path)
        stsd = mp4_first_child(stbl, b"stsd", path)
        if stsd is None or len(stsd) < 8:
            continue
        visual = next((entry for entry in mp4_child_boxes(stsd[8:], path)
                       if entry[0] in VISUAL_SAMPLE_ENTRY_TYPES), None)
        if visual is None:
            continue
        entry = visual[1]
        require(len(entry) >= VISUAL_SAMPLE_ENTRY_FIXED_BYTES,
                f"malformed MP4 visual sample entry: {path}")
        width, height = struct.unpack_from(">HH", entry, 24)
        require(width > 0 and height > 0,
                f"media video dimensions are unavailable: {path}")
        tkhd = mp4_first_child(trak, b"tkhd", path)
        require(tkhd is not None and len(tkhd) >= 4,
                f"media video track header is missing: {path}")
        version = tkhd[0]
        matrix_offset = 40 if version == 0 else 52 if version == 1 else -1
        require(matrix_offset >= 0 and len(tkhd) >= matrix_offset + 36,
                f"media video track transform is malformed: {path}")
        a, b, _, c, d, _, _, _, _ = struct.unpack_from(">9i", tkhd, matrix_offset)
        require((a, b, c, d) == (0x10000, 0, 0, 0x10000),
                f"media.dayNight video must have a nonrotated preferred transform: {path}")
        return width, height
    raise ValidationError(f"media video dimensions are unavailable: {path}")


def require_https(value: Any, field: str) -> None:
    require(isinstance(value, str), f"{field} must be an HTTPS URL")
    parsed = urllib.parse.urlsplit(value)
    require(
        parsed.scheme.lower() == "https" and bool(parsed.hostname)
        and parsed.username is None and parsed.password is None and not parsed.fragment,
        f"{field} must be an HTTPS URL without credentials or fragment",
    )


def require_text(value: Any, field: str, maximum: int) -> None:
    require(
        isinstance(value, str) and bool(value.strip())
        and len(value.encode("utf-8")) <= maximum,
        f"{field} is missing or too long",
    )


def validate_license_shape(value: Any, path: str) -> None:
    require(isinstance(value, dict), f"{path} must be an object")
    exact_keys(
        value,
        required={"identifier", "name", "url"},
        context=path,
    )
    require_text(value["identifier"], f"{path}.identifier", 100)
    require_text(value["name"], f"{path}.name", 200)
    require_https(value["url"], f"{path}.url")


def validate_rights_shape(value: Any, path: str) -> None:
    require(isinstance(value, dict), f"{path} must be an object")
    exact_keys(
        value,
        required={"statement", "url"},
        context=path,
    )
    require_text(value["statement"], f"{path}.statement", 1_000)
    require_https(value["url"], f"{path}.url")


def validate_provenance(value: dict[str, Any], path: str) -> None:
    exact_keys(
        value,
        required={
            "formatVersion", "creatorOrAgency", "requestedCredit",
            "modificationNotes", "aiGenerated",
        },
        optional={
            "sourcePageURL", "originalAssetURL", "license", "rights",
            "aiProvider", "importSource",
        },
        context=path,
    )
    require(type(value["formatVersion"]) is int and value["formatVersion"] == 1,
            f"{path}.formatVersion must be 1")
    require_text(value["creatorOrAgency"], f"{path}.creatorOrAgency", 200)
    require_text(value["requestedCredit"], f"{path}.requestedCredit", 1_000)
    require_text(value["modificationNotes"], f"{path}.modificationNotes", 2_000)
    require(type(value["aiGenerated"]) is bool, f"{path}.aiGenerated must be boolean")
    has_license = "license" in value
    has_rights = "rights" in value
    require(
        has_license != has_rights,
        f"{path} must contain exactly one of license or rights",
    )
    license_value = value.get("license")
    if has_license:
        validate_license_shape(license_value, f"{path}.license")
    else:
        validate_rights_shape(value["rights"], f"{path}.rights")
    for field in ("sourcePageURL", "originalAssetURL"):
        if field in value:
            require_https(value[field], f"{path}.{field}")
    if value["aiGenerated"]:
        require_text(value.get("aiProvider"), f"{path}.aiProvider", 200)
    else:
        require("aiProvider" not in value, f"{path}.aiProvider requires aiGenerated=true")
    if "importSource" in value:
        require(
            value["importSource"] in {"photos", "files"},
            f"{path}.importSource must be photos or files",
        )
        require(
            value["creatorOrAgency"] == "Locus user"
            and isinstance(license_value, dict)
            and license_value["identifier"] == "USER-PROVIDED"
            and value["requestedCredit"] == "Imported by the user"
            and value["modificationNotes"]
                == "Normalized to JPEG and packaged locally by Locus."
            and value["aiGenerated"] is False
            and "sourcePageURL" not in value
            and "originalAssetURL" not in value,
            f"{path}.importSource is reserved for direct Locus imports",
        )


PROVENANCE_DETAIL_COMPONENTS = frozenset({"picture", "motion", "sound", "sun-free-sky"})


def validate_provenance_detail(
    value: dict[str, Any],
    media: Any,
    provenance: dict[str, Any],
    path: str,
    sound: Any = None,
) -> None:
    exact_keys(value, required={"formatVersion", "components"}, context=path)
    require(type(value["formatVersion"]) is int and value["formatVersion"] == 1,
            f"{path}.formatVersion must be 1")
    components = value["components"]
    require(isinstance(components, list) and bool(components),
            f"{path}.components must be a non-empty array")

    video_source_ids: set[str] = set()
    all_source_ids: set[str] = set()
    if isinstance(media, dict):
        for source in media.get("sources") or []:
            if isinstance(source, dict) and isinstance(source.get("id"), str):
                all_source_ids.add(source["id"])
                if "video" in source:
                    video_source_ids.add(source["id"])

    if isinstance(sound, dict):
        all_source_ids.update(source['id'] for source in sound.get('sources', []) if isinstance(source, dict) and isinstance(source.get('id'), str))

    picture_count = 0
    seen_source_ids: set[str] = set()
    for index, entry in enumerate(components):
        entry_path = f"{path}.components[{index}]"
        require(isinstance(entry, dict), f"{entry_path} must be an object")
        exact_keys(
            entry,
            required={"component", "aiGenerated"},
            optional={
                "providers", "sourceID", "credit", "license", "rights",
                "sourcePageURL", "notes",
            },
            context=entry_path,
        )
        component = entry["component"]
        require(component in PROVENANCE_DETAIL_COMPONENTS,
                f"{entry_path}.component is invalid")
        require(type(entry["aiGenerated"]) is bool,
                f"{entry_path}.aiGenerated must be boolean")
        ai_generated = entry["aiGenerated"]
        if ai_generated:
            providers = entry.get("providers")
            require(
                isinstance(providers, list) and bool(providers) and all(
                    isinstance(item, str) and bool(item)
                    and len(item.encode("utf-8")) <= 200
                    for item in providers
                ),
                f"{entry_path}.providers is required and must be a non-empty "
                "array of short strings when aiGenerated is true",
            )
        else:
            require("providers" not in entry,
                    f"{entry_path}.providers requires aiGenerated=true")

        if component == "picture":
            picture_count += 1
            require(
                ai_generated == provenance.get("aiGenerated"),
                f"{entry_path}.aiGenerated must match provenance.json aiGenerated",
            )
        elif component == "sun-free-sky":
            require(isinstance(entry.get("notes"), str) and bool(entry["notes"].strip()),
                    entry_path + ".notes must name the sun-free sky tool/run")
        elif component == "motion":
            require(bool(video_source_ids),
                    f"{entry_path} requires media with a video source")
        else:
            require(bool(all_source_ids),
                    f"{entry_path} requires media with at least one source")

        if "sourceID" in entry:
            source_id = entry["sourceID"]
            require(isinstance(source_id, str) and source_id in all_source_ids,
                    f"{entry_path}.sourceID must name a media.sources[].id or sound.sources[].id")
            require(source_id not in seen_source_ids,
                    f"{entry_path}.sourceID duplicates another component")
            seen_source_ids.add(source_id)

        if "credit" in entry:
            require_text(entry["credit"], f"{entry_path}.credit", 200)
        if "notes" in entry:
            require_text(entry["notes"], f"{entry_path}.notes", 2_000)
        if "sourcePageURL" in entry:
            require_https(entry["sourcePageURL"], f"{entry_path}.sourcePageURL")

        has_license = "license" in entry
        has_rights = "rights" in entry
        require(
            not (has_license and has_rights),
            f"{entry_path} must contain at most one of license or rights",
        )
        if has_license:
            validate_license_shape(entry["license"], f"{entry_path}.license")
        if has_rights:
            validate_rights_shape(entry["rights"], f"{entry_path}.rights")

    require(picture_count <= 1,
            f"{path}.components must contain at most one picture entry")


def require_number_list(value: Any, count: int, field: str, *, positive=False) -> None:
    require(isinstance(value, list) and len(value) == count, f"{field} must have {count} values")
    require(
        all(
            type(item) in {int, float}
            and math.isfinite(item)
            and (not positive or item > 0)
            for item in value
        ),
        f"{field} has invalid values",
    )


def validate_splat_furniture(assets, base, archive, infos, referenced_asset):
    """Keep the compact SH0/SH3 furniture layout in sync with RoomSplatPoints."""
    require(isinstance(assets, list) and 1 <= len(assets) <= 16, "invalid splatFurniture")
    points = instances = 0
    seen = set()
    for index, asset in enumerate(assets):
        field = f"{base}.splatFurniture[{index}]"
        require(isinstance(asset, dict), f"invalid {field}")
        ply = asset.get("ply")
        require(isinstance(ply, str) and ply.endswith(".ply") and ply.lower() not in seen,
                f"invalid or duplicate {field}.ply")
        seen.add(ply.lower())
        name = referenced_asset(base, ply, field + ".ply")
        count, degree = asset.get("pointCount"), asset.get("shDegree")
        require(type(count) is int and 1 <= count <= 100000 and type(degree) is int
                and degree in (0, 3), f"invalid {field} point count or SH degree")
        q = asset.get("orientationXYZW")
        require_number_list(q, 4, field + ".orientationXYZW")
        require(abs(sum(x * x for x in q) - 1) < 0.001, f"invalid {field} orientation")
        contacts = asset.get("contacts")
        require(isinstance(contacts, list) and len(contacts) in (1, 4), f"invalid {field}.contacts")
        for contact in contacts:
            require_number_list(contact, 3, field + ".contacts")
            require(all(abs(x) <= 50 for x in contact), f"invalid {field}.contacts")
        diameter = asset.get("shadowDiameterMeters")
        ev = asset.get("exposureEV", 0)
        require(is_finite_number(diameter) and 0 <= diameter <= 10 and
                is_finite_number(ev) and abs(ev) <= 3, f"invalid {field} shadow or exposure")
        poses = asset.get("poses")
        require(isinstance(poses, list) and 1 <= len(poses) <= 32, f"invalid {field}.poses")
        points += count * len(poses)
        instances += len(poses)
        if "lightsOnGainRGB" in asset:
            gain_rgb = asset["lightsOnGainRGB"]
            require_number_list(gain_rgb, 3, field + ".lightsOnGainRGB")
            require(all(0 <= x <= 2 for x in gain_rgb), f"invalid {field}.lightsOnGainRGB")
        require(instances <= 32 and points <= 300000, "splatFurniture exceeds Room budget")
        for pose in poses:
            require(isinstance(pose, dict), f"invalid {field} pose")
            require_number_list(pose.get("position"), 3, field + ".position")
            yaw, scale = pose.get("yawDegrees", 0), pose.get("scale", 1)
            require(all(abs(x) <= 2000 for x in pose["position"]) and
                    is_finite_number(yaw) and abs(yaw) <= 360 and
                    is_finite_number(scale) and 0.01 <= scale <= 10, f"invalid {field} pose")

        fields = "x y z rot_0 rot_1 rot_2 rot_3 scale_0 scale_1 scale_2 opacity f_dc_0 f_dc_1 f_dc_2".split()
        if degree == 3:
            fields.extend(f"f_rest_{j}" for j in range(45))
        header = (f"ply\nformat binary_little_endian 1.0\nelement vertex {count}\n"
                  + "".join(f"property float {key}\n" for key in fields) + "end_header\n").encode("ascii")
        require(infos[name].file_size == len(header) + count * len(fields) * 4, f"invalid {field} size")
        data = archive.read(infos[name])
        require(data.startswith(header), f"invalid {field} header")
        gain = 2 ** (ev / 2.2)
        for row in struct.iter_unpack(f"<{len(fields)}f", memoryview(data)[len(header):]):
            require(all(map(math.isfinite, row)) and max(map(abs, row[:3])) <= 50
                    and 1e-16 < sum(x*x for x in row[3:7]) <= 3.40282346e38
                    and min(row[7:10]) >= -30 and max(row[7:10]) <= 4
                    and all(abs(x * gain + ((gain - 1) * (0.5 / 0.28209479) if j < 3 else 0)) <= 1024
                            for j, x in enumerate(row[11:])), f"invalid {field} point")


def validate_teleport_catalog(
    value: dict[str, Any], house_id: Any, context: str
) -> set[str]:
    require(valid_identifier(house_id), f"{context}.houseID is invalid")
    houses = value.get("houses")
    require(isinstance(houses, dict), f"{context}.houses must be an object")

    # JSONDecoder decodes every house before PackageV2Store selects one, so
    # every entry must have the public document shape even though semantic
    # checks below apply only to houses[houseID].
    for candidate_id, raw_points in houses.items():
        require(isinstance(candidate_id, str), f"{context}.houses has an invalid key")
        require(isinstance(raw_points, list),
                f"{context}.houses.{candidate_id} must be an array")
        for index, point in enumerate(raw_points):
            point_context = f"{context}.houses.{candidate_id}[{index}]"
            require(isinstance(point, dict), f"{point_context} must be an object")
            for field in ("id", "title"):
                require(isinstance(point.get(field), str),
                        f"{point_context}.{field} must be a string")
            require_number_list(
                point.get("anchorXZ"), 2, f"{point_context}.anchorXZ")
            for field in ("sourceFloorOffset", "eyeHeight", "yawRadians"):
                number = point.get(field)
                require(type(number) in {int, float} and math.isfinite(number),
                        f"{point_context}.{field} must be finite")

    require(house_id in houses, f"teleportCatalog has no house named {house_id}")
    require(
        bool(houses[house_id]),
        f"{context}.houses.{house_id} must contain at least one teleport point",
    )
    point_ids: set[str] = set()
    for index, point in enumerate(houses[house_id]):
        point_context = f"teleportPoints[{index}]"
        point_id = point["id"]
        require(valid_identifier(point_id), f"{point_context}.id is invalid")
        require(point_id not in point_ids,
                f"teleportPoints.id contains duplicate value {point_id}")
        point_ids.add(point_id)
        require(bool(point["title"].strip()), f"{point_context}.title is invalid")
        require(all(0 <= number <= 1 for number in point["anchorXZ"]),
                f"{point_context}.anchorXZ has invalid values")
        require(point["sourceFloorOffset"] >= 0,
                f"{point_context}.sourceFloorOffset is invalid")
        require(point["eyeHeight"] > 0,
                f"{point_context}.eyeHeight is invalid")
    return point_ids


def validate_seat_groups(
    value: Any, teleport_ids: set[str], context: str
) -> None:
    require(isinstance(value, list) and value, f"{context} must be a non-empty array")
    group_ids: set[str] = set()
    member_ids: set[str] = set()
    for index, group in enumerate(value):
        group_context = f"{context}[{index}]"
        require(isinstance(group, dict), f"{group_context} must be an object")
        exact_keys(
            group, required={"id", "title", "seatIDs"}, context=group_context)
        group_id = group["id"]
        require(valid_identifier(group_id), f"{group_context}.id is invalid")
        require(group_id not in group_ids,
                f"{context}.id contains duplicate value {group_id}")
        group_ids.add(group_id)
        require_text(group["title"], f"{group_context}.title", 200)
        seat_ids = group["seatIDs"]
        require(isinstance(seat_ids, list) and seat_ids,
                f"{group_context}.seatIDs must be a non-empty array")
        for seat_id in seat_ids:
            require(valid_identifier(seat_id),
                    f"{group_context}.seatIDs contains an invalid ID")
            require(seat_id in teleport_ids,
                    f"{group_context}.seatIDs references unknown teleport {seat_id}")
            require(seat_id not in member_ids,
                    f"{context}.seatIDs contains duplicate value {seat_id}")
            member_ids.add(seat_id)


def valid_video_surface_identifier(value: Any) -> bool:
    return (
        isinstance(value, str)
        and bool(value)
        and len(value.encode("utf-8")) <= 64
        and all(character in "abcdefghijklmnopqrstuvwxyz0123456789-" for character in value)
    )


def validate_video_surfaces(
    value: Any, luminaire_group_ids: set[str], context: str
) -> set[str]:
    """Structural shape only; entity resolution and ftyp/size checks on the
    referenced `.mp4` happen against the actual archive bytes in
    `validate_payload`, matching how `sound` and `media` assets are checked.
    """
    require(isinstance(value, list) and value and len(value) <= 2,
            f"{context} must contain 1 or 2 surfaces")
    ids: set[str] = set()
    videos: set[str] = set()
    for index, surface in enumerate(value):
        surface_context = f"{context}[{index}]"
        require(isinstance(surface, dict), f"{surface_context} must be an object")
        exact_keys(
            surface,
            required={"id", "displayName", "entityName", "video"},
            optional={"luminaireGroupID"},
            context=surface_context,
        )
        require(valid_video_surface_identifier(surface["id"]),
                f"{surface_context}.id is invalid")
        require(surface["id"] not in ids,
                f"{context}.id contains duplicate value {surface['id']}")
        ids.add(surface["id"])
        require_text(surface["displayName"], f"{surface_context}.displayName", 200)
        require_text(surface["entityName"], f"{surface_context}.entityName", 200)
        video = surface["video"]
        require(
            isinstance(video, str) and video
            and "/" not in video and "\\" not in video
            and video.lower().endswith(".mp4"),
            f"{surface_context}.video is invalid",
        )
        require(video not in videos,
                f"{context}.video contains duplicate value {video}")
        videos.add(video)
        if "luminaireGroupID" in surface:
            require(surface["luminaireGroupID"] in luminaire_group_ids,
                    f"{surface_context}.luminaireGroupID is unknown")
    return videos


def validate_underwater_interior(value: Any, context: str) -> None:
    require(isinstance(value, dict) and type(value.get("dry")) is bool,
            f"{context}.dry must be a boolean")
    if "boxes" not in value:
        return
    boxes = value["boxes"]
    require(isinstance(boxes, list) and 1 <= len(boxes) <= 2,
            f"{context}.boxes needs one or two volumes")
    for box in boxes:
        require(isinstance(box, dict), f"{context} needs box objects")
        for key in ("minMeters", "maxMeters"):
            xyz = box.get(key)
            require(isinstance(xyz, list) and len(xyz) == 3 and
                    all(is_finite_number(n) and abs(n) <= 4096 for n in xyz),
                    f"{context}.{key} needs three bounded metres")
        require(all(b - a >= 0.1 for a, b in zip(box["minMeters"], box["maxMeters"])),
                f"{context} needs at least 10 cm along each axis")


def validate_room_tvs(
    base: str, tvs: Any, *, minimum_app: tuple[int, int, int],
) -> list[str]:
    """A Room's `tvs` (docs/package-spec-v2.md "Room TVs"): a screen-quad
    entity per TV, no asset files. Returns every `entityName`, for the caller
    to resolve against `scene.usdz`."""
    context = f"{base}.tvs"
    require(
        minimum_app >= ROOM_TV_MINIMUM_APP,
        "tvs requires minimumAppVersion >= 1.4.9",
    )
    require(
        isinstance(tvs, list) and 0 < len(tvs) <= ROOM_TV_MAXIMUM,
        f"{context} must contain 1 to {ROOM_TV_MAXIMUM} TVs",
    )
    ids: set[str] = set()
    names: set[str] = set()
    for index, tv in enumerate(tvs):
        tv_context = f"{context}[{index}]"
        require(isinstance(tv, dict), f"{tv_context} must be an object")
        exact_keys(
            tv, required={"id", "displayName", "entityName"}, optional=set(),
            context=tv_context,
        )
        require(valid_video_surface_identifier(tv["id"]), f"{tv_context}.id is invalid")
        require(tv["id"] not in ids, f"{context}.id contains duplicate value {tv['id']}")
        ids.add(tv["id"])
        require_text(tv["displayName"], f"{tv_context}.displayName", 200)
        require_text(tv["entityName"], f"{tv_context}.entityName", 200)
        require(tv["entityName"] not in names,
                f"{context}.entityName contains duplicate value {tv['entityName']}")
        names.add(tv["entityName"])
    return [tv["entityName"] for tv in tvs]


def _validate_interactive_translation(values: Any, context: str) -> None:
    require(
        isinstance(values, list) and len(values) == 3
        and all(type(v) in {int, float} and math.isfinite(v) and -20.0 <= v <= 20.0 for v in values),
        f"{context} must contain 3 finite numbers in [-20, 20]",
    )


def _validate_interactive_rotation(rotation: Any, context: str) -> None:
    require(isinstance(rotation, dict), f"{context} must be an object")
    exact_keys(
        rotation,
        required={"axis", "angleDegrees"},
        optional=set(),
        context=context,
    )
    axis = rotation["axis"]
    require(
        isinstance(axis, list) and len(axis) == 3
        and all(type(v) in {int, float} and math.isfinite(v) for v in axis),
        f"{context}.axis must contain 3 finite numbers",
    )
    norm_sq = sum(v * v for v in axis)
    require(
        math.isfinite(norm_sq) and 1e-12 <= norm_sq <= 1e12,
        f"{context}.axis norm must be in [1e-6, 1e6]",
    )
    angle = rotation["angleDegrees"]
    require(
        type(angle) in {int, float} and math.isfinite(angle) and -720.0 <= angle <= 720.0,
        f"{context}.angleDegrees must be finite in [-720, 720]",
    )


def _valid_interactive_id(value: Any) -> bool:
    return isinstance(value, str) and bool(ROOM_INTERACTIVE_IDENTIFIER_RE.fullmatch(value))


def interactive_state_title_ids(controls: Any) -> set[str]:
    result: set[str] = set()
    if not isinstance(controls, list):
        return result
    for control in controls:
        if not isinstance(control, dict):
            continue
        cid = control.get("id")
        if isinstance(cid, str) and cid:
            result.add(cid)
            for state in control.get("states") or []:
                if isinstance(state, dict) and isinstance(state.get("id"), str) and state["id"]:
                    result.add(f"{cid}.{state['id']}")
    return result


def validate_room_interactive_states(
    base: str,
    controls: Any,
    *,
    minimum_app: tuple[int, int, int],
    lighting: Any = None,
    tvs: Any = None,
    particle_effects: Any = None,
    require_known_particles: bool = True,
) -> list[str]:
    """Validate Room `interactiveStates` (`locus.room.interactive-states.v1`).

    Returns all referenced USDZ entity names (`targetEntities`,
    `poses[].entityName`, `emissives[].entityName`) for scene presence checking.
    """
    context = f"{base}.interactiveStates"
    require(
        minimum_app >= ROOM_INTERACTIVE_STATES_MINIMUM_APP,
        "interactiveStates requires minimumAppVersion >= 1.5.1",
    )
    require(
        isinstance(controls, list) and 1 <= len(controls) <= ROOM_INTERACTIVE_STATES_MAXIMUM_CONTROLS,
        f"{context} must contain 1 to {ROOM_INTERACTIVE_STATES_MAXIMUM_CONTROLS} controls",
    )

    tv_names = {
        tv["entityName"] for tv in (tvs or [])
        if isinstance(tv, dict) and isinstance(tv.get("entityName"), str)
    }
    luminaire_groups = (lighting or {}).get("luminaireGroups") or [] if isinstance(lighting, dict) else []
    luminaire_entities = {
        name for group in luminaire_groups if isinstance(group, dict)
        for name in (group.get("entities") or []) if isinstance(name, str)
    }
    illuminated_entities = {
        name for group in luminaire_groups if isinstance(group, dict)
        for name in (group.get("illuminatedEntities") or []) if isinstance(name, str)
    }
    baked_entities = (
        {
            name for name in ((lighting.get("bakedIndirect") or {}).get("entities") or [])
            if isinstance(name, str)
        }
        if isinstance(lighting, dict) else set()
    )
    protected_targets = tv_names | luminaire_entities
    protected_emissives = luminaire_entities | illuminated_entities | baked_entities
    valid_particle_ids = {
        effect["id"] for effect in (particle_effects or [])
        if isinstance(effect, dict) and isinstance(effect.get("id"), str)
    }

    control_ids: set[str] = set()
    global_targets: set[str] = set()
    global_pose_entities: set[str] = set()
    global_emissive_entities: set[str] = set()
    global_particle_ids: set[str] = set()
    referenced_entities: list[str] = []

    for c_idx, control in enumerate(controls):
        ctrl_ctx = f"{context}[{c_idx}]"
        require(isinstance(control, dict), f"{ctrl_ctx} must be an object")
        exact_keys(
            control,
            required={"id", "displayName", "kind", "targetEntities", "defaultStateID", "states"},
            optional={"showsHoverHighlight"},
            context=ctrl_ctx,
        )
        if "showsHoverHighlight" in control:
            require(type(control["showsHoverHighlight"]) is bool,
                    f"{ctrl_ctx}.showsHoverHighlight must be boolean")
        require(_valid_interactive_id(control["id"]), f"{ctrl_ctx}.id is invalid")
        require(control["id"] not in control_ids, f"{context}.id contains duplicate {control['id']}")
        control_ids.add(control["id"])
        require_text(control["displayName"], f"{ctrl_ctx}.displayName", 200)
        require(
            isinstance(control["kind"], str) and control["kind"] in ROOM_INTERACTIVE_STATES_KINDS,
            f"{ctrl_ctx}.kind must be one of {sorted(ROOM_INTERACTIVE_STATES_KINDS)}",
        )
        targets = control["targetEntities"]
        require(
            isinstance(targets, list) and 1 <= len(targets) <= 16,
            f"{ctrl_ctx}.targetEntities must contain 1 to 16 entries",
        )
        ctrl_targets: set[str] = set()
        for t_idx, name in enumerate(targets):
            target_ctx = f"{ctrl_ctx}.targetEntities[{t_idx}]"
            require_text(name, target_ctx, 200)
            require(name not in ctrl_targets, f"{target_ctx} is duplicated within control")
            require(name not in protected_targets, f"{target_ctx} overlaps tvs or luminaireGroups")
            require(name not in global_targets, f"{target_ctx} overlaps another control's targetEntities")
            ctrl_targets.add(name)
            global_targets.add(name)
            referenced_entities.append(name)

        states = control["states"]
        require(
            isinstance(states, list) and 2 <= len(states) <= ROOM_INTERACTIVE_STATES_MAXIMUM_STATES,
            f"{ctrl_ctx}.states must contain 2 to {ROOM_INTERACTIVE_STATES_MAXIMUM_STATES} states",
        )
        state_ids: set[str] = set()
        for s_idx, state in enumerate(states):
            st_ctx = f"{ctrl_ctx}.states[{s_idx}]"
            require(isinstance(state, dict), f"{st_ctx} must be an object")
            exact_keys(
                state,
                required={"id", "displayName"},
                optional={"poses", "emissives", "particleEffects"},
                context=st_ctx,
            )
            require(_valid_interactive_id(state["id"]), f"{st_ctx}.id is invalid")
            require(state["id"] not in state_ids, f"{ctrl_ctx}.states.id contains duplicate {state['id']}")
            state_ids.add(state["id"])
            require_text(state["displayName"], f"{st_ctx}.displayName", 200)

        require(
            isinstance(control["defaultStateID"], str) and control["defaultStateID"] in state_ids,
            f"{ctrl_ctx}.defaultStateID must match a state id",
        )

        owned_poses: set[str] = set()
        owned_emissives: set[str] = set()
        owned_particles: set[str] = set()
        has_effectful_state = False

        for s_idx, state in enumerate(states):
            st_ctx = f"{ctrl_ctx}.states[{s_idx}]"
            if "poses" in state:
                poses = state["poses"]
                require(isinstance(poses, list) and 1 <= len(poses) <= 32,
                        f"{st_ctx}.poses must contain 1 to 32 entries")
                has_effectful_state = True
                st_poses: set[str] = set()
                for p_idx, pose in enumerate(poses):
                    pose_ctx = f"{st_ctx}.poses[{p_idx}]"
                    require(isinstance(pose, dict), f"{pose_ctx} must be an object")
                    exact_keys(
                        pose,
                        required={"entityName"},
                        optional={"translationMeters", "rotation", "durationSeconds", "delaySeconds", "timing", "keyframes"},
                        context=pose_ctx,
                    )
                    require_text(pose["entityName"], f"{pose_ctx}.entityName", 200)
                    require(pose["entityName"] not in st_poses, f"{pose_ctx}.entityName is duplicated within state")
                    st_poses.add(pose["entityName"])
                    owned_poses.add(pose["entityName"])
                    referenced_entities.append(pose["entityName"])
                    if "translationMeters" in pose:
                        _validate_interactive_translation(pose["translationMeters"], f"{pose_ctx}.translationMeters")
                    if "rotation" in pose:
                        _validate_interactive_rotation(pose["rotation"], f"{pose_ctx}.rotation")
                    if "durationSeconds" in pose:
                        dur = pose["durationSeconds"]
                        require(type(dur) in {int, float} and math.isfinite(dur) and 0.05 <= dur <= 15.0,
                                f"{pose_ctx}.durationSeconds must be in [0.05, 15.0]")
                    if "delaySeconds" in pose:
                        delay = pose["delaySeconds"]
                        require(type(delay) in {int, float} and math.isfinite(delay) and 0.0 <= delay <= 10.0,
                                f"{pose_ctx}.delaySeconds must be in [0.0, 10.0]")
                    if "timing" in pose:
                        require(isinstance(pose["timing"], str) and pose["timing"] in ROOM_INTERACTIVE_STATES_TIMINGS,
                                f"{pose_ctx}.timing is invalid")
                    if "keyframes" in pose:
                        kfs = pose["keyframes"]
                        require(isinstance(kfs, list) and 1 <= len(kfs) <= 8,
                                f"{pose_ctx}.keyframes must contain 1 to 8 entries")
                        prev_at = 0.0
                        for k_idx, kf in enumerate(kfs):
                            kf_ctx = f"{pose_ctx}.keyframes[{k_idx}]"
                            require(isinstance(kf, dict), f"{kf_ctx} must be an object")
                            exact_keys(
                                kf,
                                required={"at"},
                                optional={"fromStateIDs", "translationMeters", "rotation"},
                                context=kf_ctx,
                            )
                            at = kf["at"]
                            require(type(at) in {int, float} and math.isfinite(at) and prev_at < at < 1.0,
                                    f"{kf_ctx}.at must be strictly increasing in (0, 1)")
                            prev_at = at
                            if "fromStateIDs" in kf:
                                fids = kf["fromStateIDs"]
                                require(isinstance(fids, list) and 1 <= len(fids) <= 8,
                                        f"{kf_ctx}.fromStateIDs must contain 1 to 8 state ids")
                                seen_fids: set[str] = set()
                                for fid in fids:
                                    require(isinstance(fid, str) and fid in state_ids and fid not in seen_fids,
                                            f"{kf_ctx}.fromStateIDs contains invalid or duplicate id")
                                    seen_fids.add(fid)
                            require("translationMeters" in kf or "rotation" in kf,
                                    f"{kf_ctx} must declare translationMeters and/or rotation")
                            if "translationMeters" in kf:
                                _validate_interactive_translation(kf["translationMeters"], f"{kf_ctx}.translationMeters")
                            if "rotation" in kf:
                                _validate_interactive_rotation(kf["rotation"], f"{kf_ctx}.rotation")

            if "emissives" in state:
                emissives = state["emissives"]
                require(isinstance(emissives, list) and 1 <= len(emissives) <= 16,
                        f"{st_ctx}.emissives must contain 1 to 16 entries")
                has_effectful_state = True
                st_emissives: set[str] = set()
                for e_idx, em in enumerate(emissives):
                    em_ctx = f"{st_ctx}.emissives[{e_idx}]"
                    require(isinstance(em, dict), f"{em_ctx} must be an object")
                    exact_keys(
                        em,
                        required={"entityName", "scale"},
                        optional={"durationSeconds"},
                        context=em_ctx,
                    )
                    require_text(em["entityName"], f"{em_ctx}.entityName", 200)
                    require(em["entityName"] not in st_emissives, f"{em_ctx}.entityName is duplicated within state")
                    require(em["entityName"] not in protected_emissives,
                            f"{em_ctx}.entityName overlaps lighting entities")
                    st_emissives.add(em["entityName"])
                    owned_emissives.add(em["entityName"])
                    referenced_entities.append(em["entityName"])
                    scale = em["scale"]
                    require(type(scale) in {int, float} and math.isfinite(scale) and 0.0 <= scale <= 4.0,
                            f"{em_ctx}.scale must be in [0.0, 4.0]")
                    if "durationSeconds" in em:
                        edur = em["durationSeconds"]
                        require(type(edur) in {int, float} and math.isfinite(edur) and 0.0 <= edur <= 10.0,
                                f"{em_ctx}.durationSeconds must be in [0.0, 10.0]")

            if "particleEffects" in state:
                targets_pf = state["particleEffects"]
                require(isinstance(targets_pf, list) and 1 <= len(targets_pf) <= 4,
                        f"{st_ctx}.particleEffects must contain 1 to 4 entries")
                has_effectful_state = True
                st_particles: set[str] = set()
                for pt_idx, pt in enumerate(targets_pf):
                    pt_ctx = f"{st_ctx}.particleEffects[{pt_idx}]"
                    require(isinstance(pt, dict), f"{pt_ctx} must be an object")
                    exact_keys(
                        pt,
                        required={"particleEffectID", "intensity"},
                        optional={"durationSeconds"},
                        context=pt_ctx,
                    )
                    pid = pt["particleEffectID"]
                    known_ok = (pid in valid_particle_ids) if require_known_particles else _valid_interactive_id(pid)
                    require(isinstance(pid, str) and known_ok and pid not in st_particles,
                            f"{pt_ctx}.particleEffectID is unknown or duplicated within state")
                    st_particles.add(pid)
                    owned_particles.add(pid)
                    intensity = pt["intensity"]
                    require(type(intensity) in {int, float} and math.isfinite(intensity) and 0.0 <= intensity <= 2.0,
                            f"{pt_ctx}.intensity must be in [0.0, 2.0]")
                    if "durationSeconds" in pt:
                        pdur = pt["durationSeconds"]
                        require(type(pdur) in {int, float} and math.isfinite(pdur) and 0.0 <= pdur <= 10.0,
                                f"{pt_ctx}.durationSeconds must be in [0.0, 10.0]")

        require(has_effectful_state and bool(owned_poses or owned_emissives or owned_particles),
                f"{ctrl_ctx}.states must drive at least one pose, emissive, or particleEffect")
        require(global_pose_entities.isdisjoint(owned_poses),
                f"{ctrl_ctx} owns a pose entity already owned by another control")
        global_pose_entities.update(owned_poses)
        require(global_emissive_entities.isdisjoint(owned_emissives),
                f"{ctrl_ctx} owns an emissive entity already owned by another control")
        global_emissive_entities.update(owned_emissives)
        require(global_particle_ids.isdisjoint(owned_particles),
                f"{ctrl_ctx} owns a particleEffectID already owned by another control")
        global_particle_ids.update(owned_particles)

    return referenced_entities


def validate_baked_light_layers(
    value: Any, luminaire_group_ids: set[str], context: str
) -> set[str]:
    """Structural shape only; byte limit, PNG header/dimension, and
    referenced-set-equals-actual-files are checked by the caller against the
    real extracted files, matching `validate_video_surfaces`.
    """
    require(isinstance(value, list) and value and len(value) <= 12,
            f"{context} must contain 1 to 12 entries")
    used_group_ids: set[str] = set()
    images: set[str] = set()
    for index, layer in enumerate(value):
        layer_context = f"{context}[{index}]"
        require(isinstance(layer, dict), f"{layer_context} must be an object")
        exact_keys(
            layer,
            required={"luminaireGroupID", "image"},
            context=layer_context,
        )
        group_id = layer["luminaireGroupID"]
        require(isinstance(group_id, str) and group_id in luminaire_group_ids,
                f"{layer_context}.luminaireGroupID is unknown")
        require(group_id not in used_group_ids,
                f"{layer_context}.luminaireGroupID is already used by another layer")
        used_group_ids.add(group_id)
        image = layer["image"]
        require(
            isinstance(image, str) and image
            and "/" not in image and "\\" not in image
            and image.lower().endswith(".png"),
            f"{layer_context}.image is invalid",
        )
        require(image not in images,
                f"{context} contains duplicate value {image}")
        images.add(image)
    return images


def light_layer_png_info(data: bytes, path: str) -> tuple[int, int, int, int]:
    """(width, height, bit depth, color type), reusing `png_dimensions`'
    full structural PNG decode/checksum validation and additionally reading
    the leading IHDR's bit depth and color type so the caller can enforce
    the light-layer-specific "8- or 16-bit RGB or RGBA" contract.
    """
    require(data.startswith(b"\x89PNG\r\n\x1a\n"), f"{path} must be a PNG file")
    width, height = png_dimensions(io.BytesIO(data), len(data), path)
    _, _, bit_depth, color_type, _, _, _ = struct.unpack(">IIBBBBB", data[16:29])
    return width, height, bit_depth, color_type


def png_has_transparency_chunk(data: bytes) -> bool:
    """Whether an otherwise-RGB PNG carries a tRNS alpha key.

    Call only after `light_layer_png_info`, which has fully checked chunk
    structure, lengths and checksums. RGB colour type alone is not enough:
    tRNS adds per-colour alpha without changing the IHDR colour type.
    """
    offset = 8
    while offset + 8 <= len(data):
        length, kind = struct.unpack_from(">I4s", data, offset)
        offset += 8 + length + 4
        if kind == b"tRNS":
            return True
        if kind == b"IEND":
            return False
    return False


PARTICLE_EFFECT_PRESETS = {"fire"}


def validate_particle_effects(value: Any, context: str) -> None:
    """Structural shape only; `anchorEntity` resolution is checked the same
    way as every other authored USDZ entity reference in this package, not
    here (this validator never opens `scene.usdz`).
    """
    require(isinstance(value, list) and value and len(value) <= 4,
            f"{context} must contain 1 to 4 entries")
    ids: set[str] = set()
    for index, effect in enumerate(value):
        effect_context = f"{context}[{index}]"
        require(isinstance(effect, dict), f"{effect_context} must be an object")
        exact_keys(
            effect,
            required={"id", "displayName", "preset", "anchorEntity", "sizeMeters"},
            context=effect_context,
        )
        require(valid_video_surface_identifier(effect["id"]),
                f"{effect_context}.id is invalid")
        require(effect["id"] not in ids,
                f"{context}.id contains duplicate value {effect['id']}")
        ids.add(effect["id"])
        require_text(effect["displayName"], f"{effect_context}.displayName", 200)
        require(effect["preset"] in PARTICLE_EFFECT_PRESETS,
                f"{effect_context}.preset is unknown")
        require_text(effect["anchorEntity"], f"{effect_context}.anchorEntity", 200)
        require_number_list(
            effect["sizeMeters"], 3, f"{effect_context}.sizeMeters")
        require(
            all(0 < component <= 3 for component in effect["sizeMeters"]),
            f"{effect_context}.sizeMeters components must be within (0, 3]")


def validate_spatial_adaptation(
    value: Any, teleport_ids: set[str], context: str
) -> None:
    require(isinstance(value, dict), f"{context} must be an object")
    walls = value.get("wallEntities")
    roofs = value.get("roofEntities")
    desks = value.get("deskEntitiesByTeleportID")
    require(isinstance(walls, list) and all(isinstance(item, str) for item in walls),
            f"{context}.wallEntities must be a string array")
    require(isinstance(roofs, list) and all(isinstance(item, str) for item in roofs),
            f"{context}.roofEntities must be a string array")
    require(
        isinstance(desks, dict)
        and all(isinstance(key, str) and isinstance(item, str)
                for key, item in desks.items()),
        f"{context}.deskEntitiesByTeleportID must be a string map",
    )
    for field, names in (("wallEntities", walls), ("roofEntities", roofs)):
        require(all(bool(name.strip()) for name in names),
                f"{context}.{field} contains an empty name")
        require(len(names) == len(set(names)),
                f"{context}.{field} contains a duplicate name")
    require(set(walls).isdisjoint(roofs),
            f"{context}.wallEntities overlaps roofEntities")
    for teleport_id, entity_name in desks.items():
        require(valid_identifier(teleport_id),
                f"{context}.deskEntitiesByTeleportID has an invalid teleport ID")
        require(teleport_id in teleport_ids and bool(entity_name.strip()),
                f"{context}.deskEntitiesByTeleportID.{teleport_id} is invalid")
    if "deskGroupEntitiesByTeleportID" in value:
        groups = value["deskGroupEntitiesByTeleportID"]
        require(isinstance(groups, dict),
                f"{context}.deskGroupEntitiesByTeleportID must be an object")
        for teleport_id, entity_name in groups.items():
            require(
                isinstance(teleport_id, str) and isinstance(entity_name, str)
                and bool(entity_name.strip()),
                f"{context}.deskGroupEntitiesByTeleportID.{teleport_id} is invalid",
            )
            require(
                teleport_id in desks,
                f"{context}.deskGroupEntitiesByTeleportID.{teleport_id} has no desk surface",
            )


def validate_usdz(
    outer: zipfile.ZipFile, info: zipfile.ZipInfo, path: str,
    prim_names: set[str] | None = None,
) -> dict[str, int]:
    """Validate one USDZ; when `prim_names` is given, also collect the name of
    every defined non-material prim of the flattened stage into it."""
    require(info.file_size <= MODEL_BYTES, f"model budget exceeded: {path}")
    # A real temp file, not tempfile.SpooledTemporaryFile: on Python < 3.11
    # SpooledTemporaryFile has no seekable() while it is still the in-memory
    # BytesIO (it only proxies the underlying file's methods after rolling
    # over to disk), and zipfile.ZipFile requires a seekable file object.
    # That broke every USDZ small enough to stay in memory. file_size is
    # already bounded by MODEL_BYTES above, so this can't grow unbounded.
    with tempfile.TemporaryFile() as temporary:
        with outer.open(info) as source:
            while chunk := source.read(1024 * 1024):
                temporary.write(chunk)
        temporary.seek(0)
        try:
            model = zipfile.ZipFile(temporary)
        except zipfile.BadZipFile as error:
            raise ValidationError(f"Room scene is not USDZ: {path}") from error
        with model:
            entries = model.infolist()
            require(0 < len(entries) <= MODEL_ENTRIES, f"model entry budget exceeded: {path}")
            seen = set()
            expanded = 0
            texture_pixels = 0
            has_root_layer = False
            for entry in entries:
                require(not is_symlink(entry), f"USDZ symlink is not allowed: {entry.filename}")
                value = safe_model_path(entry.filename, entry.is_dir())
                key = collision_key(value)
                require(key not in seen, f"duplicate USDZ path: {entry.filename}")
                seen.add(key)
                if entry.is_dir():
                    continue
                require(entry.compress_type == zipfile.ZIP_STORED,
                        f"USDZ entry is compressed: {entry.filename}")
                expanded += entry.file_size
                require(expanded <= MODEL_EXPANDED_BYTES, f"model expanded budget exceeded: {path}")
                extension = PurePosixPath(value).suffix.lower().lstrip(".")
                require(extension in USDZ_EXTENSIONS,
                        f"unsupported USDZ entry: {entry.filename}")
                if "/" not in value and extension in {"usd", "usda", "usdc"}:
                    has_root_layer = True
                if extension in {"png", "jpg", "jpeg", "exr"}:
                    with model.open(entry) as source:
                        dimensions = stream_image_dimensions(
                            source,
                            entry.file_size,
                            entry.filename,
                            allow_exr=True,
                        )
                    texture_pixels = add_pixels(
                        texture_pixels, dimensions, entry.filename,
                        maximum_dimension=MODEL_TEXTURE_DIMENSION,
                        maximum_total=MODEL_TEXTURE_PIXELS,
                    )
            require(has_root_layer, f"USDZ has no root USD layer: {path}")
        temporary.seek(0)
        statistics = actual_usd_statistics(temporary, path, prim_names)
        require(
            statistics["triangleCount"] <= TRIANGLES,
            f"actual USD triangle budget exceeded: {path}",
        )
        require(
            statistics["materialCount"] <= MATERIALS,
            f"actual USD material budget exceeded: {path}",
        )
        require(
            statistics["entityCount"] <= ENTITIES,
            f"actual USD entity budget exceeded: {path}",
        )
        return statistics


def actual_usd_statistics(
    model: BinaryIO, path: str, prim_names: set[str] | None = None,
) -> dict[str, int]:
    """Load and flatten the real USD stage before counting its authored prims.

    Xcode's USD tools understand USDA, USDC, references, variants, and USDZ.
    That keeps the public validator from treating self-reported quality fields
    as a security boundary. Unsupported instancing and procedural shapes fail
    closed because their rendered expansion is not directly countable here.
    """
    usdchecker = shutil.which("usdchecker")
    usdcat = shutil.which("usdcat")
    require(
        usdchecker is not None and usdcat is not None,
        "usdchecker and usdcat are required for actual USD budget inspection",
    )
    with tempfile.TemporaryDirectory(prefix="locusplace-usd-") as directory:
        root = Path(directory)
        model_path = root / "scene.usdz"
        flattened_path = root / "scene.usda"
        model.seek(0)
        with model_path.open("wb") as output:
            shutil.copyfileobj(model, output, length=1024 * 1024)
        try:
            checked = subprocess.run(
                [usdchecker, "--arkit", str(model_path)],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=120,
                check=False,
            )
            require(
                checked.returncode == 0,
                f"Room scene fails RealityKit USD validation: {path}",
            )
            flattened = subprocess.run(
                [
                    usdcat,
                    "--flatten",
                    "--skipSourceFileComment",
                    str(model_path),
                    "-o",
                    str(flattened_path),
                ],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=120,
                check=False,
            )
            require(
                flattened.returncode == 0 and flattened_path.is_file(),
                f"Room scene could not be flattened for inspection: {path}",
            )
        except subprocess.TimeoutExpired as error:
            raise ValidationError(
                f"Room scene exceeded the USD inspection time budget: {path}"
            ) from error
        require(
            flattened_path.stat().st_size <= MODEL_FLATTENED_BYTES,
            f"flattened USD budget exceeded: {path}",
        )
        return inspect_flattened_usda(flattened_path, path, prim_names)


# Prim types that never become a midground unit or one of its model
# entities, so their names cannot satisfy an entity-name prefix.
NON_ENTITY_PRIM_TYPES = {"Material", "Shader", "NodeGraph", "GeomSubset"}


def inspect_flattened_usda(
    path: Path, source_path: str, prim_names: set[str] | None = None,
) -> dict[str, int]:
    prim = re.compile(r'^\s*def\s+([A-Za-z_][A-Za-z0-9_]*)\s+"')
    named_prim = re.compile(r'^\s*def\s+(?:([A-Za-z_][A-Za-z0-9_]*)\s+)?"([^"]+)"')
    face_counts_start = re.compile(r"\bfaceVertexCounts\s*=\s*\[")
    statistics = {
        "triangleCount": 0,
        "materialCount": 0,
        "entityCount": 0,
    }
    reading_face_counts = False

    with path.open("r", encoding="utf-8") as source:
        for line in source:
            if prim_names is not None:
                named = named_prim.match(line)
                if named and named.group(1) not in NON_ENTITY_PRIM_TYPES:
                    prim_names.add(named.group(2))
            match = prim.match(line)
            if match:
                prim_type = match.group(1)
                statistics["entityCount"] += 1
                if prim_type == "Material":
                    statistics["materialCount"] += 1
                elif prim_type == "Cube":
                    statistics["triangleCount"] += 12
                elif prim_type in {
                    "PointInstancer", "Sphere", "Capsule", "Cylinder", "Cone",
                }:
                    raise ValidationError(
                        "USD procedural or instanced geometry cannot be "
                        f"bounded safely: {source_path} ({prim_type})"
                    )
            if "instanceable = true" in line:
                raise ValidationError(
                    f"USD native instances are not allowed: {source_path}"
                )
            if "faceVertexCounts.timeSamples" in line:
                raise ValidationError(
                    f"time-sampled USD topology is not allowed: {source_path}"
                )

            segment = line
            if not reading_face_counts:
                start = face_counts_start.search(segment)
                if not start:
                    continue
                segment = segment[start.end():]
                reading_face_counts = True
            if reading_face_counts:
                if "]" in segment:
                    segment, _ = segment.split("]", 1)
                    reading_face_counts = False
                integers = re.findall(r"-?\d+", segment)
                residue = re.sub(r"-?\d+", "", segment)
                require(
                    not residue.replace(",", "").strip(),
                    f"USD face topology is malformed: {source_path}",
                )
                for raw_count in integers:
                    count = int(raw_count)
                    require(
                        count >= 0,
                        f"USD face topology is malformed: {source_path}",
                    )
                    statistics["triangleCount"] += max(0, count - 2)

    require(
        not reading_face_counts,
        f"USD face topology is malformed: {source_path}",
    )
    return statistics


def safe_model_path(raw: str, directory: bool) -> str:
    value = raw[:-1] if directory and raw.endswith("/") else raw
    components = value.split("/")
    require(value and unicodedata.normalize("NFC", value) == value,
            f"unsafe USDZ path: {raw}")
    require(len(value.encode("utf-8")) <= PATH_BYTES, f"USDZ path is too long: {raw}")
    require(not value.startswith("/") and "\\" not in value, f"unsafe USDZ path: {raw}")
    require(
        all(component not in {"", ".", ".."} and len(component.encode("utf-8")) <= COMPONENT_BYTES
            for component in components),
        f"unsafe USDZ path: {raw}",
    )
    return value


# `destination.midground.windSway` numeric ranges. Mirrors
# `PackageV2Store.validate(at:)`'s `midground.windSway` block in
# viewer/LocusViewer/Models/PackageV2.swift; keep both in sync.
MIDGROUND_WIND_SWAY_RANGES: dict[str, tuple[float, float]] = {
    "amplitudeDegrees": (0.0, 15.0),
    "periodSeconds": (0.5, 30.0),
    "directionDegrees": (-360.0, 360.0),
    "wavelengthMeters": (1.0, 200.0),
}

# The first app version that renders `midground.windSway.wavelengthMeters`
# as a travelling wave; older readers would silently keep per-plant sway.
MIDGROUND_WIND_SWAY_WAVE_MINIMUM_APP = (1, 3, 4)

# `destination.midground.textureFlow`. Mirrors
# `DestinationManifest.Midground.validateTextureFlow` and its constants in
# viewer/LocusViewer/Models/PackageV2.swift; keep both in sync. Older readers
# ignore the unknown key and would show the surface frozen, so the field
# raises the package floor rather than degrading silently.
MIDGROUND_TEXTURE_FLOW_MINIMUM_APP = (1, 4, 5)
MIDGROUND_TEXTURE_FLOW_MAXIMUM_ENTRIES = 16
MIDGROUND_TEXTURE_FLOW_MAXIMUM_SPEED = 2.0

# `destination.midground.skyEntities` keeps selected distant props in the
# sky-local frame. Earlier readers ignore this unknown midground key and would
# leave those props floor-anchored, so it must raise the package floor.
MIDGROUND_SKY_ENTITIES_MINIMUM_APP = (1, 4, 6)
MIDGROUND_SKY_ENTITIES_MAXIMUM_PREFIXES = 16


def validate_midground_texture_flow(
    base: str, flows: Any, *, has_path: bool, minimum_app: tuple[int, int, int],
    prim_names: set[str], terrain_names: set[str],
) -> None:
    """`midground.textureFlow` (docs/package-spec-v2.md): prefix entries with a
    constant UV velocity. Every prefix must name a non-terrain prim of the
    actual midground USDZ, so a typo fails here instead of freezing quietly."""
    context = f"{base}.midground.textureFlow"
    require(has_path, f"{context} is only valid alongside path")
    require(
        minimum_app >= MIDGROUND_TEXTURE_FLOW_MINIMUM_APP,
        "midground.textureFlow requires minimumAppVersion >= 1.4.5",
    )
    require(
        isinstance(flows, list)
        and 0 < len(flows) <= MIDGROUND_TEXTURE_FLOW_MAXIMUM_ENTRIES
        and all(isinstance(flow, dict) for flow in flows),
        f"{context} must be a non-empty list of at most "
        f"{MIDGROUND_TEXTURE_FLOW_MAXIMUM_ENTRIES} objects",
    )
    prefixes: list[str] = []
    for index, flow in enumerate(flows):
        exact_keys(
            flow, required={"entities", "uvVelocity"}, optional=set(),
            context=f"{context}[{index}]",
        )
        entities = flow["entities"]
        require(
            isinstance(entities, list) and len(entities) > 0
            and all(isinstance(name, str) and name for name in entities),
            f"{context}[{index}].entities must be a non-empty list of non-empty prefixes",
        )
        prefixes.extend(entities)
        velocity = flow["uvVelocity"]
        require(
            isinstance(velocity, list) and len(velocity) == 2
            and all(is_finite_number(value)
                    and abs(value) <= MIDGROUND_TEXTURE_FLOW_MAXIMUM_SPEED
                    for value in velocity)
            and any(value != 0 for value in velocity),
            f"{context}[{index}].uvVelocity must be two finite numbers within "
            f"±{MIDGROUND_TEXTURE_FLOW_MAXIMUM_SPEED:g}, not both zero",
        )
    require(
        len(set(prefixes)) == len(prefixes)
        and not any(other != prefix and other.startswith(prefix)
                    for prefix in prefixes for other in prefixes),
        f"{context} prefixes must be unique and none may be a prefix of another",
    )
    candidates = prim_names - terrain_names
    for prefix in prefixes:
        require(
            any(name.startswith(prefix) for name in candidates),
            f"{context} prefix {prefix!r} matches no non-terrain prim in the midground USDZ",
        )


def validate_midground_sky_entities(
    base: str, prefixes: Any, *, has_path: bool,
    minimum_app: tuple[int, int, int], prim_names: set[str],
    terrain_names: set[str],
) -> None:
    """Validate sky-local midground prop prefixes against the actual USDZ."""
    context = f"{base}.midground.skyEntities"
    require(has_path, f"{context} is only valid alongside path")
    require(
        minimum_app >= MIDGROUND_SKY_ENTITIES_MINIMUM_APP,
        "midground.skyEntities requires minimumAppVersion >= 1.4.6",
    )
    require(
        isinstance(prefixes, list)
        and 0 < len(prefixes) <= MIDGROUND_SKY_ENTITIES_MAXIMUM_PREFIXES
        and all(isinstance(prefix, str) and prefix for prefix in prefixes),
        f"{context} must be a non-empty list of at most "
        f"{MIDGROUND_SKY_ENTITIES_MAXIMUM_PREFIXES} non-empty prefixes",
    )
    require(
        len(set(prefixes)) == len(prefixes)
        and not any(other != prefix and other.startswith(prefix)
                    for prefix in prefixes for other in prefixes),
        f"{context} prefixes must be unique and none may be a prefix of another",
    )
    for prefix in prefixes:
        require(
            not any(name.startswith(prefix) for name in terrain_names),
            f"{context} prefix {prefix!r} must not match a terrain prim",
        )
        require(
            any(name.startswith(prefix) for name in prim_names - terrain_names),
            f"{context} prefix {prefix!r} matches no non-terrain prim in the midground USDZ",
        )


def validate_midground_shadow_caster_entities(
    base: str, prefixes: Any, *, has_path: bool,
    minimum_app: tuple[int, int, int], prim_names: set[str],
    terrain_names: set[str],
) -> None:
    """Validate main-scene midground shadow-caster prefixes against the actual USDZ."""
    context = f"{base}.midground.shadowCasterEntities"
    require(has_path, f"{context} is only valid alongside path")
    require(
        minimum_app >= VIEW_MIDGROUND_SHADOW_CASTERS_MINIMUM_APP,
        "midground.shadowCasterEntities requires minimumAppVersion >= 1.7.1",
    )
    require(
        isinstance(prefixes, list)
        and 0 < len(prefixes) <= MIDGROUND_SHADOW_CASTERS_MAXIMUM_PREFIXES
        and all(isinstance(prefix, str) and prefix.strip() for prefix in prefixes),
        f"{context} must be a non-empty list of at most "
        f"{MIDGROUND_SHADOW_CASTERS_MAXIMUM_PREFIXES} non-empty prefixes",
    )
    require(
        len(set(prefixes)) == len(prefixes)
        and not any(other != prefix and other.startswith(prefix)
                    for prefix in prefixes for other in prefixes),
        f"{context} prefixes must be unique and none may be a prefix of another",
    )
    for prefix in prefixes:
        require(
            not any(name.startswith(prefix) for name in terrain_names),
            f"{context} prefix {prefix!r} must not match a terrain prim",
        )
        require(
            any(name.startswith(prefix) for name in prim_names - terrain_names),
            f"{context} prefix {prefix!r} matches no non-terrain prim in the midground USDZ",
        )


def validate_flowing_water_entries(
    context: str, flows: Any, *, entity_name: Callable[[Any], bool],
    entity_message: str,
) -> list[str]:
    """The shape every `flowingWater` list shares, View or Room: 1-16
    entries, non-empty `entities` (each accepted by `entity_name`), and the
    optional `whiteness`, `shells`, `plunges`, `color`, `speed`,
    `brightness`, `mist` and `spray` within their ranges.
    Returns every entity string in declaration order."""
    require(
        isinstance(flows, list)
        and 0 < len(flows) <= FLOWING_WATER_MAXIMUM_ENTRIES
        and all(isinstance(flow, dict) for flow in flows),
        f"{context} must be a non-empty list of at most "
        f"{FLOWING_WATER_MAXIMUM_ENTRIES} objects",
    )
    names: list[str] = []
    for index, flow in enumerate(flows):
        entry = f"{context}[{index}]"
        exact_keys(
            flow, required={"entities"},
            optional={"whiteness", "shells", "plunges", "color"}
            | {field for field, _, _ in FLOWING_WATER_AMOUNTS},
            context=entry,
        )
        entities = flow["entities"]
        require(
            isinstance(entities, list) and len(entities) > 0
            and all(entity_name(name) for name in entities),
            f"{entry}.entities must be a non-empty list of {entity_message}",
        )
        names.extend(entities)
        if "whiteness" in flow:
            whiteness = flow["whiteness"]
            require(
                is_finite_number(whiteness)
                and 0 <= whiteness <= FLOWING_WATER_MAXIMUM_WHITENESS,
                f"{entry}.whiteness must be a finite number within "
                f"0...{FLOWING_WATER_MAXIMUM_WHITENESS:g}",
            )
        if "color" in flow:
            color = flow["color"]
            require(
                isinstance(color, list) and len(color) == 3
                and all(is_finite_number(value) and 0 <= value <= 1 for value in color),
                f"{entry}.color must be three finite numbers within 0...1",
            )
        for field, lower, upper in FLOWING_WATER_AMOUNTS:
            if field in flow:
                require(
                    is_finite_number(flow[field]) and lower <= flow[field] <= upper,
                    f"{entry}.{field} must be a finite number within {lower:g}...{upper:g}",
                )
        if "shells" in flow:
            shells = flow["shells"]
            require(
                type(shells) is int
                and 0 <= shells <= FLOWING_WATER_MAXIMUM_SHELLS,
                f"{entry}.shells must be an integer within "
                f"0...{FLOWING_WATER_MAXIMUM_SHELLS}",
            )
        if "plunges" in flow:
            plunges = flow["plunges"]
            require(
                isinstance(plunges, list)
                and len(plunges) <= FLOWING_WATER_MAXIMUM_PLUNGES
                and all(isinstance(plunge, dict) for plunge in plunges),
                f"{entry}.plunges must be a list of at most "
                f"{FLOWING_WATER_MAXIMUM_PLUNGES} objects",
            )
            for plunge_index, plunge in enumerate(plunges):
                validate_flowing_water_plunge(
                    f"{entry}.plunges[{plunge_index}]", plunge)
    return names


def validate_flowing_water_plunge(context: str, plunge: dict[str, Any]) -> None:
    exact_keys(
        plunge, required={"position", "width", "height"},
        optional={"yawDegrees"}, context=context,
    )
    position = plunge["position"]
    require(
        isinstance(position, list) and len(position) == 3
        and all(is_finite_number(value)
                and abs(value) <= FLOWING_WATER_MAXIMUM_COORDINATE
                for value in position),
        f"{context}.position must be three finite numbers within "
        f"±{FLOWING_WATER_MAXIMUM_COORDINATE}",
    )
    for field, (lower, upper) in (
        ("width", FLOWING_WATER_PLUNGE_WIDTH_RANGE),
        ("height", FLOWING_WATER_PLUNGE_HEIGHT_RANGE),
    ):
        require(
            is_finite_number(plunge[field]) and lower <= plunge[field] <= upper,
            f"{context}.{field} must be a finite number within {lower:g}...{upper:g}",
        )
    if "yawDegrees" in plunge:
        yaw = plunge["yawDegrees"]
        require(
            is_finite_number(yaw) and abs(yaw) <= FLOWING_WATER_MAXIMUM_YAW_DEGREES,
            f"{context}.yawDegrees must be a finite number within "
            f"±{FLOWING_WATER_MAXIMUM_YAW_DEGREES}",
        )


def validate_midground_flowing_water(
    base: str, flows: Any, *, has_path: bool, minimum_app: tuple[int, int, int],
    prim_names: set[str], terrain_names: set[str], texture_flow: Any,
) -> None:
    """`midground.flowingWater` (docs/package-spec-v2.md): prefix entries
    matched like `textureFlow`'s. Every prefix must name a non-terrain prim
    of the actual midground USDZ, and none may overlap a `textureFlow`
    prefix: a surface either flows as water or scrolls its texture."""
    context = f"{base}.midground.flowingWater"
    require(has_path, f"{context} is only valid alongside path")
    require(
        minimum_app >= FLOWING_WATER_MINIMUM_APP,
        "midground.flowingWater requires minimumAppVersion >= 1.4.9",
    )
    prefixes = validate_flowing_water_entries(
        context, flows,
        entity_name=lambda name: isinstance(name, str) and bool(name),
        entity_message="non-empty prefixes",
    )
    require(
        len(set(prefixes)) == len(prefixes)
        and not any(other != prefix and other.startswith(prefix)
                    for prefix in prefixes for other in prefixes),
        f"{context} prefixes must be unique and none may be a prefix of another",
    )
    scrolling = [
        name for flow in (texture_flow if isinstance(texture_flow, list) else [])
        if isinstance(flow, dict)
        for name in (flow.get("entities") if isinstance(flow.get("entities"), list) else [])
        if isinstance(name, str)
    ]
    for prefix in prefixes:
        require(
            not any(other.startswith(prefix) or prefix.startswith(other)
                    for other in scrolling),
            f"{context} prefix {prefix!r} overlaps a midground.textureFlow prefix",
        )
    candidates = prim_names - terrain_names
    for prefix in prefixes:
        require(
            any(name.startswith(prefix) for name in candidates),
            f"{context} prefix {prefix!r} matches no non-terrain prim in the midground USDZ",
        )


def validate_destination_ambient_animations(
    base: str,
    animations: Any,
    *,
    has_path: bool,
    minimum_app: tuple[int, int, int],
    prim_names: set[str],
    terrain_names: set[str],
) -> None:
    """View `ambientAnimations` (`locus.view.ambient-animations.v1`):
    named USDZ animation loops in `midground.path`."""
    require(
        minimum_app >= VIEW_AMBIENT_ANIMATIONS_MINIMUM_APP,
        "ambientAnimations requires minimumAppVersion >= 1.5.2",
    )
    context = f"{base}.ambientAnimations"
    require(has_path, f"{context} requires midground.path")
    require(
        isinstance(animations, list) and len(animations) > 0
        and all(isinstance(item, dict) for item in animations),
        f"{context} must be a non-empty array",
    )
    identifiers: set[str] = set()
    for index, animation in enumerate(animations):
        entry_context = f"{context}[{index}]"
        exact_keys(
            animation,
            required={
                "id", "displayName", "entityName", "animationName",
                "isEnabledByDefault", "defaultSpeed", "speedRange",
            },
            optional={"defaultIntervalRangeSeconds", "intervalRangeSeconds"},
            context=entry_context,
        )
        anim_id = animation["id"]
        require(valid_identifier(anim_id), f"{entry_context}.id is invalid")
        require(anim_id not in identifiers, f"{context}.id is duplicated: {anim_id}")
        identifiers.add(anim_id)
        for field in ("displayName", "entityName", "animationName"):
            require_text(animation[field], f"{entry_context}.{field}", 200)
        require(
            type(animation["isEnabledByDefault"]) is bool,
            f"{entry_context}.isEnabledByDefault must be boolean",
        )
        speed_range = animation["speedRange"]
        require(
            isinstance(speed_range, list) and len(speed_range) == 2
            and all(is_finite_number(v) and 0.25 <= v <= 2.0 for v in speed_range)
            and speed_range[0] <= speed_range[1],
            f"{entry_context}.speedRange is invalid",
        )
        default_speed = animation["defaultSpeed"]
        require(
            is_finite_number(default_speed)
            and speed_range[0] <= default_speed <= speed_range[1],
            f"{entry_context}.defaultSpeed is invalid",
        )
        raw_default_interval = animation.get("defaultIntervalRangeSeconds", [0, 0])
        raw_interval_range = animation.get("intervalRangeSeconds", [0, 60])
        for interval_field, pair in (
            ("defaultIntervalRangeSeconds", raw_default_interval),
            ("intervalRangeSeconds", raw_interval_range),
        ):
            require(
                isinstance(pair, list) and len(pair) == 2
                and all(is_finite_number(v) and 0.0 <= v <= 3_600.0 for v in pair)
                and pair[0] <= pair[1],
                f"{entry_context}.{interval_field} is invalid",
            )
        require(
            raw_interval_range[0] <= raw_default_interval[0]
            and raw_default_interval[1] <= raw_interval_range[1],
            f"{entry_context}.defaultIntervalRangeSeconds exceeds its allowed range",
        )
        entity_name = animation["entityName"]
        require(
            entity_name not in terrain_names,
            f"{context} entity {entity_name!r} overlaps midground.terrainEntities",
        )
        require(
            entity_name in prim_names,
            f"{context} entity {entity_name!r} matches no prim in the midground USDZ",
        )


def validate_destination_interactive_states(
    base: str,
    controls: Any,
    *,
    has_path: bool,
    minimum_app: tuple[int, int, int],
    prim_names: set[str],
    terrain_names: set[str],
    ambient_animation_entities: set[str],
) -> None:
    """View `interactiveStates` (`locus.view.interactive-states.v1`):
    author-declared poses and emissives on `midground.path` props."""
    require(
        minimum_app >= VIEW_INTERACTIVE_STATES_MINIMUM_APP,
        "Destination interactiveStates requires minimumAppVersion >= 1.5.2",
    )
    context = f"{base}.interactiveStates"
    require(has_path, f"{context} requires midground.path")
    referenced_entities = validate_room_interactive_states(
        base,
        controls,
        minimum_app=minimum_app,
        lighting=None,
        tvs=None,
        particle_effects=None,
        require_known_particles=True,
    )
    for name in referenced_entities:
        require(
            name not in terrain_names,
            f"{context} entity {name!r} overlaps midground.terrainEntities",
        )
        require(
            name in prim_names,
            f"{context} entity {name!r} matches no prim in the midground USDZ",
        )
    for control in controls:
        for state in control["states"]:
            for pose in state.get("poses") or []:
                entity_name = pose["entityName"]
                require(
                    entity_name not in ambient_animation_entities,
                    f"{context} pose entity {entity_name!r} overlaps ambientAnimations",
                )


def validate_room_flowing_water(
    base: str, flows: Any, *, minimum_app: tuple[int, int, int],
    texture_flow_names: list[str],
) -> list[str]:
    """A Room's `flowingWater` (docs/package-spec-v2.md "Room flowing
    water"): exact entity-name entries, none also a `textureFlow` entity.
    Returns every name, for the caller to resolve against `scene.usdz`."""
    context = f"{base}.flowingWater"
    require(
        minimum_app >= FLOWING_WATER_MINIMUM_APP,
        "flowingWater requires minimumAppVersion >= 1.4.9",
    )
    names = validate_flowing_water_entries(
        context, flows,
        entity_name=lambda name: isinstance(name, str) and bool(name.strip())
        and len(name.encode("utf-8")) <= 200,
        entity_message="entity names",
    )
    require(
        len(set(names)) == len(names),
        f"{context} entity names must be unique across every entry",
    )
    for name in names:
        require(
            name not in texture_flow_names,
            f"{context} entity {name!r} is also a textureFlow entity",
        )
    return names


def validate_room_texture_flow(
    base: str, flows: Any, *, minimum_app: tuple[int, int, int],
) -> list[str]:
    """A Room's `textureFlow` (docs/package-spec-v2.md "Room texture
    flow"): exact entity-name entries with the View field's UV velocity.
    Returns every name, for the caller to resolve against `scene.usdz`."""
    context = f"{base}.textureFlow"
    require(
        minimum_app >= ROOM_TEXTURE_FLOW_MINIMUM_APP,
        "textureFlow requires minimumAppVersion >= 1.4.5",
    )
    require(
        isinstance(flows, list)
        and 0 < len(flows) <= MIDGROUND_TEXTURE_FLOW_MAXIMUM_ENTRIES
        and all(isinstance(flow, dict) for flow in flows),
        f"{context} must be a non-empty list of at most "
        f"{MIDGROUND_TEXTURE_FLOW_MAXIMUM_ENTRIES} objects",
    )
    names: list[str] = []
    for index, flow in enumerate(flows):
        exact_keys(
            flow, required={"entities", "uvVelocity"}, optional=set(),
            context=f"{context}[{index}]",
        )
        entities = flow["entities"]
        require(
            isinstance(entities, list) and len(entities) > 0
            and all(isinstance(name, str) and name.strip()
                    and len(name.encode("utf-8")) <= 200 for name in entities),
            f"{context}[{index}].entities must be a non-empty list of entity names",
        )
        names.extend(entities)
        velocity = flow["uvVelocity"]
        require(
            isinstance(velocity, list) and len(velocity) == 2
            and all(is_finite_number(value)
                    and abs(value) <= MIDGROUND_TEXTURE_FLOW_MAXIMUM_SPEED
                    for value in velocity)
            and any(value != 0 for value in velocity),
            f"{context}[{index}].uvVelocity must be two finite numbers within "
            f"±{MIDGROUND_TEXTURE_FLOW_MAXIMUM_SPEED:g}, not both zero",
        )
    require(
        len(set(names)) == len(names),
        f"{context} entity names must be unique across every entry",
    )
    return names


# `destination.midground.water` numeric ranges. Mirrors
# `PackageV2Store.validate(_ water:, in:)` in
# viewer/LocusViewer/Models/PackageV2.swift; keep both in sync.
MIDGROUND_WATER_RANGES: dict[str, tuple[float, float]] = {
    "levelMeters": (-20.0, 0.0),
    "tileMeters": (0.25, 100.0),
    "normalStrength": (0.0, 4.0),
    "waveSpeed": (0.0, 10.0),
    "reflectionBlur": (0.0, 8.0),
    "sunGlint": (0.0, 20.0),
    # Virtual metres, not a cutoff on the water's own visible extent: the
    # viewer's horizon skirt (viewer/LocusViewer/Rendering/LakeWater.swift's
    # `disc`) renders water to the painted shoreline regardless of these
    # values now. They fade only the fine detail (normal/ripple/FFT
    # strength, reflection and glint sharpness) toward a smooth, blurred
    # reflection -- see `DetailFade` in
    # viewer/tools/make_lake_water_material.py and
    # docs/package-spec-v2.md's `midground.water.fadeStartMeters`. The
    # upper bound matches that shader's own MAX_VIRTUAL_DISTANCE clamp.
    "fadeStartMeters": (1.0, 5000.0),
    "fadeEndMeters": (1.0, 5000.0),
    "waveDirectionDegrees": (-360.0, 360.0),
}

# `destination.midground.water.shore` numeric ranges. Mirrors the same
# Swift-side `validate(_ water:, in:)`.
MIDGROUND_SHORE_RANGES: dict[str, tuple[float, float]] = {
    "clarity": (0.0, 20.0),
    "swashAmplitudeMeters": (0.0, 0.5),
    "swashPeriodSeconds": (0.5, 60.0),
    "foam": (0.0, 4.0),
    "caustics": (0.0, 4.0),
    "beachSlope": (0.02, 1.0),
}

# `destination.midground.water.waves` numeric ranges (excluding `frames`/
# `columns`, which are integer counts checked separately). Mirrors the same
# Swift-side `validate(_ water:, in:)`.
MIDGROUND_WAVES_RANGES: dict[str, tuple[float, float]] = {
    "loopSeconds": (1.0, 120.0),
    "tileMeters": (0.5, 50.0),
}

# `destination.midground.water.surf` numeric ranges (excluding
# `crossShoreMeters`/`alongShoreMeters`/`cellMeters`, checked together
# below since they also bound the solver grid). Mirrors the same
# Swift-side `validate(_ water:, in:)`.
MIDGROUND_SURF_RANGES: dict[str, tuple[float, float]] = {
    "strength": (0.0, 2.0),
    "tideMeters": (-0.5, 0.5),
    "shoreNormalDegrees": (-360.0, 360.0),
}


def png_ihdr(
    archive: zipfile.ZipFile, info: zipfile.ZipInfo, path: str
) -> tuple[int, int, int, int]:
    """Read `(width, height, bitDepth, colorType)` from a PNG's IHDR chunk
    without decoding the rest of the file. Callers that also need full
    decode/dimension validation still call `archive_image_dimensions`; this
    is only for the extra bit-depth/color-type checks it does not do."""
    with archive.open(info) as source:
        header = source.read(26)
    require(
        len(header) == 26 and header[:8] == b"\x89PNG\r\n\x1a\n"
        and header[12:16] == b"IHDR",
        f"{path} must be a PNG",
    )
    width, height, bit_depth, color_type = struct.unpack(">IIBB", header[16:26])
    return width, height, bit_depth, color_type


def validate_midground_water_waves(
    base: str,
    waves: Any,
    archive: zipfile.ZipFile,
    infos: dict[str, zipfile.ZipInfo],
    referenced_asset,
    account_image,
) -> None:
    """Validate `destination.midground.water.waves`, a looping FFT
    wave-normal atlas (`WaveFrames.texture` in
    viewer/LocusViewer/Rendering/WaveFrames.swift slices it into a mipmapped
    2D texture array, one square frame per array slice, `columns` per atlas
    row, row-major). Beyond the ordinary file/range checks, the atlas must
    actually hold that layout: its width must divide evenly into `columns`
    equal-width frames, and its height must fit `ceil(frames / columns)`
    rows of that same size, exactly what `WaveFrames.texture` requires to
    slice it without reading past a row or column boundary."""
    require(isinstance(waves, dict), f"{base}.midground.water.waves must be an object")
    exact_keys(
        waves,
        required={"atlas", "frames", "columns", "loopSeconds", "tileMeters"},
        context=f"{base}.midground.water.waves",
    )
    frames = waves["frames"]
    columns = waves["columns"]
    require(
        isinstance(frames, int) and not isinstance(frames, bool) and 2 <= frames <= 512,
        f"{base}.midground.water.waves.frames must be an integer 2...512",
    )
    require(
        isinstance(columns, int) and not isinstance(columns, bool) and 1 <= columns <= 64,
        f"{base}.midground.water.waves.columns must be an integer 1...64",
    )
    for field, (lower, upper) in MIDGROUND_WAVES_RANGES.items():
        value = waves[field]
        require(
            is_finite_number(value) and lower <= value <= upper,
            f"{base}.midground.water.waves.{field} must be finite and within range",
        )
    atlas_path = referenced_asset(base, waves["atlas"], "midground.water.waves.atlas")
    width, height = archive_image_dimensions(
        archive, infos[atlas_path], atlas_path, allow_exr=False)
    account_image(atlas_path, (width, height))
    png_ihdr(archive, infos[atlas_path], atlas_path)
    require(
        width % columns == 0,
        f"{atlas_path} width must be evenly divisible by waves.columns",
    )
    size = width // columns
    rows = -(-frames // columns)  # ceil division, matching WaveFrames.texture
    require(
        height >= rows * size,
        f"{atlas_path} height must be at least "
        "ceil(frames / columns) * (width / columns)",
    )


def validate_midground_water_shore(
    base: str,
    shore: Any,
    archive: zipfile.ZipFile,
    infos: dict[str, zipfile.ZipInfo],
    referenced_asset,
    account_image,
) -> None:
    """Validate `destination.midground.water.shore`, the top-down bake used
    for the beach/shallow-water look. `bedAlbedo` follows the ordinary
    JPEG/PNG rule every other referenced image does; `bedHeight` is
    stricter, an 8-bit grayscale PNG the shader reads as a raw height
    channel; `detail` just needs to be a genuine PNG. The optional `field`
    (run-up height and wave-phase per texel) is stricter too: an 8-bit RGB
    PNG, not grayscale or RGBA. The optional `sunVisibility` (255 = fully
    sunlit, same extent/orientation as `bedHeight`) is an 8-bit grayscale
    PNG like `bedHeight`; absent means the shader treats the bed as fully
    sunlit."""
    require(isinstance(shore, dict), f"{base}.midground.water.shore must be an object")
    exact_keys(
        shore,
        required={
            "bedAlbedo", "bedHeight", "detail", "extentMeters", "heightRangeMeters",
        },
        optional={
            "clarity", "swashAmplitudeMeters", "swashPeriodSeconds", "foam", "caustics",
            "field", "beachSlope", "sunVisibility",
        },
        context=f"{base}.midground.water.shore",
    )
    albedo_path = referenced_asset(
        base, shore["bedAlbedo"], "midground.water.shore.bedAlbedo")
    account_image(
        albedo_path,
        archive_image_dimensions(archive, infos[albedo_path], albedo_path, allow_exr=False),
    )

    height_path = referenced_asset(
        base, shore["bedHeight"], "midground.water.shore.bedHeight")
    account_image(
        height_path,
        archive_image_dimensions(archive, infos[height_path], height_path, allow_exr=False),
    )
    _, _, bit_depth, color_type = png_ihdr(archive, infos[height_path], height_path)
    require(
        bit_depth == 8 and color_type == 0,
        f"{height_path} must be an 8-bit grayscale PNG",
    )

    detail_path = referenced_asset(
        base, shore["detail"], "midground.water.shore.detail")
    account_image(
        detail_path,
        archive_image_dimensions(archive, infos[detail_path], detail_path, allow_exr=False),
    )
    _, _, _, detail_color_type = png_ihdr(
        archive, infos[detail_path], detail_path)
    require(
        detail_color_type in {2, 6},
        f"{detail_path} must be an RGB PNG",
    )

    if "field" in shore:
        field_path = referenced_asset(
            base, shore["field"], "midground.water.shore.field")
        field_dimensions = archive_image_dimensions(
            archive, infos[field_path], field_path, allow_exr=False)
        account_image(field_path, field_dimensions)
        _, _, field_bit_depth, field_color_type = png_ihdr(
            archive, infos[field_path], field_path)
        require(
            field_bit_depth == 8 and field_color_type == 2,
            f"{field_path} must be an 8-bit RGB PNG",
        )

    if "sunVisibility" in shore:
        # Same extent/orientation as bedHeight, 255 = fully sunlit; absent
        # means the shader treats the bed as fully sunlit everywhere, so
        # this asset stays optional (see LakeWater.usda's SunVisibility
        # input and PackageV2's shore.sunVisibility doc comment).
        sun_visibility_path = referenced_asset(
            base, shore["sunVisibility"], "midground.water.shore.sunVisibility")
        sun_visibility_dimensions = archive_image_dimensions(
            archive, infos[sun_visibility_path], sun_visibility_path, allow_exr=False)
        account_image(sun_visibility_path, sun_visibility_dimensions)
        _, _, sun_visibility_bit_depth, sun_visibility_color_type = png_ihdr(
            archive, infos[sun_visibility_path], sun_visibility_path)
        require(
            sun_visibility_bit_depth == 8 and sun_visibility_color_type == 0,
            f"{sun_visibility_path} must be an 8-bit grayscale PNG",
        )

    extent = shore["extentMeters"]
    require(
        isinstance(extent, list) and len(extent) == 4
        and all(is_finite_number(v) and abs(v) <= 200 for v in extent)
        and extent[0] < extent[2] and extent[1] < extent[3],
        f"{base}.midground.water.shore.extentMeters must be four finite "
        "values [minX, minZ, maxX, maxZ] with minX < maxX and minZ < maxZ, "
        "each with |v| <= 200",
    )
    height_range = shore["heightRangeMeters"]
    require(
        isinstance(height_range, list) and len(height_range) == 2
        and all(is_finite_number(v) and abs(v) <= 50 for v in height_range)
        and height_range[0] < height_range[1],
        f"{base}.midground.water.shore.heightRangeMeters must be two "
        "finite values [lo, hi] with lo < hi, each with |v| <= 50",
    )

    def in_shore_range(field: str, value: Any) -> bool:
        lower, upper = MIDGROUND_SHORE_RANGES[field]
        return is_finite_number(value) and lower <= value <= upper

    for field in MIDGROUND_SHORE_RANGES:
        if field not in shore:
            continue
        require(
            in_shore_range(field, shore[field]),
            f"{base}.midground.water.shore.{field} must be finite and within range",
        )


def validate_midground_water_surf(
    base: str,
    surf: Any,
    has_shore: bool,
) -> None:
    """Validate `destination.midground.water.surf`, the real-time SWE
    solver domain (viewer/LocusViewer/Rendering/SurfSimulation/). No
    referenced assets: the two textures it needs are solver output, not
    baked files. `preset` maps to `SurfSimulation.SurfConfiguration`'s
    named presets; `shoreNormalDegrees` uses the same convention as
    `waveDirectionDegrees`. Mirrors the same Swift-side
    `validate(_ water:, in:)`, including its "requires shore" constraint
    (the solver's bathymetry comes from `shore.bedHeight`)."""
    require(isinstance(surf, dict), f"{base}.midground.water.surf must be an object")
    require(
        has_shore,
        f"{base}.midground.water.surf requires midground.water.shore",
    )
    exact_keys(
        surf,
        required={"preset", "originMeters", "shoreNormalDegrees", "crossShoreMeters", "alongShoreMeters"},
        optional={"strength", "tideMeters", "cellMeters"},
        context=f"{base}.midground.water.surf",
    )
    require(
        surf["preset"] in ("calm-lake", "lake-swell", "ocean-surf"),
        f"{base}.midground.water.surf.preset must be 'calm-lake', 'lake-swell', or 'ocean-surf'",
    )

    def in_surf_range(field: str, value: Any) -> bool:
        lower, upper = MIDGROUND_SURF_RANGES[field]
        return is_finite_number(value) and lower <= value <= upper

    for field in MIDGROUND_SURF_RANGES:
        if field not in surf:
            continue
        require(
            in_surf_range(field, surf[field]),
            f"{base}.midground.water.surf.{field} must be finite and within range",
        )
    origin = surf["originMeters"]
    require(
        isinstance(origin, list) and len(origin) == 2
        and all(is_finite_number(v) and abs(v) <= 200 for v in origin),
        f"{base}.midground.water.surf.originMeters must be two finite "
        "values [x, z], each with |v| <= 200",
    )
    cross_shore = surf["crossShoreMeters"]
    along_shore = surf["alongShoreMeters"]
    require(
        is_finite_number(cross_shore) and 2.0 <= cross_shore <= 100.0,
        f"{base}.midground.water.surf.crossShoreMeters must be finite and within 2...100",
    )
    require(
        is_finite_number(along_shore) and 2.0 <= along_shore <= 100.0,
        f"{base}.midground.water.surf.alongShoreMeters must be finite and within 2...100",
    )
    cell_meters = surf.get("cellMeters", 0.25)
    require(
        is_finite_number(cell_meters) and 0.05 <= cell_meters <= 1.0,
        f"{base}.midground.water.surf.cellMeters must be finite and within 0.05...1.0",
    )
    grid_x = -(-cross_shore // cell_meters)  # ceil division, matching PackageV2Store.validate
    grid_z = -(-along_shore // cell_meters)
    require(
        4 <= grid_x <= 256 and 4 <= grid_z <= 256,
        f"{base}.midground.water.surf.cellMeters must keep the solver grid within 4...256 cells per axis",
    )


def validate_midground_water(
    base: str,
    water: Any,
    archive: zipfile.ZipFile,
    infos: dict[str, zipfile.ZipInfo],
    referenced_asset,
    account_image,
) -> None:
    """Validate `destination.midground.water`, the viewer-rendered lake
    plane. Files must exist (checked by `referenced_asset`, shared with every
    other asset reference), the mask must be a genuine positive 2:1
    equirectangular image in the panorama's own projection, and the normal
    map must be a genuine decodable image. Every numeric field mirrors the
    Swift-side range exactly (see `MIDGROUND_WATER_RANGES` above)."""
    require(isinstance(water, dict), f"{base}.midground.water must be an object")
    exact_keys(
        water,
        required={"levelMeters", "mask", "normalMap"},
        optional={
            "tileMeters", "color", "normalStrength", "waveSpeed",
            "reflectionBlur", "sunGlint", "fadeStartMeters", "fadeEndMeters",
            "waveDirectionDegrees", "shore", "waves", "surf",
        },
        context=f"{base}.midground.water",
    )

    def in_range(field: str, value: Any) -> bool:
        lower, upper = MIDGROUND_WATER_RANGES[field]
        return is_finite_number(value) and lower <= value <= upper

    require(
        in_range("levelMeters", water["levelMeters"]),
        f"{base}.midground.water.levelMeters must be finite and within range",
    )
    mask_path = referenced_asset(base, water["mask"], "midground.water.mask")
    mask_dimensions = archive_image_dimensions(
        archive, infos[mask_path], mask_path, allow_exr=False)
    account_image(mask_path, mask_dimensions)
    require(
        mask_dimensions[0] == 2 * mask_dimensions[1],
        f"{mask_path} must be a positive 2:1 equirectangular mask",
    )
    _, _, _, mask_color_type = png_ihdr(archive, infos[mask_path], mask_path)
    require(mask_color_type == 0, f"{mask_path} must be a grayscale PNG")
    normal_path = referenced_asset(
        base, water["normalMap"], "midground.water.normalMap")
    account_image(
        normal_path,
        archive_image_dimensions(archive, infos[normal_path], normal_path, allow_exr=False),
    )
    _, _, _, normal_color_type = png_ihdr(archive, infos[normal_path], normal_path)
    require(normal_color_type in {2, 6}, f"{normal_path} must be an RGB PNG")

    for field in (
        "tileMeters", "normalStrength", "waveSpeed", "reflectionBlur",
        "sunGlint", "fadeStartMeters", "fadeEndMeters", "waveDirectionDegrees",
    ):
        if field not in water:
            continue
        require(
            in_range(field, water[field]),
            f"{base}.midground.water.{field} must be finite and within range",
        )
    if "fadeStartMeters" in water and "fadeEndMeters" in water:
        require(
            water["fadeStartMeters"] < water["fadeEndMeters"],
            f"{base}.midground.water.fadeEndMeters must exceed fadeStartMeters",
        )
    if "color" in water:
        color = water["color"]
        require(
            isinstance(color, list) and len(color) == 3
            and all(is_finite_number(v) and 0 <= v <= 1 for v in color),
            f"{base}.midground.water.color must be three finite values between 0 and 1",
        )
    if "waves" in water:
        validate_midground_water_waves(
            base, water["waves"], archive, infos, referenced_asset, account_image)
    if "shore" in water:
        validate_midground_water_shore(
            base, water["shore"], archive, infos, referenced_asset, account_image)
    if "surf" in water:
        validate_midground_water_surf(base, water["surf"], "shore" in water)


def validate_payload(
    archive: zipfile.ZipFile,
    infos: dict[str, zipfile.ZipInfo],
    manifest: dict[str, Any],
    json_cache: dict[str, dict[str, Any]],
    check_bindings: bool = True,
) -> dict[str, Any]:
    warnings = []
    binding_rooms: list[tuple[str, str]] = []
    sun_heuristic_findings = []
    contents = manifest["contents"]
    declared = {
        collection: set(contents.get(field) or [])
        for collection, (field, _) in COLLECTIONS.items()
    }
    for path in infos:
        if path == "locusplace.json":
            continue
        components = path.split("/")
        require(
            len(components) >= 4 and components[0] == "catalog"
            and components[1] in COLLECTIONS
            and components[2] in declared[components[1]],
            f"unknown or undeclared payload path: {path}",
        )

    packages: dict[str, dict[str, dict[str, Any]]] = {
        collection: {} for collection in COLLECTIONS
    }
    referenced_files: set[str] = set()
    for collection, (_, filename) in COLLECTIONS.items():
        for package_id in sorted(declared[collection]):
            path = f"catalog/{collection}/{package_id}/{filename}"
            require(path in infos, f"missing Package-v2 manifest: {path}")
            value = json_cache.get(path)
            require(value is not None, f"Package-v2 manifest was not decoded: {path}")
            expected_version = 1 if collection == "scenes" else 2
            require(type(value.get("formatVersion")) is int and value["formatVersion"] == expected_version,
                    f"{path} must use formatVersion {expected_version}")
            require(value.get("id") == package_id, f"{path} has mismatched ID")
            require_text(value.get("title"), f"{path}.title", 10_000)
            packages[collection][package_id] = value
            referenced_files.add(path)

    def referenced_asset(base: str, raw: Any, field: str) -> str:
        path = package_asset(base, raw, infos, field)
        referenced_files.add(path)
        return path

    def motion_field(base, package, is_room):
        if "flexibleMotion" not in package:
            return
        from flexible_motion_contract import MINIMUM_APP, validate_field, validate_motion
        require(parse_version(manifest["minimumAppVersion"], "minimumAppVersion") >= MINIMUM_APP,
                "flexibleMotion requires minimumAppVersion >= 2.0.1")
        require(not any(k in package for k in ("celestial", "nearOrbit", "blackHole")),
                "flexibleMotion is incompatible with orbital Views")
        value = package["flexibleMotion"]
        validate_motion(value, is_room, require)
        path = referenced_asset(base, value["path"], "flexibleMotion.path")
        with archive.open(infos[path]) as stream:
            validate_field(stream, infos[path].file_size, "spanMeters" in value, require)

    def title_ids(items: Any) -> set[str]:
        if not isinstance(items, list):
            return set()
        return {item["id"] for item in items
                if isinstance(item, dict) and isinstance(item.get("id"), str)}

    def validate_display_localizations(
        package: dict[str, Any], context: str, references: dict[str, set[str]]
    ) -> None:
        if "localizations" not in package:
            return
        try:
            validate_localizations(package["localizations"], references=references,
                                   context=context + ".localizations")
        except LocalizationError as error:
            raise ValidationError(str(error)) from error

    total_pixels = 0
    from water_contract import GENERATED_TEXTURE_BYTES, GLOW_TEXTURE_BYTES, MAXIMUM_TEXTURE_BYTES, OCEAN_TEXTURE_BYTES, REFLECTION_REGISTRATION_TEXTURE_BYTES, texture_bytes
    total_water_bytes = GENERATED_TEXTURE_BYTES
    glow_texture_reserved = False
    total_oceans = 0
    for collection in ('destinations', 'spaces'):
        for sound_id, sound_package in packages[collection].items():
            if sound_package.get('sound') is not None:
                from package_sound import validate_definition, MINIMUM_APP, MUSIC_MINIMUM_APP, has_music
                require(parse_version(manifest['minimumAppVersion'], 'minimumAppVersion') >= MINIMUM_APP,
                        'sound requires minimumAppVersion >= 1.1.4')
                if has_music(sound_package['sound']):
                    require(parse_version(manifest['minimumAppVersion'], 'minimumAppVersion') >= MUSIC_MINIMUM_APP,
                            'Room music requires minimumAppVersion >= 1.4.1')
                for raw in validate_definition(sound_package['sound'], require, 'view' if collection == 'destinations' else 'room'):
                    asset = referenced_asset(f'catalog/{collection}/{sound_id}', raw, 'sound.path')
                    require(0 < infos[asset].file_size <= 128 * 1024 * 1024, 'sound asset byte limit')
    if any("shore" in destination for destination in packages["destinations"].values()):
        # The shore solver and an FFT ocean are the two active-animation
        # compute exceptions; a package never runs both.
        from shore_contract import has_ocean_region
        require(not any(has_ocean_region(package.get("water"))
                        for collection in ("destinations", "spaces")
                        for package in packages[collection].values()),
                "shore cannot coexist with an ocean water region")
    for destination_id, destination in packages["destinations"].items():
        for profile_name in ("celestial", "nearOrbit"):
            profile = destination.get(profile_name)
            require(not (isinstance(profile, dict) and "oceanGlint" in profile),
                    "oceanGlint is retired and unsupported by the current Locus reader")
        base = f"catalog/destinations/{destination_id}"
        validate_display_localizations(destination, base, {
            "seatTitles": set(),
            "seatGroupTitles": set(),
            "soundTitles": title_ids((destination.get("sound") or {}).get("sources")),
            "mediaTitles": title_ids((destination.get("media") or {}).get("sources")),
            "lightTitles": title_ids((destination.get("lighting") or {}).get("luminaireGroups")),
            "animationTitles": title_ids(destination.get("ambientAnimations")),
            "videoTitles": title_ids(destination.get("videoSurfaces")),
            "particleTitles": title_ids(destination.get("particleEffects")),
            "tvTitles": set(),
            "interactiveTitles": interactive_state_title_ids(destination.get("interactiveStates")),
        })
        for field in ("depthLayers", "splat", "audio"):
            require(
                destination.get(field) is None,
                f"unsupported public-import Destination field: {field}",
            )
        panorama = destination.get("panorama")
        require(isinstance(panorama, dict), f"{base}/destination.json.panorama is required")
        require(panorama.get("projection") == "equirectangular", "unsupported panorama projection")
        width = panorama.get("width")
        height = panorama.get("height")
        require(type(width) is int and type(height) is int and width > 0 and width == 2 * height,
                f"{base} panorama dimensions must be positive 2:1")
        initial_yaw = panorama.get("initialYawDegrees")
        require(
            initial_yaw is None or is_finite_number(initial_yaw),
            f"{base}.panorama.initialYawDegrees must be finite",
        )
        panorama_path = referenced_asset(base, panorama.get("path"), "panorama.path")
        dimensions = archive_image_dimensions(
            archive, infos[panorama_path], panorama_path, allow_exr=False)
        panorama_dimensions = dimensions
        require(dimensions == (width, height), f"{panorama_path} dimensions do not match manifest")
        total_pixels = add_pixels(
            total_pixels, dimensions, panorama_path,
            maximum_dimension=IMAGE_DIMENSION, maximum_total=TOTAL_IMAGE_PIXELS,
        )
        # #2096's root panorama remains the daylight source. Its second
        # full-frame night source must be a real, same-sized equirectangular
        # image and joins the exact same archive/pixel closure before its v2
        # ASTC sidecar can be registered below.
        panorama_blend_gpu_source = None
        sun_path_value = (destination.get("environment") or {}).get("sunPath")
        if isinstance(sun_path_value, dict) and "panoramaBlend" in sun_path_value:
            from sun_path_contract import validate_panorama_blend
            blend = validate_panorama_blend(sun_path_value["panoramaBlend"], require)
            require(blend["path"] != panorama["path"],
                    "sunPath.panoramaBlend.path must be distinct from panorama.path")
            blend_asset = referenced_asset(base, blend["path"], "environment.sunPath.panoramaBlend.path")
            blend_dimensions = archive_image_dimensions(archive, infos[blend_asset], blend_asset, allow_exr=False)
            require(blend_dimensions == dimensions,
                    "sunPath.panoramaBlend dimensions must match panorama dimensions")
            require(blend_dimensions[0] == 2 * blend_dimensions[1],
                    "sunPath.panoramaBlend must be equirectangular 2:1")
            total_pixels = add_pixels(
                total_pixels, blend_dimensions, blend_asset,
                maximum_dimension=IMAGE_DIMENSION, maximum_total=TOTAL_IMAGE_PIXELS,
            )
            panorama_blend_gpu_source = (blend["path"], blend_dimensions, blend_asset)
        require(not (destination.get("clouds") is not None and destination.get("media") is not None), "clouds cannot coexist with media in v1")
        media = destination.get("media")
        if media is not None:
            from panorama_media import (validate_definition, MINIMUM_APP,
                                        DAY_NIGHT_MINIMUM_APP)
            require(parse_version(manifest["minimumAppVersion"], "minimumAppVersion") >= MINIMUM_APP,
                    "panorama media requires minimumAppVersion >= 1.1.2")
            paths = validate_definition(media, require)
            require(hashlib.sha256(archive.read(panorama_path)).hexdigest() == media["sourcePanoramaSHA256"],
                    "media panorama hash mismatch")
            mask_path = referenced_asset(base, media["mask"], "media.mask")
            mask_dimensions = archive_image_dimensions(archive, infos[mask_path], mask_path, allow_exr=False)
            require(mask_dimensions[0] == 2 * mask_dimensions[1], "media mask must be equirectangular 2:1")
            total_pixels = add_pixels(total_pixels, mask_dimensions, mask_path,
                                      maximum_dimension=IMAGE_DIMENSION, maximum_total=TOTAL_IMAGE_PIXELS)
            for kind, raw in paths:
                asset_path = referenced_asset(base, raw, "media." + kind)
                require(0 < infos[asset_path].file_size <= 128 * 1024 * 1024, "media asset byte limit")
                with archive.open(asset_path) as source:
                    signature = source.read(12)
                if kind == "video" or raw.lower().endswith('.m4a'):
                    require(signature[4:8] == b'ftyp', "media requires MP4/M4A container")
                    if kind == "video":
                        require_media_video_pixel_format(archive, infos[asset_path], asset_path)
                else:
                    require(raw.lower().endswith('.mp3') and (signature[:3] == b'ID3' or
                            (len(signature) >= 2 and signature[0] == 255 and signature[1] & 224 == 224)),
                            "media requires MP3 or M4A audio")
            day_night = media.get("dayNight")
            if day_night is not None:
                require(parse_version(manifest["minimumAppVersion"], "minimumAppVersion") >= DAY_NIGHT_MINIMUM_APP,
                        "media.dayNight requires minimumAppVersion >= 1.4.11")
                sun_path = (destination.get("environment") or {}).get("sunPath")
                blend = sun_path.get("panoramaBlend") if isinstance(sun_path, dict) else None
                require(isinstance(blend, dict),
                        "media.dayNight requires sunPath.panoramaBlend")
                night_path = referenced_asset(base, blend.get("path"),
                                              "environment.sunPath.panoramaBlend.path")
                require(hashlib.sha256(archive.read(night_path)).hexdigest()
                        == day_night["nightPanoramaSHA256"],
                        "media.dayNight night panorama hash mismatch")
                video_sources = {source["id"]: source["video"] for source in media["sources"]
                                 if "video" in source}
                decode_pixels = 0
                for index, pair in enumerate(day_night["sources"]):
                    video_path = referenced_asset(base, video_sources[pair["source"]],
                                                   "media.video")
                    video_size = media_video_dimensions(archive, infos[video_path], video_path)
                    require(video_size[0] <= 4096 and video_size[1] <= 2048,
                            "media.dayNight video dimensions exceed 4096x2048")
                    decode_pixels += video_size[0] * video_size[1]
                    for kind in ("lighting", "emission"):
                        image_path = referenced_asset(
                            base, pair[kind], f"media.dayNight.sources[{index}].{kind}")
                        map_dimensions = archive_image_dimensions(
                            archive, infos[image_path], image_path, allow_exr=False)
                        image_data = archive.read(image_path)
                        _, _, depth, color = light_layer_png_info(image_data, image_path)
                        require(depth == 8 and color == 2 and not png_has_transparency_chunk(image_data),
                                f"{image_path} must be an 8-bit RGB PNG without alpha")
                        require(map_dimensions == video_size,
                                f"{image_path} dimensions must match its media video")
                        total_pixels = add_pixels(total_pixels, map_dimensions, image_path,
                                                  maximum_dimension=4096,
                                                  maximum_total=TOTAL_IMAGE_PIXELS)
                require(decode_pixels <= 4096 * 2048,
                        "media.dayNight aggregate decode budget exceeds 4096x2048x30.1")
        near_orbit = destination.get("nearOrbit")
        # v2 only: global fields and tile paths that are eligible
        # `gpuTextures` sources, `source -> (field, dimensions, asset)`, plus
        # the tile source paths every one of which must carry a sidecar.
        near_orbit_gpu_sources: dict[str, tuple[str, tuple[int, int], str]] = {}
        near_orbit_tile_sources: list[str] = []
        near_orbit_v2 = (isinstance(near_orbit, dict) and type(near_orbit.get("version")) is int
                         and near_orbit["version"] == 2)
        if near_orbit_v2:
            from near_orbit_profile import (ASSETS_V2, MINIMUM_APP_V2, MINIMUM_APP_SURFACE,
                                            MINIMUM_APP_OCEAN_GLINT,
                                            validate as validate_near_orbit,
                                            proof_path, validate_proof, validate_star_catalog,
                                            validate_tile_manifest, validate_surface_manifest,
                                            STAR_CATALOG_MAX_BYTES, PROOF_MAX_BYTES)
            require(parse_version(manifest["minimumAppVersion"], "minimumAppVersion") >= MINIMUM_APP_V2,
                    "nearOrbit v2 requires minimumAppVersion >= 1.3.0")
            if "oceanGlint" in near_orbit:
                require(parse_version(manifest["minimumAppVersion"], "minimumAppVersion") >= MINIMUM_APP_OCEAN_GLINT,
                        "nearOrbit v2 requires minimumAppVersion >= 1.3.2")
            try:
                validate_near_orbit(near_orbit)
            except ValueError as error:
                raise ValidationError(str(error)) from error
            if "surface" in near_orbit:
                require(parse_version(manifest["minimumAppVersion"], "minimumAppVersion") >= MINIMUM_APP_SURFACE,
                        "nearOrbit surface requires minimumAppVersion >= 1.3.2")
            require(near_orbit["fallbackPanorama"] == panorama["path"],
                    "nearOrbit fallbackPanorama must equal panorama.path")
            require(all(destination.get(field) is None for field in (
                "celestial", "sky", "media", "midground", "water", "fireflies", "clouds", "pointLights")),
                "nearOrbit cannot coexist with other dynamic View profiles")
            require((destination.get("environment") or {}).get("sunPath") is None,
                    "nearOrbit cannot coexist with environment.sunPath")
            near_assets = {}
            near_images = {}
            image_paths = {field: near_orbit[field] for field in ASSETS_V2}
            if "oceanGlint" in near_orbit:
                image_paths["oceanGlint.mask"] = near_orbit["oceanGlint"]["mask"]
            for field, raw in image_paths.items():
                asset = referenced_asset(base, raw, "nearOrbit." + field)
                near_assets[raw] = asset
                near_dimensions = archive_image_dimensions(archive, infos[asset], asset, allow_exr=False)
                require(near_dimensions[0] == 2 * near_dimensions[1] and near_dimensions[0] <= 8192,
                        "nearOrbit.%s image dimensions exceed profile limits" % field)
                opaque_gray = field in ("cloudTexture", "oceanGlint.mask") and opaque_grayscale_image(archive, infos[asset], asset)
                if field == "oceanGlint.mask":
                    require(opaque_gray, "oceanGlint.mask must be opaque grayscale PNG")
                near_images[field] = (near_dimensions[0], near_dimensions[1], opaque_gray)
                if field != "fallbackPanorama":
                    total_pixels = add_pixels(total_pixels, near_dimensions, asset,
                        maximum_dimension=8192, maximum_total=TOTAL_IMAGE_PIXELS)
                if field != "skyMask":
                    near_orbit_gpu_sources[raw] = (field, near_dimensions, asset)
            catalog_asset = referenced_asset(base, near_orbit['starCatalog'], 'nearOrbit.starCatalog')
            near_assets[near_orbit['starCatalog']] = catalog_asset
            require(infos[catalog_asset].file_size <= STAR_CATALOG_MAX_BYTES, 'nearOrbit star catalog exceeds byte budget')
            validate_star_catalog(json_cache.get(catalog_asset), require)
            if "tiles" in near_orbit:
                tiles = near_orbit["tiles"]
                manifest_asset = referenced_asset(base, tiles["manifest"], "nearOrbit.tiles.manifest")
                near_assets[tiles["manifest"]] = manifest_asset
                tile_assets = {}
                def read_tile(raw):
                    tile_assets[raw] = referenced_asset(base, raw, "nearOrbit.tiles")
                    return archive.read(tile_assets[raw])
                try:
                    tile_manifest = validate_tile_manifest(near_orbit, archive.read(manifest_asset), read_tile)
                except ValueError as error:
                    raise ValidationError(str(error)) from error
                for entry in tile_manifest["tiles"]:
                    raw = entry["path"]
                    asset = tile_assets[raw]
                    tile_dimensions = archive_image_dimensions(archive, infos[asset], asset, allow_exr=False)
                    require(tile_dimensions == (tiles["tileSize"], tiles["tileSize"]),
                            "nearOrbit tile %s must be %d square" % (raw, tiles["tileSize"]))
                    total_pixels = add_pixels(total_pixels, tile_dimensions, asset,
                        maximum_dimension=tiles["tileSize"], maximum_total=TOTAL_IMAGE_PIXELS)
                    near_orbit_gpu_sources[raw] = ("tile", tile_dimensions, asset)
                    near_orbit_tile_sources.append(raw)
                if "surface" in near_orbit:
                    # Per-tile terrain slopes and water cover on the same grid:
                    # lossless 8-bit RGB PNGs, each streamed from a linear
                    # ASTC sidecar (docs/package-spec-v2.md "Surface data").
                    surface = near_orbit["surface"]
                    surface_manifest_asset = referenced_asset(base, surface["manifest"], "nearOrbit.surface.manifest")
                    near_assets[surface["manifest"]] = surface_manifest_asset
                    surface_assets = {}
                    def read_surface(raw):
                        surface_assets[raw] = referenced_asset(base, raw, "nearOrbit.surface")
                        return archive.read(surface_assets[raw])
                    try:
                        surface_manifest = validate_surface_manifest(
                            near_orbit, archive.read(surface_manifest_asset), read_surface,
                            [entry["path"] for entry in tile_manifest["tiles"]])
                    except ValueError as error:
                        raise ValidationError(str(error)) from error
                    for entry in surface_manifest["tiles"]:
                        raw = entry["path"]
                        asset = surface_assets[raw]
                        surface_dimensions = archive_image_dimensions(archive, infos[asset], asset, allow_exr=False)
                        require(surface_dimensions == (surface["tileSize"], surface["tileSize"]),
                                "nearOrbit surface tile %s must be %d square" % (raw, surface["tileSize"]))
                        _, _, bit_depth, color_type = png_ihdr(archive, infos[asset], asset)
                        require(bit_depth == 8 and color_type == 2,
                                "nearOrbit surface tile %s must be an 8-bit RGB PNG" % raw)
                        total_pixels = add_pixels(total_pixels, surface_dimensions, asset,
                            maximum_dimension=surface["tileSize"], maximum_total=TOTAL_IMAGE_PIXELS)
                        near_orbit_gpu_sources[raw] = ("surface", surface_dimensions, asset)
                        near_orbit_tile_sources.append(raw)
            proof_asset = referenced_asset(base, proof_path(near_orbit), "nearOrbit fallback proof")
            require(infos[proof_asset].file_size <= PROOF_MAX_BYTES, 'nearOrbit fallback proof exceeds byte budget')
            try:
                validate_proof(near_orbit, json_cache.get(proof_asset),
                               lambda raw: archive.read(near_assets[raw]))
            except ValueError as error:
                raise ValidationError(str(error)) from error
        elif near_orbit is not None:
            from near_orbit_profile import (ASSETS, MINIMUM_APP, validate as validate_near_orbit,
                                            proof_path, validate_proof, validate_star_catalog,
                                            validate_texture_budget, STAR_CATALOG_MAX_BYTES, PROOF_MAX_BYTES)
            require(parse_version(manifest["minimumAppVersion"], "minimumAppVersion") >= MINIMUM_APP,
                    "nearOrbit requires minimumAppVersion >= 1.3.0")
            try:
                validate_near_orbit(near_orbit)
            except ValueError as error:
                raise ValidationError(str(error)) from error
            require(near_orbit["fallbackPanorama"] == panorama["path"],
                    "nearOrbit fallbackPanorama must equal panorama.path")
            require(all(destination.get(field) is None for field in (
                "celestial", "sky", "media", "midground", "water", "fireflies", "clouds", "pointLights")),
                "nearOrbit cannot coexist with other dynamic View profiles")
            require((destination.get("environment") or {}).get("sunPath") is None,
                    "nearOrbit cannot coexist with environment.sunPath")
            near_assets = {}
            near_images = {}
            for field in ASSETS:
                asset = referenced_asset(base, near_orbit[field], "nearOrbit." + field)
                near_assets[near_orbit[field]] = asset
                near_dimensions = archive_image_dimensions(archive, infos[asset], asset, allow_exr=False)
                square = field in ("regionTexture", "regionMask")
                maximum = 2048 if square else (8192 if field == "galaxyTexture" else 4096)
                require(near_dimensions[0] == near_dimensions[1] * (1 if square else 2)
                        and near_dimensions[0] <= maximum,
                        "nearOrbit.%s image dimensions exceed profile limits" % field)
                if field == "regionTexture":
                    require(near_dimensions == (1024, 1024), "nearOrbit.regionTexture must be 1024 square for the native LOD pool")
                opaque_gray = field in ('cloudTexture', 'regionMask') and opaque_grayscale_image(archive, infos[asset], asset)
                near_images[field] = (near_dimensions[0], near_dimensions[1], opaque_gray)
                if field != "fallbackPanorama":
                    total_pixels = add_pixels(total_pixels, near_dimensions, asset,
                        maximum_dimension=maximum, maximum_total=TOTAL_IMAGE_PIXELS)
            validate_texture_budget(near_images, require)
            catalog_asset = referenced_asset(base, near_orbit['starCatalog'], 'nearOrbit.starCatalog')
            near_assets[near_orbit['starCatalog']] = catalog_asset
            require(infos[catalog_asset].file_size <= STAR_CATALOG_MAX_BYTES, 'nearOrbit star catalog exceeds byte budget')
            validate_star_catalog(json_cache.get(catalog_asset), require)
            proof_asset = referenced_asset(base, proof_path(near_orbit), "nearOrbit fallback proof")
            require(infos[proof_asset].file_size <= PROOF_MAX_BYTES, 'nearOrbit fallback proof exceeds byte budget')
            try:
                validate_proof(near_orbit, json_cache.get(proof_asset),
                               lambda raw: archive.read(near_assets[raw]))
            except ValueError as error:
                raise ValidationError(str(error)) from error
        celestial = destination.get("celestial")
        # Populated only for the four celestial fields that are eligible
        # `gpuTextures` (v2) sources: `sunDisc.skyMask` is intentionally
        # excluded (docs/package-spec-v2.md "View GPU texture sidecar v2").
        celestial_gpu_texture_sources: dict[str, tuple[str, tuple[int, int], str]] = {}
        if celestial is not None:
            from celestial_view import validate_definition as validate_celestial, minimum_app as celestial_minimum_app
            require(parse_version(manifest["minimumAppVersion"], "minimumAppVersion") >= celestial_minimum_app(celestial),
                    "celestial requires minimumAppVersion compatible with profile version")
            require(destination.get("media") is None and destination.get("midground") is None,
                    "celestial cannot coexist with media or midground")
            if destination.get("sky") is not None:
                require(parse_version(manifest["minimumAppVersion"],"minimumAppVersion") >= (1,3,0),"celestial sky requires minimumAppVersion >=1.3.0")
                s=destination["sky"]
                require(isinstance(s,dict) and s.get("stars") is not None and s.get("aurora") is None and s.get("moon") is None and s.get("body") is None,"celestial sky requires stars and excludes aurora/Moon/body")
            for field, raw in validate_celestial(celestial, require).items():
                asset = referenced_asset(base, raw, "celestial." + field)
                celestial_dimensions = archive_image_dimensions(archive, infos[asset], asset, allow_exr=False)
                maximum = 16384 if field == "backgroundPanorama" else 8192
                require(celestial_dimensions[0] == 2 * celestial_dimensions[1] and celestial_dimensions[0] <= maximum,
                        "celestial.%s must be 2:1 and at most %s pixels wide" % (field, maximum))
                total_pixels = add_pixels(total_pixels, celestial_dimensions, asset,
                    maximum_dimension=maximum, maximum_total=TOTAL_IMAGE_PIXELS)
                if field in ("sunDisc.skyMask", "oceanGlint.mask"):
                    _, _, _, color_type = png_ihdr(archive, infos[asset], asset)
                    require(color_type == 0, "celestial.%s must be a grayscale PNG" % field)
                    if field == "oceanGlint.mask":
                        require(opaque_grayscale_image(archive, infos[asset], asset), "oceanGlint.mask must be opaque")
                if field in ("backgroundPanorama", "dayTexture", "nightTexture", "cloudTexture", "oceanGlint.mask"):
                    celestial_gpu_texture_sources[raw] = (field, celestial_dimensions, asset)
            if "advection" in celestial:
                from celestial_advection import validate_flow_header
                advection = celestial["advection"]
                asset = referenced_asset(base, advection["flowTexture"], "celestial.advection.flowTexture")
                validate_flow_header(advection, *png_ihdr(archive, infos[asset], asset), require)
                flow_dimensions = archive_image_dimensions(archive, infos[asset], asset, allow_exr=False)
                total_pixels = add_pixels(total_pixels, flow_dimensions, asset,
                    maximum_dimension=(16 + 1) * 512, maximum_total=TOTAL_IMAGE_PIXELS)
            if "rings" in celestial:
                # A 1-pixel radial profile, not a 2:1 surface image or a
                # gpuTextures source; it still counts toward the image budget.
                from celestial_rings import PROFILE_WIDTH, validate_profile_header
                asset = referenced_asset(base, celestial["rings"]["profileTexture"], "celestial.rings.profileTexture")
                validate_profile_header(*png_ihdr(archive, infos[asset], asset), require)
                profile_dimensions = archive_image_dimensions(archive, infos[asset], asset, allow_exr=False)
                total_pixels = add_pixels(total_pixels, profile_dimensions, asset,
                    maximum_dimension=PROFILE_WIDTH[1], maximum_total=TOTAL_IMAGE_PIXELS)
        black_hole = destination.get("blackHole")
        if black_hole is not None:
            import black_hole_view
            require(parse_version(manifest["minimumAppVersion"], "minimumAppVersion") >= black_hole_view.MINIMUM_APP,
                    "blackHole requires minimumAppVersion >= 1.3.4")
            require(all(destination.get(field) is None for field in black_hole_view.EXCLUDED),
                    "blackHole cannot coexist with other dynamic View profiles")
            require((destination.get("environment") or {}).get("sunPath") is None,
                    "blackHole cannot coexist with environment.sunPath")
            for field, raw in black_hole_view.validate_definition(black_hole, require).items():
                asset = referenced_asset(base, raw, "blackHole." + field)
                dimensions = archive_image_dimensions(archive, infos[asset], asset, allow_exr=False)
                png_format = None
                if asset.lower().endswith(".png"):
                    _, _, bit_depth, color_type = png_ihdr(archive, infos[asset], asset)
                    png_format = (bit_depth, color_type)
                require(field == "skyTexture" or png_format is not None, "blackHole.%s must be a PNG" % field)
                black_hole_view.validate_image(field, dimensions[0], dimensions[1], png_format, require)
                total_pixels = add_pixels(total_pixels, dimensions, asset,
                    maximum_dimension=black_hole_view.SKY_MAX_WIDTH, maximum_total=TOTAL_IMAGE_PIXELS)
        motion_field(base, destination, False)
        if "fireflies" in destination:
            from fireflies_contract import MINIMUM_APP, validate_definition as validate_fireflies
            require(parse_version(manifest["minimumAppVersion"], "minimumAppVersion") >= MINIMUM_APP,
                    "fireflies requires minimumAppVersion >= 1.3.0")
            require(destination.get("celestial") is None,
                    "fireflies cannot coexist with celestial")
            validate_fireflies(destination["fireflies"], require, field=base + ".fireflies")
        if "shore" in destination:
            # docs/package-spec-v2.md "View shore": the computed beach and surf
            # (`locus.view.water.surf.v1`), mirrored by ShoreDefinition.
            from shore_contract import (MINIMUM_APP as SHORE_MINIMUM_APP,
                                        WET_BAND_MINIMUM_APP, has_wet_band,
                                        PANORAMA_BLEND_MINIMUM_APP as SHORE_PANORAMA_BLEND_MINIMUM_APP)
            from shore_contract import validate_destination as validate_shore
            from sun_path_contract import uses_panorama_blend
            require(parse_version(manifest["minimumAppVersion"], "minimumAppVersion") >= SHORE_MINIMUM_APP,
                    "shore requires minimumAppVersion >= 1.4.9")
            validate_shore(destination, require, field=base + ".shore")
            if has_wet_band(destination["shore"]):
                require(parse_version(manifest["minimumAppVersion"], "minimumAppVersion") >= WET_BAND_MINIMUM_APP,
                        "shore.sand.wetBand requires minimumAppVersion >= 1.4.10")
            if uses_panorama_blend((destination.get("environment") or {}).get("sunPath")):
                require(parse_version(manifest["minimumAppVersion"], "minimumAppVersion") >= SHORE_PANORAMA_BLEND_MINIMUM_APP,
                        "sunPath.panoramaBlend with shore requires minimumAppVersion >= 1.4.11")
            bed = destination["shore"].get("bed")
            if bed is not None:
                from shore_contract import validate_bed_image
                bed_path = referenced_asset(base, bed["path"], "shore.bed.path")
                validate_bed_image(*png_ihdr(archive, infos[bed_path], bed_path), require,
                                   field=base + ".shore")
                bed_dimensions = archive_image_dimensions(archive, infos[bed_path], bed_path, allow_exr=False)
                total_pixels = add_pixels(total_pixels, bed_dimensions, bed_path,
                    maximum_dimension=2048, maximum_total=TOTAL_IMAGE_PIXELS)
        if "weatherCloudsDefaultVisible" in destination:
            require(
                type(destination["weatherCloudsDefaultVisible"]) is bool,
                f"{base}.weatherCloudsDefaultVisible must be a boolean",
            )
        if "cloudSea" in destination:
            from cloud_sea_contract import MINIMUM_APP as CLOUD_SEA_MINIMUM_APP
            from cloud_sea_contract import validate_destination as validate_cloud_sea
            require(parse_version(manifest["minimumAppVersion"], "minimumAppVersion") >= CLOUD_SEA_MINIMUM_APP,
                    "cloudSea requires minimumAppVersion >= 1.6.3")
            validate_cloud_sea(destination, require, field=base + ".cloudSea")
            contact = destination["cloudSea"].get("contact")
            if contact is not None:
                contact_path = referenced_asset(base, contact["path"], "cloudSea.contact.path")
                contact_dimensions = archive_image_dimensions(archive, infos[contact_path], contact_path, allow_exr=False)
                total_pixels = add_pixels(total_pixels, contact_dimensions, contact_path,
                    maximum_dimension=2048, maximum_total=TOTAL_IMAGE_PIXELS)
        if "waterShimmer" in destination:
            from water_shimmer_contract import MINIMUM_APP as WATER_SHIMMER_MINIMUM_APP
            from water_shimmer_contract import validate_destination as validate_water_shimmer
            require(
                parse_version(manifest["minimumAppVersion"], "minimumAppVersion") >= WATER_SHIMMER_MINIMUM_APP,
                "waterShimmer requires minimumAppVersion >= 1.7.1",
            )
            validate_water_shimmer(destination, require, field=base + ".waterShimmer")
            motion = destination["waterShimmer"]["version"] == 2
            if motion:
                from water_shimmer_contract import MOTION_MINIMUM_APP
                require(parse_version(manifest["minimumAppVersion"], "minimumAppVersion") >= MOTION_MINIMUM_APP,
                        "waterShimmer v2 requires minimumAppVersion >= 2.0.2")
            mask_path = referenced_asset(base, destination["waterShimmer"]["mask"], "waterShimmer.mask")
            mask_dimensions = archive_image_dimensions(archive, infos[mask_path], mask_path, allow_exr=False)
            total_pixels = add_pixels(
                total_pixels, mask_dimensions, mask_path,
                maximum_dimension=2048, maximum_total=TOTAL_IMAGE_PIXELS,
            )
            if motion:
                width, height, depth, mode = png_ihdr(archive, infos[mask_path], mask_path)
                require((depth, mode) == (8, 2) and width == 2 * height,
                        f"{mask_path} must be a 2:1 RGB8 water mask")
            flow_map = destination["waterShimmer"].get("flowMap")
            if flow_map is not None:
                flow_path = referenced_asset(base, flow_map, "waterShimmer.flowMap")
                flow_dimensions = archive_image_dimensions(archive, infos[flow_path], flow_path, allow_exr=False)
                total_pixels = add_pixels(
                    total_pixels, flow_dimensions, flow_path,
                    maximum_dimension=2048, maximum_total=TOTAL_IMAGE_PIXELS,
                )
                if motion:
                    width, height, depth, mode = png_ihdr(archive, infos[flow_path], flow_path)
                    require((depth, mode) == (8, 2) and 3 * width == 2 * height,
                            f"{flow_path} must be three vertically stacked 2:1 RGB8 motion fields")
        gpu_texture = destination.get("gpuTexture")
        if gpu_texture is not None:
            from gpu_texture_sidecar import MINIMUM_APP as GPU_TEXTURE_MINIMUM_APP
            from gpu_texture_sidecar import validate_definition as validate_gpu_texture
            require(
                parse_version(manifest["minimumAppVersion"], "minimumAppVersion")
                >= GPU_TEXTURE_MINIMUM_APP,
                "gpuTexture requires minimumAppVersion >= 1.2.3",
            )
            ktx_relative = validate_gpu_texture(gpu_texture, require)
            ktx_path = referenced_asset(base, ktx_relative, "gpuTexture.path")
            require(ktx_path.lower().endswith(".ktx"), f"{ktx_path} must be a .ktx file")
            from ktx1 import (
                GL_COMPRESSED_SRGB8_ALPHA8_ASTC_6x6_KHR,
                Ktx1Error,
                astc_6x6_expected_byte_range,
                parse_header,
            )
            ktx_bytes = archive.read(ktx_path)
            try:
                header = parse_header(ktx_bytes)
            except Ktx1Error as error:
                raise ValidationError(f"{ktx_path}: invalid KTX1 header: {error}")
            require(
                header.gl_internal_format == GL_COMPRESSED_SRGB8_ALPHA8_ASTC_6x6_KHR,
                f"{ktx_path} must be ASTC 6x6 sRGB (glInternalFormat 0x93d4)",
            )
            require(
                (header.pixel_width, header.pixel_height)
                == (gpu_texture["width"], gpu_texture["height"]) == panorama_dimensions,
                f"{ktx_path} dimensions do not match gpuTexture manifest and panorama",
            )
            require(
                header.number_of_mipmap_levels == gpu_texture["mipmapLevels"],
                f"{ktx_path} mip level count does not match gpuTexture manifest",
            )
            lower, upper = astc_6x6_expected_byte_range(
                gpu_texture["width"], gpu_texture["height"])
            require(
                lower <= infos[ktx_path].file_size <= upper,
                f"{ktx_path} size is not plausible for ASTC 6x6 sRGB at its declared dimensions",
            )
            require(
                hashlib.sha256(archive.read(panorama_path)).hexdigest()
                == gpu_texture["sourcePanoramaSHA256"],
                "gpuTexture source panorama hash mismatch",
            )
        gpu_textures = destination.get("gpuTextures")
        gpu_sidecar_sizes: dict[str, int] = {}
        if gpu_textures is not None:
            require(gpu_texture is None,
                    "destination cannot declare both gpuTexture and gpuTextures")
            from gpu_texture_sidecar import (
                FORMAT as GPU_TEXTURE_FORMAT_SRGB,
                FORMAT_LINEAR as GPU_TEXTURE_FORMAT_LINEAR,
                MINIMUM_APP_V2 as GPU_TEXTURE_V2_MINIMUM_APP,
                validate_definition_v2 as validate_gpu_textures,
            )
            require(
                parse_version(manifest["minimumAppVersion"], "minimumAppVersion")
                >= GPU_TEXTURE_V2_MINIMUM_APP,
                "gpuTextures requires minimumAppVersion >= 1.3.0",
            )
            from ktx1 import (
                GL_COMPRESSED_RGBA_ASTC_6x6_KHR,
                GL_COMPRESSED_SRGB8_ALPHA8_ASTC_6x6_KHR,
                Ktx1Error,
                astc_6x6_expected_byte_range,
                parse_header,
            )
            # Every source a gpuTextures entry may legally name, with the
            # format it must use and its already-validated real dimensions:
            # the sky panorama (always sRGB) plus any eligible celestial
            # texture (linear only for cloudTexture, matching the `.raw`
            # RealityKit semantic it is sampled with).
            allowed_sources = {panorama["path"]: (GPU_TEXTURE_FORMAT_SRGB, panorama_dimensions, panorama_path)}
            if panorama_blend_gpu_source is not None:
                source, source_dimensions, source_asset = panorama_blend_gpu_source
                allowed_sources[source] = (GPU_TEXTURE_FORMAT_SRGB, source_dimensions, source_asset)
            for source_path, (field, source_dimensions, source_asset_path) in celestial_gpu_texture_sources.items():
                fmt = GPU_TEXTURE_FORMAT_LINEAR if field in ("cloudTexture", "oceanGlint.mask") else GPU_TEXTURE_FORMAT_SRGB
                allowed_sources[source_path] = (fmt, source_dimensions, source_asset_path)
            for source_path, (field, source_dimensions, source_asset_path) in near_orbit_gpu_sources.items():
                # Surface tiles and the glint mask are raw data, like clouds.
                fmt = (GPU_TEXTURE_FORMAT_LINEAR if field in ("cloudTexture", "surface", "oceanGlint.mask")
                       else GPU_TEXTURE_FORMAT_SRGB)
                allowed_sources[source_path] = (fmt, source_dimensions, source_asset_path)
            entries = validate_gpu_textures(gpu_textures, require)
            for index, entry in enumerate(entries):
                source = entry["source"]
                require(source in allowed_sources,
                        f"gpuTextures[{index}].source is not one of this View's eligible images")
                expected_format, expected_dimensions, source_asset = allowed_sources[source]
                require(entry["format"] == expected_format,
                        f"gpuTextures[{index}] must use format {expected_format} for source {source}")
                ktx_path = referenced_asset(base, entry["path"], f"gpuTextures[{index}].path")
                require(ktx_path.lower().endswith(".ktx"), f"{ktx_path} must be a .ktx file")
                gpu_sidecar_sizes[source] = infos[ktx_path].file_size
                ktx_bytes = archive.read(ktx_path)
                try:
                    header = parse_header(ktx_bytes)
                except Ktx1Error as error:
                    raise ValidationError(f"{ktx_path}: invalid KTX1 header: {error}")
                expected_internal_format = (
                    GL_COMPRESSED_RGBA_ASTC_6x6_KHR
                    if expected_format == GPU_TEXTURE_FORMAT_LINEAR
                    else GL_COMPRESSED_SRGB8_ALPHA8_ASTC_6x6_KHR
                )
                require(
                    header.gl_internal_format == expected_internal_format,
                    f"{ktx_path} must be ASTC 6x6 {'linear' if expected_format == GPU_TEXTURE_FORMAT_LINEAR else 'sRGB'} "
                    f"(glInternalFormat 0x{expected_internal_format:x})",
                )
                require(
                    (header.pixel_width, header.pixel_height)
                    == (entry["width"], entry["height"]) == expected_dimensions,
                    f"{ktx_path} dimensions do not match gpuTextures manifest and its source image",
                )
                require(
                    header.number_of_mipmap_levels == entry["mipmapLevels"],
                    f"{ktx_path} mip level count does not match gpuTextures manifest",
                )
                lower, upper = astc_6x6_expected_byte_range(entry["width"], entry["height"])
                require(
                    lower <= infos[ktx_path].file_size <= upper,
                    f"{ktx_path} size is not plausible for its declared ASTC 6x6 format and dimensions",
                )
                require(
                    hashlib.sha256(archive.read(source_asset)).hexdigest() == entry["sourceSHA256"],
                    f"gpuTextures[{index}] source hash mismatch",
                )
        if panorama_blend_gpu_source is not None:
            blend_source = panorama_blend_gpu_source[0]
            require(gpu_texture is None,
                    "sunPath.panoramaBlend requires gpuTextures v2, not legacy gpuTexture")
            require(gpu_textures is not None,
                    "sunPath.panoramaBlend requires gpuTextures sidecars for both panoramas")
            declared_sidecar_sources = {entry["source"] for entry in gpu_textures}
            require(panorama["path"] in declared_sidecar_sources and blend_source in declared_sidecar_sources,
                    "sunPath.panoramaBlend requires gpuTextures sidecars for both panoramas")
        if near_orbit_v2:
            # Every streamed tile must ship its ASTC sidecar; globals count at
            # their sidecar size when they have one (docs/package-spec-v2.md
            # "View near orbit v2").
            from near_orbit_profile import validate_texture_budget_v2
            for raw in near_orbit_tile_sources:
                require(raw in gpu_sidecar_sizes,
                        "nearOrbit tile %s has no gpuTextures sidecar" % raw)
            validate_texture_budget_v2(
                near_images,
                {field: gpu_sidecar_sizes[raw] for field, raw in image_paths.items()
                 if raw in gpu_sidecar_sizes},
                require)
        point_lights = destination.get("pointLights")
        if point_lights is not None:
            from point_lights import (MAXIMUM_BYTES as POINT_LIGHTS_MAXIMUM_BYTES,
                                      MINIMUM_APP as POINT_LIGHTS_MINIMUM_APP,
                                      validate_definition as validate_point_lights,
                                      validate_table as validate_point_lights_table)
            require(
                parse_version(manifest["minimumAppVersion"], "minimumAppVersion")
                >= POINT_LIGHTS_MINIMUM_APP,
                "pointLights requires minimumAppVersion >= 1.2.5",
            )
            table_relative = validate_point_lights(point_lights, require)
            table_path = referenced_asset(base, table_relative, "pointLights.table")
            require(infos[table_path].file_size <= POINT_LIGHTS_MAXIMUM_BYTES,
                    "point-lights table byte limit")
            validate_point_lights_table(
                decoded_member(archive, infos[table_path], table_path), require)
        if "skyRadiusMeters" in destination:
            require(
                parse_version(manifest["minimumAppVersion"], "minimumAppVersion") >= (1, 5, 1),
                "skyRadiusMeters requires minimumAppVersion >= 1.5.1",
            )
            sky_radius_meters = destination["skyRadiusMeters"]
            require(
                is_finite_number(sky_radius_meters) and 80.0 <= float(sky_radius_meters) <= 1600.0,
                f"{base}.skyRadiusMeters must be a finite number in [80, 1600]",
            )
            require(
                all(destination.get(field) is None for field in ("celestial", "nearOrbit", "blackHole")),
                "skyRadiusMeters cannot coexist with celestial, nearOrbit or blackHole",
            )
        if "skyMask" in destination:
            require(
                parse_version(manifest["minimumAppVersion"], "minimumAppVersion") >= (1, 7, 1),
                "skyMask requires minimumAppVersion >= 1.7.1",
            )
            require(
                all(destination.get(field) is None for field in ("sky", "celestial", "nearOrbit", "blackHole")),
                "skyMask cannot coexist with sky, celestial, nearOrbit or blackHole",
            )
            standalone_sky_mask = destination["skyMask"]
            require(
                isinstance(standalone_sky_mask, str)
                and bool(standalone_sky_mask)
                and standalone_sky_mask.lower().endswith(".png"),
                f"{base}.skyMask must be a relative .png path",
            )
            standalone_sky_mask_path = referenced_asset(base, standalone_sky_mask, "skyMask")
            standalone_sky_mask_dims = archive_image_dimensions(
                archive, infos[standalone_sky_mask_path], standalone_sky_mask_path, allow_exr=False)
            total_pixels = add_pixels(
                total_pixels, standalone_sky_mask_dims, standalone_sky_mask_path,
                maximum_dimension=IMAGE_DIMENSION, maximum_total=TOTAL_IMAGE_PIXELS,
            )
            require(
                standalone_sky_mask_dims[0] == 2 * standalone_sky_mask_dims[1],
                f"{standalone_sky_mask_path} must be a positive 2:1 equirectangular mask",
            )
            _, _, _, standalone_sky_mask_color = png_ihdr(
                archive, infos[standalone_sky_mask_path], standalone_sky_mask_path)
            require(
                standalone_sky_mask_color == 0,
                f"{standalone_sky_mask_path} must be a grayscale PNG",
            )
        provenance_path = referenced_asset(
            base, destination.get("provenance"), "provenance"
        )
        require(infos[provenance_path].file_size <= PROVENANCE_BYTES,
                f"provenance budget exceeded: {provenance_path}")
        provenance_value = decoded_member(archive, infos[provenance_path], provenance_path)
        validate_provenance(provenance_value, provenance_path)
        provenance_detail = destination.get("provenanceDetail")
        if provenance_detail is not None:
            destination_manifest_path = f"{base}/destination.json"
            require(
                isinstance(provenance_detail, dict),
                f"{destination_manifest_path}.provenanceDetail must be an object",
            )
            validate_provenance_detail(
                provenance_detail, media, provenance_value,
                f"{destination_manifest_path}.provenanceDetail",
                sound=destination.get('sound'),
            )
        for field in ("sourceImage", "thumbnail"):
            if field in destination:
                asset = referenced_asset(base, destination[field], field)
                dimensions = archive_image_dimensions(
                    archive, infos[asset], asset, allow_exr=False)
                total_pixels = add_pixels(
                    total_pixels, dimensions, asset,
                    maximum_dimension=IMAGE_DIMENSION, maximum_total=TOTAL_IMAGE_PIXELS,
                )
        environment = destination.get("environment")
        if environment is not None:
            require(isinstance(environment, dict), f"{base}.environment must be an object")
            for retired in ("visibleSkyHDR", "hdrManifest"):
                require(
                    retired not in environment,
                    f"unsupported V1 View environment field: {retired}",
                )
            for field in (
                "skyGainEV", "exposureEV", "horizonPitchDegrees"
            ):
                value = environment.get(field)
                require(
                    value is None or is_finite_number(value),
                    f"environment.{field} must be finite",
                )
            if "colorGrade" in environment:
                color_grade = environment["colorGrade"]
                require(
                    isinstance(color_grade, dict),
                    "environment.colorGrade must be an object",
                )
                exact_keys(
                    color_grade,
                    required={"contrast", "saturation"},
                    context="environment.colorGrade",
                )
                for field, lower, upper in (
                    ("contrast", 0.5, 2.0),
                    ("saturation", 0.0, 2.0),
                ):
                    value = color_grade[field]
                    require(
                        is_finite_number(value)
                        and lower <= value <= upper,
                        f"environment.colorGrade.{field} must be between "
                        f"{lower:g} and {upper:g}",
                    )
            if "sunPath" in environment:
                from sun_path_contract import MINIMUM_APP, validate_definition as validate_sun_path
                require(parse_version(manifest["minimumAppVersion"], "minimumAppVersion") >= MINIMUM_APP,
                        "sunPath requires minimumAppVersion >= 1.3.0")
                require("directSun" not in environment, "sunPath cannot coexist with directSun")
                require(destination.get("celestial") is None, "sunPath cannot coexist with celestial")
                detail = destination.get("provenanceDetail") or {}
                require(any(c.get("component") == "sun-free-sky" and isinstance(c.get("notes"), str) and c["notes"].strip()
                            for c in detail.get("components", [])), "sunPath requires a sun-free-sky tool/run attestation")
                midground = destination.get("midground")
                legacy_water = midground.get("water") if isinstance(midground, dict) else None
                shore = legacy_water.get("shore") if isinstance(legacy_water, dict) else None
                require(not (isinstance(shore, dict) and "sunVisibility" in shore),
                        "sunPath cannot coexist with static sunVisibility")
                water = destination.get("water")
                regions = water.get("regions") if isinstance(water, dict) else None
                require(not (isinstance(regions, list) and any(isinstance(r, dict) and isinstance(r.get("bed"), dict) and "sunVisibility" in r["bed"] for r in regions)),
                        "sunPath cannot coexist with static sunVisibility")
                def sun_asset(raw, name, grayscale=False):
                    nonlocal total_pixels
                    path = referenced_asset(base, raw, name)
                    dimensions = archive_image_dimensions(archive, infos[path], path, allow_exr=False)
                    total_pixels = add_pixels(total_pixels, dimensions, path, maximum_dimension=4096, maximum_total=TOTAL_IMAGE_PIXELS)
                    depth, color = light_layer_png_info(archive.read(path), path)[2:]
                    require(dimensions[0] == 2 * dimensions[1] and depth == 8 and color == 0,
                            name + " must be an 8-bit grayscale 2:1 PNG")
                validate_sun_path(environment["sunPath"], require, sun_asset)
                from sun_path_contract import validate_day_night_destination
                validate_day_night_destination(
                    destination, require, parse_version(manifest["minimumAppVersion"], "minimumAppVersion"))
            if "directSun" in environment:
                direct_sun = environment["directSun"]
                require(
                    isinstance(direct_sun, dict),
                    "environment.directSun must be an object",
                )
                exact_keys(
                    direct_sun,
                    required={"enabled", "illuminanceLux"},
                    optional={"azimuthDegrees", "elevationDegrees"},
                    context="environment.directSun",
                )
                require(
                    type(direct_sun["enabled"]) is bool,
                    "environment.directSun.enabled must be a boolean",
                )
                illuminance = direct_sun["illuminanceLux"]
                require(
                    is_finite_number(illuminance) and illuminance >= 0,
                    "environment.directSun.illuminanceLux must be finite and non-negative",
                )
                for field in ("azimuthDegrees", "elevationDegrees"):
                    value = direct_sun.get(field)
                    require(
                        value is None or is_finite_number(value),
                        f"environment.directSun.{field} must be finite",
                    )
                require(
                    not direct_sun["enabled"]
                    or (
                        direct_sun.get("azimuthDegrees") is not None
                        and direct_sun.get("elevationDegrees") is not None
                    ),
                    "environment.directSun requires azimuthDegrees and elevationDegrees when enabled",
                )
            if "imageBasedLight" in environment:
                asset = referenced_asset(
                    base,
                    environment["imageBasedLight"],
                    "environment.imageBasedLight",
                )
                require(
                    asset != panorama_path,
                    "environment.imageBasedLight must not reuse the visible panorama",
                )
                dimensions = archive_image_dimensions(
                    archive, infos[asset], asset, allow_exr=False)
                total_pixels = add_pixels(
                    total_pixels, dimensions, asset,
                    maximum_dimension=IMAGE_DIMENSION,
                    maximum_total=TOTAL_IMAGE_PIXELS,
                )
                require(
                    dimensions[0] == 2 * dimensions[1],
                    f"{asset} dimensions must be positive 2:1",
                )
            if "sunPath" in environment:
                # Tool-side warning only. The publisher turns these findings
                # into a failure unless a reviewed reason is explicitly given.
                from dataclasses import asdict
                from sun_free_sky_check import check as check_sun_free
                import io
                checked = [panorama_path]
                if environment.get("imageBasedLight"):
                    checked.append(referenced_asset(base, environment["imageBasedLight"], "environment.imageBasedLight"))
                for checked_path in checked:
                    hits = check_sun_free(io.BytesIO(archive.read(checked_path)), environment.get("horizonPitchDegrees") or 0)
                    if hits:
                        sun_heuristic_findings.append({"path": checked_path, "findings": [asdict(hit) for hit in hits]})
                        warnings.append(checked_path + ": sun-free sky heuristic found %d likely sun disc(s)" % len(hits))
        for index, depth in enumerate(destination.get("depthLayers") or []):
            require(isinstance(depth, dict), f"{base}.depthLayers[{index}] must be an object")
            referenced_asset(base, depth.get("path"), f"depthLayers[{index}].path")
        midground = destination.get("midground")
        midground_prim_names: set[str] = set()
        if midground is not None:
            require(
                parse_version(manifest["minimumAppVersion"], "minimumAppVersion")
                >= (1, 2, 1),
                "midground requires minimumAppVersion >= 1.2.1",
            )
            require(isinstance(midground, dict), f"{base}.midground must be an object")
            path = midground.get("path")
            water = midground.get("water")
            require(
                path is not None or water is not None,
                f"{base}.midground must declare path or water",
            )
            midground_prim_names: set[str] = set()
            if path is not None:
                midground_asset = referenced_asset(base, path, "midground.path")
                require(
                    midground_asset.lower().endswith(".usdz"),
                    f"{base}.midground.path must be a USDZ",
                )
                validate_usdz(archive, infos[midground_asset], midground_asset,
                              midground_prim_names)
            if "terrainEntities" in midground:
                names = midground["terrainEntities"]
                require(
                    path is not None and isinstance(names, list)
                    and all(isinstance(name, str) and name for name in names)
                    and len(set(names)) == len(names),
                    f"{base}.midground.terrainEntities must be a list of "
                    "unique, non-empty names, and only valid alongside path",
                )
            if "windSway" in midground:
                wind_sway = midground["windSway"]
                require(
                    path is not None and isinstance(wind_sway, dict),
                    f"{base}.midground.windSway is only valid alongside path",
                )
                exact_keys(
                    wind_sway,
                    required={"entities", "amplitudeDegrees", "periodSeconds"},
                    optional={"directionDegrees", "wavelengthMeters"},
                    context=f"{base}.midground.windSway",
                )
                entities = wind_sway["entities"]
                require(
                    isinstance(entities, list) and len(entities) > 0
                    and all(isinstance(name, str) and name for name in entities)
                    and len(set(entities)) == len(entities),
                    f"{base}.midground.windSway.entities must be a list of "
                    "unique, non-empty names, and only valid alongside path",
                )

                def wind_sway_in_range(field: str, value: Any) -> bool:
                    lower, upper = MIDGROUND_WIND_SWAY_RANGES[field]
                    return is_finite_number(value) and lower <= value <= upper

                require(
                    wind_sway_in_range("amplitudeDegrees", wind_sway["amplitudeDegrees"]),
                    f"{base}.midground.windSway.amplitudeDegrees must be finite and within range",
                )
                require(
                    wind_sway_in_range("periodSeconds", wind_sway["periodSeconds"]),
                    f"{base}.midground.windSway.periodSeconds must be finite and within range",
                )
                if "directionDegrees" in wind_sway:
                    require(
                        wind_sway_in_range(
                            "directionDegrees", wind_sway["directionDegrees"]),
                        f"{base}.midground.windSway.directionDegrees must be finite and within range",
                    )
                if "wavelengthMeters" in wind_sway:
                    require(
                        wind_sway_in_range(
                            "wavelengthMeters", wind_sway["wavelengthMeters"]),
                        f"{base}.midground.windSway.wavelengthMeters must be finite and within range",
                    )
                    require(
                        parse_version(manifest["minimumAppVersion"], "minimumAppVersion")
                        >= MIDGROUND_WIND_SWAY_WAVE_MINIMUM_APP,
                        "midground.windSway.wavelengthMeters requires minimumAppVersion >= 1.3.4",
                    )
            if "textureFlow" in midground:
                terrain_names = midground.get("terrainEntities")
                validate_midground_texture_flow(
                    base, midground["textureFlow"],
                    has_path=path is not None,
                    minimum_app=parse_version(
                        manifest["minimumAppVersion"], "minimumAppVersion"),
                    prim_names=midground_prim_names,
                    terrain_names=set(terrain_names) if isinstance(terrain_names, list) else set(),
                )
            if "flowingWater" in midground:
                terrain_names = midground.get("terrainEntities")
                validate_midground_flowing_water(
                    base, midground["flowingWater"],
                    has_path=path is not None,
                    minimum_app=parse_version(
                        manifest["minimumAppVersion"], "minimumAppVersion"),
                    prim_names=midground_prim_names,
                    terrain_names=set(terrain_names) if isinstance(terrain_names, list) else set(),
                    texture_flow=midground.get("textureFlow"),
                )
            if "skyEntities" in midground:
                terrain_names = midground.get("terrainEntities")
                validate_midground_sky_entities(
                    base, midground["skyEntities"],
                    has_path=path is not None,
                    minimum_app=parse_version(
                        manifest["minimumAppVersion"], "minimumAppVersion"),
                    prim_names=midground_prim_names,
                    terrain_names=set(terrain_names) if isinstance(terrain_names, list) else set(),
                )
            if "atmosphericMist" in midground:
                require(
                    parse_version(manifest["minimumAppVersion"], "minimumAppVersion")
                    >= VIEW_MIDGROUND_ATMOSPHERIC_MIST_MINIMUM_APP,
                    "midground.atmosphericMist requires minimumAppVersion >= 1.7.1",
                )
                mist = midground["atmosphericMist"]
                mist_ctx = f"{base}.midground.atmosphericMist"
                require(
                    path is not None and isinstance(mist, dict),
                    f"{mist_ctx} requires midground.path and must be an object",
                )
                sun_path_obj = (destination.get("environment") or {}).get("sunPath")
                has_midground_light = (
                    isinstance(sun_path_obj, dict)
                    and isinstance(sun_path_obj.get("light"), dict)
                    and sun_path_obj["light"].get("midground") is True
                )
                require(
                    has_midground_light,
                    f"{mist_ctx} requires environment.sunPath.light.midground == true",
                )
                exact_keys(
                    mist,
                    required={"startDistanceMeters", "endDistanceMeters"},
                    optional={
                        "maxOpacity",
                        "curveExponent",
                        "horizonHeightMeters",
                        "heightFalloffMeters",
                        "tint",
                        "tintStrength",
                        "sunScattering",
                    },
                    context=mist_ctx,
                )
                start_d = mist["startDistanceMeters"]
                end_d = mist["endDistanceMeters"]
                require(
                    is_finite_number(start_d) and 0.0 <= start_d <= ATMOSPHERIC_MIST_MAX_START_METERS,
                    f"{mist_ctx}.startDistanceMeters must be in [0, {ATMOSPHERIC_MIST_MAX_START_METERS}]",
                )
                require(
                    is_finite_number(end_d) and start_d < end_d <= VIEW_ATMOSPHERIC_MIST_MAX_END_METERS,
                    f"{mist_ctx}.endDistanceMeters must be > startDistanceMeters and <= {VIEW_ATMOSPHERIC_MIST_MAX_END_METERS}",
                )
                if "maxOpacity" in mist:
                    max_op = mist["maxOpacity"]
                    require(
                        is_finite_number(max_op) and 0.0 <= max_op <= 1.0,
                        f"{mist_ctx}.maxOpacity must be in [0, 1]",
                    )
                if "curveExponent" in mist:
                    exp = mist["curveExponent"]
                    lo, hi = ATMOSPHERIC_MIST_CURVE_EXPONENT_RANGE
                    require(
                        is_finite_number(exp) and lo <= exp <= hi,
                        f"{mist_ctx}.curveExponent must be in [{lo}, {hi}]",
                    )
                if "horizonHeightMeters" in mist:
                    hh = mist["horizonHeightMeters"]
                    lo, hi = ATMOSPHERIC_MIST_HORIZON_HEIGHT_RANGE
                    require(
                        is_finite_number(hh) and lo <= hh <= hi,
                        f"{mist_ctx}.horizonHeightMeters must be in [{lo}, {hi}]",
                    )
                if "heightFalloffMeters" in mist:
                    hf = mist["heightFalloffMeters"]
                    require(
                        is_finite_number(hf) and 0.0 < hf <= VIEW_ATMOSPHERIC_MIST_MAX_HEIGHT_FALLOFF_METERS,
                        f"{mist_ctx}.heightFalloffMeters must be in (0, {VIEW_ATMOSPHERIC_MIST_MAX_HEIGHT_FALLOFF_METERS}]",
                    )
                if "tint" in mist:
                    tint = mist["tint"]
                    require_number_list(tint, 3, f"{mist_ctx}.tint")
                    lo, hi = ATMOSPHERIC_MIST_TINT_RANGE
                    require(
                        all(lo <= v <= hi for v in tint),
                        f"{mist_ctx}.tint components must be in [{lo}, {hi}]",
                    )
                    if "tintStrength" in mist:
                        ts = mist["tintStrength"]
                        require(
                            is_finite_number(ts) and 0.0 <= ts <= 1.0,
                            f"{mist_ctx}.tintStrength must be in [0, 1]",
                        )
                else:
                    require(
                        "tintStrength" not in mist,
                        f"{mist_ctx}.tintStrength requires tint",
                    )
                if "sunScattering" in mist:
                    ss = mist["sunScattering"]
                    require(
                        is_finite_number(ss) and 0.0 <= ss <= 1.0,
                        f"{mist_ctx}.sunScattering must be in [0, 1]",
                    )
            if "sunShadowMap" in midground:
                require(
                    parse_version(manifest["minimumAppVersion"], "minimumAppVersion")
                    >= VIEW_MIDGROUND_SUN_SHADOW_MAP_MINIMUM_APP,
                    "midground.sunShadowMap requires minimumAppVersion >= 1.7.1",
                )
                smap = midground["sunShadowMap"]
                smap_ctx = f"{base}.midground.sunShadowMap"
                require(
                    path is not None and isinstance(smap, dict),
                    f"{smap_ctx} requires midground.path and must be an object",
                )
                sun_path_obj = (destination.get("environment") or {}).get("sunPath")
                has_midground_light = (
                    isinstance(sun_path_obj, dict)
                    and isinstance(sun_path_obj.get("light"), dict)
                    and sun_path_obj["light"].get("midground") is True
                )
                require(
                    has_midground_light,
                    f"{smap_ctx} requires environment.sunPath.light.midground == true",
                )
                exact_keys(
                    smap,
                    required={"path", "spanMeters", "maxHeightMeters"},
                    optional={"baseHeightMeters", "strength", "softnessMeters", "projectCasters"},
                    context=smap_ctx,
                )
                project = smap.get("projectCasters", False)
                require(isinstance(project, bool), f"{smap_ctx}.projectCasters must be boolean")
                if project:
                    require(bool(midground.get("shadowCasterEntities")),
                            f"{smap_ctx}.projectCasters requires shadowCasterEntities")
                    require(parse_version(manifest["minimumAppVersion"], "minimumAppVersion") >= (2, 0, 2),
                            f"{smap_ctx}.projectCasters requires minimumAppVersion >= 2.0.2")
                smap_rel = smap["path"]
                require(
                    isinstance(smap_rel, str) and bool(smap_rel.strip())
                    and smap_rel.lower().endswith(".png"),
                    f"{smap_ctx}.path must be a relative .png path",
                )
                smap_asset = referenced_asset(base, smap_rel, "midground.sunShadowMap.path")
                smap_dims = archive_image_dimensions(
                    archive, infos[smap_asset], smap_asset, allow_exr=False)
                total_pixels = add_pixels(
                    total_pixels, smap_dims, smap_asset,
                    maximum_dimension=IMAGE_DIMENSION, maximum_total=TOTAL_IMAGE_PIXELS,
                )
                _, _, _, smap_color = png_ihdr(archive, infos[smap_asset], smap_asset)
                require(
                    smap_color in (0, 2, 6),
                    f"{smap_asset} must be a grayscale, RGB, or RGBA PNG",
                )
                span_m = smap["spanMeters"]
                require(
                    is_finite_number(span_m) and 0.0 < span_m <= VIEW_SUN_SHADOW_MAP_MAX_SPAN_METERS,
                    f"{smap_ctx}.spanMeters must be in (0, {VIEW_SUN_SHADOW_MAP_MAX_SPAN_METERS}]",
                )
                max_h = smap["maxHeightMeters"]
                require(
                    is_finite_number(max_h) and 0.0 < max_h <= VIEW_SUN_SHADOW_MAP_MAX_HEIGHT_METERS,
                    f"{smap_ctx}.maxHeightMeters must be in (0, {VIEW_SUN_SHADOW_MAP_MAX_HEIGHT_METERS}]",
                )
                if "baseHeightMeters" in smap:
                    bh = smap["baseHeightMeters"]
                    lo, hi = VIEW_SUN_SHADOW_MAP_BASE_HEIGHT_RANGE
                    require(
                        is_finite_number(bh) and lo <= bh <= hi,
                        f"{smap_ctx}.baseHeightMeters must be in [{lo}, {hi}]",
                    )
                if "strength" in smap:
                    st = smap["strength"]
                    require(
                        is_finite_number(st) and 0.0 <= st <= 1.0,
                        f"{smap_ctx}.strength must be in [0, 1]",
                    )
                if "softnessMeters" in smap:
                    sf = smap["softnessMeters"]
                    lo, hi = VIEW_SUN_SHADOW_MAP_SOFTNESS_RANGE
                    require(
                        is_finite_number(sf) and lo <= sf <= hi,
                        f"{smap_ctx}.softnessMeters must be in [{lo}, {hi}]",
                    )
            if "shadowCasterEntities" in midground:
                terrain_names = midground.get("terrainEntities")
                validate_midground_shadow_caster_entities(
                    base, midground["shadowCasterEntities"],
                    has_path=path is not None,
                    minimum_app=parse_version(
                        manifest["minimumAppVersion"], "minimumAppVersion"),
                    prim_names=midground_prim_names,
                    terrain_names=set(terrain_names) if isinstance(terrain_names, list) else set(),
                )
            if water is not None:
                def account_midground_image(path: str, dimensions: tuple[int, int]) -> None:
                    nonlocal total_pixels
                    total_pixels = add_pixels(
                        total_pixels, dimensions, path,
                        maximum_dimension=IMAGE_DIMENSION,
                        maximum_total=TOTAL_IMAGE_PIXELS,
                    )
                validate_midground_water(
                    base, water, archive, infos, referenced_asset,
                    account_midground_image)
        if "ambientAnimations" in destination:
            terrain_names = (
                midground.get("terrainEntities")
                if isinstance(midground, dict) else None
            )
            validate_destination_ambient_animations(
                base,
                destination["ambientAnimations"],
                has_path=isinstance(midground, dict) and midground.get("path") is not None,
                minimum_app=parse_version(
                    manifest["minimumAppVersion"], "minimumAppVersion"),
                prim_names=midground_prim_names,
                terrain_names=set(terrain_names) if isinstance(terrain_names, list) else set(),
            )
        if "interactiveStates" in destination:
            terrain_names = (
                midground.get("terrainEntities")
                if isinstance(midground, dict) else None
            )
            ambient_entities = {
                item.get("entityName")
                for item in (destination.get("ambientAnimations") or [])
                if isinstance(item, dict) and isinstance(item.get("entityName"), str)
            }
            validate_destination_interactive_states(
                base,
                destination["interactiveStates"],
                has_path=isinstance(midground, dict) and midground.get("path") is not None,
                minimum_app=parse_version(
                    manifest["minimumAppVersion"], "minimumAppVersion"),
                prim_names=midground_prim_names,
                terrain_names=set(terrain_names) if isinstance(terrain_names, list) else set(),
                ambient_animation_entities=ambient_entities,
            )
        if "water" in destination:
            from water_contract import minimum_app, validate_definition
            require(not (destination.get('midground') or {}).get('water'),
                    'water cannot coexist with midground.water')
            require(destination.get('celestial') is None, 'water cannot coexist with celestial')
            def water_asset(raw, name, png=False, panorama=False, grayscale=False, rgba=False, reflection_registration=False, raw_gray=False, source_only=False, tile=False):
                nonlocal total_water_bytes
                asset = referenced_asset(base, raw, name)
                if png:
                    require(asset.lower().endswith('.png'), name + ' must be a PNG')
                    dimensions = archive_image_dimensions(archive, infos[asset], asset, allow_exr=False)
                    nonlocal total_pixels
                    total_pixels = add_pixels(total_pixels, dimensions, asset, maximum_dimension=4096, maximum_total=TOTAL_IMAGE_PIXELS)
                    if panorama: require(dimensions[0] == 2 * dimensions[1], name + ' must be 2:1')
                    if tile: require(dimensions[0] == dimensions[1] and dimensions[0] <= 2048, name + ' must be square and at most 2048 px')
                    with archive.open(asset) as source:
                        data = source.read()
                    _, _, bit_depth, color_type = light_layer_png_info(data, asset)
                    require(bit_depth == 8 and color_type in (0, 2, 4, 6), name + ' must be an 8-bit non-palette PNG')
                    total_water_bytes += (0 if source_only else dimensions[0] * dimensions[1] if raw_gray or reflection_registration == "mask-layered-v1"
                                          else texture_bytes(*dimensions, mipmaps=tile or name.endswith(('.normalMap', '.albedo', '.landTexture', '.reflectionPanorama'))))
                    require(total_water_bytes <= MAXIMUM_TEXTURE_BYTES, 'water textures exceed the 64 MiB resident budget')
                    if grayscale:
                        require(color_type == 0, name + ' must be a grayscale PNG')
                    if reflection_registration:
                        try:
                            if reflection_registration == "mask-layered-v1":
                                from water_layered_reflection_mask import validate_mask_bytes
                                total_water_bytes += validate_mask_bytes(data, name)["textureBytes"]
                                require(total_water_bytes <= MAXIMUM_TEXTURE_BYTES, "water textures exceed the 64 MiB resident budget")
                            else:
                                from water_reflection_mask import validate_mask_bytes
                                validate_mask_bytes(data, name)
                        except ValueError as error:
                            require(False, str(error))
                    if rgba:
                        require(color_type == 6 and data[26:29] == bytes(3), name + ' must be an 8-bit non-interlaced RGBA PNG')
            validate_definition(destination['water'], owner='view', require=require, asset=water_asset, field=base+'.water')
            required_water_minimum = minimum_app(destination['water'])
            for region in destination['water']['regions']:
                if 'geometryRadiusMeters' in (region.get('bed') or {}).get('deepening', {}):
                    require((destination.get('midground') or {}).get('path'),
                            'water geometryRadiusMeters requires midground.path')
                calibration = region.get('contactCalibration')
                if calibration is not None:
                    from sun_path_contract import uses_day_night
                    sun_path = (destination.get('environment') or {}).get('sunPath')
                    sky_allowed = (
                        destination.get('sky') is not None
                        and uses_day_night(sun_path)
                        and (destination.get('sky') or {}).get('aurora') is None
                        and parse_version(manifest['minimumAppVersion'], 'minimumAppVersion') >= (1, 5, 1)
                    )
                    forbidden = ('media', 'clouds', 'midground', 'celestial', 'nearOrbit') + (() if sky_allowed else ('sky',))
                    require(not any(destination.get(key) is not None for key in forbidden),
                            'water.contactCalibration requires a photographic View without other geometry layers')
                    mask_path = referenced_asset(base, region['blend']['panoramaMask'], 'contactCalibration.sourceMask')
                    source_path=referenced_asset(base,calibration['sourcePanorama'],'contactCalibration.sourcePanorama')
                    require(hashlib.sha256(archive.read(source_path)).hexdigest()==calibration['sourcePanoramaSHA256'],'contact source panorama hash mismatch')
                    require(hashlib.sha256(archive.read(mask_path)).hexdigest()==calibration['sourceMaskSHA256'],'contact source mask hash mismatch')
                    require((destination.get('environment') or {}).get('horizonPitchDegrees',0)==0,'contact proxy requires rectified zero-pitch source')
                    from water_contact_proxy import validate_assets
                    def contact_bytes(key):return archive.read(referenced_asset(base,calibration[key],'contactCalibration.'+key))
                    try:
                        validate_assets(archive.read(source_path),archive.read(panorama_path),archive.read(mask_path),
                            contact_bytes('removalMask'),contact_bytes('waterCoverage'),json.loads(contact_bytes('landMesh')),
                            region['sizeMeters'][0]/2-region.get('surface',{}).get('waveHeightMeters',.08),calibration['referenceEyeHeightMeters'],
                            calibration.get('sourceProjection'),calibration['referenceSkyCenterMeters'])
                    except ValueError as error:require(False,str(error))
            require(parse_version(manifest["minimumAppVersion"], "minimumAppVersion") >= required_water_minimum,
                    "water requires minimumAppVersion >= " + ".".join(map(str, required_water_minimum)))
            total_water_bytes += REFLECTION_REGISTRATION_TEXTURE_BYTES * sum(
                region.get('contactCalibration') is None and (region.get('reflectionRegistration') or {}).get('model') == 'mask-image-v1'
                for region in destination['water']['regions'])
            if not glow_texture_reserved and any('glow' in r for r in destination['water']['regions']):
                total_water_bytes += GLOW_TEXTURE_BYTES
                glow_texture_reserved = True
            total_oceans += sum(region.get('surface', {}).get('motion', 'ocean') != 'still'
                                for region in destination['water']['regions'])
            require(total_oceans <= 1, 'water package has more than one ocean')
            total_water_bytes += OCEAN_TEXTURE_BYTES * sum(region.get('surface', {}).get('motion', 'ocean') != 'still'
                                                        for region in destination['water']['regions'])
            require(total_water_bytes <= MAXIMUM_TEXTURE_BYTES, 'water textures exceed the 64 MiB resident budget')
        if "clouds" in destination:
            from clouds_contract import MINIMUM_APP, validate_definition as validate_clouds
            require(parse_version(manifest["minimumAppVersion"], "minimumAppVersion") >= MINIMUM_APP,
                    "clouds requires minimumAppVersion >= 1.3.0")
            require(destination.get("media") is None, "clouds cannot coexist with media in v1")
            require(destination.get("celestial") is None, "clouds cannot coexist with celestial")
            def cloud_asset(raw, name, grayscale=False):
                nonlocal total_pixels
                path = referenced_asset(base, raw, name)
                dimensions = archive_image_dimensions(archive, infos[path], path, allow_exr=False)
                total_pixels = add_pixels(total_pixels, dimensions, path, maximum_dimension=4096, maximum_total=TOTAL_IMAGE_PIXELS)
                require(dimensions[0] == dimensions[1] * 2, name + " must be 2:1")
                depth, color_type = light_layer_png_info(archive.read(path), path)[2:]
                require(depth == 8 and color_type == (0 if grayscale else 2),
                        name + (" must be an 8-bit grayscale PNG" if grayscale else " must be an 8-bit RGB PNG"))
                return dimensions
            validate_clouds(destination["clouds"], require, cloud_asset, field=base + ".clouds")
            horizon = destination["clouds"].get("horizonDegrees", (destination.get("environment") or {}).get("horizonPitchDegrees", 0))
            require(is_finite_number(horizon) and -10 <= horizon <= 10, "clouds.horizonDegrees must be within -10...10")
        sky = destination.get("sky")
        if sky is not None:
            # docs/package-spec-v2.md "`sky`". Shape and ranges live in
            # procedural_sky.py (mirroring the viewer's
            # `PackageV2Store.validate(_ sky:)`); the mask is checked here
            # against the open archive like `midground.water.mask`.
            from procedural_sky import MINIMUM_APP as SKY_MINIMUM_APP
            from procedural_sky import validate_definition as validate_sky
            require(
                parse_version(manifest["minimumAppVersion"], "minimumAppVersion")
                >= SKY_MINIMUM_APP,
                "sky requires minimumAppVersion >= 1.2.4",
            )
            sky_mask_relative = validate_sky(sky, require)
            sky_mask_path = referenced_asset(base, sky_mask_relative, "sky.mask")
            sky_mask_dimensions = archive_image_dimensions(
                archive, infos[sky_mask_path], sky_mask_path, allow_exr=False)
            total_pixels = add_pixels(
                total_pixels, sky_mask_dimensions, sky_mask_path,
                maximum_dimension=IMAGE_DIMENSION, maximum_total=TOTAL_IMAGE_PIXELS,
            )
            require(
                sky_mask_dimensions[0] == 2 * sky_mask_dimensions[1],
                f"{sky_mask_path} must be a positive 2:1 equirectangular mask",
            )
            _, _, _, sky_mask_color_type = png_ihdr(
                archive, infos[sky_mask_path], sky_mask_path)
            require(sky_mask_color_type == 0, f"{sky_mask_path} must be a grayscale PNG")
            from procedural_sky import milky_way_map_path, MILKY_WAY_MAP_MINIMUM_APP
            galaxy_relative = milky_way_map_path(sky)
            if galaxy_relative is not None:
                require(parse_version(manifest["minimumAppVersion"], "minimumAppVersion") >= MILKY_WAY_MAP_MINIMUM_APP,
                        "milkyWay.diffuseMap requires minimumAppVersion >= 1.3.0")
                galaxy_path = referenced_asset(base, galaxy_relative, "sky.stars.milkyWay.diffuseMap")
                dimensions = archive_image_dimensions(archive, infos[galaxy_path], galaxy_path, allow_exr=False)
                require(64 <= dimensions[0] <= 8192 and dimensions[0] == 2 * dimensions[1],
                        "milkyWay.diffuseMap must be a 2:1 PNG, width 64...8192")
                total_pixels = add_pixels(total_pixels, dimensions, galaxy_path,
                    maximum_dimension=IMAGE_DIMENSION, maximum_total=TOTAL_IMAGE_PIXELS)
                _, _, depth, color = png_ihdr(archive, infos[galaxy_path], galaxy_path)
                require(depth == 8 and color in (2, 6), "milkyWay.diffuseMap must be an 8-bit RGB/RGBA sRGB PNG")
            # `sky.stars.catalog`: a star catalog file in the same package
            # (docs/package-spec-v2.md "Star catalog file"), validated as the
            # viewer's `ProceduralSkyStarCatalogFile` does. Every `.json`
            # member was already parsed into `json_cache` (duplicate keys and
            # NaN refused, 1 MB budget); a catalog under another suffix is
            # read here under the same 1 MB cap.
            from procedural_sky import parse_star_catalog, real_sky_declared, star_catalog_path
            from procedural_sky import validate_star_catalog
            sky_catalog_relative = star_catalog_path(sky)
            if sky_catalog_relative is not None:
                sky_catalog_path = referenced_asset(base, sky_catalog_relative, "sky.stars.catalog")
                sky_catalog = json_cache.get(sky_catalog_path)
                if sky_catalog is None:
                    sky_catalog_info = infos[sky_catalog_path]
                    require(sky_catalog_info.file_size <= STAR_CATALOG_BYTES,
                            f"{sky_catalog_path} exceeds the star catalog byte budget")
                    sky_catalog = parse_star_catalog(archive.read(sky_catalog_path), require)
                validate_star_catalog(sky_catalog, require, real_sky_declared(sky))
        if destination.get("clouds") is not None and sky is not None:
            from clouds_contract import mask_overlap_fraction
            mask_path = referenced_asset(base, destination["clouds"]["mask"], "clouds.mask")
            fraction = mask_overlap_fraction(archive.read(mask_path), archive.read(sky_mask_path))
            if fraction > 0.01:
                warnings.append(base + ": clouds/sky mask overlap %.2f%%; procedural sky covers those clouds" % (fraction * 100))
        splat = destination.get("splat")
        if splat is not None:
            require(isinstance(splat, dict), f"{base}.splat must be an object")
            if "ply" in splat:
                referenced_asset(base, splat["ply"], "splat.ply")
            variants = splat.get("variants") or {}
            require(isinstance(variants, dict), f"{base}.splat.variants must be an object")
            for tier, raw_path in variants.items():
                referenced_asset(base, raw_path, f"splat.variants.{tier}")
        audio = destination.get("audio")
        if audio is not None:
            require(isinstance(audio, dict), f"{base}.audio must be an object")
            referenced_asset(base, audio.get("path"), "audio.path")

    for space_id, space in packages["spaces"].items():
        base = f"catalog/spaces/{space_id}"
        openings = space.get("destinationOpenings", [])
        require(isinstance(openings, list), f"{base}.destinationOpenings must be an array")
        opening_ids: set[str] = set()
        for index, opening in enumerate(openings):
            require(isinstance(opening, dict)
                    and valid_identifier(opening.get("id"))
                    and opening["id"] not in opening_ids,
                    f"{base}.destinationOpenings[{index}].id is invalid or duplicated")
            opening_ids.add(opening["id"])
        motion_field(base, space, True)
        require("fireflies" not in space, "fireflies belongs to a View")
        require("clouds" not in space, "clouds belongs to a View")
        require("nearOrbit" not in space, "nearOrbit belongs to a View")
        require("sunPath" not in space and not (isinstance(space.get("environment"), dict) and "sunPath" in space["environment"]), "sunPath belongs to a View")
        if "water" in space:
            from water_contract import MINIMUM_APP, validate_definition
            require(parse_version(manifest["minimumAppVersion"], "minimumAppVersion") >= MINIMUM_APP,
                    "water requires minimumAppVersion >= 1.3.0")
            def room_water_asset(raw, name, png=False, panorama=False, grayscale=False, rgba=False):
                nonlocal total_water_bytes
                asset = referenced_asset(base, raw, name)
                if png:
                    require(asset.lower().endswith('.png'), name + ' must be a PNG')
                    dimensions = archive_image_dimensions(archive, infos[asset], asset, allow_exr=False)
                    nonlocal total_pixels
                    total_pixels = add_pixels(total_pixels, dimensions, asset, maximum_dimension=4096, maximum_total=TOTAL_IMAGE_PIXELS)
                    if panorama: require(dimensions[0] == 2 * dimensions[1], name + ' must be 2:1')
                    with archive.open(asset) as source:
                        data = source.read()
                    _, _, bit_depth, color_type = light_layer_png_info(data, asset)
                    require(bit_depth == 8 and color_type in (0, 2, 4, 6), name + ' must be an 8-bit non-palette PNG')
                    total_water_bytes += texture_bytes(*dimensions, mipmaps=name.endswith(('.normalMap', '.albedo', '.landTexture', '.reflectionPanorama')))
                    require(total_water_bytes <= MAXIMUM_TEXTURE_BYTES, 'water textures exceed the 64 MiB resident budget')
                    if grayscale:
                        require(color_type == 0, name + ' must be a grayscale PNG')
                    if rgba:
                        require(color_type == 6 and data[26:29] == bytes(3), name + ' must be an 8-bit non-interlaced RGBA PNG')
            validate_definition(space['water'], owner='room', require=require, asset=room_water_asset, field=base+'.water')
            if not glow_texture_reserved and any('glow' in r for r in space['water']['regions']):
                total_water_bytes += GLOW_TEXTURE_BYTES
                glow_texture_reserved = True
            total_oceans += sum(region.get('surface', {}).get('motion', 'ocean') != 'still'
                                for region in space['water']['regions'])
            require(total_oceans <= 1, 'water package has more than one ocean')
            total_water_bytes += OCEAN_TEXTURE_BYTES * sum(region.get('surface', {}).get('motion', 'ocean') != 'still'
                                                        for region in space['water']['regions'])
            require(total_water_bytes <= MAXIMUM_TEXTURE_BYTES, 'water textures exceed the 64 MiB resident budget')
        if "rendering" in space:
            rendering = space["rendering"]
            require(isinstance(rendering, dict), "rendering must be an object")
            exact_keys(rendering, required={"softenedReflectionEntities", "uiFadeEntities"}, context="rendering")
            for field, names in rendering.items():
                require(isinstance(names, list), f"rendering.{field} must be an array")
                for name in names:
                    require_text(name, f"rendering.{field}", 200)
                require(len(names) == len(set(names)), f"rendering.{field} contains duplicates")
        for group in (space.get("lighting") or {}).get("luminaireGroups", []):
            if "showsHoverHighlight" in group:
                require(type(group["showsHoverHighlight"]) is bool,
                        "lighting.luminaireGroups.showsHoverHighlight must be boolean")
            for proxy in group.get("proxies", [group["proxy"]] if "proxy" in group else []):
                if "direction" not in proxy:
                    continue
                direction = proxy["direction"]
                require_number_list(direction, 3, "proxy.direction")
                require(proxy.get("type") == "spot" and abs(sum(v * v for v in direction) - 1) < 0.001,
                        "proxy.direction must be a unit vector for a spot light")
        scene = referenced_asset(base, space.get("scene"), "scene")
        provenance = referenced_asset(base, space.get("provenance"), "provenance")
        require(infos[provenance].file_size <= PROVENANCE_BYTES,
                f"provenance budget exceeded: {provenance}")
        validate_provenance(
            decoded_member(archive, infos[provenance], provenance),
            provenance,
        )
        # A Space carries a picture too since #180, and the shipping importer
        # charges it to the same pixel budget the Destination's images pay.
        # This loop inspects no other image, so the omission is easy to make
        # and it would leave this tool passing an archive the app rejects.
        if "thumbnail" in space:
            asset = referenced_asset(
                base, space["thumbnail"], "thumbnail")
            dimensions = archive_image_dimensions(
                archive, infos[asset], asset, allow_exr=False)
            total_pixels = add_pixels(
                total_pixels, dimensions, asset,
                maximum_dimension=IMAGE_DIMENSION, maximum_total=TOTAL_IMAGE_PIXELS,
            )
        if "caption" in space:
            require_text(space["caption"], f"{base}.caption", 2_000)
        if "previewCamera" in space:
            camera = space["previewCamera"]
            require(
                isinstance(camera, dict),
                f"{base}.previewCamera must be an object",
            )
            for field in ("yawDegrees", "pitchDegrees", "zoom"):
                value = camera.get(field)
                require(
                    type(value) in {int, float}
                    and math.isfinite(value)
                    and (field != "zoom" or value > 0),
                    f"{base}.previewCamera.{field} is invalid",
                )
        require_number_list(space.get("seatedOrigin", {}).get("translationMeters"), 3,
                            f"{base}.seatedOrigin.translationMeters")
        require_number_list(space.get("seatedOrigin", {}).get("orientationXYZW"), 4,
                            f"{base}.seatedOrigin.orientationXYZW")
        length_squared = sum(component * component for component in space["seatedOrigin"]["orientationXYZW"])
        require(math.isfinite(length_squared) and length_squared > 1e-12,
                f"{base}.seatedOrigin.orientationXYZW must be nonzero with finite squared length")
        safe_head = space.get("safeHeadVolume", {})
        require_number_list(safe_head.get("centerMeters"), 3,
                            f"{base}.safeHeadVolume.centerMeters")
        require_number_list(safe_head.get("sizeMeters"), 3,
                            f"{base}.safeHeadVolume.sizeMeters", positive=True)
        quality = space.get("quality")
        require(isinstance(quality, dict), f"{base}.quality is required")
        require(quality.get("status") in {"unverified", "verified"}, f"{base}.quality.status")
        for field, maximum in (
            ("triangleCount", TRIANGLES), ("materialCount", MATERIALS),
            ("entityCount", ENTITIES), ("maxTextureDimension", MODEL_TEXTURE_DIMENSION),
        ):
            value = quality.get(field)
            require(type(value) is int and 0 <= value <= maximum,
                    f"{base}.quality.{field} exceeds its budget")
        collision = space.get("collision") or {}
        require(isinstance(collision, dict), f"{base}.collision must be an object")
        collision_mode = collision.get("mode")
        require(collision_mode in {"embedded", "separate"},
                f"{base}.collision.mode is invalid")
        if collision_mode == "embedded":
            require("path" not in collision, f"{base}.collision.path requires separate mode")
            collision_asset = None
        else:
            collision_asset = referenced_asset(
                base, collision.get("path"), "collision.path")
            require(collision_asset.lower().endswith(".usdz"),
                    f"{base}.collision.path must be a USDZ")
        teleport_catalog = space.get("teleportCatalog")
        teleport_ids: set[str] = set()
        require(
            isinstance(teleport_catalog, dict),
            f"{base}.teleportCatalog is required for an enterable Room",
        )
        catalog_asset = referenced_asset(
            base, teleport_catalog.get("path"), "teleportCatalog.path")
        teleport_ids = validate_teleport_catalog(
            decoded_member(archive, infos[catalog_asset], catalog_asset),
            teleport_catalog.get("houseID"),
            f"{base}.teleportCatalog",
        )
        if "seatGroups" in space:
            require(
                parse_version(manifest["minimumAppVersion"], "minimumAppVersion")
                >= (1, 2, 0),
                "seatGroups requires minimumAppVersion >= 1.2.0",
            )
            validate_seat_groups(
                space["seatGroups"], teleport_ids, f"{base}.seatGroups")
        if "videoSurfaces" in space:
            require(
                parse_version(manifest["minimumAppVersion"], "minimumAppVersion")
                >= (1, 2, 1),
                "videoSurfaces requires minimumAppVersion >= 1.2.1",
            )
            luminaire_group_ids = {
                group.get("id")
                for group in (space.get("lighting") or {}).get("luminaireGroups", [])
                if isinstance(group, dict)
            }
            video_paths = validate_video_surfaces(
                space["videoSurfaces"], luminaire_group_ids, f"{base}.videoSurfaces")
            for raw in video_paths:
                asset = referenced_asset(base, raw, "videoSurfaces.video")
                require(0 < infos[asset].file_size <= 64 * 1024 * 1024,
                        f"{asset} exceeds the video surface byte limit")
                with archive.open(asset) as source:
                    signature = source.read(12)
                require(len(signature) == 12 and signature[4:8] == b"ftyp",
                        f"{asset} must start with an MP4 ftyp box")
        if any(
            isinstance(group, dict) and group.get("illuminatedEntities")
            for group in (space.get("lighting") or {}).get("luminaireGroups", [])
        ):
            require(
                parse_version(manifest["minimumAppVersion"], "minimumAppVersion")
                >= (1, 2, 1),
                "lighting.luminaireGroups.illuminatedEntities requires minimumAppVersion >= 1.2.1",
            )
        baked_indirect = (space.get("lighting") or {}).get("bakedIndirect")
        if isinstance(baked_indirect, dict):
            allowed_baked_keys = {"entities", "layers", "mode", "irradianceScale", "image"}
            unknown_baked = set(baked_indirect) - allowed_baked_keys
            require(
                not unknown_baked,
                f"{base}.lighting.bakedIndirect contains unknown field(s): "
                + ", ".join(sorted(unknown_baked)),
            )
            baked_mode = baked_indirect.get("mode", "radiance")
            require(
                isinstance(baked_mode, str) and baked_mode in {"radiance", "irradiance"},
                f"{base}.lighting.bakedIndirect.mode must be radiance or irradiance",
            )
            require_16bit_png = False
            if baked_mode == "irradiance":
                require(
                    parse_version(manifest["minimumAppVersion"], "minimumAppVersion")
                    >= (1, 5, 2),
                    "lighting.bakedIndirect.mode=irradiance requires minimumAppVersion >= 1.5.2",
                )
                if "irradianceScale" in baked_indirect:
                    irr_scale = baked_indirect["irradianceScale"]
                    require(
                        type(irr_scale) in {int, float}
                        and math.isfinite(irr_scale)
                        and 0 < irr_scale <= 64,
                        f"{base}.lighting.bakedIndirect.irradianceScale must be in (0, 64]",
                    )
                    require_16bit_png = float(irr_scale) > 1.0
                has_single_image = "image" in baked_indirect
                has_layers = "layers" in baked_indirect
                require(
                    has_single_image != has_layers,
                    f"{base}.lighting.bakedIndirect with mode=irradiance requires either image or layers, not both",
                )
                if has_single_image:
                    single_img = baked_indirect["image"]
                    require(
                        isinstance(single_img, str)
                        and single_img.strip() == single_img
                        and "/" not in single_img and "\\" not in single_img
                        and single_img not in {".", ".."}
                        and single_img.lower().endswith(".png"),
                        f"{base}.lighting.bakedIndirect.image must be a bare root .png filename",
                    )
                    asset = referenced_asset(
                        base, single_img, "lighting.bakedIndirect.image")
                    require(0 < infos[asset].file_size <= 64 * 1024 * 1024,
                            f"{asset} exceeds the light layer image byte limit")
                    with archive.open(asset) as source:
                        data = source.read()
                    width, height, bit_depth, color_type = light_layer_png_info(
                        data, asset)
                    allowed_depths = (16,) if require_16bit_png else (8, 16)
                    require(
                        color_type in (2, 6) and bit_depth in allowed_depths,
                        f"{asset} must be a 16-bit RGB or RGBA PNG when irradianceScale > 1"
                        if require_16bit_png
                        else f"{asset} must be an 8- or 16-bit RGB or RGBA PNG",
                    )
                    require(width <= 4096 and height <= 4096,
                            f"{asset} exceeds the 4096x4096 light layer dimension limit")
            else:
                require(
                    "irradianceScale" not in baked_indirect and "image" not in baked_indirect,
                    f"{base}.lighting.bakedIndirect.irradianceScale and image require mode=irradiance",
                )
        if isinstance(baked_indirect, dict) and baked_indirect.get("layers"):
            require(
                parse_version(manifest["minimumAppVersion"], "minimumAppVersion")
                >= (1, 2, 1),
                "lighting.bakedIndirect.layers requires minimumAppVersion >= 1.2.1",
            )
            luminaire_group_ids = {
                group.get("id")
                for group in (space.get("lighting") or {}).get("luminaireGroups", [])
                if isinstance(group, dict)
            }
            layer_images = validate_baked_light_layers(
                baked_indirect["layers"], luminaire_group_ids,
                f"{base}.lighting.bakedIndirect.layers")
            require_16bit_layers = (
                baked_indirect.get("mode") == "irradiance"
                and float(baked_indirect.get("irradianceScale", 1.0)) > 1.0
            )
            allowed_layer_depths = (16,) if require_16bit_layers else (8, 16)
            layer_dimensions = None
            for image in layer_images:
                asset = referenced_asset(
                    base, image, "lighting.bakedIndirect.layers.image")
                require(0 < infos[asset].file_size <= 64 * 1024 * 1024,
                        f"{asset} exceeds the light layer image byte limit")
                with archive.open(asset) as source:
                    data = source.read()
                width, height, bit_depth, color_type = light_layer_png_info(
                    data, asset)
                require(
                    color_type in (2, 6) and bit_depth in allowed_layer_depths,
                    f"{asset} must be a 16-bit RGB or RGBA PNG when irradianceScale > 1"
                    if require_16bit_layers
                    else f"{asset} must be an 8- or 16-bit RGB or RGBA PNG",
                )
                require(width <= 4096 and height <= 4096,
                        f"{asset} exceeds the 4096x4096 light layer dimension limit")
                if layer_dimensions is None:
                    layer_dimensions = (width, height)
                else:
                    require(
                        layer_dimensions == (width, height),
                        "lighting.bakedIndirect.layers images must share identical pixel dimensions",
                    )
        if "viewForwardYawRadians" in space:
            require(
                parse_version(manifest["minimumAppVersion"], "minimumAppVersion")
                >= (1, 2, 1),
                "viewForwardYawRadians requires minimumAppVersion >= 1.2.1",
            )
            yaw = space["viewForwardYawRadians"]
            require(
                type(yaw) in {int, float} and math.isfinite(yaw)
                and -math.pi <= yaw <= math.pi,
                f"{base}.viewForwardYawRadians is invalid",
            )
        if "viewGroundFloorOffsetMeters" in space:
            # docs/package-spec-v2.md "Room View ground
            # (`locus.room.view-ground.v1`)": metres above the Room model's
            # visual-bounds minimum Y, the teleport `sourceFloorOffset` frame.
            require(
                parse_version(manifest["minimumAppVersion"], "minimumAppVersion")
                >= VIEW_GROUND_MINIMUM_APP,
                "viewGroundFloorOffsetMeters requires minimumAppVersion >= 1.4.4",
            )
            ground = space["viewGroundFloorOffsetMeters"]
            require(
                type(ground) in {int, float} and math.isfinite(ground)
                and 0 <= ground <= VIEW_GROUND_MAXIMUM_FLOOR_OFFSET_METERS,
                f"{base}.viewGroundFloorOffsetMeters must be a finite number in [0, 100]",
            )
        if "underwaterInterior" in space:
            require(parse_version(manifest["minimumAppVersion"], "minimumAppVersion") >= (2, 0, 2),
                    "underwaterInterior requires minimumAppVersion >= 2.0.2")
            validate_underwater_interior(space["underwaterInterior"], f"{base}.underwaterInterior")
        if "viewGroundKeepOut" in space:
            require(
                parse_version(manifest["minimumAppVersion"], "minimumAppVersion")
                >= VIEW_GROUND_MINIMUM_APP,
                "viewGroundKeepOut requires minimumAppVersion >= 1.4.4",
            )
            require(
                type(space["viewGroundKeepOut"]) is bool,
                f"{base}.viewGroundKeepOut must be a boolean",
            )
        if "viewGroundFootprint" in space:
            require(
                parse_version(manifest["minimumAppVersion"], "minimumAppVersion")
                >= VIEW_GROUND_FOOTPRINT_MINIMUM_APP,
                "viewGroundFootprint requires minimumAppVersion >= 1.4.5",
            )
            from view_ground_footprint import FootprintValidationError, validate as validate_footprint
            try:
                validate_footprint(
                    space["viewGroundFootprint"],
                    f"{base}.viewGroundFootprint",
                )
            except FootprintValidationError as error:
                raise ValidationError(str(error)) from error
        if "viewMidgroundVisibility" in space:
            require(
                parse_version(manifest["minimumAppVersion"], "minimumAppVersion")
                >= VIEW_MIDGROUND_VISIBILITY_MINIMUM_APP,
                "viewMidgroundVisibility requires minimumAppVersion >= 1.4.4",
            )
            require(
                type(space["viewMidgroundVisibility"]) is str
                and space["viewMidgroundVisibility"] in VIEW_MIDGROUND_VISIBILITIES,
                f"{base}.viewMidgroundVisibility must be one of all, terrainOnly, hidden",
            )
        if "particleEffects" in space:
            require(
                parse_version(manifest["minimumAppVersion"], "minimumAppVersion")
                >= (1, 2, 1),
                "particleEffects requires minimumAppVersion >= 1.2.1",
            )
            validate_particle_effects(
                space["particleEffects"], f"{base}.particleEffects")
        tv_names: list[str] = []
        if "tvs" in space:
            tv_names = validate_room_tvs(
                base, space["tvs"],
                minimum_app=parse_version(
                    manifest["minimumAppVersion"], "minimumAppVersion"),
            )
        interactive_names: list[str] = []
        if "interactiveStates" in space:
            interactive_names = validate_room_interactive_states(
                base, space["interactiveStates"],
                minimum_app=parse_version(
                    manifest["minimumAppVersion"], "minimumAppVersion"),
                lighting=space.get("lighting"),
                tvs=space.get("tvs"),
                particle_effects=space.get("particleEffects"),
            )
        texture_flow_names: list[str] = []
        if "textureFlow" in space:
            texture_flow_names = validate_room_texture_flow(
                base, space["textureFlow"],
                minimum_app=parse_version(
                    manifest["minimumAppVersion"], "minimumAppVersion"),
            )
        flowing_water_names: list[str] = []
        if "flowingWater" in space:
            flowing_water_names = validate_room_flowing_water(
                base, space["flowingWater"],
                minimum_app=parse_version(
                    manifest["minimumAppVersion"], "minimumAppVersion"),
                texture_flow_names=texture_flow_names,
            )
        if "splatFurniture" in space:
            require(parse_version(manifest["minimumAppVersion"], "minimumAppVersion") >= (2, 0, 2),
                    "splatFurniture requires minimumAppVersion >= 2.0.2")
            validate_splat_furniture(space["splatFurniture"], base, archive, infos, referenced_asset)
        repeatable_module_assets: list[str] = []
        if "repeatableModules" in space:
            require(
                parse_version(manifest["minimumAppVersion"], "minimumAppVersion")
                >= REPEATABLE_MODULES_MINIMUM_APP,
                "repeatableModules requires minimumAppVersion >= 1.6.3",
            )
            luminaire_group_ids = {
                group.get("id")
                for group in (space.get("lighting") or {}).get("luminaireGroups", [])
                if isinstance(group, dict)
            }
            modules = space["repeatableModules"]
            require(
                isinstance(modules, list)
                and 1 <= len(modules) <= REPEATABLE_MODULES_MAXIMUM,
                f"{base}.repeatableModules must be a non-empty array of at most "
                f"{REPEATABLE_MODULES_MAXIMUM} entries",
            )
            seen_module_ids: set[str] = set()
            total_poses = 0
            for mod_index, module in enumerate(modules):
                mod_ctx = f"{base}.repeatableModules[{mod_index}]"
                require(isinstance(module, dict), f"{mod_ctx} must be an object")
                exact_keys(
                    module,
                    required={"id", "model", "poses"},
                    optional={
                        "shadowCutoffMeters",
                        "bakedIndirect",
                        "luminaireBindings",
                    },
                    context=mod_ctx,
                )
                mod_id = module["id"]
                require(valid_identifier(mod_id), f"{mod_ctx}.id is invalid")
                require(mod_id not in seen_module_ids, f"{mod_ctx}.id is duplicated: {mod_id}")
                seen_module_ids.add(mod_id)
                mod_model_raw = module["model"]
                mod_model_asset = referenced_asset(base, mod_model_raw, f"repeatableModules[{mod_index}].model")
                require(
                    mod_model_asset.lower().endswith(".usdz"),
                    f"{mod_ctx}.model must be a .usdz asset",
                )
                repeatable_module_assets.append(mod_model_asset)
                if "shadowCutoffMeters" in module:
                    cutoff = module["shadowCutoffMeters"]
                    require(
                        is_finite_number(cutoff)
                        and 0.0 <= cutoff <= REPEATABLE_MODULE_MAX_SHADOW_CUTOFF_METERS,
                        f"{mod_ctx}.shadowCutoffMeters must be in [0, {REPEATABLE_MODULE_MAX_SHADOW_CUTOFF_METERS}]",
                    )
                mod_luminaire_entities: set[str] = set()
                if "luminaireBindings" in module:
                    bindings = module["luminaireBindings"]
                    require(
                        isinstance(bindings, list) and 1 <= len(bindings) <= 16,
                        f"{mod_ctx}.luminaireBindings must be a non-empty array of at most 16 entries",
                    )
                    seen_binding_groups: set[str] = set()
                    for bind_index, binding in enumerate(bindings):
                        bind_ctx = f"{mod_ctx}.luminaireBindings[{bind_index}]"
                        require(isinstance(binding, dict), f"{bind_ctx} must be an object")
                        exact_keys(
                            binding,
                            required={"luminaireGroupID", "entities"},
                            context=bind_ctx,
                        )
                        gid = binding["luminaireGroupID"]
                        require(
                            isinstance(gid, str)
                            and gid in luminaire_group_ids
                            and gid not in seen_binding_groups,
                            f"{bind_ctx}.luminaireGroupID must reference a unique Room luminaire group",
                        )
                        seen_binding_groups.add(gid)
                        ents = binding["entities"]
                        require(isinstance(ents, list) and bool(ents), f"{bind_ctx}.entities must be a non-empty array")
                        for ent in ents:
                            require_text(ent, f"{bind_ctx}.entities", 200)
                            require(
                                ent not in mod_luminaire_entities,
                                f"{bind_ctx}.entities contains duplicate entity {ent!r}",
                            )
                            mod_luminaire_entities.add(ent)
                if "bakedIndirect" in module:
                    mod_baked = module["bakedIndirect"]
                    baked_ctx = f"{mod_ctx}.bakedIndirect"
                    require(isinstance(mod_baked, dict), f"{baked_ctx} must be an object")
                    exact_keys(
                        mod_baked,
                        required={"entities"},
                        optional={"layers", "mode", "irradianceScale", "image"},
                        context=baked_ctx,
                    )
                    b_ents = mod_baked["entities"]
                    require(isinstance(b_ents, list) and bool(b_ents), f"{baked_ctx}.entities must be a non-empty array")
                    seen_b_ents: set[str] = set()
                    for ent in b_ents:
                        require_text(ent, f"{baked_ctx}.entities", 200)
                        require(ent not in seen_b_ents, f"{baked_ctx}.entities contains duplicate {ent!r}")
                        require(
                            ent not in mod_luminaire_entities,
                            f"{baked_ctx}.entities must be disjoint from luminaireBindings.entities",
                        )
                        seen_b_ents.add(ent)
                    b_mode = mod_baked.get("mode", "radiance")
                    require(
                        isinstance(b_mode, str) and b_mode in {"radiance", "irradiance"},
                        f"{baked_ctx}.mode must be radiance or irradiance",
                    )
                    require_16bit_mod = False
                    if b_mode == "irradiance":
                        if "irradianceScale" in mod_baked:
                            irr_scale = mod_baked["irradianceScale"]
                            require(
                                is_finite_number(irr_scale) and 0 < irr_scale <= 64,
                                f"{baked_ctx}.irradianceScale must be in (0, 64]",
                            )
                            require_16bit_mod = float(irr_scale) > 1.0
                        has_img = "image" in mod_baked
                        has_layers = "layers" in mod_baked
                        require(
                            has_img != has_layers,
                            f"{baked_ctx} with mode=irradiance requires either image or layers, not both",
                        )
                    else:
                        require(
                            "irradianceScale" not in mod_baked and "image" not in mod_baked,
                            f"{baked_ctx}.irradianceScale and image require mode=irradiance",
                        )
                    allowed_mod_depths = (16,) if require_16bit_mod else (8, 16)
                    if "image" in mod_baked:
                        img_raw = mod_baked["image"]
                        require(
                            isinstance(img_raw, str) and img_raw.lower().endswith(".png"),
                            f"{baked_ctx}.image must be a .png path",
                        )
                        img_asset = referenced_asset(base, img_raw, f"repeatableModules[{mod_index}].bakedIndirect.image")
                        require(
                            0 < infos[img_asset].file_size <= 64 * 1024 * 1024,
                            f"{img_asset} exceeds the light layer image byte limit",
                        )
                        with archive.open(img_asset) as source:
                            img_data = source.read()
                        w, h, bd, ct = light_layer_png_info(img_data, img_asset)
                        require(
                            ct in (2, 6) and bd in allowed_mod_depths and w <= 4096 and h <= 4096,
                            f"{img_asset} must be a valid RGB/RGBA PNG within 4096x4096",
                        )
                    if "layers" in mod_baked:
                        b_layers = mod_baked["layers"]
                        require(
                            isinstance(b_layers, list) and 1 <= len(b_layers) <= 12,
                            f"{baked_ctx}.layers must be a non-empty array of at most 12 entries",
                        )
                        seen_layer_groups: set[str] = set()
                        seen_layer_imgs: set[str] = set()
                        mod_layer_dims = None
                        for l_index, layer in enumerate(b_layers):
                            l_ctx = f"{baked_ctx}.layers[{l_index}]"
                            require(isinstance(layer, dict), f"{l_ctx} must be an object")
                            exact_keys(layer, required={"luminaireGroupID", "image"}, context=l_ctx)
                            gid = layer["luminaireGroupID"]
                            require(
                                isinstance(gid, str)
                                and gid in luminaire_group_ids
                                and gid not in seen_layer_groups,
                                f"{l_ctx}.luminaireGroupID must reference a unique Room luminaire group",
                            )
                            seen_layer_groups.add(gid)
                            img_raw = layer["image"]
                            require(
                                isinstance(img_raw, str)
                                and img_raw.lower().endswith(".png")
                                and img_raw not in seen_layer_imgs,
                                f"{l_ctx}.image must be a unique .png path",
                            )
                            seen_layer_imgs.add(img_raw)
                            img_asset = referenced_asset(
                                base, img_raw, f"repeatableModules[{mod_index}].bakedIndirect.layers[{l_index}].image"
                            )
                            require(
                                0 < infos[img_asset].file_size <= 64 * 1024 * 1024,
                                f"{img_asset} exceeds the light layer image byte limit",
                            )
                            with archive.open(img_asset) as source:
                                img_data = source.read()
                            w, h, bd, ct = light_layer_png_info(img_data, img_asset)
                            require(
                                ct in (2, 6) and bd in allowed_mod_depths and w <= 4096 and h <= 4096,
                                f"{img_asset} must be a valid RGB/RGBA PNG within 4096x4096",
                            )
                            if mod_layer_dims is None:
                                mod_layer_dims = (w, h)
                            else:
                                require(
                                    mod_layer_dims == (w, h),
                                    f"{baked_ctx}.layers images must share identical pixel dimensions",
                                )
                poses = module["poses"]
                require(
                    isinstance(poses, list)
                    and 1 <= len(poses) <= REPEATABLE_MODULE_MAX_POSES_PER_MODULE,
                    f"{mod_ctx}.poses must be a non-empty array of at most "
                    f"{REPEATABLE_MODULE_MAX_POSES_PER_MODULE} entries",
                )
                total_poses += len(poses)
                require(
                    total_poses <= REPEATABLE_MODULE_MAX_TOTAL_POSES,
                    f"{base}.repeatableModules total poses exceed {REPEATABLE_MODULE_MAX_TOTAL_POSES}",
                )
                for pose_index, pose in enumerate(poses):
                    pose_ctx = f"{mod_ctx}.poses[{pose_index}]"
                    require(isinstance(pose, dict), f"{pose_ctx} must be an object")
                    exact_keys(
                        pose,
                        required={"position"},
                        optional={"yawDegrees", "rotationDegrees", "scale", "castShadow"},
                        context=pose_ctx,
                    )
                    pos = pose["position"]
                    require_number_list(pos, 3, f"{pose_ctx}.position")
                    require(
                        all(-REPEATABLE_MODULE_MAX_POSITION_METERS <= v <= REPEATABLE_MODULE_MAX_POSITION_METERS for v in pos),
                        f"{pose_ctx}.position out of bounds",
                    )
                    require(
                        not ("yawDegrees" in pose and "rotationDegrees" in pose),
                        f"{pose_ctx} cannot specify both yawDegrees and rotationDegrees",
                    )
                    if "yawDegrees" in pose:
                        yaw = pose["yawDegrees"]
                        require(
                            is_finite_number(yaw) and -360.0 <= yaw <= 360.0,
                            f"{pose_ctx}.yawDegrees must be in [-360, 360]",
                        )
                    if "rotationDegrees" in pose:
                        rot = pose["rotationDegrees"]
                        require_number_list(rot, 3, f"{pose_ctx}.rotationDegrees")
                        require(
                            all(-360.0 <= v <= 360.0 for v in rot),
                            f"{pose_ctx}.rotationDegrees must be in [-360, 360]",
                        )
                    if "scale" in pose:
                        sc = pose["scale"]
                        require_number_list(sc, 3, f"{pose_ctx}.scale", positive=True)
                        require(
                            all(v <= REPEATABLE_MODULE_MAX_SCALE for v in sc),
                            f"{pose_ctx}.scale exceeds maximum {REPEATABLE_MODULE_MAX_SCALE}",
                        )
                    if "castShadow" in pose:
                        require(
                            type(pose["castShadow"]) is bool,
                            f"{pose_ctx}.castShadow must be a boolean",
                        )
        if any(
            isinstance(item, dict) and item.get("luminaireGroupID") is not None
            for item in (space.get("ambientAnimations") or [])
        ):
            require(
                parse_version(manifest["minimumAppVersion"], "minimumAppVersion")
                >= LUMINAIRE_LINKED_ANIMATION_MINIMUM_APP,
                "ambientAnimations.luminaireGroupID requires minimumAppVersion >= 1.6.3",
            )
        if "atmosphericMist" in space:
            require(
                parse_version(manifest["minimumAppVersion"], "minimumAppVersion")
                >= ATMOSPHERIC_MIST_MINIMUM_APP,
                "atmosphericMist requires minimumAppVersion >= 1.6.3",
            )
            mist = space["atmosphericMist"]
            mist_ctx = f"{base}.atmosphericMist"
            require(isinstance(mist, dict), f"{mist_ctx} must be an object")
            exact_keys(
                mist,
                required={"startDistanceMeters", "endDistanceMeters"},
                optional={
                    "maxOpacity",
                    "curveExponent",
                    "horizonHeightMeters",
                    "heightFalloffMeters",
                    "tint",
                    "tintStrength",
                },
                context=mist_ctx,
            )
            start_d = mist["startDistanceMeters"]
            end_d = mist["endDistanceMeters"]
            require(
                is_finite_number(start_d) and 0.0 <= start_d <= ATMOSPHERIC_MIST_MAX_START_METERS,
                f"{mist_ctx}.startDistanceMeters must be in [0, {ATMOSPHERIC_MIST_MAX_START_METERS}]",
            )
            require(
                is_finite_number(end_d) and start_d < end_d <= ATMOSPHERIC_MIST_MAX_END_METERS,
                f"{mist_ctx}.endDistanceMeters must be > startDistanceMeters and <= {ATMOSPHERIC_MIST_MAX_END_METERS}",
            )
            if "maxOpacity" in mist:
                max_op = mist["maxOpacity"]
                require(
                    is_finite_number(max_op) and 0.0 <= max_op <= 1.0,
                    f"{mist_ctx}.maxOpacity must be in [0, 1]",
                )
            if "curveExponent" in mist:
                exp = mist["curveExponent"]
                lo, hi = ATMOSPHERIC_MIST_CURVE_EXPONENT_RANGE
                require(
                    is_finite_number(exp) and lo <= exp <= hi,
                    f"{mist_ctx}.curveExponent must be in [{lo}, {hi}]",
                )
            if "horizonHeightMeters" in mist:
                hh = mist["horizonHeightMeters"]
                lo, hi = ATMOSPHERIC_MIST_HORIZON_HEIGHT_RANGE
                require(
                    is_finite_number(hh) and lo <= hh <= hi,
                    f"{mist_ctx}.horizonHeightMeters must be in [{lo}, {hi}]",
                )
            if "heightFalloffMeters" in mist:
                hf = mist["heightFalloffMeters"]
                require(
                    is_finite_number(hf) and 0.0 < hf <= ATMOSPHERIC_MIST_MAX_HEIGHT_FALLOFF_METERS,
                    f"{mist_ctx}.heightFalloffMeters must be in (0, {ATMOSPHERIC_MIST_MAX_HEIGHT_FALLOFF_METERS}]",
                )
            if "tint" in mist:
                tint = mist["tint"]
                require_number_list(tint, 3, f"{mist_ctx}.tint")
                lo, hi = ATMOSPHERIC_MIST_TINT_RANGE
                require(
                    all(lo <= v <= hi for v in tint),
                    f"{mist_ctx}.tint components must be in [{lo}, {hi}]",
                )
                if "tintStrength" in mist:
                    ts = mist["tintStrength"]
                    require(
                        is_finite_number(ts) and 0.0 <= ts <= 1.0,
                        f"{mist_ctx}.tintStrength must be in [0, 1]",
                    )
            else:
                require(
                    "tintStrength" not in mist,
                    f"{mist_ctx}.tintStrength requires tint",
                )
        if "spatialAdaptation" in space:
            validate_spatial_adaptation(
                space["spatialAdaptation"], teleport_ids,
                f"{base}.spatialAdaptation",
            )
        validate_display_localizations(space, base, {
            "seatTitles": teleport_ids,
            "seatGroupTitles": title_ids(space.get("seatGroups")),
            "soundTitles": title_ids((space.get("sound") or {}).get("sources")),
            "mediaTitles": title_ids((space.get("media") or {}).get("sources")),
            "lightTitles": title_ids((space.get("lighting") or {}).get("luminaireGroups")),
            "animationTitles": title_ids(space.get("ambientAnimations")),
            "videoTitles": title_ids(space.get("videoSurfaces")),
            "particleTitles": title_ids(space.get("particleEffects")),
            "tvTitles": title_ids(space.get("tvs")),
            "interactiveTitles": interactive_state_title_ids(space.get("interactiveStates")),
        })
        scene_prim_names: set[str] | None = (
            set() if texture_flow_names or flowing_water_names or tv_names or interactive_names else None)
        actual = validate_usdz(archive, infos[scene], scene, scene_prim_names)
        if room_bindings.references_entities(space):
            binding_rooms.append((f"{base}/space.json", scene))
        # A mistyped screen name would leave the TV unplayable: every `tvs`
        # entityName is an entity of `scene.usdz`. That it is mesh-bearing
        # is the import binding check's (`RoomModelBindingValidator`).
        for name in tv_names:
            require(
                name in (scene_prim_names or set()),
                f"{base}.tvs entity {name!r} is not an entity of {scene}",
            )
        for name in interactive_names:
            require(
                name in (scene_prim_names or set()),
                f"{base}.interactiveStates entity {name!r} is not an entity of {scene}",
            )
        # A typo freezes nothing quietly: every flowing name is an entity of
        # `scene.usdz`. Uniqueness, nesting and geometry need the loaded
        # hierarchy and are the import binding check's
        # (`RoomModelBindingValidator`).
        for name in texture_flow_names:
            require(
                name in (scene_prim_names or set()),
                f"{base}.textureFlow entity {name!r} is not an entity of {scene}",
            )
        for name in flowing_water_names:
            require(
                name in (scene_prim_names or set()),
                f"{base}.flowingWater entity {name!r} is not an entity of {scene}",
            )
        if collision_asset is not None:
            collision_actual = validate_usdz(
                archive, infos[collision_asset], collision_asset
            )
            for field, limit, label in (
                ("triangleCount", TRIANGLES, "triangle"),
                ("materialCount", MATERIALS, "material"),
                ("entityCount", ENTITIES, "entity"),
            ):
                require(
                    actual[field] + collision_actual[field] <= limit,
                    f"combined Room USD {label} budget exceeded: {base}",
                )
        inspected_module_assets: set[str] = set()
        for mod_asset in repeatable_module_assets:
            if mod_asset in inspected_module_assets:
                continue
            inspected_module_assets.add(mod_asset)
            validate_usdz(archive, infos[mod_asset], mod_asset)

    external_references = set()
    for experience_id, experience in packages["experiences"].items():
        base = f"catalog/experiences/{experience_id}/experience.json"
        validate_display_localizations(experience, base, {
            field: set() for field in (
                "seatTitles", "seatGroupTitles", "soundTitles", "mediaTitles",
                "lightTitles", "animationTitles", "videoTitles", "particleTitles",
                "tvTitles", "interactiveTitles")
        })
        destination_id = experience.get("destinationID")
        require(valid_identifier(destination_id), f"{base}.destinationID is invalid")
        if destination_id not in packages["destinations"]:
            external_references.add(destination_id)
        space_id = experience.get("spaceID")
        if space_id is not None:
            require(valid_identifier(space_id), f"{base}.spaceID is invalid")
            if space_id not in packages["spaces"]:
                external_references.add(space_id)
        modes = experience.get("supportedModes")
        require(
            isinstance(modes, list) and modes and len(modes) == len(set(modes))
            and set(modes) <= {"virtual-space", "room-portal"},
            f"{base}.supportedModes is invalid",
        )
        composition = experience.get("composition") or {}
        require(isinstance(composition, dict), f"{base}.composition must be an object")
        destination=packages["destinations"].get(destination_id,{})
        if any("contactCalibration" in region for region in (destination.get("water") or {}).get("regions",[])):
            pitch=composition.get("destinationPitchDegrees",0)
            require(type(pitch) in (int,float) and pitch == 0,
                    f"{base}.composition.destinationPitchDegrees must be zero for layered water contacts")
        if "virtual-space" in modes:
            require(space_id is not None, f"{base} virtual-space requires spaceID")
        # Optional from App 1.4.5 (OPTIONAL_VIEW_OPENINGS_MINIMUM_APP); a
        # named opening must still resolve in the referenced Room.
        opening_id = composition.get("destinationOpeningID")
        if opening_id is not None:
            require(valid_identifier(opening_id),
                    f"{base}.composition.destinationOpeningID is invalid")
            if space_id in packages["spaces"]:
                openings = packages["spaces"][space_id].get("destinationOpenings", [])
                require(any(item.get("id") == opening_id for item in openings),
                        f"{base} references a missing Destination opening")

    if requires_optional_view_openings_reader(
        packages["spaces"], packages["experiences"].values()
    ):
        require(
            parse_version(manifest["minimumAppVersion"], "minimumAppVersion")
            >= OPTIONAL_VIEW_OPENINGS_MINIMUM_APP,
            "a Room with no or several destinationOpenings, or a virtual-space "
            "Experience without destinationOpeningID, requires minimumAppVersion >= "
            + ".".join(map(str, OPTIONAL_VIEW_OPENINGS_MINIMUM_APP)),
        )

    if packages["scenes"]:
        require(
            parse_version(manifest["minimumAppVersion"], "minimumAppVersion") >= SCENE_MINIMUM_APP,
            "scenes require minimumAppVersion >= " + ".".join(map(str, SCENE_MINIMUM_APP)),
        )
    for scene_id, scene in packages["scenes"].items():
        base_dir = f"catalog/scenes/{scene_id}"
        base = f"{base_dir}/scene.json"
        require_text(scene.get("title"), f"{base}.title", SCENE_TITLE_MAX)
        translations = _scene_object(scene, "localizations", base)
        require(len(translations) <= 32, f"{base}.localizations exceeds 32 languages")
        for tag, entry in translations.items():
            path = f"{base}.localizations.{tag}"
            require(re.fullmatch(r"[a-z]{2,3}(-[A-Z][a-z]{3})?(-([A-Z]{2}|[0-9]{3}))?", tag)
                    and isinstance(entry, dict), f"{path} needs a language tag and an object")
            for field in ("title", "description", "caption"):
                if field in entry:
                    require_text(entry[field], f"{path}.{field}",
                                 SCENE_TITLE_MAX if field == "title" else SCENE_DESCRIPTION_MAX)
        description = scene.get("description")
        if description is not None:
            require(isinstance(description, str), f"{base}.description must be a string")
            if description:
                require_text(description, f"{base}.description", SCENE_DESCRIPTION_MAX)
        room_id = scene.get("roomID")
        if room_id is not None:
            require(valid_identifier(room_id), f"{base}.roomID is invalid")
            if room_id not in packages["spaces"]:
                external_references.add(room_id)
        view_id = scene.get("viewID")
        require(valid_identifier(view_id), f"{base}.viewID is invalid")
        if view_id not in packages["destinations"]:
            external_references.add(view_id)
        seat_id = scene.get("seatID")
        if seat_id is not None:
            require(valid_identifier(seat_id), f"{base}.seatID is invalid")
        day_cycle_mode = scene.get("dayCycleMode")
        if day_cycle_mode is not None:
            require(day_cycle_mode in ("followSystem", "fixed"), f"{base}.dayCycleMode is invalid")
        fixed_hour = scene.get("fixedHour")
        if fixed_hour is not None:
            require(is_finite_number(fixed_hour) and 0 <= fixed_hour < 24,
                    f"{base}.fixedHour must be in [0, 24)")
            require(day_cycle_mode == "fixed", f"{base}.fixedHour requires dayCycleMode=fixed")
        provenance_rel = scene.get("provenance")
        require(provenance_rel is not None, f"{base}.provenance is required")
        provenance_path = referenced_asset(base_dir, provenance_rel, "provenance")
        require(infos[provenance_path].file_size <= PROVENANCE_BYTES,
                f"provenance budget exceeded: {provenance_path}")
        validate_provenance(
            decoded_member(archive, infos[provenance_path], provenance_path),
            provenance_path,
        )
        if scene.get("thumbnail") is not None:
            thumb_path = referenced_asset(base_dir, scene["thumbnail"], "thumbnail")
            dimensions = archive_image_dimensions(
                archive, infos[thumb_path], thumb_path, allow_exr=False)
            total_pixels = add_pixels(
                total_pixels, dimensions, thumb_path,
                maximum_dimension=IMAGE_DIMENSION, maximum_total=TOTAL_IMAGE_PIXELS,
            )
        overrides = scene.get("overrides")
        if overrides is not None:
            require(isinstance(overrides, dict), f"{base}.overrides must be an object")
            validate_scene_adjustments(overrides, f"{base}.overrides")
            if "underwaterInterior" in overrides.get("roomCapabilityOverrides", {}).get("groups", {}):
                require(parse_version(manifest["minimumAppVersion"], "minimumAppVersion") >= (2, 0, 2),
                        "underwaterInterior requires minimumAppVersion >= 2.0.2")
            misplaced = {"droneShow", "rain", "capabilityOverrides"} & overrides.keys()
            require(not misplaced, f"{base}.overrides.viewAdjustments must contain {sorted(misplaced)}")
            view_settings = overrides.get("viewAdjustments", {})
            drone = view_settings.get("droneShow", {})
            catalog_fields = {"builtInShowID", "trackObjectPath", "trackByteCount", "trackSHA256", "soundtrack"}
            require(not catalog_fields.intersection(drone),
                    f"{base} droneShow uses catalog-only fields. Select a built-in showID instead")
            if scene.get("droneShow") is None:
                require(drone.get("showID") != "scene",
                        f"{base} droneShow showID scene requires a bundled top-level droneShow")
            groups = view_settings.get("capabilityOverrides", {}).get("groups", {})
            if scene.get("fireworks") is None:
                require(groups.get("fireworks", {}).get("choices", {}).get("program") != "scene",
                        f"{base} fireworks program scene requires a bundled fireworks script")
            custom_seats = overrides.get("customSeats")
            if custom_seats is not None:
                require(isinstance(custom_seats, list) and len(custom_seats) <= SCENE_MAX_CUSTOM_SEATS,
                        f"{base}.overrides.customSeats exceeds limit")
                seen_seat_ids: set[str] = set()
                for seat_index, seat in enumerate(custom_seats):
                    seat_ctx = f"{base}.overrides.customSeats[{seat_index}]"
                    require(isinstance(seat, dict), f"{seat_ctx} must be an object")
                    sid = seat.get("id")
                    require(valid_identifier(sid), f"{seat_ctx}.id is invalid")
                    require(sid not in seen_seat_ids, f"{seat_ctx}.id is duplicated: {sid}")
                    seen_seat_ids.add(sid)
                    require_text(seat.get("title"), f"{seat_ctx}.title", SCENE_TITLE_MAX)
                    pos = seat.get("positionMeters")
                    require(isinstance(pos, list) and len(pos) == 3 and all(is_finite_number(v) for v in pos),
                            f"{seat_ctx}.positionMeters must be 3 finite numbers")
                    _validate_scene_titles(seat, seat_ctx)
                    _scene_booleans(seat, ("allowsOutsideRoom",), seat_ctx)
                    yaw = seat.get("yawDegrees", 0)
                    require(is_finite_number(yaw), f"{seat_ctx}.yawDegrees must be finite")
                    eye_h = seat.get("eyeHeightMeters", 1.2)
                    require(is_finite_number(eye_h) and 0.3 <= eye_h <= 3.0,
                            f"{seat_ctx}.eyeHeightMeters must be in [0.3, 3.0]")
            music = overrides.get("roomMusicOverride")
            if music is not None:
                require(isinstance(music, dict), f"{base}.overrides.roomMusicOverride must be an object")
                _validate_scene_titles(music, f"{base}.overrides.roomMusicOverride")
                if "title" in music:
                    require_text(music["title"], f"{base}.overrides.roomMusicOverride.title", SCENE_TITLE_MAX)
                _require_present_ranges(music, {"gain": (0, 1)}, f"{base}.overrides.roomMusicOverride")
                mode = music.get("mode")
                require(mode in ("off", "track", "custom"), f"{base}.overrides.roomMusicOverride.mode is invalid")
                if mode == "off":
                    require("trackID" not in music and "path" not in music,
                            f"{base}.overrides.roomMusicOverride off mode must not set trackID or path")
                elif mode == "track":
                    track_id = music.get("trackID")
                    require(isinstance(track_id, str) and track_id.count("/") == 1
                            and all(valid_identifier(part) for part in track_id.split("/")) and "path" not in music,
                            f"{base}.overrides.roomMusicOverride.trackID must be <spaceID>/<sourceID>")
                else:
                    require("trackID" not in music,
                            f"{base}.overrides.roomMusicOverride custom mode must not set trackID")
                    audio_rel = music.get("path")
                    audio_path = referenced_asset(base_dir, audio_rel, "overrides.roomMusicOverride.path")
                    ext = PurePosixPath(audio_path).suffix.lstrip(".").lower()
                    require(ext in SCENE_AUDIO_EXTENSIONS,
                            f"{base}.overrides.roomMusicOverride.path has unsupported audio extension: {ext}")
                    audio_size = infos[audio_path].file_size
                    require(0 < audio_size <= SCENE_MAX_CUSTOM_AUDIO_BYTES,
                            f"{base}.overrides.roomMusicOverride.path exceeds 32 MiB audio budget")
        decor = scene.get("decorLights")
        if decor is not None:
            field = f"{base}.decorLights"
            require(isinstance(decor, dict) and {"title", "path"} <= set(decor) <= SCENE_DECOR_LIGHTS_FIELDS,
                    f"{field} must have title and path, and only title, path, yardViewIDs and localizations")
            require(
                parse_version(manifest["minimumAppVersion"], "minimumAppVersion") >= SCENE_DECOR_LIGHTS_MINIMUM_APP,
                f"{field} requires minimumAppVersion >= "
                + ".".join(map(str, SCENE_DECOR_LIGHTS_MINIMUM_APP)),
            )
            # The bulbs are placed in one Room's coordinates.
            require(room_id is not None, f"{field} needs the Scene to name its Room (roomID)")
            require_text(decor.get("title"), f"{field}.title", SCENE_TITLE_MAX)
            track_path = referenced_asset(base_dir, decor.get("path"), "decorLights.path")
            require(PurePosixPath(track_path).suffix.lower() == ".ldec",
                    f"{field}.path must be an .ldec light track")
            require(0 < infos[track_path].file_size <= decor_lights_track.MAX_BYTES,
                    f"{field}.path exceeds the {decor_lights_track.MAX_BYTES} byte light track budget")
            try:
                decor_lights_track.inspect(archive.read(infos[track_path]), room_id=room_id)
            except decor_lights_track.TrackError as error:
                raise ValidationError(f"{field}.path is not a light track for {room_id}: {error}") from error
            yard_views = decor.get("yardViewIDs")
            if yard_views is not None:
                require(
                    isinstance(yard_views, list)
                    and 0 < len(yard_views) <= SCENE_DECOR_LIGHTS_MAX_YARD_VIEWS
                    and all(valid_identifier(v) for v in yard_views)
                    and len(set(yard_views)) == len(yard_views),
                    f"{field}.yardViewIDs must be 1-{SCENE_DECOR_LIGHTS_MAX_YARD_VIEWS} distinct View IDs",
                )
            titles = decor.get("localizations")
            if titles is not None:
                require(isinstance(titles, dict) and len(titles) <= 32,
                        f"{field}.localizations must map language tags to titles")
                for language, label in titles.items():
                    require(isinstance(language, str) and language, f"{field}.localizations has an invalid language")
                    require_text(label, f"{field}.localizations.{language}", SCENE_TITLE_MAX)

        top_drone = scene.get("droneShow")
        if top_drone is not None:
            field = f"{base}.droneShow"
            require(isinstance(top_drone, dict) and set(top_drone) <= SCENE_DRONE_SHOW_FIELDS,
                    f"{field} must be an object with supported droneShow fields")
            require(
                parse_version(manifest["minimumAppVersion"], "minimumAppVersion") >= SCENE_SHOW_MINIMUM_APP,
                f"{field} requires minimumAppVersion >= "
                + ".".join(map(str, SCENE_SHOW_MINIMUM_APP)),
            )
            require_text(top_drone.get("title"), f"{field}.title", SCENE_TITLE_MAX)
            if "id" in top_drone:
                require(valid_identifier(top_drone["id"]), f"{field}.id is invalid")
            has_builtin = top_drone.get("builtInShowID") is not None
            has_path = top_drone.get("path") is not None
            require(has_builtin != has_path, f"{field} must set exactly one of builtInShowID or path")
            if has_builtin:
                require(valid_identifier(top_drone["builtInShowID"]), f"{field}.builtInShowID is invalid")
            else:
                track_path = referenced_asset(base_dir, top_drone.get("path"), "droneShow.path")
                require(PurePosixPath(track_path).suffix.lower() == ".ldsh",
                        f"{field}.path must be an .ldsh drone show track")
                track_size = infos[track_path].file_size
                require(0 < track_size <= SCENE_DRONE_SHOW_MAX_BYTES,
                        f"{field}.path exceeds 12 MiB drone show track budget")
                header = archive.read(infos[track_path])[:4]
                require(header == b"LDSH", f"{field}.path must begin with LDSH magic header")
            _require_present_ranges(top_drone, SCENE_DRONE_RANGES, field)
            if "repeatMode" in top_drone:
                require(top_drone["repeatMode"] in SCENE_DRONE_REPEAT_MODES, f"{field}.repeatMode is invalid")
            if "placement" in top_drone:
                validate_scene_drone_show({"placement": top_drone["placement"]}, field)
            _validate_scene_titles(top_drone, field)
            soundtrack = top_drone.get("soundtrack")
            if soundtrack is not None:
                st_field = f"{field}.soundtrack"
                require(isinstance(soundtrack, dict) and set(soundtrack) <= {"path", "offsetSeconds", "gain"},
                        f"{st_field} must be an object with path and optional offsetSeconds/gain")
                audio_path = referenced_asset(base_dir, soundtrack.get("path"), "droneShow.soundtrack.path")
                require(PurePosixPath(audio_path).suffix.lower() == ".m4a",
                        f"{st_field}.path must be an .m4a file")
                audio_size = infos[audio_path].file_size
                require(0 < audio_size <= SCENE_SHOW_AUDIO_MAX_BYTES,
                        f"{st_field}.path exceeds 16 MiB show audio budget")
                _require_present_ranges(soundtrack, {"offsetSeconds": (-60.0, 60.0), "gain": (0.0, 1.0)}, st_field)

        top_fireworks = scene.get("fireworks")
        if top_fireworks is not None:
            field = f"{base}.fireworks"
            require(isinstance(top_fireworks, dict) and set(top_fireworks) <= SCENE_FIREWORKS_FIELDS,
                    f"{field} must be an object with supported fireworks fields")
            require(
                parse_version(manifest["minimumAppVersion"], "minimumAppVersion") >= SCENE_SHOW_MINIMUM_APP,
                f"{field} requires minimumAppVersion >= "
                + ".".join(map(str, SCENE_SHOW_MINIMUM_APP)),
            )
            require(top_fireworks.get("version") == 1, f"{field}.version must be 1")
            prog_id = top_fireworks.get("programID")
            require(isinstance(prog_id, str) and 0 < len(prog_id) <= 96
                    and re.fullmatch(r"[a-z0-9._-]+", prog_id) is not None,
                    f"{field}.programID is invalid")
            rev = top_fireworks.get("revision")
            require(type(rev) is int and rev >= 1, f"{field}.revision must be a positive integer")
            dur = top_fireworks.get("durationSeconds")
            require(is_finite_number(dur) and 1.0 <= dur <= 1800.0,
                    f"{field}.durationSeconds must be in [1, 1800]")
            require(top_fireworks.get("repeatMode") in SCENE_FIREWORKS_REPEAT_MODES,
                    f"{field}.repeatMode is invalid")
            if "palette" in top_fireworks:
                require(top_fireworks["palette"] in SCENE_FIREWORKS_PALETTES, f"{field}.palette is invalid")
            cues = top_fireworks.get("cues")
            require(isinstance(cues, list) and 0 < len(cues) <= 256,
                    f"{field}.cues must be a non-empty list of at most 256 cues")
            seen_cue_ids: set[str] = set()
            total_shells = 0
            for cue_idx, cue in enumerate(cues):
                cctx = f"{field}.cues[{cue_idx}]"
                require(isinstance(cue, dict), f"{cctx} must be an object")
                cid = cue.get("id")
                require(isinstance(cid, str) and cid and cid not in seen_cue_ids, f"{cctx}.id is invalid or duplicate")
                seen_cue_ids.add(cid)
                at = cue.get("atSeconds")
                require(is_finite_number(at) and 0.0 <= at <= dur, f"{cctx}.atSeconds out of range")
                require(cue.get("kind") in SCENE_FIREWORKS_CUE_KINDS, f"{cctx}.kind is invalid")
                require(cue.get("form") in SCENE_FIREWORKS_SHELL_FORMS, f"{cctx}.form is invalid")
                if "caliber" in cue:
                    require(cue["caliber"] in SCENE_FIREWORKS_CALIBERS, f"{cctx}.caliber is invalid")
                for color_key in ("color", "colorShift", "pistil"):
                    if color_key in cue:
                        require(cue[color_key] in SCENE_FIREWORKS_COLORS, f"{cctx}.{color_key} is invalid")
                cnt = cue.get("count", 1)
                require(type(cnt) is int and 1 <= cnt <= 120, f"{cctx}.count must be in 1..120")
                total_shells += cnt
            require(total_shells <= 1600, f"{field}.cues exceeds 1600 expanded shells")
            soundtrack = top_fireworks.get("soundtrack")
            if soundtrack is not None:
                st_field = f"{field}.soundtrack"
                require(isinstance(soundtrack, dict) and set(soundtrack) <= {"path", "offsetSeconds"},
                        f"{st_field} must be an object with path and optional offsetSeconds")
                audio_path = referenced_asset(base_dir, soundtrack.get("path"), "fireworks.soundtrack.path")
                require(PurePosixPath(audio_path).suffix.lower() == ".m4a",
                        f"{st_field}.path must be an .m4a file")
                audio_size = infos[audio_path].file_size
                require(0 < audio_size <= SCENE_SHOW_AUDIO_MAX_BYTES,
                        f"{st_field}.path exceeds 16 MiB show audio budget")
                _require_present_ranges(soundtrack, {"offsetSeconds": (-60.0, 60.0)}, st_field)

    payload_files = set(infos) - {"locusplace.json"}
    unreferenced = sorted(payload_files - referenced_files)
    require(
        not unreferenced,
        "runtime ZIP contains a file not referenced by Package-v2 metadata: "
        + (unreferenced[0] if unreferenced else ""),
    )

    has_sun_path = any((value.get("environment") or {}).get("sunPath") is not None
                       for key, value in json_cache.items() if key.endswith("/destination.json"))
    if has_sun_path:
        for key, value in json_cache.items():
            if key.endswith("/space.json"):
                require(all((region.get("bed") or {}).get("sunVisibility") is None
                            for region in (value.get("water") or {}).get("regions", [])),
                        "sunPath cannot coexist with static Room sunVisibility")
    if check_bindings:
        for space_path, scene in binding_rooms:
            validate_room_bindings(archive, infos, space_path, scene)
    return {
        "packageID": manifest["packageID"],
        "contentVersion": manifest["contentVersion"],
        "views": len(packages["destinations"]),
        "rooms": len(packages["spaces"]),
        "experiences": len(packages["experiences"]),
        "scenes": len(packages["scenes"]),
        "externalReferences": sorted(external_references),
        "warnings": warnings,
        "sunHeuristicFindings": sun_heuristic_findings,
    }


def _is_scene_finite_number(value: Any) -> bool:
    return type(value) is int or (type(value) is float and math.isfinite(value))


def _require_present_ranges(obj: dict[str, Any], ranges: dict[str, tuple[float, float]], context: str) -> None:
    for field, (low, high) in ranges.items():
        if field in obj:
            value = obj[field]
            require(_is_scene_finite_number(value) and low <= value <= high,
                    f"{context}.{field} must be in [{low}, {high}]")


def validate_scene_rain(rain: Any, context: str) -> None:
    require(isinstance(rain, dict), f"{context} must be an object")
    if "level" in rain:
        level = rain["level"]
        require(isinstance(level, str) and level in SCENE_RAIN_LEVELS,
                f"{context}.level must be one of: {', '.join(sorted(SCENE_RAIN_LEVELS))}")
    else:
        level = None
    if "snow" in rain:
        snow = rain["snow"]
        require(isinstance(snow, str) and snow in SCENE_SNOW_LEVELS,
                f"{context}.snow must be one of: {', '.join(sorted(SCENE_SNOW_LEVELS))}")
    else:
        snow = None
    require(not (level not in {None, "off"} and snow not in {None, "off"}),
            f"{context} cannot enable both rain level ({level}) and snow ({snow}); rain and snow are mutually exclusive")
    if "soundStyle" in rain:
        sound_style = rain["soundStyle"]
        require(isinstance(sound_style, str) and sound_style in SCENE_RAIN_SOUND_STYLES,
                f"{context}.soundStyle must be one of: gentle, glass, roof")
    _require_present_ranges(rain, {"soundVolume": (0.0, 1.0)}, context)
    if "lightning" in rain:
        lightning = rain["lightning"]
        lctx = f"{context}.lightning"
        require(isinstance(lightning, dict),
                f"{lctx} must be an object (enabled, frequency, distanceKilometers, flashBrightness)")
        if "enabled" in lightning:
            require(type(lightning["enabled"]) is bool, f"{lctx}.enabled must be a boolean")
        _require_present_ranges(lightning, SCENE_LIGHTNING_RANGES, lctx)


def validate_scene_drone_show(drone_show: Any, context: str) -> None:
    require(isinstance(drone_show, dict), f"{context} must be an object")
    for field in ("enabled", "musicEnabled"):
        if field in drone_show:
            require(type(drone_show[field]) is bool, f"{context}.{field} must be a boolean")
    if "showID" in drone_show:
        require(drone_show["showID"] in ("living-earth", "drone-fireworks", "scene"),
                f"{context}.showID must be living-earth, drone-fireworks, or scene")
    if "placement" in drone_show:
        placement = drone_show["placement"]
        pctx = f"{context}.placement"
        require(isinstance(placement, dict),
                f"{pctx} must be an object (azimuthDegrees, headingDegrees, distanceMeters, altitudeOffsetMeters, stageMode, anchorMeters, worldScale)")
        _require_present_ranges(placement, SCENE_DRONE_PLACEMENT_RANGES, pctx)
        if "stageMode" in placement:
            require(isinstance(placement["stageMode"], str) and placement["stageMode"] in SCENE_DRONE_STAGE_MODES,
                    f"{pctx}.stageMode must be one of: sky, courtyard")
        if "anchorMeters" in placement:
            anchor = placement["anchorMeters"]
            require(isinstance(anchor, list) and len(anchor) == 3
                    and all(_is_scene_finite_number(v) and -600.0 <= v <= 600.0 for v in anchor),
                    f"{pctx}.anchorMeters must be 3 numbers in [-600.0, 600.0]")
    _require_present_ranges(drone_show, SCENE_DRONE_RANGES, context)
    if "repeatMode" in drone_show:
        require(isinstance(drone_show["repeatMode"], str) and drone_show["repeatMode"] in SCENE_DRONE_REPEAT_MODES,
                f"{context}.repeatMode must be one of: once, loop, interval")


def validate_scene_capability_overrides(capability_overrides: Any, context: str) -> None:
    require(isinstance(capability_overrides, dict), f"{context} must be an object")
    if "groups" not in capability_overrides:
        return
    groups = capability_overrides["groups"]
    require(isinstance(groups, dict), f"{context}.groups must be an object")
    for scope, group in groups.items():
        require(isinstance(scope, str) and bool(scope) and len(scope.encode("utf-8")) <= 240,
                f"{context}.groups has an invalid scope key: {scope!r}")
        if scope in SCENE_CAPABILITY_BOGUS_GROUPS:
            raise ValidationError(
                f"{context}.groups.{scope} is not a valid capability group ({SCENE_CAPABILITY_BOGUS_GROUPS[scope]})"
            )
        gctx = f"{context}.groups.{scope}"
        require(isinstance(group, dict), f"{gctx} must be an object")
        if scope == "underwater":
            require(not context.endswith(".roomCapabilityOverrides"), f"{gctx} requires View capabilityOverrides")
        if scope == "underwaterInterior":
            require(context.endswith(".roomCapabilityOverrides") and
                    isinstance(group.get("flags"), dict) and set(group["flags"]) == {"dry"} and
                    not any(group.get(k) for k in ("numbers", "colors", "choices")),
                    f"{gctx} requires Room flags.dry")
        bogus = SCENE_CAPABILITY_BOGUS_FIELDS.get(scope, {})
        for key in group:
            if key in bogus:
                raise ValidationError(f"{gctx}.{key} is not a valid {scope} override ({bogus[key]})")
        if "numbers" in group:
            numbers = group["numbers"]
            require(isinstance(numbers, dict), f"{gctx}.numbers must be an object")
            scope_key = scope.split("/", 1)[0] + "/" if "/" in scope else scope
            scope_ranges = SCENE_CAPABILITY_RANGES.get(scope_key, {})
            for field, value in numbers.items():
                if field in bogus:
                    raise ValidationError(f"{gctx}.numbers.{field} is not a valid {scope} field ({bogus[field]})")
                require(_is_scene_finite_number(value), f"{gctx}.numbers.{field} must be a finite number")
                if field in scope_ranges:
                    low, high = scope_ranges[field]
                    require(low <= value <= high, f"{gctx}.numbers.{field} must be in [{low}, {high}]")
            if scope_key == "animation/" and "intervalMin" in numbers and "intervalMax" in numbers:
                require(numbers["intervalMin"] <= numbers["intervalMax"], f"{gctx}.numbers.intervalMin exceeds intervalMax")
        if "flags" in group:
            flags = group["flags"]
            require(isinstance(flags, dict), f"{gctx}.flags must be an object")
            for field, value in flags.items():
                if field in bogus:
                    raise ValidationError(f"{gctx}.flags.{field} is not a valid {scope} field ({bogus[field]})")
                require(type(value) is bool, f"{gctx}.flags.{field} must be a boolean")
        if "colors" in group:
            colors = group["colors"]
            require(isinstance(colors, dict), f"{gctx}.colors must be an object")
            for field, value in colors.items():
                if field in bogus:
                    raise ValidationError(f"{gctx}.colors.{field} is not a valid {scope} field ({bogus[field]})")
                require(isinstance(value, list) and len(value) == 3 and all(_is_scene_finite_number(c) for c in value),
                        f"{gctx}.colors.{field} must be 3 finite numbers")
                if scope == "twilight" and field == "color":
                    require(all(0 <= c <= 0.2 for c in value), f"{gctx}.colors.color must be in [0, 0.2]")
        if "choices" in group:
            choices = group["choices"]
            require(isinstance(choices, dict), f"{gctx}.choices must be an object")
            for field, value in choices.items():
                if field in bogus:
                    raise ValidationError(f"{gctx}.choices.{field} is not a valid {scope} field ({bogus[field]})")
                require(isinstance(value, str), f"{gctx}.choices.{field} must be a string")
                allowed = SCENE_CAPABILITY_CHOICES.get((scope, field))
                if allowed is not None:
                    require(value in allowed, f"{gctx}.choices.{field} must be one of: {', '.join(sorted(allowed))}")
                elif scope == "skyBody" and field == "planetID":
                    require(ROOM_INTERACTIVE_IDENTIFIER_RE.match(value) is not None,
                            f"{gctx}.choices.planetID is not a valid identifier: {value!r}")


SCENE_VIEW_RANGES = {
    "visibleSkyOffsetEV": (-4, 4), "roomLightingOffsetEV": (-4, 4),
    "contrastOffset": (-0.5, 0.5), "saturationOffset": (-1, 1),
    "viewDirectionOffsetDegrees": (-180, 180), "sunPositionProgressOverride": (0, 1),
    "sunlightIlluminanceLuxOverride": (0, 120000), "sunlightTemperatureKelvinOverride": (2000, 8000),
    "realSkyLatitudeDegrees": (-90, 90), "realSkyLongitudeDegrees": (-180, 180),
    "realSkyTimeOffsetHours": (-12, 12), "milkyWayBrightnessOverride": (0, 2),
    "starBrightnessOverride": (0.25, 2), "starAzimuthOverride": (-180, 180),
    "moonSizeScaleOverride": (1, 3), "moonDrawnDiameterDegreesOverride": (0.5172, 11.844647904853263),
    "moonBrightnessOverride": (0, 2), "moonIlluminationOverride": (0, 1),
    "moonAzimuthOverride": (-180, 180), "moonElevationOverride": (0, 85),
    "milkyWayCenterAzimuthOverride": (-180, 180), "milkyWayCenterElevationOverride": (-90, 90),
    "milkyWayTiltOverride": (-180, 180), "auroraIntensityOverride": (0, 2),
}


def _scene_object(parent: dict, field: str, context: str) -> dict:
    value = parent.get(field, {})
    require(isinstance(value, dict), f"{context}.{field} must be an object")
    return value


def _validate_scene_titles(obj: dict, context: str) -> None:
    for tag, title in _scene_object(obj, "localizations", context).items():
        require_text(title, f"{context}.localizations.{tag}", SCENE_TITLE_MAX)


def _scene_booleans(obj: dict, fields: tuple, context: str) -> None:
    for field in fields:
        if field in obj:
            require(type(obj[field]) is bool, f"{context}.{field} must be a boolean")


def _scene_channel_map(obj: dict, field: str, context: str, low: float, high: float) -> None:
    for key, value in _scene_object(obj, field, context).items():
        require(_is_scene_finite_number(value) and low <= value <= high,
                f"{context}.{field}.{key} must be in [{low}, {high}]")


def _validate_scene_lighting(lighting: dict, context: str) -> None:
    _require_present_ranges(lighting, {"overallBrightnessOffsetEV": (-4, 4)}, context)
    for key, light in _scene_object(lighting, "lightsByID", context).items():
        path = f"{context}.lightsByID.{key}"
        require(isinstance(light, dict), f"{path} must be an object")
        _scene_booleans(light, ("isEnabledOverride",), path)
        _require_present_ranges(light, {"brightnessOffsetEV": (-4, 1)}, path)
        if "colorOverride" in light:
            color = _scene_object(light, "colorOverride", path)
            if color.get("mode") == "temperature":
                require("kelvin" in color and "components" not in color,
                        f"{path}.colorOverride requires kelvin only for temperature")
                _require_present_ranges(color, {"kelvin": (1000, 12000)}, path + ".colorOverride")
            else:
                rgb = color.get("components")
                require(color.get("mode") == "srgb" and "kelvin" not in color
                        and isinstance(rgb, list) and len(rgb) == 3
                        and all(_is_scene_finite_number(v) and 0 <= v <= 1 for v in rgb),
                        f"{path}.colorOverride requires temperature or srgb with 3 components in [0, 1]")


def _validate_scene_sound(sound: dict, context: str) -> None:
    _scene_channel_map(sound, "volumeByID", context, 0, 1)
    # Swift Codable dictionaries keyed by a Role enum encode as alternating keys and values.
    roles = sound.get("masterByRole", [])
    require(isinstance(roles, list) and len(roles) <= 6 and len(roles) % 2 == 0,
            f"{context}.masterByRole must be an array of alternating roles and gains")
    for index in range(0, len(roles), 2):
        role, gain = roles[index:index + 2]
        require(role in ("background", "effect", "music") and _is_scene_finite_number(gain)
                and 0 <= gain <= 1, f"{context}.masterByRole[{index}] needs a role and gain in [0, 1]")


def _validate_scene_animation(animation: dict, context: str) -> None:
    _scene_channel_map(animation, "speedByID", context, 0.25, 2)
    for key, interval in _scene_object(animation, "intervalByID", context).items():
        path = f"{context}.intervalByID.{key}"
        require(isinstance(interval, dict) and {"minimumSeconds", "maximumSeconds"} <= interval.keys(),
                f"{path} requires minimumSeconds and maximumSeconds")
        _require_present_ranges(interval, {"minimumSeconds": (0, 3600), "maximumSeconds": (0, 3600)}, path)
        require(interval["minimumSeconds"] <= interval["maximumSeconds"],
                f"{path}.minimumSeconds exceeds maximumSeconds")


def validate_scene_adjustments(overrides: dict, context: str) -> None:
    """Shared sparse settings. Archive assets and catalog references have separate contracts."""
    _scene_booleans(overrides, ("roomLightsOn", "deskHidden", "viewVideoPlaybackEnabled"), context)
    if "viewAdjustments" in overrides:
        validate_scene_view_adjustments(overrides["viewAdjustments"], context + ".viewAdjustments")
    if "roomCapabilityOverrides" in overrides:
        validate_scene_capability_overrides(overrides["roomCapabilityOverrides"], context + ".roomCapabilityOverrides")
    if "roomLightingAdjustments" in overrides:
        _validate_scene_lighting(_scene_object(overrides, "roomLightingAdjustments", context),
                                 context + ".roomLightingAdjustments")
    for key, state in _scene_object(overrides, "roomInteractiveStates", context).items():
        require(isinstance(state, str), f"{context}.roomInteractiveStates.{key} must be a string")
    for field in ("roomSoundAdjustments", "viewSoundAdjustments", "roomAmbientAnimations"):
        if field not in overrides:
            continue
        path = f"{context}.{field}"
        obj = _scene_object(overrides, field, context)
        for key, value in _scene_object(obj, "isEnabledByID", path).items():
            require(type(value) is bool, f"{path}.isEnabledByID.{key} must be a boolean")
        if field == "roomAmbientAnimations":
            _validate_scene_animation(obj, path)
        else:
            _validate_scene_sound(obj, path)


def validate_scene_view_adjustments(view_adjustments: Any, context: str) -> None:
    require(isinstance(view_adjustments, dict), f"{context} must be an object")
    _require_present_ranges(view_adjustments, SCENE_VIEW_RANGES, context)
    _scene_booleans(view_adjustments, ("sunlightEnabledOverride", "realSkyEnabled", "moonEnabledOverride",
                                      "auroraEnabledOverride"), context)
    for legacy in ("environmentBrightness", "sunlightOffsetEV"):
        if legacy in view_adjustments:
            require(_is_scene_finite_number(view_adjustments[legacy]), f"{context}.{legacy} must be numeric")
    if "realSkyPlaceID" in view_adjustments:
        require(isinstance(view_adjustments["realSkyPlaceID"], str), f"{context}.realSkyPlaceID must be a string")
    if "milkyWayStyleOverride" in view_adjustments:
        require(view_adjustments["milkyWayStyleOverride"] in ("realistic", "vivid"),
                f"{context}.milkyWayStyleOverride must be realistic or vivid")
    for alias, guidance in SCENE_VIEW_BOGUS_ALIASES.items():
        if alias in view_adjustments:
            raise ValidationError(f"{context}.{alias} is not a valid viewAdjustments field ({guidance})")
    if "rain" in view_adjustments:
        validate_scene_rain(view_adjustments["rain"], f"{context}.rain")
    if "droneShow" in view_adjustments:
        validate_scene_drone_show(view_adjustments["droneShow"], f"{context}.droneShow")
    if "capabilityOverrides" in view_adjustments:
        validate_scene_capability_overrides(view_adjustments["capabilityOverrides"], f"{context}.capabilityOverrides")


def validate_room_bindings(
    archive: zipfile.ZipFile,
    infos: dict[str, zipfile.ZipInfo],
    space_path: str,
    scene: str,
) -> None:
    """Resolve every model entity a Room names, as Locus does before import.

    The app decodes each Room's `space.json` into its binding contract and
    loads the Room scene with RealityKit; see room_bindings.py for the shared
    Swift check. Rooms that name no entities are skipped, like the app.
    """
    with tempfile.TemporaryDirectory(prefix="locusplace-bindings-") as directory:
        root = Path(directory)
        model = root / "scene.usdz"
        manifest = root / "space.json"
        for member, target in ((scene, model), (space_path, manifest)):
            with archive.open(infos[member]) as source, target.open("xb") as output:
                shutil.copyfileobj(source, output)
        try:
            room_bindings.check(model, manifest)
        except room_bindings.BindingToolError as error:
            raise ValidationError(str(error)) from error
        except room_bindings.BindingCheckError as error:
            raise ValidationError(
                f"{scene} entity bindings failed: {error}") from error


def package_asset(
    base: str, relative: Any, infos: dict[str, zipfile.ZipInfo], field: str
) -> str:
    require(isinstance(relative, str), f"{base}.{field} must be a path")
    require(relative and not relative.startswith("/") and "\\" not in relative,
            f"{base}.{field} has an unsafe path")
    components = relative.split("/")
    require(all(component not in {"", ".", ".."} for component in components),
            f"{base}.{field} has an unsafe path")
    path = f"{base}/{relative}"
    require(path in infos and not infos[path].is_dir(), f"{base}.{field} is missing: {relative}")
    return path


def decoded_member(
    archive: zipfile.ZipFile,
    info: zipfile.ZipInfo,
    path: str,
) -> dict[str, Any]:
    require(info.file_size <= JSON_BYTES, f"{path} exceeds the JSON byte budget")
    _, data = stream_member(
        archive, info, maximum=JSON_BYTES, capture=JSON_BYTES
    )
    return decode_json(data, path)


def validate(
    path: Path,
    current_app_version: str = "1.0.0",
    *,
    check_bindings: bool = True,
) -> dict[str, Any]:
    """Validate one `.locusplace` archive.

    `check_bindings=False` skips only the RealityKit entity-binding check,
    for callers (check_room.py) that run it themselves.
    """
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), "source is not a regular file")
    require(path.stat().st_size <= ARCHIVE_BYTES, "archive exceeds the byte budget")
    try:
        archive = zipfile.ZipFile(path)
    except zipfile.BadZipFile as error:
        raise ValidationError(f"not a readable ZIP archive: {error}") from error

    with archive:
        entries = archive.infolist()
        require(len(entries) <= ENTRY_COUNT, "archive exceeds the entry budget")
        seen = set()
        infos: dict[str, zipfile.ZipInfo] = {}
        total = 0
        manifest_info = None
        for info in entries:
            require(not is_symlink(info), f"symbolic link is not allowed: {info.filename}")
            value = safe_path(
                info.filename, allow_manifest=True, directory=info.is_dir()
            )
            if not info.is_dir() and value != "locusplace.json":
                extension = PurePosixPath(value).suffix.lower().lstrip(".")
                require(
                    extension not in AUTHORING_SOURCE_EXTENSIONS,
                    f"authoring source files are not allowed in a runtime ZIP: {value}",
                )
            key = collision_key(value)
            require(key not in seen, f"duplicate or colliding ZIP path: {info.filename}")
            seen.add(key)
            if info.is_dir():
                continue
            require(not (info.flag_bits & 0x1), f"encrypted entry is not allowed: {value}")
            require(info.compress_size > 0 or info.file_size == 0,
                    f"suspicious compression ratio: {value}")
            require(
                info.file_size == 0 or info.file_size <= info.compress_size * COMPRESSION_RATIO,
                f"suspicious compression ratio: {value}",
            )
            if value == "locusplace.json":
                manifest_info = info
                require(info.file_size <= MANIFEST_BYTES, "locusplace.json is too large")
            else:
                require(info.file_size <= FILE_BYTES, f"file exceeds byte budget: {value}")
                total += info.file_size
                require(total <= TOTAL_BYTES, "archive exceeds expanded byte budget")
            infos[value] = info

        require(manifest_info is not None, "locusplace.json is missing")
        _, manifest_bytes = stream_member(
            archive, manifest_info, maximum=MANIFEST_BYTES, capture=MANIFEST_BYTES
        )
        manifest = validate_envelope(manifest_bytes, current_app_version)
        declarations = {record["path"]: record for record in manifest["files"]}
        payload_infos = {path: info for path, info in infos.items() if path != "locusplace.json"}
        require(set(payload_infos) == set(declarations),
                "archive files do not exactly match locusplace.json")

        json_cache: dict[str, dict[str, Any]] = {}
        for member_path in sorted(payload_infos):
            info = payload_infos[member_path]
            record = declarations[member_path]
            require(info.file_size == record["byteCount"],
                    f"declared byteCount mismatch: {member_path}")
            capture = JSON_BYTES if member_path.lower().endswith(".json") else 0
            if member_path.lower().endswith(".locusmesh"):
                require(info.file_size <= 32 * 1024 * 1024,
                        member_path + ' exceeds the contact mesh byte budget')
            if capture:
                require(info.file_size <= capture, member_path + ' exceeds the JSON byte budget')
            digest, prefix = stream_member(
                archive, info, maximum=FILE_BYTES, capture=capture
            )
            require(digest == record["sha256"], f"SHA-256 mismatch: {member_path}")
            if capture:
                json_cache[member_path] = decode_json(prefix, member_path)

        return validate_payload(
            archive, payload_infos, manifest, json_cache,
            check_bindings=check_bindings,
        )


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description=__doc__)
    result.add_argument("archive", type=Path)
    result.add_argument(
        "--current-app-version", default="1.0.0",
        help="three-component Locus version used for compatibility checks",
    )
    result.add_argument("--json", action="store_true", help="print a JSON summary")
    return result


def main(argv: list[str] | None = None) -> int:
    arguments = parser().parse_args(argv)
    try:
        summary = validate(arguments.archive, arguments.current_app_version)
    except (OSError, ValidationError) as error:
        print(f"INVALID: {error}", file=sys.stderr)
        return 1
    if arguments.json:
        print(json.dumps(summary, indent=2, sort_keys=True))
    else:
        scene_count = summary.get("scenes", 0)
        scene_suffix = f", {scene_count} Scene" if scene_count else ""
        print(
            "VALID "
            f"{summary['packageID']}@{summary['contentVersion']} "
            f"({summary['views']} View, {summary['rooms']} Room, "
            f"{summary['experiences']} Experience{scene_suffix})"
        )
        for warning in summary["warnings"]:
            print("WARNING: " + warning, file=sys.stderr)
        if summary["externalReferences"]:
            print(
                "NOTE: references resolved by the installed catalog: "
                + ", ".join(summary["externalReferences"])
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
