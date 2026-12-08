# `ascii-count-smoothidf-svd-f32/1`: the encoder

Latent semantic indexing over lowercased ASCII word counts. It is small enough to ship with
every file, deterministic enough to replay in any language, and transparent enough that a reader
can confirm it was fitted on the shipped text and nothing else. It is not a neural embedding, not
multilingual, and not a privacy mechanism: the parameters disclose the indexed texts up to word
order.

## Tokens

Maximal runs of ASCII letters and digits (`[A-Za-z0-9]+`), lowercased, no stemming, no stop list.
Every other character separates tokens. Text with no token is not indexed.

## Fit (writer)

Let the indexed texts be `t_1 … t_N`.

1. **Vocabulary.** Count the document frequency `d_j` of every term. Order terms by decreasing
   `d_j`, ties broken by code-point order, keep the first 4,096, then store the kept terms in
   code-point order as `vocab` (`m` terms).
2. **IDF.** `idf_j = 1 + ln((N + 1) / (d_j + 1))`, stored as `m` little-endian float32 values
   (base64 in `space_json.idf`).
3. **Matrix.** `X_ij = c_j(t_i) · idf_j` where `c_j` is the raw count of term `j` in text `i`,
   computed in float64.
4. **Basis.** Thin SVD `X = U Σ Vᵀ`. Let `s` be the number of singular values above
   `eps · max(N, m) · σ_1` (float64 machine epsilon). `k = min(rank, s)` where `rank` is the
   writer's requested rank (default 4; `auto` means `min(N, 128)`). `basis` is the first `k`
   rows of `Vᵀ` as row-major float32, each row's sign fixed so its largest-magnitude entry is
   positive.
5. **Rows.** `z_i = X_i · basisᵀ / ‖X_i · basisᵀ‖₂`, float64 then float32. A row whose norm is
   below 0.99 before normalization is an error (`zero_projection`): raise the rank.

Capacity: `N · m ≤ 2,000,000`, `min(N, m) ≤ 1,024`, `k ≤ 128`.

## Score (reader)

For a cue `q`: `x_j = c_j(q) · idf_j`, `z = x · basisᵀ`, return no match if `‖z‖₂ ≤ 1e-12`,
else normalize and score each row by `z · z_i`. Use the shipped coefficients; never refit.

## Replay and closed fit

Because steps 1, 2 and 5 are deterministic functions of the shipped texts and the shipped basis,
a reader recomputes them: every row must replay within 1e-4 (float32 storage), `vocab` must equal
the vocabulary step 1 selects from the shipped texts, and `idf` must match step 2 within 1e-6.
Step 4 is not recomputed: SVD sign and degenerate-subspace choices differ between libraries, so
independently fitted bases need not be byte-identical and a reader never requires them to be.

## Known behavior

- Stop words score. A cue consisting of common words ("the") still projects somewhere and can
  score above 0.5 against some row. Cues should be content words; see the stopword note in
  `docs/faq.md`.
- Near-ties may reorder across runtimes at the 1e-6 level; scores are not calibrated.
- The vocabulary leaks the exact set of words in the indexed texts, digests allow membership
  tests against candidate texts, and rows disclose word multisets up to rank truncation. Pack
  only text you would show.
