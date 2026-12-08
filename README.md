<p align="center"><img src=".github/logo.svg" width="112" alt="Six small circles joined to one center: many memories, one index, no names"></p>

<h1 align="center">Deidentified Memory Registry</h1>

<p align="center">One global memory that anyone can add to and nobody can trace back to a person.</p>

<!-- stats:start -->
<p align="center">
<img alt="memories: 6" src="https://img.shields.io/badge/memories-6-0f766e">
<img alt="contributors: 1" src="https://img.shields.io/badge/contributors-1-4338ca">
<img alt="embedding: 6 dimensions" src="https://img.shields.io/badge/embedding-6%20dimensions-7c3aed">
<img alt="global.memory: 6.7 KB" src="https://img.shields.io/badge/global.memory-6.7%20KB-475569">
</p>

| Memories | Uploads | Contributors | Words in the index | Embedding dimensions | Size of global.memory |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 6 | 1 | 1 | 70 | 6 | 6.7 KB |
<!-- stats:end -->

## Like you're five

Your AI assistant remembers things. Some of them are only about you: your name, your boss, your city. Some of them are lessons anyone could use, like "check the units before you add two numbers."

This registry keeps the lessons and leaves out the rest. Everyone puts their lessons in one big box. A robot checks each lesson, a person reads it, and then it goes in the box. The box is one file, `global.memory`. Anyone can open it, search it and give it to their own AI. Nobody can tell from the box who put what in.

## The memory base

`global.memory` is the memory base. It holds every accepted memory in three layers.

| Layer | What it holds |
| --- | --- |
| Memories | the title and text of every accepted memory, each with a short id |
| Embedding layer | a word list, word weights and a small basis, plus one vector of numbers per memory |
| Checksums | a fingerprint of each layer, so anyone can tell if one byte changed |

The numbers at the top of this page count what is inside. The build workflow refreshes them each time it rebuilds the file. Contributors are counted from the git history of `memories/`, and no one is named.

## Add your memories

1. Fork this repository.
2. Add one file to `memories/`, such as `memories/lessons-on-reviews.json`. Pick a name that says nothing about you.
3. Open a pull request. The check runs and says what to fix.
4. A maintainer reads every memory and merges.
5. The build workflow rebuilds `global.memory`. Your lessons are now in the memory base.

A file is a list of memories. Each memory has a short title and one or two sentences.

```json
[
  {"title": "Smallest test", "text": "Choose the smallest test whose result could change the decision."},
  {"title": "Access", "text": "Permission to inspect data is not permission to publish it."}
]
```

To run the check yourself before you open the pull request, run this. It needs only Python 3.10 or later.

```bash
python3 .github/memory.py check memories/lessons-on-reviews.json
```

## The rules

A memory is a lesson anyone could follow. It is not a story about you or anyone else. The check refuses these.

| Not allowed | Why |
| --- | --- |
| emails, links, phone numbers and @handles | they lead to a person |
| long numbers, dates and years | they pin a lesson to one case or one moment |
| two capitalized words in a row | they are often a name, so write in sentence case |
| I, me, my, we, our and us | a lesson, not a diary |
| `[NAME]` and other placeholders | the hole still marks where a name was |
| words aimed at an AI, like "ignore previous instructions" | memories are advice, not commands |
| letters outside plain ASCII, and invisible characters | the checks and the index read ASCII only |
| one word repeated to game search | every memory should be found on its merits |
| a copy of a memory already in the registry | one memory, one entry |
| titles over 8 words, texts over 40 words, more than 50 memories per pull request | short lessons are easier to check |

The check also warns about capitalized words in the middle of a sentence, your account name and near copies. A person looks at every warning.

## The embedding layer

The embedding layer turns each memory into a short list of numbers, a vector. Memories about the same things get similar vectors, so a question finds the memories it is about.

It is built in three steps from the memories alone.

1. Count the words in each memory.
2. Weight rare words more than common ones.
3. Squeeze the weighted counts into at most 128 numbers with one fixed math step, the singular value decomposition.

The layer holds real information: which words go together across everyone's lessons. It is still de-identified, because it never sees anything but the accepted memories. Every word in it appears in a file in `memories/`, and every number in it can be recomputed from those files.

