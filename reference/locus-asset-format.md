# Public Locus Package v2 and compatibility ZIP formats

## Complete Package v2 — canonical import format

Locus 1.2.1 and later accepts a complete Package v2 ZIP from Files or a direct
public HTTPS URL through both **Import a View** and **Import a Room**. Use an
ordinary `.zip` filename for normal public delivery. Locus accepts the same ZIP
bytes with a `.zip` or `.locusplace` filename.

The ZIP root directly contains `locusplace.json` and `catalog/`; do not wrap
them in another directory:

```text
complete-place.zip
|-- locusplace.json
`-- catalog/
    |-- destinations/<destination-id>/destination.json
    |-- spaces/<space-id>/space.json
    `-- experiences/<experience-id>/experience.json   optional
```

Each declared View, Room, or Experience keeps its other assets beside its
manifest under the same content-ID directory. These `catalog/destinations/`,
`catalog/spaces/`, and optional `catalog/experiences/` paths are required
Package v2 structure, not forbidden nested files. Import a Package v2 ZIP from
the View entrypoint when it contains a requested View, or from the Room
entrypoint when it contains a requested Room. A package may bundle supported
Experiences that compose its requested content.

Complete Package v2 preserves its authored stable IDs. `locusplace.json`
declares the stable `packageID`, `contentVersion`, `minimumAppVersion`, content
IDs, every payload file with its byte count and lowercase SHA-256, and the
overall `contentHash`. Reimporting the same package and content is idempotent.
Changed bytes for the same `packageID` require a strictly newer
`contentVersion`, and an update cannot replace the package's declared set of
View, Room, or Experience IDs.

Supported complete packages preserve View media and masks, View and Room
sound, Room animations, video surfaces, illuminated surfaces, particle effects,
baked light layers, seat groups, Room TVs (Locus 1.4.9 or later), Room
interactive states (Locus 1.5.1 or later), localized display text, provenance, and
supported Experiences. They must pass manifest and file-inventory agreement,
hashes, safe canonical paths, archive and decoded-resource limits, declared
capabilities, and `minimumAppVersion`. If `locusplace.json` is present but the
complete package is malformed, Locus rejects it; it does not reinterpret or
fall back to the flat compatibility format.

