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
        envelope = json.loads((ROOT / "schemas/locusplace-v1.schema.json").read_text(encoding="utf-8"))
        self.assertIn("sceneIDs", envelope["properties"]["contents"]["properties"])


if __name__ == "__main__":
    unittest.main()
