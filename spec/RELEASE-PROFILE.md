# Release profile

A release edition is a `.memory` file that may be shared with anyone. This profile says what such
a file must contain, how it is built from reviewed data, and how consumers tell it from an
arbitrary file.

## Content requirements

- `provider` is `release`, `owner` is `unspecified`, `snapshot_date` is the sentinel `2000-01-01`.
- Every record has `visibility: public_candidate`, `review: generalized`, `kind: rule` (or another
  kind the edition declares), a `title`, a `text`, and `native_ref {scope: release, source: card, id: <record id>}`.
- No record carries `evidence`, `revision_sha256`, or any field that points at a source system.
- Record texts are rules a person wrote in their own words. They pass the lint with no findings:
  no email, URL, phone number, handle, long digit run, date, placeholder, instruction-shaped
  phrase, invisible character or cue stuffing, and no six-word phrase copied from the private
  material they were generalized from (checked with `lint --against` when that material is
  available).
- The encoder was fitted on these records alone. The closed-fit check enforces this after the fact.

## Build inputs

```
releases/<name>/release.json   {"name", "title", "description", "provider": "release", "owner": "unspecified",
                                "snapshot_date": "2000-01-01", "rank": <int>, "license": "<SPDX id>", "file": "<name>.memory"}
releases/<name>/cards.json     [{"title": "...", "text": "...", "kind"?: "rule", "id"?: "r01"}, ...]
```

`mnemonic-relay release build <name>` lints the cards, derives the snapshot (record `i` gets id
`r%02d` unless the card says otherwise), packs it at the declared rank, and writes the file and
its `.sha256`. The build is deterministic: the same inputs give the same bytes.

## Pinning

`releases/RELEASES.json` lists every edition with `file`, `sha256`, `space_id`, `records`,
`license`, `status` (`published` or `retracted`) and the pin date. `release pin <name>` verifies
that the built file reproduces from its cards and passes the lint, then records it.

Consumers (`packet`, CI, downstream tools) accept a file only when its digest is pinned with
status `published`. A pin changes only through a commit that also changes the cards and the
built file, so a review of that commit is the review of the edition. Retraction flips the status;
copies already distributed cannot be recalled, which is why the review happens before the pin.

## What the profile does not do

It does not prove anonymity. A release is a set of practices; a distinctive combination of
practices, or the context in which the file is distributed, can still suggest who wrote it. The
lint, the overlap check and the closed-fit check remove whole classes of accidental disclosure;
the judgment about what a rule reveals stays with the person who writes it.
