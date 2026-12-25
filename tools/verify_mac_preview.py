#!/usr/bin/env python3
"""Post-publish self-check for Locus Mac Live Preview (Locus Studio / locus_preview.py).

Verifies that a View, Room, Scene, flat archive, or 2:1 panorama published to
Mac Live Preview will actually open cleanly on Apple Vision Pro:

  Stage 1 — File & App Sandbox safety (rejects external symlinks into Locus
            Studio's sandbox container, partial/temp files, and corrupt ZIPs).
  Stage 2 — Package validation & target app-version / capability parity
            (validates against the real target Locus version, not 99.0.0, and
            when run inside the Locus repo verifies CatalogV2 capability parity).
  Stage 3 — Live Mac Preview server pickup (queries local Locus Studio /
            locus_preview.py health and non-secret published-status.json to
            confirm the live server scanned the exact bytes as status=ready).
  Stage 4 — Optional real visionOS Simulator check (--simulator): launches
            Locus Dev with --verify-local-preview to run the exact Swift
            LocalPreviewStager + LocalPackageCatalogStore + applyLocalPreview
            pipeline and catches any Python/Swift validator drift.

Compatible with macOS system Python 3.9+ with zero third-party dependencies.
Works both inside the Locus repository (scripts/verify_mac_preview.py) and as a
standalone public creator tool (tools/verify_mac_preview.py in locus-support).
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple
import urllib.error
import urllib.request
import uuid
import zipfile

TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import locus_preview  # noqa: E402
import validate_locus_asset  # noqa: E402
import validate_locusplace  # noqa: E402

STUDIO_RELEASE_CONTAINER = (
    Path.home() / "Library" / "Containers" / "com.enterlocus.studio" / "Data"
)
STUDIO_DEBUG_CONTAINER = (
    Path.home() / "Library" / "Containers" / "com.enterlocus.studio.development" / "Data"
)
STUDIO_DROP_DIR = STUDIO_RELEASE_CONTAINER / "Documents" / "LocusPreview"
DEFAULT_SERVER_URL = "http://127.0.0.1:48420"
DEFAULT_DEV_BUNDLE_ID = "com.enterlocus.locus.development"
DEFAULT_SIM_CAP = 8
FALLBACK_PUBLIC_APP_VERSION = "2.0.0"


def _repo_root() -> Optional[Path]:
    candidate = TOOLS_DIR.parent
    if (candidate / "viewer" / "LocusViewer").is_dir():
        return candidate
    return None


def _default_studio_status_candidates() -> List[Path]:
    return [
        STUDIO_RELEASE_CONTAINER
        / "Library"
        / "Application Support"
        / "LocusStudio"
        / "PreviewServer"
        / "published-status.json",
        STUDIO_DEBUG_CONTAINER
        / "Library"
        / "Application Support"
        / "LocusStudio"
        / "PreviewServer"
        / "published-status.json",
        Path.home() / ".config" / "locus-preview" / "published-status.json",
    ]


def resolve_target_app_version(
    explicit_version: Optional[str],
    lane: str,
    repo_root: Optional[Path] = None,
) -> Tuple[str, str]:
    """Return (version, source_description)."""
    if explicit_version:
        return explicit_version.strip(), "explicit --app-version"
    root = repo_root if repo_root is not None else _repo_root()
    if root is not None:
        if lane == "release":
            rel_file = root / "release" / "release-version.json"
            if rel_file.is_file():
                data = json.loads(rel_file.read_text(encoding="utf-8"))
                ver = str(data.get("publicVersion") or "").strip()
                if ver:
                    return ver, "release/release-version.json"
        dev_file = root / "release" / "dev-store-version.json"
        if dev_file.is_file():
            data = json.loads(dev_file.read_text(encoding="utf-8"))
            ver = str(((data.get("lanes") or {}).get("current") or {}).get("publicVersion") or "").strip()
            if ver:
                return ver, "release/dev-store-version.json (live Dev TestFlight)"
        dev_plan = root / "release" / "development-version.json"
        if dev_plan.is_file():
            data = json.loads(dev_plan.read_text(encoding="utf-8"))
            ver = str(data.get("plannedPublicVersion") or "").strip()
            if ver:
                return ver, "release/development-version.json"
    # Public locus-support checkout fallback: inspect data/latest-release.json if present.
    support_root = TOOLS_DIR.parent
    for candidate in (
        support_root / "data" / "release.json",
        support_root / "data" / "latest-release.json",
    ):
        if candidate.is_file():
            try:
                data = json.loads(candidate.read_text(encoding="utf-8"))
                ver = str(data.get("appVersion") or data.get("publicVersion") or data.get("version") or "").strip()
                if ver and re.fullmatch(r"\d+\.\d+(?:\.\d+)?", ver):
                    return ver, str(candidate.relative_to(support_root))
            except (OSError, ValueError):
                pass
    return FALLBACK_PUBLIC_APP_VERSION, "default public Locus version (override with --app-version)"


def _is_inside_dir(path: Path, parent: Path) -> bool:
    try:
        path.resolve().relative_to(parent.resolve())
        return True
    except (OSError, ValueError):
        return False


def _is_in_preview_drop_folder(target: Path) -> bool:
    parent = target.parent
    candidates = [STUDIO_DROP_DIR, STUDIO_DEBUG_CONTAINER / "Documents" / "LocusPreview", Path.home() / "LocusPreview"]
    env_dir = os.environ.get("LOCUS_PREVIEW_DIR", "").strip()
    if env_dir:
        candidates.append(Path(env_dir).expanduser())
    for root in candidates:
        if root.exists():
            if _is_inside_dir(parent, root) or parent.resolve() == root.resolve():
                return True
    return False


def check_file_safety(target: Path) -> Dict[str, Any]:
    """Stage 1: verify file presence, sandbox symlink safety, non-temp name, and ZIP integrity."""
    raw = target.expanduser()
    if not raw.exists() and not raw.is_symlink():
        return {"status": "fail", "error": f"Path does not exist: {raw}"}

    if raw.name.startswith(".") or raw.name.endswith(".tmp"):
        return {
            "status": "fail",
            "error": f"Target looks like a hidden or partial staging file ({raw.name}); complete atomic mv before verifying.",
        }

    # Check Locus Studio App Sandbox symlink trap:
    # A symlink sitting inside Locus Studio's drop folder whose target resolves outside
    # the container will fail with EPERM inside macOS App Sandbox.
    parent_resolved = raw.parent.resolve() if raw.parent.exists() else raw.parent
    in_studio_sandbox = (
        STUDIO_RELEASE_CONTAINER.exists()
        and _is_inside_dir(parent_resolved, STUDIO_RELEASE_CONTAINER)
    ) or (
        STUDIO_DEBUG_CONTAINER.exists()
        and _is_inside_dir(parent_resolved, STUDIO_DEBUG_CONTAINER)
    )
    if raw.is_symlink():
        try:
            resolved_target = raw.resolve(strict=True)
        except OSError:
            return {"status": "fail", "error": f"Broken symlink: {raw}"}
        if in_studio_sandbox:
            container_root = (
                STUDIO_RELEASE_CONTAINER
                if _is_inside_dir(parent_resolved, STUDIO_RELEASE_CONTAINER)
                else STUDIO_DEBUG_CONTAINER
            )
            if not _is_inside_dir(resolved_target, container_root):
                return {
                    "status": "fail",
                    "error": (
                        f"External symlink blocked by Locus Studio App Sandbox ({raw} -> {resolved_target}). "
                        "Copy as a real file using atomic APFS clone (`cp -c <src> <dir>/.<name>.tmp && mv -f ...`)."
                    ),
                }

    resolved = raw.resolve()
    if resolved.is_dir():
        return {
            "status": "pass",
            "path": str(resolved),
            "isDirectory": True,
            "byteCount": 0,
        }

    byte_count = resolved.stat().st_size
    if byte_count <= 0:
        return {"status": "fail", "error": f"File is empty (0 bytes): {resolved}"}

    suffix = resolved.suffix.lower()
    if suffix in locus_preview.ARCHIVE_EXTENSIONS:
        try:
            with zipfile.ZipFile(resolved, "r") as zf:
                bad_member = zf.testzip()
                if bad_member is not None:
                    return {
                        "status": "fail",
                        "error": f"Corrupt ZIP CRC in member '{bad_member}' of {resolved.name}",
                    }
        except (OSError, zipfile.BadZipFile) as error:
            return {"status": "fail", "error": f"Unreadable ZIP archive {resolved.name}: {error}"}

    return {
        "status": "pass",
        "path": str(resolved),
        "isDirectory": False,
        "byteCount": byte_count,
    }


def _parse_supported_capabilities(repo_root: Path) -> Optional[Set[str]]:
    catalog_v2_swift = repo_root / "viewer" / "LocusViewer" / "Library" / "CatalogV2.swift"
    if not catalog_v2_swift.is_file():
        return None
    text = catalog_v2_swift.read_text(encoding="utf-8")
    anchor = "static let capabilities: Set<String>"
    start = text.find(anchor)
    if start < 0:
        return None
    bracket_open = text.find("[", start)
    bracket_close = text.find("]", bracket_open)
    if bracket_open < 0 or bracket_close < 0:
        return None
    block = text[bracket_open : bracket_close + 1]
    return set(re.findall(r'"(locus\.[^"]+)"', block))


def _check_internal_capability_parity(
    archive_path: Path, repo_root: Path
) -> Tuple[Optional[List[str]], Optional[str]]:
    """Return (required_capabilities, error_message) using publish_library_v2 + CatalogV2.swift."""
    supported = _parse_supported_capabilities(repo_root)
    if supported is None:
        return None, None
    try:
        with zipfile.ZipFile(archive_path, "r") as zf:
            if "locusplace.json" not in zf.namelist():
                return None, None
            envelope = json.loads(zf.read("locusplace.json").decode("utf-8"))
    except (OSError, ValueError, zipfile.BadZipFile):
        return None, None

    contents = envelope.get("contents") or {}
    dest_ids = contents.get("destinationIDs") or []
    space_ids = contents.get("spaceIDs") or []
    exp_ids = contents.get("experienceIDs") or []
    scene_ids = contents.get("sceneIDs") or []
    # publish_library_v2.derive_package covers single-View and single-Room archives with thumbnails.
    if scene_ids or exp_ids or (len(dest_ids) + len(space_ids) != 1):
        return None, None

    try:
        with zipfile.ZipFile(archive_path, "r") as zf:
            if dest_ids:
                manifest = json.loads(
                    zf.read(f"catalog/destinations/{dest_ids[0]}/destination.json").decode("utf-8")
                )
            else:
                manifest = json.loads(
                    zf.read(f"catalog/spaces/{space_ids[0]}/space.json").decode("utf-8")
                )
            if not manifest.get("thumbnail"):
                return None, None
    except (OSError, KeyError, ValueError, zipfile.BadZipFile):
        return None, None

    try:
        import publish_library_v2  # type: ignore

        facts, _ = publish_library_v2.derive_package(
            envelope["packageID"],
            {"contentVersion": envelope["contentVersion"]},
            archive_path,
        )
    except Exception as error:
        return None, f"Catalog capability derivation failed: {error}"

    required = sorted(set(facts.get("mediaCapabilities") or []))
    unsupported = [cap for cap in required if cap not in supported]
    if unsupported:
        return required, (
            "Archive requires capabilities not supported by viewer/LocusViewer/Library/CatalogV2.swift: "
            + ", ".join(unsupported)
        )
    return required, None


def check_package_validation(
    target: Path,
    *,
    app_version: str,
    version_source: str,
    repo_root: Optional[Path] = None,
) -> Dict[str, Any]:
    """Stage 2: validate archive/directory/panorama against target app version and capabilities."""
    resolved = target.expanduser().resolve()
    cache_dir = Path(tempfile.mkdtemp(prefix="locus-verify-preview-"))
    try:
        builder = locus_preview.PreviewCatalogBuilder(
            [resolved],
            cache_dir=cache_dir,
            current_app_version=app_version,
            log=lambda _msg: None,
        )
        builder.scan_once()
        records = builder.records_snapshot()
        if not records:
            return {
                "status": "fail",
                "appVersion": app_version,
                "versionSource": version_source,
                "error": f"No previewable Package-v2, flat Room/View, archive, or 2:1 panorama found at {resolved}",
            }

        invalid = [rec for rec in records if rec.status != "ready"]
        if invalid:
            first = invalid[0]
            return {
                "status": "fail",
                "appVersion": app_version,
                "versionSource": version_source,
                "itemID": first.item_id,
                "kind": first.kind,
                "title": first.title,
                "sourceFormat": first.source_format,
                "error": first.validation_error or "Validation failed",
            }

        rec = records[0]
        extra = {}  # type: Dict[str, Any]
        effective_archive = rec.archive_file
        if (
            effective_archive is not None
            and rec.source_format == "locusplace"
            and effective_archive.is_file()
        ):
            with zipfile.ZipFile(effective_archive, "r") as zf:
                if "locusplace.json" in zf.namelist():
                    env = json.loads(zf.read("locusplace.json").decode("utf-8"))
                    extra["packageID"] = env.get("packageID")
                    extra["contentVersion"] = env.get("contentVersion")
                    extra["minimumAppVersion"] = env.get("minimumAppVersion")

            root = repo_root if repo_root is not None else _repo_root()
            if root is not None:
                caps, cap_err = _check_internal_capability_parity(effective_archive, root)
                if caps is not None:
                    extra["requiredCapabilities"] = caps
                if cap_err is not None:
                    return {
                        "status": "fail",
                        "appVersion": app_version,
                        "versionSource": version_source,
                        "itemID": rec.item_id,
                        "kind": rec.kind,
                        "title": rec.title,
                        "sourceFormat": rec.source_format,
                        "error": cap_err,
                        **extra,
                    }

        return {
            "status": "pass",
            "appVersion": app_version,
            "versionSource": version_source,
            "itemID": rec.item_id,
            "kind": rec.kind,
            "title": rec.title,
            "sourceFormat": rec.source_format,
            "revision": rec.revision,
            "byteCount": rec.byte_count,
            **extra,
        }
    finally:
        shutil.rmtree(cache_dir, ignore_errors=True)


def _fetch_server_health(server_url: str, timeout: float = 2.0) -> Optional[Dict[str, Any]]:
    url = server_url.rstrip("/") + "/v1/health"
    req = urllib.request.Request(url, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status != 200:
                return None
            return json.loads(resp.read().decode("utf-8"))
    except (OSError, ValueError, urllib.error.URLError):
        return None


def _load_status_snapshot(
    status_file: Optional[Path], server_id: Optional[str]
) -> Tuple[Optional[Path], Optional[Dict[str, Any]]]:
    candidates = [status_file] if status_file is not None else _default_studio_status_candidates()
    matched_any = None  # type: Optional[Tuple[Path, Dict[str, Any]]]
    for path in candidates:
        if not path.is_file():
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(data, dict):
            continue
        if server_id and data.get("serverID") == server_id:
            return path, data
        if not server_id and matched_any is None:
            matched_any = (path, data)
    if matched_any is not None:
        return matched_any
    return None, None


def _watching_studios(target: Path) -> List[Dict[str, Any]]:
    """Status snapshots of every preview server that watches the target's folder."""
    watching = []
    for path in _default_studio_status_candidates():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        roots = data.get("watchedRoots") if isinstance(data, dict) else None
        if isinstance(roots, list) and any(_is_inside_dir(target, Path(str(root))) for root in roots):
            watching.append(data)
    return watching


