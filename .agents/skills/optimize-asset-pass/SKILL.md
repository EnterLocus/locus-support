---
name: optimize-asset-pass
description: Run a bounded, zero-visual-loss post-build 3D asset optimization pass on any finished Locus Room or 3D View USDZ before final packaging and Apple Vision Pro preview — targeting steady 90 Hz across both RealityKit and Metal renderers. Automatically runs after finishing a 3D Room (`build-original-locus-room`) or 3D midground View (`build-a-view`), covering bottleneck triage, alpha-cutout card trimming and front-to-back ordering, spatial-region mesh/material merging and repeatable-module consolidation, low-frequency texture downscaling, hard binding/culling/keep-out/blending boundaries, and Studio visual A/B verification. Skip for pure 2D skybox Views with no 3D USDZ.
---

# Post-Build 3D Asset Optimization Pass

Run this bounded pass automatically right after a 3D Room or 3D View finishes visual sign-off (after Draft-1 polish and before final `.locusplace` delivery to Locus Studio / Apple Vision Pro). Its job is to eliminate invisible GPU, CPU, draw-call, and memory waste **without degrading picture quality or breaking any runtime binding**, keeping steady **90 Hz** across both RealityKit and Metal rendering paths on Apple Vision Pro.

- For pure 2D equirectangular skybox or looping-video Views with **no 3D USDZ midground**, **skip this skill** and record `PASS (no-op: 2D skybox View)`.
- Never use optimization as an excuse to flatten hero water, dull reflections, drop requested props, or break light switches, Hide Desk, `viewGroundKeepOut`, or animations.

## Step 1 — Triage before touching anything

Never guess from ZIP size or total triangles alone. Inspect the exact exported USDZ(s) (and any `repeatableModules` in `space.json`) in a working copy first:

1. **Static USDZ inventory:**
   - Total meshes and actual draw items (count `GeomSubset`s — a single mesh with 3 `GeomSubset`s costs 3 draws!). For Rooms using `repeatableModules`, multiply each module's draws by `len(poses)`.
   - Material count split by `lit` / `unlit` / `cutout` (`opacityThreshold > 0`) / `blend` (semi-transparent).
   - Total triangles, alpha-cutout triangles, and alpha-blend triangles.
   - Decoded RGBA8+mips texture footprint upper bound (`sum(w * h * 4 * 4/3)`) and duplicate texture files.
   - **Per-eye in-view count** from declared seats (how many meshes/draws/triangles fall inside a `105° × 90°` frustum).
2. **Fast no-op check:** If the asset is already lean (e.g., a static Room with `< 120k` triangles, `< 150` total draw items including repeatable modules, `< 25 MP` decoded textures, and `0` alpha-cutout foliage cards; or a 3D View with `< 100` draws and `< 200k` triangles), record `PASS (already within budget)` and proceed directly to packaging.
3. **Classify the real bottleneck:**
   - **Draw-count bound** (`draws > 300`, fragmented static props or many repeatable-module instances) → prioritize **Pass B (Region Mesh/Material Merge & Module Consolidation)**.
   - **Fragment / overdraw bound** (dense alpha-cutout foliage/trees, redundant glass panes, heavy shaders) → prioritize **Pass A (Cutout Card Trim + Front-to-Back Order)** and redundant glass cleanup.
   - **Vertex bound** (`> 1.5 M` triangles in view on large 3D worlds) → prioritize **Pass C (Far-Only LOD `>= 100–150 m`)** + **Pass B**.
   - **Memory / load bound** (huge decoded texture MB or duplicate maps) → prioritize **Pass D (Low-Frequency / Oversized Texture Downscale & Dedupe)**.

## Step 2 — Choose only the passes that fit the asset type

| Pass | 3D Midground / Moving View | Room (Interior / Courtyard / Villa) | Expected Win & Safety |
|---|---|---|---|
| **A. Cutout card trim + front-to-back order** | **Default ON** whenever alpha-cutout foliage/cards exist | **Default ON** whenever alpha-cutout plants/foliage exist | Large fragment/overdraw win (e.g., −25% to −35% tested card area on flat leaf cards; Early-Z depth rejection on sorted branches), zero visual loss when mip-safe |
| **B. Same-region, same-material mesh merge & module consolidation** | **Default ON** when total draws (including `GeomSubset`s) > 150 or materials > 30 | **Default ON** when static draws > 180 or `repeatableModules` × poses > 250 | Major CPU & draw-call win (e.g., −55% to −83% draws); **strictly obey all culling, keep-out & binding boundaries below** |
| **C. Far-only distance LOD (`>= 100–150 m`)** | **Selective** for large/moving Worlds strictly **outside** the `60 m` `Glide`/`Move` locomotion envelope | **SKIP** — never auto-decimate close-range hard-surface Rooms or furniture | High vertex win on unreachable far scenery; **never** auto-decimate close-range mullions, trim, or curved furniture (even 0.2 mm error ruins specular reflections) |
| **D. Low-frequency / oversized texture downscale & dedupe** | **Selective** (soft seabeds, distant hazy terrain, unused/duplicate maps) | **Selective** (smooth ceilings/far walls, duplicate textures, `UV1` irradiance sizing) | Cuts RAM & open time; never halve sharp near-field albedo (wood grain, fabric weave, stone pores, signage, artwork) |
| **E. Baked far-scenery unlit conversion** | **Selective** (far baked terrain/structures only; **preserve hero water & near speculars**) | **FORBIDDEN** — Rooms must respond to live View IBL, sunlight, and baked irradiance lamps | Cuts far shader cost without harming composition |

