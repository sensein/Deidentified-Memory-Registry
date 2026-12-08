"""The ``mnemonic-relay`` command line."""
from __future__ import annotations

import argparse
import json
import os
import stat
import sys
from datetime import date
from pathlib import Path
from typing import Any

from . import DATA_NOTICE, __version__
from .container import DEFAULT_RANK, Memory, canonical_json, load, pack, read_bounded, skipped_records, unpack_bytes
from .errors import MemoryFormatError
from .snapshot import load_snapshot, merge, validate_with_schema, write_snapshot

PRIVATE_DIR = Path(os.environ.get("MNEMONIC_RELAY_HOME", Path.home() / ".mnemonic-relay")) / "private"


def _rank(text: str) -> int | None:
    if text == "auto":
        return None
    try:
        value = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError("rank must be an integer or 'auto'")
    return value


def _date(text: str) -> date:
    return date.fromisoformat(text)


def _private_dir() -> Path:
    PRIVATE_DIR.mkdir(parents=True, exist_ok=True)
    os.chmod(PRIVATE_DIR, stat.S_IRWXU)
    return PRIVATE_DIR


def _write_private(snapshot: dict[str, Any], out: str | None, stem: str, force: bool) -> Path:
    target = Path(out) if out else _private_dir() / f"{stem}.json"
    write_snapshot(snapshot, target, force=force)
    try:
        os.chmod(target, stat.S_IRUSR | stat.S_IWUSR)
    except OSError:
        pass
    return target


def _snapshot_or_memory(path: str) -> tuple[dict[str, Any], Memory | None]:
    """Accept either a snapshot JSON file or a packed container."""
    data = read_bounded(path)
    head = data.lstrip()[:1]
    if head == b"{" and b'"format":"dot-memory/' in data[:64] or path.endswith(".memory"):
        memory = load(path)
        return memory.snapshot, memory
    return load_snapshot(path), None


def _refuse_private(snapshot: dict[str, Any], allow: bool, what: str) -> None:
    from .container import is_private
    if is_private(snapshot) and not allow:
        raise MemoryFormatError("private", f"{what} refused: the snapshot holds private records. Review and generalize them "
                                "into a release, or pass --allow-private if this output stays on your machine.")


def _print(obj: Any) -> None:
    sys.stdout.write(json.dumps(obj, ensure_ascii=False, indent=2) + "\n")


# ── commands ────────────────────────────────────────────────────────────────────────────

def cmd_pack(a) -> int:
    snapshot = load_snapshot(a.source)
    skipped = skipped_records(snapshot)
    if skipped:
        print(f"note: {len(skipped)} record(s) have no ASCII token and will be kept but not indexed: {', '.join(skipped[:5])}", file=sys.stderr)
    if snapshot["visibility"] == "private" or any(r["visibility"] == "private" for r in snapshot["records"]):
        print("note: the snapshot holds private records; the packed file is for your machine only", file=sys.stderr)
    pack(a.source, a.out, a.rank, force=a.force)
    print(f"wrote {a.out}", file=sys.stderr)
    return 0


def cmd_unpack(a) -> int:
    data = unpack_bytes(read_bounded(a.file), source_only=a.source_only)
    if a.out:
        Path(a.out).write_bytes(data)
    else:
        sys.stdout.buffer.write(data)
    return 0


def cmd_verify(a) -> int:
    memory = load(a.file)
    _print(memory.describe())
    return 0


def cmd_describe(a) -> int:
    return cmd_verify(a)


def cmd_search(a) -> int:
    memory = load(a.file)
    hits = memory.search(a.query, a.limit, a.min_score)
    if a.json:
        _print({"query": a.query, "space_id": memory.space_id, "matches": [
            {"id": rid, "score": score, "title": memory.records[rid].get("title"), "text": memory.records[rid]["text"]} for rid, score in hits],
            "notice": DATA_NOTICE})
        return 0
    if not hits:
        print("no match: the cue shares no vocabulary with the file")
        return 0
    for rid, score in hits:
        rec = memory.records[rid]
        print(f"{score:.4f}  {rid}  {rec.get('title') or ''}\n        {rec['text']}")
    return 0


