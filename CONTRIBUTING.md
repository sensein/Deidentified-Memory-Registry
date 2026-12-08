# Contributing

Thanks for helping. A few rules keep the format trustworthy.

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

Every pull request runs the matrix in `.github/workflows/ci.yml`. A reviewer checks that no
private material entered the tree and that release changes were reviewed by a person. Security
problems go to `SECURITY.md`, not to a public issue.
