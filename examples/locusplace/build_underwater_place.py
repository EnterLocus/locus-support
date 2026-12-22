#!/usr/bin/env python3
"""Write an editable Package-v2 underwater View, Room and Scene example."""
from __future__ import annotations

import argparse
import json
import math
import random
import struct
import zlib
from pathlib import Path

from build_examples import PROVENANCE, json_bytes, png_chunk, room_payload, usdz_bytes


PACKAGE = "place.example-underwater"
VIEW = "destination.example-reef-bay"
ROOM = "space.example-underwater-pavilion"
SCENE = "scene.example-reef-pavilion"
SURFACE_METERS = 11.0
TAU = 2.0 * math.pi

# Surface class IDs from FlexibleModel.Surface (0..11).
SURFACE_INTERFACE = 1.0
SURFACE_SAND = 2.0
SURFACE_STONE = 3.0
SURFACE_PLUME = 5.0
SURFACE_SILK = 7.0
SURFACE_SHOAL = 9.0
SURFACE_SILVER = 10.0
SURFACE_RIBBON = 11.0


def underwater_panorama_png(width: int = 256, height: int = 128) -> bytes:
    """Smooth sunlit-surface to deep-water equirectangular gradient."""
    rows = []
    for y in range(height):
        v = y / max(height - 1, 1)  # 0 = zenith, 1 = nadir
        row = bytearray([0])
        if v < 0.48:
            t = v / 0.48
            r = int(170 * (1 - t) ** 1.6 + 22 * t)
            g = int(235 * (1 - t) ** 1.1 + 115 * t)
            b = int(248 * (1 - t) ** 0.7 + 168 * t)
        else:
            t = (v - 0.48) / 0.52
            r = int(22 * (1 - t) + 5 * t)
            g = int(115 * (1 - t) + 30 * t)
            b = int(168 * (1 - t) + 58 * t)
        for _ in range(width):
            row.extend((max(0, min(255, r)), max(0, min(255, g)), max(0, min(255, b)), 255))
        rows.append(bytes(row))
    return (
        b"\x89PNG\r\n\x1a\n"
        + png_chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
        + png_chunk(b"IDAT", zlib.compress(b"".join(rows), level=9))
        + png_chunk(b"IEND", b"")
    )


def _normalize(x: float, y: float, z: float) -> tuple[float, float, float]:
    length = math.sqrt(x * x + y * y + z * z)
    return (0.0, 1.0, 0.0) if length < 1e-8 else (x / length, y / length, z / length)


def _bed_height(x: float, z: float) -> float:
    r = math.hypot(x, z)
    basin = -1.25 + 0.055 * max(0.0, r - 4.2) ** 1.32
    basin = min(basin, 1.9)
    ripple = 0.09 * math.sin(0.55 * x + 0.35 * z) + 0.06 * math.cos(0.45 * z - 0.25 * x)
    return basin + ripple


class _FieldBuilder:
    def __init__(self) -> None:
        self.vertices = bytearray()
        self.indices: list[int] = []
        self.count = 0

    def vertex(
        self,
        pos: tuple[float, float, float],
        normal: tuple[float, float, float],
        color: tuple[float, float, float],
        surface: float,
        *,
        orbit_speed: float = 0.0,
        wave_phase: float = 0.0,
        disp: tuple[float, float, float] = (0.0, 0.0, 0.0),
        wave_freq: float = 0.0,
        uv: tuple[float, float] = (0.0, 0.0),
        vertical_travel: float = 0.0,
        heave_phase: float = 0.0,
        pivot: tuple[float, float] = (0.0, 0.0),
        pulse: tuple[float, float] = (0.0, 0.0),
    ) -> int:
        idx = self.count
        self.count += 1
        self.vertices.extend(
            struct.pack(
                "<24f",
                pos[0], pos[1], pos[2], orbit_speed,
                normal[0], normal[1], normal[2], surface,
                color[0], color[1], color[2], wave_phase,
                disp[0], disp[1], disp[2], wave_freq,
                uv[0], uv[1], vertical_travel, heave_phase,
                pivot[0], pivot[1], pulse[0], pulse[1],
            )
        )
        return idx

    def grid(self, width: int, height: int, sample) -> None:
        base = self.count
        for j in range(height + 1):
            v = j / height
            for i in range(width + 1):
                u = i / width
                sample(u, v)
                if i < width and j < height:
                    a = base + j * (width + 1) + i
                    b = a + (width + 1)
                    self.indices.extend((a, a + 1, b, b, a + 1, b + 1))

    def pack_patch(self, placement: int) -> bytes:
        header = struct.pack("<4I", self.count, len(self.indices), placement, 0)
        idx_bytes = struct.pack(f"<{len(self.indices)}I", *self.indices)
        return header + bytes(self.vertices) + idx_bytes


