# Mnemonic Relay

**A standard way to share what you have learned with any AI tool, without sharing your life.**
It comes with one global memory that anyone can add to.

> Share the decision, not the diary.

## The idea, as if you were five

Your AI assistant keeps a diary about you. It writes down names, dates, places and what happened.
You would not hand your diary to a stranger.

Some pages of that diary hold lessons, though. "Check the units before you add two numbers." "Ask
before you share someone's data." A lesson is about how to do something, not about you. A lesson
is safe to share.

Mnemonic Relay helps you do three things:

1. **Find the lessons** in what your assistants remember.
2. **Write each lesson on a card**, in your own words, with nothing about you on it.
3. **Put your cards in one shared box**: the global memory. Everyone's cards go into the same box,
   mixed together.

Any AI tool can read the box. Your diary never goes in, so nobody can get it back out.

## What a card looks like

```json
{
  "title": "Decision",
  "text": "Choose the smallest test whose result could change the decision. State the decision before collecting more data.",
  "theme": "decisions"
}
```

A good card:

- gives advice that anyone could follow;
- says nothing about you or anyone else: no names, places, dates, numbers, products, links,
  emails or handles;
- does not say "I", "we" or "my";
- holds one idea in 40 words or fewer, under a short title written in sentence case;
- is your own writing, and you give it to everyone under CC0, the public domain.

The theme is optional. It is one of: evidence, decisions, planning, communication, review,
data-and-access, design-and-tooling, handoff, operations.

## Add your cards to the global memory

1. **Get the tool.**

   ```bash
   git clone https://github.com/sensein/Deidentified-Memory-Registry.git
   cd Deidentified-Memory-Registry
   pip install -e .
   ```

