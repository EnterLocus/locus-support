# Personal catalogs

This is the **locus.external.v1** server contract. The companion tool can serve a
directory today. Adding it to Places requires a client with External Catalog
support. Existing versions that only support Mac Preview cannot pair with it.

## Run a private library

Put complete, single-Room or single-View Package v2 archives ending in
`.locusplace` directly in a folder. Use different package and content IDs for
each entry in that folder. Run from the authoring repository on a Mac with
Python 3.9 or later.

```sh
python3 tools/locus_catalog.py ~/MyPlaces --name "My Places"
```

To check compatibility with a particular Locus release, add
`--app-version 2.0.2` with the version you intend to use. This option works
for both serving and exporting. Archives keep their original version
requirements. Run with `--help` to see the default validation version.

Keep the process running. In a compatible Locus build, open Settings →
Catalogs → Add Catalog. On a trusted home network, paste the printed link
or select the nearby server and enter the current six-digit PIN. Review
the host and Room and View counts before adding. To browse this catalog
on its own, choose it in the Places source menu. The link grants access to the whole library. Anyone who gets a
copy can use it. Do not publish it, log terminal output, or include it in a
screenshot. Local HTTP sends both credentials and files in clear text. Use
HTTPS for remote hosting and never expose this development server directly to
the internet. To accept only local connections, add `--bind 127.0.0.1`.

The server checks for changes every two seconds. While a file is incomplete
or IDs conflict, the previous valid snapshot stays available. Hidden files,
unreferenced subfolders and unrelated files are ignored. Links are rejected. Allow disk
space for a private snapshot of the library. Stop with Control-C.

Restarting with the same folder retains access. State is kept under
`~/.locus-catalog/`, keyed by the resolved path. Before reusing a path for a
different library, restart with `--rotate-token` to invalidate both the old
link and all paired devices. Rotation cannot recall downloaded files.
`--public` explicitly allows anonymous downloads. It does not revoke tokens.

## Export for static hosting

```sh
python3 tools/locus_catalog.py ~/MyPlaces --export ~/NewCatalog
```

Use a new output directory. Publish the generated `catalog.json` and
`objects/` together, publishing the index last. Static files have **no
authentication**. To limit access, protect both the index and every object
on the server. Adding a fragment alone does not protect anything.

## Scenes, series and blind boxes

Place an optional `scenes.json` beside the Room and View archives. The server
watches this file and the media it references. The same input works for static
exports. Start with [this example](../examples/personal-catalog/scenes.json).

```sh
work=$(mktemp -d)
python3 examples/locusplace/build_examples.py "$work/examples"
mkdir "$work/Places"
cp "$work/examples/room-only.locusplace" "$work/examples/view-only.locusplace" "$work/Places/"
cp examples/personal-catalog/scenes.json "$work/Places/"
python3 tools/locus_catalog.py "$work/Places" --name "Golden hour" --bind 127.0.0.1
```

Loopback is for testing on the host. To connect a Vision Pro, remove
`--bind 127.0.0.1` on a trusted LAN. Select Golden hour in Places. Try the
four-square button on the first box, then draw from the second box, which
keeps its contents hidden. A minimal definition looks like this.

```json
{
  "scenes": [
    {"id": "sunrise", "title": "First light", "viewID": "destination.example-view",
     "dayCycleMode": "fixed", "fixedHour": 6.5},
    {"id": "sunset", "title": "Last light", "viewID": "destination.example-view",
     "dayCycleMode": "fixed", "fixedHour": 18, "browseVisibility": "blindBoxOnly"}
  ],
  "boxes": [
    {"id": "golden", "title": "Golden hour", "allowPreview": true,
     "arrivals": [{"officialSceneID": "sunrise"}, {"officialSceneID": "sunset"}]}
  ]
}
```

- Use up to 128 Scenes. `viewID` and optional `roomID` identify content in
  this source or built into Locus. Omit the Room for Room Portal. Set
  `seatID` for a starting seat. A missing pairing stays out of the grid
  and draw. Use `blindBoxOnly` to omit a Scene from normal browsing.
