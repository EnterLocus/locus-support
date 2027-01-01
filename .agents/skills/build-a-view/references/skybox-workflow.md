# A full-sphere skybox, from accepted base to native-resolution delivery

## Install and choose the image route

Use Python 3.9+ on macOS, Linux or Windows. Create the environment in the project folder:

```sh
python3 -m venv .venv
# Windows: .venv\Scripts\activate
. .venv/bin/activate
python3 -m pip install numpy Pillow
python3 tools/skybox/skybox.py --help
```

The optional paid enhancement pass needs a configured image API for
high-resolution restoration and face edits. A supplied or approved base can be
packaged directly when it meets the requested quality. Nano
Banana Pro at native 4K is the previously tested baseline. Use the same
whole-panorama restoration → all detailed faces → narrow merge → repair/review
sequence when substituting another model. The Python tools exchange local
files; they do not call a provider or manage API credentials.

Codex built-in images are limited to concept/base creation in this workflow.
The Maldives trial returned 1774×887 whole panoramas and 1254×1254 faces despite
high-resolution wording. The available tool has no explicit output size,
quality or model argument. This establishes that this tested interface is
unsuitable for final high-resolution enhancement, not a universal claim about
the underlying model or every OpenAI image product.

Choose provider, model, exact requested dimensions, quality and budget before
paid work. Save request identity, input/output hashes, actual returned sizes
and response usage after each result. Verify dimensions before resampling;
do not automatically retry interrupted requests with unknown billing status.
Never put credentials in source, manifests, prompts or logs. Do not fall back
to lower resolution to complete a run.

### Two creator checkpoints (base freeze, then paid enhancement)

**Step 1 — Make the base panorama and freeze its layout:**
Generate one full 360°×180° base, normally with the host's built-in image tool,
or use the creator's supplied image. The built-in base needs no external API
key (host usage limits still apply); do not begin by asking for an API key or
silently selecting a paid API base. If built-in generation is unavailable,
explain supplied/paid-base alternatives and quote any paid base first. Show the
actual panorama to the creator — using the host's native 360° preview where
supported, plus flat preview and perspective/seam crops as evidence (never
claim a flat picture is a 360° inspection). Wait for explicit layout acceptance
and freeze the exact file, dimensions, prompt, and SHA-256. In a model
comparison, every route starts from that exact frozen file.

**Step 2 — Select API, quote cost and native resolution, then enhance:**
For explicitly requested paid work after base acceptance, consider Nano Banana Pro (tested baseline), Nano Banana 2.1
(lower-cost comparison candidate; static review passed with limits, owner
headset review pending so it is not yet the default), and GPT Image 2.6
Sunburst. Use configured access only.
Do not request keys, credential locations or model choices. Without access,
deliver the approved base when suitable and flag any unmet resolution target. Never expose credentials.

Read [models, per-View costs, bulk discounts and the quote contract](models-and-cost.md)
and [native resolution](resolution.md) before promising output size.

Present the full stage plan `N_paid = B + G + F + R + E` (for a frozen
low-resolution base, `B=0, G=1, F=6, R=0..2, E=0` means 7..9 outputs per model;
the accepted probe counts as one of the six `F`). Separate known output costs,
unknown/actual input or thinking tokens, actual spent cost, and reserve; do not
guess overhead tokens, multiply one stage's unit price across all requests, or
promise 12K. For Nano Banana Pro and 2.1, explicitly offer Standard versus
discounted Batch (noting estimated savings, up-to-24-hour latency, and
sequential stage dependencies); for GPT, offer Batch only after confirming
exact model/account/endpoint eligibility. Never assume six parallel standard
requests receive a Batch discount.

Before **each** paid generation/edit submission, quote the concrete itemized
request list and wait for explicit approval. A declared Batch job can be
approved as one exact list; later stages, retries, repairs, changed
size/quality/model, and unknown-status replacements require fresh approval.
Choosing a model, supplying a key, or discussing an overall budget is not
approval to generate. An explicit creator authorization for a declared full
plan under a combined cap overrides repeated per-image approval strictly within
that listed scope; record it, keep one shared cost ledger across parallel
agents, and stop at the stated attempt/cost boundary. Free local preparation and
read-only pricing checks can continue while waiting.

## 1. Generate the world before the detail

Example creator brief: a deliberately classic Maldives beach. Ask for:

