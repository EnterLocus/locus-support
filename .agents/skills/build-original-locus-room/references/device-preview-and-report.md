# Physical-device preview and iteration report

Mac validation and renders establish useful evidence, but they do not duplicate
Apple Vision Pro tracking, comfort, scale, selective occlusion, or actual
RealityKit appearance. Preview the exact archive that passed the public Room
checker on a physical Apple Vision Pro. This public workflow does not use a
Simulator.

## Preview on device

1. **Default Mac Live Preview (Locus Studio, Locus 1.6.3+):** After passing
   `tools/check_room.py`, drop an atomic real-file copy via APFS zero-copy
   clone (`cp -c <src> <dir>/.<package-id>.tmp || cp <src> <dir>/.<package-id>.tmp;
   mv -f <dir>/.<package-id>.tmp <dir>/<package-id>.locusplace` — **never**
   `ln -s` pointing outside the App Sandbox, which Locus Studio rejects as
   `invalid`) into
   `~/Library/Containers/com.enterlocus.studio/Data/Documents/LocusPreview/<package-id>.locusplace`
   when Locus Studio is installed, else `~/LocusPreview/<package-id>.locusplace`
   (overridable via `LOCUS_PREVIEW_DIR`), then verify it with
   `python3 tools/verify_mac_preview.py --require-server <dir>/<package-id>.locusplace --app-version <target-version>`
   and confirm `RESULT: PASS` before handing off. Locus Studio
   (<https://enterlocus.com/locus-studio/>) previews it live on Mac, streams it
   to paired Apple Vision Pro headsets (**Imports → Preview from Mac** with the
   6-digit PIN), and drops creator markup rounds back into
   `<preview-dir>/_feedback/<package-id>/latest.json` (the preview drop folder
   is disposable and never a build input). On earlier Locus versions or without
   local Wi-Fi preview, import the exact `.locusplace` archive from Files or a
   direct HTTPS URL.
2. Open the Room card's **Preview in 3D** and inspect the full model, its
   materials, bounds, and thumbnail relationship.
3. Pair it with a View and enter Virtual Space.
4. Try every seat. Check the forward view, full surround, headroom, footroom,
   focal point, clipping, seat facing direction, and usable path.
5. For every desk-backed seat, check tabletop alignment and **Hide Desk** if
   declared. Confirm that the hidden group contains all table-top objects.
6. Try every light control (all-off, all-on, overheads off leaving small mood
   lights on, and automatic day-to-night Room Lights switching in a day/night
   View on Locus 1.6.0+), verify crisp `UV0` textures under Room Lights, and
   test every interactive state control (3D gaze + pinch cycling and **Current
   Place › Room Features**), plus any experimental animation switch, speed, and
   replay interval. For each TV, follow the device review in
   [Room TVs](room-tvs.md); for `interactiveStates`, follow
   [Room interactive states](room-interactive-states.md).
7. Check actual appearance, scale, reach, readability, material appearance,
   comfort, and lighting in the conditions the Room is designed for.

Capture screenshots that make concrete findings reviewable. Send the archive
hash, screenshots, and specific observations to the agent—for example the
affected seat, direction, material, lamp, or missing hidden object. The agent
uses that feedback to investigate and repair the editable source rather than
patching the ZIP, then exports a new USDZ, rebuilds and reruns the affected
render and archive checks. For flicker, request a recording, affected light,
seat, viewing direction, control state, and conditions; investigate the cause
before choosing a fix. For a wall fixture that appears detached, capture it
from multiple angles and inspect the authored geometry and transforms. Do not
claim either issue fixed from a static render or archive validation alone;
recheck the affected behavior on the headset with the revised archive. A creator may
also ask another reviewer to look for coverage gaps, but that is not a required
approval step.

## Reimport a revision

Starting with Locus 1.4.5, importing a changed Package v2 payload with the same
imported `packageID` asks before replacing it, including equal or lower content
versions. Keep the package, space, and teleport IDs stable. Increment
`contentVersion` whenever archive bytes change. Replacement preserves saved
settings and organization and uses no additional import allowance; an identical
content hash remains a no-op.

Import the exact revised archive that passed `check_room.py`; do not treat a
prior checker result, render, or screenshot as evidence for changed bytes.
Repeat the physical checks affected by the revision and record which exact
archive each screenshot covers.

## Write the iteration report

Include:

- archive filename and SHA-256;
- `packageID`, space ID, `contentVersion`, and target app version;
- exact `check_room.py` result and retained render contact sheet;
- evidence for import, Preview in 3D, each seat, each lamp, each TV, and Hide Desk;
- device model and conditions for physical checks; and
- every warning, unavailable test, or `not verified` item with the next action.

Do not promote a package because it was accepted by the importer, because a
command returned zero, or because its concept image looks good. Those signals
are narrower than the device experience.
