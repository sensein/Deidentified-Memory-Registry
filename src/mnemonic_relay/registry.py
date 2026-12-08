"""The global memory: one pool of cards that anyone can add to with a reviewed pull request.

Layout, inside the repository::

    memory/cards/<fingerprint>.json   one card: {"title": ..., "text": ..., "theme": ...}
    memory/global.memory              every card, packed into one memory file
    memory/global.memory.sha256

A card's file name is its fingerprint: the first 12 hex digits of the SHA-256 of its words
(lowercase ASCII words joined by single spaces). The same card cannot be added twice, and the
name says nothing about who wrote it. ``check`` is the automated half of review; a maintainer
reads the pull request. ``build`` packs every card into one file, ordered by fingerprint. It reads
nothing but the cards and is deterministic, so anyone can rebuild the global memory and compare
bytes (paper, Proposition 1).

Contributions are de-identified, not anonymous. The cards say nothing about their author, and the
global memory does not record who added which card, but a pull request is public and shows the
account that opened it.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from collections import Counter
from pathlib import Path
from typing import Any, Iterable

from .container import SNAPSHOT_FORMAT, canonical_json, load, pack_snapshot, tokenize, validate_snapshot
from .errors import MemoryFormatError, require
from .lint import Finding, lint_text

POOL = Path("memory")
CARDS = POOL / "cards"
GLOBAL = POOL / "global.memory"
THEMES = ("evidence", "decisions", "planning", "communication", "review", "data-and-access",
          "design-and-tooling", "handoff", "operations")
MAX_WORDS = 40
MAX_TITLE_WORDS = 8
MAX_NEW_CARDS = 50
MAX_CARD_BYTES = 4096
SIMILAR = 0.9
# Lint warnings that block a new card: a card in the global memory is public and permanent.
BLOCKING = {"proper_name", "first_person", "date", "long_record"}
# Fixed metadata: the global memory is a function of its cards alone, and a date could hint at an author.
GLOBAL_META = {"provider": "registry", "owner": "unspecified", "snapshot_date": "2000-01-01"}
_CARD_NAME = re.compile(r"^memory/cards/([^/]+)\.json$")


def find_root(start: str | Path | None = None) -> Path:
    here = Path(start or Path.cwd()).resolve()
    for folder in (here, *here.parents):
        if (folder / CARDS).is_dir():
            return folder
    raise MemoryFormatError("registry", f"no {CARDS}/ folder here or above; run inside the repository or pass --root")


def fingerprint(text: str) -> str:
    """The card's name: 12 hex digits of SHA-256 over its lowercase ASCII words."""
    return hashlib.sha256(" ".join(tokenize(text)).encode("ascii")).hexdigest()[:12]


def parse_card(data: Any, where: str) -> dict[str, str]:
    """A card is an object with a title, a text and an optional theme, and nothing else."""
    require(isinstance(data, dict), "card", f"{where}: a card is a JSON object with title, text and an optional theme")
    extra = sorted(set(data) - {"title", "text", "theme"})
    require(not extra, "card", f"{where}: unexpected fields {extra}; a card has title, text and an optional theme")
    for key in ("title", "text"):
        require(isinstance(data.get(key), str) and data[key].strip(), "card", f"{where}: needs a non-empty {key}")
    card = {"title": " ".join(data["title"].split()), "text": " ".join(data["text"].split())}
    if data.get("theme") is not None:
        require(data["theme"] in THEMES, "card", f"{where}: theme must be one of {', '.join(THEMES)}")
        card["theme"] = data["theme"]
    return card