def _match_status_item(
    snapshot: Dict[str, Any], target: Path
) -> Optional[Dict[str, Any]]:
    target_resolved = str(target.expanduser().resolve())
    items = snapshot.get("items") or []
    for item in items:
        if not isinstance(item, dict):
            continue
        src = str(item.get("sourcePath") or "")
        if src and str(Path(src).expanduser().resolve()) == target_resolved:
            return item
    return None


def check_live_preview_server(
    target: Path,
    *,
    server_url: str = DEFAULT_SERVER_URL,
    status_file: Optional[Path] = None,
    wait_seconds: float = 4.0,
    require_server: bool = False,
) -> Dict[str, Any]:
    """Stage 3: confirm running Locus Studio / locus_preview.py scanned the file as ready."""
    health = _fetch_server_health(server_url)
    if health is None and (require_server or status_file is None):
        if require_server:
            return {
                "status": "fail",
                "serverURL": server_url,
                "error": f"No Mac preview server responded at {server_url}/v1/health.",
            }
        return {
            "status": "skipped",
            "serverURL": server_url,
            "note": f"No live Mac preview server reachable at {server_url}; start Locus Studio or locus_preview.py to check live pickup.",
        }

    server_id = str(health.get("serverID")) if isinstance(health, dict) and health.get("serverID") else None
    server_name = str(health.get("serverName")) if isinstance(health, dict) and health.get("serverName") else "Local Preview"
    if require_server and not server_id:
        return {"status": "fail", "serverURL": server_url, "error": "No server identity in preview health response."}
    resolved = target.expanduser().resolve()
    # Release and Dev Studio can run side by side. The one that answers here may
    # not be the one this file belongs to.
    watching = _watching_studios(resolved) if status_file is None else []
    if server_id and watching and all(data.get("serverID") != server_id for data in watching):
        port = next((data["port"] for data in watching if data.get("port")), None)
        hint = (f"Run again with --server-url http://127.0.0.1:{port}." if port
                else "Sharing is off there. Ask the user to turn on Share if they want to see it in Vision Pro.")
        return {
            "status": "fail" if require_server else "skipped",
            "serverURL": server_url,
            "serverName": server_name,
            "error" if require_server else "note": (
                f"{target.name} is in the right folder, but a different Studio is sharing at {server_url}. "
                f"Do not move or copy the file there. {hint}"
            ),
        }
    expected_bytes = resolved.stat().st_size if resolved.is_file() else None

    try:
        expected_sha = locus_preview.sha256_file(resolved) if expected_bytes is not None else None
    except OSError as error:
        return {"status": "fail", "serverURL": server_url, "error": str(error)}
    deadline = time.monotonic() + max(0.0, wait_seconds)
    last_item = None  # type: Optional[Dict[str, Any]]
    last_snapshot_path = None  # type: Optional[Path]

    while True:
        snap_path, snapshot = _load_status_snapshot(status_file, server_id)
        last_snapshot_path = snap_path
        if snapshot is not None:
            item = _match_status_item(snapshot, target)
            if item is not None:
                last_item = item
                item_status = str(item.get("status") or "")
                item_bytes = item.get("byteCount")
                if item_status == "invalid" and not (
                    expected_sha and item.get("sourceSHA256") and item["sourceSHA256"] != expected_sha
                ):
                    return {
                        "status": "fail",
                        "serverURL": server_url,
                        "serverName": server_name,
                        "statusFile": str(snap_path),
                        "itemID": item.get("itemID"),
                        "error": (
                            f"{server_name} rejected {target.name}: "
                            f"{item.get('validationError') or 'invalid preview item'}"
                        ),
                    }
                # An atomic replacement can have the same name and size. Wait
                # until the server publishes the bytes we actually checked.
                if expected_sha and item.get("sourceSHA256") != expected_sha:
                    last_item = dict(item, mismatch=True)
                elif item_status == "ready" and (
                    expected_bytes is None or item_bytes == expected_bytes
                ):
                    return {
                        "status": "pass",
                        "serverURL": server_url,
                        "serverName": server_name,
                        "statusFile": str(snap_path),
                        "itemID": item.get("itemID"),
                        "revision": item.get("revision"),
                        "byteCount": item_bytes,
                    }
        if time.monotonic() >= deadline:
            break
        time.sleep(0.25)

    if last_snapshot_path is None:
        return {
            "status": "fail" if require_server else "warn",
            "serverURL": server_url,
            "serverName": server_name,
            "error" if require_server else "note": (
                f"No matching published-status.json for {server_name} at {server_url} "
                "(older Locus Studio build without Swift server-side validation; rebuild/update Locus Studio "
                "or run with --simulator for full Swift verification)."
            ),
        }

    if last_item is not None:
        if last_item.get("mismatch"):
            return {"status": "fail", "serverURL": server_url, "statusFile": str(last_snapshot_path),
                    "error": f"{server_name} has not confirmed the current SHA-256 of {target.name}. Check for stale content or update Studio to 1.1."}
        return {
            "status": "fail",
            "serverURL": server_url,
            "serverName": server_name,
            "statusFile": str(last_snapshot_path),
            "error": (
                f"{server_name} sees {target.name} with byteCount={last_item.get('byteCount')} "
                f"(expected {expected_bytes}) and status={last_item.get('status')!r}."
            ),
        }

    return {
        "status": "fail",
        "serverURL": server_url,
        "serverName": server_name,
        "statusFile": str(last_snapshot_path),
        "error": (
            f"{server_name} did not list {target.name} in {last_snapshot_path} within {wait_seconds:.1f}s "
            "(check watched folder or filename)."
        ),
    }