- Use up to 64 boxes with up to 64 explicit arrivals each. The recipe field
  `officialSceneID` refers to a Scene **in this catalog**. A direct arrival
  can use `viewID` and optional `roomID`. Set `tier` to `surprise` for a rare
  arrival. Use positive `weight` values to adjust relative frequency.
- Set `allowPreview` to `true` on each box that should show the four-square
  Browse Box button. False or omitted hides it even in developer mode.
  The setting doesn't affect draws or protect the contents of the index.
- A box may also use a `pool` of Room and View combinations from this source.
  For example, `"pool": {"roomIDs": ["space.example-room"], "viewIDs": ["destination.example-view"]}`.
  Omit either list to consider all eligible items of that kind in this source.
  Each explicit list accepts 1–64 IDs. Only explicit arrivals can be previewed.
- In `sceneSeries`, group Scenes by their IDs. In `series`, group Room or
  View **package IDs** of the same kind. Each group has an `id`, `title` and
  ordered `members` array. The first matching group claims a member. Use up to
  32 Scene series and 64 Room or View series.
- Favorites stay local to the user and are scoped to the catalog. Personal
  Scenes don't have public likes or rankings. Omit `access` and purchase fields.

### Scene media

Put files under the library folder using the relative paths below. Replace
`<hash>` with the lowercase SHA-256 of the file bytes. For a thumbnail, banner,
light track or custom music file, supply a JSON object with `path`, `sha256`
and integer `byteCount`. For example, run `shasum -a 256 cover.jpg` and
`wc -c < cover.jpg` before naming and copying a cover.

| Field | Path relative to the library folder |
| --- | --- |
| Scene `thumbnail` | `extensions/locus.places.scenes.v1/<sceneID>-<hash>.jpg` |
| Scene series `banner` | `extensions/locus.places.scenes.v1/series-<seriesID>-<hash>.jpg` |
| Room or View series `banner` | `extensions/locus.places.series.v1/<seriesID>-<hash>.jpg` |
| `decorLights.track` | `extensions/locus.places.scenes.v1/<sceneID>-lights-<hash>.ldec` |
| `overrides.roomMusicOverride.audio` with `mode` set to `custom` | `extensions/locus.places.scenes.v1/<sceneID>-music-<hash>.m4a` |
| `droneShow.trackObjectPath` | `drone-shows/v1/<hash>.ldsh` |
| `fireworks.soundtrack.objectPath` or `droneShow.soundtrack.objectPath` | `scene-audio/v1/<hash>.m4a` |

Use the original Room ID in the light track header. A bundled light track
uses `builtInTrackID` instead of `track`. Drone shows use `trackSHA256` and
`trackByteCount` alongside `trackObjectPath`. Soundtracks use `sha256` and
`byteCount` alongside `objectPath`. Never supply a local URL or a remote URL.
Scene media also accepts the `locus.places.scenes.v2` directory. Room music
can also use AAC, MP3, WAV or CAF. JPEG covers are limited to 2 MiB.

The tool verifies sizes and hashes, then writes a single `sceneAssets` ZIP
object containing the referenced files. The limits are 1,024 files, 16 MiB
per file and 128 MiB total before packaging. The client downloads the ZIP
when adding or refreshing the catalog and reuses unchanged media. Keep the
last valid snapshot available until the new files are ready.

### Room and View ordering

To set listing dates, put an optional `listings.json` beside the archives.
Use package IDs as keys, with UTC dates or timestamps.

```json
{
  "place.example-view-only": {"addedAt": "2026-10-10", "updatedAt": "2026-12-01T16:00:00Z"},
  "place.example-room-only": {"addedAt": "2026-11-12"}
}
```

Recently Added uses the later of `addedAt` and `updatedAt` within each priority
group. Favorites First, New First and On Device First work across sources.
Only `addedAt` starts the 14-day New window. Keep it unchanged on revisions.
Set `updatedAt` for substantive content changes. Repacking a file or restarting
the server leaves the order unchanged. Undated entries sort by title after
dated entries of equal priority.

