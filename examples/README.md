# Examples

- `notes.json`: a synthetic `personal-memory/1.0` snapshot of eight fictional research notes with
  two relations. Nothing in it describes a real person or project.
- `research-notes.memory`: the same snapshot packed at rank 6 (`mnemonic-relay pack notes.json research-notes.memory --rank 6`
  reproduces it byte for byte). The test suites of both readers use it as a conformance fixture.

Try it:

```bash
mnemonic-relay search examples/research-notes.memory "camera clock calibration"
node js/node.mjs examples/research-notes.memory "camera clock calibration"
```
