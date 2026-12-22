# License map

Copyright 2026 EnterLocus.com.

This repository does not use one blanket license. Only the paths and asset
components listed below receive the corresponding license grant.

## Apache License 2.0

The following paths are licensed under the Apache License, Version 2.0:

- `.agents/skills/build-original-locus-room/**`
- `.agents/skills/add-gaussian-furniture/**`
- `.agents/skills/build-underwater-place/**`
- `.agents/skills/build-a-view/**`
- `.agents/skills/build-a-locus-scene/**`
- `tools/**`
- `tests/test_view_skill.py`
- `tests/test_skybox.py`
- `tests/test_skybox_tiles.py`
- `tests/test_skybox_erp_context.py`
- `tests/test_skybox_seam_patch.py`
- `tests/test_skybox_wrap_tone.py`
- `examples/skybox-comparison/**` (text, recipes and comparison metadata)
- `schemas/**`
- `examples/locusplace/**` (generator source and its generated synthetic examples)
- `examples/media-room/**` (Example Media Room generator, metadata, and the Room it generates)

The full terms are in [`LICENSES/Apache-2.0.txt`](LICENSES/Apache-2.0.txt).

## Creative Commons Attribution 4.0 International

The Locus-authored geometry, arrangement, lighting artwork, and thumbnail in
these Room archives, and the Locus-authored parts of their Blender source
bundles, are licensed under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/):

- `examples/atrium-loft-room.zip`
- `examples/courtyard-gallery-room.zip`
- `examples/horizon-atelier-room.zip`
- `examples/demo-room.zip` (a byte-identical alias of Atrium Loft)
- the Atrium Loft, Courtyard Gallery, and Horizon Atelier example downloads
  (Place package and Blender source bundle) that
  [`data/place-examples.json`](data/place-examples.json) lists with
  `"license": "CC-BY-4.0"`

Attribute the applicable work as `<Room name> by EnterLocus.com`, include a
link to CC BY 4.0, and indicate whether you made changes. The archives also
contain Poly Haven texture maps that retain their CC0 1.0 terms. Exact files,
authors, and source links are published at
<https://enterlocus.com/asset-rights/#demo-room-notices>.

## Locus Example License

The Locus example downloads that
[`data/place-examples.json`](data/place-examples.json) lists with
`"license": "LicenseRef-EnterLocus-Example"` are licensed under the Locus
Example License. Each covers the Place package (`.locusplace`) and, where
offered, the editable source bundle (Blender file, textures, and related
source files) hosted under `https://media.enterlocus.net/examples/`.

The full terms are in
[`LICENSES/LicenseRef-EnterLocus-Example.txt`](LICENSES/LicenseRef-EnterLocus-Example.txt)
and summarized at <https://enterlocus.com/asset-rights/#example-license>.
In short (version 1.1): change an example and use it as a template, by hand or
with an AI assistant, for your own Rooms and Views, and use what you make
anywhere, including commercially; share Places made from it. Do not use the
example or its assets as they are or with only small changes in a commercial
product or service, do not sell them, and do not re-upload the original files;
link to the example's Gallery page instead. Version 1.1 replaces version 1.0
for every copy, including earlier downloads. Third-party components named in
an example's `provenance.json`, README, or the Asset rights page keep their
own terms.

An example's `provenance.json` may still name
`LicenseRef-EnterLocus-Proprietary` for the Library Place it was published
from. For the downloaded example, the Locus Example License grants the
additional rights above.

## Cloud Fan Pavilion animation sample

`examples/cloud-fan-pavilion.locusplace` and any Cloud Fan Pavilion example
download are licensed under the Locus Example License above. This covers the
original Locus architecture, furnishings, lighting, plant, animation artwork,
and thumbnail. The archive's embedded `rights` statement predates this grant;
the Locus Example License now applies to it. Playback is described at
<https://enterlocus.com/experimental-room-animations/>.

The embedded Poly Haven plywood, laminate floor, and white plaster texture maps
retain their CC0 1.0 terms. Their works, creators, and source links are listed at
<https://enterlocus.com/asset-rights/#experimental-animation-demo-notices>.

## Alpine Scriptorium Sol 1.1.1 public example

The exact scope, release hashes, creator brief, source, and credits for this
historical example are in
[`examples/gothic-mountain-library/README.md`](examples/gothic-mountain-library/README.md).
The Männlichen-derived View, IBL, thumbnail, and Blender review render that
contains that background retain [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/)
with the source and modification notice recorded there. The embedded Poly Haven
Coffee Table and Sofa 02 retain CC0 1.0. The original Room, Locus interface,
Cloud Garden scenery shown in the authorized Apple Vision Pro screenshots,
creator-supplied concept, and all other components remain reserved except where
their own notices say otherwise.

## Solar System Scope planetary textures

The Solar System Scope / INOVE images identified in
`destination.mars-from-space`, `destination.jupiter-from-space` and
`destination.neptune-from-space` retain
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), together with
EnterLocus adaptations of those planet-image contributions. This covers
`celestial/day.jpg` and the planet-image contributions to `panorama.jpg`,
`lighting.jpg`, and `thumbnail.jpg` in the identified View packages.

The reserved-material rules in this repository and Locus application terms
do not restrict rights granted by that license. App code, Room assets, shared
star data, branding, and unrelated material are excluded. Credit, source links,
modifications, and exact component scope are recorded at
<https://enterlocus.com/asset-rights/#solar-system-scope> and in each package’s
`provenance.json`.

## NASA Moon imagery

`destination.moon-from-space` identifies its NASA CGI Moon Kit source from
NASA's Scientific Visualization Studio, with Ernie Wright (USRA) and the LRO
LROC/LOLA teams credited in the package. This source is separate from the
CC BY 4.0 textures above. Its status and use are described by the
[NASA Images and Media Usage Guidelines](https://www.nasa.gov/nasa-brand-center/images-and-media/),
including third-party and endorsement provisions. The reserved-material terms
here do not claim ownership of, or add restrictions to, NASA source imagery.
No NASA endorsement or rights to NASA logos or identifiers are granted.

The source, conversion, composition changes and separate star-field provenance
are documented at <https://enterlocus.com/asset-rights/#nasa-moon> and in the
package's `provenance.json`. App code, Room assets, branding and unrelated
material retain their separate rights.

## ESA/Webb imagery in the black hole View tutorial

The images under `assets/tutorials/black-hole/` contain ESA/Webb images
(Tarantula Nebula weic2212a, Southern Ring Nebula weic2207b, Crab Nebula
weic2326a and Cosmic Cliffs in Carina weic2205a), credited "NASA, ESA, CSA, and
STScI" and licensed under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Those image
contributions keep that license; the reserved-material terms here do not claim
ownership of, or add restrictions to, them. The Locus interface, Room, branding
and other Locus-authored parts of these images remain reserved. Sources and
changes are recorded in `assets/README.md`.

## Reserved material

All rights are reserved for every file and asset component not expressly
listed above. This includes the website's text and media, the Locus application
source, and other Locus-authored assets.

No license in this repository grants rights to Locus names, logos, app icons,
or other trademarks and brand identifiers, except for reasonable use needed to
describe the origin of licensed material.
