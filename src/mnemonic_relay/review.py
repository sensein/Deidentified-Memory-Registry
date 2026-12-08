"""The review worksheet: how private records become release cards.

``draft`` turns a private snapshot into a worksheet, one item per record, with empty
fields for the person's decision, title and generalized text. ``compile`` turns a
completed worksheet into ``cards.json`` and refuses anything half done: a pending
decision, a kept item with no generalized text, or generalized text that still copies
a phrase verbatim from the source record.
"""
from __future__ import annotations

import json
from typing import Any

from .errors import MemoryFormatError, require
from .lint import has_blocking, lint_text, ngram_overlap
from .redact import redact_text

WORKSHEET_FORMAT = "mnemonic-relay/worksheet-1"
DECISIONS = ("pending", "keep", "drop")


def draft(snapshot: dict[str, Any], *, redact: bool = True) -> dict[str, Any]:
    items = []
    for r in snapshot["records"]:
        if not r.get("text"):
            continue
        item = {
            "source_id": r["id"],
            "source_kind": r.get("kind"),
            "source_text": r["text"],
            "decision": "pending",
            "title": "",
            "generalized": "",
            "notes": "",
        }
        if redact:
            red = redact_text(r["text"])
            item["redacted_draft"] = red.text
            item["redactions"] = red.counts
        items.append(item)
    return {
        "format": WORKSHEET_FORMAT,
        "instructions": (
            "For each item set decision to keep or drop. For keep, write a title and a generalized rule in "
            "your own words: a practice anyone could follow, with no names, places, dates, projects, numbers "
            "or anything that points back to you. redacted_draft shows the source with the shapes a machine "
            "could find replaced by placeholders; it is a starting point, not a result. Copying the source "
            "text or leaving a placeholder in place is refused."
        ),
        "source_provider": snapshot["provider"],
        "items": items,
    }


def check_card(sid: str, title: str, text: str, source_text: str, ngram: int) -> list[str]:
    """Why a (title, text) pair cannot be a card for source record ``sid``; empty when it can."""
    problems = []
    if not title.strip() or not text.strip():
        return [f"{sid}: a kept item needs a title and generalized text"]
    if text.strip() == source_text.strip():
        return [f"{sid}: generalized text is identical to the source"]
    shared = ngram_overlap(text, [source_text], ngram)
    if shared:
        problems.append(f"{sid}: generalized text copies the source phrase {shared[0]!r}")
    findings = lint_text(sid, text)
    if has_blocking(findings):
        problems.extend(f"{sid}: {f.code}: {f.message}" for f in findings if f.level == "error")
    return problems


def compile_cards(worksheet: dict[str, Any], *, ngram: int = 5) -> list[dict[str, str]]:
    """Cards from every kept item: its title and generalized text, plus any ``extra_cards``
    (``[{"title", "generalized"}]``) when one source record yields several practices."""
    require(worksheet.get("format") == WORKSHEET_FORMAT, "worksheet", "not a review worksheet")
    cards: list[dict[str, str]] = []
    problems: list[str] = []
    for item in worksheet.get("items", []):
        sid, decision = item.get("source_id", "?"), item.get("decision")
        if decision not in DECISIONS:
            problems.append(f"{sid}: decision must be one of {', '.join(DECISIONS)}")
        elif decision == "pending":
            problems.append(f"{sid}: decision is still pending")
        if decision != "keep":
            continue
        source_text = item.get("source_text") or ""
        pairs = [(item.get("title") or "", item.get("generalized") or "")]
        pairs += [(c.get("title") or "", c.get("generalized") or "") for c in item.get("extra_cards") or [] if isinstance(c, dict)]
        for title, text in pairs:
            found = check_card(sid, title, text, source_text, ngram)
            if found:
                problems.extend(found)
                continue
            cards.append({"title": title.strip(), "text": text.strip()})
    if problems:
        raise MemoryFormatError("worksheet", "the worksheet is not ready:\n  " + "\n  ".join(problems))
    require(bool(cards), "worksheet", "no item was kept")
    return cards


def dumps(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=2) + "\n"
