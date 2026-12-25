#!/usr/bin/env python3
"""Write small, complete samples for features few Gallery places use.

Each sample is an editable Package v2 folder and the .locusplace packed from it.
Every image, model and sound is made here, so nothing is downloaded and all of
it may be reused (Apache-2.0). The pictures are plain on purpose: read the
manifests, then change one value at a time in Locus Studio.

    python3 examples/locusplace/build_feature_samples.py /tmp/feature-samples
    python3 examples/locusplace/build_feature_samples.py /tmp/one --only lake

| Sample | Shows |
| --- | --- |
| meadow | full day and night, moving tree shadows, mist, distant lights, a gate to pinch, a flowing texture, sound |
| lake | rendered lake with a visible bed, waves and surf, a waterfall, a lamp to pinch |
| storm | cloud sea with growing storm towers around a peak, black hole in the night sky |
| lagoon | sea seen from high up: moving swell, lagoon, reef |
| drift | sea motion painted into the panorama itself (Locus 2.0.2) |
| beach | computed surf on a moonlit beach |
| pavilion | Room with a flowing texture, a sliding screen, a dimmable lamp and sound |
| meadow-night, storm-watch, lake-rain | Scenes that change the samples above |
"""
from __future__ import annotations

import argparse
import io
import math
from pathlib import Path
import struct
import sys
import wave
import zipfile
import zlib

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
from build_examples import PROVENANCE, json_bytes, png_chunk  # noqa: E402

APP = "2.0.2"
MEADOW, LAKE, STORM = "destination.sample-meadow", "destination.sample-lake", "destination.sample-storm"
LAGOON, DRIFT, BEACH = "destination.sample-lagoon", "destination.sample-drift", "destination.sample-beach"
PAVILION = "space.sample-pavilion"
WIDTH, HEIGHT = 768, 384


# Images -------------------------------------------------------------------

def png(width, height, kind, rows):
    """kind: 0 gray, 2 RGB. A 16-bit gray image passes ready packed rows."""
    depth = 16 if len(rows[0]) == 2 * width and kind == 0 else 8
    return (b"\x89PNG\r\n\x1a\n"
            + png_chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, depth, kind, 0, 0, 0))
            + png_chunk(b"IDAT", zlib.compress(b"".join(b"\0" + row for row in rows), 9))
            + png_chunk(b"IEND", b""))


def byte(value):
    return 0 if value <= 0 else 255 if value >= 1 else int(value * 255 + 0.5)


def image(width, height, color):
    """RGB image from color(column, row), channels 0...1."""
    return png(width, height, 2, [bytes(byte(c) for x in range(width) for c in color(x, y)) for y in range(height)])


def gray(width, height, value):
    return png(width, height, 0, [bytes(byte(value(x, y)) for x in range(width)) for y in range(height)])


def gray16(width, height, value):
    return png(width, height, 0, [struct.pack(">%dH" % width, *(
        min(65535, max(0, round(value(x, y) * 65535))) for x in range(width))) for y in range(height)])


def direction(x, y):
    """Yaw and elevation in degrees of a panorama pixel. Yaw 0 is straight ahead."""
    return ((x + 0.5) / WIDTH - 0.5) * 360, 90 - (y + 0.5) / HEIGHT * 180


def panorama(color):
    return image(WIDTH, HEIGHT, lambda x, y: color(*direction(x, y)))


def mask(value):
    return gray(WIDTH, HEIGHT, lambda x, y: value(*direction(x, y)))


def mix(a, b, t):
    t = min(1.0, max(0.0, t))
    return tuple(p + (q - p) * t for p, q in zip(a, b))


def smooth(low, high, value):
    t = min(1.0, max(0.0, (value - low) / (high - low)))
    return t * t * (3 - 2 * t)


def ripple(x, z):
    """Cheap smooth variation, -1...1."""
    return (math.sin(1.7 * x + 0.6 * z) + math.sin(0.9 * z - 1.3 * x + 1.1) + math.sin(2.3 * z + 0.4 * x + 2.6)) / 3


def hills(yaw):
    """Skyline height in degrees. Whole turns only, so the seam at yaw 180 closes."""
    a = math.radians(yaw)
    return 3.2 + 1.5 * math.sin(3 * a + 0.4) + 0.9 * math.sin(7 * a + 1.9) + 0.35 * math.sin(17 * a)


def wave_normal(size, waves, phase=0.0):
    """Tileable normal map. waves: (cycles across, cycles down, slope, loops)."""
    def color(x, y):
        dx = dy = 0.0
        for across, down, slope, loops in waves:
            angle = math.tau * (across * x / size + down * y / size + loops * phase)
            dx -= slope * across * math.cos(angle)
            dy -= slope * down * math.cos(angle)
        length = math.sqrt(dx * dx + dy * dy + 1)
        return (dx / length / 2 + 0.5, dy / length / 2 + 0.5, 1 / length / 2 + 0.5)
    return color


RIPPLES = ((1, 2, .05, 1), (3, 1, .035, 1), (2, -3, .03, 2), (5, 4, .015, 3), (-4, 6, .012, 2))


# Models -------------------------------------------------------------------

def number(value):
    return repr(round(float(value), 5))


def vector(values):
    return "(" + ", ".join(number(v) for v in values) + ")"


