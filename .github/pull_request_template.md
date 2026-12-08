## What changes

<!-- One paragraph: what this changes and why. -->

## Checks

- [ ] `pytest` and `node --test js/test/core.test.mjs` pass locally
- [ ] No private material: nothing under `private/`, no personal `.memory` files, no worksheet drafts
- [ ] If a release edition changed: cards were reviewed by a person, `mnemonic-relay release build` was run, and `release pin` updated `releases/RELEASES.json` in this same change
- [ ] If the wire format changed: `spec/` and both readers (`src/mnemonic_relay/container.py`, `js/core.mjs`) changed together, with a conformance vector