> A photorealistic full 360 by 180 degree equirectangular environment panorama,
> exactly 2:1, from one stationary eye-height viewpoint on a Maldives island
> beach. A level sea horizon, turquoise lagoon, pale sand and palms behind and
> beside the viewpoint. Clear tropical daylight with a consistent sun direction.
> The image center is the initial forward view toward the lagoon. The left and
> right image edges are the same direction and must continue seamlessly.
> Include the entire sky at the top and ground under the camera at the bottom,
> with correct spherical pole distortion. No panorama collage, repeated views,
> text, watermark, border, foreground people or camera equipment.

This is an invented place, not a faithful representation of a named resort.
Review a perspective audit immediately. A wide beach photo, even if cropped to
2:1, is not a full sphere. Do not stretch a non-2:1 output to conceal the failure;
ask for a corrected sphere. The CLI rejects non-2:1 sources.

### Write a prompt for a View that surrounds a Room

The Room supplies the floor, windows, roof and furniture. The View supplies the
world outside. In each prompt:

- Ask for the full 360×180° equirectangular panorama at 2:1. Make each prompt
  complete on its own, without "same as above".
- Keep the space around the camera free of interiors, window frames, decks,
  railings, furniture and nearby lamps. Write "no nearby buildings" for a town,
  not "no buildings", and give distances. Do not ask for an empty circular
  clearing. Natural ground reads better.
- Keep trunks, rocks and foliage from crowding the camera. Put the main
  attraction at eye level or slightly below, with a detailed middle distance
  and real depth behind it. Side and rear views must hold up too, without
  repeating the main subject.
- Choose one time of day and one light direction. Make separate prompts for
  day and night. Keep dark scenes readable in layers.
- Leave out people, animals, traffic, boats, falling petals and large particles
  near the camera. Frozen movement is obvious.