def _add_rock(builder: _FieldBuilder, rng: random.Random, cx: float, cz: float, rx: float, ry: float, rz: float) -> None:
    base_y = _bed_height(cx, cz) - 0.35
    shade = rng.uniform(0.75, 1.05)
    color = (0.34 * shade, 0.37 * shade, 0.36 * shade)
    seed_a = rng.uniform(0.0, TAU)
    seed_b = rng.uniform(0.0, TAU)

    def sample(u: float, v: float) -> None:
        theta = u * TAU
        phi = v * (math.pi * 0.52)
        crag = 1.0 + 0.16 * math.sin(3 * theta + seed_a) * math.sin(phi * 2) + 0.1 * math.cos(5 * theta + seed_b)
        sx = math.sin(phi) * math.cos(theta) * crag
        sy = math.cos(phi) * crag
        sz = math.sin(phi) * math.sin(theta) * crag
        nx, ny, nz = _normalize(sx / max(rx, 0.1), sy / max(ry, 0.1), sz / max(rz, 0.1))
        tint = 0.65 + 0.35 * max(0.0, ny)
        builder.vertex(
            (cx + sx * rx, base_y + sy * ry, cz + sz * rz),
            (nx, ny, nz),
            (color[0] * tint, color[1] * tint, color[2] * tint),
            SURFACE_STONE,
            uv=(u * 2.0, v * 2.0),
        )

    builder.grid(10, 6, sample)


def _add_kelp_blade(
    builder: _FieldBuilder,
    rng: random.Random,
    x: float,
    z: float,
    height: float,
    yaw: float,
) -> None:
    root_y = _bed_height(x, z) - 0.15
    ca, sa = math.cos(yaw), math.sin(yaw)
    phase = rng.uniform(0.0, TAU)
    freq = rng.uniform(0.95, 1.35)
    width_max = rng.uniform(0.11, 0.18)
    gold = rng.uniform(0.0, 1.0)
    base_col = (0.12 + 0.14 * gold, 0.34 + 0.18 * gold, 0.08 + 0.05 * (1 - gold))
    tip_col = (0.48 + 0.25 * gold, 0.62 + 0.16 * gold, 0.14)

    def sample(u: float, v: float) -> None:
        span = 2.0 * u - 1.0
        taper = math.sin(math.pi * (0.04 + 0.96 * v)) ** 0.72 * (1.0 - v) ** 0.25
        w = span * width_max * taper
        bend = 0.38 * v * v * math.sin(v * 3.6 + phase)
        px = x + ca * w - sa * bend
        py = root_y + height * v
        pz = z + sa * w + ca * bend
        nx, ny, nz = _normalize(-sa, 0.28, ca)
        col = tuple(base_col[k] * (1 - v) + tip_col[k] * v for k in range(3))
        weight = v * v
        builder.vertex(
            (px, py, pz),
            (nx, ny, nz),
            col,
            SURFACE_RIBBON,
            wave_phase=phase - v * 2.4,
            disp=(0.34 * weight, 0.04 * weight, 0.22 * weight),
            wave_freq=freq,
            uv=(v, span),
        )

    builder.grid(2, 12, sample)