Free Rooms and selected free Views are also published as downloadable
[worked examples](locusplace-format/#worked-examples-from-the-gallery), some
with their Blender source, for studying how these fields are used.

### One pure-data capability contract

Package v2 describes data, never executable code. Its JSON may select typed
images, audio, video, USD/USDZ scenes, and renderer parameters implemented by
the installed Locus binary. A package cannot carry scripts, plugins, dynamic
libraries, or executable extensions. Safe paths, hashes, exact inventory and
reference closure, structural decoding, resource budgets, and
`minimumAppVersion` are enforced before an import is committed.

Within the same Locus binary, a runtime-consumed Room or View field that passes
that common validation has the same content meaning whether it is bundled with
the app, downloaded from the Locus Library, or installed from a complete public
Package v2 ZIP. Source may still control entitlement, whether custom import is
allowed, update authority, storage and removal policy, and UI labels. It does
not unlock a different content schema or renderer feature set.

This is also the compatibility rule for future Room and View capabilities: add
the typed field, its referenced assets and type/budget/structure rules, the
runtime consumer, and an app-version floor to the common Package v2 contract.
Do not add the field to a separate public-import allowlist. A reserved or
retired field with no runtime consumer can still be rejected because that Locus
binary cannot use it—not because the ZIP came from outside the app.

### Localized display text

A Destination, Space, or Experience manifest may include a `localizations`
object keyed by a canonical language tag: a lowercase two- or three-letter
language code, optionally followed by a title-cased script and/or uppercase
region, such as `en`, `zh-Hans`, or `pt-BR`. It translates visitor-facing
metadata only; stable IDs, provenance, and the original `title` and `caption`
remain part of the manifest.

```json
"localizations": {
  "fr": {
    "title": "Rivage tranquille",
    "caption": "Une baie calme au coucher du soleil."
  },
  "en": {
    "searchTerms": ["quiet", "bay", "sunset"],
    "libraryCaption": "A quiet bay at sunset."
  }
}
```

Each language entry may provide non-empty `title`, `caption`, and
`libraryCaption` strings; `searchTerms` arrays; and translated name maps
for existing IDs: `seatTitles`, `seatGroupTitles`, `soundTitles`,
`mediaTitles`, `lightTitles`, `animationTitles`, `videoTitles`,
`particleTitles`, `tvTitles` (Room TVs, Locus 1.4.9 or later), and
`interactiveTitles` (Room interactive states, Locus 1.5.1 or later, keyed by
`<controlID>` and `<controlID>.<stateID>`). All fields are optional, so missing
fields fall back to the
manifest's original text one field at a time. `libraryCaption` and
`searchTerms` are Library-facing metadata; they do not replace the manifest
caption or inject search terms into another language. A package supports at
most 32 languages; title and label text are at most 200 characters, captions
10,000, Library captions 500, and there are at most 64 search terms of 200
characters and 256 entries in each label map.

Complete packages carry the final translations, so an imported package works
offline and cannot be changed by editing a separate catalog after it has been
built. Flat `view.json` and `space.json` compatibility imports can also carry
this object with a supporting Locus 1.3.1-or-later build; an older flat reader
rejects unknown metadata. Optional localizations add no Package v2 capability
or minimum-app-version floor.

### Complete View source and midground data (Locus 1.2.1)

A complete `destination.json` may include `sourceImage` and `midground` in
addition to its panorama, thumbnail, environment, media, sound, and provenance
data. `sourceImage` is an optional package-relative JPEG or PNG kept with the
View as its source/audit image. It is decoded and counted against the same image
budgets as other packaged images; it is not an executable authoring file.

`midground` adds View-owned 3D scenery and/or renderer-owned water between a
Room and the panorama. It is supported in both Virtual Space and Room Portal,
and has the same contract for bundled, Library, and complete imported packages.
Any package that declares `midground` must set
`minimumAppVersion` to `1.2.1` or later.

```json
{
  "sourceImage": "original.jpg",
  "midground": {
    "path": "midground.usdz",
    "transform": {
      "translationMeters": [0, 0, 0],
      "orientationXYZW": [0, 0, 0, 1],
      "scale": [1, 1, 1]
    },
    "terrainEntities": ["Terrain"],
    "water": {
      "levelMeters": -1.2,
      "mask": "water-mask.png",
      "normalMap": "water-normal.png"
    }
  }
}
```

A `midground` object must contain `path`, `water`, or both:

- `path` is a package-relative USDZ. It is placed at the Room floor under the
  Room's first seat and may use `transform` to correct authoring coordinates.
  The USDZ must pass the same archive-member allowlist, structural inspection,
  model, and texture budgets as other imported runtime models.
- `terrainEntities` is an optional, unique, non-empty list of model-unit names
  and is valid only with `path`. Locus lowers those ground units under the
  Room footprint and hides intersecting non-ground units so scenery does not
  clip through the Room.
- `windSway` is optional and valid only with `path`. It authors a rigid tilt,
  about each matched prop's own origin, for midground props (never a unit
  named in `terrainEntities`) so a plant appears to bend from its grounded
  base. `entities` is a non-empty, unique list of name *prefixes*: every
  midground unit whose own name starts with one of them sways. `amplitudeDegrees`
  (peak tilt from rest) is finite within `0...15`. `periodSeconds` (seconds
  per full sway cycle) is finite within `0.5...30`. The optional
  `directionDegrees` (azimuth the wind comes from, same convention as
  `water.waveDirectionDegrees`) is finite within `-360...360` and defaults to
  `0`; plants tilt downwind. Locus 1.4 adds an optional traveling-wind
  `wavelengthMeters`; see [Smaller additions](#smaller-additions).
- `water.levelMeters` is required and must be finite from `-20` through `0`.
  `water.mask` is a package-relative grayscale 2:1 PNG in the panorama's
  equirectangular coordinates. `water.normalMap` is a package-relative RGB or
  RGBA PNG. The surface controls below are optional and range-checked.
- `water.waves` may name a PNG normal atlas plus `frames` (`2...512`),
  `columns` (`1...64`), `loopSeconds` (`1...120`), and `tileMeters`
  (`0.5...50`). The atlas dimensions must fit the declared square frames.
- `water.shore` may name a top-down `bedAlbedo` JPEG/PNG, 8-bit grayscale
  `bedHeight` PNG, RGB/RGBA `detail` PNG, optional 8-bit RGB `field` PNG, and
  optional 8-bit grayscale `sunVisibility` PNG, together with their bounded
  extent, height range, clarity, swash, foam, caustics, and beach-slope
  parameters. `sunVisibility` marks where the shore's own terrain, rocks, or
  trees shadow the bed — `255` is fully sunlit, lower values are shadowed —
  so caustics and the direct-sun share of the bed's lighting fade out where
  it is low; omitting it means fully sunlit everywhere. It shares
  `bedHeight`'s extent and orientation by authoring convention, but Locus
  checks only that it is an 8-bit grayscale PNG, not that its pixel
  dimensions match `bedHeight`. See the shore table below.
- `water.surf` adds real-time shallow-water surf breaking on top of `shore`,
  and is valid only when `water.shore` is also present. `preset` is one of
  `calm-lake`, `lake-swell`, or `ocean-surf`. Optional `strength` (amplitude
  multiplier on incident waves) is `0...2`; optional `tideMeters` is
  `-0.5...0.5`. `originMeters` is a required `[x, z]` landward center point
  of the solver domain, each component finite within `±200` meters, in the
  same View-local frame as `shore.extentMeters`. `shoreNormalDegrees` is the
  required offshore direction, finite within `-360...360`, using the same
  formula as `waveDirectionDegrees`. `crossShoreMeters` and
  `alongShoreMeters` are both required and finite within `2...100` meters.
  Optional `cellMeters` defaults to `0.25` and must be finite within
  `0.05...1.0`; the resulting solver grid (`crossShoreMeters` and
  `alongShoreMeters`, each divided by `cellMeters` and rounded up) must be at
  least 4 and at most 256 cells on each axis.

Optional `midground.water` surface controls:

| Field | Range | Default | Effect |
| --- | --- | --- | --- |
| `tileMeters` | `0.25...100` | `5` | Size of one normal-map tile on the water. Larger looks calmer and farther away. |
| `color` | three values `0...1` | `[0.02, 0.05, 0.06]` | Linear RGB of the water seen straight down, before reflection. |
| `normalStrength` | `0...4` | `0.35` | How strongly ripples bend the reflection. |
| `waveSpeed` | `0...10` | `1` | Speed of the moving normal map. |
| `waveDirectionDegrees` | `-360...360` | `0` | Direction the waves come from. `0` is straight ahead, so they travel toward the visitor. |
| `reflectionBlur` | `0...8` | `1.5` | Higher is a softer reflection. |
| `sunGlint` | `0...20` | `1` | Strength of the sun's glitter. `0` turns it off. |
| `fadeStartMeters` | `1...5000` | `45` | Distance where fine ripples start to soften. |
| `fadeEndMeters` | `1...5000` | `75` | Distance where they have fully softened. Greater than `fadeStartMeters`. |

The two fade distances change only fine detail. They do not end the water: it
always reaches the edge of the white area in `mask`.

`midground.water.shore` lets shallow water show its bed. It needs a top-down
picture of the shore in the same frame as `midground.path`; the top of the
image is `-Z` and its left is `-X`.

| Field | Required | Range and meaning |
| --- | --- | --- |
| `bedAlbedo` | yes | JPEG or PNG colour of the bed from above. |
| `bedHeight` | yes | 8-bit grayscale PNG. `0` means no ground there; `1...255` maps evenly onto `heightRangeMeters`. |
| `detail` | yes | Tileable PNG. Red is the caustics pattern, green is foam noise. |
| `extentMeters` | yes | `[minX, minZ, maxX, maxZ]` covered by the images, each within `±200`. |
| `heightRangeMeters` | yes | `[low, high]` for `bedHeight`, each within `±50`. |
| `clarity` | no | `0...20`, default `1.3`. Higher lets the visitor see deeper. |
| `swashAmplitudeMeters` | no | `0...0.5`, default `0.04`. How far the waterline runs up the beach. |
| `swashPeriodSeconds` | no | `0.5...60`, default `5.5`. Time for one run-up and return. |
| `foam` | no | `0...4`, default `1`. |
| `caustics` | no | `0...4`, default `0.9`. Contrast of the moving light on the bed, not its brightness. |
| `beachSlope` | no | `0.02...1`, default `0.15`. Tangent of the beach angle; sets swash timing and foam width. |
| `field` | no | 8-bit RGB PNG. Red is height above the still waterline, `-0.3...0.3` m; green and blue are cosine and sine of the wave phase. With it the waterline itself moves instead of the whole plane. |
| `sunVisibility` | no | 8-bit grayscale PNG. `255` is sunlit; lower is shaded by terrain, rocks or trees. |

A complete `midground.water` with a shore and breaking waves:

```json
"midground": {
  "path": "midground.usdz",
  "terrainEntities": ["Terrain"],
  "water": {
    "levelMeters": -1.2,
    "mask": "water-mask.png",
    "normalMap": "water-normal.png",
    "tileMeters": 6, "normalStrength": 0.35, "waveSpeed": 1,
    "waveDirectionDegrees": 0, "reflectionBlur": 1.5, "sunGlint": 1,
    "fadeStartMeters": 45, "fadeEndMeters": 90,
    "waves": {"atlas": "wave-atlas.png", "frames": 64, "columns": 8, "loopSeconds": 8, "tileMeters": 4},
    "shore": {
      "bedAlbedo": "bed-color.jpg", "bedHeight": "bed-height.png", "detail": "shore-detail.png",
      "extentMeters": [-40, -60, 40, 20], "heightRangeMeters": [-4, 1.5],
      "clarity": 1.3, "swashAmplitudeMeters": 0.04, "swashPeriodSeconds": 5.5, "foam": 1
    },
    "surf": {
      "preset": "lake-swell", "originMeters": [0, -6], "shoreNormalDegrees": 180,
      "crossShoreMeters": 24, "alongShoreMeters": 40, "strength": 1
    }
  }
}
```

The currently reserved or retired Destination fields `depthLayers`, `splat`,
and legacy `audio` remain unsupported in complete public imports because this
binary has no active runtime consumer for them. Use `sound`, not `audio`, for
current View audio.

### Locus 1.3.0 View effects and orbital profiles

The fields in this section belong in a complete Package v2
`catalog/destinations/<destination-id>/destination.json`. They are accepted
from a complete imported ZIP only; a flat `view.json` ZIP does not grow these
fields. Set the enclosing package's `minimumAppVersion` to `1.3.0` and, when
publishing through the Library, declare the capability named below. An older
reader rejects an unsupported package instead of silently dropping an effect.

All paths are package-relative and every referenced file must appear in
`locusplace.json`'s file inventory with its exact byte count and SHA-256.
Omit an optional key to use its documented default; JSON `null` and unknown
keys are invalid.

#### Water

`water` is available on a View and on its Room as separate, authored effects.
It requires `locus.view.water.v1` or `locus.room.water.v1`, respectively. A
water object contains one to four uniquely named regions. The View-only
`blend` block lets a region meet the panorama and the paired Room; a Room
region must not contain it. A complete package may have at most one region
whose `surface.motion` is `"ocean"` across its View and Room.

```json
"water": {
  "preset": "clear-lake",
  "regions": [{
    "id": "lake",
    "pose": {"translationMeters": [0, -0.35, 0],
             "orientationXYZW": [0, 0, 0, 1]},
    "shape": "disc",
    "sizeMeters": [153.6, 153.6],
    "surface": {"motion": "ocean", "waveHeightMeters": 0.06,
                "waveLengthMeters": 26, "waveSpeed": 0.8,
                "directionDegrees": 0},
    "optics": {"color": [0.03, 0.18, 0.24], "reflectionBlur": 1.5,
               "sunGlint": 1},
    "bed": {"albedo": "water/bed.png", "depthMeters": 1.8,
            "reliefMeters": 0.4, "extentMeters": [-30, -30, 30, 30],
            "caustics": 0.6,
            "shoreline": {"foam": 0.8, "swashMeters": 0.04,
                          "swashPeriodSeconds": 3}},
    "blend": {"panoramaMask": "water/mask.png", "horizonSkirt": true,
              "roomKeepOut": true}
  }]
}
```

`shape` is `"rectangle"` (the default) or `"disc"`; `sizeMeters` has two
finite values in `(0, 1000]` and a disc uses its first value as diameter.
`pose` is in the View or Room floor frame. A surface is `"still"` or
`"ocean"` (the default); legacy `"lake"` and `"stream"` remain readable
aliases, but are not new authoring choices. `waveHeightMeters` is `0...20`,
`waveLengthMeters` is bounded by the region's sampling floor through 1000 m,
`waveSpeed` is `-100...100`, and `directionDegrees` is `-360...360`.
`flowMetersPerSecond` defaults to `[0, 0]` and supplies View-local X/Z flow,
with each component in `-100...100`. `roughness` defaults to `0.18` and is
`0...1`. `detailFadeMeters`, when present, is an ordered two-number distance
range in `1...5000`; `normalMap` is a package-relative PNG.

`optics.color` defaults to `[0.03, 0.18, 0.24]`; each component is `0...1`.
`optics.absorptionPerMeter` defaults to `[0.95, 0.28, 0.08]` and has three
components in `0...50`. `reflectionBlur` defaults to `1.5` (`0...8`) and
`sunGlint` defaults to `1` (`0...20`).

`bed.albedo` is an 8-bit, non-interlaced RGBA PNG no larger than 4096 pixels
on either side. Its RGB is the bed colour and alpha is height relief.
`depthMeters` is `-50...50`, `reliefMeters` is `0...50`, and a `bed` has
either `tileMeters` (`0.1...1000`) or ordered `extentMeters` coordinates in
`-1000...1000`. Optional normal maps, bed textures, panorama masks, and sun
visibility masks are 8-bit PNGs with a 4096-pixel edge limit; a panorama mask
is grayscale and 2:1. All water textures, including their required mipmaps and
renderer-owned buffers, share a 64 MiB resident budget. A bed may also add
`shoreline` foam (`0...4`), swash (`0...0.5` m), and period (`0.5...60` s).

A View bed with `tileMeters` may add `deepening` to transition a tiled shallow
bed into open water with distance. It is View-only and cannot be combined with
`extentMeters`:

```json
"deepening": {
  "startMeters": 18,
  "endMeters": 65,
  "depthMeters": 8,
  "color": [0.01, 0.05, 0.08],
  "rmsSlope": 0.08,
  "shoreSlope": 0.05
}
```

`startMeters` and `endMeters` are ordered distances in `0...5000`.
`depthMeters` is `-50...50` and cannot be shallower than the enclosing bed's
`depthMeters`. `color` has components in `0...1` and, when omitted, uses the enclosing `optics.color`;
`rmsSlope` defaults to `0` (`0...0.5`) and `shoreSlope` defaults to `0.05`
(`0.005...1`). This field requires `minimumAppVersion >= "1.3.1"` and
Library capability `locus.view.water.bed-deepening.v1`.

From Locus 1.4.5, `deepening` may add `macro`, a large-scale seabed under the
deep water. One deep datum makes calm, clear open water a single colour, and
extending a small shallow tile to the horizon turns its stones into a wrong
size cue; `macro` raises sand flats and reef patches tens to hundreds of metres
across instead, while reflections and the near bed stay unchanged:

```json
"deepening": {
  "startMeters": 5, "endMeters": 25, "depthMeters": 50,
  "macro": {
    "map": "seabed-macro.png",
    "tileMeters": 240,
    "shallowMeters": 4,
    "coverage": 0.4,
    "fadeMeters": [350, 900]
  }
}
```

`map` is required: a package-relative 8-bit grayscale PNG, square, at most
2048 pixels, that tiles seamlessly; white is raised seabed. `tileMeters`
(`20...5000`, default `240`) is how many metres one tile spans on the water.
`shallowMeters` is required, at least the bed's `depthMeters` and shallower
than the deepening `depthMeters`: the depth of a fully raised patch.
`coverage` (`0...1`, default `0.5`) raises the map wherever it is brighter than
`1 − coverage`, with a soft edge; a map whose values are evenly spread (for
example rank-equalized) raises exactly that fraction of the seabed. Optional
`fadeMeters` is an ordered pair in `0...5000`: the distance over which the
patches give way to open deep water, like a reef edge. Locus samples the map
twice at different scales and angles so the tile does not visibly repeat, and
the map counts toward the shared 64 MiB water texture budget with its mipmaps.
`macro` requires `minimumAppVersion >= "1.4.5"` and Library capability
`locus.view.water.bed-deepening.macro.v1`; unknown fields and `null` values are
rejected.

Also from Locus 1.4.5, two optional `deepening` fields roughen only the open
water, so a calm, clear lagoon can sit beside a wind-roughened deep sea that
breaks the sky into small facets. Both follow the same shallow-to-deep ramp,
leave the shallows exactly as they are, and change shading only (not wave
height):

```json
"deepening": {
  "startMeters": 5, "endMeters": 25, "depthMeters": 50,
  "waveSlopeScale": 6,
  "chopSlope": 0.12
}
```

`waveSlopeScale` (`1...8`, default `1`) multiplies the tilt of the water's wave
normals on the deep water. `chopSlope` (`0...0.5`, default `0`) adds a moving
octave of short wind waves with that RMS slope on the deep water. Either field
away from its default requires `minimumAppVersion >= "1.4.5"` and Library
capability `locus.view.water.bed-deepening.open-water.v1`.

`glow` is a water sub-block, not a separate profile. It can add bounded bed
emission, particles, sparkle, and surface flashes. It uses the same water
capability and has no image asset. `strength` defaults to `0` and is `0...4`;
zero disables the visible glow. Its full optional controls are: `color`
(`[0.1, 0.85, 1]`, each component `0...1`), `density` (`0.5`, `0...1`),
`pulseHz` (`0.2`, `0.02...2`), `haloSize` (`0.5`, `0...1`), `bedAmount` and
`columnAmount` (both `1`, `0...2`), ordered `depthRangeMeters`
(`[0.15, 1.2]`, endpoints `0...5`), `patchiness` (`0`, `0...1`),
`patchMeters` (`12`, `2...50`), `bedTileMeters` (`8`, `0.25...100`),
`particleTileMeters` (`1.25`, `0.25...100`), `sparkle` (`0`, `0...4`),
`sparkleWave` (`1`, `0...2`), `sparkleTileMeters` (`0.625`,
`0.25...100`), and `surfaceFlashes` (`0`, `0...2`). `bedAmount` needs a
bed; a region without one can still show column emission. A View region can
additionally supply a four-number `glow.mover`
`[centreX, centreZ, radiusMeters, angularRadiansPerSecond]`; its centre is
within `-1000...1000`, radius is `0.1...25`, speed is `0...1`, and it also
requires `locus.view.water.glow-disturbance.v1`.

#### View reflection registration (supporting build 1.3.1 or later)

A View water region can select a mask-derived reflection approximation with
`"reflectionRegistration": {"model": "mask-image-v1"}` or
`"mask-layered-v1"`. It is View-only, requires `blend.panoramaMask`, and
requires `minimumAppVersion` `1.3.1` or later plus
`locus.view.water.reflection-registration.v1`; `mask-layered-v1` additionally
requires `locus.view.water.reflection-registration.layered.v1`. Omit the
object to keep ordinary directional reflection. The object accepts only the
`model` key. It is not a terrain reconstruction or a promise of stereo-correct
reflections; test the selected View in the target build and on device.

`midground.water` remains a compatibility reader for previously authored
lakes. Do not mix its old field table with the root `water` interface; new
packages should author one explicit `water` region and retain any
`midground.path` USDZ only for visible terrain and props.

#### Animated painted clouds and a timed sun

A View may animate clouds already painted in its panorama with `clouds` and
the `locus.view.clouds.v1` capability. This is a masked repair of the authored
photograph, not generated weather and not a cloud profile for Rooms. The mask
is an 8-bit grayscale, 2:1 PNG and the fill is an 8-bit RGB, 2:1 PNG. They
must have identical dimensions and neither may be wider than 4096 pixels.

```json
"clouds": {
  "mask": "clouds/mask.png",
  "fill": "clouds/fill.png",
  "windMetersPerSecond": 4,
  "windTowardDegrees": 25,
  "horizonDegrees": 0
}
```

Clouds can coexist with procedural `sky`, water, or a midground USDZ, but not
with video `media`. The cloud mask should cover sky pixels only: black retains
the panorama foreground while white permits the fill to move. Turning Motion
off or using Reduce Motion restores the unchanged photograph. `horizonDegrees`
is `-10...10`; optional altitude is `200...12000` m, sea depth is
`0...5000` m, wind is `0...30` m/s toward `-360...360` degrees, cycle time is
`5...120` seconds, evolution is `0...5`, and breathing is `0...0.15`.

`environment.sunPath` gives a deliberately sun-free View a 24-hour lighting
path and requires `locus.view.sun-path.v1`. It cannot coexist with
`environment.directSun`, a celestial profile, or a static water
`bed.sunVisibility` bake. Both the panorama and IBL must be free of a painted
sun or sun-centred glare, and `provenanceDetail` must include a truthful
`sun-free-sky` component record.

```json
"environment": {
  "sunPath": {
    "sunFreeSky": true,
    "startHour": 9,
    "dayDurationSeconds": 3600,
    "maxElevationDegrees": 60,
    "peakIlluminanceLux": 60000,
    "disc": {"skyMask": "sun/mask.png", "intensity": 1}
  }
}
```

`startHour` is `0...24`, `dayDurationSeconds` is `60...86400`, maximum
elevation is `10...85` degrees, peak illuminance is `0...120000` lux, and
night illuminance is `0...1000` lux. The optional disc needs an 8-bit
grayscale 2:1 PNG no wider than 4096 pixels; its angular size is
`0.1...5` degrees and intensity is `0...20`. Motion off, Reduce Motion, and
the Sun Position override stop the cycle at a deterministic state.

#### Fireflies and point lights

`fireflies` requires `locus.view.fireflies.v1`. It has one to four volumes,
no asset paths, and cannot coexist with a celestial profile. Their combined
count may not exceed 400.

```json
"fireflies": [{
  "id": "shore", "centerMeters": [0, 1.4, -5],
  "sizeMeters": [8, 3, 6], "count": 120,
  "color": [0.75, 1, 0.35], "sizeMillimeters": 6,
  "driftMetersPerSecond": 0.15,
  "blink": {"periodSeconds": 2.5, "duty": 0.35, "jitter": 0.5}
}]
```

Centers are within `-100...100` m, each size is `0.1...100` m, count is
`1...400`, particle size is `1...20` mm, and drift is `0...0.5` m/s. Blink
period is `1.5...20` seconds, duty is `0.05...0.8`, and jitter is `0...1`.
These are View-floor coordinates; sky pitch does not change them.

`pointLights` remains a complete-package View sidecar requiring
`locus.view.point-lights.v1` and `minimumAppVersion: "1.2.5"` or later. It
names one strict JSON table with 1–64 groups and 1–4000 total rows:

```json
"pointLights": {"table": "point-lights.json"}
```

Each row is `[u, v, angularSizeDegrees, intensity]`: `u` is `[0,1)`, `v` is
`0...1`, angular size is `0.001...0.5` degrees, and intensity is `0...4`.
Use either a `blink` group (period `1...20` seconds, phase, minimum, and
softness) or a `twinkle` group (amplitude `0...0.3`, speed `0.05...2`). At
0.1 degrees a light looks like a faint star; use about 0.3 degrees and
intensity 3 for a window you can see across a valley. The
sidecar uses the same equirectangular seam convention as the panorama:
`u = 0.5 + yaw / 360` and `v = 0.5 - elevation / 180`, in degrees.

```json
{
  "format": "locus-point-lights", "version": 1,
  "groups": [
    {"id": "village", "color": [1, 0.72, 0.38],
     "behavior": {"type": "twinkle", "amplitude": 0.12, "speed": 0.6},
     "lights": [[0.36, 0.492, 0.28, 3], [0.364, 0.4915, 0.28, 3]]},
    {"id": "mast", "color": [1, 0.12, 0.08],
     "behavior": {"type": "blink", "periodSeconds": 3, "phaseSeconds": 0, "minimum": 0.05, "softness": 1.5},
     "lights": [[0.55, 0.467, 0.35, 4]]}
  ]
}
```

#### Procedural sky, celestial bodies, and near orbit

The existing `sky` profile remains the procedural-sky contract: a 2:1
grayscale `sky.mask` selects pixels the renderer replaces, while `stars`,
`moon`, and `aurora` add only the declared sky layers. It requires
`minimumAppVersion: "1.2.4"` and the relevant Library capability. Its mask
remains an ordinary package asset, so it belongs in the envelope inventory.
A celestial body may now share a stars-only procedural sky at 1.3.0 through
`locus.view.celestial-sky.v1`: `sky.stars` is required, while `sky.moon` and
`sky.aurora` must be absent. That composition excludes media, water,
fireflies, and clouds.

A starting night-sky declaration is:

```json
"sky": {
  "mask": "sky/mask.png", "defaultMode": "free",
  "stars": {"seed": 19, "twinkle": 1,
            "milkyWay": {"style": "realistic", "brightness": 1}},
  "moon": {"azimuthDegrees": 150, "elevationDegrees": 25,
           "illumination": 0.5},
  "aurora": {"northAzimuthDegrees": 0, "palette": "classic", "intensity": 1}
}
```

Declare `locus.view.sky.stars.v1` for authored stars and
`locus.view.sky.aurora.v1` for aurora. The Moon adds no separate capability.
An explicit `defaultMode: "free"` also needs
`locus.view.sky.default-mode.v1`; `"real"` and omission do not. Free uses the
authored arrangement; Real uses the visitor's place and clock. A saved visitor
mode takes precedence. At least one of `stars`, `moon`, or `aurora` is required.
Empty objects use their defaults. Moon and aurora imply a default starry sky
when `stars` is absent. Keep painted stars out of the foreground; grey mask
edges blend the live sky with the photograph.

Stars accept a seed integer `0...2147483647`, twinkle `0...1.5`, brightness
`0.25...2`, limiting magnitude `4.5...7`, bright-star size `0...2`, colour
saturation `0...1.5`, azimuth `-180...180` degrees, and optional `realSky`
(`latitudeDegrees` `-90...90`, `siderealTimeHours` `0...24`, or an authored
`catalog` JSON in `equatorial` frame; when `realSky` is set, omit free Milky
Way placement fields). Milky Way style is
`realistic` or `vivid`, brightness `0...2`, and free placement uses centre
azimuth `-180...180`, centre elevation `-90...90`, and tilt `-180...180`.
The shared Galactic map is bundled by Locus; an ordinary package needs no
extra map asset. At 1.3.0 an author may supply `stars.milkyWay.diffuseMap`,
requiring `locus.view.sky.milky-way-map.v1`: an 8-bit RGB/RGBA 2:1 PNG,
64–8192 pixels wide, Galactic longitude zero at image centre, longitude
increasing left, north at top. Include its truthful source credit and rights.

For an authored Moon, position, phase, brightness and size are optional. The
visitor can override them in Motion; in Real mode the Moon instead follows
the visitor's location and clock. Its azimuth is `-180...180` degrees,
elevation `0...85`, illumination and maximum illumination `0...1`, brightness
`0...2`, and size scale `1...3`. Locus 1.4 can instead fix the drawn size with
`drawnDiameterDegrees`; see [Smaller additions](#smaller-additions). Aurora palette is `classic`, `storm`, or
`low-latitude`, intensity is `0...2`, and north azimuth is `-180...180`.
Its optional `substorms` object has `periodSeconds` exactly zero or
`120...3600`, `firstOnsetSeconds` `0...3600`, `strength` `0...1.5`, and
`raySpeedup` `0...2`. Optional `arcs` contains 1–4 objects; each may set
elevation `2...178` degrees, brightness `0...2`, thickness `0.8...12` km,
ray speed `0...8` km/s, ray width `2...40` km, ray contrast `0...15`, and
waviness `0...2`. Elevation runs from the northern horizon through the zenith
to the southern horizon, so 145 degrees is about 35 degrees above the south.
Retain a complete baked panorama as the still fallback.

`celestial` is one far-field body. Version 1 uses an angular diameter; version
2 offers either an angular diameter (with optional distance) or explicit
`distanceMeters` plus `radiusMeters`. Both formats require a complete static
panorama fallback, because Motion off and Reduce Motion show that fallback.
Use the [celestial v1 schema](../schemas/view-celestial-v1.schema.json) or
[celestial v2 schema](../schemas/view-celestial-v2.schema.json) for exact
required keys and machine-readable ranges.

```json
"celestial": {
  "version": 2, "backgroundPanorama": "space/stars.jpg",
  "dayTexture": "earth/day.jpg", "cloudTexture": "earth/clouds.png",
  "yawDegrees": 25,
  "elevationDegrees": 12, "distanceMeters": 500,
  "radiusMeters": 100, "rotationPeriodSeconds": 1200,
  "cloudHeightRatio": 0.006, "cloudDriftRatio": 1.08,
  "cloudShadowStrength": 0.7, "cloudEvolution": 0.5,
  "cloudEvolutionPeriodSeconds": 900,
  "sunDisc": {"skyMask": "space/sun-mask.png"}
}
```

For v2, distance is `400...800` m, radius is `1...400` m, radius must be no
more than half the distance, and distance plus radius must be at most 1100 m.
The cloud shell is optional: height is `0...0.03` of body
radius, with zero keeping flat compositing, drift is `0.5...2`, shadow strength and evolution are `0...1`, and
the evolution period is `60...3600` seconds.

These optional fields work in both versions:

| Field | Range | Default | Effect |
| --- | --- | --- | --- |
| `rotationPeriodSeconds` (required) | `120...86400` | none | Time for one turn. `1200` is a 20-minute turn; smaller is faster. |
| `initialRotationDegrees` | `-360...360` | `0` | Which side faces the visitor at the start. Keep the static panorama at the same phase. |
| `axialTiltDegrees` | `-180...180` | `0` | Leans the spin axis sideways. Earth is about `23`. |
| `sunAzimuthDegrees`, `sunElevationDegrees` | `-360...360`, `-90...90` | `-120`, `20` | Where the light on the body comes from. Room lights do not change it. |
| `nightTexture` | JPEG or PNG, 2:1 | none | City lights. Shown only on the side away from the sun. |
| `nightGain` | `0...2` | `1` | Brightness of `nightTexture`. |
| `atmosphereStrength` | `0...1` | `0` | Thin glow around the edge, brighter on the day side. `0` means no air. It is a drawn haze, not simulated scattering. |
| `atmosphereColor` | three values `0...1` | `[0.1, 0.3, 0.8]` | Linear RGB of that glow. |

The presence of any cloud-shell
key or `sunDisc` requires the 1.3.0 floor. `sunDisc.skyMask` is a grayscale
2:1 PNG no wider than 8192 pixels. Regenerate the complete static panorama
after changing body, cloud-shell, or disc parameters.

`nearOrbit` is an alternative whole-sphere View profile, not an effect that
mixes with water, celestial, procedural sky, media, fireflies, clouds, point
lights, midground, or `sunPath`. Version 1 is available through
`locus.view.near-orbit.v1`; version 2 adds body radius, cloud drift, optional
surface tiles, and `locus.view.near-orbit.v2`. Both need a fallback panorama
that is exactly `panorama.path`, plus the profile's required fallback proof.
Use the [near-orbit v1 schema](../schemas/view-near-orbit-v1.schema.json) or
[near-orbit v2 schema](../schemas/view-near-orbit-v2.schema.json).

```json
"nearOrbit": {
  "version": 2, "bodyRadiusKilometers": 6371,
  "latitudeDegrees": 32, "longitudeDegrees": -121.5,
  "altitudeKilometers": 400, "bearingDegrees": 0,
  "pitchFromNadirDegrees": 55, "sunLatitudeDegrees": 30,
  "sunLongitudeDegrees": -70, "rotationPeriodSeconds": 3600,
  "cloudDriftRatio": 1.02, "cloudHeightKilometers": 8,
  "atmosphereHeightKilometers": 20, "dayTexture": "earth/day.jpg",
  "nightTexture": "earth/night.jpg", "cloudTexture": "earth/clouds.png",
  "fallbackPanorama": "panorama.jpg", "skyMask": "space/mask.png",
  "galaxyTexture": "space/galaxy.png", "starCatalog": "space/stars.json"
}
```

Version 2's body radius is `1000...100000` km, altitude `200...1000` km,
cloud drift `0.5...2`, and every full-sphere colour texture is 2:1 and no
wider than 8192 pixels. Optional tiles have 1–360 columns, 1–180 rows, no
more than 1024 total tiles, and a 16–4096-pixel square size. Version 1 keeps
its fixed 1024-square regional texture and its 4096-wide full-sphere texture
limit. It also requires `regionTexture`, `regionMask` and `regionBounds`:
`[west, south, east, north]` in degrees, the patch of ground the regional
texture covers. West must be less than east and south less than north, and
neither side may span more than 10 degrees. Version 2 replaces all three with
tiles and rejects them. A horizontal `locus-star-catalog` v1 is required in either profile,
with 1–20000 stars and a 1 MiB limit.

#### GPU texture sidecars

`gpuTextures` is the 1.3.0 View fast path (`locus.view.gpu-texture.v2`). It
does not replace editable source images: the JPEG or PNG remains the source of
truth for import, export, and fallback. Do not combine it with the earlier
single `gpuTexture` field.

```json
"gpuTextures": [{
  "source": "earth/day.jpg", "path": "earth/day.ktx",
  "format": "astc-6x6-srgb", "width": 8192, "height": 4096,
  "mipmapLevels": 14,
  "sourceSHA256": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
}]
```

Every entry has a unique source path and a KTX1 sidecar. Its dimensions and
mip count must match both the actual source and KTX header; `sourceSHA256` is
the lowercase SHA-256 of that source's raw packaged bytes. Use
`astc-6x6-srgb` for colour images and `astc-6x6-linear` only for a cloud
texture. Eligible sources are `panorama.path`, `environment.sunPath.panoramaBlend.path`
(both required in `astc-6x6-srgb` when `panoramaBlend` is declared), celestial
background/day/night/cloud textures, and near-orbit v2
day/night/cloud/fallback/galaxy textures and declared tiles. Other masks, cloud
fills and arbitrary images do not gain sidecar support by being listed here. Full-sphere sources are 2:1 and bake
with repeating edges; near-orbit
tiles are square and bake with clamped edges. The renderer prefers a valid
sidecar, then falls back to its JPEG/PNG unchanged if the sidecar cannot load.
For near-orbit v2, every eligible global texture and every tile needs a
matching sidecar entry.

### Locus 1.4 View additions

Locus 1.4.0 is the first public release that reads the fields in this section.
Like the 1.3.0 fields above, they belong in a complete Package v2
`destination.json`; a flat `view.json` ZIP does not grow them. Each subsection
names the `minimumAppVersion` the field needs. These floors were set during
1.4 development, so any of them is satisfied by `1.4.0`, and declaring
`"1.4.0"` is always correct. Except where noted, Locus rejects an import whose
declared version is lower than a field's floor. The capability names are for Library publication;
a complete imported ZIP declares its version, not capability tokens.

#### Black hole Views

`blackHole` is a whole-sphere View profile: a far-field, non-spinning
(Schwarzschild) black hole with a thin accretion disc, lensing an authored sky.
It needs `minimumAppVersion` `1.3.4` (Library capability
`locus.view.black-hole.v1`). The observer and the hole are fixed, so every
geometric quantity is baked offline into the lens table and disc map; Locus
only animates the disc's gas, a slow drift of the unlensed sky, short flares and
a glow, and never traces a ray. Like `nearOrbit`, it excludes `celestial`,
`nearOrbit`, `sky`, `media`, `midground`, `water`, `fireflies`, `clouds`,
`pointLights` and `environment.sunPath`.

```json
"blackHole": {
  "version": 1,
  "skyTexture": "black-hole/sky.jpg",
  "lensTable": "black-hole/lens.png",
  "discMap": "black-hole/disc-map.png",
  "discTexture": "black-hole/disc-texture.png",
  "glowTexture": "black-hole/glow.png",
  "yawDegrees": 0, "elevationDegrees": 12,
  "observerRadius": 30, "discMapMaxAngleDegrees": 30,
  "disc": {"inner": 6, "outer": 16, "spin": 1,
           "iscoPeriodSeconds": 10, "regenerationSeconds": 12,
           "profileExponent": 3, "peakTemperatureKelvin": 5200,
           "exposure": 1.1, "textureLogSpan": 0.6, "contrast": 0.75},
  "doppler": 0, "glow": 0.3,
  "drift": {"degreesPerSecond": 0.75, "axis": "up"},
  "flares": {"intervalSeconds": 5, "lifeSeconds": 8, "brightness": 4,
             "radiusRange": [1.1, 2.2], "width": 0.7, "arcLength": 2.5}
}
```

`glowTexture` and `flares` are optional; everything else is required, and
unknown keys and nulls are rejected at every level. The complete `panorama`
is still required: it is the View at time zero, the first live frame, and the
exact image shown when Motion is off or Reduce Motion is on. In Current Place →
Motion, visitors can change Sky Drift (0–2 °/s), flow speed, Doppler, glow,
flares, detail and brightness for each View; the authored values are the
defaults.

The [black hole View tutorial](https://enterlocus.com/make-a-black-hole-view/) walks through the
whole bake with open tools: a sky composer, the lens and disc baker, and a
Package v2 packer and validator. Use the
[black hole v1 schema](../schemas/view-black-hole-v1.schema.json) for exact keys
and ranges, and the tools' README for the lens-table, disc-map and texture
encodings.

#### Celestial advection: gas-giant flow

Celestial v1 and v2 may add `advection`, which carries the body's day texture
along an authored steady flow so cloud bands drift and shear and vortices turn,
without the texture streaking out. It needs `minimumAppVersion` `1.3.2`; there
is no separate capability.

```json
"advection": {
  "version": 1, "flowTexture": "celestial/advection.png",
  "ageKeyframes": 8, "maxAgeRotations": 0.84,
  "displacementRangeDegrees": 13, "regenerationRotations": 1.2,
  "crossfade": 0.2
}
```

All seven fields are required. `flowTexture` is one non-interlaced 16-bit RGB
PNG, 64–1024 pixels wide (even), holding `ageKeyframes + 1` (2–16) stacked 2:1
tiles, north up, tile 0 at the top. Tile `j` gives, for every surface point,
where its colour came from after age `j × maxAgeRotations / ageKeyframes`
rotations: red and green are the longitude and latitude displacement,
encoded as `32768 + 32767 × degrees / displacementRangeDegrees` (range
`1...90`). Tile 0 is age zero; its blue channel holds the per-pixel
regeneration phase (0–65535 for one cycle). `regenerationRotations` is
`0.1...4`, `crossfade` is `0.05...0.45`, and `maxAgeRotations` (`0.05...4`)
must reach `(0.5 + crossfade) × regenerationRotations`. The flow texture is raw
data: it is not a GPU-texture sidecar source, and it counts toward the image
budget. `advection` excludes `nightTexture`, `cloudTexture` and every
cloud-shell field. The complete panorama, rendered without flow, remains the
Motion-off fallback.

#### Oblate bodies and rings

Celestial v1 and v2 may add `polarRadiusRatio` and `rings` to draw a ringed
giant planet as real three-dimensional geometry rather than a halo around a
sphere. Either field needs `minimumAppVersion` `1.3.4`; there is no separate
capability.

```json
"polarRadiusRatio": 0.902,
"rings": {
  "version": 1, "profileTexture": "celestial/rings.png",
  "innerRadiusRatio": 1.239, "outerRadiusRatio": 2.27,
  "brightness": 1, "unlitBrightness": 0.6
}
```

`polarRadiusRatio` (`0.85...1`, default 1) is the polar radius over the
equatorial radius; the existing size fields keep describing the equatorial
radius, and the texture keeps its longitude/latitude layout. It excludes the
cloud-shell fields. `rings` is one flat annulus in the body's equatorial plane
that shares the body's position, axial tilt and size, and does not spin with
it. `version`, `profileTexture`, `innerRadiusRatio` and `outerRadiusRatio` are
required. Radii are multiples of the equatorial radius, with
`1.05 <= inner`, `inner + 0.05 <= outer <= 4`. The whole ring must stay
between 200 m and 1100 m away: with `R` the outer radius in metres,
`distance - R >= 200` and `distance + R <= 1100`. `profileTexture` is an
8-bit RGBA PNG (colour type 6), 64–8192 pixels wide and exactly 1 pixel tall:
left is the inner edge, RGB is the sRGB ring colour and straight alpha is the
opacity seen face-on, from which Locus derives the ring's transparency and the
shadows between ring and planet. `brightness` is `0...4` and
`unlitBrightness`, the unlit face, is `0...2`; both default to 1. `rings`
excludes `nightTexture`, `cloudTexture`, the cloud-shell fields and
`advection`. Bake the ring and both shadows into the complete panorama, which
is shown with Motion off.

#### Near-orbit surface data

A near-orbit v2 profile with `tiles` may add per-tile surface data on the same
grid: terrain slopes for relief shading and water cover for sun glint. It
needs `minimumAppVersion` `1.3.2` (Library capability
`locus.view.near-orbit.surface.v1`).

```json
"surface": {"manifest": "surface/surface.json", "tileSize": 1024}
```

`manifest` is a package-relative `.json` path different from `tiles.manifest`;
`tileSize` is an integer `16...4096`. The surface manifest has the tile
manifest's shape plus `"encoding": "slope-east-north-water-v1"`, with the
same `columns`, `rows` and `latitudeSouthDegrees` as `tiles`, and every
`(row, column)` exactly once with its `sha256` and `byteCount`. Each surface
tile is a lossless `tileSize` square 8-bit RGB PNG (no alpha) covering the same
area as the day tile with the same `(row, column)`: red is
`0.5 + 0.5 × slopeEast`, green `0.5 + 0.5 × slopeNorth` (each clamped to
`-1...1`), and blue is water cover (`0` land, `1` open water), so
`(128, 128, 0)` is flat land. Every surface tile needs a `gpuTextures` sidecar
entry in `astc-6x6-linear`, square and converted with clamped edges like the
day tiles. A profile with `surface` uses fallback-proof material revision `7`:
the token suffix is `near-orbit-material-7`, followed by the surface manifest's
SHA-256 after the tile manifest's.

#### Water contact calibration

A View water region may add `contactCalibration` (`layered-proxy-v1`) so that
photographed rocks and shores meet the rendered water. It supplies real
dry-land geometry near the visitor and an authored background for the area that
geometry uncovers. It needs `minimumAppVersion` `1.3.2` (Library capability
`locus.view.water.contact-calibration.v1`).

```json
"contactCalibration": {
  "model": "layered-proxy-v1",
  "referenceEyeHeightMeters": 1.5,
  "referenceSkyCenterMeters": [0, 0.2, 0],
  "referenceYawDegrees": 0, "referencePitchDegrees": 0,
  "sourcePanorama": "contact-source.png",
  "sourcePanoramaSHA256": "<64 lowercase hex characters>",
  "sourceMaskSHA256": "<64 lowercase hex characters>",
  "landMesh": "contact-land.locusmesh",
  "landTexture": "contact-land.png",
  "removalMask": "contact-removal.png",
  "waterCoverage": "contact-coverage.png",
  "reflectionPanorama": "contact-reflection.png"
}
```

The View's `panorama.path` becomes the authored far background, and
`sourcePanorama` is the original photograph at the same size. The two must be
identical wherever the removal mask is zero, and `sourcePanoramaSHA256` and
`sourceMaskSHA256` bind the source and the region's original
`blend.panoramaMask`. The removal and coverage masks are 8-bit grayscale 2:1
PNGs of equal size; the removal mask contains both 0 and 255, and the
coverage mask covers the original water mask and the removed area. An optional
`sourceProjection` records a latitude correction already baked into the source
(`latitude-mobius-v1` with one horizon elevation, or
`latitude-mobius-profile-v1` with 3–64 horizon samples); it is not a runtime
transform. Use the first when the horizon in the source is level, the second
when it wanders:

```json
"sourceProjection": {"model": "latitude-mobius-v1", "sourceHorizonElevationDegrees": -2.5}
```

```json
"sourceProjection": {
  "model": "latitude-mobius-profile-v1",
  "sourceHorizonSamples": [[0, -2.5], [0.35, -1.8], [0.7, -3.1]]
}
```

Each sample is `[imageU, elevationDegrees]`. The first `imageU` is `0`, later
ones increase and stay below `1`, and elevations are between `-89` and `89`
degrees. Values between samples are interpolated, also from the last back to
the first. Both models need `referenceSkyCenterMeters` with `x` and `z` at `0`.
Leave the field out when the source was not corrected.

`landMesh` is a `.locusmesh` file: UTF-8 JSON of at most 32 MiB with exactly
`formatVersion` (1), `positionsMeters`, `sourceUV`, `textureUV`, `indices` and
`contacts`. It has 3–250,000 vertices within ±1000 m at or above the water
plane, nondegenerate triangles facing the reference eye, and contact records
(`vertex`, `distanceMeters`, `kind` of `rock` or `shore`) that lie on the
water plane at their declared range, from 0.5 m to inside the water disc.
`landTexture` is the land's colour atlas, and `reflectionPanorama` is a 2:1
radiance-direction texture for reflections.

The contract currently accepts only a pure photographic View with one
identity-rotation, floor-relative disc region, `blend.horizonSkirt` on, no
`glow`, and zero authored and composed pitch; anything else is rejected at
import. Contact ranges and the hidden background are authored approximations
for one reference eye position, not surveyed terrain.

From Locus 1.4.5, when a Room seats the visitor higher above the View's water
than `referenceEyeHeightMeters` (for example a terrace or cliff house that sets
`viewGroundFloorOffsetMeters`), Locus scales the land uniformly about the
water origin by the eye-height ratio, so it keeps the photograph's composition
from the default seat instead of standing close to the house. Nothing changes
in the package; earlier versions of Locus keep the land at its authored size.

#### Smaller additions

- `midground.windSway.wavelengthMeters` (`1...200`; declare
  `minimumAppVersion` `1.3.4`, Library capability
  `locus.view.midground.wind-sway.wave.v1`) turns per-plant sway into one gust
  wave rolling downwind at `wavelengthMeters / periodSeconds` metres per second,
  and plants lean downwind on average. Author each plant clump as its own unit
  with its origin at its root. Import does not check this floor; earlier
  versions of Locus ignore the field and sway each plant on its own.
- `sky.moon.drawnDiameterDegrees` (`0.5172...24`) fixes the Moon's drawn
  angular diameter instead of the natural size times `sizeScale`. It changes
  only the drawn disc and the stars it hides, not moonlight or sky glow (though
  moonlight reflections on `shore` water and wet sand scale their width with
  Moon Size in Locus 1.6.0+). In Locus 1.6.0+, UI presets and visitor overrides
  cap at `4×` (`11.844647905°`, clamping retired `6×`/`8×` visitor overrides,
  while the package field keeps `0.5172...24` for compatibility). Earlier
  versions of Locus ignore it.
- `celestial.sunDisc.angularSizeDegrees` now accepts values down to `0.001`.
- `oceanGlint`, an experimental block in two Library revisions that never
  shipped publicly, is not part of the public format; Locus rejects it.

#### Midground sky anchors, texture flow, and flowing water (Locus 1.4.5–1.4.9)

- **`midground.skyEntities`** (Locus 1.4.6 or later, Library capability
  `locus.view.midground.sky-anchor.v1`): optional list of 1–16 unique,
  non-empty unit-name prefixes in `midground.path` (none may be a prefix of
  another). Each prefix must match at least one non-terrain prim of the USDZ
  and must not match any `terrainEntities` unit. Matched props stay anchored in
  the View's sky-local frame so distant silhouettes remain aligned to the
  panorama when a Room adjusts View-ground height. It adds no motion.
- **`midground.textureFlow`** (Locus 1.4.5 or later, Library capability
  `locus.view.midground.texture-flow.v1`): optional list of 1–16 entries
  `{"entities": [...], "uvVelocity": [u, v]}` scrolling `UsdPreviewSurface`
  textures with `repeat` addressing. Prefixes must be unique, non-overlapping,
  and match non-terrain prims of `midground.path`. Each `uvVelocity` component
  is finite within `-2...2` and not both `0`. Terrain units never flow. Counts
  as an Animated View.
- **`midground.flowingWater`** (Locus 1.4.9 or later, Library capability
  `locus.view.midground.flowing-water.v1`): optional list of 1–16 entries for
  streams, cascades, and waterfalls on midground prop units (disjoint from
  `textureFlow` prefixes). Each entry requires `entities` (1+ prefixes) and
  accepts optional `whiteness` (`0...1.5`, default `0.65`), `shells` (`0...2`,
  default `2`), `color` (linear RGB `0...1`, default `[0.094, 0.329, 0.306]`),
  `ripple` (`0...1`, default `0.5`), `speed` (`0.25...2`, default `1`),
  `brightness` (`0...4`, default `1`), `mist` (`0...2`, default `1`), `spray`
  (`0...2`, default `1`), and up to 8 `plunges` (`{"position": [x, y, z],
  "width": 0.2...20, "height": 0.3...30, "yawDegrees": -360...360}`). Matched
  meshes carry `primvars:st` = `(acrossMeters, tauSeconds)` and
  vertex-interpolated `primvars:displayColor` = `(white, steep, edge)` in
  `0...1`, with at most 400,000 vertices and outward normals. Counts as an
  Animated View.

#### View sky radius, midground animations, and interactive states (Locus 1.6.0 / protocol 1.5.1–1.5.2)

- **`skyRadiusMeters`** (protocol floor `1.5.1`, shipped publicly in Locus
  1.6.0; Library capability `locus.view.sky-radius.v1`): optional finite number
  in `80...1600` metres setting the View's skybox sphere radius for large-scale
  3D midground worlds (for example coastal headlands and ridges paired with
  `shore` and a distant-only panorama). Cannot coexist with `celestial`,
  `nearOrbit`, or `blackHole`.
- **View `ambientAnimations`** (protocol floor `1.5.2`, shipped publicly in
  Locus 1.6.0; Library capability `locus.view.ambient-animations.v1`): optional
  non-empty top-level `destination.json` array driving named skeletal or
  transform loops inside `midground.path`. Each entry uses the same schema as
  Room `ambientAnimations` (`id`, `displayName`, `entityName`, `animationName`,
  `isEnabledByDefault`, `defaultSpeed`, `speedRange`, optional
  `defaultIntervalRangeSeconds` defaulting to `[0, 0]`, and optional
  `intervalRangeSeconds` defaulting to `[0, 60]`), localized via
  `localizations.<language>.animationTitles.<id>`. Every `entityName` must
  resolve in `midground.path` and stay disjoint from `midground.terrainEntities`.
  Counts as an Animated View, bypasses static-prop keep-out, and remains
  retained even when a legacy Room sets `viewMidgroundVisibility` to
  `"terrainOnly"` or `"hidden"`.
- **View `interactiveStates`** (protocol floor `1.5.2`, shipped publicly in
  Locus 1.6.0; Library capability `locus.view.interactive-states.v1`): optional
  top-level `destination.json` array of `1...16` multi-state controls acting on
  `midground.path` props using the same `poses`, `keyframes`, and `emissives`
  schema as [Room interactive states](#room-interactive-states-locus-151-or-later)
  (localized via `localizations.<language>.interactiveTitles`), **except
  `states[].particleEffects` is unsupported on Views**. All referenced entities
  must resolve in `midground.path` and stay disjoint from
  `midground.terrainEntities`; pose entities must not overlap
  `ambientAnimations`. Works in both Virtual Space and Room Portal via 3D gaze
  + pinch cycling and **Current Place** / **Edit View** state buttons, bypasses
  static-prop keep-out, and does not mark a View as continuously animated.

#### View shore (Locus 1.4.9–1.4.11)

Root `shore` renders computed surf over a 64 m shallow-water solver strip
continued analytically to the horizon (`locus.view.water.surf.v1`, requires
`minimumAppVersion >= "1.4.9"`). It draws only water and newly wetted sand,
leaving dry ground to `midground` and the panorama. It cannot coexist with root
`water`, `midground.water`, `celestial`, `nearOrbit`, `blackHole`, or any Room
ocean region, and counts as an Animated View.

```json
"shore": {
  "version": 1,
  "frame": {"translationMeters": [0, -0.62, 0], "yawDegrees": 0},
  "bed": {"path": "shore-bed.png", "sizeMeters": [200, 200], "centerMeters": [0, -40], "heightRangeMeters": [-8, 8]},
  "swell": {"height": 0.74, "period": 1.05, "windChop": 1.0, "curl": 1.18},
  "light": {"azimuthDegrees": 0, "elevationDegrees": 13, "color": [0.30, 0.36, 0.48], "night": 1, "follow": "moon"},
  "sky": {"zenith": [0.006, 0.014, 0.040], "horizon": [0.030, 0.056, 0.108]},
  "water": {"deep": [0.00628, 0.0208, 0.0363], "shallowScatter": [0.01864, 0.03275, 0.036],
            "crestScatter": [0.0058, 0.01364, 0.01482], "absorption": [1.5, 0.55, 0.96], "clarity": 1.0},
  "sand": {"dry": [0.190, 0.172, 0.158], "wet": [0.074, 0.070, 0.072], "wetBand": true},
  "foam": 0.96, "sparkle": 1.45, "exposure": 1.14
}
```

Every field except `frame`, `bed`, `light.follow` (`"none"`, `"moon"`, or
`"sun"`), and `sand.wetBand` is required, and unknown keys or nulls are
rejected:

- `frame`: `translationMeters` (`x`, `z` in `-150...150`; `y` in `-200...0.5`)
  and `yawDegrees` (`-180...180`).
- `bed`: optional 16-bit grayscale PNG (`2...2048` px per side), `sizeMeters`
  (`8...4000`), `centerMeters` (`-4000...4000`), `heightRangeMeters` (`[low,
  high]` in `-200...200`, `low < high`).
- `swell`: `height` (`0.35...1.65`), `period` (`0.85...1.15`), `windChop`
  (`0...1.6`), `curl` (`0...1.6`).
- `light`: `azimuthDegrees` (`-180...180`), `elevationDegrees` (`5...75`),
  linear RGB `color` (`0...2`), `night` (`0...1`), optional `follow` (`"moon"`
  requires `sky.moon`; `"sun"` requires `environment.sunPath` or an enabled
  `environment.directSun`).
- `sky` (`zenith`, `horizon` linear RGB `0...1`), `water` (`deep`,
  `shallowScatter`, `crestScatter` linear RGB `0...1`; `absorption` `0...10`;
  `clarity` `0.5...1.6`), `sand` (`dry`, `wet` linear RGB `0...1`), `foam`
  (`0.25...1.6`), `sparkle` (`0...1.8`), `exposure` (`0.5...2`).
- `sand.wetBand` (Locus 1.4.10 or later, capability
  `locus.view.water.surf.wet-band.v1`): optional boolean controlling whether the
  exposed recently-wetted sand band is drawn; presence (even `true`) requires
  `1.4.10`.
- Pairing `shore` with `environment.sunPath.panoramaBlend` requires Locus
  1.4.11 or later (`locus.view.water.surf.panorama-blend.v1`).

#### Day/night sun path and paired panoramas (Locus 1.4.9–1.4.11)

`environment.sunPath` (base `1.3.0`) gains an opt-in full-day extension:

```json
"environment": {
  "sunPath": {
    "sunFreeSky": true,
    "daySky": {"haze": 0.3, "exposure": 1},
    "panoramaGrade": {"stops": [
      {"elevationDegrees": -18, "color": [0.05, 0.07, 0.12]},
      {"elevationDegrees": 55, "color": [1, 1, 1]}
    ]},
    "light": {"stops": [
      {"elevationDegrees": -18, "color": [0, 0, 0], "ambientEV": -2},
      {"elevationDegrees": 14, "color": [1.5, 1.2, 0.85], "ambientEV": 0.6},
      {"elevationDegrees": 55, "color": [1, 1, 1], "ambientEV": 0}
    ], "midground": true},
    "panoramaBlend": {
      "path": "panorama-night.jpg",
      "dayElevationDegrees": -1,
      "nightElevationDegrees": -12,
      "nightGrade": [1, 1, 1]
    }
  }
}
```

- **`daySky`**, **`panoramaGrade`**, and **`light`** (Locus 1.4.9 or later,
  `locus.view.sun-path.day-night.v1`): `daySky` renders a clear-sky atmosphere
  (`haze` `0...1` default `0.3`, `exposure` `0.25...4` default `1`) screened
  with the procedural night sky through `sky.mask`. `panoramaGrade` tints and
  dims the painted panorama across 2–16 strictly increasing `elevationDegrees`
  (`-90...90`) stops with linear RGB `color` (`0...4`). `light` supplies 2–16
  stops (`color` `0...16`, optional `ambientEV` `-6...6` default `0`) for the
  Room sun and IBL; `light.midground: true` also lights `midground.path` (and on
  Locus 1.6.0 / protocol `1.5.2` or later, `UsdPreviewSurface` foliage cards and
  standees exported with `inputs:opacityThreshold > 0` and `doubleSided = 1`
  automatically receive two-sided hardware alpha-cutout solar/ambient lighting).
  **`light.midground` draws no emission**: a `UsdPreviewSurface` with
  `emissiveColor` in `midground.path` stays dark, and so does an
  `interactiveStates` lamp until the visitor changes it. For windows and lamps
  that glow at every hour, give those faces their own mesh and a material whose
  `outputs:mtlx:surface` is a RealityKit unlit shader; it keeps its color while
  the sun lights everything else. It stays lit by day too. For small distant
  lights use `pointLights`.

  ```usda
  def Material "WindowGlow" {
      token outputs:mtlx:surface.connect = </Root/Materials/WindowGlow/Unlit.outputs:out>
      def Shader "Unlit" {
          uniform token info:id = "ND_realitykit_unlit_surfaceshader"
          color3f inputs:color = (1.9, 1.05, 0.38)
          token outputs:out
      }
  }
  ```

  `daySky` and `panoramaGrade` require root `sky` with `sky.mask`. These
  fields exclude `clouds`, `media` (unless paired via `media.dayNight`),
  `midground.water`, `midground.flowingWater`, and `sky.aurora`. Pairing with
  root `water` (including `water.contactCalibration`, without `sky.aurora`)
  requires Locus `1.5.1` or later (`locus.view.water.day-night.v1`).
- **Keeping painted clouds with procedural sky and variable sun transmittance**:
  set `sky.mask` to `255` only in open clear-sky blue gaps (`0` inside clouds
  with a gentle clearness feather so clouds preserve painted detail and water
  reflections by day while occluding stars at night), and set
  `environment.sunPath.disc.skyMask` to continuous cloud-thickness transmittance
  (high grays in thin wisps, low grays in thick cloud cores, `0` on solid
  terrain/horizon ridges with a `2–3 px` ridge feather).
- **`panoramaBlend`** (Locus 1.4.10 or later,
  `locus.view.sun-path.panorama-blend.v1`): blends a distinct full-frame 2:1
  night panorama (`path`, exact same dimensions as `panorama.path`) over the
  root daylight panorama between `dayElevationDegrees` and
  `nightElevationDegrees` (`-18...10`, `night < day`, defaults `-1` and `-12`),
  scaled by `nightGrade` (three `0...4` values, default `[1, 1, 1]`). Requires
  `daySky`, root `sky`, and `gpuTextures` v2 `astc-6x6-srgb` sidecars for both
  `panorama.path` and `panoramaBlend.path` (legacy `gpuTexture` is rejected).
  Pairing with `shore` requires `1.4.11`.
- **`media.dayNight`** (Locus 1.4.11 or later,
  `locus.view.media.day-night.v1`): the sole `media` shape allowed with a
  day/night sun path. Valid only alongside `sunPath.panoramaBlend`, `daySky`,
  `sky.mask`, and both `gpuTextures` v2 sidecars. Requires `version: 1`,
  `nightPanoramaSHA256` (SHA-256 of `panoramaBlend.path`), and `sources`
  covering every video source in `media.sources` exactly once with 8-bit RGB
  PNGs (no alpha, <= `4096×2048`) for linear `lighting` and sRGB `emission`,
  within an aggregate decode budget of `4096×2048×30.1`.

Two-eye depth, shimmer, performance and comfort for these effects still need
review on Apple Vision Pro for each new View; Simulator captures do not
establish them.

### 3D Cloud Sea, repeatable modules, and atmospheric mist (Locus 1.7.0+, protocol 1.6.3)

#### View `cloudSea` (`locus.view.cloud-sea.v1`)

`destination.cloudSea` renders a continuous 360° volumetric cloud sea extending to the horizon beneath a View or paired Room. Requires `minimumAppVersion >= "1.6.3"`.

```json
{
  "cloudSea": {
    "version": 1,
    "altitudeMeters": -28.0,
    "reliefMeters": 22.0,
    "shellHeightMeters": 6.0,
    "shellCount": 5,
    "windMetersPerSecond": 5.5,
    "windTowardDegrees": 35.0,
    "macroTileMeters": 340.0,
    "detailTileMeters": 92.0,
    "opacity": 0.96,
    "silverLining": 1.35,
    "selfShadow": 1.25,
    "exposure": 1.08,
    "cloudTint": [1.0, 0.99, 0.97],
    "light": { "follow": "sun" }
  }
}
```

- **Required fields**: `version` (`1`), `altitudeMeters` (`[-250, 250]` as of Locus 2.0.0 / protocol `1.7.1`; previously `[-250, 10]`), `reliefMeters` (`[2, 80]`), `windMetersPerSecond` (`[0, 40]`), `windTowardDegrees` (`[-180, 180]`).
- **Optional tuning**: `shellHeightMeters` (`[0, 30]`, default `6.5`), `shellCount` (`0...6`, default `4`), `macroTileMeters` (`[80, 1200]`, default `340`), `detailTileMeters` (`[20, 400]`, default `92`), `opacity` (`[0.2, 1.0]`, default `0.96`), `coverage` (`[0.0, 1.0]`, default `0.85`), `silverLining` (`[0, 3.0]`, default `1.35`), `selfShadow` (`[0, 3.0]`, default `1.25`), `exposure` (`[0.3, 3.0]`, default `1.08`), `cloudTint` (`[r, g, b]` in `[0, 2]`). (`baseDeck` is deprecated in Locus 2.0.1 and ignored by the viewer; `coverage` controls cloud density.)
- **Optional `cumulus`** (Locus 2.0.2; set `minimumAppVersion` to `2.0.2`): a field of growing storm towers. `{ "growthProgress": 0.35, "growthSpeed": 1 }`, both required. `growthProgress` (`[0, 1]`) is how far the towers have grown when the View opens. `growthSpeed` (`[0, 10]`) is how fast they go on: `1` runs a full cycle in 35 minutes, `0` keeps them still. Wind does not change it. Towers need a layer below the visitor or well above: `altitudeMeters` at most `1.5` or at least `7.5`.
- How far the clouds reach toward the horizon and how sharp their detail is are not manifest fields. A Scene sets them with `horizonReach` and `detail` in its [`cloudSea` group](#scene-decor-lights-decorlights-ldec-v1-and-scene-weather--sky-show-overrides).
- **Optional `contact` heightfield**: `{ "path", "sizeMeters": [w, d], "centerMeters": [x, z], "heightRangeMeters": [minY, maxY] }` (`sizeMeters` in `[8, 4000]`, `centerMeters` in `[-4000, 4000]`, `heightRangeMeters` in `[-200, 200]` with `maxY > minY`, grayscale image `<= 2048 px`).
- **Optional `light`**: `follow` (`"sun"`, `"moon"`, or `"none"`), fallback `azimuthDegrees` (`[-180, 180]`), `elevationDegrees` (`[-90, 90]`), `night` (`[0, 1]`), and linear RGB colors `color`, `skyZenith`, `skyHorizon`, `valleyTint` (each in `[0, 2]`).
- **Coexistence**: cannot coexist with root `water`, `shore`, `midground.water`, painted `clouds`, `celestial`, `nearOrbit`, or `blackHole`. Coexists with `midground.path`, `sky` (`stars`, `moon`), `environment.sunPath`, `fireflies`, `pointLights`, sound, and any paired Room.

#### View `weatherCloudsDefaultVisible`

Optional boolean on `destination.json` (`true` or `false`, default `false`). Sets whether Locus's volumetric 3D weather clouds start visible for the View before the visitor adjusts **Current Place → Clouds**.

#### Room `repeatableModules` (`locus.room.repeatable-modules.v1`)

Instances up to `16` reusable `.usdz` assemblies across `1...256` poses per module (`<= 512` total poses per Room) while loading each module USDZ once and sharing mesh, texture, and baked-irradiance GPU memory across every pose. Requires `minimumAppVersion >= "1.6.3"`.

- Each entry declares `id` (unique Package v2 identifier), `model` (package-relative `.usdz`), `poses` (`position` `[x, y, z]` in `[-2000, 2000]`, optional `yawDegrees` in `[-360, 360]` or mutually exclusive `rotationDegrees` `[rx, ry, rz]`, optional `scale` in `(0, 100]`, optional `castShadow` boolean), plus optional `shadowCutoffMeters` (`[0, 1000]`, default `30.0` m), `bakedIndirect` (`entities`, `mode`, `irradianceScale`, `image` or `layers` referencing Room `lighting.luminaireGroups`), and `luminaireBindings` (`1...16` `{ luminaireGroupID, entities }` entries disjoint from `bakedIndirect.entities`).

#### Room `atmosphericMist` (`locus.room.atmospheric-mist.v1`)

Blends distant opaque geometry in both `scene.usdz` and `repeatableModules` into the active View's horizon/cloud haze in world space. Requires `minimumAppVersion >= "1.6.3"`.

- **Required**: `startDistanceMeters` (`[0, 1000]`) and `endDistanceMeters` (`> startDistanceMeters`, `<= 2000`).
- **Optional**: `maxOpacity` (`[0, 1]`), `curveExponent` (`[0.25, 4.0]`), `horizonHeightMeters` (`[-500, 500]`), `heightFalloffMeters` (`(0, 500]`), `tint` (`[r, g, b]` in `[0, 2]`), and `tintStrength` (`[0, 1]`, requires `tint`).

#### Room luminaire-linked ambient animations (`ambientAnimations[].luminaireGroupID`)

An entry in Room `ambientAnimations` may optionally set `luminaireGroupID` to one of the Room's `lighting.luminaireGroups[].id` values so its motion tracks that luminaire group's on/off state. Requires `minimumAppVersion >= "1.6.3"`.

### Underwater Views and Room interiors

[Complete package](locusplace-format/#underwater-views-and-room-interiors) ·
[Underwater tutorial](../underwater/) ·
[`destination.json → flexibleMotion`](../schemas/flexible-motion-v1.schema.json) ·
[`space.json → underwaterInterior`](../schemas/room-underwater-interior-v1.schema.json)

### Locus 2.0.2 View additions

#### View `waterShimmer` motion fields (`locus.view.water.shimmer.motion.v1`)

Setting `destination.waterShimmer.version` to `2` opts a photographic panorama into panorama-space water motion (`minimumAppVersion >= "2.0.2"`, declares both `locus.view.water.shimmer.v1` and `locus.view.water.shimmer.motion.v1`). Validated by `tools/water_shimmer_contract.py`.

- **`mask`** (required): 2:1 equirectangular RGB8 PNG (up to 2048 px on either axis, raw data without color profiles). `R` is coverage, `G` controls fine surface detail, and `B` weights crest light.
- **`flowMap`** (required, distinct from `mask`): vertically stacked 3-band RGB8 PNG of three equal 2:1 fields (`M` mean velocity, `S` sine coefficient, `C` cosine coefficient; `R`/`G` decode as `0.006 * (byte - 128) / 255`; top-band `B` stores blend phase `byte / 255`).
- **Optional**: `flowSpeed` (`0..5`, default `1`), `flowStrength` (`0..3`, default `1`), and `glitterStrength` (`0..3`, default `1.85`). Version 1 wind, altitude, swell, chop, lagoon, and surf keys are omitted.

#### Room clearance and submerged geometry in `bed.deepening`

Inside `water.bed.deepening` (when using a disc, positive bed depth, tiled bed, and `blend.roomKeepOut: true`, without shoreline/contact/reflection/glow), Locus 2.0.2 adds two optional metre fields:

- **`roomClearanceMeters`** (`1..100`): limits radial deepening outside the visible Room's yawed keep-out bounds so the submerged shelf stays raised near the Room.
- **`geometryRadiusMeters`** (`1..100`, at most `startMeters` and half the disc diameter, requires `midground.path`): transmits real submerged midground terrain near the region origin and fades back to the refracted textured bed between 70% and 100% of the radius.

### Locus 2.0.0 View, Room, and Scene capabilities (protocol 1.7.1)

#### View standalone sky mask (`skyMask`, `locus.view.sky-mask.v1`)

`destination.skyMask` supplies a standalone 2:1 equirectangular grayscale PNG sky mask (white = sky, black = terrain/horizon) for terrestrial Views that do not declare a procedural `sky` block. This allows Locus 2.0.0+ to render universal 3D volumetric weather clouds, rain, and snowfall cleanly behind the View's horizon silhouette. Requires `minimumAppVersion >= "1.7.1"`.

- Must be a relative `.png` path decoding as a positive 2:1 grayscale PNG (`colorType == 0`), counted against the View's image pixel budgets.
- Cannot coexist with `sky`, `celestial`, `nearOrbit`, or `blackHole`.

#### View terrestrial sky body (`sky.body`, `locus.view.sky-body.v1`)

Inside a terrestrial procedural `sky` block (alongside `sky.mask` and optionally `sky.stars` / `sky.aurora`), `sky.body` places a live cosmic body in the night sky. Mutually exclusive with `sky.moon`, and rejected on `celestial` skies. Validated by `tools/procedural_sky.py`.

- **`kind`** (required): `"blackHole"` or `"planet"`.
- **`preset`**: optional `"eventHorizon4x"` when `kind` is `"blackHole"`.
- **`sourceViewID`**: required non-empty View ID when `kind` is `"planet"` (references the planet's surface/atmosphere source View); optional string for `"blackHole"`.
- **Optional placement and tuning**: `azimuthDegrees` (`[-180, 180]`), `elevationDegrees` (`[-20, 85]`), `angularDiameterDegrees` (`[3.0, 28.0]`), `rollDegrees` (`[-180, 180]`), `rotationSpeed` (`[0.0, 4.0]`), `skyDriftDegreesPerSecond` (`[0.0, 0.25]`), `sunAzimuthDegrees` (`[-180, 180]`), `sunElevationDegrees` (`[-60, 60]`), `brightness` (`[0.25, 2.0]`), `flowSpeed` (`[0.25, 3.0]`), `doppler` (`[0.0, 1.0]`), `glow` (`[0.0, 2.0]`), `flares` (`[0.0, 2.0]`).

#### View high-altitude water shimmer (`waterShimmer`, `locus.view.water.shimmer.v1`)

`destination.waterShimmer` renders panorama-space animated ocean swells, live sun/moon glitter, shallow turquoise lagoon sparkles, rhythmic outer-reef surf breathing, and optional winding canyon river flow over high-altitude 12K panoramas. Requires `minimumAppVersion >= "1.7.1"`. Validated by `tools/water_shimmer_contract.py`.

```json
{
  "waterShimmer": {
    "version": 1,
    "mask": "water-shimmer-mask.png",
    "altitudeMeters": 1800,
    "windMetersPerSecond": 7.0,
    "windTowardDegrees": 65.0,
    "swellScaleMeters": 460.0,
    "chopScaleMeters": 180.0,
    "swellStrength": 0.68,
    "glitterStrength": 1.85,
    "lagoonStrength": 0.58,
    "surfStrength": 0.78
  }
}
```

- **Required**: `version` (`1`), `mask` (relative `.png`, `<= 2048 px` max dimension; RGB channels: `R` = deep ocean, `G` = shallow lagoon, `B` = outer reef breaking surf).
- **Optional river flow map**: `flowMap` (relative `.png`, `<= 2048 px`; `RG` = downstream tangent in equirectangular UV space encoded as `0.5 + 0.5 * v`, `B` = river water mask), `flowStrength` (`[0, 3.0]`, default `1.0` when `flowMap` is set), `flowSpeed` (`[0, 5.0]`, default `1.0`).
- **Optional tuning**: `altitudeMeters` (`[50, 12000]`, default `1800`), `windMetersPerSecond` (`[0, 40]`, default `7.0`), `windTowardDegrees` (`[-180, 180]`, default `65.0`), `swellScaleMeters` (`[40, 2000]`, default `460`), `chopScaleMeters` (`[12, 400]`, default `180`), `swellStrength` (`[0, 3.0]`, default `0.68`), `glitterStrength` (`[0, 3.0]`, default `1.85`), `lagoonStrength` (`[0, 3.0]`, default `0.58`), `surfStrength` (`[0, 3.0]`, default `0.78`).

#### View midground atmospheric mist (`midground.atmosphericMist`, `locus.view.midground.atmospheric-mist.v1`)

Evaluates world-space distance, height-falloff, and forward solar Mie-scattering mist inside `SunPathMidground*` shaders. Requires `midground.path`, `environment.sunPath.light.midground == true`, and `minimumAppVersion >= "1.7.1"`.

- **Required**: `startDistanceMeters` (`[0, 1000]`) and `endDistanceMeters` (`> startDistanceMeters`, `<= 4000`).
- **Optional**: `maxOpacity` (`[0, 1]`), `curveExponent` (`[0.25, 4.0]`), `horizonHeightMeters` (`[-500, 500]`), `heightFalloffMeters` (`(0, 2000]`), `tint` (`[r, g, b]` in `[0, 2]`), `tintStrength` (`[0, 1]`, requires `tint`), and `sunScattering` (`[0, 1]`, default `0.0`, forward solar Mie scatter through mist).

#### View midground real-time sun shadow map (`midground.sunShadowMap`, `locus.view.midground.sun-shadow-map.v1`)

Drives real-time 24-hour moving shadows across opaque/blended 3D midground geometry via 10 unrolled heightmap/canopy raymarch taps without enabling per-triangle shadow casting on dense midground meshes. Requires `midground.path`, `environment.sunPath.light.midground == true`, and `minimumAppVersion >= "1.7.1"`.

- **Required**: `path` (relative grayscale, RGB, or RGBA `.png`, centred on midground local `(0, 0)` with `u = localX / spanMeters + 0.5` and `v = localZ / spanMeters + 0.5`; `R` = normalized solid occluder height, `G` = canopy height, `B` = canopy density `[0, 1]`), `spanMeters` (`(0, 4000]`), `maxHeightMeters` (`(0, 1000]`).
- **Optional**: `baseHeightMeters` (`[-1000, 1000]`, default `0`), `strength` (`[0, 1]`, default `0.75`), `softnessMeters` (`[0.1, 50]`, default `2.5`), `projectCasters` (boolean, default `false`; Locus 2.0.2).
- **`projectCasters`**: draws the real outline of the `midground.shadowCasterEntities` meshes on the ground instead of reading the height map, so leaves and railings cast their own shape. Contact shadows stay sharp and high canopies turn soft. It needs `shadowCasterEntities` and `minimumAppVersion` `2.0.2`. Keep the PNG: it is still required, and Locus uses it when the casters exceed 200,000 triangles. Place canopy casters at their real height, let them reach beyond `spanMeters` for low sun, and split wide ones into compact entities.

```json
"midground": {
  "path": "midground.usdz",
  "terrainEntities": ["Terrain"],
  "sunShadowMap": {
    "path": "shadow-height.png", "spanMeters": 120, "maxHeightMeters": 14,
    "strength": 0.75, "softnessMeters": 2.5, "projectCasters": true
  },
  "shadowCasterEntities": ["Tree_Caster", "Fence_Caster"],
  "atmosphericMist": {
    "startDistanceMeters": 60, "endDistanceMeters": 900, "maxOpacity": 0.55,
    "horizonHeightMeters": 0, "heightFalloffMeters": 80, "sunScattering": 0.35
  }
}
```

#### View midground Room shadow casters (`midground.shadowCasterEntities`, `locus.view.midground.shadow-casters.v1`)

Non-empty array of `1...32` unique, non-overlapping entity-name prefixes matching non-terrain prims in `midground.path` (disjoint from `midground.terrainEntities`). Requires `midground.path` and `minimumAppVersion >= "1.7.1"`. At load, matching subtrees are detached from the View portal midground and mirrored into a main-scene shadow-caster rig so low-poly proxy trunks, canopies, or cliffs cast real-time moving directional sun shadows onto the paired Room's decks, roofs, and furnishings.

#### View `skyRadiusMeters` terrestrial default

Terrestrial Views (without `celestial`, `nearOrbit`, or `blackHole`) now default to `1600` m sky radius (`80...1600` m range) to support deep multi-layer parallax worlds with 3D midground and horizon standees.

#### Scene Decor Lights (`decorLights`, `LDEC v1`) and Scene weather / sky show overrides

- **`decorLights`** (Locus 2.0.0+ / protocol `1.7.1`): Scene packages (`catalog/scenes/<id>/scene.json`) may attach an `LDEC v1` light track (`path` `.ldec` `<= 4 MiB`, `title`, optional `yardViewIDs` `1...16`, optional `localizations`) bound to the Scene's `roomID`. Built, inspected, and previewed with `tools/decor_lights.py`. See [Decor Lights](locusplace-format/#decor-lights-decorlights-app-171) and [`schemas/locusplace-scene-v1.schema.json`](../schemas/locusplace-scene-v1.schema.json).
- **Scene `overrides.viewAdjustments`** (set `"minimumAppVersion": "2.0.0"` for Scenes relying on 2.0 weather or built-in Sky Shows, or `"2.0.1"` for Scenes bundling top-level `droneShow` / `fireworks` or relying on `eclipse` / `sunCycle` orbit and horizon controls. Author only valid known fields and coherent combinations: the packer and schema reject invalid known fields and simultaneous active rain and snow even though the runtime may clamp or ignore them when decoding):
  - `rain`: universal Rain and Snowfall on terrestrial Views — `level` (`"off"`, `"light"`, `"moderate"`, `"heavy"`, `"storm"`), `snow` (`"off"`, `"light"`, `"moderate"`, `"heavy"`, `"blizzard"`; set at most one active), `soundStyle` (`"gentle"` default, `"glass"`, `"roof"`), `soundVolume` (`0..1`, factory default `0.25`), and `lightning` object (`enabled`, `frequency` `0..1`, `distanceKilometers` `0.5..5`, `flashBrightness` `0..1`; author only with active rain).
  - `droneShow`: Drone Show override — `enabled`, `showID` (`"living-earth"`, `"drone-fireworks"`, or `"scene"` when top-level `droneShow` is bundled in Locus 2.0.1+), `placement` object (`azimuthDegrees` `-180..180`, `headingDegrees` `-180..180`, `distanceMeters` `40..600`, `altitudeOffsetMeters` `-40..80`, `stageMode` `"sky"` or `"courtyard"`, optional `anchorMeters` `[x, y, z]` in `-600..600` and `worldScale` `0.1..8.0`), `brightness` (`0.25..1.5`), `repeatMode` (`"once"`, `"loop"`, `"interval"`), `repeatIntervalMinutes` (`1..60`), `musicEnabled`.
  - Night-sky top-level overrides (`nightSky` is not a capability group): `realSkyEnabled`, `realSkyLatitudeDegrees`, `realSkyLongitudeDegrees`, `realSkyPlaceID`, `realSkyTimeOffsetHours`, `starBrightnessOverride` (`0.25..2`), `starAzimuthOverride` (`-180..180`), `milkyWayStyleOverride` (`"realistic"` | `"vivid"`), `milkyWayBrightnessOverride` (`0..2`), `moon*Override`, and `aurora*Override`.
  - `capabilityOverrides.groups` (optional `numbers`, `flags`, `colors`, `choices` maps):
    - `eclipse` (Locus 2.0.1+): `choices` `kind` (`"solar"`, `"lunar"`), `playbackMode` (`"cinematic"` default, `"realTime"`); `flags` `isPlaying` (default `true`; runtime-saved `isFinished`, `weatherOverridden`); `numbers` `timelineVersion` (`1..2`, default `2`), `progress` (`0..1`), `durationSeconds` (`30..600`, default `180`), `anchorHour` (`0..24`), `trajectoryTiltDegrees` (`-45..45`), `solarRadiusRatio` (`1.03..1.05`), `danjon` (`0..4`; plus runtime-saved alignment/clock fields).
    - `cloudSea`: `flags` `visible`, `enabled` (`baseDeck` deprecated and ignored); `numbers` `altitude` (`-250..250`), `coverage` (`0..1`), `opacity` (`0.2..1.0`), `horizonReach` (`1.5..15.0`), `detail` (`0.4..1.5`), `wind` (`0..40`), `direction` (`-360..360`).
    - `mist`: `flags` `enabled`; `numbers` `density` (`0..1`), `startDistance` (`0..1000`), `heightFalloff` (`1..2000`), `sunScattering` (`0..1`).
    - `skyBody`: `choices` `mode` (`"off"`, `"moon"`, `"blackHole"`, `"planet"`), `planetID`; `numbers` `azimuth` (`-180..180`), `elevation` (`-20..85`), `size` (`3..28`), `brightness` (`0.25..2`), `flowSpeed` (`0.25..3`), `doppler` (`0..1`), `glow` (`0..2`), `flares` (`0..2`), `roll` (`-180..180`), `driftSpeed` (`0..0.25`), `rotationSpeed` (`0..4`), `sunAzimuth` (`-180..180`), `sunElevation` (`-60..60`).
    - `fireworks`: `flags` `enabled`, `musicEnabled`; `choices` `program` (`"golden-cascade"`, `"quiet-evening"`, or `"scene"` when top-level `fireworks` is bundled in Locus 2.0.1+), `repeatMode` (`"once"`, `"loop"`, `"interval"`); `numbers` `sound` (`0..1`), `distance` (`12..1200`), `repeatIntervalMinutes` (`1..60`), `intervalScale` (`0.25..4`), `brightness` (`0.25..1`), `direction` (`-180..180`), `height` (`-45..15`).
    - `meteors`: `flags` `enabled`; `numbers` `interval` (`1..60`), `brightness` (`0.25..2`).
    - `sunCycle`: `flags` `automatic`, `disc`; `choices` `horizon` (`"terrainRidge"` | `"seaLevel"`, Locus 2.0.1+); `numbers` `duration` (`60..86400`), `hour` (`0..24`), `latitude` (`-90..90`, Locus 2.0.1+), `season` (`0..360`, Locus 2.0.1+), `elevation` (`10..85`, legacy sine-arc noon altitude), `direction` (`-180..180`, horizontal azimuth offset rotating the solar arc independently of the panorama), `sunElevation` (`-18..85`, pins the geometric altitude of the sun disc, directional sunlight, shadows, and sky sun position while `hour` and time scrubbing still sweep azimuth horizontally—enabling constant-altitude horizontal sun motion or lifting a sunrise disc above a tall ridge), `dayPhaseElevation` (`-18..60`, decouples atmospheric sky tint, golden-hour warmth, lighting phase, and star visibility from `sunElevation`), `goldenHour` (`0..2`, extra low-sun warmth boost), `haze` (`0..1`), `skyExposure` (`0.25..4`), `night` (`0..1000`), `discSize` (`0.001..5`), `discIntensity` (`0..20`); `colors` `discColor` (`[r, g, b]` in `0..1`).
    - Also `stars`, `twilight`, `moon`, `aurora`, `aurora-band/0..3`, `shore`, `clouds`, `water/<regionID>`, `flowingWater/<index>`, `fireflies/<volumeID>`, `pointLights`, `breeze`, `celestial`, `orbit`, `blackHole`, `animation/<id>`, and `interactive/<id>`.

Rain and cloud-sea Scene `viewAdjustments`:

```json
{
  "rain": {
    "level": "moderate",
    "soundStyle": "roof",
    "soundVolume": 0.25,
    "lightning": { "enabled": true, "frequency": 0.4, "distanceKilometers": 2.5, "flashBrightness": 0.65 }
  },
  "capabilityOverrides": {
    "groups": {
      "cloudSea": { "numbers": { "altitude": -22.0, "horizonReach": 8.0, "detail": 1.0 } }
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
    "showID": "drone-fireworks",
    "placement": {
      "azimuthDegrees": 0,
      "headingDegrees": 0,
      "distanceMeters": 360,
      "altitudeOffsetMeters": 29,
      "stageMode": "sky"
    },
    "brightness": 1.0,
    "repeatMode": "interval",
    "repeatIntervalMinutes": 10,
    "musicEnabled": false
  },
  "capabilityOverrides": {
    "groups": {
      "mist": {
        "flags": {
          "enabled": true
        },
        "numbers": {
          "density": 0.35,
          "startDistance": 40,
          "heightFalloff": 120,
          "sunScattering": 0.25
        }
      },
      "skyBody": {
        "choices": {
          "mode": "blackHole"
        },
        "numbers": {
          "azimuth": 15,
          "elevation": 22,
          "brightness": 1.0
        }
      },
      "fireworks": {
        "flags": {
          "enabled": true
        },
        "choices": {
          "program": "golden-cascade",
          "repeatMode": "once"
        },
        "numbers": {
          "distance": 450,
          "sound": 0.75
        }
      },
      "meteors": {
        "flags": {
          "enabled": true
        },
        "numbers": {
          "interval": 5,
          "brightness": 1.1
        }
      }
    }
  }
}
```

#### Room still pools, weather surfaces, and shadow reception

- **Still pools (`water.regions`)**: Room water with a short `waveLengthMeters` skips empty long-wavelength ocean FFT cascades after initial spectrum clear and renders clean rain-ring ripples when Rain is active.
- **Shadow reception**: Room materials with sun depth writes automatically receive real-time directional sun shadows cast by a paired View's `midground.shadowCasterEntities`.
- **Glide terrain following and collision**: Glide follows floor and terrain surfaces automatically with optional **Stop at Walls & Floors** (no separate Walk mode selector); keep doorways, terraces, and floor transitions clean and unobstructed.

## Legacy/simple flat ZIP compatibility

The flat format documented below remains accepted for simple imports and for
the existing public examples and tools. It contains exactly one Room or one
View, has no authored package or content identity, and receives a new UUID on
every import. Use complete Package v2 when stable identity, in-place updates,
bundled Experiences, or the feature-complete content model matters.

In this compatibility format, v1 remains supported and immutable; v2 adds
visitor-controlled Room lighting metadata and a View condition that suggests
the light switch's initial position; Room v3 adds Room-owned baked indirect
light and bounded authoring limits; Room v4 adds independently controlled USDZ
animations with saved playback speed and randomized replay intervals; Room v5
adds explicit rendering roles and spotlight directions; Room v6 adds authored
seat groups; Room v7 adds looping video surfaces; Room v8 adds illuminated
surfaces and an explicit view-forward yaw; Room v9 adds particle effects;
Room v10 adds per-lamp baked light layers; Room v11 (Locus 1.4.5) allows
omitting or declaring multiple `viewOpenings`; Room v12 (Locus 1.4.5) adds
`viewGroundFootprint`; and Room v13 (Locus 1.4.5) adds
`viewGroundFootprint.bottomHeightsMeters`. All of those compatibility
versions use the same flat ZIP layout. These `formatVersion` numbers apply only
to a flat `space.json`: a complete Package v2 Room's `space.json` keeps
`formatVersion: 2` and declares the same fields directly, with the matching
`minimumAppVersion` in `locusplace.json`. Package-v2-only Room fields such as
`water`, `viewGroundFloorOffsetMeters`, `viewGroundKeepOut`,
`viewMidgroundVisibility`, `textureFlow`, `flowingWater`, and `tvs` cannot be
carried by a flat Room ZIP.

Locus 1.1.4 adds an optional `sound.json` sidecar: a Room or a View may carry
its own audio, independently of everything above. An older Locus refuses the
extra files rather than installing a place with its sound silently missing.

A flat compatibility archive contains exactly one Room or one View. It is an
ordinary `.zip` file with all files at the ZIP root. Unlike complete Package
v2, it does not contain `locusplace.json`, a `catalog/` tree, an Experience, or
an author-chosen asset ID.

Locus assigns a new UUID when it imports an asset. `displayName` is
user-visible copy, may repeat, and is not an identity. Importing the same ZIP
twice creates two assets with different UUIDs and the same display name.

## Flat compatibility Room ZIP

The five files are all required:

```text
room.zip
|-- space.json
|-- provenance.json
|-- teleport-points.json
|-- scene.usdz
|-- thumbnail.jpg
|-- sound.json         optional, Locus 1.1.4
`-- forest-air.m4a     one or more, only with sound.json
```

`space.json` contains the Room metadata. It does not name files or contain an
ID:

```json
{
  "formatVersion": 1,
  "displayName": "My Room",
  "caption": "A quiet two-seat room.",
  "previewCamera": {
    "yawDegrees": 0,
    "pitchDegrees": -8,
    "zoom": 0.8
  },
  "seatedOrigin": {
    "translationMeters": [0, 0, 0],
    "orientationXYZW": [0, 0, 0, 1]
  },
  "safeHeadVolume": {
    "centerMeters": [0, 1.25, 0],
    "sizeMeters": [1.2, 1, 1.2]
  },
  "viewOpenings": [
    {
      "id": "surroundings",
      "transform": {
        "translationMeters": [0, 1.25, -2],
        "orientationXYZW": [0, 0, 0, 1]
      },
      "widthMeters": 4,
      "heightMeters": 2.5
    }
  ],
  "spatialAdaptation": {
    "wallEntities": ["Rear_Wall"],
    "roofEntities": ["Roof"],
    "deskEntitiesByTeleportID": {
      "seat.window": "Window_Desk_Top"
    },
    "deskGroupEntitiesByTeleportID": {
      "seat.window": "Window_Desk_Group"
    }
  }
}
```

`caption`, `previewCamera`, and `spatialAdaptation` are optional. Before
`formatVersion: 11` (Locus 1.4.5), every Room must have exactly one View
opening; from `formatVersion: 11`, `viewOpenings` may be omitted or declare
multiple unique openings. Every Room needs at least one teleport point. Coordinates
are right-handed meters with +Y up and -Z forward. Quaternions are
`[x, y, z, w]`. `anchorXZ` values are normalized into the Room bounds.

`teleport-points.json` has this shape:

```json
{
  "formatVersion": 1,
  "points": [
    {
      "id": "seat.window",
      "title": "Window Desk",
      "anchorXZ": [0.45, 0.55],
      "sourceFloorOffset": 0,
      "eyeHeight": 1.15,
      "yawRadians": 3.1415927
    }
  ]
}
```

A teleport point's `id` or `title` naming Left or Right names that side from
the seated visitor's own perspective, not an outside observer's — the `right`
seat of such a pair sits to the sitter's right hand. This is authoring
guidance, not a schema field: it only affects how you choose `anchorXZ` and
`yawRadians` for the two points, so their relative positions actually match a
sitter's left and right.

`scene.usdz` is a self-contained, meter-scale, +Y-up USDZ. Its ZIP members are
stored without compression and it must pass `usdchecker --arkit`.
In a flat Room ZIP, `thumbnail.jpg` is required and must decode as JPEG or PNG
image data. Locus does not capture a missing thumbnail during import. A
complete Package v2 Room's `thumbnail` field is optional; without it, the Room
card shows a fallback glyph.

### Room lighting (formatVersion 2)

A Room without lighting keeps `formatVersion: 1` and omits `lighting`; Locus
shows no light switch or Room lighting settings and builds no runtime rig. A
Room that declares lamps uses `formatVersion: 2` and adds:

```json
"lighting": {
  "luminaireGroups": [
    {
      "id": "desk-pendant",
      "displayName": "Desk Pendant",
      "entities": ["Desk_Pendant_Glow"],
      "nearTeleportIDs": ["seat.window"],
      "authoredColor": {"mode": "temperature", "kelvin": 2700},
      "controls": {
        "brightnessEVRange": [-4, 1],
        "temperatureKelvinRange": [2000, 6500],
        "supportsFullColor": false
      },
      "proxy": {
        "type": "spot",
        "anchorEntity": "Desk_Pendant_Anchor",
        "intensityLumens": 900,
        "attenuationRadiusMeters": 3.5,
        "colorTemperatureKelvin": 2700,
        "innerAngleDegrees": 30,
        "outerAngleDegrees": 65,
        "castsShadow": false
      }
    }
  ]
}
```

Each group is one independently controlled logical lamp/circuit. Keep `id`
stable across Room revisions; split separately controllable physical lamps into
separate groups. Every entity and anchor must resolve in the delivered USDZ.
`authoredColor` is either `temperature` plus `kelvin`, or `srgb` plus three
components. Full color and color temperature are per-light capabilities, never
Room-wide controls. New public Rooms do not author condition-to-intensity
tables.

Set `"showsHoverHighlight": false` on an individual `luminaireGroups[]`
entry (Locus 2.0.1+) to keep its fixtures pinchable without a visible gaze
highlight (for example, neon signs). Omission or `true` preserves existing
hover feedback. Only Booleans are valid; explicit `null` is rejected. Older
strict flat ZIP importers may reject the extra key.

`nearTeleportIDs` is optional. When present, it must be a non-empty unique list
of authored teleport IDs and only the group's bounded direct proxy is active at
those seats. An enabled fixture's emissive body remains visible from every
seat. Omitting the field makes the direct proxy available throughout the Room.

### Room indirect lighting (formatVersion 3)

A newly authored Room that simulates artificial diffuse bounce uses
`formatVersion: 3`. It keeps the v2 `luminaireGroups` and adds one or more
opaque receiver subtrees:

```json
"lighting": {
  "luminaireGroups": ["... v2 group objects ..."],
  "bakedIndirect": {
    "entities": ["Locus_BakedIndirect"]
  }
}
```

Format v3 may replace a group's legacy `proxy` object with a non-empty
`proxies` array when one logical switch drives multiple physical emitters. For
example, a paired dining pendant remains one control but authors one downward
spot per shade. Do not write both spellings in the same group.

Every named subtree must resolve exactly once in `scene.usdz` and contain
positive-emissive PBR materials. The subtree is an authored low-frequency
indirect layer: include broad opaque floors and walls;
exclude glass, water, luminaire glow meshes, and other transparent or
transmissive materials. Also exclude a ceiling, tabletop, or other receiver
when the combined atlas would paint a recognizable fixture-specific halo that
cannot follow that fixture's individual switch; bounded proxies own those local
pools. A dedicated second UV atlas is recommended so indirect
light does not replace the receivers' base PBR texture coordinates. The exact
delivered atlas must be denoised or deterministically low-pass filtered at its
final authored emission strength; visible fireflies or high-frequency speckle
are invalid for this deliberately low-frequency layer. Each Room owns that
baseline strength, while the app owns only the documented EV multiplier.

The Room Lights master switch controls the indirect layer. Overall Room EV uses
the app-owned `-4...+4 EV` range and scales it by `2^overallEV`;
individual-light enable, EV, temperature, and color do not recolor or
double-count the shared bounce. This lets the overall control simulate changing
room response while direct lamp controls remain local. Overall and per-light EV
are combined and clamped to `-4...+4 EV` before rendering.

For v3, every proxy is at most 10,000 lumens and every authored per-light
brightness range stays inside `-4...+1 EV`. These are hard package bounds, not
recommended intensities; functional indoor proxies normally begin around
700–1,500 lumens with a
2.5–3.5 m reach. Locus still accepts v2 archives using the older wider numeric
contract and safely normalizes them during import; locked v2 bytes are never
rewritten. `bakedIndirect` requires Room v3 or later.

### Authored rendering and spotlight direction (formatVersion 5)

Room v5 requires a Locus build that supports this format. Use the final exported
USDZ as the material reference: Locus preserves its supported PBR values and
texture/UV connections. Object names, mesh dimensions, and imported Room IDs do
not select material presets. A frosted panel remains frosted, even if its name
contains `glass`.

| Authored input | Supported behavior |
| --- | --- |
| Meshes, metric transforms, normals, UV sets | Loaded from the USDZ; visitor placement applies to the Room root. |
| USD Preview Surface base color, roughness, metallic, specular, normal, clearcoat, clearcoat roughness, opacity | Retained as exported, including supported connected textures. Export a Preview Surface network; bake procedural nodes to maps. |
| Emission | Retained. Declared lamp groups may scale emission and apply the visitor's color choice; color changes retain the emission map. Declared baked indirect receivers scale emission only. |
| Transparent surfaces | Opacity blending; this is not a promise of physical transmission, refraction, caustics, or order-independent layered glass. Inspect intersecting transparent surfaces in Locus. |
| Reflections | The selected View supplies distant environment lighting. This does not capture the Room interior or provide spatially exact mirrors. |
| Object animation | The embedded transform clips and optional experimental controls described below. Arbitrary material animation and procedural shader nodes require target-renderer validation and are not part of this contract. |

The optional `rendering` object contains both arrays, even when either is empty:

```json
"rendering": {
  "softenedReflectionEntities": ["Panel_927"],
  "uiFadeEntities": ["Furniture_412"]
}
```

Each entry names one unique exported entity and its descendants. Names are
case-sensitive, nonempty, at most 200 UTF-8 bytes, and unique within each array.
Do not name both an ancestor and its descendant within the same array. A
missing, ambiguous, overlapping, or geometry-free binding fails Room loading
with the affected entity name.

- `softenedReflectionEntities` opts those subtrees into an environment source
  that retains the View's vertical brightness distribution while averaging
  its horizontal detail. This can avoid recognizable distant landmarks in
  glazing; it has no horizontal reflection detail, is not a Room reflection,
  and never changes material roughness, coatings, or opacity.
- `uiFadeEntities` permits temporary fading when that subtree blocks the
  visitor's windows. Declare furniture deliberately and keep structure out
  unless fading that structure is intended. A fade multiplies existing entity
  opacity and restores it afterward. Keep animated opacity on a child of a
  static fade root so two controls do not write the same component.

Omitting `rendering` grants neither opt-in. An empty array also grants nothing.
Locus does not infer permission from names or a size threshold.

Every v5 `spot` proxy requires `direction`: a finite unit vector in the Room's
exported +Y-up coordinates. For example, `[0.6, -0.8, 0]` points down and toward
+X; `[0, -1, 0]` points straight down. The anchor supplies position only.
Rotating or scaling its mesh does not reinterpret this vector. Derive it from
the authored light's emission axis during export. `point` proxies must omit
`direction`. The existing lumens, radius, active-light, shadow, and adjustment
budgets continue to apply.

Rooms v1–v4 remain importable. A legacy spot without `direction` keeps its
specified downward default; use v5 to declare another direction. Legacy
packages receive no implicit rendering roles, and their material inputs are
preserved. If an older clear-glass asset exhibits the known colored center in
a sun highlight, correct the unused clearcoat roughness in its editable source
and re-export; Locus does not rewrite connected maps or apply a blanket patch
to imported materials. The tested uncoated-glass correction is clearcoat
roughness 0.2, with the intended base roughness and opacity retained. Intentional
coatings and animated inputs need separate evaluation.

`spatialAdaptation.wallEntities` and `roofEntities` are validated references;
they do not hide or cut the virtual architecture. Room Portal operates on the
visitor's tracked real walls, independently of this virtual geometry. The current
product can open multiple walls, but not the real ceiling. Only the explicit desk mapping connects
a virtual tabletop to desk alignment and desk passthrough.

### Ambient animations (formatVersion 4)

A Room whose USDZ contains independently playable environment animation uses
`formatVersion: 4` and adds a non-empty `ambientAnimations` array:

```json
"ambientAnimations": [
  {
    "id": "plant-breeze",
    "displayName": "Plant Breeze",
    "entityName": "Ambient_CloudFan_Breeze",
    "animationName": "default subtree animation",
    "isEnabledByDefault": true,
    "defaultSpeed": 1,
    "speedRange": [0.5, 1.5],
    "defaultIntervalRangeSeconds": [0, 0],
    "intervalRangeSeconds": [0, 60]
  }
]
```

`entityName` resolves one subtree in `scene.usdz`; `animationName` resolves one
animation in that entity's animation library. Each ID is stable and unique.
Speed is a multiplier inside `0.25...2`. Interval is the pause after a complete
play: `[0, 0]` means replay immediately and therefore run continuously; any
other range samples a fresh random delay after every completion. Both interval
ranges are ordered seconds between 0 and 3,600, and the default endpoints must
fit inside the adjustable range.

The Room motion tile in Quick Controls and Settings › Current Place › Motion
operate on the same session values. Motion can save each animation's switch,
speed, and interval as that Room's defaults on the current device. Format v1-v3 Rooms cannot declare this field and keep
their existing behavior unchanged.

### How desk alignment identifies a desk

Locus does not inspect USDZ geometry and guess which object looks like a desk.
A Room author identifies the virtual tabletop explicitly by mapping a teleport
ID to the exact exported entity name in
`spatialAdaptation.deskEntitiesByTeleportID`. For the example above,
`seat.window` must also be the `id` of a point in `teleport-points.json`, and
`scene.usdz` must contain an entity named exactly `Window_Desk_Top`. A shared
table may be mapped from several seat IDs. If a seat has no mapping, it remains
usable as a teleport, but it is a first-class **lounge seat**: it never
measures or aligns a real desk and never offers desk passthrough. See
[Lounge seats and hideable desks](#lounge-seats-and-hideable-desks). There is
currently no in-app surface picker that creates a desk mapping after import.

Make the mapped entity the tabletop itself or a tightly bounded tabletop slab,
not the complete desk-and-chair hierarchy. Locus uses that entity's recursive
visual bounds in its own frame to derive the surface height, oriented width and
depth, and yaw. Keep legs, chairs, lamps, computers, plants, and loose props
outside the mapped entity's descendants; otherwise they can raise the measured
"top" or enlarge the footprint. Use a stable, unique semantic name such as
`Window_Desk_Top`, keep the surface level and non-degenerate, and verify the
meter-scale, +Y-up result in the exported USDZ. Blender may remain Z-up while
authoring, but the exported entity must have one vertical axis and two
horizontal axes without tilt or shear.

Calibrate the seat and table together. Put the chair at a clear near edge rather
than diagonally off a corner, face it toward the tabletop and intended view,
keep the nearest reach zone clear, and use a realistic tabletop height—about
0.72–0.76 m is a practical starting range. Do not rely on runtime correction to
repair a badly placed asset: Locus refuses horizontal Room movement over 0.75 m
or vertical movement over 0.35 m.

The visitor's real desk is a separate measurement. On a physical Vision Pro,
Locus requests world sensing and filters horizontal ARKit planes, rejecting
floors and windows and preferring nearby, table-sized surfaces in front of the
visitor. The current basic table candidate is 0.2–1.0 m below the tracked head,
within 2.5 m, at least 0.09 m², at least 0.35 m on its short side, and no more
than 5:1 in aspect ratio; an unclassified surface must satisfy stricter mesh,
area, shape, and reach checks. A final match also rejects a physical near edge
farther than 1.25 m. These are real-room filters, not a way to discover the
virtual tabletop inside `scene.usdz`.

After a successful measurement, Locus turns the Room about the visitor to match
desk-edge direction, moves it along that edge normal to match reach, and matches
the tabletop height. Desk passthrough remains the visitor's separate **Show
desk** choice. If no trustworthy plane is found, Locus may move the authored
edge within reach using a bounded fallback, but it does not claim alignment or
open passthrough.

`tools/validate_locus_asset.py` checks the mapping shape, USDZ structure, and actual RealityKit entity bindings;
it does not prove that an entity name resolves to the intended tabletop.
Therefore import the exact validated ZIP and enter every mapped seat. Simulator
can exercise package loading, but real-table detection, alignment, passthrough
edges, scale, reach, and comfort require the exact delivered build on a physical
Vision Pro.

### Lounge seats and hideable desks

A sofa, daybed, bench, or other lounge seat may deliberately omit its entry in
`deskEntitiesByTeleportID`. From Locus 1.1.5 this is a first-class authoring
choice, not a gap to fill later: the seat enters directly at its authored
floor and eye height, never triggers real-desk measurement or alignment, and
never offers desk passthrough. Locus's in-app seat list shows no desk icon for
it (a seat that does have a desk mapping shows one). Do not point such a
seat's mapping at a nearby coffee table or side table just to give it a desk
icon — an intentionally unmapped lounge seat is correct as-is.

The optional `spatialAdaptation.deskGroupEntitiesByTeleportID` is unrelated to
lounge seats: it applies only to desk-backed seats that already have a
`deskEntitiesByTeleportID` mapping, and lets an author offer a **Hide Desk**
control for one. Its value names one authored entity per teleport ID — the
single root whose whole subtree is that seat's physical desk (top, legs, and
anything resting on it):

```json
"deskGroupEntitiesByTeleportID": {
  "seat.window": "Window_Desk_Group"
}
```

Rules Locus enforces:

- a key here must also have a `deskEntitiesByTeleportID` entry for the same
  teleport ID;
- the value must be non-blank, trimmed text;
- the named entity must resolve to exactly one entity in `scene.usdz`; and
- the seat's `deskEntitiesByTeleportID` surface entity must be a **descendant**
  of the named group entity — group and surface must name two different
  entities in the same subtree, not two unrelated names.

A Room that fails any of these at load time fails to load; there is no partial
fallback that silently drops the desk group and keeps the Room usable.

Hiding disables the whole named subtree — never a material, opacity, or
per-entity visibility trick, and never the alignment surface's own enabled
state, which stays untouched because only an ancestor above it is disabled.
Desk measuring, re-measuring, alignment, and the passthrough cutout all keep
working while the desk is hidden, because they read the same surface entity
named in `deskEntitiesByTeleportID`, unaffected by an ancestor's visibility. A
`lighting` luminaire group whose entities are *all* nested under a hidden desk
group's root also stops contributing its light while hidden; a group with only
some entities under that root is left alone entirely.

Only a seat with a `deskGroupEntitiesByTeleportID` entry offers Hide Desk.
Readers older than 1.1.5 simply do not decode this field: they still measure
and align the desk exactly as before, and never offer a way to hide it. In the
1.1.5 app and later, once a visitor turns Hide Desk on (from the Hide desk tile in
Quick Controls) it stays in effect for the rest of that immersive
visit, across seats, Rooms, and Views, and Settings can default every new
visit to starting with desks hidden.

### Seat groups (formatVersion 6)

A Room that declares `seatGroups` uses `formatVersion: 6`, which requires
Locus 1.2.0 or later; an older build refuses to import a grouped Room rather
than silently dropping the groups. The field belongs in `space.json`, beside
the existing Room metadata — `teleport-points.json` continues to own the
concrete teleport coordinates and IDs:

```json
"seatGroups": [
  {
    "id": "window-tables",
    "title": "Window Tables",
    "seatIDs": [
      "window-cafe-south",
      "window-banquette-south",
      "window-cafe-center",
      "window-banquette-center"
    ]
  },
  {
    "id": "coffee-bar",
    "title": "Coffee Bar",
    "seatIDs": [
      "coffee-bar-stool",
      "coffee-bar-stool-center",
      "coffee-bar-stool-south"
    ]
  }
]
```

Each group `id` is stable and unique, `title` is nonempty, and `seatIDs` is a
nonempty ordered list of existing authored teleport IDs. A seat cannot appear
in more than one group. Grouping only organizes the two-level navigation
picker: a client that sees groups presents **seating area → concrete seat**,
then keeps every ungrouped authored seat discoverable as a direct row. It
never changes a seat's identity, placement, desk alignment, Hide Desk
contract, or eye height. A seat intentionally left out of every group remains
a direct row, so a lone seat does not need a singleton group of its own; a
Room that omits `seatGroups` keeps the legacy flat seat list. A visitor's own
personal/custom seats are separate persisted additions and do not inherit
authored grouping.

### Room video surfaces (formatVersion 7)

A Room whose `scene.usdz` contains a named mesh-bearing entity for looping
video uses `formatVersion: 7` and adds `videoSurfaces` — the first author is
a fireplace's fire on a quad in the firebox:

```json
"videoSurfaces": [
  {
    "id": "fireplace-fire",
    "displayName": "Fireplace Fire",
    "entityName": "Fireplace_Fire_Video",
    "video": "fireplace-fire.mp4",
    "luminaireGroupID": "fireplace"
  }
]
```

A Room may declare at most 2 surfaces. `id` is lowercase letters, digits, and
hyphens only, 1–64 bytes, and unique among the Room's surfaces.
`displayName` and `entityName` are nonempty and at most 200 UTF-8 bytes.
`video` is a bare root `.mp4` filename (no path separators); the set of
`video` values across all surfaces must exactly match the `.mp4` files
present in the ZIP, so an unreferenced or missing video file fails import.
`entityName` must resolve to a mesh-bearing subtree of `scene.usdz`, checked
the same way as every other authored entity reference. The optional
`luminaireGroupID` must name one of this Room's `lighting.luminaireGroups`
entries; while that group is lit (its master switch on and not
force-disabled) the surface plays its video, and otherwise it shows its
restored authored material — the tied group does not need to contain the
surface's own entity. `videoSurfaces` requires Locus 1.2.1 or later; an
older build refuses to import a Room that declares it.

### Room illuminated surfaces and view-forward yaw (formatVersion 8)

A `lighting.luminaireGroups` entry may add `illuminatedEntities`, and a Room
may add a top-level `viewForwardYawRadians`; either one requires
`formatVersion: 8`.

`illuminatedEntities` names surfaces an author's own baked emissive texture
washes with that group's light — a wall lit by a hidden cove fixture, say —
as distinct from `entities`, which names the fixture subtree itself:

```json
"lighting": {
  "luminaireGroups": [
    {
      "id": "cove-light",
      "displayName": "Cove Light",
      "entities": ["Cove_Fixture_Glow"],
      "illuminatedEntities": ["Living_Room_Wall"],
      "controls": {"brightnessEVRange": [-4, 1], "supportsFullColor": false},
      "proxy": {
        "type": "point", "anchorEntity": "Cove_Fixture_Glow",
        "intensityLumens": 500, "attenuationRadiusMeters": 3,
        "castsShadow": false
      }
    }
  ]
}
```

When present, `illuminatedEntities` is non-empty, and none of its names may
repeat a name already used by that same group's `entities`, by another
group's `entities` or `illuminatedEntities`, or by `bakedIndirect.entities`;
none of it may be an ancestor or descendant of those same protected entities
either. An illuminated surface's material follows the group's master switch,
overall Room EV, and per-light enable/EV/color exactly like an `entities`
member's, but it is never a switch target itself (no hover or pinch), is
never hidden by `nearTeleportIDs` (which only ever scopes the direct proxy),
and is not considered by Hide Desk's "every entity under the hidden desk
root" rule.

`viewForwardYawRadians` is the model-space yaw — the same convention as a
teleport point's `yawRadians` — that faces the selected View's
straight-ahead direction, letting an author decouple the View's orientation
from wherever the first authored teleport point happens to face:

```json
{
  "formatVersion": 8,
  "viewForwardYawRadians": 1.5707963267948966
}
```

When present it must be finite and within `-π...π`. It changes only the
sky/IBL/sun orientation basis; seat placement, desk alignment, and every
other teleport behavior are computed exactly as before, from the active
teleport's own `yawRadians`. Omitting it keeps the pre-v8 default: the first
teleport point's facing. Both `illuminatedEntities` and
`viewForwardYawRadians` require Locus 1.2.1 or later.

### Room particle effects (formatVersion 9)

A Room whose `scene.usdz` contains a transform-only anchor for a
continuously running effect uses `formatVersion: 9` and adds
`particleEffects` — the first use is a fireplace's fire:

```json
"particleEffects": [
  {
    "id": "fireplace-fire",
    "displayName": "Fireplace Fire",
    "preset": "fire",
    "anchorEntity": "Fireplace_Fire_Emitter",
    "sizeMeters": [0.62, 0.04, 0.22]
  }
]
```

A Room may declare at most 4 effects. `id` follows the same
lowercase-letters/digits/hyphens rule as `videoSurfaces.id`; `displayName`
is nonempty and at most 200 UTF-8 bytes. `preset` is a closed enum —
currently only `"fire"` — and the app owns the entire resulting look (color,
particle count, timing); the author's only contract is placement
(`anchorEntity`) and size (`sizeMeters`: exactly 3 finite values, each
within `(0, 3]` meters, in the anchor's local Y-up space as width, height,
depth). In Locus 1.4.3 and later, this footprint is a 3D fire volume: a long
burner gets a long flame volume rather than a camera-facing billboard. Place
the anchor at the burner or fuel surface, or at the top of a log stack. Flames
begin at the anchor origin and rise along its local +Y; Locus adds no offset.
`anchorEntity` resolves like a lighting proxy's `anchorEntity`: it does
not need renderable geometry, since the expected authoring shape is a
transform-only Xform exported from a Blender empty. An effect runs for the
Room's entire lifetime; it is never tied to a `lighting.luminaireGroups`
switch and carries no audio. `particleEffects` requires Locus 1.2.1 or
later.

### Room baked light layers (formatVersion 10)

`formatVersion: 10` is the legacy/simple flat Room `space.json` feature. In a
preferred Package v2 Room, `space.json` **MUST** stay `formatVersion: 2`; put
the same `lighting.bakedIndirect.layers` object in that manifest and never
copy the flat version number into it.

A Room whose `lighting.bakedIndirect` wants per-lamp control over the shared
indirect atlas uses `formatVersion: 10` and adds `bakedIndirect.layers`: one
root PNG per declared luminaire group, holding only that group's own
contribution (direct plus bounce, material color included) to the shared
atlas at its authored brightness/color.

```json
"lighting": {
  "luminaireGroups": ["... v2 group objects ..."],
  "bakedIndirect": {
    "entities": ["Locus_BakedIndirect"],
    "layers": [
      {"luminaireGroupID": "desk-pendant", "image": "desk-pendant-indirect.png"}
    ]
  }
}
```

`layers` is non-empty and at most 12 entries. Each entry pairs a
`luminaireGroupID` — naming one of this Room's declared luminaire groups, at
most once across the array — with a bare root `.png` `image` filename (no
path separators). The set of `image` values across the array must exactly
match the `.png` files present in the ZIP, so an unreferenced or missing
image fails import. Every referenced image must be an 8- or 16-bit RGB or
RGBA sRGB PNG at most 4096×4096. Every layer and the shared atlas on the
`bakedIndirect.entities` receiver subtree must have identical pixel dimensions
and layout; that receiver material samples the shared atlas through
`LocusIndirectUV`. A layer contains only its group's direct and bounce
contribution, with receiver material color included. The shared atlas is the
linear-light composite of all groups at their authored defaults, not an
always-on substitute for an independently controlled lamp.

Locus composites the layers in linear light at load and whenever visitor
lighting changes, and falls back to plain format-v3 whole-atlas EV scaling if
the shared atlas texture is missing or a layer's dimensions do not match it.
`bakedIndirect.layers` requires `minimumAppVersion` 1.2.1 or later; format
v3's `bakedIndirect.entities` keeps working unchanged without it. The package
checks image metadata and declared bindings, but cannot prove a layer changes
the intended receiver surfaces or has the intended appearance in Locus.

### Complete-package Room/View composition (supporting build 1.4.4 or later)

The following top-level `space.json` fields belong only to a complete Package
v2 Room. They need `minimumAppVersion` `1.4.4` or later and their respective
capabilities. That floor describes the required supporting build; it does not
state that any particular installed or App Store build already supports them.
The legacy/simple flat Room ZIP cannot carry these fields.

```json
{
  "viewGroundFloorOffsetMeters": 1.4,
  "viewGroundKeepOut": false
}
```

`viewGroundFloorOffsetMeters` (`locus.room.view-ground.v1`) is a finite
`0...100` height above the Room visual-bounds minimum Y, in the same frame as
a seat's `sourceFloorOffset`. It fixes the selected View's ground under the
default seat's X/Z point. When omitted, that ground stays at the default
seat's floor, preserving existing Rooms. It affects View water, legacy
`midground.water`, View midground terrain, and fireflies; it never moves seats,
changes desk alignment, or rotates the View.

`viewGroundKeepOut` (`locus.room.view-ground-keepout.v1`) is an optional
Boolean that defaults to `true`: View-ground layers are removed within the
Room's visual bounds. Set it to `false` only when occupied floors are above
the selected View ground and the Room's opaque geometry should depth-occlude
that ground instead. It has no effect on Room-owned water, seats, the Room
anchor, or Room Portal.

`viewMidgroundVisibility` (`locus.room.view-midground-visibility.v1`) is
**deprecated for new and revised Rooms**. Large-scale Views (for example
`skyRadiusMeters: 1600`) keep all of their land in `midground.path` with a
distant-only panorama, so hiding the midground leaves an empty void; omit
`viewMidgroundVisibility` and use `viewGroundKeepOut` plus
`viewGroundFootprint` instead. Readers keep honoring `"all"` (default),
`"terrainOnly"`, and `"hidden"` for already-published legacy Rooms, while
preserving any `midground.path` subtrees owned by a View's `ambientAnimations`
or `interactiveStates`. It does not hide the panorama, View water, Room water,
fireflies, or the Room's own geometry, and it is independent of
`viewGroundKeepOut`.

### Room View-ground footprint (Locus 1.4.5 or later)

`viewGroundFootprint` replaces the whole-bounds View-ground keep-out box with
the union of 1–32 simple X/Z polygons in Room-local metres (`[-200, 200]`,
3–128 vertices each, at most 512 vertices total, nonzero area, no repeated
vertices or self-intersections). Optional `bottomHeightsMeters` provides one
lower Y bound (`[-200, 200]`) per polygon so water below raised geometry
remains visible. In Package v2 this requires `minimumAppVersion >= "1.4.5"`
(`locus.room.view-ground-footprint.v1` and
`locus.room.view-ground-footprint-height.v1`). In the flat compatibility Room
format, `viewGroundFootprint` requires `formatVersion: 12` and
`bottomHeightsMeters` requires `formatVersion: 13`.

### Room texture flow (Locus 1.4.5 or later)

Requires Locus 1.4.5 or later (`locus.room.texture-flow.v1`), Package v2 only.
`textureFlow` is an optional top-level `space.json` array of 1–16 entries
`{"entities": [...], "uvVelocity": [u, v]}` that scrolls `UsdPreviewSurface`
repeat textures on the named `scene.usdz` subtrees. Unlike a View's prefix
matching, every entry in `entities` is an exact, unique `scene.usdz` entity
name with renderable geometry, none nested inside another. `uvVelocity` values
are finite in `-2...2` and not both `0`. The motion runs only while the
selected View's Animated View switch is on, the scene is active, and Reduce
Motion is off.

### Room flowing water (Locus 1.4.9 or later)

Requires Locus 1.4.9 or later (`locus.room.flowing-water.v1`), Package v2 only.
`flowingWater` is an optional top-level `space.json` array of 1–16 entries
with the same fields, ranges, defaults, and `primvars:st` /
`primvars:displayColor` mesh contract as `midground.flowingWater`, except
`entities` lists exact, unique `scene.usdz` entity names (with renderable
geometry, none nested inside another, and none also named in Room
`textureFlow`), and `plunges[].position` uses `scene.usdz` coordinates. Virtual
Space only, following the same motion gate as `textureFlow`, with per-Room
**Flowing Water** controls saved in Motion settings.

### Room TVs (Locus 1.4.9 or later)

Requires Locus 1.4.9 or later. `tvs` is an optional top-level array in a
complete Package v2 Room's `space.json`. Each entry turns one flat screen in
`scene.usdz` into a TV that a visitor can play a web page on. Library offers
use capability `locus.room.tv.v1`. The legacy/simple flat Room ZIP cannot carry
this field.

```json
"tvs": [
  {
    "id": "living-tv",
    "displayName": "Living Room TV",
    "entityName": "TV_Screen_Living"
  }
]
```

A Room may declare 1 to 4 TVs, and each entry has exactly these three fields.
`id` is 1–64 bytes of lowercase letters, digits, and hyphens, unique among the
Room's TVs. `displayName` is non-blank and at most 200 UTF-8 bytes; it names
the TV in the **Play on TV** menu, and `localizations.<language>.tvTitles`
translates it by `id`. `entityName` is non-blank, at most 200 UTF-8 bytes, and
unique among the Room's TVs. It must resolve to a mesh-bearing entity of
`scene.usdz`, checked the same way as every other authored entity reference,
and one TV's screen must not contain another's. A TV has no asset file. Any
package that declares `tvs` must set `minimumAppVersion` to `"1.4.9"` or later;
an earlier Locus refuses to import it.

The screen entity is a flat 16:9 quad: its own named object holding one
four-vertex mesh, not nested under another entity the Room metadata names,
with its own 0–1 UVs (u to the watcher's right, v up). Locus reads the page
rectangle from its bounds. The screen's authored material is the TV's off
state, such as dark glass or, for an art TV, an artwork texture, and should not
be emissive. Keep the screen a few millimetres in front of its frame and wall
rather than coplanar with them.

Every TV is off when a visitor arrives; there is no author setting for a
default page or for starting on. In Virtual Space, a visitor looks at a screen
and pinches to turn it on, and a remote appears under it. **Play on TV** in a
Browser window moves a page to a TV, and **Open in Window** moves it back. TVs
are not offered in Room Portal.

The public validator checks the field, its version floor, and that every
`entityName` is an entity of `scene.usdz`; the Room binding check resolves
each screen in the loaded model. `tools/check_room.py` also reports a screen
that is not one flat quad, is nested in or around another named entity, is not
16:9, is emissive, or faces no seat. The
[Example Media Room](../examples/media-room/README.md) generates a complete
Room with two TVs.

### Room interactive states (Locus 1.5.1 or later)

Requires Locus 1.5.1 or later and complete Package v2 (`.locusplace` / `.zip`);
the legacy/simple flat Room ZIP cannot carry this field. `interactiveStates` is
an optional top-level array on `space.json` (`1...16` discrete controls per Room)
that drives multi-stage USDZ poses, positive-emissive surfaces, and
`particleEffects` across `2...8` named states per control. Library offers use
capability `locus.room.interactive-states.v1`. The normative JSON schema is
[room-interactive-states-v1.schema.json](../schemas/room-interactive-states-v1.schema.json).

Explicit JSON `null` is rejected on `interactiveStates` and all optional
subfields; omit unused keys instead.

```json
"interactiveStates": [
  {
    "id": "door.bridge-deck",
    "displayName": "Bridge Deck Sliding Door",
    "kind": "opening",
    "targetEntities": ["Slider_Bridge_Deck_Frame", "Slider_Bridge_Deck_Pull"],
    "defaultStateID": "closed",
    "states": [
      {
        "id": "closed",
        "displayName": "Closed",
        "poses": [
          {
            "entityName": "Slider_Bridge_Deck",
            "translationMeters": [0, 0, 0],
            "durationSeconds": 0.9,
            "timing": "easeInOut",
            "keyframes": [
              {
                "at": 0.78,
                "fromStateIDs": ["breeze", "open"],
                "translationMeters": [0, 0, 0]
              }
            ]
          },
          {
            "entityName": "Slider_Bridge_Deck_Pull",
            "rotation": {"axis": [0, 0, 1], "angleDegrees": 0},
            "delaySeconds": 0.68,
            "durationSeconds": 0.22
          }
        ]
      },
      {
        "id": "breeze",
        "displayName": "Breeze",
        "poses": [
          {
            "entityName": "Slider_Bridge_Deck_Pull",
            "rotation": {"axis": [0, 0, 1], "angleDegrees": -90},
            "durationSeconds": 0.2,
            "timing": "easeOut"
          },
          {
            "entityName": "Slider_Bridge_Deck",
            "translationMeters": [-0.24, 0, 0],
            "durationSeconds": 0.7,
            "keyframes": [
              {
                "at": 0.2,
                "fromStateIDs": ["closed"],
                "translationMeters": [0, 0, 0]
              }
            ]
          }
        ]
      },
      {
        "id": "open",
        "displayName": "Open",
        "poses": [
          {
            "entityName": "Slider_Bridge_Deck_Pull",
            "rotation": {"axis": [0, 0, 1], "angleDegrees": -90},
            "durationSeconds": 0.2,
            "timing": "easeOut"
          },
          {
            "entityName": "Slider_Bridge_Deck",
            "translationMeters": [-2.05, 0, 0],
            "durationSeconds": 0.95,
            "keyframes": [
              {
                "at": 0.2,
                "fromStateIDs": ["closed"],
                "translationMeters": [0, 0, 0]
              }
            ]
          }
        ]
      }
    ]
  }
]
```

| Field | Role and constraints |
| --- | --- |
| `id` | Required control ID matching `^[a-z0-9][a-z0-9._-]{0,63}$`, unique within `interactiveStates`. |
| `displayName` | Non-blank user-visible label (`<= 200` UTF-8 bytes) shown in **Current Place › Room Features**. Localized via `localizations.<language>.interactiveTitles[<controlID>]`. |
| `kind` | `"opening"`, `"fire"`, `"louvers"`, or `"mechanism"`. |
| `showsHoverHighlight` | Optional Boolean (Locus 2.0.1+). Omit or use `true` for standard gaze feedback; set `false` to suppress gaze highlighting across the control while keeping pinch and panel controls active. Explicit `null` is rejected. Also supported on View `interactiveStates[]`. |
| `targetEntities` | `1...16` unique non-empty entity names resolving to mesh-bearing subtrees in `scene.usdz`, pairwise disjoint across controls and disjoint from `tvs` and `lighting.luminaireGroups[].entities`. **Never include clear door or window glass in `targetEntities`**; target perimeter frame rails, handles, rims, or wall switches so gazes through clear glass reach the View. |
| `defaultStateID` | Must match one entry of `states[].id`. |
| `states` | `2...8` discrete states (`id` matching `^[a-z0-9][a-z0-9._-]{0,63}$`, unique within the control; `displayName` `1...200` UTF-8 bytes, localized via `interactiveTitles["<controlID>.<stateID>"]`). At least one state must declare `poses`, `emissives`, or `particleEffects`. |

In Virtual Space, looking at and pinching any entity in `targetEntities` cycles
sequentially through `states[]` (`(currentIndex + 1) % count`). In **Current
Place › Room Features**, visitors see a direct button grid in `states[]` order
along with **Revert**, **Try Original Settings**, and **Save for This Room…**.
Order `states[]` intentionally so 3D pinching feels natural (for example
`closed -> breeze -> open`, or `off -> embers -> low -> full`). Controls are
not shown in Room Portal.

When a state omits a pose entity, emissive entity, or particle effect ID owned
elsewhere on the same control, runtime returns to the USDZ rest transform
(`[0, 0, 0]`, `0°`), emissive `scale: 0`, or particle `intensity: 0`.

1. `poses[]` (`1...32` per state, unique `entityName`): `translationMeters` (`3`
   finite meters in `[-20, 20]`, default `[0, 0, 0]`) and `rotation` (`axis`
   with norm in `[1e-6, 1e6]`, `angleDegrees` in `[-720, 720]`) are relative
   offsets in **Room model space** (RealityKit USDZ Y-up: `+X` east/right,
   `+Y` up, `-Z` north/forward) composed onto the entity's rest transform under
   its parent. Optional `delaySeconds` (`[0, 10]`, default `0`),
   `durationSeconds` (`[0.05, 15]`, default `0.65`), and `timing`
   (`"easeInOut"`, `"easeOut"`, `"linear"`) control single-part pacing and
   staggered motion. Optional `keyframes[]` (`1...8`) declare strictly increasing
   normalized waypoints `at` in `(0, 1)` with `translationMeters` and/or
   `rotation`, and optional `fromStateIDs` (`1...8` state IDs on the same control)
   that activate those intermediate waypoints only when transitioning from those
   prior states.
2. `emissives[]` (`1...16` per state, unique `entityName`): scales authored
   emission by `scale` in `[0, 4]` over `durationSeconds` (`[0, 10]`, default
   `0.45`). Every referenced subtree must carry at least one
   `PhysicallyBasedMaterial` with positive authored emissive color/texture and
   intensity, and must stay strictly disjoint (no shared USD ancestry) from
   `lighting.luminaireGroups[].entities`, `lighting.luminaireGroups[].illuminatedEntities`,
   and `lighting.bakedIndirect.entities`.
3. `particleEffects[]` (`1...4` per state, unique `particleEffectID`): scales an
   authored `space.particleEffects[].id` emitter by `intensity` in `[0, 2]` over
   `durationSeconds` (`[0, 10]`, default `0.45`). Setting `intensity: 0` cleanly
   extinguishes live flames to zero GPU work, and starting at `0` avoids initial
   warmup.

Across distinct controls in the same Room, owned pose entities, owned emissive
entities, and owned `particleEffectID` values must be pairwise disjoint. Both
`tools/validate_locusplace.py` and `tools/check_room.py` enforce the manifest
rules, version floor (`1.5.1`), USDZ mesh presence, positive emissive
materials, and lighting ancestry separation when given
`--current-app-version 1.5.1`.

### Room baked irradiance lightmaps (Locus 1.5.2 or later)

When `lighting.bakedIndirect` bakes receiver material colour into the shared
lightmap (`mode: "radiance"`, the default), surface sharpness under Room Lights
is limited by the lightmap's texel density: across a multi-room interior, a
single `4096×2048` atlas spread over dozens of walls, floors, and furniture
pieces softens high-frequency tiled stone, wood grain, rugs, and woven fabrics
whenever Room Lights turn on.

In Locus 1.5.2 or later (`minimumAppVersion: "1.5.2"`, Library capability
`locus.room.lighting.baked-irradiance.v1`), a Package v2 Room (`space.json`
`formatVersion: 2`) or flat compatibility Room (`space.json` `formatVersion: 14`
— never copy `14` into Package v2 `space.json`) can set `mode: "irradiance"` on
`lighting.bakedIndirect`:

```json
"lighting": {
  "luminaireGroups": [
    {"id": "can-lights", "displayName": "Recessed Cans", "entities": ["Can_Glow"]},
    {"id": "niche-shelves", "displayName": "Fireplace Shelves", "entities": ["Niche_Strip"]}
  ],
  "bakedIndirect": {
    "entities": ["Wall_Living", "Floor_Slab", "Coffee_Table", "Sofa_Living"],
    "mode": "irradiance",
    "irradianceScale": 8.0,
    "layers": [
      {"luminaireGroupID": "can-lights", "image": "light-can-lights.png"},
      {"luminaireGroupID": "niche-shelves", "image": "light-niche-shelves.png"}
    ]
  }
}
```

A single-atlas Room without per-lamp `layers` declares `image` instead:

```json
"bakedIndirect": {
  "entities": ["Locus_BakedIndirect"],
  "mode": "irradiance",
  "irradianceScale": 4.0,
  "image": "baked-irradiance.png"
}
```

- `mode`: `"radiance"` (default when omitted) or `"irradiance"`.
- `irradianceScale`: optional finite number in `(0, 64]`, default `1.0`, allowed
  only when `mode == "irradiance"`. Authoring bakes pure diffuse irradiance
  without receiver albedo (`include_color = False` on a temporary unit-white
  diffuse proxy) onto `LocusIndirectUV` (`UV1`) and stores
  `sRGB(clamp(linearIrradiance / irradianceScale, 0, 1))`. Runtime decodes sRGB
  to linear light, multiplies by `irradianceScale`, composites per-group EV /
  switch / temperature / RGB weights into a mipmapped `rgba16Float` GPU texture,
  and evaluates `irradiance(UV1) * baseColor(UV0) * (1 - metallic) * ao` inside
  Locus's built-in PBR shader graph — preserving 100% of `UV0` (`st`) surface
  texture detail, normal maps, roughness, specular/IBL response, and wall/roof
  opacity fades. When `irradianceScale > 1`, every referenced irradiance PNG
  **must** be 16-bit RGB or RGBA.
- `image` vs `layers`: when `mode == "irradiance"`, declare either `image` (one
  bare package-root `.png` filename, `<= 4096×4096`) or `layers` (`1...12`
  per-group `.png` layers), never both. `image` is rejected when `mode` is
  omitted or `"radiance"`.
- USDZ fallback and UV check: every mesh under `bakedIndirect.entities` must
  carry both `primvars:st` (`UV0`) and `primvars:LocusIndirectUV` (`UV1`), plus
  an opaque positive-emissive PBR material in `scene.usdz` (keep a combined
  radiance fallback atlas on `scene.usdz` `emissiveColor` so standalone USD
  Quick Look still previews balanced lighting). Both `tools/validate_locusplace.py`,
  `tools/validate_locus_asset.py`, and `tools/check_room.py --current-app-version
  1.5.2` enforce the schema, PNG bit depth, and `LocusIndirectUV` mesh presence.

## How Locus uses a Room

The authoring interface and the runtime rules are both documented here. Public
Room ZIPs are converted into Locus's internal Package v2 representation during
import. That conversion does not make internal fields secret or require a
creator to maintain two manifests. Author the five-file Room ZIP; Locus supplies
the internal identity, file paths, and bookkeeping.

| Author input | Runtime behavior and creator responsibility |
| --- | --- |
| `scene.usdz` | Locus loads the exported hierarchy, materials and transforms. Its actual visual bounds determine the coordinate frame for normalized seats. Author scale, clearances and appearance in the model. |
| `teleport-points.json` | Each point is a selectable seat, not a moving character. `anchorXZ` locates it within the delivered model bounds; `sourceFloorOffset` is the floor height above the model's minimum Y (including any foundation or floor-slab thickness), `eyeHeight` locates the eyes above it, and `yawRadians` sets its heading. Switching seats repositions the Room around the visitor. |
| `seatedOrigin` | Defines the authored floor frame used to carry the safety volume to the active seat. Use an upright frame: a finite normalized quaternion with no pitch or roll. It does not replace the seat catalog or specify a walkable spawn collider. |
| `safeHeadVolume` | Defines a box that follows the selected seat and its floor frame. Locus uses it with tracking and presence to decide when immersive content can be shown safely. Each half-extent has a runtime minimum of 1 m: an authored box smaller than 2 m on an axis cannot narrow that runtime range. This is not a wall collider or permission to put geometry close to the visitor's head. |
| `viewOpenings` | Exactly one logical opening connects a Room/View composition. It does not cut holes in the USDZ. Model the real architectural openings yourself. Virtual Space surrounds the Room with the View; this field does not determine which real walls Room Portal opens. |
| `spatialAdaptation.wallEntities` / `roofEntities` | Exact validated references to virtual architecture. They do not hide those meshes or create real-world portals. Room Portal uses detected real walls and supports opening multiple walls; the current product cannot open the real ceiling. |
| `deskEntitiesByTeleportID` | Names the tabletop used for that seat's alignment and optional desk passthrough. Without a mapping the seat is a first-class lounge seat: it still loads, at its authored floor and eye height, but never measures, aligns, or offers passthrough for a desk. See [Lounge seats and hideable desks](#lounge-seats-and-hideable-desks). |
| `deskGroupEntitiesByTeleportID` | Optional, 1.1.5+. For a subset of desk-backed seats, names the one entity whose whole subtree is that seat's hideable desk, enabling a visitor **Hide Desk** control. A key must already have a `deskEntitiesByTeleportID` entry; the named entity must resolve uniquely and be an ancestor of that entry's surface entity, or the Room fails to load. Readers before 1.1.5 ignore this field and offer no Hide Desk. See [Lounge seats and hideable desks](#lounge-seats-and-hideable-desks). |
| `seatGroups` | Optional, 1.2.0+, requires `formatVersion: 6`. Presents several teleport IDs as one seating area in the two-level Seats picker; every listed ID must be an authored teleport, and a teleport cannot belong to more than one group. It never changes a seat's identity, placement, desk mapping, Hide Desk contract, or eye height. Readers before 1.2.0 refuse to import a grouped Room. See [Seat groups](#seat-groups-formatversion-6). |
| `lighting` | Owns explicit emissive fixtures, optional bounded direct lights and optional shared indirect light. Controls do not discover lamps from names, and a material alone does not create a runtime point/spot light. A group's optional `illuminatedEntities` (1.2.1+, `formatVersion: 8`), `bakedIndirect.layers` (1.2.1+, `formatVersion: 10`), and `bakedIndirect.mode: "irradiance"` (1.5.2+, `formatVersion: 14`) extend this without changing the base v2/v3 contract. See [Room illuminated surfaces and view-forward yaw](#room-illuminated-surfaces-and-view-forward-yaw-formatversion-8), [Room baked light layers](#room-baked-light-layers-formatversion-10), and [Room baked irradiance lightmaps](#room-baked-irradiance-lightmaps-locus-152-or-later). |
| `rendering` | Explicitly opts subtrees into softened View reflections or temporary window-obstruction fading. Omitted roles grant neither behavior. These permissions do not change the underlying material design. |
| `ambientAnimations` | Binds embedded named clips to experimental switch/speed/interval controls. A valid entity name does not prove a clip exists or moves correctly; test playback in Locus. |
| `videoSurfaces` | Optional, 1.2.1+, requires `formatVersion: 7`. Names a mesh-bearing entity that plays a looping video, optionally tied to a luminaire group's switch. At most 2 per Room. See [Room video surfaces](#room-video-surfaces-formatversion-7). |
| `particleEffects` | Optional, 1.2.1+, requires `formatVersion: 9`. Anchors a continuously running app-owned particle preset (currently only `fire`) to a named entity; the author controls placement and size only. At most 4 per Room. See [Room particle effects](#room-particle-effects-formatversion-9). |
| `viewForwardYawRadians` | Optional, 1.2.1+, requires `formatVersion: 8`. Names the model-space yaw that faces the selected View's straight-ahead direction, in place of the first teleport point's facing. Never changes seat placement or desk alignment. See [Room illuminated surfaces and view-forward yaw](#room-illuminated-surfaces-and-view-forward-yaw-formatversion-8). |
| `tvs` | Optional, 1.4.9+, complete Package v2 only. Turns up to 4 standalone 16:9 screen quads into interactive Locus TVs. See [Room TVs](#room-tvs-locus-149-or-later). |
| `interactiveStates` | Optional, 1.5.1+, complete Package v2 only. Declares `1...16` multi-state controls (`2...8` states each) driving multi-stage USDZ poses, positive-emissive surfaces, and `particleEffects` via 3D pinch cycling and **Current Place › Room Features**. See [Room interactive states](#room-interactive-states-locus-151-or-later). |
| `thumbnail.jpg` / `previewCamera` | Supply the library image and initial 3D preview framing. Neither determines the immersive seat. |

### Collision and quality: internal fields, not additional author inputs

The importer currently creates this internal metadata for every public Room:

```json
{
  "collision": {"mode": "embedded"},
  "quality": {
    "status": "unverified",
    "triangleCount": 0,
    "materialCount": 0,
    "entityCount": 0,
    "maxTextureDimension": 0
  }
}
```

These fields describe the internal package, not extra JSON to paste into the
public `space.json`. Both the app importer and public validator reject them in
that public file. Adding them only to the public validator would produce ZIPs
that the app rejects.

The internal schema also has a `separate` collision mode with a USDZ path. The
current Virtual Space loader does not use either mode to build a walking,
physics, or visitor-body collision system. A declared collision mesh does not
prevent someone moving through virtual furniture. Runtime head safety and real
desk measurement are separate systems. No separate collision file is accepted
in a public Room ZIP.

`quality` is bookkeeping, not a quality certificate. Import sets it to
`unverified` with zero declared counts, then inspects the actual USDZ composition
and mesh topology against the limits below. Supplying smaller numbers cannot
bypass that inspection. The public validator performs actual model and texture
budget checks too; it does not require a creator to estimate those values.
Keep measured authoring statistics with the editable source when useful.

### Model and texture budgets

| Resource | Maximum |
| --- | ---: |
| Room ZIP | 1 GiB |
| One extracted file, including `scene.usdz` | 768 MiB |
| All extracted ZIP files | 2 GiB |
| Entries inside the USDZ | 4,096 |
| Expanded USDZ members | 1.5 GiB |
| Actual model triangles | 5,000,000 |
| Actual model materials | 1,024 |
| Actual model entities | 100,000 |
| One model texture dimension | 16,384 pixels |
| One image's decoded pixels | 150,000,000 |
| All embedded model texture pixels | 500,000,000 |

ModelIO inspects the loaded composition rather than trusting JSON counts.
Instance compositions are rejected by the current import budget policy; realize
instances before export. These are rejection limits, not performance targets.
A small Room should stay far below them. Appearance, interactive frame rate,
tracking, reach and comfort still require checking the exact Room in Locus.

## Flat compatibility View ZIP

Four root files are required and one is optional:

```text
view.zip
|-- view.json
|-- provenance.json
|-- panorama.jpg
|-- thumbnail.jpg
|-- lighting.jpg       optional
|-- sound.json         optional, Locus 1.1.4
`-- waterfall.m4a      one or more, only with sound.json
```

`panorama.jpg` is a complete 2:1 equirectangular JPEG or PNG. Its decoded
dimensions must match `view.json`. The 4K minimum for direct image imports
(including Browser images) is not a View ZIP format restriction. `thumbnail.jpg` is required.
`lighting.jpg`, when present, is a separate small 2:1 SDR image used for Room
lighting and reflections.

```json
{
  "formatVersion": 2,
  "displayName": "My View",
  "caption": "A complete panoramic View.",
  "panorama": {
    "projection": "equirectangular",
    "width": 12288,
    "height": 6144,
    "initialYawDegrees": 0
  },
  "environment": {
    "skyGainEV": 0.5,
    "exposureEV": 0,
    "horizonPitchDegrees": 0,
    "condition": "night",
    "colorGrade": {
      "contrast": 1.1,
      "saturation": 1.2
    },
    "directSun": {
      "enabled": false,
      "illuminanceLux": 5000
    }
  }
}
```

`caption` and `environment` are optional. `initialYawDegrees` is optional.
`contrast` accepts `0.5...2`; `saturation` accepts `0...2`. An enabled sun also
requires finite `azimuthDegrees` and `elevationDegrees`. These are starting
values; a user may later change them with Edit View in Locus.

`environment.condition` is available in `formatVersion: 2`: `dusk` and `night`
initially turn a composed Room's lights on; `day`, `overcast`, and an omitted
condition initially leave them off. It never maps to a Room brightness. The
visitor can override the switch, and a lamp that is on uses its Room-authored
intensity plus saved Room EV offsets.

## Sound

A Room or a View may carry its own audio. It is independent of everything else
in the package: a still picture with sound is not an animated View, gets no new
mark in Places, and a Room's sound has nothing to do with its lighting or
animations. Locus 1.1.4 is required — an older build rejects the ZIP rather
than installing it without the audio.

Put `sound.json` and the audio files at the ZIP root. Every audio file must be
named by a source and every named file must be present; audio without
`sound.json`, or a file no source names, is rejected rather than ignored, so a
renamed clip is caught at import instead of going silently missing.

```json
{
  "version": 1,
  "backgroundPriority": 20,
  "sources": [
    {
      "id": "forest-air",
      "title": "Forest air",
      "path": "forest-air.m4a",
      "role": "background",
      "gain": 0.6
    }
  ]
}
```

| Field | Required | Meaning and validation |
|---|---:|---|
| `version` | yes | `1` for plain loops, `2` for placement and randomized playback. |
| `backgroundPriority` | yes | Integer `0` through `100`. See arbitration below. |
| `sources` | yes | One through eight sources. |
| `sources[].id` | yes | Up to 100 characters of letters, digits, dot, dash, or underscore; distinct within the file. |
| `sources[].title` | yes | Up to 100 characters, shown beside the source's own control. |
| `sources[].role` | yes | `background` or `effect`. |
| `sources[].gain` | yes | `0` through `1`. The gains of all sources may total at most `1`. |
| `sources[].path` | version 1 | One package-relative `.m4a`, `.mp3`, or `.wav` file at the ZIP root. |
| `sources[].clips` | version 2 | One through eight distinct audio files, replacing `path`. |
| `sources[].placement` | version 2 | Where the source is, described below. |
| `sources[].playback` | version 2 | How it plays, described below. |

Each audio file must be larger than zero and at most 128 MiB. When Locus
prepares it for playback it also requires at most 48 kHz, at most two channels,
and at most 600 seconds for a loop; a positioned source must be mono, and a
randomized clip must be at most 30 seconds with at most 60 seconds of clips per
source. A file that passes validation but breaks one of those playback rules
loses that source, not the whole place.

**Backgrounds arbitrate; effects do not.** A View and a Room each declare a
`backgroundPriority`, and only an enabled, prepared background with a nonzero
volume claims it. The strictly higher priority silences the other owner's
backgrounds; equal priorities mix. Effects always keep their own master
control. In Room Portal only the View's audio plays. Every control is
session-only: Locus does not rewrite the ZIP, and nothing here is saved.

### Placement and randomized playback (`version: 2`)

Version 1 keeps its exact meaning forever. Version 2 replaces a source's `path`
with `clips` and adds `placement` and `playback`. `role` is unrelated to
placement: a positioned waterfall is still a `background`.

`placement` is one of four shapes. `frame` must be the package's own — `view`
in a View ZIP, `room` in a Room ZIP — and `rolloff` is optional everywhere
except `ambient`, finite `0` through `4`, where `0` removes distance
attenuation entirely and `1` is the default.

| `type` | Shape |
|---|---|
| `ambient` | `{"type": "ambient"}` and nothing else: no position, no distance attenuation, no change as the listener turns. |
| `point` | One fixed `point`. |
| `points` | Two through sixteen distinct candidate `points`, for randomized playback only. |
| `region` | A direction-and-distance range to draw a fresh position from, `frame: "view"` only. |

A View-frame point is `{"azimuthDegrees": 25, "elevationDegrees": 20,
"distanceMeters": 15}`: azimuth `-180` through `180`, elevation `-90` through
`90`, distance `0.1` through `100` metres. Azimuth `0` is the View's forward
direction and increases the same way `initialYawDegrees` does. A Room-frame
point is `{"positionMeters": [1, 2, -3]}` in the Room model's own coordinates,
each component finite and within 100 metres.

A `region` adds `azimuthCenterDegrees` (`-180` through `180`),
`azimuthSpanDegrees` (`0` through `360`, seam-crossing allowed),
`elevationRangeDegrees` and `distanceRangeMeters`, each an ordered pair inside
the same limits as a point.

**Distance is an authored acoustic proxy.** It is not depth measured from the
panorama and not the radius of the sky. Choose what sounds right.

`playback` is either a loop or a randomized phrase:

```json
{
  "id": "bird-calls",
  "title": "Bird calls",
  "clips": ["call-a.m4a", "call-b.m4a", "call-c.m4a"],
  "role": "background",
  "gain": 0.2,
  "placement": {
    "type": "points",
    "frame": "view",
    "points": [
      {"azimuthDegrees": -40, "elevationDegrees": 22, "distanceMeters": 12},
      {"azimuthDegrees": 15, "elevationDegrees": 28, "distanceMeters": 18}
    ],
    "rolloff": 0.2
  },
  "playback": {
    "type": "random",
    "intervalSeconds": [8, 25],
    "maxConcurrent": 1,
    "avoidImmediateRepeat": true
  }
}
```

| `playback.type` | Rules |
|---|---|
| `loop` | Exactly one clip, and `ambient` or `point` placement. Optional `fadeInSeconds` and `fadeOutSeconds`, each `0` through `5`, default `0`. |
| `random` | `intervalSeconds` is an ordered pair within `0.25` through `600`. `maxConcurrent` must be `1` in this version. `avoidImmediateRepeat` defaults to `false` and, when true, avoids repeating the previous clip and position while alternatives exist. No fades. |

A randomized source waits a sampled interval before its first phrase and again
after each phrase finishes. It chooses a clip and a position once per phrase and
holds that position for the whole phrase — a call never moves while it sounds.
Muting, leaving, switching places, or losing the foreground cancels what is
pending; nothing accumulates while you are away.

## Provenance

Every Room and View uses the same required `provenance.json` shape. Third-party
content declares `license`; Locus-owned content that grants no reuse license
declares `rights` instead. Exactly one is required:

```json
{
  "formatVersion": 1,
  "creatorOrAgency": "Example Studio",
  "sourcePageURL": "https://example.com/source",
  "originalAssetURL": "https://example.com/asset",
  "license": {
    "identifier": "CC0-1.0",
    "name": "CC0 1.0 Universal",
    "url": "https://creativecommons.org/publicdomain/zero/1.0/"
  },
  "requestedCredit": "Example Studio",
  "modificationNotes": "Prepared as a Locus Room.",
  "aiGenerated": false
}
```

`sourcePageURL` and `originalAssetURL` are optional HTTPS URLs. When
`aiGenerated` is `true`, `aiProvider` is required and names the provider or
tools used. When `aiGenerated` is `false`, omit `aiProvider`; supplying it is
invalid. The license describes rights in the asset. An App Store EULA is an
app distribution agreement and is not an asset provenance license.

For an all-rights-reserved original, replace `license` with:

```json
"rights": {
  "statement": "All rights reserved. No separate reuse license is granted.",
  "url": "https://enterlocus.com/asset-rights/"
}
```

## Pack and validate a flat compatibility ZIP

Clone or download the whole public repository before running these commands.
Keep the validator, its sibling Python modules, and `tools/room-bindings/`
together; downloading one script alone is not sufficient.

Keep only regular root files in the source directory, then run:

```sh
python3 tools/pack_locus_asset.py /absolute/path/to/asset /absolute/path/to/asset.zip
python3 tools/validate_locus_asset.py /absolute/path/to/asset.zip
```

These compatibility Python tools build and validate only the legacy/simple
flat format. For complete Package v2, use `tools/pack_locusplace.py` and
`tools/validate_locusplace.py` with the
[complete-package guide](locusplace-format/). The flat packer is deterministic,
refuses to overwrite an existing ZIP, and only publishes a flat ZIP accepted by
the same validator. Room validation uses macOS
`sips`, Xcode's `usdchecker`, and a small Swift RealityKit checker compiled with
`xcrun --sdk macosx swiftc`. Both archive validators share the Swift source
in `tools/room-bindings/`; its Python launcher ships beside them. The same binding rules
are used by the app before import. A `VALID` result covers structure, metadata,
image decoding, model structure, and machine-checkable entity bindings. Import the
exact ZIP and enter every Room seat to check scale, appearance, and comfort.

### Check a Room before device preview

For either Room format, use the layered macOS checker as the final authoring
check. The version is the reader you are targeting, not the repository branch:

```sh
python3 tools/check_room.py --current-app-version <target-version> \
  --renders /absolute/path/to/renders /absolute/path/to/room.locusplace
```

It reports structure (S), import binding (B), entry prerequisites (E), risk
warnings (W), and requested diagnostic renders (R). The Mac must run macOS 15
or later with Xcode or Command Line Tools; non-Mac execution fails explicitly.
Errors make the command fail; warnings require review without changing its exit
status. Use `--json` for the complete report and file inventory.

The Room contract includes these entry prerequisites:

- `seatedOrigin.orientationXYZW` must be nonzero and remain upright after
  normalization: the transformed up vector's absolute X/Z components are below
  `0.0001`, and its Y component exceeds `0.9999`.
- Loaded visual bounds must be finite and nondegenerate on every axis, and a
  Room must provide at least one teleport point.
- Each desktop needs an upright basis (one world-up axis with score above 0.9,
  two horizontal axes below 0.1). Author a slab, not a zero-thickness plane;
  the checker conservatively requires all three local extents above 0.0001 m.
- A desktop named by a seat must be within its declared Hide Desk group.
- Each luminaire subtree needs authored positive emission. Illuminated and
  baked-indirect emissive sites must use opaque materials. A positive default
  intensity with black color and no emissive texture does not count.
- An ambient animation must resolve to the named entity and a named resource
  in its loaded animation library.

Seat eye points derive from delivered model bounds and the authored floor
and eye height. Clearance, isolated bounds pollution, double-sided meshes,
packed-texture risks and budget ratios are warnings, not device predictions.
The renderer uses fixed neutral lighting and marks its images **scaffolded**;
it does not reproduce the selected View, runtime lighting controls, water,
procedural sky, head-pose placement, desk alignment or personal safety state.
See the [checker design and limits](https://github.com/EnterLocus/locus-support/tree/main/tools/locus-room-check)
for exact thresholds and conservative differences from the reader.
Comfort, tracking, Room Portal, frame rate, sound and appearance still require
Apple Vision Pro. Import allowance and installed-ID conflicts cannot be checked
offline.

In a flat compatibility ZIP, do not include `.blend`, GLB, source textures,
parent folders, symlinks, `catalog/`, Experience files, an ID, or
`locusplace.json`. Those last three belong only to the canonical complete
Package v2 layout described above.

### Inspect the delivered model before packaging

The flat compatibility ZIP validator and the app's public Room import preflight
both load models with authored name references through RealityKit. References in spatial
adaptation, rendering, lighting (including proxy anchors and baked indirect),
and ambient animations must resolve to exactly one entity. Rendering groups
also reject overlapping ancestor/descendant bindings and subtrees without
renderable geometry, matching runtime rules. A Blender object and its mesh
must not share a referenced name: use a distinct mesh name such as
`Table_Cup_Geometry`. Unreferenced duplicate names are allowed.

Import rejects these failures before committing a library entry or consuming
an import allowance. Transport, schema and resource-budget validation precede
the native load. This is binding validation, not a substitute for light-material,
animation-playback or physical-device visual acceptance.
The optional `audit_locus_room.py` tool also opens the delivered USD scene and
checks actual entity identities, overlapping rendering bindings, spotlight
directions, and the supported shader network. Run it with a Python environment
containing Pixar USD (`pxr`), such as Blender's bundled Python:

```sh
python3 tools/audit_locus_room.py /path/to/room/space.json /path/to/room/scene.usdz
```

The audit reports the exact entity or shader path when a fix is needed. Bake
unsupported procedural nodes to Preview Surface texture inputs and bake
displacement into geometry. Material animation is outside this supported
author contract and requires separate target-renderer evaluation. Run the
public packer and validator afterward, then import the resulting ZIP and check
it in Locus; offline checks cannot establish glass compositing, visual quality,
tracking, or physical comfort.


### Build an independent material example

`tools/build_material_study.py` creates an editable Blender Room with matte and
textured glossy floors, three glass finishes, a transparent water surface,
roughness and coat maps, a wall-facing spotlight, and explicitly declared
furniture. It uses arbitrary object names and receives a fresh identity on
normal import. It requires a Locus build supporting Room v5.

```sh
blender --background --factory-startup --python-exit-code 1 --python tools/build_material_study.py -- --output /path/to/material-study
python3 tools/audit_locus_room.py /path/to/material-study/room/space.json /path/to/material-study/room/scene.usdz
python3 tools/pack_locus_asset.py /path/to/material-study/room /path/to/material-study.zip
```

Use a Python environment with Pixar USD for the audit. Keep `MaterialStudy.blend`
and the generated textures with the editable source; this workflow imports the
result as a flat compatibility ZIP.
