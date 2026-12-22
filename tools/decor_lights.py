#!/usr/bin/env python3
"""Compile a Decor Lights layout into an `.ldec` track for a Locus Scene.

A layout (JSON) names light strings, icicle lights, wraps, spiral trees, lit
foliage and wireframe figures (sleigh, reindeer, snowman, gift, candy cane,
star, snowflake) in one Room's own space: metres, Y up, the frame the Room's
`scene.usdz` is authored in. This tool turns it into one `LDEC v1` track:
every bulb has a place, a size and a looping light timeline, and nothing
moves. A Scene names the track in `decorLights` (`scene.json` of a
`.locusplace` Scene package), so the Room itself is not changed.

    python3 decor_lights.py build LAYOUT.json -o lights.ldec
    python3 decor_lights.py inspect lights.ldec [--room space.my-room]
    python3 decor_lights.py preview LAYOUT.json -o preview.png \
        --eye=0,1.6,14 --target=0,2,0 [--geo ROOM_BOXES.json]

The layout fields, the track's byte layout and the App's rules are in the
Locus `.locusplace` format reference, section "Decor Lights".

Standard library only for `build` and `inspect` (Python 3.9 or later); the
preview needs numpy and Pillow.
"""

from __future__ import annotations

import argparse
import json
import math
import random
import struct
import zlib
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

TICKS_PER_SECOND = 100
LIGHT_HOLD = 0
LIGHT_LINEAR = 1

# LDEC v1, little-endian: one definition, shared with the validator's reader.
from decor_lights_track import (  # noqa: E402
    BULB_FLAG_YARD, BULB_FMT, HEADER_FMT, KEY_FMT, MAGIC, VERSION, room_key)

Vec3 = Tuple[float, float, float]
RGB = Tuple[int, int, int]

# A track this size keeps a whole house of lights well inside the renderer's
# cap (32,768 points) and under one megabyte.
MAX_BULBS = 12000
MAX_LIGHT_KEYS_PER_BULB = 40

COLORS: Dict[str, RGB] = {
    "warm": (255, 176, 92),
    "candle": (255, 150, 60),
    "cool": (196, 224, 255),
    "white": (255, 244, 228),
    "red": (255, 36, 28),
    "green": (40, 226, 84),
    "blue": (48, 110, 255),
    "amber": (255, 160, 30),
    "pink": (255, 64, 160),
    "gold": (255, 200, 70),
    "orange": (255, 110, 20),
    "ice": (150, 210, 255),
}

# Half-size of a bulb with its glow, in metres. A roofline wears the big
# coloured bulbs of a traditional eave string; a figure or a tree is drawn in
# fairy lights.
BULB_SIZES: Dict[str, float] = {
    "mini": 0.010,
    "standard": 0.016,
    "large": 0.028,
    "globe": 0.036,
}
DEFAULT_BULB: Dict[str, str] = {
    "string": "standard",
    "zigzag": "globe",
    "icicles": "mini",
    "curtain": "mini",
    "wrap": "mini",
    "tree": "mini",
    "canopy": "mini",
    "figure": "standard",
}

PALETTES: Dict[str, List[str]] = {
    "warm": ["warm"],
    "cool": ["cool"],
    "ice": ["ice", "cool"],
    "classic": ["red", "green", "amber", "blue", "pink"],
    "redgreen": ["red", "green"],
    "redwhite": ["red", "white"],
    "gold": ["gold"],
    "candy": ["red", "red", "white", "white"],
}


class Bulb:
    """One light point: fixed position, starting colour, and how it animates."""

    __slots__ = ("pos", "rgb", "intensity", "anim", "along", "group", "seed", "size", "yard")

    def __init__(self, pos: Vec3, rgb: RGB, intensity: float, anim: Dict[str, object],
                 along: float, group: int, seed: int) -> None:
        self.pos = (float(pos[0]), float(pos[1]), float(pos[2]))
        self.rgb = rgb
        self.intensity = float(intensity)
        self.anim = anim
        # Position along the element in 0...1, for effects that travel.
        self.along = float(along)
        self.group = int(group)
        self.seed = int(seed)
        # Set by `build_bulbs` from the element, unless the element chose one itself.
        self.size: Optional[float] = None
        self.yard = False


# ---------------------------------------------------------------- geometry

def _v(p: Sequence[float]) -> Vec3:
    if len(p) != 3 or not all(isinstance(c, (int, float)) and math.isfinite(c) for c in p):
        raise ValueError("expected three finite numbers, got %r" % (p,))
    return (float(p[0]), float(p[1]), float(p[2]))


def _add(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _sub(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _mul(a: Vec3, s: float) -> Vec3:
    return (a[0] * s, a[1] * s, a[2] * s)


def _len(a: Vec3) -> float:
    return math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])


def _lerp(a: Vec3, b: Vec3, t: float) -> Vec3:
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


def polyline_length(points: Sequence[Vec3]) -> float:
    return sum(_len(_sub(points[i + 1], points[i])) for i in range(len(points) - 1))


def resample(points: Sequence[Vec3], spacing: float) -> List[Vec3]:
    """Points every `spacing` metres along a polyline, both ends included."""
    if spacing <= 0:
        raise ValueError("spacing must be positive")
    if len(points) < 2:
        return list(points)
    total = polyline_length(points)
    if total <= 1e-9:
        return [points[0]]
    count = max(1, int(round(total / spacing)))
    step = total / count
    out: List[Vec3] = []
    seg = 0
    seg_start = 0.0
    seg_len = _len(_sub(points[1], points[0]))
    for i in range(count + 1):
        d = min(i * step, total)
        while seg < len(points) - 2 and d > seg_start + seg_len + 1e-9:
            seg_start += seg_len
            seg += 1
            seg_len = _len(_sub(points[seg + 1], points[seg]))
        t = 0.0 if seg_len <= 1e-9 else min(max((d - seg_start) / seg_len, 0.0), 1.0)
        out.append(_lerp(points[seg], points[seg + 1], t))
    return out