def _add_coral(builder: _FieldBuilder, rng: random.Random, cx: float, cz: float) -> None:
    base_y = _bed_height(cx, cz) - 0.08
    palette = [
        (0.86, 0.34, 0.24),
        (0.76, 0.28, 0.56),
        (0.24, 0.68, 0.64),
        (0.92, 0.62, 0.22),
    ]
    col = rng.choice(palette)
    phase = rng.uniform(0.0, TAU)
    for b in range(5):
        angle = b * (TAU / 5.0) + rng.uniform(-0.3, 0.3)
        h = rng.uniform(0.45, 0.95)
        spread = rng.uniform(0.22, 0.42)
        dx, dz = math.cos(angle), math.sin(angle)
        px_perp, pz_perp = -dz, dx

        def sample(u: float, v: float) -> None:
            span = (2.0 * u - 1.0) * 0.14 * (0.35 + 0.65 * math.sin(v * math.pi * 0.85))
            px = cx + dx * spread * v + px_perp * span
            py = base_y + h * v
            pz = cz + dz * spread * v + pz_perp * span
            bright = 0.55 + 0.55 * v
            w = 0.035 * v * v
            builder.vertex(
                (px, py, pz),
                _normalize(dx, 0.7, dz),
                (col[0] * bright, col[1] * bright, col[2] * bright),
                SURFACE_PLUME,
                wave_phase=phase + b * 0.7 - v * 1.5,
                disp=(px_perp * w, 0.0, pz_perp * w),
                wave_freq=1.2,
                uv=(u, v),
            )

        builder.grid(2, 5, sample)


def _add_fish(
    builder: _FieldBuilder,
    rng: random.Random,
    radius: float,
    angle: float,
    y: float,
    length: float,
    orbit_speed: float,
    color: tuple[float, float, float],
    surface: float,
) -> None:
    cx = radius * math.sin(angle)
    cz = -radius * math.cos(angle)
    # Tangent pointing along +orbit_speed rotation around Y (x*cos + z*sin, -x*sin + z*cos).
    sign = 1.0 if orbit_speed >= 0 else -1.0
    tx, tz = sign * math.cos(angle), sign * math.sin(angle)
    rx, rz = -tz, tx  # lateral axis
    phase = rng.uniform(0.0, TAU)
    heave_phase = rng.uniform(0.0, TAU)
    freq = rng.uniform(5.5, 7.5)
    half_h = length * 0.24
    half_w = length * 0.10

    def sample(u: float, v: float) -> None:
        # u: 0 = nose, 1 = tail; v: 0..1 around cross-section.
        theta = v * TAU
        if u < 0.78:
            t = u / 0.78
            prof = math.sin(math.pi * max(0.02, min(0.98, t))) ** 0.75
            lat = half_w * prof * math.cos(theta)
            vert = half_h * prof * math.sin(theta)
        else:
            t = (u - 0.78) / 0.22
            lat = half_w * 0.15 * math.cos(theta)
            vert = half_h * (0.28 + 0.62 * t) * math.sin(theta)
        along = (0.45 - u) * length
        px = cx + tx * along + rx * lat
        py = y + vert
        pz = cz + tz * along + rz * lat
        nx, ny, nz = _normalize(rx * math.cos(theta), math.sin(theta), rz * math.cos(theta))
        belly = 0.72 + 0.28 * max(0.0, math.sin(theta))
        wag = max(0.0, (u - 0.3) / 0.7) ** 1.6 * (length * 0.14)
        builder.vertex(
            (px, py, pz),
            (nx, ny, nz),
            (color[0] * belly, color[1] * belly, color[2] * belly),
            surface,
            orbit_speed=orbit_speed,
            wave_phase=phase - u * 4.2,
            disp=(rx * wag, 0.0, rz * wag),
            wave_freq=freq,
            uv=(u, v),
            vertical_travel=0.22,
            heave_phase=heave_phase,
        )

    builder.grid(7, 6, sample)


