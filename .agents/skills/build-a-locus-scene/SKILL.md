---
name: build-a-locus-scene
description: Plan, compose, validate, preview, and package Locus Scenes (in `.locusplace` archives, Locus 1.7.0 / protocol 1.6.3+, expanded in Locus 2.0.0 / protocol 1.7.1) — pure-recipe Room + View pairings, Room Portal presets, fixed solar hours, sparse lighting/sky/cloud/weather overrides, built-in Drone Show staging and other Sky Shows, Scene-attached Decor Lights (`LDEC v1`), custom seats, optional custom Room Music loops, and multi-Scene or combined packages with Locus Studio authoring, export, Mac Live Preview and Vision Pro pairing. Excludes building 3D Room geometry (`build-original-locus-room`) or View skyboxes (`build-a-view`).
---

# Build a Locus Scene

Only consider local baking for a new 3D surface with a specific material gap.
Reuse suitable licensed textures first. If `get_workspace` reports `materialTools`,
`list_materials` reads the catalog. Explain the need, intended surface and
output. Obtain explicit approval before `bake_material` with a listed finish,
width, seed and `approved` true. Keep the manifest and credits with editable
sources. If unavailable or declined, continue without it. Never install a
generator or replace panoramas, effects or existing paired assets this way.

## Local Studio review

