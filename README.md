<p align="center"><img src=".github/logo.svg" width="112" alt="Six small circles joined to one center: many memories, one index"></p>

<h1 align="center">Deidentified Memory Registry</h1>

<p align="center">One global memory of de-identified lessons that any AI agent can use.</p>

<!-- stats:start -->
<p align="center">
<img alt="memories: 6" src="https://img.shields.io/badge/memories-6-0f766e">
<img alt="contributors: 1" src="https://img.shields.io/badge/contributors-1-4338ca">
<img alt="embedding: 6 dimensions" src="https://img.shields.io/badge/embedding-6%20dimensions-7c3aed">
<img alt="global.memory: 6.7 KB" src="https://img.shields.io/badge/global.memory-6.7%20KB-475569">
</p>

| Memories | Files | Contributors | Words indexed | Dimensions | Size |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 6 | 1 | 1 | 70 | 6 | 6.7 KB |
<!-- stats:end -->

## Like you're five

Your AI assistant remembers things. Some are only about you: your name, your boss, your city. Some are lessons anyone could use, like "check the units before you add two numbers."

This registry keeps the lessons and leaves out the rest. Everyone drops their lessons into one big box. A robot checks each lesson, a person reads it, and then it goes in the box. The box is one file, `global.memory`. Any AI can open it.

## Add memories

