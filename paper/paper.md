---
title: "De-identified Memory"
subtitle: "From photographic records to shareable memory states"
author:
  - Suliman Sharif
  - Satrajit Ghosh
date: "Draft for author review, December 2026"
abstract: |
  People now keep memories in several AI assistants, each in its own format and account. Human memory keeps mostly the gist of experience. An assistant's memory is closer to a photographic record: verbatim, dated and full of names. Sharing it shares a life. We describe *de-identified memory*, a way to share what a person learned without sharing what happened to them. We model memory with a few simple objects. A *state* is what is held at one moment. A *memory* is a state together with rules to write and to recall. A *photographic memory* is the special case whose rules keep and return everything, so it is fully described by its state. A de-identified memory is the gist of a photographic state, cleared by its owner and written to a small file that carries its own search index. We prove that when every part of the file is rebuilt from the shared text alone, any two readers, people or programs, recall the same items for the same cue, and the file reveals nothing about the private history beyond what the shared text reveals. Each step rests on research on human memory, from episodic and gist traces to transactive memory in groups. We relate the model to the way medicine turns identifying patient records into shareable diagnostic knowledge under explicit de-identification rules. We release an open-source implementation with readers in Python and JavaScript that agree to six decimal places, a release check that rebuilds every number in a shared file from its shared text, and bridges to assistants' import formats and to the Model Context Protocol. On a first real import of 378 records from two assistants, mechanical redaction touched nearly every record yet left each one recognizable, and 191 drafted rules that each passed every automated check still read, as a set, like one person's work. Both results support keeping the final step a human decision.
bibliography: paper.bib
link-citations: true
reference-section-title: References
lang: en-US
---

# 1. Introduction

Ask an AI assistant what it remembers about you, and the answer is often exact: the names of colleagues, the titles of projects, dates, preferences and opinions, each as it was said. Ask a person what they learned from five years of work, and the answer is different in kind: a handful of rules of thumb, separated from most of the episodes that taught them. Research on human memory describes the difference. People keep a verbatim trace of what happened and a gist trace of what it meant; the verbatim trace fades faster, and judgment relies mostly on the gist [@reyna1995fuzzy]. An assistant keeps the verbatim record, and it does not fade.

The difference matters when memory moves. People increasingly use several assistants, each with its own memory in its own account, and formats for carrying memories between them have begun to appear [@portablememory]. Moving a verbatim memory between one person's own tools is a convenience. Moving it to a colleague, a team of software agents or a public repository is a disclosure: the record describes its owner and everyone who appears in it.

What people usually want to share is not the record but what it taught them: how they weigh evidence, when they stop collecting data, what they will not publish. We call a shareable form of that knowledge a *de-identified memory*. This paper makes three contributions.

1. A simple model, with three equations and one proposition, that separates three ideas often used loosely: a *state*, a *memory* and a *photographic memory*. In it, a de-identified memory is the cleared gist of a photographic record, and a file built from it alone is provably no more revealing than its shared text (Section 3, Figure 1). Each step rests on established research on human memory.
2. A parallel with clinical medicine, which has long turned identifying patient records into shareable diagnostic knowledge under explicit de-identification rules (Section 4).
3. An open-source file format and toolkit, Mnemonic Relay, that carries a de-identified memory with its own search index, lets any reader check that nothing private traveled with it, connects it to the assistants people already use, and pools many people's contributions into one global memory through reviewed pull requests (Section 5).

# 2. Related work

**Memory in AI systems.** Retrieval-augmented generation lets a language model consult an external store of passages when it answers [@lewis2020retrieval]. MemGPT manages tiers of memory for a model much as an operating system manages storage [@packer2023memgpt]. Generative agents record their observations in a memory stream and periodically write higher-level reflections back into it [@park2023generative]. The CoALA framework organizes the memory of language agents into working, episodic, semantic and procedural stores, terms it borrows from cognitive science [@sumers2024cognitive]. For moving memory between tools, Portable Memory defines a vendor-neutral container [@portablememory], and the Model Context Protocol standardizes how tools expose data to models [@mcp2025spec]. These systems describe how one agent stores and uses memory, or how memory is carried. None of them defines which part of a memory may leave its owner, or how a reader can check that nothing else did. That boundary is the subject of this paper.

