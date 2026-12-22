#!/usr/bin/env python3
"""Write an editable Room format example with two placements of one synthetic vase."""
from __future__ import annotations

import argparse
import json
import math
import struct
from pathlib import Path

from build_examples import json_bytes, room_payload, usdz_bytes


SPACE = "space.example-splat-vases"
RINGS, SAMPLES = 128, 192
FLOOR = b"""#usda 1.0
(
    defaultPrim = "Root"
    upAxis = "Y"
    metersPerUnit = 1
)
def Xform "Root" {
    def Cube "Floor" {
        double size = 1
        double3 xformOp:translate = (0, -0.05, 0)
        double3 xformOp:scale = (4, 0.1, 4)
        uniform token[] xformOpOrder = ["xformOp:translate", "xformOp:scale"]
    }
}
"""


def vase_ply() -> bytes:
    fields = ("x y z rot_0 rot_1 rot_2 rot_3 scale_0 scale_1 scale_2 "
              "opacity f_dc_0 f_dc_1 f_dc_2").split()
    header = (f"ply\nformat binary_little_endian 1.0\nelement vertex {RINGS * SAMPLES}\n"
              + "".join(f"property float {field}\n" for field in fields) + "end_header\n")
    data = bytearray(header, "ascii")
    for ring in range(RINGS):
        t = ring / (RINGS - 1)
        radius = 0.079 + 0.121 * math.sin(math.pi * t ** 0.67) ** 2
        radius += 0.023 * math.exp(-((t - 0.985) / 0.045) ** 2)
        for sample in range(SAMPLES):
            angle = 2 * math.pi * sample / SAMPLES
            x, z = radius * math.cos(angle), radius * math.sin(angle)
            # Approximate baked shading, flutes and a gold rim in DC colour.
            wave = 0.5 + 0.5 * math.cos(24 * angle)
            light = (0.67 + 0.33 * math.sin(angle - 0.65)) * (0.7 + 0.3 * math.sin(t * math.pi))
            light *= 0.84 + 0.16 * wave
            if ring in (4, 5, 96, 97, 106, 107, 125, 126, 127):
                rgb = (1.30, 0.99, 0.54)
            elif 97 < ring < 106:
                rgb = (1, 1.06, 1.08)
            else:
                rgb = (0.25, 0.78, 0.82)
            dc = [(channel * light - 0.5) / 0.28209479 for channel in rgb]
            data.extend(struct.pack("<14f", x, 0.0045 + 0.72 * t, z, 1, 0, 0, 0,
                                    *([math.log(0.0045)] * 3), 3.0, *dc))
    return bytes(data)


def build(root: Path) -> None:
    root.mkdir(parents=True, exist_ok=False)
    base = f"catalog/spaces/{SPACE}"
    files = room_payload(SPACE)
    files["locusplace.json"] = json_bytes({
        "formatVersion": 1, "packageID": SPACE, "contentVersion": "1.0.0",
        "minimumAppVersion": "2.0.2",
        "contents": {"spaceIDs": [SPACE], "destinationIDs": [], "experienceIDs": []},
    })
    files[f"{base}/scene.usdz"] = usdz_bytes(FLOOR)
    files[f"{base}/vase.ply"] = vase_ply()
    manifest = f"{base}/space.json"
    room = json.loads(files[manifest])
    room["title"] = "Glazed Vases"
    room["splatFurniture"] = [{
        "ply": "vase.ply", "pointCount": RINGS * SAMPLES, "shDegree": 0,
        "orientationXYZW": [0, 0, 0, 1], "contacts": [[0, 0, 0]],
        "shadowDiameterMeters": 0.42,
        "poses": [
            {"position": [-0.30, 0, -1.45]},
            {"position": [0.30, 0, -1.45], "scale": 0.72, "yawDegrees": 25},
        ],
    }]
    files[manifest] = json_bytes(room)
    for name, data in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new editable package directory")
    build(parser.parse_args().output)
