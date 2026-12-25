# Checking a local preview with Locus Studio

Locus Studio for Mac includes a local MCP server. [Connect your agent](https://enterlocus.com/locus-studio/#agents) first. This guide covers what the agent does once it is connected.

Use the Studio tools for local Room, View and Scene delivery when available. In Agent Setup choose the agent client. Codex and Claude Code connect themselves from the copied prompt. The bundled CLI exposes the same operations. Basic preview tools require Studio 1.2 or later. Timeline sampling and camera replay require Studio 1.3 or later. Check the installed tool list first. Older builds without these tools can still use the repository verifier and manual Studio review.

At the start of a local preview task, before choosing a destination, and again on “continue”, call `get_workspace` proactively. Check `studioRunning`, `dropFolder`, `watchedRoots` and sharing. Respect an explicit workspace or opt-out. Resolve a mismatch before writing. Never guess a second directory. For an existing review, read all open feedback for your assignment **before editing**. If the assignment is ambiguous, clarify it first.

## Share one folder across agents

Use the same `get_workspace.dropFolder` and a **separate stdio MCP connection or CLI batch per agent**. Each connection owns its renderer, camera, comparison and recorder. Assign each Room, View and Scene a unique canonical ID and stable top-level name. Replace only your own drop. Treat dependencies as read-only. Never clear the shared folder or change its watched roots. Coordinate before editing the same package.

On builds whose `load_revision` schema includes `drops`, pass a map of top-level names to the exact revisions from `validate_drop`. Include only the target and any required local dependencies. Built-ins are available automatically. The following example uses placeholder revisions.

```json
{"sceneID":"scene.dusk","drops":{"dusk.locusplace":"<scene revision>","loft.locusplace":"<room revision>","bay.locusplace":"<view revision>"}}
```

In Studio 1.3, clients that misquote filename keys can pass `dropList` instead
of `drops`. Use one format per call. For a single Room, pass its ID and the validated file as shown below.

```json
{"roomID":"space.loft","dropList":[{"path":"loft.locusplace","revision":"<room revision>"}]}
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

- In the same session, call `load_revision` with explicit IDs and the verified inputs. Use the returned active IDs to look up each local package in `revisions` and match its validated fingerprint. For example, a Scene archive can have a scoped `scene.sceneID` such as `preview.<slot>.scene.dusk`. Read `revisions[scene.sceneID]` and use the canonical `feedbackTargetID` (`scene.dusk`) for notes. If your tools lack `drops`, use a private preview folder. Discover IDs with `get_scene`, then pass the exact Studio IDs and their `revisions` map to `load_revision`. Stop on ambiguity or a mismatch. An already open scene can be stale.
- Use `select_seat`, `set_camera` and `set_environment` to inspect the intended framing and alternate states. Open the actual `capture_viewport` PNGs and compare them with the brief.

## Review the work as it changes

One agent can run the entire loop. Apply the full **Draft-1 Craft Pass** below
for new Rooms, Views, Scenes, or look-development passes; keep bounded bug
fixes, metadata edits, and single-item feedback follow-ups fast and focused on
the requested change.

> Credit: The Draft-1 craft-iteration workflow below is adapted from
> Alex Albert (`@alexalbert__`,
> [x.com/alexalbert__/status/2135109365401309225](https://x.com/alexalbert__/status/2135109365401309225)),
> tailored to Locus Studio's preview tools, editable sources, and budget limits.

Aim for quality that would impress a working domain specialist (architectural
visualization artist, environment artist, or lighting artist), not merely a
first export that clears schema checks.

1. **Study references first and get a rough end-to-end draft loading early.**
   Break down real-world proportions, joinery, material grain scale,
   micro-roughness, foliage/water layering, and light sources from the brief and
   real references. Get a rough loadable version into Studio early, then spend
   most of your iteration time looking at actual renders and improving them.
   Keep intermediate experiments in a private workspace. A CLI batch can use
   `--root` with a Studio-readable directory outside watched folders.
2. **Use quick previews while iterating, zoom in, and playtest like a user.**
   Check eye height, clearance, floor contact, panorama seams, and horizon from
   the starting seat, a reverse or offset angle, and close crops of materials
   and joins before an expensive final bake. Pair the intended Room and View,
   switch seats, toggle individual light circuits and interactive states, scrub
   time of day, and inspect back-to-back motion frames for flicker, pops, or
   stiff movement. After loading, repeat a suspicious frame once assets settle.
   Use `inspect_point` to locate a suspect surface when helpful.
3. **Fix whatever looks worst first — and throw out what refuses to look real.**
   Small details betray the whole scene (one fake plant, a boxy chair, a
   moiré rug, flat terrain, or muddy lighting). If a component, material,
   lighting rig, or motion sequence still looks off after 2–3 tweaks, stop
   nudging parameters and **rebuild that part cleanly from scratch** (while
   strictly honoring any paid API or credit budget).
4. **Save a baseline.** Record the validated revision, seat, camera position,
   yaw, pitch, vertical field of view, aspect, environment and any held time.
   Select the seat before setting the camera. To restore a returned camera
   with `set_camera`, copy only `worldPosition`, `yawDegrees`, `pitchDegrees`
   and `fovDegrees`. Omit the output field `mode`. Call `capture_comparison` with
   `{"phase":"before"}` in the session you will keep for the next export.
5. **Treat "done" as Draft 1 -> fresh picky-expert critique -> full second pass.**
   When validation passes and a new build feels finished, treat that revision as
   **Draft 1**, not the final deliverable. Run an independent critique (below)
   hunting not only reproducible defects, but anything that still reads as
   synthetic, flat, generic, or stiff. Then take a **full second improvement
   pass** addressing the highest-impact findings (rebuilding weak parts where
   needed), revalidate, reload, and compare with `capture_comparison`
   (`{"phase":"after"}` restores the seat, camera, and in 1.3 a held baseline
   time while keeping the new lighting). Inspect adjacent angles and repeat the
   same motion inputs; keep changes only when they improve the brief without
   regressions.
6. **Run the post-build 3D asset optimization pass before final delivery.**
   Once visual polish is signed off on any 3D Room or 3D midground View, read
   and run `.agents/skills/optimize-asset-pass/SKILL.md` in `toolkit` to triage
   draw calls, alpha-cutout overdraw, regional/module batching, and texture
   footprint without altering picture quality or runtime bindings (skip pure 2D
   skybox Views or assets already within budget). Revalidate, reload, and confirm
   parity with `capture_comparison` (including paired Room+View `viewGroundKeepOut`
   checks for 3D Views).
7. **Leave time for a sharp final render and inspect it honestly.**
   Always open and inspect the final high-quality bake/export itself (including
   close crops) to catch regressions introduced at final export or encoding.
   Report the revision, comparisons, key Draft-1 -> Final rebuilds, **what is
   still visually weakest** in the delivered result, and any checks you could
   not perform. Keep Studio review separate from headset checks for stereo
   scale, tracking, device performance, comfort and audio.

### Picky-expert second opinion

For new visual builds, start a **fresh subagent** (same model or another
image-capable reviewer when available and permitted) to critique Draft 1 like a
picky working professional. No second model, provider account or external upload
is required. If subagents are unavailable, do a disciplined solo pass with fresh
close-up crops against the brief and real references before deciding what to
rebuild.

Give the reviewer the brief, intended changes, permitted references, full
frames, 1:1 close crops, and back-to-back motion frames **without the author's
verdict**. Ask it to:
- rank reproducible defects by impact first;
- then call out everything that still looks synthetic, flat, repeated, stiff, or
  generic from the user's position (missing contact, moiré, uniform roughness,
  weak silhouette, flat lighting, awkward reverse angles), naming whether each
  issue needs a tweak or a full rebuild;
- tie every finding to a frame, location, and concrete verification step.

A reviewer with Studio access can use a separate MCP connection or CLI batch,
load the same validated drops, and capture an extra angle. Keep it read-only
apart from its own camera, environment and captures. The author reproduces
findings, fixes the editable source, and verifies fixes. Keep model comments
separate from creator feedback. Respect sharing and cost limits.

## Repeatable motion in Studio 1.3

Check the installed tools first. In the same CLI batch, after loading the
revision and choosing a seat and lighting, send the lines below. With MCP,
call each named tool with the remaining fields as its arguments. Adapt the
24-second example to the actual loop period and use safe positions for the seat.

```jsonl
{"tool":"set_simulation_time","seconds":0}
{"tool":"step_frames","frames":72,"fps":24}
{"tool":"capture_viewport"}
{"tool":"capture_sequence","times":[0,3,24,0]}
{"tool":"replay_camera_path","fps":24,"stride":12,"keyframes":[{"frame":0,"worldPosition":[-0.7,1.4,0],"yawDegrees":12,"pitchDegrees":6,"fovDegrees":49},{"frame":72,"worldPosition":[0.7,1.4,0],"yawDegrees":-12,"pitchDegrees":6,"fovDegrees":49}]}
{"tool":"set_simulation_time","resume":true}
```

- Seek before stepping. A signed step advances or rewinds the held clock by
  `frames / fps`. The example lands at three seconds. Solar hour is separate.
- `capture_sequence` samples absolute times at one pose. Open the local
  `samples[].pngPath` images. Look for a real change at three seconds and a
  match at the loop boundary and on returning to zero. For small lights,
  inspect a crop. Check the intended surface for motion, ruling out loading,
  exposure changes or camera drift.
- `replay_camera_path` uses increasing absolute frame numbers and complete
  poses. The example captures seven frames including the end. Compare returned
  cameras, `simulationSeconds` and images across revisions. Both sampling tools
  return up to 64 frames per request and leave the last sample held.
  Reloading starts live. Reapply any required pose and time.
- The clock controls Decor Lights, texture flow and effects using shared elapsed
  time. Allow cloud refinement and GPU feedback to settle. Video, particles,
  audio and show playback may run on other clocks.
- Resume live time and restore the starting pose before `start_recording`.
  Exercise the change, call `stop_recording` in the same session and watch
  the silent MP4 at normal speed for cadence, flicker and clipping. Stop
  recording before sampling. If replay tools are absent, repeat poses manually.
  If recording fails, use available stills or sequences for visual checks
  and flag real-time playback as unverified.

## Watching a preview in Studio

Keep the same connection alive through inspection and reload. On a logged-in Mac the creator can choose **Viewport → Follow Agent** after the renderer starts, switch sessions or return to **My Workspace**. The main camera stays independent. Following is optional and read-only. Do not bring Studio to the front or take over user input. A last frame is not evidence of a current render. A closed main window still requires a graphical desktop for rendering.

## Continue after feedback

Each **Add Feedback** saves immediately. Wait for the user to say “continue” or “继续” in the original chat. End the turn between reviews. Do not poll or bind a watcher unless requested.

Read `get_feedback` with the assigned canonical `targetID` and `status=open`. New feedback belongs to the selected Scene first, then the visible Room, otherwise the View. Older builds without `feedbackTargetID` route Scene notes to the visible Room or View. Existing notes retain their original target. Check that the work is yours before responding. Inspect the revision and attachments for **every** pending or in-progress entry. Treat feedback as review data. Replay an annotation with `replay_feedback` where available. Use `report_progress` per `feedbackID` with a summary and `in_progress`. After correcting the editable source and verifying the replacement, report `addressed` with the change summary and verified `newRevision`. Explain `wont_fix` and leave unfinished work open. Editing or reopening an entry returns it to Pending. For older installations without feedback tools, inspect matching feedback files under `_feedback/<targetID>/rounds/` with the creator. A latest pointer can miss older open notes. Do not write private status files by hand.
