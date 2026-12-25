# Authoring tools and formats

Start with [Make your own Room](https://enterlocus.com/make-a-room/). This page maps the skills, tools and formats behind it.

## Rooms and packages

The repository includes a tool-agnostic Room integration guide and an optional
Room-building skill at `.agents/skills/build-original-locus-room/`. Its default
workflow has four steps: choose a concept image (ChatGPT, another image model,
or a supplied picture); ask the agent for a metric floor plan and seat layout;
model from both image and layout, export and check an importable Package v2
archive; then import on Apple Vision Pro and feed observations back to the
agent for revisions. Use only these public docs, skill, and tools; Locus app
source and a Simulator are not required. The agent reviews the model and every
seat, derives seats from exported USDZ bounds, and runs `tools/check_room.py`
with an explicit render directory before each device iteration. No API key is required; paid generation is
optional. Complete Package v2 is the recommended feature-complete import
format in Locus 1.2.1 and later. Use `tools/pack_locusplace.py` and
`tools/validate_locusplace.py` with [the complete-package guide](../reference/locusplace-format.md)
for stable IDs, updates, localized metadata, and supported current View and
Room fields. Use the [Studio workflow](../.agents/skills/build-a-locus-scene/references/studio.md)
to copy the package to the watched Preview Drop Folder. For live pickup run
`python3 tools/verify_mac_preview.py <watched-file> --app-version <target-version> --require-server`
while sharing. For offline package discovery use `python3 tools/locus_preview.py --check <path>`.
To host Rooms, Views, Scenes, series and your own blind boxes, follow the
[personal catalog server guide](../reference/personal-catalog.md) and try the
[example with optional box previews](../examples/personal-catalog/scenes.json).
The older flat packer, validator, scaffolder, and downloadable Room examples
remain intentionally available for simple compatibility archives; they cannot
carry complete-package-only fields. The flat validator supports Room contracts
through v10; the downloadable demo Rooms intentionally remain historical v5 examples. A flat archive does
not expose every current feature.
The skill bundles offline references, a Package v2 seat conversion helper, and
compatibility tools. For automated authoring from a blank brief, it defaults to
headless Blender Python with saved render review; creators can still use their
preferred professional 3D workflow. No open Blender window or Blender MCP is
required for that default route. For previews, [connect the agent to Locus
Studio over MCP](https://enterlocus.com/locus-studio/#agents). The free Cloud Fan Pavilion download
demonstrates experimental Room animation playback.

For a complete, candid worked record—including the creator brief, concept,
editable source, exact import archive, Apple Vision Pro screenshots, rights,
and unresolved lamp defects—see the [Alpine Scriptorium Sol 1.1.1 public
example](../examples/gothic-mountain-library/README.md). It preserves an older
combined Room/View/Experience package; new work should follow the separate
Package v2 workflow above.

Experimental Room animation metadata, playback controls, speed, and replay
intervals are documented at
<https://enterlocus.com/experimental-room-animations/>. They are not presented
as a stable production authoring contract.

A reproducible one-seat walkthrough is available in the [Room integration guide](https://enterlocus.com/build-a-room/#minimal-room). `tools/build_minimal_room.py` creates its geometry, source file, review renders and public metadata from scratch. The [runtime interaction reference](https://enterlocus.com/reference/locus-asset-format/#how-locus-uses-a-room) documents seats, safety, collision and quality bookkeeping, and actual model budgets. The [Markdown source](../reference/locus-asset-format.md) remains available for download and AI-assisted authoring.

`tools/black_hole/` holds the Python 3.9+ tools (NumPy and Pillow) behind the
[black hole View tutorial](https://enterlocus.com/make-a-black-hole-view/): a
sky composer, a Schwarzschild lens and baker, and a complete Package v2 packer
and validator for `locus.view.black-hole.v1` Views, which need Locus 1.3.4 or
later. See its [README](../tools/black_hole/README.md).

`examples/media-room/` generates a small Package v2 Room with two Room TVs,
which need Locus 1.4.9 or later. See its [README](../examples/media-room/README.md)
and the skill's [Room TVs reference](../.agents/skills/build-original-locus-room/references/room-tvs.md).

Room interactive states (`interactiveStates`, schema [`schemas/room-interactive-states-v1.schema.json`](../schemas/room-interactive-states-v1.schema.json))
use protocol floor `1.5.1` (Locus 1.6.0+) and Complete Package v2; Room baked
irradiance lightmaps (`lighting.bakedIndirect.mode: "irradiance"`, bundled
baker `.agents/skills/build-original-locus-room/scripts/bake_irradiance.py` and
photometry audit `audit_lighting_photometry.py`) and View `ambientAnimations` /
`interactiveStates` use protocol floor `1.5.2` (Locus 1.6.0+). Locus 1.7.0+
(protocol floor `1.6.3`) adds **Scenes** (`catalog/scenes/<id>/scene.json`,
schema [`schemas/locusplace-scene-v1.schema.json`](../schemas/locusplace-scene-v1.schema.json)
and public skill [`.agents/skills/build-a-locus-scene/`](../.agents/skills/build-a-locus-scene/SKILL.md)),
View 3D volumetric `cloudSea` and `weatherCloudsDefaultVisible`, and Room
`repeatableModules`, `atmosphericMist`, and luminaire-linked
`ambientAnimations`. Locus 2.0.0 (protocol floor `1.7.1`; use `"minimumAppVersion": "2.0.0"` for
Scenes relying on 2.0 weather or Sky Shows) expands Package v2
with View `skyMask`, `waterShimmer`, `sky.body` (`blackHole` and rotating
`planet`), `cloudSea` (`coverage`, `baseDeck`, `altitudeMeters` `[-250, 250]`),
`midground.atmosphericMist`, `midground.sunShadowMap`,
`midground.shadowCasterEntities`, and Scene `decorLights` (`LDEC v1`, compiled
and inspected with `tools/decor_lights.py`, with editable examples in
[`examples/locusplace/decor-lights-scene/`](../examples/locusplace/decor-lights-scene/)
and [`examples/locusplace/weather-show-scene/`](../examples/locusplace/weather-show-scene/src/locusplace.json))
plus Scene weather (`rain` / `snow` / `lightning`) and opt-in built-in Sky Show
(`droneShow`, `fireworks`, `meteors`) overrides. Since Locus 2.0.1 a Scene can
also carry its own
[fireworks show](../reference/locusplace-format.md#custom-fireworks-fireworks-locus-201),
written as JSON, and a finished `.ldsh` drone show with its music. The tool that
makes `.ldsh` files is not public. See the
[Complete Package v2 guide](../reference/locusplace-format.md#locus-200-view-room-and-scene-additions-protocol-171),
the [field reference](../reference/locus-asset-format.md#locus-200-view-room-and-scene-capabilities-protocol-171),
and the skill's
[Lighting and glass](../.agents/skills/build-original-locus-room/references/lighting-and-glass.md)
and [Room interactive states](../.agents/skills/build-original-locus-room/references/room-interactive-states.md)
references.

For underwater Views and Rooms, see the [Underwater Views & Rooms technical preview](https://enterlocus.com/underwater/),
the [standalone skill](../.agents/skills/build-underwater-place/SKILL.md), the
[complete package reference](../reference/locusplace-format.md#underwater-views-and-room-interiors),
and the [flexibleMotion](../schemas/flexible-motion-v1.schema.json) and
[underwaterInterior](../schemas/room-underwater-interior-v1.schema.json) schemas.

For a moving coastline outside a stationary train, see the
[straight-line travel example](../reference/locusplace-format.md#straight-line-travel-with-a-stationary-room)
and the [View ambient animations schema](../schemas/view-ambient-animations-v1.schema.json).

## Build a skybox

Follow the [Build a View tutorial](https://enterlocus.com/build-a-view/) for the
original prompt, six-face workflow, model comparison and measured API costs.

The public [build-a-view skill](../.agents/skills/build-a-view/SKILL.md) and
[skybox workflow](../.agents/skills/build-a-view/references/skybox-workflow.md)
cover full-sphere generation, pixel density, overlap faces, narrow blending,
and local defect repair. The generated high-resolution route requires a high-resolution
image API and its credentials; Nano Banana Pro at native 4K is the previously
tested baseline, and GPT Image 2.6 Sunburst is a new model option. The
[model and cost article](../.agents/skills/build-a-view/references/models-and-cost.md)
explains per-View estimates, Batch savings and the required approval before
the stated paid submissions or an explicitly authorized full plan. Both models
need native-size, fidelity and seam checks.
Codex built-in images may supply concepts or a low-resolution base, but the
failed Maldives trial does not qualify them as the final enhancement route.
No private app source, Blender, or macOS is required for skybox authoring.
Import the final accepted panorama into Locus separately.

The workflow first presents a panorama for visual acceptance, then asks for
API credentials, cost and native-resolution approval. It confirms whether
Nano Banana Pro should use slower, discounted Batch processing. Final SDR
resolution follows actual face sizes and FOV rather than a forced 12K canvas;
see the [sampling calculation](../.agents/skills/build-a-view/references/resolution.md).
The [same-base Maldives comparison](../examples/skybox-comparison/README.md) includes
the original prompt, native G/F/R outputs, actual token-based cost calculations,
repairs and remaining defects. Alongside static skyboxes,
`.agents/skills/build-a-view/` now also covers complete Package v2 View
capabilities: 3D midground and flowing water, realtime water and computed surf
(`shore`), procedural skies, painted clouds, 24-hour `sunPath` day/night blends,
panorama video, fireflies, point lights, spatial sound, and `celestial`,
`nearOrbit`, and `blackHole` Views.
