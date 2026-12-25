# Reproducible `.locusplace` examples

[`build_examples.py`](build_examples.py) creates four small, self-contained
Package v2 archives for public authoring and validation. They include decoded
16×8 PNGs, strict provenance, a stored USDZ with a root USDA layer, per-file
SHA-256 records, and the canonical package `contentHash`. No network,
provider, paid generation, or private asset is involved.

| Archive | Declared content |
| --- | --- |
| `view-only.locusplace` | one Destination/View with a declared thumbnail |
| `room-only.locusplace` | one Space/Room |
| `combined.locusplace` | one View, one Room, and one virtual-space Experience |
| `scene-only.locusplace` | one pure-recipe Scene (`catalog/scenes/<id>/scene.json`) referencing a Room and View with custom seat and lighting overrides (Locus 1.6.3+) |

```sh
python3 examples/locusplace/build_examples.py /tmp/locusplace-examples
python3 tools/validate_locusplace.py --current-app-version 1.6.3 /tmp/locusplace-examples/view-only.locusplace
python3 tools/validate_locusplace.py --current-app-version 1.6.3 /tmp/locusplace-examples/room-only.locusplace
python3 tools/validate_locusplace.py --current-app-version 1.6.3 /tmp/locusplace-examples/combined.locusplace
python3 tools/validate_locusplace.py --current-app-version 1.6.3 /tmp/locusplace-examples/scene-only.locusplace
```

The output directory must be absent or empty; the builder never overwrites an
archive. To edit a fixture, extract it, then use the packer to regenerate the
`files` list and `contentHash` before validation:

```sh
mkdir /tmp/editable-view
unzip -q /tmp/locusplace-examples/view-only.locusplace -d /tmp/editable-view
python3 tools/pack_locusplace.py --current-app-version 2.0.0 /tmp/editable-view /tmp/my-view.locusplace
```

## Samples of rarely used features (`build_feature_samples.py`, Locus 2.0.2)

[`build_feature_samples.py`](build_feature_samples.py) writes ten small packages
and their editable folders. All images, models and sounds are made by the script
and may be reused. The pictures are plain so the settings stay easy to see.

```sh
python3 examples/locusplace/build_feature_samples.py /tmp/feature-samples
python3 examples/locusplace/build_feature_samples.py /tmp/lake-sample --only lake
```

| Sample | Shows |
| --- | --- |
| `meadow` | View: full day and night, moving tree shadows, mist, distant lights, a gate to pinch, a flowing texture, sound |
| `lake` | View: rendered lake with a visible bed, waves and surf, a waterfall, and a lamp to pinch |
| `storm` | View: cloud sea with growing storm towers around a peak, black hole in the night sky |
| `lagoon` | View: `waterShimmer` version 1, sea seen from high up |
| `drift` | View: `waterShimmer` version 2, motion painted into the panorama |
| `beach` | View: `shore`, computed surf in moonlight |
| `pavilion` | Room: flowing texture, sliding screen, dimmable lantern, sound |
| `meadow-night` | Scene: every firework form, stars, Milky Way, Moon, twilight, a custom seat |
| `storm-watch` | Scene: cloud sea, black hole and drone show settings |
| `lake-rain` | Scene: rain, lightning, sunlight and waterfall settings |

Room `videoSurfaces` needs a video file, which the script cannot make. Add
`--video loop.mp4` to put a silent looping clip on the pavilion's wall. The
Scenes need the samples they change, so import those first.

## A Scene with its own lights (`decor-lights-scene/`, Locus 2.0.0+ / protocol 1.7.1)

[`decor-lights-scene/`](decor-lights-scene/) is an editable Scene package that
hangs Decor Lights on Atrium Loft: red and amber lanterns along the roofline,
icicle lights, a garland on the mezzanine, and in the yard two lit trees, a
star, and a row of path lights. `layout.json` is the lights' layout; `src/` is
the package source without the compiled `.ldec` track, which is generated rather
than committed.

```sh
cp -R examples/locusplace/decor-lights-scene/src /tmp/lantern-night
python3 tools/decor_lights.py build examples/locusplace/decor-lights-scene/layout.json \
    -o /tmp/lantern-night/catalog/scenes/scene.example-lantern-night/lights.ldec
python3 tools/pack_locusplace.py --current-app-version 2.0.0 /tmp/lantern-night /tmp/lantern-night.locusplace
python3 tools/validate_locusplace.py --current-app-version 2.0.0 /tmp/lantern-night.locusplace
```

The Scene names the built-in Room `space.atrium-loft` and the free Library
View `destination.snowy-pine-valley`, at a fixed 20:00, with a Front Yard seat
to see the house from outside. The layout fields and the `LDEC v1` byte layout
are documented in [`../../reference/locusplace-format.md`](../../reference/locusplace-format.md#decor-lights-decorlights-app-171).

## Weather and Sky Show Scene collection (`weather-show-scene/`, Locus 2.0.0+)

[`weather-show-scene/`](weather-show-scene/src/locusplace.json) is an editable
two-Scene pure-recipe package (`"minimumAppVersion": "2.0.0"`) with no media
assets:

- `scene.example-rain-storm`: heavy rain (`soundStyle: "glass"`), `lightning`
  object, and `cloudSea` (`altitude`, `coverage`, `horizonReach`, `detail`,
  `baseDeck`) over `space.horizon-atelier` and `destination.celestial-cloud-sea`.
- `scene.example-night-sky-show`: top-level night-sky overrides, opt-in
  built-in `droneShow` (`living-earth` with `placement` object and `repeatMode: "loop"`),
  built-in `fireworks` (`quiet-evening`, `repeatMode: "interval"`), `meteors`,
  and `mist` over `space.atrium-loft` and `destination.snowy-pine-valley`.

```sh
python3 tools/pack_locusplace.py --current-app-version 2.0.0 \
    examples/locusplace/weather-show-scene/src /tmp/weather-show-scene.locusplace
python3 tools/validate_locusplace.py --current-app-version 2.0.0 /tmp/weather-show-scene.locusplace
```
