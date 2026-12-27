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

When modeling demands detail that suitable external assets could provide,
search available libraries rather than assuming primitive placeholders are the
only option. Use only the models and textures needed for the selected Room;
downloading a large library does not make it a Room input. The creator may supply their own
properly licensed model, select a free licensed model, or ask an image
model to generate a needed texture. Treat all of these as authoring inputs, not as
runtime-ready Room content: use Blender to normalize axes, scale, and
materials; resolve every external dependency; UV-map the model where needed;
prepare file-backed PBR maps; and review the final exported USDZ.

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

Start with existing, licensed maps or a Blender bake. Locus Material Tools
is an optional offline command-line baker for Mac, currently in a private
pilot. It is never required for Studio, export or playback. Outside the
pilot, continue with the usual workflow. Do not search for unofficial builds.

1. Identify a specific gap. For example, “The oak boards repeat across
   the whole floor. A custom bake can stagger the joints. I can also keep
   the current oak. May I install Locus Material Tools in your Applications
   folder and use it once to make a 2048-pixel floor texture for this Room?”
   If the goal is unclear, ask what should change first. Name the version,
   trusted source and output location. Offer agent installation first.
2. Obtain explicit permission for installation and for the requested use.
   A single answer can cover both when both were clearly requested. An
   install alone never authorizes execution. For an existing verified copy,
   ask only for the new use. No permission means no action on that step,
   including discovery by launching the tool. Do not ask again after a refusal.
3. After installation approval use only an official pilot image with a
   separately trusted SHA-256. Verify the digest, Developer ID, notarization
   and Gatekeeper acceptance of the disk image and app. Expect team
   `2462CRG264` and app ID `com.enterlocus.material-tools`. Mount read-only,
   copy to `~/Applications/Locus Material Tools.app` and verify the copy
   before use. Never overwrite an existing installation, elevate privileges,
   disable protections, run a downloaded setup script or install an upstream
   generator. If a check fails, the source is unavailable or the Mac is
   unsupported, continue with licensed maps or Blender.
4. Only within the approved scope, run the verified app's
   `Contents/MacOS/locus-materials` by absolute path. For pilot 0.2.0 on
   Apple silicon and macOS 14+, `stock` lists 21 Locus finishes and `list`
   includes the additional procedural materials. The command
   `bake oak-floor 2048 281` writes a tar stream to stdout. In a fresh
   project folder accept only the regular files `material.json`,
   `baseColor.png`, `roughness.png` and `normal.png`. Accept `metallic.png`
   and `opacity.png` only when declared by the manifest. Reject duplicate
   names, links and paths. Use the manifest's
   physical repeat size and metallic value or map. Use sRGB for base color and
   Non-Color for roughness, metallic, opacity and tangent-space +Y normals. Replace uniform
   maps with constants. Check scale, seams and highlights from the seats.
   Keep version, settings, credits, licenses and hashes with editable
   sources. Package only the maps actually used.

### Material engine credits

Locus Material Tools 0.2.0 uses
[Matsynth by Andreas Xirtus (xirtus) and contributors](https://github.com/xirtus/Mapsynth/tree/5a34614fb7f1a9ef6c55a04848bae5c9c2a77e18),
now called MapSynth. Its engine sources and presets are distributed under the
[Mozilla Public License 2.0](https://www.mozilla.org/MPL/2.0/). The pilot
removes the engine's on-disk PNG writer. Find the corresponding source,
changes and license in the app under `Contents/Resources/Matsynth Source`.
Read `Contents/Resources/Credits.txt` without launching the app.

Locus supplies the stock recipes and staggered oak layout. The 120 fitted
presets reference [Poly Haven scans (CC0)](https://polyhaven.com/license).
Keep the generated `material.json` with the editable project. Include the
engine credit, exact revision, recipe, seed and any reference scan ID in
provenance. Record rights for the Room and any other inputs separately.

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