def sagged(points: Sequence[Vec3], sag: float, steps: int = 16) -> List[Vec3]:
    """Each span hangs `sag` metres at its middle, like a string between hooks."""
    if sag <= 0 or len(points) < 2:
        return list(points)
    out: List[Vec3] = []
    for i in range(len(points) - 1):
        a, b = points[i], points[i + 1]
        for s in range(steps):
            t = s / float(steps)
            p = _lerp(a, b, t)
            out.append((p[0], p[1] - sag * 4.0 * t * (1.0 - t), p[2]))
    out.append(points[-1])
    return out


def hooks(points: Sequence[Vec3], every: float) -> List[Vec3]:
    """Extra hanging points about every `every` metres, so a long run swags evenly."""
    out: List[Vec3] = [points[0]]
    for i in range(len(points) - 1):
        a, b = points[i], points[i + 1]
        spans = max(1, int(round(_len(_sub(b, a)) / every)))
        for s in range(1, spans + 1):
            out.append(_lerp(a, b, s / float(spans)))
    return out


def _place(local: Vec3, position: Vec3, yaw_degrees: float, scale: float) -> Vec3:
    """Figure space (x right, y up, z toward the viewer) into Room space."""
    yaw = math.radians(yaw_degrees)
    c, s = math.cos(yaw), math.sin(yaw)
    x, y, z = local[0] * scale, local[1] * scale, local[2] * scale
    return (position[0] + x * c + z * s, position[1] + y, position[2] - x * s + z * c)


# ------------------------------------------------------------------ figures
# Side or front outlines in metres at scale 1, standing on y = 0.

REINDEER_BODY = [
    (-0.48, 0.00), (-0.40, 0.00), (-0.37, 0.30), (-0.30, 0.56), (0.18, 0.56),
    (0.23, 0.28), (0.21, 0.00), (0.29, 0.00), (0.33, 0.30), (0.38, 0.62),
    (0.47, 0.92), (0.60, 1.00), (0.74, 1.00), (0.73, 1.09), (0.60, 1.19),
    (0.52, 1.28), (0.47, 1.15), (0.33, 0.93), (0.20, 0.83), (-0.30, 0.81),
    (-0.46, 0.75), (-0.55, 0.80), (-0.51, 0.66), (-0.51, 0.40), (-0.48, 0.00),
]
REINDEER_ANTLER = [
    [(0.53, 1.24), (0.49, 1.44), (0.38, 1.60)],
    [(0.49, 1.44), (0.60, 1.56)],
    [(0.44, 1.52), (0.33, 1.47)],
]
REINDEER_NOSE = (0.76, 1.03)

SLEIGH_BODY = [
    (-0.85, 0.35), (0.45, 0.35), (0.74, 0.48), (0.86, 0.72), (0.80, 0.93),
    (0.66, 0.98), (0.62, 0.84), (0.50, 0.70), (0.05, 0.62), (-0.50, 0.68),
    (-0.74, 0.98), (-0.90, 1.12), (-1.00, 1.04), (-0.92, 0.82), (-0.85, 0.35),
]
SLEIGH_RUNNER = [
    (-1.00, 0.04), (0.72, 0.04), (0.96, 0.14), (1.07, 0.36), (1.00, 0.55), (0.88, 0.58),
]
SLEIGH_STRUTS = [[(-0.55, 0.04), (-0.55, 0.35)], [(0.30, 0.04), (0.30, 0.35)]]


def _circle(cx: float, cy: float, r: float, n: int = 40,
            start: float = 0.0, sweep: float = 2.0 * math.pi) -> List[Tuple[float, float]]:
    return [(cx + r * math.cos(start + sweep * i / n), cy + r * math.sin(start + sweep * i / n))
            for i in range(n + 1)]


