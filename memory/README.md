# The global memory

This folder is one big shared memory.

- `cards/` holds the cards. Each file is one card: a short title, one lesson anyone could follow,
  and an optional theme. Its name is a fingerprint of its words, not of its writer.
- `global.memory` is every card packed into one file that any AI tool can search.
  `global.memory.sha256` is its checksum.
- `LICENSE` puts the cards in the public domain (CC0 1.0).

To add cards, see "Add your cards to the global memory" in the README at the top of the
repository. To search the memory:

```bash
mnemonic-relay search memory/global.memory "smallest test decision"
```

Do not edit `global.memory` by hand. It is rebuilt from `cards/` after every merge, and anyone can
rebuild it with `mnemonic-relay global build` and get the same bytes. The rules for cards are in
`docs/global-memory.md`.
