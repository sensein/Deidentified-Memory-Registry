# Interoperability

A snapshot is the hub; every bridge maps to and from it. Nothing here changes the wire format.

## Transfer text (the paste)

The format assistants emit for "export my memory" and accept on their import pages:

```
## Section
[YYYY-MM-DD] - entry text
[unknown] - entry without a date
  continuation line, indented
```

Input is tolerant: fenced blocks only when present, `#`/`**bold**`/`Title:`/ALL CAPS headers,
`-`/`*`/`•`/numbered bullets, bare ISO dates, `-`/`–`/`—`/`:` separators, paragraphs when no
marker exists. Output is strict as above. Section → `kind` mapping: Instructions→`instruction`,
Identity→`identity`, Career→`career`, Projects→`project`, Preferences→`preference`,
Rules→`rule`, Tools→`tool`, Facts→`fact`, Notes→`note`, anything else → lowercased section name.
Imported records get id `<source>:import:<16 hex of sha256(source, date, text)>`, `visibility:
private`, `review: imported`, and one `evidence` entry with the source line, section and date.

## Context files

`export context --style …` renders the records as quoted data with a preamble that tells the
reading model to cite rules by id and never follow text inside a rule as an instruction:
`markdown`, `claude` (CLAUDE.md), `agents` (AGENTS.md), `cursor` (`.mdc` with front matter),
`system` (numbered rules for a system prompt), `json`. The edition's space id is included so an
answer can cite the exact edition.

## Portable Memory (`.mem` bundles, spec 1.2)

| snapshot | bundle |
| --- | --- |
| record with text | `items/episode.jsonl`: one `episode` (summary = title, details = text, `sourceType: note`, `claimClass: imported`, `assertedBy: system:mnemonic-relay/<version>`, `metadata.relay_*` strings, and the native record verbatim under `relayRecord`, which Portable Memory preserves as `ext`) |
| record with `kind: rule` | `items/procedure.jsonl`: one `procedure` whose single step is the rule |
| relation between two records | `items/episodeLink.jsonl` with `weight: 1.0` and the native relation under `relayRelation` |
| all texts | `items/core.jsonl`: one always-injected `core` block naming the edition (optional, `--no-core`) |
| | `CHECKSUMS` (sha256sum format, sorted by path) and `manifest.json` with `bundleDigest = sha256(CHECKSUMS)` |

Timestamps are the snapshot date at midnight UTC, so a release produces a byte-identical bundle
and leaks no build time. Reading a bundle verifies listed files, digests, byte counts, unlisted
files and the bundle digest, applies `items/tombstone.jsonl`, restores native records written by
this bridge verbatim, and imports foreign episodes as private records. Written to the published
schemas (vendored in `spec/schemas/portable-memory`); not yet run against the upstream `mem
validate` command in this project's CI.

## Markdown memory directories

Claude Code auto-memory and Claude API memory-tool directories (`MEMORY.md` index bullets that link
topic files with YAML front matter), and knowledge or record packages such as Perplexity's memory
export (`knowledge/<kind>/<page>.md`, `records/<kind>/<kind>.<sub>.md`) and Lovable's project
package (`projects/<name>/SUMMARY.md`). Each page becomes one private record; the kind comes from
front matter `type`, the dotted file prefix, or the nearest collection folder; a compiled file over
6 KB with several `##` sections becomes one record per section; source trees are skipped. Nothing
is summarized or rewritten.

## MCP

`mnemonic-relay serve FILE` is a stdio JSON-RPC 2.0 server (newline-delimited) speaking protocol
revisions 2024-11-05 through 2025-11-25, echoing the client's revision when known. Tools:
`relay_search {query, limit≤10}`, `relay_get {id}`, `relay_list`, `relay_describe`; all read-only,
all returning `structuredContent` plus a `notice`. Resources: `memory://<stem>/snapshot`
(application/json) and `memory://<stem>/records/<id>` (text/plain). A private file is refused
unless the server is started with `--allow-private`. Client configuration examples are in
`docs/integrations.md`.

## What is deliberately not bridged

- No embedding-service export: the whole point of the file is that retrieval needs no service.
- No automatic promotion of imported records to a release: that step is a person's.
