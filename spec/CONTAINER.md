# `dot-memory/0.1`: the container

The extension is `.memory`. A container is one UTF-8 JSON object: not renamed model weights, not a
ZIP archive, not a live database. It carries a `personal-memory/1.0` snapshot verbatim plus an
index fitted on that snapshot alone. It is not a registered standard. Unknown versions or unknown
encoders must not be used for scoring; an implementation may still offer an explicit source-only
import after validation.

## Members

Exactly these six members, no others:

| member | required representation |
| --- | --- |
| `format` | the literal `dot-memory/0.1` |
| `snapshot_json` | the source snapshot held as one JSON string. Encoding this string as UTF-8, without normalization, recovers the original snapshot bytes. Complete record and relation objects, unknown fields and evidence pointers travel inside it. Attachments and sidecars are not inlined. |
| `rows_json` | a JSON array, as a string, of pairs `[record id, lowercase hex SHA-256 of the record's exact UTF-8 text]`, in snapshot order, for every record whose text contains at least one ASCII letter or digit. Records without such text stay in the snapshot and are not indexed. |
| `space_json` | a JSON object, as a string: `method`, `vocab`, `idf`, `basis`, `k` (see ENCODER.md). The SHA-256 of this string is the **space id**: it identifies the coordinate system and, for a release, the edition. Never equate encoders by nickname or by dimension. |
| `vectors_f32le` | base64 of a row-major matrix: one row per entry of `rows_json`, `k` IEEE-754 binary32 little-endian values per row, each row unit-normalized. Base64 is transport encoding, not secrecy. |
| `sha256` | an object with exactly the keys `snapshot_json`, `rows_json`, `space_json`, `vectors_f32le`: one lowercase hex SHA-256 each. The three string members are hashed as UTF-8; `vectors_f32le` is hashed over its decoded bytes. These digests detect damage, not authorship or authorization. |

## Writer

The reference writer emits canonical JSON (keys sorted, no insignificant whitespace, raw UTF-8,
NaN and Infinity forbidden) followed by one `\n`. Given the same snapshot bytes and rank it
produces the same file byte for byte on any platform where the SVD converges to the same
subspace; see ENCODER.md on sign and degeneracy. Limits: 32 MiB input and output, at most
2,000,000 dense cells, the smaller matrix dimension at most 1,024, `k` at most 128.

## Reader

A conforming reader performs the following checks, in this order, and refuses the file at the
first failure with the code shown. Codes are stable across releases; messages are not.

| step | code |
| --- | --- |
| input is at most 32 MiB | `size` |
| input is strict UTF-8 without a byte-order mark | `encoding` |
| input parses as JSON with no non-standard constants | `json` |
| the value is an object | `container_type` |
| `format` is `dot-memory/0.1` | `unknown_format` |
| exactly the six members are present | `members` |
| the four hashed members are strings | `member_type` |
| `sha256` has exactly the four keys, each a 64-char lowercase hex string | `sha256_shape` |
| `vectors_f32le` (and later `idf`, `basis`) is canonical base64: RFC 4648 §4 alphabet, padding, no whitespace, re-encoding reproduces the string | `base64` |
| each digest in `sha256` matches | `checksum` |
| `snapshot_json`, `rows_json`, `space_json` parse as JSON | `json` |
| the snapshot validates (SNAPSHOT.md) | snapshot codes |
| every indexed text is well-formed Unicode | `unicode` |
| `rows_json` equals the pairs computed from the snapshot | `row_binding` |
| `space_json.method` is `ascii-count-smoothidf-svd-f32/1` | `unknown_encoder` |
| `vocab` is a sorted, duplicate-free list of `[a-z0-9]+` strings; `k` is an integer in `1..min(m,128)` | `space_definition` |
| `idf` has `m` values, `basis` has `k·m`, vectors have `rows·k` | `shape` |
| all numbers are finite | `nonfinite` |
| every `idf` value is positive | `invalid_parameters` |
| every vector row has unit norm (tolerance 2e-5) | `non_unit_row` |
| **replay**: each vector row equals the projection of its record's text through the shipped `idf` and `basis` (max abs difference 1e-4) | `replay` |
| **closed fit**: `vocab` equals the vocabulary the encoder rule selects from the shipped indexed texts, and `idf` equals the smoothed IDF computed from them (tolerance 1e-6) | `closed_fit_vocab`, `closed_fit_idf` |

The last two checks are what make the index trustworthy as a description of the shipped text and
nothing else: a swapped row, an edited record, or an encoder fitted on a larger private corpus and
shipped with a redacted subset all fail. The reference writer always satisfies them.

The prototype readers accepted a byte-order mark, UTF-16 input (Python) and non-canonical base64
(Node), did not check row replay or closed fit, and returned float-noise scores. Those readers
accepted every valid file the current readers accept; the current readers reject only files no
conforming writer produces.

## Scoring

Tokenize the cue as in ENCODER.md, weight counts by `idf`, project through `basis`, normalize. If
the projection norm is at or below 1e-12 return no matches. Otherwise score every row by dot
product, drop scores at or below the floor 1e-6 (callers may raise it), sort by descending score
and then by record id in code-point order, and return the first `limit` (default 3). Scores are
cosines in the file's own space, not calibrated confidences; near-ties may reorder across
runtimes at the 1e-6 level.

## Import, updates and publication

1. Treat an uploaded file as untrusted data. Apply resource limits and the checks above at your
   application boundary. The reference readers are local tools, not a hardened upload service.
2. Store vector rows under (record id, text digest, space id). A corrected text is a new binding.
   Never multiply a query from one space by rows from another; to change encoders, refit on the
   snapshot and recompute every row.
3. Rank only a corpus the requester may see. `public_candidate` on an imported record is not a
   release grant. Use returned ids to fetch the exact text and present it as quoted data.
4. To publish, author a new minimal snapshot from independently cleared text (RELEASE-PROFILE.md).
   Never distribute an encoder fitted on private text with a redacted subset: the closed-fit check
   exists to catch exactly that, but a reader can only catch it after the file has been shared.
