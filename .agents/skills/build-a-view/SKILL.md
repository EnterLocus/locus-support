---
name: build-a-view
description: Plan, author, repair, and package any Locus View — routing across static 360° skyboxes, 3D midground and large-scale 4-layer parallax worlds (`skyRadiusMeters` up to 1600 m, 3D-baked standees, `ambientAnimations`, `interactiveStates`, `flowingWater`, `midground.atmosphericMist`, `midground.sunShadowMap`, `midground.shadowCasterEntities`), realtime water, computed surf (`shore`), and high-altitude `waterShimmer`, procedural night skies (`sky.body` black hole/planet), standalone `skyMask`, painted clouds, volumetric 3D `cloudSea`, 24-hour `sunPath` day/night blends, looping panorama video, fireflies, point lights, spatial sound, and `celestial`, `nearOrbit`, and `blackHole` profiles. Excludes Room-only authoring (`build-original-locus-room`).
---

# Build a View

Reuse suitable licensed textures first. For a new 3D surface that needs a
custom finish, check `get_workspace.materialTools` and read `list_materials`.
If available, call `bake_material` locally with a listed `finish`,
`width` and `seed` without a separate prompt. Respect requests to keep existing
maps. Keep the manifest and credits with editable sources. If unavailable,
use existing maps or Blender. Never install a generator or replace panoramas,
effects or existing paired assets this way.

## Local Studio review

