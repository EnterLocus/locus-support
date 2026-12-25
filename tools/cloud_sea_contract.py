"""Package v2 validation contract for `destination.cloudSea` (`locus.view.cloud-sea.v1`).

Compatible with system /usr/bin/python3 (3.9+).
"""

import math

CAPABILITY = "locus.view.cloud-sea.v1"
MINIMUM_APP = (1, 6, 3)

ALLOWED_KEYS = {
    "version",
    "altitudeMeters",
    "reliefMeters",
    "shellHeightMeters",
    "shellCount",
    "windMetersPerSecond",
    "windTowardDegrees",
    "macroTileMeters",
    "detailTileMeters",
    "opacity",
    "coverage",
    "cumulus",
    "baseDeck",
    "silverLining",
    "selfShadow",
    "exposure",
    "cloudTint",
    "contact",
    "light",
}

CONTACT_KEYS = {"path", "sizeMeters", "centerMeters", "heightRangeMeters"}
LIGHT_KEYS = {"follow", "azimuthDegrees", "elevationDegrees", "color", "skyZenith", "skyHorizon", "valleyTint", "night"}


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _check_range(value, lo, hi, require, field):
    require(_is_number(value) and lo <= value <= hi, f"{field} must be a finite number in [{lo}, {hi}]")


def _check_rgb(value, require, field):
    require(
        isinstance(value, list) and len(value) == 3 and all(_is_number(c) and 0 <= c <= 2 for c in value),
        f"{field} must be [r, g, b] with values in [0, 2]",
    )


def validate_definition(value, require, field="cloudSea"):
    require(isinstance(value, dict), f"{field} must be an object")
    unknown = sorted(set(value.keys()) - ALLOWED_KEYS)
    require(not unknown, f"{field} has unknown fields: {', '.join(unknown)}")
    require(value.get("version") == 1, f"{field}.version must be 1")
    _check_range(value.get("altitudeMeters"), -250, 250, require, f"{field}.altitudeMeters")
    _check_range(value.get("reliefMeters"), 2, 80, require, f"{field}.reliefMeters")
    if "shellHeightMeters" in value:
        _check_range(value["shellHeightMeters"], 0, 30, require, f"{field}.shellHeightMeters")
    if "shellCount" in value:
        sc = value["shellCount"]
        require(isinstance(sc, int) and not isinstance(sc, bool) and 0 <= sc <= 6,
                f"{field}.shellCount must be an integer in [0, 6]")
    _check_range(value.get("windMetersPerSecond"), 0, 40, require, f"{field}.windMetersPerSecond")
    _check_range(value.get("windTowardDegrees"), -180, 180, require, f"{field}.windTowardDegrees")
    if "macroTileMeters" in value:
        _check_range(value["macroTileMeters"], 80, 1200, require, f"{field}.macroTileMeters")
    if "detailTileMeters" in value:
        _check_range(value["detailTileMeters"], 20, 400, require, f"{field}.detailTileMeters")
    if "opacity" in value:
        _check_range(value["opacity"], 0.2, 1.0, require, f"{field}.opacity")
    if "coverage" in value:
        _check_range(value["coverage"], 0.0, 1.0, require, f"{field}.coverage")
    if "cumulus" in value:
        towers = value["cumulus"]
        require(isinstance(towers, dict) and set(towers) == {"growthProgress", "growthSpeed"},
                f"{field}.cumulus requires growthProgress and growthSpeed")
        _check_range(towers["growthProgress"], 0, 1, require, f"{field}.cumulus.growthProgress")
        _check_range(towers["growthSpeed"], 0, 10, require, f"{field}.cumulus.growthSpeed")
    if "baseDeck" in value:
        require(isinstance(value["baseDeck"], bool), f"{field}.baseDeck must be a boolean")
    if "silverLining" in value:
        _check_range(value["silverLining"], 0, 3.0, require, f"{field}.silverLining")
    if "selfShadow" in value:
        _check_range(value["selfShadow"], 0, 3.0, require, f"{field}.selfShadow")
    if "exposure" in value:
        _check_range(value["exposure"], 0.3, 3.0, require, f"{field}.exposure")
    if "cloudTint" in value:
        _check_rgb(value["cloudTint"], require, f"{field}.cloudTint")

    if "contact" in value:
        contact = value["contact"]
        require(isinstance(contact, dict), f"{field}.contact must be an object")
        require(set(contact.keys()) == CONTACT_KEYS, f"{field}.contact must have exact keys {sorted(CONTACT_KEYS)}")
        require(isinstance(contact["path"], str) and bool(contact["path"]), f"{field}.contact.path must be non-empty")
        for key, lo, hi in (("sizeMeters", 8, 4000), ("centerMeters", -4000, 4000), ("heightRangeMeters", -200, 200)):
            arr = contact[key]
            require(
                isinstance(arr, list) and len(arr) == 2 and all(_is_number(v) and lo <= v <= hi for v in arr),
                f"{field}.contact.{key} must be 2 numbers in [{lo}, {hi}]",
            )
        require(contact["heightRangeMeters"][1] > contact["heightRangeMeters"][0],
                f"{field}.contact.heightRangeMeters[1] must exceed [0]")

    if "light" in value:
        light = value["light"]
        require(isinstance(light, dict), f"{field}.light must be an object")
        bad = sorted(set(light.keys()) - LIGHT_KEYS)
        require(not bad, f"{field}.light has unknown fields: {', '.join(bad)}")
        if "follow" in light:
            require(light["follow"] in ("none", "sun", "moon"), f"{field}.light.follow must be none, sun, or moon")
        if "azimuthDegrees" in light:
            _check_range(light["azimuthDegrees"], -180, 180, require, f"{field}.light.azimuthDegrees")
        if "elevationDegrees" in light:
            _check_range(light["elevationDegrees"], -90, 90, require, f"{field}.light.elevationDegrees")
        if "night" in light:
            _check_range(light["night"], 0, 1, require, f"{field}.light.night")
        for rgb_key in ("color", "skyZenith", "skyHorizon", "valleyTint"):
            if rgb_key in light:
                _check_rgb(light[rgb_key], require, f"{field}.light.{rgb_key}")


def validate_destination(destination, require, field="cloudSea"):
    require(destination.get("water") is None, f"{field} cannot coexist with water")
    require(destination.get("shore") is None, f"{field} cannot coexist with shore")
    require((destination.get("midground") or {}).get("water") is None, f"{field} cannot coexist with midground.water")
    require(destination.get("clouds") is None, f"{field} cannot coexist with painted clouds")
    for profile in ("celestial", "nearOrbit", "blackHole"):
        require(destination.get(profile) is None, f"{field} cannot coexist with {profile}")
    validate_definition(destination["cloudSea"], require, field)
