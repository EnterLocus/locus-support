# Sky, clouds, and 24-hour daylight

Covers procedural night skies (`sky`), animated painted clouds (`clouds`), and
24-hour solar paths / day-night blends (`environment.sunPath`). See the public
[field reference](https://enterlocus.com/reference/locus-asset-format/) and
[Make a day-and-night View tutorial](https://enterlocus.com/make-a-day-night-view/).

## 1. Procedural night sky (`sky`, App 1.2.4+)

Contract: `tools/procedural_sky.py`. Requires a `2:1` 8-bit grayscale PNG
`sky.mask` (color type `0`; white `255` admits the procedural sky and black `0`
keeps the painted panorama). For 12K (`12288×6144`) panoramas, **author
`sky.mask` at native 12K (`12288×6144`)** rather than upscaling a 4K mask:
bilinear sampling of a 4K mask produces a `7–16 px` blurry horizon halo along
mountain silhouettes. Use a crisp `~1.1 px` AA ramp, `3.5–4.0 px` inward
mountain-edge trim, and `12 px` upward true-crest mountain RGB bleed behind
`mask == 255` (preventing ASTC 6×6 block bleed), and keep
`environment.sunPath.disc.skyMask` as a separate 4K (`4096×2048`, `BOX`-downscaled)
mask.

- `stars`: procedural `seed` / `clusters` / `brightStars` or a custom `catalog`
  JSON file (`locus-star-catalog` v1, up to `20,000` stars, `<= 1 MiB`),
  `twinkle`, `limitingMagnitude`, `twilight`, `realSky` (`latitudeDegrees`,
  `siderealTimeHours`), and `milkyWay` (`realistic` or `vivid`, plus optional
  `milkyWay.diffuseMap` requiring `minimumAppVersion >= "1.3.0"`).
  - When `stars.catalog` is set, omit `seed`, `clusters`, and `brightStars`.
    When `stars.realSky` is set, omit `milkyWay.centerAzimuthDegrees`,
    `milkyWay.centerElevationDegrees`, and `milkyWay.tiltDegrees`.
  - **`locus-star-catalog` v1 JSON** (`frame: "equatorial"` requires
    `sky.stars.realSky` with RA `[0, 360)` and Dec `[-90, 90]`;
    `"horizontal"` uses azimuth `[-180, 180]` and elevation `[-90, 90]`;
    `magV` `-2..8`, `B-V` `-0.5..2.5`):
    ```json
    {
      "format": "locus-star-catalog",
      "version": 1,
      "frame": "horizontal",
      "source": "Custom catalog",
      "stars": [
        [15.0, 42.5, -1.46, 0.0],
        [-110.0, 28.0, 1.25, 0.85]
      ]
    }
    ```
- `moon`: `azimuthDegrees`, `elevationDegrees`, `illumination`, `brightness`,
  `maximumIllumination`, `sizeScale`, and optional `drawnDiameterDegrees`
  (`1.3.4+`, finite `0.5172..24`). In Locus 1.6.0+, UI Moon Size presets and
  visitor overrides cap at `4×` (`11.844647905°`, clamping retired `6×`/`8×`
  overrides while keeping `0.5172..24` valid in packages for compatibility),
  and moonlight reflections on `shore` water and wet sand scale their width
  with Moon Size.
- `aurora`: `classic`, `storm`, or `low-latitude` palette and `1..4` arcs
  (excluded by `celestial` and `sunPath.daySky`).
- `body` (Locus 2.0.0+, `locus.view.sky-body.v1`, mutually exclusive with
  `sky.moon` and excluded on `celestial` skies): embeds a live cosmic body in a
  terrestrial night sky:
  - `kind`: `"blackHole"` (optional `preset: "eventHorizon4x"`) or `"planet"`
    (requires `sourceViewID`, referencing the planet's source View).
  - Placement and tuning: `azimuthDegrees` (`[-180, 180]`), `elevationDegrees`
    (`[-20, 85]`), `angularDiameterDegrees` (`[3.0, 28.0]`), `rollDegrees`
    (`[-180, 180]`), `rotationSpeed` (`[0.0, 4.0]`), `skyDriftDegreesPerSecond`
    (`0.0..0.25`), `sunAzimuthDegrees` (`[-180, 180]`), `sunElevationDegrees`
    (`[-60, 60]`), `brightness` (`[0.25, 2.0]`), `flowSpeed` (`[0.25, 3.0]`),
    `doppler` (`[0.0, 1.0]`), `glow` (`[0.0, 2.0]`), `flares` (`[0.0, 2.0]`).
- `defaultMode`: visitor default Real vs Free sky.
- **Worked examples** in `data/place-examples.json`:
  `destination.aurora-black-ice-shore` (`procedural-sky` with aurora),
  `destination.galactic-ledge` (`procedural-sky` with stars & moon).

## 1b. Standalone sky mask (`skyMask`, Locus 2.0.0+ / protocol `1.7.1`)

For terrestrial Views that do **not** declare a procedural `sky` block, set
top-level `"skyMask": "sky-mask.png"` (`minimumAppVersion >= "1.7.1"`,
`locus.view.sky-mask.v1`) to supply a `2:1` 8-bit grayscale PNG (`color_type == 0`,
white = sky, black = terrain/horizon). Locus uses `skyMask` to clip universal 3D
volumetric weather clouds, rain, and snowfall cleanly behind the horizon
silhouette. Mutually exclusive with `sky`, `celestial`, `nearOrbit`, and
`blackHole`.

## 2. Painted clouds (`clouds`, App 1.3.0+)

Contract: `tools/clouds_contract.py`. Animates clouds painted in the panorama
using two matching `2:1` 8-bit PNGs (max width `4096`):

- `clouds.mask`: 8-bit grayscale PNG (color type `0`) selecting movable clouds.
- `clouds.fill`: 8-bit RGB PNG (color type `2`, identical dimensions) filling
  sky exposed behind moving clouds.
- Controls: `horizonDegrees`, `altitudeMeters`, `seaDepthMeters`,
  `windMetersPerSecond`, `windTowardDegrees`, `cycleSeconds`, `evolution`,
  `breathing`.
- Check overlap if paired with `sky.mask`; excluded when `sunPath.daySky`,
  `panoramaGrade`, or `light` are present.
- **Worked example**: `destination.sunlit-cloud-walkway`.

## 2b. Volumetric 3D Cloud Sea (`cloudSea`, 1.6.3+ / updated in Locus 2.0.0)

Contract: `tools/cloud_sea_contract.py` (`minimumAppVersion >= "1.6.3"`,
`locus.view.cloud-sea.v1`). Renders a continuous 360° volumetric cloud sea or
overhead cumulus deck with 24-hour `sunPath` solar/lunar lighting and optional
`contact` heightfield around View midground:

- Required: `version: 1`, `altitudeMeters` (`[-250, 250]` in Locus 2.0.0+ —
  negative sits below the Room as a cloud sea; positive floats overhead),
  `reliefMeters` (`[2, 80]`), `windMetersPerSecond` (`[0, 40]`),
  `windTowardDegrees` (`[-180, 180]`).
- Optional tuning: `shellHeightMeters` (`[0, 30]`, default `6.5`), `shellCount`
  (`0..6`, default `4`), `macroTileMeters` (`[80, 1200]`, default `340`),
  `detailTileMeters` (`[20, 400]`, default `92`), `opacity` (`[0.2, 1.0]`,
  default `0.96`), **`coverage`** (`[0.0, 1.0]`, default `0.85`, Locus 2.0.0+),
  **`baseDeck`** (boolean, default `true` = continuous lower stratus sea,
  `false` = discrete 3D cumulus puffs with open gaps down to the skybox, Locus
  2.0.0+), `silverLining` (`[0, 3.0]`, default `1.35`), `selfShadow`
  (`[0, 3.0]`, default `1.25`), `exposure` (`[0.3, 3.0]`, default `1.08`),
  `cloudTint` (`[r, g, b]` in `[0, 2]`), optional `contact`, and optional
  `light`. (Scene/visitor runtime overrides under `capabilityOverrides.groups.cloudSea`
  also expose `numbers.altitude`, `numbers.horizonReach` `1.5..15.0` km,
  `numbers.detail` `0.4..1.5`, and `flags.baseDeck`.)
- Optional top-level `weatherCloudsDefaultVisible` (`true`/`false`, default
  `false`) controls whether volumetric 3D weather clouds start visible on Views
  without `cloudSea`.
- Cannot coexist with root `water`, `shore`, `midground.water`, painted
  `clouds`, `celestial`, `nearOrbit`, or `blackHole`.

## 3. 24-hour sun path & day-night blends (`environment.sunPath`)

Contract: `tools/sun_path_contract.py` (`1.3.0+`).

### Base requirements (`1.3.0+`)
- Both `panorama.path` and `environment.imageBasedLight` must be **free of a
  painted sun and sun-centered glare**. Check with `tools/sun_free_sky_check.py`.
- Set `"sunFreeSky": true` in `environment.sunPath` and add a `"sun-free-sky"`
  entry to `destination.json`'s `provenanceDetail.components` with non-empty
  `notes` (if `aiGenerated: true`, `providers` is also required):
  ```json
  {
    "provenanceDetail": {
      "formatVersion": 1,
      "components": [
        {
          "component": "sun-free-sky",
          "aiGenerated": false,
          "notes": "Verified panorama and IBL with tools/sun_free_sky_check.py"
        }
      ]
    }
  }
  ```
- Optional `disc.skyMask`: `2:1` 8-bit grayscale PNG (`<= 4096` wide) admitting
  the moving solar disc behind foreground edges.
- Cannot coexist with `environment.directSun`, `celestial`, or static
  `sunVisibility` bakes.

### Day/night atmosphere and paired panoramas (`1.4.9–1.4.11`)
- **`daySky`, `panoramaGrade`, `light` (`1.4.9+`)**:
  - `daySky` (`haze`, `exposure`) renders clear daylight sky through `sky.mask`.
  - `panoramaGrade` tints and dims the painted panorama across `2..16` strictly
    increasing `elevationDegrees` stops (`-90..90`) with linear RGB `color`
    (`0..4`).
  - `light` drives Room lighting and `ambientEV`; set `"midground": true` to
    illuminate `midground.path` dynamically.
  - Both `daySky` and `panoramaGrade` require root `sky` with `sky.mask`. They
    exclude `clouds`, `midground.water`, `midground.flowingWater`, `sky.aurora`,
    and `media` (unless paired with `media.dayNight`). Pairing with root
    `water` (including `water.contactCalibration`, without `sky.aurora`)
    requires `minimumAppVersion >= "1.5.1"` (`locus.view.water.day-night.v1`).
- **`panoramaBlend` (`1.4.10+`)**:
  - Blends a distinct aligned full-frame `2:1` night panorama (`path`, exact same
    width/height as `panorama.path`) between `dayElevationDegrees` and
    `nightElevationDegrees` (`-18..10`, `night < day`) with optional
    `nightGrade`.
  - Requires `daySky`, root `sky`, and **`gpuTextures` v2** (`astc-6x6-srgb`
    KTX1) for both `panorama.path` and `panoramaBlend.path`. Legacy singular
    `gpuTexture` is rejected.
- **`shore` or `media.dayNight` alongside `panoramaBlend`**: requires
  `minimumAppVersion >= "1.4.11"`.
- **Keeping your own painted sky & style-fit rule**: realistic procedural stars
  can clash visually with illustrated or painterly Views. When you want to keep
  your own painted day/night skies (or stay faithful to an illustrated style),
  paint `sky.mask` all-black (`0`) while retaining the required `sky` and
  `daySky` blocks; Locus hides procedural stars, Moon, and blue sky while
  preserving the 24-hour clock, `panoramaBlend`, `panoramaGrade`, and dynamic
  Room/midground light.
- **Paired panoramas vs dimming & balanced day/night IBLs**: dimming a single
  daytime panorama alone cannot make sunlit mountains, shadows, or distant lit
  buildings read convincingly at night — use an aligned `panoramaBlend` night
  panorama (+ `gpuTextures` v2 ASTC sidecars) whenever true night fidelity
  matters. For `lighting-ibl.jpg`, soften upper-hemisphere peak highlights and
  temper overly saturated Rayleigh blue toward cool neutral (while preserving
  warm/turquoise ground or lagoon bounce below the horizon) so Room interiors do
  not turn overly blue at night. Also set `environment.condition` (`"day"`,
  `"dusk"`, `"night"`, or `"overcast"`) to match the View's starting mood so
  Room Lights default to an appropriate initial state on entry.
- **Preserving painted clouds with procedural sky & variable sun behind clouds (`1.4.9+`)**:
  to retain painted clouds (and reflections on matching scenes) while letting
  clear sky gaps shift from blue daylight to stars and the Milky Way—and letting
  the solar disc and glare shine faintly through clouds according to cloud
  thickness—split the two masks (`2:1` 8-bit grayscale PNGs, `color_type == 0`,
  max width `4096`, periodic across `±180°`):
  - **`sky.mask`**: set white (`255`) **only** in open clear-sky blue gaps and
    black (`0`) inside painted clouds and terrain/horizon silhouettes. Drive the
    blue-sky transition with a conservative clearness ramp (for example
    `smoothstep(0.36, 0.90) ** 1.15` with ~`0.3–0.5 px` Gaussian feathering and
    a horizon haze taper) so procedural `daySky` and night sky blend cleanly
    without dark cutout halos around wispy cloud borders.
  - **`environment.sunPath.disc.skyMask`**: encode continuous cloud optical
    thickness transmittance (`transmittance = exp(-k * optical ** p)`, for
    example `k = 2.5`, `p = 1.2`)—`255` in open clear sky, mid-high grays
    (`~115–215`) across thin cloud wisps so the sun disc shines softly through,
    low grays (`~20–50`) behind thick cloud cores so only muted diffuse warmth
    comes through, and `0` on solid terrain/horizon ridges with a `2–3 px`
    upward ridge feather. Both solar disc opacity and glare multiply
    continuously by `disc.skyMask`.
  - **Golden-hour warmth, night clouds & heuristic check**: author warm
    amber/golden stops across `0°..8°` in both `light` and `panoramaGrade`, and
    keep deep-night `-12°..-18°` `panoramaGrade` stops low and cool (for example
    around linear `[0.005, 0.008, 0.013]`) so retained clouds read as calm dark
    silhouettes occluding stars instead of glowing bright grey. When retaining a
    bright sunlit daytime panorama triggers `tools/sun_free_sky_check.py`,
    visually confirm every finding is a sunlit cumulus top rather than a
    painted sun before recording `sunFreeSky: true`.
- **Worked example**: `destination.chalk-dune-dawn` (`1.4.0`, includes Blender
  source bundle in `data/place-examples.json`).

```json
{
  "environment": {
    "imageBasedLight": "lighting-ibl.jpg",
    "sunPath": {
      "sunFreeSky": true,
      "startHour": 9,
      "dayDurationSeconds": 3600,
      "maxElevationDegrees": 60,
      "disc": {
        "skyMask": "sun-sky-mask.png",
        "angularSizeDegrees": 0.53
      },
      "daySky": {"haze": 0.25, "exposure": 1.0},
      "panoramaGrade": {
        "stops": [
          {"elevationDegrees": -12, "color": [0.18, 0.22, 0.34]},
          {"elevationDegrees": 15, "color": [1.0, 0.96, 0.92]}
        ]
      },
      "light": {
        "midground": true,
        "stops": [
          {"elevationDegrees": -12, "color": [0.1, 0.14, 0.28], "ambientEV": -2.5},
          {"elevationDegrees": 30, "color": [1.2, 1.15, 1.05], "ambientEV": 0.0}
        ]
      },
      "panoramaBlend": {
        "path": "panorama-night.jpg",
        "dayElevationDegrees": 2,
        "nightElevationDegrees": -10,
        "nightGrade": [1.0, 1.0, 1.0]
      }
    }
  }
}
```
