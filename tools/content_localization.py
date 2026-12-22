#!/usr/bin/env python3
"""Validation and staging helpers for optional Package-v2 display text.

Localized text deliberately has no effect on a package's capabilities or
minimum-app requirement.  It is authoring metadata: a reader which does not
understand it continues to use the package's English fields.
"""
from __future__ import annotations

import copy
import json
import re
import zipfile
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence


class LocalizationError(ValueError):
    pass


_LANGUAGE = re.compile(r"^[a-z]{2,3}$")
_SCRIPT = re.compile(r"^[A-Z][a-z]{3}$")
_REGION = re.compile(r"^(?:[A-Z]{2}|[0-9]{3})$")
_IDENTIFIER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,199}$")

# Ordered tuples, not sets: validate_localizations copies fields in this order
# into packaged manifests, and string-set iteration order changes with
# PYTHONHASHSEED, which made identical builds produce different bytes.
TEXT_FIELDS = ("title", "caption", "libraryCaption")
LABEL_FIELDS = (
    "seatTitles", "seatGroupTitles", "soundTitles", "mediaTitles",
    "lightTitles", "animationTitles", "videoTitles", "particleTitles",
    "tvTitles", "interactiveTitles",
)
LOCALIZATION_FIELDS = frozenset(TEXT_FIELDS + ("searchTerms",) + LABEL_FIELDS)
MAX_LOCALIZATIONS = 32
MAX_SEARCH_TERMS = 64
MAX_LABELS = 256


def official_offer_records(repo: Path, source=None) -> dict[str, dict[str, Any]]:
    """Read the explicit official/Dev audit scope without changing publication.

    Main offers remain authoritative. Dev-only records supplement them; older
    overlays must not replace current main metadata. Missing overlays are valid
    in small fixtures and older checkouts. Never scan historical offer files.
    """
    if source is None:
        source = json.loads((repo / "catalog/library-offers.json").read_text(encoding="utf-8"))
    documents = [("library-offers.json", source)]
    for name in ("weekly-coastal-dev-offers.json", "dev-view-updates-20261007-offers.json"):
        path = repo / "catalog" / name
        if path.is_file():
            documents.append((name, json.loads(path.read_text(encoding="utf-8"))))
    records = {}
    for name, document in documents:
        require(isinstance(document, dict) and isinstance(document.get("offers"), list),
                name + " must contain an offers list")
        for offer in document["offers"]:
            require(isinstance(offer, dict), name + " offer must be an object")
            package_id = offer.get("packageID")
            _identifier(package_id, name + " package")
            records.setdefault(package_id, copy.deepcopy(offer))
    bundled_ids = set(source.get("legacyIncludedPackageIDs", []))
    for name in ("development.json", "release.json"):
        path = repo / "catalog" / name
        if path.is_file():
            document = json.loads(path.read_text(encoding="utf-8"))
            bundled_ids.update(item["id"] for item in document.get("packages", [])
                               if isinstance(item, dict) and isinstance(item.get("id"), str))
    for package_id in sorted(bundled_ids):
        records.setdefault(package_id, {"packageID": package_id, "access": "included",
                                        "searchTerms": []})
    return records


def selected_package_ids(official_ids, requested=None):
    """Limit resource coverage only, rejecting typos instead of hiding them."""
    if requested is None:
        return set(official_ids)
    selected = set(requested)
    unknown = sorted(selected - set(official_ids))
    require(not unknown, "unknown requested package ID: " + ", ".join(unknown))
    return selected


def require(condition: bool, message: str) -> None:
    if not condition:
        raise LocalizationError(message)