def cmd_import(a) -> int:
    source = a.source
    if a.kind == "paste":
        from .bridges.paste import import_paste
        text = sys.stdin.read() if a.src == "-" else Path(a.src).read_text("utf-8")
        snapshot = import_paste(text, source=source or "paste", owner=a.owner, snapshot_date=a.date)
    elif a.kind in ("claude-files", "markdown"):
        from .bridges.claude_files import DEFAULT_EXCLUDE, import_dir
        exclude = tuple(DEFAULT_EXCLUDE) + tuple(a.exclude or ())
        snapshot = import_dir(a.src, source=source or ("claude-code" if a.kind == "claude-files" else "markdown"), owner=a.owner,
                              snapshot_date=a.date, exclude=exclude, skip_files=a.skip or (), split_large=not a.no_split)
    elif a.kind == "portable-memory":
        from .bridges.portable_memory import read_bundle
        snapshot = read_bundle(a.src)
        if source:
            snapshot["provider"] = f"import:{source}"
        snapshot["owner"] = a.owner
        if a.date:
            snapshot["snapshot_date"] = a.date.isoformat()
    else:
        raise MemoryFormatError("usage", f"unknown import kind {a.kind}")
    stem = f"{snapshot['provider'].split(':')[-1].replace('/', '-')}-{snapshot['snapshot_date']}"
    target = _write_private(snapshot, a.out, stem, a.force)
    print(f"imported {len(snapshot['records'])} private record(s) to {target}", file=sys.stderr)
    print("next: review them (mnemonic-relay review draft) or search them locally (pack, then search or serve --allow-private)", file=sys.stderr)
    return 0


def cmd_merge(a) -> int:
    snaps = [_snapshot_or_memory(p)[0] for p in a.snapshots]
    merged = merge(snaps, provider=a.provider, owner=a.owner, snapshot_date=a.date)
    target = _write_private(merged, a.out, f"merged-{merged['snapshot_date']}", a.force)
    print(f"merged {len(merged['records'])} record(s) to {target}", file=sys.stderr)
    return 0


def cmd_export(a) -> int:
    snapshot, memory = _snapshot_or_memory(a.file)
    _refuse_private(snapshot, a.allow_private, "export")
    space_id = memory.space_id if memory else None
    if a.kind == "paste":
        from .bridges.paste import export_paste
        text = export_paste(snapshot)
    elif a.kind == "context":
        from .bridges.context import render
        text = render(snapshot, a.style, space_id=space_id, source_name=Path(a.file).name)
    elif a.kind == "portable-memory":
        from .bridges.portable_memory import write_bundle
        if not a.out:
            raise MemoryFormatError("usage", "portable-memory export needs -o DIR (a .mem bundle directory)")
        manifest = write_bundle(snapshot, a.out, space_id=space_id, core_block=not a.no_core)
        print(f"wrote .mem bundle to {a.out}: {manifest['counts']}", file=sys.stderr)
        return 0
    else:
        raise MemoryFormatError("usage", f"unknown export kind {a.kind}")
    if a.out:
        Path(a.out).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


def cmd_lint(a) -> int:
    from .lint import format_findings, has_blocking, lint_snapshot, load_denylist
    snapshot, _ = _snapshot_or_memory(a.file)
    against = _snapshot_or_memory(a.against)[0] if a.against else None
    findings = lint_snapshot(snapshot, denylist=load_denylist(a.denylist), against=against, ngram=a.ngram)
    sys.stdout.write(format_findings(findings, as_json=a.json))
    return 1 if has_blocking(findings, strict=a.strict) else 0


def cmd_schema(a) -> int:
    from .snapshot import SCHEMA_PATH
    if a.check:
        snapshot, _ = _snapshot_or_memory(a.check)
        errors = validate_with_schema(snapshot)
        if errors is None or not errors:
            print("schema: ok" if errors == [] else "schema: structural checks passed (install jsonschema for the full schema)")
            return 0
        print("\n".join(errors))
        return 1
    sys.stdout.write(SCHEMA_PATH.read_text("utf-8"))
    return 0


def cmd_redact(a) -> int:
    from .redact import redact_snapshot
    snapshot, _ = _snapshot_or_memory(a.file)
    keep = {w.strip() for w in (a.keep or "").split(",") if w.strip()}
    redacted, totals = redact_snapshot(snapshot, keep=keep)
    target = _write_private(redacted, a.out, f"redacted-{redacted['snapshot_date']}", a.force)
    print(f"redacted {sum(totals.values())} span(s) {dict(sorted(totals.items()))} across {len(redacted['records'])} record(s) to {target}", file=sys.stderr)
    print("the result is still private: placeholders remove shapes, not stories. Generalize it in a review worksheet before sharing.", file=sys.stderr)
    return 0


