# Optimization Techniques & Verification Reference

Concrete specifications for the post-build 3D asset optimization pass across Locus Rooms and 3D Views.

## Pass A — Mip-safe alpha-cutout card trimming & front-to-back ordering

Alpha-cutout fragments (`opacityThreshold > 0`) prevent Early-Z rejection: every transparent margin pixel executes the cutout test and fragment shader before discard, multiplied across overlapping foliage layers.

1. **Mip-safe opaque mask (for flat leaf/foliage cards with empty margins):**
   - From the alpha texture and material `opacityThreshold` (`cut`), choose a conservative safety floor (`safe = cut - 0.02`, since trilinear filtering never exceeds the larger of two adjacent mip levels).
   - Downsample alpha through all relevant mip levels (down to ~8 px per foliage cell/island), upsample each level's `>= safe` mask back to full resolution, and take the **logical OR** across all levels.
2. **Minimal bounding quadrilateral:**
   - Compute the 2D convex hull of the OR-mask (expanded by ±1 texel around each passing pixel, clamped to the island/cell bounds), then search oriented bounding quadrilaterals over ~40 discrete edge angles to find the minimum-area 4-corner polygon enclosing the hull.
   - For planar 2-triangle quad cards, remap the 4 corners inside the same plane using the card's `(u, v) -> (x, y, z)` affine basis. Same 2 triangles, same plane, same texels — zero visible pixel loss, typically **25–35% reduction in tested card area**. Skip already-fitted curved multi-triangle branch grids (do not distort curved geometry).
3. **Front-to-back triangle ordering:**
   - Within each cutout mesh or `GeomSubset`, sort cards/triangles nearest-to-farthest from the primary viewing origin (seat cluster center or route centerline) so opaque passing pixels write depth early and Early-Z rejects rear foliage layers.
   - Because alpha-cutout writes depth (`opacityThreshold > 0`), final pixels are order-independent even if the visitor later walks behind the trees.
4. **Unseen-back card drop (fixed-route Views only):**
   - Only for single-sided cards (`doubleSided == 0`) on fixed-route Views where visitors can never go behind the foliage. **Never** run backface drop on `doubleSided` foliage or on Views supporting free `Glide`/`Move` locomotion (`60 m` radius / `45 m` height).

## Pass B — Spatial-region mesh/material merging & module consolidation

Every active USD mesh, `GeomSubset`, and `repeatableModules` placement adds CPU submission and draw-call overhead on both RealityKit and Metal.

1. **Partition before merging (protect per-entity frustum culling):**
   - Group candidate meshes by `(movingGroup, spatialRegion, materialPath, doubleSided, bakedIndirectGroup, hasLocusIndirectUV)`.
   - Keep merged bounds tight enough that looking one direction culls the opposite side (e.g., per corridor/wing/quadrant in a large Room, or per half-plane tile in a 3D View).
2. **Strict skip list (never merge into background batches):**
   - Any prim referenced by `space.json`, `teleport-points.json`, `destination.json`, `lamps.json`, `luminaireGroups`, `luminaireBindings`, `bakedIndirect.entities`, `deskEntitiesByTeleportID`, `deskGroupEntitiesByTeleportID`, `spatialAdaptation` (`wallEntities`, `roofEntities`), `softenedReflectionEntities`, `uiFadeEntities`, `ambientAnimations`, `interactiveStates`, `terrainEntities`, `skyEntities`, `windSway`, `ModelSortGroup`, portals, occluders, or colliders.
   - Any semi-transparent (`alpha-blend`) mesh — merging shifts bounding-box sort centers.
   - Any alpha-cutout mesh mixed with opaque meshes.