def canonical_language_tag(value: Any) -> str:
    """Return the supported canonical BCP-47 casing, or reject it.

    Package display metadata needs predictable keys, not a full BCP-47 parser:
    language plus optional script and region is enough for catalog
    and app selection, while explicitly preventing duplicate equivalent keys.
    """
    require(isinstance(value, str) and value, "language tag must be a non-empty string")
    pieces = value.split("-")
    require(1 <= len(pieces) <= 3 and _LANGUAGE.fullmatch(pieces[0]) is not None,
            "invalid language tag")
    normalized = [pieces[0].lower()]
    saw_script = False
    saw_region = False
    for piece in pieces[1:]:
        if _SCRIPT.fullmatch(piece):
            require(not saw_script and not saw_region, "invalid language tag order")
            normalized.append(piece.title())
            saw_script = True
        elif _REGION.fullmatch(piece):
            require(not saw_region, "invalid language tag order")
            normalized.append(piece.upper())
            saw_region = True
        else:
            raise LocalizationError("invalid language tag")
    canonical = "-".join(normalized)
    require(value == canonical, "language tag must use canonical BCP-47 casing")
    return canonical


def _text(value: Any, context: str, maximum: int) -> None:
    require(isinstance(value, str) and value == value.strip() and value,
            context + " must be non-empty trimmed text")
    require(len(value) <= maximum, context + " exceeds text limit")
    require(not any(ord(character) < 32 and character not in "\n\t" for character in value),
            context + " contains control characters")


def _identifier(value: Any, context: str) -> None:
    require(isinstance(value, str) and _IDENTIFIER.fullmatch(value) is not None,
            context + " has an invalid ID")


def validate_localizations(
    value: Any,
    *,
    references: Mapping[str, set[str]] | None = None,
    context: str = "localizations",
) -> dict[str, dict[str, Any]]:
    """Validate and copy a manifest or catalog localization map.

    ``references`` associates a label-map field with IDs declared by the
    package.  Missing fields are valid; a provided label must name a real ID.
    """
    require(isinstance(value, dict) and len(value) <= MAX_LOCALIZATIONS,
            context + " must be an object with at most 32 languages")
    result: dict[str, dict[str, Any]] = {}
    references = references or {}
    for language, localized in value.items():
        canonical = canonical_language_tag(language)
        require(canonical not in result, context + " has duplicate language")
        require(isinstance(localized, dict) and localized,
                context + "." + canonical + " must be a non-empty object")
        unknown = set(localized) - LOCALIZATION_FIELDS
        if unknown:
            raise LocalizationError(
                context + "." + canonical + " has unknown field " + sorted(unknown)[0])
        copy_value: dict[str, Any] = {}
        for field in TEXT_FIELDS:
            if field in localized:
                _text(localized[field], context + "." + canonical + "." + field,
                      200 if field == "title" else (500 if field == "libraryCaption" else 10_000))
                copy_value[field] = localized[field]
        if "searchTerms" in localized:
            terms = localized["searchTerms"]
            require(isinstance(terms, list) and 0 < len(terms) <= MAX_SEARCH_TERMS,
                    context + "." + canonical + ".searchTerms must be a non-empty bounded list")
            for term in terms:
                _text(term, context + "." + canonical + ".searchTerms", 200)
            require(len(set(terms)) == len(terms),
                    context + "." + canonical + ".searchTerms contains duplicates")
            copy_value["searchTerms"] = list(terms)
        for field in LABEL_FIELDS:
            if field not in localized:
                continue
            labels = localized[field]
            require(isinstance(labels, dict) and 0 < len(labels) <= MAX_LABELS,
                    context + "." + canonical + "." + field + " must be a non-empty bounded object")
            allowed = references.get(field)
            checked: dict[str, str] = {}
            for item_id, label in labels.items():
                _identifier(item_id, context + "." + canonical + "." + field)
                if allowed is not None:
                    require(item_id in allowed,
                            context + "." + canonical + "." + field + " references unknown ID " + item_id)
                _text(label, context + "." + canonical + "." + field + "." + item_id, 200)
                checked[item_id] = label
            copy_value[field] = checked
        require(copy_value, context + "." + canonical + " has no display fields")
        result[canonical] = copy_value
    return result