Choosing a catalog keeps its series together in Recently Added. A series
with at least two visible members follows its most recent grouped member.
Inside the series, new members appear newest first, then the remaining
members follow the authored order. Search, narrower filters and other sort
modes show individual items. Refresh the catalog in Locus after editing.

### Client compatibility

Clients request the full index with `X-Locus-Catalog-Scenes: 2` and
`X-Locus-Catalog-Listing-Dates: 1`. The companion server omits dates for
earlier clients. Clients sending `X-Locus-Catalog-Scenes: 1` receive inline
Scenes and boxes without pools, series or Scene media. Clients without the
Scenes header receive the translated or legacy Room and View index. Static hosting serves the full export to everyone. Use a separate
`--legacy-index` export for older clients.

## Wire format

GET the index as UTF-8 JSON. Its required keys are `format` (the exact string
`locus.external.v1`), `name` (1–256 UTF-8 bytes), and `items` (up to 4,096).
Optional arrays `scenes`, `boxes`, `sceneSeries` and `series` follow the format
above. Optional `sceneAssets` is a file reference to `objects/<sha256>.zip`.
The whole document must fit in 4 MiB. Use the export command to generate a
working example with real digests.

Each item has the following fields. The dates, thumbnail and localizations are optional.

| Key | Value |
| --- | --- |
| packageID | Original package identifier from locusplace.json |
| contentID | Single space or destination ID, unique in this source |
| kind | room or view |
| title | Original display title, up to 1,024 UTF-8 bytes |
| localizations | Language tags mapped to translated preview fields, as shown below |
| contentVersion, minimumAppVersion | Three-part versions from locusplace.json |
| addedAt, updatedAt | Original listing date and optional revision date, as above |
| archive | File reference for the unchanged .locusplace, up to 1 GiB |
| thumbnail | File reference for a PNG or JPEG, up to 8 MiB |

### Translated previews

Author translations in the Room’s `space.json` or View’s `destination.json`.
The tool copies the optional `title`, `caption`, `libraryCaption` and `searchTerms`
fields from each language into the index. Seat, light and other resource
labels stay inside the package. The catalog name stays as supplied.

```json
{
  "title": "Autumn Hill View",
  "localizations": {
    "zh-Hans": { "title": "秋日山丘景观", "searchTerms": ["秋色"] },
    "ja": { "title": "秋の丘の眺め" }
  }
}
```

Use up to 32 language tags. Keep Simplified and Traditional Chinese separate.
Locus follows the app language and falls back to the original text.
After download, inline package translations take precedence, including an
explicitly empty dictionary. For an older package without a translations
dictionary, Locus saves the preview translations from that download for
offline use. Updating the index alone does not change installed content.

The server includes translations when a client sends
`X-Locus-Catalog-Localizations: 1`. Older clients reject unknown item keys,
so the server omits translations for them. Static exports include translations
by default. Use `--export ~/LegacyCatalog --legacy-index` for a separate
static directory compatible with older clients. Both use identical archives.

### File references and access

A file reference contains exactly `path`, `sha256` (64 lowercase hex digits)
and `byteCount` (positive integer). Paths relative to the index directory
must be `objects/<sha256>.locusplace`, `objects/<sha256>.png`,
`objects/<sha256>.jpg` or `objects/<sha256>.zip` for Scene media. Serve bytes without redirects or content encoding.
An index is a complete snapshot. All listed objects must be downloadable
with the same access. Do not include purchase fields or custom endpoints.

An optional `#token=<opaque-value>` in the invitation URL is removed locally.
Use 1–1,024 ASCII letters, digits or characters from `._~-`. The client
sends the value as an Authorization Bearer header only to this source.
Do not put credentials in URL queries or user info. Nearby servers advertise
`_locus-catalog._tcp` without secrets. POST `{"pin":"123456"}` to `/pair`
on a trusted LAN to exchange the displayed one-time PIN for a JSON response
with a single `token` field. The companion server rotates the PIN after
success, timeout or repeated failures.