def _figure_strokes(kind: str, depth: float) -> List[Tuple[List[Vec3], str, float]]:
    """Strokes of one figure as (polyline in figure space, colour name, spacing scale)."""
    strokes: List[Tuple[List[Vec3], str, float]] = []

    def both_sides(outline: Sequence[Tuple[float, float]], colour: str, half: float) -> None:
        for z in (-half, half):
            strokes.append(([(x, y, z) for x, y in outline], colour, 1.0))

    def ties(points: Sequence[Tuple[float, float]], colour: str, half: float) -> None:
        for x, y in points:
            strokes.append(([(x, y, -half), (x, y, half)], colour, 1.0))

    if kind == "reindeer":
        half = depth if depth > 0 else 0.10
        both_sides(REINDEER_BODY, "warm", half)
        for branch in REINDEER_ANTLER:
            both_sides(branch, "gold", half * 0.9)
        ties([(-0.30, 0.81), (0.20, 0.83)], "warm", half)
        strokes.append(([(REINDEER_NOSE[0], REINDEER_NOSE[1], 0.0)], "red", 1.0))
        strokes.append(([(0.36, 0.90, -half), (0.42, 0.74, 0.0), (0.36, 0.90, half)], "red", 1.0))
    elif kind == "sleigh":
        half = depth if depth > 0 else 0.36
        both_sides(SLEIGH_BODY, "red", half)
        both_sides(SLEIGH_RUNNER, "gold", half + 0.06)
        for strut in SLEIGH_STRUTS:
            both_sides(strut, "gold", half + 0.06)
        ties([(-0.85, 0.35), (0.45, 0.35), (-0.90, 1.12), (0.66, 0.98), (0.05, 0.62)], "red", half)
    elif kind == "snowman":
        for cy, r in ((0.32, 0.32), (0.83, 0.24), (1.21, 0.17)):
            ring = _circle(0.0, cy, r, 44)
            strokes.append(([(x, y, 0.0) for x, y in ring], "white", 1.0))
            strokes.append(([(0.0, y, x) for x, y in ring], "white", 1.0))
        brim = [(-0.22, 1.36), (0.22, 1.36)]
        hat = [(-0.13, 1.36), (-0.13, 1.60), (0.13, 1.60), (0.13, 1.36)]
        strokes.append(([(x, y, 0.0) for x, y in brim], "blue", 1.0))
        strokes.append(([(x, y, 0.0) for x, y in hat], "blue", 1.0))
        strokes.append(([(x, y, 0.19) for x, y in _circle(0.0, 1.035, 0.165, 20, math.pi, math.pi)],
                        "red", 1.0))
        strokes.append(([(0.0, 1.20, 0.17), (0.0, 1.19, 0.30)], "orange", 0.6))
        for ex in (-0.06, 0.06):
            strokes.append(([(ex, 1.26, 0.16)], "blue", 1.0))
        for side in (-1.0, 1.0):
            strokes.append(([(side * 0.22, 0.90, 0.0), (side * 0.50, 1.10, 0.0),
                             (side * 0.58, 1.22, 0.0)], "gold", 1.0))
    elif kind == "gift":
        h = 0.5
        for y in (0.0, 1.0):
            strokes.append(([(-h, y, -h), (h, y, -h), (h, y, h), (-h, y, h), (-h, y, -h)], "green", 1.0))
        for x, z in ((-h, -h), (h, -h), (h, h), (-h, h)):
            strokes.append(([(x, 0.0, z), (x, 1.0, z)], "green", 1.0))
        strokes.append(([(0.0, 0.0, h), (0.0, 1.0, h), (0.0, 1.0, -h), (0.0, 0.0, -h)], "gold", 1.0))
        strokes.append(([(h, 0.0, 0.0), (h, 1.0, 0.0), (-h, 1.0, 0.0), (-h, 0.0, 0.0)], "gold", 1.0))
        for side in (-1.0, 1.0):
            loop = [(side * 0.30 * math.sin(a) * (1.0 + 0.2 * math.cos(a)),
                     1.0 + 0.24 * (1.0 - math.cos(a)) * 0.5 + 0.02, 0.0)
                    for a in [math.pi * 2.0 * i / 14 for i in range(15)]]
            strokes.append((loop, "gold", 0.8))
    elif kind == "candy_cane":
        stem = [(0.0, 0.0, 0.0), (0.0, 0.74, 0.0)]
        hook = [(0.12 + x, 0.74 + y, 0.0) for x, y in
                [(-0.12 * math.cos(a), 0.12 * math.sin(a)) for a in
                 [math.pi * i / 12 for i in range(13)]]]
        strokes.append((stem + hook[1:], "candy", 1.0))
    elif kind == "star":
        pts = []
        for i in range(11):
            a = math.pi / 2.0 + i * math.pi / 5.0
            r = 0.5 if i % 2 == 0 else 0.2
            pts.append((r * math.cos(a), 0.5 + r * math.sin(a), 0.0))
        strokes.append((pts, "gold", 1.0))
    elif kind == "snowflake":
        for i in range(6):
            a = i * math.pi / 3.0
            ca, sa = math.cos(a), math.sin(a)
            strokes.append(([(0.0, 0.5, 0.0), (0.5 * ca, 0.5 + 0.5 * sa, 0.0)], "ice", 1.0))
            for r in (0.26, 0.38):
                for side in (-1.0, 1.0):
                    b = a + side * math.pi / 4.0
                    strokes.append(([(r * ca, 0.5 + r * sa, 0.0),
                                     (r * ca + 0.11 * math.cos(b), 0.5 + r * sa + 0.11 * math.sin(b), 0.0)],
                                    "ice", 1.0))
    elif kind == "bell":
        # 3D flared Christmas bell standing in y = 0..1.0, centred on x = z = 0.
        profile = [
            (0.00, 0.86), (0.14, 0.84), (0.21, 0.72), (0.25, 0.52),
            (0.32, 0.32), (0.43, 0.17), (0.46, 0.14),
        ]
        # Two crossed vertical silhouettes (XY and ZY) so it reads in 3D from any seat.
        for side in (-1.0, 1.0):
            strokes.append(([(side * r, y, 0.0) for r, y in profile], "gold", 1.0))
            strokes.append(([(0.0, y, side * r) for r, y in profile], "gold", 1.0))
        # Horizontal rings at lip, waist and crown shoulder.
        for ry, rr, col, n in ((0.14, 0.46, "gold", 32), (0.18, 0.41, "white", 28),
                               (0.48, 0.26, "gold", 22), (0.78, 0.18, "gold", 16)):
            ring = _circle(0.0, 0.0, rr, n)
            strokes.append(([(x, ry, z) for x, z in ring], col, 1.0))
        # Crown suspension loop.
        loop = _circle(0.0, 0.93, 0.07, 14)
        strokes.append(([(x, y, 0.0) for x, y in loop], "gold", 0.8))
        # Hanging clapper stem + glowing ball.
        strokes.append(([(0.0, 0.45, 0.0), (0.0, 0.11, 0.0)], "warm", 1.0))
        clapper = _circle(0.0, 0.07, 0.07, 12)
        strokes.append(([(x, y, 0.0) for x, y in clapper], "warm", 0.75))
        strokes.append(([(0.0, y, x) for x, y in clapper], "warm", 0.75))
    elif kind == "bow":
        # Sculpted 3D holiday ribbon bow with two plump loops, centre knot and V-notched tails.
        half = depth if depth > 0 else 0.09
        for side in (-1.0, 1.0):
            for z in (-half, half):
                loop_pts = []
                for i in range(25):
                    a = 2.0 * math.pi * i / 24.0
                    # Plump teardrop loop extending outward from the centre knot (0, 0.62).
                    s = 0.5 * (1.0 - math.cos(a))
                    lx = side * (0.06 + 0.56 * s)
                    ly = 0.62 + 0.28 * math.sin(a) * (0.35 + 0.65 * s) + 0.07 * s
                    loop_pts.append((lx, ly, z))
                strokes.append((loop_pts, "red", 1.0))
            # Outer crest tie giving the loop 3D thickness.
            strokes.append(([(side * 0.62, 0.69, -half), (side * 0.62, 0.69, half)], "red", 0.9))
            # Sweeping curved ribbon tail with a festive swallowtail notch at the bottom.
            outer_tail = [
                (side * 0.06, 0.55, 0.0), (side * 0.18, 0.40, 0.02),
                (side * 0.30, 0.22, 0.03), (side * 0.42, 0.02, 0.02),
            ]
            inner_tail = [
                (side * 0.02, 0.52, 0.0), (side * 0.11, 0.36, 0.02),
                (side * 0.21, 0.19, 0.03), (side * 0.28, 0.02, 0.02),
            ]
            notch = [(side * 0.42, 0.02, 0.02), (side * 0.34, 0.10, 0.025), (side * 0.28, 0.02, 0.02)]
            strokes.append((outer_tail, "red", 1.0))
            strokes.append((inner_tail, "red", 1.0))
            strokes.append((notch, "red", 0.85))
        # Central ribbon knot ring (front + back).
        knot = _circle(0.0, 0.62, 0.095, 16)
        strokes.append(([(x, y, half) for x, y in knot], "gold", 0.8))
        strokes.append(([(x, y, -half) for x, y in knot], "gold", 0.8))
    else:
        raise ValueError("unknown figure: %r" % kind)
    return strokes


