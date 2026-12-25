# Complete Locus Package v2 authoring

Status: canonical publication, storage, composition and feature-complete import
contract. Locus 1.2.1 and later accept this archive from Files or a public HTTPS
URL for both View and Room imports. The older flat format in
[`locus-asset-format.md`](locus-asset-format/) remains a compatibility input.

A `.zip` or `.locusplace` file is one ordinary ZIP archive containing one or more
Package-v2 Destinations (product name: Views), Spaces (Rooms), Experiences, and
Scenes (curated Room + View presets with optional light assets).
It is the secure publication and integrity envelope used by Locus itself, Locus
Studio, and feature-complete portable packages. The ZIP root contains
`locusplace.json` and `catalog/` directly; do not put both inside another parent
directory.

For ordinary authoring and iteration, package one independently managed View or
Room per archive, with its own stable `packageID`. A View-only archive and a
Room-only archive can be paired after import while still being replaced or
removed independently. Combined archives remain fully supported for content
that intentionally shares a single update and removal lifecycle.

Validation is based on archive bytes and manifests, never the filename
extension. A complete package preserves its `packageID`, content IDs,
`contentVersion` update stream and supported Experiences; importing the same
content hash is an idempotent no-op when the complete package is already
installed. The maintained packer and validator produce and inspect this exact
format.

This envelope carries pure data, not executable extensions. For one Locus
binary, every runtime-consumed Package-v2 capability has the same content
semantics whether the archive is bundled, downloaded from the Library or
imported from Files/URL. The origin may change entitlement, custom-import
allowance, update authority, storage, removal and UI labels, but never enables a
different Room/View schema or renderer feature. Scripts, plugins, dynamic
libraries and executable members are outside the format. All origins retain
the same path confinement, integrity, resource-budget, structural-decode,
reference-closure and minimum-version checks.

Use this guide for the complete envelope and baseline manifests. The
[field reference](locus-asset-format/) documents the optional View and Room
capabilities, their assets, ranges, and minimum app versions. The
[envelope schema](../schemas/locusplace-v1.schema.json),
[Scene schema](../schemas/locusplace-scene-v1.schema.json), and
[provenance schema](../schemas/provenance-v1.schema.json) describe JSON shape;
the packer and validator also check file bytes and cross-field rules. A JSON
Schema alone cannot validate an archive or prove that it will feel comfortable
on Apple Vision Pro.

## Start with a working complete package

