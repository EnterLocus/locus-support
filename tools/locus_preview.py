#!/usr/bin/env python3
"""Local network live-preview server for Locus Rooms and Views on macOS.

Watches one or more local directories or files containing unpacked Package-v2
places, flat Room/View directories, pre-built .locusplace/.zip archives, or
raw 2:1 panorama images. Automatically packs and validates changes using the
maintained Locus validators, advertises on the local Wi-Fi via Bonjour
(_locus-preview._tcp), pairs via a one-time 6-digit PIN, and serves a live
manifest, Server-Sent Events (SSE) change stream, thumbnails, and archives to
Locus on Apple Vision Pro.

Compatible with macOS system Python 3.9+ with zero third-party dependencies.
"""

from __future__ import annotations

import argparse
import base64
from datetime import datetime, timezone
import hashlib
import hmac
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import queue
import re
import secrets
import shutil
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple
from urllib.parse import unquote, urlparse
import uuid
import zipfile

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import pack_locus_asset  # noqa: E402
import pack_locusplace  # noqa: E402
import validate_locus_asset  # noqa: E402
import validate_locusplace  # noqa: E402

PROTOCOL_VERSION = 1
BONJOUR_SERVICE_TYPE = "_locus-preview._tcp"
PANORAMA_EXTENSIONS = {".jpg", ".jpeg", ".png", ".heic"}
ARCHIVE_EXTENSIONS = {".locusplace", ".zip"}
IGNORED_DIR_NAMES = {
    ".git",
    ".hg",
    ".svn",
    ".scratch",
    "_feedback",
    "__pycache__",
    "node_modules",
    ".DS_Store",
}
DEFAULT_PREVIEW_DIR_ENV = "LOCUS_PREVIEW_DIR"
DEFAULT_PREVIEW_DIR = Path.home() / "LocusPreview"
DEFAULT_APP_VERSION = "2.0.1"
DEFAULT_PIN_TTL_SECONDS = 600
MAX_PIN_ATTEMPTS = 5
MAX_PAIR_BODY_BYTES = 8_192
MAX_FEEDBACK_BODY_BYTES = 64 * 1024 * 1024
FEEDBACK_SCHEMA = "locus.preview.feedback.v1"
FEEDBACK_LATEST_SCHEMA = "locus.preview.feedback.latest.v1"
SSE_HEARTBEAT_SECONDS = 15.0
STREAM_CHUNK_BYTES = 256 * 1024
MAX_RETAINED_REVISIONS_PER_ITEM = 2


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def sanitize_item_id(raw: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", raw.strip()).strip(".-_")
    if not cleaned or not cleaned[0].isalnum():
        cleaned = "item-" + (cleaned or "preview")
    return cleaned[:128]


def default_server_name() -> str:
    if sys.platform == "darwin":
        try:
            proc = subprocess.run(
                ["/usr/sbin/scutil", "--get", "ComputerName"],
                capture_output=True,
                text=True,
                timeout=2,
                check=False,
            )
            name = proc.stdout.strip()
            if name:
                return name
        except OSError:
            pass
    host = socket.gethostname().split(".")[0].strip()
    return host or "Mac"


def _probe_png_dimensions(path: Path) -> Optional[Tuple[int, int]]:
    with path.open("rb") as handle:
        header = handle.read(24)
    if len(header) < 24 or header[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    width, height = struct.unpack(">II", header[16:24])
    return int(width), int(height)


def _probe_jpeg_dimensions(path: Path) -> Optional[Tuple[int, int]]:
    sof_markers = {
        0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
        0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF,
    }
    with path.open("rb") as handle:
        if handle.read(2) != b"\xff\xd8":
            return None
        while True:
            byte = handle.read(1)
            if not byte:
                return None
            if byte != b"\xff":
                continue
            while byte == b"\xff":
                byte = handle.read(1)
                if not byte:
                    return None
            marker = byte[0]
            if marker in (0xD8, 0xD9) or (0xD0 <= marker <= 0xD7) or marker == 0x01:
                continue
            length_bytes = handle.read(2)
            if len(length_bytes) < 2:
                return None
            length = struct.unpack(">H", length_bytes)[0]
            if length < 2:
                return None
            if marker in sof_markers:
                data = handle.read(5)
                if len(data) < 5:
                    return None
                height, width = struct.unpack(">HH", data[1:5])
                return int(width), int(height)
            handle.seek(length - 2, os.SEEK_CUR)


def probe_image_dimensions(path: Path) -> Optional[Tuple[int, int]]:
    suffix = path.suffix.lower()
    if suffix == ".png":
        dims = _probe_png_dimensions(path)
        if dims:
            return dims
    elif suffix in (".jpg", ".jpeg"):
        dims = _probe_jpeg_dimensions(path)
        if dims:
            return dims
    if sys.platform == "darwin" and Path("/usr/bin/sips").is_file():
        try:
            proc = subprocess.run(
                ["/usr/bin/sips", "-g", "pixelWidth", "-g", "pixelHeight", str(path)],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            width_match = re.search(r"pixelWidth:\s*(\d+)", proc.stdout)
            height_match = re.search(r"pixelHeight:\s*(\d+)", proc.stdout)
            if width_match and height_match:
                return int(width_match.group(1)), int(height_match.group(1))
        except (OSError, subprocess.SubprocessError):
            pass
    return None


def _extract_archive_metadata(archive_path: Path) -> Tuple[str, str, Optional[bytes], Optional[str]]:
    """Return (kind, title, thumbnail_bytes, content_hash) from a validated archive."""
    with zipfile.ZipFile(archive_path, "r") as zf:
        names = set(zf.namelist())
        if "locusplace.json" in names:
            envelope = json.loads(zf.read("locusplace.json").decode("utf-8"))
            content_hash = envelope.get("contentHash")
            contents = envelope.get("contents") or {}
            dest_ids = contents.get("destinationIDs") or []
            space_ids = contents.get("spaceIDs") or []
            scene_ids = contents.get("sceneIDs") or []
            present_kinds = int(bool(dest_ids)) + int(bool(space_ids)) + int(bool(scene_ids))
            if present_kinds > 1:
                kind = "combined"
            elif scene_ids:
                kind = "scene"
            elif space_ids:
                kind = "room"
            else:
                kind = "view"
            title = str(envelope.get("packageID") or archive_path.stem)
            thumb_bytes = None  # type: Optional[bytes]

            def pick_member(base_dir: str, declared: Any, fallbacks: Sequence[str]) -> Optional[bytes]:
                candidates = []  # type: List[str]
                if isinstance(declared, str) and declared.strip():
                    candidates.append(f"{base_dir}/{declared.lstrip('/')}")
                for fb in fallbacks:
                    candidates.append(f"{base_dir}/{fb}")
                for candidate in candidates:
                    if candidate in names:
                        data = zf.read(candidate)
                        if data:
                            return data
                return None

            if scene_ids:
                sc_id = scene_ids[0]
                base = f"catalog/scenes/{sc_id}"
                scene_json = {}  # type: Dict[str, Any]
                if f"{base}/scene.json" in names:
                    scene_json = json.loads(zf.read(f"{base}/scene.json").decode("utf-8"))
                    title = str(scene_json.get("title") or title)
                thumb_bytes = pick_member(
                    base, scene_json.get("thumbnail"), ("thumbnail.jpg", "thumbnail.png")
                )
            if space_ids:
                sid = space_ids[0]
                base = f"catalog/spaces/{sid}"
                space_json = {}  # type: Dict[str, Any]
                if f"{base}/space.json" in names:
                    space_json = json.loads(zf.read(f"{base}/space.json").decode("utf-8"))
                    if not scene_ids:
                        title = str(space_json.get("title") or title)
                if thumb_bytes is None:
                    thumb_bytes = pick_member(
                        base, space_json.get("thumbnail"), ("thumbnail.jpg", "thumbnail.png")
                    )
            if thumb_bytes is None and dest_ids:
                did = dest_ids[0]
                base = f"catalog/destinations/{did}"
                dest_json = {}  # type: Dict[str, Any]
                if f"{base}/destination.json" in names:
                    dest_json = json.loads(zf.read(f"{base}/destination.json").decode("utf-8"))
                    if not space_ids:
                        title = str(dest_json.get("title") or title)
                thumb_bytes = pick_member(
                    base, dest_json.get("thumbnail"), ("thumbnail.jpg", "thumbnail.png")
                )
                if thumb_bytes is None:
                    pano_path = (dest_json.get("panorama") or {}).get("path")
                    if isinstance(pano_path, str) and f"{base}/{pano_path}" in names:
                        info = zf.getinfo(f"{base}/{pano_path}")
                        if info.file_size <= 2 * 1024 * 1024:
                            thumb_bytes = zf.read(f"{base}/{pano_path}")
            return (
                kind,
                title,
                thumb_bytes,
                str(content_hash) if isinstance(content_hash, str) and content_hash else None,
            )

        # Flat Room/View archive
        thumb_bytes = zf.read("thumbnail.jpg") if "thumbnail.jpg" in names else None
        if thumb_bytes is None and "thumbnail.png" in names:
            thumb_bytes = zf.read("thumbnail.png")
        if "space.json" in names:
            space_json = json.loads(zf.read("space.json").decode("utf-8"))
            return "room", str(space_json.get("displayName") or archive_path.stem), thumb_bytes, None
        if "view.json" in names:
            view_json = json.loads(zf.read("view.json").decode("utf-8"))
            return "view", str(view_json.get("displayName") or archive_path.stem), thumb_bytes, None
    return "view", archive_path.stem, None, None


def _is_complete_package_zip(archive_path: Path) -> bool:
    with zipfile.ZipFile(archive_path, "r") as zf:
        return "locusplace.json" in zf.namelist()


class PairingState:
    """Persists server identity, paired bearer token hashes, and rotates 6-digit PINs."""

    def __init__(
        self,
        state_dir: Path,
        *,
        server_name: Optional[str] = None,
        fixed_pin: Optional[str] = None,
        pin_ttl_seconds: int = DEFAULT_PIN_TTL_SECONDS,
    ) -> None:
        self._lock = threading.Lock()
        self._state_dir = state_dir
        self._state_dir.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(self._state_dir, 0o700)
        except OSError:
            pass

        self._server_file = self._state_dir / "server.json"
        self._paired_file = self._state_dir / "paired.json"
        self._pin_ttl_seconds = pin_ttl_seconds
        self._fixed_pin = fixed_pin

        identity = self._load_or_create_identity(server_name)
        self.server_id = str(identity["serverID"])
        self.server_name = str(server_name or identity["serverName"])

        self._paired_tokens = self._load_paired_tokens()  # token_hash -> metadata
        self._pin = ""
        self._pin_expires_at = 0.0
        self._failed_attempts = 0
        self.rotate_pin()

    def _load_or_create_identity(self, preferred_name: Optional[str]) -> Dict[str, str]:
        if self._server_file.is_file():
            try:
                data = json.loads(self._server_file.read_text(encoding="utf-8"))
                if isinstance(data, dict) and isinstance(data.get("serverID"), str):
                    return {
                        "serverID": data["serverID"],
                        "serverName": str(data.get("serverName") or preferred_name or default_server_name()),
                    }
            except (OSError, ValueError):
                pass
        identity = {
            "serverID": f"mac-{uuid.uuid4().hex[:12]}",
            "serverName": preferred_name or default_server_name(),
        }
        self._write_private_json(self._server_file, identity)
        return identity

    def _load_paired_tokens(self) -> Dict[str, Dict[str, str]]:
        if not self._paired_file.is_file():
            return {}
        try:
            data = json.loads(self._paired_file.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                result = {}  # type: Dict[str, Dict[str, str]]
                for key, value in data.items():
                    if isinstance(key, str) and isinstance(value, dict):
                        result[key] = {str(k): str(v) for k, v in value.items()}
                return result
        except (OSError, ValueError):
            pass
        return {}

    def _write_private_json(self, path: Path, payload: object) -> None:
        tmp = path.parent / f".{path.name}.{uuid.uuid4().hex}.tmp"
        text = json.dumps(payload, indent=2, sort_keys=True) + "\n"
        fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(text)
            os.replace(str(tmp), str(path))
        finally:
            if tmp.exists():
                tmp.unlink()

    def rotate_pin(self) -> str:
        with self._lock:
            if self._fixed_pin is not None:
                self._pin = self._fixed_pin
            else:
                self._pin = f"{secrets.randbelow(1_000_000):06d}"
            self._pin_expires_at = time.monotonic() + self._pin_ttl_seconds
            self._failed_attempts = 0
            return self._pin

    @property
    def current_pin(self) -> str:
        with self._lock:
            if time.monotonic() >= self._pin_expires_at:
                if self._fixed_pin is not None:
                    self._pin = self._fixed_pin
                else:
                    self._pin = f"{secrets.randbelow(1_000_000):06d}"
                self._pin_expires_at = time.monotonic() + self._pin_ttl_seconds
                self._failed_attempts = 0
            return self._pin

    def pair(self, pin: str, device_name: str) -> Optional[str]:
        with self._lock:
            now = time.monotonic()
            if now >= self._pin_expires_at:
                return None
            if not isinstance(pin, str) or not hmac.compare_digest(pin.strip(), self._pin):
                self._failed_attempts += 1
                if self._failed_attempts >= MAX_PIN_ATTEMPTS and self._fixed_pin is None:
                    self._pin = f"{secrets.randbelow(1_000_000):06d}"
                    self._pin_expires_at = now + self._pin_ttl_seconds
                    self._failed_attempts = 0
                return None
            token = secrets.token_hex(32)
            token_hash = sha256_bytes(token.encode("utf-8"))
            self._paired_tokens[token_hash] = {
                "deviceName": (device_name.strip() or "Apple Vision Pro")[:80],
                "pairedAt": utc_now_iso(),
            }
            self._write_private_json(self._paired_file, self._paired_tokens)
            return token

    def is_authorized(self, authorization_header: Optional[str]) -> bool:
        if not authorization_header:
            return False
        prefix = "Bearer "
        if not authorization_header.startswith(prefix):
            return False
        token = authorization_header[len(prefix):].strip()
        if not token:
            return False
        token_hash = sha256_bytes(token.encode("utf-8"))
        with self._lock:
            return token_hash in self._paired_tokens

    def paired_device_count(self) -> int:
        with self._lock:
            return len(self._paired_tokens)


class PreviewArtifactRecord:
    """In-memory descriptor of one built/validated preview item."""

    def __init__(
        self,
        *,
        item_id: str,
        kind: str,
        title: str,
        source_format: str,
        revision: str,
        byte_count: int,
        updated_at: str,
        status: str,
        validation_error: Optional[str],
        archive_file: Optional[Path],
        archive_ext: str,
        thumbnail_bytes: Optional[bytes],
        source_path: Path,
        fingerprint: str,
    ) -> None:
        self.item_id = item_id
        self.kind = kind
        self.title = title
        self.source_format = source_format
        self.revision = revision
        self.byte_count = byte_count
        self.updated_at = updated_at
        self.status = status
        self.validation_error = validation_error
        self.archive_file = archive_file
        self.archive_ext = archive_ext
        self.thumbnail_bytes = thumbnail_bytes
        self.source_path = source_path
        self.fingerprint = fingerprint
        self.source_sha256 = sha256_file(source_path) if status == "ready" and source_path.is_file() else None

    def manifest_entry(self) -> Dict[str, Any]:
        archive_path = None  # type: Optional[str]
        if self.status == "ready" and self.archive_file is not None:
            archive_path = f"/v1/archives/{self.item_id}/{self.revision}.{self.archive_ext}"
        thumb_path = None  # type: Optional[str]
        if self.thumbnail_bytes:
            thumb_path = f"/v1/thumbs/{self.item_id}/{self.revision}.jpg"
        return {
            "itemID": self.item_id,
            "kind": self.kind,
            "title": self.title,
            "sourceFormat": self.source_format,
            "revision": self.revision,
            "byteCount": self.byte_count,
            "updatedAt": self.updated_at,
            "thumbnailPath": thumb_path,
            "archivePath": archive_path,
            "status": self.status,
            "validationError": self.validation_error,
        }


class PreviewCatalogBuilder:
    """Discovers, packs, validates, and caches preview items from watched paths."""

    def __init__(
        self,
        watch_paths: Sequence[Path],
        *,
        cache_dir: Path,
        current_app_version: str = DEFAULT_APP_VERSION,
        on_change: Optional[Callable[[], None]] = None,
        log: Optional[Callable[[str], None]] = None,
    ) -> None:
        self._watch_paths = [p.expanduser().resolve() for p in watch_paths]
        self._cache_dir = cache_dir
        self._cache_dir.mkdir(parents=True, exist_ok=True)
        self._current_app_version = current_app_version
        self._on_change = on_change
        self._log = log or (lambda msg: print(msg, flush=True))

        self._lock = threading.Lock()
        self._records = {}  # type: Dict[str, PreviewArtifactRecord]
        # (item_id, revision) -> Path (retains last N revisions for in-flight downloads)
        self._archive_lookup = {}  # type: Dict[Tuple[str, str], Path]
        self._archive_history = {}  # type: Dict[str, List[Tuple[str, Path]]]
        self._thumb_lookup = {}  # type: Dict[Tuple[str, str], bytes]
        self._last_manifest_digest = ""

    def records_snapshot(self) -> List[PreviewArtifactRecord]:
        with self._lock:
            return [self._records[k] for k in sorted(self._records.keys())]

    def discover_candidates(self) -> List[Tuple[str, Path, str]]:
        """Return list of (item_id, source_path, candidate_kind)."""
        found = []  # type: List[Tuple[str, Path, str]]
        seen_ids = set()  # type: set

        def register(raw_id: str, path: Path, candidate_kind: str) -> None:
            base_id = sanitize_item_id(raw_id)
            item_id = base_id
            suffix = 2
            while item_id in seen_ids:
                item_id = f"{base_id[:120]}-{suffix}"
                suffix += 1
            seen_ids.add(item_id)
            found.append((item_id, path, candidate_kind))

        for root in self._watch_paths:
            if not root.exists():
                continue
            resolved_root = root.resolve()
            direct_kind = self._classify_path(resolved_root)
            if direct_kind is not None:
                register(self._derive_item_id(resolved_root, direct_kind), resolved_root, direct_kind)
                continue
            if not resolved_root.is_dir():
                continue
            try:
                children = sorted(resolved_root.iterdir(), key=lambda p: p.name.lower())
            except OSError:
                continue
            for child in children:
                if child.name.startswith(".") or child.name in IGNORED_DIR_NAMES:
                    continue
                # Allow top-level symlinks in the preview folder (e.g. skills symlinking
                # a Workspace candidate into ~/LocusPreview without duplicating large files).
                # Symlinks *inside* package payloads remain strictly rejected by pack_locusplace.
                try:
                    resolved_child = child.resolve(strict=True)
                except OSError:
                    continue
                child_kind = self._classify_path(resolved_child)
                if child_kind is not None:
                    raw_id = self._derive_item_id(resolved_child, child_kind)
                    if child.is_symlink() and raw_id == resolved_child.stem:
                        raw_id = child.stem if child.is_file() else child.name
                    register(raw_id, resolved_child, child_kind)
        return found

    def _classify_path(self, path: Path) -> Optional[str]:
        if path.is_symlink():
            return None
        if path.is_dir():
            if (path / "locusplace.json").is_file() and (path / "catalog").is_dir():
                return "unpacked-v2"
            if (path / "destination.json").is_file():
                return "bare-v2-destination"
            if (path / "scene.json").is_file():
                return "bare-v2-scene"
            if (path / "space.json").is_file():
                try:
                    space_data = json.loads((path / "space.json").read_text(encoding="utf-8"))
                    if isinstance(space_data, dict) and isinstance(space_data.get("id"), str) and "displayName" not in space_data:
                        return "bare-v2-space"
                except (OSError, ValueError):
                    pass
                return "unpacked-flat"
            if (path / "view.json").is_file():
                return "unpacked-flat"
            return None
        if path.is_file():
            suffix = path.suffix.lower()
            if suffix in ARCHIVE_EXTENSIONS:
                return "archive"
            if suffix in PANORAMA_EXTENSIONS:
                return "panorama"
        return None

    def _derive_item_id(self, path: Path, candidate_kind: str) -> str:
        if candidate_kind == "unpacked-v2":
            try:
                manifest = json.loads((path / "locusplace.json").read_text(encoding="utf-8"))
                pkg_id = manifest.get("packageID")
                if isinstance(pkg_id, str) and pkg_id.strip():
                    return pkg_id
            except (OSError, ValueError):
                pass
        if candidate_kind == "bare-v2-destination":
            try:
                manifest = json.loads((path / "destination.json").read_text(encoding="utf-8"))
                cid = manifest.get("id")
                if isinstance(cid, str) and cid.strip():
                    return cid
            except (OSError, ValueError):
                pass
        if candidate_kind == "bare-v2-space":
            try:
                manifest = json.loads((path / "space.json").read_text(encoding="utf-8"))
                cid = manifest.get("id")
                if isinstance(cid, str) and cid.strip():
                    return cid
            except (OSError, ValueError):
                pass
        if candidate_kind == "bare-v2-scene":
            try:
                manifest = json.loads((path / "scene.json").read_text(encoding="utf-8"))
                cid = manifest.get("id")
                if isinstance(cid, str) and cid.strip():
                    return cid
            except (OSError, ValueError):
                pass
        if candidate_kind == "archive":
            try:
                with zipfile.ZipFile(path, "r") as zf:
                    if "locusplace.json" in zf.namelist():
                        manifest = json.loads(zf.read("locusplace.json").decode("utf-8"))
                        pkg_id = manifest.get("packageID")
                        if isinstance(pkg_id, str) and pkg_id.strip():
                            return pkg_id
            except (OSError, ValueError, zipfile.BadZipFile):
                pass
        return path.stem if path.is_file() else path.name

    def _compute_fingerprint(self, path: Path) -> str:
        digest = hashlib.sha256()
        if path.is_file():
            st = path.stat()
            digest.update(f"F:{path.name}:{st.st_size}:{st.st_mtime_ns}:{st.st_ctime_ns}\n".encode("utf-8"))
            return digest.hexdigest()
        for root, dirs, files in os.walk(path, followlinks=False):
            dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d not in IGNORED_DIR_NAMES)
            rel_root = Path(root).relative_to(path).as_posix()
            for fname in sorted(files):
                if fname.startswith("."):
                    continue
                fpath = Path(root) / fname
                try:
                    st = fpath.lstat()
                except OSError:
                    continue
                digest.update(
                    f"E:{rel_root}/{fname}:{st.st_size}:{st.st_mtime_ns}:{st.st_ctime_ns}\n".encode("utf-8")
                )
        return digest.hexdigest()

    def scan_once(self) -> bool:
        """Scan watched paths, rebuild changed candidates, return True if manifest changed."""
        candidates = self.discover_candidates()
        next_records = {}  # type: Dict[str, PreviewArtifactRecord]
        active_ids = set()  # type: set

        with self._lock:
            existing = dict(self._records)

        for item_id, path, candidate_kind in candidates:
            active_ids.add(item_id)
            fingerprint = self._compute_fingerprint(path)
            prev = existing.get(item_id)
            if prev is not None and prev.source_path == path and prev.fingerprint == fingerprint:
                next_records[item_id] = prev
                continue
            record = self._build_candidate(item_id, path, candidate_kind, fingerprint)
            next_records[item_id] = record
            if record.status == "ready":
                self._log(
                    f"[ready] {record.kind:8s} {record.title} ({record.item_id}) "
                    f"rev={record.revision[:8]} ({record.byte_count:,} bytes)"
                )
            else:
                self._log(
                    f"[invalid] {record.title} ({record.item_id}): {record.validation_error}"
                )

        changed = False
        with self._lock:
            self._records = next_records
            for item_id, record in next_records.items():
                if record.status == "ready" and record.archive_file is not None:
                    key = (item_id, record.revision)
                    if key not in self._archive_lookup:
                        self._archive_lookup[key] = record.archive_file
                        history = self._archive_history.setdefault(item_id, [])
                        history.append((record.revision, record.archive_file))
                        while len(history) > MAX_RETAINED_REVISIONS_PER_ITEM:
                            old_rev, old_path = history.pop(0)
                            self._archive_lookup.pop((item_id, old_rev), None)
                            self._thumb_lookup.pop((item_id, old_rev), None)
                            if self._is_cached_file(old_path):
                                try:
                                    old_path.unlink()
                                except OSError:
                                    pass
                if record.thumbnail_bytes:
                    self._thumb_lookup[(item_id, record.revision)] = record.thumbnail_bytes

            # Remove dropped items from active records (keep archive history cleanup tidy)
            for removed_id in set(existing.keys()) - active_ids:
                self._log(f"[removed] {removed_id}")
                history = self._archive_history.pop(removed_id, [])
                for old_rev, old_path in history:
                    self._archive_lookup.pop((removed_id, old_rev), None)
                    self._thumb_lookup.pop((removed_id, old_rev), None)
                    if self._is_cached_file(old_path):
                        try:
                            old_path.unlink()
                        except OSError:
                            pass

            manifest_entries = [
                self._records[k].manifest_entry() for k in sorted(self._records.keys())
            ]
            digest = sha256_bytes(json.dumps(manifest_entries, sort_keys=True).encode("utf-8"))
            if digest != self._last_manifest_digest:
                self._last_manifest_digest = digest
                changed = True

        if changed and self._on_change is not None:
            self._on_change()
        return changed

    def _is_cached_file(self, path: Path) -> bool:
        try:
            path.resolve().relative_to(self._cache_dir.resolve())
            return True
        except ValueError:
            return False

    def _build_candidate(
        self,
        item_id: str,
        path: Path,
        candidate_kind: str,
        fingerprint: str,
    ) -> PreviewArtifactRecord:
        now_iso = utc_now_iso()
        if candidate_kind == "unpacked-v2":
            return self._build_unpacked_v2(item_id, path, fingerprint, now_iso)
        if candidate_kind in ("bare-v2-destination", "bare-v2-space", "bare-v2-scene"):
            return self._build_bare_v2(item_id, path, candidate_kind, fingerprint, now_iso)
        if candidate_kind == "unpacked-flat":
            return self._build_unpacked_flat(item_id, path, fingerprint, now_iso)
        if candidate_kind == "archive":
            return self._build_archive(item_id, path, fingerprint, now_iso)
        return self._build_panorama(item_id, path, fingerprint, now_iso)

    def _build_bare_v2(
        self,
        item_id: str,
        source: Path,
        candidate_kind: str,
        fingerprint: str,
        now_iso: str,
    ) -> PreviewArtifactRecord:
        """Auto-wrap a loose Package-v2 space, destination, or scene directory with a temporary locusplace.json."""
        is_space = candidate_kind == "bare-v2-space"
        is_scene = candidate_kind == "bare-v2-scene"
        default_kind = "scene" if is_scene else ("room" if is_space else "view")
        manifest_name = "scene.json" if is_scene else ("space.json" if is_space else "destination.json")
        collection = "scenes" if is_scene else ("spaces" if is_space else "destinations")
        wrapper_root = self._cache_dir / f".wrap-{uuid.uuid4().hex[:10]}"
        try:
            manifest_data = json.loads((source / manifest_name).read_text(encoding="utf-8"))
            content_id = str(manifest_data.get("id") or "").strip()
            if not content_id:
                raise ValueError(f"{manifest_name} is missing a non-empty 'id'")
            target_dir = wrapper_root / "catalog" / collection / content_id
            target_dir.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(source, target_dir, symlinks=False)
            contents = {
                "destinationIDs": [content_id] if (not is_space and not is_scene) else [],
                "spaceIDs": [content_id] if is_space else [],
                "experienceIDs": [],
            }
            if is_scene:
                contents["sceneIDs"] = [content_id]
            envelope = {
                "formatVersion": 1,
                # New motion assets also go through the single-content catalog
                # capability check, which resolves thumbnails by package ID.
                "packageID": content_id if "flexibleMotion" in manifest_data else
                             sanitize_item_id(f"place.preview-{content_id}"),
                "contentVersion": "1.0.0",
                "minimumAppVersion": "2.0.1" if "flexibleMotion" in manifest_data else ("1.6.3" if is_scene else "1.0.0"),
                "contents": contents,
            }
            (wrapper_root / "locusplace.json").write_text(
                json.dumps(envelope, indent=2, sort_keys=True) + "\n",
                encoding="utf-8",
            )
            record = self._build_unpacked_v2(item_id, wrapper_root, fingerprint, now_iso)
            record.source_path = source
            return record
        except (OSError, ValueError, shutil.Error) as error:
            return PreviewArtifactRecord(
                item_id=item_id,
                kind=default_kind,
                title=source.name,
                source_format="locusplace",
                revision=fingerprint[:16],
                byte_count=0,
                updated_at=now_iso,
                status="invalid",
                validation_error=str(error),
                archive_file=None,
                archive_ext="locusplace",
                thumbnail_bytes=None,
                source_path=source,
                fingerprint=fingerprint,
            )
        finally:
            shutil.rmtree(wrapper_root, ignore_errors=True)

    def _build_unpacked_v2(
        self, item_id: str, source: Path, fingerprint: str, now_iso: str
    ) -> PreviewArtifactRecord:
        out_path = self._cache_dir / f"{item_id}-{uuid.uuid4().hex[:10]}.locusplace"
        try:
            pack_locusplace.pack(
                source,
                out_path,
                current_app_version=self._current_app_version,
            )
            kind, title, thumb, content_hash = _extract_archive_metadata(out_path)
            revision = content_hash or sha256_file(out_path)
            return PreviewArtifactRecord(
                item_id=item_id,
                kind=kind,
                title=title,
                source_format="locusplace",
                revision=revision,
                byte_count=out_path.stat().st_size,
                updated_at=now_iso,
                status="ready",
                validation_error=None,
                archive_file=out_path,
                archive_ext="locusplace",
                thumbnail_bytes=thumb,
                source_path=source,
                fingerprint=fingerprint,
            )
        except (
            OSError,
            ValueError,
            pack_locusplace.PackError,
            validate_locusplace.ValidationError,
            zipfile.BadZipFile,
        ) as error:
            if out_path.exists():
                out_path.unlink()
            return PreviewArtifactRecord(
                item_id=item_id,
                kind="room",
                title=source.name,
                source_format="locusplace",
                revision=fingerprint[:16],
                byte_count=0,
                updated_at=now_iso,
                status="invalid",
                validation_error=str(error),
                archive_file=None,
                archive_ext="locusplace",
                thumbnail_bytes=None,
                source_path=source,
                fingerprint=fingerprint,
            )

    def _build_unpacked_flat(
        self, item_id: str, source: Path, fingerprint: str, now_iso: str
    ) -> PreviewArtifactRecord:
        out_path = self._cache_dir / f"{item_id}-{uuid.uuid4().hex[:10]}.zip"
        default_kind = "room" if (source / "space.json").is_file() else "view"
        try:
            summary = pack_locus_asset.pack(source, out_path)
            revision = sha256_file(out_path)
            kind, title, thumb, _ = _extract_archive_metadata(out_path)
            return PreviewArtifactRecord(
                item_id=item_id,
                kind=str(summary.get("kind") or kind),
                title=str(summary.get("displayName") or title),
                source_format="flat-zip",
                revision=revision,
                byte_count=out_path.stat().st_size,
                updated_at=now_iso,
                status="ready",
                validation_error=None,
                archive_file=out_path,
                archive_ext="zip",
                thumbnail_bytes=thumb,
                source_path=source,
                fingerprint=fingerprint,
            )
        except (
            OSError,
            ValueError,
            pack_locus_asset.PackError,
            validate_locus_asset.ValidationError,
            zipfile.BadZipFile,
        ) as error:
            if out_path.exists():
                out_path.unlink()
            return PreviewArtifactRecord(
                item_id=item_id,
                kind=default_kind,
                title=source.name,
                source_format="flat-zip",
                revision=fingerprint[:16],
                byte_count=0,
                updated_at=now_iso,
                status="invalid",
                validation_error=str(error),
                archive_file=None,
                archive_ext="zip",
                thumbnail_bytes=None,
                source_path=source,
                fingerprint=fingerprint,
            )

    def _build_archive(
        self, item_id: str, source: Path, fingerprint: str, now_iso: str
    ) -> PreviewArtifactRecord:
        try:
            if _is_complete_package_zip(source):
                validate_locusplace.validate(source, self._current_app_version)
                kind, title, thumb, content_hash = _extract_archive_metadata(source)
                revision = content_hash or sha256_file(source)
                source_format = "locusplace"
                ext = "locusplace"
            else:
                validate_locus_asset.validate(source)
                kind, title, thumb, _ = _extract_archive_metadata(source)
                revision = sha256_file(source)
                source_format = "flat-zip"
                ext = "zip"
            return PreviewArtifactRecord(
                item_id=item_id,
                kind=kind,
                title=title,
                source_format=source_format,
                revision=revision,
                byte_count=source.stat().st_size,
                updated_at=now_iso,
                status="ready",
                validation_error=None,
                archive_file=source,
                archive_ext=ext,
                thumbnail_bytes=thumb,
                source_path=source,
                fingerprint=fingerprint,
            )
        except (
            OSError,
            ValueError,
            validate_locusplace.ValidationError,
            validate_locus_asset.ValidationError,
            zipfile.BadZipFile,
        ) as error:
            return PreviewArtifactRecord(
                item_id=item_id,
                kind="room",
                title=source.stem,
                source_format="locusplace",
                revision=fingerprint[:16],
                byte_count=0,
                updated_at=now_iso,
                status="invalid",
                validation_error=str(error),
                archive_file=None,
                archive_ext="locusplace",
                thumbnail_bytes=None,
                source_path=source,
                fingerprint=fingerprint,
            )

    def _build_panorama(
        self, item_id: str, source: Path, fingerprint: str, now_iso: str
    ) -> PreviewArtifactRecord:
        ext = source.suffix.lower().lstrip(".")
        dims = probe_image_dimensions(source)
        error_msg = None  # type: Optional[str]
        if dims is None:
            error_msg = "Could not read image dimensions."
        else:
            width, height = dims
            if width < 4096 or height < 2048:
                error_msg = f"Panorama must be at least 4096x2048 (got {width}x{height})."
            elif width != height * 2:
                error_msg = f"Panorama must have a strict 2:1 aspect ratio (got {width}x{height})."
        if error_msg is not None:
            return PreviewArtifactRecord(
                item_id=item_id,
                kind="view",
                title=source.stem,
                source_format="panorama-image",
                revision=fingerprint[:16],
                byte_count=0,
                updated_at=now_iso,
                status="invalid",
                validation_error=error_msg,
                archive_file=None,
                archive_ext=ext,
                thumbnail_bytes=None,
                source_path=source,
                fingerprint=fingerprint,
            )
        revision = sha256_file(source)
        thumb_bytes = self._make_panorama_thumbnail(source)
        return PreviewArtifactRecord(
            item_id=item_id,
            kind="view",
            title=source.stem,
            source_format="panorama-image",
            revision=revision,
            byte_count=source.stat().st_size,
            updated_at=now_iso,
            status="ready",
            validation_error=None,
            archive_file=source,
            archive_ext=ext,
            thumbnail_bytes=thumb_bytes,
            source_path=source,
            fingerprint=fingerprint,
        )

    def _make_panorama_thumbnail(self, source: Path) -> Optional[bytes]:
        if sys.platform == "darwin" and Path("/usr/bin/sips").is_file():
            tmp_thumb = self._cache_dir / f".thumb-{uuid.uuid4().hex[:10]}.jpg"
            try:
                proc = subprocess.run(
                    [
                        "/usr/bin/sips",
                        "-s",
                        "format",
                        "jpeg",
                        "-Z",
                        "640",
                        str(source),
                        "--out",
                        str(tmp_thumb),
                    ],
                    capture_output=True,
                    timeout=10,
                    check=False,
                )
                if proc.returncode == 0 and tmp_thumb.is_file():
                    return tmp_thumb.read_bytes()
            except (OSError, subprocess.SubprocessError):
                pass
            finally:
                if tmp_thumb.exists():
                    tmp_thumb.unlink()
        try:
            if source.stat().st_size <= 2 * 1024 * 1024:
                return source.read_bytes()
        except OSError:
            pass
        return None

    def manifest_payload(self, *, server_id: str, server_name: str) -> Dict[str, Any]:
        with self._lock:
            # Keep failed candidates in local diagnostics only. HTTP and SSE
            # must agree when a formerly valid revision becomes invalid.
            items = [
                record.manifest_entry() for _, record in sorted(self._records.items())
                if record.status == "ready" and record.archive_file is not None
            ]
        return {
            "protocolVersion": PROTOCOL_VERSION,
            "serverID": server_id,
            "serverName": server_name,
            "items": items,
        }

    def archive_path(self, item_id: str, revision: str) -> Optional[Path]:
        with self._lock:
            path = self._archive_lookup.get((item_id, revision))
        if path is not None and path.is_file():
            return path
        return None

    def thumbnail_bytes(self, item_id: str, revision: str) -> Optional[bytes]:
        with self._lock:
            return self._thumb_lookup.get((item_id, revision))


class EventBroker:
    """Thread-safe Server-Sent Events pub-sub fanout."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._subscribers = set()  # type: set

    def subscribe(self) -> "queue.Queue[str]":
        q = queue.Queue(maxsize=32)  # type: queue.Queue[str]
        with self._lock:
            self._subscribers.add(q)
        return q

    def unsubscribe(self, q: "queue.Queue[str]") -> None:
        with self._lock:
            self._subscribers.discard(q)

    def publish(self, event_name: str, payload: Dict[str, Any]) -> None:
        message = f"event: {event_name}\ndata: {json.dumps(payload, separators=(',', ':'))}\n\n"
        with self._lock:
            subscribers = list(self._subscribers)
        for q in subscribers:
            try:
                q.put_nowait(message)
            except queue.Full:
                try:
                    q.get_nowait()
                except queue.Empty:
                    pass
                try:
                    q.put_nowait(message)
                except queue.Full:
                    pass

    def close_all(self) -> None:
        with self._lock:
            subscribers = list(self._subscribers)
        for q in subscribers:
            try:
                q.put_nowait("")
            except queue.Full:
                pass


def default_local_hostname() -> str:
    if sys.platform == "darwin":
        try:
            proc = subprocess.run(
                ["/usr/sbin/scutil", "--get", "LocalHostName"],
                capture_output=True,
                text=True,
                timeout=2,
                check=False,
            )
            local_name = proc.stdout.strip()
            if local_name:
                return f"{local_name}.local"
        except OSError:
            pass
    host = socket.gethostname().strip()
    if host and not host.endswith(".local") and "." not in host:
        return f"{host}.local"
    return host or "localhost"


class BonjourAdvertiser:
    """Publishes _locus-preview._tcp via macOS's built-in dns-sd."""
    service_type = BONJOUR_SERVICE_TYPE

    def __init__(self, *, server_id: str, server_name: str, port: int) -> None:
        self._server_id = server_id
        self._server_name = server_name
        self._port = port
        self._proc = None  # type: Optional[subprocess.Popen[bytes]]

    def start(self) -> bool:
        dns_sd = Path("/usr/bin/dns-sd")
        if not dns_sd.is_file():
            return False
        local_host = default_local_hostname()
        cmd = [
            str(dns_sd),
            "-R",
            self._server_name,
            self.service_type,
            "local",
            str(self._port),
            f"v={PROTOCOL_VERSION}",
            f"id={self._server_id}",
            f"name={self._server_name}",
            f"host={local_host}",
            f"port={self._port}",
        ]
        try:
            self._proc = subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return True
        except OSError:
            return False

    def stop(self) -> None:
        proc = self._proc
        self._proc = None
        if proc is None:
            return
        try:
            proc.terminate()
            proc.wait(timeout=2)
        except (OSError, subprocess.SubprocessError):
            try:
                proc.kill()
            except OSError:
                pass


class PreviewFeedbackStore:
    """Stores remote Locus Studio feedback rounds under `<watch_root>/_feedback/`."""

    def __init__(self, watch_paths: Sequence[Path], *, log: Callable[[str], None]) -> None:
        self._root = self._resolve_feedback_root(watch_paths)
        self._log = log
        self._lock = threading.Lock()

    @property
    def root(self) -> Path:
        return self._root

    @staticmethod
    def _resolve_feedback_root(watch_paths: Sequence[Path]) -> Path:
        for path in watch_paths:
            resolved = path.expanduser()
            if resolved.is_dir():
                return resolved / "_feedback"
            if resolved.parent.is_dir():
                return resolved.parent / "_feedback"
        return DEFAULT_PREVIEW_DIR / "_feedback"

    @staticmethod
    def sanitize_slug(raw: str) -> str:
        cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", str(raw or "")).strip("-.")
        if not cleaned or cleaned in (".", "..") or ".." in cleaned:
            return "unnamed-target"
        return cleaned

    @staticmethod
    def _format_markdown(doc: Dict[str, Any], round_dir: Path) -> str:
        target = doc.get("target") or {}
        lines = [
            f"# Locus Studio Feedback — {target.get('name', target.get('id', 'Target'))} (`{target.get('id', '')}`)",
            "",
            f"- **Disposition:** `{doc.get('disposition', 'changes_requested')}`",
            f"- **Round:** `{doc.get('roundID', '')}` ({doc.get('createdAt', '')})",
            f"- **Target Kind:** `{target.get('kind', 'room')}`",
        ]
        if target.get("sourcePath"):
            lines.append(f"- **Source:** `{target['sourcePath']}`")
        if target.get("revision"):
            lines.append(f"- **Revision:** `{target['revision']}`")
        lines.append(f"- **Feedback Folder:** `{round_dir}`")
        overall = str(doc.get("overallComment") or "").strip()
        if overall:
            lines.extend(["", "## Overall Comment", overall])
        for name in doc.get("attachments", []):
            lines.append(f"- **Attachment:** `{round_dir / name}`")
        for item in doc.get("items") or []:
            lines.extend(["", f"## Item {item.get('index', 0)}"])
            comment = str(item.get("comment") or "").strip()
            if comment:
                lines.append(comment)
            lines.append(f"- **Annotated PNG:** `{round_dir / str(item.get('annotatedImage', ''))}`")
            lines.append(f"- **Clean PNG:** `{round_dir / str(item.get('cleanImage', ''))}`")
            for name in item.get("attachments", []):
                lines.append(f"- **Attachment:** `{round_dir / name}`")
            scene = item.get("scene") or {}
            seat_title = scene.get("activeSeatTitle")
            seat_id = scene.get("activeSeatID") or ""
            seat_desc = f"{seat_title} (`{seat_id}`)" if seat_title else "none"
            lights_str = "on" if scene.get("isRoomLightsOn", True) else "off"
            ev = float(scene.get("roomBrightnessOffsetEV", 0.0))
            lines.append(
                f"- **Scene:** Room `{scene.get('roomID') or 'none'}` (visible={scene.get('isRoomVisible', True)}) "
                f"× View `{scene.get('viewID') or 'none'}`, Seat: {seat_desc}, Lights: {lights_str} ({ev:+.1f} EV)"
            )
            cam = item.get("camera") or {}
            pos = cam.get("worldPosition") or [0.0, 0.0, 0.0]
            lines.append(
                f"- **Camera ({cam.get('mode', 'look')}):** pos `[{pos[0]:.2f}, {pos[1]:.2f}, {pos[2]:.2f}]`, "
                f"yaw `{float(cam.get('yawDegrees', 0.0)):.1f}°`, "
                f"pitch `{float(cam.get('pitchDegrees', 0.0)):.1f}°`, "
                f"FOV `{float(cam.get('fovDegrees', 68.0)):.0f}°`"
            )
            markups = item.get("markups") or []
            if markups:
                lines.append("- **Markups:**")
                for m in markups:
                    vd = m.get("viewDirection") or {}
                    uv = vd.get("panoramaUV") or [0.5, 0.5]
                    detail = (
                        f"  - **#{m.get('number', 0)} ({m.get('kind', 'circle')})** — "
                        f"View ray yaw `{vd.get('yawDegrees', 0)}°`, pitch `{vd.get('pitchDegrees', 0)}°`, "
                        f"panorama UV `[{uv[0]}, {uv[1]}]`"
                    )
                    hit = m.get("roomHit")
                    if isinstance(hit, dict):
                        detail += (
                            f" | Room hit `{hit.get('entityName', 'unnamed')}` "
                            f"@ local `{hit.get('roomLocalPosition', [])}` ({hit.get('distanceMeters', 0)}m)"
                        )
                    note = str(m.get("note") or "").strip()
                    if note:
                        detail += f" — {note}"
                    lines.append(detail)
        lines.append("")
        return "\n".join(lines)

    def write_round(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        target = payload.get("target")
        if not isinstance(target, dict) or not str(target.get("id") or "").strip():
            raise ValueError("missing target.id")

        disposition = str(payload.get("disposition") or "changes_requested")
        if disposition not in ("changes_requested", "approved", "notes"):
            raise ValueError("invalid disposition")

        target_id = str(target["id"]).strip()
        slug = self.sanitize_slug(target_id)
        created_at = utc_now_iso()
        stamp = created_at.replace(":", "-")
        round_id = f"{stamp}_{secrets.token_hex(3)}"

        files: Dict[str, bytes] = {}

        def attachments(source: Dict[str, Any], prefix: str) -> Dict[str, List[str]]:
            media = source.get("media", [])
            if not isinstance(media, list):
                raise ValueError("media must be a list")
            names = []
            for number, entry in enumerate(media, start=1):
                if not isinstance(entry, dict) or entry.get("kind") not in ("png", "mp4", "mov"):
                    raise ValueError("invalid attachment type")
                if not isinstance(entry.get("data"), str) or not entry["data"]:
                    raise ValueError("missing attachment data")
                name = f"{prefix}-attachment-{number}.{entry['kind']}"
                files[name] = base64.b64decode(entry["data"], validate=True)
                names.append(name)
            return {"attachments": names} if names else {}

        with self._lock:
            target_dir = self._root / slug
            round_dir = target_dir / "rounds" / round_id
            item_records: List[Dict[str, Any]] = []
            raw_items = payload.get("items") or []
            if not isinstance(raw_items, list):
                raise ValueError("items must be a list")

            for idx, raw_item in enumerate(raw_items, start=1):
                if not isinstance(raw_item, dict):
                    continue
                prefix = f"{idx:02d}"
                clean_name = f"{prefix}-clean.png"
                ann_name = f"{prefix}-annotated.png"

                clean_b64 = raw_item.get("cleanImageBase64")
                if isinstance(clean_b64, str) and clean_b64:
                    files[clean_name] = base64.b64decode(clean_b64)
                ann_b64 = raw_item.get("annotatedImageBase64")
                if isinstance(ann_b64, str) and ann_b64:
                    files[ann_name] = base64.b64decode(ann_b64)

                item_records.append(
                    {
                        "index": idx,
                        "comment": str(raw_item.get("comment") or "").strip(),
                        "annotatedImage": ann_name,
                        "cleanImage": clean_name,
                        "capturedAt": str(raw_item.get("capturedAt") or created_at),
                        "scene": raw_item.get("scene") or {},
                        "camera": raw_item.get("camera") or {},
                        "markups": raw_item.get("markups") or [],
                        **attachments(raw_item, prefix),
                    }
                )

            doc: Dict[str, Any] = {
                "schema": FEEDBACK_SCHEMA,
                "roundID": round_id,
                "createdAt": created_at,
                "disposition": disposition,
                "overallComment": str(payload.get("overallComment") or "").strip(),
                "target": {
                    "id": target_id,
                    "name": str(target.get("name") or target_id),
                    "kind": str(target.get("kind") or "room"),
                    "sourcePath": target.get("sourcePath"),
                    "revision": target.get("revision"),
                    "pairedRoomID": target.get("pairedRoomID"),
                    "pairedViewID": target.get("pairedViewID"),
                },
                "items": item_records,
                **attachments(payload, "round"),
            }

            round_dir.mkdir(parents=True, exist_ok=True)
            for name, data in files.items():
                (round_dir / name).write_bytes(data)

            json_path = round_dir / "feedback.json"
            md_path = round_dir / "feedback.md"
            markdown = self._format_markdown(doc, round_dir)
            json_path.write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            md_path.write_text(markdown, encoding="utf-8")

            latest = {
                "schema": FEEDBACK_LATEST_SCHEMA,
                "targetID": target_id,
                "targetKind": doc["target"]["kind"],
                "roundID": round_id,
                "roundPath": f"rounds/{round_id}",
                "feedbackJSON": f"rounds/{round_id}/feedback.json",
                "feedbackMarkdown": f"rounds/{round_id}/feedback.md",
                "disposition": disposition,
                "itemCount": len(item_records),
                "targetRevision": doc["target"].get("revision"),
                "createdAt": created_at,
            }
            latest_tmp = target_dir / "latest.json.tmp"
            latest_tmp.write_text(json.dumps(latest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            latest_tmp.replace(target_dir / "latest.json")

        self._log(f"[feedback] {slug} {disposition} ({len(item_records)} shots) -> {round_dir}")
        return {
            "roundID": round_id,
            "targetID": target_id,
            "roundPath": str(round_dir),
            "feedbackJSON": str(json_path),
            "feedbackMarkdown": str(md_path),
            "markdown": markdown,
        }

    def list_rounds(self, target_slug: str) -> Dict[str, Any]:
        slug = self.sanitize_slug(target_slug)
        rounds_dir = self._root / slug / "rounds"
        rounds: List[Dict[str, Any]] = []
        if rounds_dir.is_dir():
            for child in sorted(rounds_dir.iterdir(), key=lambda p: p.name, reverse=True):
                if not child.is_dir():
                    continue
                json_path = child / "feedback.json"
                if not json_path.is_file():
                    continue
                try:
                    doc = json.loads(json_path.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    continue
                agent_status = None
                status_path = child / "agent-status.json"
                if status_path.is_file():
                    try:
                        agent_status = json.loads(status_path.read_text(encoding="utf-8"))
                    except (OSError, ValueError):
                        agent_status = None
                rounds.append(
                    {
                        "roundPath": str(child),
                        "document": doc,
                        "agentStatus": agent_status,
                    }
                )
        return {"targetID": slug, "rounds": rounds}


class LocusPreviewHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(
        self,
        server_address: Tuple[str, int],
        *,
        pairing: PairingState,
        catalog: PreviewCatalogBuilder,
        events: EventBroker,
        feedback: PreviewFeedbackStore,
    ) -> None:
        self.pairing = pairing
        self.catalog = catalog
        self.events = events
        self.feedback = feedback
        super().__init__(server_address, _LocusPreviewRequestHandler)


class _LocusPreviewRequestHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server: LocusPreviewHTTPServer

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        # Quiet default stderr request noise; important events are logged explicitly.
        return

    def _send_json(self, status: int, payload: Dict[str, Any]) -> None:
        body = json.dumps(payload, indent=2, sort_keys=True).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _require_auth(self) -> bool:
        if self.server.pairing.is_authorized(self.headers.get("Authorization")):
            return True
        self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "unauthorized"})
        return False

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        route = unquote(parsed.path)

        if route == "/v1/health":
            self._send_json(
                HTTPStatus.OK,
                {
                    "protocolVersion": PROTOCOL_VERSION,
                    "serverID": self.server.pairing.server_id,
                    "serverName": self.server.pairing.server_name,
                    "requiresPairing": True,
                    "supportsFeedback": True,
                },
            )
            return

        if not self._require_auth():
            return

        if route == "/v1/manifest.json":
            payload = self.server.catalog.manifest_payload(
                server_id=self.server.pairing.server_id,
                server_name=self.server.pairing.server_name,
            )
            self._send_json(HTTPStatus.OK, payload)
            return

        if route == "/v1/events":
            self._handle_sse()
            return

        archive_match = re.fullmatch(r"/v1/archives/([^/]+)/([0-9a-fA-F]{8,128})\.[A-Za-z0-9]+", route)
        if archive_match:
            item_id, revision = archive_match.group(1), archive_match.group(2)
            archive_path = self.server.catalog.archive_path(item_id, revision)
            if archive_path is None:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "archive_not_found"})
                return
            self._stream_file(archive_path, "application/octet-stream")
            return

        thumb_match = re.fullmatch(r"/v1/thumbs/([^/]+)/([0-9a-fA-F]{8,128})\.jpg", route)
        if thumb_match:
            item_id, revision = thumb_match.group(1), thumb_match.group(2)
            thumb = self.server.catalog.thumbnail_bytes(item_id, revision)
            if thumb is None:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "thumbnail_not_found"})
                return
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "image/jpeg")
            self.send_header("Content-Length", str(len(thumb)))
            self.send_header("Cache-Control", "public, max-age=3600")
            self.end_headers()
            self.wfile.write(thumb)
            return

        feedback_match = re.fullmatch(r"/v1/feedback/([^/]+)", route)
        if feedback_match:
            slug = feedback_match.group(1)
            self._send_json(HTTPStatus.OK, self.server.feedback.list_rounds(slug))
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": "not_found"})

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        route = unquote(parsed.path)
        if route in ("/v1/feedback", "/v1/feedback-media"):
            self._handle_post_feedback()
            return
        if route != "/v1/pair":
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "not_found"})
            return

        try:
            length = int(self.headers.get("Content-Length") or "0")
        except ValueError:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "invalid_content_length"})
            return
        if length <= 0 or length > MAX_PAIR_BODY_BYTES:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "invalid_body_size"})
            return

        try:
            raw = self.rfile.read(length)
            body = json.loads(raw.decode("utf-8"))
        except (OSError, ValueError):
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "invalid_json"})
            return

        if not isinstance(body, dict):
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "invalid_json"})
            return

        pin = body.get("pin")
        device_name = str(body.get("deviceName") or "Apple Vision Pro")
        token = self.server.pairing.pair(str(pin or ""), device_name)
        if token is None:
            self._send_json(HTTPStatus.FORBIDDEN, {"error": "invalid_pin"})
            return

        self._send_json(
            HTTPStatus.OK,
            {
                "protocolVersion": PROTOCOL_VERSION,
                "serverID": self.server.pairing.server_id,
                "serverName": self.server.pairing.server_name,
                "token": token,
            },
        )

    def _handle_post_feedback(self) -> None:
        if not self._require_auth():
            return
        try:
            length = int(self.headers.get("Content-Length") or "0")
        except ValueError:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "invalid_content_length"})
            return
        if length <= 0 or length > MAX_FEEDBACK_BODY_BYTES:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "invalid_body_size"})
            return
        try:
            raw = self.rfile.read(length)
            body = json.loads(raw.decode("utf-8"))
        except (OSError, ValueError):
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "invalid_json"})
            return
        if not isinstance(body, dict):
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "invalid_json"})
            return
        try:
            result = self.server.feedback.write_round(body)
        except (ValueError, OSError) as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return
        self.server.events.publish(
            "feedback",
            {
                "targetID": result["targetID"],
                "roundID": result["roundID"],
                "roundPath": result["roundPath"],
            },
        )
        self._send_json(HTTPStatus.OK, result)

    def _stream_file(self, path: Path, content_type: str) -> None:
        try:
            size = path.stat().st_size
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(size))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            with path.open("rb") as handle:
                while True:
                    chunk = handle.read(STREAM_CHUNK_BYTES)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
        except (BrokenPipeError, ConnectionResetError):
            return

    def _handle_sse(self) -> None:
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self.end_headers()

        subscriber = self.server.events.subscribe()
        try:
            initial = self.server.catalog.manifest_payload(
                server_id=self.server.pairing.server_id,
                server_name=self.server.pairing.server_name,
            )
            first = f"event: manifest\ndata: {json.dumps(initial, separators=(',', ':'))}\n\n"
            self.wfile.write(first.encode("utf-8"))
            self.wfile.flush()

            while True:
                try:
                    message = subscriber.get(timeout=SSE_HEARTBEAT_SECONDS)
                except queue.Empty:
                    self.wfile.write(b": keepalive\n\n")
                    self.wfile.flush()
                    continue
                if message == "":
                    break
                self.wfile.write(message.encode("utf-8"))
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            return
        finally:
            self.server.events.unsubscribe(subscriber)