def card_bytes(card: dict[str, str]) -> bytes:
    """How a card file is written: fixed key order, two-space indent, UTF-8, final newline."""
    ordered = {k: card[k] for k in ("title", "text", "theme") if k in card}
    return (json.dumps(ordered, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def read_card(path: Path) -> dict[str, str]:
    data = path.read_bytes()
    require(len(data) <= MAX_CARD_BYTES, "card", f"{path.name}: a card file is at most {MAX_CARD_BYTES} bytes")
    try:
        value = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise MemoryFormatError("card", f"{path.name}: not UTF-8 JSON ({e})") from None
    return parse_card(value, path.name)


def card_paths(root: Path) -> list[Path]:
    return sorted((p for p in (root / CARDS).iterdir() if p.is_file() and p.suffix == ".json"), key=lambda p: p.name)


def load_pool(root: Path) -> dict[str, dict[str, str]]:
    """Every card in the pool by fingerprint. Refuses a file whose name is not its card's fingerprint."""
    pool = {}
    for path in card_paths(root):
        card = read_card(path)
        fp = fingerprint(card["text"])
        require(path.stem == fp, "card_name", f"{path.name}: the file name must be the card's fingerprint, {fp}.json")
        pool[fp] = card
    return pool


def global_snapshot(pool: dict[str, dict[str, str]]) -> dict[str, Any]:
    require(bool(pool), "empty_pool", "the pool has no cards")
    records = [{"id": fp, "native_ref": {"scope": "registry", "source": "cards", "id": fp}, "kind": "rule",
                "title": pool[fp]["title"], "text": pool[fp]["text"], "visibility": "public_candidate", "review": "generalized"}
               for fp in sorted(pool)]
    snapshot = {"format": SNAPSHOT_FORMAT, **GLOBAL_META, "visibility": "public_candidate", "records": records,
                "relations": [], "external_reference_ids": []}
    validate_snapshot(snapshot)
    return snapshot


def build_bytes(root: Path) -> bytes:
    """The global memory: every card in the pool, packed at rank min(cards, 128)."""
    try:
        return pack_snapshot(canonical_json(global_snapshot(load_pool(root))).encode("utf-8"), None)
    except MemoryFormatError as e:
        if e.code == "capacity":
            raise MemoryFormatError("capacity", "the pool is larger than one memory file can hold "
                                    "(spec/CONTAINER.md, limits); it needs to be split into volumes") from None
        raise


def build(root: Path, out: str | Path | None = None, *, force: bool = False) -> tuple[Path, str, int]:
    """Write the global memory. With no ``out``, writes memory/global.memory and its .sha256."""
    data = build_bytes(root)
    target = Path(out) if out else root / GLOBAL
    require(out is None or force or not target.exists(), "exists", f"{target} exists; pass --force to overwrite")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    sha = hashlib.sha256(data).hexdigest()
    if out is None:
        (root / (str(GLOBAL) + ".sha256")).write_text(f"{sha}  {GLOBAL.name}\n", encoding="utf-8")
    return target, sha, len(card_paths(root))


def is_current(root: Path) -> bool:
    """True when memory/global.memory is exactly what ``build`` would write now."""
    path = root / GLOBAL
    return path.is_file() and path.read_bytes() == build_bytes(root)


def cards_from(path: str | Path) -> list[dict[str, str]]:
    """Cards to add, from a JSON list of cards, an object with "cards", or a shareable .memory file.

    Only title, text and theme are kept: ids, sources, kinds and every other field are dropped.
    A private memory file is refused, because its numbers reveal its private text.
    """
    path = Path(path)
    if path.suffix == ".memory":
        memory = load(path)
        require(not memory.private, "private", f"{path.name} is private; only a reviewed, public_candidate file can be added")
        raw: Any = [{"title": r.get("title") or "", "text": r.get("text") or ""} for r in memory.snapshot["records"] if r.get("text")]
    else:
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as e:
            raise MemoryFormatError("card", f"{path.name}: not UTF-8 JSON ({e})") from None
        require(not (isinstance(raw, dict) and "items" in raw), "card",
                f"{path.name} is a review worksheet; run `mnemonic-relay review compile` on it first and add the result")
        if isinstance(raw, dict) and "cards" in raw:
            raw = raw["cards"]
        elif isinstance(raw, dict):
            raw = [raw]
    require(isinstance(raw, list) and raw, "card", f"{path.name}: expected a list of cards")
    keep = ("title", "text", "theme")
    return [parse_card({k: v for k, v in c.items() if k in keep and v is not None} if isinstance(c, dict) else c,
                       f"{path.name} card {i}") for i, c in enumerate(raw, start=1)]


def _vector(text: str) -> tuple[Counter, float]:
    counts = Counter(tokenize(text))
    return counts, math.sqrt(sum(v * v for v in counts.values()))


def similarity(a: tuple[Counter, float], b: tuple[Counter, float]) -> float:
    """Cosine of word counts: 1.0 for the same words in any order, 0.0 for no shared word."""
    if not a[1] or not b[1]:
        return 0.0
    return sum(n * b[0].get(w, 0) for w, n in a[0].items()) / (a[1] * b[1])


def check_card(fp: str, card: dict[str, str], *, new: bool, author: str | None = None, denylist: Iterable[str] = (),
               neighbors: dict[str, tuple[Counter, float]] | None = None) -> list[Finding]:
    """Findings for one card. For a ``new`` card, the warnings in BLOCKING become errors."""
    found = lint_text(fp, card["text"], denylist=denylist, max_words=MAX_WORDS)
    for f in lint_text(f"{fp} title", card["title"], denylist=denylist, max_words=MAX_TITLE_WORDS):
        if f.code == "long_record":
            f = Finding(f.record, f.code, f.level, f"the title has more than {MAX_TITLE_WORDS} words; keep it short", f.excerpt)
        if f.code != "non_indexable":
            found.append(f)
    if new:
        found = [Finding(f.record, f.code, "error", f.message + " (not allowed in a new card)", f.excerpt)
                 if f.level == "warning" and f.code in BLOCKING else f for f in found]
    login = (author or "").strip().lower()
    if len(login) >= 3 and re.search(rf"(?<![a-z0-9]){re.escape(login)}(?![a-z0-9])", f"{card['title']} {card['text']}".lower()):
        found.append(Finding(fp, "author_named", "warning",
                             "the card contains the account name of the pull request's author; check that it does not point to them"))
    if neighbors:
        mine = _vector(card["text"])
        best = max(((similarity(mine, v), other) for other, v in neighbors.items() if other != fp), default=(0.0, ""))
        if best[0] >= SIMILAR:
            found.append(Finding(fp, "near_duplicate", "warning",
                                 f"almost the same words as card {best[1]} (similarity {best[0]:.2f}); a maintainer decides whether both stay"))
    return found


def add(root: Path, cards: list[dict[str, str]], *, denylist: Iterable[str] = ()) -> tuple[list[Path], list[str], list[Finding]]:
    """Write new cards into the pool. Nothing is written if any new card has an error.

    Returns (written paths, fingerprints already in the pool, findings).
    """
    folder = root / CARDS
    pool = load_pool(root)
    neighbors = {fp: _vector(c["text"]) for fp, c in pool.items()}
    fresh: dict[str, dict[str, str]] = {}
    skipped, findings = [], []
    for card in cards:
        fp = fingerprint(card["text"])
        if fp in pool or fp in fresh:
            skipped.append(fp)
            continue
        findings += check_card(fp, card, new=True, denylist=denylist, neighbors=neighbors)
        neighbors[fp] = _vector(card["text"])
        fresh[fp] = card
    require(len(fresh) <= MAX_NEW_CARDS, "too_many", f"{len(fresh)} new cards; add at most {MAX_NEW_CARDS} per pull request")
    if any(f.level == "error" for f in findings):
        return [], skipped, findings
    written = []
    for fp, card in fresh.items():
        path = folder / f"{fp}.json"
        path.write_bytes(card_bytes(card))
        written.append(path)
    return written, skipped, findings


def parse_changes(text: str) -> list[tuple[str, str]]:
    """``git diff --name-status --no-renames`` output as (status letter, path) pairs."""
    out = []
    for line in text.splitlines():
        parts = line.split("\t")
        if len(parts) >= 2 and parts[0]:
            out += [(parts[0][0], p) for p in parts[1:]]
    return out


def check(root: Path, *, changes: str | None = None, author: str | None = None, maintainer: bool = False,
          denylist: Iterable[str] = ()) -> tuple[list[Finding], int, int]:
    """The automated review. Returns (findings, new cards checked, cards in the pool).

    Every card gets the standard checks. With ``changes`` (a pull request's
    ``git diff --name-status --no-renames``), each added card also gets the strict checks for new
    cards, and a pull request from anyone but a ``maintainer`` may only add cards: changing or
    removing a card, or adding more than MAX_NEW_CARDS, is an error.
    """
    findings: list[Finding] = []
    pool: dict[str, dict[str, str]] = {}
    for path in card_paths(root):
        try:
            card = read_card(path)
        except MemoryFormatError as e:
            findings.append(Finding(path.name, e.code, "error", str(e)))
            continue
        fp = fingerprint(card["text"])
        if path.stem != fp:
            findings.append(Finding(path.name, "card_name", "error", f"the file name must be the card's fingerprint: rename it to {fp}.json"))
        pool[path.stem] = card
    stray = [p.name for p in (root / CARDS).iterdir() if not (p.is_file() and p.suffix == ".json")]
    findings += [Finding(name, "layout", "error", "memory/cards/ holds only card files (<fingerprint>.json)") for name in sorted(stray)]

    added: list[str] = []
    level = "warning" if maintainer else "error"
    if changes is not None:
        prefix = f"{CARDS.as_posix()}/"
        for status, path in parse_changes(changes):
            if not path.startswith(prefix):
                continue
            m = _CARD_NAME.match(path)
            if not m:
                findings.append(Finding(path, "layout", "error", "a card goes directly in memory/cards/ as <fingerprint>.json"))
            elif status == "A":
                if m.group(1) in pool:
                    added.append(m.group(1))
            else:
                findings.append(Finding(path, "existing_card", level,
                                        "changes or removes a card that is already in the memory; only a maintainer does that"))
        if len(added) > MAX_NEW_CARDS:
            findings.append(Finding("pull request", "too_many", level, f"{len(added)} new cards; add at most {MAX_NEW_CARDS} per pull request"))
    neighbors = {fp: _vector(c["text"]) for fp, c in pool.items()}
    new = set(added)
    for fp, card in pool.items():
        if fp in new:
            others = {k: v for k, v in neighbors.items() if k != fp}
            findings += check_card(fp, card, new=True, author=author, denylist=denylist, neighbors=others)
        else:
            findings += check_card(fp, card, new=False, denylist=denylist)
    return findings, len(added), len(pool)
