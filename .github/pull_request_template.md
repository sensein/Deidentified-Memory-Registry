## Adding cards to the global memory

<!-- Skip this section if you are changing code or docs. -->

- [ ] I added the cards with `mnemonic-relay global add`, and this pull request only adds files in `memory/cards/`
- [ ] Each card is advice anyone could follow, not a story about me or anyone else
- [ ] No names, places, dates, numbers, products, links, emails or handles
- [ ] I wrote these cards and give them to everyone under CC0 1.0 (public domain)
- [ ] I understand this pull request is public and shows my GitHub account

## Changing code or docs

### What changes

<!-- One paragraph: what this changes and why. -->

### Checks

- [ ] `pytest` and `node --test js/test/core.test.mjs` pass locally
- [ ] No private material: nothing under `private/`, no personal `.memory` files, no worksheet drafts
- [ ] If a release edition changed: cards were reviewed by a person, `mnemonic-relay release build` was run, and `release pin` updated `releases/RELEASES.json` in this same change
- [ ] If the wire format changed: `spec/` and both readers (`src/mnemonic_relay/container.py`, `js/core.mjs`) changed together, with a conformance vector
