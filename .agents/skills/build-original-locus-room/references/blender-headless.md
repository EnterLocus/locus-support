# Build with Blender Python in background mode

Use this route when a coding agent creates a Room from the selected concept
image and metric layout without an explicitly chosen authoring tool. It
requires an installed Blender executable, permission to run local scripts, and
an image-capable tool to inspect saved renders. If Blender fails to start or
hangs inside a restrictive agent sandbox, run the same command outside it. It
does not require an open
Blender window, an MCP server, or a person operating the viewport. Preserve a
creator's explicit choice of another tool.

## Prepare reproducible inputs

Keep the concept image, metric plan, brief, builder scripts, render settings,
and asset inventory with the project. Locate Blender and record its version.
Use explicit source and output paths and fixed random seeds where procedural
variation is involved. Preserve the original Room when revising it and write a
separate output version.

For any additional inputs record their source, license, credits, changes and
hashes. Check permission for the Room USDZ and any editable files you will
share. Exclude unverified models, maps and their derivatives. Keep restricted
stock and its screenshots out of the modeling process.

## Decide what to code, source, or generate

Separate the Room by **parametric, constraint-bound structure and scene
orchestration vs. standalone freeform props**, rather than asking a 3D generator
for a whole Room or drawing a crude boundary by material softness:

- **Code in Blender Python** (spatial skeleton, constraint-bound geometry, and
  scene assembly): low-entropy, metric-exact, planar, transparent, emissive, or
  contract-bound parts—walls, floor slabs, roofs, reveals, stairs ($2R + G$,
  connected landings, real slab openings), guardrails, mullions, single-sheet
  transmissive glazing, rectilinear tables/desks/cabinets/shelves,
  `deskEntitiesByTeleportID` tabletop slabs, `Hide Desk` parent groups, TV
  screen quads, empty water basins, luminaire groups, UV lightmap atlases,
  coplanar audits, and calibrated seat anchors. Whole-Room, shell, stair, and
  glazing 3D generation fails in practice because generative meshes warp planes,
  round corners, fuse addressable sub-entities, and bake false reflections into
  glass.