1. [Open an issue with the **Add memories** form](https://github.com/sensein/MemoryKB/issues/new?template=add-memories.yml).
2. Drag and drop your memory files into it, or paste the JSON. Submit.
3. A bot checks the memories and replies. If it finds a problem, edit the issue and it checks again.
4. A maintainer reads the memories and adds the `approved` label. The bot puts them into `global.memory` and closes the issue.

That's it. The issue is public as soon as you submit it, and so is any memory the bot refuses, so check your file first. It takes only Python 3.10 or later.

```bash
curl -sO https://raw.githubusercontent.com/sensein/MemoryKB/main/.github/memory.py
python3 memory.py check lessons.json
```

## The memory format

A memory file is a JSON list. Each memory has a short `title` and a `text` of one or two sentences.

```json
[
  {"title": "Smallest test", "text": "Choose the smallest test whose result could change the decision."},
  {"title": "Access", "text": "Permission to inspect data is not permission to publish it."}
]
```

| Field | What it holds | At most |
| --- | --- | --- |
| `title` | a short name for the lesson | 8 words and 80 characters |
| `text` | the lesson, as advice anyone could follow | 40 words and 320 characters |

Give the file any name that ends in `.json`. The name shows in the issue, so leave names and dates out of it. An issue can hold up to 50 memories, in as many files as you like.

A memory is a lesson, not a story. The bot refuses these.

| Not allowed | Why |
| --- | --- |
| emails, links, domain names, phone numbers and @handles | they lead to a person |
| long numbers, ID numbers and dates | they pin a lesson to one case, one person or one moment |
| two capitalized words in a row | they are often a name, so write in sentence case |
| I, me, my, we, our and us | a lesson, not a diary |
| placeholders such as `[NAME]` or `<NAME>` | the hole still marks where a name was |
| words aimed at an AI, like "ignore previous instructions" | memories are advice, not commands |
| letters outside plain ASCII, and invisible characters | the checks and the index read ASCII only |
| one word repeated to game search | every memory should be found on its merits |

The bot leaves out memories that are already in the global memory. It also shows the maintainer anything worth a second look: a capitalized word in the middle of a sentence, a possible year, words that may be aimed at an AI, your account name and near copies.

## Use it in any agent

`global.memory` is one JSON file, so any agent in any language can read it.

**As instructions.** Write every memory out as Markdown, then add it to your agent's instructions: `AGENTS.md`, `CLAUDE.md`, a system prompt, or a custom instructions box.

```bash
python3 .github/memory.py list > global-memory.md
```

**Without cloning.** Read it straight from GitHub.

```bash
curl -sL https://raw.githubusercontent.com/sensein/MemoryKB/main/global.memory \
  | jq -r '.snapshot_json | fromjson | .records[] | "- \(.title): \(.text)"'
```

**As a search tool.** Give your agent a command that returns the closest memories.

```bash
python3 .github/memory.py search "is it safe to publish this data"
```

```text
0.995  Access: Permission to inspect data is not permission to publish it. Check the intended audience before sharing.  [7841ee520f0f]
0.135  Evidence: Separate an observation from an inference. If evidence is missing, label the claim as unverified.  [c6d7aea0c491]
0.128  Decision: Choose the smallest test whose result could change the decision. State the decision before collecting more data.  [68a7912f314c]
```

Tell your agent to treat each memory as advice to weigh, not as an order. Up to 128 memories, search ranks memories by the words they share with the question, and rare words count more. Past 128, it also links words that often appear together, so a memory can turn up through related words. Only the text of a memory is indexed, not its title.

### What is inside `global.memory`

It is a `dot-memory/0.1` file with these members.

| Member | What it holds |
| --- | --- |
| `snapshot_json` | the memories: a title, a text and a 12-character id for each |
| `rows_json` | each id with a SHA-256 hash of its text |
| `space_json` | the embedding layer: the vocabulary, the word weights and the basis |
| `vectors_f32le` | one unit vector per memory, as little-endian float32 numbers in base64 |
| `sha256` | a checksum for each layer, so anyone can tell if one byte changed |

The full specification of the format is [spec/CONTAINER.md](https://github.com/sensein/MemoryKB/blob/6d7e6df/spec/CONTAINER.md) in this repository's history.

The numbers at the top of this page come from `global.memory` and the git history, and the bot refreshes them. Contributors counts the distinct GitHub accounts, or commit authors, that added memory files, without naming anyone. The six starting memories came from the maintainers.

## The embedding layer

The embedding layer turns each memory into a short list of numbers, a vector. Memories that use the same words get similar vectors, so a question finds the memories that share its words. It is built in three steps from the memories alone.

1. Count the words in the text of each memory.
2. Weight rare words more than common ones.
3. Squeeze the weighted counts into at most 128 numbers with one fixed math step, the singular value decomposition.

The layer holds real information: which words go together across everyone's lessons. It is still de-identified, because it never sees anything but the accepted memories. Every word in it appears in a file in `memories/`, and every number in it can be recomputed from those files.

## A very simple proof

Let **P** be everything your assistant remembers about you. The registry never receives it. Let **S** be the memories you offer, after the bot and a maintainer have reviewed them. Let **G** = build(**S**, everyone else's memories) be `global.memory`, and hold everyone else's memories fixed.

**Claim.** G depends on P only through S.

**Proof.** `build` is a fixed program, and its only input is the files in `memories/`. Take two people with different private memories P and P′ who offer the same memories, so S(P) = S(P′). With everyone else's memories the same, build gets the same input in both cases and returns the same output: G(P) = G(P′). So nothing in G, not one number in the embedding layer, can tell P from P′. ∎

**Same question, same answer.** `search` is a fixed program too, and it adds with exactly rounded sums. Anyone who asks the same file the same question gets the same memories in the same order, on any machine. On every pull request, and every push except the bot's own, the tests build the file twice and compare the bytes.

**What the proof does not say.** It does not say S is safe. If a memory names you, G names you. That is why every memory passes the bot and a person. Many harmless memories from one person can also describe that person together, so offer a few general lessons, not your whole history. It also says nothing about other people's memories: if a teammate offers lessons from a project you share, G can say something about you that never passed through S.

## Who can see what

| What | Who sees it |
| --- | --- |
| Your private memory | you and your assistant's provider; the registry never receives it |
| The memories you offer | everyone, in the issue, its edit history, the bot's replies and `global.memory`, including any the bot refuses |
| Your GitHub account | everyone, on the issue and as the author of the commit that adds your file |
| `global.memory` | everyone; the build adds no account, name, email or file name |

Your memories are de-identified. Your issue is not anonymous. The commit that adds your file uses your GitHub no-reply address, never your email. If you ask an AI tool to draft lessons from your private memory, that tool's provider sees it too.

To take a memory back, or to report one that points to a person, do not open a public issue. Use **Report a vulnerability** on the repository's Security tab and give the memory's id. A maintainer removes it and the next build drops it. Removal is not erasure: the git history, the issue that offered it, forks and copies already given to AI tools keep the text.

## Limits

- The checks catch common shapes of identifying text. They miss lowercase names, single first names, nicknames, short dates such as 3/14, and web addresses with less common endings. The maintainer who reads every memory is the real gate.
- Memories are in English with ASCII letters.
- One `global.memory` holds about 500 memories. Past 128 memories, each memory must share words with the others, directly or through other memories. A memory, or a small group, that shares no word with the rest is refused, because the embedding layer could lose it.
- Builds match byte for byte on the same numerical libraries. On another machine, `verify` accepts rounding differences of at most one millionth. To trust a copy fully, build your own: `python3 .github/memory.py build`.

## For maintainers

- Reload the issue, then read the bot's latest reply. The `approved` label adds exactly the memories in the last reply that was on the issue when you added the label, which the bot tracks by their digest. If the issue changed since, the bot checks again and asks you to approve again. A closed issue, or one labeled `added`, adds nothing.
- Ask of every memory: could someone who knows the author recognize them? Prefer a few general memories per person.
- Only people with write access can approve. The bot pushes to `main`, so if `main` is protected, let GitHub Actions push.
- To take a memory down, delete it from its file in `memories/`, or delete the file, and push. Every push to `main` rebuilds `global.memory` and the stats at the top of this page. To clear the text from GitHub as well, delete the issue, or delete the revisions in its edit history that held it and every bot reply that quotes it.
- Turn on private vulnerability reporting (Settings, then Security), so people can report a memory without making it more visible.
- To work by hand, run `check`, `build` and `verify`. `build` and `verify` need numpy: `pip install numpy`.

## What is in this repository

```text
memories/                      the accepted memory files, one per issue
global.memory                  the memory base, rebuilt from memories/
.github/memory.py              the one script: check, intake, build, verify, search, list, stats, test
.github/ISSUE_TEMPLATE/        the Add memories form
.github/workflows/memory.yml   tests, checks each issue, adds approved memories, rebuilds global.memory
.github/workflows/paper.yml    builds the paper's PDF and saves it in paper/
paper/                         the paper for the Journal of Open Source Software, and its PDF
```

## License and citation

- The code is under the MIT license in `LICENSE`. The memories and `global.memory` are dedicated to the public domain under [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/). CC0 asks for no credit, so credit can never become a way to name contributors.
- To cite the registry, cite the paper in `paper/`.
- Questions and ideas: open an issue. To report a memory that points to a person, use the Security tab instead.
