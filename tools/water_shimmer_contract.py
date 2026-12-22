"""Package v2 validation contract for `destination.waterShimmer` (`locus.view.water.shimmer.v1`).

Compatible with system /usr/bin/python3 (3.9+).
"""

import math

CAPABILITY = "locus.view.water.shimmer.v1"
MINIMUM_APP = (1, 7, 1)
MOTION_CAPABILITY = "locus.view.water.shimmer.motion.v1"
MOTION_MINIMUM_APP = (2, 0, 2)
MOTION_KEYS = {"version", "mask", "flowMap", "flowSpeed", "flowStrength", "glitterStrength"}

ALLOWED_KEYS = {
    "version",
    "mask",
    "flowMap",
    "altitudeMeters",
    "windMetersPerSecond",
    "windTowardDegrees",
    "swellScaleMeters",
    "chopScaleMeters",
    "swellStrength",
    "glitterStrength",
    "lagoonStrength",
    "surfStrength",
    "flowStrength",
    "flowSpeed",
}


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _check_range(value, lo, hi, require, field):
    require(_is_number(value) and lo <= value <= hi, f"{field} must be a finite number in [{lo}, {hi}]")


def validate_definition(value, require, field="waterShimmer"):
    require(isinstance(value, dict), f"{field} must be an object")
    motion = value.get("version") == 2
    unknown = sorted(set(value.keys()) - (MOTION_KEYS if motion else ALLOWED_KEYS))
    require(not unknown, f"{field} has unknown fields: {', '.join(unknown)}")
    require(type(value.get("version")) is int and value["version"] in (1, 2), f"{field}.version must be 1 or 2")

    mask = value.get("mask")
    require(isinstance(mask, str) and bool(mask), f"{field}.mask must be a non-empty relative path")
    require(mask.lower().endswith(".png"), f"{field}.mask must be a .png file")

    if motion:
        require("flowMap" in value and value["flowMap"] != mask, f"{field} needs a separate motion flowMap")
    if "flowMap" in value:
        flow_map = value["flowMap"]
        require(isinstance(flow_map, str) and bool(flow_map), f"{field}.flowMap must be a non-empty relative path")
        require(flow_map.lower().endswith(".png"), f"{field}.flowMap must be a .png file")

    ranges = (
        ("altitudeMeters", 50, 12000),
        ("windMetersPerSecond", 0, 40),
        ("windTowardDegrees", -180, 180),
        ("swellScaleMeters", 40, 2000),
        ("chopScaleMeters", 12, 400),
        ("swellStrength", 0, 3.0),
        ("glitterStrength", 0, 3.0),
        ("lagoonStrength", 0, 3.0),
        ("surfStrength", 0, 3.0),
        ("flowStrength", 0, 3.0),
        ("flowSpeed", 0, 5.0),
    )
    for key, lo, hi in ranges:
        if key in value:
            _check_range(value[key], lo, hi, require, f"{field}.{key}")


def validate_destination(destination, require, field="waterShimmer"):
    validate_definition(destination["waterShimmer"], require, field)
