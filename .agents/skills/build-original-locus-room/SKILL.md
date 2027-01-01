---
name: build-original-locus-room
description: Build an original 3D Room for Locus on a Mac, from a concept image and metric layout to a checked Package v2 archive and physical Apple Vision Pro iteration. Use for a new Room or an original professional 3D scene. No image-generation provider or API key is required.
---

# Build an Original Locus Room

## Local Studio review

For local previews, check Studio MCP or its bundled CLI and call `get_workspace`
before choosing a destination. Respect opt-outs. Use one connection per task,
unique IDs and stable filenames in the confirmed `dropFolder`. Leave other
drops and Share settings alone. See [Studio checks and runnable examples](https://github.com/EnterLocus/locus-support/blob/main/docs/studio-agent-preview.md).

- Review the first usable export and each meaningful revision against the brief.
  Require `validate_drop` to return `valid`. Call `load_revision` with explicit
  IDs and only the validated target and dependencies in `drops` or `dropList`.
  Verify revisions and `feedbackTargetID`. Open the `capture_viewport` images.
  Check eye height, clearance and floor contact from the starting seat and a second angle. Inspect lighting on and off before the final bake.
- For motion in Studio 1.3+, use `set_simulation_time` then `step_frames`,
  `capture_sequence` or `replay_camera_path`. Compare changed and repeated
  phases. Resume live time and inspect a real recording for cadence. If a tool
  is missing, repeat poses manually and report what remains unverified.
- Follow the Art Director loop in `docs/studio-agent-preview.md` for Draft 1.
  Default to Standard (at most one targeted refinement round). Quick uses
  self-checks only. Showcase permits up to three rounds. Stop early on KEEP.
  One agent can complete the review when a fresh visual subagent is unavailable
  or not permitted. Disclose self-review. For reviewed drafts use `capture_art_review` when available to judge the unadjusted delivery.
  Compare foreground depth, window framing, light on the floor and furniture, foliage and materials at actual seat height.
  Keep focused edits quick. Always inspect the final export.
- Revalidate and reload after source edits. Use
  `capture_comparison` before and after with matching settings. Recheck nearby
  states. For live delivery confirm `submit_update` is ready for the same revision.
- **Post-build 3D asset optimization pass (automatic before final delivery):**
  Right after visual sign-off (post Draft-1 polish) and before final `.locusplace`
  delivery, read and run `.agents/skills/optimize-asset-pass/SKILL.md` in `toolkit`
  (Pass A cutout foliage trim/ordering, Pass B region/module mesh merging respecting
  all light layers, Hide Desk, roof/wall, glass and animation boundaries, and Pass D
  low-frequency texture hygiene; skip if Step 1 triage already passes within budget).
  Revalidate with `tools/check_room.py` and `tools/validate_locusplace.py`, and
  verify zero visual regression with `capture_comparison` (day, night lights ON/OFF,
  and Hide Desk) before calling `submit_update`.

On “continue” or “继续”, check `get_feedback` for the assigned `targetID` with
`status=open` **before editing**. Read every note and attachment, replay the
relevant view, and use `report_progress` per `feedbackID`. Mark addressed only
after rechecking the replacement and supplying its `newRevision`. Wait in the
original chat between reviews. Do not poll.


This public workflow takes an original Room from design input to a Package v2
archive that a creator checks on Apple Vision Pro. A concept image guides the
design; it is not proof that the delivered Room works, looks right, or is
comfortable on device.

It needs macOS, Blender, Xcode or the Xcode Command Line Tools, and the installed
Locus app. It does not need private Locus source code, internal tools, a
Simulator, an API key, or a particular image-model vendor. Use Python 3.9 or
later and pass the Locus version being targeted to `--current-app-version`.

Paths such as `tools/`, `schemas/`, `reference/`, `examples/` and `.agents/` are
inside the public toolkit. With Locus Studio connected, call `get_workspace` and
use the folder it returns as `toolkit`. Studio ships the skills and schemas. If
`check_setup` lists the Locus tools as missing, call `install_tools` once to
download the rest. Without Studio, use a clone of
`EnterLocus/locus-support`. Run its commands by absolute path from the creator's
own project folder. Keep sources, renders and packages in that project. Never
write into the toolkit.

When Studio offers `check_setup`, call it before the first build. It returns the
paths of Blender and Blender's own Python, and says what is missing. Ask the
creator before installing anything.

Headless Blender, its bundled Python, and the Swift tools that the validators
and checker compile may fail to start, hang, or fail to write their module
cache inside a restrictive agent sandbox. When that happens, run the same
command outside the sandbox through whatever permission your environment
provides for local tools; do not change the command or skip the check.

Package a Room and a View as separate Package v2 import archives with separate
stable `packageID` values. This is the default even when they are designed as a
pair: each archive can then be replaced, removed, and iterated without changing
the other. A combined Package v2 archive remains supported for content that
really shares one lifecycle, but is not the normal creation or review delivery.

Any capable external agent can perform the normal workflow. For a clean-room
demonstration, start that agent with fresh context and give it only the public
repository, this skill, the creator's inputs, and public tools. Do not use a
Simulator in either case. Renders and archive checks establish useful evidence
but leave physical-device appearance, tracking, scale, and comfort as device
acceptance gaps until the creator checks them.

The creator can work entirely through conversation and Studio feedback.
Handle project setup, Blender runs, package checks, preview delivery and
revisions yourself. Ask for creative choices or missing access as needed.
Keep shell commands and file transfers on the agent side.

## The four steps

Read the linked reference when beginning its step. The public
[Package v2 guide](https://enterlocus.com/reference/locusplace-format/) and
[field reference](https://enterlocus.com/reference/locus-asset-format/) are
the canonical online contracts.

| Step | Creator and agent outcome | Reference |
| --- | --- | --- |
| 1. Choose a concept image | The creator supplies or selects one clear visual target. | [Concept and brief](references/concept-and-brief.md) and [design language](references/design-language.md) |
| 2. Derive a metric layout | The agent turns that image into a buildable floor plan and seat layout before modeling. | [Concept and brief](references/concept-and-brief.md) and [larger Rooms](references/larger-rooms.md) |
| 3. Build, review, optimize, and package | The agent models from both inputs, repairs the editable source, runs the post-build 3D asset optimization pass (`.agents/skills/optimize-asset-pass/SKILL.md` in `toolkit`), and produces a checked Room-only Package v2 archive plus portable editable source. | [Headless Blender](references/blender-headless.md), [materials and export](references/materials-and-export.md), [lighting and glass](references/lighting-and-glass.md), [Room TVs](references/room-tvs.md), [interactive states](references/room-interactive-states.md), [special features](references/room-special-features.md), [Room interface](references/room-interface.md), and [Package v2 delivery](references/package-v2.md) |
| 4. Check on Apple Vision Pro and iterate | The creator checks the exact archive on the physical device and sends screenshots and concrete findings back to the agent for revisions. | [Device preview and report](references/device-preview-and-report.md) |

## 1. Choose a concept image

The creator produces or selects a single concept image using ChatGPT, any
text-to-image model, another image model, a supplied photo or sketch, a
Blender blockout, or their own image. Image generation is optional: there is
no provider, API, or paid-service prerequisite. The image should establish the
principal view, mood, architectural type, major materials, opening, and
day/night state. It is the camera and visual target for review.

Outdoor mountains, water, clouds, or city light in the concept image establish
framing and daylight, **not** geometry for the Room. In Virtual Space, Locus
surrounds the Room with whichever 360° View the visitor pairs with it. Never
model or export a skybox sphere, curved backdrop/cyclorama, scenery card, or
distant terrain mesh inside the Room's `scene.usdz`.

Record the Room's intended purpose, each seat and its purpose, desk-backed
seats, semantic luminaire groups (separating primary overheads from small
mood/task/cove lamps so turning big lights off leaves a cozy evening scene),
optional TVs, interactive features, animation or sound, and a rights
inventory for every supplied or incorporated asset. Record material AI use
truthfully in `provenance.json`: `aiGenerated: true` names every materially
contributing generative provider in `aiProvider`; a DCC, renderer, exporter,
or ordinary build tool is not an AI provider. Embedded content must permit
redistribution in the delivered USDZ.

## 2. Derive a metric floor plan and seat layout

Before building geometry, the agent derives a metric floor plan from the
concept image. It is a layout target, not a dump of exported anchors. Specify
the Room envelope and dimensions; opening widths, heights, and locations;
floor levels and transitions; usable paths and clearance; and the View opening
or virtual wall/roof references. Room Portal opens detected real walls;
virtual references do not create portals.

For every seat, record its intended eye position and facing direction, purpose,
forward focal point, and whether it is desk-backed or lounge seating. For a
desk-backed seat, define the tabletop and usable working relationship; for a
lounge seat, define the relaxed view and circulation around it. Include the
principal comparison camera's eye height, direction, framing, and field of
view. The plan must make each path, seat surround, ceiling height, and opening
reviewable before detail work begins.

When the Room has a natural place to sit and watch, such as a living room
sofa, media room, den or bedroom, offer a TV; Room TVs require Locus 1.4.9 or
later. Plan each TV with the seats that watch it: size it by viewing distance,
face it toward its main seat, keep its center near seated eye level, and leave
the area under it clear for the remote. See [Room TVs](references/room-tvs.md)
  and the step-by-step `guides/add-a-tv.md` ([web](https://enterlocus.com/add-a-tv/)).

## 3. Build from the image and layout, then package the result

The agent models from both the concept image and the metric layout, preserving
the editable source, scripts, textures, and review renders. Blender Python in
background mode is the default build route and needs no Blender MCP; another
professional 3D workflow is fine when the creator chooses it.

Divide authoring by **constraint-bound structure and scene orchestration vs.
standalone freeform props**, rather than generating an entire Room as one 3D
mesh or drawing a naive line between hard and soft materials. Blender Python (or
the creator's chosen DCC) owns the spatial skeleton, architectural envelope,
stairs, guardrails, mullions, single-sheet transmissive glazing, rectilinear
tables and cabinetry, `deskEntitiesByTeleportID` tabletop slabs, `Hide Desk`
groups, TV screen quads, empty water basins, luminaire groups, lightmap baking,
and calibrated seat anchors. Start sculpted props in the same editable build.
Give cushions seams and a load-bearing profile. Give plants a branching
structure and painted leaves. For a potted tree, rock garden or planted
terrace, follow [Planting a Room](references/blender-headless.md#planting-a-room).
Keep the shell and movable parts separate. Never generate a whole Room
or architectural shell as one 3D mesh. See
[Decide what to code, source, or generate](references/blender-headless.md#decide-what-to-code-source-or-generate).

Reuse suitable local textures first. If a surface needs a custom procedural
bake, follow [Optional local material baking](references/materials-and-export.md#optional-local-material-baking).
If Studio offers `materialTools`, use `list_materials` to find a match.
If available, call `bake_material` for the requested work without
a separate prompt. Respect requests to keep existing maps. If unavailable,
use existing maps or Blender. Never install a separate generator.

Use
[Headless Blender](references/blender-headless.md) for the default route and
[Materials and export](references/materials-and-export.md#asset-and-texture-inputs)
for asset inputs. If original modeling leaves a gap, check suitable
licensed models and textures. Candidates
include [Poly Haven](https://polyhaven.com/models), NVIDIA's
[SimReady assets](https://huggingface.co/datasets/nvidia/simready-assets), and
Scenario's [3D collection](https://huggingface.co/datasets/scenario-labs/3d-collection),
and [Amazon Berkeley Objects GLB](https://huggingface.co/datasets/codepawl/abo-glb)
for furniture and household objects (CC BY 4.0; retain attribution and changes).
The creator can also provide assets or use ChatGPT or another image model to
generate textures. Select only useful assets, verify their individual terms,
record provenance, and prepare them for Blender and USDZ export. Free or
generated inputs are optional, and no paid provider is a prerequisite.

**Original props**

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
rights. If unavailable, continue locally and explain the limitation. See the
[optional paid generation](references/optional-paid-generation.md) only on request.

Match the comparison camera to the concept image, review the blockout before
detail, and review the finished Room against both the image and layout.

Render the principal view, exterior and thumbnail views, plus enough
overlapping views at every declared seat to inspect the forward view, complete
surround, above, and below. Fix the editable source—not a hand-edited ZIP—for
floating or intersecting objects, unsupported props, incomplete walls or door
frames, light leaks, backwards fixtures, single-sided lamp shades culled from
below, luminaires buried inside cabinets, clipping, poor sightlines, or clutter
blocking the central work zone of mapped desks.
Seat eye points belong in front of the backrest over the cushion (not at a
chair center), **every declared seat must sit over physical seat furniture**
comfortably inset (`>= 0.5 m`) from unguarded drop-offs unless the creator
explicitly requested a standing overlook, every backrest/back cushion/throw
pillow must be mathematically verified in world space to lean **backward** away
from the sitter (`dot(top_25%_centroid - bottom_25%_centroid, seat_forward) < 0`),
and `sourceFloorOffset` must compensate for any negative-Y
foundation plinth (`authoredFloorY - boundsMinY`).
Keep `thumbnail.jpg` honest and faithful to the approved viewpoint: mount a
complementary outdoor panorama outside windows (never blank grey), **preserve
an approved interior thumbnail viewpoint even when revising a Room into a
dramatic elevated or floating exterior structure** (exterior architecture
belongs in **Preview in 3D**), and never include Cycles-only optical illusions
(such as planar reflecting-pool mirror reflections or opaque white light-beam
cones) that do not exist in real time. Use [Materials and export](references/materials-and-export.md)
for export-safe PBR and [Lighting and glass](references/lighting-and-glass.md)
for controlled fixtures, baked irradiance lighting, and glazing. For neon,
lampshades, a sense of speed or a stylized look, read
[Effects without full-screen post-processing](references/materials-and-export.md#effects-without-full-screen-post-processing).
Room materials are brighter on the headset than on the Mac, so leave final lamp
and white-wall brightness unapproved until it is seen there. A lamp that
only glows as a fixture is incomplete when the scene calls for it to light
nearby architecture: bake each semantic luminaire group into its own
`lighting.bakedIndirect.layers` image using **`mode: "irradiance"`** (Locus
1.6.0+, protocol floor `minimumAppVersion: "1.5.2"`) so Locus multiplies
albedo-free irradiance on `LocusIndirectUV` (`UV1`) by each material's
full-resolution `baseColor` on `st` (`UV0`) at runtime—keeping stone, wood
grain, rugs, and fabrics sharp when Room Lights turn on. Use the bundled
standalone baker (`scripts/bake_irradiance.py`) and photometry checker
(`scripts/audit_lighting_photometry.py`) to lint light groups, pack
`LocusIndirectUV`, deduplicate indirect materials, bake sharp direct plus
low-passed bounce passes into 16-bit sRGB PNGs with a bounded shared
`irradianceScale` (target `<= 6.0`, ceiling `<= 8.5`),
and verify zero highlight clipping, bounded near-lamp exposure, and clear
overhead-off mood contrast before packaging. A single shared atlas (`bakedIndirect.image`) is only appropriate
when every lamp is controlled solely by Room master/overall EV, and legacy
`mode: "radiance"` is only for untextured flat-palette Rooms or older targets.

Model each TV screen as one flat 16:9 quad of its own, with its own UVs and a
non-emissive off-state material, set a few millimetres in front of its frame.
Declare it in `tvs` and set `minimumAppVersion` to `1.4.9` or later, as
described in [Room TVs](references/room-tvs.md).

When the Room includes operable doors, motorized pergola louvers, or
multi-stage fireplaces (`interactiveStates`, Locus 1.6.0+, protocol floor
`minimumAppVersion: "1.5.1"`), keep moving parts and interactive emissive
meshes outside `Locus_BakedIndirect`, exclude clear glass from `targetEntities`,
follow the Blender-to-USDZ axis table, and declare `interactiveStates` plus
`minimumAppVersion >= "1.5.1"`, as described in
[Room interactive states](references/room-interactive-states.md).

When the brief calls for fireplace flames (`particleEffects`), a Room pool or
basin (`water`), waterfalls or cascades (`flowingWater`), UV-scrolling streams
(`textureFlow`), spatial sound or music (`sound.json`), looping `.mp4` surfaces
(`videoSurfaces`), custom outdoor View-ground clipping (`viewGroundFootprint`),
monumental `repeatableModules` or `atmosphericMist`, Locus 2.0.0 weather / Glide
terrain following and collision / View-shadow reception compatibility, Scene-attached Decor Lights, or
experimental `ambientAnimations`, read [Special features](references/room-special-features.md)
before modeling so those anchors, empty pool basins, flow UVs, and bindings are
authored cleanly in Blender and declared in Package v2.

Before delivery, follow [Flicker prevention](references/flicker-prevention.md):
avoid duplicate and near-coplanar surfaces, run the public geometry audit on
the source and exact exported USDZ, and review a slow camera move. Fix reported
visible-surface risks or document an intentional overlap; record incomplete
scopes. Do not wait for creator feedback to inspect lamp openings, trim,
glazing, and thin detail. A clean geometry report does not prove no flicker.

Export one self-contained USDZ in meters, +Y up, with world -Z forward, and
store its ZIP members uncompressed. Leave window glazing transmissive and
openings completely clear to the outside world: exclude any Blender World
environment or temporary preview backdrop from `scene.usdz` along with preview
cameras and authoring lights. Inspect the exported USDZ as well as the
authoring scene: its axes, scale, unique
referenced entity names, texture packaging and paths, transparency, fixture
emission, and bounds. `usdchecker` can accept a USDZ whose appearance is still
wrong in the app.

Package the Room as a Room-only Package v2 archive—the canonical
feature-complete import format—and deliver that importable archive together
with portable editable source. If this Room has a companion View, package and
deliver the View independently with its own `packageID`; do not combine them
for an ordinary iteration. Preserve the Room `packageID`, space ID, teleport
IDs, and exported entity names across Room revisions; increase `contentVersion`
whenever that archive's bytes change. Derive `anchorXZ` and
`sourceFloorOffset` from the final exported USDZ bounds after axis and
root-transform conversion, rather than copying DCC coordinates. Use
`tools/pack_locusplace.py` and `tools/validate_locusplace.py` as described in
[Package v2 delivery](references/package-v2.md).

The older five-file flat ZIP is a compatibility appendix in
[room interface](references/room-interface.md): it receives a new UUID on each
import and is not this workflow's default delivery format.

Validate the exact delivery archive with an explicit, empty render directory:

```sh
python3 tools/check_room.py --current-app-version <target-version> \
  --renders /absolute/path/to/renders /absolute/path/to/MyRoom.locusplace
```

Read every checker warning and inspect the complete render contact sheet. In
`check_room.py` renders, clear windows and openings are expected to show the
checker's plain dark, near-black background rather than outdoor scenery; painted
mountains or sky through a window mean an exported backdrop mesh is blocking
the View. `--current-app-version` and the explicit `--renders` directory are
required evidence for this handoff. Correct the editable source, rebuild,
repack, and recheck when either render review or the checker exposes a problem.
A passing archive remains narrower evidence than physical-device acceptance.

## 4. Check the exact archive on Apple Vision Pro and iterate

Keep editable sources and previous builds in the project. Preserve Room and
seat IDs and increment the content version. After `tools/check_room.py` passes,
use the [atomic delivery steps](references/package-v2.md) by default unless the
creator opts out. Confirm live pickup with `tools/verify_mac_preview.py` before
reporting it. Use the Room ID in `contents.spaceIDs` for Room feedback, which
can differ from the package ID. For Scene feedback check the active Scene ID.

Alternatively (or on earlier Locus versions), the creator imports the exact
checked Package v2 archive from Files or a direct HTTPS URL on a physical Apple
Vision Pro. In **Preview in 3D**, inspect the full model, materials, bounds,
and thumbnail relationship. Pair the Room with a View, enter Virtual Space, and
check actual appearance, scale, reach, readability, comfort, and lighting in
the intended conditions.

Try every declared seat: its forward view, full surround, headroom, footroom,
focal point, clipping, facing direction, and usable path. For every desk-backed
seat, check tabletop alignment and **Hide Desk** when declared; its group must
contain the table and everything resting on it. Try every light control and,
if present, each experimental animation switch, speed, and replay interval.
Turn on every TV from the seats that watch it, using Locus 1.4.9 or later.

The creator sends the archive hash, screenshots or recordings, and concrete
observations to the agent. For example, record when a lamp flickers or show a
wall fixture from multiple angles when it appears detached. Investigate the
actual cause; do not assume a static render proves a flicker fix. The agent
repairs the editable source, exports a new USDZ, rebuilds the archive, reruns the exact-archive
checker and affected render review, and returns a revised archive. Reimport the
revised archive while keeping the stable IDs, incremented `contentVersion`, and
saved settings behavior described in the device reference; then repeat the
affected physical-device checks on that exact revised archive. Report its hash,
target app version, checks performed, and every unavailable check as `not
verified`. Do not infer device acceptance from a render, importer result,
command exit code, or archive validation.

## Worked examples

Finished Locus Places are published as worked examples. Study one that matches
the brief before building, to see how a real Room solves the same problem, and
use it freely as a template for the creator's own Room.

Find one by the field it uses. The index covers every downloadable Room, View
and Scene, plus small samples a script makes on this computer:

```sh
python3 tools/sample_index.py --find interactiveStates --kind room
python3 tools/sample_index.py --get <ID> --to <scratch folder>
```

`--get` checks the file and unpacks it into a new folder. Read its manifest and
look at its assets there. `examples/locusplace/build_feature_samples.py` makes
minimal samples of rarely used features. They show
how the parts fit together, not how good a finished place should look.

- **Manifest:** <https://enterlocus.com/data/place-examples.json>. Each record has `packageID`, `kind` (`room` or
  `view`), `title`, `license`, `features`, `package`, and `source`, which is
  `null` when no Blender source is offered. Both files list `url`,
  `byteCount`, and `sha256`; the package adds `contentVersion` and
  `minimumAppVersion`, the source adds `sourceVersion` and `blenderVersion`.
  People can browse the same files at
  <https://enterlocus.com/gallery/?examples>.
- **Upcoming revisions:** a record may also have `upcoming`, a newer revision
  that needs a Locus version not yet public. It gives that `appVersion` plus
  its own `package`, `source` (or `null`), `features`, and optional `notes`.
  The current public App cannot install it; use the main `package` unless the
  creator targets that `appVersion`. Check an upcoming revision with that
  release's public tools; the current `tools/validate_locusplace.py` may not
  know its newest fields yet. At release closeout the upcoming revision becomes
  the main entry.
- **Features:** pick examples by `features`. Room-relevant ids are
  `light-layers` (baked, switchable lamp layers), `baked-irradiance` (albedo-free
  `mode: "irradiance"` lightmaps keeping full-res surface textures crisp, Locus
  1.6.0+), `interactive-states` (pinch-operable doors, louvers, or multi-stage
  hearths, Locus 1.6.0+), `generated-furniture` (image-to-3D furniture inside the
  Room), `room-animation` (authored USDZ animation), `background-sound`
  (for example, the train in the [Sakura Express tutorial](https://enterlocus.com/examples/sakura-coast/README.md)),
  `music`, `sound` (spatial
  ambient sources), `particles` (fire or fireflies), `room-tv` (Room TVs, Locus
  1.5.0), `water`, and `flowing-water`. View ids are listed in the build-a-view
  skill.
- **Fetch and inspect:** check `byteCount` first (source bundles can exceed
  1 GB) and download only what the brief needs, into scratch space outside the
  creator's deliverable:

  ```sh
  curl -fL -o example.locusplace "<package.url>"
  shasum -a 256 example.locusplace   # must equal package.sha256
  python3 tools/validate_locusplace.py --current-app-version <target-version> example.locusplace
  mkdir example && unzip -q example.locusplace -d example
  ```

  Read `locusplace.json`, then `catalog/spaces/<space-id>/space.json`,
  `teleport-points.json`, and `provenance.json`. A source bundle is a ZIP with
  the Blender file, its textures, and related source files; open it in
  background Blender of the listed `blenderVersion` to inspect objects,
  materials, light layers, and export settings. When `sourceVersion` differs
  from the package `contentVersion`, the Blender file belongs to that other
  revision.
- **License limits:** examples marked `LicenseRef-EnterLocus-Example` (version
  1.1) may be studied, changed, and used as templates, by hand or by an agent,
  for the creator's own Rooms and Views; what the creator makes may be used
  anywhere, including commercially.
  - When the result will be part of a commercial product or service, or sold,
    replace the example's models, textures, panoramas, video, music, and sound
    with the creator's own. Renamed, recoloured, rearranged, or partly swapped
    example assets are only small changes and still count as the example.
  - Never re-upload the original example files; link to the Gallery page.
  - Do not use Locus names, logos, or app icons, or imply that the work is
    official or endorsed by EnterLocus.com.
  - Record the real inputs, including any example assets, in
    `provenance.json`.
  - Atrium Loft, Courtyard Gallery, and Horizon Atelier are CC BY 4.0, so
    their Locus-authored parts may be reused with the credit that license
    requires. Third-party components keep the terms named in each example's
    `provenance.json`.
  - Full terms: <https://enterlocus.com/asset-rights/#example-license>.

## License

This skill, its references, and bundled scripts are licensed under the
[Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0). See
`LICENSE.md` and `LICENSES/Apache-2.0.txt` in the toolkit for scope.