def load_registry(path: Path) -> dict[str, dict[str, dict[str, Any]]]:
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise LocalizationError("cannot read localization registry %s: %s" % (path, error)) from error
    require(isinstance(document, dict) and set(document) == {"formatVersion", "packages"}
            and document["formatVersion"] == 1, "invalid localization registry")
    packages = document["packages"]
    require(isinstance(packages, dict), "localization registry packages must be an object")
    result: dict[str, dict[str, dict[str, Any]]] = {}
    for package_id, localizations in packages.items():
        _identifier(package_id, "localization registry package")
        result[package_id] = validate_localizations(
            localizations, context="localization registry." + package_id)
    return result


def merge_localizations(
    manifest: Mapping[str, Any],
    registry_localizations: Mapping[str, Mapping[str, Any]] | None,
    *,
    references: Mapping[str, set[str]] | None = None,
    context: str = "localizations",
    fill_missing_only: bool = False,
) -> dict[str, Any]:
    """Return a copy with registry values merged into optional manifest text.

    When ``fill_missing_only`` is False (default), registry translations
    override matching fields and label IDs while preserving existing valid
    package-authored fields omitted from the registry. When
    ``fill_missing_only`` is True (maintenance gap-fill repacks), existing
    package-authored fields and label IDs are never overwritten; only absent
    fields and absent label IDs are filled in.
    """
    result = copy.deepcopy(dict(manifest))
    existing = result.get("localizations", {})
    existing_checked = validate_localizations(existing, references=references,
                                               context=context) if existing else {}
    registry_checked = validate_localizations(
        registry_localizations or {}, references=references, context=context)
    merged: dict[str, dict[str, Any]] = copy.deepcopy(existing_checked)
    for language, reg_fields in registry_checked.items():
        base = copy.deepcopy(merged.get(language, {}))
        for field in TEXT_FIELDS:
            if field in reg_fields and (not fill_missing_only or field not in base):
                base[field] = reg_fields[field]
        if "searchTerms" in reg_fields and (not fill_missing_only or "searchTerms" not in base):
            base["searchTerms"] = list(reg_fields["searchTerms"])
        for field in LABEL_FIELDS:
            if field in reg_fields:
                combined = dict(base.get(field, {}))
                if fill_missing_only:
                    for item_id, label in reg_fields[field].items():
                        combined.setdefault(item_id, label)
                else:
                    combined.update(reg_fields[field])
                base[field] = combined
        ordered: dict[str, Any] = {}
        for field in TEXT_FIELDS + ("searchTerms",) + LABEL_FIELDS:
            if field in base:
                ordered[field] = base[field]
        merged[language] = ordered
    if merged:
        result["localizations"] = merged
    elif "localizations" in result:
        del result["localizations"]
    return result


def _item_titles(items: Any, *title_keys: str) -> dict[str, str]:
    if not isinstance(items, list):
        return {}
    result: dict[str, str] = {}
    for item in items:
        if not isinstance(item, dict):
            continue
        item_id = item.get("id")
        if not isinstance(item_id, str) or not item_id:
            continue
        title = ""
        for key in title_keys:
            value = item.get(key)
            if isinstance(value, str) and value.strip():
                title = value.strip()
                break
        result[item_id] = title
    return result


