# Locus support and documentation

This is the official public home for Locus support, feedback, documentation,
privacy information, launch copy, and the public Place-package authoring tools.
The site is published at <https://enterlocus.com/>.

The Locus application source is maintained in a separate private repository.
Making this support repository public does **not** publish or license the app
source.

This repository uses scoped licenses rather than one blanket license:

- the public Room and skybox authoring skills, tools, and schemas are available under
  Apache License 2.0;
- the Locus-authored parts of the three downloadable demo Rooms, including
  their Blender source bundles, are available under Creative Commons
  Attribution 4.0 International;
- the other example downloads (free Rooms, selected free Views, and the Cloud
  Fan Pavilion animation sample) are available under the Locus Example
  License 1.1, `LICENSES/LicenseRef-EnterLocus-Example.txt`: use them as
  templates for your own Rooms and Views, including commercially, but do not
  use their assets as they are or lightly changed in a commercial product or
  service, do not sell them, and do not re-upload the original files;
- embedded Poly Haven textures retain their CC0 1.0 dedication; and
- site content, Locus branding, and everything not expressly listed remain
  reserved.

See [LICENSE.md](LICENSE.md) for exact paths and
[Asset rights](https://enterlocus.com/asset-rights/) for Room attribution and
third-party notices.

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
`tools/validate_locusplace.py` with [the complete-package guide](reference/locusplace-format.md)
for stable IDs, updates, localized metadata, and supported current View and
Room fields. Use the [Studio workflow](.agents/skills/build-a-locus-scene/references/studio.md)
to copy the package to the watched Preview Drop Folder. For live pickup run
`python3 tools/verify_mac_preview.py <watched-file> --app-version <target-version> --require-server`
while sharing. For offline package discovery use `python3 tools/locus_preview.py --check <path>`.
To host Rooms, Views, Scenes, series and your own blind boxes, follow the
[personal catalog server guide](reference/personal-catalog.md) and try the
[example with optional box previews](examples/personal-catalog/scenes.json).
The older flat packer, validator, scaffolder, and downloadable Room examples
remain intentionally available for simple compatibility archives; they cannot
carry complete-package-only fields. The flat validator supports Room contracts
through v10; the downloadable demo Rooms intentionally remain historical v5 examples. A flat archive does
not expose every current feature.
The skill bundles offline references, a Package v2 seat conversion helper, and
compatibility tools. For automated authoring from a blank brief, it defaults to
headless Blender Python with saved render review; creators can still use their
preferred professional 3D workflow. No open Blender window or MCP connection is
required for that default route. The free Cloud Fan Pavilion download
demonstrates experimental Room animation playback.

For a complete, candid worked record—including the creator brief, concept,
editable source, exact import archive, Apple Vision Pro screenshots, rights,
and unresolved lamp defects—see the [Alpine Scriptorium Sol 1.1.1 public
example](examples/gothic-mountain-library/README.md). It preserves an older
combined Room/View/Experience package; new work should follow the separate
Package v2 workflow above.

Experimental Room animation metadata, playback controls, speed, and replay
intervals are documented at
<https://enterlocus.com/experimental-room-animations/>. They are not presented
as a stable production authoring contract.

Use the Bug form for reproducible product problems. Ask questions and share
what you made on [r/EnterLocus](https://www.reddit.com/r/EnterLocus/). Bring
structured feature requests to GitHub Discussions. Send private or
security-sensitive reports to support@enterlocus.com.

A reproducible one-seat walkthrough is available in the [Room integration guide](https://enterlocus.com/build-a-room/#minimal-room). `tools/build_minimal_room.py` creates its geometry, source file, review renders and public metadata from scratch. The [runtime interaction reference](https://enterlocus.com/reference/locus-asset-format/#how-locus-uses-a-room) documents seats, safety, collision and quality bookkeeping, and actual model budgets. The [Markdown source](reference/locus-asset-format.md) remains available for download and AI-assisted authoring.

`tools/black_hole/` holds the Python 3.9+ tools (NumPy and Pillow) behind the
[black hole View tutorial](https://enterlocus.com/make-a-black-hole-view/): a
sky composer, a Schwarzschild lens and baker, and a complete Package v2 packer
and validator for `locus.view.black-hole.v1` Views, which need Locus 1.3.4 or
later. See its [README](tools/black_hole/README.md).

`examples/media-room/` generates a small Package v2 Room with two Room TVs,
which need Locus 1.4.9 or later. See its [README](examples/media-room/README.md)
and the skill's [Room TVs reference](.agents/skills/build-original-locus-room/references/room-tvs.md).

Room interactive states (`interactiveStates`, schema [`schemas/room-interactive-states-v1.schema.json`](schemas/room-interactive-states-v1.schema.json))
use protocol floor `1.5.1` (Locus 1.6.0+) and Complete Package v2; Room baked
irradiance lightmaps (`lighting.bakedIndirect.mode: "irradiance"`, bundled
baker `.agents/skills/build-original-locus-room/scripts/bake_irradiance.py` and
photometry audit `audit_lighting_photometry.py`) and View `ambientAnimations` /
`interactiveStates` use protocol floor `1.5.2` (Locus 1.6.0+). Locus 1.7.0+
(protocol floor `1.6.3`) adds **Scenes** (`catalog/scenes/<id>/scene.json`,
schema [`schemas/locusplace-scene-v1.schema.json`](schemas/locusplace-scene-v1.schema.json)
and public skill [`.agents/skills/build-a-locus-scene/`](.agents/skills/build-a-locus-scene/SKILL.md)),
View 3D volumetric `cloudSea` and `weatherCloudsDefaultVisible`, and Room
`repeatableModules`, `atmosphericMist`, and luminaire-linked
`ambientAnimations`. Locus 2.0.0 (protocol floor `1.7.1`; use `"minimumAppVersion": "2.0.0"` for
Scenes relying on 2.0 weather or Sky Shows) expands Package v2
with View `skyMask`, `waterShimmer`, `sky.body` (`blackHole` and rotating
`planet`), `cloudSea` (`coverage`, `baseDeck`, `altitudeMeters` `[-250, 250]`),
`midground.atmosphericMist`, `midground.sunShadowMap`,
`midground.shadowCasterEntities`, and Scene `decorLights` (`LDEC v1`, compiled
and inspected with `tools/decor_lights.py`, with editable examples in
[`examples/locusplace/decor-lights-scene/`](examples/locusplace/decor-lights-scene/)
and [`examples/locusplace/weather-show-scene/`](examples/locusplace/weather-show-scene/src/locusplace.json))
plus Scene weather (`rain` / `snow` / `lightning`) and opt-in built-in Sky Show
(`droneShow`, `fireworks`, `meteors`) overrides (custom fireworks scripts and
`.ldsh` drone choreography remain official-only). See the
[Complete Package v2 guide](reference/locusplace-format.md#locus-200-view-room-and-scene-additions-protocol-171),
the [field reference](reference/locus-asset-format.md#locus-200-view-room-and-scene-capabilities-protocol-171),
and the skill's
[Lighting and glass](.agents/skills/build-original-locus-room/references/lighting-and-glass.md)
and [Room interactive states](.agents/skills/build-original-locus-room/references/room-interactive-states.md)
references.

For underwater Views and Rooms, see the [Underwater Views & Rooms technical preview](https://enterlocus.com/underwater/),
the [standalone skill](.agents/skills/build-underwater-place/SKILL.md), the
[complete package reference](reference/locusplace-format.md#underwater-views-and-room-interiors),
and the [flexibleMotion](schemas/flexible-motion-v1.schema.json) and
[underwaterInterior](schemas/room-underwater-interior-v1.schema.json) schemas.

For a moving coastline outside a stationary train, see the
[straight-line travel example](reference/locusplace-format.md#straight-line-travel-with-a-stationary-room)
and the [View ambient animations schema](schemas/view-ambient-animations-v1.schema.json).

## Preview with Locus Studio for Mac

In [Studio for Mac](https://enterlocus.com/locus-studio/) 1.2 or later, open **? → Agent Setup**.
Your agent can check files and render its own preview while you work. Use **Viewport → Follow Agent**
to watch, then **Add Feedback** to leave a note. Say “Continue” in the original chat when ready.
See the [MCP and CLI guide](docs/studio-agent-preview.md) and [Room walkthrough](https://youtu.be/Ha16qQ53IRc).

## Community

[Community](https://www.reddit.com/r/EnterLocus/) — Share creations, ask
questions, and discover environments made by other Locus users on Reddit.
Structured feature proposals and technical discussion stay on
[GitHub Discussions](https://github.com/EnterLocus/locus-support/discussions).

## Static search and local preview

Run `npm ci` and `npm run build`, then
`python3 tools/serve_site.py`. Pagefind generates a same-origin
search index from each public page's `data-pagefind-body`. GitHub Pages deploys
`.site/`, including the index. Dependencies and local evidence are excluded.

**Publish GitHub Pages** builds and deploys the site on pushes to `main` or a
manual dispatch. It runs one Ubuntu deployment job. Run the applicable Python,
Blender/RealityKit and browser checks locally before merging; those checks are
not part of the deployment Action. The separate **Verify public support surface**
and **Refresh public Gallery** workflows remain disabled.

Search supports Command/Ctrl-K and Escape. FAQ questions have stable heading
IDs; links to them open the matching answer. Keep existing IDs when editing
question wording. Add the shared search assets and indexed main element when
adding a public page.

## Localized static pages

English remains at its existing URLs. The build generates the same public pages
under `/zh-Hans/`, `/zh-Hant/`, `/ja/`, `/ko/`, `/de/`, `/fr/`, and `/es/`, while
assets, downloads, schemas, and source files remain at their one root URL. Each
generated page adds its canonical URL and all language alternates; the staged
sitemap includes the translated routes too.

Catalogs live in `localization/<tag>.json` and have this shape:

```json
{
  "language": "fr",
  "strings": {
    "Search Locus": "Rechercher dans Locus"
  }
}
```

Keys are exact decoded, trimmed English text or user-facing attribute values.
Missing keys deliberately fall back to English. Keep `{count}` and other
interpolation tokens unchanged in translations. `tools.localization.extract_sources(ROOT)`
returns deterministic `strings` and per-page `pages` references for catalog
authoring. It excludes code, preformatted text, scripts, and styles. Translate
prose around inline filenames and technical literals; do not skip a sentence
because it contains a path or slash. Preserve those literals, named interpolation
tokens and their multiplicity while allowing grammatical token reordering.
Machine drafts require contextual review, especially feature/resource names,
spatial directions, units, privacy promises and version thresholds. Keep App
feature names aligned with the reviewed native catalog. Fetch current main
before extracting copy that another agent may have edited.

The native Language selector stores a chosen language when browser storage is
available. System follows the first browser language, with Chinese script and
region handling; a localized URL always wins when opened directly. Pagefind
uses each generated document's `html lang`, so search results stay in the
current language without a second index or duplicated assets.

## What’s New articles

`whats-new/` is the public release-story archive. Keep its cards in descending
version order, with the newest release first. Every public release gets an
article; size it to the release, so a small one is a few short sections rather
than a missing page.

Each new article should focus on that release's leading feature, use verified
product media when available, link into the previous/newer release sequence,
and be added to the archive and site regression test.

The homepage What’s New section always names the latest release. By default,
point the one-line `whats-new-latest` strip above the leading block at the new
article and leave the block alone, as 1.1.4 did beneath the 1.1.3 story.
Replace the leading block itself (headline, film, grid) only when the owner
decides the release takes over the homepage, and drop the strip then.

Every page carries its own copy of the header and footer navigation. The site
test pins one shared set of links and their order, so copy both from an existing
page when adding one, and change the expected lists in `tests/test_site.py`
together with every page when the navigation itself changes.

After building, run `npx playwright install chromium` and `npm run test:search`.
Browser tests serve the real built site and cover desktop/mobile results, FAQ
links, keyboard focus, empty queries and unavailable search assets. The full
Python suite runs on macOS with Xcode and `usd-core` for Room binding tests.

The complete authoring guide is localized with the site. Its JSON keys, enum
values, paths, capability IDs and executable code remain unchanged in every
language; translate the explanations around them. `tests/test_authoring_localization.py`
checks complete-guide coverage and exact code/identifier preservation.

## Gallery catalog snapshot

`/gallery/` is generated from `data/gallery.json`; it does not contact the Library
or App Store in a visitor's browser. Place titles, captions, translations, preview
images and Series membership come from the public **Production** revision catalog.
The catalog export carries only preview metadata: no install artifacts or grant
credentials. Built-in Places are included separately using the reviewed App
Store release's metadata and thumbnails. Download links come only from the
separate example manifest described below.

Place cards are newest first using `max(addedAt, updatedAt)` from Production,
matching the Library's Recent semantics. Substantive revisions rise naturally;
maintenance revisions retain their content date. Undated built-ins follow dated
Places. Filters and Series member grids preserve this order in every language.

Series share the All Places, Views and Rooms grids with individual Places. On
the default Recent grid they fold at the newest visible member's content date;
search and narrowing filters reveal matching members instead. A Series needs
two visible members of one kind. Its curated covers lead the card collage.

Reviewed native photos are registered in `data/gallery-photos.json` by exact
package ID and content version. Synchronization validates local image hashes,
dimensions and capture kind, then attaches photos only to the selected public
revision. Never use a newer revision's photos for an older Place. Detail pages
offer thumbnails and a keyboard-accessible large viewer; their Simulator caption
distinguishes these captures from physical-headset evidence. The canonical card
thumbnail remains the public catalog preview.

Run `python3 tools/sync_gallery.py` to refresh the snapshot, or add `--check` to
check for drift without writing. The command reads the marketed US App Store
version, verifies the descriptor/archive byte count and SHA-256, checks Production
snapshot identity, and verifies the chosen thumbnails inside that archive. Gallery
previews are immutable objects at `https://media.enterlocus.net/gallery/`; their
paths, URLs, sizes and SHA-256 values live in `data/external-assets.json`, not in
this repository. It
selects the App's newest visible revision using both audience/watermark and the
reviewed reader's App, OS and capability requirements. Selected previews that
would only offer “Update App” are omitted, without advertising a superseded
download. It never reads the Dev catalog or downloads
Place packages.

When a Production refresh introduces a new catalog thumbnail, first stage it
outside Git, for example
`python3 tools/sync_gallery.py --asset-output .scratch/gallery-upload`. Upload
each staged JPEG/PNG with Wrangler to `locus-site-media/gallery/<filename>` using
immutable cache headers, for example `wrangler r2 object put
locus-site-media/gallery/<filename> --file .scratch/gallery-upload/<filename>
--remote --content-type image/jpeg --cache-control 'public, max-age=31536000,
immutable'` (use `image/png` for PNG). The staged directory contains a candidate
`external-assets.json`; run `python3 tools/external_assets.py --manifest
.scratch/gallery-upload/external-assets.json --verify` for HTTPS size/SHA-256
readback, install that verified manifest, then rerun `sync_gallery.py` to write
metadata. Until that second run, `data/gallery.json` is unchanged. Never copy
these objects back to `assets/gallery/`; the command accepts staging only below
ignored `.scratch/`. Existing photo registry entries may be reviewed from a
temporary local directory, but committed Gallery metadata always uses the remote
immutable URL.

`python3 tools/external_assets.py --verify` downloads and verifies every external
asset, including Release downloads. `--hydrate examples/atrium-loft-room.zip`
downloads only that declared fixture into ignored `.scratch/external-assets/` for
local tools and tests. It never restores a binary to its old tracked path.

The five current public example downloads use the immutable
`site-downloads-2026-11-05` GitHub Release. The three frozen historical Room
downloads use its `legacy-` assets. Source links were updated accordingly; GitHub
Pages cannot provide HTTP redirects for removed binary URLs, and this site does
not create HTML placeholders at those binary paths.

An owner-reviewed `data/gallery-preview-releases.json` may name an exact future
Room revision for an upcoming-release Gallery preview. Each entry pins the Place
ID, content version and required App version; synchronization accepts it only
when the Production catalog's public preview and install metadata match that
contract. It exports no package or artifact data and marks the Place with its
upcoming release version. The reviewed reader profile, watermark and ordinary
selection stay unchanged; once a Room is normally selectable, that ordinary
record wins and the upcoming-release marker is omitted.

`data/gallery-reader.json` pins the reviewed public reader profile and four built-in
Places. Update it from the next immutable release tag during release closeout,
including that tag's exact supported/Animated capability sets, bundled metadata,
translations and thumbnails. In the same closeout, promote every
`data/place-examples.json` `upcoming` revision whose `appVersion` is now public:
move its `package`, `source`, `features` and `notes` into the main entry, with
the package's real `minimumAppVersion`, and delete `upcoming`.
`tests.test_place_examples` fails while an upcoming `appVersion` is no newer than
the Gallery reader's App version. Do not derive a reader profile from development main
or raise its App version before public availability. A newer public App leaves the
older reviewed profile conservative until that update; an unpublished profile
causes synchronization to fail. The website's normal build uses the committed
snapshot, so a network outage does not remove the Gallery.

The **Refresh public Gallery** workflow is manual-only. It must not be scheduled:
a newly extracted immutable thumbnail requires the documented local upload and
HTTPS readback before metadata publication. When manually run for an already
published asset set, changes go to an
`automation/gallery` pull request for review; the
workflow never merges or publishes them. If repository policy disallows Actions
from creating pull requests, the job retains the refreshed review branch and
provides a compare link in its summary without changing repository permissions.
Content changes do not require hand-editing Gallery pages;
new reader capabilities and built-in assets still require release review. Site
build, localization, Pagefind and browser checks apply to these pages as they do
to the rest of the website.

## Place example downloads

Try the [Sakura Coast + Sakura Express technical preview](https://enterlocus.com/sakura-coast/).
The [agent tutorial](examples/sakura-coast/README.md) verifies both packages and
builds a slower View with the [ambient animation schema](schemas/view-ambient-animations-v1.schema.json).

Free Rooms and selected free Views are offered as teaching examples: the final
Place package and, where one exists, a sanitized Blender source bundle.
`data/place-examples.json` lists them and is published unchanged at
<https://enterlocus.com/data/place-examples.json> for people and coding
agents. Each record names its `packageID`, `kind`, `title`, `license`,
`features`, `package` (`contentVersion`, `minimumAppVersion`, `fileName`,
`url`, `byteCount`, `sha256`), `source` (`sourceVersion`, `blenderVersion`
and the same file fields, or `null`) and an optional one-line English `notes`.
Files live in R2 at `locus-site-media/examples/<packageID>/<fileName>` and are
served from `https://media.enterlocus.net/examples/<packageID>/<fileName>`;
they are not registered in `data/external-assets.json`.

`features` uses only these ids, which the Gallery translates: `video`,
`view-animation`, `background-sound`, `room-animation`, `water`, `flowing-water`, `shore`, `midground`, `day-night`,
`procedural-sky`, `celestial`, `sound`, `music`, `light-layers`,
`baked-irradiance`, `interactive-states`, `generated-furniture`, `clouds`,
`particles`, `room-tv`. `license` is `LicenseRef-EnterLocus-Example`, or
`CC-BY-4.0` for Atrium Loft, Courtyard Gallery and Horizon Atelier only.

A Gallery Place page shows the example whose `packageID` equals the Place ID
when its `minimumAppVersion` is no newer than the Gallery reader's App version
and, for a Library Place, the example package is the Gallery's displayed
revision or an older one. An example newer than the Gallery snapshot stays
hidden until the next `sync_gallery.py` refresh. Built-in Places ship inside
the App, so their examples are separately imported packages (for example
`space.atrium-loft-example`) and only the App-version check applies. Examples whose Place is not in the Gallery appear
under **More examples** when the Gallery's **Examples** filter is on;
`/gallery/?examples` opens that filter directly. A missing manifest or an empty
`examples` list publishes no download UI.

An example may also carry an optional `upcoming` object for a revision that
needs a Locus version not yet on the App Store: `appVersion` (the public
release to show, for example `1.5.0` even when the package floor is `1.4.9`),
`package` and `source` (or `null`) with the same fields as the main entry,
`features`, and optional `notes`. Its `appVersion` must be newer than the main
package's `minimumAppVersion`, its package `contentVersion` newer than the
main one, and its package floor no newer than `appVersion`. The Place page
shows it below the current files under **Coming in Locus {version}**,
regardless of the Gallery reader version; the current entry stays the main
download because it installs today. The public `tools/validate_locusplace.py`
may reject an upcoming package until that release's format changes are
published, so check it with the matching release's tools.

Before uploading a new or changed file, verify public redistribution rights
for all inputs, including embedded models, textures, sound and editable sources.
Check the restricted asset inventory and inspect the staged archives. Withhold
restricted or uncertain files. Record each cleared file in
`.github/place-redistribution.json` with its role, license, byte count, SHA-256
and a public-safe review reference. Never regenerate approvals from the manifest.
Use fresh immutable URLs for replacements. The build checks these approvals
even for hidden and upcoming examples. Removing a download needs no new approval.

After changing the manifest, run `python3 tools/place_examples.py` to validate
it and see where each example appears, `python3 tools/place_examples.py
--verify` to check every URL and byte count over HTTPS (add `--hash` to compare
SHA-256), then `python3 -m unittest tests.test_place_examples` and
`npm run build`. A `notes` sentence needs a translation in every
`localization/<tag>.json` catalog.

## Build a skybox

Follow the [Build a View tutorial](https://enterlocus.com/build-a-view/) for the
original prompt, six-face workflow, model comparison and measured API costs.

The public [build-a-view skill](.agents/skills/build-a-view/SKILL.md) and
[skybox workflow](.agents/skills/build-a-view/references/skybox-workflow.md)
cover full-sphere generation, pixel density, overlap faces, narrow blending,
and local defect repair. The generated high-resolution route requires a high-resolution
image API and its credentials; Nano Banana Pro at native 4K is the previously
tested baseline, and GPT Image 2.6 Sunburst is a new model option. The
[model and cost article](.agents/skills/build-a-view/references/models-and-cost.md)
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
see the [sampling calculation](.agents/skills/build-a-view/references/resolution.md).
The [same-base Maldives comparison](examples/skybox-comparison/README.md) includes
the original prompt, native G/F/R outputs, actual token-based cost calculations,
repairs and remaining defects. Alongside static skyboxes,
`.agents/skills/build-a-view/` now also covers complete Package v2 View
capabilities: 3D midground and flowing water, realtime water and computed surf
(`shore`), procedural skies, painted clouds, 24-hour `sunPath` day/night blends,
panorama video, fireflies, point lights, spatial sound, and `celestial`,
`nearOrbit`, and `blackHole` Views.
