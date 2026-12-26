# Optional paid generation

This appendix is optional. The Room workflow is complete with creator-supplied
references, original modeling, local tools, and the public checker. Never make
an account, API key, paid provider, or credit balance a delivery prerequisite.

If a creator elects to buy generation, stay within their authorization and
retain the provider job ID, price, input rights, and output license in the
project record. Do not begin a paid generation job merely because this skill
mentions it.

## Image-to-3D furniture

Use creator-authorized image-to-3D for one standalone prop at a time.
Keep the architectural shell and Room assembly in the Blender build.

Use this section only when the creator chose generation and a 3D generation API
is available. Otherwise follow [Without a 3D generation API](#without-a-3d-generation-api).

### Isolate the prop from the concept image

When the prop appears in the concept image, first make a clean picture of that
one object. A raw crop brings along walls, shadows and overlapping furniture,
and a product shot written from scratch drifts from the concept.

1. Give the whole concept image to an image model that accepts a reference
   image. An image tool built into the agent is enough. Ask for only the one
   named object, complete and centered with a margin, in soft even light, on a
   transparent or plain white background, with no ground, cast shadow, text or
   neighbouring objects. Describe its position, material, proportions and wear.
   In a crowded image, mark the object on a copy.
2. Check the result before buying the 3D job. The image model redraws the object
   and invents hidden parts. Compare silhouette, proportions, number of legs and
   colour with the concept image, and look for background remnants.
3. Send the accepted picture as the only view.

If no image tool is available, use a clean crop when the prop is fully visible.
When it is partly hidden, use a close licensed model, or the provider's
text-to-3D if it has one, and tell the creator it may differ from the concept
image. Use one picture per prop rather than mixing separately generated views
whose proportions disagree. Count image and 3D calls toward the same spending
limit. Do not use this for walls, glass, stairs, built-in furniture, desk slabs
or TV screens.

## Prepare an imported mesh

This applies to every imported model, free or generated. Inspect the
topology and materials, and **never decimate an imported glTF directly**:
raw exports arrive split along UV and normal seams, so direct decimation opens
dark cracks. Either request a target polygon budget from the generator or weld
coincident vertices, decimate, and rebake color, roughness, metallic, and
tangent-normal maps onto clean UVs.

Split packed ORM data into separate grayscale roughness and metallic image
files, prefix texture filenames per prop so USDZ export does not collide
`color.jpg` across models, give thin surfaces real thickness where needed,
inspect all visible sides (especially chair backs visible from seats), normalize
axes and scale in Blender, and export a self-contained USDZ. Record material AI
contributions truthfully in `provenance.json` (`aiGenerated`, `aiProvider`).

Review the final mesh and resolve all dependencies before export. The
delivered Room must work without access to the generation service.

## Without a 3D generation API

This is a complete route, not a reduced one. Look for a licensed free model
close to the concept image first, then model the rest in Blender. Use a plain
crop of the concept image as the visual reference, and do not pay for an
isolated picture that has no 3D job to feed. For upholstery and plants, a
licensed model usually looks better than hand-coded geometry. For pieces built
in Blender, prefer simple turned or slatted designs, and soft pieces with
separate, rounded cushions. If no free model is close to a defining piece, model
its main silhouette in Blender, or show the creator the closest free model and
let them choose. Prepare downloaded models as in
[Prepare an imported mesh](#prepare-an-imported-mesh). Tell the creator which
props differ from the concept image.

Use the same route for the remaining props when the 3D key is missing, the 3D
provider refuses a request or the spending limit is reached.

## Material relief and audio

Generated relief still needs a plausible scale, clean UVs, and an exported
normal/roughness response that survives the target renderer. Generated
environment sound or music must have rights that permit redistribution and
must be optional to the Room's core visual delivery. Record material AI use in
provenance whenever it materially contributed to the delivered asset.
