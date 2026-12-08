# Mnemonic Relay: Sharing the Decision, Not the Diary

## A de-identified human memory file for teams of AI assistants

Solomon Sharif and Satyajit Ghosh

### Introduction

What does it mean to remember a picture? In his 1979 review, Haber described children who could still inspect an image after it was removed. Such eidetic reports were uncommon even in children [1]. A different experiment showed what ordinary visual memory can do: after viewing 2,500 objects, participants chose the previously seen state or pose over an alternative 87% of the time [2]. Recognizing the right picture when cued is not the same as reproducing it from memory. Nor is the mind’s eye universal: people with aphantasia report little or no voluntary imagery [3]. In the clinic, a vivid image can matter for another reason. Intrusive visual memories occur in post-traumatic stress disorder and other conditions; their presence alone does not establish a diagnosis [4].

The useful analogy for software is therefore not a photographic archive. It is the distinction between preserving enough detail to recognize what matters and retaining an entire episode. Psychology distinguishes encoding, retention, and retrieval [5]. Mnemonic Relay implements those operations for text, not neurons: a person’s way of weighing evidence can travel without the episode in which they learned it. The software stores no photographs, patient data, or model of a brain.

### Statement of need

A research planner needs to know what would change a decision. A reviewer needs to know whether a conclusion was observed or inferred. Neither needs to know who attended the meeting. Sending both assistants a transcript would disclose the people and circumstances; sending a short summary without the retrieval method leaves each tool to find the rule differently. Our contribution is a small, inspectable file that shares the rule and the means to retrieve it. Portable AI memory already exists [6]; the narrower aim here is to carry a human working practice across tools without carrying the underlying personal history.

### What is retained

Let H denote private history and A the human editorial choice of reusable practices. The release set is D = A(H) = {(uᵢ, tᵢ)}, where uᵢ is a new local identifier and tᵢ is newly worded guidance. A is not an automated anonymizer. This edition encodes six rules about evidence, decisions, access, handoffs, comparison, and revision. For example, “Choose the smallest test whose result could change the decision” preserves a preference about research design without naming an experiment, institution, or colleague. Exact wording is retained only for these new cards, not for private source material.

<!-- page -->

### How the same memory reaches different roles

The writer fits a latent semantic index [7] on D alone. Let cⱼ(t) count occurrences of term j in text t, dⱼ count cards containing j, and N be the number of cards. Let Vₖ contain the first k right singular vectors of the weighted card matrix. The following equations describe the software, not visual representations in the brain:

\[
x_j(t)=c_j(t)\,[1+\log((N+1)/(d_j+1))],\qquad z(t)=x(t)V_k/\|x(t)V_k\|_2 .
\]

\[
i_a^*=\arg\max_i z(q_a)\,z(t_i)^\top,\qquad P_a=(u_{i_a^*},t_{i_a^*},h).
\]

Each role a supplies its own cue qₐ. It receives a packet Pₐ containing the winning card’s ID, exact text, and encoder fingerprint h. A zero projection yields no match; exact ties use the local ID. The file ships its vocabulary, weights, basis, and normalized rows, so the receiving system need not train a model. A planner asking “smallest test decision” retrieves the decision rule; a reviewer asking “observation inference unverified” retrieves the evidence rule. A steward asking “permission publish audience” retrieves the access rule. One team can thus divide the work while citing the same edition of the same memory.

### Verification and limits

Independent Python and JavaScript readers agreed on the top card for all three role cues, with scores agreeing to six decimal places. Ten automated tests passed across the release and a separate fictional fixture. These tests establish file interchange, not that an AI team makes better decisions. A useful next experiment would compare teams given no rules, plain-text rules, or the indexed file, and score blinded reviewers’ judgments of unsupported claims and correct handoffs.

Neither source identifiers nor a private-trained encoder travel with this release. This matters because embeddings can reveal the text used to create them [8]. Generalization also costs information: a reviewer can trace an answer to a released rule but cannot audit the original private episode. The file is not proof of anonymity; its distributor or a distinctive combination of practices could still suggest an identity.

### References

1. Haber RN (1979). Twenty years of haunting eidetic imagery: where’s the ghost? Behavioral and Brain Sciences. https://doi.org/10.1017/S0140525X00064542
2. Brady TF et al. (2008). Visual long-term memory has a massive storage capacity for object details. PNAS. https://pubmed.ncbi.nlm.nih.gov/18787113/
3. Cavedon-Taylor D (2022). Aphantasia and psychological disorder. Frontiers in Psychology. https://pmc.ncbi.nlm.nih.gov/articles/PMC9614338/
4. Brewin CR et al. (2010). Intrusive images in psychological disorders. Psychological Review. https://pubmed.ncbi.nlm.nih.gov/20063969/
5. American Psychological Association. Memory. APA Dictionary of Psychology. https://dictionary.apa.org/memory
6. Portable Memory contributors. Portable Memory: software and format. https://pypi.org/project/portable-memory/
7. Deerwester S et al. (1990). Indexing by latent semantic analysis. JASIS. https://dblp.org/rec/journals/jasis/DeerwesterDLFH90
8. Morris JX et al. (2023). Text embeddings reveal (almost) as much as text. EMNLP. https://aclanthology.org/2023.emnlp-main.765/

AI disclosure: Perplexity Computer assisted in drafting, coding, and running tests. Draft for author review; not submitted.