def cmd_review(a) -> int:
    from .review import compile_cards, draft, dumps
    if a.action == "draft":
        snapshot, _ = _snapshot_or_memory(a.src)
        sheet = draft(snapshot, redact=not a.no_redact)
        target = Path(a.out) if a.out else _private_dir() / "worksheet.json"
        if target.exists() and not a.force:
            raise MemoryFormatError("exists", f"{target} exists; pass --force to overwrite")
        target.write_text(dumps(sheet), encoding="utf-8")
        print(f"worksheet with {len(sheet['items'])} item(s) at {target}", file=sys.stderr)
        return 0
    worksheet = json.loads(Path(a.src).read_text("utf-8"))
    cards = compile_cards(worksheet)
    text = dumps(cards)
    if a.out:
        Path(a.out).write_text(text, encoding="utf-8")
        print(f"{len(cards)} card(s) written to {a.out}", file=sys.stderr)
    else:
        sys.stdout.write(text)
    return 0


def cmd_release(a) -> int:
    from . import release as R
    releases = Path(a.releases) if a.releases else R.find_releases_dir()
    if a.action == "list":
        for e in R.load_registry(releases)["editions"]:
            print(f"{e['name']:20} {e['status']:10} {e['records']:>3} records  sha256 {e['sha256'][:12]}  space {e['space_id'][:12]}  {e['license']}")
        return 0
    if a.action == "new":
        folder = R.scaffold(releases, a.name, title=a.title or "")
        print(f"scaffolded {folder}; edit cards.json, then: release build {a.name}", file=sys.stderr)
        return 0
    if a.action == "build":
        sha = R.build(releases, a.name, force=a.force, denylist=a.denylist, allow_warnings=not a.strict)
        print(f"built {a.name}: sha256 {sha}", file=sys.stderr)
        print(f"next: review the file, then: release pin {a.name}", file=sys.stderr)
        return 0
    if a.action == "pin":
        entry = R.pin(releases, a.name)
        _print(entry)
        return 0
    if a.action == "retract":
        _print(R.retract(releases, a.name, a.reason or ""))
        return 0
    if a.action == "verify":
        if a.name:
            target = Path(a.name)
            if not target.exists():
                entry = R.pin_for(releases, name=a.name)
                if entry is None:
                    raise MemoryFormatError("unknown_edition", f"{a.name} is neither a file nor a pinned edition")
                target = releases / entry["file"]
            memory = load(target)
            _print(R.verify_memory(memory, releases, require_pin=not a.allow_unpinned))
            return 0
        _print(R.verify_all(releases))
        return 0
    raise MemoryFormatError("usage", f"unknown release action {a.action}")


def cmd_global(a) -> int:
    from . import registry as G
    from .lint import format_findings, load_denylist
    root = Path(a.root).resolve() if a.root else G.find_root()
    denylist = load_denylist(a.denylist) if getattr(a, "denylist", None) else []
    if a.action == "add":
        if a.file and (a.title or a.text):
            raise MemoryFormatError("usage", "give a file of cards, or --title and --text for one card, not both")
        if a.file:
            cards = G.cards_from(a.file)
        elif a.title and a.text:
            cards = [G.parse_card({"title": a.title, "text": a.text, **({"theme": a.theme} if a.theme else {})}, "card")]
        else:
            raise MemoryFormatError("usage", "give a file of cards, or --title and --text for one card")
        written, skipped, findings = G.add(root, cards, denylist=denylist)
        if findings:
            print(format_findings(findings), end="", file=sys.stderr)
        if any(f.level == "error" for f in findings):
            print("nothing was added: fix the cards above and run the command again", file=sys.stderr)
            return 1
        for path in written:
            print(path.relative_to(root).as_posix())
        if skipped:
            print(f"{len(skipped)} card(s) already in the global memory: skipped", file=sys.stderr)
        if written:
            print(f"added {len(written)} card(s). Next: commit {G.CARDS.as_posix()}/ on a new branch and open a pull request", file=sys.stderr)
        return 0
    if a.action == "check":
        changes = Path(a.changes).read_text(encoding="utf-8") if a.changes else None
        findings, new, total = G.check(root, changes=changes, author=a.author, maintainer=a.maintainer, denylist=denylist)
        print(format_findings(findings, a.json), end="")
        errors = sum(f.level == "error" for f in findings)
        scope = f"{new} new card(s), " if changes is not None else ""
        print(f"checked {scope}{total} card(s) in the pool: {errors} error(s), {len(findings) - errors} warning(s)", file=sys.stderr)
        return 1 if errors else 0
    if a.action == "build":
        if a.check:
            if G.is_current(root):
                print(f"{G.GLOBAL.as_posix()} is up to date", file=sys.stderr)
                return 0
            print(f"{G.GLOBAL.as_posix()} is out of date: run `mnemonic-relay global build`", file=sys.stderr)
            return 1
        target, sha, count = G.build(root, a.out, force=a.force)
        print(f"built {target}: {count} cards, sha256 {sha}", file=sys.stderr)
        return 0
    raise MemoryFormatError("usage", f"unknown global action {a.action}")


