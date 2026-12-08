# Mnemonic Relay: Sharing the Decision, Not the Diary

## De-identified memory for teams of AI assistants

Solomon Sharif and Satyajit Ghosh

### Abstract

People now keep memories in several AI assistants at once, and each assistant keeps them in its own account. The memories that matter for collaboration are rarely the episodes themselves but the practices learned from them: how a person weighs evidence, when they stop collecting data, what they refuse to share. We describe a de-identified memory: a small file that carries such practices, as generalized rules a person wrote and cleared, together with a self-contained index that lets any reader retrieve the right rule for a cue without a model, a network, or the private history behind the rules. We give the memory as a state with explicit transitions from private import to shareable release, define the integrity predicates a reader checks (checksums, text-to-vector binding, replay, closed fit, pinning), and show why none of the mechanical steps, including embedding and pattern-based redaction, is itself de-identification. Two independent readers, in Python and JavaScript, agree on the published edition to six decimal places; the file reproduces byte for byte from its reviewed inputs. We relate the design to the psychology of recall and to the de-identification standards used for clinical data, and we state what remains to be measured.

### 1. Introduction

What does it mean to remember a picture? In his 1979 review, Haber described children who could still inspect an image after it was removed; such eidetic reports were uncommon even in children [1]. A different experiment showed what ordinary visual memory can do: after viewing 2,500 objects, participants chose the previously seen state or pose over an alternative 87% of the time [2]. Recognizing the right picture when cued is not the same as reproducing it from memory. Nor is the mind’s eye universal: people with aphantasia report little or no voluntary imagery [3]. In the clinic, a vivid image can matter for another reason. Intrusive visual memories occur in post-traumatic stress disorder and other conditions; their presence alone does not establish a diagnosis [4].

The useful analogy for software is therefore not a photographic archive. It is the distinction between preserving enough detail to recognize what matters and retaining an entire episode. Psychology distinguishes encoding, retention, and retrieval [5]. Mnemonic Relay implements those operations for text, not neurons: a person’s way of weighing evidence can travel without the episode in which they learned it. The software stores no photographs, patient data, or model of a brain.

### 2. Statement of need

A research planner needs to know what would change a decision. A reviewer needs to know whether a conclusion was observed or inferred. Neither needs to know who attended the meeting. Sending both assistants a transcript would disclose the people and circumstances; sending a short summary without the retrieval method leaves each tool to find the rule differently. Our contribution is a small, inspectable file that shares the rule and the means to retrieve it.

The need has grown since the first draft of this paper. A person who uses Claude, ChatGPT, Gemini, Perplexity and a development tool such as Lovable or Claude Code has five memories, each in a format and account of its own. Each vendor now offers an export, typically as text, and some offer an import of another vendor’s export. A vendor-neutral container, Portable Memory [6], has appeared for the memories themselves. What none of these provides is a boundary: a stated, checkable point at which private episodes stop and shareable practice begins. The design below is that boundary made explicit.

### 3. Memory as a state

Let $H$ be a person’s private history as it arrives from their assistants: a set of records $h = (\mathrm{id}, \mathrm{kind}, t, e)$ with text $t$ and evidence $e$ (source, line, date). Three operators act on it.

**Import** $I$ maps each vendor export to records in one schema, `personal-memory/1.0`, with visibility *private* and review state *imported*. $I$ is lossless in text and keeps $e$; it collapses repeated entries by a digest of their text so that repeated exports converge.

**Redaction** $R$ replaces the identifying shapes a pattern can find (addresses, dates, numbers, handles, capitalized name pairs) by typed placeholders. $R(H)$ is still private. We include $R$ because it speeds review, and we name it separately because a reader might otherwise mistake it for the next operator.

**Generalization** $A$ is the human editorial choice of reusable practices. The release set is $D = A(H) = \{(u_i, t_i)\}$, where $u_i$ is a new local identifier and $t_i$ is newly worded guidance. $A$ is not an automated anonymizer. The software constrains it mechanically: a card is refused if it equals its source, shares a five-word phrase with it, keeps a placeholder, or matches an identifier shape; and a card is accepted only when a person has marked the source record *keep* and written the text.

The memory state is then the tuple $M = (S, \rho, \Theta, Z)$, where $S$ is the snapshot (records, relations, visibility), $\rho = [(u_i, \mathrm{sha256}(t_i))]$ binds each indexed record to its exact text, $\Theta$ is the fitted encoder, and $Z$ is the matrix of normalized record vectors. The published state is $M_D$, computed from $D$ alone; the private state $M_H$ exists only on the owner’s machine. The transition $M_H \to M_D$ is $A$ followed by a fresh fit; no operator maps a private record to a public one without passing through $A$.

### 4. How the same memory reaches different roles

