"""personal-memory/1.0 snapshots: load, build from imported entries, merge, convert.

A snapshot is the plain JSON document that travels inside a ``.memory`` container. It
is the only thing an importer produces and the only thing a reviewer edits. Everything
an importer creates is ``visibility: private`` and ``review: imported``: raw material for
a person to read, generalize and clear, never a release.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any, Iterable

from .container import SNAPSHOT_FORMAT, canonical_json, decode_document, parse_json, read_bounded, validate_snapshot
from .errors import MemoryFormatError

SCHEMA_PATH = Path(__file__).with_name("schemas") / "personal-memory-1.0.schema.json"

# Section names the common export prompt produces, mapped to record kinds.
SECTION_KINDS = {
    "instructions": "instruction", "instruction": "instruction", "rules": "rule", "rule": "rule",
    "identity": "identity", "about me": "identity", "personal": "identity",
    "career": "career", "work": "career", "professional": "career",
    "projects": "project", "project": "project",
    "preferences": "preference", "preference": "preference", "tastes": "preference",
    "tools": "tool", "facts": "fact", "notes": "note",
}
KIND_SECTIONS = {
    "instruction": "Instructions", "rule": "Rules", "identity": "Identity", "career": "Career",
    "project": "Projects", "preference": "Preferences", "tool": "Tools", "fact": "Facts", "note": "Notes",
}


@dataclass
class Entry:
    """One memory entry as a source assistant wrote it (the unit every importer produces)."""
    content: str                      # full text; continuation lines joined with "\n"
    section: str | None = None        # most recent header, verbatim
    date_raw: str | None = None       # bracket or bare-ISO text, verbatim
    date: date | None = None          # parsed date when date_raw is a recognizable date
    line: int = 0                     # 1-based line number within the parsed body
    extra: dict = field(default_factory=dict)


def schema() -> dict[str, Any]:
    return json.loads(SCHEMA_PATH.read_text("utf-8"))


def load_snapshot(path: str | Path) -> dict[str, Any]:
    """Read and structurally validate a snapshot file (strict UTF-8, no BOM, no NaN)."""
    snapshot = parse_json(decode_document(read_bounded(path)), "snapshot")
    validate_snapshot(snapshot)
    return snapshot


def validate_with_schema(snapshot: dict[str, Any]) -> list[str]:
    """Run the bundled JSON Schema if ``jsonschema`` is installed; return its messages."""
    try:
        import jsonschema  # type: ignore
    except ImportError:
        return []
    validator = jsonschema.Draft202012Validator(schema())
    return [f"{'/'.join(str(p) for p in e.absolute_path) or '<root>'}: {e.message}" for e in validator.iter_errors(snapshot)]


def write_snapshot(snapshot: dict[str, Any], path: str | Path, *, force: bool = False) -> None:
    validate_snapshot(snapshot)
    p = Path(path)
    if p.exists() and not force:
        raise MemoryFormatError("exists", f"{p} exists; pass --force to overwrite")
    p.write_text(canonical_json(snapshot) + "\n", encoding="utf-8")


def kind_for(section: str | None) -> str:
    if not section:
        return "note"
    key = re.sub(r"[^a-z ]", "", section.lower()).strip()
    return SECTION_KINDS.get(key, re.sub(r"\s+", "_", key) or "note")


def record_id(source: str, content: str, date_raw: str | None) -> str:
    h = hashlib.sha256(f"{source}\n{date_raw or ''}\n{content}".encode("utf-8")).hexdigest()[:16]
    return f"{source}:import:{h}"


def clean_source(source: str) -> str:
    return re.sub(r"[^a-z0-9_-]", "", source.lower()) or "unknown"


def build_snapshot(entries: Iterable[Entry], *, source: str, owner: str = "unspecified",
                   snapshot_date: date | None = None) -> dict[str, Any]:
    """Turn imported entries into a private snapshot. Duplicate entries collapse to one record."""
    source = clean_source(source)
    records, seen = [], set()
    for e in entries:
        text = e.content.strip()
        if not text:
            continue
        rid = record_id(source, text, e.date_raw)
        if rid in seen:
            continue
        seen.add(rid)
        first = text.split("\n", 1)[0]
        evidence: dict[str, Any] = {"source": source, "line": e.line}
        if e.section:
            evidence["section"] = e.section
        if e.date_raw:
            evidence["date_raw"] = e.date_raw
        if e.date:
            evidence["date"] = e.date.isoformat()
        evidence.update(e.extra)
        records.append({
            "id": rid,
            "native_ref": {"scope": "import", "source": source, "id": rid.rsplit(":", 1)[1]},
            "kind": kind_for(e.section),
            "title": str(e.extra.get("title") or first)[:80],
            "text": text,
            "visibility": "private",
            "review": "imported",
            "evidence": [evidence],
        })
    return {
        "format": SNAPSHOT_FORMAT,
        "provider": f"import:{source}",
        "owner": owner,
        "snapshot_date": (snapshot_date or date.today()).isoformat(),
        "visibility": "private",
        "records": records,
        "relations": [],
        "external_reference_ids": [],
    }


def to_entries(snapshot: dict[str, Any]) -> list[Entry]:
    """The inverse of ``build_snapshot`` as far as the transfer text can carry it."""
    out = []
    for i, r in enumerate(snapshot["records"], start=1):
        text = r.get("text") or ""
        if not text.strip():
            continue
        when = None
        for ev in r.get("evidence") or []:
            if isinstance(ev, dict) and isinstance(ev.get("date"), str):
                try:
                    when = date.fromisoformat(ev["date"][:10])
                except ValueError:
                    when = None
                break
        section = KIND_SECTIONS.get(str(r.get("kind")), str(r.get("kind") or "Notes").replace("_", " ").title())
        out.append(Entry(content=text, section=section, date=when, date_raw=when.isoformat() if when else None, line=i))
    return out


def merge(snapshots: list[dict[str, Any]], *, provider: str = "merge", owner: str | None = None,
          snapshot_date: date | None = None) -> dict[str, Any]:
    """Combine snapshots into one private snapshot.

    Records with the same id and text collapse to one. A record whose id collides with a
    different text keeps both: the later one is re-identified as ``<id>#2``, ``#3`` and so
    on. Relations are kept when both ends survive. The result is private whenever any
    input or input record is private, which for imports is always.
    """
    records: dict[str, dict[str, Any]] = {}
    relations: dict[str, dict[str, Any]] = {}
    externals: list[str] = []
    owners = []
    for snap in snapshots:
        validate_snapshot(snap)
        owners.append(snap["owner"])
        for rec in snap["records"]:
            rid = rec["id"]
            if rid in records and records[rid].get("text") == rec.get("text"):
                continue
            n = 2
            while rid in records:
                rid = f"{rec['id']}#{n}"
                n += 1
            records[rid] = dict(rec, id=rid)
        for rel in snap["relations"]:
            relations.setdefault(rel["id"], rel)
        externals.extend(x for x in snap["external_reference_ids"] if x not in externals)
    endpoints = set(records) | set(externals)
    kept = [rel for rel in relations.values() if rel["from"] in endpoints and rel["to"] in endpoints]
    private = any(s["visibility"] == "private" for s in snapshots) or any(r["visibility"] == "private" for r in records.values())
    distinct_owner = {o for o in owners if o and o != "unspecified"}
    return {
        "format": SNAPSHOT_FORMAT,
        "provider": provider,
        "owner": owner or (distinct_owner.pop() if len(distinct_owner) == 1 else "unspecified"),
        "snapshot_date": (snapshot_date or date.today()).isoformat(),
        "visibility": "private" if private else "public_candidate",
        "records": list(records.values()),
        "relations": kept,
        "external_reference_ids": externals,
    }
