# Scene overrides reference (`scene.json` → `overrides`)

Every property inside `overrides` is optional and applies **only while the Scene
is active**. Switching away restores the visitor's normal Room and View
preferences. Author only valid field names, ranges, and coherent combinations:
the packer and schema reject invalid known fields and simultaneous active rain
and snow even though the runtime may clamp out-of-range values or ignore
unknown keys when decoding. Set `"minimumAppVersion": "2.0.0"` in
`locusplace.json` for Scenes that rely on 2.0 weather or Sky Show overrides
(`"1.7.1"` is the protocol floor for `decorLights`).

## 1. Time of day (`dayCycleMode` and `fixedHour`)

Top-level fields on `scene.json` (not nested under `overrides`):

- `dayCycleMode: "followSystem"` (default): tracks the live clock on 24-hour
  `sunPath` Views.
- `dayCycleMode: "fixed"` + `fixedHour` (`0 <= hour < 24`): locks solar time on
  `sunPath` Views (e.g., `6.5` sunrise, `12.0` noon, `17.5` golden hour, `22.5`
  starry night).

## 2. View overrides (`viewAdjustments`, `viewSoundAdjustments`, `viewVideoPlaybackEnabled`)

### Lighting, color, and orientation (`viewAdjustments`)

- `viewDirectionOffsetDegrees`: rotate the View around the Room (`-180` to
  `180`).
- `visibleSkyOffsetEV`, `roomLightingOffsetEV`: relative EV trims for visible
  sky and Room IBL brightness, each −4..4. Legacy `environmentBrightness`
  and `sunlightOffsetEV` are decode-only. For new work use these separate
  trims and `sunlightIlluminanceLuxOverride` for direct sunlight.
- `contrastOffset`, `saturationOffset`: relative SDR offsets of −0.5..0.5 and −1..1 respectively.
- `sunlightEnabledOverride` (boolean), `sunPositionProgressOverride` (0..1),
  `sunlightIlluminanceLuxOverride` (`0..20,000` lux on standard Views;
  `0..120,000` on specialized Views), `sunlightTemperatureKelvinOverride`
  (2000..8000 K, e.g., `2350`–`3200` K golden hour, `5600`–`6500` K midday).

### Night sky top-level overrides (`viewAdjustments`)

> **Important:** `nightSky` is **not** a `capabilityOverrides.groups` key.
> High-level night-sky overrides sit directly on `viewAdjustments`, while
> fine-grained capability groups live under `"stars"`, `"twilight"`, `"moon"`,
> `"aurora"`, `"aurora-band/0"`..`"aurora-band/3"`, `"skyBody"`, `"meteors"`,
> and `"fireworks"`.

- Real sky: `realSkyEnabled` (boolean), `realSkyLatitudeDegrees` (`-90..90`),
  `realSkyLongitudeDegrees` (`-180..180`), `realSkyPlaceID` (string, use with both coordinates),
  `realSkyTimeOffsetHours` (`-12..12`).
- Stars & Milky Way: `starBrightnessOverride` (`0.25..2`),
  `starAzimuthOverride` (`-180..180`), `milkyWayStyleOverride` (`"realistic"` or
  `"vivid"`), `milkyWayBrightnessOverride` (`0..2`),
  `milkyWayCenterAzimuthOverride` (`-180..180`),
  `milkyWayCenterElevationOverride` (`-90..90`), `milkyWayTiltOverride`
  (`-180..180`).
- Moon: `moonEnabledOverride` (boolean), `moonSizeScaleOverride` (`1..3`),
  `moonDrawnDiameterDegreesOverride` (`0.5172..11.84` visitor cap),
  `moonBrightnessOverride` (`0..2`), `moonIlluminationOverride` (`0..1`),
  `moonAzimuthOverride` (`-180..180`), `moonElevationOverride` (`0..85`).
- Aurora: `auroraEnabledOverride` (boolean), `auroraIntensityOverride` (`0..2`).

### Weather: rain, snowfall, and lightning (`viewAdjustments.rain`, Locus 2.0.0+)

