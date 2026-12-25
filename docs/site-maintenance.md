# Maintaining the site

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
The [agent tutorial](../examples/sakura-coast/README.md) verifies both packages and
builds a slower View with the [ambient animation schema](../schemas/view-ambient-animations-v1.schema.json).

`data/sample-index.json` maps manifest fields to the samples that use them. After
the Gallery's Scenes or `data/place-examples.json` change, run
`python3 tools/sample_index.py --write`. `tests.test_sample_index` fails until then.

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
