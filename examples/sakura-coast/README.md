# Sakura Coast + Sakura Express · technical preview

Build a slower train ride from two independent Locus Package v2 examples.
Keep the carriage stationary. Move the coast. The exercise creates a third
file, a new View with an 80-second default lap. It leaves the Room, the
original View and any installed content untouched.

[Illustrated tutorial](https://enterlocus.com/sakura-coast/) ·
[Example manifest](https://enterlocus.com/data/place-examples.json) ·
[Example license](https://enterlocus.com/asset-rights/#example-license)

## 1. Get the exact pair

Use macOS with Git, curl, Python 3.12 and Xcode's USD tools. Start in a fresh
directory. Run the shell blocks in order in the same Bash session. If you
already have a current [locus-support checkout](https://github.com/EnterLocus/locus-support),
or the `toolkit` folder that `get_workspace` in Locus Studio names, start at its
root and skip the clone and first cd. Stop on any failed check.

```bash
set -euo pipefail
git clone --depth 1 https://github.com/EnterLocus/locus-support.git
cd locus-support
command -v usdchecker
command -v usdcat
work=$(mktemp -d)
echo "Work directory: $work"
python3 -m venv "$work/venv"
source "$work/venv/bin/activate"
python3 -m pip install jsonschema usd-core

base=https://media.enterlocus.net/examples
view=destination.sakura-coast-1.0.4.locusplace
room=space.sakura-express-1.0.6.locusplace
(
  cd "$work"
  curl -fLsS "$base/destination.sakura-coast/$view" -o "$view"
  curl -fLsS "$base/space.sakura-express/$room" -o "$room"
  shasum -a 256 -c - <<EOF_SHA
33acf272c3a12cc378595292bd242aacbab2895fed82b98a6e5b075922af2393  $view
3ea0a708082bff595cc7d23d6655ea1d9055ca37763985a2cae0f3f28ca682d4  $room
EOF_SHA
)
for file in "$view" "$room"; do
  python3 tools/validate_locusplace.py --current-app-version 2.0.0 "$work/$file"
done
```

Both packages require Locus 2.0.0 or later. To try the originals, save both
archives intact. In Places → Import, choose Import a View → Files for Sakura
Coast and Import a Room → Files for Sakura Express. Select both in Virtual
Space. No Scene package is required.

## 2. Inspect the route and make a slower View

The [schema](https://enterlocus.com/schemas/view-ambient-animations-v1.schema.json)
validates the `ambientAnimations` array in `destination.json`. The full validator
also checks the package envelope, assets and version gates. The USD checks
below test the transform and seam separately.

```bash
python3 - "$work" "$view" "$room" <<'PY'
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import jsonschema
from pxr import Gf, Usd, UsdGeom

work = Path(sys.argv[1])
for folder, filename in zip(("view", "room"), sys.argv[2:]):
    with ZipFile(work / filename) as package:
        package.extractall(work / folder)

car = work / "room/catalog/spaces/space.sakura-express"
room = Usd.Stage.Open(str(car / "car.usdz"))
assert not any(a.GetNumTimeSamples() for p in room.Traverse() for a in p.GetAttributes())

root = work / "view"
old = root / "catalog/destinations/destination.sakura-coast"
view = json.loads((old / "destination.json").read_text())
schema = json.loads(Path("schemas/view-ambient-animations-v1.schema.json").read_text())
jsonschema.validate(view["ambientAnimations"], schema)
journey, = view["ambientAnimations"]
assert journey["id"] == "travel" and journey["defaultSpeed"] == 1
stage = Usd.Stage.Open(str(old / view["midground"]["path"]))
travel, = [p for p in stage.Traverse() if p.GetName() == journey["entityName"]]
end = stage.GetEndTimeCode()
assert stage.GetStartTimeCode() == 0 and end / stage.GetTimeCodesPerSecond() == 60
assert UsdGeom.GetStageMetersPerUnit(stage) == 1

def position(name, time):
    prim = travel.GetChild(name)
    assert prim and prim.GetChildren()
    return UsdGeom.XformCache(time).GetLocalToWorldTransform(prim).ExtractTranslation()

origin = position("Strip", 0)
for fraction in (0.25, 0.5, 0.75, 1):
    delta = position("Strip", end * fraction) - origin
    assert Gf.IsClose(delta, Gf.Vec3d(-720 * fraction, 0, 0), 1e-6)
for left, right in (("Before", "Strip"), ("Strip", "After")):
    assert Gf.IsClose(position(left, 0), position(right, end), 1e-6)

new_id = "destination.coastal-study"
new = old.rename(old.with_name(new_id))
view.update(id=new_id, title="Coastal Study")
journey["defaultSpeed"] = 0.75
jsonschema.validate(view["ambientAnimations"], schema)
manifest = json.loads((root / "locusplace.json").read_text())
manifest.update(packageID=new_id, contentVersion="1.0.0")
manifest["contents"]["destinationIDs"] = [new_id]
for field in ("contentHash", "files"):
    manifest.pop(field, None)
credit = json.loads((new / "provenance.json").read_text())
credit["modificationNotes"] += " Local study with a slower default Journey."
for path, data in ((root / "locusplace.json", manifest), (new / "destination.json", view),
                   (new / "provenance.json", credit)):
    path.write_text(json.dumps(data, indent=2) + "\n")
print("Static Room, 720 m in 60 s, matching transforms at both seams. New default: 80 s.")
PY
python3 tools/pack_locusplace.py --current-app-version 2.0.0 "$work/view" "$work/Coastal-Study.locusplace"
python3 tools/validate_locusplace.py --current-app-version 2.0.0 "$work/Coastal-Study.locusplace"
```

## 3. Verify the result

Import `Coastal-Study.locusplace` as a new View and pair it with Sakura Express.
Choose Sea Window, look left and follow a landmark through two passes.
The source clip still lasts 60 seconds. At 0.75×, 720 m ÷ 9 m/s gives 80
seconds per lap. Check the active Journey speed if you see a different period.
The original range of 0.5–1.5× gives 120–40 seconds per lap.

Check for a visible jump across the seam. Matching transforms alone cannot
prove texture continuity. Try Tea Table facing the other way. The sea should
stay on the same side of the carriage. The two seat directions use opposite
yaw values while `space.json` keeps `viewForwardYawRadians` at zero.

Animated View and Reduce Motion can stop the scenery. Keep these preferences
under the viewer's control. The Room's synthesized rail sound has an independent
loop and gain. Stop if uncomfortable. Headset comfort, frame rate and actual
device playback require separate checks. Report which checks you ran, the
output path and its SHA-256. Do not claim a device pass from package checks.

## 4. Build your own route

Use the [USD skeleton and manifest fragment](https://enterlocus.com/reference/locusplace-format/#straight-line-travel-with-a-stationary-room).
The sample adds an Anchor above Travel. Keep a single moving parent and a
static panorama. In this model +X points forward and −Z points toward the
sea. Give nearby trees real distance from the track. Trunks and main branches
use meshes, with crossed transparent planes for blossoms. All depths move at
the same linear speed. Near objects cross more of your field of view each second.

- For length L and speed v, translate Travel by −L along X over L/v seconds.
  At 24 time codes per second, 60 seconds ends at 1440. Use linear translation.
- Author one Strip and reference it at −L and +L. Make rails, sleepers, ground
  height and texture phase repeat exactly. Check both ends at oblique angles.
  All sections are resident. Larger routes need a separate memory budget.
- Bind `midground.path` to the USDZ and `entityName` to Travel. Match
  `animationName` to the clip your importer exposes. This sample uses
  `default subtree animation`. Keep both interval ranges at [0, 0] for
  continuous playback. `travel` is an animation ID. Adding a top-level
  `travel` object or a per-layer velocity will not drive playback.
- For another project choose unique IDs, replace the sample artwork and audio
  with your own, and record accurate provenance. Keep this exercise local and
  link to the tutorial when sharing the original examples.