The writer fits a latent semantic index [7] on $D$ alone. Let $c_j(t)$ count occurrences of term $j$ in text $t$, $d_j$ count cards containing $j$, and $N$ be the number of cards. Let $V_k$ contain the first $k$ right singular vectors of the weighted card matrix. The following equations describe the software, not representations in a brain:

$$
x_j(t) = c_j(t)\,\bigl[1 + \log\tfrac{N+1}{d_j+1}\bigr], \qquad z(t) = \frac{x(t)\,V_k}{\lVert x(t)\,V_k \rVert_2}.
$$

$$
i_a^{*} = \arg\max_i\; z(q_a)\, z(t_i)^{\top}, \qquad P_a = \bigl(u_{i_a^*},\, t_{i_a^*},\, h\bigr).
$$

Each role $a$ supplies its own cue $q_a$. It receives a packet $P_a$ containing the winning card’s identifier, exact text, and encoder fingerprint $h = \mathrm{sha256}(\Theta)$. A zero projection yields no match; scores at or below $10^{-6}$ are float noise and are dropped; exact ties use the local identifier. The file ships its vocabulary, weights, basis, and normalized rows, so the receiving system need not train a model. A planner asking “smallest test decision” retrieves the decision rule; a reviewer asking “observation inference unverified” retrieves the evidence rule; a steward asking “permission publish audience” retrieves the access rule. One team can thus divide the work while citing the same edition of the same memory.

### 5. What a reader can verify

A reader accepts $M$ only if five predicates hold.

$$
\begin{aligned}
&\text{(integrity)}\quad &&\mathrm{sha256}(m) = \sigma_m \;\; \text{for each member } m;\\
&\text{(binding)}\quad &&\rho = [(u_i, \mathrm{sha256}(t_i))]_{i : t_i \text{ has a token}};\\
&\text{(replay)}\quad &&\lVert z_i - z(t_i;\Theta) \rVert_\infty \le 10^{-4} \;\; \forall i;\\
&\text{(closed fit)}\quad &&\mathrm{vocab}(\Theta) = \mathrm{vocab}(\{t_i\}),\;\; \lVert \mathrm{idf}(\Theta) - \mathrm{idf}(\{t_i\}) \rVert_\infty \le 10^{-6};\\
&\text{(pin)}\quad &&\mathrm{sha256}(M) \in \text{registry}, \; \text{status} = \text{published}.
\end{aligned}
$$

Integrity detects damage. Binding ensures every vector belongs to a shipped text; a swapped row or an edited record fails it. Replay ensures each row is exactly what the shipped encoder produces from that text. Closed fit is the predicate the first draft of this work lacked: it ensures the vocabulary and term weights were derived from the shipped texts and from nothing else, so an encoder fitted on a private corpus cannot travel with a redacted subset. The pin ties a digest to a human review: the registry changes only through a reviewed commit that rebuilds the file from its cards. The prototype re-derived its release from a constant inside the verifier, so editing the constant verified itself; the current design keeps the cards as data, lints them before a build, and pins the result separately.

None of these predicates is a privacy guarantee. They establish that the file describes its own text and nothing hidden. Whether that text should have been shared is the question $A$ answers.

### 6. From recall to rule, and the clinical analogy

The psychology in Section 1 gives the design its shape. Recognition is cue-driven and tolerant of detail loss; recall of an episode is neither. A de-identified memory keeps what recognition needs, a cue space and a small set of rules, and discards what recall would need, the episode. The transformation is not from image to text but from *story* to *practice*: “change the plan after the second cohort fails” is a story and identifies its teller; “change the plan when the first result contradicts it” is a practice and identifies no one. The review worksheet enforces the direction of that transformation by refusing copied phrases, and the lint enforces its surface by refusing identifier shapes.

Clinical data de-identification offers the closest existing standard. The HIPAA Safe Harbor method removes eighteen categories of identifiers (names, dates, contact details, record and account numbers, geographic subdivisions below the state, and any other unique characteristic) [9]; expert determination instead asks a qualified person to judge the residual risk of re-identification. Our operators map onto both: $R$ and the lint cover the identifier categories that have a textual shape, and $A$ is a determination made by the person who knows the material best. The mapping is an analogy, not a compliance claim. A memory file is not a clinical record, the software has not been evaluated against either HIPAA route, and the categories without a textual shape (photographs, biometrics, a characteristic unique to one person) are invisible to the lint. What the analogy buys is a vocabulary for the residual risk: a distinctive combination of practices can suggest an author in the way a distinctive combination of quasi-identifiers can suggest a patient, and the remedy is the same, smaller and more general releases.

The same transformation suggests uses beyond one person’s team. A clinic could carry a de-identified memory of how its reviewers weigh an imaging finding, as rules, into decision-support tools without carrying a single case; a laboratory could publish how it handles handoffs without publishing who handed what to whom. These are design possibilities, not results: no such edition exists yet, and the pipeline’s suitability for regulated data would need an evaluation of its own.

### 7. Interoperability