def cmd_packet(a) -> int:
    from .packet import packet
    _print(packet(a.file, a.role, a.query, a.limit, releases=a.releases, allow_unpinned=a.allow_unpinned, allow_private=a.allow_private))
    return 0


def cmd_serve(a) -> int:
    from .mcp_server import serve
    return serve(a.file, allow_private=a.allow_private)


# ── parser ──────────────────────────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="mnemonic-relay", description="Carry working practice between AI tools in one verifiable memory file.")
    p.add_argument("--version", action="version", version=f"mnemonic-relay {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    s = sub.add_parser("pack", help="build a .memory container from a snapshot JSON file")
    s.add_argument("source"); s.add_argument("out")
    s.add_argument("--rank", type=_rank, default=DEFAULT_RANK, help=f"encoder rank (default {DEFAULT_RANK}) or 'auto'")
    s.add_argument("--force", action="store_true", help="overwrite an existing output file")
    s.set_defaults(fn=cmd_pack)

    s = sub.add_parser("unpack", help="recover the exact snapshot bytes from a container")
    s.add_argument("file"); s.add_argument("-o", "--out")
    s.add_argument("--source-only", action="store_true", help="recover the snapshot even when the encoder is unknown")
    s.set_defaults(fn=cmd_unpack)

    for name, help_ in (("verify", "validate a container completely and describe it"), ("describe", "alias of verify")):
        s = sub.add_parser(name, help=help_); s.add_argument("file"); s.set_defaults(fn=cmd_verify)

    s = sub.add_parser("search", help="rank a container's records for a cue")
    s.add_argument("file"); s.add_argument("query")
    s.add_argument("-k", "--limit", type=int, default=3); s.add_argument("--min-score", type=float, default=1e-6)
    s.add_argument("--json", action="store_true"); s.set_defaults(fn=cmd_search)

    s = sub.add_parser("import", help="turn a memory export into a private snapshot")
    s.add_argument("kind", choices=("paste", "claude-files", "markdown", "portable-memory"))
    s.add_argument("src", help="text file ('-' for stdin), memory directory, or .mem bundle directory")
    s.add_argument("--exclude", action="append", metavar="DIR", help="markdown: also skip directories with this name (default: source, src, node_modules, .git, dist, build)")
    s.add_argument("--skip", action="append", metavar="FILE", help="markdown: skip this file (name or path relative to the directory)")
    s.add_argument("--no-split", action="store_true", help="markdown: never split large files into one record per ## section")
    s.add_argument("--source", help="name of the assistant the export came from (chatgpt, claude, gemini, perplexity, ...)")
    s.add_argument("--owner", default="unspecified"); s.add_argument("--date", type=_date, help="snapshot date YYYY-MM-DD (default today)")
    s.add_argument("-o", "--out", help=f"snapshot path (default under {PRIVATE_DIR})"); s.add_argument("--force", action="store_true")
    s.set_defaults(fn=cmd_import)

    s = sub.add_parser("merge", help="combine snapshots into one private snapshot")
    s.add_argument("snapshots", nargs="+"); s.add_argument("-o", "--out"); s.add_argument("--provider", default="merge")
    s.add_argument("--owner"); s.add_argument("--date", type=_date); s.add_argument("--force", action="store_true")
    s.set_defaults(fn=cmd_merge)

    s = sub.add_parser("export", help="render a snapshot or container for another tool")
    s.add_argument("kind", choices=("paste", "context", "portable-memory"))
    s.add_argument("file", help="snapshot JSON or .memory container")
    s.add_argument("--style", default="markdown", choices=("markdown", "claude", "agents", "cursor", "system", "json"), help="context style")
    s.add_argument("-o", "--out"); s.add_argument("--no-core", action="store_true", help="portable-memory: omit the always-injected core block")
    s.add_argument("--allow-private", action="store_true", help="export private records (keep the output on your machine)")
    s.set_defaults(fn=cmd_export)

    s = sub.add_parser("lint", help="flag identifying or unsafe shapes in record text")
    s.add_argument("file"); s.add_argument("--strict", action="store_true", help="treat warnings as errors")
    s.add_argument("--denylist", help="file of terms that must not appear, one per line")
    s.add_argument("--against", help="private snapshot to check for verbatim overlap")
    s.add_argument("--ngram", type=int, default=6); s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_lint)

    s = sub.add_parser("schema", help="print the snapshot JSON Schema, or check a file against it")
    s.add_argument("--check", metavar="FILE"); s.set_defaults(fn=cmd_schema)

    s = sub.add_parser("redact", help="replace identifying shapes in a private snapshot with placeholders (still private)")
    s.add_argument("file"); s.add_argument("-o", "--out"); s.add_argument("--keep", help="comma-separated words to leave in place")
    s.add_argument("--force", action="store_true"); s.set_defaults(fn=cmd_redact)

    s = sub.add_parser("review", help="draft a review worksheet from private records, or compile one into cards")
    s.add_argument("action", choices=("draft", "compile")); s.add_argument("src")
    s.add_argument("-o", "--out"); s.add_argument("--force", action="store_true")
    s.add_argument("--no-redact", action="store_true", help="draft: omit the redacted_draft field"); s.set_defaults(fn=cmd_review)

    s = sub.add_parser("release", help="build, verify, pin and list release editions")
    s.add_argument("action", choices=("list", "new", "build", "verify", "pin", "retract"))
    s.add_argument("name", nargs="?", help="edition name (or, for verify, a file path)")
    s.add_argument("--releases", help="releases directory (default: the nearest releases/)")
    s.add_argument("--title"); s.add_argument("--force", action="store_true"); s.add_argument("--strict", action="store_true")
    s.add_argument("--denylist"); s.add_argument("--reason"); s.add_argument("--allow-unpinned", action="store_true")
    s.set_defaults(fn=cmd_release)

    s = sub.add_parser("global", help="add cards to the global memory, check them, or build it")
    s.add_argument("action", choices=("add", "check", "build"))
    s.add_argument("file", nargs="?", help="add: cards to add (JSON list of cards, or a shareable .memory file)")
    s.add_argument("--title", help="add: title of one card"); s.add_argument("--text", help="add: text of one card")
    s.add_argument("--theme", help="add: theme of that card"); s.add_argument("--root", help="repository folder (default: found from here)")
    s.add_argument("--changes", help="check: output of `git diff --name-status --no-renames BASE...HEAD` for a pull request")
    s.add_argument("--author", help="check: account name of the pull request's author")
    s.add_argument("--maintainer", action="store_true", help="check: the author may change or remove existing cards")
    s.add_argument("--denylist", help="file of terms that must not appear, one per line"); s.add_argument("--json", action="store_true")
    s.add_argument("-o", "--out", help="build: write here instead of memory/global.memory"); s.add_argument("--force", action="store_true")
    s.add_argument("--check", action="store_true", help="build: exit 1 if memory/global.memory is out of date, write nothing")
    s.set_defaults(fn=cmd_global)

    s = sub.add_parser("packet", help="verify a release file and produce a context packet for one cue")
    s.add_argument("file"); s.add_argument("role"); s.add_argument("query"); s.add_argument("-k", "--limit", type=int, default=1)
    s.add_argument("--releases"); s.add_argument("--allow-unpinned", action="store_true"); s.add_argument("--allow-private", action="store_true")
    s.set_defaults(fn=cmd_packet)

    s = sub.add_parser("serve", help="serve a container to MCP clients over stdio")
    s.add_argument("file"); s.add_argument("--allow-private", action="store_true", help="serve private records to a local client")
    s.set_defaults(fn=cmd_serve)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.fn(args)
    except MemoryFormatError as e:
        print(f"mnemonic-relay: {e.code}: {e}", file=sys.stderr)
        return 1
    except (FileNotFoundError, NotADirectoryError) as e:
        print(f"mnemonic-relay: {e}", file=sys.stderr)
        return 1
    except BrokenPipeError:
        return 0


if __name__ == "__main__":
    sys.exit(main())
