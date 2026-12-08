---
title: 'Deidentified Memory Registry: a global memory built from de-identified lessons'
tags:
  - Python
  - memory
  - de-identification
  - privacy
  - language models
  - embeddings
authors:
  - name: Suliman Sharif
  - name: Satrajit Ghosh
date: 8 December 2026
bibliography: paper.bib
---

# Summary

AI assistants keep memories about their users. A memory may hold a lesson anyone could use, such as checking units before combining measurements, but it sits next to names, dates and personal details inside one provider's account. The Deidentified Memory Registry pools the reusable part of such memories into one global, searchable memory. Contributors add memories by opening an issue and dropping in JSON files of short, general lessons. A bot checks them against rules that refuse common identifiers, first-person stories and text aimed at an AI, and a maintainer reads every memory before approving it. The bot then adds the memories and rebuilds `global.memory`, one file in the open `dot-memory/0.1` format that holds the memories, an embedding layer fitted on them alone, and a checksum for each layer. The README describes the format, and the repository's history holds its full specification. One Python script checks, builds, verifies and searches the registry; only building and verifying need numpy.

# Statement of need

Memory is becoming a core part of AI assistants and agents [@lewis2020retrieval; @park2023generative; @packer2023memgpt], and formats for carrying it between assistants have begun to appear [@portablememory]. These formats move one person's memory between that person's tools. They do not say which part of a memory may be shared with other people, or how a reader can check that nothing else came with it. Sharing raw memories is risky: a few ordinary attributes can single out a person [@sweeney2000simple], and identifiers hide in ordinary wording [@lison2021anonymisation]. People reason mostly from the gist of an experience rather than its verbatim details [@reyna1995fuzzy], and the gist is what is worth sharing. The registry serves researchers who study agent memory and privacy, and teams that want an auditable, shared base of lessons that any assistant can read.

# State of the field

Agent memory systems keep a private store for one agent or user: an index of passages [@lewis2020retrieval], a stream of observations and reflections [@park2023generative], or tiers paged in and out of context [@packer2023memgpt]. Maintained packages such as Letta, formerly MemGPT [@letta], and Mem0 [@chhikara2025mem0] follow the same pattern. De-identification rules such as the HIPAA Safe Harbor list name identifier types to remove [@cfr164514], and tools such as Presidio [@presidio] find and mask them in text, but no tool removes them from free text reliably [@lison2021anonymisation]. Neither line of work offers a public, pooled memory in which every number can be recomputed from text anyone can read. We built a registry rather than extend an agent memory system because those systems store learned embeddings, which can leak the text they encode [@morris2023text] and cannot be recomputed from shared text alone.

# Software design

The repository holds the accepted memory files in `memories/`, the built file `global.memory`, one script, an issue form and a workflow. When an issue is opened or edited, the workflow reads the dropped files, checks them with the script from the default branch, which an issue cannot change, and replies with the result and a digest of the memories. When a maintainer adds the `approved` label, the workflow adds exactly the memories with that digest as one new file, rebuilds `global.memory` and the statistics in the README, and closes the issue. Every push to the default branch rebuilds the file, so the published file returns to the build of `memories/`.

The embedding layer is latent semantic analysis [@deerwester1990indexing], fitted on the text of the memories alone. For $n$ memories, keep at most the 4096 words that appear in the most memories, let $c_{ij}$ count word $j$ in memory $i$, and let $d_j$ be the number of memories that contain word $j$. Then
$$x_{ij} = c_{ij}\left(1 + \ln\frac{1+n}{1+d_j}\right), \qquad X = U\Sigma V^\top, \qquad z_i = \frac{B x_i}{\lVert B x_i \rVert},$$
where the rows of $B$ are the first $k = \min(128, \operatorname{rank} X)$ right singular vectors, each signed so that its entry of largest magnitude is positive. A cue is embedded the same way, and memories are ranked by cosine similarity. A neural embedding would match meaning better, but its numbers depend on training data outside the registry; fitting on the memories alone makes every number a function of public text. Canonical JSON, float32 values and fixed signs make the build a fixed program. Continuous integration builds twice and compares bytes. On another machine, `verify` rebuilds the file and accepts differences of at most one millionth, and a rotation among directions whose singular values tie. Search sums with exact rounding, so a cue returns the same memories from the same file in the same order on any machine.

The design gives one guarantee with a very simple proof. Let $P$ be a contributor's private memory, $S$ the memories they upload, $O$ everyone else's uploads, and $G = \mathrm{build}(S, O)$.

**Proposition.** For any fixed $O$, if $S(P) = S(P')$, then $G(P) = G(P')$.

*Proof.* $\mathrm{build}$ is a fixed program whose only input is the uploads, so $G(P) = \mathrm{build}(S(P), O) = \mathrm{build}(S(P'), O) = G(P')$. $\blacksquare$

So, given $O$, $P \to S \to G$ is a Markov chain, and $I(P;G \mid O) \le I(P;S \mid O)$ by the data-processing inequality [@cover2006elements]: the file, embedding layer included, reveals nothing about a private memory beyond the uploads. The same argument shows that a cue returns the same memories for every reader. The proof does not make $S$ safe. That is the job of the check and the reviewer, and many safe memories from one person can still single that person out together [@sweeney2002k]. Nor does it cover $O$: a teammate who uploads lessons from shared work can reveal something about $P$ that never passed through $S$.

# Research impact statement

The registry is new, so its impact is near-term. It gives research on agent memory and privacy a reproducible public baseline: one file that a short script rebuilds byte for byte on the same numerical libraries, with the build, verification and search claims above covered by a self-test that runs in continuous integration. A first trial on real material shaped the design. From 378 records that one author exported from two assistants, the AI drafting step of an earlier version proposed 308 candidate lessons. After merging near copies and running the automatic checks, 191 remained, yet that version's own final review still rated their combined risk of re-identification high. That is why the registry keeps a person in the loop and asks contributors for a few general lessons rather than a whole history.

# AI usage disclosure

Generative AI was used throughout. Perplexity Computer, an AI agent, built and tested the first prototype and drafted its paper. Claude Code, Anthropic's coding agent, wrote the registry script, the workflows and the README, drafted the candidate lessons in the trial above and ran its review passes, drafted this paper, and checked its references against publisher and project records. The authors set the design and its requirements: one global memory, uploads by issue, de-identification before sharing, an embedding layer fitted only on shared text, and a lightweight repository. The script's behavior is checked by its self-test and by continuous integration. Before submission, the authors will state here how they checked the paper, its references and the trial's lessons. The authors take responsibility for all content.

# Acknowledgements

The authors will list funding sources here before submission.

# References
