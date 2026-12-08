# Conformance

Two readers ship in this repository, `src/mnemonic_relay/container.py` and `js/core.mjs`. A
third implementation conforms when it behaves like them on the vectors below.

## Checklist

A conforming reader:

1. performs every check in CONTAINER.md, in that order, and reports the listed code;
2. recovers the snapshot bytes exactly (`unpack`) from any valid file;
3. ranks the fixture `examples/research-notes.memory` as in `conformance/fixture-queries.json`,
   with every score within 1e-6 of the listed value and the same order;
4. ranks the release `releases/team-practice/team-practice.memory` as in
   `conformance/release-queries.json`;
5. returns no matches for a cue that shares no vocabulary with the file;
6. drops scores at or below 1e-6 and breaks exact ties by record id in code-point order;
7. rejects each mutation in `conformance/mutations.json` with the listed code.

A conforming writer produces, from `examples/notes.json` at rank 6, bytes whose SHA-256 is
`a0588e68cd95e669793ce3924e65d1351a41848ae04e173058d8a52eedc93cf5`, and from
`releases/team-practice/cards.json` + `release.json` the published edition
(`b6830dc54ad43407b833452f8392f8f28229f64dce133ba554d786b28eebf33a`).

## Running the vectors

```bash
pytest tests/test_container.py tests/test_release.py      # Python reader and writer
node --test js/test/core.test.mjs                          # JavaScript reader
python3 spec/conformance/check.py path/to/your/reader-cli  # any CLI printing [[id, score], ...]
```

`check.py` expects a command that takes `FILE QUERY LIMIT` and prints a JSON array of
`[id, score]` pairs, as `js/node.mjs` does.
