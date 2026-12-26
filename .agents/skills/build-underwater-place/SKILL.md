---
name: build-underwater-place
description: Author and validate Locus underwater Views (flexibleMotion.underwater + LFM1 triangle fields, Locus 2.0.1+), Room air volumes (underwaterInterior, Locus 2.0.2+), and underwater Scene overrides, or run the synthetic Sunlit Reef Deck example.
---

# Build an underwater Place for Locus

Work on an editable copy. Preserve the creator's original Rooms, Views, seats, lighting and provenance. Keep user assets local unless sharing is requested.

## Establish a working baseline

Use the current [public tools](https://github.com/EnterLocus/locus-support) on macOS with Python 3.9+ and Xcode command-line tools (`usdchecker`, `usdcat`). With Locus Studio connected they are in the `toolkit` folder returned by `get_workspace`, so no clone is needed. Call `install_tools` if `check_setup` lists them as missing. Run from that folder and write only to absolute paths outside it.

```sh
work=$(mktemp -d)
python3 examples/locusplace/build_underwater_place.py "$work/source"
python3 tools/pack_locusplace.py --current-app-version 2.0.2 "$work/source" "$work/underwater.locusplace"
python3 tools/validate_locusplace.py --current-app-version 2.0.2 "$work/underwater.locusplace"
```

Expect one View (`destination.example-reef-bay`), one Room (`space.example-underwater-pavilion`) and one Scene (`scene.example-reef-pavilion`). Inside the dry cabin the stone floor keeps warm dry air; beyond the front pillars the open terrace sits submerged with moving underwater caustics and seawater absorption.

## Version and package contract

- Use an editable [complete Package v2](https://enterlocus.com/reference/locusplace-format/#underwater-views-and-room-interiors) with `locusplace.json` at the root. Flat ZIP imports cannot carry `flexibleMotion` or `underwaterInterior`.
- Set `minimumAppVersion` to at least `"2.0.1"` for an underwater View alone (`locus.view.flexible-motion.v1`), or at least `"2.0.2"` when adding Room `underwaterInterior` (`locus.room.underwater-interior.v1`) or a Scene `underwaterInterior` override. Preserve any higher requirement already present.
- `flexibleMotion` cannot coexist with `celestial`, `nearOrbit` or `blackHole` on the same owner, and underwater Views disable universal sky weather.
- For a separate import, give copies unique package, View, Room and Scene IDs, updating directory paths, `locusplace.json`, manifests and `teleport-points.json` consistently. Never ship the example's IDs or provenance as the creator's own.

## Author the underwater View and LFM1 field

Validate `destination.json → flexibleMotion` against [flexible-motion-v1.schema.json](https://enterlocus.com/schemas/flexible-motion-v1.schema.json).

```json
{
  "flexibleMotion": {
    "path": "current.lfm",
    "speed": 1.0,
    "spanMeters": [8, 8],
    "underwater": {
      "surfaceMeters": 11,
      "extinction": [0.21, 0.115, 0.085],
      "sunDirection": [0.28, 0.88, -0.38],
      "caustics": 2.1,
      "shafts": 1.45,
      "roomInfluence": 0.72
    }
  }
}
```

Bundle the `.lfm` binary beside `destination.json` (or in a subdirectory). Use little-endian words and zero-based indices within each patch:

```text
header   char[4] "LFM1", uint32[3] (patchCount=1..96, 0, 0)
patch    uint32[4] (vertexCount, 3*triangleCount, placement, 0)
         vertex[vertexCount], uint32[3*triangleCount]
vertex   float32[24] (96 bytes)
  00..03 position.xyz (m), orbitSpeed (rad/s; requires x != 0 or z != 0)
  04..07 normal.xyz, surfaceClass (integer 0..11)
  08..11 linearRGB, wavePhase (rad)
  12..15 displacement.xyz (m), waveFrequency (rad/s)
  16..19 uv, verticalTravel (m), heavePhase (rad)
  20..23 pivot.xz (m), pulseAmplitude (s), pulseFrequency (rad/s)
```

Key geometry rules:

- **Water surface shell**: Place the water interface in a `placement = 1` shell patch with `surfaceClass = 1` on all three vertices of every surface triangle, `y = underwater.surfaceMeters` (1–100 m), downward normal `[0, -1, 0]` and linear RGB `[0, 0, 0]`. Update the mesh whenever `surfaceMeters` changes.
- **Surface classes**: `0` matte, `1` water interface, `2` sand, `3` stone, `4` scales, `5` plume (coral), `6` motes, `7` silk, `8` mantle, `9` shoal, `10` silver, `11` ribbon (kelp blades; `uv.x` normalized joint distance, `uv.y` signed span).
- **Room clearance**: Keep seabed rocks and kelp outside the central `spanMeters` rectangle (`[6..40, 6..40]` m) so Rooms do not intersect reef geometry.
- **Bounds and budgets**: Keep all floats finite, positions within ±4096 m, displacement/frequency/pulse within ±512, file size ≤256 MiB and worst-case expanded memory ≤768 MiB. Zero displacement pins plant roots to the seabed.

## Configure Room air volumes (`underwaterInterior`)

Validate `space.json → underwaterInterior` against [room-underwater-interior-v1.schema.json](https://enterlocus.com/schemas/room-underwater-interior-v1.schema.json). No Room `.lfm` field is needed.

- Omit `underwaterInterior` to keep the default dry interior across the Room's visual footprint.
- Use `{ "dry": false }` to submerge an entire open deck or ruin in seawater.
- Use `{ "dry": true, "boxes": [...] }` (1–2 axis-aligned boxes in Room metres: X/Z from visual bounds centre, Y from View ground, each side ≥0.1 m) to keep an enclosed cabin dry while leaving an outer terrace submerged:

```json
{
  "underwaterInterior": {
    "dry": true,
    "boxes": [
      { "minMeters": [-2.6, -0.1, -1.2], "maxMeters": [2.6, 2.9, 2.0] }
    ]
  }
}
```

## Optional Scene overrides

In `scene.json → overrides` ([locusplace-scene-v1.schema.json](https://enterlocus.com/schemas/locusplace-scene-v1.schema.json)):

- `viewAdjustments.capabilityOverrides.groups.underwater.numbers.visibility` sets nominal underwater visibility in metres (`8–25`, default `20`). Water depth stays fixed.
- `roomCapabilityOverrides.groups.underwaterInterior.flags.dry` overrides the Room's dry/submerged default (`minimumAppVersion >= 2.0.2`). Omit it to inherit the Room declaration.

## Validate and preview

Pack and validate with the target app version (`2.0.1` for View-only, `2.0.2` when using `underwaterInterior`):

```sh
python3 tools/pack_locusplace.py --current-app-version 2.0.2 "$source_dir" "$output.locusplace"
python3 tools/validate_locusplace.py --current-app-version 2.0.2 "$output.locusplace"
```

If Locus Studio 1.3+ is available on Mac, drop the `.locusplace` archive into Studio to inspect the water surface, caustics, light shafts, back-to-back motion frames, and the dry-to-submerged Room transition before importing on Apple Vision Pro.

Follow the Art Director loop in `docs/studio-agent-preview.md` for Draft 1.
Default to Standard (at most one targeted refinement round). Quick uses
self-checks only. Showcase permits up to three rounds. Stop early on KEEP.
If a fresh visual subagent is unavailable or not permitted, self-check and say so.
For reviewed drafts use `capture_art_review` when available to judge the unadjusted delivery.
Inspect caustics, water and seabed contacts, adjacent motion frames and the dry-to-submerged transition.
Keep focused edits quick. Always inspect the final export.

Before final packaging, run `.agents/skills/optimize-asset-pass/SKILL.md` in `toolkit` on any 3D Room or static midground USDZ (leaving `.lfm` flexible-motion binary fields and `underwaterInterior` boxes untouched), and verify visuals with `capture_comparison`. Report which checks ran, the package path, `.lfm` patch/vertex summary, what is still visually weakest in the final render, and what still needs physical headset verification (stereo comfort, frame rate, Animated View and Reduce Motion).
