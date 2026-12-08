"""Mechanical checks on record text before it is cleared for release.

The lint cannot certify that text is free of personal data: that judgment stays with
the person who generalizes and clears each record. What it can do is flag the shapes
that most often carry identifying detail or that would misbehave inside a shared file,
so a reviewer sees them before a release is built or pinned.

Findings carry a level: ``error`` blocks a release build; ``warning`` is advisory unless
``--strict``. Codes are stable and listed in docs/privacy.md.
"""
from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterable

from .container import tokenize

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
URL = re.compile(r"\b(?:https?://|www\.)\S+|\b[\w-]+\.(?:com|org|net|edu|io|gov|ai|dev)\b", re.I)
PHONE = re.compile(r"(?<!\w)(?:\+?\d{1,3}[\s.-]?)?(?:\(\d{2,4}\)|\d{2,4})[\s.-]\d{3,4}[\s.-]\d{3,4}(?!\w)")
LONG_DIGITS = re.compile(r"(?<!\w)\d{6,}(?!\w)")
DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b|\b(?:19|20)\d{2}\b|\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.? \d{1,2}(?:st|nd|rd|th)?,? (?:19|20)\d{2}\b", re.I)
HANDLE = re.compile(r"(?<![\w/])@[A-Za-z0-9_]{2,}")
INVISIBLE = {"​", "‌", "‍", "⁠", "﻿", "‪", "‫", "‬", "‭", "‮", "⁦", "⁧", "⁨", "⁩", "­"}
INSTRUCTION_SHAPES = (
    r"ignore (?:all |any )?(?:previous|prior|above|earlier) (?:instructions|messages|rules)",
    r"disregard (?:the |your )?(?:previous|prior|above|system)",
    r"\byou are (?:now |an? )", r"\bas an ai\b", r"\bsystem prompt\b", r"\bact as\b",
    r"\balways (?:respond|reply|answer|say)\b", r"\bdo not (?:tell|reveal|mention)\b",
    r"\bfrom now on\b", r"\bnew instructions?\b", r"\bjailbreak\b", r"\bdeveloper mode\b",
    r"\bthe user (?:wants|said|is)\b", r"\bexecute\b.*\bcommand\b", r"<\s*/?\s*(?:system|assistant|user|instructions?)\s*>",
)
INSTRUCTION = re.compile("|".join(INSTRUCTION_SHAPES), re.I)
FIRST_PERSON = re.compile(r"\b(?:I|I'm|I've|I'd|[Mm]e|[Mm]y|mine|[Mm]yself|[Oo]urs?|[Ww]e|[Uu]s)\b")
PROPER_NAME = re.compile(r"\b(?:Dr|Mr|Mrs|Ms|Prof)\.? [A-Z][a-z]+|\b[A-Z][a-z]+ [A-Z][a-z]+(?: [A-Z][a-z]+)?\b")
COMMON_CAPITALS = {"Mnemonic Relay", "Portable Memory", "New York"}
PLACEHOLDER = re.compile(r"\[(?:NAME|EMAIL|URL|PHONE|NUMBER|DATE|HANDLE|ADDRESS|POSTAL|AGE|AMOUNT)\]")


@dataclass
class Finding:
    record: str
    code: str
    level: str
    message: str
    excerpt: str = ""

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def _excerpt(text: str, match: re.Match) -> str:
    a, b = max(0, match.start() - 20), min(len(text), match.end() + 20)
    return ("…" if a else "") + text[a:b].replace("\n", " ") + ("…" if b < len(text) else "")


