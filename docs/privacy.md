# Privacy and threat model

## What "de-identified" means here

In this project a **de-identified memory** is a set of records that a person wrote as
generalized practices, in their own words, after reading their private material, and that passed
mechanical checks for the shapes of identifying information. It is a term of art with a precise
procedure behind it, not a claim that re-identification is impossible.

Two things the term does **not** mean:

- It does not mean the private material was run through an anonymizer. The `redact` command
  replaces shapes a regular expression can find (emails, URLs, phone numbers, long digit runs,
  dates, handles, street addresses, postal codes, ages, money amounts, capitalized name pairs)
  with typed placeholders. That output stays `private`, because the story around the
  placeholders still identifies its teller: a rare diagnosis, a project only one person works on,
  a sequence of events. Redaction speeds up review; it does not replace it.
- It does not mean compliance with a legal standard. The HIPAA Safe Harbor method lists
  eighteen identifier categories that must be removed; this project's lint and redaction cover
  the categories that have a textual shape (names, dates, phone numbers, email addresses, URLs,
  account and record numbers, postal codes, ages) and cannot see the rest (for example a photo, a
  biometric, or "any other unique identifying characteristic"). Expert determination, the other
  HIPAA route, is a human judgment about re-identification risk, which is also what the review
  step asks of the person. Neither the software nor this document certifies HIPAA compliance.

## What a `.memory` file discloses

Assume the recipient reads everything. Besides the record texts themselves, the numeric members
reveal:

| member | discloses |
| --- | --- |
| `vocab` | the exact set of words in the indexed texts |
| `rows_json` digests | whether a candidate text is in the file (membership test) |
| `vectors_f32le` | the word multiset of each record up to rank truncation |
| `space_json` digest | the edition, hence who published it when the registry is public |

Consequently **embeddings are not a redaction layer**. Text embeddings in general can be
inverted back to text (Morris et al. 2023), and this encoder is deliberately simpler than a
neural one. A file is exactly as sensitive as its text.

## What the integrity checks guarantee

| check | guarantee |
| --- | --- |
| checksums | the file was not damaged or edited after writing |
| row binding | every vector row belongs to a text in the shipped snapshot |
| replay | every row is the projection of that text through the shipped encoder |
| closed fit | vocabulary and weights derive from the shipped texts alone: no private corpus trained the encoder |
| pin | the digest matches an edition a person reviewed and committed |

Together these mean a reader can trust that a file describes its own text and nothing hidden.
They say nothing about whether that text should have been shared.

## Residual risks

- **Distinctive combinations.** Six generic rules are not identifying; sixty specific ones may be.
  Keep editions small and worded as practices anyone could hold.
- **Distribution context.** A file published under a name is attributed to that name. The payload
  contains no author; the repository does.
- **Stories identify by shape.** "Change the plan when the first result contradicts it" is a rule.
  "Change the plan after the second cohort fails" is a story. The review worksheet refuses text
  copied from the source (six-word overlap) to push the writer toward the first form.
- **Shared files cannot be recalled.** Retraction stops conforming consumers from accepting a
  file; it does not delete copies.

## Lint codes

| code | level | meaning |
| --- | --- | --- |
| `email`, `url`, `phone`, `long_digits`, `handle` | error | an identifier shape |
| `date` | warning | a date or year |
| `proper_name` | warning | a capitalized word pair that may be a name |
| `first_person` | warning | biography wording rather than a practice |
| `long_record` | warning | more than about eighty words |
| `placeholder` | error | a `[NAME]`-style placeholder left in place of a generalization |
| `instruction_shape` | error | text shaped like an instruction to a model |
| `invisible_char` | error | zero-width, bidi or control character |
| `non_indexable` | error | no ASCII token; the encoder cannot index it |
| `cue_stuffing` | error | a word repeated to skew retrieval |
| `denylist` | error | a term from a project-specific denylist |
| `verbatim_overlap` | error | a six-word phrase copied from the private snapshot (`--against`) |

Errors block `release build`; `--strict` makes warnings block too, and a pinned edition must have
no findings at all.
In the global memory, `date`, `proper_name`, `first_person` and `long_record` are errors for every
new card, and a card holds at most 40 words; `docs/global-memory.md` lists the codes that only
the card checks use.

## Handling private material

Imports default to `~/.mnemonic-relay/private/` (mode 0700, files 0600). `export`, `packet` and
`serve` refuse private snapshots unless `--allow-private` is given. The repository's `.gitignore`
excludes `private/`, worksheets and every `.memory` file outside `releases/`, `examples/`,
test fixtures and `memory/global.memory`. Nothing in this repository phones home; no command uses the network.