def _list_visionos_simulators() -> Tuple[List[Dict[str, Any]], int]:
    proc = subprocess.run(
        ["xcrun", "simctl", "list", "devices", "-j"],
        capture_output=True,
        text=True,
        timeout=15,
        check=True,
    )
    data = json.loads(proc.stdout)
    vision_devices = []  # type: List[Dict[str, Any]]
    total_booted = 0
    for runtime, devices in (data.get("devices") or {}).items():
        for dev in devices:
            if dev.get("state") == "Booted":
                total_booted += 1
            if "xrOS" in runtime or "visionOS" in runtime or "Vision" in str(dev.get("name") or ""):
                if dev.get("isAvailable", True):
                    vision_devices.append(dev)
    return vision_devices, total_booted


def _has_dev_app_installed(udid: str, bundle_id: str) -> bool:
    proc = subprocess.run(
        ["xcrun", "simctl", "get_app_container", udid, bundle_id],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
    return proc.returncode == 0 and bool(proc.stdout.strip())


def check_simulator_local_preview(
    target: Path,
    *,
    app_version: str,
    sim_udid: Optional[str] = None,
    bundle_id: str = DEFAULT_DEV_BUNDLE_ID,
    timeout_seconds: float = 45.0,
    sim_cap: int = DEFAULT_SIM_CAP,
) -> Dict[str, Any]:
    """Stage 4: run real Locus Dev visionOS Simulator --verify-local-preview."""
    resolved = target.expanduser().resolve()
    if resolved.is_dir():
        return {
            "status": "fail",
            "error": "--simulator requires a packed .locusplace, .zip, or 2:1 panorama file (not a directory).",
        }

    try:
        vision_devices, total_booted = _list_visionos_simulators()
    except (OSError, subprocess.SubprocessError, ValueError) as error:
        return {"status": "fail", "error": f"Failed to query visionOS Simulators: {error}"}

    if not vision_devices:
        return {"status": "fail", "error": "No available visionOS Simulator found."}

    chosen_udid = sim_udid or os.environ.get("LOCUS_SIM_ID", "").strip() or None
    chosen = None  # type: Optional[Dict[str, Any]]
    if chosen_udid:
        for dev in vision_devices:
            if dev.get("udid") == chosen_udid:
                chosen = dev
                break
        if chosen is None:
            return {"status": "fail", "error": f"Requested visionOS Simulator UDID not found: {chosen_udid}"}
    else:
        booted_vision = [d for d in vision_devices if d.get("state") == "Booted"]
        for dev in booted_vision:
            if _has_dev_app_installed(dev["udid"], bundle_id):
                chosen = dev
                break
        if chosen is None:
            for dev in vision_devices:
                if _has_dev_app_installed(dev["udid"], bundle_id):
                    chosen = dev
                    break
        if chosen is None:
            return {
                "status": "fail",
                "error": (
                    f"{bundle_id} is not installed on any visionOS Simulator. "
                    "Build and install it first with `./scripts/build_dev_app.sh`."
                ),
            }

    udid = str(chosen["udid"])
    booted_by_us = False
    if chosen.get("state") != "Booted":
        if total_booted >= sim_cap:
            return {
                "status": "fail",
                "udid": udid,
                "error": (
                    f"Machine simulator cap reached ({total_booted}/{sim_cap} booted); "
                    "shut down an idle simulator or pass --sim-udid of a booted simulator."
                ),
            }
        boot = subprocess.run(
            ["xcrun", "simctl", "boot", udid],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        if boot.returncode != 0 and "Unable to boot device in current state: Booted" not in boot.stderr:
            return {"status": "fail", "udid": udid, "error": f"Failed to boot simulator {udid}: {boot.stderr.strip()}"}
        booted_by_us = True
        subprocess.run(
            ["xcrun", "simctl", "bootstatus", udid, "-b"],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )

    if not _has_dev_app_installed(udid, bundle_id):
        if booted_by_us:
            subprocess.run(["xcrun", "simctl", "shutdown", udid], capture_output=True, check=False)
        return {
            "status": "fail",
            "udid": udid,
            "error": f"{bundle_id} is not installed on simulator {udid}. Run `./scripts/build_dev_app.sh`.",
        }

    out_dir = Path(tempfile.mkdtemp(prefix="locus-sim-verify-"))
    verdict_path = out_dir / "verdict.json"
    staged_input = out_dir / resolved.name
    try:
        # Stage an APFS zero-copy clone inside out_dir so macOS container/TCC
        # protections (e.g. ~/Library/Containers/com.enterlocus.studio/...) never
        # block the visionOS Simulator process from reading the archive.
        clone_proc = subprocess.run(
            ["/bin/cp", "-c", str(resolved), str(staged_input)],
            capture_output=True,
            check=False,
        )
        if clone_proc.returncode != 0 or not staged_input.is_file():
            shutil.copyfile(str(resolved), str(staged_input))

        launch = subprocess.run(
            [
                "xcrun",
                "simctl",
                "launch",
                "--terminate-running-process",
                udid,
                bundle_id,
                "--verify-local-preview",
                str(staged_input),
                "--verify-local-preview-output",
                str(verdict_path),
                "--verify-local-preview-app-version",
                app_version,
            ],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        if launch.returncode != 0:
            return {
                "status": "fail",
                "udid": udid,
                "error": f"Failed to launch {bundle_id}: {launch.stderr.strip() or launch.stdout.strip()}",
            }

        deadline = time.monotonic() + max(5.0, timeout_seconds)
        verdict = None  # type: Optional[Dict[str, Any]]
        while time.monotonic() < deadline:
            if verdict_path.is_file():
                try:
                    verdict = json.loads(verdict_path.read_text(encoding="utf-8"))
                    break
                except (OSError, ValueError):
                    pass
            time.sleep(0.25)

        if verdict is None:
            return {
                "status": "fail",
                "udid": udid,
                "error": (
                    f"Timed out after {timeout_seconds:.0f}s waiting for {bundle_id} --verify-local-preview output. "
                    "Ensure Locus Dev on this simulator is built from a branch that includes --verify-local-preview."
                ),
            }

        if verdict.get("ok") is True:
            return {
                "status": "pass",
                "udid": udid,
                "appVersion": verdict.get("appVersion"),
                "kind": verdict.get("kind"),
                "sourceFormat": verdict.get("sourceFormat"),
                "destinationIDs": verdict.get("destinationIDs") or [],
                "spaceIDs": verdict.get("spaceIDs") or [],
                "sceneIDs": verdict.get("sceneIDs") or [],
            }
        return {
            "status": "fail",
            "udid": udid,
            "appVersion": verdict.get("appVersion"),
            "errorType": verdict.get("errorType"),
            "error": verdict.get("errorMessage") or verdict.get("errorDetail") or "Simulator LocalPreviewStager failed",
            "errorDetail": verdict.get("errorDetail"),
        }
    finally:
        subprocess.run(
            ["xcrun", "simctl", "terminate", udid, bundle_id],
            capture_output=True,
            check=False,
        )
        if booted_by_us:
            subprocess.run(
                ["xcrun", "simctl", "shutdown", udid],
                capture_output=True,
                check=False,
            )
        shutil.rmtree(out_dir, ignore_errors=True)


def verify_target(
    target: Path,
    *,
    app_version: Optional[str] = None,
    lane: str = "dev",
    check_server: Optional[bool] = None,
    require_server: bool = False,
    server_url: str = DEFAULT_SERVER_URL,
    status_file: Optional[Path] = None,
    server_wait_seconds: float = 4.0,
    run_simulator: bool = False,
    sim_udid: Optional[str] = None,
    simulator_timeout: float = 45.0,
    repo_root: Optional[Path] = None,
) -> Dict[str, Any]:
    resolved_version, version_source = resolve_target_app_version(app_version, lane, repo_root=repo_root)
    stages = {}  # type: Dict[str, Dict[str, Any]]

    s1 = check_file_safety(target)
    stages["fileSafety"] = s1
    if s1["status"] == "fail":
        return {
            "ok": False,
            "target": str(target),
            "appVersion": resolved_version,
            "versionSource": version_source,
            "stages": stages,
        }

    s2 = check_package_validation(
        target,
        app_version=resolved_version,
        version_source=version_source,
        repo_root=repo_root,
    )
    stages["packageValidation"] = s2

    # A handoff in a live drop folder must not pass when the listener is
    # absent. Explicit --no-check-server remains available for offline checks.
    in_drop_folder = _is_in_preview_drop_folder(target)
    should_check_server = check_server if check_server is not None else in_drop_folder
    require_server = require_server or (should_check_server and in_drop_folder)
    if require_server or should_check_server:
        s3 = check_live_preview_server(
            target,
            server_url=server_url,
            status_file=status_file,
            wait_seconds=server_wait_seconds,
            require_server=require_server,
        )
        stages["previewServer"] = s3

    if run_simulator and s2["status"] == "pass":
        s4 = check_simulator_local_preview(
            target,
            app_version=resolved_version,
            sim_udid=sim_udid,
            timeout_seconds=simulator_timeout,
        )
        stages["simulatorVerify"] = s4

    ok = all(stage.get("status") != "fail" for stage in stages.values())
    return {
        "ok": ok,
        "target": str(target),
        "appVersion": resolved_version,
        "versionSource": version_source,
        "stages": stages,
    }


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Verify that a Room, View, Scene, archive, or 2:1 panorama published to "
            "Mac Live Preview will open cleanly on Apple Vision Pro."
        )
    )
    parser.add_argument(
        "target",
        type=Path,
        help="Path to the .locusplace, .zip, 2:1 panorama, or unpacked directory (typically inside LocusPreview/).",
    )
    parser.add_argument(
        "--app-version",
        default=None,
        help="Target Locus visionOS app version (auto-detected from release/dev-store-version.json in the Locus repo).",
    )
    parser.add_argument(
        "--lane",
        choices=("dev", "release"),
        default="dev",
        help="Version file lane when auto-detecting target app version in the Locus repo (default: dev).",
    )
    server_group = parser.add_mutually_exclusive_group()
    server_group.add_argument(
        "--check-server",
        action="store_true",
        help="Force checking live Locus Studio / locus_preview.py server pickup.",
    )
    server_group.add_argument(
        "--no-check-server",
        action="store_true",
        help="Skip live Locus Studio / locus_preview.py server pickup check.",
    )
    parser.add_argument(
        "--require-server",
        action="store_true",
        help="Fail (instead of skipping) if no local preview server is running.",
    )
    parser.add_argument(
        "--server-url",
        default=DEFAULT_SERVER_URL,
        help=f"Local preview server base URL (default: {DEFAULT_SERVER_URL}).",
    )
    parser.add_argument(
        "--status-file",
        type=Path,
        default=None,
        help="Explicit published-status.json path to inspect.",
    )
    parser.add_argument(
        "--server-wait-seconds",
        type=float,
        default=4.0,
        help="Seconds to wait for the live preview server to pick up the file (default: 4.0).",
    )
    parser.add_argument(
        "--simulator",
        action="store_true",
        help="Run the exact Swift LocalPreviewStager + applyLocalPreview check inside Locus Dev Simulator.",
    )
    parser.add_argument(
        "--sim-udid",
        default=None,
        help="Specific visionOS Simulator UDID for --simulator (defaults to $LOCUS_SIM_ID or an installed simulator).",
    )
    parser.add_argument(
        "--simulator-timeout",
        type=float,
        default=45.0,
        help="Timeout in seconds for --simulator verification (default: 45).",
    )
    parser.add_argument("--json", action="store_true", help="Emit JSON verdict.")
    return parser.parse_args(argv)


def _print_human_report(report: Dict[str, Any]) -> None:
    print(f"Mac Live Preview Self-Check: {report['target']}")
    print(f"  Target App Version: {report['appVersion']} ({report['versionSource']})")
    labels = {
        "fileSafety": "1. File & Sandbox Safety",
        "packageValidation": "2. Package & Capability Validation",
        "previewServer": "3. Live Mac Preview Server",
        "simulatorVerify": "4. VisionOS Swift LocalPreviewStager",
    }
    for key in ("fileSafety", "packageValidation", "previewServer", "simulatorVerify"):
        stage = report["stages"].get(key)
        if stage is None:
            continue
        status = str(stage.get("status", "")).upper()
        detail = stage.get("error") or stage.get("note") or ""
        if not detail:
            if key == "fileSafety":
                detail = f"{stage.get('byteCount', 0):,} bytes" if not stage.get("isDirectory") else "directory"
            elif key == "packageValidation":
                min_app = stage.get("minimumAppVersion")
                min_note = f", minApp={min_app}" if min_app else ""
                detail = f"{stage.get('kind')} '{stage.get('title')}' ({stage.get('sourceFormat')}{min_note})"
            elif key == "previewServer":
                detail = f"{stage.get('serverName')} ready (rev={str(stage.get('revision') or '')[:12]})"
            elif key == "simulatorVerify":
                detail = (
                    f"staged & applied on Simulator {stage.get('udid')} "
                    f"(views={len(stage.get('destinationIDs') or [])}, "
                    f"rooms={len(stage.get('spaceIDs') or [])}, "
                    f"scenes={len(stage.get('sceneIDs') or [])})"
                )
        print(f"  [{status:7s}] {labels[key]}: {detail}")
    verdict = "PASS" if report["ok"] else "FAIL"
    print(f"RESULT: {verdict}")


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    check_server = True if args.check_server else (False if args.no_check_server else None)
    report = verify_target(
        args.target,
        app_version=args.app_version,
        lane=args.lane,
        check_server=check_server,
        require_server=args.require_server,
        server_url=args.server_url,
        status_file=args.status_file,
        server_wait_seconds=args.server_wait_seconds,
        run_simulator=args.simulator,
        sim_udid=args.sim_udid,
        simulator_timeout=args.simulator_timeout,
    )
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        _print_human_report(report)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
