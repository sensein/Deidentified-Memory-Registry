# Handoff: state of the work and what comes next

Written for whoever continues this (the owner, or an assistant in a later session). Everything
below is on branch `claude/intelligent-tesla-994lf4`; the repository was renamed on GitHub to
`sensein/Deidentified-Memory-Registry` while this work was in progress and may be renamed again.

## Done

- **Package and CLI**: `src/mnemonic_relay/` with `pack`, `unpack`, `verify`, `search`, `import`
  (paste, claude-files, portable-memory), `merge`, `redact`, `review` (draft, compile), `lint`,
  `release` (list, new, build, verify, pin, retract), `packet`, `serve` (MCP), `schema`, `export`
  (paste, context, portable-memory).
- **Readers**: Python and JavaScript enforce the same checks and agree on rankings
  (`spec/CONFORMANCE.md`, vectors in `spec/conformance/`). The published edition
  `releases/team-practice/team-practice.memory` is byte-identical to the prototype's
  (sha256 `b6830dc5…`) and reproduces from `cards.json` + `release.json`.
- **Release gate**: editions are data, linted before build, pinned by digest in
  `releases/RELEASES.json`; `packet` and CI refuse unpinned or retracted files.
- **De-identification layer**: `redact` (typed placeholders, still private), `lint` (stable codes,
  verbatim-overlap check), `review compile` (refuses copied or placeholder text), documented in
  `docs/privacy.md` with the meaning of "de-identified" used by this project.
- **Specs** (`spec/`), **docs** (`docs/`), agent skill, CI (Python 3.10–3.13, Node 18–22),
  packaging (`pyproject.toml`, `package.json`), community files, `CITATION.cff`.
- **Paper**: `paper/paper.md` rewritten around de-identified memory (memory state and operators,
  reader predicates, the recall-to-rule and clinical analogy, interoperability, status);
  `paper/Mnemonic-Relay.pdf` regenerated from it. 54 tests pass.

## Not done, in order of value

1. **Ingest the owner's exports (Claude, Perplexity, Lovable).** No session can read those
   accounts; the owner exports (prompt in `docs/import-your-memory.md`) and runs:
   ```bash
   mnemonic-relay import paste claude.txt --source claude
   mnemonic-relay import paste perplexity.txt --source perplexity
   mnemonic-relay import paste lovable.txt --source lovable
   mnemonic-relay merge ~/.mnemonic-relay/private/*.json -o ~/.mnemonic-relay/private/all.json
   mnemonic-relay redact ~/.mnemonic-relay/private/all.json
   mnemonic-relay review draft ~/.mnemonic-relay/private/all.json -o ~/.mnemonic-relay/private/worksheet.json
   ```
   Then the owner writes the cards, `review compile`, `release new`, `release build`, `release pin`.
   Report the counts (records imported, redaction spans, cards kept) in paper Section 9. Keep every
   private file out of the repository; `.gitignore` already excludes the default locations.
2. **Rename follow-through.** After the final repository name is chosen, update the URL in
   `pyproject.toml` (3 places), `package.json`, `CITATION.cff`, and the paper's Section 9 note.
3. **Validate the Portable Memory bridge against the upstream `mem validate` command.** The
   bundles validate against the vendored schemas; the upstream CLI could not be installed in the
   session that wrote this. One command once `pip install portable-memory` is possible.
4. **Paper polish.** Section 9 numbers after step 1; author ORCIDs and affiliations in
   `CITATION.cff`; a decision on the title (the paper keeps "Sharing the Decision, Not the Diary"
   with the subtitle "De-identified memory for teams of AI assistants").
5. **Experiments** proposed in paper Section 8: teams with no rules, plain rules, or the file;
   reviewer keep/drop/rewrite statistics.
6. **Optional**: publish to PyPI and npm; a GitHub release with the `.memory` file attached and
   its `.sha256`.

## Decisions waiting for the owner

- **Licensing split**: code MIT (`LICENSE`), released memory files and examples CC0 (`releases/LICENSE`,
  the owner's original file). Alternative: everything CC0, or everything MIT. Change the two
  license files, `pyproject.toml`, `package.json` and `CITATION.cff` together.
- **Wire identifier**: `dot-memory/0.1` is kept despite name collisions with unrelated software,
  because files in the wild carry it. Renaming would be a new format version.
- **Wording**: the project uses "de-identified" as defined in `docs/privacy.md` and paper
  Section 6. If a stricter reading is wanted, replace it with "contains no personal data;
  human-authored generalized rules" in the README, paper subtitle and skill.
- **Authors** in `CITATION.cff` are the two names on the paper; no emails or ORCIDs were added.

## How to work on it

```bash
pip install -e ".[dev]"
pytest                                   # 54 tests, Node parity tests skip when node is absent
node --test js/test/core.test.mjs
mnemonic-relay release verify            # pins reproduce
python3 spec/conformance/check.py "node js/node.mjs"
```

Format changes go through both readers and `spec/` together (see `CONTRIBUTING.md`).