Universal terrestrial weather override. Rain and snow are mutually exclusive —
set at most one of `level` or `snow` active (never set both active; validator
and schema reject simultaneous active rain and snow):

- `level`: `"off"`, `"light"`, `"moderate"`, `"heavy"`, or `"storm"` (rain).
- `snow`: `"off"`, `"light"`, `"moderate"`, `"heavy"`, or `"blizzard"`
  (snowfall).
- `soundStyle`: `"gentle"` (default), `"glass"`, or `"roof"`.
- `soundVolume`: `0.0..1.0` (factory default `0.25`).
- `lightning`: object (author only with active rain — never dry or in snow):
  - `enabled`: boolean (default `false`).
  - `frequency`: `0.0..1.0` (default `0.5`).
  - `distanceKilometers`: `0.5..5.0` (default `2.0`; thunder delay follows
    distance physically).
  - `flashBrightness`: `0.0..1.0` (default `0.65`; `0` keeps thunder without
    flash).

```json
"rain": {
  "level": "heavy",
  "soundStyle": "glass",
  "soundVolume": 0.65,
  "lightning": {
    "enabled": true,
    "frequency": 0.45,
    "distanceKilometers": 2.2,
    "flashBrightness": 0.7
  }
}
```

### Drone Show (`viewAdjustments.droneShow`, Locus 2.0.0+ / top-level `droneShow`, Locus 2.0.1+)

> **Built-in vs. bundled portable shows:** Scenes targeting Locus `2.0.0+` can
> opt into built-in picker shows (`"living-earth"` or `"drone-fireworks"`).
> Starting in **Locus 2.0.1** (`minimumAppVersion >= "2.0.1"`), a portable
> `.locusplace` Scene can also bundle a top-level `droneShow` (`.ldsh` binary
> track `<= 12 MiB` and optional synchronized `.m4a` soundtrack `<= 16 MiB`) and
> select it with `viewAdjustments.droneShow.showID: "scene"`. Bundled shows also
> transfer ephemerally to SharePlay guests for the duration of the session.

- `enabled`: boolean (default `false`).
- `showID`: `"living-earth"` (default), `"drone-fireworks"`, or `"scene"`
  (requires a bundled top-level `droneShow` and `minimumAppVersion >= 2.0.1`).
- `placement`: object:
  - `azimuthDegrees`: `-180..180` (default `0`; `0` faces `-Z`, positive turns
    toward `+X`).
  - `headingDegrees`: `-180..180` (default `0`).
  - `distanceMeters`: `40..600` (default `220`).
  - `altitudeOffsetMeters`: `-40..80` (default `0`).
  - `stageMode`: `"sky"` (default) or `"courtyard"`.
  - `anchorMeters`: optional `[x, y, z]` each in `-600..600` (Room coordinates
    when `stageMode == "courtyard"`).
  - `worldScale`: optional `0.1..8.0` (when `stageMode == "courtyard"`).
- `brightness`: `0.25..1.5` (default `1.0`).
- `repeatMode`: `"once"` (default), `"loop"`, or `"interval"`.
- `repeatIntervalMinutes`: `1..60` (default `5.0`, used when `repeatMode` is
  `"interval"`).
- `musicEnabled`: boolean (default `false`; applies only when the show has a
  soundtrack).

```json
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
}
```

#### Compose and review the show

1. Match the program to the intended motion. Use `living-earth` for a slowly
   turning globe or `drone-fireworks` for rising lights and expanding bursts.
   The latter is a drone program. The separate `fireworks` effect is an
   independent layer. Preview the drone program alone before combining effects.
   Both built-ins are silent. Room Music can provide independent ambience.
2. Start with the night Scene in `examples/locusplace/weather-show-scene/`.
   On a day-cycle View, use a fixed night hour for a dependable dark backdrop
   if the brief allows it. Check the actual horizon and window opening from
   the selected seat. For a sky show, adjust azimuth and altitude to clear
   ridges, then distance to fit the widest burst or the whole globe. For a
   courtyard, fit the anchor and scale to the Room. Check nearby roof edges
   and columns from another available seat.
