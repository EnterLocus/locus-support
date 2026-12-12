---
name: build-a-locus-scene
description: Plan, compose, validate, preview, and package Locus Scenes (in `.locusplace` archives, Locus 1.7.0 / protocol 1.6.3+, expanded in Locus 2.0.0 / protocol 1.7.1) — pure-recipe Room + View pairings, Room Portal presets, fixed solar hours, sparse lighting/sky/cloud/weather overrides, built-in Drone Show staging and other Sky Shows, Scene-attached Decor Lights (`LDEC v1`), custom seats, optional custom Room Music loops, and multi-Scene or combined packages with live Locus Studio preview. Excludes building 3D Room geometry (`build-original-locus-room`) or View skyboxes (`build-a-view`).
---

# Build a Locus Scene

Compose, validate, preview, and package reusable **Locus Scenes** inside a
Package v2 `.locusplace` archive (Locus 1.7.0+, protocol floor `1.6.3`;
Locus 2.0.0 adds Scene-attached `decorLights` at protocol floor `1.7.1` plus
universal Rain/Snowfall/Lightning weather and opt-in built-in Sky Show
`droneShow`, `fireworks`, and `meteors` overrides — set
`"minimumAppVersion": "2.0.0"` for Scenes relying on 2.0 weather or Sky Shows).

A **Scene** pairs a **Room** (`roomID`, or omit/`null` for **Room Portal / Your
Room**) with a **View** (`viewID`), plus an optional starting seat, solar time
policy (`followSystem` or `fixed` hour), sparse lighting/sky/cloud/weather/Sky
Show/sound overrides, optional Room-attached **Decor Lights** (`decorLights`
`.ldec` track), up to 16 custom seats, an optional custom Room Music loop, and a
preview thumbnail.

This public skill and its schemas/tools live in `EnterLocus/locus-support` under
Apache-2.0. No private app source or internal catalog paths are required.

## Why Scenes are lightweight and shareable

- **Zero import-slot cost for pure-recipe and light-asset Scenes:** When a
  `.locusplace` has `"destinationIDs": []` and `"spaceIDs": []`, importing it
  does **not** consume Free Room/View import slots and has no Scene count cap.