class PreviewServerRuntime:
    """High-level controller combining catalog watcher, HTTP server, and Bonjour."""

    def __init__(
        self,
        watch_paths: Sequence[Path],
        *,
        host: str = "0.0.0.0",
        port: int = 0,
        server_name: Optional[str] = None,
        state_dir: Optional[Path] = None,
        cache_dir: Optional[Path] = None,
        fixed_pin: Optional[str] = None,
        poll_interval: float = 0.5,
        enable_bonjour: bool = True,
        current_app_version: str = DEFAULT_APP_VERSION,
        log: Optional[Callable[[str], None]] = None,
    ) -> None:
        self._log = log or (lambda msg: print(msg, flush=True))
        self._owns_cache_dir = cache_dir is None
        self._cache_dir = cache_dir or Path(tempfile.mkdtemp(prefix="locus-preview-"))
        self._state_dir = state_dir or (Path.home() / ".config" / "locus-preview")
        self._poll_interval = max(0.1, poll_interval)
        self._enable_bonjour = enable_bonjour
        self._status_file = self._state_dir / "published-status.json"

        self.pairing = PairingState(
            self._state_dir,
            server_name=server_name,
            fixed_pin=fixed_pin,
        )
        self.events = EventBroker()
        self.catalog = PreviewCatalogBuilder(
            watch_paths,
            cache_dir=self._cache_dir,
            current_app_version=current_app_version,
            on_change=self._publish_manifest_event,
            log=self._log,
        )
        self.feedback = PreviewFeedbackStore(watch_paths, log=self._log)
        self.httpd = LocusPreviewHTTPServer(
            (host, port),
            pairing=self.pairing,
            catalog=self.catalog,
            events=self.events,
            feedback=self.feedback,
        )
        self._bonjour = None  # type: Optional[BonjourAdvertiser]
        self._stop_event = threading.Event()
        self._http_thread = None  # type: Optional[threading.Thread]
        self._watch_thread = None  # type: Optional[threading.Thread]

    @property
    def port(self) -> int:
        return int(self.httpd.server_address[1])

    def _publish_manifest_event(self) -> None:
        self._write_published_status()
        payload = self.catalog.manifest_payload(
            server_id=self.pairing.server_id,
            server_name=self.pairing.server_name,
        )
        self.events.publish("manifest", payload)

    def _write_published_status(self) -> None:
        """Write a non-secret status snapshot (no tokens or PINs) matching Locus Studio."""
        records = self.catalog.records_snapshot()
        payload = {
            "protocolVersion": PROTOCOL_VERSION,
            "serverID": self.pairing.server_id,
            "serverName": self.pairing.server_name,
            "port": self.port,
            "updatedAt": utc_now_iso(),
            "items": [
                {
                    "itemID": rec.item_id,
                    "sourcePath": str(rec.source_path),
                    "sourceSHA256": rec.source_sha256,
                    "sourceFileName": rec.source_path.name,
                    "kind": rec.kind,
                    "title": rec.title,
                    "sourceFormat": rec.source_format,
                    "revision": rec.revision,
                    "byteCount": rec.byte_count,
                    "status": rec.status,
                    "validationError": rec.validation_error,
                    "updatedAt": rec.updated_at,
                }
                for rec in records
            ],
        }
        tmp = self._status_file.parent / f".{self._status_file.name}.{uuid.uuid4().hex}.tmp"
        try:
            self._status_file.parent.mkdir(parents=True, exist_ok=True)
            tmp.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            os.replace(str(tmp), str(self._status_file))
        except OSError:
            if tmp.exists():
                try:
                    tmp.unlink()
                except OSError:
                    pass

    def start(self) -> None:
        self.catalog.scan_once()
        self._write_published_status()
        self._http_thread = threading.Thread(
            target=self.httpd.serve_forever,
            kwargs={"poll_interval": 0.2},
            daemon=True,
            name="locus-preview-http",
        )
        self._http_thread.start()

        if self._enable_bonjour:
            self._bonjour = BonjourAdvertiser(
                server_id=self.pairing.server_id,
                server_name=self.pairing.server_name,
                port=self.port,
            )
            self._bonjour.start()

        self._watch_thread = threading.Thread(
            target=self._watch_loop,
            daemon=True,
            name="locus-preview-watch",
        )
        self._watch_thread.start()

    def _watch_loop(self) -> None:
        while not self._stop_event.wait(self._poll_interval):
            try:
                self.catalog.scan_once()
            except Exception as error:  # pragma: no cover - defensive watch loop
                self._log(f"[watch error] {error}")

    def stop(self) -> None:
        self._stop_event.set()
        if self._bonjour is not None:
            self._bonjour.stop()
        self.events.close_all()
        self.httpd.shutdown()
        self.httpd.server_close()
        if self._watch_thread is not None:
            self._watch_thread.join(timeout=2)
        if self._http_thread is not None:
            self._http_thread.join(timeout=2)
        if self._owns_cache_dir:
            shutil.rmtree(self._cache_dir, ignore_errors=True)


