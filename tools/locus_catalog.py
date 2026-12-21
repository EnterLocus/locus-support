#!/usr/bin/env python3
"""Serve a private personal catalog on a trusted LAN or export a static directory."""
from __future__ import annotations

import argparse
import datetime
import fcntl
import hashlib
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import stat
import sys
import tempfile
import threading
import unicodedata
import zipfile

import locus_preview as preview
import validate_locusplace

FORMAT = "locus.external.v1"
INDEX = "catalog.json"
SCENES_HEADER = "X-Locus-Catalog-Scenes"
SCENES = "scenes.json"
LISTINGS = "listings.json"
DATES_HEADER = "X-Locus-Catalog-Listing-Dates"
LOCALIZATIONS_HEADER = "X-Locus-Catalog-Localizations"
MAX_ITEMS = 4096
MAX_INDEX = 4 * 1024 * 1024
MAX_THUMB = 8 * 1024 * 1024


def valid_label(value, limit):
    return (value.strip() and len(value.encode()) <= limit and
            all(unicodedata.category(c) not in ("Cc", "Cf") for c in value))


def fingerprint(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError(f"{path.name}: expected an ordinary, unlinked archive")
    if info.st_size > validate_locusplace.ARCHIVE_BYTES:
        raise ValueError(f"{path.name}: archive too large")
    return info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def scan(folder):
    files = {p: fingerprint(p) for p in sorted(folder.iterdir())
             if p.suffix.lower() == ".locusplace" and not p.name.startswith(".")}
    if len(files) > MAX_ITEMS:
        raise ValueError("Too many packages")
    if (folder / LISTINGS).exists() or (folder / LISTINGS).is_symlink():
        files[folder / LISTINGS] = fingerprint(folder / LISTINGS)
    if (folder / SCENES).exists() or (folder / SCENES).is_symlink():
        files[folder / SCENES] = fingerprint(folder / SCENES)
        for name in scene_files(read_scenes(folder / SCENES)):
            source = local_media(folder, name)
            files[source] = fingerprint(source)
    return files


def object_info(path, digest):
    return dict(path="objects/" + path.name, sha256=digest, byteCount=path.stat().st_size)


def add_preview_localizations(item, metadata):
    # Project only display/search fields. Resource labels belong to the installed package.
    translations = {}
    for tag, fields in (metadata.get("localizations") or {}).items():
        projected = {key: fields[key] for key in ("title", "caption", "libraryCaption", "searchTerms")
                     if key in fields}
        if projected:
            translations[tag] = projected
    if translations:
        item["localizations"] = translations


def inline_index(index):
    """Previous clients can display only Scenes without auxiliary resources."""
    result = localized_index(index)
    if "scenes" in index:
        result["scenes"] = [
            {key: value for key, value in scene.items() if key != "thumbnail"}
            for scene in index["scenes"]
            if "decorLights" not in scene and "droneShow" not in scene
            and "soundtrack" not in scene.get("fireworks", {})
            and "roomMusicOverride" not in scene.get("overrides", {})
        ]
    if "boxes" in index:
        result["boxes"] = [box for box in index["boxes"] if "pool" not in box]
    return result


MAX_MEDIA = 128 * 1024 * 1024


def scene_files(index):
    refs = {}

    def add(ref, path_field="path", sha_field="sha256", size_field="byteCount"):
        if ref is None:
            return
        if not isinstance(ref, dict):
            raise ValueError("Invalid Scene file")
        path, sha, size = ref.get(path_field), ref.get(sha_field), ref.get(size_field)
        if (not isinstance(path, str) or not isinstance(sha, str)
                or not validate_locusplace.canonical_sha256(sha)
                or type(size) is not int or not 0 < size <= 16 * 1024 * 1024
                or not re.fullmatch(r"(?:extensions/locus[.]places[.](?:scenes[.]v[12]|series[.]v1)/[A-Za-z0-9._-]+-"
                                    + sha + r"[.](?:jpg|ldec|wav|m4a|aac|mp3|caf)|drone-shows/v1/"
                                    + sha + r"[.]ldsh|scene-audio/v1/" + sha + r"[.]m4a)", path)
                or refs.setdefault(path, (sha, size)) != (sha, size)):
            raise ValueError("Invalid Scene file reference")

    for scene in index.get("scenes", []):
        add(scene.get("thumbnail"))
        for key in ("decorLights", "fireworks", "droneShow", "overrides"):
            if key in scene and not isinstance(scene[key], dict):
                raise ValueError("Invalid " + key)
        add(scene.get("decorLights", {}).get("track"))
        music = scene.get("overrides", {}).get("roomMusicOverride", {})
        if not isinstance(music, dict):
            raise ValueError("Invalid Room music")
        add(music.get("audio"))
        drone = scene.get("droneShow", {})
        if "trackSHA256" in drone:
            add(drone, "trackObjectPath", "trackSHA256", "trackByteCount")
        for show in (drone, scene.get("fireworks", {})):
            add(show.get("soundtrack"), "objectPath")
    for series in index.get("sceneSeries", []) + index.get("series", []):
        add(series.get("banner"))
    if len(refs) > 1024 or sum(size for _, size in refs.values()) > MAX_MEDIA:
        raise ValueError("Scene media limit exceeded")
    return refs


def bundle_scenes(index, objects, read):
    refs = scene_files(index)
    if not refs:
        return
    # Fixed timestamps, ordering and storage make the same files produce
    # the same object even across hosts and after metadata-only edits.
    tmp = objects / "scenes.zip"
    with zipfile.ZipFile(tmp, "x") as archive:
        for path, (digest, size) in sorted(refs.items()):
            data = read(path, digest, size)
            if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
                raise ValueError("Scene asset digest or size mismatch: " + path)
            archive.writestr(zipfile.ZipInfo(path), data)
    digest = hashlib.sha256(tmp.read_bytes()).hexdigest()
    target = tmp.with_name(digest + ".zip")
    tmp.rename(target)
    index["sceneAssets"] = object_info(target, digest)


def local_media(folder, path):
    source = folder / path
    if source.resolve(strict=True) != folder.resolve() / path:
        raise ValueError("Scene media cannot use links")
    return source


def undated_index(index):
    return {**index, "items": [{k: v for k, v in item.items() if k not in ("addedAt", "updatedAt")}
                               for item in index["items"]]}


def localized_index(index):
    undated = undated_index(index)
    return {key: undated[key] for key in ("format", "name", "items")}


def legacy_index(index):
    result = localized_index(index)
    result["items"] = [{k: v for k, v in item.items() if k != "localizations"} for item in result["items"]]
    return result


def prepare_legacy_index(path):
    index = json.loads(path.read_bytes())
    path.with_name("undated.json").write_text(json.dumps(undated_index(index), ensure_ascii=False), encoding="utf-8")
    path.with_name("inline.json").write_text(json.dumps(inline_index(index), ensure_ascii=False), encoding="utf-8")
    path.with_name("localized.json").write_text(json.dumps(localized_index(index), ensure_ascii=False), encoding="utf-8")
    path.with_name("legacy.json").write_text(json.dumps(legacy_index(index), ensure_ascii=False), encoding="utf-8")


def archive_item(source, objects, app_version=preview.DEFAULT_APP_VERSION):
    # Serve only validated, immutable copies. A file may change during a large copy.
    candidate = objects / "copy.locusplace"
    with os.fdopen(os.open(source, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as src:
        if not stat.S_ISREG(os.fstat(src.fileno()).st_mode):
            raise ValueError("Expected a regular file")
        with candidate.open("xb") as dst:
            remaining = validate_locusplace.ARCHIVE_BYTES
            while True:
                chunk = src.read(min(remaining + 1, 1024 * 1024))
                if not chunk:
                    break
                remaining -= len(chunk)
                if remaining < 0:
                    raise ValueError("Archive grew beyond the size limit")
                dst.write(chunk)
    validate_locusplace.validate(candidate, app_version)
    with zipfile.ZipFile(candidate) as archive:
        manifest = json.loads(archive.read("locusplace.json"))
    contents = manifest["contents"]
    ids = contents["destinationIDs"] + contents["spaceIDs"]
    if len(ids) != 1 or contents.get("sceneIDs") or contents.get("experienceIDs"):
        raise ValueError("Expected a single Room or View")
    kind, title, thumb, _ = preview._extract_archive_metadata(candidate)
    if not valid_label(title, 1024):
        raise ValueError("Invalid display title")
    digest = preview.sha256_file(candidate)
    path = objects / (digest + ".locusplace")
    candidate.replace(path)
    item = {k: manifest[k] for k in ("packageID", "contentVersion", "minimumAppVersion")}
    item.update(kind=kind, contentID=ids[0], title=title, archive=object_info(path, digest))
    member = ("catalog/spaces/{}/space.json" if kind == "room"
              else "catalog/destinations/{}/destination.json")
    with zipfile.ZipFile(path) as archive:
        add_preview_localizations(item, json.loads(archive.read(member.format(ids[0]))))
    if thumb and len(thumb) <= MAX_THUMB and thumb.startswith((b"\xff\xd8", b"\x89PNG")):
        digest = preview.sha256_bytes(thumb)
        path = objects / (digest + (".jpg" if thumb.startswith(b"\xff") else ".png"))
        if not path.exists():
            path.write_bytes(thumb)
        item["thumbnail"] = object_info(path, digest)
    return item


def read_scenes(path):
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as stream:
        raw = stream.read(MAX_INDEX + 1)
    if len(raw) > MAX_INDEX:
        raise ValueError("Scene definitions too large")
    document = json.loads(raw.decode("utf-8"))
    if not isinstance(document, dict) or document.keys() - {"scenes", "boxes", "sceneSeries", "series"}:
        raise ValueError("Unexpected scenes.json format")
    valid = validate_locusplace.valid_identifier
    for field, limit in (("scenes", 128), ("boxes", 64), ("sceneSeries", 32), ("series", 64)):
        records = document.get(field, [])
        if (not isinstance(records, list) or len(records) > limit
                or not all(isinstance(row, dict) and valid(row.get("id"))
                           and "access" not in row for row in records)
                or len({row["id"] for row in records}) != len(records)):
            raise ValueError("Invalid " + field)
    for scene in document.get("scenes", []):
        if (not valid(scene.get("viewID")) or ("roomID" in scene and not valid(scene["roomID"]))
                or scene.get("browseVisibility", "listed") not in ("listed", "blindBoxOnly")):
            raise ValueError("Invalid scene")
    for box in document.get("boxes", []):
        pool = box.get("pool", {})
        if not isinstance(pool, dict):
            raise ValueError("Invalid pool")
        for key in ("roomIDs", "viewIDs"):
            if key in pool and (not isinstance(pool[key], list) or not 1 <= len(pool[key]) <= 64
                                or not all(valid(value) for value in pool[key])):
                raise ValueError("Invalid pool IDs")
        arrivals = box.get("arrivals", [])
        if (type(box.get("allowPreview", False)) is not bool
                or not isinstance(box.get("title"), str) or not box["title"].strip()
                or not isinstance(arrivals, list) or len(arrivals) > 64 or not arrivals and "pool" not in box):
            raise ValueError("Invalid box")
        for arrival in arrivals:
            if (not isinstance(arrival, dict)
                    or not valid(arrival.get("officialSceneID", arrival.get("viewID")))
                    or ("roomID" in arrival and not valid(arrival["roomID"]))):
                raise ValueError("Invalid arrival")
    return document


def read_listings(path):
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as stream:
        data = stream.read(MAX_INDEX + 1)
    if len(data) > MAX_INDEX:
        raise ValueError("Listing dates too large")
    dates = json.loads(data.decode("utf-8"))
    if not isinstance(dates, dict) or len(dates) > MAX_ITEMS:
        raise ValueError("Invalid listings.json")
    for package, fields in dates.items():
        if (not validate_locusplace.valid_identifier(package) or not isinstance(fields, dict)
                or "addedAt" not in fields or fields.keys() - {"addedAt", "updatedAt"}):
            raise ValueError("Expected listing dates by package ID")
        for value in fields.values():
            if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}(?:T[0-9]{2}:[0-9]{2}:[0-9]{2}Z)?", value):
                raise ValueError("Expected a UTC date or timestamp in listings.json")
            datetime.datetime.fromisoformat(value.rstrip("Z"))
    return dates


def build(folder, files, dest, name, previous=None, app_version=preview.DEFAULT_APP_VERSION):
    objects = dest / "objects"
    objects.mkdir()
    items, seen, cache = [], {}, {}
    index = dict(format=FORMAT, name=name, items=items)
    dates = read_listings(folder / LISTINGS) if folder / LISTINGS in files else {}
    for source, key in files.items():
        if source.parent != folder or source.name == LISTINGS:
            continue
        if source.name == SCENES:
            index.update(read_scenes(source))
            continue
        try:
            if previous and previous[1].get(source, (None,))[0] == key:
                item = previous[1][source][1]
                for field in ("archive", "thumbnail"):
                    if field in item:
                        relative = item[field]["path"]
                        if not (dest / relative).exists():
                            os.link(previous[0] / relative, dest / relative)
            else:
                item = archive_item(source, objects, app_version)
        except (ValueError, KeyError, OSError, TypeError, RuntimeError, zipfile.BadZipFile) as exc:
            raise ValueError(f"{source.name}: {exc}") from exc
        for field in ("packageID", "contentID"):
            identity = field, item[field]
            if identity in seen:
                raise ValueError(f"{source.name}: duplicate {field} with {seen[identity]}")
            seen[identity] = source.name
        # The archive cache outlives edits to listings.json.
        items.append({**item, **dates.get(item["packageID"], {})})
        cache[source] = key, item
    def read_media(path, digest, size):
        source = local_media(folder, path)
        if source not in files or files[source][1] != size:
            raise ValueError("Missing or changed Scene asset")
        with os.fdopen(os.open(source, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as stream:
            return stream.read(size + 1)
    bundle_scenes(index, objects, read_media)
    if scan(folder) != files:
        raise ValueError("Source changed during scan")
    data = json.dumps(index, ensure_ascii=False, allow_nan=False).encode()
    if len(data) > MAX_INDEX:
        raise ValueError("Catalog index too large")
    (dest / INDEX).write_bytes(data)
    return cache


class Credentials:
    def __init__(self, state, rotate):
        state.mkdir(parents=True, mode=0o700, exist_ok=True)
        self.lockfile = (state / "lock").open("a")
        fcntl.flock(self.lockfile, fcntl.LOCK_EX | fcntl.LOCK_NB)
        secret = state / "link"
        if rotate:
            secret.unlink(missing_ok=True)
            (state / "paired.json").unlink(missing_ok=True)
        if not secret.exists():
            with os.fdopen(os.open(secret, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w") as f:
                f.write(secrets.token_hex(32))
        self.token = secret.read_text()
        if len(self.token) != 64 or not self.token.isalnum() or not self.token.isascii():
            raise ValueError("Invalid link credential. Restart with --rotate-token.")
        self.pairing = preview.PairingState(state)
        self.lock = threading.Lock()

    def permits(self, header):
        return hmac.compare_digest(header.encode(), ("Bearer " + self.token).encode()) or (
            self.pairing.is_authorized(header))

    def pair(self, pin):
        if not isinstance(pin, str) or not pin.isascii() or not pin.isdigit() or len(pin) != 6:
            return None
        with self.lock:
            token = self.pairing.pair(pin, "Locus")
            if token:
                while self.pairing.current_pin == pin:
                    self.pairing.rotate_pin()
            return token


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # Never echo untrusted request URLs, credentials or PINs.

    def reply(self, code, length=0, mime="application/json"):
        self.send_response(code)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(length))
        self.end_headers()

    def do_POST(self):
        auth = self.server.auth
        if self.path != "/pair" or not auth:
            return self.reply(404)
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 512:
                return self.reply(400)
            pin = json.loads(self.rfile.read(size))["pin"]
        except (ValueError, TypeError, KeyError):
            return self.reply(400)
        token = auth.pair(pin)
        if not token:
            return self.reply(403)
        data = json.dumps({"token": token}).encode()
        self.reply(200, len(data))
        self.wfile.write(data)

    def do_GET(self):
        auth = self.server.auth
        if auth and not auth.permits(self.headers.get("Authorization", "")):
            return self.reply(401)
        with self.server.lock:
            path = self.server.routes.get(self.path)
            if path is None:
                return self.reply(404)
            if self.path == "/" + INDEX and self.headers.get(SCENES_HEADER) != "2":
                localized = self.headers.get(LOCALIZATIONS_HEADER) == "1"
                variant = "localized.json" if localized else "legacy.json"
                path = path.with_name("inline.json" if self.headers.get(SCENES_HEADER) == "1" else variant)
            elif self.path == "/" + INDEX and self.headers.get(DATES_HEADER) != "1":
                path = path.with_name("undated.json")
            stream = path.open("rb")
        with stream:
            mime = {".json": "application/json", ".png": "image/png", ".jpg": "image/jpeg"}
            self.reply(200, os.fstat(stream.fileno()).st_size,
                       mime.get(path.suffix, "application/octet-stream"))
            shutil.copyfileobj(stream, self.wfile)


class Server(ThreadingHTTPServer):
    def get_request(self):
        conn, address = super().get_request()
        conn.settimeout(30)
        return conn, address

    def refresh(self, folder, name, app_version):
        files = scan(folder)
        if self.previous and files == self.files:
            return
        new = tempfile.TemporaryDirectory(dir=self.cache)
        try:
            root = Path(new.name)
            records = build(folder, files, root, name, self.previous, app_version)
            prepare_legacy_index(root / INDEX)
            routes = {"/" + INDEX: root / INDEX}
            for path in (root / "objects").iterdir():
                routes["/objects/" + path.name] = path
        except Exception:
            new.cleanup()
            raise
        with self.lock:
            self.routes = routes
        old = self.snapshot
        self.files, self.previous, self.snapshot = files, (root, records), new
        if old:
            old.cleanup()
        rooms = sum(item["kind"] == "room" for _, item in records.values())
        print(f"{name} · {rooms} Rooms · {len(records)-rooms} Views", flush=True)


def serve(args, folder, name):
    state = Path.home() / ".locus-catalog" / hashlib.sha256(os.fsencode(folder)).hexdigest()
    auth = None if args.public else Credentials(state, args.rotate_token)
    with tempfile.TemporaryDirectory() as cache, Server((args.bind, args.port), Handler) as server:
        server.auth, server.lock, server.cache = auth, threading.Lock(), cache
        server.previous = server.snapshot = None
        server.refresh(folder, name, args.app_version)
        port = server.server_port
        host = preview.default_local_hostname() if args.bind == "0.0.0.0" else args.bind
        link = f"http://{host}:{port}/{INDEX}"
        if auth:
            link += "#token=" + auth.token
        print("Trusted LAN only. HTTP is unencrypted. Keep private links secret.")
        print(link, flush=True)
        advertiser = None
        if args.bind == "0.0.0.0" and auth:
            advertiser = preview.BonjourAdvertiser(
                server_id=auth.pairing.server_id, server_name=name, port=port)
            advertiser.service_type = "_locus-catalog._tcp"
            advertiser.start()
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        last_pin = last_error = None
        try:
            while True:
                if auth:
                    pin = auth.pairing.current_pin
                    if pin != last_pin:
                        print("Nearby PIN:", pin, flush=True)
                        last_pin = pin
                thread.join(timeout=2)
                if not thread.is_alive():
                    raise RuntimeError("Server stopped")
                try:
                    server.refresh(folder, name, args.app_version)
                    last_error = None
                except (ValueError, OSError) as exc:
                    if str(exc) != last_error:
                        print("Keeping previous catalog:", exc, file=sys.stderr, flush=True)
                        last_error = str(exc)
        finally:
            server.shutdown()
            if advertiser:
                advertiser.stop()
            server.snapshot.cleanup()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--name")
    parser.add_argument("--legacy-index", action="store_true",
                        help="Omit Scenes, boxes and preview translations for older clients")
    parser.add_argument("--app-version", default=preview.DEFAULT_APP_VERSION,
                        help="Check compatibility with this Locus version (default %(default)s)")
    parser.add_argument("--bind", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8080)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--export", type=Path, help="Write a new public static directory")
    modes.add_argument("--public", action="store_true", help="Disable authentication")
    modes.add_argument("--rotate-token", action="store_true", help="Revoke link and paired devices")
    args = parser.parse_args()
    if args.legacy_index and not args.export:
        parser.error("--legacy-index applies to --export only")
    folder = args.folder.resolve()
    name = (args.name or folder.name).strip()
    if not folder.is_dir() or not valid_label(name, 256):
        parser.error("Expected a directory and a name of at most 256 UTF-8 bytes")
    try:
        validate_locusplace.parse_version(args.app_version, "app version")
        if args.export:
            dest = args.export.absolute()
            if dest.exists() or dest.is_symlink():
                parser.error("Choose a new export directory")
            with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
                build(folder, scan(folder), Path(tmp), name, app_version=args.app_version)
                if args.legacy_index:
                    path = Path(tmp) / INDEX
                    index = json.loads(path.read_bytes())
                    if "sceneAssets" in index:
                        (Path(tmp) / index["sceneAssets"]["path"]).unlink()
                    path.write_text(json.dumps(legacy_index(index), ensure_ascii=False), encoding="utf-8")
                os.rename(tmp, dest)
            print("Static catalog (no authentication):", dest / INDEX)
        else:
            serve(args, folder, name)
    except KeyboardInterrupt:
        pass
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
