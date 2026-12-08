# Specification set

Mnemonic Relay is three frozen identifiers and the rules around them:

| identifier | what it names | document |
| --- | --- | --- |
| `dot-memory/0.1` | the container: one UTF-8 JSON object with six members | [CONTAINER.md](CONTAINER.md) |
| `personal-memory/1.0` | the snapshot carried inside the container | [SNAPSHOT.md](SNAPSHOT.md), [schema](../src/mnemonic_relay/schemas/personal-memory-1.0.schema.json) |
| `ascii-count-smoothidf-svd-f32/1` | the encoder whose fitted parameters ship with the file | [ENCODER.md](ENCODER.md) |

Around them:

- [RELEASE-PROFILE.md](RELEASE-PROFILE.md): what a shareable edition must look like and how it is pinned.
- [INTEROP.md](INTEROP.md): the mappings to transfer text, context files, Portable Memory and MCP.
- [CONFORMANCE.md](CONFORMANCE.md): the checklist every reader implements, the error codes, and the vectors in `conformance/`.
- `schemas/portable-memory/`: the Portable Memory JSON Schemas this project writes to, vendored for tests (see `schemas/NOTICE.md`).

## Versioning

The identifier strings are the version. A reader scores a file only when all three identifiers
are ones it knows; an unknown container version or encoder means the snapshot may be recovered
(`unpack --source-only`) but never ranked. A change that alters any byte of a valid file, or the
ranking of any cue, requires a new identifier; the current ones stay frozen and both reference
readers keep accepting them. Reader behavior for *invalid* input may tighten in a minor release
of the software without a new identifier: that is what the errata in CONTAINER.md are.

The name `dot-memory` predates this project's name and is shared with unrelated software. The
identifier is kept because files in the wild carry it; the project is Mnemonic Relay and the file
is a `.memory` file. The software version (`mnemonic_relay.__version__`) is independent of the
format identifiers.