def underwater_lfm() -> bytes:
    """Build a compact LFM1 underwater reef field with seabed, kelp, fish and water surface."""
    rng = random.Random(20261222)
    shell = _FieldBuilder()

    # 1. Rippled sandy seabed out to 42 m.
    def sample_floor(u: float, v: float) -> None:
        a, b = 2.0 * u - 1.0, 2.0 * v - 1.0
        x = a * (10.0 + 32.0 * (a ** 4))
        z = b * (10.0 + 32.0 * (b ** 4))
        y = _bed_height(x, z)
        ripple = 0.5 + 0.5 * math.cos(5.0 * z + math.sin(1.4 * x) * 1.6)
        tone = 0.86 + 0.12 * ripple
        shell.vertex(
            (x, y, z),
            _normalize(0.08 * math.sin(x), 1.0, 0.14 * math.cos(2.5 * z)),
            (0.86 * tone, 0.79 * tone, 0.62 * tone),
            SURFACE_SAND,
            uv=(x * 0.35, z * 0.35),
        )

    shell.grid(64, 64, sample_floor)

    # 2. Limestone reef rocks around the central clearing (r = 5.5..19 m).
    for i in range(28):
        angle = (i / 28.0) * TAU + rng.uniform(-0.14, 0.14)
        radius = rng.uniform(5.8, 17.5)
        cx, cz = radius * math.sin(angle), -radius * math.cos(angle)
        _add_rock(shell, rng, cx, cz, rng.uniform(1.0, 2.6), rng.uniform(0.7, 2.2), rng.uniform(1.0, 2.4))

    # 3. Swaying golden-green kelp clusters framing the view ahead and around the deck.
    for i in range(44):
        angle = rng.uniform(-math.pi * 0.85, math.pi * 0.85)
        radius = rng.uniform(5.4, 15.5)
        cx, cz = radius * math.sin(angle), -radius * math.cos(angle)
        for _ in range(3):
            ox, oz = rng.uniform(-0.6, 0.6), rng.uniform(-0.6, 0.6)
            _add_kelp_blade(shell, rng, cx + ox, cz + oz, rng.uniform(3.4, 8.2), rng.uniform(0.0, TAU))

    # 4. Coral clusters along foreground and midground rocks.
    for _ in range(34):
        angle = rng.uniform(-math.pi * 0.55, math.pi * 0.55)
        radius = rng.uniform(5.0, 12.2)
        _add_coral(shell, rng, radius * math.sin(angle), -radius * math.cos(angle))

    # 5. Orbiting reef fish schools.
    school_specs = [
        (7.5, 2.4, 0.16, (0.96, 0.72, 0.16), SURFACE_SHOAL, 14),
        (10.5, 3.8, -0.11, (0.28, 0.78, 0.92), SURFACE_SILVER, 16),
        (6.4, 1.6, 0.21, (0.95, 0.42, 0.22), SURFACE_SHOAL, 10),
    ]
    for base_r, base_y, speed, color, surf, count in school_specs:
        base_ang = rng.uniform(-0.6, 0.6)
        for k in range(count):
            _add_fish(
                shell,
                rng,
                radius=base_r + rng.uniform(-1.3, 1.3),
                angle=base_ang + (k / count) * 1.4 + rng.uniform(-0.08, 0.08),
                y=base_y + rng.uniform(-0.6, 0.8),
                length=rng.uniform(0.32, 0.56),
                orbit_speed=speed,
                color=color,
                surface=surf,
            )

    # 6. Continuous overhead water surface disk at y = SURFACE_METERS (surfaceClass = 1).
    def sample_surface(u: float, v: float) -> None:
        outer = max(0.0, (v - 0.8) / 0.2)
        radius = 24.0 * v + 36.0 * (v ** 3) + 260.0 * (outer ** 3)
        angle = 0.0 if u == 1.0 else u * TAU
        shell.vertex(
            (math.sin(angle) * radius, SURFACE_METERS, -math.cos(angle) * radius),
            (0.0, -1.0, 0.0),
            (0.0, 0.0, 0.0),
            SURFACE_INTERFACE,
        )

    shell.grid(96, 48, sample_surface)

    # 7. Outer perimeter walls closing the basin up to the surface disk.
    extent = 41.0
    for side in range(4):
        def sample_wall(u: float, v: float, s: int = side) -> None:
            t = (2.0 * u - 1.0) * extent
            if s == 0:
                x, z, n = t, -extent, (0.0, 0.0, 1.0)
            elif s == 1:
                x, z, n = extent, t, (-1.0, 0.0, 0.0)
            elif s == 2:
                x, z, n = -t, extent, (0.0, 0.0, -1.0)
            else:
                x, z, n = -extent, -t, (1.0, 0.0, 0.0)
            y = -1.5 + (SURFACE_METERS + 1.5) * v
            shell.vertex((x, y, z), n, (0.05, 0.16, 0.22), SURFACE_SAND)

        shell.grid(24, 8, sample_wall)

    return struct.pack("<4sIII", b"LFM1", 1, 0, 0) + shell.pack_patch(placement=1)


