---
name: add-gaussian-furniture
description: Experimental Locus authoring. Use only when the creator specifically requests Gaussian splat furniture or asks to run the splat vase example. Add decorative Gaussian PLYs to an editable Package v2 Room. Ordinary Room modeling and mesh furniture are outside this skill.
---

# Add Gaussian furniture to a Locus Room

Work on an editable copy. Preserve the original Room, placements, lighting, seats and asset credits. Use the creator's licensed Gaussian data. A photo, mesh or XYZ/RGB point cloud alone lacks the required Gaussian attributes. If a scan is missing, offer the synthetic fixture below or request a Gaussian export. Keep user scans local unless the creator asks for sharing.

## Establish a working baseline

Use the current [public tools](https://github.com/EnterLocus/locus-support) on macOS with Python 3.9+ and Xcode command-line tools including `usdchecker` and `usdcat`. With Locus Studio connected they are in the `toolkit` folder returned by `get_workspace`, so no clone is needed. Call `install_tools` if `check_setup` lists them as missing. Run from that folder and write only to absolute paths outside it. A fresh output directory is sufficient for the example.

```sh
work=$(mktemp -d)
python3 examples/locusplace/build_splat_room.py "$work/source"
python3 tools/pack_locusplace.py --current-app-version 2.0.2 "$work/source" "$work/vases.locusplace"
python3 tools/validate_locusplace.py --current-app-version 2.0.2 "$work/vases.locusplace"
```

Expect one Room, two teal vases and one 24,576-point file. The smaller vase stands on the right. This is a format fixture with a bare platform. Only prepare it if useful to the task. For the creator's own Room follow the steps below.

## Inspect the source

- Use an editable [complete Package v2](https://enterlocus.com/reference/locusplace-format/) with `locusplace.json` at the root and `catalog/spaces/<space-id>/space.json`. Leave the structural USDZ and its seat and collision data in place. The flat ZIP format cannot carry this feature.
- Set the root `minimumAppVersion` to at least `"2.0.2"`. Preserve higher requirements. Check that the target build supports `locus.room.splat-furniture.v1`. Some builds with the same version predate this feature. CLI version checks alone cannot establish device support.
- For a separate import, give the copy its own package and Room IDs, updating the space directory, contents, references and teleport catalog consistently. For an intentional update, retain IDs and advance `contentVersion`. Keep provenance accurate. Never ship the example's IDs or provenance as the creator's own.

## Prepare each PLY

Read properties by name and verify the exporter's conventions before reordering. Keep the original file. Write a new binary little-endian file inside the Room directory. Use LF throughout the ASCII header. Output only these lines, with N replaced by the decimal vertex count and one property line per field.

```text
ply
format binary_little_endian 1.0
element vertex N
property float x
property float y
...
end_header
```

The ellipsis stands for the remaining properties. End the last line with LF and start packed Float32 records immediately. No comments, normals, faces, padding or trailing bytes. Use this exact field order for degree 0 (14 floats, 56 bytes).

```text
x y z rot_0 rot_1 rot_2 rot_3 scale_0 scale_1 scale_2 opacity f_dc_0 f_dc_1 f_dc_2
```

Degree 3 appends `f_rest_0` through `f_rest_44` in numeric order, 15 red, 15 green, 15 blue (59 floats, 236 bytes total). Preserve directional color. All floats must be finite. Positions are within ±50 per axis. Per-point rotations use **WXYZ** and must have finite length above 1e-8. Use natural-log scales in [−30, 4], logit opacity and spherical harmonic coefficients. For synthetic degree 0, DC per channel is `(rgb - 0.5) / 0.28209479` for RGB in [0, 1]. After exposure, coefficient magnitudes must be ≤1024. Never relabel raw scales, alpha or RGB as those stored quantities.

## Place props in space.json

Validate just the `splatFurniture` array with the [JSON Schema](https://enterlocus.com/schemas/room-splat-furniture-v1.schema.json). Merge into the existing Room object. This example assumes a Y-up chair with a level base centered at the source origin. Measure actual contacts from the asset and replace the example coordinates.

```json
{
  "splatFurniture": [{
    "ply": "props/chair.ply",
    "pointCount": 40000,
    "shDegree": 3,
    "orientationXYZW": [0, 0, 0, 1],
    "contacts": [
      [-0.22, 0, -0.20], [0.22, 0, -0.20],
      [-0.22, 0,  0.20], [0.22, 0,  0.20]
    ],
    "shadowDiameterMeters": 0.78,
    "exposureEV": -0.15,
    "lightsOnGainRGB": [1.10, 1.04, 0.96],
    "poses": [{"position": [1.2, 0, -1.6], "yawDegrees": -25, "scale": 1}]
  }]
}
```

- Use a Room-relative path, one entry per distinct PLY ignoring case. Match header count and degree. Use more poses to repeat a prop. Allow 1–16 assets, 1–100,000 points each, ≤32 total poses and ≤300,000 placed points summed as `pointCount × number of poses` per asset. Omit the field when empty.
- Author a unit **XYZW** quaternion mapping the source axes into the Room. The pivot is the mean of the PLY-space contacts. Subtract the pivot, scale uniformly, rotate by the basis then yaw around Room +Y, and add the Room model position in metres. Forward is −Z. Keep all props clear of heads, doors and walking paths.
- One contact places the pivot exactly, e.g. on a tabletop at its measured height. Four feet must be in grid order (00, 10, 01, 11). Keep all four over the same structural surface, within 15 cm of the requested Y, slope ≤20° and maximum fitted height error ≤2 mm. One bad fit can hide the entire group. Check rug edges first.
- Keep the captured lighting neutral. Exposure scales captured RGB by `2^(exposureEV/2.2)`. RGB gain follows the master light switch. Set the contact shadow diameter before pose scale, or zero to disable it. Per-lamp relighting, physical shadows, collisions and seat targets need separate authoring where available. No matching mesh is required for a prop.

## Validate and hand off

Run both commands on the edited copy, substituting the actual target version. Output must be new and outside the source directory. The packer rebuilds the file inventory and hash.

```sh
python3 tools/pack_locusplace.py --current-app-version "$version" "$source" "$output"
python3 tools/validate_locusplace.py --current-app-version "$version" "$output"
```

Resolve validator failures at the source. Pair the Room with a View in Virtual Space. Check placement and shadows from each affected seat, test lights off/on if available and re-enter. On Apple Vision Pro, turn in place and lean sideways. Compare the feet with the floor, and the highest edges with a fixed wall or window frame. If an edge trails, record the build, seat and motion. Avoid baking a headset-specific timing adjustment into the poses.

Return editable sources, the checked archive, per-asset and total placed point counts, tool results and remaining device checks. Separate archive validation from visual and headset evidence. Roll back by restoring the original source or removing the new entries and unreferenced PLYs, then repack.
