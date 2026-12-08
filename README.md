# Mnemonic Relay

**De-identified memory for AI tools.** One small, verifiable file carries a person's working
practice (how they weigh evidence, make decisions, hand work over) to every assistant they use,
without carrying the personal history those practices came from.

> Share the decision, not the diary.

A `.memory` file holds a reviewed set of generalized rules, the exact text of each rule, and a
self-contained index that lets any reader rank the rules for a cue with no model, no network and
no shared infrastructure. Python and JavaScript readers agree to six decimal places. Every file
carries checksums that bind each vector to the text it was computed from, and a reader rejects a
file whose index was fitted on anything but the text it ships.

## What it is, and is not

- It **is** a container format (`dot-memory/0.1`), a snapshot schema (`personal-memory/1.0`), a
  review pipeline from private exports to shareable cards, bridges to the memory formats other
  tools read, and an MCP server so any agent can query a file.
- It is **not** an anonymizer. Embeddings reveal the text they were computed from, and a
  redaction tool only finds the shapes it knows. The gate between private and shareable is a
  person generalizing each record in their own words; the software makes that step explicit,
  mechanically assisted, and verifiable afterward.

## Quick start

```bash
pip install -e ".[dev]"          # or: pip install mnemonic-relay (once published)
mnemonic-relay search releases/team-practice/team-practice.memory "smallest test decision"
mnemonic-relay packet releases/team-practice/team-practice.memory planner "smallest test decision"
mnemonic-relay export context releases/team-practice/team-practice.memory --style claude > CLAUDE.md
mnemonic-relay serve releases/team-practice/team-practice.memory      # MCP server over stdio
```

The same file opens in Node and in the browser with no dependencies:

```bash
node js/node.mjs releases/team-practice/team-practice.memory "permission publish audience"
python3 -m http.server 8000      # then open http://localhost:8000/js/demo/
```

## Bring your own memory

Exports from Claude, ChatGPT, Gemini, Perplexity, Lovable or any assistant that can answer the
standard export prompt (see `docs/import-your-memory.md`) go through four steps. Everything stays
private until the last one.

```bash
mnemonic-relay import paste export.txt --source claude          # -> ~/.mnemonic-relay/private/...
mnemonic-relay redact ~/.mnemonic-relay/private/claude-*.json   # placeholders for names, dates, numbers (still private)
mnemonic-relay review draft ~/.mnemonic-relay/private/claude-*.json -o worksheet.json
#   ...decide keep/drop and write each kept rule in your own words...
mnemonic-relay review compile worksheet.json -o releases/my-practice/cards.json
mnemonic-relay release build my-practice && mnemonic-relay release pin my-practice
```

`import` also reads Claude Code memory directories (`claude-files`), folders of Markdown pages such as
Perplexity's and Lovable's memory packages (`markdown`), and Portable Memory `.mem` bundles
(`portable-memory`); `merge` combines several snapshots. The `export` command writes
transfer text for an assistant's import page, context files (`CLAUDE.md`, `AGENTS.md`, Cursor
rules, a system prompt, JSON) and `.mem` bundles. Private snapshots are refused by `export`,
`packet` and `serve` unless you pass `--allow-private`, and a file that is not pinned in
`releases/RELEASES.json` is refused by `packet` unless you pass `--allow-unpinned`.

## Interoperability

| Consumer | How it reads the memory |
| --- | --- |
| Any MCP client (Claude Desktop, Claude Code, Cursor, VS Code, Zed, ...) | `mnemonic-relay serve FILE`; tools `relay_search`, `relay_get`, `relay_list`, `relay_describe`; `memory://` resources |
| Assistants with a memory import page | `export paste` produces the `[YYYY-MM-DD] - entry` transfer text they accept |
| Claude Code, Codex, Cursor, Copilot and other file-reading agents | `export context --style claude|agents|cursor|system|json` |
| Tools that read Portable Memory `.mem` bundles | `export portable-memory -o DIR` (episodes, procedures, a core block, checksums, bundle digest) |
| Anything with Node or a browser | `js/core.mjs` (zero dependencies), `js/node.mjs`, `js/browser.mjs` |
| Anything with Python | `from mnemonic_relay import load; load("x.memory").search("cue")` |

The wire format is specified in `spec/`, with a conformance checklist both readers follow.

## Repository layout

```
src/mnemonic_relay/     the Python package: container, snapshot, lint, redact, review, release, packet, MCP server, CLI
src/mnemonic_relay/bridges/   paste, context files, Portable Memory, Claude memory files
js/                     core.mjs (pure reader), node.mjs, browser.mjs, demo/, test/
releases/               reviewed editions as data (cards.json + release.json), built files, RELEASES.json pins
examples/               synthetic fixture used by both test suites
spec/                   CONTAINER, SNAPSHOT, ENCODER, RELEASE-PROFILE, INTEROP, CONFORMANCE, schemas
docs/                   privacy and threat model, import guide, review guide, integrations, FAQ
paper/                  the paper: Markdown source, bibliography, Figure 1, build script, PDF
tests/                  pytest suite (56 tests) including Python/Node parity and an MCP SDK probe
skills/mnemonic-relay/  an agent skill that teaches an assistant to use the file correctly
dotmemory.py release.py team.py reader.mjs   deprecated shims for the prototype's entry points
```

## Guarantees and limits

- A valid file reproduces byte for byte from its snapshot and encoder rank; the release edition
  reproduces from `releases/team-practice/cards.json` (checked in CI).
- A reader rejects: wrong encoding, non-canonical base64, extra or missing members, checksum
  mismatches, a vector row that is not the projection of its text, an encoder whose vocabulary
  or weights were not derived from the shipped text, non-finite or non-unit rows.
- Scores are cosines in the file's own space, not calibrated probabilities. Cues that share no
  vocabulary with the file return nothing. The encoder is ASCII-only and not multilingual.
- A `.memory` file discloses its indexed texts up to word order through its numeric members.
  Never pack private records into a file you share.
- No automated step here, including `redact` and `lint`, certifies the absence of personal data.
  See `docs/privacy.md` for the threat model and the meaning of "de-identified" in this project.

## Status

Version 0.2.0, alpha. See `docs/HANDOFF.md` for the state of the work. The format identifiers (`dot-memory/0.1`, `personal-memory/1.0`,
`ascii-count-smoothidf-svd-f32/1`) are frozen; the published edition's bytes have not changed
since the prototype. See `CHANGELOG.md` for what changed.

## License and citation

Code is MIT (`LICENSE`). Released memory files and examples are CC0 1.0 (`releases/LICENSE`).
Cite the paper in `paper/` (rebuild the PDF with `paper/build.sh`) or use `CITATION.cff`.
