"""Release editions: shared ``.memory`` files built from reviewed data, pinned by digest.

An edition lives in ``releases/<name>/``:

    release.json   name, title, description, provider, owner, snapshot_date, rank, license
    cards.json     the reviewed records: ``[{"title": ..., "text": ...}, ...]``
    <name>.memory  the built container, byte-reproducible from the two files above

``releases/RELEASES.json`` pins every published edition: file, sha256, space_id, record
count, license, status. A consumer trusts a file when its digest matches a pin, so a
changed card changes the digest, and the pin can only follow through a reviewed commit.

The prototype rebuilt the release from a constant inside the verifier, so editing that
constant verified itself. Here the inputs are data, the lint runs on them before a build,
the digest is pinned separately, and CI checks all three. None of that certifies that a
card is free of personal data: a person decides that, card by card, in the review step.
"""
from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path
from typing import Any

from .container import (SNAPSHOT_FORMAT, Memory, canonical_json, digest, load, load_bytes, pack_snapshot,
                        read_bounded, validate_snapshot)
from .errors import MemoryFormatError, require
from .lint import Finding, format_findings, has_blocking, lint_snapshot, load_denylist

REGISTRY = "RELEASES.json"
STATUSES = ("published", "retracted")


def find_releases_dir(start: str | Path | None = None) -> Path:
    """``releases/`` in ``start`` or an ancestor; the current directory by default."""
    here = Path(start or Path.cwd()).resolve()
    for p in (here, *here.parents):
        if (p / "releases").is_dir():
            return p / "releases"
        if p.name == "releases" and (p / REGISTRY).is_file():
            return p
    raise MemoryFormatError("no_releases", "no releases/ directory found; pass --releases DIR")


def load_edition(releases: Path, name: str) -> dict[str, Any]:
    folder = releases / name
    meta_path, cards_path = folder / "release.json", folder / "cards.json"
    require(meta_path.is_file() and cards_path.is_file(), "edition", f"{folder} needs release.json and cards.json")
    meta = json.loads(meta_path.read_text("utf-8"))
    cards = json.loads(cards_path.read_text("utf-8"))
    require(isinstance(cards, list) and cards, "edition", "cards.json must be a non-empty array")
    for key in ("name", "provider", "owner", "snapshot_date", "rank", "license"):
        require(key in meta, "edition", f"release.json is missing {key}")
    require(meta["name"] == name, "edition", f"release.json names {meta['name']!r}, folder is {name!r}")
    for i, card in enumerate(cards, start=1):
        require(isinstance(card, dict) and isinstance(card.get("title"), str) and isinstance(card.get("text"), str) and card["text"].strip(),
                "edition", f"card {i} needs a title and non-empty text")
    meta = dict(meta)
    meta["cards"] = cards
    meta["folder"] = folder
    meta["file"] = folder / meta.get("file", f"{name}.memory")
    return meta


def edition_snapshot(edition: dict[str, Any]) -> dict[str, Any]:
    """The snapshot an edition's cards define (the prototype's exact record shape)."""
    records = []
    for i, card in enumerate(edition["cards"], start=1):
        rid = card.get("id") or f"r{i:02}"
        records.append({
            "id": rid,
            "native_ref": {"scope": "release", "source": "card", "id": rid},
            "kind": card.get("kind", "rule"),
            "title": card["title"],
            "text": card["text"],
            "visibility": "public_candidate",
            "review": "generalized",
        })
    snapshot = {
        "format": SNAPSHOT_FORMAT,
        "provider": edition["provider"],
        "owner": edition["owner"],
        "snapshot_date": edition["snapshot_date"],
        "visibility": "public_candidate",
        "records": records,
        "relations": list(edition.get("relations", [])),
        "external_reference_ids": [],
    }
    validate_snapshot(snapshot)
    return snapshot


def edition_bytes(edition: dict[str, Any]) -> bytes:
    return pack_snapshot(canonical_json(edition_snapshot(edition)).encode("utf-8"), int(edition["rank"]))


def lint_edition(edition: dict[str, Any], *, denylist: str | Path | None = None) -> list[Finding]:
    return lint_snapshot(edition_snapshot(edition), denylist=load_denylist(denylist))


def build(releases: Path, name: str, *, force: bool = False, denylist: str | Path | None = None,
          allow_warnings: bool = True, out=sys.stderr) -> str:
    """Lint, pack and write ``releases/<name>/<name>.memory`` plus its ``.sha256``. Returns the digest."""
    edition = load_edition(releases, name)
    findings = lint_edition(edition, denylist=denylist)
    if findings:
        out.write(format_findings(findings))
    require(not has_blocking(findings, strict=not allow_warnings), "lint", "lint findings block the build; fix the cards or review the warnings")
    data = edition_bytes(edition)
    target: Path = edition["file"]
    if target.exists():
        if target.read_bytes() == data:
            out.write(f"{target} is already up to date\n")
        else:
            require(force, "exists", f"{target} exists with different content; pass --force to rebuild it (and re-pin)")
    target.write_bytes(data)
    sha = digest(data)
    Path(str(target) + ".sha256").write_text(f"{sha}  {target.name}\n", encoding="utf-8")
    return sha


def registry_path(releases: Path) -> Path:
    return releases / REGISTRY


def load_registry(releases: Path) -> dict[str, Any]:
    p = registry_path(releases)
    if not p.is_file():
        return {"editions": []}
    reg = json.loads(p.read_text("utf-8"))
    require(isinstance(reg, dict) and isinstance(reg.get("editions"), list), "registry", f"{p} must hold an editions array")
    return reg


