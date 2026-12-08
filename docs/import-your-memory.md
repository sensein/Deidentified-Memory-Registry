# Import your memory

Mnemonic Relay cannot read your assistants' memory for you: each assistant stores it behind its
own account. You export it, the importer turns it into a private snapshot, and from there the
review pipeline decides what becomes shareable.

## 1. Export

Paste this prompt into the assistant whose memory you want (it is the same prompt that
Claude's import page gives for other assistants):

```
Export all of my stored memories and any context you've learned about me from past conversations. Preserve my words verbatim where possible, especially for instructions and preferences.

## Categories (output in this order):

1. **Instructions**: Rules I've explicitly asked you to follow going forward — tone, format, style, "always do X", "never do Y", and corrections to your behavior. Only include rules from stored memories, not from conversations.

2. **Identity**: Name, age, location, education, family, relationships, languages, and personal interests.

3. **Career**: Current and past roles, companies, and general skill areas.

4. **Projects**: Projects I meaningfully built or committed to. Ideally ONE entry per project. Include what it does, current status, and any key decisions. Use the project name or a short descriptor as the first words of the entry.

5. **Preferences**: Opinions, tastes, and working-style preferences that apply broadly.

## Format:

Use section headers for each category. Within each category, list one entry per line, sorted by oldest date first. Format each line as:

[YYYY-MM-DD] - Entry content here.

If no date is known, use [unknown] instead.

## Output:
- Wrap the entire export in a single code block for easy copying.
- After the code block, state whether this is the complete set or if more remain.
```

Save the reply to a text file. If the assistant says more remain, ask it to continue and append.

Per source:

- **Claude (claude.ai)**: run the prompt in a chat, or use the memory export option in Settings
  when your plan shows one. Claude Code's auto-memory is a directory of Markdown files
  (`MEMORY.md` plus topic files under `~/.claude/projects/…/memory/`); import it with
  `import claude-files DIR`.
- **ChatGPT**: run the prompt in a chat (Settings → Personalization → Memory shows the stored
  items if you want to compare).
- **Gemini**: run the prompt; its "saved info" page lists the same items.
- **Perplexity**: run the prompt in a thread; its memory settings page lists stored items.
- **Lovable**: Lovable keeps project knowledge rather than personal memory. Copy the knowledge
  text into a file; the importer reads unmarked text as paragraphs (one record each).
- **Knowledge and record packages** (Perplexity Computer's memory export, Lovable's project memory
  package, any folder of Markdown pages): `import markdown DIR`. Pages under `knowledge/<kind>/` and
  `records/<kind>/` get their kind from the folder or the dotted file name, `projects/<name>/SUMMARY.md`
  becomes a project record, large compiled files are split into one record per `##` section, and
  source trees (`source/`, `src/`, `node_modules/`) are skipped. Use `--skip FILE` for a compiled
  index that duplicates the pages (`--skip CLAUDE.md`) and `--exclude DIR` for other folders.
- **Portable Memory**: `import portable-memory DIR.mem` reads a `.mem` bundle directly.

## 2. Import

```bash
mnemonic-relay import paste claude-export.txt --source claude
mnemonic-relay import paste perplexity-export.txt --source perplexity
mnemonic-relay import paste lovable-knowledge.txt --source lovable
mnemonic-relay import claude-files ~/.claude/projects/<project>/memory --source claude-code
mnemonic-relay import markdown perplexity-memory/ --source perplexity --skip CLAUDE.md
mnemonic-relay import markdown lovable-memory-package/ --source lovable
mnemonic-relay merge ~/.mnemonic-relay/private/*.json -o ~/.mnemonic-relay/private/all.json
```

Every imported record is `visibility: private`, `review: imported`, keeps the source line, section
and date as `evidence`, and gets an id derived from its text so repeated imports collapse to one
record. Snapshots land in `~/.mnemonic-relay/private/` (mode 0700) unless you pass `-o`.

## 3. Use it privately

```bash
mnemonic-relay pack ~/.mnemonic-relay/private/all.json ~/.mnemonic-relay/private/all.memory --rank auto
mnemonic-relay search ~/.mnemonic-relay/private/all.memory "how do I like meeting notes"
mnemonic-relay serve ~/.mnemonic-relay/private/all.memory --allow-private     # local MCP server
```

The packed file is as sensitive as its text. Keep it on your machine.

## 4. Decide what can leave

```bash
mnemonic-relay redact ~/.mnemonic-relay/private/all.json -o ~/.mnemonic-relay/private/all-redacted.json
mnemonic-relay review draft ~/.mnemonic-relay/private/all.json -o ~/.mnemonic-relay/private/worksheet.json
```

Then follow `docs/review.md`: decide keep or drop for each item, write each kept item as a rule
in your own words, compile the worksheet into `cards.json`, build and pin a release. Only that
release is shareable.
