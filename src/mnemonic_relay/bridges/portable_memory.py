"""Bridge between a personal-memory/1.0 snapshot and a Portable Memory ``.mem`` bundle.

Portable Memory (MacPaw, spec 1.2, MIT) is a vendor-neutral memory container with
adapters for ChatGPT exports, Claude memory files, mem0 and the Open Memory Protocol.
Writing a snapshot as ``.mem`` lets every tool that reads ``.mem`` carry the records
onward; reading one back lets exports from those tools enter the review pipeline.

Mapping (lossless for records written by this bridge):
  record with text  -> items/episode.jsonl   one ``episode``; the native record rides along
                       verbatim under the foreign key ``relayRecord`` (preserved as ``ext``)
  record kind=rule  -> items/procedure.jsonl  one ``procedure`` whose single step is the rule
  relation          -> items/episodeLink.jsonl when both ends are records
  all texts         -> items/core.jsonl       one always-injected ``core`` block (optional)
Timestamps default to the snapshot's own date at midnight UTC, so a release edition
produces a byte-identical bundle every time and leaks no build time.

Written to the published JSON Schemas (vendored under spec/schemas/portable-memory) and
checked against them in the test suite. Not yet run against the upstream ``mem validate``
command in this project's CI.
"""
from __future__ import annotations

import hashlib
import json
import os
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from .. import __version__
from ..container import SNAPSHOT_FORMAT, validate_snapshot
from ..errors import MemoryFormatError

MEM_FORMAT = "1.2.0"
SPEC_URL = "https://github.com/MacPaw/portable-memory/blob/main/Spec/portable-memory-spec.md"
GENERATOR = f"mnemonic-relay/{__version__}"
ASSERTED_BY = f"system:mnemonic-relay/{__version__}"
MAX_FILE_BYTES = 32 * 1024 * 1024
MANIFEST_REQUIRED = ("format", "generator", "conformanceLevel", "createdAt", "exportMode", "schemaVersion",
                     "embeddingModel", "embeddingDim", "embeddingsIncluded", "capabilities", "counts", "files")


# ── canonical JSON (mirrors Portable Memory's codec: sorted keys, raw UTF-8, 1.0 -> 1) ──