For local previews, check Studio MCP or its bundled CLI and call `get_workspace`
before choosing a destination. Respect opt-outs. Use one connection per task,
unique IDs and stable filenames in the confirmed `dropFolder`. Leave other
drops and Share settings alone. See [Studio checks and runnable examples](https://github.com/EnterLocus/locus-support/blob/main/docs/studio-agent-preview.md).

- Review the first usable export and each meaningful revision against the brief.
  Require `validate_drop` to return `valid`. Call `load_revision` with explicit
  IDs and only the validated target and dependencies in `drops` or `dropList`.
  Verify revisions and `feedbackTargetID`. Open the `capture_viewport` images.
  Compare the starting seat with the base Room and View. Check overrides, transitions and the return to defaults on exit.
- For motion in Studio 1.3+, use `set_simulation_time` then `step_frames`,
  `capture_sequence` or `replay_camera_path`. Compare changed and repeated
  phases. Resume live time and inspect a real recording for cadence. If a tool
  is missing, repeat poses manually and report what remains unverified.
- Follow the Art Director loop in `docs/studio-agent-preview.md` for Draft 1.
  Default to Standard (at most one targeted refinement round). Quick uses
  self-checks only. Showcase permits up to three rounds. Stop early on KEEP.
  One agent can complete the review when a fresh visual subagent is unavailable
  or not permitted. Disclose self-review. For reviewed drafts use `capture_art_review` when available to judge the unadjusted delivery.
  Check authored settings, seats, light overrides, weather, transitions and return to defaults.
  Keep focused edits quick. Always inspect the final export.
- Revalidate and reload after source edits. Use
  `capture_comparison` before and after with matching settings. Recheck nearby
  states. For live delivery confirm `submit_update` is ready for the same revision.

On “continue” or “继续”, check `get_feedback` for the assigned `targetID` with
`status=open` **before editing**. Read every note and attachment, replay the
relevant view, and use `report_progress` per `feedbackID`. Mark addressed only
after rechecking the replacement and supplying its `newRevision`. Wait in the
original chat between reviews. Do not poll.


Compose, validate, preview, and package reusable **Locus Scenes** inside a
Package v2 `.locusplace` archive (Locus 1.7.0+, protocol floor `1.6.3`;
Locus 2.0.0 adds Scene-attached `decorLights` at protocol floor `1.7.1` plus
universal Rain/Snowfall/Lightning weather and built-in Sky Show
`droneShow`, `fireworks`, and `meteors` overrides — set
`"minimumAppVersion": "2.0.0"` for Scenes relying on 2.0 weather or Sky Shows.
Locus 2.0.1 adds top-level bundled `droneShow` (`.ldsh` + `.m4a`) and inline
`fireworks` scripts (`minimumAppVersion >= "2.0.1"`), `eclipse` overrides, and
`sunCycle` solar orbit (`latitude`/`season`) and `horizon` alignment).

A **Scene** pairs a **Room** (`roomID`, or omit/`null` for **Room Portal / Your
Room**) with a **View** (`viewID`), plus an optional starting seat, solar time
policy (`followSystem` or `fixed` hour), sparse lighting/sky/cloud/weather/Sky
Show/sound overrides, optional Room-attached **Decor Lights** (`decorLights`
`.ldec` track), up to 16 custom seats, an optional custom Room Music loop, and a
preview thumbnail.

This public skill and its schemas and tools are Apache-2.0. No private app source
or internal catalog paths are required.

Paths such as `tools/`, `schemas/`, `reference/`, `examples/` and `.agents/` are
inside the public toolkit. With Locus Studio connected, call `get_workspace` and
use the folder it returns as `toolkit`. Studio ships the skills and schemas. If
`check_setup` lists the Locus tools as missing, call `install_tools` once to
download the rest. Without Studio, use a clone of
`EnterLocus/locus-support`. Run its commands by absolute path from the creator's
own project folder. Keep sources, renders and packages in that project. Never
write into the toolkit.

## Start from the requested task

- For Studio creation, editing, export, Mac preview, annotation, pairing
  and reload, follow [the Studio workflow](references/studio.md).
- For a scripted build, use the layouts below and the
  [complete overrides reference](references/scene-overrides.md).
  Inspect the actual Room and View manifests or a Studio export before
  choosing IDs. Unknown extension keys may survive validation and be
  ignored at playback. Check spelling, nesting and effective behavior.
- For an existing package, keep unrelated fields and dependency IDs intact.
  Preserve the package ID for updates and advance the content version for
  a distributed revision. Keep the version floor high enough for all assets.

## Learn from published Scenes

Find one by the field it uses. The index covers every downloadable Room, View
and Scene, plus small samples a script makes on this computer:

```sh
python3 tools/sample_index.py --find cloudSea --kind scene
python3 tools/sample_index.py --get <ID> --to <scratch folder>
```

`--get` checks the file and unpacks it into a new folder. Read its manifest and
look at its assets there. `examples/locusplace/build_feature_samples.py` makes
minimal samples of rarely used features. They show
how the parts fit together, not how good a finished place should look.

More than 50 Gallery Scenes can be downloaded, most under 1 MB. A Scene is only
settings, so its `scene.json` shows the whole recipe. The index also names the
Room and View it needs. When a request resembles a published Scene, read that
one first, then write your own. People can browse them at
<https://enterlocus.com/gallery/>.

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
            "numbers": { "altitude": -22.0, "horizonReach": 10.0, "coverage": 0.85 }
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

Use the [Scene overrides reference](references/scene-overrides.md) for all
12 override keys, their nested settings and the supported capability groups.
Keep `description` within 200 characters. A Room Portal recipe omits `roomID`
and Room-only settings. Pick one time source, avoiding a conflicting
`sunCycle.numbers.hour` when using `fixedHour`.

### Provenance and paths

Use paths relative to each Scene directory for its assets. In
`provenance.json` supply `formatVersion` 1, `creatorOrAgency`, `requestedCredit`,
`modificationNotes` and boolean `aiGenerated`. Include `aiProvider` exactly
when AI-generated. Supply either `license` with `identifier`, `name`, `url`
or `rights` with `statement`, `url`. Use accurate credits and HTTPS URLs.
See `schemas/provenance-v1.schema.json` and the example provenance alongside
the Scene. Keep source files and unrelated assets out of the package.

See `examples/locusplace/weather-show-scene/` for a complete editable 2.0
weather and Sky Show Scene package.

## Stage a built-in Drone Show

Use the [Drone Show settings and viewing checks](references/scene-overrides.md#compose-and-review-the-show)
to frame Living Earth or Drone Fireworks from the starting seat. Public Scenes
can select a program and set its placement, brightness and repeat behavior.
A Scene can also carry a finished `.ldsh` show the creator already has, but the
tool that makes `.ldsh` files is not public. If the brief calls for original
formations, say so, and keep any storyboard separate from the playable Scene.

For an original show without drones, write
[custom fireworks](../../../reference/locusplace-format.md#custom-fireworks-fireworks-locus-201):
timed bursts as plain JSON, with 13 forms, 9 colors and an optional soundtrack.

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

From the root of a local `locus-support` checkout on Mac, use Python 3.9+
and the receiving Locus version. This example copies the complete editable
Weather and Sky Shows collection into a fresh workspace. Substitute your
own source directory when building a different Scene. Edit the copy before
packing. Keep `PACKAGE` set for the Studio commands.

```sh
work=$(mktemp -d)
cp -R examples/locusplace/weather-show-scene/src "$work/src"
PACKAGE="$work/review.locusplace"
python3 tools/pack_locusplace.py --current-app-version 2.0.0 "$work/src" "$PACKAGE"
python3 tools/validate_locusplace.py --current-app-version 2.0.0 --json "$PACKAGE"
```

Check the Scene count, target version and required external assets.
Follow [the Studio workflow](references/studio.md) for Mac inspection,
live pickup and paired headset testing. A valid archive can reference a
Room or View absent on the receiving device. Check custom audio playback
in the Scene, including the loop seam.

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
