"""Memory-transfer text: the plain-text paste that assistants exchange today.

Grammar (tolerant on input, strict on output). It mirrors the rules that the
Portable Memory reference adapters treat as normative, so text produced here
is accepted by Claude's and Gemini's import pages and by `mem paste`:

* Only fenced ``` blocks are read when any exist; otherwise the whole text.
* Headers (`## Preferences`, `**Projects**`, `Preferences:`, `TOOLS`) set the
  section of the entries that follow and are never entries themselves.
* Entries: `[date] - content` with `-`, `–`, `—` or `:` as separator; a bare
  ISO date `2026-01-15 - content`; bulleted or numbered lines; undated lines.
  Bracket text that is not a date (`[unknown]`, `[n/a]`) is kept verbatim and
  the entry is undated.
* Indented lines continue the previous entry.
* Text with no markers at all is read as blank-line separated paragraphs.

Output: `[YYYY-MM-DD] - first line` or `[unknown] - first line`, continuation
lines indented by two spaces, optional `## Section` headers.
"""
from __future__ import annotations

import re
from datetime import date

from ..snapshot import Entry, build_snapshot, to_entries

__all__ = ["Entry", "parse", "render", "body_lines", "parse_date", "import_paste", "export_paste"]

_BULLETS = ("-", "*", "•", "–", "—")
_SEPARATORS = ("-", "–", "—", ":")
_MONTHS = {m: i for i, names in enumerate([
    ("jan", "january"), ("feb", "february"), ("mar", "march"), ("apr", "april"), ("may",),
    ("jun", "june"), ("jul", "july"), ("aug", "august"), ("sep", "sept", "september"),
    ("oct", "october"), ("nov", "november"), ("dec", "december")], start=1) for m in names}
_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def body_lines(text: str) -> list[str]:
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    inside, saw_fence, fenced = False, False, []
    for line in lines:
        if line.strip().startswith("```"):
            saw_fence, inside = True, not inside
            continue
        if inside:
            fenced.append(line)
    return fenced if saw_fence else lines


def parse(text: str) -> list[Entry]:
    lines = body_lines(text)
    if not any(_is_marker(l) for l in lines):
        return _paragraphs(lines)
    entries: list[Entry] = []
    section: str | None = None
    current: Entry | None = None
    for number, raw in enumerate(lines, start=1):
        stripped = raw.strip()
        if not stripped:
            current = None
            continue
        if current is not None and raw[0] in (" ", "\t"):
            current.content += "\n" + stripped
            continue
        body, bulleted = _strip_bullet(stripped)
        header = _header(body, bulleted)
        if header is not None:
            section, current = header, None
            continue
        date_raw, content = _split_date(body)
        if not content:
            current = None
            continue
        current = Entry(content=content, section=section, date_raw=date_raw,
                        date=parse_date(date_raw) if date_raw else None, line=number)
        entries.append(current)
    return entries


def render(entries, *, group_by_section: bool = False, undated: str = "unknown") -> str:
    """Render entries as paste-ready lines. Undated entries get `[unknown]`."""
    out: list[str] = []
    if group_by_section:
        order, groups = [], {}
        for e in entries:
            key = e.section or ""
            groups.setdefault(key, []) or order.append(key)
            groups[key].append(e)
        for i, key in enumerate(order):
            if i:
                out.append("")
            if key:
                out.append("## " + key)
            out.extend(_render_lines(groups[key], undated))
    else:
        out.extend(_render_lines(entries, undated))
    return "\n".join(out) + ("\n" if out else "")


def _render_lines(entries, undated: str) -> list[str]:
    out = []
    for e in entries:
        text = (e.content or "").strip()
        if not text:
            continue
        parts = text.split("\n")
        stamp = e.date.isoformat() if e.date else undated
        out.append(f"[{stamp}] - {parts[0].strip()}")
        out.extend("  " + p.strip() for p in parts[1:])
    return out


def _paragraphs(lines: list[str]) -> list[Entry]:
    entries, buf, start = [], [], 0
    for number, raw in enumerate(lines, start=1):
        s = raw.strip()
        if s:
            if not buf:
                start = number
            buf.append(s)
        elif buf:
            entries.append(Entry(content="\n".join(buf), line=start)); buf = []
    if buf:
        entries.append(Entry(content="\n".join(buf), line=start))
    return entries