# ----------------------------------------------------------------- elements

def _palette(name_or_list: object) -> List[RGB]:
    if isinstance(name_or_list, str):
        if name_or_list in PALETTES:
            return [COLORS[c] for c in PALETTES[name_or_list]]
        if name_or_list in COLORS:
            return [COLORS[name_or_list]]
        raise ValueError("unknown palette or colour: %r" % name_or_list)
    if isinstance(name_or_list, list) and name_or_list:
        out: List[RGB] = []
        for item in name_or_list:
            if isinstance(item, str):
                out.extend(_palette(item) if item in PALETTES else [COLORS[item]])
            else:
                out.append((int(item[0]), int(item[1]), int(item[2])))
        return out
    raise ValueError("palette must be a name or a non-empty list")


def bulb_size(value: object) -> float:
    """A named bulb size, or a half-size in metres."""
    if isinstance(value, str):
        if value not in BULB_SIZES:
            raise ValueError("unknown bulb size: %r" % value)
        return BULB_SIZES[value]
    size = float(value)  # type: ignore[arg-type]
    if not 0.004 <= size <= 0.08:
        raise ValueError("a bulb's half-size must be between 0.004 and 0.08 m")
    return size


def _seed(element_id: str, index: int = 0) -> int:
    return zlib.crc32(("%s#%d" % (element_id, index)).encode("utf-8")) & 0x7FFFFFFF


