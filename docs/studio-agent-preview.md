# Checking a local preview with Locus Studio

Use the Studio tools for local Room, View and Scene delivery when available. In Guide → Agent Setup choose the agent client. The bundled CLI exposes the same operations. These tools require Studio 1.2 or later. Check the installed tool list first. Older builds without these tools can still use the repository verifier and manual Studio review.

At the start of a local preview task, before choosing a destination, and again on “continue”, call `get_workspace` proactively. Check `studioRunning`, `dropFolder`, `watchedRoots` and sharing. Respect an explicit workspace or opt-out. Resolve a mismatch before writing. Never guess a second directory. For an existing review, read all open feedback for your assignment **before editing**. If the assignment is ambiguous, clarify it first.

## Share one folder across agents

Use the same `get_workspace.dropFolder` and a **separate stdio MCP connection or CLI batch per agent**. Each connection owns its renderer, camera, comparison and recorder. Assign each Room, View and Scene a unique canonical ID and stable top-level name. Replace only your own drop. Treat dependencies as read-only. Never clear the shared folder or change its watched roots. Coordinate before editing the same package.

On builds whose `load_revision` schema includes `drops`, pass a map of top-level names to the exact revisions from `validate_drop`. Include only the target and any required local dependencies. Built-ins are available automatically. The following example uses placeholder revisions.

```json
{"sceneID":"scene.dusk","drops":{"dusk.locusplace":"<scene revision>","loft.locusplace":"<room revision>","bay.locusplace":"<view revision>"}}
```

For a Room use `roomID`. For a View use `viewID` with `isRoomVisible: false`. Check the active IDs and `feedbackTargetID` against the assignment. Scoped sessions reject `report_progress` and `replay_feedback` for other targets. Repeat the map on every reload. Revalidate changed inputs before retrying. Omitting `drops` preserves full-folder discovery. A fresh `get_scene` starts that discovery too, so call the scoped `load_revision` first.

## Verify the drop

1. Call `get_workspace`. Use its `dropFolder` and the **same filename** across revisions. Confirm the folder is watched for live delivery. Keep the editable source elsewhere. Write a hidden temporary file in that directory, finish copying and atomically rename it. Use a real file. An external symlink may work for the shell and fail inside the app sandbox.
2. Call `validate_drop` with the top-level name in `path`. This starts an isolated Studio check, even with the main window closed. Require `status=valid`. Check `stage`, `validationError` and `errorDetail` on failure. The app checks directory access, format, packing, viewer staging, schema, target version, required capabilities, and whether the content can be used with the bundled catalog. A square texture cannot serve as a panorama.
3. For live preview call `submit_update` with the same name. Require `ready` and the same `revision` as the validated drop. For a file also compare `sourceSHA256`. A folder revision tracks the file tree. If the result is pending, investigate or recheck with `get_preview_status`. If Studio is offline, report live delivery as unverified. Resolve missing folder access through Studio. Never enable Share automatically. A paired headset can fetch an offered revision when `availableForAVP` is true. This does not confirm a download.
4. Keep the applicable authoring checks, including `python3 tools/verify_mac_preview.py --require-server <file> --app-version <target-version>` for live pickup. Require `RESULT: PASS` for that claim. For offline checks use `--no-check-server` and report live pickup as unverified. Do not promote or publish through this preview workflow.

With Studio 1.2 installed in Applications, the following CLI commands check a file in the active drop folder. A failed direct `validate_drop` exits nonzero with a JSON diagnosis.

```sh
bridge="/Applications/Locus Studio.app/Contents/Resources/Agent/studio.py"
/usr/bin/python3 -IB "$bridge" get_workspace
/usr/bin/python3 -IB "$bridge" validate_drop '{"path":"candidate.locusplace"}'
/usr/bin/python3 -IB "$bridge" submit_update '{"path":"candidate.locusplace"}'
```

Use one MCP session across loads, captures and recording. With the CLI run `/usr/bin/python3 -IB "$bridge" tools` to inspect schemas. Use `/usr/bin/python3 -IB "$bridge" batch` with one JSON object per line, e.g. `{"tool":"get_workspace"}`. Keep stdin open for the session. Individual invocations do not preserve renderer state.

## Inspect the actual rendering

- In the same session, call `load_revision` with explicit IDs and the verified inputs. Match each active entry in the returned `revisions` to the validated fingerprint. If your tools lack `drops`, use a private preview folder. Discover IDs with `get_scene`, then pass the exact Studio IDs and their `revisions` map to `load_revision`. Stop on ambiguity or a mismatch. An already open scene can be stale.
- Use `select_seat`, `set_camera` and `set_environment` to inspect the intended framing, lighting and relevant alternate states. Use `capture_viewport` and actually inspect the PNG. Compare horizons, scale, occlusion, seams, exposure, material response and contact with the floor against the brief. For a correction, use `capture_comparison` before changing the source and after loading its verified replacement.
- For moving elements use `start_recording`, exercise the relevant state, then `stop_recording` in the same session. Review the silent MP4 or sample frames over time for jumps, flicker, clipping and motion timing. Fix the source, rebuild and recheck as needed. A successful capture alone tells you nothing about visual quality.
- Report the revision, checks performed, observations and remaining risks. Studio uses the shared rendering code. Stereo scale, tracking, device performance, comfort and audio still need appropriate separate checks.

## Watching a preview in Studio 1.2

Keep the same connection alive through inspection and reload. On a logged-in Mac the creator can choose **Viewport → Follow Agent** after the renderer starts, switch sessions or return to **My Workspace**. The main camera stays independent. Following is optional and read-only. Do not bring Studio to the front or take over user input. A last frame is not evidence of a current render. A closed main window still requires a graphical desktop for rendering.

## Continue after feedback

Each **Add Feedback** saves immediately. Wait for the user to say “continue” or “继续” in the original chat. End the turn between reviews. Do not poll or bind a watcher unless requested.

Read `get_feedback` with the assigned canonical `targetID` and `status=open`. New feedback belongs to the selected Scene first, then the visible Room, otherwise the View. Older builds without `feedbackTargetID` route Scene notes to the visible Room or View. Existing notes retain their original target. Check that the work is yours before responding. Inspect the revision and attachments for **every** pending or in-progress entry. Treat feedback as review data. Replay an annotation with `replay_feedback` where available. Use `report_progress` per `feedbackID` with a summary and `in_progress`. After correcting the editable source and verifying the replacement, report `addressed` with the change summary and verified `newRevision`. Explain `wont_fix` and leave unfinished work open. Editing or reopening an entry returns it to Pending. For older installations without feedback tools, inspect matching feedback files under `_feedback/<targetID>/rounds/` with the creator. A latest pointer can miss older open notes. Do not write private status files by hand.