def extract_manifest_label_titles(
    manifest: Mapping[str, Any],
    *,
    read_relative: Callable[[str], bytes | None] | None = None,
) -> dict[str, dict[str, str]]:
    """Return ``{labelField: {id: englishTitle}}`` declared by a Room/View manifest."""
    labels: dict[str, dict[str, str]] = {}

    sound = manifest.get("sound")
    if isinstance(sound, dict):
        titles = _item_titles(sound.get("sources"), "title", "displayName")
        if titles:
            labels["soundTitles"] = titles

    lighting = manifest.get("lighting")
    if isinstance(lighting, dict):
        titles = _item_titles(lighting.get("luminaireGroups"), "displayName", "title")
        if titles:
            labels["lightTitles"] = titles

    for manifest_key, field in (
        ("ambientAnimations", "animationTitles"),
        ("particleEffects", "particleTitles"),
        ("videoSurfaces", "videoTitles"),
        ("tvs", "tvTitles"),
        ("seatGroups", "seatGroupTitles"),
    ):
        titles = _item_titles(manifest.get(manifest_key), "displayName", "title")
        if titles:
            labels[field] = titles

    interactive = manifest.get("interactiveStates")
    if isinstance(interactive, list):
        interactive_titles: dict[str, str] = {}
        for control in interactive:
            if not isinstance(control, dict) or not isinstance(control.get("id"), str) or not control["id"]:
                continue
            cid = control["id"]
            ctitle = control.get("displayName") or control.get("title") or ""
            interactive_titles[cid] = ctitle.strip() if isinstance(ctitle, str) else ""
            for state in control.get("states") or []:
                if isinstance(state, dict) and isinstance(state.get("id"), str) and state["id"]:
                    sid = "%s.%s" % (cid, state["id"])
                    stitle = state.get("displayName") or state.get("title") or ""
                    interactive_titles[sid] = stitle.strip() if isinstance(stitle, str) else ""
        if interactive_titles:
            labels["interactiveTitles"] = interactive_titles

    media = manifest.get("media")
    if isinstance(media, dict):
        media_titles = _item_titles(media.get("sources"), "title", "displayName")
        if media_titles:
            labels["mediaTitles"] = media_titles

    teleport = manifest.get("teleportCatalog")
    if isinstance(teleport, dict) and read_relative is not None:
        rel_path = teleport.get("path")
        house_id = teleport.get("houseID")
        if isinstance(rel_path, str) and isinstance(house_id, str):
            raw = read_relative(rel_path)
            if raw is not None:
                try:
                    tp_doc = json.loads(raw.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    tp_doc = {}
                houses = tp_doc.get("houses") if isinstance(tp_doc, dict) else None
                seats = houses.get(house_id) if isinstance(houses, dict) else None
                seat_titles = _item_titles(seats, "title", "displayName")
                if seat_titles:
                    labels["seatTitles"] = seat_titles

    return labels


def audit_archive_localizations(
    archive_path: Path,
    languages: Sequence[str],
) -> list[str]:
    """Audit a ``.locusplace`` archive for missing localized metadata or label IDs."""
    errors: list[str] = []
    try:
        with zipfile.ZipFile(archive_path) as archive:
            names = set(archive.namelist())
            manifests = [n for n in sorted(names) if n.endswith(("/destination.json", "/space.json"))]
            if not manifests:
                return ["no Room or View manifest in %s" % archive_path]
            for name in manifests:
                manifest = json.loads(archive.read(name))
                if not isinstance(manifest, dict) or not manifest.get("id"):
                    errors.append("invalid manifest %s in %s" % (name, archive_path))
                    continue
                parent = str(Path(name).parent)

                def read_relative(rel: str) -> bytes:
                    return archive.read(parent + "/" + rel.lstrip("/"))

                declared = extract_manifest_label_titles(manifest, read_relative=read_relative)
                errors.extend(_audit_manifest(manifest, declared, languages))
    except (OSError, KeyError, zipfile.BadZipFile, UnicodeDecodeError, json.JSONDecodeError) as error:
        errors.append("cannot read package archive %s: %s" % (archive_path, error))
    return errors


def _audit_manifest(manifest, declared_labels, languages):
    errors = []
    package_id = manifest["id"]
    references = {field: set(titles) for field, titles in declared_labels.items()}
    localizations = manifest.get("localizations") or {}
    try:
        validated = validate_localizations(
            localizations, references=references, context=str(package_id) + ".localizations")
    except LocalizationError as error:
        return [str(error)]

    for language in languages:
        localized = validated.get(language, {})
        for field in ("title", "caption", "searchTerms"):
            if not localized.get(field):
                errors.append("%s lacks %s %s" % (package_id, language, field))
        for field, titles in sorted(declared_labels.items()):
            translated = localized.get(field, {})
            for item_id in sorted(titles):
                if item_id not in translated:
                    errors.append(
                        "%s lacks %s %s.%s" % (package_id, language, field, item_id))
    return errors
