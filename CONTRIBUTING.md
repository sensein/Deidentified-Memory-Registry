# Contributing

Thanks for helping. A few rules keep the format trustworthy.

## Adding cards to the global memory

Most contributions are cards. Follow "Add your cards to the global memory" in the README: write
your cards, run `mnemonic-relay global add`, and open a pull request that only adds files in
`memory/cards/`. A robot checks the cards and a maintainer reads them. Do not edit
`memory/global.memory`; it is rebuilt after the merge. The exact rules are in
`docs/global-memory.md`. Your pull request is public and shows your GitHub account.

## Setup

```bash
pip install -e ".[dev]"
pytest
node --test js/test/core.test.mjs
```

## What changes need

- **Format or reader behavior**: change both readers (`src/mnemonic_relay/container.py`,
  `js/core.mjs`), the relevant `spec/` document and a conformance vector in the same change. A
  change that alters any byte of a valid file or the ranking of any cue needs a new identifier;
  open an issue first.
- **A release edition**: edit `cards.json`, run `mnemonic-relay release build NAME`, read the
  rendered rules as a stranger would, then `release pin NAME`, and commit the cards, the built
  file, its `.sha256` and `RELEASES.json` together. CI fails if they disagree. Never commit
  anything from `private/`.
- **A bridge**: add round-trip tests and, where the target has a published schema, validate
  against it in the tests.
- **Docs**: American English, plain sentences, no claims the tests do not back.

## Review

Every pull request runs the matrix in `.github/workflows/ci.yml` and the card checks in
`.github/workflows/global-memory.yml`. A reviewer checks that no
private material entered the tree, reads every new card as a stranger would, and checks that
release changes were reviewed by a person. Security
problems go to `SECURITY.md`, not to a public issue.