Read [Optimization techniques & verification protocol](references/techniques.md) for exact algorithm specs (mip-safe quad trimming, vertex deduplication, regional/module merge rules, and keep-out-safe spatial partitioning).

## Step 3 — Hard boundaries (dual-engine safety rules)

Violating any rule below creates visual defects, broken controls, or **helps one renderer while hurting another**:

1. **Spatial-locality culling rule:** Cluster-based renderers cull triangles internally, whereas entity-based renderers (RealityKit) cull **per entity**. Merging across a wide 360° perimeter reduces draw calls on one engine while **breaking frustum culling** on the other. **Merge only meshes that share BOTH the same material AND the same local spatial region / moving group** (e.g., one wing/quadrant, one distant narrow-cone colonnade span, or one side of a route).
2. **Never merge across runtime bindings or semantics:** Keep distinct entities intact for:
   - Light layers, `luminaireGroups`, `luminaireBindings`, emissive fixtures, and independent lamp switches
   - `deskEntitiesByTeleportID`, `deskGroupEntitiesByTeleportID` / Hide Desk roots and tabletop desk props
   - `spatialAdaptation` (`wallEntities`, `roofEntities`), `softenedReflectionEntities`, `uiFadeEntities`
   - Seat- or feature-named entities read by the viewer (`ambientAnimations`, `interactiveStates`, `terrainEntities`, `skyEntities`, `windSway`, `Travel`, etc.)
   - Animated or skinned parts, occluders, portals, colliders/footing, and distinct baked `UV1` (`LocusIndirectUV`) sets
   - For `repeatableModules`: only consolidate poses that share the same `shadowCutoffMeters` (e.g., `0.0` far modules in a tight angular cone), preserving `Module_BakedIndirect` and `luminaireBindings` names inside the consolidated module.
3. **Static View `viewGroundKeepOut` hierarchy rule (CRITICAL):**
   - Keep every static prop whose world XZ AABB enters the central keep-out zone (`[-40..+40]² m`, or `[-50..+50]² m` for extra-wide estates) as an **individual entity** so paired Rooms hide only colliding props.
   - Partition outer-zone props into **axis-aligned half-plane tiles** whose merged world XZ AABB is mathematically asserted disjoint from the central zone (`x1 < -40`, `x0 > 40`, `z1 < -40`, or `z0 > 40`, subdivided along the perpendicular axis).
   - Mount each merged outer tile as a **direct child of the midground root** — **never** wrap all outer tiles inside one shared `OuterSectors` parent Xform (runtime `viewGroundKeepOut` checks direct children's combined AABB and would hide the entire outer forest when paired with a Room!).
4. **Locomotion (`Glide` / `Move`) safety:** On any View where visitors can leave their seat and walk/glide freely (`60 m` horizontal, `45 m` vertical), **never** run single-sided backface card dropping (`--backs`) on reachable trees/foliage and **never** apply coarse far LOD inside `< 100 m`.
5. **Transparent blending & `ModelSortGroup`:** Blended (semi-transparent) draws sort far-to-near by bounding-box center. **Never merge separate blended surfaces** (e.g., separate window panes, or glass with water). Preserve `ModelSortGroup` membership, draw order, and deliberate sort helpers.
6. **Cutout stays cutout:** Keep alpha-cutout foliage (`opacityThreshold > 0`) as opaque cutout with depth write; **never convert cutout to alpha-blend**. Trimmed quads must preserve 100% of passing alpha texels across all mip levels (so distant trees never thin out) and preserve cast shadows.
7. **Atlasing & vertex hygiene:** Atlas **only non-repeating UVs** (strictly within `[0, 1]`), with mip gutters aligned to 8 px JPEG blocks when re-saving JPEGs; keep normal/roughness maps **linear**; never modify `UV1` (`LocusIndirectUV`). When merging meshes with mixed `uniform` / `vertex` / `faceVarying` normals, expand normals cleanly and deduplicate `(pos, normal, st, LocusIndirectUV)` tuples into compact vertex-indexed geometry so flat facets stay crisp and smooth surfaces stay smooth without bloating USDZ size.
8. **Audio & USDZ packaging:** Do not touch audio files (two-channel placed sources go silent). Keep USDZ entries uncompressed (`ZIP_STORED`) and **64-byte aligned**.

## Step 4 — Mandatory visual & contract gates (before delivery)

Every optimized candidate must pass all checks before replacing or delivering the build:

1. **Package & contract validation:**
   - Run `python3 tools/pack_locusplace.py --current-app-version <target> ...` and `python3 tools/validate_locusplace.py --current-app-version <target> ...` (0 errors).
   - For Rooms, also run `python3 tools/check_room.py` to confirm zero broken bindings, flipped normals, or coplanar regressions.
2. **Studio native A/B visual comparison (`validate_drop` → `load_revision` → `capture_comparison`):**
   - Compare Baseline vs Optimized in Locus Studio across every key seat (day + night with lights ON/OFF, Hide Desk ON/OFF for Rooms; cardinals + **paired with a real Room such as `space.atrium-loft` to verify `viewGroundKeepOut`** for Views!).
   - Inspect 1:1 close crops of foliage edges (no thinning or dark rims), distant water/reflections, signage/text, window mullions, and night baked irradiance pools.
   - Require visually indistinguishable output (reject any candidate that trades visual quality for FPS).
3. **Live preview delivery:** Atomically drop the verified `.locusplace` into `get_workspace.dropFolder`, confirm `validate_drop` (`valid`) and `submit_update` (`ready`), and report the before/after draw-call, mesh, material, and texture inventory alongside what remains headset-only (live 90 Hz frametime, stereo parallax, and motion shimmer on Apple Vision Pro).