class Shape:
    """Triangles with flat normals, plus optional texture coordinates and colors per point."""

    def __init__(self):
        self.points, self.uvs, self.colors, self.faces = [], [], [], []

    def add(self, point, uv=(0, 0), color=None):
        self.points.append(point)
        self.uvs.append(uv)
        self.colors.append(color)
        return len(self.points) - 1

    def quad(self, a, b, c, d):
        self.faces += [(a, b, c), (a, c, d)]

    def grid(self, columns, rows, sample):
        """sample(u, v) -> (point, uv[, color]). Faces up when u is +X and v is +Z."""
        first = len(self.points)
        for row in range(rows + 1):
            for column in range(columns + 1):
                self.add(*sample(column / columns, row / rows))
        for row in range(rows):
            for column in range(columns):
                a = first + row * (columns + 1) + column
                self.quad(a, a + columns + 1, a + columns + 2, a + 1)
        return self

    def box(self, low, high):
        for axis in range(3):
            u, v = (axis + 1) % 3, (axis + 2) % 3
            for side, value in ((0, low[axis]), (1, high[axis])):
                corners = []
                for s, t in ((0, 0), (1, 0), (1, 1), (0, 1)):
                    p = [0, 0, 0]
                    p[axis], p[u], p[v] = value, (low, high)[s][u], (low, high)[t][v]
                    corners.append(self.add(tuple(p), (s, t)))
                self.quad(*(corners if side else corners[::-1]))
        return self

    def round(self, center, radius, height, sides=9, rings=5):
        first = len(self.points)
        for ring in range(rings + 1):
            tilt = math.pi * ring / rings
            for side in range(sides + 1):
                turn = math.tau * side / sides
                self.add((center[0] + radius * math.sin(tilt) * math.sin(turn),
                          center[1] + height * math.cos(tilt),
                          center[2] + radius * math.sin(tilt) * math.cos(turn)), (side / sides, ring / rings))
        for ring in range(rings):
            for side in range(sides):
                a = first + ring * (sides + 1) + side
                self.quad(a, a + sides + 1, a + sides + 2, a + 1)
        return self

    def usda(self, name, material, origin=(0, 0, 0)):
        normals = [[0.0, 0.0, 0.0] for _ in self.points]
        for face in self.faces:
            a, b, c = (self.points[i] for i in face)
            u, v = [b[i] - a[i] for i in range(3)], [c[i] - a[i] for i in range(3)]
            n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
            for i in face:
                for axis in range(3):
                    normals[i][axis] += n[axis]
        for n in normals:
            length = math.sqrt(sum(v * v for v in n)) or 1
            n[:] = [v / length for v in n]
        body = [
            "int[] faceVertexCounts = [%s]" % ", ".join("3" for _ in self.faces),
            "int[] faceVertexIndices = [%s]" % ", ".join(str(i) for face in self.faces for i in face),
            "point3f[] points = [%s]" % ", ".join(map(vector, self.points)),
            'normal3f[] normals = [%s] (interpolation = "vertex")' % ", ".join(map(vector, normals)),
            'texCoord2f[] primvars:st = [%s] (interpolation = "vertex")' % ", ".join(map(vector, self.uvs)),
        ]
        if self.colors and self.colors[0] is not None:
            body.append('color3f[] primvars:displayColor = [%s] (interpolation = "vertex")'
                        % ", ".join(map(vector, self.colors)))
        body += ['uniform token subdivisionScheme = "none"', "rel material:binding = </Root/Materials/%s>" % material]
        return ('    def Xform "%s"\n    {\n        double3 xformOp:translate = %s\n'
                '        uniform token[] xformOpOrder = ["xformOp:translate"]\n'
                '        def Mesh "%s_Mesh" (prepend apiSchemas = ["MaterialBindingAPI"])\n        {\n%s\n        }\n    }\n'
                % (name, vector(origin), name, "\n".join("            " + line for line in body)))


def material(name, color=None, texture=None, roughness=0.8, glow=None):
    path = "/Root/Materials/" + name
    color_line = ("color3f inputs:diffuseColor.connect = <%s/Picture.outputs:rgb>" % path if texture
                  else "color3f inputs:diffuseColor = " + vector(color))
    glow_line = "                color3f inputs:emissiveColor = %s\n" % vector(glow) if glow else ""
    picture = ("""            def Shader "Picture"
            {
                uniform token info:id = "UsdUVTexture"
                asset inputs:file = @%s@
                token inputs:wrapS = "repeat"
                token inputs:wrapT = "repeat"
                token inputs:sourceColorSpace = "sRGB"
                float2 inputs:st.connect = <%s/UV.outputs:result>
                float3 outputs:rgb
            }
            def Shader "UV"
            {
                uniform token info:id = "UsdPrimvarReader_float2"
                string inputs:varname = "st"
                float2 outputs:result
            }
""" % (texture, path)) if texture else ""
    return ("""        def Material "%s"
        {
            token outputs:surface.connect = <%s/Surface.outputs:surface>
            def Shader "Surface"
            {
                uniform token info:id = "UsdPreviewSurface"
                %s
%s                float inputs:roughness = %s
                float inputs:metallic = 0
                token outputs:surface
            }
%s        }
""" % (name, path, color_line, glow_line, number(roughness), picture))


def usdz(parts, materials, textures=None):
    scene = ('#usda 1.0\n(\n    defaultPrim = "Root"\n    metersPerUnit = 1\n    upAxis = "Y"\n)\n\ndef Xform "Root"\n{\n'
             + "".join(parts) + '    def Scope "Materials"\n    {\n' + "".join(materials) + "    }\n}\n")
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        for name, data in [("scene.usda", scene.encode()), *(textures or {}).items()]:
            info = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            # USDZ needs stored members whose data starts on a 64-byte boundary.
            padding = (-(output.tell() + 30 + len(name) + 4)) % 64
            info.extra = struct.pack("<HH", 0xFFFF, padding) + bytes(padding)
            archive.writestr(info, data)
    return output.getvalue()


def land(height, half, cells, tile, color=None):
    """Ground that is fine near the visitor and coarse far away."""
    def spread(t):
        s = 2 * t - 1
        return half * (0.25 * s + 0.75 * s ** 3)

    def sample(u, v):
        x, z = spread(u), spread(v)
        return ((x, height(x, z), z), (x / tile, -z / tile)) + ((color(x, z),) if color else ())
    return Shape().grid(cells, cells, sample)


def grass(x, y):
    n = 0.5 + 0.5 * math.sin(math.tau * (3 * x + 5 * y) / 64) * math.cos(math.tau * (7 * x - 2 * y) / 64)
    grain = ((x * 7919 + y * 104729) % 97) / 97
    return mix((0.20, 0.30, 0.10), (0.36, 0.44, 0.17), 0.55 * n + 0.45 * grain)


def sound(seconds, rate, sample):
    """Mono 16-bit WAV. Use whole cycles so the loop has no click."""
    output = io.BytesIO()
    with wave.open(output, "wb") as track:
        track.setnchannels(1)
        track.setsampwidth(2)
        track.setframerate(rate)
        track.writeframes(b"".join(struct.pack("<h", round(32767 * sample(i / rate)))
                                   for i in range(seconds * rate)))
    return output.getvalue()


def hush(t):
    """Eight seconds of quiet noise-like tones, all with whole cycles in the loop."""
    return 0.02 * sum(math.sin(math.tau * (613 + 97 * k * k) / 8 * t + k * k) for k in range(9)) / 3


def chime(t):
    """One soft bell every four seconds."""
    local = t % 4
    return 0.12 * math.exp(-1.6 * local) * math.sin(math.tau * 523.25 * local) * min(1, 200 * local)


# Views --------------------------------------------------------------------

def view(identifier, title, caption, day, files, thumbnail=None, **fields):
    manifest = {"formatVersion": 2, "id": identifier, "title": title, "caption": caption,
                "panorama": {"path": "panorama.png", "projection": "equirectangular",
                             "width": WIDTH, "height": HEIGHT, "initialYawDegrees": 0},
                "thumbnail": "thumbnail.png", "provenance": "provenance.json", **fields}
    look = thumbnail or day
    files = {"destination.json": json_bytes(manifest), "panorama.png": panorama(day),
             "thumbnail.png": image(320, 180, lambda x, y: look((x / 320 - 0.5) * 80, 30 - y / 180 * 45)),
             "provenance.json": json_bytes(PROVENANCE), **files}
    return {"destinationIDs": [identifier]}, {f"catalog/destinations/{identifier}/{name}": data
                                              for name, data in files.items()}