- **Graceful dependency resolution:** A Scene may reference built-in Rooms/Views
  (such as `space.atrium-loft`, `space.courtyard-gallery`,
  `space.horizon-atelier`, `destination.autumn-hill-view`), Official Library
  IDs (browse IDs on <https://enterlocus.com/gallery/>), previously imported
  custom Places, or custom Rooms/Views bundled inside the same `.locusplace`.
  Missing Library dependencies offer normal **Download** / **Unlock** inside
  **Places › Scenes** rather than failing import.
- **Non-destructive overrides:** Everything inside `overrides` applies only
  while the Scene is active and never overwrites the visitor's global Room or
  View defaults.

## Choose your Scene packaging shape

| Shape | `contents` in `locusplace.json` | Typical size | When to use |
|---|---|---|---|
| **1. Pure-recipe Scene** | `sceneIDs: ["scene.<id>"]`, `spaceIDs: []`, `destinationIDs: []` | `< 50 KB` (or `~200 KB` with thumbnail) | Sharing a curated pairing of built-in, Library, or already-imported Room + View with time, lighting, seat, or cloud mood |
| **2. Light-asset Scene** | `sceneIDs: ["scene.<id>"]`, optional `thumbnail.jpg`, `lights.ldec` (`<= 4 MiB`), and/or `music.m4a` (`<= 32 MiB`) | `200 KB–15 MB` | Same as above, adding a custom preview card image, Scene-attached Decor Lights (`1.7.1+`), and/or a seamless original Room Music loop |
| **3. Scene collection** | `sceneIDs: ["scene.a", "scene.b", ...]` | `< 2 MB` | Shipping a multi-mood series (e.g., Sunrise / Day / Dusk / Night / Aurora of the same Room + View) under one updateable `packageID` |
| **4. Combined package** | `sceneIDs` + `spaceIDs` and/or `destinationIDs` | Varies | Bundling your own custom Room and/or View together with one or more turnkey Scenes in a single `.locusplace` |

## Minimal directory layout

```text
MyScene/
├── locusplace.json
└── catalog/
    └── scenes/
        └── scene.my-sunset-study/
            ├── scene.json
            ├── provenance.json
            ├── thumbnail.jpg      # optional (recommended 16:9 JPEG/PNG)
            ├── lights.ldec        # optional (<= 4 MiB LDEC v1 track when decorLights is set; min app 1.7.1)
            └── music.m4a          # optional (<= 32 MiB when roomMusicOverride.mode == "custom")
```

### `locusplace.json` (minimum fields before packing)

```json
{
  "formatVersion": 1,
  "packageID": "scene.my-sunset-study",
  "contentVersion": "1.0.0",
  "minimumAppVersion": "1.6.3",
  "contents": {
    "destinationIDs": [],
    "spaceIDs": [],
    "experienceIDs": [],
    "sceneIDs": ["scene.my-sunset-study"]
  }
}
```

`tools/pack_locusplace.py` computes `files` (exact paths, sizes, SHA-256) and
`contentHash` automatically.

### `catalog/scenes/<scene-id>/scene.json`

Validate every field against `schemas/locusplace-scene-v1.schema.json`. Required
fields are `formatVersion` (`1`), `id`, `title` (`1–80` chars), `provenance`,
and `viewID`.

```json
{
  "formatVersion": 1,
  "id": "scene.my-sunset-study",
  "title": "Golden Hour Above the Clouds",
  "description": "Warm sunset light across Horizon Atelier above the 3D cloud sea.",
  "provenance": "provenance.json",
  "roomID": "space.horizon-atelier",
  "viewID": "destination.celestial-cloud-sea",
  "seatID": "scene-seat.terrace-corner",
  "dayCycleMode": "fixed",
  "fixedHour": 17.5,
  "thumbnail": "thumbnail.jpg",
  "localizations": {
    "zh-Hans": {
      "title": "云海金色黄昏",
      "description": "黄昏暖光洒满云海之上的地平线画室。"
    }
  },
  "overrides": {
    "roomLightsOn": true,
    "viewAdjustments": {
      "viewDirectionOffsetDegrees": 15.0,
      "sunlightTemperatureKelvinOverride": 2600,
      "capabilityOverrides": {
        "groups": {
          "sunCycle": {
            "numbers": { "sunElevation": 10.0, "goldenHour": 1.25 }
          },
          "cloudSea": {
            "numbers": { "altitude": -22.0, "horizonReach": 10.0 },
            "flags": { "baseDeck": true }
          }
        }
      }
    },
    "customSeats": [
      {
        "id": "scene-seat.terrace-corner",
        "title": "Terrace Corner",
        "positionMeters": [1.4, 1.2, -1.8],
        "yawDegrees": -20.0,
        "eyeHeightMeters": 1.2,
        "allowsOutsideRoom": false
      }
    ]
  }
}
```

For the full list of `overrides` keys (`viewAdjustments`, top-level night-sky
overrides, `rain` / `snow` / `lightning`, `droneShow`, `capabilityOverrides`
groups `sunCycle`, `cloudSea`, `mist`, `skyBody`, `fireworks`, `meteors`,
`stars`, `twilight`, `moon`, `aurora`, `shore`, plus `roomLightsOn`,
`roomLightingAdjustments`, `roomInteractiveStates`, `customSeats`,
`roomMusicOverride`, `deskHidden`) and the boundary between opt-in built-in
Sky Shows and official-only custom choreography, read
[Scene overrides reference](references/scene-overrides.md).
See `examples/locusplace/weather-show-scene/` for a complete editable 2.0
weather and Sky Show Scene package.

## Stage a built-in Drone Show

Use the [Drone Show settings and viewing checks](references/scene-overrides.md#compose-and-review-the-show)
to frame Living Earth or Drone Fireworks from the starting seat. Public Scenes
can select a program and set its placement, brightness and repeat behavior.
If the brief calls for original formations or timed changes inside a show,
explain that custom choreography cannot be imported. Keep any proposed
storyboard separate from the playable Scene and identify what it actually plays.

## Decor Lights (`decorLights`, Locus 2.0.0+ / protocol `1.7.1`)

A Scene can hang its own seasonal or decorative light strings, icicle lights,
curtains, wraps, spiral trees, lit foliage canopies, and wireframe figures
(`reindeer`, `sleigh`, `snowman`, `gift`, `candy_cane`, `star`, `snowflake`) on
a Room without modifying the Room USDZ.

```json
"decorLights": {
  "title": "Lanterns",
  "path": "lights.ldec",
  "yardViewIDs": ["destination.snowy-pine-valley"],
  "localizations": { "zh-Hans": "灯笼" }
}
```

- Set `"minimumAppVersion": "1.7.1"` (or later) in `locusplace.json` and ensure
  `scene.json` names a `roomID`.
- Author a JSON layout in Room model coordinates (metres, Y up; up to 12,000
  bulbs; `loopSeconds` 4–120), then compile, inspect, and preview it with
  `tools/decor_lights.py`:
  ```sh
  python3 tools/decor_lights.py build layout.json -o lights.ldec
  python3 tools/decor_lights.py inspect lights.ldec --room space.atrium-loft
  python3 tools/decor_lights.py preview layout.json -o preview.png --eye=0,1.9,15.5 --target=0,3,0
  ```
- Mark ground elements outside the Room with `"yard": true` so they appear only
  when paired with `yardViewIDs` (defaults to the Scene's `viewID`), while bulbs
  on the house remain on any View.
- Keep animation `low` above `0` so every bulb is lit at tick `0` (held when
  Animated View is off or Reduce Motion is on). With day-cycle Views, lights
  fade on automatically at dusk (`+3°` to `-3°` sun elevation).
- Study the complete working example in
  `examples/locusplace/decor-lights-scene/` and full layout + `LDEC v1` byte
  specification in `reference/locusplace-format.md#decor-lights-decorlights-app-171`.

## Pack, validate, and preview live

1. **Generate the working synthetic examples first** (optional sanity check):
   ```sh
   python3 examples/locusplace/build_examples.py /tmp/locusplace-examples
   python3 tools/validate_locusplace.py --current-app-version 2.0.0 \
     /tmp/locusplace-examples/scene-only.locusplace
   ```
2. **Pack your Scene directory** to an output path **outside** the source folder:
   ```sh
   python3 tools/pack_locusplace.py --current-app-version 2.0.0 \
     /path/to/MyScene /path/to/output/scene.my-sunset-study.locusplace
   ```
3. **Validate** (checks JSON schema, `provenance.json`, thumbnail pixel limits,
   `.ldec` track Room binding and byte layout, custom audio playability and
   `<= 32 MiB` cap, and `minimumAppVersion >= 1.6.3` / `1.7.1`):
   ```sh
   python3 tools/validate_locusplace.py --current-app-version 2.0.0 --json \
     /path/to/output/scene.my-sunset-study.locusplace
   ```
4. **Drop into Locus Studio Live Preview by default** (atomic APFS zero-copy
   clone; never use `ln -s` outside the App Sandbox):
   ```sh
   PREVIEW_DIR="$HOME/Library/Containers/com.enterlocus.studio/Data/Documents/LocusPreview"
   [ -d "$PREVIEW_DIR" ] || PREVIEW_DIR="$HOME/LocusPreview"
   mkdir -p "$PREVIEW_DIR"
   cp -c /path/to/output/scene.my-sunset-study.locusplace "$PREVIEW_DIR/.scene.my-sunset-study.tmp" \
     || cp /path/to/output/scene.my-sunset-study.locusplace "$PREVIEW_DIR/.scene.my-sunset-study.tmp"
   mv -f "$PREVIEW_DIR/.scene.my-sunset-study.tmp" "$PREVIEW_DIR/scene.my-sunset-study.locusplace"
   python3 tools/verify_mac_preview.py --require-server "$PREVIEW_DIR/scene.my-sunset-study.locusplace" \
     --app-version 2.0.0
   ```
   Start sharing in [Locus Studio 1.1](https://enterlocus.com/locus-studio/) before the check.
   If a dependency is unavailable in the built-in 2.0 catalog, include it in the archive.
   Confirm `RESULT: PASS` before reporting ready for a paired Apple Vision Pro
   and test lighting, horizon yaw, custom seat eye height, and audio comfort in
   headset before sharing.

## Common pitfalls to avoid

- **`fixedHour` without `dayCycleMode: "fixed"`**: `fixedHour` is only valid
  when `dayCycleMode` is `"fixed"` and must lie in `[0, 24)`.
- **Missing `minimumAppVersion >= "1.6.3"`**: any archive with non-empty
  `contents.sceneIDs` is rejected below `1.6.3`.
- **Unlisted custom `seatID`**: if `seatID` points to a custom seat, that ID
  must appear in `overrides.customSeats`; otherwise it must match a seat ID in
  the referenced Room.
- **Unlicensed custom music**: if you bundle `roomMusicOverride.mode: "custom"`,
  record its origin and rights accurately in `provenance.json` and keep the file
  `<= 32 MiB` (`.m4a` ALAC/AAC recommended for seamless loops).
- **Overwriting global user preferences**: never ship instructions asking users
  to alter Settings manually when the same look can be expressed cleanly inside
  `scene.json` `overrides`.