STUDIO_SANDBOX_PREVIEW_DIR = (
    Path.home()
    / "Library"
    / "Containers"
    / "com.enterlocus.studio"
    / "Data"
    / "Documents"
    / "LocusPreview"
)


def default_preview_dir() -> Path:
    configured = os.environ.get(DEFAULT_PREVIEW_DIR_ENV, "").strip()
    if configured:
        return Path(configured).expanduser()
    if STUDIO_SANDBOX_PREVIEW_DIR.exists():
        return STUDIO_SANDBOX_PREVIEW_DIR
    return DEFAULT_PREVIEW_DIR


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Serve local Locus Rooms and Views over Wi-Fi for instant Vision Pro preview."
    )
    parser.add_argument(
        "paths",
        nargs="*",
        type=Path,
        help=(
            "Room/View folders, workspace directories, .locusplace/.zip files, or 2:1 panoramas. "
            f"Defaults to ${DEFAULT_PREVIEW_DIR_ENV} or ~/LocusPreview."
        ),
    )
    parser.add_argument("--host", default="0.0.0.0", help="Bind address (default: 0.0.0.0).")
    parser.add_argument("--port", type=int, default=0, help="TCP port (default: automatic).")
    parser.add_argument("--name", default=None, help="Display name shown in Locus on Vision Pro.")
    parser.add_argument("--pin", default=None, help="Optional fixed 6-digit pairing PIN (for local testing).")
    parser.add_argument("--state-dir", type=Path, default=None, help="Directory for server identity and paired tokens.")
    parser.add_argument("--poll-interval", type=float, default=0.5, help="Filesystem watch interval in seconds.")
    parser.add_argument("--no-bonjour", action="store_true", help="Disable Bonjour advertisement.")
    parser.add_argument(
        "--current-app-version",
        default=DEFAULT_APP_VERSION,
        help="Maximum minimumAppVersion accepted during local validation.",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Pack and validate the given paths once without starting the HTTP/Bonjour server, then exit.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="With --check, print a JSON summary of every discovered preview item.",
    )
    return parser.parse_args(argv)