def save_registry(releases: Path, registry: dict[str, Any]) -> None:
    registry["editions"].sort(key=lambda e: e["name"])
    registry_path(releases).write_text(json.dumps(registry, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")


def pin_for(releases: Path, *, name: str | None = None, sha256: str | None = None) -> dict[str, Any] | None:
    for entry in load_registry(releases)["editions"]:
        if (name and entry.get("name") == name) or (sha256 and entry.get("sha256") == sha256):
            return entry
    return None


def pin(releases: Path, name: str, *, today: date | None = None) -> dict[str, Any]:
    """Record the built file's digest in RELEASES.json after verifying it reproduces from the cards."""
    edition = load_edition(releases, name)
    target: Path = edition["file"]
    require(target.is_file(), "missing", f"{target} is not built; run release build first")
    data = read_bounded(target)
    require(data == edition_bytes(edition), "mismatch", f"{target} does not reproduce from cards.json; rebuild it")
    memory = load_bytes(data, path=target)
    findings = lint_edition(edition)
    require(not has_blocking(findings, strict=True), "lint", "a pinned edition must pass the lint with no findings")
    entry = {
        "name": name,
        "file": str(target.relative_to(releases)).replace("\\", "/"),
        "sha256": digest(data),
        "space_id": memory.space_id,
        "records": len(memory.snapshot["records"]),
        "license": edition["license"],
        "status": "published",
        "pinned": (today or date.today()).isoformat(),
    }
    registry = load_registry(releases)
    registry["editions"] = [e for e in registry["editions"] if e.get("name") != name] + [entry]
    save_registry(releases, registry)
    return entry


def retract(releases: Path, name: str, reason: str) -> dict[str, Any]:
    registry = load_registry(releases)
    for entry in registry["editions"]:
        if entry.get("name") == name:
            entry["status"] = "retracted"
            entry["retracted_reason"] = reason
            save_registry(releases, registry)
            return entry
    raise MemoryFormatError("unknown_edition", f"{name} is not pinned")


def verify_memory(memory: Memory, releases: Path | None, *, require_pin: bool = True) -> dict[str, Any]:
    """Check a loaded container against its edition data and its pin. Returns a report."""
    report: dict[str, Any] = {"file": str(memory.path) if memory.path else None, "sha256": memory.sha256,
                              "space_id": memory.space_id, "records": len(memory.snapshot["records"]),
                              "private": memory.private, "pinned": False, "reproducible": None, "status": None}
    if releases is None:
        require(not require_pin, "unpinned", "no releases/ registry found; pass --allow-unpinned to accept an unreviewed file")
        return report
    pin_entry = pin_for(releases, sha256=memory.sha256)
    if pin_entry is None:
        require(not require_pin, "unpinned", "the file's digest is not pinned in RELEASES.json; pass --allow-unpinned to accept an unreviewed file")
        return report
    report.update(pinned=True, name=pin_entry["name"], status=pin_entry["status"], license=pin_entry.get("license"))
    require(pin_entry["status"] == "published", "retracted", f"edition {pin_entry['name']} was retracted: {pin_entry.get('retracted_reason', '')}")
    require(pin_entry["space_id"] == memory.space_id, "pin_mismatch", "space_id does not match the pin")
    require(pin_entry["records"] == report["records"], "pin_mismatch", "record count does not match the pin")
    if (releases / pin_entry["name"] / "release.json").is_file():
        edition = load_edition(releases, pin_entry["name"])
        report["reproducible"] = edition_bytes(edition) == memory.path.read_bytes() if memory.path else None
        require(report["reproducible"] is not False, "mismatch", "the file does not reproduce from the edition's cards.json")
        require(edition_snapshot(edition) == memory.snapshot, "mismatch", "the file's snapshot differs from the edition's cards")
        require(not lint_edition(edition), "lint", "the edition's cards have lint findings")
    return report


def verify(path: str | Path, releases: str | Path | None = None, *, require_pin: bool = True) -> int:
    """Full container validation plus edition and pin checks. Returns the record count, as the prototype did."""
    p = Path(path)
    memory = load(p)
    rel: Path | None
    if releases is not None:
        rel = Path(releases)
    else:
        try:
            rel = find_releases_dir(p.parent)
        except MemoryFormatError:
            rel = None
    verify_memory(memory, rel, require_pin=require_pin)
    return len(memory.snapshot["records"])


def verify_all(releases: Path) -> list[dict[str, Any]]:
    reports = []
    for entry in load_registry(releases)["editions"]:
        target = releases / entry["file"]
        if entry["status"] != "published":
            reports.append({"name": entry["name"], "status": entry["status"]})
            continue
        memory = load(target)
        require(memory.sha256 == entry["sha256"], "pin_mismatch", f"{target} does not match its pinned sha256")
        reports.append(verify_memory(memory, releases))
    return reports


def scaffold(releases: Path, name: str, *, title: str = "", license_id: str = "CC0-1.0") -> Path:
    folder = releases / name
    require(not folder.exists(), "exists", f"{folder} exists")
    folder.mkdir(parents=True)
    (folder / "release.json").write_text(json.dumps({
        "name": name, "title": title or name, "description": "", "provider": "release", "owner": "unspecified",
        "snapshot_date": "2000-01-01", "rank": 4, "license": license_id, "file": f"{name}.memory",
    }, indent=2) + "\n", encoding="utf-8")
    (folder / "cards.json").write_text(json.dumps([
        {"title": "Example", "text": "Replace this card with a generalized rule a person reviewed and cleared for sharing."},
    ], indent=2) + "\n", encoding="utf-8")
    return folder