PAVILION_USDA = b"""#usda 1.0
(
    defaultPrim = "Root"
    upAxis = "Y"
    metersPerUnit = 1
)

def Xform "Root" {
    def Scope "Materials" {
        def Material "Limestone" {
            token outputs:surface.connect = </Root/Materials/Limestone/Shader.outputs:surface>
            def Shader "Shader" {
                uniform token info:id = "UsdPreviewSurface"
                color3f inputs:diffuseColor = (0.76, 0.74, 0.69)
                float inputs:roughness = 0.72
                float inputs:metallic = 0.0
                token outputs:surface
            }
        }
        def Material "DeckStone" {
            token outputs:surface.connect = </Root/Materials/DeckStone/Shader.outputs:surface>
            def Shader "Shader" {
                uniform token info:id = "UsdPreviewSurface"
                color3f inputs:diffuseColor = (0.64, 0.66, 0.64)
                float inputs:roughness = 0.78
                float inputs:metallic = 0.0
                token outputs:surface
            }
        }
        def Material "BronzeTrim" {
            token outputs:surface.connect = </Root/Materials/BronzeTrim/Shader.outputs:surface>
            def Shader "Shader" {
                uniform token info:id = "UsdPreviewSurface"
                color3f inputs:diffuseColor = (0.20, 0.22, 0.24)
                float inputs:roughness = 0.42
                float inputs:metallic = 0.45
                token outputs:surface
            }
        }
        def Material "BenchWood" {
            token outputs:surface.connect = </Root/Materials/BenchWood/Shader.outputs:surface>
            def Shader "Shader" {
                uniform token info:id = "UsdPreviewSurface"
                color3f inputs:diffuseColor = (0.52, 0.37, 0.24)
                float inputs:roughness = 0.62
                float inputs:metallic = 0.0
                token outputs:surface
            }
        }
    }

    # Enclosed dry cabin floor (z = -1.2 .. +2.0)
    def Cube "CabinFloor" (prepend apiSchemas = ["MaterialBindingAPI"]) {
        rel material:binding = </Root/Materials/Limestone>
        double size = 1
        double3 xformOp:translate = (0, -0.075, 0.4)
        double3 xformOp:scale = (5.2, 0.15, 3.2)
        uniform token[] xformOpOrder = ["xformOp:translate", "xformOp:scale"]
    }

    # Open submerged front terrace (z = -3.8 .. -1.2)
    def Cube "TerraceDeck" (prepend apiSchemas = ["MaterialBindingAPI"]) {
        rel material:binding = </Root/Materials/DeckStone>
        double size = 1
        double3 xformOp:translate = (0, -0.10, -2.5)
        double3 xformOp:scale = (6.0, 0.20, 2.6)
        uniform token[] xformOpOrder = ["xformOp:translate", "xformOp:scale"]
    }

    # Submerged terrace low border curbs (catch underwater caustics visibly)
    def Cube "TerraceCurbLeft" (prepend apiSchemas = ["MaterialBindingAPI"]) {
        rel material:binding = </Root/Materials/Limestone>
        double size = 1
        double3 xformOp:translate = (-2.85, 0.18, -2.5)
        double3 xformOp:scale = (0.30, 0.36, 2.6)
        uniform token[] xformOpOrder = ["xformOp:translate", "xformOp:scale"]
    }
    def Cube "TerraceCurbRight" (prepend apiSchemas = ["MaterialBindingAPI"]) {
        rel material:binding = </Root/Materials/Limestone>
        double size = 1
        double3 xformOp:translate = (2.85, 0.18, -2.5)
        double3 xformOp:scale = (0.30, 0.36, 2.6)
        uniform token[] xformOpOrder = ["xformOp:translate", "xformOp:scale"]
    }

    # Cabin roof slab with wide open front aperture
    def Cube "Roof" (prepend apiSchemas = ["MaterialBindingAPI"]) {
        rel material:binding = </Root/Materials/Limestone>
        double size = 1
        double3 xformOp:translate = (0, 2.98, 0.4)
        double3 xformOp:scale = (5.6, 0.18, 3.5)
        uniform token[] xformOpOrder = ["xformOp:translate", "xformOp:scale"]
    }

    # Back wall and low side dwarf walls
    def Cube "BackWall" (prepend apiSchemas = ["MaterialBindingAPI"]) {
        rel material:binding = </Root/Materials/Limestone>
        double size = 1
        double3 xformOp:translate = (0, 1.45, 2.02)
        double3 xformOp:scale = (5.2, 2.9, 0.16)
        uniform token[] xformOpOrder = ["xformOp:translate", "xformOp:scale"]
    }
    def Cube "LeftWall" (prepend apiSchemas = ["MaterialBindingAPI"]) {
        rel material:binding = </Root/Materials/Limestone>
        double size = 1
        double3 xformOp:translate = (-2.62, 0.42, 0.4)
        double3 xformOp:scale = (0.16, 0.84, 3.2)
        uniform token[] xformOpOrder = ["xformOp:translate", "xformOp:scale"]
    }
    def Cube "RightWall" (prepend apiSchemas = ["MaterialBindingAPI"]) {
        rel material:binding = </Root/Materials/Limestone>
        double size = 1
        double3 xformOp:translate = (2.62, 0.42, 0.4)
        double3 xformOp:scale = (0.16, 0.84, 3.2)
        uniform token[] xformOpOrder = ["xformOp:translate", "xformOp:scale"]
    }

    # Four corner columns framing the underwater reef view
    def Cube "PillarFL" (prepend apiSchemas = ["MaterialBindingAPI"]) {
        rel material:binding = </Root/Materials/BronzeTrim>
        double size = 1
        double3 xformOp:translate = (-2.15, 1.45, -1.15)
        double3 xformOp:scale = (0.14, 2.9, 0.14)
        uniform token[] xformOpOrder = ["xformOp:translate", "xformOp:scale"]
    }
    def Cube "PillarFR" (prepend apiSchemas = ["MaterialBindingAPI"]) {
        rel material:binding = </Root/Materials/BronzeTrim>
        double size = 1
        double3 xformOp:translate = (2.15, 1.45, -1.15)
        double3 xformOp:scale = (0.14, 2.9, 0.14)
        uniform token[] xformOpOrder = ["xformOp:translate", "xformOp:scale"]
    }
    def Cube "HeaderBeam" (prepend apiSchemas = ["MaterialBindingAPI"]) {
        rel material:binding = </Root/Materials/BronzeTrim>
        double size = 1
        double3 xformOp:translate = (0, 2.84, -1.15)
        double3 xformOp:scale = (4.44, 0.12, 0.14)
        uniform token[] xformOpOrder = ["xformOp:translate", "xformOp:scale"]
    }
    def Cube "PillarBL" (prepend apiSchemas = ["MaterialBindingAPI"]) {
        rel material:binding = </Root/Materials/BronzeTrim>
        double size = 1
        double3 xformOp:translate = (-2.55, 1.45, 1.95)
        double3 xformOp:scale = (0.14, 2.9, 0.14)
        uniform token[] xformOpOrder = ["xformOp:translate", "xformOp:scale"]
    }
    def Cube "PillarBR" (prepend apiSchemas = ["MaterialBindingAPI"]) {
        rel material:binding = </Root/Materials/BronzeTrim>
        double size = 1
        double3 xformOp:translate = (2.55, 1.45, 1.95)
        double3 xformOp:scale = (0.14, 2.9, 0.14)
        uniform token[] xformOpOrder = ["xformOp:translate", "xformOp:scale"]
    }

    # Timber viewing bench inside the dry cabin
    def Cube "Bench" (prepend apiSchemas = ["MaterialBindingAPI"]) {
        rel material:binding = </Root/Materials/BenchWood>
        double size = 1
        double3 xformOp:translate = (0, 0.44, 0.65)
        double3 xformOp:scale = (2.2, 0.10, 0.56)
        uniform token[] xformOpOrder = ["xformOp:translate", "xformOp:scale"]
    }
    def Cube "BenchLegL" (prepend apiSchemas = ["MaterialBindingAPI"]) {
        rel material:binding = </Root/Materials/BronzeTrim>
        double size = 1
        double3 xformOp:translate = (-0.90, 0.20, 0.65)
        double3 xformOp:scale = (0.10, 0.40, 0.46)
        uniform token[] xformOpOrder = ["xformOp:translate", "xformOp:scale"]
    }
    def Cube "BenchLegR" (prepend apiSchemas = ["MaterialBindingAPI"]) {
        rel material:binding = </Root/Materials/BronzeTrim>
        double size = 1
        double3 xformOp:translate = (0.90, 0.20, 0.65)
        double3 xformOp:scale = (0.10, 0.40, 0.46)
        uniform token[] xformOpOrder = ["xformOp:translate", "xformOp:scale"]
    }
}
"""


