# The review worksheet

The worksheet is where private records become shareable cards. It is a JSON file with one item
per record:

```json
{
  "source_id": "claude:import:7353dc4a0a7a631c",
  "source_kind": "project",
  "source_text": "Told Jane Smith on 2024-05-01 that we should run the smallest test that could change the decision.",
  "redacted_draft": "Told [NAME] on [DATE] that we should run the smallest test that could change the decision.",
  "redactions": {"NAME": 1, "DATE": 1},
  "decision": "pending",
  "title": "",
  "generalized": "",
  "notes": ""
}
```

For each item:

1. Set `decision` to `keep` or `drop`. Drop anything that is a fact about you rather than a way
   you work: identity, career history, project status, dates, relationships.
2. For `keep`, write a `title` and a `generalized` rule: a practice anyone could follow, with no
   names, places, dates, projects, numbers or anything that points back to you. `redacted_draft`
   shows what a machine could find; it is a starting point, never the answer.
3. If one record holds several practices, add the others under `extra_cards` as
   `[{"title": ..., "generalized": ...}]`; each is checked like the main card.
4. Use `notes` for yourself; it is not compiled. A worksheet can also carry a `proposal` block per
   item written by an assistant; proposals are suggestions, and the decision stays yours: nothing
   compiles until you set `decision` to `keep` yourself.

`mnemonic-relay review compile worksheet.json -o releases/<name>/cards.json` refuses the
worksheet while any decision is pending, a kept item lacks a title or text, a generalization is
identical to the source, shares a five-word phrase with it, keeps a placeholder, or fails the
lint. The compiled cards carry only `title` and `text`.

## Writing a good card

| source (private) | card (shareable) |
| --- | --- |
| "Told Jane on May 1 we should run the smallest test that could change the decision." | "Choose the smallest test whose result could change the decision. State the decision before collecting more data." |
| "Got burned sharing the cohort spreadsheet with the vendor before legal cleared it." | "Permission to inspect data is not permission to publish it. Check the intended audience before sharing." |
| "I always ask Satya to restate what changed at the end of our Friday handoff." | "At handoff, state what changed, what remains open, and which role should act next." |

A card states a practice; it does not tell a story, name a person, or instruct a model.

## After compiling

```bash
mnemonic-relay release new my-practice --title "My working practice"   # once
mnemonic-relay review compile worksheet.json -o releases/my-practice/cards.json
mnemonic-relay lint releases/my-practice/cards.json --against ~/.mnemonic-relay/private/all.json   # optional, needs a snapshot wrapper; see FAQ
mnemonic-relay release build my-practice
mnemonic-relay release pin my-practice
```

Read the built file once more as a stranger would (`mnemonic-relay export context … --style markdown`)
before you pin it. A pinned edition can be retracted but copies cannot be recalled.
