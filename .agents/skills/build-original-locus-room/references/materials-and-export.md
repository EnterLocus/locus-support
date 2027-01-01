# Materials, export, and RealityKit pitfalls

Use the exported USDZ as the delivery artifact. A material that looks right in
a DCC can still lose transparency, normals, or texture interpretation after
export. Reopen or inspect the USDZ and use the Room checker renders before
calling an export complete.

## Export contract

- Export one self-contained USDZ in meters with +Y up and world -Z forward.
- Store USDZ members uncompressed so the archive remains accepted by the
  public tooling.
- Give every metadata-referenced object a stable, unique exported name.
- Keep authoring cameras, helper lights, skyboxes or window backdrop meshes,
  unused test geometry, and source-only collections out of the delivered model.
- Use file-backed base color, roughness, metallic, and normal maps. Bake
  procedural textures to images before export when the target material cannot
  express them.
- For every opaque receiver under `lighting.bakedIndirect.entities`, name the
  base PBR UV layer `st` (`UV0`), keep a separate non-overlapping
  `LocusIndirectUV` (`UV1`) lightmap layout plus mesh tangents, and deduplicate
  indirect receiver materials per base material (`__LocusIndirect__shared`) so
  large Rooms do not multiply shader instances or VRAM.
- Consolidate static non-interactive architecture meshes where practical and
  avoid stacking unnecessary transparent clear-glass panes in front of animated
  water or fire, which increases overdraw on Apple Vision Pro.

Run `xcrun usdchecker --arkit scene.usdz` and inspect the delivered hierarchy,
texture paths, axes, scale, material bindings, transparency values, and every
controlled fixture body's emission. A structural checker cannot judge whether
a material looks plausible from a visitor's eye point.

## Asset and texture inputs