def _is_marker(line: str) -> bool:
    s = line.strip()
    if not s:
        return False
    body, bulleted = _strip_bullet(s)
    return bulleted or body.startswith("[") or _header(body, bulleted) is not None or _bare_iso(body) is not None


def _strip_bullet(s: str) -> tuple[str, bool]:
    for b in _BULLETS:
        if s.startswith(b + " "):
            return s[len(b):].lstrip(), True
    body = s[1:] if s.startswith("(") else s
    i = 0
    while i < len(body) and i < 3 and body[i].isdigit():
        i += 1
    if 0 < i < len(body) and body[i] in ".)" and i + 1 < len(body) and body[i + 1] == " ":
        return body[i + 1:].lstrip(), True
    return s, False


def _header(text: str, bulleted: bool) -> str | None:
    if bulleted or not text or text.startswith("["):
        return None
    if text.startswith("#"):
        return text.lstrip("#").strip() or None
    if text.startswith("**"):
        inner = text.rstrip(":").strip()
        if inner.endswith("**") and len(inner) > 4:
            return inner[2:-2].strip().rstrip(":").strip() or None
        return None
    if _has_separator(text) or _bare_iso(text) is not None:
        return None
    words = text.split()
    if text.endswith(":") and len(words) <= 8:
        return text[:-1].strip() or None
    letters = [c for c in text if c.isalpha()]
    if len(letters) >= 3 and len(words) <= 6 and all(c.isupper() for c in letters):
        return text
    return None


def _has_separator(text: str) -> bool:
    return " - " in text or " – " in text or " — " in text


def _bare_iso(text: str):
    if not _ISO.match(text[:10]):
        return None
    sp = text.find(" ")
    token = text if sp == -1 else text[:sp]
    rest = "" if sp == -1 else text[sp + 1:].lstrip()
    if token and token[-1] in _SEPARATORS:
        return token[:-1], rest.strip()
    if rest and rest[0] in _SEPARATORS:
        return token, rest[1:].lstrip().strip()
    return None


def _split_date(text: str) -> tuple[str | None, str]:
    if text.startswith("["):
        end = text.find("]")
        if end != -1:
            date_raw = text[1:end].strip()
            rest = text[end + 1:].lstrip()
            if rest and rest[0] in _SEPARATORS:
                rest = rest[1:].lstrip()
            return (date_raw or None), rest.strip()
        return None, text
    bare = _bare_iso(text)
    if bare is not None:
        return bare[0], bare[1].strip()
    return None, text


def parse_date(raw: str) -> date | None:
    s = raw.strip()
    try:
        if len(s) >= 10 and _ISO.match(s[:10]):
            return date(int(s[:4]), int(s[5:7]), int(s[8:10]))
        if re.fullmatch(r"\d{4}-\d{2}", s):
            return date(int(s[:4]), int(s[5:7]), 1)
        if re.fullmatch(r"\d{4}", s):
            return date(int(s), 1, 1)
        tokens = s.replace(",", " ").split()
        if len(tokens) == 2 and tokens[0].lower() in _MONTHS and re.fullmatch(r"\d{4}", tokens[1]):
            return date(int(tokens[1]), _MONTHS[tokens[0].lower()], 1)
        if len(tokens) == 3 and re.fullmatch(r"\d{4}", tokens[2]):
            a, b = tokens[0].lower(), tokens[1].lower()
            if a in _MONTHS and (d := _day(b)):
                return date(int(tokens[2]), _MONTHS[a], d)
            if b in _MONTHS and (d := _day(a)):
                return date(int(tokens[2]), _MONTHS[b], d)
    except ValueError:
        return None
    return None


def _day(t: str) -> int | None:
    t = re.sub(r"(st|nd|rd|th)$", "", t.lower())
    return int(t) if re.fullmatch(r"\d{1,2}", t) else None


def import_paste(text: str, *, source: str, owner: str = "unspecified", snapshot_date: date | None = None) -> dict:
    """Parse transfer text into a private snapshot; ``source`` names the assistant it came from."""
    return build_snapshot(parse(text), source=source, owner=owner, snapshot_date=snapshot_date)


def export_paste(snapshot: dict, *, group_by_section: bool = True) -> str:
    """Render a snapshot as transfer text ready for an assistant's memory import page."""
    return render(to_entries(snapshot), group_by_section=group_by_section)
