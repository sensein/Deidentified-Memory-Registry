# Release editions

Every folder here is one shared memory edition:

| file | role |
| --- | --- |
| `<name>/release.json` | name, title, description, provider, owner, snapshot date, encoder rank, license |
| `<name>/cards.json` | the reviewed records: title and generalized text, nothing else |
| `<name>/<name>.memory` | the built container, byte-reproducible from the two files above |
| `<name>/<name>.memory.sha256` | its digest, in `sha256sum -c` form |
| `RELEASES.json` | the registry: file, sha256, space_id, record count, license, status |

A consumer (the `packet` command, the MCP server, CI) trusts a file only when its digest is
pinned in `RELEASES.json` with status `published`. Changing one word of one card changes the
digest, so a change reaches consumers only through a reviewed commit that rebuilds the file
and re-pins it.

## Workflow

```bash
mnemonic-relay release new my-edition --title "My edition"   # scaffold release.json + cards.json
# edit releases/my-edition/cards.json (see docs/review.md)
mnemonic-relay release build my-edition                       # lint, pack, write .memory + .sha256
mnemonic-relay release pin my-edition                         # record the digest in RELEASES.json
mnemonic-relay release verify                                  # every pinned edition reproduces
```

Lint findings of level `error` block a build. The lint cannot certify the absence of personal
data; the person who wrote the cards is the gate. Retract an edition with
`mnemonic-relay release retract NAME --reason "..."`; consumers then refuse it.

## Editions

- **team-practice**: six generalized rules on evidence, decisions, access, handoff, comparison
  and revision. This is the edition studied in the paper. License: CC0 1.0 (`LICENSE` here).
