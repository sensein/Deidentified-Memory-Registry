"""Assisted redaction: replace identifying shapes in text with typed placeholders.

This is the mechanical half of de-identification. It finds the shapes a regular
expression can find (emails, URLs, phone numbers, long digit runs, dates, handles,
street addresses, postal codes, ages, money amounts and capitalized name pairs) and
replaces each with a placeholder such as ``[NAME]``. It does not find what it cannot
see: a nickname, a rare diagnosis, a project that only one person works on, a story
that identifies its teller by its shape. A redacted record therefore stays
``visibility: private`` and gets ``review: redacted``; only a person's generalization,
in the review worksheet, produces text that can leave the machine.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from .lint import COMMON_CAPITALS, DATE, EMAIL, HANDLE, LONG_DIGITS, PHONE, URL

ADDRESS = re.compile(r"\b\d{1,6}\s+(?:[A-Z][a-z]+\s){1,3}(?:Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Lane|Ln|Drive|Dr|Way|Court|Ct|Place|Pl)\b\.?")
POSTAL = re.compile(r"\b\d{5}(?:-\d{4})?\b")
AGE = re.compile(r"\b(?:aged?\s+\d{1,3}|\d{1,3}[\s-]*(?:years?|yrs?)[\s-]*old|\d{1,3}\s*y/?o)\b", re.I)
AMOUNT = re.compile(r"(?:[$€£]\s?\d[\d,]*(?:\.\d+)?|\b\d[\d,]*(?:\.\d+)?\s?(?:USD|EUR|GBP|dollars?|euros?|pounds?)\b)", re.I)
TITLED_NAME = re.compile(r"\b(?:Dr|Mr|Mrs|Ms|Mx|Prof|Professor|Sir|Dame)\.?\s+[A-Z][\w'-]+(?:\s+[A-Z][\w'-]+)?")
NAME_PAIR = re.compile(r"\b[A-Z][a-z]+(?:\s+[A-Z]\.)?\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?\b")
MONTH_YEAR = re.compile(r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?\s+(?:\d{1,2}(?:st|nd|rd|th)?,?\s+)?(?:19|20)\d{2}\b", re.I)
PLACEHOLDER = re.compile(r"\[(?:NAME|EMAIL|URL|PHONE|NUMBER|DATE|HANDLE|ADDRESS|POSTAL|AGE|AMOUNT)\]")

# Order matters: specific shapes before general ones, so an address is not eaten by [NUMBER].
RULES = (
    ("EMAIL", EMAIL), ("URL", URL), ("HANDLE", HANDLE), ("ADDRESS", ADDRESS), ("PHONE", PHONE), ("AGE", AGE),
    ("AMOUNT", AMOUNT), ("DATE", MONTH_YEAR), ("DATE", DATE), ("NUMBER", LONG_DIGITS), ("POSTAL", POSTAL), ("NAME", TITLED_NAME), ("NAME", NAME_PAIR),
)
SENTENCE_START = re.compile(r"(?:^|[.!?]\s+)$")


@dataclass
class Redaction:
    text: str
    counts: dict[str, int] = field(default_factory=dict)

    @property
    def total(self) -> int:
        return sum(self.counts.values())


def redact_text(text: str, *, keep: set[str] = frozenset()) -> Redaction:
    """Replace identifying shapes with placeholders; ``keep`` holds words to leave alone."""
    counts: dict[str, int] = {}
    out = text
    for label, pattern in RULES:
        def sub(m: re.Match) -> str:
            s = m.group(0)
            if s in keep or s in COMMON_CAPITALS or PLACEHOLDER.search(s):
                return s
            if label == "NAME" and pattern is NAME_PAIR and SENTENCE_START.search(out[:m.start()]):
                # At a sentence start the first capitalized word is usually ordinary prose ("Told Jane Smith").
                words = s.split()
                if len(words) < 3:
                    return s
                counts[label] = counts.get(label, 0) + 1
                return f"{words[0]} [{label}]"
            counts[label] = counts.get(label, 0) + 1
            return f"[{label}]"
        out = pattern.sub(sub, out)
    return Redaction(out, counts)


def redact_snapshot(snapshot: dict[str, Any], *, keep: set[str] = frozenset()) -> tuple[dict[str, Any], dict[str, int]]:
    """A copy of ``snapshot`` with every record text and title redacted. Stays private."""
    totals: dict[str, int] = {}
    records = []
    for rec in snapshot["records"]:
        rec = dict(rec)
        for key in ("text", "title"):
            if isinstance(rec.get(key), str) and rec[key]:
                r = redact_text(rec[key], keep=keep)
                rec[key] = r.text
                for k, v in r.counts.items():
                    totals[k] = totals.get(k, 0) + v
        rec["visibility"] = "private"
        rec["review"] = "redacted"
        rec.pop("evidence", None)   # evidence carries source lines and dates
        records.append(rec)
    out = dict(snapshot, records=records, visibility="private", owner="unspecified")
    return out, totals
