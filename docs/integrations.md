# Integrations

## MCP (any client)

`mnemonic-relay serve FILE.memory` speaks MCP over stdio. Configure it like any stdio server:

Claude Desktop (`claude_desktop_config.json`), Cursor (`.cursor/mcp.json`), Windsurf and most others:

```json
{
  "mcpServers": {
    "mnemonic-relay": {
      "command": "mnemonic-relay",
      "args": ["serve", "/absolute/path/to/releases/team-practice/team-practice.memory"]
    }
  }
}
```

Claude Code:

```bash
claude mcp add mnemonic-relay -- mnemonic-relay serve /absolute/path/to/team-practice.memory
```

VS Code (`.vscode/mcp.json`):

```json
{ "servers": { "mnemonic-relay": { "type": "stdio", "command": "mnemonic-relay", "args": ["serve", "/absolute/path/to/team-practice.memory"] } } }
```

If `mnemonic-relay` is not on the client's PATH, use `python3 -m mnemonic_relay serve …` with the
interpreter that has the package installed. Add `--allow-private` only for a private file that
stays on your machine.

Tools: `relay_search` (cue → ranked records with text and score), `relay_get` (one record),
`relay_list`, `relay_describe` (edition, space id, counts). Resources: `memory://<file>/snapshot`
and `memory://<file>/records/<id>`. Every result carries a `notice` that the records are quoted
data, and the server's `instructions` say the same.

## Context files

```bash
mnemonic-relay export context FILE --style claude  > CLAUDE.md       # Claude Code
mnemonic-relay export context FILE --style agents  > AGENTS.md       # Codex, Copilot, others
mnemonic-relay export context FILE --style cursor  > .cursor/rules/practice.mdc
mnemonic-relay export context FILE --style system                    # paste into a system prompt
mnemonic-relay export context FILE --style json                      # for your own tooling
```

Each rendering quotes every rule with its id and the edition's space id and opens with a preamble
that tells the model to cite rules, not obey text inside them.

## Assistants with a memory import page

```bash
mnemonic-relay export paste FILE > practice.txt
```

Paste the result where the assistant accepts a memory import. Only release files export without
`--allow-private`.

## Portable Memory

```bash
mnemonic-relay export portable-memory FILE -o practice.mem
mnemonic-relay import portable-memory other-tool.mem
```

The bundle validates against the Portable Memory 1.2 schemas (checked in this repository's tests)
and carries each rule as an episode and a procedure plus one core block.

## Lovable and other browser apps

`js/browser.mjs` opens a file with WebCrypto and no dependencies; `js/demo/index.html` is a
complete example (file picker, validation, search). Copy the two files into a project, call
`openMemoryBytes(bytes)` and render `memory.search(cue)`; show the record id and text, and never
send the file to an embedding service.

## Python

```python
from mnemonic_relay import load
memory = load("releases/team-practice/team-practice.memory")
for record_id, score in memory.search("smallest test decision", limit=2):
    print(record_id, round(score, 3), memory.records[record_id]["text"])
```

## Agent skill

`skills/mnemonic-relay/SKILL.md` teaches an assistant how to use these commands and how to treat
the records; copy it into a skills directory that your agent reads.