- **Model standalone props locally.** Avoid the "programmer art" look of
  repeated bevels by studying real profiles, how materials join and where
  the object rests. Use the planting method below for organic forms.
  Supplement with [cleared assets](materials-and-export.md#asset-and-texture-inputs)
  where useful. Follow [optional paid generation](optional-paid-generation.md)
  only on an explicit request within the approved budget.
- **Bridge hybrid seats and multi-part/SubD objects**: for SubD industrial
  shapes or multi-part articulated equipment that neither simple `bpy` CSG nor
  raw image-to-3D solves cleanly alone, prefer a clean licensed mesh or split
  the assembly so Python builds the metric frames, hinges, glass, emitters, or
  bound surfaces while the imported mesh supplies only the static sculpted
  body. When an imported or generated chair hosts a selectable seat, normalize
  its axes and uniform scale, measure its actual backrest and cushion profile in
  Python to place the eye `0.25–0.35 m` in front of the backrest (never at the
  bounding-box center), and author any paired desk alignment surface as a clean
  Python slab.

## Planting a Room

1. **Design the gaps from the seats.** In the first rough export, frame a
   landmark through a fork or between clumps. Look from the lowest seat,
   across the terrace and back through the canopy. Protect paths, the
   desk, lamps and the downward view of the controls. A shallow dip in
   the bed can preserve both a tall plant and the horizon.
2. **Grow a family.** Keep the seed for the main forks separate from seeds
   for leaf clusters, ground cover and surface paint. Record dimensions in
   metres, chosen seeds, transforms and script version. Vary branch height,
   droop, reach and tip lift with age and light. Bend each axis first.
   Place its children on the bent path and carry bark grain through the
   joint. Attach the visible base of each painted leaf to its stalk. Check
   the silhouette above and below against a bright window.
3. **Fit the whole footprint.** Set the rocks before the smaller plants.
   Sample the final ground triangles under root toes, the low side of a
   stone, and both base corners of each blade. Turn or shift a plant to
   clear adjacent wood, glazing and fixtures. Include any wind motion.
   Scatter gravel and paint contact shading from those same positions.
4. **Check the actual export.** If the underside disappears, inspect face
   orientation and how the destination handles two-sided cutouts before
   adding leaves. If backs must be modeled, reverse winding and normals,
   preserve UVs and recheck counts. Rebuild affected lighting groups after
   a geometry or material edit. Check smooth bark across lightmap seams and
   switch each lamp group separately.
5. **Prove the change.** For an autumn colour study, hold branch positions
   and cutout masks fixed while changing pigment. This produces separate
   authoring variants. Reimport both exports. Match
   the camera, light and framing for whole and detail views, then inspect
   a reverse angle and adjacent frames. Keep the winning recipe and its
   editable source. Recheck seat anchors if the bounds changed.

## Run scripts inside Blender

With Blender on PATH, these are invocation patterns for scripts the agent
authors for the Room:

```sh
blender --background --factory-startup --python-exit-code 1 --python /absolute/path/to/build_room.py
blender --background --factory-startup /absolute/path/to/room-copy.blend --python-exit-code 1 --python /absolute/path/to/review_and_export_room.py
```

Use Blender's absolute executable path when it is not on PATH. The first form
starts a new scene; the second explicitly loads a saved source copy after
factory startup. Both avoid dependencies on personal startup files and
automatically enabled add-ons. These scripts are not included generators: the
skill's bundled scaffolder only creates metadata around a finished USDZ.

Set `--python-exit-code` before `--python` so an uncaught Python exception
fails the process. Scripts importing `bpy` run inside Blender, while the
bundled scaffolder, packer, and validator run with ordinary Python. Inspect
the installed Blender version's exporter arguments before using them.

Build through `bpy.data` and explicitly configured operators. Avoid dependencies
on an active viewport, current GUI selection, unsaved edits, or session-only
add-ons. Repeated builds should replace only their own scene or named
collection without accumulating duplicates. Save the `.blend` and separate
long authoring, baking, review, and export stages so they can be retried.

Two traps in generated scenes:

- **Use stable indices in object names, not raw floating-point values.** Blender
  5.2 read a long number after a dot as a duplicate-name suffix and aborted
  with `stoi out of range`. Check that names stay unique after USD export.
- **Turn props about their own center.** A mesh built in world coordinates has
  its object origin at the scene origin. Rotating the object swings the prop
  away from its shelf. Transform the mesh about its own center instead.

When a licensed plant model is used, inspect it before placing copies. One
file can hold several variants in a row, and each variant can be separate bark,
leaf and stem meshes. Pick one whole plant, record its world transforms before
regrouping, then check its height and soil contact.

## Render, inspect, and repair

Create cameras at the intended seat eye positions and facing directions from
the metric layout. Render the principal comparison camera, the forward view and
enough overlapping views to inspect the full surround—including above and
below—for every seat. Include exterior views and the Room thumbnail. Save the
images with their camera and lighting settings.

Inspect the rendered pixels with an image-capable tool. Compare composition,
openings, floor levels, path clearance, focal points, and seating with both the
concept image and the metric plan. Check scale, contact with floors, clipping,
glass, texture scale, lighting, and usable desk space: keep the central work
reach zone of every mapped desk (`deskEntitiesByTeleportID`) completely clear of
open books or loose clutter (place edge lamps, book stacks, and candles only at
far side corners), build complete full-depth door frames (jamb liners spanning
wall thickness, threshold/sill, and interior/exterior casings rather than
face-only trim that exposes wall edges or leaks light), and always evaluate
vertex heights in **world space (`obj.matrix_world @ v.co`)** in grounding or
overlap-repair scripts so non-zero object origins never float furniture.

Also run these high-leverage geometric and prop audits before baking or export:

- **World-space backrest lean & physical seat grounding:** Never trust Euler
  angle sign conventions by eye—assert in world space on every backrest, back
  cushion, and throw-pillow connected component that
  `dot(top_25%_centroid - bottom_25%_centroid, seat_forward) < 0` (backward
  lean `8°–22°`, `>= 2 mm` above the seat cushion, zero backrest/wall overlap).
  Raycast downward from every declared seat's final world `(x, y, z)` to verify
  real seat furniture and solid floor beneath it (`>= 0.5 m` inset from
  unguarded edges), and match authentic cultural seating typology rather than
  defaulting every deck to a generic Western sofa.
- **Cushions that rest on the backrest:** Tilt back pillows about 3–8° more than
  the backrest behind them, or 12–20° against an upright back. Put the pillow's
  foot in front of the backrest face by about half its thickness plus its
  height × (sin of the pillow tilt − sin of the backrest tilt), so its top
  touches the backrest instead of passing through it. Render each seat type
  once from the side at seat height.
- **Furniture and props make sense together:** Every chair faces its table, its
  partner or the view. Ottomans do not turn their backs to the coffee table.
  Books, pens and cushions lie as gravity would leave them. Pots and legs sit
  fully on their support. Pendants reach the ceiling. Look at joinery from the
  back and below, where shelves, handles and lamp heads need visible brackets.
- **No buried column caps or overlapping `LocusBakeUV` on pedestal tables:**
  Terminate table pedestals and columns flush against the tabletop underside
  with `cap_ends=False` (never let a capped cylinder poke inside the tabletop
  slab) and assign strictly non-overlapping `LocusBakeUV` islands so dark
  buried caps never project octagonal shadows onto visible tabletops.
- **Arc-length UV1 for lathed vessels:** Parameterize `LocusBakeUV` on revolved
  cups, vases, and bowls by cumulative profile arc length `s` across disjoint
  islands rather than cylindrical `Z` projection, which collapses horizontal
  lips and bases to zero texels.
- **Post-decimate prop cleanup & honest tabletop craft:** On imported or
  generated props, clear stale custom split normals before smooth shading, seal
  boundary holes with island-consistent UV0 from the largest shared-edge
  neighbor (never averaging UV0 across seams), and isolate underside faces in
  `LocusBakeUV`. Skip unnecessary semi-transparent glass cups on tables (prone
  to plastic appearance/sort issues), verify functional prop orientation (e.g.,
  teapot spouts facing inward toward the tea mat), avoid decorative shallow
  reflecting pools that rely on planar mirror reflections, and inspect the
  profiles of complex sculptures and plush daybeds from the closest seat.

For revisions keep one overall camera and one detail camera fixed, with the same
lens, exposure and preview light, so before and after can be compared. Judge
base materials in neutral daylight first. Test a new camera at low samples,
because a lamp or chair back close to the lens can fill the frame.

Repair
the source and rerender affected views. Contact sheets and geometry checks help
organize review but do not prove app appearance. If image inspection is
unavailable, retain the renders and report visual review as pending. Do not ask
the creator to watch each modeling iteration.

Headless describes how Blender runs; visual review uses its saved images.
Choose render settings for the purpose: a polished Cycles image helps judge the
authored scene but does not demonstrate Locus's realtime appearance. Outdoor
scenery in the concept image represents Locus's runtime View rather than Room
geometry: you may use a Blender `World` shader (or a source-only preview
collection disabled for export) to judge daylight and framing, while keeping
windows transparent and openings clear.

## Export and finish the Room

Use export-compatible materials with file-backed color, roughness, and normal
maps. Bake procedural appearance when needed by the target format. Keep preview
cameras, authoring lights, and any temporary preview backdrops or sky domes out
of the exported model; declare any visitor-controlled lights using the Room
interface, and leave openings unobstructed for Locus's 360° View. Export the
required meter-scale, +Y-up USDZ, reopen a clean copy, and check the actual
entity names, material bindings, texture packaging, axes, and bounds.

Make the editable source portable as well as the USDZ. Keep texture originals
beside the source, use relative image paths, and pack the required images.
Blender can retain a separate absolute original path inside each packed image;
check both the image path and its packed-file paths. Move a copy of the source
bundle away from the original location, reopen it, unpack and reload its images,
then export again. Compare geometry, material connections, texture bytes, UVs,
and light directions with the delivered model; record any measured floating-
point round-trip differences. A packed-image icon alone does not prove
relocation works.

For baked Room lighting and architectural glazing, follow
[Lighting and glass](lighting-and-glass.md) as part of the headless build
pipeline—not as an afterthought. Name every receiver's base UV layer `st`, keep
glass, water, pure metals, moving `interactiveStates` parts, and fixture glows
out of `Locus_BakedIndirect`, and drive per-group `mode: "irradiance"` light
baking with the bundled `../scripts/bake_irradiance.py` script (validating
`bake-config.json` with `--validate-config-only` before spending Cycles GPU
time). Afterward, run `../scripts/audit_lighting_photometry.py` on the workspace
or packaged `.locusplace` to verify 16-bit PNGs, zero clipping, low speckle,
and clear overhead-off mood contrast. Keep `clearcoatRoughness >= 0.2` on
uncoated clear glass, and preserve `scene.cycles` and World settings across
baking and review stages. These steps fit this headless workflow and do not
require an additional service or a separate preview app.

Return to `../SKILL.md` for packaging, exact ZIP validation, and physical
Apple Vision Pro checks. Preserve editable sources, scripts, texture sources,
and review images outside the Package v2 archive. Background rendering cannot
replace the final device checks for appearance, tracking, and comfort.
