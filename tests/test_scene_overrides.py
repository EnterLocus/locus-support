"""Focused tests for Scene 2.0 sparse overrides schema and CLI pack/validate."""

from __future__ import annotations

import json, struct, subprocess, sys, tempfile, unittest, zipfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = ROOT / "schemas/locusplace-scene-v1.schema.json"
PACK_CLI, VALIDATE_CLI = ROOT / "tools/pack_locusplace.py", ROOT / "tools/validate_locusplace.py"
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "examples/locusplace")]

import build_examples, validate_locusplace  # noqa: E401, E402

try:
    import jsonschema  # type: ignore
except ImportError:  # pragma: no cover
    jsonschema = None


def make_scene(overrides: dict[str, Any] | None = None, **extra: Any) -> dict[str, Any]:
    doc: dict[str, Any] = {
        "formatVersion": 1, "id": "scene.test-overrides", "title": "Test Scene Overrides",
        "provenance": "provenance.json", "roomID": "space.example-room",
        "viewID": "destination.example-view", "dayCycleMode": "fixed", "fixedHour": 21.5, **extra,
    }
    if overrides is not None:
        doc["overrides"] = overrides
    return doc


def write_editable_scene(src: Path, scene: dict[str, Any]) -> None:
    sid, sdir = scene["id"], src / "catalog/scenes" / scene["id"]
    sdir.mkdir(parents=True, exist_ok=True)
    (sdir / "provenance.json").write_text(json.dumps(build_examples.PROVENANCE), encoding="utf-8")
    (sdir / "scene.json").write_text(json.dumps(scene), encoding="utf-8")
    (src / "locusplace.json").write_text(json.dumps({
        "formatVersion": 1, "packageID": f"place.{sid}", "contentVersion": "1.0.0", "minimumAppVersion": "1.6.3",
        "contents": {"destinationIDs": [], "spaceIDs": [], "experienceIDs": [], "sceneIDs": [sid]},
    }), encoding="utf-8")


def write_raw_archive(out_zip: Path, scene: dict[str, Any], minimum: str = "1.6.3") -> None:
    sid, base = scene["id"], f"catalog/scenes/{scene['id']}"
    build_examples.build_archive(
        out_zip, package_id=f"place.{sid}", destination_ids=[], space_ids=[], experience_ids=[],
        scene_ids=[sid], minimum_app_version=minimum, payload={
            f"{base}/scene.json": build_examples.json_bytes(scene),
            f"{base}/provenance.json": build_examples.json_bytes(build_examples.PROVENANCE),
        },
    )


def run_cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, *args], capture_output=True, text=True, check=False)


