# Scene overrides reference (`scene.json` → `overrides`)

Every property inside `overrides` is optional and applies **only while the Scene
is active**. Switching away restores the visitor's normal Room and View
preferences.

## 1. Time of day (`dayCycleMode` and `fixedHour`)

Top-level fields on `scene.json` (not nested under `overrides`):

- `dayCycleMode: "followSystem"` (default): tracks the live clock on 24-hour
  `sunPath` Views.
- `dayCycleMode: "fixed"` + `fixedHour` (`0 <= hour < 24`): locks solar time on
  `sunPath` Views (e.g., `6.5` sunrise, `12.0` noon, `17.5` golden hour, `22.5`
  starry night).

## 2. View overrides (`viewAdjustments`, `viewSoundAdjustments`, `viewVideoPlaybackEnabled`)

- **`viewAdjustments`**:
  - `viewDirectionOffsetDegrees`: rotate the View around the Room (`-180` to
    `180`, e.g., lining up a mountain peak or rising sun with the main window).
  - `sunlightTemperatureKelvinOverride`: override Room sunlight warmth (e.g.,
    `2350`–`3200` K for golden hour, `5600`–`6500` K for crisp midday).
  - `sunlightIlluminanceLuxOverride`: override sunlight intensity in lux.
  - `exposureOffsetEV`, `saturationOffset`, `contrastOffset`: subtle picture
    tuning.
  - `rain` (Locus 2.0.0+): universal terrestrial weather override:
    - `level`: `"off"`, `"light"`, `"moderate"`, `"heavy"`, or `"storm"` (rain).
    - `snow`: `"off"`, `"light"`, `"moderate"`, `"heavy"`, or `"blizzard"` (snowfall; set at most one of `level` or `snow` active).
    - `soundStyle`: optional rain sound style (`"auto"`, `"glass"`, `"roof"`, `"leaves"`, `"water"`, `"open"`).
    - `soundVolume`: optional weather audio gain override (`0.0` to `1.0`).
    - `lightning`: optional storm lightning mode (`"off"`, `"subtle"`, `"vivid"`).
  - `droneShow` (Locus 2.0.0+): Sky Show configuration on night/day-cycle Views:
    - `enabled`: boolean.
    - `showID`: show preset identifier string.
    - `placement`: placement preset (`"auto"`, `"horizon"`, `"high"`, etc.).
    - `brightness`: show brightness multiplier.
    - `repeatMode`: `"once"` or `"repeat"`.
    - `repeatIntervalMinutes`: interval between repeats when `repeatMode` is `"repeat"`.
    - `musicEnabled`: boolean controlling synchronized show audio.
  - `capabilityOverrides.groups`: sparse overrides keyed by capability group:
    - `sunCycle.numbers`: `direction`, `sunElevation`, `dayPhaseElevation`,
      `goldenHour`, `haze`, `discSize`, `discIntensity`.
    - `cloudSea.flags` / `cloudSea.numbers`: `visible`, `altitudeMeters`,
      `coverage`, `solidLayer`, `detail`, `reach`, `opacity`.
    - `nightSky.flags` / `nightSky.numbers`: `starsVisible`, `moonVisible`,
      `moonElevation`, `moonAzimuth`, `moonSize`, `auroraVisible`,
      `auroraIntensity`.
    - `mist.flags` / `mist.numbers`: `visible`, `density`, `distance`,
      `sunScattering`.
    - `skyBody.flags` / `skyBody.numbers`: `visible`, `azimuthDegrees`,
      `elevationDegrees`, `angularDiameterDegrees`, `brightness`, `flowSpeed`,
      `rotationSpeed`.
    - `shore.numbers`: surf/wave/exposure tuning overrides on `shore` Views.
- **`viewSoundAdjustments`**: sparse sound enable/gain overrides for View
  ambient sound sources.
- **`viewVideoPlaybackEnabled`**: boolean to enable or pause looping panorama
  video (`media`) for this Scene.

## 3. Room overrides

- **`roomLightsOn`**: boolean (`true` / `false`) for the Room's master lights
  switch (e.g., `true` for cozy night scenes, `false` for bright sunlit day).
- **`roomLightingAdjustments`**:
  - `overallBrightnessOffsetEV`: master EV trim for Room lights (e.g., `-0.6`).
  - `lightsByID`: map of `luminaireGroupID` → `{ "isEnabledOverride": bool, "brightnessOffsetEV": number }`
    (for example, turning off overhead fixtures while boosting fireplace and
    accent lamps).
- **`roomInteractiveStates`**: map of `controlID` → `stateID` (e.g., opening
  balcony doors or lighting a hearth on Rooms with `interactiveStates`).
- **`roomSoundAdjustments`**: sparse overrides for Room ambient audio sources.
- **`roomAmbientAnimations`**: sparse enabled/speed/interval overrides for Room
  ambient animations.
- **`roomCapabilityOverrides`**: sparse overrides for Room capability groups.
- **`deskHidden`**: boolean (`true` hides the virtual desk on desk seats for a
  pure relaxation Scene).

## 4. Custom seats (`overrides.customSeats`, up to 16)

Define Scene-specific viewpoints without modifying the underlying Room USDZ:

```json
{
  "id": "scene-seat.hearth-view",
  "title": "Hearth Armchair",
  "positionMeters": [0.1, 0.0, 0.4],
  "yawDegrees": 12.0,
  "eyeHeightMeters": 1.15,
  "allowsOutsideRoom": false,
  "localizations": {
    "zh-Hans": "壁炉扶手椅",
    "ja": "暖炉のアームチェア"
  }
}
```

- `positionMeters`: `[x, y, z]` floor-relative coordinates in Room space.
- `yawDegrees`: facing direction in degrees (default `0`).
- `eyeHeightMeters`: `[0.3, 3.0]` m (default `1.2`).
- `allowsOutsideRoom`: boolean (default `true`; set `false` for indoor seats).
- Set top-level `"seatID"` to the custom seat's `id` to enter the Scene at that
  viewpoint immediately.

## 5. Room Music override (`overrides.roomMusicOverride`)

Three modes:

- **Silence Room music**: `{ "mode": "off" }`
- **Select an installed track**: `{ "mode": "track", "trackID": "<package-id>/<source-id>", "gain": 0.4 }`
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
displays naturally across Locus's supported languages.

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

Compile and validate `.ldec` tracks with `tools/decor_lights.py`; see
`reference/locusplace-format.md#decor-lights-decorlights-app-171` for every
layout element kind (`string`, `zigzag`, `icicles`, `curtain`, `wrap`, `tree`,
`canopy`, `figure`), animation mode (`steady`, `twinkle`, `sparkle`, `breathe`,
`alternate`, `chase`), and the `LDEC v1` binary format.
