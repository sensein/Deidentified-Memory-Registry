# Changelog

## 0.2.0 (unreleased)

The prototype became a package. Nothing about the wire format changed: the published
edition `releases/team-practice/team-practice.memory` is byte-identical to the file the paper
describes (sha256 `b6830dc5…`), and both readers return the same rankings as before.

### Added
- `mnemonic_relay` package with a `mnemonic-relay` command: `pack`, `unpack`, `verify`, `search`,
  `import`, `merge`, `redact`, `review`, `lint`, `release`, `packet`, `serve`, `schema`, `export`.
- Reader errata enforced in Python and JavaScript: strict UTF-8 without BOM, canonical base64,
  exactly six members, replay check (every vector is the projection of its text), closed-fit
  check (vocabulary and weights derive from the shipped text alone), well-formed Unicode, score
  floor, code-point tie-break. Each failure carries a stable code (`MemoryFormatError.code`).
- Release editions as data (`cards.json`, `release.json`), pinned in `releases/RELEASES.json`;
  `packet` and CI refuse unpinned or retracted files.
- Import bridges: transfer text (the paste format assistants export and import), Claude Code and
  Claude API memory directories, Portable Memory `.mem` bundles (with tombstones applied).
- Export bridges: transfer text, context files (CLAUDE.md, AGENTS.md, Cursor rules, system prompt,
  JSON), Portable Memory `.mem` bundles with episodes, procedures, a core block and checksums.
- `redact`: typed placeholders for identifying shapes; `lint`: stable finding codes incl.
  verbatim-overlap against a private snapshot; `review`: worksheet draft and compile with
  copy-detection.
- MCP server over stdio (`serve`) with tools, resources and a data notice on every result.
- JavaScript reader split into `js/core.mjs`, `js/node.mjs`, `js/browser.mjs`; browser demo;
  `node --test` suite.
- Specification set under `spec/`, docs under `docs/`, CI across Python 3.10–3.13 and Node 18–22.
- `import markdown`: reads Markdown knowledge and record packages, such as the memory packages
  Perplexity and Lovable export. Kinds come from front matter, dotted file names or collection
  folders; large files are split at second-level headings; source trees are excluded by default.
- `review compile` accepts `extra_cards`, so one reviewed record can yield several cards.
- The global memory: one pool of cards in `memory/cards/`, one file per card named by a
  fingerprint of its words, packed into `memory/global.memory`. `mnemonic-relay global add`
  checks and adds cards from a JSON file, a shareable `.memory` file or the command line;
  `global check` is the automated review of a pull request; `global build` rebuilds the file
  deterministically. `.github/workflows/global-memory.yml` checks every pull request and rebuilds
  the file after a merge. Seeded with the six cards of the `team-practice` edition.
- README rewritten as a plain-language guide to the standard and the global memory;
  `docs/global-memory.md` gives the exact rules.
- Paper rewritten as "De-identified Memory": a model of state, memory and photographic memory
  with three equations, Figure 1 and a proposition with proof; a verified bibliography
  (`paper/paper.bib`) rendered by pandoc citeproc; `paper/build.sh` builds the PDF.

### Changed
- Repository restructured (src layout). `dotmemory.py`, `release.py`, `team.py` and `reader.mjs`
  remain as deprecated shims.
- Private snapshots are refused by `export`, `packet` and `serve` unless `--allow-private` is passed.
- `lint` also flags capitalized first-person words at the start of a sentence ("We", "Our", "My").
- Licensing split: code MIT, released memory files and examples CC0 1.0 (the previous root CC0
  file moved to `releases/LICENSE`).

## 0.1 (prototype)

Single-file Python writer/reader, Node reader, one release edition, ten tests, draft paper.
