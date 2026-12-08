# `personal-memory/1.0`: the snapshot

The snapshot is the plain JSON document that travels inside a container and the only thing an
importer produces or a reviewer edits. It is this project's own schema; it is not the Portable
Memory format (see INTEROP.md for the mapping). The JSON Schema is
`src/mnemonic_relay/schemas/personal-memory-1.0.schema.json`.

## Document

| field | type | meaning |
| --- | --- | --- |
| `format` | `"personal-memory/1.0"` | |
| `provider` | non-empty string | where the records came from: `release`, `import:<source>`, `merge`, `portable-memory:<generator>` |
| `owner` | non-empty string | `unspecified` in every release; free text in private snapshots |
| `snapshot_date` | non-empty string, ISO date | releases use the sentinel `2000-01-01` so that no real date travels |
| `visibility` | `private` or `public_candidate` | a snapshot is private if it or any record is private |
| `records` | array of records | |
| `relations` | array of relations | edges between records or external reference ids |
| `external_reference_ids` | array of strings | ids that relations may point to outside this snapshot |

## Record

| field | type | meaning |
| --- | --- | --- |
| `id` | non-empty string, unique | releases use `r01`, `r02`, …; imports use `<source>:import:<16 hex>` |
| `native_ref` | object with `scope`, `source`, `id` | where the record came from in its source system |
| `kind` | string | `rule` in releases; `instruction`, `identity`, `career`, `project`, `preference`, `note`, … in imports |
| `title` | string | short label |
| `text` | string, optional | the record's text; indexed when it holds an ASCII letter or digit |
| `visibility` | `private` or `public_candidate` | |
| `review` | string | `imported`, `redacted`, `generalized` (the only value a release may carry) |
| `revision_sha256` | string, optional | a source system's revision digest |
| `evidence` | array, optional | pointers back to the source (line numbers, dates, paths); never present in a release |

Unknown fields are preserved verbatim by every tool in this repository.

## Relation

`id` (unique), `from`, `to` (record ids or external reference ids), `relation` (free string).
A relation that points outside the snapshot is a validation error (`dangling_edge`).

## Validation codes

`snapshot_type`, `snapshot_format`, `visibility`, `metadata`, `snapshot_fields`, `record_type`,
`record_fields`, `record_id`, `native_ref`, `record_text`, `duplicate_record`, `external_refs`,
`relation_fields`, `dangling_edge`, `duplicate_edge`.

## Lifecycle

```
import (paste, claude-files, portable-memory)  ->  private, review=imported
redact                                          ->  private, review=redacted  (placeholders, evidence removed)
review draft / compile                          ->  cards.json (title + generalized text in the person's words)
release build                                   ->  public_candidate, review=generalized, provider=release
```

No tool moves a record from `private` to `public_candidate`. Only a release build creates public
records, and only from cards a person wrote.