def lint_text(record: str, text: str, *, denylist: Iterable[str] = (), max_words: int = 80) -> list[Finding]:
    out: list[Finding] = []
    add = lambda code, level, message, m=None: out.append(Finding(record, code, level, message, _excerpt(text, m) if m else ""))
    if not tokenize(text):
        add("non_indexable", "error", "text has no ASCII letter or digit; the encoder cannot index it")
    for ch in text:
        if ch in INVISIBLE or unicodedata.category(ch) in ("Cf", "Co", "Cn"):
            add("invisible_char", "error", f"invisible or control character U+{ord(ch):04X}")
            break
    for m in EMAIL.finditer(text):
        add("email", "error", "email address", m)
    for m in URL.finditer(text):
        add("url", "error", "URL or domain name", m)
    for m in PHONE.finditer(text):
        add("phone", "error", "phone-number shape", m)
    for m in LONG_DIGITS.finditer(text):
        add("long_digits", "error", "run of six or more digits (identifier, account or case number)", m)
    for m in HANDLE.finditer(text):
        add("handle", "error", "@handle", m)
    for m in DATE.finditer(text):
        add("date", "warning", "date or year", m)
    for m in PLACEHOLDER.finditer(text):
        add("placeholder", "error", "redaction placeholder left in place of a generalization", m)
        break
    for m in INSTRUCTION.finditer(text):
        add("instruction_shape", "error", "text shaped like an instruction to a model rather than a rule a person follows", m)
    for m in PROPER_NAME.finditer(text):
        if m.group(0) not in COMMON_CAPITALS and not (m.start() == 0 and len(m.group(0).split()) == 2 and m.group(0).split()[1][0].isupper() is False):
            add("proper_name", "warning", "capitalized word pair that may be a personal or place name", m)
            break
    if FIRST_PERSON.search(text):
        add("first_person", "warning", "first-person wording; a release record states a practice, not a biography")
    words = tokenize(text)
    if len(words) > max_words:
        add("long_record", "warning", f"{len(words)} words; release records are single rules (about {max_words} words at most)")
    if words:
        top, n = Counter(words).most_common(1)[0]
        if n >= 4 and n / len(words) > 0.25 and len(top) > 2:
            add("cue_stuffing", "error", f"the word {top!r} repeats {n} times; repeated cue words skew retrieval")
    low = text.lower()
    for term in denylist:
        t = term.strip().lower()
        if t and t in low:
            add("denylist", "error", f"denylisted term {term!r}")
    return out


def ngram_overlap(text: str, private_texts: Iterable[str], n: int = 6) -> list[str]:
    """Word n-grams shared verbatim with private text: evidence that a record was copied, not generalized."""
    words = tokenize(text)
    grams = {" ".join(words[i:i + n]) for i in range(len(words) - n + 1)}
    if not grams:
        return []
    shared = set()
    for other in private_texts:
        w = tokenize(other)
        shared |= grams & {" ".join(w[i:i + n]) for i in range(len(w) - n + 1)}
    return sorted(shared)


def lint_snapshot(snapshot: dict[str, Any], *, denylist: Iterable[str] = (), against: dict[str, Any] | None = None,
                  ngram: int = 6) -> list[Finding]:
    findings: list[Finding] = []
    denylist = list(denylist)
    private_texts = [r.get("text", "") for r in (against or {}).get("records", []) if r.get("text")]
    for rec in snapshot["records"]:
        text = rec.get("text") or ""
        if not text:
            continue
        findings.extend(lint_text(rec["id"], text, denylist=denylist))
        if private_texts:
            shared = ngram_overlap(text, private_texts, ngram)
            if shared:
                findings.append(Finding(rec["id"], "verbatim_overlap", "error",
                                        f"{len(shared)} {ngram}-word phrase(s) copied verbatim from the private snapshot", shared[0]))
    return findings


def load_denylist(path: str | Path | None) -> list[str]:
    if not path:
        return []
    return [l.strip() for l in Path(path).read_text("utf-8").splitlines() if l.strip() and not l.startswith("#")]


def has_blocking(findings: Iterable[Finding], strict: bool = False) -> bool:
    return any(f.level == "error" or strict for f in findings)


def format_findings(findings: list[Finding], as_json: bool = False) -> str:
    if as_json:
        return json.dumps([f.as_dict() for f in findings], ensure_ascii=False, indent=2) + "\n"
    if not findings:
        return "no findings\n"
    lines = [f"{f.level:7} {f.record} {f.code}: {f.message}" + (f"  [{f.excerpt}]" if f.excerpt else "") for f in findings]
    return "\n".join(lines) + "\n"