class UnderwaterPackageTests(unittest.TestCase):
    motion = json.loads((ROOT / "schemas/flexible-motion-v1.schema.json").read_text())
    interior = json.loads((ROOT / "schemas/room-underwater-interior-v1.schema.json").read_text())

    @unittest.skipUnless(jsonschema, "requires jsonschema")
    def test_field_schemas(self):
        for schema in (self.motion, self.interior):
            jsonschema.Draft202012Validator.check_schema(schema)
            for example in schema["examples"]:
                jsonschema.validate(example, schema)
        room = jsonschema.Draft202012Validator(self.motion).evolve(schema=self.motion["$defs"]["room"])
        example = dict(self.motion["examples"][0])
        del example["spanMeters"]
        self.assertFalse(room.is_valid(example))
        example["underwater"] = dict(example["underwater"], roomInfluence=0)
        room.validate(example)
        self.assertFalse(room.is_valid(dict(example, spanMeters=[8, 8])))
        for invalid in ({"dry": 1}, {"dry": True, "boxes": []}, {"boxes": []}):
            self.assertFalse(jsonschema.Draft202012Validator(self.interior).is_valid(invalid))

    def validate_pair(self, mesh, interior, minimum="2.0.2"):
        payload = build_examples.destination_payload()
        payload.update(build_examples.room_payload())
        base = "catalog/destinations/destination.example-view/"
        motion = self.motion["examples"][0]
        if mesh is not None:
            payload[base + motion["path"]] = mesh
        for path, key, value in ((base + "destination.json", "flexibleMotion", motion),
                                 ("catalog/spaces/space.example-room/space.json", "underwaterInterior", interior)):
            doc = json.loads(payload[path])
            doc[key] = value
            payload[path] = build_examples.json_bytes(doc)
        with tempfile.TemporaryDirectory() as tmp:
            arc = Path(tmp) / "pair.locusplace"
            build_examples.build_archive(arc, package_id="place.underwater-example",
                destination_ids=["destination.example-view"], space_ids=["space.example-room"],
                experience_ids=[], minimum_app_version=minimum, payload=payload)
            return validate_locusplace.validate(arc, "2.0.2", check_bindings=False)

    def test_lfm_and_room_volume(self):
        mesh = struct.pack("<4s7I", b"LFM1", 1, 0, 0, 3, 3, 1, 0)
        for x, z in ((0, 0), (0, 1), (1, 0)):
            mesh += struct.pack("<24f", x, 14, z, 0, 0, 1, 0, 1, *([0] * 16))
        mesh += struct.pack("<3I", 0, 1, 2)
        air = self.interior["examples"][1]
        self.assertEqual(self.validate_pair(mesh, air)["rooms"], 1)
        for data in (None, mesh[:-1], mesh + b"x"):
            with self.assertRaises(validate_locusplace.ValidationError):
                self.validate_pair(data, air)
        with self.assertRaisesRegex(validate_locusplace.ValidationError, "underwaterInterior"):
            self.validate_pair(mesh, air, "2.0.1")
        with self.assertRaisesRegex(validate_locusplace.ValidationError, "10 cm"):
            self.validate_pair(mesh, {"dry": True, "boxes": [{"minMeters": [0, 0, 0], "maxMeters": [2, 0, 2]}]})


class SceneOverridesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        cls.validator = None
        if jsonschema is not None:
            jsonschema.Draft202012Validator.check_schema(cls.schema)
            cls.validator = jsonschema.Draft202012Validator(cls.schema)

    def _validate(self, scene: dict[str, Any]) -> dict[str, Any]:
        with tempfile.TemporaryDirectory() as tmp:
            arc = Path(tmp) / "scene.locusplace"
            write_raw_archive(arc, scene)
            return validate_locusplace.validate(arc, "2.0.0", check_bindings=False)

    def check_accept(self, scene: dict[str, Any]) -> None:
        if self.validator is not None:
            self.validator.validate(scene)
        self.assertEqual(self._validate(scene)["scenes"], 1)

    def check_reject(self, scene: dict[str, Any], needle: str) -> None:
        if self.validator is not None:
            with self.assertRaises(jsonschema.ValidationError):
                self.validator.validate(scene)
        with self.assertRaises(validate_locusplace.ValidationError) as ctx:
            self._validate(scene)
        self.assertIn(needle, str(ctx.exception))

    def test_underwater_overrides(self):
        water = {"numbers": {"visibility": 8}}
        air = {"flags": {"dry": False}}
        scene = make_scene({
            "roomCapabilityOverrides": {"groups": {"underwaterInterior": air}},
            "viewAdjustments": {"capabilityOverrides": {"groups": {"underwater": water}}},
        })
        if self.validator is not None:
            self.validator.validate(scene)
        with tempfile.TemporaryDirectory() as tmp:
            for minimum in ("2.0.1", "2.0.2"):
                arc = Path(tmp) / (minimum + ".locusplace")
                write_raw_archive(arc, scene, minimum)
                if minimum == "2.0.1":
                    with self.assertRaisesRegex(validate_locusplace.ValidationError, "underwaterInterior"):
                        validate_locusplace.validate(arc, "2.0.2", check_bindings=False)
                else:
                    self.assertEqual(validate_locusplace.validate(arc, "2.0.2", check_bindings=False)["scenes"], 1)
        self.check_reject(make_scene({"roomCapabilityOverrides": {"groups": {"underwater": water}}}), "requires View")
        self.check_reject(make_scene({"viewAdjustments": {"capabilityOverrides": {
            "groups": {"underwaterInterior": air}}}}), "requires Room")
        for value in (7.9, 25.1, True):
            water["numbers"]["visibility"] = value
            self.check_reject(make_scene({"viewAdjustments": scene["overrides"]["viewAdjustments"]}), "visibility")

    def test_scene_programs_require_a_bundled_show(self):
        # The selector is legal JSON. The package validator checks the referenced show.
        for override, needle in (
            ({"viewAdjustments": {"droneShow": {"showID": "scene"}}}, "showID"),
            ({"viewAdjustments": {"capabilityOverrides": {"groups": {
                "fireworks": {"choices": {"program": "scene"}}}}}}, "fireworks"),
        ):
            scene = make_scene(override)
            if self.validator is not None:
                self.validator.validate(scene)
            with self.assertRaisesRegex(validate_locusplace.ValidationError, needle + ".*requires a bundled"):
                self._validate(scene)

    def test_scene_lighting_audio_and_animation_contract(self):
        self.check_accept(make_scene({
            "viewAdjustments": {"visibleSkyOffsetEV": -4, "sunPositionProgressOverride": 0.1,
                                "environmentBrightness": 1, "sunlightOffsetEV": 0},
            "viewSoundAdjustments": {"masterByRole": ["background", 0.5, "effect", 1, "music", 0]},
            "roomSoundAdjustments": {"volumeByID": {"rain": 0.4}, "isEnabledByID": {"rain": True}},
            "roomLightingAdjustments": {"lightsByID": {
                "desk": {"brightnessOffsetEV": 1, "colorOverride": {"mode": "temperature", "kelvin": 2400}},
                "rim": {"colorOverride": {"mode": "srgb", "components": [1, 0.5, 0]}}}},
            "roomAmbientAnimations": {"speedByID": {"fan": 0.25}, "intervalByID": {
                "fan": {"minimumSeconds": 0, "maximumSeconds": 0}}},
        }))
        for override, needle in (
            ({"droneShow": {"enabled": True}}, "viewAdjustments"),
            ({"viewAdjustments": {"droneShow": {"trackSHA256": "a" * 64}}}, "catalog-only"),
            ({"viewAdjustments": {"capabilityOverrides": {"groups": {
                "twilight": {"colors": {"color": [0, 0, 0.3]}}}}}}, "colors.color"),
            ({"viewAdjustments": {"contrastOffset": True}}, "contrastOffset"),
            ({"viewAdjustments": {"realSkyEnabled": 1}}, "realSkyEnabled"),
            ({"viewAdjustments": {"milkyWayStyleOverride": "bright"}}, "milkyWayStyleOverride"),
            ({"viewSoundAdjustments": {"masterByRole": {"music": 0.5}}}, "masterByRole"),
            ({"roomSoundAdjustments": {"masterByRole": ["music"]}}, "masterByRole"),
            ({"roomSoundAdjustments": {"volumeByID": {"rain": 2}}}, "volumeByID"),
            ({"roomAmbientAnimations": {"speedByID": {"fan": 0}}}, "speedByID"),
            ({"roomAmbientAnimations": {"intervalByID": {"fan": {"minimumSeconds": 1}}}}, "maximumSeconds"),
            ({"roomLightingAdjustments": {"lightsByID": {"lamp": {
                "colorOverride": {"mode": "srgb", "components": [0, 1]}}}}}, "colorOverride"),
            ({"roomLightingAdjustments": {"lightsByID": {"lamp": {
                "colorOverride": {"mode": "temperature", "kelvin": 2400, "components": [1, 0, 0]}}}}}, "kelvin"),
            ({"roomCapabilityOverrides": {"groups": {"water/pool": {"numbers": {"foam": 5}}}}}, "foam"),
            ({"roomCapabilityOverrides": {"groups": {"animation/fan": {"numbers": {"speed": 3}}}}}, "speed"),
            ({"deskHidden": "false"}, "deskHidden"),
            ({"roomMusicOverride": {"mode": "track"}}, "trackID"),
        ):
            with self.subTest(override=override):
                self.check_reject(make_scene(override), needle)
        self.check_reject(make_scene(droneShow={"enabled": True}), "droneShow")
        with self.assertRaisesRegex(validate_locusplace.ValidationError, "minimumSeconds"):
            self._validate(make_scene({"roomAmbientAnimations": {"intervalByID": {
                "fan": {"minimumSeconds": 3, "maximumSeconds": 1}}}}))

    def test_existing_examples_remain_valid(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            build_examples.build_examples(Path(tmp))
            scene_zip = Path(tmp) / "scene-only.locusplace"
            self.assertEqual(run_cli(str(VALIDATE_CLI), "--current-app-version", "2.0.0", str(scene_zip)).returncode, 0)
            if self.validator is None:
                self.skipTest("jsonschema not installed")
            with zipfile.ZipFile(scene_zip) as zf:
                self.validator.validate(json.loads(zf.read("catalog/scenes/scene.example-evening/scene.json")))
        decor = ROOT / "examples/locusplace/decor-lights-scene/src/catalog/scenes/scene.example-lantern-night/scene.json"
        if decor.is_file():
            self.validator.validate(json.loads(decor.read_text(encoding="utf-8")))

    def test_cli_pack_and_validate_positive_and_forward_compat(self) -> None:
        scene = make_scene({
            "futureOverride": {"v": 1}, "roomLightsOn": True,
            "roomCapabilityOverrides": {"groups": {"flowingWater/0": {"numbers": {"whiteness": 0.5}}}},
            "viewAdjustments": {
                "viewDirectionOffsetDegrees": -15, "sunlightTemperatureKelvinOverride": 2600, "futureField": "ok",
                "rain": {"level": "storm", "snow": "off", "soundStyle": "roof", "soundVolume": 0.5, "futureRain": True,
                         "lightning": {"enabled": True, "frequency": 0.6, "distanceKilometers": 2.0, "flashBrightness": 0.8}},
                "droneShow": {"enabled": True, "showID": "living-earth", "brightness": 1.0,
                              "repeatMode": "interval", "repeatIntervalMinutes": 10, "musicEnabled": False,
                              "placement": {"azimuthDegrees": 10, "headingDegrees": 0, "distanceMeters": 300,
                                            "altitudeOffsetMeters": 20, "stageMode": "sky", "anchorMeters": [0, 10, -20], "worldScale": 1.0}},
                "capabilityOverrides": {"groups": {
                    "fireworks": {"flags": {"enabled": True, "musicEnabled": False},
                                  "choices": {"program": "golden-cascade", "repeatMode": "loop"},
                                  "numbers": {"sound": 0.7, "distance": 450, "repeatIntervalMinutes": 5, "intervalScale": 1.0,
                                              "brightness": 0.8, "direction": 0, "height": -5}},
                    "meteors": {"flags": {"enabled": True}, "numbers": {"interval": 7, "brightness": 1.2}},
                    "cloudSea": {"flags": {"visible": True, "enabled": True, "baseDeck": False},
                                 "numbers": {"wind": 10, "direction": 45, "altitude": -22, "coverage": 0.7,
                                             "opacity": 0.9, "horizonReach": 8, "detail": 1.1, "futureField": 2}},
                    "mist": {"flags": {"enabled": True},
                             "numbers": {"density": 0.3, "sunScattering": 0.5, "startDistance": 50, "heightFalloff": 200}},
                    "skyBody": {"choices": {"mode": "planet", "planetID": "destination.saturn-from-space"},
                                "numbers": {"azimuth": 15, "elevation": 20, "brightness": 1.0, "flowSpeed": 1.0, "doppler": 0.1,
                                            "glow": 0.3, "flares": 1.0, "roll": 0, "driftSpeed": 0.04, "size": 12,
                                            "rotationSpeed": 1.0, "sunAzimuth": -30, "sunElevation": 10}},
                    "sunCycle": {"choices": {"horizon": "terrainRidge"}, "numbers": {
                        "latitude": 69, "season": 0,
                        "direction": 100.5, "sunElevation": 9.2, "dayPhaseElevation": 1.8,
                        "goldenHour": 1.35, "haze": 0.48, "discSize": 2.6, "discIntensity": 2.2,
                    }},
                    "eclipse": {
                        "choices": {"kind": "lunar", "playbackMode": "cinematic"},
                        "flags": {"isPlaying": True},
                        "numbers": {"timelineVersion": 2, "progress": 0, "durationSeconds": 300, "anchorHour": 0, "danjon": 3.2},
                    },
                    "futureGroup": {"numbers": {"x": 1}, "flags": {"on": True}},
                }},
            },
        }, futureTopLevel=True)
        if self.validator is not None:
            self.validator.validate(scene)
        with tempfile.TemporaryDirectory() as tmp:
            src, out = Path(tmp) / "src", Path(tmp) / "ok.locusplace"
            write_editable_scene(src, scene)
            packed = run_cli(str(PACK_CLI), "--current-app-version", "2.0.0", str(src), str(out))
            self.assertEqual(packed.returncode, 0, packed.stderr)
            checked = run_cli(str(VALIDATE_CLI), "--current-app-version", "2.0.0", "--json", str(out))
            self.assertEqual(checked.returncode, 0, checked.stderr)
            self.assertEqual(json.loads(checked.stdout)["scenes"], 1)

    def test_cli_pack_and_validate_negative(self) -> None:
        bad = make_scene({"viewAdjustments": {"capabilityOverrides": {"groups": {"cloudSea": {"numbers": {"altitudeMeters": -22}}}}}})
        with tempfile.TemporaryDirectory() as tmp:
            src, out, raw = Path(tmp) / "src", Path(tmp) / "bad.locusplace", Path(tmp) / "raw.locusplace"
            write_editable_scene(src, bad)
            packed = run_cli(str(PACK_CLI), "--current-app-version", "2.0.0", str(src), str(out))
            self.assertNotEqual(packed.returncode, 0)
            self.assertIn("numbers.altitude", packed.stderr)
            self.assertFalse(out.exists())
            write_raw_archive(raw, bad)
            checked = run_cli(str(VALIDATE_CLI), "--current-app-version", "2.0.0", str(raw))
            self.assertEqual(checked.returncode, 1)
            self.assertIn("altitudeMeters", checked.stderr)

    def test_rain_drone_capability_rules_and_bogus_aliases(self) -> None:
        for style in ("gentle", "glass", "roof"):
            self.check_accept(make_scene({"viewAdjustments": {"rain": {"level": "light", "soundStyle": style}}}))
        self.check_accept(make_scene({"viewAdjustments": {"rain": {"level": "off", "snow": "blizzard"}}}))
        for mode in ("once", "loop", "interval"):
            self.check_accept(make_scene({"viewAdjustments": {"droneShow": {"enabled": True, "repeatMode": mode}}}))
        grp = lambda name, body: {"capabilityOverrides": {"groups": {name: body}}}
        for view_adj, needle in (
            ({"rain": {"level": "light", "snow": "light"}}, "mutually exclusive"),
            ({"rain": {"soundStyle": "auto"}}, "gentle, glass, roof"),
            ({"rain": {"lightning": "vivid"}}, "lightning must be an object"),
            ({"rain": {"lightning": {"distanceKilometers": 0.2}}}, "distanceKilometers"),
            ({"droneShow": {"placement": "horizon"}}, "placement must be an object"),
            ({"droneShow": {"repeatMode": "repeat"}}, "once, loop, interval"),
            ({"droneShow": {"brightness": 2.0}}, "brightness"),
            ({"droneShow": {"placement": {"distanceMeters": 10}}}, "distanceMeters"),
            ({"droneShow": {"placement": {"anchorMeters": [0, 1]}}}, "anchorMeters"),
            ({"exposureOffsetEV": 0.5}, "exposureOffsetEV"),
            (grp("nightSky", {"flags": {"starsVisible": True}}), "nightSky"),
            (grp("cloudSea", {"numbers": {"altitudeMeters": -20}}), "numbers.altitude"),
            (grp("cloudSea", {"numbers": {"reach": 8}}), "numbers.horizonReach"),
            (grp("cloudSea", {"flags": {"solidLayer": True}}), "obsolete"),
            (grp("eclipse", {"flags": {"enabled": True}}), "choices.kind"),
            (grp("eclipse", {"choices": {"kind": "annular"}}), "kind"),
            (grp("eclipse", {"numbers": {"danjon": 5}}), "danjon"),
            (grp("sunCycle", {"numbers": {"latitude": 95}}), "latitude"),
            (grp("sunCycle", {"numbers": {"season": 400}}), "season"),
            (grp("cloudSea", {"numbers": {"opacity": 0.1}}), "opacity"),
            (grp("mist", {"flags": {"visible": True}}), "flags.enabled"),
            (grp("mist", {"numbers": {"distance": 50}}), "numbers.startDistance"),
            (grp("mist", {"numbers": {"heightFalloff": 0.5}}), "heightFalloff"),
            (grp("skyBody", {"flags": {"visible": True}}), "choices.mode"),
            (grp("skyBody", {"numbers": {"azimuthDegrees": 10}}), "numbers.azimuth"),
            (grp("skyBody", {"numbers": {"angularDiameterDegrees": 12}}), "numbers.size"),
            (grp("skyBody", {"choices": {"mode": "comet"}}), "mode"),
            (grp("skyBody", {"numbers": {"size": 30}}), "size"),
            (grp("fireworks", {"choices": {"program": "grand-finale"}}), "program"),
            (grp("fireworks", {"choices": {"repeatMode": "repeat"}}), "repeatMode"),
            (grp("fireworks", {"numbers": {"distanceMeters": 300}}), "numbers.distance"),
            (grp("meteors", {"numbers": {"meanIntervalMinutes": 5}}), "numbers.interval"),
            (grp("meteors", {"numbers": {"interval": 90}}), "interval"),
            ({"rain": None}, "rain must be an object"),
            ({"rain": {"lightning": None}}, "lightning must be an object"),
            ({"rain": {"soundVolume": None}}, "soundVolume"),
            ({"rain": {"soundVolume": 10**400}}, "soundVolume"),
            ({"droneShow": {"placement": None}}, "placement must be an object"),
            ({"droneShow": {"placement": {"anchorMeters": [10**400, 0, 0]}}}, "anchorMeters"),
            ({"capabilityOverrides": {"groups": None}}, "groups must be an object"),
            (grp("cloudSea", {"numbers": None}), "numbers must be an object"),
            (grp("cloudSea", {"numbers": {"altitude": 10**400}}), "altitude"),
        ):
            with self.subTest(view_adj=view_adj):
                self.check_reject(make_scene({"viewAdjustments": view_adj}), needle)
        self.check_reject(make_scene({"viewAdjustments": None}), "viewAdjustments must be an object")
        self.check_accept(make_scene({"viewAdjustments": grp("futureGroup", {"numbers": {"big": 10**400}})}))


if __name__ == "__main__":
    unittest.main()