3. Compare with the reference at a similar apparent size. Leave dark space
   around the silhouette. If the coastline blends together or bursts wash
   out, check mist, competing sky effects and brightness before moving the
   show closer. If a region disappears behind a roof, adjust placement.
4. After packing and validation, watch the opening, fullest formation, changes
   between formations and ending in playback. For a loop check the restart.
   For interval playback distinguish the planned pause from a missing show.
   Check whether another effect hides the focal point during a change.
   Screenshots document framing. Only report motion or timing as verified
   when observed in playback.

#### Original show concepts

For a storyboard request, label it as concept art and leave custom cues out
of Scene JSON. Sketch a front and angled view to check depth and dark gaps.
Spend detail on recognizable features such as a jaw opening or window
outline. For a swimming animal, draw how the tail follows the head. For a
building, try a fixed scale with moving light along the edges. Give each
transition a visible intermediate shape, such as a shrinking ring becoming
a star, and show how it leads into the next act.

### Capability overrides (`viewAdjustments.capabilityOverrides.groups`)

Each group holds optional `numbers`, `flags`, `colors`, and `choices` maps:

- **`eclipse`** (Locus 2.0.1+ Sky Events › Solar & Lunar Eclipses; solar eclipses
  require a 24-hour `sunPath` View, lunar eclipses work on compatible 24-hour
  and terrestrial procedural night-sky Views):
  - `choices`: `kind` (`"solar"` or `"lunar"`, required to enable),
    `playbackMode` (`"cinematic"` default or `"realTime"`).
  - `flags`: `isPlaying` (default `true`; runtime-saved `isFinished`,
    `weatherOverridden`).
  - `numbers`: `timelineVersion` (`1` legacy fixed contact timeline or `2`
    default 24-hour Eclipse Day), `progress` (`0..1`, default `0`),
    `durationSeconds` (`30..600`, default `180`, presets `90`/`180`/`300`),
    `anchorHour` (`0..24`, scheduled maximum-eclipse hour such as `12` solar /
    `0` lunar), `trajectoryTiltDegrees` (`-45..45`, defaults `18` solar / `-12`
    lunar), `solarRadiusRatio` (`1.03..1.05`, default `1.04`, solar only),
    `danjon` (`0..4`, default `2.4`, lunar Blood Moon brightness scale).
    (Runtime-saved alignment/clock fields `eventDayOffset`, `savedWorldHour`,
    `resolvedSolarHour`, `resolvedSolarElevationDegrees`,
    `resolvedMoonAzimuthDegrees`, `resolvedMoonElevationDegrees`, and
    `visualSkyBiasHours` are also validated by schema but normally omitted in
    hand-authored Scenes.)
- **`cloudSea`**:
  - `flags`: `visible`, `enabled` (`baseDeck` is deprecated in Locus 2.0.1 and
    ignored by the viewer; omit it in new Scenes).
  - `numbers`: `altitude` (`-250..250` m), `coverage` (`0..1`), `opacity`
    (`0.2..1.0`), `horizonReach` (`1.5..15.0` km, distant taper for below-viewer
    clouds), `detail` (`0.4..1.5`), `wind` (`0..40` m/s),
    `direction` (`-360..360` deg).
- **`mist`** (View `midground.atmosphericMist`):
  - `flags`: `enabled`.
  - `numbers`: `density` (`0..1`), `startDistance` (`0..1000` m),
    `heightFalloff` (`1..2000` m), `sunScattering` (`0..1`).
- **`skyBody`** (terrestrial night-sky celestial body):
  - `choices`: `mode` (`"off"`, `"moon"`, `"blackHole"`, `"planet"`), `planetID`
    (installed celestial View ID when `mode == "planet"`).
  - `numbers`: `azimuth` (`-180..180`), `elevation` (`-20..85`), `size`
    (`3..28` deg, planet angular diameter), `brightness` (`0.25..2`),
    `flowSpeed` (`0.25..3`), `doppler` (`0..1`), `glow` (`0..2`), `flares`
    (`0..2`), `roll` (`-180..180`), `driftSpeed` (`0..0.25` deg/s),
    `rotationSpeed` (`0..4`), `sunAzimuth` (`-180..180`), `sunElevation`
    (`-60..60`).
