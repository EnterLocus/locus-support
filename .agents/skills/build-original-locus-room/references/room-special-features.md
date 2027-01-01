# Room special features and atmosphere

Use this reference when a Room brief includes architectural fire, water, sound,
looping video, experimental animations, or tight indoor/outdoor integration
with a paired View. Every feature below requires complete Package v2 (except
legacy flat-format floors explicitly noted in the
[field reference](https://enterlocus.com/reference/locus-asset-format/)). Set
`minimumAppVersion` in `locusplace.json` to at least the highest floor of all
features you use, and verify entity bindings with `tools/check_room.py`.

---

## 1. Fireplace and burner flames (`particleEffects`, 1.2.1+)

Do **not** build 2D flame cards, alpha billboards, or glowing flame meshes
inside a firebox. Leave the firebox geometry clean and export a transform-only
Xform anchor (for example a Blender Empty named `Fireplace_Fire_Emitter`) at
the burner surface or top of the logs:

```json
"particleEffects": [
  {
    "id": "fireplace-fire",
    "displayName": "Fireplace Fire",
    "preset": "fire",
    "anchorEntity": "Fireplace_Fire_Emitter",
    "sizeMeters": [0.62, 0.04, 0.22]
  }
]
```

- At most **4** entries per Room. `preset` is currently `"fire"` only.
- `sizeMeters` is `[width, height, depth]` in `(0, 3]` meters in the anchor's
  local `+Y`-up frame. Flames originate at the anchor origin and rise along its
  local `+Y` — widen X/Z for a long linear burner rather than scaling an image.
  A Blender Empty keeps its Z-up frame through USD export, so rotate the emitter
  Empty `+90°` about X (`rotation_euler = (+pi/2, 0, 0)`) so local `+Y` points
  straight up in RealityKit. Tuck the emitter slightly behind the front log so
  flames rise naturally from the log stack without clipping the grate or lintel.
- Flame height follows the burner's depth, not its length: about
  `0.55 m × (depth / 0.14 m)^0.4`, kept between 0.30 and 0.90 m. Size the
  emitter to the real burner and check that the firebox opening clears that
  height. The flame starts at the anchor, so an anchor above the fuel makes it
  float.
- Runs continuously by default (never tied to `luminaireGroups` and carries no
  sound; pair it with an emitter in `sound.json` if crackling audio is wanted).
  To let visitors cycle multi-stage fire states (for example `off`, `embers`,
  `low`, `full`), bind the particle effect in
  [`interactiveStates`](room-interactive-states.md).
- Translate `displayName` via `localizations.<lang>.particleTitles` keyed by
  `id`.

---

## 2. Pools and reflecting basins (`water`, 1.3.0+)

Outdoor oceans, distant lakes, and horizon water belong to the paired View.
For a **Room-owned pool, plunge basin, or reflecting tray** declared in
`space.json`:

- Model the empty concrete/stone basin in Blender with its bed material and
  lighting baked into the basin floor/walls. Do **not** export a flat water
  plane mesh inside `scene.usdz` covering that basin.
- Declare top-level `water` in `space.json` (`1...4` `regions`, each with `id`,
  `pose` `{translationMeters, orientationXYZW}`, and `sizeMeters`, plus optional
  `shape`, `surface`, `optics`, `bed`, `blend`, `glow`, and
  `reflectionRegistration`; keep water texture budgets within 64 MiB). For calm
  Room pools and reflecting basins, use `surface.motion: "still"` rather than
  `"ocean"` so the Room does not fight a paired coastal View's wave solver.
  Note that real-time Room water does not render planar mirror reflections of
  surrounding architecture or lamps—avoid designing shallow decorative
  reflecting pools whose hero thumbnail depends on Cycles mirror reflections
  (dry zen gardens, stone courts, or deep plunge basins read much more honestly
  on device).
- Room water reflects the View's panorama and covers the basin. An enclosed
  courtyard pool can show sky where walls stand, and lamps modeled under the
  surface disappear. Check the nearest seat before building a design around
  either one.
- Set `minimumAppVersion` to `"1.3.0"` or later (higher if subfields require it;
  check with `tools/validate_locusplace.py`).
- If outdoor View water passes beneath a Room terrace or infinity pool, prefer
  `viewGroundFootprint` (Section 6) so the View ground is clipped strictly to
  solid occupied areas rather than a loose bounding box.

---

## 3. Waterfalls, cascades, streams, and scrolling textures

### `flowingWater` (1.4.9+, Package v2 only)

Use `flowingWater` for waterfall curtains, tiered cascades, spillways, and
streams modeled inside `scene.usdz`:

```json
"flowingWater": [
  {
    "entities": ["Terrace_Spillway_Water"],
    "speed": 1.0,
    "ripple": 0.45,
    "whiteness": 0.8,
    "brightness": 1.0,
    "shells": 1,
    "mist": 0.6,
    "spray": 0.4,
    "plunges": [
      {
        "position": [2.4, 0.05, -4.8],
        "width": 1.8,
        "height": 1.6,
        "yawDegrees": 0
      }
    ]
  }
]
```

- Requires `minimumAppVersion >= "1.4.9"` and renders in Virtual Space only.
- 1–16 entries. Every name in `entities` must be an exact, unique mesh-bearing
  entity in `scene.usdz`, never nested inside another `flowingWater` entity and
  disjoint from `textureFlow`.
- Author flow UVs on the exported mesh (`primvars:st`, `u` across width, `v`
  along flow) and optional vertex-color foam mask (`primvars:displayColor`).
- Optional parameters: `whiteness` (`0...1.5`), `shells` (`0...2`), `color`
  (`[r, g, b]` in `0...1`), `ripple` (`0...1`), `speed` (`0.25...2`),
  `brightness` (`0...4`), `mist` (`0...2`), `spray` (`0...2`), and up to 8
  `plunges` (`position` in `scene.usdz` meters, `width` `0.2...20`, `height`
  `0.3...30`, optional `yawDegrees` within `±360`).

### `textureFlow` (1.4.5+, Package v2 only)

For simple continuous UV-scrolling surfaces (for example animated water channels
or decorative bands that do not need `flowingWater` plunges/mist), declare
1–16 `textureFlow` entries:

```json
"textureFlow": [
  {
    "entities": ["Fountain_Runnel"],
    "uvVelocity": [0.0, -0.35]
  }
]
```

- Requires `minimumAppVersion >= "1.4.5"`. `uvVelocity` values are finite in
  `-2...2`, not both `0`.
- Runs when the paired View's Animated View switch is on and Reduce Motion is off.

---

## 4. Looping video surfaces (`videoSurfaces`, 1.2.1+) vs. Room TVs (`tvs`)

- **Use [`tvs`](room-tvs.md) (1.4.9+)** for interactive 16:9 screens where
  visitors browse and play live web pages from Locus Browser.
- **Use `videoSurfaces` (1.2.1+, flat ZIP `formatVersion: 7`)** only for short,
  self-contained `.mp4` loops baked into the archive (at most **2** per Room):

```json
"videoSurfaces": [
  {
    "id": "hearth-loop",
    "displayName": "Hearth Glow",
    "entityName": "Hearth_Video_Quad",
    "video": "hearth-loop.mp4",
    "luminaireGroupID": "fireplace"
  }
]
```

- `video` must be a bare root `.mp4` filename matching the archive's `.mp4`
  files 1-to-1; every entity must be disjoint from `tvs` and other bound
  subtrees. Translate `displayName` via `localizations.<lang>.videoTitles`.

---

## 5. Spatial audio and Room music (`sound.json`, 1.1.4+ / music 1.4.1+)

Place `sound.json` and its referenced `.m4a`, `.mp3`, or `.wav` files (each
at most 128 MiB; no unreferenced audio files) in the Room root directory:

```json
{
  "version": 2,
  "backgroundPriority": 60,
  "sources": [
    {
      "id": "fireplace-crackle",
      "title": "Fireplace",
      "role": "background",
      "gain": 0.45,
      "clips": ["fireplace.m4a"],
      "placement": {
        "type": "point",
        "frame": "room",
        "point": {"positionMeters": [0.0, 0.4, -3.2]},
        "rolloff": 1.0
      },
      "playback": {"type": "loop", "fadeInSeconds": 1.0, "fadeOutSeconds": 1.0}
    },
    {
      "id": "villa-music",
      "title": "Evening Jazz",
      "role": "music",
      "gain": 0.35,
      "clips": ["evening-jazz.m4a"],
      "placement": {"type": "ambient"},
      "playback": {"type": "loop"}
    }
  ]
}
```

- **Make loops that do not give themselves away.** Trim any fade-in, fade-out
  or slow level drift first. Overlap the tail and head with equal-power curves
  for ambience. For music, cut on a whole bar where the chord matches the
  opening. Check the decoded file, because AAC can add a short silence at the
  wrap. ALAC in `.m4a` avoids it. Play at least four repeats.
- Give layers that loop together lengths without a common factor, for example
  17, 19 and 22 s, so the mix does not repeat every time the shortest one does.
- Placed sources (`point`, `points`) need mono clips. Listen to the original,
  the left and right channels and the mono sum before converting. Summing can
  cancel or swell the sound.
- Total `gain` across all `1...8` sources must be `<= 1.0`.
- `role`: `"background"` (arbitrates by `backgroundPriority` `0...100` against
  the paired View), `"effect"` (point/points loops or `random` cues with
  `intervalSeconds` in `[0.25, 600]` and `maxConcurrent: 1`), or **`"music"`**
  (Room-only, at most **1** per Room, requires `version: 2`, `ambient`
  placement, `loop` playback, and `minimumAppVersion >= "1.4.1"`).
- Translate `title` via `localizations.<lang>.soundTitles` keyed by `id`.

---

## 6. Outdoor View ground, keep-out, and forward yaw (`viewGround*`, `viewForwardYawRadians`)

Never widen `scene.usdz` with a huge fake terrain slab just to cover the paired
View. Instead declare the Room's exact indoor/outdoor relationship in
`space.json`:

- **`viewGroundFloorOffsetMeters`** (`1.4.4+`, `0...100` m above Room min-Y):
  anchors the paired View's water and midground height relative to the Room.
- **`viewGroundFootprint`** (`1.4.5+`, flat ZIP `12`/`13`): replaces the rough
  rectangular bounding-box keep-out with 1–32 Room-local X/Z polygons
  (`[-200, 200]`, 3–128 vertices each, total `<= 512`). Add optional
  `bottomHeightsMeters` (1 per polygon) so View water stays visible beneath
  elevated decks, piers, or glass bridges.
- **`viewGroundKeepOut`** (`1.4.4+`, default `true`): keep `true` for normal
  ground clipping; only set `false` when all occupied floors sit above the View
  ground and opaque Room geometry handles depth occlusion.
- **`viewMidgroundVisibility`** (`1.4.4+`, **deprecated**): do **not** author
  `viewMidgroundVisibility` (`"terrainOnly"` or `"hidden"`) on new or revised
  Rooms. Large-scale Views (such as `skyRadiusMeters: 1600`) place all of their
  land in the 3D midground model with a distant-only panorama, so hiding the
  midground leaves an empty void. Keep View terrain, props, and water out of
  the Room with `viewGroundKeepOut` (default `true`) and `viewGroundFootprint`
  instead. Readers continue honoring the field only for legacy Rooms.
- **`viewForwardYawRadians`** (`1.2.1+`, `-π...π`): decouples the View's
  straight-ahead sky/sun direction from the first seat's facing `yawRadians`.
- **Open-air perimeters & terrain transitions:**
  - **Clean vertical foundations:** For towers, exterior stairs, and masonry
    plinths paired with terrain Views, a tight, accurate
    `viewGroundFootprint.polygons` plus deep vertical retaining walls joins
    cleanly with Locus's runtime terrain transition without needing artificial
    rock aprons solely to hide ground gaps.
  - **Ground-based open-air decks & patios:** Where a natural landscape
    threshold enhances the architecture, surround the deck with a compact
    (~`2.5–3.8 m`) organic tapered near-field terrain/rock/foliage skirt with a
    watertight closed underside cap (for **Preview in 3D**), matching organic
    `viewGroundFootprint.polygons`, and `inputs:opacityThreshold = 0.5` on
    exported alpha-cutout foliage shaders so night views stay free of
    translucent halos.
  - **Elevated / floating terraces & water pavilions:** Open-air Rooms do not
    all need to sit flat at ground level—cantilevered canyon decks (anchoring
    rear piers into a sculpted cliff shoulder) and elevated or floating
    two-tier sky terraces offer dramatic vistas above any View. For over-water
    pavilions, extend pilings cleanly below the waterline and author
    `viewGroundFootprint.bottomHeightsMeters` so View water flows beneath the
    deck.

---

## 7. Experimental animations and illuminated surfaces

- **Experimental Room animations (`ambientAnimations`, v4):** documented in full
  in [Room interface — Experimental Room v4 animations](room-interface.md#experimental-room-v4-animations).
  Because playback, speed (`0.25...2`), and replay intervals (`0...3600` s) are
  marked experimental, keep this opt-in, translate `animationTitles`, and test
  all motion switches on device.
- **Illuminated surfaces (`illuminatedEntities`, 1.2.1+):** attach static wall
  or cove-wash subtrees to a `luminaireGroups` entry without making those wall
  meshes switchable themselves; see the
  [field reference](https://enterlocus.com/reference/locus-asset-format/#room-illuminated-surfaces-and-view-forward-yaw-formatversion-8).
- **Interactive multi-state controls (`interactiveStates`, 1.5.1+):** drive
  operable doors, louvers, emissive glow beds, and `particleEffects` across 2–8
  states from 3D pinch cycling and **Current Place › Room Features**; see
  [Room interactive states](room-interactive-states.md).
- **Luminaire-linked ambient animations (`ambientAnimations[].luminaireGroupID`, 1.6.3+ / Locus 1.7.0+):**
  bind an ambient Room animation to a `lighting.luminaireGroups` ID so revolving
  fixtures or beams follow that luminaire group's on/off switch.

---

## 8. Monumental Rooms: repeatable modules and atmospheric mist (1.6.3+ / Locus 1.7.0+)

- **`repeatableModules` (`locus.room.repeatable-modules.v1`):** instance up to
  16 reusable `.usdz` assemblies (colonnade bays, bridges, arches, towers)
  across up to 256 poses per module (512 total poses) while loading each module
  USDZ once and sharing mesh, texture, and baked-irradiance memory across poses.
  Set `shadowCutoffMeters` (default `30.0` m) so distant bays automatically skip
  directional shadow rasterization to hold 90 FPS, and bind per-module
  `bakedIndirect` / `luminaireBindings` to the Room's `lighting.luminaireGroups`.
- **`atmosphericMist` (`locus.room.atmospheric-mist.v1`):** blend distant opaque
  base-Room and module geometry into the active View's horizon/cloud haze in
  world space (`startDistanceMeters`, `endDistanceMeters`, optional `maxOpacity`,
  `curveExponent`, `horizonHeightMeters`, `heightFalloffMeters`, `tint`,
  `tintStrength`). See the
  [field reference](https://enterlocus.com/reference/locus-asset-format/#3d-cloud-sea-repeatable-modules-and-atmospheric-mist-locus-170-protocol-163).

---

## 9. Locus 2.0.0 compatibility: weather, still pools, shadows, Glide collision, and Decor Lights

- **Universal Rain and Snowfall:** Locus 2.0.0 adds rain and snowfall over
  terrestrial Views. Single-sheet transmissive window glass and open terraces
  pair naturally with glass rain streaks; keep rain-facing eaves and glass panes
  cleanly modeled with consistent outward normals.
- **Room still pools (`water.regions`):** A Room pool with a short
  `waveLengthMeters` automatically skips empty long-wavelength ocean FFT
  cascades after initial spectrum clear and shades crisp rain-ring ripples when
  Rain is active.
- **Receiving View midground sun shadows:** Room materials with sun depth writes
  automatically receive real-time directional sun shadows cast by a paired
  View's `midground.shadowCasterEntities` (`1.7.1+`). No extra Room manifest
  fields are required.
- **Glide terrain following and Stop at Walls & Floors:** Glide follows floor
  and terrain surfaces automatically, with an optional **Stop at Walls & Floors**
  setting (there is no separate Walk mode selector). Keep doorway widths
  generous, floor transitions smooth, and circulation paths unobstructed.
- **Scene-attached Decor Lights (`decorLights`, `1.7.1+`):** Seasonal or event
  lights (roofline strings, icicles, garlands, lit trees, wireframe figures)
  belong in a **Scene** package (`catalog/scenes/<id>/scene.json` with an
  `LDEC v1` track built by `tools/decor_lights.py`), **not** as a duplicate Room
  USDZ. Keeping your Room's exported coordinate frame and structural bounds
  stable across Room revisions ensures Scene Decor Lights stay aligned. See the
  [Decor Lights format specification](https://enterlocus.com/reference/locusplace-format/#decor-lights-decorlights-app-171).