def build(root: Path) -> None:
    root.mkdir(parents=True, exist_ok=False)
    pano = underwater_panorama_png()

    # 1. Underwater View (flexibleMotion.underwater, Locus 2.0.1+)
    view_base = f"catalog/destinations/{VIEW}"
    files: dict[str, bytes] = {
        "locusplace.json": json_bytes({
            "formatVersion": 1,
            "packageID": PACKAGE,
            "contentVersion": "1.0.0",
            "minimumAppVersion": "2.0.2",
            "contents": {
                "destinationIDs": [VIEW],
                "spaceIDs": [ROOM],
                "experienceIDs": [],
                "sceneIDs": [SCENE],
            },
        }),
        f"{view_base}/destination.json": json_bytes({
            "formatVersion": 2,
            "id": VIEW,
            "title": "Sunlit Reef Basin",
            "caption": "A synthetic underwater reef with swaying kelp, orbiting fish and a sunlit water surface.",
            "panorama": {
                "path": "panorama.png",
                "projection": "equirectangular",
                "width": 256,
                "height": 128,
                "initialYawDegrees": 0,
            },
            "skyRadiusMeters": 1600,
            "flexibleMotion": {
                "path": "current.lfm",
                "speed": 1.0,
                "spanMeters": [8, 8],
                "underwater": {
                    "surfaceMeters": SURFACE_METERS,
                    "extinction": [0.21, 0.115, 0.085],
                    "sunDirection": [0.28, 0.88, -0.38],
                    "caustics": 2.1,
                    "shafts": 1.45,
                    "roomInfluence": 0.72,
                },
            },
            "thumbnail": "thumbnail.png",
            "provenance": "provenance.json",
        }),
        f"{view_base}/panorama.png": pano,
        f"{view_base}/thumbnail.png": pano,
        f"{view_base}/current.lfm": underwater_lfm(),
        f"{view_base}/provenance.json": json_bytes(PROVENANCE),
    }

    # 2. Observation Room with a dry cabin and submerged front terrace (underwaterInterior, Locus 2.0.2+)
    room_base = f"catalog/spaces/{ROOM}"
    files.update(room_payload(ROOM))
    files[f"{room_base}/scene.usdz"] = usdz_bytes(PAVILION_USDA)
    room = json.loads(files[f"{room_base}/space.json"])
    room["title"] = "Reef Observation Deck"
    room["destinationOpenings"] = [
        {
            "id": "front",
            "transform": {
                "translationMeters": [0, 1.45, -1.15],
                "orientationXYZW": [0, 0, 0, 1],
            },
            "widthMeters": 5.0,
            "heightMeters": 2.8,
        }
    ]
    room["underwaterInterior"] = {
        "dry": True,
        "boxes": [
            {
                "minMeters": [-2.6, -0.1, -1.2],
                "maxMeters": [2.6, 2.9, 2.0],
            }
        ],
    }
    room["quality"] = {
        "status": "unverified",
        "triangleCount": 180,
        "materialCount": 4,
        "entityCount": 17,
        "maxTextureDimension": 0,
    }
    files[f"{room_base}/space.json"] = json_bytes(room)
    files[f"{room_base}/teleport-points.json"] = json_bytes({
        "houses": {
            ROOM: [
                {
                    "id": "seat.cabin",
                    "title": "Dry Cabin",
                    "anchorXZ": [0.5, 0.85],
                    "sourceFloorOffset": 0.0,
                    "eyeHeight": 1.32,
                    "yawRadians": 0.0,
                },
                {
                    "id": "seat.terrace",
                    "title": "Submerged Terrace",
                    "anchorXZ": [0.5, 0.22],
                    "sourceFloorOffset": 0.0,
                    "eyeHeight": 1.25,
                    "yawRadians": 0.0,
                },
            ]
        }
    })

    # 3. Scene pairing both with visibility and Room air overrides (Locus 2.0.2+)
    scene_base = f"catalog/scenes/{SCENE}"
    files[f"{scene_base}/scene.json"] = json_bytes({
        "formatVersion": 1,
        "id": SCENE,
        "title": "Sunlit Reef Deck",
        "description": "Sit inside a dry observation cabin looking out over a submerged stone terrace and reef.",
        "provenance": "provenance.json",
        "roomID": ROOM,
        "viewID": VIEW,
        "seatID": "seat.cabin",
        "dayCycleMode": "fixed",
        "fixedHour": 14,
        "thumbnail": "thumbnail.png",
        "overrides": {
            "viewAdjustments": {
                "capabilityOverrides": {
                    "groups": {
                        "underwater": {
                            "numbers": {"visibility": 18},
                        }
                    }
                }
            },
            "roomCapabilityOverrides": {
                "groups": {
                    "underwaterInterior": {
                        "flags": {"dry": True},
                    }
                }
            },
        },
    })
    files[f"{scene_base}/thumbnail.png"] = pano
    files[f"{scene_base}/provenance.json"] = json_bytes(PROVENANCE)

    for name, data in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new editable package directory")
    build(parser.parse_args().output)
