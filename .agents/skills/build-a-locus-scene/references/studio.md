# Locus Studio 1.1 and Locus 2.0

Use [Locus Studio on Apple silicon](https://enterlocus.com/locus-studio/) for
Mac authoring and inspection. Choose the route that matches the request.
An offline package check, Mac rendering, server pickup and a headset visit
are separate results.

## Create on Mac or revise an export

- Open a Room and View. Set the seat, hour, sky, clouds, Weather and individual
  lights in Quick Settings (⌥⌘I). Try Celestial Cloud Sea for Sky Shows.
  Choose **Save Scene**, or right-click a Preview Scene → **Edit Scene…**.
- Check creator, ID, title, Room, View and seat. Select **Follow System Clock**
  or **Fixed Hour**. For Room Portal choose **None**. Studio removes Room
  lighting, controls, sounds, animations, capabilities, desk and custom seats
  when there is no Room. Room Music is a separate choice.
- Check **Include captured settings**. On a new Scene use **Refresh from
  Current Viewport** if you changed the look after opening the editor.
  Fly to the intended viewpoint and use **Capture Camera** for a custom
  seat. Select it as the starting seat. Use **Capture** or **Image…** for
  a thumbnail and **Choose Audio…** for a licensed music loop.
- Use **Save to Preview Folder** or **Save Changes** to iterate. Use **Export
  .locusplace…** for a portable archive. Inspect the exported provenance,
  especially when a default original-work credit needs to reflect licensed
  assets or AI generation.
- Studio 1.1 exports target Locus 2.0+.
  Validate the exported archive directly. For a scripted edit, unpack a trusted
  export into a fresh source directory, preserve IDs, resources and credits,
  and change only the intended fields. The packer refuses to overwrite an
  existing archive. Use a fresh output directory per iteration with the same
  filename, then point `PACKAGE` to the new file. Check the IDs and credits
  against the previous export before replacing the preview copy.
- For a Scene built from files, start with the validated archive from the skill.
  For Studio preview, include any Room or View absent from Studio's built-in
  Locus 2.0 catalog in that same package, subject to distribution rights.
  A recipe that resolves via the visitor's Library can still lack a Mac dependency.

## Preview the exact archive

From the repository root set `PACKAGE` to the absolute archive path. Set
`PREVIEW_DIR` to the **Preview Drop Folder** copied from Studio's sidebar.
The usual path is shown below. Use the actual watched directory if different.
Choose a unique filename per package, then reuse it for that package's updates.
Avoid replacing another creator's file. Keep editable sources outside the folder.

```sh
PREVIEW_DIR="${PREVIEW_DIR:-$HOME/Library/Containers/com.enterlocus.studio/Data/Documents/LocusPreview}"
(
  set -eu
  : "${PACKAGE:?Set PACKAGE to the validated archive}"
  test -d "$PREVIEW_DIR"
  target="$PREVIEW_DIR/$(basename "$PACKAGE")"
  tmp=$(mktemp "$PREVIEW_DIR/.scene.XXXXXX")
  trap 'if [ -f "$tmp" ]; then rm "$tmp"; fi' EXIT
  cp -c "$PACKAGE" "$tmp" || cp "$PACKAGE" "$tmp"
  mv "$tmp" "$target"
  python3 tools/verify_mac_preview.py "$target" --app-version 2.0.0 --no-check-server
)
```

Use a real file inside the sandbox. External symlinks and partially written
ZIPs can fail. Open the new sidebar item. Inspect the selected Scene and
initial seat, then compare with the base pairing. Check wall clearance, horizon,
lights, weather, moving effects, sound and the return to defaults on exit.
Press ⌘R to rescan. Use **F → Annotate → Drop Feedback Now** to record an issue.
When supplied, use the clipboard summary or the matching
`_feedback/<id>/latest.json` to locate the viewpoint. Repack and repeat.

## Share a temporary preview when requested

1. Use the same Wi-Fi and allow Local Network access. In Studio choose
   **Share → Live Preview Server** (⇧⌘L opens Share). Check the ready count
   and the intended package. Keep the pairing PIN private.
2. Verify the copy in the watched folder with the server running. Use the
   target Locus version and the local port shown by Share if nonstandard
   (`--server-url http://127.0.0.1:PORT`).

   ```sh
   python3 tools/verify_mac_preview.py "$PREVIEW_DIR/$(basename "$PACKAGE")" \
     --app-version 2.0.0 --require-server
   ```

   Require `RESULT: PASS` for live pickup. If missing, check the watched
   path, server address, Studio version and dependency status. A stale digest
   calls for a fresh copy and rescan. A missing server can still permit local
   inspection. Report live pickup as unverified in that case.
3. On Apple Vision Pro open **Places → + Import → Preview from Mac**, choose
   the Mac and enter the six-digit PIN there. Choose **Try** on the dashed
   **Temporary** card. Check scale, stereo, seat height, presence, audio and
   comfort. After a revision choose **Reload Now** or use **Auto-Reload**.
4. For a lasting install, export or deliver the final validated archive for
   import in Places. Verify that the delivered file matches the reviewed
   revision. Report package ID, content version, dependencies, file path and
   which stages were observed. Keep unperformed checks explicit.