3. **Static View `viewGroundKeepOut` partitioning:**
   - Keep any static prop whose world XZ AABB enters `[-40..+40]² m` (or `[-50..+50]² m` when pairing with extra-wide estates) as an individual entity.
   - Partition outer-zone props into 8 axis-aligned half-plane tiles (`N_W/N_E` with `z1 < -40`, `S_W/S_E` with `z0 > 40`, `W_N/W_S` with `x1 < -40`, `E_N/E_S` with `x0 > 40`).
   - Assert mathematically that every merged outer chunk's world XZ AABB stays disjoint from `[-40..+40]² m`, and mount each chunk as a **direct child of the midground root** (never inside one shared wrapper Xform, whose combined AABB would intersect the Room and cause `viewGroundKeepOut` to hide the entire outer forest).
4. **Room `repeatableModules` consolidation:**
   - Inside every module USDZ, merge non-binding static meshes sharing `(inside_Module_BakedIndirect, has_LocusIndirectUV, material, doubleSided)` while keeping `Module_BakedIndirect` and `luminaireBindings` names intact.
   - For far repeatable modules with `shadowCutoffMeters == 0.0` whose poses lie within a tight angular cone (e.g., distant colonnade or bridge segments all in one direction), bake those poses directly into one consolidated module USDZ (matching `Transform(scale, rotation_y(yawDegrees), translation)` in stage units) and merge all copies' `luminaireBindings` glow meshes into one named glow mesh. Leave near shadow-casting poses (`shadowCutoffMeters > 0`) as separate poses.
5. **Exact normal & vertex deduplication:**
   - When merging meshes that mix `uniform` (flat) and `vertex` (smooth) normals, expand all source normals to `faceVarying` (transforming by `inv(R)^T` and renormalizing), then deduplicate identical `(position, normal, st, LocusIndirectUV)` tuples into compact `vertex`-interpolated indexed meshes. This preserves crisp hard edges and smooth curvature identically while keeping `.usdc` file sizes tight and enabling 16-bit index buffers on GPU.
6. **Non-tiling texture atlasing:**
   - Eligible only when all source mesh UVs stay within `[0, 1]` (no tiling/wrap). Pad every chart for mipmaps (edge-extruded gutter, aligned to 8 px JPEG blocks when re-saving JPEGs), preserve linear color space for normal/roughness maps, and never alter `UV1` (`LocusIndirectUV`).

## Pass C — Far-only distance LOD (3D Views only)

- Apply only beyond the reachable locomotion envelope (`>= 100–150 m` from seats/routes); never auto-decimate close-range hard-surface Rooms, window frames, trim, or furniture.
- Verify with a depth/silhouette comparison across seats and elevated viewpoints (`+25 m / +45 m`) that no holes, bald ground under distant trees, or vanished landmarks appear.

## Pass D — Low-frequency & distance-scaled textures

- Estimate decoded VRAM upper bound as `width * height * 4 * (4/3)` bytes per RGBA8 mipmapped texture.
- Safe downscale targets: smooth seabed gradients, distant hazy terrain skirts, flat structural undersides, unused/duplicate maps, and smooth `UV1` irradiance lightmaps (`<= 2048²`).
- Unsafe downscale targets: close-range wood grain, fabric weave, stone pores, signage, and artwork (`~2,000 px/m` at 1 m, `~4,000 px/m` at 0.5 m).

## Packaging & Studio verification checklist

- Keep USDZ entries uncompressed (`ZIP_STORED`) and **64-byte aligned** (e.g., via `UsdUtils.CreateNewUsdzPackage`).
- Validate packed archives with `python3 tools/validate_locusplace.py --current-app-version <target> <file.locusplace>` (and `python3 tools/check_room.py` for Rooms).
- In Locus Studio, run `capture_comparison` (`before` vs `after`) on:
  - **Rooms:** primary seat, worst-draw vista seat, night lights ON & OFF, Hide Desk ON & OFF.
  - **3D Views:** cardinals (`0° / 90° / 180°`), elevated overlook if applicable, AND **paired with a real Room (`isRoomVisible: true`)** to confirm `viewGroundKeepOut` behaves identically.
- Note that physical Apple Vision Pro stereo parallax, motion shimmer, and live 90 Hz frametime (across both RealityKit and Metal) remain headset checks and must be measured with uninstrumented alternating runs (never judge 90 Hz steadiness while a Metal/RealityKit trace is attached).