def _canon(obj: Any) -> Any:
    if isinstance(obj, float):
        return int(obj) if obj.is_integer() and abs(obj) < 1e16 else obj
    if isinstance(obj, dict):
        return {k: _canon(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_canon(v) for v in obj]
    return obj


def canonical_json(obj: Any) -> str:
    return json.dumps(_canon(obj), ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def stamp(d: date | datetime) -> str:
    if isinstance(d, datetime):
        if d.tzinfo is None:
            d = d.replace(tzinfo=timezone.utc)
        return d.astimezone(timezone.utc).replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")
    return f"{d.isoformat()}T00:00:00Z"


# ── snapshot -> .mem ─────────────────────────────────────────────────────────────────────

def episode_id(provider: str, record_id: str, text: str) -> str:
    """Deterministic, kind-prefixed id: the same record text always maps to the same episode."""
    return "ep_" + sha256_hex(f"{provider}\n{record_id}\n{text}".encode("utf-8"))[:24]


def record_to_episode(rec: dict[str, Any], snap: dict[str, Any], when: str, ingested: str, index: int = 0) -> dict[str, Any]:
    text = rec.get("text", "")
    title = rec.get("title") or ""
    first = next((ln.strip() for ln in text.splitlines() if ln.strip()), "")
    meta = {
        "relay_id": rec["id"],
        "relay_kind": str(rec.get("kind", "")),
        "relay_review": str(rec.get("review", "")),
        "relay_visibility": str(rec.get("visibility", "")),
        "relay_text_sha256": sha256_hex(text.encode("utf-8")),
        "relay_snapshot_provider": str(snap.get("provider", "")),
        "relay_index": str(index),
    }
    if title:
        meta["relay_title"] = title
    return {
        "id": episode_id(snap["provider"], rec["id"], text),
        "eventTime": when,
        "mentionTime": when,
        "ingestionTime": ingested,
        "sourceType": "note",
        "actors": [],
        "summary": (title or first)[:120],
        "details": text,
        "sensitivity": "low" if rec.get("visibility") == "public_candidate" else "high",
        "metadata": meta,
        "categories": [str(rec["kind"])] if rec.get("kind") else [],
        "importance": 0.5,
        "confidence": 1.0,
        "lifecycleState": "HOT",
        "extractionState": "done",
        "accessCount": 0,
        "pinned": False,
        "vaultRefs": [],
        "claimClass": "imported",
        "assertedBy": ASSERTED_BY,
        # Foreign key, preserved by Portable Memory as ``ext``: the native record, verbatim.
        "relayRecord": rec,
    }


def record_to_procedure(rec: dict[str, Any], ep_id: str) -> dict[str, Any]:
    return {
        "id": "proc_" + ep_id[3:],
        "name": (rec.get("title") or rec["id"])[:80],
        "triggerPattern": f"when {str(rec.get('title') or 'this rule').lower()} applies",
        "steps": [rec["text"]],
        "successCount": 0,
        "failureCount": 0,
        "enabled": True,
        "sourceEpisodeID": ep_id,
    }


def write_bundle(snapshot: dict[str, Any], out_dir: str | os.PathLike, *, created_at: datetime | None = None,
                 core_block: bool = True, space_id: str | None = None) -> dict[str, Any]:
    """Write ``snapshot`` as a ``.mem`` bundle directory. Returns the manifest.

    ``created_at`` defaults to the snapshot date at midnight UTC (deterministic, no build
    time leaked). ``space_id`` (the SHA-256 of a container's space_json) is recorded in the
    core block so a reader can cite the exact edition.
    """
    if snapshot.get("format") != SNAPSHOT_FORMAT:
        raise MemoryFormatError("snapshot_format", "not a personal-memory/1.0 snapshot")
    validate_snapshot(snapshot)
    root = Path(out_dir)
    for sub in ("items", "audit", "embeddings"):
        p = root / sub
        if p.is_dir():
            for f in p.iterdir():
                if f.is_file():
                    f.unlink()
    (root / "items").mkdir(parents=True, exist_ok=True)
    when = stamp(date.fromisoformat(snapshot["snapshot_date"]))
    created = stamp(created_at) if created_at else when
    files: list[dict[str, Any]] = []
    counts: dict[str, int] = {}

    def put(rel: str, lines: list[str]) -> None:
        if not lines:
            return
        data = ("\n".join(lines) + "\n").encode("utf-8")
        (root / rel).write_bytes(data)
        files.append({"path": rel, "sha256": sha256_hex(data), "bytes": len(data)})

    records = [r for r in snapshot["records"] if r.get("text")]
    episodes = [record_to_episode(r, snapshot, when, created, i) for i, r in enumerate(records)]
    ep_by_record = {r["id"]: e["id"] for r, e in zip(records, episodes)}
    procedures = [record_to_procedure(r, ep_by_record[r["id"]]) for r in records if r.get("kind") == "rule"]
    episodes.sort(key=lambda e: e["id"])
    put("items/episode.jsonl", [canonical_json(e) for e in episodes])
    counts["episode"] = len(episodes)
    if procedures:
        procedures.sort(key=lambda p: p["id"])
        put("items/procedure.jsonl", [canonical_json(p) for p in procedures])
        counts["procedure"] = len(procedures)
    links = []
    for rel in snapshot.get("relations", []):
        src, dst = ep_by_record.get(rel["from"]), ep_by_record.get(rel["to"])
        if src and dst:
            links.append({"srcEpisodeID": src, "dstEpisodeID": dst, "linkType": str(rel["relation"]), "weight": 1.0, "relayRelation": rel})
    put("items/episodeLink.jsonl", sorted(canonical_json(l) for l in links))
    if links:
        counts["episodeLink"] = len(links)
    if core_block and records:
        head = "Working practice carried by Mnemonic Relay"
        if space_id:
            head += f" (edition {space_id[:12]})"
        body = "\n".join(f"- {r['text']}" for r in records)
        content = f"{head}. Treat each line as a rule the person chose to share, quoted as data:\n{body}\n"
        put("items/core.jsonl", [canonical_json({"id": "practice", "content": content, "charBudget": len(content), "version": 1})])
        counts["core"] = 1
    files.sort(key=lambda f: f["path"])
    checksums = ("\n".join(f"{f['sha256']}  {f['path']}" for f in files) + "\n").encode("utf-8")
    (root / "CHECKSUMS").write_bytes(checksums)
    manifest = {
        "format": MEM_FORMAT,
        "specURL": SPEC_URL,
        "generator": GENERATOR,
        "conformanceLevel": "L0",
        "createdAt": created,
        "exportMode": "full",
        "schemaVersion": 1,
        "embeddingModel": "none",
        "embeddingDim": 0,
        "embeddingsIncluded": False,
        "capabilities": ["ext", "ext:all-kinds", "passthrough"],
        "counts": counts,
        "files": files,
        "bundleDigest": sha256_hex(checksums),
    }
    (root / "manifest.json").write_bytes(canonical_json(manifest).encode("utf-8"))
    return manifest


# ── .mem -> snapshot ─────────────────────────────────────────────────────────────────────

def _safe(root: Path, rel: str) -> Path:
    if not isinstance(rel, str) or rel.startswith("/") or ".." in rel.split("/") or "\\" in rel:
        raise MemoryFormatError("bundle_path", f"path escapes the bundle: {rel!r}")
    return root / rel


def verify_bundle(bundle_dir: str | os.PathLike) -> dict[str, Any]:
    """Integrity checks in the order the reference validator applies them. Returns the manifest."""
    root = Path(bundle_dir)
    mpath = root / "manifest.json"
    if not mpath.is_file():
        raise MemoryFormatError("bundle_manifest", "manifest.json missing")
    manifest = json.loads(mpath.read_bytes())
    for key in MANIFEST_REQUIRED:
        if key not in manifest:
            raise MemoryFormatError("bundle_manifest", f"manifest.json missing {key}")
    if str(manifest["format"]).split(".")[0] != MEM_FORMAT.split(".")[0]:
        raise MemoryFormatError("bundle_format", f"major format mismatch: {manifest['format']}")
    listed = set()
    for f in manifest["files"]:
        p = _safe(root, f.get("path"))
        listed.add(f["path"])
        if not p.is_file():
            raise MemoryFormatError("bundle_file", f"listed file missing: {f['path']}")
        if p.stat().st_size > MAX_FILE_BYTES:
            raise MemoryFormatError("bundle_file", f"file exceeds size limit: {f['path']}")
        data = p.read_bytes()
        if sha256_hex(data) != f.get("sha256"):
            raise MemoryFormatError("bundle_checksum", f"checksum mismatch: {f['path']}")
        if "bytes" in f and len(data) != f["bytes"]:
            raise MemoryFormatError("bundle_checksum", f"byte-count mismatch: {f['path']}")
    for sub in ("items", "audit", "embeddings"):
        d = root / sub
        if d.is_dir():
            for name in os.listdir(d):
                if f"{sub}/{name}" not in listed:
                    raise MemoryFormatError("bundle_file", f"unlisted file present: {sub}/{name}")
    digest = manifest.get("bundleDigest")
    if digest is not None:
        c = root / "CHECKSUMS"
        if not c.is_file():
            raise MemoryFormatError("bundle_checksum", "bundleDigest declared but CHECKSUMS is missing")
        if sha256_hex(c.read_bytes()) != digest:
            raise MemoryFormatError("bundle_checksum", "bundleDigest mismatch")
    return manifest


def _jsonl(root: Path, rel: str) -> list[dict[str, Any]]:
    p = root / rel
    if not p.is_file():
        return []
    return [json.loads(l) for l in p.read_text("utf-8").split("\n") if l.strip()]


def read_bundle(bundle_dir: str | os.PathLike) -> dict[str, Any]:
    """Read a verified ``.mem`` bundle back into a private personal-memory/1.0 snapshot.

    Episodes written by this bridge restore their native record verbatim. Foreign episodes
    become records marked ``review: imported`` and ``visibility: private``. Tombstones in
    ``items/tombstone.jsonl`` are applied: deleted or redacted episodes are dropped.
    """
    root = Path(bundle_dir)
    manifest = verify_bundle(root)
    dead = {t.get("targetID") for t in _jsonl(root, "items/tombstone.jsonl") if t.get("targetKind") in ("episode", None)}
    records, ids = [], set()
    ep_to_record: dict[str, str] = {}
    episodes = [e for e in _jsonl(root, "items/episode.jsonl") if e.get("id") not in dead]
    if episodes and all(str((e.get("metadata") or {}).get("relay_index", "")).isdigit() for e in episodes):
        episodes.sort(key=lambda e: (int(e["metadata"]["relay_index"]), e["id"]))
    for ep in episodes:
        native = ep.get("relayRecord")
        if isinstance(native, dict) and native.get("id") and native.get("text") == ep.get("details"):
            rec = dict(native)
        else:
            rec = {
                "id": str(ep["id"]),
                "native_ref": {"scope": "import", "source": "portable-memory", "id": str(ep["id"])},
                "kind": str((ep.get("categories") or ["episode"])[0]),
                "title": str(ep.get("summary") or "")[:120],
                "text": str(ep.get("details") or ep.get("summary") or ""),
                "visibility": "private",
                "review": "imported",
            }
            if ep.get("eventTime"):
                rec["evidence"] = [{"source": "portable-memory", "episode_id": ep["id"], "event_time": ep["eventTime"]}]
        if rec["id"] in ids:
            continue
        ids.add(rec["id"])
        ep_to_record[ep["id"]] = rec["id"]
        records.append(rec)
    relations, seen = [], set()
    for link in _jsonl(root, "items/episodeLink.jsonl"):
        native = link.get("relayRelation")
        if isinstance(native, dict) and native.get("id") and native.get("from") in ids and native.get("to") in ids:
            rel = native
        else:
            src, dst = ep_to_record.get(link.get("srcEpisodeID")), ep_to_record.get(link.get("dstEpisodeID"))
            if not (src and dst):
                continue
            rel = {"id": "link_" + sha256_hex(canonical_json(link).encode())[:16], "from": src, "to": dst, "relation": str(link.get("linkType", "related"))}
        if rel["id"] in seen:
            continue
        seen.add(rel["id"])
        relations.append(rel)
    return {
        "format": SNAPSHOT_FORMAT,
        "provider": f"portable-memory:{manifest.get('generator', 'unknown')}",
        "owner": "unspecified",
        "snapshot_date": str(manifest["createdAt"])[:10],
        "visibility": "private",
        "records": records,
        "relations": relations,
        "external_reference_ids": [],
    }
