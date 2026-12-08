"""A context packet: what an agent gets from a memory file for one cue. No network calls."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from . import DATA_NOTICE
from .container import load
from .errors import MemoryFormatError, require
from .release import find_releases_dir, verify_memory


def packet(file: str | Path, role: str, query: str, limit: int = 1, *, releases: str | Path | None = None,
           allow_unpinned: bool = False, allow_private: bool = False) -> dict[str, Any]:
    """Verify ``file`` (container checks, then edition pin) and rank its records for ``query``.

    A private file is refused unless ``allow_private``; an unpinned one unless ``allow_unpinned``.
    """
    path = Path(file)
    memory = load(path)
    require(allow_private or not memory.private, "private", "the file holds private records; pass --allow-private to use it locally")
    rel: Path | None
    if releases is not None:
        rel = Path(releases)
    else:
        try:
            rel = find_releases_dir(path.parent)
        except MemoryFormatError:
            rel = None
    report = verify_memory(memory, rel, require_pin=not allow_unpinned)
    hits = memory.search(query, limit)
    return {
        "role": role,
        "space_id": memory.space_id,
        "edition": report.get("name"),
        "pinned": report["pinned"],
        "query": query,
        "matches": [{"id": rid, "title": memory.records[rid].get("title"), "text": memory.records[rid]["text"], "score": score} for rid, score in hits],
        "notice": DATA_NOTICE,
    }
