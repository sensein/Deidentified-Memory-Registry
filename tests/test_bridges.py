import json
from datetime import date
from pathlib import Path

import pytest

from conftest import RELEASE, ROOT
from mnemonic_relay import container as c
from mnemonic_relay import snapshot as sn
from mnemonic_relay.bridges import claude_files, context, paste
from mnemonic_relay.bridges import portable_memory as pm
from mnemonic_relay.errors import MemoryFormatError

PASTE = """Here is the export:

```
## Instructions
[2025-01-05] - Always answer with sources.
## Identity
[unknown] - Lives in a mid-sized city.
**Projects**
2025-03-01 - Memory format: a shared file for working rules.
  Second line of the project note.
Preferences:
- Prefers metric units
1. Likes short answers
```
That is the complete set.
"""


def test_paste_parse_variants():
    entries = paste.parse(PASTE)
    assert [e.section for e in entries] == ["Instructions", "Identity", "Projects", "Preferences", "Preferences"]
    assert entries[0].date == date(2025, 1, 5) and entries[1].date is None and entries[1].date_raw == "unknown"
    assert entries[2].content == "Memory format: a shared file for working rules.\nSecond line of the project note."
    assert entries[3].content == "Prefers metric units" and entries[4].content == "Likes short answers"
    assert paste.parse("one paragraph\n\nanother paragraph")[1].content == "another paragraph"
    assert paste.parse_date("March 2025") == date(2025, 3, 1) and paste.parse_date("Jan 3rd, 2024") == date(2024, 1, 3)


def test_paste_import_export_roundtrip():
    snap = paste.import_paste(PASTE, source="ChatGPT", snapshot_date=date(2026, 1, 1))
    assert snap["visibility"] == "private" and snap["provider"] == "import:chatgpt"
    assert {r["kind"] for r in snap["records"]} == {"instruction", "identity", "project", "preference"}
    assert all(r["review"] == "imported" and r["visibility"] == "private" for r in snap["records"])
    c.validate_snapshot(snap)
    text = paste.export_paste(snap)
    again = paste.import_paste(text, source="chatgpt", snapshot_date=date(2026, 1, 1))
    assert [r["text"] for r in again["records"]] == [r["text"] for r in snap["records"]]
    assert "[2025-01-05] - Always answer with sources." in text and "[unknown] - Lives in a mid-sized city." in text


def test_context_styles():
    m = c.load(RELEASE)
    for style in context.STYLES:
        out = context.render(m.snapshot, style, space_id=m.space_id, source_name="team-practice.memory")
        assert "r02" in out and "smallest test" in out
    assert context.render(m.snapshot, "cursor").startswith("---\ndescription:")
    assert json.loads(context.render(m.snapshot, "json"))["rules"][0]["id"] == "r01"
    with pytest.raises(ValueError):
        context.render(m.snapshot, "nope")


def test_portable_memory_roundtrip_and_schemas(tmp_path):
    m = c.load(RELEASE)
    manifest = pm.write_bundle(m.snapshot, tmp_path / "tp.mem", space_id=m.space_id)
    assert manifest["counts"] == {"episode": 6, "procedure": 6, "core": 1}
    assert pm.verify_bundle(tmp_path / "tp.mem")["bundleDigest"] == manifest["bundleDigest"]
    back = pm.read_bundle(tmp_path / "tp.mem")
    assert back["records"] == m.snapshot["records"] and back["visibility"] == "private"
    # deterministic: a second write is byte-identical
    pm.write_bundle(m.snapshot, tmp_path / "tp2.mem", space_id=m.space_id)
    assert (tmp_path / "tp.mem" / "manifest.json").read_bytes() == (tmp_path / "tp2.mem" / "manifest.json").read_bytes()
    jsonschema = pytest.importorskip("jsonschema")
    schemas = ROOT / "spec" / "schemas" / "portable-memory"
    for kind in ("episode", "procedure", "core"):
        validator = jsonschema.Draft202012Validator(json.loads((schemas / f"{kind}.schema.json").read_text()))
        for line in (tmp_path / "tp.mem" / "items" / f"{kind}.jsonl").read_text().splitlines():
            validator.validate(json.loads(line))
    jsonschema.Draft202012Validator(json.loads((schemas / "manifest.schema.json").read_text())).validate(manifest)