Clone or download [the public tools repository](https://github.com/EnterLocus/locus-support).
Run these commands from its root on macOS, with Python 3.9 or later and an Xcode installation that provides
`xcrun usdchecker` and `xcrun usdcat`. Basic validation uses the Python standard library,
`/usr/bin/sips` for full image decoding, and Xcode's `usdchecker` and `usdcat`
for models. Advanced cloud, water reflection/contact, and sun-free-sky checks
also need NumPy and Pillow: `python3 -m pip install numpy pillow`.

```sh
python3 examples/locusplace/build_examples.py /absolute/path/to/locusplace-examples
python3 tools/validate_locusplace.py --current-app-version 2.0.0 /absolute/path/to/locusplace-examples/view-only.locusplace
python3 tools/validate_locusplace.py --current-app-version 2.0.0 /absolute/path/to/locusplace-examples/room-only.locusplace
python3 tools/validate_locusplace.py --current-app-version 2.0.0 /absolute/path/to/locusplace-examples/combined.locusplace
python3 tools/validate_locusplace.py --current-app-version 2.0.0 /absolute/path/to/locusplace-examples/scene-only.locusplace
```

The target directory must be absent or empty. These tiny synthetic examples
exercise the format; the gradient and cube are not production-quality scenery
or a finished Room. Their source and generated content are Apache-2.0 licensed.
See [the example instructions](../examples/locusplace/README.md).

`--current-app-version` is the Locus version you are validating **for**; it does
not upgrade the installed app or grant support for a capability. The tools
conservatively default to `1.0.0`; pass the intended version explicitly. Complete
imports require Locus 1.2.1 or later, and newer fields require their own version
floor. The Room ground and midground controls require a supporting 1.4.4-or-later
build; this guide does not assert that such a build is currently on the App Store.

For your own package, unzip an example into an editable folder or create the
layout below. Replace its assets and provenance, use your own stable IDs, and
pack to an output **outside** that folder:

```sh
python3 tools/pack_locusplace.py --current-app-version 1.4.4 MyEditablePlace MyPlace.zip
python3 tools/validate_locusplace.py --current-app-version 1.4.4 --json MyPlace.zip
```

The packer recomputes `files` and `contentHash`, validates the archive, and only
then publishes it. It refuses to overwrite an existing output. It leaves the
editable source untouched. Import the result through **Places → Import → Import
a View** or **Import a Room → Files**, choosing an entrypoint whose content
kind is included. Deliver a Room and its companion View as separate archives
for normal iteration. A combined package installs its contents together and
remains available when that single lifecycle is intentional. A direct public
HTTPS ZIP URL works too. Check each authored seat, effect, light and sound on
Apple Vision Pro before sharing a finished place.

## Archive layout

```text
example.locusplace
├── locusplace.json
└── catalog/
    ├── destinations/<destination-id>/
    │   ├── destination.json
    │   ├── provenance.json
    │   └── ...
    ├── spaces/<space-id>/
    │   ├── space.json
    │   ├── provenance.json
    │   └── ...
    ├── experiences/<experience-id>/
    │   └── experience.json
    └── scenes/<scene-id>/
        ├── scene.json
        ├── provenance.json
        ├── thumbnail.jpg        (optional)
        └── music.m4a            (optional custom Room Music loop)
```

Every non-directory member other than the root `locusplace.json` must be
declared in `files`. Every declared file must exist. The archive may contain
only the four known catalog collections (`destinations`, `spaces`, `experiences`,
`scenes`), and every file must be inside a package ID declared by `contents`.
Package-v2 manifests remain forward-compatible with unknown fields, but unknown
envelope fields, unsupported format versions, collections and content modes
fail closed. Provenance follows its published schema.

A View-only or Room-only archive installs reusable catalog content. Once the
catalog resolves, Locus derives its default pairings: each View with Your Room,
and each View with every Room that has a destination opening. An explicit
Experience replaces only its named pair and may refer to content in the same
archive or to a stable ID already present in the built-in/imported catalog.

## `locusplace.json`

```json
{
  "formatVersion": 1,
  "packageID": "place.example-combined",
  "contentVersion": "1.0.0",
  "minimumAppVersion": "1.0.0",
  "contents": {
    "destinationIDs": ["destination.example-view"],
    "spaceIDs": ["space.example-room"],
    "experienceIDs": ["experience.example-combined"]
  },
  "files": [
    {
      "path": "catalog/destinations/destination.example-view/destination.json",
      "byteCount": 214,
      "sha256": "<64 lowercase hex characters>"
    }
  ],
  "contentHash": "<64 lowercase hex characters>"
}
```

`packageID` and all content IDs are stable ASCII identifiers of at most 128
bytes. They begin with a letter or digit and then use only letters, digits,
`.`, `_`, and `-`.
Versions have exactly three numeric components. An update with changed bytes
must retain the same declared content IDs and use a greater `contentVersion`.
Importing the same `contentHash` is an idempotent no-op when the complete package
is already installed. Starting with Locus
1.4.5, importing a different payload with the same imported `packageID` asks
for confirmation before replacement, including an equal or lower content
version. The declared content IDs must remain stable; replacement keeps saved
settings and organization and does not consume another import allowance.
Library updates keep their normal version rules. Continue increasing
`contentVersion` for portable revisions and compatibility with earlier apps.

`contentHash` is SHA-256 over every file record sorted by Unicode path. Each
record contributes these UTF-8 bytes:

```text
path NUL decimal-byteCount NUL lowercase-sha256 NUL
```

This hash is independent of JSON whitespace and ZIP member ordering. The
validator also streams and verifies every declared file's actual byte count,
ZIP CRC, and SHA-256.

### Envelope field reference

| Field | Required | Meaning |
|---|---:|---|
| `formatVersion` | yes | Integer `1`; unknown envelope versions fail closed. |
| `packageID` | yes | Stable identity of this install/update stream; it is not a filename. |
| `contentVersion` | yes | Three numeric components such as `1.2.0`; increase when bytes change under the same IDs. |
| `minimumAppVersion` | yes | Oldest Locus version allowed to import the archive, also three numeric components. |
| `contents.destinationIDs` | yes | Unique View IDs owned by the ZIP; use `[]` when none. |
| `contents.spaceIDs` | yes | Unique Room IDs owned by the ZIP; use `[]` when none. |
| `contents.experienceIDs` | yes | Unique Experience IDs owned by the ZIP; use `[]` when none. |
| `contents.sceneIDs` | no | Optional unique Scene IDs owned by the ZIP (`catalog/scenes/<id>/scene.json`). Omit or use `[]` when none. Requires `minimumAppVersion >= 1.6.3` when non-empty. |
| `files` | yes | Complete generated inventory of every payload file, excluding `locusplace.json`. |
| `files[].path` | yes | Canonical archive-relative `catalog/...` path. |
| `files[].byteCount` | yes | Exact expanded byte count. |
| `files[].sha256` | yes | SHA-256 of expanded bytes, 64 lowercase hexadecimal characters. |
| `contentHash` | yes | SHA-256 identity of the canonical payload inventory described above. |

## Remove an imported package

In development builds that offer **Remove Import**, removing an import always
removes the whole imported package. In Places, open the import's menu and
choose **Remove Import**. When the total number of Rooms and Views in that
package is more than one, the confirmation enumerates them; a one-item
package has no unnecessary item list. Locus removes its installed package files
and saved package content; the original ZIP or image in Files or cloud storage
is unchanged. Earlier public builds may have different removal UI.

If another installed package depends on this package, Locus leaves both
packages unchanged. Remove the dependent package first.

Use separate View-only and Room-only archives when they need independent
lifecycles. A combined archive remains valid, but Remove Import removes all of
its Rooms and Views together. Importing the original package again creates or
updates that package under its stable identity and counts its Views and Rooms
toward the current import allowance.

## Package-v2 metadata inside the ZIP

The complete envelope uses `formatVersion: 1`; each `destination.json`,
`space.json` and `experience.json` uses `formatVersion: 2`. The legacy flat
Room metadata features for baked light layers (`formatVersion: 10`) and baked
irradiance lightmaps (`formatVersion: 14`) belong to the separate flat
`space.json` input in the [flat compatibility
reference](locus-asset-format/#flat-compatibility-room-zip). In a preferred
Package v2 Room, `space.json` **MUST** stay `formatVersion: 2`; put
`lighting.bakedIndirect.layers` (App 1.2.1+) and optional `mode: "irradiance"` /
`irradianceScale` / `image` (App 1.5.2+) inside it and never copy the legacy
version 10 or 14. In complete packages, optional capabilities are enabled by their typed fields
and guarded by `minimumAppVersion`.


All package asset paths are relative to the directory containing their
manifest, not to the ZIP root. Every reference resolves to a regular file
inside that package. Base Package-v2 manifests allow forward-compatible metadata; individual
capability profiles may use closed field sets. Do not rely on an unknown field
being rendered. The outer envelope rejects unknown fields, and provenance must
follow its published schema.

Coordinates are right-handed, meters, +Y up, and −Z forward. Quaternions are
`[x, y, z, w]`. A transform can contain `translationMeters` (three finite
numbers), `orientationXYZW` (four finite numbers with non-zero length), and
`scale` (three finite positive numbers).

### View: `destination.json`

```json
{
  "formatVersion": 2,
  "id": "destination.example-view",
  "title": "Example View",
  "panorama": {
    "path": "panorama.jpg",
    "projection": "equirectangular",
    "width": 8192,
    "height": 4096,
    "initialYawDegrees": 0
  },
  "thumbnail": "thumbnail.jpg",
  "provenance": "provenance.json"
}
```

| Field | Required | Meaning and validation |
|---|---:|---|
| `formatVersion` | yes | Integer `2`. |
| `id` | yes | Stable View ID; equals its directory and envelope ID. |
| `title` | yes | Non-empty user-visible View name. |
| `panorama.path` | yes | Package-relative final JPEG or PNG; decoded bytes, not extension alone, determine type. |
| `panorama.projection` | yes | Exactly `equirectangular`. |
| `panorama.width`, `height` | yes | Positive decoded dimensions, exactly declared, with `width == 2 * height`. |
| `panorama.initialYawDegrees` | no | Finite rotation within the canonical panorama frame; default `0`. |
| `sourceImage` | no | Optional package-relative JPEG/PNG audit image. It is not rendered, but complete packages may retain it as typed, decoded and budgeted data. Editable/DCC sources remain outside the runtime ZIP. |
| `thumbnail` | no | Package-relative JPEG/PNG catalog image. Include a representative thumbnail for the View card; the file must exist in the package. |
| `caption` | no | Human-readable description. |
| `generation.generator` | no | Truthful generator or tool name. |
| `generation.model` | no | Optional model/workflow version. |
| `generation.generatedAt` | no | Optional timestamp; RFC 3339 UTC is recommended. |
| `depthLayers[]` | no in Package v2; unsupported in public ZIP imports | Reserved ordered depth assets. Public import rejects the field until a product runtime and byte-level validator consume its encoding. |
| `midground.path` | no | Runtime midground USDZ rendered in both Experience Modes; it follows the same member allowlist, structure and resource budgets for bundled, Library and imported packages. See the [midground reference](locus-asset-format/#complete-view-source-and-midground-data-locus-121). |
| `midground.transform` | no | Optional finite transform for `midground.path`. |
| `midground.terrainEntities` | no | Unique non-empty names of ground units in `midground.path`; the runtime uses them to grade terrain beneath the Room footprint. |
| `midground.skyEntities` | no | 1–16 unique non-empty unit-name prefixes in `midground.path` anchored in the View's sky-local frame instead of the floor frame; requires `1.4.6`. |
| `midground.textureFlow` | no | 1–16 UV-scroll entries (`entities` prefixes and `uvVelocity`) on midground props; requires `1.4.5`. |
| `midground.flowingWater` | no | 1–16 flowing-water entries on midground props carrying `primvars:st` and `primvars:displayColor`; requires `1.4.9`. |
| `midground.water` | no | App-rendered water declaration, including validated mask/normal-map and optional shore data described in the [field reference](locus-asset-format/). |
| `skyRadiusMeters` | no | Optional skybox sphere radius in metres (`80...1600`), excluding `celestial`, `nearOrbit`, and `blackHole`; requires `1.5.1` (shipped publicly in Locus `1.6.0`). |
| `ambientAnimations` | no | Optional non-empty array of named skeletal or transform animation loops inside `midground.path` (disjoint from `midground.terrainEntities`); requires `1.5.2` (shipped publicly in Locus `1.6.0`). |
| `interactiveStates` | no | Optional array of 1–16 discrete multi-state controls driving `poses` and `emissives` on `midground.path` props (no `particleEffects`; disjoint from `midground.terrainEntities` and animated pose entities); requires `1.5.2` (shipped publicly in Locus `1.6.0`). |
| `media` | no | Panorama-mapped video/audio regions (`media.dayNight` adds per-video `lighting` and `emission` PNG maps bound to `sunPath.panoramaBlend`, requiring `1.4.11`). |
| `sky` | no | App-rendered procedural night sky (stars, Milky Way, optional aurora) shown through a validated 2:1 grayscale `sky.mask`; requires `minimumAppVersion >= 1.2.4`. See the [sky reference](locus-asset-format/#procedural-sky-celestial-bodies-and-near-orbit). |
| `gpuTexture`, `gpuTextures` | no | Validated ASTC KTX1 sidecars available to user ZIPs and Library packages alike. The v1 panorama sidecar requires `1.2.3`; the v2 source-image array requires `1.3.0`. Source hashes, dimensions and mip levels must match. |
| `water`, `clouds`, `fireflies` | no | Runtime water (including glow), painted-cloud motion and firefly declarations; require `minimumAppVersion >= 1.3.0`. Their referenced assets and resource budgets follow the common Package-v2 contract. |
| `shore` | no | Computed breaking surf and open sea over the built-in or an authored 16-bit grayscale `bed`; requires `1.4.9` (`sand.wetBand` requires `1.4.10`; pairing with `sunPath.panoramaBlend` requires `1.4.11`). |
| `environment.sunPath` | no | Authored sun-free sky and optional masked solar disc (`1.3.0`); `daySky`, `panoramaGrade`, and `light` require `1.4.9`, `panoramaBlend` requires `1.4.10` (`1.4.11` with `shore`) with `gpuTextures` v2 sidecars for both panoramas, and pairing with root `water` (including `water.contactCalibration`, without `sky.aurora`) requires `1.5.1`. |
| `celestial` | no | Animated celestial body and referenced textures; requires `1.2.4`, or the newer floor declared by its optional features (cloud-shell motion/evolution requires `1.3.0`). |
| `nearOrbit` | no | Near-orbit profiles, texture assets and content-bound fallback proof. v1 and v2 require `1.3.0`; v2 includes the tile manifest, tile images and their GPU sidecars. |
| `splat.variants`, `splat.ply` | no in Package v2; unsupported in public ZIP imports | Reserved future asset references. The splat backend has been removed, so public import rejects the entire field. |
| `splat.metricScaleFactor` | no in Package v2; unsupported in public ZIP imports | Positive finite scale in the reserved contract. |
| `splat.groundPlaneOffset` | no in Package v2; unsupported in public ZIP imports | Finite authored ground offset in the reserved contract. |
| `splat.placement` | no in Package v2; unsupported in public ZIP imports | Optional shared transform in the reserved contract. |
| `environment` | no | Visible-View brightness, optional small SDR Room lighting, and direct-sun defaults below. |
| `audio.path` | no in Package v2; unsupported in public ZIP imports | Reserved runtime audio file. Public import rejects the field until complete audio byte validation and playback are product-supported. |
| `audio.loops` | with Package-v2 audio; unsupported in public ZIP imports | Boolean controlling repetition in the reserved contract. |
| `provenance` | yes for imports | Package-relative provenance JSON. |

Complete ZIPs accept the fields this binary actually consumes, plus explicitly
retained metadata such as `sourceImage`, when their payload can be validated as
typed and budgeted data. `midground` is part of the common runtime contract and
requires `minimumAppVersion >= 1.2.1`.
`depthLayers`, `splat`, and the legacy `audio` block remain reserved or retired
without a current runtime consumer, so this binary rejects them regardless of
origin instead of accepting a type-blind path. When a later binary implements
one of those capabilities, it must add the field's asset references, type and
budget checks, runtime consumer and app-version floor to the common contract;
it must not add a separate public-import switch.

**12,288×6,144 (12K) is recommended, not required.** Lower resolutions such
as 8,192×4,096, 6,144×3,072, or 4,096×2,048 are valid when strictly 2:1 and
declared with their real decoded dimensions. Do not upscale a smaller source
merely to claim 12K: it invents no detail and wastes memory.

Panorama coordinates are fixed: `u = 0.5` is yaw 0 and initial forward/world
−Z; `u` increases eastward toward +X; the seam is `u = 0/1`, yaw ±180°; and the
top image row is the zenith. `initialYawDegrees` rotates the image inside this
frame and does not redefine it.

Optional View lighting:

```json
{
  "environment": {
    "imageBasedLight": "thumbnail.jpg",
    "skyGainEV": 0,
    "exposureEV": 0,
    "horizonPitchDegrees": 0,
    "colorGrade": {"contrast": 1.15, "saturation": 1.2},
    "directSun": {"enabled": false, "illuminanceLux": 5000}
  }
}
```

| Field | Meaning |
|---|---|
| `imageBasedLight` | Separate 2:1 JPEG/PNG used only to light Room geometry and reflections. It must not reuse `panorama.path`; 1024×512 is recommended and a neutral renderer fallback is used when omitted. |
| `skyGainEV` | Finite EV gain applied only to the visible panorama. |
| `exposureEV` | Finite EV gain applied only to IBL. |
| `horizonPitchDegrees` | Finite authored horizon correction. |
| `colorGrade.contrast` | Optional SDR visible-panorama contrast from `0.5` through `2.0`; `1.0` is neutral. |
| `colorGrade.saturation` | Optional SDR visible-panorama saturation from `0.0` through `2.0`; `1.0` is neutral. |
| `directSun.enabled` | Whether a separate directional light is authored. |
| `directSun.azimuthDegrees`, `elevationDegrees` | Finite direction angles; both required when enabled. |
| `directSun.illuminanceLux` | Finite non-negative illuminance. |

Color grading affects only the displayed SDR panorama. It reuses that texture
and does not turn the View into HDR or add highlight detail that is absent from
the source. A disabled sun can still carry `5000` lux so **Add Sunlight** starts
at the app default without changing the package's authored off state.

`visibleSkyHDR` and `hdrManifest` are retired and rejected. An outer-package
EXR cannot be used as the visible View or Room-lighting map. OpenEXR remains an
allowed USDZ texture format for Room assets and is validated inside the model.

### Room: `space.json`

```json
{
  "formatVersion": 2,
  "id": "space.example-room",
  "title": "Example Room",
  "scene": "scene.usdz",
  "thumbnail": "thumbnail.jpg",
  "caption": "A quiet house arranged around a sunlit courtyard.",
  "previewCamera": {
    "yawDegrees": -28,
    "pitchDegrees": -10,
    "zoom": 1.0
  },
  "seatedOrigin": {
    "translationMeters": [0, 0, 0],
    "orientationXYZW": [0, 0, 0, 1]
  },
  "safeHeadVolume": {
    "centerMeters": [0, 1.2, 0],
    "sizeMeters": [1.2, 0.6, 1.2]
  },
  "destinationOpenings": [
    {
      "id": "front",
      "transform": {
        "translationMeters": [0, 1.2, -2],
        "orientationXYZW": [0, 0, 0, 1]
      },
      "widthMeters": 4,
      "heightMeters": 2.5
    }
  ],
  "collision": {"mode": "embedded"},
  "teleportCatalog": {"path": "teleport-points.json", "houseID": "example-room"},
  "quality": {
    "status": "unverified",
    "triangleCount": 0,
    "materialCount": 0,
    "entityCount": 0,
    "maxTextureDimension": 0
  },
  "provenance": "provenance.json"
}
```

| Field | Required | Meaning and validation |
|---|---:|---|
| `formatVersion` | yes | Integer `2`. |
| `id` | yes | Stable Room ID; equals its directory and envelope ID. |
| `title` | yes | Non-empty user-visible Room name. |
| `scene` | yes | Package-relative self-contained USDZ. `.blend` and other authoring files are not substitutes and cannot be bundled elsewhere. |
| `thumbnail` | no | Package-relative decoded JPEG or PNG shown on the Room card. If declared it must exist, decode completely, and shares the archive image budgets; omit it to use the fallback glyph. |
| `caption` | no | Non-empty user-facing copy for **About This Room**, up to 2,000 UTF-8 bytes. |
| `previewCamera.yawDegrees`, `pitchDegrees` | no | Finite starting angles for the bounded 3D preview. They do not affect immersive placement. |
| `previewCamera.zoom` | with camera | Finite positive starting scale for the bounded 3D preview. Reset returns to this authored pose; the viewer clamps it to the supported interaction range. |
| `seatedOrigin.translationMeters` | yes | Three finite meters locating the authored seated-floor reference. |
| `seatedOrigin.orientationXYZW` | yes | Four finite normalized quaternion components; the seated frame must remain upright (no pitch or roll). |
| `safeHeadVolume.centerMeters` | yes | Three finite meters in Room coordinates. |
| `safeHeadVolume.sizeMeters` | yes | Three finite, strictly positive dimensions. |
| `destinationOpenings` | before `1.4.5` | Rectangular opening array. Before `1.4.5`, a standalone Room-only import needs exactly one; zero or multiple openings require an authored `virtual-space` Experience in the same archive. From `1.4.5`, `destinationOpenings` is optional and may list any number of openings. |
| `destinationOpenings[].id` | per entry | Unique package ID used by Experience composition. |
| `destinationOpenings[].transform` | per entry | Required position/quaternion pose. |
| `destinationOpenings[].widthMeters`, `heightMeters` | per entry | Finite, strictly positive dimensions. |
| `collision.mode` | yes | `embedded` or `separate`. |
| `collision.path` | conditional | Forbidden for `embedded`; for `separate`, a required package-relative self-contained USDZ validated with the same member, texture, and geometry rules as `scene`. Its geometry and scene geometry share the Room budget. Renamed authoring sources are not valid. |
| `quality.status` | yes | `unverified` or `verified`. |
| `quality.triangleCount`, `materialCount`, `entityCount`, `maxTextureDimension` | yes | Non-negative author measurements. Zero means unmeasured; actual USD is checked independently. |
| `teleportCatalog.path` | yes | Package-relative teleport JSON. Its selected house must contain at least one point; otherwise the Room cannot enter Virtual Space. Its 1 MiB JSON budget is enforced by field role even if the filename does not end in `.json`; case or Unicode filesystem aliases do not bypass it. |
| `teleportCatalog.houseID` | yes | ID selecting one non-empty `houses` array in that JSON. |
| `spatialAdaptation.wallEntities` | no | Unique non-empty USD entity names for walls; this metadata does not hide them. |
| `spatialAdaptation.roofEntities` | no | Unique non-empty names disjoint from walls. |
| `spatialAdaptation.deskEntitiesByTeleportID` | no | Map from declared teleport ID to non-empty authored desk entity name. |
| `provenance` | yes | Package-relative provenance JSON. |

The USDZ is meter-scale, right-handed, +Y up, and contains supported runtime
USD, texture, and audio members only. USDZ members must be stored, not
compressed. The validator loads/flattens the actual stage and counts geometry;
small or zero `quality` values cannot hide an oversized model.

Required teleport JSON (the selected house must contain at least one point):

```json
{
  "houses": {
    "example-room": [
      {
        "id": "work-desk",
        "title": "Work desk",
        "anchorXZ": [0.5, 0.5],
        "sourceFloorOffset": 0,
        "eyeHeight": 1.15,
        "yawRadians": 0
      }
    ]
  }
}
```

`anchorXZ` is two finite normalized values in `0...1`; `sourceFloorOffset` is
finite and non-negative in authored model units; `eyeHeight` is positive,
finite, and measured in meters; `yawRadians` is a finite model rotation about
+Y in the world frame. Point IDs are unique and titles non-empty.

### Experience: `experience.json`

```json
{
  "formatVersion": 2,
  "id": "experience.example-combined",
  "title": "Example Room · Example View",
  "destinationID": "destination.example-view",
  "spaceID": "space.example-room",
  "supportedModes": ["virtual-space"],
  "composition": {
    "destinationOpeningID": "front",
    "destinationYawDegrees": 0,
    "destinationPitchDegrees": 0,
    "destinationExposureOffsetEV": 0
  },
  "compatibility": {
    "minimumViewerVersion": "1.0.0",
    "requiredCapabilities": ["world-tracking"]
  }
}
```

| Field | Required | Meaning and validation |
|---|---:|---|
| `formatVersion` | yes | Integer `2`. |
| `id` | yes | Stable Experience ID. |
| `title` | yes | Non-empty user-visible tile name. |
| `destinationID` | yes | Stable View ID in this ZIP or already installed. |
| `spaceID` | conditional | Stable Room ID; required by `virtual-space`, normally omitted for `room-portal`. |
| `supportedModes` | yes | Non-empty unique array containing only `virtual-space` or `room-portal`. |
| `composition.destinationOpeningID` | conditional | Required for `virtual-space`; names an opening in the referenced Room. |
| `composition.destinationYawDegrees` | no | Finite sky alignment offset for this pair. |
| `composition.destinationPitchDegrees` | no | Finite sky pitch offset for this pair. |
| `composition.destinationExposureOffsetEV` | no | Finite relative exposure offset for this pair. |
| `compatibility.minimumViewerVersion` | no | Declarative minimum viewer version string. |
| `compatibility.requiredCapabilities` | no | Declarative capability strings. |

View-only and Room-only ZIPs install reusable content and join the default
composition matrix. An explicit Experience is necessary only to override one
pair's opening, orientation, exposure, title, mode, or compatibility. References
may resolve within the same archive or against built-in/already-installed stable
IDs; unresolved references fail the whole import.

## Optional capabilities and translated labels

Add optional fields to their owning View or Room manifest, and include every
referenced asset beside that manifest. The [field reference](locus-asset-format/)
covers media and masks (including `media.dayNight`), sound and Room music, midground
(`skyEntities`, `windSway`, `textureFlow`, `flowingWater`, View `ambientAnimations`, View `interactiveStates`), `skyRadiusMeters`, water, computed `shore`, sky,
clouds, sun path (`daySky`, `panoramaGrade`, `light`, `panoramaBlend`), celestial bodies,
near orbit, black holes, point lights, GPU texture sidecars, seats and groups, lights,
animations, video surfaces, particles, baked light layers and irradiance lightmaps, Room `textureFlow`, Room `flowingWater`, `tvs`, and Room
`interactiveStates` (`1.5.1`+). It also defines `localizations` (including `interactiveTitles`), `provenanceDetail`, and the
Room's `viewGroundFloorOffsetMeters`, `viewGroundKeepOut`, and `viewGroundFootprint` controls (`viewMidgroundVisibility` is deprecated for new Rooms).

For example, these optional fields belong in an otherwise complete Room
manifest, and require envelope `minimumAppVersion: "1.4.4"` or later (with
`viewGroundFootprint` and `textureFlow` requiring `"1.4.5"` or later, `tvs` and
`flowingWater` requiring `"1.4.9"` or later, `interactiveStates` requiring
`"1.5.1"` or later, and `bakedIndirect.mode: "irradiance"` requiring `"1.5.2"` or later):

```json
{
  "viewGroundFloorOffsetMeters": 0.2,
  "viewGroundKeepOut": true
}
```

They keep their meaning for imported, bundled and Library content. Library
capability names in the field reference belong to Library offers; do not add a
made-up `requiredCapabilities` field to `locusplace.json`. The complete package
import path checks its minimum app version and the typed content itself.

### Room TVs

Room TVs require Locus 1.4.9 or later. A Room can declare up to four TVs, each
naming one flat 16:9 screen mesh in its scene. A package with TVs must set its
minimum app version to 1.4.9 or later. The TVs belong in the Room manifest:

```json
{
  "tvs": [
    {
      "id": "living-tv",
      "displayName": "Living Room TV",
      "entityName": "TV_Screen_Living"
    }
  ]
}
```

For the screen rules, see
[Room TVs](locus-asset-format/#room-tvs-locus-149-or-later)
in the field reference.

To try it, build and check the Example Media Room with these commands:

```sh
python3 examples/media-room/build_media_room.py /absolute/path/to/media-room
python3 tools/check_room.py --current-app-version 1.4.9 \
  --renders /absolute/path/to/media-room-renders /absolute/path/to/media-room/media-room.locusplace
```

[The Example Media Room README](../examples/media-room/README.md) explains how
it is made.

### Room interactive states

Room interactive states require Locus 1.5.1 or later and complete Package v2
(a flat compatibility ZIP cannot carry `interactiveStates`). A Room can declare
1 to 16 discrete controls, each driving `poses`, authored `emissives`, and
`particleEffects` across 2 to 8 states. Every archive using `interactiveStates`
must set `minimumAppVersion` to `"1.5.1"` or later:

```json
{
  "interactiveStates": [
    {
      "id": "hearth-fire",
      "displayName": "Hearth Fire",
      "kind": "fire",
      "targetEntities": ["Hearth_Grate_Target"],
      "defaultStateID": "off",
      "states": [
        {
          "id": "off",
          "displayName": "Off",
          "emissives": [{"entityName": "Hearth_Embers_Glow", "scale": 0.0}],
          "particleEffects": [{"particleEffectID": "hearth", "intensity": 0.0}]
        },
        {
          "id": "embers",
          "displayName": "Embers",
          "emissives": [{"entityName": "Hearth_Embers_Glow", "scale": 0.7}],
          "particleEffects": [{"particleEffectID": "hearth", "intensity": 0.0}]
        },
        {
          "id": "low",
          "displayName": "Low Fire",
          "emissives": [{"entityName": "Hearth_Embers_Glow", "scale": 1.35}],
          "particleEffects": [{"particleEffectID": "hearth", "intensity": 0.65}]
        },
        {
          "id": "full",
          "displayName": "Roaring Fire",
          "emissives": [{"entityName": "Hearth_Embers_Glow", "scale": 2.2}],
          "particleEffects": [{"particleEffectID": "hearth", "intensity": 1.35}]
        }
      ]
    }
  ],
  "localizations": {
    "zh-Hans": {
      "interactiveTitles": {
        "hearth-fire": "客厅壁炉",
        "hearth-fire.off": "关闭",
        "hearth-fire.embers": "余烬",
        "hearth-fire.low": "小火",
        "hearth-fire.full": "旺火"
      }
    }
  }
}
```

Looking at and pinching any listed target entity in Virtual Space cycles
through `states` in authored order; **Current Place › Room Features** offers
direct per-state buttons with **Save for This Room…** persistence. Keep clear
window or door glass out of `targetEntities`, keep interactive emissive meshes
separate from Room `lighting` subtrees, and validate against `1.5.1`:

```sh
python3 tools/pack_locusplace.py --current-app-version 1.5.1 MyEditableRoom MyRoom.locusplace
python3 tools/validate_locusplace.py --current-app-version 1.5.1 MyRoom.locusplace
python3 tools/check_room.py --current-app-version 1.5.1 \
  --renders /absolute/path/to/my-room-renders MyRoom.locusplace
```

See [Room interactive states](locus-asset-format/#room-interactive-states-locus-151-or-later)
and the [Room interactive states schema](../schemas/room-interactive-states-v1.schema.json)
for full field bounds, `keyframes` choreography, and Blender-to-USDZ axis
conventions.

### View midground animations and interactive states

Views with a 3D `midground.path` USDZ can add independently controllable
`ambientAnimations` and pinch-operable `interactiveStates` in
`destination.json` (protocol floor `minimumAppVersion >= "1.5.2"`, shipped
publicly in Locus 1.6.0):

```json
{
  "midground": {
    "path": "midground.usdz",
    "terrainEntities": ["Terrain_Shore"]
  },
  "ambientAnimations": [
    {
      "id": "wind-chimes",
      "displayName": "Porch Wind Chimes",
      "entityName": "Midground_WindChimes",
      "animationName": "Chimes_Sway",
      "isEnabledByDefault": true,
      "defaultSpeed": 1.0,
      "speedRange": [0.25, 2.0],
      "defaultIntervalRangeSeconds": [0.0, 0.0],
      "intervalRangeSeconds": [0.0, 60.0]
    }
  ],
  "interactiveStates": [
    {
      "id": "lantern-post",
      "displayName": "Path Lantern",
      "kind": "mechanism",
      "targetEntities": ["Lantern_Frame", "Lantern_Switch"],
      "defaultStateID": "dim",
      "states": [
        {
          "id": "off",
          "displayName": "Off",
          "emissives": [{"entityName": "Lantern_Glass_Glow", "scale": 0.0}]
        },
        {
          "id": "dim",
          "displayName": "Warm Glow",
          "emissives": [{"entityName": "Lantern_Glass_Glow", "scale": 1.0}]
        },
        {
          "id": "bright",
          "displayName": "Bright",
          "emissives": [{"entityName": "Lantern_Glass_Glow", "scale": 2.0}]
        }
      ]
    }
  ],
  "localizations": {
    "zh-Hans": {
      "animationTitles": {
        "wind-chimes": "风铃摆动"
      },
      "interactiveTitles": {
        "lantern-post": "庭院灯笼",
        "lantern-post.off": "关闭",
        "lantern-post.dim": "微亮",
        "lantern-post.bright": "明亮"
      }
    }
  }
}
```

- **Disjointness & bindings:** Every `entityName`, `targetEntities` entry,
  `poses[].entityName`, and `emissives[].entityName` must resolve inside
  `midground.path` and stay disjoint from `midground.terrainEntities`. Pose
  entities in `interactiveStates` must stay disjoint from `ambientAnimations`.
  Unlike Room `interactiveStates`, **`states[].particleEffects` is unsupported
  on Views**.
- **Room composition:** Both `ambientAnimations` and `interactiveStates`
  subtrees work with `midground.skyEntities`, bypass static-prop keep-out, and
  remain visible even when a legacy Room sets `viewMidgroundVisibility` to
  `"terrainOnly"` or `"hidden"`.
- **Visitor interaction:** `ambientAnimations` counts as an Animated View and
  exposes Enabled, Speed, and Interval controls in **Current Place**,
  **Settings**, and **Edit View** (respecting the Animated View switch and
  Reduce Motion). `interactiveStates` works in both **Virtual Space** and
  **Room Portal** via 3D gaze + pinch cycling and **Current Place** /
  **Edit View** state pills, without marking the View as continuously animated.

Validate against `1.6.0` (or the `1.5.2` protocol floor):

```sh
python3 tools/pack_locusplace.py --current-app-version 1.6.0 MyEditableView MyView.locusplace
python3 tools/validate_locusplace.py --current-app-version 1.6.0 MyView.locusplace
```

See [View sky radius, midground animations, and interactive states](locus-asset-format/#view-sky-radius-midground-animations-and-interactive-states-locus-160-protocol-151152)
for complete constraints.

### Straight-line travel with a stationary Room

Keep the carriage, seats and windows in the Room. Keep the distant skyline in the View panorama. Move the tracks, trees and coast together in the View USDZ. At the same speed, nearby trees cross the window faster than distant islands.

[View ambient animations v1 schema](../schemas/view-ambient-animations-v1.schema.json) · [Sakura Coast + Sakura Express](../sakura-coast/) · [Agent tutorial](../examples/sakura-coast/README.md)

Apply the schema to the animation array. Merge this fragment into an existing View manifest. The animation name must match the resource exposed by your USDZ importer. The lowercase travel ID names this animation. No new manifest field is needed.

```json
{
  "midground": { "path": "coast.usdz" },
  "ambientAnimations": [
    {
      "id": "travel",
      "displayName": "Journey",
      "entityName": "Travel",
      "animationName": "default subtree animation",
      "isEnabledByDefault": true,
      "defaultSpeed": 1,
      "speedRange": [0.5, 1.5],
      "defaultIntervalRangeSeconds": [0, 0],
      "intervalRangeSeconds": [0, 0]
    }
  ]
}
```

Build one 720 m section under Strip. Match terrain, textures and sleeper spacing at both ends. The following USD skeleton references that section on either side. Add your geometry before exporting the stage as coast.usdz.

```usda
#usda 1.0
(
    defaultPrim = "World"
    metersPerUnit = 1
    upAxis = "Y"
    startTimeCode = 0
    endTimeCode = 1440
    timeCodesPerSecond = 24
    framesPerSecond = 24
)
def Xform "World" {
    def Xform "Travel" {
        double3 xformOp:translate = (0, 0, 0)
        double3 xformOp:translate.timeSamples = {
            0: (0, 0, 0),
            1440: (-720, 0, 0)
        }
        uniform token[] xformOpOrder = ["xformOp:translate"]
        def Xform "Strip" {}
        def Xform "Before" (prepend references = </World/Travel/Strip>) {
            double3 xformOp:translate = (-720, 0, 0)
            uniform token[] xformOpOrder = ["xformOp:translate"]
        }
        def Xform "After" (prepend references = </World/Travel/Strip>) {
            double3 xformOp:translate = (720, 0, 0)
            uniform token[] xformOpOrder = ["xformOp:translate"]
        }
    }
}
```

At 24 time codes per second the loop takes 60 seconds. Linear motion along −X gives 12 m/s at normal speed. The two zero delay ranges keep the train moving. At half speed the trip takes 120 seconds.

Validate the full package for unique IDs, name bindings, ordered ranges and defaults within those ranges. Preview the loop boundary from both sides of the carriage. Check motion settings and comfort on the headset.

```sh
python3 tools/validate_locusplace.py --current-app-version 2.0.2 Journey.locusplace
```

### 3D Cloud Sea, Room repeatable modules, and atmospheric mist (Locus 1.7.0+, protocol 1.6.3)

Locus 1.7.0 (protocol floor `1.6.3`) adds four complete-package capabilities for large-scale Views and monumental Rooms:

- **View `cloudSea`** (`locus.view.cloud-sea.v1`): continuous 360° volumetric 3D cloud sea with displaced base deck, layered feathering shells, 24-hour `sunPath` solar/lunar lighting, optional heightfield `contact` map around View midground, and live Cloud Altitude / Cloud Coverage / Solid Cloud Layer controls in Current Place. Cannot coexist with root `water`, `shore`, `midground.water`, painted `clouds`, `celestial`, `nearOrbit`, or `blackHole`.
- **View `weatherCloudsDefaultVisible`**: optional boolean on `destination.json` selecting whether volumetric 3D weather clouds start visible for that View (defaults to `false` when omitted).
- **Room `repeatableModules`** (`locus.room.repeatable-modules.v1`): instances up to 16 reusable USDZ assemblies across up to 256 poses per module (512 total poses) while sharing one mesh, texture, and baked-irradiance allocation per module, with automatic `shadowCutoffMeters` (default `30.0` m) shadow skipping on distant bays and optional per-module `bakedIndirect` and `luminaireBindings`.
- **Room `atmosphericMist`** (`locus.room.atmospheric-mist.v1`): world-space distance-attenuated horizon mist (`startDistanceMeters`, `endDistanceMeters`, optional `maxOpacity`, `curveExponent`, `horizonHeightMeters`, `heightFalloffMeters`, `tint`, `tintStrength`) evaluated in Room shaders so distant colonnades and towers fade seamlessly into the active View sky.
- **Room `ambientAnimations[].luminaireGroupID`**: optional luminaire group link so an ambient Room animation (such as a revolving lighthouse lamp or beam) tracks that luminaire group's on/off state.

Validate archives using any of these capabilities against `1.7.0` (or the `1.6.3` protocol floor):

```sh
python3 tools/pack_locusplace.py --current-app-version 1.7.0 MyEditablePlace MyPlace.locusplace
python3 tools/validate_locusplace.py --current-app-version 1.7.0 MyPlace.locusplace
```

See [3D Cloud Sea, repeatable modules, and atmospheric mist](locus-asset-format/#3d-cloud-sea-repeatable-modules-and-atmospheric-mist-locus-170-protocol-163) in the field reference for every field, range, and coexistence rule.

### Underwater Views and Room interiors

**View** · [`destination.json → flexibleMotion`](../schemas/flexible-motion-v1.schema.json) · `minimumAppVersion ≥ 2.0.1`

The schema includes an underwater example. Bundle the referenced LFM1 mesh beside the manifest.
Set the height of all three vertices of each surface triangle to
`underwater.surfaceMeters` (1–100 m). Update the mesh whenever this height changes.

**Room** · [`space.json → underwaterInterior`](../schemas/room-underwater-interior-v1.schema.json) · `minimumAppVersion ≥ 2.0.2`

A visible Room keeps air inside by default. Use the first example for an open deck.
The second limits air to an enclosed space so the terrace stays underwater.
Water outside still reduces visibility.

```json
{ "underwaterInterior": { "dry": false } }
```

```json
{ "underwaterInterior": { "dry": true, "boxes": [
  { "minMeters": [-4, -0.1, -3], "maxMeters": [4, 3.5, 3] }
] } }
```

**Scene** · [`scene.json → overrides`](../schemas/locusplace-scene-v1.schema.json)

- `viewAdjustments.capabilityOverrides.groups.underwater.numbers.visibility` — Nominal visibility in metres (8–25, default 20). Water depth stays fixed.
- `roomCapabilityOverrides.groups.underwaterInterior.flags.dry` — Omit to inherit the Room setting. An explicit value requires Locus 2.0.2 or later.

#### LFM1 mesh layout

Use little-endian words and zero-based indices within each patch. Use placement 0 for fixed geometry and 1 for the surface shell. The surface class for water is 1.

```text
header      char[4] "LFM1", uint32[3] (patchCount=1..96, 0, 0)
patch       uint32[4] (vertexCount, 3*triangleCount, placement, 0)
            vertex[vertexCount], uint32[3*triangleCount]
vertex      float32[24]
  00..03    position.xyz (m), orbitSpeed (rad/s)
  04..07    normal.xyz, surfaceClass (0..11)
  08..11    linearRGB, wavePhase (rad)
  12..15    displacement.xyz (m), waveFrequency (rad/s)
  16..19    uv, verticalTravel (m), heavePhase (rad)
  20..23    pivot.xz (m), pulseAmplitude (s), pulseFrequency (rad/s)
```

### Locus 2.0.0 View, Room, and Scene additions (protocol 1.7.1)

Locus 2.0.0 (protocol floor `1.7.1`) expands Package v2 Views, Rooms, and Scenes across weather, high-altitude water, real-time midground shadows and mist, terrestrial sky bodies, and Scene-attached Decor Lights:

- **View `skyMask`** (`locus.view.sky-mask.v1`): standalone 2:1 grayscale PNG sky mask on `destination.json` for Views without a procedural `sky` block, enabling universal 3D volumetric weather clouds, rain, and snowfall. Cannot coexist with `sky`, `celestial`, `nearOrbit`, or `blackHole`.
- **View `cloudSea` updates**: `altitudeMeters` expands to `[-250, 250]` (supporting high cloud decks above the horizon as well as cloud seas below); new optional `coverage` (`[0.0, 1.0]`, default `0.85`). The older `baseDeck` boolean is deprecated in Locus 2.0.1 and ignored by the viewer.
- **View `waterShimmer`** (`locus.view.water.shimmer.v1`): panorama-space high-altitude dynamic water shimmer driven by a 3-channel equirectangular PNG mask (`R` deep ocean, `G` shallow lagoon, `B` breaking reef surf) plus an optional `flowMap` PNG (`RG` downstream tangent, `B` river mask) for canyon rivers.
- **View `midground.atmosphericMist`** (`locus.view.midground.atmospheric-mist.v1`): real-time camera-distance, height-falloff (`<= 2000` m), and forward solar Mie-scattering (`sunScattering` in `[0, 1]`) mist evaluated inside `SunPathMidground*` shaders; requires `midground.path` and `environment.sunPath.light.midground: true`.
- **View `midground.sunShadowMap`** (`locus.view.midground.sun-shadow-map.v1`): real-time 24-hour heightmap and canopy shadow raymarch (`path` PNG with `R` solid occluder height, `G` canopy height, `B` canopy density; `spanMeters`, `baseHeightMeters`, `maxHeightMeters`, `strength`, `softnessMeters`); requires `midground.path` and `environment.sunPath.light.midground: true`.
- **View `midground.shadowCasterEntities`** (`locus.view.midground.shadow-casters.v1`): up to 32 unique, non-overlapping entity-name prefixes in `midground.path` (disjoint from `terrainEntities`) mirrored into the main scene to cast real-time directional sun shadows onto Room decks, roofs, and furnishings.
- **View `sky.body`**: adds an authored `blackHole` (preset `"eventHorizon4x"`) or rotating `planet` (`sourceViewID`) inside a terrestrial procedural night `sky` (mutually exclusive with `sky.moon`; excluded from `celestial` skies).
- **View `skyRadiusMeters` default**: terrestrial Views without `celestial`/`nearOrbit`/`blackHole` default to `1600` m (`80...1600`) for large-scale 4-layer parallax worlds.
- **Scene `decorLights` (`LDEC v1`) and Scene weather / sky show overrides**: Scenes can hang custom `.ldec` light tracks on a Room (compiled with `tools/decor_lights.py`), set terrestrial weather (`viewAdjustments.rain` with `level`, `snow`, `soundStyle`, and `lightning` object), opt into built-in Sky Shows (`viewAdjustments.droneShow` and `capabilityOverrides.groups` `fireworks`/`meteors`), and override `cloudSea`, `mist`, `skyBody`, `sunCycle`, `stars`, `twilight`, `moon`, `aurora`, and `shore` (`nightSky` is not a group).

### Locus 2.0.1 View, Room, and Scene additions

Locus 2.0.1 expands portable `.locusplace` Scenes and adds gaze-highlight opt-out on Rooms and Views:

- **Portable Scene bundled Sky Shows (`droneShow` and `fireworks`, `minimumAppVersion >= 2.0.1`)**: `scene.json` may carry a custom Night Sky Drone Show (`droneShow` with a built-in `builtInShowID` or package-relative `.ldsh` track `<= 12 MiB` and optional synchronized `.m4a` soundtrack `<= 16 MiB`) or an inline Night Sky Fireworks choreography script (`fireworks` with `1–256` cues / `<= 1600` expanded shells and optional `.m4a` soundtrack `<= 16 MiB`). Set `viewAdjustments.droneShow.showID` to `"scene"` or `fireworks.choices.program` to `"scene"` to play the Scene's bundled show. Bundled portable Scene shows also transfer ephemerally over SharePlay to guests for the duration of the session.
- **Scene `eclipse` and `sunCycle` orbit / horizon overrides**: `viewAdjustments.capabilityOverrides.groups` adds `eclipse` (`choices.kind` `"solar"`/`"lunar"`, `choices.playbackMode` `"cinematic"`/`"realTime"`, `flags.isPlaying`, `numbers` `progress`, `durationSeconds`, `timelineVersion`, `anchorHour`, `trajectoryTiltDegrees`, `solarRadiusRatio`, `danjon`) plus `sunCycle.numbers` `latitude` (`-90..90`) & `season` (`0..360`) and `sunCycle.choices.horizon` (`"terrainRidge"` | `"seaLevel"`).
- **Per-light and interactive-control hover opt-out (`showsHoverHighlight`)**: Room `lighting.luminaireGroups[]` and Room/View `interactiveStates[]` accept optional Boolean `"showsHoverHighlight": false` to suppress gaze highlighting while keeping pinch interaction active (adds no required capability; explicit `null` is rejected).
- **Cloud Sea `baseDeck` deprecated**: `cloudSea.baseDeck` (both on `destination.json` and in Scene `cloudSea.flags`) is accepted for compatibility and ignored; use `coverage` to control cloud density.
- **Room still pools and sun shadow reception**: short `waveLengthMeters` in Room water skips empty ocean FFT cascades and shades rain ripples cleanly; Rooms automatically receive real-time directional sun shadows from View `midground.shadowCasterEntities`.

### Locus 2.0.2 View, Room, and Scene additions

Locus 2.0.2 completes underwater Room interiors and adds optical seabed clearance plus panorama-space water motion fields:

- **Underwater Room air volumes and Scene overrides**: see [Underwater Views and Room interiors](#underwater-views-and-room-interiors) above and the [Underwater Views & Rooms tutorial](../underwater/).
- **Panorama water motion fields**: `destination.waterShimmer.version = 2` (`locus.view.water.shimmer.motion.v1`, `minimumAppVersion >= 2.0.2`) animates water on photographic panoramas using a 2:1 RGB8 `mask` and a stacked 3-band `flowMap` (up to 2048 px per axis), with optional `flowSpeed`, `flowStrength`, and `glitterStrength`.
- **Submerged seabed Room clearance**: inside `water.bed.deepening`, optional `roomClearanceMeters` (`1–100`) keeps the shallow shelf raised around the visible Room’s keep-out bounds, and optional `geometryRadiusMeters` (`1–100`, requires `midground.path`) blends real submerged terrain near the origin into the refracted textured bed.

Validate archives using any Locus 2.0.2 capability against `2.0.2`:

```sh
python3 tools/pack_locusplace.py --current-app-version 2.0.2 MyEditablePlace MyPlace.locusplace
python3 tools/validate_locusplace.py --current-app-version 2.0.2 MyPlace.locusplace
```

See [Locus 2.0.0 View, Room, and Scene capabilities](locus-asset-format/#locus-200-view-room-and-scene-capabilities-protocol-171) in the field reference for every field, default, and range.

## Required provenance

Every imported Destination and Space points to a provenance JSON document.
It records the creator/agency, exactly one of a license or an
all-rights-reserved statement, requested credit, modification notes, whether
AI was used, and the AI provider when applicable. Source/original asset URLs
are optional but must be HTTPS without credentials or fragments. Missing, oversized or malformed provenance fails the whole import. See the
[provenance reference](locus-asset-format/#provenance).

```json
{
  "formatVersion": 1,
  "creatorOrAgency": "Your name or studio",
  "sourcePageURL": "https://example.com/project",
  "originalAssetURL": "https://example.com/original",
  "license": {
    "identifier": "YOUR-LICENSE-ID",
    "name": "Your license name",
    "url": "https://example.com/license"
  },
  "requestedCredit": "Credit line requested by the creator",
  "modificationNotes": "Converted and packaged for Locus.",
  "aiGenerated": false
}
```

| Field | Required | Meaning and constraints |
|---|---:|---|
| `formatVersion` | yes | Integer `1`. |
| `creatorOrAgency` | yes | Non-empty creator/studio name, at most 200 characters. |
| `sourcePageURL` | no | Public HTTPS project page; no credentials or fragment. |
| `originalAssetURL` | no | Public HTTPS source page; records origin without embedding the original file. |
| `license.identifier` | conditional | Non-empty identifier, at most 100 characters; required with `license`. Locus does not choose the asset's license. |
| `license.name` | conditional | Non-empty name, at most 200 characters; required with `license`. |
| `license.url` | conditional | Public HTTPS license URL; required with `license`. |
| `rights.statement` | conditional | Non-empty rights statement, at most 1,000 characters; use with `rights.url` instead of `license`. |
| `rights.url` | conditional | Public HTTPS rights-statement URL; exactly one of `license` or `rights` is required. |
| `requestedCredit` | yes | Non-empty credit line, at most 1,000 characters. |
| `modificationNotes` | yes | Non-empty preparation notes, at most 2,000 characters. |
| `aiGenerated` | yes | Boolean. |
| `aiProvider` | conditional | Required and non-empty when `aiGenerated` is `true`; forbidden when false; at most 200 characters. |
| `importSource` | no | Reserved for a View Locus creates directly from an image: `photos`, `files`, or `url`. Third-party packages should omit it. |

The document is limited to 64 KiB. Do not copy a starter's provenance after
replacing its assets. The repository's license and the user's asset license are
separate declarations.

The ZIP is runtime delivery, not an authoring backup. Every payload file must
be reachable from a recognized Package-v2 asset field; unreferenced files are
rejected even when they appear in `locusplace.json.files`. `.blend`, `.blend1`,
`.blend2`, `.fbx`, `.obj`, `.mtl`, `.gltf`, and `.glb` files are rejected even
when declared. Keep those source files outside the ZIP. A Room ships the final
USDZ; a packaged View ships the final 2:1 panorama and, optionally, one small
2:1 JPEG/PNG Room-lighting image.

## Security and resource budgets

Validation examines bytes, not extensions. It rejects traversal, absolute or
non-canonical paths, backslashes, control characters, case/Unicode collisions,
symlinks, duplicate entries, encrypted content, undeclared files, hash
mismatches, unsupported manifests, malformed images, invalid EXR textures
inside USDZ, malformed USDZ structure, compressed USDZ members, and
unsupported USDZ asset types. Room budgets are checked against the USD stage
that the system loader actually parses; the self-reported quality block is
authoring metadata and cannot reduce those counts.

The byte-level image allowlist is exact: imported panorama, `sourceImage`,
`thumbnail`, and `imageBasedLight` raster fields are JPEG or PNG; USDZ textures
may be JPEG, PNG, or OpenEXR. Other ImageIO-decodable formats are rejected
rather than accepted implicitly. Outer-package 3D authoring formats are also
rejected. A USDZ may contain only USD/USDA/USDC, JPEG, PNG, OpenEXR, M4A, WAV,
and MP3 members.

| Budget | v1 limit |
|---|---:|
| Download or local archive | 1 GiB |
| ZIP entries | 4,096 |
| Root manifest | 1 MiB |
| Any payload file | 768 MiB |
| Total expanded payload | 2 GiB |
| Compression ratio | 200:1 |
| Any imported JSON file | 1 MiB |
| Provenance JSON | 64 KiB |
| Image dimension | 32,768 px |
| One image | 150 million pixels |
| All View images | 500 million pixels |
| USDZ entries | 4,096 |
| USDZ file / expanded bytes | 768 MiB / 1.5 GiB |
| USDZ texture dimension / total pixels | 16,384 px / 500 million |
| Loaded Room geometry | 5 million triangles, 1,024 materials, 100,000 entities |

## Scenes (`catalog/scenes/<scene-id>/scene.json`, App 1.6.3+)

A **Scene** packages a curated Room + View (or Room Portal + View) preset
together with optional light assets (thumbnail, custom seats, lighting / time /
capability overrides, and an optional custom Room Music loop). Its machine-readable
schema is [`locusplace-scene-v1.schema.json`](../schemas/locusplace-scene-v1.schema.json).

- **Unified `.locusplace` envelope**: A Scene may ship standalone (pure recipe
  or light assets referencing built-in, Official Library, or previously imported
  Room/View IDs) or bundled in the same `.locusplace` alongside custom
  `destinations/` and/or `spaces/`.
- **Allowance / Quota**: Pure-recipe and light-asset Scenes (`destinationIDs: []`,
  `spaceIDs: []`) do **not** consume Free Room/View import slots and have no
  import count cap. When a `.locusplace` bundles a custom Room or View alongside
  a Scene, only the bundled `spaceIDs` and `destinationIDs` count against Free
  allowances.
- **Dependencies**: Importing a Scene never fails merely because a referenced
  `roomID` or `viewID` is not yet downloaded. In **Places › Scenes**, imported
  Scenes appear in **Your Scenes** with an `Imported` badge: missing Official
  Library dependencies offer the normal **Download** / **Unlock** action, and
  missing custom third-party dependencies display as **Unavailable** until the
  companion package is imported.
- **Locus Studio authoring & live preview**: Locus Studio can create, edit,
  preview, live-stream over LAN, and export `.locusplace` Scene packages directly.
  See the [Studio workflow](https://github.com/EnterLocus/locus-support/blob/main/.agents/skills/build-a-locus-scene/references/studio.md)
  and [complete settings reference](https://github.com/EnterLocus/locus-support/blob/main/.agents/skills/build-a-locus-scene/references/scene-overrides.md)
  for light colors, sound role arrays, animation intervals and capability groups.

```json
{
  "formatVersion": 1,
  "id": "scene.cozy-winter-evening",
  "title": "Cozy Winter Evening",
  "description": "Warm hearth glow overlooking a quiet twilight valley.",
  "provenance": "provenance.json",
  "roomID": "space.christmas-cabin-living-room",
  "viewID": "destination.snowy-pine-valley",
  "seatID": "scene-seat.fireside",
  "dayCycleMode": "fixed",
  "fixedHour": 19.5,
  "thumbnail": "thumbnail.jpg",
  "overrides": {
    "roomLightsOn": true,
    "customSeats": [
      {
        "id": "scene-seat.fireside",
        "title": "Fireside",
        "positionMeters": [0.1, 1.35, 0.4],
        "yawDegrees": 0,
        "eyeHeightMeters": 1.15,
        "allowsOutsideRoom": false
      }
    ],
    "roomMusicOverride": {
      "mode": "custom",
      "title": "Winter Piano",
      "gain": 0.35,
      "path": "music.m4a"
    }
  }
}
```

| Field | Required | Meaning and validation |
|---|---:|---|
| `formatVersion` | yes | Integer `1`. |
| `id` | yes | Stable Scene ID; equals its directory and `contents.sceneIDs` entry. |
| `title` | yes | Non-empty display title, at most 80 characters. |
| `description` | no | Optional short caption, at most 200 characters. |
| `provenance` | yes | Package-relative path to `provenance.json` (same schema as Rooms/Views). |
| `roomID` | no | Stable Room (`space.*`) ID; omit or `null` for Room Portal (`Your Room`). |
| `viewID` | yes | Stable View (`destination.*`) ID. |
| `seatID` | no | Optional initial seat ID (Room seat or `overrides.customSeats` entry). |
| `dayCycleMode` | no | `"followSystem"` (default) or `"fixed"`. |
| `fixedHour` | no | Finite solar hour in `[0, 24)`; requires `dayCycleMode: "fixed"`. |
| `thumbnail` | no | Optional package-relative JPEG or PNG image; counts toward image pixel budgets. |
| `localizations` | no | Language-keyed `{ "title", "description" }` entries (at most 32 languages). |
| `overrides` | no | Sparse View/Room overrides (`viewAdjustments`, `viewSoundAdjustments`, `viewVideoPlaybackEnabled`, `roomLightsOn`, `roomLightingAdjustments`, `roomInteractiveStates`, `roomSoundAdjustments`, `roomAmbientAnimations`, `roomCapabilityOverrides`, `deskHidden`, up to 16 `customSeats` with Room-local eye-point `positionMeters`, and `roomMusicOverride`). Custom music audio (`.m4a`, `.aac`, `.mp3`, `.wav`, `.caf`) is limited to 32 MiB and must decode cleanly. See Scene weather, Sky Show, and capability overrides below. |
| `decorLights` | no | Lights the Scene hangs on its Room (Locus 2.0.0+ / protocol `1.7.1`): `{ "title", "path" }` with optional `yardViewIDs` and `localizations`. See [Decor Lights](#decor-lights-decorlights-app-171). |
| `droneShow` | no | Custom Night Sky Drone Show carried by the Scene (Locus 2.0.1+): `{ "title", "path" | "builtInShowID" }` with optional `id`, `placement`, `brightness`, `repeatMode`, `repeatIntervalMinutes`, `localizations`, and `soundtrack: { "path", "offsetSeconds", "gain" }`. `.ldsh` track `<= 12 MiB`; `.m4a` soundtrack `<= 16 MiB`. Requires `minimumAppVersion >= 2.0.1`. |
| `fireworks` | no | Inline Night Sky Fireworks script carried by the Scene (Locus 2.0.1+): `version` (`1`), `programID`, `revision`, `durationSeconds` (`1..1800`), `repeatMode` (`once`/`intermission`/`continuous`), `cues` (1–256 entries, `<= 1600` expanded shells), optional `title`, `localizedTitles`, `seed`, `defaultIntermissionSeconds`, `stage`, `palette`, and optional `soundtrack: { "path", "offsetSeconds" }` (`.m4a`, `<= 16 MiB`). Requires `minimumAppVersion >= 2.0.1`. See [Custom fireworks](#custom-fireworks-fireworks-locus-201). |

#### Custom fireworks (`fireworks`, Locus 2.0.1+)

A Scene can carry its own fireworks show as plain JSON in `scene.json`. No
compiler is needed. Turn it on in the same Scene by choosing the program
`"scene"`:

```json
"fireworks": {
  "version": 1,
  "programID": "winter-lake.v1",
  "revision": 1,
  "title": "Winter Lake",
  "seed": 20261224,
  "durationSeconds": 40,
  "repeatMode": "once",
  "palette": "classic",
  "stage": {"azimuthDegrees": 0, "elevationOffsetDegrees": 0},
  "cues": [
    {"id": "opening-wall", "atSeconds": 2.5, "kind": "volley", "form": "cometWall",
     "color": "gold", "colorShift": "silver", "count": 5, "spacingSeconds": 0.2, "spreadDegrees": 24},
    {"id": "first-flower", "atSeconds": 8, "kind": "shell", "form": "chrysanthemum",
     "caliber": "large", "color": "gold", "colorShift": "crimson", "pistil": "silver"},
    {"id": "sparkle-bed", "atSeconds": 14, "kind": "starmine", "form": "strobe",
     "count": 12, "spacingSeconds": 0.45, "spreadDegrees": 20},
    {"id": "finale", "atSeconds": 30, "kind": "shell", "form": "kamuro", "caliber": "giant"}
  ]
},
"overrides": {
  "viewAdjustments": {
    "capabilityOverrides": {"groups": {"fireworks": {
      "flags": {"enabled": true, "musicEnabled": true},
      "choices": {"program": "scene", "repeatMode": "interval"},
      "numbers": {"distance": 450, "repeatIntervalMinutes": 5, "sound": 0.75}
    }}}
  }
}
```

| Field | Required | Meaning |
|---|---:|---|
| `version` | yes | `1`. |
| `programID` | yes | Your name for the show: lowercase letters, digits, `.`, `_`, `-`; at most 96. |
| `revision` | yes | Integer from `1`. Raise it when you change the show. |
| `durationSeconds` | yes | `1...1800`. Every cue must burst inside it. |
| `cues` | yes | 1–256 cues, at most 1600 shells together. |
| `repeatMode` | yes | `once`, `intermission` or `continuous`. **Kept as information only.** Playback follows this group: `fireworks` (`choices.repeatMode`, `numbers.repeatIntervalMinutes`). |
| `defaultIntermissionSeconds` | no | `1...3600`. Also information only. |
| `title`, `localizedTitles` | no | Name shown to the visitor; the second maps language codes to names. |
| `seed` | no | Integer. The same seed gives the same scatter every time. |
| `palette` | no | Colours for cues that name none: `classic` (default; gold, crimson, sapphire, emerald, silver, violet), `gold` (gold, amber, silver) or `pastel` (peach, mint, sapphire, violet, silver). |
| `stage.azimuthDegrees` | no | `-180...180`. Direction of the show; `0` is straight ahead in the View, positive is right. Without it Locus finds open sky. `numbers.direction` in the group wins over it. |
| `stage.elevationOffsetDegrees` | no | `-45...15`. Moves the whole show up or down. It is added to `numbers.height`. |
| `stage.distanceMeters` | no | `12...1200`. Accepted but not used in playback. Set `numbers.distance` in the group. |
| `soundtrack` | no | `{ "path", "offsetSeconds" }`. An `.m4a` of at most 16 MiB and 30 minutes that plays with the show. `offsetSeconds` (`-60...60`): `3` skips the first 3 seconds of the track, `-3` starts it 3 seconds into the show. |

Each cue:

| Field | Required | Meaning |
|---|---:|---|
| `id` | yes | Unique in the show. Changing one cue never moves the sparks of another. |
| `atSeconds` | yes | When the first shell **bursts**, not when it is launched. Put it on the beat. Rockets rise for 2.1 s (small) to 3.9 s (giant) before that, so start the first cue a few seconds in. |
| `kind` | yes | `shell`: one planned shell. `volley`: `count` shells spread evenly from left to right. `starmine`: a fast dense run at random places in the spread, small unless you set `caliber`. `soloSequence`: single shells one after another; Locus picks each form (`form` is ignored). It also picks each size unless you set this field: `caliber`. |
| `form` | yes | The look, see below. |
| `caliber` | no | `small`, `medium`, `large`, `giant`. Bursts at about 125, 190, 285 and 385 m, and about 120, 185, 290 and 430 m wide. |
| `color`, `colorShift`, `pistil` | no | Main colour, second colour and centre: `gold`, `crimson`, `sapphire`, `emerald`, `silver`, `violet`, `peach`, `mint`, `amber`. |
| `count` | no | `1...120`, default `1`. |
| `spacingSeconds` | no | `0...120`. Time between shells of one cue. Default: `0.65`, in a starmine: `0.45`. The last shell must burst no later than half a second after `durationSeconds`. |
| `spreadDegrees` | no | `0...180`. Width of the cue. Default with one shell: `0`, with more: `16`. |
| `azimuthOffsetDegrees` | no | `-180...180`. Left or right of the stage. Locus keeps shells inside the open sky it found, at most 18 degrees to each side. |
| `elevationOffsetDegrees` | no | `-45...45`. Higher or lower than normal. |

| `form` | Look |
|---|---|
| `peony` | Round ball of points without tails. |
| `chrysanthemum` | Round ball with tails. `colorShift` changes the colour on the way out. |
| `kamuro` | Long golden rain that hangs and falls. |
| `willow` | The same shape in silver, slower. |
| `brocade` | Very fine dense gold crown; `colorShift` colours the tips. |
| `palm` | Thick arching branches with a bright rising trunk. |
| `ring` | Tilted ring around a round core (`pistil`). |
| `doubleRing` | Three layers in `color`, `colorShift` and `pistil`. |
| `crossette` | Comets fly out and each splits in four; the split uses `colorShift`. |
| `strobe` | A slow cloud of blinking glitter. |
| `senrin` | Many small flowers opening one after another. |
| `cometWall` | A wide curtain of tall rising comets. |
| `mineWall` | A low wall of fountains from the ground. It has no rise time. |

#### Scene weather, Sky Show, Eclipse, and capability overrides (Locus 2.0.0 / 2.0.1+)

Public `.locusplace` Scenes can opt into Locus 2.0.0's universal weather and built-in Sky Shows inside `overrides.viewAdjustments` (set `"minimumAppVersion": "2.0.0"` in `locusplace.json`; `"1.7.1"` is the protocol floor for `decorLights`). Starting in **Locus 2.0.1**, portable Scenes can also bundle a top-level `droneShow` (`.ldsh` + `.m4a`, selected with `showID: "scene"`) or inline `fireworks` script (`program: "scene"`) when `minimumAppVersion >= "2.0.1"`, and configure `eclipse` and `sunCycle` orbit/horizon overrides. Author only valid field values and coherent combinations: the packer and schema reject invalid known fields and simultaneous active rain and snow, even though the runtime may clamp out-of-range values or ignore unknown keys when decoding.

- **`viewAdjustments.rain`**: `level` (`"off"`, `"light"`, `"moderate"`, `"heavy"`, `"storm"`) or `snow` (`"off"`, `"light"`, `"moderate"`, `"heavy"`, `"blizzard"`; set at most one active), `soundStyle` (`"gentle"` default, `"glass"`, `"roof"`), `soundVolume` (`0..1`, factory default `0.25`), and `lightning` object (`enabled`, `frequency` `0..1`, `distanceKilometers` `0.5..5`, `flashBrightness` `0..1`; author only with active rain).
- **`viewAdjustments.droneShow`**: `enabled`, `showID` (`"living-earth"`, `"drone-fireworks"`, or `"scene"` when top-level `droneShow` is bundled in Locus 2.0.1+), `placement` object (`azimuthDegrees` `-180..180`, `headingDegrees` `-180..180`, `distanceMeters` `40..600`, `altitudeOffsetMeters` `-40..80`, `stageMode` `"sky"` or `"courtyard"`, optional `anchorMeters` `[x, y, z]` in `-600..600` and `worldScale` `0.1..8.0`), `brightness` `0.25..1.5`, `repeatMode` (`"once"`, `"loop"`, `"interval"`), `repeatIntervalMinutes` `1..60`, and `musicEnabled`.
- **`viewAdjustments` night-sky fields (`nightSky` is not a group)**: top-level overrides (`realSkyEnabled`, `realSkyLatitudeDegrees`, `realSkyLongitudeDegrees`, `realSkyPlaceID`, `realSkyTimeOffsetHours`, `starBrightnessOverride`, `starAzimuthOverride`, `milkyWayStyleOverride` `"realistic"`/`"vivid"`, `milkyWayBrightnessOverride`, `moon*Override`, `aurora*Override`) pair with separate capability groups below.
- **`viewAdjustments.capabilityOverrides.groups`** (optional `numbers`, `flags`, `colors`, `choices` maps):
  - `eclipse` (Locus 2.0.1+, compatible 24-hour `sunPath` Views for solar/lunar eclipses and terrestrial procedural night-sky Views for lunar eclipses): `choices` `kind` (`"solar"`, `"lunar"`), `playbackMode` (`"cinematic"` default, `"realTime"`); `flags` `isPlaying` (default `true`; runtime-saved `isFinished`, `weatherOverridden`); `numbers` `timelineVersion` (`1` or `2`, default `2` Eclipse Day), `progress` (`0..1`), `durationSeconds` (`30..600`, default `180`), `anchorHour` (`0..24`), `trajectoryTiltDegrees` (`-45..45`), `solarRadiusRatio` (`1.03..1.05`, solar), `danjon` (`0..4`, lunar; plus runtime-saved alignment/clock fields `eventDayOffset`, `savedWorldHour`, `resolvedSolarHour`, `resolvedSolarElevationDegrees`, `resolvedMoonAzimuthDegrees`, `resolvedMoonElevationDegrees`, `visualSkyBiasHours`).
  - `cloudSea`: `flags` `visible`, `enabled` (`baseDeck` is deprecated and ignored by the viewer); `numbers` `altitude` (`-250..250`), `coverage` (`0..1`), `opacity` (`0.2..1.0`), `horizonReach` (`1.5..15.0`), `detail` (`0.4..1.5`), `wind` (`0..40`), `direction` (`-360..360`).
  - `mist`: `flags` `enabled`; `numbers` `density` (`0..1`), `startDistance` (`0..1000`), `heightFalloff` (`1..2000`), `sunScattering` (`0..1`).
  - `skyBody`: `choices` `mode` (`"off"`, `"moon"`, `"blackHole"`, `"planet"`), `planetID`; `numbers` `azimuth` (`-180..180`), `elevation` (`-20..85`), `size` (`3..28`), `brightness` (`0.25..2`), `flowSpeed` (`0.25..3`), `doppler` (`0..1`), `glow` (`0..2`), `flares` (`0..2`), `roll` (`-180..180`), `driftSpeed` (`0..0.25`), `rotationSpeed` (`0..4`), `sunAzimuth` (`-180..180`), `sunElevation` (`-60..60`).
  - `fireworks`: `flags` `enabled`, `musicEnabled`; `choices` `program` (`"golden-cascade"`, `"quiet-evening"`, or `"scene"` when top-level `fireworks` is bundled in Locus 2.0.1+), `repeatMode` (`"once"`, `"loop"`, `"interval"`); `numbers` `sound` (`0..1`), `distance` (`12..1200`), `repeatIntervalMinutes` (`1..60`), `intervalScale` (`0.25..4`), `brightness` (`0.25..1`), `direction` (`-180..180`), `height` (`-45..15`).
  - `meteors`: `flags` `enabled`; `numbers` `interval` (`1..60` minutes), `brightness` (`0.25..2`).
  - `sunCycle`: `flags` `automatic`, `disc`; `choices` `horizon` (`"terrainRidge"` default or `"seaLevel"`, Locus 2.0.1+); `numbers` `duration` (`60..86400`), `hour` (`0..24`), `latitude` (`-90..90`, Locus 2.0.1+ solar orbit latitude, default `25`), `season` (`0..360`, Locus 2.0.1+ ecliptic longitude where `0` = March equinox, `90` = June solstice, default `60`), `elevation` (`10..85`, legacy peak noon altitude of the sine arc), `direction` (`-180..180`, horizontal azimuth offset rotating the solar arc independently of the panorama), `sunElevation` (`-18..85`, pins the geometric altitude of the sun disc, directional sunlight, shadows, and sky sun position while `hour` and time scrubbing still sweep azimuth horizontally—enabling constant-altitude horizontal sun motion or lifting a sunrise disc above a tall ridge), `dayPhaseElevation` (`-18..60`, decouples atmospheric sky tint, golden-hour warmth, lighting phase, and star visibility from `sunElevation`), `goldenHour` (`0..2`, extra low-sun warmth boost), `haze` (`0..1`), `skyExposure` (`0.25..4`), `night` (`0..1000`), `discSize` (`0.001..5`), `discIntensity` (`0..20`); `colors` `discColor` (`[r, g, b]` in `0..1`).
  - Also `stars`, `twilight`, `moon`, `aurora`, `aurora-band/0..3`, `shore`, `clouds`, `water/<regionID>`, `flowingWater/<index>`, `fireflies/<volumeID>`, `pointLights`, `breeze`, `celestial`, `orbit`, `blackHole`, `animation/<id>`, `interactive/<id>`.

Rain and cloud-sea Scene `viewAdjustments`:

```json
{
  "rain": {
    "level": "heavy",
    "soundStyle": "glass",
    "soundVolume": 0.65,
    "lightning": { "enabled": true, "frequency": 0.45, "distanceKilometers": 2.2, "flashBrightness": 0.7 }
  },
  "capabilityOverrides": {
    "groups": {
      "cloudSea": { "numbers": { "altitude": -18.0, "horizonReach": 10.0, "coverage": 0.85 } }
    }
  }
}
```

Clear-night Sky Show Scene `viewAdjustments`:

```json
{
  "rain": {
    "level": "off",
    "snow": "off"
  },
  "droneShow": {
    "enabled": true,
    "showID": "living-earth",
    "placement": {
      "azimuthDegrees": 0,
      "headingDegrees": 0,
      "distanceMeters": 312,
      "altitudeOffsetMeters": 30,
      "stageMode": "sky"
    },
    "brightness": 1.0,
    "repeatMode": "loop",
    "musicEnabled": false
  },
  "capabilityOverrides": {
    "groups": {
      "fireworks": {
        "flags": {
          "enabled": true
        },
        "choices": {
          "program": "quiet-evening",
          "repeatMode": "interval"
        },
        "numbers": {
          "repeatIntervalMinutes": 10,
          "distance": 450
        }
      },
      "meteors": {
        "flags": {
          "enabled": true
        },
        "numbers": {
          "interval": 4,
          "brightness": 1.2
        }
      }
    }
  }
}
```

Ridge sunrise / constant-altitude golden-hour Scene `viewAdjustments` (lifts the sun disc to `9.2°` above a mountain ridge, keeps atmospheric sky and lighting at a `1.8°` sunrise phase, and sweeps azimuth horizontally if the visitor scrubs time):

```json
{
  "sunlightTemperatureKelvinOverride": 2350,
  "sunlightIlluminanceLuxOverride": 6200,
  "capabilityOverrides": {
    "groups": {
      "sunCycle": {
        "numbers": {
          "direction": 100.5,
          "sunElevation": 9.2,
          "dayPhaseElevation": 1.8,
          "goldenHour": 1.35,
          "haze": 0.48,
          "discSize": 2.6,
          "discIntensity": 2.2
        }
      }
    }
  }
}
```

See [`examples/locusplace/weather-show-scene/`](../examples/locusplace/README.md) for a complete editable two-Scene example.

### Decor Lights (`decorLights`, App 1.7.1+)

A Scene can hang its own lights on its Room: light strings, icicle lights, lit
trees, and wireframe figures made of bulbs. The lights are one binary track
beside `scene.json`; every bulb has a place in the Room, a size and a looping
light timeline, and nothing moves.

```json
"decorLights": {
  "title": "Lanterns",
  "path": "lights.ldec",
  "yardViewIDs": ["destination.snowy-pine-valley"],
  "localizations": { "zh-Hans": "灯笼" }
}
```

| Field | Required | Meaning and validation |
|---|---:|---|
| `title` | yes | What the lights are called on their switch, at most 80 characters. |
| `path` | yes | Package-relative `.ldec` track, at most 4 MiB, drawn on the Scene's `roomID`. |
| `yardViewIDs` | no | 1–16 distinct View IDs whose ground the yard bulbs stand on. Absent: the Scene's own `viewID`. |
| `localizations` | no | Language-keyed titles, at most 32. |

Rules:

- The Scene must name a `roomID`, and the package's `minimumAppVersion` must be
  `1.7.1` or later. The track names its Room (see `roomKey` below); a track
  drawn on another Room is refused.
- Positions are metres in the Room model's own space, the frame its
  `scene.usdz` is authored in (Y up). The lights are hidden by Room geometry in
  front of them and are drawn in Virtual Space only.
- A bulb flagged **yard** stands on ground outside the Room, which belongs to
  the View. It is drawn only while the visitor's View is one of `yardViewIDs`;
  the bulbs on the house stay with any View.
- With a View that has a day cycle the lights come on at dusk (off with the sun
  3° above the horizon, full at 3° below). With any other View they are on
  whenever their switch is on. The visitor turns them off under **Room Lights**
  or from the **Active** card.
- With Animated View off or Reduce Motion on, the lights hold the loop's first
  frame, so every bulb should be lit at tick 0.

#### Compiling a layout (`decor_lights.py`)

A track can be written byte by byte from the layout below, or compiled from a
**layout**: a JSON file that names strings, icicles, trees and figures by
their hanging points.

```sh
python3 tools/decor_lights.py build layout.json -o lights.ldec
python3 tools/decor_lights.py inspect lights.ldec --room space.atrium-loft
python3 tools/decor_lights.py preview layout.json -o preview.png --eye=0,1.9,15.5 --target=0,3,0
```

`build` and `inspect` use the standard library only; `preview` draws a rough
night view of the bulbs and needs numpy and Pillow. A complete editable Scene
with a layout is in
[`examples/locusplace/decor-lights-scene/`](../examples/locusplace/README.md).

```json
{
  "roomID": "space.atrium-loft",
  "loopSeconds": 24,
  "elements": [
    {"id": "roofline", "kind": "string", "bulb": "large", "palette": "classic", "spacing": 0.2,
     "points": [[-6.2, 6.36, 4.5], [6.5, 6.36, 4.5]]},
    {"id": "yard-star", "kind": "figure", "figure": "star", "position": [0, 0.24, 6.7], "yard": true}
  ]
}
```

`roomID` is the Room the points are measured in; `loopSeconds` (default 24, range
4 to 120) is the loop every animation closes on. Each element has a `kind` and
may carry:

| Field | Meaning |
|---|---|
| `id` | A name of your own; it also seeds the element's random twinkles. |
| `bulb` | `mini` (1.0 cm half-size), `standard` (1.6 cm), `large` (2.8 cm), `globe` (3.6 cm), or a half-size in metres from 0.004 to 0.08. Each kind has a default. |
| `palette` | A palette name (`warm`, `cool`, `ice`, `classic`, `redgreen`, `redwhite`, `gold`, `candy`), a colour name (`warm`, `candle`, `cool`, `white`, `red`, `green`, `blue`, `amber`, `pink`, `gold`, `orange`, `ice`), or a list of colour names and `[r, g, b]` sRGB triples used in turn. |
| `intensity` | Brightness, 0 to 2 (default about 1). |
| `anim` | How the bulbs change over the loop; see below. Default: steady, or a gentle twinkle for icicles, curtains, foliage and tree ornaments. |
| `yard` | `true` for a piece that stands on the ground outside the Room: shown only with the Scene's `yardViewIDs`. |
| `disabled` | `true` leaves the element out. |

| `kind` | Fields | What it draws |
|---|---|---|
| `string` | `points` (two or more), `spacing` (default 0.14 m), `closed`, `sag` (metres a span hangs), `swagEvery` (metres between hooks), `colorRun` | A light string along a path. |
| `zigzag` | `railA`, `railB` (two points each), `crossings` (default 6), `sag`, `spacing` | A string laced back and forth between two rails, as over a terrace. |
| `icicles` | `points`, `spacing` (0.09), `lengths` (metres, used in turn), `dropSpacing` (0.04) | Short drops hanging from a line. |
| `curtain` | `points`, `drop` (metres), `spacing` (0.16), `dropSpacing` (0.12) | Equal drops: a light curtain. |
| `wrap` | `from`, `to`, `radius`, `turns` (6), `spacing` | A helix round a trunk, post or column. |
| `tree` | `base`, `height`, `radius`, `turns`, `ornaments` (a palette), `ornamentCount`, `ornamentBulb`, `star` (default true), `starSize`, `starYawDegrees` | A spiral cone of fairy lights with ornaments and a star. |
| `canopy` | `center`, `radii` (x, y, z), `count` (160), `fill` (0 to 1) | Fairy lights scattered through foliage. |
| `figure` | `figure` (`reindeer`, `sleigh`, `snowman`, `gift`, `candy_cane`, `star`, `snowflake`), `position` (its foot), `scale`, `yawDegrees`, `depth`, `colors` (rename a figure's colours) | A wireframe figure of bulbs, facing +Z at yaw 0. |

`anim.kind` is one of `steady`; `twinkle` (`perMinute`, `low`: brief dips);
`sparkle` (`perMinute`, `high`: brief flashes); `breathe` (`period` seconds,
`low`, `phase` 0 to 1); `alternate` (`groups`, `period`, `low`: colour groups
take turns); `chase` (`waves`, `period`, `low`, `reverse`: a band of light
runs along the string). Keep `low` above 0 so that every bulb is lit at the
start of the loop, which is the frame Reduce Motion holds.

A layout may hold at most 12,000 bulbs. Take the points from the Room's own
geometry. The lights are hidden by the Room in front of them, so a figure
standing inside a chair is cut by it.

For the three built-in Rooms, measured from their models (front is +Z; the
yard heights hold beside the Room with Snowy Pine Valley, whose snow lies level
there for about 1.5 m):

| Room | Roofline | Floor | Yard ground |
|---|---|---|---|
| `space.atrium-loft` | y 6.36, x −6.2 to 6.5, z −4.5 to 4.5; front eave underside y 6.21 | y 0.32 | y 0.24 at z 6.65 |
| `space.courtyard-gallery` | high roof y 6.36, x −0.65 to 6.75, z −5.06 to 5.0; low roof y 3.3, x −6.58 to −1.86, z −4.7 to 4.87 | y 0.33 | y 0.24 at z 6.4 |
| `space.horizon-atelier` | y 3.58, x −6.0 to 6.31, z −3.91 to 3.07; front canopy y 3.39, x 0.88 to 6.25, out to z 5.03 | deck y 0.34 | y 0.22 at z 7.35 |

#### Track format (`LDEC` v1, little-endian)

Header, 56 bytes:

| Bytes | Field |
|---|---|
| 0..4 | magic `LDEC` |
| 4..6 | version (uint16 = 1) |
| 6..8 | flags (uint16 = 0) |
| 8..12 | bulbCount (uint32, 1...20000) |
| 12..16 | lightKeyCount (uint32) |
| 16..20 | loopTicks (uint32, > 0) |
| 20..22 | ticksPerSecond (uint16, > 0) |
| 22..24 | reserved (0) |
| 24..28 | roomKey (uint32): FNV-1a 32 of the Room ID's UTF-8 bytes (offset basis `0x811C9DC5`, prime `0x01000193`) |
| 28..40 | boundsMin (float32 × 3): the smallest bulb position on each axis |
| 40..52 | boundsMax (float32 × 3) |
| 52..56 | reserved (0) |

Then `bulbCount` bulbs of 24 bytes each: position (float32 × 3, within 200 m of
the Room's origin), halfSizeMeters (float32, the bulb with its glow, 0.004 to
0.08; 0.010 reads as a fairy light, 0.016 as a string bulb, 0.028 as a roofline
bulb), lightKeyOffset (uint32, an index into the key table), lightKeyCount
(uint16, at least 1), flags (uint16; bit 0 = yard).

Then `lightKeyCount` light keys of 8 bytes each: tick (uint32, in order within
a bulb and at most `loopTicks`), sRGB red, green, blue (uint8 × 3), and one
byte whose bit 7 means "fade linearly to the next key" (otherwise the colour
holds until the next key) and whose low 7 bits are the intensity (value / 63.5,
so 0 to 2). A bulb with one key is steady. Give a bulb's first and last keys
the same colour and intensity so the loop has no jump.

The file is exactly `56 + 24 × bulbCount + 8 × lightKeyCount` bytes.
`validate_locusplace.py` reads every byte with `decor_lights_track.py` and
refuses a track that breaks any rule above, including bounds that do not
enclose every bulb.
`decor_lights.py inspect` runs the same reader on a track alone.

## Files and URL acquisition

From **Places › Imports**, Locus accepts a 360° image (JPG, PNG, or HEIC from
Photos, Files, or a public HTTPS URL) or any `.locusplace` / `.zip` archive
(View, Room, Scene, or combined package) through a single unified import card
and routes automatically from archive bytes and manifests. Existing flat View
and Room ZIPs remain accepted as compatibility inputs. A malformed archive that
contains `locusplace.json` is rejected as an invalid complete package; it never
falls back to the flat parser.
URL imports reject
credentials, fragments, localhost, `.local`, and non-public DNS results. A
hostname is resolved once per request, every
answer must be public, and the TLS socket connects to that exact numeric IP
while authenticating the original hostname. Every redirect repeats this
resolution-and-pinning step before a new connection, at most five redirects
are followed, and both declared and streamed download sizes are bounded.

Validation and catalog resolution finish in a private same-volume staging
directory. A library-wide advisory lock serializes inventory, quota checks,
and commit. First installs use exclusive atomic rename; updates use an atomic
directory swap. Any failure removes staging and leaves the installed package
untouched.

## Package validation and examples

The commands below maintain the complete Package-v2 envelope used by publication
and feature-complete imports. The legacy flat tools remain documented in
[`locus-asset-format.md`](locus-asset-format/).

Validate either filename without installing:

```sh
python3 tools/validate_locusplace.py --current-app-version 1.4.4 MyPlace.locusplace
python3 tools/validate_locusplace.py --current-app-version 1.4.4 MyPlace.zip
python3 tools/validate_locusplace.py --current-app-version 1.4.4 --json MyPlace.locusplace
```

The Python code uses the standard library, macOS ImageIO through `/usr/bin/sips`,
and the USD tools `usdchecker` and `usdcat` (installed with Xcode/Command Line
Tools). ImageIO performs a complete pixel decode after structural JPEG or PNG
validation; EXR validation is limited to textures inside USDZ, and the USD
tools load, flatten, and measure the actual Room stage.
It exits nonzero on failure and performs archive, integrity, Package-v2,
provenance, image/EXR, and USDZ checks.
The visionOS importer remains authoritative for installation and cross-catalog
resolution.

For a Room delivery, also run the macOS Room checker after the final pack. It
adds Room-binding and entry-risk checks and produces seat-render evidence; pass
an explicit empty output directory and inspect the resulting contact sheet:

```sh
python3 tools/check_room.py --current-app-version 1.4.4 \
  --renders /absolute/path/to/room-renders MyRoom.locusplace
```

This check is required for the public Room workflow. Its render evidence does
not replace Apple Vision Pro checks for physical comfort, tracking, real-world
alignment, or device appearance.

Pack an editable directory into an ordinary ZIP, recomputing every integrity
record and refusing to publish unless this validator accepts the result:

```sh
python3 tools/pack_locusplace.py --current-app-version 1.4.4 MyEditablePlace MyPlace.zip
```

Generate real View-only, Room-only, combined, and Scene-only example archives
into a temporary or ignored directory, then validate them:

```sh
python3 examples/locusplace/build_examples.py /tmp/locusplace-examples
for package in /tmp/locusplace-examples/*.locusplace; do
  python3 tools/validate_locusplace.py --current-app-version 2.0.0 "$package"
done

# Build and validate the Decor Lights Scene example (Locus 2.0.0+ / protocol 1.7.1)
cp -R examples/locusplace/decor-lights-scene/src /tmp/lantern-night
python3 tools/decor_lights.py build examples/locusplace/decor-lights-scene/layout.json \
  -o /tmp/lantern-night/catalog/scenes/scene.example-lantern-night/lights.ldec
python3 tools/pack_locusplace.py --current-app-version 2.0.0 /tmp/lantern-night /tmp/lantern-night.locusplace
python3 tools/validate_locusplace.py --current-app-version 2.0.0 /tmp/lantern-night.locusplace

# Pack and validate the Weather & Sky Show Scene example (Locus 2.0.0+)
python3 tools/pack_locusplace.py --current-app-version 2.0.0 \
  examples/locusplace/weather-show-scene/src /tmp/weather-show-scene.locusplace
python3 tools/validate_locusplace.py --current-app-version 2.0.0 /tmp/weather-show-scene.locusplace
```

The examples are generated from source without downloading private assets or
calling a paid service. The builder and expected layouts are documented in
[the example README](../examples/locusplace/README.md).

### Worked examples from the Gallery

`tools/sample_index.py --find <field>` lists the published samples that use a
manifest field, and `--get <id>` downloads, checks and unpacks one. The same
data is at
[`https://enterlocus.com/data/sample-index.json`](https://enterlocus.com/data/sample-index.json):
`samples` holds the download records of Rooms, Views and Scenes, and `fields`
maps each field to the samples that use it. Most Gallery Scenes can be
downloaded too.

Free Rooms and selected free Views are published as worked examples. Their
machine-readable list is
[`https://enterlocus.com/data/place-examples.json`](https://enterlocus.com/data/place-examples.json).

Each record has these fields: `packageID`, `kind`, `title`, `features`,
`license`, `package`, `source`. The package and the optional source each list
`url`, `byteCount`, `sha256`.

A record may also have an `upcoming` revision that needs a Locus version that
is not public yet. It has the same fields as the main entry plus `appVersion`,
the release it needs. Use the main package with the current public App;
check an upcoming package with the tools published for its release.

The package is the exact Package v2 archive that Locus installs. Validate it
with `tools/validate_locusplace.py`, then unpack it to read real manifests. A
source bundle is a ZIP with the Blender file, its textures and related source
files. The [Gallery examples](../gallery/?examples) show the same downloads.

Study and change the downloads, and use them as templates, by hand or with an
AI assistant, for your own Rooms and Views; what you make may be used anywhere,
including commercially. Do not use an example's assets as they are or with only
small changes in a commercial product or service, and do not re-upload the
original files. Atrium Loft, Courtyard Gallery and Horizon Atelier use CC BY
4.0; the others use the
[Locus Example License](../asset-rights/#example-license).
