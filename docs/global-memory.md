# The global memory

One pool of cards in this repository, grown by reviewed pull requests and packed into one file,
`memory/global.memory`. The README explains it in plain words; this page is the precise version
for maintainers and for tools that want to write cards.

## A card

A card is a UTF-8 JSON file of at most 4,096 bytes holding one object with exactly these fields:

| Field | Required | Rule |
| --- | --- | --- |
| `title` | yes | A short label, at most 8 words, in sentence case |
| `text` | yes | One practice anyone could follow, at most 40 words |
| `theme` | no | One of `evidence`, `decisions`, `planning`, `communication`, `review`, `data-and-access`, `design-and-tooling`, `handoff`, `operations` |

Any other field is refused, so a card cannot carry an author, a date or a source. Runs of
whitespace in the title and text are collapsed to single spaces.

**Name.** A card lives at `memory/cards/<fingerprint>.json`. The fingerprint is the first 12
hexadecimal digits of the SHA-256 of the card's words: the maximal runs of ASCII letters and
digits in its text, lowercased and joined by single spaces. Two cards that differ only in case,
punctuation or spacing have the same fingerprint, so the second cannot be added. The name says
nothing about who wrote the card.

**File layout.** `mnemonic-relay global add` writes a card with the keys in the order title,
text, theme, two-space indentation, non-ASCII characters as is, and a final newline. Other layouts
are accepted; only the content counts.

## The global memory file

`mnemonic-relay global build` packs every card into a `dot-memory/0.1` file:

- one record per card, in fingerprint order, with `id` set to the fingerprint, `kind` `rule`,
  `review` `generalized` and `visibility` `public_candidate`;
- `native_ref` `{"scope": "registry", "source": "cards", "id": <fingerprint>}`;
- fixed snapshot metadata: provider `registry`, owner `unspecified`, snapshot date `2000-01-01`;
- encoder rank `min(cards, 128)`.

Nothing else goes in: no contributor, no contribution grouping, no date. The file is a function of
the cards alone, so anyone can rebuild it and compare bytes (paper, Proposition 1).
`memory/global.memory.sha256` holds its digest.

**Capacity.** The format bounds a file at 2,000,000 dense cells, with the smaller matrix side at
most 1,024 (`spec/CONTAINER.md`). With a vocabulary of a few thousand words, that is a few hundred
cards. `global build` stops with a `capacity` error before that point is passed. A larger pool
will need volumes, for example one file per theme; that is not designed yet.

## Review

`mnemonic-relay global check` runs the automated half of review. Every card gets the standard
lint (`docs/privacy.md`). A card that a pull request adds gets the strict checks as well, in which
`date`, `proper_name`, `first_person` and `long_record` are errors rather than warnings.

With `--changes` (the output of `git diff --name-status --no-renames BASE...HEAD`), `--author`
(the pull request author's account) and, for maintainers, `--maintainer`:

| Code | Level | Meaning |
| --- | --- | --- |
| `card` | error | not a valid card: not UTF-8 JSON, too large, a missing or extra field, an unknown theme |
| `card_name` | error | the file name is not the card's fingerprint; the message gives the right name |
| `layout` | error | a file in `memory/cards/` that is not `<name>.json`, or a card in a subfolder |
| `existing_card` | error, warning for maintainers | the pull request changes or removes a card that is already in the pool |
| `too_many` | error, warning for maintainers | more than 50 new cards in one pull request |
| `near_duplicate` | warning | the word-count cosine with another card is 0.9 or more |
| `author_named` | warning | the card contains the pull request author's account name |

`.github/workflows/global-memory.yml` runs the check on every pull request, treating authors whose
association is `OWNER`, `MEMBER` or `COLLABORATOR` as maintainers. It also builds the file twice,
compares the bytes and verifies the result.

A person then reads every new card, because the checks see shapes, not meaning. Read each card as
a stranger would and ask whether it could only have come from one person, one team or one event.
If it could, ask for a more general wording or close the pull request.

## After a merge

On every push to `main`, the `publish` job rebuilds the file. If the cards changed, it commits
`memory/global.memory` and its `.sha256` as `github-actions[bot]`. That needs the repository to
let GitHub Actions push to `main`. If it cannot push, the job fails with a message, and a
maintainer runs `mnemonic-relay global build` and commits the two files.

To remove a card, a maintainer deletes its file in a pull request; the next build leaves it out.
Copies of earlier global memory files are not recalled.

## Identity

The cards and the global memory file say nothing about who contributed. The pull request does:
GitHub shows the account that opened it, and the repository history keeps it. Contributions are
therefore de-identified, not anonymous, and the README says so. A private way to submit cards,
such as a maintainer submitting on someone's behalf, is not set up.