TREES = [(-9, -12, 5.5), (-13, -20, 7), (8, -17, 6), (14, -11, 5), (-19, -8, 6.5), (3, -30, 8), (19, -26, 7)]
SPAN, TALLEST = 80, 10


def meadow_height(x, z):
    away = math.hypot(x, z)
    return smooth(14, 90, away) * (4 + 2.5 * ripple(x / 22, z / 22))


def tree(x, z, height):
    ground = meadow_height(x, z)
    trunk = Shape().box((x - 0.16, ground - 0.2, z - 0.16), (x + 0.16, ground + height * 0.5, z + 0.16))
    crown = Shape().round((x, ground + height * 0.68, z), height * 0.24, height * 0.34)
    return trunk, crown


def meadow():
    def day(yaw, up):
        ridge = hills(yaw)
        if up > ridge:
            return mix((0.80, 0.87, 0.92), (0.24, 0.47, 0.78), (up - ridge) / 55)
        far = mix((0.42, 0.53, 0.50), (0.32, 0.42, 0.24), (ridge - up) / 5)
        return mix(far, (0.24, 0.32, 0.12), -up / 25)

    parts = [land(meadow_height, 120, 40, 3).usda("Terrain", "Grass")]
    for index, (x, z, height) in enumerate(TREES, 1):
        trunk, crown = tree(x, z, height)
        parts += [trunk.usda(f"Tree_{index}_Trunk", "Bark"), crown.usda(f"Tree_{index}_Crown", "Leaves")]
        # The proxies cast shadows. They are taken out of the visible model when the View loads.
        parts += [trunk.usda(f"Caster_{index}_Trunk", "Bark"), crown.usda(f"Caster_{index}_Crown", "Leaves")]
    # A stream: v runs along the water, so uvVelocity [0, v] carries the pattern downstream.
    stream = Shape().grid(4, 40, lambda u, v: (
        (6 + 3 * math.sin(3 * v) + 1.6 * (u - 0.5), 0.05 + meadow_height(6 + 3 * math.sin(3 * v), -40 * v),
         -4 - 36 * v), (u, 12 * v)))
    parts.append(stream.usda("Stream", "Water"))
    # Moving parts have their origin where they turn.
    parts.append(Shape().box((0, 0.1, -0.03), (1.5, 1.1, 0.03)).usda("Gate_Leaf", "Wood", (-3.4, 0, -7)))
    parts.append(Shape().box((-0.07, 0, -0.07), (0.07, 1.3, 0.07)).usda("Gate_Post", "Wood", (-3.5, 0, -7)))
    model = usdz(parts, [
        material("Grass", texture="grass.png"), material("Bark", (0.20, 0.13, 0.08)),
        material("Leaves", (0.12, 0.25, 0.07)), material("Wood", (0.36, 0.24, 0.13)),
        material("Water", texture="stream.png", roughness=0.15)],
        {"grass.png": image(64, 64, grass),
         "stream.png": image(64, 64, lambda x, y: mix((0.12, 0.27, 0.30), (0.55, 0.70, 0.72), max(
             0, math.sin(math.tau * (2 * y / 64 + 0.2 * math.sin(math.tau * x / 64))) - 0.35)))})

    def shadow(x, y):
        """Red: solid height. Green: leaf height. Blue: how dense the leaves are."""
        px, pz = ((x + 0.5) / 256 - 0.5) * SPAN, ((y + 0.5) / 256 - 0.5) * SPAN
        solid = leaves = 0.0
        for tx, tz, height in TREES:
            distance, ground = math.hypot(px - tx, pz - tz), meadow_height(tx, tz)
            if distance < 0.35:
                solid = max(solid, (ground + height * 0.5) / TALLEST)
            if distance < height * 0.24:
                leaves = max(leaves, (ground + height) / TALLEST)
        return (solid, leaves, 0.85 if leaves else 0.0)

    lights = [[round((0.5 + yaw / 360) % 1, 5), round(0.5 - (hills(yaw) * 0.8) / 180, 5), 0.28, 3]
              for yaw in (-9, -8.2, -7, -5.8, -1, 0.3, 5, 5.8, 7.1, 8)]
    table = {"format": "locus-point-lights", "version": 1, "groups": [
        {"id": "village", "color": [1, 0.72, 0.38], "behavior": {"type": "twinkle", "amplitude": 0.12, "speed": 0.6},
         "lights": lights},
        {"id": "mast", "color": [1, 0.12, 0.08], "behavior": {
            "type": "blink", "periodSeconds": 3, "phaseSeconds": 0, "minimum": 0.05, "softness": 1.5},
         "lights": [[0.53, round(0.5 - 6 / 180, 5), 0.35, 4]]}]}
    gate = {"id": "gate", "displayName": "Gate", "kind": "opening", "targetEntities": ["Gate_Leaf"],
            "defaultStateID": "closed", "states": [
                {"id": "closed", "displayName": "Closed", "poses": [
                    {"entityName": "Gate_Leaf", "rotation": {"axis": [0, 1, 0], "angleDegrees": 0},
                     "durationSeconds": 1.2}]},
                {"id": "open", "displayName": "Open", "poses": [
                    {"entityName": "Gate_Leaf", "rotation": {"axis": [0, 1, 0], "angleDegrees": 95},
                     "durationSeconds": 1.6, "timing": "easeOut"}]}]}
    return view(
        MEADOW, "Sample Meadow", "Day, night, shadows, mist and things to pinch.", day,
        {"midground.usdz": model, "sky-mask.png": mask(lambda yaw, up: smooth(-0.25, 0.25, up - hills(yaw))),
         "shadow-height.png": image(256, 256, shadow), "point-lights.json": json_bytes(table),
         "birds.wav": sound(8, 16000, lambda t: hush(t) + 0.3 * chime(t * 2))},
        environment={"condition": "day", "sunPath": {
            "sunFreeSky": True, "startHour": 9, "dayDurationSeconds": 1800, "maxElevationDegrees": 58,
            "peakIlluminanceLux": 9000, "nightIlluminanceLux": 0,
            "disc": {"skyMask": "sky-mask.png", "angularSizeDegrees": 0.53, "intensity": 1},
            "daySky": {"haze": 0.3, "exposure": 1},
            "panoramaGrade": {"stops": [
                {"elevationDegrees": -18, "color": [0.02, 0.025, 0.05]},
                {"elevationDegrees": -4, "color": [0.12, 0.12, 0.18]},
                {"elevationDegrees": 4, "color": [0.75, 0.52, 0.38]},
                {"elevationDegrees": 20, "color": [1, 0.95, 0.86]}, {"elevationDegrees": 58, "color": [1, 1, 1]}]},
            "light": {"midground": True, "stops": [
                {"elevationDegrees": -18, "color": [0, 0, 0], "ambientEV": -3.5},
                {"elevationDegrees": -2, "color": [0, 0, 0], "ambientEV": -1.2},
                {"elevationDegrees": 4, "color": [1.5, 0.75, 0.32], "ambientEV": -0.4},
                {"elevationDegrees": 20, "color": [1.15, 1, 0.82], "ambientEV": 0},
                {"elevationDegrees": 58, "color": [1, 0.98, 0.94], "ambientEV": 0}]}}},
        sky={"mask": "sky-mask.png", "defaultMode": "free",
             "stars": {"seed": 7, "twinkle": 1, "milkyWay": {"style": "realistic", "centerAzimuthDegrees": 20,
                                                              "centerElevationDegrees": 38, "tiltDegrees": 50}},
             "moon": {"azimuthDegrees": -35, "elevationDegrees": 32, "illumination": 0.6}},
        midground={
            "path": "midground.usdz",
            "transform": {"translationMeters": [0, 0, 0], "orientationXYZW": [0, 0, 0, 1], "scale": [1, 1, 1]},
            "terrainEntities": ["Terrain"],
            "textureFlow": [{"entities": ["Stream"], "uvVelocity": [0, 0.35]}],
            "shadowCasterEntities": ["Caster_"],
            "sunShadowMap": {"path": "shadow-height.png", "spanMeters": SPAN, "baseHeightMeters": 0,
                             "maxHeightMeters": TALLEST, "strength": 0.8, "softnessMeters": 1.5,
                             "projectCasters": True},
            "atmosphericMist": {"startDistanceMeters": 25, "endDistanceMeters": 260, "maxOpacity": 0.55,
                                "curveExponent": 1.2, "horizonHeightMeters": 0, "heightFalloffMeters": 40,
                                "sunScattering": 0.35}},
        # A sun path needs a panorama without a baked-in sun, and a note on how it was made.
        provenanceDetail={"formatVersion": 1, "components": [{
            "component": "sun-free-sky", "aiGenerated": False,
            "notes": "Drawn by build_feature_samples.py: the sky color depends only on height, so no sun is painted in."}]},
        pointLights={"table": "point-lights.json"}, interactiveStates=[gate],
        sound={"version": 1, "backgroundPriority": 50, "sources": [{"id": "meadow-air", "title": "Meadow Air", "path": "birds.wav",
                                          "role": "background", "gain": 0.5}]})