**De-identification of text.** Removing identity from free text is harder than removing it from a table, because identifying details hide in ordinary wording [@lison2021anonymisation]. Tools for clinical notes combine patterns and dictionaries and still miss some identifiers [@neamatullah2008automated]. Removing explicit identifiers is also not enough. Combinations of ordinary attributes can single out one person [@sweeney2000simple; @narayanan2008robust], and the text behind an embedding can often be recovered from the embedding itself [@morris2023text]. We therefore treat mechanical redaction as an aid to a person, not as de-identification.

# 3. A simple model of memory state

Figure 1 summarizes the model, and the table lists its symbols. The model has three equations and one proposition.

![**Figure 1.** From a photographic memory state to a shared, de-identified memory state. Top: the model of Section 3. Experiences are kept verbatim in the photographic state $P$; the gist step turns many of them into general statements without context; the owner clears some of them for sharing; the file $F$ carries the shared state $S$ with a search index built from $S$ alone, so that every reader recalls the same items. The dashed line is the boundary between what stays with the owner and what can be shared. Bottom: the clinical parallel of Section 4.](figure1.svg){#fig:model width=100%}

| Symbol | Name | Meaning |
|:-------|:-----------|:-------------------------------------------------------------|
| $e_t$ | experience | something that happened at step $t$: a conversation, a note, a decision |
| $m = (c, x)$ | item | content $c$, what is known, and context $x$: who, when and where |
| $M_t$ | state | the set of items held after step $t$ |
| $\mathrm{write}$, $\mathrm{recall}$ | rules | how a state changes, and how it is read |
| $q$ | cue | a question or situation that calls for recall |
| $P_t$ | photographic state | every experience, kept word for word |
| $G$ | gist state | general statements drawn from many experiences |
| $S$ | shared state | the part of $G$ its owner has cleared: the de-identified memory |
| $F$ | file | $S$ with its search index, ready to share |
| $k(m)$ | crowd size | how many people could plausibly have written $m$ |

## 3.1 State and memory

A memory state $M_t$ is everything held at one moment: a set of items $m = (c, x)$. Each item has content $c$, what is known, and context $x$, when and where it was learned and who was involved. The split follows Tulving's distinction between episodic memory, which stores personally experienced events in their time and place, and semantic memory, which holds organized knowledge of words, concepts and rules without that context [@tulving1972episodic]. In this notation, an episodic item has a full context and a semantic item has an empty one.

A state can be physical or written. In the brain it is an engram, the lasting change that stores a memory [@josselyn2020memory]. In network models, stored memories are stable states that the network settles into [@hopfield1982neural]. In an AI assistant, the state is a list of text records. The model applies at each level; this paper is concerned only with the last.

A state alone is a snapshot. A memory is a state together with two rules, one that changes the state and one that reads it:

$$
M_{t+1} = \mathrm{write}(M_t,\, e_t), \qquad \mathrm{recall}(M_t,\, q) = \text{the items of } M_t \text{ most similar to } q \qquad\qquad (1)
$$

This is the distinction that Atkinson and Shiffrin drew between the stores of memory and the control processes that operate on them [@atkinson1968human], and the one that frameworks for language agents use today [@sumers2024cognitive]. Recall depends on the cue $q$: a cue helps only to the extent that it matches the way the item was stored [@tulving1973encoding]. In human memory, neither rule makes a copy. Writing selects and compresses, and recall reconstructs, so a remembered event can change each time it is recalled [@bartlett1932remembering; @schacter1999seven].

## 3.2 Photographic memory

Photographic memory is the special case of (1) in which writing loses nothing and recall returns exact copies. Each experience is stored whole, with its full context:

$$
P_t = P_{t-1} \cup \{e_t\} = \{e_1, e_2, \dots, e_t\} \qquad\qquad (2)
$$

Because its rules only append and copy, photographic memory is the one kind of memory that is fully described by its state: to know $P_t$ is to know everything it can recall. Every other memory is more than its state, because its rules transform what they store. $P$ is the most useful state for answering "what happened?" and also the most identifying, since each item records one person's life at one time and place.

People do not have this kind of memory. Eidetic imagery is rare: it is found in only a small percentage of children and is virtually absent in adults [@haber1979twenty]. Recognition can be remarkably detailed: after viewing about 2,500 objects over several hours, people still picked a studied object over the same object in a different state or pose 87% of the time [@brady2008visual]. But recognizing a picture when it is shown is not the same as reproducing it. A few people with highly superior autobiographical memory recall the dates and events of their own lives with unusual accuracy [@parker2006case], yet they are not protected from false memories: they were as susceptible as other people in two tests and more susceptible in a third [@patihis2013false].

AI assistants are different. Their memories are text records that can be kept word for word, with names and dates. An assistant's memory is much closer to $P$ than any person's is, and that is why it needs de-identification before it travels.

## 3.3 Gist and de-identified memory

Alongside fading verbatim traces, people keep gist traces of meaning [@reyna1995fuzzy]. Over time, many episodic memories are transformed into more schematic versions that keep the point and lose the particulars [@winocur2011memory]. This fits a brain in which the hippocampus records each episode quickly while the neocortex extracts shared structure slowly, across many episodes [@mcclelland1995why].

We call this step $\mathrm{gist}$. It is many-to-one: several experiences $(c_1, x_1), \dots, (c_j, x_j)$ yield one general statement $(g, \varnothing)$ whose context is empty. "We changed the plan after the second cohort failed in March" is an episode, and it points to the people involved. "Change the plan when the first result contradicts it" is gist, and it points to no one. Generative agents perform a machine version of this step when they turn a stream of observations into reflections [@park2023generative]. The owner then decides which gist to share, and in what words; we call that decision $\mathrm{clear}$. Finally, $\mathrm{build}$ writes the shared statements to a file with a search index computed from them alone. The whole transformation is one line:

$$
S = \mathrm{clear}\bigl(\mathrm{gist}(P_t)\bigr), \qquad F = \mathrm{build}(S) \qquad\qquad (3)
$$

A **de-identified memory** is $S$: what a person learned, in words they chose, without context that points to them or to anyone else. The function $\mathrm{clear}$ is a person's decision, not a program. Software can help with $\mathrm{gist}$ and can check $\mathrm{clear}$ (Section 5), but in this design it performs neither.

## 3.4 Sharing across people

A reader recalls from $F$ by applying (1) to the shared items, with the file's own index as the similarity. We call a memory *interoperable* when the same file gives the same answer to the same cue, whichever person or program reads it. When a second person $B$ loads the file of person $A$, the state of $B$ gains the items of $A$, each labeled with its source, so that $B$ knows both what is known and who it came from.

Three lines of research support treating such a file as memory. An external store that is reliably available and trusted can play the role of memory for its user, as a notebook does for Otto in the example of Clark and Chalmers [@clark1998extended]. When people expect to be able to look information up later, they remember less of the information itself and more about where to find it [@sparrow2011google]. And groups develop transactive memory: a shared system in which members rely on one another for different knowledge and keep track of who knows what [@wegner1987transactive]. The source label is the "who" and the item is the "what". Nothing about the life of $A$ comes with it.

## 3.5 What the model guarantees

The software's job is to make (3) hold in a way any reader can check. Proposition 1 states what follows when it does.

**Proposition 1.** Suppose a reader accepts a file $F$ only when rebuilding it from the shared state it contains gives the same file, that is, $F = \mathrm{build}(S_F)$, where $S_F$ is the shared items in $F$ together with the metadata and parameters recorded with them, such as the rank $r$ of the index. Then:

**(a) Same file, same answer.** Any two readers that compute $\mathrm{recall}$ as specified return the same items from $F$ for every cue $q$.

**(b) Nothing beyond the shared state.** Two private histories $P$ and $P'$ that yield the same shared state $S$ yield the same file. If $P$ is treated as a random variable, $P \to S \to F$ is a Markov chain, and therefore $I(P; F) \le I(P; S)$, where $I$ denotes mutual information.

*Proof.* **(a)** A reader computes $\mathrm{recall}(F, q)$ by scoring each shared item against the cue with the file's index and ranking the scores, breaking exact ties in a fixed order. Everything this needs is stored in $F$: the vocabulary, word weights and basis that define the index, and the vectors of the shared items. So $\mathrm{recall}(F, q)$ is a function of $F$ and $q$ alone, and two readers that compute the same function return the same items.

**(b)** The reader accepts $F$ only if $F = \mathrm{build}(S_F)$, and $\mathrm{build}$ is a deterministic procedure, so $F$ is a function of the shared state. If $P$ and $P'$ yield the same $S$, then $F = \mathrm{build}(S) = F'$. Because $F$ depends on $P$ only through $S$, the variables $P$ and $F$ are conditionally independent given $S$, which is the definition of the Markov chain $P \to S \to F$. The data-processing inequality [@cover2006elements, sec. 2.8] then gives $I(P; F) \le I(P; S)$. $\blacksquare$

In plain words: whatever the file reveals about the private history, the shared text already revealed. The software cannot make the file leak more than the person chose to write, and it cannot make that writing safe.

Three remarks bound the result. First, readers use floating-point arithmetic, so two readers could rank two items differently only when their scores differ by less than the rounding error; the conformance tests check that this does not happen for the published cues. Second, a general-purpose reader checks the vocabulary, the word weights and every stored vector, but it does not recompute the basis of the index, because singular value decompositions differ between numerical libraries in sign and in the choice of directions when singular values are equal; it also accepts stored vectors within $10^{-4}$ of their recomputed values. A writer could therefore hide a small amount of information in the basis or in low-order digits. Part (b) holds exactly when the file is rebuilt with the reference implementation and compared byte for byte, which is what the release check does, and only in part for a file checked by a general-purpose reader alone. Third, the proposition concerns the contents of the file, not who distributes it, when, or to whom.

## 3.6 What remains: the shared text

Proposition 1 moves all of the remaining risk into $S$. For an item $m$, let $k(m)$ be the number of people who could plausibly have written it, and let $k(S)$ be the number who could have written every item in $S$. An item taken from $P$ usually has $k = 1$; a good gist item has a large $k$. Anyone who could have written all of $S$ could have written each of its items, so $k(S) \le \min_{m \in S} k(m)$. A shared state is never safer than its least safe item, and it can be much less safe. This is k-anonymity [@sweeney2002k] applied to memories. Small combinations of ordinary facts can single out one person: 5-digit ZIP code, sex and date of birth together made an estimated 87% of the United States population unique in 1990 census data [@sweeney2000simple], and a few movie ratings with approximate dates were enough to pick out most subscribers' records in a large released dataset [@narayanan2008robust]. The review step therefore asks the owner to judge $k$ for the file as a whole, not only line by line.

Proposition 1 also explains why the index must be fitted on $S$ alone. If the index were fitted on $P$, the file would carry the private vocabulary and its weights, and $F$ would no longer be a function of $S$. Embeddings are not a safe substitute for text either: the text behind an embedding can often be recovered from the embedding itself [@morris2023text].

**In short.** A *state* is what is held. A *memory* is a state with rules to write and recall. A *photographic memory* is a memory whose rules keep and return everything, so it is nothing more than its state. A *de-identified memory* is a small shared state, cleared by its owner, with its recall rule attached, so that every reader recalls alike and learns nothing more than the shared text says.

# 4. From photographic memory to diagnosis

Medicine has long carried out the transformation in (3) on patient data. Its vocabulary helps explain the design, and the parallel, shown in the bottom row of Figure 1, suggests where the design could be useful beyond one person's team.

**Diagnosis is recall with a cue.** Clinicians at every level of experience often recognize a diagnosis by its similarity to cases they have seen before [@norman2007non]. Their knowledge is organized as illness scripts: generalized expectations about how a disease presents and develops, built up from many patients [@schmidt1990cognitive; @charlin2007scripts]. In the notation of Section 3, a diagnosis is $\mathrm{recall}(G, q)$ from (1), with the patient's presentation as the cue $q$ and the clinician's gist state as $G$. It does not require the photographic state $P$ of every past patient. Case-based reasoning systems implement the same cycle explicitly: retrieve similar past cases, reuse their solutions, then revise and retain the result [@aamodt1994case].

**Expert decisions rely on gist.** Fuzzy-trace theory predicts that people rely more on gist, and less on verbatim detail, as they gain expertise [@reyna2008theory]. In judgments of cardiac risk, physicians with more domain knowledge told risk levels apart better while using less of the information they were given [@reyna2006physician]. Lloyd and Reyna relate this clinical gist to medical education [@lloyd2009clinical]. A state that keeps gist and drops verbatim detail can therefore keep much of what matters for a decision.

**Decision rules are gist made explicit.** The Ottawa ankle rules were derived from a prospective study of 750 adults with acute blunt ankle injuries in two emergency departments [@stiell1992study]. The published rule is a few criteria. It carries the decision, and it identifies no patient. That is (3) in practice: $S = \mathrm{clear}(\mathrm{gist}(P))$, published as a guideline that every clinic reads the same way.

**Clearance has a legal form for health data.** Under the HIPAA Privacy Rule, health information is de-identified either by removing eighteen kinds of identifiers with no actual knowledge that what remains could identify the person, the Safe Harbor method, or by an expert's determination that the risk of re-identification is very small [@cfr164514; @hhs2012guidance]. In our design, the redaction pass plays the part of an automated Safe Harbor tool, and the owner's review plays the part of expert determination.

This is a parallel, not a clinical result. No clinical data were used, the software has not been evaluated against either HIPAA method, and we make no compliance claim. What the parallel offers is a tested vocabulary for the same idea: the gist of many cases can travel, and the cases themselves should not. A clinic could, for example, share how its reviewers weigh an imaging finding as a few rules, without sharing a single case. Uses like this would need their own evaluation.

# 5. Implementation: Mnemonic Relay

## 5.1 From private import to release

The software implements (2) and (3) in four steps. Every output is marked private until the last step.

1. **Import** reads an assistant's export (pasted text, a Markdown memory directory or a Portable Memory bundle) into one snapshot format, with every record marked private. This is $P$.
2. **Redact** replaces identifier shapes that a pattern can find, such as emails, web addresses, dates, amounts and capitalized name pairs, with typed placeholders. The result is still private. Redaction helps a reviewer read faster; it is not $\mathrm{clear}$.
3. **Review** produces a worksheet in which the owner keeps or drops each record and, for each kept record, writes a general rule in their own words. This is $\mathrm{gist}$ and $\mathrm{clear}$, done by a person. The software refuses a rule that copies its source, shares a run of five words with it, keeps a placeholder or contains an identifier shape.
4. **Release** computes $F = \mathrm{build}(S)$ from the reviewed rules alone, and a registry pins the file's hash.

The same format also holds a private state for its owner's own use. A reader refuses to serve a file marked private unless it is explicitly told to, so a person can search their whole imported memory locally without that memory leaving their machine.

## 5.2 The search index

The index is a small latent semantic index [@deerwester1990indexing], fitted on the shared texts only. It counts the words of each shared item, weights each word $j$ by $w_j = 1 + \ln\bigl((1 + N)/(1 + d_j)\bigr)$, where $N$ is the number of shared items and $d_j$ the number that contain the word, so that rare words count more than common ones [@salton1988term], and keeps the $r$ strongest directions of the weighted counts, found by singular value decomposition. A text's vector is its weighted word counts projected onto those directions and scaled to unit length, and the similarity in (1) is the cosine of two vectors. The specification gives every step exactly, including the tokenizer, the sign convention of each direction and the tie-breaking order, so that $\mathrm{build}$ run with the reference implementation is deterministic, as Proposition 1 requires. Independent implementations agree on everything except the basis, which the format therefore ships rather than asks readers to recompute.

Latent semantic analysis was itself proposed as a model of how people acquire the meaning of words [@landauer1997solution]. For this format it has three practical advantages: the index is small enough to ship inside the file, it needs no model download or network connection, and the reference implementation recomputes every number in it from the shipped text, which is what makes the rebuild check of Proposition 1 possible.

## 5.3 What a reader checks

A reader accepts a file only if five checks pass.

| Check | Test | What it rules out |
|:---------|:----------------------------------|:-----------------------|
| Integrity | every part matches its stored SHA-256 hash | damaged or altered bytes |
| Binding | every vector belongs to a shipped text, matched by hash | hidden or swapped rows |
| Replay | each stored vector equals the index applied to its text, within $10^{-4}$ | vectors that carry extra information |
| Closed fit | refitting on the shipped texts gives the same vocabulary, and weights within $10^{-6}$ | an index trained on private text |
| Pin | the file's hash is listed as published in the release registry, and a byte-for-byte rebuild from its reviewed rules matches it | files that skipped review, and the hidden bits of Proposition 1 |

Proposition 1 rests on these checks. The byte-for-byte rebuild in the pin check establishes $F = \mathrm{build}(S_F)$ in full; replay and closed fit establish it for any reader except for the basis of the index, which readers do not recompute. None of these checks is a privacy guarantee. Together they show that the file contains its stated text and nothing hidden. Whether that text should have been shared is the owner's decision, $\mathrm{clear}$.

## 5.4 Interoperability and use by others

The snapshot is a hub, and bridges connect it to the formats assistants already use. A release can leave as pasted text for an assistant's memory import; as context files for coding assistants such as Claude Code, Codex and Cursor; as a Portable Memory bundle that validates against that format's schemas [@portablememory]; or through a Model Context Protocol server [@mcp2025spec] that any compatible agent can query. The server labels every result as quoted data, with its identifier and edition, so that an answer can cite the rule it relied on. Agents in one team can query the same file with their own cues and cite the same edition: in the published example, a planner's cue "smallest test decision" retrieves the rule "Choose the smallest test whose result could change the decision", while a reviewer's cue "observation inference unverified" retrieves the rule "Separate an observation from an inference".

Independent readers in Python and JavaScript open the same bytes and agree in practice, as Proposition 1(a) predicts: they return the same top item for every test cue, with scores equal to six decimal places. Each bridge adds a way to read a released file; none adds a path from private to public.

## 5.5 One global memory

Section 3.4 describes one person's file read by another. The model extends to many contributors. Let $S_1, \dots, S_n$ be the shared states of $n$ people. Their union $S = S_1 \cup \dots \cup S_n$ is again a shared state: each of its items was generalized and cleared by its owner, and none carries context. The repository keeps this union as a pool of cards, one file per item, and builds one global file $F = \mathrm{build}(S)$ from the pool alone. Proposition 1 applies unchanged. Every reader recalls the same items from $F$, and $F$ depends on each person's photographic state $P_i$ only through $S_i$.

People add cards through pull requests. An automated check refuses identifier shapes, first-person and dated wording, copies of cards already in the pool, and changes to existing cards, and a maintainer then reads each new card. A contribution therefore passes the same two gates as a personal release: a mechanical pass and a human decision. Each card is named by a fingerprint of its words, and the global file records no author, date or grouping, so the file does not say which items came from whom. The pull request does: it is public and shows the contributor's account. A contribution is de-identified, not anonymous. In the terms of Section 3.6, pooling leaves the crowd size $k(m)$ of every item unchanged. What it removes is the grouping that would let a reader combine one person's items into a distinctive set, and it removes that grouping only from the file, not from the repository's history.

# 6. Verification and limits

The published example edition reproduces byte for byte from its six reviewed rules, and its hash has not changed since the first draft of this work. The global memory rebuilds byte for byte from its cards. Seventy-five automated tests cover the file format and each reader check with its failure case, the release gate, the card checks of the global memory, the import and export bridges, the review refusals, the command line and the server, and a reference MCP client drives the server end to end. These tests show that files are exchanged intact and checked consistently. They do not show that people or agents decide better with a de-identified memory. Two experiments would. The first would compare teams given no rules, plain-text rules or the indexed file, scored by blinded reviewers. The second would measure the review step itself: how often owners keep, drop and rewrite imported records, and how often the overlap check fires.

The design has limits. Gist loses information: a reader can trace an answer to a released rule, but not to the experience behind it. The crowd size $k$ of Section 3.6 is judged by a person, not measured. A distinctive combination of rules, or the identity of whoever distributes the file, can still suggest an author. A file once shared cannot be recalled. The tokenizer reads only ASCII letters and digits, so the index is not yet suitable for other writing systems.

# 7. First use on real material

After the methods above were in place, the first author's own memory packages were imported: the knowledge pages and memory records exported by Perplexity Computer, and the project memory package exported by Lovable. The table reports the pipeline's measurements. The records themselves stay on the author's machine.

| Step | Count |
|:---------------------------------------------------|:--------------------|
| records imported (Perplexity pages and records; Lovable project summaries) | 378 (363; 15) |
| records that are facts about people, organizations, places or events, set aside before drafting | 64 |
| records sent to drafting | 314 |
| lint findings on the raw import (dates, capitalized names, length, instruction-shaped text, web addresses, numbers, emails) | 1,243 across 307 records |
| redaction placeholders inserted by the mechanical pass | 2,418 (names 1,489; dates 598; amounts 184; web addresses 66; numbers 38; emails 37) |

Two observations follow. First, the raw material is mostly biography. Identities, roles, projects, counterparts and events make up most records, and only a minority describe how the person works. Finding that minority is the gist step of (3). Second, mechanical redaction touched nearly every record and still left each one recognizable as a story. That is the empirical case for keeping $\mathrm{clear}$ a human decision.

The proposal step came next. An assistant read the 314 remaining records, suggested which to keep and drafted candidate rules for the kept ones. A second pass compared each rule with its source record, looking for identifying detail and for claims the source does not support. A final pass merged duplicates and read the whole set for risks that no single rule shows. Each step only proposes: every record's decision stays with the owner.

| Proposal step | Count |
|:---------------------------------------------------|:--------------------|
| records suggested for keeping; for dropping | 138; 176 |
| candidate rules drafted | 308 |
| rules passed by the second pass (unchanged; rewritten); rejected | 305 (290; 15); 3 |
| distinct rules after merging duplicates | 204 |
| distinct rules that pass the mechanical checks, including the stricter checks of the global memory | 191 |
| rules that failed them (a five-word phrase copied from a private record; text shaped like an instruction) | 13 (12; 1) |

The final pass rated the risk from combination as high. No rule names anyone, yet the set as a whole reads like one person's work portfolio, and the pass flagged 30 rules that contribute most to that impression. This is the bound $k(S) \le \min_{m \in S} k(m)$ of Section 3.6 observed directly: each item can be safe while the set is not. It is also why a contribution to the global memory should be a few general rules rather than a whole set, since a pull request links the rules it adds to one account. The owner's decisions will be reported in the next revision.

# 8. Conclusion

A person's memory has two parts that travel differently. The record of what happened identifies them and the people around them. What they learned can be stated so that it identifies no one. The model in Section 3 names the step between the two, $S = \mathrm{clear}(\mathrm{gist}(P))$, and Proposition 1 shows that a file built from $S$ alone is a function of $S$: every reader recalls the same items from it, and it reveals nothing about the private history that the shared text does not. The open questions are empirical: how much of a working practice survives the step, and whether people and agents who share it decide better.

**Software availability.** Source code, specifications and the example edition are at <https://github.com/sensein/Deidentified-Memory-Registry>. The code is released under the MIT License and the example memory file under CC0.

**AI disclosure.** Perplexity Computer assisted in drafting, coding and testing the first version. Claude Code assisted in restructuring the software and revising this draft, and its references were checked against publisher and index records. This is a draft for author review and has not been submitted.