For a new prop, start with original modeling and painting in the build.
Use [the planting method](blender-headless.md#planting-a-room) for organic
forms. Supplement with creator-selected or licensed inputs when appropriate.
Check the individual files and their distribution terms, including any
textures packed inside a model and any editable sources to be shared. If a
plant is replaced, regenerate its baked shadows and reflections too. In
Blender, normalize axes and scale, resolve external dependencies, check UVs
and file-backed PBR maps, and review the final exported USDZ.

Useful public sources include:

- [Poly Haven models](https://polyhaven.com/models) and
  [textures](https://polyhaven.com/textures), both offered under
  [CC0](https://polyhaven.com/license);
- NVIDIA's official
  [SimReady assets dataset](https://huggingface.co/datasets/nvidia/simready-assets),
  licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/);
- Scenario's official
  [3D collection](https://huggingface.co/datasets/scenario-labs/3d-collection),
  licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

- [Amazon Berkeley Objects GLB](https://huggingface.co/datasets/codepawl/abo-glb):
  furniture and household-object meshes with PBR materials, plus optional LODs.
  The [official ABO source](https://registry.opendata.aws/amazon-berkeley-objects/)
  is CC BY 4.0 (updated from CC BY-NC in 2023). Retain Amazon/ABO attribution,
  the source/model ID, license link and changes made, including the mirror's
  compression. Smaller GLB files do not imply fewer triangles; check decoder
  support for meshopt/WebP/KTX2 when selecting a variant, then normalize and
  verify the Blender-to-USDZ result as above.

The NVIDIA license statement applies to that official dataset, not generally to
all SimReady Central datasets. For NVIDIA, Scenario or ABO inputs, retain the source
URL, required attribution, license, and a record of the changes made in
`provenance.json`. Prefer mesh assets such as GLB or USD. Do not use Scenario
SPZ or splat assets: a Locus Room is delivered as a mesh USDZ.

For an AI-generated texture, keep the generated source and record material
AI use in provenance. Build or derive the required base-color, roughness,
metallic, and normal maps, then confirm the UV mapping and PBR response in the
exported USDZ. A free or generated input is not a promise of RealityKit-ready
materials, scale, topology, or licensing beyond its recorded terms.

## Optional local material baking

Prefer a suitable licensed texture already in the project. Consider a custom
bake for repeated wood joints, the wrong physical scale or missing relief.
Preserve painted surfaces, baked light, decals, cutouts and packed channels.

1. Check `get_workspace.materialTools`. When present, `list_materials` reads
   the bundled catalog without starting the generator. Pick a finish from
   `stock` first, then `additional`. Never download or install a generator.
   On older Studio versions or unsupported Macs, use existing maps or Blender.
2. With Agent access enabled, generate missing maps locally as part of the
   requested work. No per-surface confirmation is needed. Respect any request
   to keep the current textures. If the tool still requires an approval field,
   follow that build’s bundled guide or use existing maps.
3. Call `bake_material` with a listed `finish`, `width` (512, 1024 or 2048)
   and `seed` (0–999999).
   Use 1024 for ordinary surfaces, 2048 for a close floor and 512 for small
   details. Reuse the same seed when comparing sizes. Do not run the helper
   directly. If verification fails, use existing maps or Blender.
4. The result names a fresh temporary `directory`, physical size in
   `material.meters`, `sha256` hashes and a `credits` file. Copy the chosen
   maps, manifest and credits into portable editable source, verify hashes,
   and remove only your own temporary bake after copying. Do not link to
   that temporary directory or to the app. Use sRGB for base color and
   Non-Color for roughness, metallic, opacity and tangent-space +Y normals.
   Follow the manifest for optional channels. Replace uniform maps with
   constants. Inspect scale, seams and highlights at the intended seats.
   Package only used maps. Playback requires no helper.

### Material engine credits

Locus Material Tools 0.2.0 uses
[Matsynth by Andreas Xirtus (xirtus) and contributors](https://github.com/xirtus/Mapsynth/tree/5a34614fb7f1a9ef6c55a04848bae5c9c2a77e18),
now called MapSynth. Its engine sources and presets are distributed under the
[Mozilla Public License 2.0](https://www.mozilla.org/MPL/2.0/). Locus
removes the engine's on-disk PNG writer. Find the corresponding source,
changes and license in Locus Studio under
`Contents/Helpers/Locus Material Tools.app/Contents/Resources/Matsynth Source`.
Read `Contents/Helpers/Locus Material Tools.app/Contents/Resources/Credits.txt` without launching the app.

Locus supplies the stock recipes and staggered oak layout. The 120 fitted
presets reference [Poly Haven scans (CC0)](https://polyhaven.com/license).
Keep the generated `material.json` with the editable project. Include the
engine credit, exact revision, recipe, seed and any reference scan ID in
provenance. Record rights for the Room and any other inputs separately.

## Size textures by viewing distance

Size each map by how near a visitor gets. Starting points in pixels:

| Surface | Color / normal / roughness |
| --- | --- |
| Floors, desk tops and a feature wall within 1–3 m | 2048 / 1024 / 512 |
| Fabrics, marble, plaster, cabinets, rugs | 1024 / 512 / 256 |
| Exterior cladding, pool tile, pebbles, soil, bark | 512 / 256 / 256 |
| Sculpted furniture | 1024 / 512 / 256 |

Check the density at the seat as well. Surfaces within reach need about
3,000–4,000 px/m and walls 1–2 m away about 1,000–2,000 px/m. Get there with
metric UVs and tiling, not with one huge map.

### Wood floors and joinery

- Run the grain along each board. Stagger the end joints and keep the desk
  grain quieter than the floor.
- Vary color, roughness and the normal map together per board, from a fixed
  seed. Edges then catch the light without painted black lines. A 4.4 × 2.2 m
  tile with ten 22 cm rows and two boards per row is a good start.
- Give cut ends their own end-grain map. A repeated tile cannot continue the
  grain around a corner.
- Check a desk edge up close and the floor under raking light.

## Effects without full-screen post-processing

Locus has no full-screen bloom, motion blur, color grading or temporal
anti-aliasing pass. Do not design an asset that needs one. Build the effect
into the asset:

| Wanted | Do this |
| --- | --- |
| Neon or lamp glow | Use an emissive mesh and bake its light onto the nearby walls, floor and furniture as a [light layer](lighting-and-glass.md). String lights can use a Scene's `decorLights`, which draw their own halo. |
| A sense of speed | Move near objects past the window, add slower far layers, passing lights and matching sound. Keep the cabin still around the visitor. Never fake a radial or full-screen blur. Locus does not know where the eyes look, so the blur lands on what the visitor is looking at and can cause discomfort. |
| Light through a lampshade | Use a textured emission map that keeps the weave. Blender subsurface scattering does not survive export, so bake the look you need. |
| Stylized look | Use shape, palette and painted textures on standard PBR materials. No toon shader is needed. |
| Less shimmer | Fix the cause with [Flicker prevention](flicker-prevention.md). Anti-aliasing smooths geometry edges, not sparkling highlights or noisy textures. |

## Known RealityKit failures

**Do not rely on a double-sided material flag.** It can be back-face culled.
Give open shells—lamp shades (watertight 4–8 mm closed shells with `0` boundary
edges), cups, leaves, curtains, and open boxes—real thickness or closed
geometry. For intentionally thin cards such as leaves, point normals toward the
side visible from the seats, and give uplighted foliage double-sided or varied-pitch
geometry so floor/planter uplights do not strike only backfaces and bake black.

**Give close-range primary wood and hero surfaces dedicated 2K maps and metric UVs.**
Even in stylized or illustrated Rooms, packing desktops, floors, or bed frames
into small quadrants of a low-resolution shared atlas blurs noticeably at
headset viewing distance. Give primary close-range surfaces dedicated seamless
2K maps with metric UVs, restrained matte roughness (for example `0.82–0.95` on
natural wood), and subtle normal maps.

**Do not ship one packed ORM image.** An occlusion/roughness/metallic texture
can render black in the target path. Split it into separate grayscale roughness
and metallic image files, then wire each to its own input.

**Give every texture a unique file name.** USD export can write all images into
one folder by file name. Two imported models whose maps are both `color.jpg`
then silently share one file, and a chair ends up wearing another prop's metal.
Prefix each map with its model and fail the export on a collision.

**Check that every texture reader names a real UV set.** In the exported USDZ,
each `UsdPrimvarReader_float2` `inputs:varname` must match a `texCoord2f`
primvar on every mesh that uses the material. If it matches none, RealityKit
falls back to the mesh's first set. With `LocusIndirectUV` present, stone can
then sample the lightmap layout and streak. List the primvars with
`UsdGeom.PrimvarsAPI(prim).GetPrimvars()` before suspecting the textures.

**Do not rely on a normal map for deep relief up close.** It reads flat in
stereo. A fieldstone chimney or rough rock within a few meters needs real
displaced geometry, driven by the same height map, with its edges closed.

**Do not use a zero-thickness desktop.** Desk measurement needs a real tabletop
volume. Model a slab with a physical thickness and map the desk seat to that
actual tabletop entity.

**Do not place a terrain base under the Room.** A large ground plane hides the
paired View's water and makes the USDZ visual bounds much larger than the Room.
That shifts every normalized `anchorXZ` seat. The Room floor and architecture
should be only what the visitor needs to see and occupy; use
`viewGroundFootprint` instead when an irregular patio or terrace needs custom
View-ground clipping (see
[Special features](room-special-features.md#6-outdoor-view-ground-keep-out-and-forward-yaw-viewground-viewforwardyawradians)).

**Do not export a skybox, cyclorama, flat pool water mesh, or window backdrop mesh.** Distant
mountains, oceans, clouds, and sky belong to the paired Locus View, not the
Room's `scene.usdz`. A curved image backdrop, scenery plane, or skydome outside
the windows blocks every 360° View the visitor selects in Locus and inflates
the Room's visual bounds. Likewise, leave Room-owned pool basins open without a
static water sheet and declare `water` or `flowingWater` in `space.json`
([Special features](room-special-features.md)). Leave architectural openings
unobstructed and glass transmissive; keep any preview environment in Blender's
World shader or an unexported collection.

**Do not center a seat eye point inside the chair.** Put it in front of the
backrest and above the cushion. Exported bounds and the eye-point helper make
this easy to review before packaging.

## Material review

Check glass and translucent surfaces against a bright and a dark view. Check
metal, roughness, normal scale, texture repetition, leaf normals, and emissive
fixture bodies from every declared seat. Repair the editable source and repeat
the export; do not compensate with a name-based runtime override or by editing
the ZIP directly.
