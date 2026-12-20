# Personal Room and View catalogs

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
subfolders and unrelated files are ignored. Links are rejected. Allow disk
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

## Wire format

GET the index as UTF-8 JSON. Its only keys are `format` (the exact string
`locus.external.v1`), `name` (1–256 UTF-8 bytes), and `items` (up to 4,096).
The whole document must fit in 4 MiB. Use the export command to generate a
working example with real digests.

Each item has the following fields. The thumbnail and localizations are optional.

| Key | Value |
| --- | --- |
| packageID | Original package identifier from locusplace.json |
| contentID | Single space or destination ID, unique in this source |
| kind | room or view |
| title | Original display title, up to 1,024 UTF-8 bytes |
| localizations | Language tags mapped to translated preview fields, as shown below |
| contentVersion, minimumAppVersion | Three-part versions from locusplace.json |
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
must be `objects/<sha256>.locusplace`, `objects/<sha256>.png` or
`objects/<sha256>.jpg`. Serve bytes without redirects or content encoding.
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