def lake_bed(x, z):
    """Bank under the visitor, a beach at z -6, then deeper water ahead."""
    shore = -6 - 0.02 * x * x * (1 if abs(x) < 25 else 625 / (x * x))
    return min(0.0, 0.16 * (z - shore) - 0.55) if z < shore + 3.4 else 0.0


def lake():
    level = -1.0

    def day(yaw, up):
        ridge = hills(yaw) + 2
        if up > ridge:
            return mix((0.88, 0.90, 0.90), (0.36, 0.56, 0.80), (up - ridge) / 60)
        if up > 0:
            return mix((0.46, 0.55, 0.56), (0.17, 0.27, 0.20), (ridge - up) / 7)
        return mix((0.40, 0.52, 0.56), (0.10, 0.20, 0.22), -up / 35)

    sand = image(64, 64, lambda x, y: mix((0.52, 0.44, 0.32), (0.66, 0.58, 0.44), ((x * 7919 + y * 104729) % 97) / 97))
    # The fall's texture coordinates are not a picture: u is metres across, v the seconds
    # water needs to get there. The color says how white, how steep and how near the edge.
    top, foot = (9.0, 3.2, -13.0), level

    def fall(u, v):
        run = 2.2 * min(1, v / 0.35)
        drop = max(0.0, (v - 0.35) / 0.65)
        point = (top[0] - run - 0.7 * drop ** 0.5, top[1] - 0.15 * min(1, v / 0.35) - (top[1] - 0.15 - foot) * drop,
                 top[2] + 2.4 * (0.5 - u))
        seconds = 1.6 * min(1, v / 0.35) + math.sqrt(2 * (top[1] - foot) * drop / 9.81)
        edge = 1 - smooth(0, 0.18, min(u, 1 - u))
        return point, (2.4 * u, seconds), (0.25 + 0.7 * smooth(0.3, 0.7, v), smooth(0.33, 0.45, v), edge)

    model = usdz([
        land(lake_bed, 60, 48, 2).usda("Terrain", "Sand"),
        Shape().box((6.9, -3, -15.5), (14, 3.05, -10.5)).usda("Cliff", "Rock"),
        Shape().round((-4.5, -0.9, -9), 0.8, 0.7).usda("Boulder", "Rock"),
        Shape().box((-0.05, 0, -0.05), (0.05, 1.7, 0.05)).usda("Lamp_Post", "Rock", (2.2, -0.25, -4)),
        Shape().box((-0.13, 0, -0.13), (0.13, 0.3, 0.13)).usda("Lamp_Glass", "Lamplight", (2.2, 1.45, -4)),
        Shape().grid(8, 40, fall).usda("Cascade", "Foam")],
        [material("Lamplight", (0.9, 0.7, 0.4), glow=(1.0, 0.62, 0.25)), material("Sand", texture="sand.png"),
         material("Rock", (0.27, 0.27, 0.26)),
         material("Foam", (0.75, 0.85, 0.88), roughness=0.3)], {"sand.png": sand})
    extent, low, high, size = (-30, -40, 30, 5), -7.0, 1.0, 256

    def ground(x, y):
        return (extent[0] + (x + 0.5) / size * (extent[2] - extent[0]),
                extent[1] + (y + 0.5) / size * (extent[3] - extent[1]))

    def bed_height(x, y):
        # 0 means "nothing here", so ground starts at 1.
        return (1 + 254 * (min(high, max(low, lake_bed(*ground(x, y)))) - low) / (high - low)) / 255

    def bed_color(x, y):
        px, pz = ground(x, y)
        return mix((0.60, 0.52, 0.38), (0.33, 0.33, 0.26), smooth(0, 1, 0.5 + 0.5 * ripple(px / 2, pz / 2)))

    def detail(x, y):
        a, b = math.tau * x / 128, math.tau * y / 128
        lines = abs(math.sin(2 * a + math.sin(3 * b)) + math.sin(3 * b + math.sin(2 * a)))
        return max(0.0, 1 - lines) ** 2, 0.5 + 0.5 * math.sin(9 * a + 2 * math.sin(5 * b)) * math.sin(8 * b), 0

    frames, columns, cell = 16, 4, 64

    def atlas(x, y):
        return wave_normal(cell, RIPPLES, (y // cell * columns + x // cell) / frames)(x % cell, y % cell)

    # A glow needs a View without `sunPath.light.midground`: that light's material has no emission.
    lamp = {"id": "lamp", "displayName": "Lamp", "kind": "mechanism", "targetEntities": ["Lamp_Glass"],
            "defaultStateID": "off", "states": [
                {"id": name.lower(), "displayName": name,
                 "emissives": [{"entityName": "Lamp_Glass", "scale": scale, "durationSeconds": 0.6}]}
                for name, scale in (("Off", 0), ("Dim", 0.5), ("Bright", 2.5))]}
    return view(
        LAKE, "Sample Lake", "A lake with a visible bed, small waves on the beach and a waterfall.", day,
        {"midground.usdz": model,
         "water-mask.png": mask(lambda yaw, up: smooth(0.2, -0.2, up)),
         "water-normal.png": image(128, 128, wave_normal(128, RIPPLES)),
         "wave-atlas.png": image(columns * cell, frames // columns * cell, atlas),
         "bed-color.png": image(size, size, bed_color), "bed-height.png": gray(size, size, bed_height),
         "shore-detail.png": image(128, 128, detail)},
        environment={"condition": "day", "directSun": {
            "enabled": True, "azimuthDegrees": -40, "elevationDegrees": 35, "illuminanceLux": 6000}},
        midground={
            "path": "midground.usdz", "terrainEntities": ["Terrain"],
            "flowingWater": [{
                "entities": ["Cascade"], "whiteness": 0.8, "shells": 2, "color": [0.1, 0.33, 0.31], "ripple": 0.5,
                "speed": 1, "brightness": 1, "mist": 1, "spray": 1,
                "plunges": [{"position": [6.1, level, -13], "width": 2.4, "height": 4.2, "yawDegrees": 90}]}],
            "water": {
                "levelMeters": level, "mask": "water-mask.png", "normalMap": "water-normal.png", "tileMeters": 5,
                "color": [0.02, 0.06, 0.065], "normalStrength": 0.35, "waveSpeed": 1, "waveDirectionDegrees": 0,
                "reflectionBlur": 1.5, "sunGlint": 1, "fadeStartMeters": 45, "fadeEndMeters": 90,
                "waves": {"atlas": "wave-atlas.png", "frames": frames, "columns": columns, "loopSeconds": 6,
                          "tileMeters": 4},
                "shore": {"bedAlbedo": "bed-color.png", "bedHeight": "bed-height.png", "detail": "shore-detail.png",
                          "extentMeters": list(extent), "heightRangeMeters": [low, high], "clarity": 1.6,
                          "swashAmplitudeMeters": 0.04, "swashPeriodSeconds": 5.5, "foam": 1, "caustics": 0.9,
                          "beachSlope": 0.16},
                "surf": {"preset": "calm-lake", "originMeters": [0, -5], "shoreNormalDegrees": 180,
                         "crossShoreMeters": 18, "alongShoreMeters": 30, "cellMeters": 0.25, "strength": 1,
                         "tideMeters": 0}}},
        interactiveStates=[lamp])


def night_sky(yaw, up):
    return mix((0.10, 0.12, 0.17), (0.012, 0.016, 0.035), max(0, up) / 50)


def storm():
    size, low, high = 256, -120.0, 30.0
    peak = (-90.0, -260.0)

    def rock(x, z):
        away = math.hypot(x - peak[0], z - peak[1])
        return max(low, 25 - away * 1.35 + 9 * ripple(x / 17, z / 17))

    def height(x, y):
        return (rock(peak[0] + ((x + 0.5) / size - 0.5) * 240, peak[1] + ((y + 0.5) / size - 0.5) * 240) - low) \
            / (high - low)

    mountain = Shape().grid(36, 36, lambda u, v: (
        (peak[0] + (u - 0.5) * 220, rock(peak[0] + (u - 0.5) * 220, peak[1] + (v - 0.5) * 220),
         peak[1] + (v - 0.5) * 220), (u, v)))
    return view(
        STORM, "Sample Storm", "Storm towers growing from a sea of cloud at night.", night_sky,
        {"midground.usdz": usdz([mountain.usda("Peak", "Rock")], [material("Rock", (0.16, 0.16, 0.18))]),
         "sky-mask.png": mask(lambda yaw, up: smooth(-1, 0, up)), "cloud-contact.png": gray(size, size, height)},
        environment={"condition": "night"}, skyRadiusMeters=1600,
        midground={"path": "midground.usdz"},
        cloudSea={
            "version": 1, "altitudeMeters": -45, "reliefMeters": 34, "windMetersPerSecond": 6,
            "windTowardDegrees": 40, "coverage": 0.8, "opacity": 0.96, "silverLining": 1.35, "selfShadow": 1.25,
            "exposure": 1.08, "cumulus": {"growthProgress": 0.45, "growthSpeed": 1},
            "contact": {"path": "cloud-contact.png", "sizeMeters": [240, 240], "centerMeters": list(peak),
                        "heightRangeMeters": [low, high]},
            "light": {"follow": "none", "azimuthDegrees": 35, "elevationDegrees": 30, "night": 1,
                      "color": [0.42, 0.50, 0.66], "skyZenith": [0.012, 0.018, 0.045],
                      "skyHorizon": [0.05, 0.065, 0.11]}},
        sky={"mask": "sky-mask.png", "defaultMode": "free", "stars": {"seed": 3, "twinkle": 1},
             "body": {"kind": "blackHole", "preset": "eventHorizon4x", "azimuthDegrees": 12, "elevationDegrees": 24,
                      "rollDegrees": 12, "brightness": 1, "flowSpeed": 1, "doppler": 0.6, "glow": 1, "flares": 0.5}})


def island(yaw, up):
    """0 at the island's middle, 1 at the reef, more in the open sea."""
    return math.hypot(yaw / 26, (up + 22) / 11)


def sea_color(yaw, up, isle=True):
    if up > 0:
        return mix((0.78, 0.86, 0.92), (0.16, 0.38, 0.72), up / 55)
    sea = mix((0.34, 0.52, 0.64), (0.02, 0.13, 0.27), (-up) ** 0.6 / 6)
    if not isle:
        return sea
    r = island(yaw, up)
    if r < 0.35:
        return mix((0.13, 0.30, 0.12), (0.80, 0.74, 0.56), smooth(0.26, 0.35, r))
    if r < 0.9:
        return mix((0.42, 0.80, 0.76), (0.12, 0.55, 0.62), (r - 0.35) / 0.55)
    return mix((0.72, 0.86, 0.86), sea, smooth(0.95, 1.15, r))


def lagoon():
    def parts(x, y):
        yaw, up = direction(x, y)
        r, below = island(yaw, up), smooth(-0.3, -1.5, up)
        return (below * smooth(1.05, 1.2, r), below * smooth(0.36, 0.42, r) * smooth(0.95, 0.85, r),
                below * smooth(0.88, 0.95, r) * smooth(1.12, 1.02, r))
    return view(
        LAGOON, "Sample Lagoon", "Open sea, a lagoon and a reef from high up.", sea_color,
        {"water-shimmer-mask.png": image(WIDTH, HEIGHT, parts)},
        thumbnail=lambda yaw, up: sea_color(yaw, up - 18),
        waterShimmer={"version": 1, "mask": "water-shimmer-mask.png", "altitudeMeters": 1800,
                      "windMetersPerSecond": 7, "windTowardDegrees": 65, "swellScaleMeters": 460,
                      "chopScaleMeters": 180, "swellStrength": 0.7, "glitterStrength": 1.85, "lagoonStrength": 0.6,
                      "surfStrength": 0.8})


def drift():
    def coverage(x, y):
        _, up = direction(x, y)
        water = smooth(-0.3, -2, up)
        return water, 0.7 * water, 0.4 * water * smooth(-40, -8, up)

    def motion(x, y):
        """Three stacked fields: steady drift, then the sine and cosine part of the swell."""
        yaw, up = direction(x, y % HEIGHT)
        water = smooth(-0.3, -4, up)
        field = y // HEIGHT
        phase = (3 * yaw / 360 + 0.08 * up) % 1
        u, v = ((0.35 * water, 0), (0.25 * water, 0), (0, 0.18 * water))[field]
        return 128 / 255 + u / 2, 128 / 255 + v / 2, phase if field == 0 else 0
    return view(
        DRIFT, "Sample Drift", "The painted sea itself moves.",
        lambda yaw, up: tuple(c * (1 + 0.10 * ripple(yaw / 4, up * 3) * smooth(0, -3, up))
                              for c in sea_color(yaw, up, isle=False)),
        {"water-mask.png": image(WIDTH, HEIGHT, coverage),
         "water-motion.png": image(WIDTH, 3 * HEIGHT, motion)},
        waterShimmer={"version": 2, "mask": "water-mask.png", "flowMap": "water-motion.png", "flowSpeed": 1,
                      "flowStrength": 1.4, "glitterStrength": 1.85})


def beach():
    size = 256

    def bed(x, y):
        """200 m square, visitor near the lower middle. Sea ahead, dry sand behind."""
        px, pz = ((x + 0.5) / size - 0.5) * 200, ((y + 0.5) / size - 0.5) * 200 - 40
        height = 0.055 * (pz + 14) + 0.12 * ripple(px / 9, pz / 9)
        return (min(7.9, max(-7.9, height)) + 8) / 16
    return view(
        BEACH, "Sample Beach", "Computed waves on a moonlit beach.", night_sky,
        {"shore-bed.png": gray16(size, size, bed),
         "sky-mask.png": mask(lambda yaw, up: smooth(-0.6, 0, up))},
        environment={"condition": "night"},
        sky={"mask": "sky-mask.png", "defaultMode": "free", "stars": {"seed": 11},
             "moon": {"azimuthDegrees": 0, "elevationDegrees": 14, "illumination": 1, "sizeScale": 1.5}},
        shore={
            "version": 1, "frame": {"translationMeters": [0, -0.62, 0], "yawDegrees": 0},
            "bed": {"path": "shore-bed.png", "sizeMeters": [200, 200], "centerMeters": [0, -40],
                    "heightRangeMeters": [-8, 8]},
            "swell": {"height": 0.74, "period": 1.05, "windChop": 1, "curl": 1.18},
            "light": {"azimuthDegrees": 0, "elevationDegrees": 14, "color": [0.30, 0.36, 0.48], "night": 1,
                      "follow": "moon"},
            "sky": {"zenith": [0.006, 0.014, 0.04], "horizon": [0.03, 0.056, 0.108]},
            "water": {"deep": [0.00628, 0.0208, 0.0363], "shallowScatter": [0.01864, 0.03275, 0.036],
                      "crestScatter": [0.0058, 0.01364, 0.01482], "absorption": [1.5, 0.55, 0.96], "clarity": 1},
            "sand": {"dry": [0.19, 0.172, 0.158], "wet": [0.074, 0.07, 0.072], "wetBand": True},
            "foam": 0.96, "sparkle": 1.45, "exposure": 1.14})


# Room ---------------------------------------------------------------------

def pavilion(video=None):
    """8 by 6 m, open to the front (-Z)."""
    boxes = [
        ("Floor", (-4, -0.1, -3), (4, 0, 3), "Boards"), ("Roof", (-4.3, 2.8, -3.3), (4.3, 2.95, 3.3), "Plaster"),
        ("Back_Wall", (-4, 0, 2.9), (4, 2.8, 3), "Plaster"), ("Post_West", (-4, 0, -3), (-3.85, 2.8, -2.85), "Wood"),
        ("Post_East", (3.85, 0, -3), (4, 2.8, -2.85), "Wood"), ("Bench", (-0.7, 0, 0.6), (0.7, 0.44, 1.2), "Wood"),
        ("Channel_Rim_Near", (-4, 0, -2.0), (4, 0.06, -1.94), "Stone"),
        ("Channel_Rim_Far", (-4, 0, -2.46), (4, 0.06, -2.4), "Stone")]
    parts = [Shape().box(low, high).usda(name, skin) for name, low, high, skin in boxes]
    parts.append(Shape().grid(40, 2, lambda u, v: ((-4 + 8 * u, 0.03, -2.4 + 0.4 * v), (10 * u, v)))
                 .usda("Channel_Water", "Water"))
    parts.append(Shape().box((-0.9, 0.05, -0.02), (0.9, 2.5, 0.02)).usda("Screen", "Paper", (-2.9, 0, -2.75)))
    parts.append(Shape().box((-0.14, 0, -0.14), (0.14, 0.34, 0.14)).usda("Lantern_Shade", "Lamplight", (1.4, 0, 0.9)))
    space = {
        "formatVersion": 2, "id": PAVILION, "title": "Sample Pavilion", "scene": "scene.usdz",
        "seatedOrigin": {"translationMeters": [0, 0, 0], "orientationXYZW": [0, 0, 0, 1]},
        "safeHeadVolume": {"centerMeters": [0, 1.2, 0.8], "sizeMeters": [1.2, 1, 1]},
        "destinationOpenings": [{"id": "front", "transform": {"translationMeters": [0, 1.4, -3],
                                                              "orientationXYZW": [0, 0, 0, 1]},
                                 "widthMeters": 7.7, "heightMeters": 2.8}],
        "collision": {"mode": "embedded"},
        "teleportCatalog": {"path": "teleport-points.json", "houseID": PAVILION},
        "quality": {"status": "unverified", "triangleCount": 300, "materialCount": 7, "entityCount": 24,
                    "maxTextureDimension": 64},
        "provenance": "provenance.json", "thumbnail": "thumbnail.png",
        # Room entries use exact entity names; a View's use name beginnings.
        "textureFlow": [{"entities": ["Channel_Water"], "uvVelocity": [0.25, 0]}],
        "interactiveStates": [
            {"id": "screen", "displayName": "Sliding Screen", "kind": "opening", "targetEntities": ["Screen"],
             "defaultStateID": "open", "states": [
                 {"id": "open", "displayName": "Open", "poses": [
                     {"entityName": "Screen", "translationMeters": [0, 0, 0], "durationSeconds": 1.1}]},
                 {"id": "half", "displayName": "Half", "poses": [
                     {"entityName": "Screen", "translationMeters": [1.4, 0, 0], "durationSeconds": 1.1}]},
                 {"id": "closed", "displayName": "Closed", "poses": [
                     {"entityName": "Screen", "translationMeters": [2.9, 0, 0], "durationSeconds": 1.4}]}]},
            {"id": "lantern", "displayName": "Lantern", "kind": "fire", "targetEntities": ["Lantern_Shade"],
             "defaultStateID": "low", "states": [
                 {"id": name.lower(), "displayName": name, "emissives": [
                     {"entityName": "Lantern_Shade", "scale": scale, "durationSeconds": 0.8}]}
                 for name, scale in (("Off", 0), ("Low", 0.6), ("Full", 2))]}],
        "sound": {"version": 1, "backgroundPriority": 50, "sources": [{"id": "chime", "title": "Wind Chime", "path": "chime.wav",
                                             "role": "effect", "gain": 0.5}]}}
    files = {}
    if video:
        parts.append(Shape().grid(1, 1, lambda u, v: ((-0.8 + 1.6 * u, 1.9 - 0.9 * v, 2.89), (1 - u, 1 - v)))
                     .usda("Video_Quad", "Dark"))
        space["videoSurfaces"] = [{"id": "wall-video", "displayName": "Wall Video", "entityName": "Video_Quad",
                                   "video": "wall-video.mp4"}]
        files["wall-video.mp4"] = Path(video).read_bytes()
    model = usdz(parts, [
        material("Boards", (0.42, 0.30, 0.19)), material("Plaster", (0.82, 0.79, 0.72)),
        material("Wood", (0.30, 0.19, 0.11)), material("Stone", (0.35, 0.35, 0.34)),
        material("Paper", (0.86, 0.80, 0.66)), material("Dark", (0.02, 0.02, 0.02)),
        material("Water", texture="channel.png", roughness=0.15),
        material("Lamplight", (0.95, 0.8, 0.55), glow=(1, 0.66, 0.3))],
        {"channel.png": image(64, 64, lambda x, y: mix((0.10, 0.24, 0.26), (0.60, 0.76, 0.76), max(
            0, math.sin(math.tau * (2 * x / 64 + 0.15 * math.sin(math.tau * y / 64))) - 0.45)))})
    # anchorXZ is the seat's place inside the whole model's bounds, 0...1 on each side.
    low, high = (-4.3, -3.3), (4.3, 3.3)
    seat = {"id": "seat.bench", "title": "Bench", "sourceFloorOffset": 0.1, "eyeHeight": 1.2, "yawRadians": 0,
            "anchorXZ": [round((p - a) / (b - a), 6) for p, a, b in zip((0, 0.8), low, high)]}
    files.update({
        "space.json": json_bytes(space), "scene.usdz": model, "chime.wav": sound(8, 16000, chime),
        "teleport-points.json": json_bytes({"houses": {PAVILION: [seat]}}),
        "thumbnail.png": image(320, 180, lambda x, y: (0.30, 0.19, 0.11) if y < 24 or x < 14 or x > 305 else (
            (0.42, 0.30, 0.19) if y > 140 else mix((0.62, 0.78, 0.90), (0.40, 0.52, 0.34), (y - 24) / 116))),
        "provenance.json": json_bytes(PROVENANCE)})
    return {"spaceIDs": [PAVILION]}, {f"catalog/spaces/{PAVILION}/{name}": data for name, data in files.items()}


# Scenes -------------------------------------------------------------------

def scene(name, title, description, **fields):
    identifier = "scene." + name
    manifest = {"formatVersion": 1, "id": identifier, "title": title, "description": description,
                "provenance": "provenance.json", "roomID": PAVILION, **fields}
    return {"sceneIDs": [identifier]}, {f"catalog/scenes/{identifier}/scene.json": json_bytes(manifest),
                                        f"catalog/scenes/{identifier}/provenance.json": json_bytes(PROVENANCE)}


def cue(name, at, kind, form, **fields):
    return {"id": name, "atSeconds": at, "kind": kind, "form": form, **fields}


def meadow_night():
    """All 13 firework forms and all four kinds, one after another."""
    single = [("peony", {"color": "crimson"}), ("chrysanthemum", {"color": "gold", "colorShift": "crimson"}),
              ("ring", {"color": "sapphire", "pistil": "gold"}), ("doubleRing", {
                  "color": "violet", "colorShift": "mint", "pistil": "silver"}),
              ("palm", {"color": "amber"}), ("crossette", {"color": "emerald", "colorShift": "silver"}),
              ("strobe", {"color": "silver"}), ("senrin", {"color": "peach", "colorShift": "violet"}),
              ("willow", {}), ("kamuro", {"caliber": "giant"}),
              ("brocade", {"caliber": "large", "colorShift": "sapphire"})]
    cues = [cue("comets", 2.5, "volley", "cometWall", color="gold", colorShift="silver", count=5,
                spacingSeconds=0.2, spreadDegrees=24)]
    cues += [cue(form, 6 + 5 * i, "shell", form, **{"caliber": "medium", **extra})
             for i, (form, extra) in enumerate(single)]
    cues += [cue("fountains", 62, "volley", "mineWall", color="gold", count=5, spacingSeconds=0, spreadDegrees=30),
             cue("run", 66, "starmine", "strobe", count=14, spacingSeconds=0.45, spreadDegrees=20),
             cue("singles", 76, "soloSequence", "peony", count=4, spacingSeconds=3, spreadDegrees=20,
                 elevationOffsetDegrees=2, azimuthOffsetDegrees=-4)]
    return scene(
        "sample-meadow-night", "Sample Meadow Night", "Fireworks over the meadow, one form after another.",
        viewID=MEADOW, seatID="scene-seat.step", dayCycleMode="fixed", fixedHour=22,
        fireworks={"version": 1, "programID": "sample-forms.v1", "revision": 1, "title": "Every Form",
                   "seed": 20261224, "durationSeconds": 95, "repeatMode": "once", "palette": "classic",
                   "stage": {"azimuthDegrees": 0, "elevationOffsetDegrees": 0}, "cues": cues},
        overrides={
            "customSeats": [{"id": "scene-seat.step", "title": "Front Step", "positionMeters": [0, 1.25, -1.4],
                             "yawDegrees": 0, "eyeHeightMeters": 1.25, "allowsOutsideRoom": False}],
            "roomInteractiveStates": {"lantern": "low", "screen": "open"},
            "roomSoundAdjustments": {"isEnabledByID": {"chime": False}},
            "viewSoundAdjustments": {"isEnabledByID": {"meadow-air": True}, "volumeByID": {"meadow-air": 0.3},
                                     "masterByRole": ["background", 0.8]},
            "viewAdjustments": {
                "realSkyEnabled": False, "starBrightnessOverride": 1.2, "starAzimuthOverride": 30,
                "milkyWayStyleOverride": "vivid", "milkyWayBrightnessOverride": 0.8,
                "milkyWayCenterAzimuthOverride": 60, "milkyWayCenterElevationOverride": 40,
                "milkyWayTiltOverride": 35, "moonEnabledOverride": True, "moonSizeScaleOverride": 1.5,
                "moonBrightnessOverride": 0.8, "moonIlluminationOverride": 0.3, "moonAzimuthOverride": -70,
                "moonElevationOverride": 25,
                "capabilityOverrides": {"groups": {
                    "fireworks": {"flags": {"enabled": True, "musicEnabled": False},
                                  "choices": {"program": "scene", "repeatMode": "interval"},
                                  "numbers": {"distance": 450, "repeatIntervalMinutes": 5, "sound": 0.75,
                                              "brightness": 0.85}},
                    "stars": {"numbers": {"twinkle": 1.2, "density": 6.5, "size": 1.1, "color": 0.8}},
                    "twilight": {"numbers": {"direction": -20, "strength": 0.6, "height": 1.2},
                                 "colors": {"color": [0.05, 0.03, 0.08]}},
                    "moon": {"numbers": {"cap": 0.8}},
                    "meteors": {"flags": {"enabled": True}, "numbers": {"interval": 4, "brightness": 1.2}},
                    "pointLights": {"flags": {"enabled": True}, "numbers": {"brightness": 1.4, "speed": 0.7}},
                    "mist": {"flags": {"enabled": True}, "numbers": {"density": 0.35, "startDistance": 20}},
                    "interactive/gate": {"choices": {"state": "open"}}}}}})


def storm_watch():
    return scene(
        "sample-storm-watch", "Sample Storm Watch", "The storm from the closed pavilion, with a drone show.",
        viewID=STORM, overrides={
            "roomInteractiveStates": {"screen": "half", "lantern": "full"},
            "viewAdjustments": {
                "viewDirectionOffsetDegrees": 8, "visibleSkyOffsetEV": 0.3, "roomLightingOffsetEV": -0.5,
                "contrastOffset": 0.05, "saturationOffset": -0.1,
                "droneShow": {"enabled": True, "showID": "living-earth", "brightness": 1, "repeatMode": "interval",
                              "repeatIntervalMinutes": 15, "musicEnabled": False,
                              "placement": {"azimuthDegrees": -40, "headingDegrees": 0, "distanceMeters": 320,
                                            "altitudeOffsetMeters": 20, "stageMode": "sky"}},
                "capabilityOverrides": {"groups": {
                    "cloudSea": {"flags": {"visible": True}, "numbers": {
                        "altitude": -60, "coverage": 0.9, "horizonReach": 10, "detail": 1.1, "wind": 9,
                        "direction": 60}},
                    "skyBody": {"choices": {"mode": "blackHole"}, "numbers": {
                        "azimuth": 20, "elevation": 30, "brightness": 1.2, "roll": 20, "flowSpeed": 1.5,
                        "glow": 1.4}}}}}})


def lake_rain():
    return scene(
        "sample-lake-rain", "Sample Lake in Rain", "Rain, lightning and a brown flood in the waterfall.",
        viewID=LAKE, overrides={
            "roomInteractiveStates": {"lantern": "full"},
            "viewAdjustments": {
                "sunlightEnabledOverride": True, "sunlightIlluminanceLuxOverride": 900,
                "sunlightTemperatureKelvinOverride": 6800, "sunPositionProgressOverride": 0.35,
                "rain": {"level": "heavy", "snow": "off", "soundStyle": "roof", "soundVolume": 0.5, "lightning": {
                    "enabled": True, "frequency": 0.4, "distanceKilometers": 2.5, "flashBrightness": 0.6}},
                "capabilityOverrides": {"groups": {
                    "interactive/lamp": {"choices": {"state": "bright"}}, "flowingWater/0": {
                    "flags": {"mist": True}, "numbers": {"whiteness": 1.2},
                    "colors": {"color": [0.24, 0.20, 0.13]}}}}}})


SAMPLES = {"meadow": meadow, "lake": lake, "storm": storm, "lagoon": lagoon, "drift": drift, "beach": beach,
           "pavilion": pavilion, "meadow-night": meadow_night, "storm-watch": storm_watch, "lake-rain": lake_rain}


def write_editable(name, directory, video=None):
    contents, files = pavilion(video) if name == "pavilion" else SAMPLES[name]()
    envelope = {
        "formatVersion": 1, "packageID": "place.sample-" + name, "contentVersion": "1.0.0",
        "minimumAppVersion": APP,
        "contents": {"destinationIDs": [], "spaceIDs": [], "experienceIDs": [], **contents}}
    for path, data in [("locusplace.json", json_bytes(envelope)), *files.items()]:
        target = directory / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    return directory


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("output_directory", type=Path, help="absent or empty directory")
    parser.add_argument("--only", choices=sorted(SAMPLES), action="append", help="write only this sample")
    parser.add_argument("--video", type=Path, metavar="MP4",
                        help="also put this silent looping video on the pavilion's wall (videoSurfaces)")
    options = parser.parse_args()
    output = options.output_directory.absolute()
    if output.exists() and any(output.iterdir()):
        raise SystemExit(f"refusing to write into a non-empty directory: {output}")
    output.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(ROOT / "tools"))
    from pack_locusplace import pack

    for name in options.only or SAMPLES:
        editable = write_editable(name, output / name, options.video)
        archive = output / (name + ".locusplace")
        pack(editable, archive, current_app_version=APP)
        print(f"VALID: {name} {archive.stat().st_size // 1000} KB -> {archive}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