- With a lake, river or sea, say where the waterline goes. For example: "The
  camera floats about two meters above calm water. The distant waterline and
  the foot of the far shore lie on the horizontal midline or just below it."
  Then measure it against the
  [waterline rule](water-and-shore.md#1-painted-waterline-rule-required-for-all-water-views).
  A prompt does not prove the result.

## 2. Restore ambiguous regions once, with global context

For a low-resolution AI base, first perform a native approximately 4K-wide
whole-panorama API restoration; do not continue if the returned image is still
1774×887 or similarly undersized. Separate deciding
what the objects are from preserving them at higher density. Enhancing six
blurry faces independently tends to preserve blur or invent incompatible objects.

> Restore this full-sphere equirectangular panorama into a sharp photograph.
> Resolve smeared fine structure with plausible detail continuous with its
> surroundings. Preserve the exact layout, object positions, perspective,
> horizon, exposure, colors and light direction. Keep smooth sky smooth.
> Preserve the 2:1 spherical projection and continuous left/right wrap.
> No added objects, grain, text, borders or watermark.

Use this only on AI content or with explicit permission for reconstruction.
For real photographic coverage, keep the original pixels and document any
reconstruction separately; this initial public workflow does not implement
photo-to-invented-world capture fitting.

Put a broken wrap in the center before a targeted edit:

```sh
python3 tools/skybox/skybox.py roll source.png rolled.png --degrees 180
# Edit rolled.png. Repair only the center join, preserving the rest of the sphere.
python3 tools/skybox/skybox.py roll rolled-repaired.png restored.png --degrees -180
```

Inspect both the repaired center and the edit output’s outer edges before accepting
it. A model can repair one seam while creating a new one at its own frame edges;
unrolling moves that new discontinuity to the panorama center. Rolling alone
does not make a generated image seamless.

A smooth exposure mismatch may need gentle local tone correction. A duplicated
palm, shifted shoreline or broken cloud needs a content repair; blurring the
join just turns it into a soft vertical band. Reject large layout drift before
proceeding. Fidelity measurements are diagnostic, especially when a successful
repair is supposed to differ from a defective source.

For an inspected small exposure line in an open-sky wrap, use the local
two-pass helper before buying another content edit:

```sh
python3 tools/skybox/sky_wrap_tone.py restored.png wrap-toned.png wrap-mask.png
```

It samples immediately beside the wrap, cancels the row-local RGB step with
a cosine ramp, then applies horizontal-only residual smoothing only where
the nearby sky is smooth. Every pixel-scale parameter scales with ERP width.
The default mask fades out before the horizon and keeps the lower sphere
unchanged. Inspect both sides of the feather and cloud edges; this does not
repair a shifted cloud, sharpness mismatch or a broad regional color change.
Do not sample distant sky regions to infer a local step: that can overcorrect
an already continuous seam.

### Nano Banana Pro and 2.1: full-panorama aspect context

The documented 4K ratios include 21:9, but not exact 2:1. For the G whole-
panorama restoration, use cyclic padding rather than guessing what an omitted
aspect-ratio field will return:

```sh
python3 tools/skybox/erp_context.py pad source.png g-input.png --metadata g-context.json
# Quote/approve one selected Nano Banana model edit: explicit 21:9, imageSize 4K.
# Keep g-raw.png. Pro used Standard G / Batch F6; the 2.1 trial used all Standard.
python3 tools/skybox/erp_context.py unpad g-raw.png restored.png --metadata g-context.json
```

The tool rolls half a turn, wraps side context to 21:9, then crops the returned
image by recorded input fractions and reverses the roll. Google documents
6336×2688 for a 4K 21:9 output, whose ratio differs slightly from exact 21:9.
The tool records that mismatch and permits at most 2% projection-aspect
correction to exact 2:1, downsampling only. Larger drift is rejected. Preserve
both the raw and derived outputs. This deterministic transform does not alter
the frozen original and does not establish seam quality; inspect both seam
families afterward. [Google's ratio reference](https://ai.google.dev/gemini-api/docs/image-generation#aspect_ratios_and_image_size)
explains native sizes. Square F face edits remain explicit 1:1 at 4K.

## 3. Pixel density and splitting

Choose the output size from the model's actual returned face dimensions and
[the native sampling calculation](resolution.md). Six 2880²/102° faces give
about 7.3K-wide conservative ERP sampling; six 4096² faces about 10.4K. The
common 4-core-width convention is about 9.3K/13.3K respectively, but it
oversamples the face center. None of these numbers proves resolved detail.
Six faces still cover the sphere; a higher target needs a separately quoted
higher-density generation strategy.

A 1,774-wide panorama provides only about 443 columns over 90°. Asking a
preservation model for a single 7–8× leap often preserves the original blur.
A coherent restored panorama around 4K wide is required to reduce that leap. Always record
actual model output dimensions: requesting 4K or writing “12K” does not produce
that many independent samples.

Project the G image at a source-sized working grid, rather than enlarging
inputs to the model's desired output size. A useful inherited working rule is
core-size ≈ restored ERP width / 4:

```sh
# For a 3840-wide G image: 960 core, 1186 stored face pixels.
python3 tools/skybox/skybox.py split restored.png faces --core-size 960 --overlap 6
# For a 5376-wide G image, use --core-size 1344 (1660 stored pixels).
```

The model then generates each face at its requested native output size
(2880-square GPT / 4096-square Nano Banana in this comparison). Projecting an
already enlarged 2880/4096 input adds no information and may waste input tokens.
The model must preserve the full 102° input framing; retain the original
metadata when its output pixel size changes.

The six files are px, nx, py, ny, pz, nz. Each sees 90° + 6° per side = 102°,
subject to subpixel rounding. Keep the full frame and context for every edit;
do not trim margins or zoom. nz is forward, pz centers the ERP wrap, py/ny
look up/down. Native merge maps each raw model output through that same FOV.
The input core size is not the final panorama resolution.

Enhance one detailed face at a time using it as the edit target:

> Enhance the supplied perspective image with resolved photographic fine
> detail. Keep every object, edge, silhouette, shadow, color, exposure and
> perspective in precisely the same place. Preserve the full square frame,
> including all overlap margins. Do not zoom, crop, add or remove objects.
> Keep smooth sky and gradients smooth, without grain or invented stars.

Do not describe scene content again: words can override what is actually in
the face. Inspect palms, shorelines, buildings and horizon against the input.
A featureless sky face can remain the deterministic source projection. This
preserves its smoothness; its file size is not evidence of new detail.

To decide whether a face is featureless, convert it to luma, blur it with
σ = 1 px and take the standard deviation. Below about 5 on a 0–255 scale, keep
the source projection. Asking an image model to add fine detail to an almost
empty dark sky has returned gravel.

Keep originals in `faces/`; put accepted edited faces and a copy of its metadata
in `enhanced/`. Every face with meaningful detail must be enhanced: vegetation,
sea, clouds and sand are not featureless. Do not copy four detailed faces through
as the Maldives trial did. A truly featureless sky face may remain a source
projection; retain the reason for that exception. Square outputs at different sizes can be
directly sampled by native merge, with actual sizes recorded. Do not enlarge them first.
A nonsquare result or changed framing needs correction, not an automatic resize.
Do not stretch or globally standardize contrast to hide structural disagreement.

### Reject undersized face outputs

A 1024–1254 square output is insufficient for this whole-face route. Stop and
correct the API size/settings or provider. `--normalize-faces` records a
resample; it does not certify or recover detail. Verify each face against its
native input, not against an already enlarged copy. Default to native 4K faces
with the tested provider. A smaller high-resolution API route, such as the
2880-square OpenAI configuration above, requires its own baseline comparison
and explicit dimension record before it can be considered equivalent.

`tools/skybox/tiles.py` remains available as an experimental local split/join
utility. The trial's single detail patch changed foliage silhouettes and made
a sharp rectangle against its neighbors. Its correct deterministic roundtrip
does not establish successful generative integration. The unvalidated 80–96
small-patch route is not a recommended replacement for high-resolution faces.

## 4. Merge with a narrow transition (or two-band frequency split)

```sh
python3 tools/skybox/skybox.py merge enhanced panorama.jpg --native-resolution --blend 0.25
python3 tools/skybox/skybox.py audit panorama.jpg review
```

Only run this final export after every required face has passed its native
resolution, fidelity and adjacency checks. Native merge directly samples the
actual returned faces without pre-enlargement; record its calculated dimensions. Use lossless PNG checkpoints. The
current JPEG export uses quality 100 and 4:4:4 sampling; it preserves detail
already present but cannot create detail. On the failed low-resolution trial
it produced a roughly 43 MiB file without corresponding image quality. Do not
export an oversized final as a workaround for missing native detail. Narrow blending uses 0.25° on either side of the geometric boundary:
0.5° total: W×0.5/360 ERP pixels at the equator, roughly 10 pixels at
7.3K width or 14.5 at 10.4K. The 6° input context
and the 0.25° blend solve different problems. A broad cross-fade between
inconsistent faces makes double palm trunks and ghost shorelines. A narrow
join keeps detail, but it cannot align objects that the model moved.

### Detail-only enhancement & two-band frequency-split merge

When enhancing an already well-toned high-resolution panorama (rather than
re-imagining low-res scenery) and preserving exact cross-seam color continuity:

- **One prompt across all four side faces (`nz`, `px`, `pz`, `nx`)**: never mix
  different prompt wording between adjacent faces — even subtle tone/clarity
  prompt differences create visible exposure steps across cube joins. When a
  4096² PNG exceeds an API's inline payload ceiling (for example ~20 MB), send
  a quality-95 4:4:4 sRGB JPEG instead of downscaling.
- **Optical-flow registration + low-frequency lock**: register each returned
  face back onto its source face (for example dense DIS optical flow, checking
  sub-pixel median shift and high NCC), keep the source's low-frequency tones
  and lighting above ~20–50 px, and take only finer high-frequency structure
  from the enhanced face.
- **Two-band merge**: run `skybox.py merge` twice — once with a wide angular
  blend (e.g. `--blend 1.0`) for the smooth low-frequency band and once with a
  near-hard join (e.g. `--blend 0.03`) for the high-frequency detail band — then
  recombine low + high. Cross-fading two uncorrelated high-frequency detail
  layers across a wide seam loses roughly 30% of crispness.
- **Avoid oversharpening & protect bright peaks**: aggressive contrast/sharpen
  passes often look harsh or crunchy inside Apple Vision Pro compared to a
  natural, shadow-safe grade. When cleaning leftover foreground/foliage smudges
  out of a far-only skybox, mask out bright sunlit snowfields and sky (`sky.mask`)
  before smoothing so distant alpine ridges stay crisp.

If a join remains broken, repair a face centered on that direction with
sufficient context, then merge and review again. A simple wrap repair belongs
at the center of a rolled panorama or the `pz` face. Preserve neighboring good
pixels. Avoid unlimited rerolls: agree on a small attempt budget, record failed
outputs, and discard a candidate if repeated content drift remains.

Lessons from wrap and seam repair:

- **Measure first and leave a clean join alone.** Divide the mean difference
  across the wrap columns by the mean difference between ordinary neighboring
  columns, in top, middle and bottom bands. Near 1 is clean. Above about 1.3
  look at a crop before spending anything. Editing a clean face has made it
  worse.
- **Do not blur the seam band before the edit.** A model told to preserve the
  picture turned that soft ramp into a hard stripe.
- **Ask for the whole image to become one scene**, with even haze, brightness
  and sharpness. "Repaint a band" left the edges of that band visible.
- **Similarity scores mean the opposite in a repair.** For enhancement, a face
  that no longer matches its input has drifted. For a repair, the input holds
  the defect, so a good fix scores lower. Averages over the whole image can
  hide a good local fix too. Use the difference image to find the changed
  spots, then judge those crops by eye.

For sky dots or noise, prefer retaining the smooth source sky or an explicitly
reviewed sky mask with a soft boundary. Do not apply a blanket blur that wipes
cloud edges, palm fronds and roof silhouettes. Masked sky replacement still requires an inspected scene-specific mask. The
[Maldives demo](https://github.com/EnterLocus/locus-support/blob/main/examples/skybox-comparison/README.md) includes its
local sky and sand recipes; they are not universal segmentation algorithms.
For an observed seam, the local patch helper projects a perspective edit
centered on that direction and reinserts it with a bounded feather:

```sh
python3 tools/skybox/seam_patch.py extract panorama.png seam-input.png camera.json --yaw 135 --fov 60 --size 1536
# Quote/approve one square API edit preserving this exact camera and full frame.
python3 tools/skybox/seam_patch.py insert panorama.png seam-edited.png camera.json repaired.png repair-mask.png
```

Yaw follows the package convention: 0 is forward/-Z, +90 is +X, and ±180
is the ERP wrap. The source hash and camera are bound in metadata. Reinsertion
keeps the original ERP dimensions and exact pixels outside the zero-alpha
mask in its PNG checkpoint. Inspect the returned edit for camera drift before
insertion, then review the content and feather boundaries; a successful
reprojection does not establish visual continuity.

## 5. Review and handoff

Inspect the audit contact sheet and full-size perspective images, then inspect
representative native-resolution crops. Check forward, behind, left, right,
zenith, nadir, all side and pole cube joins, and the wrap. Inspect horizon
level, scale, pinched poles, duplicate palms, warped structures, water and sky
tone, edge sharpness and blurry near-ground patches. Metrics help locate
trouble; high-frequency noise can improve a sharpness score without adding
useful detail. A seamless resized source can still look blurry.

Record source and output hashes, prompt for every call, actual returned sizes,
which faces were generated versus copied, normalization factors, rejected
attempts, repairs and remaining findings. Report separately: output dimensions,
resolved detail, spherical continuity, Locus import, physical headset appearance.
An independent reviewer should inspect the files and collect its own crops.

Deliver only a visually accepted `panorama.jpg` as a standalone static View image. In Locus, use Places
→ Import → Import a View, select Files, open the panorama, and inspect the exact
result on Apple Vision Pro. Locus derives its preview and lighting images on
import. The existing [Make a View tutorial](https://enterlocus.com/make-a-view/)
and [complete Package v2 guide](https://enterlocus.com/reference/locusplace-format/)
cover app import and optional reusable packaging with provenance and stable IDs.
Use the actual installed target version when validating a package. Do not
bundle credentials, Python, prompts or tool code as runtime extensions.

A beach skybox contains painted water. This workflow provides no water surface,
wave animation, shore geometry, depth or parallax. Midground, celestial Views,
computed water, beach geometry and procedural sky are future layers with
separate authoring and acceptance requirements.

## Correction after the Maldives trial

The previous public version weakened the established method in material ways:

| Stage | Established high-resolution method | Failed trial / earlier public default |
| --- | --- | --- |
| Whole restoration | Native roughly 4K panorama before face work | 1774×887 in and out |
| Detailed faces | Native high-resolution edits for all detailed directions | Two 1254-square edits, four copied faces |
| Density | Detail reconstructed before final grid normalization | 3.03× face enlargement and much larger base enlargement |
| Repairs | Wrap and smooth-sky correction at restoration and final stages | Public tools provide projection/audit, not automatic wrap/sky repair |
| Fidelity | Layout/detail gates, neighboring faces and accepted baseline comparison | Diagnostic NCC did not prevent visible density and structure discontinuities |
| Delivery | Reject failed assets before final delivery | Oversized failed sample delivered for trial |

The public projection utilities are not a complete port of the internal
restoration, sky-frequency cleanup, row-local wrap correction or provider
runners. This guide requires those repairs as needed, using a reviewed image
edit/mask or suitable equivalent implementation, and never treats a successful
merge command as proof they happened. A rotated broken wrap is still broken
until its repaired center and new image edges both pass visual inspection.

This correction restores the high-resolution API prerequisite and complete
face/repair acceptance requirements. It does not claim a new accepted scene or
blanket-equivalent replacement model. The new same-base comparison records
actual returned sizes, repairs, costs and residual limitations in the
[demo](https://github.com/EnterLocus/locus-support/blob/main/examples/skybox-comparison/README.md). The failed built-in trial
and its original findings remain
in the [verification record](https://github.com/EnterLocus/locus-support/blob/main/docs/verification/build-a-view-skybox-20261112.md).
