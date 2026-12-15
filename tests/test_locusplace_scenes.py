"""Tests for .locusplace v1 Scene packaging, validation, schema, and examples."""

from __future__ import annotations

import json
import math
import struct
import sys
import tempfile
import unittest
import wave
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "examples/locusplace"))

import build_examples  # noqa: E402
import pack_locusplace  # noqa: E402
import validate_locusplace  # noqa: E402


def write_wav(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(44100)
        frames = bytearray()
        for i in range(4410):
            sample = int(4000 * math.sin(2 * math.pi * 440 * i / 44100.0))
            frames.extend(struct.pack("<h", sample))
        wf.writeframes(bytes(frames))


class LocusPlaceSceneTests(unittest.TestCase):
    def test_example_builder_includes_valid_scene_only_archive(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            outputs = build_examples.build_examples(Path(tmp))
            names = [p.name for p in outputs]
            self.assertIn("scene-only.locusplace", names)
            scene_zip = Path(tmp) / "scene-only.locusplace"
            summary = validate_locusplace.validate(scene_zip, "1.6.3", check_bindings=False)
            self.assertEqual(summary["scenes"], 1)
            self.assertEqual(summary["views"], 0)
            self.assertEqual(summary["rooms"], 0)
            self.assertEqual(
                summary["externalReferences"],
                ["destination.example-view", "space.example-room"],
            )

    def test_scene_requires_minimum_app_version_1_6_3(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            build_examples.build_examples(Path(tmp))
            scene_zip = Path(tmp) / "scene-only.locusplace"
            with self.assertRaises(validate_locusplace.ValidationError):
                validate_locusplace.validate(scene_zip, "1.6.2", check_bindings=False)

    def test_pack_and_validate_scene_with_custom_audio(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "editable"
            scene_dir = src / "catalog/scenes/scene.custom-music"
            scene_dir.mkdir(parents=True)
            write_wav(scene_dir / "audio/ambient.wav")
            (scene_dir / "provenance.json").write_text(
                json.dumps(build_examples.PROVENANCE, indent=2), encoding="utf-8"
            )
            (scene_dir / "scene.json").write_text(
                json.dumps(
                    {
                        "formatVersion": 1,
                        "id": "scene.custom-music",
                        "title": "Custom Audio Scene",
                        "provenance": "provenance.json",
                        "viewID": "destination.example-view",
                        "overrides": {
                            "roomMusicOverride": {
                                "mode": "custom",
                                "title": "Ambient Chime",
                                "gain": 0.4,
                                "path": "audio/ambient.wav",
                            }
                        },
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )
            (src / "locusplace.json").write_text(
                json.dumps(
                    {
                        "formatVersion": 1,
                        "packageID": "place.custom-music-scene",
                        "contentVersion": "1.0.0",
                        "minimumAppVersion": "1.6.3",
                        "contents": {
                            "destinationIDs": [],
                            "spaceIDs": [],
                            "experienceIDs": [],
                            "sceneIDs": ["scene.custom-music"],
                        },
                        "files": [],
                        "contentHash": "0" * 64,
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )
            out_zip = root / "custom-music.locusplace"
            pack_locusplace.pack(src, out_zip, current_app_version="1.6.3")
            summary = validate_locusplace.validate(out_zip, "1.6.3", check_bindings=False)
            self.assertEqual(summary["scenes"], 1)
            with zipfile.ZipFile(out_zip, "r") as zf:
                self.assertIn("catalog/scenes/scene.custom-music/audio/ambient.wav", zf.namelist())

    def test_scene_schema_exists_and_declares_core_fields(self) -> None:
        schema = json.loads((ROOT / "schemas/locusplace-scene-v1.schema.json").read_text(encoding="utf-8"))
        self.assertEqual(schema["$id"], "https://enterlocus.com/schemas/locusplace-scene-v1.schema.json")
        self.assertIn("viewID", schema["required"])
        self.assertIn("overrides", schema["properties"])
        self.assertIn("droneShow", schema["properties"])
        self.assertIn("fireworks", schema["properties"])
        envelope = json.loads((ROOT / "schemas/locusplace-v1.schema.json").read_text(encoding="utf-8"))
        self.assertIn("sceneIDs", envelope["properties"]["contents"]["properties"])

    def test_pack_and_validate_scene_with_bundled_ldsh_and_m4a(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "editable"
            scene_dir = src / "catalog/scenes/scene.ai-night"
            scene_dir.mkdir(parents=True)
            (scene_dir / "show.ldsh").write_bytes(b"LDSH" + b"\x00" * 124)
            (scene_dir / "drone.m4a").write_bytes(b"\x00\x00\x00\x18ftypM4A " + b"\x00" * 64)
            (scene_dir / "fw.m4a").write_bytes(b"\x00\x00\x00\x18ftypM4A " + b"\x00" * 64)
            (scene_dir / "provenance.json").write_text(
                json.dumps(build_examples.PROVENANCE, indent=2), encoding="utf-8"
            )
            (scene_dir / "scene.json").write_text(
                json.dumps(
                    {
                        "formatVersion": 1,
                        "id": "scene.ai-night",
                        "title": "AI Sky Show",
                        "provenance": "provenance.json",
                        "viewID": "destination.example-view",
                        "droneShow": {
                            "title": "AI Drones",
                            "path": "show.ldsh",
                            "repeatMode": "once",
                            "soundtrack": {"path": "drone.m4a", "offsetSeconds": 0.0, "gain": 0.85},
                        },
                        "fireworks": {
                            "version": 1,
                            "programID": "scene.ai-night.fw",
                            "revision": 1,
                            "title": "AI Fireworks",
                            "durationSeconds": 20.0,
                            "repeatMode": "once",
                            "soundtrack": {"path": "fw.m4a", "offsetSeconds": 0.0},
                            "cues": [
                                {
                                    "id": "c1",
                                    "atSeconds": 2.0,
                                    "kind": "shell",
                                    "form": "peony",
                                    "caliber": "medium",
                                    "color": "gold",
                                }
                            ],
                        },
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )
            (src / "locusplace.json").write_text(
                json.dumps(
                    {
                        "formatVersion": 1,
                        "packageID": "place.ai-night-scene",
                        "contentVersion": "1.0.0",
                        "minimumAppVersion": "2.0.1",
                        "contents": {
                            "destinationIDs": [],
                            "spaceIDs": [],
                            "experienceIDs": [],
                            "sceneIDs": ["scene.ai-night"],
                        },
                        "files": [],
                        "contentHash": "0" * 64,
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )
            out_zip = root / "ai-night.locusplace"
            pack_locusplace.pack(src, out_zip, current_app_version="2.0.1")
            summary = validate_locusplace.validate(out_zip, "2.0.1", check_bindings=False)
            self.assertEqual(summary["scenes"], 1)
            with zipfile.ZipFile(out_zip, "r") as zf:
                names = set(zf.namelist())
                self.assertIn("catalog/scenes/scene.ai-night/show.ldsh", names)
                self.assertIn("catalog/scenes/scene.ai-night/drone.m4a", names)
                self.assertIn("catalog/scenes/scene.ai-night/fw.m4a", names)


if __name__ == "__main__":
    unittest.main()