A snapshot is the hub, and bridges map every other format to and from it without changing the file. Exports from assistants arrive as transfer text (sections, one dated entry per line, the format vendors already exchange) or as Claude Code memory directories or Portable Memory bundles. A release leaves as transfer text for an assistant’s import page; as context files for Claude Code, Codex, Cursor and similar tools; as a Portable Memory bundle whose episodes, procedures and core block validate against the published schemas [6]; and through a Model Context Protocol server that any agent can query, with every result marked as data. Independent readers in Python and JavaScript (Node and browser) open the same bytes. Each bridge adds a consumer; none adds a path from private to public.

### 8. Verification and limits

Independent Python and JavaScript readers agree on the top card for all role cues, with scores agreeing to six decimal places. The published edition reproduces byte for byte from its six cards and encoder rank, and its digest has not changed since the first draft. Fifty-four automated tests cover the container (including each predicate in Section 5 and its failure), the release gate, the bridges, the review refusals, the command line and the server; a reference MCP client drives the server end to end. These tests establish file interchange and integrity, not that an AI team makes better decisions. A useful next experiment would compare teams given no rules, plain-text rules, or the indexed file, and score blinded reviewers’ judgments of unsupported claims and correct handoffs. A second experiment would measure the review step itself: how often reviewers keep, drop, and rewrite imported records, and how often the overlap check fires.

Neither source identifiers nor a private-trained encoder travel with this release. This matters because embeddings can reveal the text used to create them [8]; our encoder, being linear and small, reveals it more directly, and we therefore treat vectors as text, never as a redaction layer. Generalization also costs information: a reviewer can trace an answer to a released rule but cannot audit the original private episode. The file is not proof of anonymity; its distributor or a distinctive combination of practices could still suggest an identity, and a file once shared cannot be recalled.

### 9. Status: first use on real material

The published edition is the one described above, six cards. After this draft's methods were in place, the first author's own memory packages were imported: the knowledge pages and memory records exported by Perplexity Computer, and the project memory package exported by Lovable. The counts below are the pipeline's measurements on that material; the records themselves stay on the author's machine.

| step | count |
| --- | --- |
| records imported (Perplexity pages and records; Lovable project summaries) | 378 (363; 15) |
| records that are facts about people, organizations, places or events, set aside before drafting | 64 |
| records sent to drafting | 314 |
| lint findings on the raw import (dates, capitalized names, length, instruction-shaped text, URLs, numbers, emails) | 1,243 across 307 records |
| redaction placeholders inserted by the mechanical pass | 2,418 (names 1,489; dates 598; amounts 184; URLs 66; numbers 38; emails 37) |

Two observations already follow. First, the raw material is overwhelmingly biography: identities, roles, projects, counterparties and events make up most records, and only a minority describe how the person works. The pipeline's job is to find that minority. Second, mechanical redaction touched nearly every record and still left each one recognizable as a story; that is the empirical case for keeping $A$ a human operation. The proposal step (an assistant drafting candidate cards for the author to accept or reject) and the author's decisions are reported in the next revision together with the worksheet statistics proposed in Section 8. The repository that hosts the software has been renamed since the first draft; the format identifiers inside files do not change for that reason.

### References

1. Haber RN (1979). Twenty years of haunting eidetic imagery: where’s the ghost? Behavioral and Brain Sciences. https://doi.org/10.1017/S0140525X00064542
2. Brady TF et al. (2008). Visual long-term memory has a massive storage capacity for object details. PNAS. https://pubmed.ncbi.nlm.nih.gov/18787113/
3. Cavedon-Taylor D (2022). Aphantasia and psychological disorder. Frontiers in Psychology. https://pmc.ncbi.nlm.nih.gov/articles/PMC9614338/
4. Brewin CR et al. (2010). Intrusive images in psychological disorders. Psychological Review. https://pubmed.ncbi.nlm.nih.gov/20063969/
5. American Psychological Association. Memory. APA Dictionary of Psychology. https://dictionary.apa.org/memory
6. MacPaw and contributors. Portable Memory: a vendor-neutral memory container, specification 1.2. https://github.com/MacPaw/portable-memory
7. Deerwester S et al. (1990). Indexing by latent semantic analysis. JASIS. https://dblp.org/rec/journals/jasis/DeerwesterDLFH90
8. Morris JX et al. (2023). Text embeddings reveal (almost) as much as text. EMNLP. https://aclanthology.org/2023.emnlp-main.765/
9. U.S. Department of Health and Human Services, Office for Civil Rights. Guidance regarding methods for de-identification of protected health information in accordance with the HIPAA Privacy Rule (45 CFR 164.514). https://www.hhs.gov/hipaa/for-professionals/privacy/special-topics/de-identification/index.html

AI disclosure: Perplexity Computer assisted in drafting, coding, and running tests for the first draft; Claude Code assisted in restructuring the software and revising this draft. Draft for author review; not submitted.
