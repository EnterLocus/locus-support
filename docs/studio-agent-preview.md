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

For a new Room, View, Scene or explicit look-development request, use the
**Art Director** workflow below. Choose the user's requested mode from their
message. Default to Standard without asking. Keep metadata, repacks, bug fixes
and focused feedback edits on the Quick path unless the user requests a broader
review. Always check every open note and verify the requested changes.

| Mode | Artistic review | Maximum extra source edits and re-renders |
| --- | --- | --- |
| Quick | Builder self-check only | 0 |
| Standard (default) | One fresh critique, then verify any changes | 1 round |
| Showcase | Fresh critique, then reassess only changed evidence | 3 rounds |

Validate and load as soon as the required content is present. Do not start
optional polish earlier. The first validated, loadable revision is **Draft 1**. Count every optional
appearance change from that point, including tweaks before critique. Batch edits
into one round and count it when work begins, even on failure or rollback.
Share this ceiling across nested skills, retries and resumed chats. For reviewed
builds read and update `art-review.md` in the working project (outside exports)
before editing. Track the brief, target, mode, rounds started and best revision.
Resume the same brief without resetting the counter. A smaller user budget wins.
No mode grants paid generation, external uploads or extra accounts. Always fix
failed validation, explicit user requirements and reproducible functional defects,
even at zero rounds. Limit repairs to that issue. Visual preferences such as
softer shadows count as polish. Restore any lost quality after optimization.
Reuse any mandatory reviewer for this role instead of stacking reviews.
Quick skips optional critique only. Always inspect the final export.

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
   real references. Use inexpensive local previews during construction. Include all required
   features in Draft 1 so even Quick delivers a complete first version.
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
3. **Identify the largest visible gap.** Look for a fake plant, a boxy chair,
   a moiré rug, flat terrain or muddy lighting. If prior tweaks failed,
   consider rebuilding that part instead of another tweak, within the same cap.
4. **Record the starting state.** Keep the validated revision, seat, pose,
   aspect, environment and held time. Select the seat before the camera.
   To restore a pose use only `worldPosition`, `yawDegrees`, `pitchDegrees`
   and `fovDegrees` with `set_camera`.
5. **Review Draft 1 before spending another bake.** Use the Art Director loop
   below. Skip optional rounds when the draft holds up.
6. **Run the post-build 3D asset optimization pass before final delivery.**
   Once visual polish is signed off on any 3D Room or 3D midground View, read
   and run `.agents/skills/optimize-asset-pass/SKILL.md` in `toolkit` to triage
   draw calls, alpha-cutout overdraw, regional/module batching, and texture
   footprint without altering picture quality or runtime bindings (skip pure 2D
   skybox Views or assets already within budget). Revalidate, reload, and confirm
   parity with `capture_comparison` (including paired Room+View `viewGroundKeepOut`
   checks for 3D Views).
7. **Inspect the sharp final export.** Open final frames and close crops. Report
   what is still weakest and which checks were unavailable. Separate Studio
   results from headset checks for stereo, tracking, performance and comfort.

### Art Director loop

1. **Builder, gather evidence locally.** Quick uses existing self-checks and
   skips the rest of this loop. Otherwise use `capture_art_review` once after
   `load_revision` with explicit IDs and validated drops. It reloads the same
   inputs privately and returns local image paths, not an artistic verdict.
   Inspect the default before any preview grading. Omit seat overrides for
   the authored opening pose. On older clients reload in
   a private session and use `capture_viewport`, `select_seat` and `set_environment`.
   Use the small images for critique. Originals are for targeted crops.
   Treat partial results as missing evidence. On timeout or failure use
   existing captures or manual checks, without automatic retries. Day and night
   are test overrides for Views with a sun path. Fixed skies keep their sky
   and may get a Room light toggle. Do not label a fixed sky as dynamic. Preserve
   a Scene's authored settings. For Views check horizon, seam and motion.
   Disclose styled previews separately. Temporary exposure, rotation or
   lighting changes do not fix the source.
2. **Ask one Art Director.** Use a fresh read-only visual subagent without
   inherited history when available and permitted. Otherwise assess fresh
   crops separately and label it self-review. Send only the brief, permitted
   reference, revision and up to four labeled frames including the default.
   Substitute a detail or motion pair for extra angles where useful. Omit code,
   logs, chat history, author verdict and recordings. No tools beyond reading
   supplied images, no delegation, writing files or posting user feedback.

   > Compare the concept to the default like a demanding art director. Check
   > framing, silhouette, light direction and where light lands, contact shadows,
   > material scale, repetition, weak night lighting and baked sunlight at night.
   > Assess only applicable, supplied evidence. Name one strength to preserve. Return KEEP if changes aren't warranted,
   > REVISE with up to three ranked fixes, or UNVERIFIED for missing evidence.
   > Give frame, location, mismatch, one source edit and visible test for each.
   > Limit your whole answer to 150 words.

3. **Builder, decide.** KEEP stops art work. For UNVERIFIED check missing
   evidence locally once or report the gap. For REVISE reproduce findings.
   Only act within the brief, editable scope and budget. Preserve requested
   features and dependencies such as a specified View. Report out-of-scope
   suggestions separately. Stop if no justified changes remain. Preserve the best source and
   export. In one persistent builder session per round, save the current best
   baseline once with `capture_comparison` (`{"phase":"before"}`). Batch the
   most impactful affordable edits in source. Revalidate, reload, restore the
   same environment and call `capture_comparison` (`{"phase":"after"}`) in
   that session. Check adjacent states. After a disconnect, restore the saved
   best revision and pose before comparing. Never compare unrelated frames.
4. **Verify and stop.** Send only the criteria and matched changed frames
   (four maximum) back for one short verdict per round. Use the same reviewer
   when possible, otherwise a fresh one or self-check. If uncertain, report
   the gap. Revert optional regressions and ties, preserving requested fixes.
   Stop on no improvement, KEEP, uncertainty or the round limit. Standard
   ends after verification. Only Showcase can act on remaining material gaps
   identified in this verdict. No new critique chain. Resume steps 6–7 above.
   Report mode, review method, rounds used, best revision and unresolved gaps.
   A mandatory visual failure still counts as polish if only aesthetic. When
   capped, report the unmet check and withhold sign-off. Never reset the cap.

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