For local previews, check Studio MCP or its bundled CLI and call `get_workspace`
before choosing a destination. Respect opt-outs. Use one connection per task,
unique IDs and stable filenames in the confirmed `dropFolder`. Leave other
drops and Share settings alone. See [Studio checks and runnable examples](https://github.com/EnterLocus/locus-support/blob/main/docs/studio-agent-preview.md).

- Review the first usable export and each meaningful revision against the brief.
  Require `validate_drop` to return `valid`. Call `load_revision` with explicit
  IDs and only the validated target and dependencies in `drops` or `dropList`.
  Verify revisions and `feedbackTargetID`. Open the `capture_viewport` images.
  Check the horizon, wrap seam and scale. Test relevant lighting extremes and look for parallax errors from a displaced camera.
- For motion in Studio 1.3+, use `set_simulation_time` then `step_frames`,
  `capture_sequence` or `replay_camera_path`. Compare changed and repeated
  phases. Resume live time and inspect a real recording for cadence. If a tool
  is missing, repeat poses manually and report what remains unverified.
- Follow the Art Director loop in `docs/studio-agent-preview.md` for Draft 1.
  Default to Standard (at most one targeted refinement round). Quick uses
  self-checks only. Showcase permits up to three rounds. Stop early on KEEP.
  One agent can complete the review when a fresh visual subagent is unavailable
  or not permitted. Disclose self-review. For reviewed drafts use `capture_art_review` when available to judge the unadjusted delivery.
  Compare horizon, ridgelines, sky and terrain scale, water contacts, seams and adjacent motion frames.
  Keep focused edits quick. Always inspect the final export.
- Revalidate and reload after source edits. Use
  `capture_comparison` before and after with matching settings. Recheck nearby
  states. For live delivery confirm `submit_update` is ready for the same revision.
- **Post-build 3D asset optimization pass (automatic for any View with 3D midground):**
  Right after visual sign-off (post Draft-1 polish) and before final `.locusplace`
  delivery, if the View includes a 3D `midground.usdz`, read and run
  `.agents/skills/optimize-asset-pass/SKILL.md` in `toolkit` (Pass A mip-safe cutout
  trim/ordering, Pass B outer-zone AABB-disjoint regional merging mounted as direct
  children of the midground root while keeping `[-40..+40]² m` near props individual
  for Room `viewGroundKeepOut`, and Pass C/D where applicable; skip pure 2D skybox
  Views). Revalidate with `tools/validate_locusplace.py` and verify zero visual
  regression with `capture_comparison` — including a paired Room (`isRoomVisible: true`)
  check confirming `viewGroundKeepOut` behaves identically — before calling `submit_update`.

On “continue” or “继续”, check `get_feedback` for the assigned `targetID` with
`status=open` **before editing**. Read every note and attachment, replay the
relevant view, and use `report_progress` per `feedbackID`. Mark addressed only
after rechecking the replacement and supplying its `newRevision`. Wait in the
original chat between reviews. Do not poll.


Plan, author, refine, and package any Locus View into a validated Package v2
(`.locusplace`) archive — from a standalone 360° × 180° SDR equirectangular
skybox to a full multi-layer world with 3D midground, water or breaking surf,
24-hour daylight, animation, interactivity, spatial sound, or orbital/black-hole
profiles.

Resume at the stage the creator needs: adding spatial sound, tuning `shore`
parameters, converting an existing View to day/night, or optimizing midground
textures does not require regenerating a base panorama. Preserve source assets
and save edits separately. This public skill, `tools/skybox/`, and the public
authoring tools are Apache-2.0. No private app source, internal tools, or
private catalog paths are used.

Paths such as `tools/`, `schemas/`, `reference/`, `examples/` and `.agents/` are
inside the public toolkit. With Locus Studio connected, call `get_workspace` and
use the folder it returns as `toolkit`. Studio ships the skills and schemas. If
`check_setup` lists the Locus tools as missing, call `install_tools` once to
download the rest. Without Studio, use a clone of
`EnterLocus/locus-support`. Run its commands by absolute path from the creator's
own project folder. Keep sources, renders and packages in that project. Never
write into the toolkit.

## Choose your View route

Most modern Views combine a 2:1 SDR panorama with one or more orthogonal
capability layers. Load only the references needed for the tracks the creator
asks for:

| Track / View capability | Read next |
|---|---|
| **1. Static 360° skybox** — concept base, restoration, 6-face enhancement, frequency-split merge, seam/wrap repair, native resolution & cost quotes | [Skybox workflow](references/skybox-workflow.md), [models and costs](references/models-and-cost.md), and [native resolution](references/resolution.md) |
| **2. 3D midground & large-scale parallax** — `midground.usdz`, `skyRadiusMeters` (`80..1600`, 1600 m default on terrestrial Views), 4-layer parallax (`< 150 m` real 3D + `>= 150 m` 3D-baked standees), terrain/foliage/rock/VRAM craft, `skyEntities`, `windSway`, `textureFlow`, `flowingWater`, View `ambientAnimations` & `interactiveStates`, plus 2.0 `midground.atmosphericMist`, `midground.sunShadowMap`, and `midground.shadowCasterEntities` | [3D midground](references/midground-3d.md) |
| **3. Realtime water, breaking surf & shimmer** — painted waterline rules, `water` (`ocean`/`still`, `bed.deepening` & `macro`, `reflectionRegistration`, `contactCalibration`, `glow`), computed `shore` (`1.4.9–1.4.11`, 4-edge bed taper, night horizon calibration), and high-altitude `waterShimmer` (`1.7.1+`, ocean/lagoon/reef + river `flowMap`) | [Water and shore](references/water-and-shore.md) |
| **4. Sky, clouds & 24-hour daylight** — procedural night `sky` (`stars`, `milkyWay`, `moon`, `aurora`, and 2.0 `sky.body` `blackHole`/`planet`), standalone `skyMask` (`1.7.1+`, universal 3D weather clouds/rain/snow), painted `clouds`, 3D volumetric `cloudSea` (`1.6.3+`, 2.0 `coverage`, `altitudeMeters` `[-250, 250]`), `weatherCloudsDefaultVisible`, and `environment.sunPath` (`daySky`, `panoramaGrade`, `light`, `panoramaBlend`, cloud-preserving dual masks) | [Sky, clouds, and daylight](references/sky-clouds-and-daylight.md). For a full day and night also read `guides/make-a-day-night-view.md` ([web](https://enterlocus.com/make-a-day-night-view/)) |
| **5. Video, atmosphere & spatial sound** — looping `.mp4` panorama regions (`media` + `media.dayNight`), `fireflies`, `pointLights`, and View `sound` v1/v2 | [Video, atmosphere, and sound](references/video-atmosphere-and-sound.md) |
| **6. Space & orbital profiles** — `blackHole`, `celestial` v1/v2 (`rings`, `advection`), and `nearOrbit` v1/v2 (`tiles`, `surface`, fallback proof) | [Space and black hole Views](references/space-and-black-hole.md). For a black hole also read `guides/make-a-black-hole-view.md` ([web](https://enterlocus.com/make-a-black-hole-view/)) |
| **Post-build 3D optimization** — automatic zero-visual-loss pass on any 3D `midground.usdz` (cutout card trim/order, keep-out-safe outer-zone merge, far LOD `>= 100 m`, texture hygiene) | `.agents/skills/optimize-asset-pass/SKILL.md` in `toolkit` |
| **Packaging & delivery** — Package v2 `.locusplace`, `thumbnail.jpg` vs `lighting-ibl.jpg`, `environment.condition`, ASTC KTX1 `gpuTextures`, `localizations`, validation & Apple Vision Pro check | [Package v2 delivery](references/package-v2-delivery.md) |

The toolkit also carries complete offline format specs
(`reference/locusplace-format.md` and `reference/locus-asset-format.md`), JSON
Schemas (`schemas/locusplace-v1.schema.json`, `schemas/provenance-v1.schema.json`,
`schemas/room-interactive-states-v1.schema.json`,
`schemas/view-celestial-v1.schema.json`, `schemas/view-celestial-v2.schema.json`,
`schemas/view-near-orbit-v1.schema.json`, `schemas/view-near-orbit-v2.schema.json`,
`schemas/view-black-hole-v1.schema.json`), and a stdlib package-builder
reference (`examples/locusplace/build_examples.py`). See
[Package v2 delivery](references/package-v2-delivery.md) for which scripts
under `tools/` are CLIs versus importable Python helpers.

## Core View authoring principles

- **Separate far skybox from real 3D geometry & keep Views architecture-free**:
  static panorama pixels provide no depth, motion, or parallax. When a View is
  meant to hold up under elevated Rooms or `Glide` / `Move` locomotion, keep the
  2:1 panorama strictly far-only (distant peaks, open horizon, sky) and build
  everything inside the playable envelope (`< 150 m` on `skyRadiusMeters: 1600`
  worlds) in real 3D. Never put 2D cutout billboards inside the reachable/near
  zone, and do not bake unrequested centerpiece buildings into a View so Rooms
  and Views remain freely composable.
- **Design every View to coexist with arbitrary Rooms**: Room
  `viewMidgroundVisibility` (`terrainOnly`/`hidden`) is deprecated for new Rooms
  because large-scale Views keep their land in `midground.path`. Always isolate
  walkable/gradable ground in `terrainEntities`, keep the central ground gentle
  enough for Room placement, and split near props into tight-bounded individual
  units so Room keep-out hides only colliding items.
- **Verify in harsh daylight, across midnight, and at 1:1 native zoom**:
  twilight-only beauty renders hide ridgeline white halos, raised horizon bars,
  flat terrain, and near/far water seams. Before device testing, inspect bright
  Noon cardinals, pitch-down foreground, elevated overlooks (`+25 m / +45 m`),
  midnight crossings (`23:55 / 00:00 / 00:05`) for 24-hour Views, and **1:1
  native-resolution zoomed crops** (see
  [Package v2 delivery](references/package-v2-delivery.md#pre-headset-visual-qa-and-common-defect-checklist)).
- **Respect capability coexistence and version floors**:
  - `blackHole` (`1.3.4+`) and `nearOrbit` (`1.3.0+`) exclude `celestial`,
    `sky`, `media`, `midground`, `water`, `shore`, `fireflies`, `clouds`,
    `pointLights`, `environment.sunPath`, and `skyRadiusMeters`.
  - `shore` (`1.4.9+`) excludes root `water`, `midground.water`, space
    profiles, and any Room `ocean` region in the same package.
  - `cloudSea` (`1.6.3+`, Locus 1.7.0+; `coverage` and `altitudeMeters` `[-250, 250]` in Locus 2.0.0+; `baseDeck` deprecated in 2.0.1) excludes root `water`, `shore`,
    `midground.water`, painted `clouds`, `celestial`, `nearOrbit`, and
    `blackHole`; it coexists with `midground.path`, `sky`, `sunPath`,
    `fireflies`, `pointLights`, sound, and any paired Room.
  - `skyMask` (`1.7.1+`, Locus 2.0.0+) provides a standalone 2:1 grayscale PNG
    sky mask for universal 3D weather clouds, rain, and snowfall; it excludes
    `sky`, `celestial`, `nearOrbit`, and `blackHole`.
  - `sky.body` (`blackHole` or rotating `planet`, Locus 2.0.0+) cannot coexist
    with `sky.moon` and is excluded on `celestial` skies.
  - `waterShimmer` (`1.7.1+`, Locus 2.0.0+) adds panorama-space high-altitude
    ocean/lagoon/surf/river shimmer (`<= 2048 px` RGB mask + optional `flowMap`).
  - `midground.atmosphericMist` and `midground.sunShadowMap` (`1.7.1+`) require
    `midground.path` and `environment.sunPath.light.midground: true`;
    `midground.shadowCasterEntities` (`1.7.1+`) requires `midground.path` and
    must be disjoint from `terrainEntities`.
  - `environment.sunPath` (`1.3.0+`) requires `sunFreeSky: true` and a
    `sun-free-sky` provenance entry, and excludes `environment.directSun` and
    static `sunVisibility` bakes; `daySky` / `panoramaGrade` / `light` (`1.4.9+`)
    exclude `clouds`, `midground.water`, `midground.flowingWater`, `sky.aurora`,
    and `media` (unless paired with `media.dayNight`, `1.4.11+`).
  - Always pass `--current-app-version <target-version>` explicitly to
    `tools/pack_locusplace.py` and `tools/validate_locusplace.py` (default is
    conservatively `1.0.0`).
- After packing and validating a View, deliver an atomic real-file copy by
  default unless the creator opts out. Follow the [delivery checks](references/package-v2-delivery.md)
  and require `tools/verify_mac_preview.py --require-server` to pass for live pickup.
  For a standalone View use `viewID` and `isRoomVisible: false`.
- **Keep verification boundaries honest**: metrics (seam ratios, sharpness
  scores, NCC) locate defects but never certify visual quality; flat renders and
  perspective audits are distinct from Locus import and physical Apple Vision
  Pro stereo depth, glare, frame pacing, and comfort review.

## Original midground objects

Skip modeling for panorama-only Views. Keep placement and scale under author
control. For trees, undergrowth, driftwood or a planted shore, follow
[From one plant to a landscape](references/midground-3d.md#from-one-plant-to-a-landscape).
The same guide covers 3D midground export.

Model new 3D assets locally in Blender by default, including complex props.
Do not ask for a model, a provider choice, an API key or a credential location.
Do not probe for generation credentials or offer a paid 3D service. Use existing
creator assets when requested. If useful, supplement original work with verified
CC0 or CC BY 4.0 assets and retain credit, source, license and changes.
Never trace, project or submit restricted stock or its screenshots.

1. Study real examples and the approved concept. Build an editable rough version
   end to end. Make creative decisions within the brief. Preserve scale and
   the source scripts, including original texture generation.
2. Spend most of the pass inspecting and improving quick renders. Compare the
   reimported asset with references from front, back, close up and in context.
   Check adjacent frames for shimmer and exercise any interaction. Fix the worst
   visible defect first. Rebuild weak elements when small changes stall.
3. Treat that result as a draft. Within the requested quality and time budget,
   get a fresh independent critique of the frames when available and authorized,
   then take another full pass. In Studio follow its Art Director round limits.
   Inspect sharp final renders, triangle count, texture footprint and grounding.
   Report remaining weaknesses and skipped checks, including absent review.

Only if the creator explicitly requests paid generation, use an already configured
tool within an approved scope and cost cap including retries. Record costs and
rights. If unavailable, continue locally and explain the limitation.

## Paid-API and static-skybox checkpoints

Quote paid image and audio work separately and get explicit approval before
spending. Permission for one medium does not authorize another. For Track 1
(static 360° skybox restoration and 6-face enhancement), enforce two
creator checkpoints (full step-by-step workflow in
[Skybox workflow](references/skybox-workflow.md), pricing formulas in
[models and costs](references/models-and-cost.md), and native sizing in
[native resolution](references/resolution.md)):

1. **Checkpoint 1 — Freeze the base layout first**: start from a supplied
   panorama or a host built-in 360° base (do not begin by asking for a paid API
   key). Present the actual panorama (with native 360° preview where supported,
   plus perspective/seam crops), wait for layout acceptance, and freeze its
   exact file, dimensions, prompt, and SHA-256.
2. **Checkpoint 2 — Quote before every paid submission**: offer tested API
   routes (Nano Banana Pro baseline, Nano Banana 2.1 lower-cost candidate, GPT
   Image 2.6 Sunburst) only for requested paid enhancement. Use configured
   access only. Otherwise keep the approved base and report any quality gap.
   Offer Standard vs Batch where eligible, and quote the full stage plan `N_paid = B + G + F + R + E`
   with output + input/thinking charges and calculated native ERP size (never
   promise 12K or force-enlarge undersized faces). Wait for explicit creator
   approval before submitting paid calls unless the creator explicitly
   authorizes a declared full plan under a combined cap.

## Worked examples

Find one by the field it uses. The index covers every downloadable Room, View
and Scene, plus small samples a script makes on this computer:

```sh
python3 tools/sample_index.py --find midground.water --kind view
python3 tools/sample_index.py --get <ID> --to <scratch folder>
```

`--get` checks the file and unpacks it into a new folder. Read its manifest and
look at its assets there. `examples/locusplace/build_feature_samples.py` makes
minimal samples of rarely used features (lake with shore and surf, storm
clouds, moving shadows, point lights, water shimmer). They show
how the parts fit together, not how good a finished place should look.

Finished Locus Views are published as worked examples. The manifest is
<https://enterlocus.com/data/place-examples.json>; people can browse the same files at
<https://enterlocus.com/gallery/?examples>. Records with `kind: "view"` give
`packageID`, `title`, `license`, `features`, a `package` (`contentVersion`,
`minimumAppVersion`, `url`, `byteCount`, `sha256`), and usually `source: null`.
The [Sakura Coast agent tutorial](https://enterlocus.com/examples/sakura-coast/README.md)
pairs a moving View with a stationary Room. Use it to inspect the USDZ loop
and change its default speed. View feature ids are `view-animation` (animated
midground), `video` (looping video regions), `water`, `flowing-water`,
`shore`, `midground` (3D midground USDZ), `day-night`, `procedural-sky`,
`celestial`, `clouds` (animated cloud sea), `particles`, `interactive-states`
(pinch-operable midground props, Locus 1.6.0+), and `sound`. Those
features correspond directly to the capability references in this skill; use
these packages to study how a finished View structures its assets, `destination.json`,
thumbnail, appearance, and `provenance.json`. Room-only ids such as `room-tv`
(Room TVs) and `baked-irradiance` (v14 baked irradiance lightmaps) are explained
in the build-original-locus-room skill.

A record may also have `upcoming`: a newer revision for a Locus `appVersion`
that is not public yet, with its own `package`, `source`, `features` and
optional `notes`. The current public App cannot install it; use the main
`package` unless the creator targets that version, and check an upcoming
revision with that release's public tools: the current validator may not know
its newest fields yet. At release closeout the upcoming revision becomes the
main entry.

Check `byteCount`, download into scratch space, compare `shasum -a 256` with
`sha256`, validate with `python3 tools/validate_locusplace.py
--current-app-version <target-version> <file>`, then unzip and read
`locusplace.json` and `catalog/destinations/<destination-id>/destination.json`.

Examples marked `LicenseRef-EnterLocus-Example` (version 1.1) may be studied,
changed and used freely as templates for the creator's own Views, and what the
creator makes may be used anywhere, including commercially. When the result
will be part of a commercial product or service, or sold, replace the example's
panoramas, video and sound with the creator's own: renamed, recoloured,
rearranged or partly swapped example assets still count as the example. Never
re-upload the original files (link to the Gallery page instead), and do not use
Locus names, logos or app icons or imply endorsement by EnterLocus.com.
Third-party components keep the terms in each `provenance.json`. Full terms:
<https://enterlocus.com/asset-rights/#example-license>.
