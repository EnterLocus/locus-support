"""Exercise the personal catalog as a user would, including the public CLI."""
import hashlib
import io
import zipfile
import runpy
import http.client
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.parse

ROOT = Path(__file__).resolve().parents[1]
TOOL = Path(os.getenv("LOCUS_CATALOG_TEST_TOOL", ROOT / "tools/locus_catalog.py"))


class PersonalCatalogTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.folder = self.home / "Places"
        self.folder.mkdir()
        examples = self.home / "examples"
        subprocess.run([sys.executable, ROOT / "examples/locusplace/build_examples.py",
                        examples], check=True, stdout=subprocess.DEVNULL)
        for kind in ("room", "view"):
            shutil.copyfile(examples / f"{kind}-only.locusplace", self.folder / f"{kind}.locusplace")
        self.command = [sys.executable, TOOL, self.folder]
        self.env = dict(os.environ, HOME=str(self.home))

    def launch(self, *args):
        proc = subprocess.Popen(self.command + ["--bind", "127.0.0.1", "--port", "0", *args],
                                env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                text=True)
        def stop():
            if proc.poll() is None:
                proc.send_signal(signal.SIGINT)
            proc.communicate(timeout=8)
        self.addCleanup(stop)
        self.stop = stop
        for _ in range(3):
            line = proc.stdout.readline()
            if not line:
                self.fail(proc.stderr.read())
        url = urllib.parse.urlsplit(line.strip())
        self.port = url.port
        if url.fragment:
            self.pin = proc.stdout.readline().strip().split()[-1]
            return url.fragment.split("=")[1]
        return None

    def request(self, path="catalog.json", token=None, status=200, pin=None, localized=False, scenes=False, dates=False):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            headers = {"Authorization": "Bearer " + token} if token else {}
            if dates:
                headers["X-Locus-Catalog-Listing-Dates"] = "1"
            if scenes:
                headers["X-Locus-Catalog-Scenes"] = str(int(scenes))
            if localized:
                headers["X-Locus-Catalog-Localizations"] = "1"
            conn.request("POST" if pin else "GET", "/" + path,
                         body=json.dumps({"pin": pin}) if pin else None, headers=headers)
            response = conn.getresponse()
            self.assertEqual(response.status, status)
            return response.read()
        finally:
            conn.close()

    def test_scene_sidecar_and_capability_negotiation(self):
        sidecar = self.folder / "scenes.json"
        data = {"scenes": [{"id": "morning", "title": "Morning", "viewID": "destination.example-view"}],
                "boxes": [{"id": "day", "title": "Day", "allowPreview": True,
                           "arrivals": [{"officialSceneID": "morning"}]}]}
        sidecar.write_text(json.dumps(data))
        token = self.launch()
        for localized in (True, False):
            old = json.loads(self.request(token=token, localized=localized))
            self.assertEqual(set(old), {"format", "name", "items"})
        current = json.loads(self.request(token=token, scenes=True))
        self.assertEqual(current["scenes"], data["scenes"])
        self.assertEqual(current["boxes"], data["boxes"])
        data["boxes"][0]["allowPreview"] = False
        sidecar.write_text(json.dumps(data))
        for _ in range(25):
            if json.loads(self.request(token=token, scenes=True))["boxes"] == data["boxes"]:
                break
            time.sleep(0.2)
        else:
            self.fail("Sidecar-only change did not refresh")

    def test_listing_dates_negotiation_and_sidecar_removal(self):
        sidecar = self.folder / "listings.json"
        fields = dict(addedAt="2026-01-02", updatedAt="2026-06-01T12:00:00Z")
        sidecar.write_text(json.dumps({"place.example-view-only": fields}))
        token = self.launch()

        def view(**headers):
            data = json.loads(self.request(token=token, **headers))
            return next(i for i in data["items"] if i["kind"] == "view")

        for version in (0, 1, 2):
            self.assertNotIn("addedAt", view(scenes=version))
        self.assertEqual(view(scenes=2, dates=True), dict(view(scenes=2), **fields))
        exported = self.home / "dated"
        subprocess.run(self.command + ["--export", exported], env=self.env, capture_output=True, check=True)
        items = json.loads((exported / "catalog.json").read_bytes())["items"]
        self.assertEqual(next(i for i in items if i["kind"] == "view"), view(scenes=2, dates=True))
        sidecar.write_text(json.dumps({"place.example-view-only": {"addedAt": "2026-02-30"}}))
        bad = subprocess.run(self.command + ["--export", self.home / "bad"], env=self.env, capture_output=True)
        self.assertNotEqual(bad.returncode, 0)
        sidecar.unlink()
        for _ in range(25):
            if "updatedAt" not in view(scenes=2, dates=True):
                break
            time.sleep(0.2)
        else:
            self.fail("Stale listing dates after sidecar removal")

    def test_media_negotiation_and_integrity(self):
        image = b"test wire bytes"
        sha = hashlib.sha256(image).hexdigest()
        path = "extensions/locus.places.scenes.v1/garden-" + sha + ".jpg"
        source = self.folder / path
        source.parent.mkdir(parents=True)
        source.write_bytes(image)
        data = dict(scenes=[dict(id="garden", viewID="destination.example-view",
                                 thumbnail=dict(path=path, byteCount=len(image), sha256=sha))],
                    sceneSeries=[dict(id="set", title="Set", members=["garden"])],
                    boxes=[dict(id="mix", title="Mix", pool={"viewIDs": ["destination.example-view"]})])
        (self.folder / "scenes.json").write_text(json.dumps(data))
        token = self.launch()
        old = json.loads(self.request(token=token, scenes=1))
        self.assertNotIn("sceneAssets", old)
        self.assertNotIn("thumbnail", old["scenes"][0])
        self.assertEqual(old["boxes"], [])
        rich = json.loads(self.request(token=token, scenes=2))
        self.assertEqual(rich["sceneSeries"], data["sceneSeries"])
        self.assertEqual(rich["boxes"], data["boxes"])
        media = rich["sceneAssets"]
        self.request(media["path"], status=401)
        archive = self.request(media["path"], token)
        self.assertEqual(hashlib.sha256(archive).hexdigest(), media["sha256"])
        with zipfile.ZipFile(io.BytesIO(archive)) as bundle:
            self.assertEqual(bundle.read(path), image)
        legacy = self.home / "legacy"
        subprocess.run(self.command + ["--export", legacy, "--legacy-index"], env=self.env,
                       check=True, capture_output=True)
        self.assertFalse(list((legacy / "objects").glob("*.zip")))
        source.write_bytes(b"wrong")
        failure = subprocess.run(self.command + ["--export", self.home / "bad"],
                                 env=self.env, capture_output=True)
        self.assertNotEqual(failure.returncode, 0)
        self.assertFalse((self.home / "bad").exists())

    def test_access_pair_restart_rotate(self):
        token = self.launch()
        self.request(status=401)
        self.request(token="wrong", status=401)
        index = json.loads(self.request(token=token))
        self.assertEqual(index["format"], "locus.external.v1")
        self.assertEqual([i["kind"] for i in index["items"]], ["room", "view"])
        for item in index["items"]:
            for field in ("archive", "thumbnail"):
                if field not in item:
                    continue
                ref = item[field]
                self.request(ref["path"], status=401)
                data = self.request(ref["path"], token)
                self.assertEqual(hashlib.sha256(data).hexdigest(), ref["sha256"])
                self.assertEqual(len(data), ref["byteCount"])
        self.request("../server.json", token, 404)
        paired = json.loads(self.request("pair", pin=self.pin))["token"]
        self.request("pair", pin=self.pin, status=403)
        self.stop()
        self.assertEqual(self.launch(), token)
        self.request(token=paired)
        self.stop()
        current = self.launch("--rotate-token")
        self.request(token=token, status=401)
        self.request(token=paired, status=401)
        self.request(token=current)

    def test_localized_archive_projection_and_legacy_clients(self):
        examples = runpy.run_path(str(ROOT / "examples/locusplace/build_examples.py"))
        payload = examples["destination_payload"]()
        path = "catalog/destinations/destination.example-view/destination.json"
        metadata = json.loads(payload[path])
        translations = {"zh-Hans": {"title": "秋日", "caption": "山丘", "searchTerms": ["树林"]}}
        metadata["localizations"] = translations
        payload[path] = examples["json_bytes"](metadata)
        source = self.folder / "view.locusplace"
        source.unlink()
        examples["build_archive"](source, package_id="place.example-view-only",
                                  destination_ids=["destination.example-view"], space_ids=[],
                                  experience_ids=[], payload=payload)
        token = self.launch()
        self.request(status=401, localized=True)
        legacy = json.loads(self.request(token=token))
        translated = json.loads(self.request(token=token, localized=True))
        view = next(v for v in translated["items"] if v["kind"] == "view")
        self.assertEqual(view["localizations"], translations)
        self.assertEqual(self.request(view["archive"]["path"], token), source.read_bytes())
        for flag, expected in [([], translated), (["--legacy-index"], legacy)]:
            dest = self.home / ("legacy" if flag else "localized")
            subprocess.run(self.command + flag + ["--export", dest], env=self.env,
                           check=True, stdout=subprocess.DEVNULL)
            self.assertEqual(json.loads((dest / "catalog.json").read_bytes()), expected)
        del view["localizations"]
        self.assertEqual(translated, legacy)

    def test_public_live_refresh(self):
        self.assertIsNone(self.launch("--public"))
        before = json.loads(self.request())
        view = self.folder / "view.locusplace"
        view.write_bytes(b"incomplete")
        time.sleep(2.5)
        self.assertEqual(json.loads(self.request()), before)
        self.request(before["items"][1]["archive"]["path"])
        view.unlink()
        for _ in range(30):
            if len(json.loads(self.request())["items"]) == 1:
                return
            time.sleep(0.2)
        self.fail("No refresh")

    def test_target_app_version_for_export_and_serve(self):
        dest = self.home / "export"
        for version in ("invalid", "0.9.0"):
            result = subprocess.run(self.command + ["--app-version", version, "--export", dest],
                                    capture_output=True, text=True, env=self.env)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(dest.exists())
        token = self.launch("--app-version", "2.0.2")
        index = json.loads(self.request(token=token))
        self.assertEqual(len(index["items"]), 2)
        self.assertTrue(all(item["minimumAppVersion"] != "2.0.2" for item in index["items"]))

    def test_static_export_and_invalid_sources(self):
        dest = self.home / "export"
        command = self.command + ["--export", dest]
        duplicate = self.folder / "duplicate.locusplace"
        shutil.copyfile(self.folder / "room.locusplace", duplicate)
        for message in ("duplicate packageID", "ordinary"):
            result = subprocess.run(command, env=self.env, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(message, result.stderr)
            self.assertFalse(dest.exists())
            duplicate.unlink()
            duplicate.symlink_to(self.home / "examples/room-only.locusplace")
        duplicate.unlink()
        subprocess.run(command, env=self.env, check=True, stdout=subprocess.DEVNULL)
        index = json.loads((dest / "catalog.json").read_bytes())
        self.assertEqual(len(index["items"]), 2)
        self.assertEqual({p.name for p in dest.iterdir()}, {"objects", "catalog.json"})
        self.assertFalse((self.home / ".locus-catalog").exists())
