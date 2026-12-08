"""Import directories of Markdown memory: Claude Code auto-memory, Claude API memory-tool
files, and the knowledge/record packages that assistants such as Perplexity and Lovable export.

Every layout seen so far is one of three shapes, and this importer handles all of them:

* an index (``MEMORY.md``) whose bullets link topic files, each topic file opening with a YAML
  front matter block (``name``, ``description``, ``type``) followed by free text;
* folders of small pages (``records/work/work.role.md``, ``knowledge/entities/<name>.md``) where
  the folder or the dotted file name says what kind of record it is;
* one compiled file with many ``##`` sections, each section a record of its own.

Each page or section becomes one private record; the text is carried verbatim for a person to
review. Nothing is summarized or rewritten. Source trees (``source/``, ``src/``,
``node_modules/``) are skipped: code is not memory.
"""
from __future__ import annotations

import re
from datetime import date
from pathlib import Path
from typing import Any, Iterable

from ..snapshot import Entry, build_snapshot

FRONT_MATTER = re.compile(r"\A---\s*\n(.*?)\n---\s*\n", re.S)
INDEX_LINK = re.compile(r"^\s*[-*]\s+\[([^\]]+)\]\(([^)]+)\)\s*(?:[-–—:]\s*(.*))?$")
INDEX_PLAIN = re.compile(r"^\s*[-*]\s+(.+?)\s*$")
HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
ISO_DATE = re.compile(r"(?<!\d)(\d{4}-\d{2}-\d{2})(?!\d)")
MONTH_YEAR = re.compile(r"\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?\s+((?:19|20)\d{2})\b", re.I)
DEFAULT_EXCLUDE = ("source", "src", "node_modules", ".git", "dist", "build")
CONTAINER_DIRS = {"knowledge", "records", "memory", "memories", "pages", "notes"}
SINGULAR = {"entities": "entity", "learnings": "learning", "preferences": "preference", "projects": "project",
            "concepts": "concept", "people": "person", "interests": "interest", "tools": "tool", "events": "event",
            "communication": "communication", "goals": "goal", "hobbies": "hobby"}
SPLIT_THRESHOLD = 6000   # bytes; a file this large with several ## sections is split into one record per section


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


def _date_from(*texts: str) -> date | None:
    for text in texts:
        m = ISO_DATE.search(text or "")
        if m:
            try:
                return date.fromisoformat(m.group(1))
            except ValueError:
                pass
        m = MONTH_YEAR.search(text or "")
        if m:
            from .paste import parse_date
            return parse_date(f"{m.group(1)} {m.group(2)}")
    return None


def _strip_repeated_title(body: str) -> tuple[str | None, str]:
    """Pages often open with the same H1 twice; keep the title once and drop the heading lines."""
    lines = body.strip().splitlines()
    title = None
    while lines and (m := HEADING.match(lines[0])) and len(m.group(1)) == 1 and (title is None or m.group(2) == title):
        title = m.group(2)
        lines = lines[1:]
        while lines and not lines[0].strip():
            lines = lines[1:]
    return title, "\n".join(lines).strip()


def _kind_for(path: Path, root: Path, fields: dict[str, str], title: str | None) -> tuple[str, str | None]:
    if fields.get("type"):
        return fields["type"].lower(), None
    stem = path.stem
    if "." in stem and re.match(r"^[a-z_]+\.", stem):          # work.role, people.professional_contacts.Forrest
        parts = stem.split(".")
        return SINGULAR.get(parts[0], parts[0]), ".".join(parts[1:]) or None
    parents = [p.name.lower() for p in path.relative_to(root).parents if p.name]
    for i, name in enumerate(parents):                          # a known collection folder names the kind...
        if name in SINGULAR:
            return SINGULAR[name], (parents[i - 1] if i else None)   # ...and the folder below it is the subkind
    for name in parents:                                        # otherwise the nearest folder that is not a container
        if name not in CONTAINER_DIRS:
            return SINGULAR.get(name, name), None
    return "note", None


def _sections(body: str) -> list[tuple[str, str]]:
    """Split on ``##`` headings; text before the first heading becomes a section of its own."""
    out: list[tuple[str, list[str]]] = []
    current_title: str | None = None
    current: list[str] = []
    for line in body.splitlines():
        m = HEADING.match(line)
        if m and len(m.group(1)) == 2:
            if current and "".join(current).strip():
                out.append((current_title or "", current))
            current_title, current = m.group(2), []
        else:
            current.append(line)
    if current and "".join(current).strip():
        out.append((current_title or "", current))
    return [(t, "\n".join(ls).strip()) for t, ls in out if "\n".join(ls).strip()]


def entries_from_dir(root: str | Path, *, exclude: Iterable[str] = DEFAULT_EXCLUDE, skip_files: Iterable[str] = (),
                     split_large: bool = True) -> list[Entry]:
    root = Path(root)
    if not root.is_dir():
        raise FileNotFoundError(f"{root} is not a directory")
    exclude, skip_files = set(exclude), set(skip_files)
    entries: list[Entry] = []
    linked: set[Path] = set()
    index = root / "MEMORY.md"
    if index.is_file():
        for number, line in enumerate(index.read_text("utf-8").splitlines(), start=1):
            m = INDEX_LINK.match(line)
            if m:
                linked.add((index.parent / m.group(2)).resolve())
                continue
            m = INDEX_PLAIN.match(line)
            if m and not m.group(1).startswith("#"):
                entries.append(Entry(content=m.group(1), section="index", line=number, extra={"path": "MEMORY.md"}))
    for path in sorted(root.rglob("*.md")):
        rel = path.relative_to(root)
        if path.name == "MEMORY.md" or path.name in skip_files or str(rel) in skip_files:
            continue
        if any(part in exclude for part in rel.parts[:-1]):
            continue
        fields, body = front_matter(path.read_text("utf-8", errors="replace"))
        title, body = _strip_repeated_title(body)
        if not body:
            continue
        kind, subkind = _kind_for(path, root, fields, title)
        title = fields.get("name") or title or path.stem
        when = _date_from(path.stem, title, fields.get("date", ""))
        base_extra = {"path": str(rel)}
        if subkind:
            base_extra["subkind"] = subkind
        if fields.get("description"):
            base_extra["description"] = fields["description"]
        if path.resolve() in linked:
            base_extra["indexed"] = "MEMORY.md"
        sections = _sections(body) if split_large and len(body) > SPLIT_THRESHOLD else []
        if len(sections) > 1:
            for n, (section_title, text) in enumerate(sections, start=1):
                section_date = _date_from(section_title) or when
                entries.append(Entry(content=text, section=kind, line=n, date=section_date,
                                     date_raw=section_date.isoformat() if section_date else None,
                                     extra={**base_extra, "title": section_title or f"{title} ({n})", "page": title}))
        else:
            entries.append(Entry(content=body, section=kind, line=1, date=when, date_raw=when.isoformat() if when else None,
                                 extra={**base_extra, "title": title}))
    return entries


def import_dir(root: str | Path, *, source: str = "claude-code", owner: str = "unspecified", snapshot_date: date | None = None,
               exclude: Iterable[str] = DEFAULT_EXCLUDE, skip_files: Iterable[str] = (), split_large: bool = True) -> dict[str, Any]:
    entries = entries_from_dir(root, exclude=exclude, skip_files=skip_files, split_large=split_large)
    return build_snapshot(entries, source=source, owner=owner, snapshot_date=snapshot_date)