2. **Write your cards** in a file outside the repository, such as `~/my-cards.json`: a list of
   cards like the one above. To start from what your AI assistants remember, see
   [Turn your AI memory into cards](#turn-your-ai-memory-into-cards).

3. **Add them.** The tool checks every card on your computer first. If a card breaks a rule, it
   says which rule and adds nothing.

   ```bash
   mnemonic-relay global add ~/my-cards.json
   ```

   Each card becomes one file in `memory/cards/`, named by a fingerprint of its words.

4. **Open a pull request** with those new files. A robot checks the cards again, and a person
   reads them.

5. **When the pull request is merged,** the robot rebuilds `memory/global.memory` with your cards
   inside.

For a single card, skip the file:

```bash
mnemonic-relay global add --title "Units" --text "Before combining measurements, compare their units." --theme evidence
```

## What the robot checks

| Check | What it stops |
| --- | --- |
| Identifiers | Emails, links, phone numbers, long numbers, @handles |
| Personal details | Names, dates and years, "I", "we" and "my" |
| Size | Over 40 words in a card, over 8 in a title, over 50 cards in one pull request |
| Copies | A card already in the memory, even with other capitals or punctuation |
| Near copies | A card with almost the same words as another; a person decides |
| Changes | Editing or removing a card already in the memory; only a maintainer does that |
| Tricks | Orders aimed at an AI, invisible characters, a word repeated to game the search |

The robot catches shapes, not meaning. That is why a person also reads every card.

## Who can see what

Your cards are de-identified. Your pull request is not anonymous.

| What | Who can see it |
| --- | --- |
| Your AI assistant's memory | Only you. It stays on your computer. |
| Your cards | Everyone. They say nothing about you. |
| Which cards in the global memory came from you | Nobody, from the file alone. Cards are mixed together and named by their words. |
| That your account added those cards | Anyone who opens your pull request. GitHub shows the account, and the history stays public. |

If you do not want your account tied to your cards, keep them to yourself for now. There is no
private way to send cards yet. The standard still works on your own computer.

## Use the global memory

```bash
mnemonic-relay search memory/global.memory "smallest test decision"
mnemonic-relay serve memory/global.memory
mnemonic-relay export context memory/global.memory --style claude > CLAUDE.md
node js/node.mjs memory/global.memory "permission publish audience"
```

`serve` lets any MCP client, such as Claude Desktop, Claude Code, Cursor or VS Code, query the
memory. `export context` writes a context file a coding assistant reads.

The global memory is one pool. It has no section per person and no list of who added what. There
is no server to trust: every reader checks the file before it answers, and anyone can rebuild it
from `memory/cards/` with `mnemonic-relay global build` and get the same bytes.

## Turn your AI memory into cards

Exports from Claude, ChatGPT, Gemini, Perplexity, Lovable or any assistant that answers the
standard export prompt in `docs/import-your-memory.md` go through these steps on your computer.
Everything stays private until you add the cards.

```bash
mnemonic-relay import paste export.txt --source claude          # private snapshot in ~/.mnemonic-relay/private/
mnemonic-relay redact ~/.mnemonic-relay/private/claude-*.json   # placeholders for names, dates, numbers (still private)
mnemonic-relay review draft ~/.mnemonic-relay/private/claude-*.json -o worksheet.json
#   for each record, decide keep or drop, and write each kept lesson in your own words
mnemonic-relay review compile worksheet.json -o ~/my-cards.json
mnemonic-relay global add ~/my-cards.json
```

`import` also reads Claude Code memory directories (`claude-files`), folders of Markdown pages
such as Perplexity's and Lovable's memory packages (`markdown`), and Portable Memory `.mem`
bundles (`portable-memory`). `merge` combines several imports. `docs/review.md` explains the
review step.

## The standard

Four pieces, each written down in `spec/` or `docs/`, so any tool can read and write them:

| Piece | Identifier | What it fixes | Where |
| --- | --- | --- | --- |
| The file | `dot-memory/0.1` | One JSON document: records, their exact text, a search index and checksums | `spec/CONTAINER.md` |
| The records | `personal-memory/1.0` | The fields of a memory record, as a JSON Schema | `spec/SNAPSHOT.md` |
| The search index | `ascii-count-smoothidf-svd-f32/1` | How every reader ranks records for a cue, with no model and no network | `spec/ENCODER.md` |
| The card | title, text, theme | What a contribution to the global memory holds, and how it is named | `docs/global-memory.md` |

The identifiers are frozen: a change that alters any byte of a valid file needs a new
identifier. Readers in Python and JavaScript enforce the same checks and agree on rankings to six
decimal places (`spec/CONFORMANCE.md`). A reader rejects a file whose index was fitted on
anything but the text it ships, so a shared file cannot hide private vocabulary in its numbers.

### Interoperability

| Consumer | How it reads the memory |
| --- | --- |
| Any MCP client (Claude Desktop, Claude Code, Cursor, VS Code, Zed, ...) | `mnemonic-relay serve FILE`; tools `relay_search`, `relay_get`, `relay_list`, `relay_describe`; `memory://` resources |
| Assistants with a memory import page | `export paste` produces the `[YYYY-MM-DD] - entry` transfer text they accept |
| Claude Code, Codex, Cursor, Copilot and other file-reading agents | `export context --style claude|agents|cursor|system|json` |
| Tools that read Portable Memory `.mem` bundles | `export portable-memory -o DIR` (episodes, procedures, a core block, checksums, bundle digest) |
| Anything with Node or a browser | `js/core.mjs` (zero dependencies), `js/node.mjs`, `js/browser.mjs` |
| Anything with Python | `from mnemonic_relay import load; load("x.memory").search("cue")` |

The browser demo runs with `python3 -m http.server 8000`, then `http://localhost:8000/js/demo/`.

## For developers

```bash
pip install -e ".[dev]"
pytest                                   # 75 tests; Node parity tests skip when node is absent
node --test js/test/core.test.mjs
mnemonic-relay global check              # every card in the pool
mnemonic-relay release verify            # pinned editions reproduce
```

**Pinned editions.** Besides the global memory, `releases/` holds curated editions: a fixed set
of cards, built into one file and pinned by its SHA-256 digest in `releases/RELEASES.json`.
`team-practice` is the edition studied in the paper. `release build` lints the cards and builds
the file, `release pin` records its digest, and `packet` refuses a file that is not pinned unless
you pass `--allow-unpinned`. `export`, `packet` and `serve` refuse private files unless you pass
`--allow-private`.

### Repository layout

```
memory/                 the global memory: cards/ (one file per card), global.memory, LICENSE (CC0)
src/mnemonic_relay/     the Python package: container, snapshot, lint, redact, review, release, global memory, MCP server, CLI
src/mnemonic_relay/bridges/   paste, context files, Portable Memory, Claude memory files
js/                     core.mjs (pure reader), node.mjs, browser.mjs, demo/, test/
releases/               pinned editions as data (cards.json + release.json), built files, RELEASES.json
examples/               synthetic fixture used by both test suites
spec/                   CONTAINER, SNAPSHOT, ENCODER, RELEASE-PROFILE, INTEROP, CONFORMANCE, schemas
docs/                   global memory, privacy and threat model, import guide, review guide, integrations, FAQ
paper/                  the paper: Markdown source, bibliography, Figure 1, build script, PDF
tests/                  pytest suite including Python/Node parity and an MCP SDK probe
skills/mnemonic-relay/  an agent skill that teaches an assistant to use the file correctly
dotmemory.py release.py team.py reader.mjs   deprecated shims for the prototype's entry points
```

### Guarantees and limits

- A valid file reproduces byte for byte from its records and encoder rank. The global memory
  reproduces from `memory/cards/`, and each pinned edition from its `cards.json`; CI checks both.
- A reader rejects: wrong encoding, non-canonical base64, extra or missing members, checksum
  mismatches, a vector row that is not the projection of its text, an encoder whose vocabulary
  or weights were not derived from the shipped text, non-finite or non-unit rows.
- Scores are cosines in the file's own space, not calibrated probabilities. Cues that share no
  vocabulary with the file return nothing. The encoder is ASCII-only and not multilingual.
- One file holds a few hundred cards before it reaches the format's size limits
  (`spec/CONTAINER.md`). A larger pool will need to be split into volumes.
- A `.memory` file discloses its indexed texts up to word order through its numbers. Never pack
  private records into a file you share.
- No automated step here, including `redact`, `lint` and `global check`, certifies the absence of
  personal data. See `docs/privacy.md` for the threat model and the meaning of "de-identified" in
  this project.

## Status

Version 0.2.0, alpha. See `docs/HANDOFF.md` for the state of the work and `CHANGELOG.md` for what
changed. The format identifiers are frozen, and the published edition's bytes have not changed
since the prototype.

## License and citation

Code is MIT (`LICENSE`). Cards, the global memory, released memory files and examples are CC0 1.0
(`memory/LICENSE`, `releases/LICENSE`). Cite the paper in `paper/` (rebuild the PDF with
`paper/build.sh`) or use `CITATION.cff`.