def _strand(points: Sequence[Vec3], element: Dict[str, object], element_id: str,
            default_palette: str, default_spacing: float, start_index: int = 0) -> List[Bulb]:
    colours = _palette(element.get("palette", default_palette))
    anim = dict(element.get("anim") or {"kind": "steady"})
    intensity = float(element.get("intensity", 1.0))
    run = int(element.get("colorRun", 1))
    pts = resample(points, float(element.get("spacing", default_spacing)))
    n = max(len(pts) - 1, 1)
    bulbs = []
    for i, p in enumerate(pts):
        k = start_index + i
        colour_index = (k // max(run, 1)) % len(colours)
        bulbs.append(Bulb(p, colours[colour_index], intensity, anim,
                          i / float(n), colour_index, _seed(element_id, k)))
    return bulbs


def build_element(element: Dict[str, object], index: int) -> List[Bulb]:
    kind = element.get("kind")
    element_id = str(element.get("id") or "%s-%d" % (kind, index))
    if kind == "string":
        points = [_v(p) for p in element["points"]]  # type: ignore[index]
        if element.get("closed"):
            points.append(points[0])
        if element.get("swagEvery"):
            points = hooks(points, float(element["swagEvery"]))  # type: ignore[arg-type]
        return _strand(sagged(points, float(element.get("sag", 0.0))), element, element_id, "warm", 0.14)

    if kind == "zigzag":
        # Bistro strings crossing back and forth between two rails.
        a0, a1 = _v(element["railA"][0]), _v(element["railA"][1])  # type: ignore[index]
        b0, b1 = _v(element["railB"][0]), _v(element["railB"][1])  # type: ignore[index]
        crossings = max(2, int(element.get("crossings", 6)))
        points = []
        for i in range(crossings + 1):
            t = i / float(crossings)
            points.append(_lerp(a0, a1, t) if i % 2 == 0 else _lerp(b0, b1, t))
        return _strand(sagged(points, float(element.get("sag", 0.18))), element, element_id, "warm", 0.2)

    if kind == "icicles":
        points = [_v(p) for p in element["points"]]  # type: ignore[index]
        tops = resample(points, float(element.get("spacing", 0.09)))
        lengths = [float(x) for x in element.get("lengths", [0.22, 0.40, 0.14, 0.55, 0.30, 0.18, 0.46])]  # type: ignore[union-attr]
        drop_spacing = float(element.get("dropSpacing", 0.04))
        colours = _palette(element.get("palette", "ice"))
        anim = dict(element.get("anim") or {"kind": "sparkle", "perMinute": 5})
        intensity = float(element.get("intensity", 1.0))
        bulbs = []
        n = max(len(tops) - 1, 1)
        for i, top in enumerate(tops):
            length = lengths[i % len(lengths)]
            steps = max(1, int(round(length / drop_spacing)))
            for j in range(steps + 1):
                p = (top[0], top[1] - j * length / steps, top[2])
                # Each drop fades toward its tip, like a real icicle strand.
                fade = 1.0 - 0.45 * (j / float(steps))
                bulbs.append(Bulb(p, colours[i % len(colours)], intensity * fade, anim,
                                  i / float(n), i % len(colours), _seed(element_id, i * 64 + j)))
        return bulbs

    if kind == "curtain":
        points = [_v(p) for p in element["points"]]  # type: ignore[index]
        tops = resample(points, float(element.get("spacing", 0.16)))
        drop = float(element["drop"])  # type: ignore[arg-type]
        drop_spacing = float(element.get("dropSpacing", 0.12))
        colours = _palette(element.get("palette", "warm"))
        anim = dict(element.get("anim") or {"kind": "twinkle", "perMinute": 4})
        intensity = float(element.get("intensity", 0.9))
        bulbs = []
        steps = max(1, int(round(drop / drop_spacing)))
        n = max(len(tops) - 1, 1)
        for i, top in enumerate(tops):
            for j in range(steps + 1):
                p = (top[0], top[1] - j * drop / steps, top[2])
                bulbs.append(Bulb(p, colours[(i + j) % len(colours)], intensity, anim,
                                  i / float(n), (i + j) % len(colours), _seed(element_id, i * 256 + j)))
        return bulbs

    if kind == "wrap":
        a, b = _v(element["from"]), _v(element["to"])  # type: ignore[arg-type]
        radius = float(element["radius"])  # type: ignore[arg-type]
        turns = float(element.get("turns", 6.0))
        axis = _sub(b, a)
        height = _len(axis)
        if height <= 1e-6:
            raise ValueError("wrap needs two different end points")
        ax = _mul(axis, 1.0 / height)
        # Any two unit vectors square to the axis.
        ref = (1.0, 0.0, 0.0) if abs(ax[0]) < 0.9 else (0.0, 0.0, 1.0)
        u = (ax[1] * ref[2] - ax[2] * ref[1], ax[2] * ref[0] - ax[0] * ref[2], ax[0] * ref[1] - ax[1] * ref[0])
        u = _mul(u, 1.0 / _len(u))
        w = (ax[1] * u[2] - ax[2] * u[1], ax[2] * u[0] - ax[0] * u[2], ax[0] * u[1] - ax[1] * u[0])
        steps = max(8, int(turns * 28))
        helix = []
        for i in range(steps + 1):
            t = i / float(steps)
            ang = 2.0 * math.pi * turns * t
            centre = _add(a, _mul(axis, t))
            helix.append(_add(centre, _add(_mul(u, radius * math.cos(ang)), _mul(w, radius * math.sin(ang)))))
        return _strand(helix, element, element_id, "warm", 0.09)

    if kind == "tree":
        base = _v(element["base"])  # type: ignore[arg-type]
        height = float(element["height"])  # type: ignore[arg-type]
        radius = float(element.get("radius", height * 0.34))
        turns = float(element.get("turns", max(4.0, height * 3.2)))
        steps = int(turns * 36)
        spiral = []
        for i in range(steps + 1):
            t = i / float(steps)
            ang = 2.0 * math.pi * turns * t
            r = radius * (1.0 - t)
            spiral.append((base[0] + r * math.cos(ang), base[1] + height * t, base[2] + r * math.sin(ang)))
        bulbs = _strand(spiral, element, element_id, "green", 0.07)
        ornaments = dict(element)
        ornaments["palette"] = element.get("ornaments", "classic")
        ornaments["anim"] = element.get("ornamentAnim") or {"kind": "twinkle", "perMinute": 6}
        ornaments["intensity"] = float(element.get("ornamentIntensity", 1.25))
        rng = random.Random(_seed(element_id, 9001))
        count = int(element.get("ornamentCount", max(12, int(height * 26))))
        colours = _palette(ornaments["palette"])
        for i in range(count):
            t = 0.04 + 0.88 * rng.random()
            ang = rng.random() * 2.0 * math.pi
            r = radius * (1.0 - t) * 1.04
            p = (base[0] + r * math.cos(ang), base[1] + height * t, base[2] + r * math.sin(ang))
            bulbs.append(Bulb(p, colours[i % len(colours)], float(ornaments["intensity"]),
                              dict(ornaments["anim"]), t, i % len(colours), _seed(element_id, 5000 + i)))
            bulbs[-1].size = bulb_size(element.get("ornamentBulb", "large"))
        if element.get("star", True):
            size = float(element.get("starSize", max(0.16, height * 0.10)))
            top = (base[0], base[1] + height, base[2])
            yaw = float(element.get("starYawDegrees", 0.0))
            # Two crossed stars, so the topper reads as a star from any seat.
            for turn in (0.0, 90.0):
                for stroke, _, _ in _figure_strokes("star", 0.0):
                    star_pts = [_place((x, y - 0.18, z), top, yaw + turn, size) for x, y, z in stroke]
                    star = {"palette": "gold", "spacing": max(0.03, size * 0.11), "intensity": 1.5,
                            "anim": {"kind": "breathe", "period": 4.0, "low": 0.7}}
                    made = _strand(star_pts, star, "%s-star-%d" % (element_id, int(turn)), "gold", 0.04)
                    for bulb in made:
                        bulb.size = bulb_size("standard")
                    bulbs.extend(made)
        return bulbs

    if kind == "canopy":
        centre = _v(element["center"])  # type: ignore[arg-type]
        radii = _v(element["radii"])  # type: ignore[arg-type]
        count = int(element.get("count", 160))
        colours = _palette(element.get("palette", "warm"))
        anim = dict(element.get("anim") or {"kind": "twinkle", "perMinute": 5})
        intensity = float(element.get("intensity", 0.95))
        rng = random.Random(_seed(element_id, 77))
        # 1 keeps every bulb on the outer shell; lower values tuck some inside the foliage.
        fill = min(max(float(element.get("fill", 0.86)), 0.0), 1.0)
        bulbs = []
        for i in range(count):
            # Even spread on the shell, nudged so it does not read as a grid.
            y = 1.0 - 2.0 * (i + 0.5) / count
            ring = math.sqrt(max(0.0, 1.0 - y * y))
            ang = i * 2.399963229728653 + rng.uniform(-0.2, 0.2)
            shell = 1.0 - (1.0 - fill) * rng.random()
            p = (centre[0] + radii[0] * ring * math.cos(ang) * shell,
                 centre[1] + radii[1] * y * shell,
                 centre[2] + radii[2] * ring * math.sin(ang) * shell)
            bulbs.append(Bulb(p, colours[i % len(colours)], intensity, anim,
                              i / float(max(count - 1, 1)), i % len(colours), _seed(element_id, i)))
        return bulbs

    if kind == "figure":
        figure = str(element["figure"])
        position = _v(element["position"])  # type: ignore[arg-type]
        yaw = float(element.get("yawDegrees", 0.0))
        scale = float(element.get("scale", 1.0))
        spacing = float(element.get("spacing", 0.05))
        anim = dict(element.get("anim") or {"kind": "steady"})
        intensity = float(element.get("intensity", 1.0))
        recolour = element.get("colors") or {}
        bulbs = []
        offset = 0
        for stroke_index, (stroke, colour, spacing_scale) in enumerate(
                _figure_strokes(figure, float(element.get("depth", 0.0)))):
            colour_spec = recolour.get(colour, colour)  # type: ignore[union-attr]
            if isinstance(colour_spec, list) and len(colour_spec) == 3 and all(isinstance(v, int) for v in colour_spec):
                colour_spec = [colour_spec]
            placed = [_place(p, position, yaw, scale) for p in stroke]
            piece = {"palette": colour_spec, "spacing": spacing * spacing_scale, "intensity": intensity,
                     "anim": anim, "colorRun": int(element.get("colorRun", 3))}
            made = _strand(placed, piece, "%s/%d" % (element_id, stroke_index), "warm", spacing, offset)
            offset += len(made)
            bulbs.extend(made)
        return bulbs

    raise ValueError("unknown element kind: %r" % kind)


# ---------------------------------------------------------------- animation

def light_keys(bulb: Bulb, duration_ticks: int, tps: int) -> List[Tuple[int, RGB, int, float]]:
    """Light keys for one loop. The first and last keys match, so the loop has no jump."""
    anim = bulb.anim
    kind = anim.get("kind", "steady")
    base = bulb.intensity
    seconds = duration_ticks / float(tps)
    rng = random.Random(bulb.seed)

    if kind == "steady":
        return [(0, bulb.rgb, LIGHT_HOLD, base)]

    if kind in ("twinkle", "sparkle"):
        per_minute = float(anim.get("perMinute", 4.0))
        expected = per_minute * seconds / 60.0
        count = int(expected) + (1 if rng.random() < expected - int(expected) else 0)
        dip = kind == "twinkle"
        level = base * float(anim.get("low", 0.12)) if dip else min(2.0, base * float(anim.get("high", 1.9)))
        attack = 0.30 if dip else 0.07
        release = 0.45 if dip else 0.32
        span = attack + release + 0.05
        times: List[float] = []
        for _ in range(count * 6):
            if len(times) >= count:
                break
            t = rng.uniform(attack + 0.1, seconds - release - 0.1)
            if all(abs(t - other) > span for other in times):
                times.append(t)
        keys = [(0, bulb.rgb, LIGHT_LINEAR, base)]
        for t in sorted(times):
            keys.append((int(round((t - attack) * tps)), bulb.rgb, LIGHT_LINEAR, base))
            keys.append((int(round(t * tps)), bulb.rgb, LIGHT_LINEAR, level))
            keys.append((int(round((t + release) * tps)), bulb.rgb, LIGHT_LINEAR, base))
        keys.append((duration_ticks, bulb.rgb, LIGHT_LINEAR, base))
        return keys

    def sampled(fn, period: float, per_period: int) -> List[Tuple[int, RGB, int, float]]:
        cycles = max(1, int(round(seconds / period)))
        total = min(cycles * per_period, MAX_LIGHT_KEYS_PER_BULB - 1)
        keys = []
        for i in range(total + 1):
            phase = cycles * i / float(total)
            keys.append((int(round(duration_ticks * i / float(total))), bulb.rgb, LIGHT_LINEAR, fn(phase)))
        return keys

    if kind == "colorWave":
        # Each bulb fades between its own colour and the corresponding accent.
        # An offset along the strand lets the crest travel without moving bulbs.
        accents = _palette(anim.get("accents"))
        accent = accents[bulb.group % len(accents)]
        period = float(anim.get("period", 12.0))
        low = float(anim.get("low", 0.55))
        offset = float(anim.get("phase", 0)) - bulb.along * float(anim.get("waves", 1))
        if not seconds / 6 <= period <= seconds or not 0 <= low <= 1 or not math.isfinite(offset):
            raise ValueError("invalid colorWave period, brightness or phase")
        cycles = round(seconds / period)
        if not math.isclose(cycles * period, seconds):
            raise ValueError("colorWave needs 1-6 whole cycles per loop")
        steps = cycles * min(12, (MAX_LIGHT_KEYS_PER_BULB - 1) // cycles)
        keys = []
        for i in range(steps):
            angle = math.tau * (cycles * i / steps + (offset % 1.0))
            mix = 0.5 - 0.5 * math.cos(angle)
            rgb = tuple(round(a + (b - a) * mix) for a, b in zip(bulb.rgb, accent))
            level = base * (1 - (1 - low) * mix)
            keys.append((round(duration_ticks * i / steps), rgb, LIGHT_LINEAR, level))
        keys.append((duration_ticks, *keys[0][1:]))
        return keys

    if kind == "breathe":
        low = float(anim.get("low", 0.55))
        offset = float(anim.get("phase", 0.0))
        return sampled(lambda ph: base * (low + (1.0 - low) * 0.5 * (1.0 - math.cos(2.0 * math.pi * (ph + offset)))),
                       float(anim.get("period", 5.0)), 6)

    if kind == "alternate":
        # Colour groups take turns: one glows while the next rests.
        groups = max(2, int(anim.get("groups", 2)))
        low = float(anim.get("low", 0.10))
        shift = (bulb.group % groups) / float(groups)
        return sampled(lambda ph: base * (low + (1.0 - low) * 0.5 * (1.0 + math.cos(2.0 * math.pi * (ph - shift)))),
                       float(anim.get("period", 6.0)), 6)

    if kind == "chase":
        # A soft bright band runs along the strand, optionally shifting toward peakColor at its crest.
        waves = float(anim.get("waves", 3.0))
        low = float(anim.get("low", 0.30))
        offset = float(anim.get("phase", 0.0))
        direction = -1.0 if anim.get("reverse") else 1.0
        peak_spec = anim.get("peakColor")
        peak_rgb = _palette([peak_spec])[0] if peak_spec is not None else None
        period = float(anim.get("period", 4.0))
        cycles = max(1, int(round(seconds / period)))
        total = min(cycles * 8, MAX_LIGHT_KEYS_PER_BULB - 1)
        keys = []
        for i in range(total + 1):
            ph = cycles * i / float(total)
            u = (bulb.along * waves - direction * (ph + offset)) % 1.0
            crest = max(0.0, 1.0 - abs(u - 0.5) * 4.0)
            level = base * (low + (1.0 - low) * crest)
            if peak_rgb is not None:
                rgb = tuple(round(a + (b - a) * crest) for a, b in zip(bulb.rgb, peak_rgb))
            else:
                rgb = bulb.rgb
            keys.append((int(round(duration_ticks * i / float(total))), rgb, LIGHT_LINEAR, level))
        return keys

    raise ValueError("unknown animation: %r" % kind)


# -------------------------------------------------------------------- build

def load_layout(path: Path) -> Dict[str, object]:
    layout = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(layout, dict) or not isinstance(layout.get("elements"), list) or not layout["elements"]:
        raise ValueError("layout needs a non-empty `elements` list")
    room_id = layout.get("roomID")
    if not isinstance(room_id, str) or not room_id.startswith("space."):
        raise ValueError("layout needs the `roomID` it was drawn on")
    return layout


def build_bulbs(layout: Dict[str, object]) -> List[Bulb]:
    bulbs: List[Bulb] = []
    for index, element in enumerate(layout["elements"]):  # type: ignore[arg-type]
        if element.get("disabled"):
            continue
        made = build_element(element, index)
        size = bulb_size(element.get("bulb", DEFAULT_BULB[str(element.get("kind"))]))
        yard = bool(element.get("yard", False))
        for bulb in made:
            if bulb.size is None:
                bulb.size = size
            bulb.yard = yard
        bulbs.extend(made)
    if not bulbs:
        raise ValueError("layout produced no bulbs")
    if len(bulbs) > MAX_BULBS:
        raise ValueError("layout has %d bulbs, more than %d" % (len(bulbs), MAX_BULBS))
    return bulbs


def encode_key(tick: int, rgb: RGB, interp: int, intensity: float) -> bytes:
    level = int(round(min(max(intensity, 0.0), 2.0) * 63.5)) & 0x7F
    return struct.pack(KEY_FMT, int(tick), rgb[0], rgb[1], rgb[2], ((1 if interp else 0) << 7) | level)


def encode_track(layout: Dict[str, object]) -> Tuple[bytes, Dict[str, object]]:
    seconds = float(layout.get("loopSeconds", 24.0))
    if not 4.0 <= seconds <= 120.0:
        raise ValueError("loopSeconds must be between 4 and 120")
    loop_ticks = int(round(seconds * TICKS_PER_SECOND))
    bulbs = build_bulbs(layout)
    table = bytearray()
    keys = bytearray()
    key_count = 0
    yard = 0
    for bulb in bulbs:
        timeline = light_keys(bulb, loop_ticks, TICKS_PER_SECOND)
        if len(timeline) > MAX_LIGHT_KEYS_PER_BULB:
            raise ValueError("a bulb has %d light keys, more than %d" % (len(timeline), MAX_LIGHT_KEYS_PER_BULB))
        flags = BULB_FLAG_YARD if bulb.yard else 0
        yard += 1 if bulb.yard else 0
        table += struct.pack(BULB_FMT, bulb.pos[0], bulb.pos[1], bulb.pos[2], float(bulb.size),
                             key_count, len(timeline), flags)
        for tick, rgb, interp, intensity in timeline:
            keys += encode_key(tick, rgb, interp, intensity)
        key_count += len(timeline)
    lo = [min(b.pos[i] for b in bulbs) for i in range(3)]
    hi = [max(b.pos[i] for b in bulbs) for i in range(3)]
    header = struct.pack(HEADER_FMT, MAGIC, VERSION, 0, len(bulbs), key_count, loop_ticks,
                         TICKS_PER_SECOND, 0, room_key(str(layout["roomID"])),
                         lo[0], lo[1], lo[2], hi[0], hi[1], hi[2], 0)
    data = bytes(header) + bytes(table) + bytes(keys)
    return data, {"roomID": layout["roomID"], "bulbs": len(bulbs), "yardBulbs": yard,
                  "lightKeys": key_count, "loopSeconds": loop_ticks / float(TICKS_PER_SECOND),
                  "byteCount": len(data), "boundsMin": lo, "boundsMax": hi}


def decode_track(data: bytes) -> Dict[str, object]:
    """The reader the tests check the writer against."""
    head = struct.calcsize(HEADER_FMT)
    fields = struct.unpack_from(HEADER_FMT, data, 0)
    if fields[0] != MAGIC or fields[1] != VERSION:
        raise ValueError("not an LDEC v1 track")
    bulb_count, key_count, loop_ticks, tps, room = fields[3], fields[4], fields[5], fields[6], fields[8]
    bulb_size_bytes = struct.calcsize(BULB_FMT)
    key_size = struct.calcsize(KEY_FMT)
    if len(data) != head + bulb_count * bulb_size_bytes + key_count * key_size:
        raise ValueError("LDEC track has the wrong length")
    key_base = head + bulb_count * bulb_size_bytes
    bulbs = []
    for i in range(bulb_count):
        x, y, z, size, offset, count, flags = struct.unpack_from(BULB_FMT, data, head + i * bulb_size_bytes)
        timeline = []
        for k in range(count):
            tick, r, g, b, packed = struct.unpack_from(KEY_FMT, data, key_base + (offset + k) * key_size)
            timeline.append((tick, (r, g, b), packed >> 7, (packed & 0x7F) / 63.5))
        bulbs.append({"pos": (x, y, z), "size": size, "yard": bool(flags & BULB_FLAG_YARD), "keys": timeline})
    return {"loopTicks": loop_ticks, "ticksPerSecond": tps, "roomKey": room, "bulbs": bulbs}


def build(layout_path: Path, out_path: Path) -> Dict[str, object]:
    data, summary = encode_track(load_layout(layout_path))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(data)
    summary["path"] = str(out_path)
    return summary


# ------------------------------------------------------------------ preview

def preview(layout_path: Path, out_path: Path, eye: Vec3, target: Vec3,
            geo_path: Optional[Path], fov_degrees: float, size: Tuple[int, int]) -> None:
    """A rough night view of the layout from one eye point, over the Room's boxes."""
    import numpy as np
    from PIL import Image, ImageDraw

    width, height = size
    forward = _sub(target, eye)
    forward = _mul(forward, 1.0 / _len(forward))
    right = (forward[2] * -1.0, 0.0, forward[0])
    right = _mul(right, 1.0 / max(_len(right), 1e-9))
    up = (right[1] * forward[2] - right[2] * forward[1],
          right[2] * forward[0] - right[0] * forward[2],
          right[0] * forward[1] - right[1] * forward[0])
    focal = 0.5 * width / math.tan(math.radians(fov_degrees) * 0.5)

    def project(p: Vec3) -> Optional[Tuple[float, float, float]]:
        d = _sub(p, eye)
        z = d[0] * forward[0] + d[1] * forward[1] + d[2] * forward[2]
        if z <= 0.15:
            return None
        x = d[0] * right[0] + d[1] * right[1] + d[2] * right[2]
        y = d[0] * up[0] + d[1] * up[1] + d[2] * up[2]
        return (width * 0.5 + focal * x / z, height * 0.5 - focal * y / z, z)

    backdrop = Image.new("RGB", (width, height), (6, 8, 14))
    if geo_path is not None:
        draw = ImageDraw.Draw(backdrop)
        for row in json.loads(geo_path.read_text(encoding="utf-8")):
            lo, hi = row["min"], row["max"]
            if max(hi[i] - lo[i] for i in range(3)) < 0.5:
                continue
            corners = [(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
            for a in range(8):
                for b in range(a + 1, 8):
                    if bin(a ^ b).count("1") != 1:
                        continue
                    pa, pb = project(corners[a]), project(corners[b])
                    if pa and pb:
                        draw.line([(pa[0], pa[1]), (pb[0], pb[1])], fill=(34, 40, 54), width=1)

    image = np.asarray(backdrop, dtype=np.float32) / 255.0
    image = image.copy()
    bulbs = build_bulbs(load_layout(layout_path))
    for bulb in bulbs:
        pr = project(bulb.pos)
        if pr is None:
            continue
        px, py, _ = pr
        # The renderer holds a bulb's apparent size steady at room distances.
        sigma = max(1.0, 0.0018 * focal * (bulb.size or 0.016) / 0.016)
        radius = int(sigma * 4.0) + 1
        x0, x1 = int(px) - radius, int(px) + radius + 1
        y0, y1 = int(py) - radius, int(py) + radius + 1
        if x1 <= 0 or y1 <= 0 or x0 >= width or y0 >= height:
            continue
        xs = np.arange(max(x0, 0), min(x1, width))
        ys = np.arange(max(y0, 0), min(y1, height))
        gx = np.exp(-((xs - px) ** 2) / (2.0 * sigma * sigma))
        gy = np.exp(-((ys - py) ** 2) / (2.0 * sigma * sigma))
        splat = np.outer(gy, gx)
        halo = np.outer(np.exp(-((ys - py) ** 2) / (18.0 * sigma * sigma)),
                        np.exp(-((xs - px) ** 2) / (18.0 * sigma * sigma))) * 0.16
        rgb = np.array([(c / 255.0) ** 2.2 for c in bulb.rgb], dtype=np.float32) * bulb.intensity
        image[ys[0]:ys[-1] + 1, xs[0]:xs[-1] + 1, :] += (splat + halo)[:, :, None] * rgb[None, None, :] * 1.6
    image = np.clip(image, 0.0, 1.0) ** (1.0 / 2.2)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray((image * 255.0 + 0.5).astype(np.uint8)).save(out_path)
    print("preview: %d bulbs -> %s" % (len(bulbs), out_path))


def _vec_arg(text: str) -> Vec3:
    parts = [float(p) for p in text.split(",")]
    return _v(parts)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    p_build = sub.add_parser("build", help="compile a layout into an .ldec track")
    p_build.add_argument("layout", type=Path)
    p_build.add_argument("-o", "--out", type=Path, required=True)
    p_inspect = sub.add_parser("inspect", help="check an .ldec track as the App would and say what it holds")
    p_inspect.add_argument("track", type=Path)
    p_inspect.add_argument("--room", default=None, help="the Room ID the track must have been drawn on")
    p_prev = sub.add_parser("preview", help="render a rough night view of a layout")
    p_prev.add_argument("layout", type=Path)
    p_prev.add_argument("-o", "--out", type=Path, required=True)
    p_prev.add_argument("--eye", type=_vec_arg, required=True)
    p_prev.add_argument("--target", type=_vec_arg, required=True)
    p_prev.add_argument("--geo", type=Path, default=None)
    p_prev.add_argument("--fov", type=float, default=70.0)
    p_prev.add_argument("--size", default="1600x1000")
    args = parser.parse_args()
    if args.command == "build":
        print(json.dumps(build(args.layout, args.out), indent=2, default=str))
    elif args.command == "inspect":
        import decor_lights_track
        try:
            summary = decor_lights_track.inspect(args.track.read_bytes(), room_id=args.room)
        except decor_lights_track.TrackError as error:
            raise SystemExit("INVALID: %s" % error)
        print(json.dumps(summary, indent=2))
    else:
        w, h = (int(x) for x in args.size.lower().split("x"))
        preview(args.layout, args.out, args.eye, args.target, args.geo, args.fov, (w, h))


if __name__ == "__main__":
    main()