- **`fireworks`** (Locus 2.0.0+ Sky Shows › Fireworks; Locus 2.0.1+ also
  supports bundled top-level inline `fireworks` scripts with `program: "scene"`
  and optional `.m4a` soundtrack `<= 16 MiB` when `minimumAppVersion >= 2.0.1`;
  every cue field is explained under
  [Custom fireworks](../../../../reference/locusplace-format.md#custom-fireworks-fireworks-locus-201)):
  - `flags`: `enabled` (default `false`), `musicEnabled` (default `true`).
  - `choices`: `program` (`"golden-cascade"` default, `"quiet-evening"`, or
    `"scene"` with a bundled top-level `fireworks` script),
    `repeatMode` (`"once"` default, `"loop"`, or `"interval"`).
  - `numbers`: `sound` (`0..1`, default `0.75`), `distance` (`12..1200` m,
    default `450`), `repeatIntervalMinutes` (`1..60`, default `5`),
    `intervalScale` (`0.25..4`, default `1`), `brightness` (`0.25..1`, default
    `0.75`), `direction` (`-180..180` deg; omit for auto placement), `height`
    (`-45..15` deg, default `0`).
- **`meteors`** (Locus 2.0.0+ Night Sky › Shooting Stars):
  - `flags`: `enabled` (default `true` on terrestrial procedural night skies).
  - `numbers`: `interval` (`1..60` mean minutes, default `7`), `brightness`
    (`0.25..2`, default `1`).
- **`sunCycle`**:
  - `flags`: `automatic` (run or pause the 24-hour clock), `disc` (show or hide
    the solar disc).
  - `choices`: `horizon` (`"terrainRidge"` default, aligns sunrise/sunset
    landmarks to the `skyMask` skyline ridge; `"seaLevel"`, aligns to 0° sea
    level — Locus 2.0.1+).
  - `numbers`:
    - `duration` (`60..86400` s): full 24-hour cycle length.
    - `hour` (`0..24`): solar clock hour; drives the sun's horizontal azimuth
      and altitude.
    - `latitude` (`-90..90` deg, Locus 2.0.1+): observer latitude driving the
      seasonal solar orbit (default `25°`).
    - `season` (`0..360` deg, Locus 2.0.1+): Sun's ecliptic longitude (`0°` =
      March equinox, `90°` = June solstice, `180°` = September equinox, `270°` =
      December solstice; default `60°`). Used together with `latitude` on 24-hour
      Views unless legacy `elevation` is set alone.
    - `elevation` (`10..85` deg): legacy peak noon altitude
      (`maxElevationDegrees`) of the sine arc; kept for compatibility when
      `latitude` and `season` are both omitted.
    - `direction` (`-180..180` deg): horizontal azimuth offset
      (`azimuthOffsetDegrees`) rotating the entire solar arc independently of
      the panorama so sunrise or sunset frames cleanly in a window or valley.
    - `sunElevation` (`-18..85` deg): **pins the geometric altitude** of the sun
      disc, glare, directional sunlight, shadows, and sky sun position instead
      of computing altitude from `sin(π · (hour - 6) / 12)`. Because azimuth
      still advances with `hour` (both during automatic cycles and when a
      visitor drags the time slider), setting `sunElevation` makes the sun sweep
      **horizontally at a constant altitude** (e.g., polar/midnight-sun motion,
      or lifting a sunrise sun disc above a tall mountain ridge).
    - `dayPhaseElevation` (`-18..60` deg): **decouples atmospheric lighting
      phase** (Rayleigh/Mie sky tint, golden-hour warmth, panorama grade, 3D
      midground and Room IBL exposure, and twilight star visibility) from
      `sunElevation`. For example, `sunElevation: 9.2` lifts the visible sun
      disc above an alpine ridge while `dayPhaseElevation: 1.8` keeps the entire
      sky and interior bathed in low-horizon sunrise light.
    - `goldenHour` (`0..2`): extra low-sun warmth boost on top of the natural
      elevation curve (combined warmth clamps at `1.25`).
    - `haze` (`0..1`), `skyExposure` (`0.25..4`), `night` (`0..1000` lux),
      `discSize` (`0.001..5` deg), `discIntensity` (`0..20`).
  - `colors`: `discColor` (`[r, g, b]` in `0..1`).
  - Example — ridge sunrise with lifted disc, low-horizon golden atmosphere, and
    horizontal time-scrub sweep:
    ```json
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
    ```
- **Night-sky capability groups**:
  - `stars`: `numbers` `twinkle` (`0..1.5`), `density` (`4.5..7.0`), `size`
    (`0..2`), `color` (`0..1.5`).
  - `twilight`: `numbers` `direction` (`-180..180`), `strength` (`0..2`),
    `height` (`0.5..3`); `colors` `color` (`[r, g, b]` in `0..0.2`).
  - `moon`: `numbers` `cap` (`0..1`).
  - `aurora`: `flags` `activity`; `choices` `palette` (`"classic"`, `"storm"`,
    `"low-latitude"`); `numbers` `north` (`-180..180`), `period` (`120..3600`),
    `onset` (`0..3600`), `strength` (`0..1.5`), `speedup` (`0..2`).
    (`aurora-band/0`..`aurora-band/3` override individual arc fields.)
- **`shore`**:
  - `numbers`: `height` (`0.35..1.65`), `chop` (`0..1.6`), `curl` (`0..1.6`),
    `clarity` (`0.5..1.6`), `foam` (`0.25..1.6`), `sparkle` (`0..1.8`).
  - `choices`: `palette` (`"olive"`, `"jade"`, `"turquoise"`, `"pacific"`).

### Additional capability groups

Use only groups present on the target. Get IDs and indices from the selected
Room or View manifest or a Studio export. Use the same nesting under
`roomCapabilityOverrides.groups` for Room features. Values below go in
`numbers` unless another map is named. Colors are three channels in 0..1
except twilight. Missing keys inherit the authored setting.

| Group | Fields and ranges |
|---|---|
| `aurora-band/0` through `aurora-band/3` | `elevationDegrees` 2..178, `brightness` 0..2, `thicknessKm` 0.8..12, `raySpeedKmPerSecond` 0..8, `rayWidthKm` 2..40, `rayContrast` 0..15, `waviness` 0..2 |
| `clouds` | `flags.enabled`, `wind` 0..30, `direction` −360..360, `evolution` 0..5, `breathing` 0..0.15, `cycle` 5..120, `fade` 0..1, `altitude` 200..12000, `seaDepth` 0..5000 |
| `celestial` | `period` 120..86400, `longitude`, `direction`, `sunDirection` −360..360, `tilt` −180..180, `elevation`, `sunElevation` −90..90, `size` 1..60, `night` 0..2, `atmosphere` 0..1, `discSize` 0.001..5, `discIntensity` 0..20, `cloudDrift` 0.5..2, `cloudEvolution`, `cloudShadow` 0..1, `flags.disc`, `colors.atmosphereColor`, `colors.discColor` |
| `orbit` | `period` 3600..86400, `cloudDrift` 0.5..2 |
| `blackHole` | `driftSpeed` 0..2, `flowSpeed` 0.25..3, `doppler` 0..1, `glow`, `flares` 0..2, `detail`, `brightness` 0.5..2 |
| `pointLights` | `flags.enabled`, `brightness`, `speed` 0..2 |
| `breeze` | `amount` 0..15, `period` 0.5..30, `direction` −360..360 |
| `animation/<id>` | `flags.enabled`, `speed` 0.25..2, `intervalMin` ≤ `intervalMax` in 0..3600 seconds |
| `interactive/<id>` | `choices.state` names an existing state on that control |
| `fireflies/<volumeID>` | `flags.enabled`, `colors.color`, `density`, `jitter` 0..1, `size` 1..20, `period` 1.5..20, `duty` 0.05..0.8, `drift` 0..0.5 |
| `flowingWater/<index>` | Zero-based index in the authored list, `flags.mist`, `colors.color`, `whiteness` 0..1.5 |

For `water/<regionID>` use `colors.color`, `colors.glowColor` and these numbers.

| Range | Fields |
|---|---|
| 0..20 | `height`, `glint` |
| 0.05..1000 | `length` |
| −100..100 | `speed`, `flowX`, `flowZ` |
| −360..360 | `direction` |
| 0..1 | `roughness`, `density`, `halo`, `patchiness` |
| 0..50 | `absorptionR`, `absorptionG`, `absorptionB` |
| 0..8 | `reflection` |
| 0..4 | `caustics`, `foam`, `glow`, `sparkle` |
| 0..0.5 | `swash` |
| 0.5..60 | `shorePeriod` |
| 0.02..2 | `pulse` |
| 2..50 | `patchSize` |
| 0.25..100 | `bedTile`, `particleTile`, `sparkleTile` |
| 0.1..1000 | `bedScale` |
| 0..5 | `glowNear`, `glowFar` |
| 0..2 | `bedGlow`, `particles`, `sparkleWave`, `flashes` |

Example 1 — Cloud Sea tuning on a `cloudSea` View:

```json
{
  "capabilityOverrides": {
    "groups": {
      "cloudSea": {
        "flags": {
          "visible": true,
          "baseDeck": false
        },
        "numbers": {
          "altitude": -18.0,
          "coverage": 0.7,
          "horizonReach": 10.0,
          "detail": 1.1
        }
      }
    }
  }
}
```

Example 2 — Clear-night Sky Show overrides on a night/day-cycle View:

```json
{
  "rain": {
    "level": "off",
    "snow": "off"
  },
  "capabilityOverrides": {
    "groups": {
      "fireworks": {
        "flags": {
          "enabled": true,
          "musicEnabled": false
        },
        "choices": {
          "program": "quiet-evening",
          "repeatMode": "interval"
        },
        "numbers": {
          "sound": 0.6,
          "distance": 450,
          "repeatIntervalMinutes": 10,
          "brightness": 0.8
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

### View sound & video (`viewSoundAdjustments`, `viewVideoPlaybackEnabled`)

For either sound override, use source IDs from the corresponding package.
`isEnabledByID` maps IDs to booleans. `volumeByID` maps them to 0..1.
`masterByRole` uses alternating role names and 0..1 gains in an array.
Use each of `background`, `effect`, `music` at most once. Replace sample IDs
with actual source IDs. This example is the value of one sound override.

```json
{
  "isEnabledByID": {"brook": true},
  "volumeByID": {"brook": 0.4},
  "masterByRole": ["background", 0.6, "effect", 0.8]
}
```


- **`viewSoundAdjustments`**: sparse `{ "isEnabledByID", "volumeByID", "masterByRole" }` overrides for View ambient sound sources.
- **`viewVideoPlaybackEnabled`**: boolean to enable or pause looping panorama
  video (`media`) for this Scene.

## 3. Room overrides

- **`roomLightsOn`**: boolean (`true` / `false`) for the Room's master lights
  switch.
- **`roomLightingAdjustments`**:
  - `overallBrightnessOffsetEV`: master EV trim for Room lights (−4..4).
  - `lightsByID`: key by the Room's luminaire group ID. Supply any of
    `isEnabledOverride` (boolean), `brightnessOffsetEV` (−4..1) and
    `colorOverride`. Use exactly one color model. Temperature takes
    `kelvin` 1000..12000 and sRGB takes three `components` in 0..1.
- **`roomInteractiveStates`**: map of `controlID` → `stateID` (e.g., opening
  balcony doors or lighting a hearth on Rooms with `interactiveStates`).
- **`roomSoundAdjustments`**: sparse `{ "isEnabledByID", "volumeByID", "masterByRole" }` overrides for Room ambient audio sources.
- **`roomAmbientAnimations`**: key each map by the authored animation ID.
  `isEnabledByID` values are booleans, `speedByID` values are 0.25..2
  multipliers and `intervalByID` values contain both `minimumSeconds`
  and `maximumSeconds`. Use 0 ≤ min ≤ max ≤ 3600, both zero for continuous.
- **`roomCapabilityOverrides`**: sparse `ViewCapabilityOverrides` (`{ "groups": { ... } }`) for Room capability groups (such as `water/<regionID>` or `flowingWater/<index>`).
- **`deskHidden`**: boolean (`true` hides the virtual desk on desk seats for a
  pure relaxation Scene).

Example inside `overrides`. Replace the IDs with ones from the Room.

```json
{
  "roomLightsOn": true,
  "roomLightingAdjustments": {
    "overallBrightnessOffsetEV": -0.6,
    "lightsByID": {
      "desk": {"colorOverride": {"mode": "temperature", "kelvin": 2700}},
      "rim": {"colorOverride": {"mode": "srgb", "components": [0.4, 0.6, 1]}}
    }
  },
  "roomAmbientAnimations": {
    "isEnabledByID": {"fan": true},
    "speedByID": {"fan": 0.75},
    "intervalByID": {"fan": {"minimumSeconds": 5, "maximumSeconds": 12}}
  }
}
```

## 4. Custom seats (`overrides.customSeats`, up to 16)

Define Scene-specific viewpoints without modifying the underlying Room USDZ:

```json
{
  "id": "scene-seat.hearth-view",
  "title": "Hearth Armchair",
  "positionMeters": [0.1, 1.35, 0.4],
  "yawDegrees": 12.0,
  "eyeHeightMeters": 1.15,
  "allowsOutsideRoom": false,
  "localizations": {
    "zh-Hans": "壁炉扶手椅",
    "ja": "暖炉のアームチェア"
  }
}
```

- `positionMeters`: `[x, y, z]` **eye point** in Room-local meters (`y` sets
  exact eye height; virtual floor sits at `y - eyeHeightMeters`).
- `yawDegrees`: horizontal facing in degrees (`0` faces Room `-Z`, positive
  turns right/`+X`, default `0`).
- `eyeHeightMeters`: `[0.3, 3.0]` m (default `1.2`).
- `allowsOutsideRoom`: boolean (default `true`; set `false` for indoor seats).
- Set top-level `"seatID"` to the custom seat's `id` to enter the Scene at that
  viewpoint immediately.

## 5. Room Music override (`overrides.roomMusicOverride`)

Omit the override to inherit music. Custom gain is 0..1 (default 0.3).

- **Silence Room music**: `{ "mode": "off" }`
- **Select an installed track**: `{ "mode": "track", "trackID": "<spaceID>/<sourceID>" }`
- **Bundle a custom audio loop**:
  ```json
  {
    "mode": "custom",
    "title": "Winter Piano",
    "localizations": { "zh-Hans": "冬日钢琴" },
    "gain": 0.35,
    "path": "music.m4a"
  }
  ```
  Supported extensions: `.m4a`, `.aac`, `.mp3`, `.wav`, `.caf` (`<= 32 MiB`,
  must decode cleanly as playable audio).

## 6. Localizations (`localizations`)

Include language-tagged `{ "title", "description" }` blocks (up to 32 BCP-47
tags such as `zh-Hans`, `zh-Hant`, `ja`, `ko`, `de`, `fr`, `es`) so your Scene
displays naturally across Locus's supported languages. A legacy `caption` is
read if `description` is absent. Seat, music and decor localizations map
each tag directly to a title string.

## 7. Decor Lights (`decorLights`, Locus 2.0.0+ / protocol `1.7.1`)

Top-level field on `scene.json` (not nested under `overrides`). Requires a
non-null `roomID` and `minimumAppVersion >= "1.7.1"` in `locusplace.json`:

```json
"decorLights": {
  "title": "Lanterns",
  "path": "lights.ldec",
  "yardViewIDs": ["destination.snowy-pine-valley"],
  "localizations": { "zh-Hans": "灯笼", "ja": "ランタン" }
}
```

`yardViewIDs` names 1–16 distinct Views when present. Omit to use the Scene View.
Compile and validate `.ldec` tracks with `tools/decor_lights.py`; see
`reference/locusplace-format.md#decor-lights-decorlights-app-171` for every
layout element kind (`string`, `zigzag`, `icicles`, `curtain`, `wrap`, `tree`,
`canopy`, `figure`), animation mode (`steady`, `twinkle`, `sparkle`, `breathe`,
`alternate`, `chase`), and the `LDEC v1` binary format.
