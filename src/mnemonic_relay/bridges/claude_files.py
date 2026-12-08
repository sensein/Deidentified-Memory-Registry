"""Import Claude Code auto-memory and Claude API memory-tool files.

Both are directories of Markdown: an index (``MEMORY.md``) whose bullets link topic
files, and topic files that open with a YAML front matter block (``name``,
``description``, ``type``) followed by free text. Each topic file becomes one private
record; index bullets that link nothing become records of their own. Nothing is
summarized or rewritten: the text is carried verbatim for a person to review.
"""
from __future__ import annotations

import re
from datetime import date
from pathlib import Path
from typing import Any

from ..snapshot import Entry, build_snapshot

FRONT_MATTER = re.compile(r"\A---\s*\n(.*?)\n---\s*\n", re.S)
INDEX_LINK = re.compile(r"^\s*[-*]\s+\[([^\]]+)\]\(([^)]+)\)\s*(?:[-–—:]\s*(.*))?$")
INDEX_PLAIN = re.compile(r"^\s*[-*]\s+(.+?)\s*$")


def front_matter(text: str) -> tuple[dict[str, str], str]:
    m = FRONT_MATTER.match(text)
    if not m:
        return {}, text
    fields: dict[str, str] = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            fields[k.strip().lower()] = v.strip().strip("'\"")
    return fields, text[m.end():]


def entries_from_dir(root: str | Path) -> list[Entry]:
    root = Path(root)
    if not root.is_dir():
        raise FileNotFoundError(f"{root} is not a directory")
    entries: list[Entry] = []
    linked: set[Path] = set()
    index = root / "MEMORY.md"
    if index.is_file():
        for number, line in enumerate(index.read_text("utf-8").splitlines(), start=1):
            m = INDEX_LINK.match(line)
            if m:
                target = (index.parent / m.group(2)).resolve()
                linked.add(target)
                continue
            m = INDEX_PLAIN.match(line)
            if m and not m.group(1).startswith("#"):
                entries.append(Entry(content=m.group(1), section="Index", line=number, extra={"path": "MEMORY.md"}))
    for path in sorted(p for p in root.rglob("*.md") if p.name != "MEMORY.md"):
        fields, body = front_matter(path.read_text("utf-8"))
        body = body.strip()
        if not body:
            continue
        title = fields.get("name") or next((l.lstrip("# ").strip() for l in body.splitlines() if l.startswith("#")), path.stem)
        section = fields.get("type") or ("Topics" if path.resolve() in linked else "Files")
        extra = {"path": str(path.relative_to(root)), "title": title}
        if fields.get("description"):
            extra["description"] = fields["description"]
        entries.append(Entry(content=body, section=section, line=1, extra=extra))
    return entries


def import_dir(root: str | Path, *, source: str = "claude-code", owner: str = "unspecified",
               snapshot_date: date | None = None) -> dict[str, Any]:
    return build_snapshot(entries_from_dir(root), source=source, owner=owner, snapshot_date=snapshot_date)