def test_portable_memory_tamper_tombstone_and_foreign_episodes(tmp_path):
    m = c.load(RELEASE)
    root = tmp_path / "t.mem"
    pm.write_bundle(m.snapshot, root)
    episodes = (root / "items" / "episode.jsonl").read_text()
    (root / "items" / "episode.jsonl").write_text(episodes.replace("Separate", "Conflate"))
    with pytest.raises(MemoryFormatError) as info:
        pm.read_bundle(root)
    assert info.value.code == "bundle_checksum"
    # foreign bundle with a tombstone
    foreign = tmp_path / "f.mem"
    (foreign / "items").mkdir(parents=True)
    eps = [{"id": "ep_a", "eventTime": "2025-01-01T00:00:00Z", "mentionTime": "2025-01-01T00:00:00Z", "ingestionTime": "2025-01-01T00:00:00Z",
            "sourceType": "chat", "actors": [], "summary": "Keep", "details": "A kept episode.", "sensitivity": "high", "metadata": {},
            "categories": ["note"], "importance": 0.5, "confidence": 1, "lifecycleState": "HOT", "extractionState": "done", "accessCount": 0, "pinned": False, "vaultRefs": []},
           ]
    eps.append(dict(eps[0], id="ep_b", summary="Gone", details="A deleted episode."))
    files = []
    def put(rel, lines):
        data = ("\n".join(lines) + "\n").encode()
        (foreign / rel).write_bytes(data)
        files.append({"path": rel, "sha256": pm.sha256_hex(data), "bytes": len(data)})
    put("items/episode.jsonl", [json.dumps(e) for e in eps])
    put("items/tombstone.jsonl", [json.dumps({"id": "t1", "op": "delete", "targetKind": "episode", "targetID": "ep_b", "deletedAt": "2025-02-01T00:00:00Z", "actor": "user", "derived": {}})])
    manifest = {"format": "1.2.0", "generator": "other/1", "conformanceLevel": "L0", "createdAt": "2025-02-01T00:00:00Z", "exportMode": "full",
                "schemaVersion": 1, "embeddingModel": "none", "embeddingDim": 0, "embeddingsIncluded": False, "capabilities": [], "counts": {"episode": 2}, "files": files}
    (foreign / "manifest.json").write_text(json.dumps(manifest))
    snap = pm.read_bundle(foreign)
    assert [r["text"] for r in snap["records"]] == ["A kept episode."]
    assert snap["records"][0]["review"] == "imported" and snap["records"][0]["visibility"] == "private"
    (foreign / "items" / "extra.jsonl").write_text("{}\n")
    with pytest.raises(MemoryFormatError) as info:
        pm.read_bundle(foreign)
    assert info.value.code == "bundle_file"


def test_claude_files_import():
    snap = claude_files.import_dir(ROOT / "tests" / "fixtures" / "claude-files", snapshot_date=date(2026, 1, 1))
    kinds = {r["title"]: r["kind"] for r in snap["records"]}
    assert kinds == {"Testing conventions": "project", "Prefers pytest over unittest": "index"}
    assert all(r["visibility"] == "private" for r in snap["records"])


def test_merge_collapses_duplicates_and_keeps_conflicts():
    a = paste.import_paste("- Prefers metric units\n- Likes short answers", source="chatgpt", snapshot_date=date(2026, 1, 1))
    b = paste.import_paste("- Prefers metric units\n- Dislikes long answers", source="chatgpt", snapshot_date=date(2026, 1, 2))
    merged = sn.merge([a, b], snapshot_date=date(2026, 1, 3))
    assert len(merged["records"]) == 3 and merged["visibility"] == "private"
    conflict = dict(a["records"][0], text="Prefers imperial units")
    merged = sn.merge([a, {**a, "records": [conflict]}], snapshot_date=date(2026, 1, 3))
    assert sorted(r["id"] for r in merged["records"])[-1].endswith("#2")
    c.validate_snapshot(merged)


def test_schema_and_write(tmp_path):
    snap = c.load(RELEASE).snapshot
    assert sn.validate_with_schema(snap) == []
    sn.write_snapshot(snap, tmp_path / "s.json")
    assert sn.load_snapshot(tmp_path / "s.json") == snap
    with pytest.raises(MemoryFormatError):
        sn.write_snapshot(snap, tmp_path / "s.json")


def test_markdown_package_import_kinds_split_and_exclusions():
    root = ROOT / "tests" / "fixtures" / "knowledge-package"
    snap = claude_files.import_dir(root, source="perplexity", snapshot_date=date(2026, 1, 1))
    by_title = {r["title"]: r for r in snap["records"]}
    assert by_title["Prefers concise email drafts"]["kind"] == "preference"
    assert by_title["Prefers concise email drafts"]["text"].startswith("For routine follow-ups")   # repeated H1 removed
    work = by_title["work.spreadsheet.workflow"]
    assert work["kind"] == "career" and work["evidence"][0]["subkind"] == "spreadsheet.workflow"
    demo = by_title["Demo App (12 messages, Jun 2026)"]
    assert demo["kind"] == "project" and demo["evidence"][0]["date"] == "2026-06-01" and demo["evidence"][0]["subkind"] == "demo-app"
    assert not any("index.ts" in (r.get("evidence") or [{}])[0].get("path", "") for r in snap["records"])
    learnings = [r for r in snap["records"] if r["title"].startswith("Dream Learnings")]
    assert len(learnings) == 10 and learnings[0]["evidence"][0]["date"] == "2026-11-19" and learnings[0]["evidence"][0]["page"] == "Compiled memory"
    assert "Overview paragraph." in {r["text"] for r in snap["records"]}
    skipped = claude_files.import_dir(root, source="perplexity", skip_files=["compiled.md"], snapshot_date=date(2026, 1, 1))
    assert len(skipped["records"]) == 3
    unsplit = claude_files.import_dir(root, source="perplexity", split_large=False, snapshot_date=date(2026, 1, 1))
    assert len(unsplit["records"]) == 4