def run_check(
    watch_paths: Sequence[Path],
    *,
    current_app_version: str = DEFAULT_APP_VERSION,
    as_json: bool = False,
) -> int:
    """One-shot local preview validation matching the live server pipeline."""
    cache_dir = Path(tempfile.mkdtemp(prefix="locus-preview-check-"))
    logs = []  # type: List[str]
    try:
        builder = PreviewCatalogBuilder(
            watch_paths,
            cache_dir=cache_dir,
            current_app_version=current_app_version,
            log=logs.append,
        )
        builder.scan_once()
        records = builder.records_snapshot()
    finally:
        shutil.rmtree(cache_dir, ignore_errors=True)

    items = [
        {
            "itemID": rec.item_id,
            "sourcePath": str(rec.source_path),
            "sourceFileName": rec.source_path.name,
            "kind": rec.kind,
            "title": rec.title,
            "sourceFormat": rec.source_format,
            "revision": rec.revision,
            "byteCount": rec.byte_count,
            "status": rec.status,
            "validationError": rec.validation_error,
        }
        for rec in records
    ]
    invalid = [item for item in items if item["status"] != "ready"]
    ok = bool(items) and not invalid
    payload = {
        "ok": ok,
        "currentAppVersion": current_app_version,
        "checkedCount": len(items),
        "readyCount": len(items) - len(invalid),
        "invalidCount": len(invalid),
        "items": items,
    }
    if as_json:
        print(json.dumps(payload, indent=2, sort_keys=True))
    else:
        if not items:
            print("FAIL: No previewable Rooms, Views, Scenes, archives, or 2:1 panoramas found.")
        else:
            for item in items:
                if item["status"] == "ready":
                    print(
                        f"READY   [{item['kind']:8s}] {item['title']} ({item['itemID']}) "
                        f"format={item['sourceFormat']} bytes={item['byteCount']:,}"
                    )
                else:
                    print(
                        f"INVALID [{item['kind']:8s}] {item['title']} ({item['itemID']}): "
                        f"{item['validationError']}"
                    )
            if ok:
                print(
                    f"PASS: {len(items)} preview item(s) validated for Locus {current_app_version}."
                )
            else:
                print(
                    f"FAIL: {len(invalid)} of {len(items)} preview item(s) failed validation."
                )
    return 0 if ok else 1


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    watch_paths = list(args.paths)
    if not watch_paths:
        default_dir = default_preview_dir()
        default_dir.mkdir(parents=True, exist_ok=True)
        watch_paths = [default_dir]
    missing = [str(p) for p in watch_paths if not p.expanduser().exists()]
    if missing:
        print(f"Error: path does not exist: {', '.join(missing)}", file=sys.stderr)
        return 2
    if args.check:
        return run_check(
            watch_paths,
            current_app_version=args.current_app_version,
            as_json=args.json,
        )
    if args.pin is not None and not re.fullmatch(r"\d{6}", args.pin):
        print("Error: --pin must be exactly 6 digits.", file=sys.stderr)
        return 2

    runtime = PreviewServerRuntime(
        watch_paths,
        host=args.host,
        port=args.port,
        server_name=args.name,
        state_dir=args.state_dir,
        fixed_pin=args.pin,
        poll_interval=args.poll_interval,
        enable_bonjour=not args.no_bonjour,
        current_app_version=args.current_app_version,
    )
    runtime.start()

    print("")
    print(f"Locus Local Preview — {runtime.pairing.server_name}")
    print(f"  Address:  http://{default_local_hostname()}:{runtime.port} (Bonjour: {BONJOUR_SERVICE_TYPE})")
    print(f"  ServerID: {runtime.pairing.server_id}")
    print(f"  Pair PIN: {runtime.pairing.current_pin}  (paired headsets: {runtime.pairing.paired_device_count()})")
    print("  Watching:")
    for p in watch_paths:
        print(f"    • {p.expanduser().resolve()}")
    print("  Press Ctrl+C to stop.")
    print("")

    stop_requested = threading.Event()

    def handle_signal(signum: int, frame: object) -> None:
        stop_requested.set()

    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)

    try:
        while not stop_requested.wait(0.5):
            pass
    finally:
        print("\nStopping Locus Local Preview...")
        runtime.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
