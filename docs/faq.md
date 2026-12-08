# FAQ

**Why a file and not a service?** Because the receiving tool should need nothing but the file:
no account, no network, no model download. Anyone can audit a file; nobody can audit a service.

**Why this encoder and not a neural embedding?** Three reasons. It can be replayed exactly in a
few dozen lines of any language, so independent readers agree. Its parameters can be shown to
derive from the shipped text alone (the closed-fit check), which no opaque model allows. And it
removes the temptation to believe that vectors hide text; they do not, in either case.

**Why does "the" return results?** Latent semantic indexing projects every cue somewhere.
Function words appear in many cards and so carry weight along the dominant directions. Use content
words as cues; a cue that shares no vocabulary with the file returns nothing.

**Can I share my packed private memory with a colleague?** No. A `.memory` file is as sensitive
as its text, and its vocabulary, digests and vectors disclose that text. Review and release the
practices you want to share.

**Is the release anonymous?** It contains no personal data, and the checks prove it contains
nothing hidden. It is still attributed by where it is published, and a distinctive set of rules
can suggest an author. See `docs/privacy.md`.

**What about non-English text?** The encoder tokenizes ASCII letters and digits only. Text in
other scripts is kept but not indexed (`skipped_records` in `describe`). A multilingual encoder
would be a new identifier.

**How large can a file be?** 32 MiB, 2,000,000 matrix cells, the smaller matrix dimension at
most 1,024. Split larger collections into topical files.

**Why does `lint --against` want a snapshot?** The overlap check compares against record texts.
Wrap any private text as records (an `import paste` of the raw text works) and pass that file.

**The format is called `dot-memory` but the project is Mnemonic Relay?** The identifier was set
before the project was named and files carry it, so it stays. The repository has also been
renamed since the paper was drafted; the identifiers in files never change for that reason.

**Why MIT for code and CC0 for the memory files?** So that a released edition can be copied into
any tool, prompt or paper without attribution mechanics, while the software keeps a conventional
open-source license. The owner may choose a different split before the first tagged release.

**Does this make an AI team better at decisions?** Unknown. The tests show that the file carries
rules faithfully across tools. The paper proposes the experiment that would answer the question.