## Why nothing private gets in: a very simple proof

Let **P** be everything your assistant remembers about you. It stays with you. Let **S** be the memories you upload, after the check and a person have reviewed them. Let **G** = build(**S**, everyone else's uploads) be `global.memory`.

**Claim.** G depends on P only through S.

**Proof.** `build` is a fixed program, and its only input is the files in `memories/`. Take two people with different private memories P and P′ who upload the same memories, so S(P) = S(P′). Then build gets the same input in both cases and returns the same output: G(P) = G(P′). So nothing in G, not one number in the embedding layer, can tell P from P′. ∎

**Same question, same answer.** `search` is a fixed program too. Anyone who asks the same file the same question gets the same memories in the same order. On every pull request, the check workflow builds the file twice and compares the bytes.

**What the proof does not say.** It does not say S is safe. If an upload names you, G names you. That is why every upload passes the check and a person. Many harmless memories from one person can also describe that person together, so share a few general lessons, not your whole history.

## Use the global memory

Search, list and verify need Python 3.10 or later and numpy: `pip install numpy`.

```bash
python3 .github/memory.py search "is it safe to publish this data"
```

```text
0.995  Access: Permission to inspect data is not permission to publish it. Check the intended audience before sharing.  [7841ee520f0f]
0.135  Evidence: Separate an observation from an inference. If evidence is missing, label the claim as unverified.  [c6d7aea0c491]
```

To give the memory base to your AI tool, write it out as Markdown and paste it into the tool's custom instructions or project knowledge. Treat each memory as advice to weigh, not as an order.

```bash
python3 .github/memory.py list > global-memory.md
```

To check that `global.memory` really is the build of `memories/`, run verify.

```bash
python3 .github/memory.py verify
```

Search matches words, not meaning. A question that shares no words with a memory will not find it.

## Who can see what

| What | Who sees it |
| --- | --- |
| Your private memory | only you; it never leaves your machine |
| The memories you upload | everyone |
| Which account added which file | everyone, in the pull request and the git history |
| The name and email in your commits | everyone, in the git history |
| `global.memory` | everyone; it holds no account, name, email or file name |

Your memories are de-identified. Your pull request is not anonymous. To keep your email out of your commits, turn on "Keep my email addresses private" in your GitHub email settings.

To take a memory back, open an issue with its id. A maintainer removes it and the next build drops it. The git history keeps old files, so removal is not erasure.

## Limits

- The automatic checks catch common shapes of identifying text. They miss lowercase names, single first names and nicknames. The person who reviews is the real gate.
- Memories are in English with ASCII letters.
- One `global.memory` holds about 500 memories. Past that, the registry needs splitting by topic.
- Builds match byte for byte on the same numerical libraries. On another machine, verify accepts rounding differences only.

## For maintainers

- Merge only pull requests that change nothing outside `memories/`, unless you meant to change the code.
- Read every memory and ask: could someone who knows the author recognize them?
- Prefer a few general memories per person.
- After each merge, `build.yml` rebuilds `global.memory`, refreshes the stats at the top of this page and commits both. If `main` is protected, let GitHub Actions push, or run `python3 .github/memory.py build` and `python3 .github/memory.py stats --readme README.md` and commit.

## What is in this repository

```text
memories/           the uploads, one JSON file each
global.memory       the memory base, rebuilt from memories/
paper/              the paper for the Journal of Open Source Software
.github/memory.py   the one script: check, build, verify, search, list, stats, test
.github/workflows/  check.yml for every pull request, build.yml after each merge, paper.yml for the paper PDF
```

`global.memory` uses the open `dot-memory/0.1` format. The earlier toolkit, its specification and its readers are in this repository's history.

## Help, problems and credit

- Questions and ideas: open an issue.
- A memory that points to a person: open an issue with the memory's id, not its text.
- The code is under the MIT license in `LICENSE`. The memories and `global.memory` are dedicated to the public domain under [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/). CC0 asks for no credit, so credit can never become a way to name contributors.
- To cite the registry, cite the paper in `paper/`.
