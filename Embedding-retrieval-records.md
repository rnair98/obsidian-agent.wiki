# Embedding retrieval records (§9)

[ARCHITECTURE.md §9](https://github.com/rnair98/obsidian-agent/blob/dev/ARCHITECTURE.md) records behind the OKF vault work, the `vault` shell command, and `SimilarityIndex` (2026-11-15). Scripts are in [`experiments/embedding-retrieval/`](https://github.com/rnair98/obsidian-agent/wiki). Each script states its hypothesis and falsifier in its header, uses a temporary directory or an in-memory corpus, and writes nothing to the repository or a vault.

E4 and E5 need a local embedding server:

```
llama-server -hf unsloth/bge-small-en-v1.5-GGUF:F16 --embedding --pooling cls --host 127.0.0.1 --port 18931
```

Run scripts from the repository root with `uv run --frozen python -I <script>`.

## E1: OKF links and backlinks (`e1_backlinks.py`)

- Hypothesis: `ObsidianVaultOperations.backlinks` resolves bundle-absolute (`/notes/b.md`) and relative links, and does not report a note that links to another note with the same basename.
- Observation (before the fix): `missing: []`, `spurious: ['notes/collide.md']`, exit 1.
- Interpretation: falsified on precision. The basename fallback was replaced by single-note resolution; `tests/engine/test_backlinks_multiverse.py` keeps the property. After the fix the script prints `spurious: []`, exit 0.

## E3: substring search recall for cross-domain duplicates (`e3_lexical_recall.py`)

- Hypothesis: `ObsidianVaultOperations.search` recalls fewer than 60% of 8 planted cross-domain pairs. Falsifier: recall ≥ 60%.
- Observation: `recall=3/8=38%`, exit 0. Hits only where the pair shares a word (annealing, steepest, interest).
- Interpretation: survived. Lexical search cannot find cross-domain matches; semantic retrieval is needed.

## E4: embedding recall (`e4_embedding_recall.py`)

- Hypothesis: bge-small-en-v1.5 ranks the planted match first for ≥ 6 of 8 pairs. Falsifier: top-1 recall ≤ 38%.
- Observation: `top1=7/8=88% top3=8/8=100%`, exit 0. The miss, "Bottleneck determines system throughput", ranked its match third behind backpressure.
- Replay (independent agent, port 18932, port is the only change): identical output, exit 0.
- Limits: the experimenter wrote the pairs, and the 20 distractors are easy. The replay did not change these disturbances.

## E4b: E4 without the query prefix (`e4b_no_prefix.py`)

- Why: E5 calibrated the 0.5 floor on plain note-to-note text, while the first index build added bge's query prefix to queries (found in adversarial review). Dropping the prefix aligns the runtime form with E5 if recall survives.
- Hypothesis: without the prefix, top-1 recall stays ≥ 6/8. Falsifier: < 6/8.
- Observation: `top1=7/8=88% top3=8/8=100%`, exit 0; the same miss ("Bottleneck…" at rank 3).
- Interpretation: survived. `SimilarityIndex` embeds queries and notes as plain text.

## E5: does a cosine threshold separate duplicates? (`e5_threshold.py`)

- Hypothesis: some threshold separates duplicate pairs (same claim reworded) from related, analogy, and unrelated pairs. Falsifier: `max(non-duplicate) >= min(duplicate)`.
- Observation:

```
duplicate min=0.642 median=0.727 max=0.798 n=10
related   min=0.597 median=0.685 max=0.768 n=10
unrelated min=0.375 median=0.468 max=0.553 n=10
analogy   min=0.579 median=0.700 max=0.818 n=8
gap = min(duplicate) - max(non-duplicate) = 0.642 - 0.818 = -0.176
exit=1
```

- Replay: identical output, exit 1.
- Independent fixture (`e5_threshold_independent_fixture.py`, written by the replaying agent; the disturbance named as uncovered): 12 new topics with low-overlap duplicates and high-overlap related notes.

```
duplicate min=0.601 median=0.737 max=0.857 n=12
related   min=0.664 median=0.823 max=0.888 n=12
unrelated min=0.355 median=0.407 max=0.476 n=12
analogy   min=0.579 median=0.700 max=0.818 n=8
gap = min(duplicate) - max(non-duplicate) = 0.601 - 0.888 = -0.287
exit=1
```

- Interpretation: falsified twice. Cosine tracks topic and word overlap, not whether two notes make the same claim. Unrelated pairs stayed at or below 0.553 in both fixtures, so `vault similar` uses 0.5 as a floor for candidates, and the agent decides duplicate, related, or analogy from the text.

## E6: bridge candidates by raw cosine (`e6_bridges.py`)

- Hypothesis: note pairs with different domain tags, not linked within 2 hops, ranked by cosine, put ≥ 5 of 7 planted, unlinked cross-domain analogies in the top 7. Falsifier: < 5.
- Observation: `precision@7 = 2/7`, exit 1. Most top pairs joined adjacent computing fields with different tags (caching ~ retries, idempotence ~ redundancy).
- Interpretation: falsified. A different tag is not a different field.

## E6b: bridge candidates by surprise (`e6b_surprise.py`)

- Hypothesis: ranking the same pairs by `cos(note_x, note_y) - cos(tag_x, tag_y)`, with tags embedded as words, puts ≥ 5 of 7 planted analogies in the top 7. Falsifier: < 5.
- Observation: `precision@7 = 5/7`, exit 0; top pair gradient descent ~ water drainage at 0.248.
- Replay (independent agent): identical, exit 0.
- Independent corpus (`e6b_independent_corpus.py`, written and tagged by the replaying agent; 8 planted analogies, adjacent-field decoys; gate ⌈5/7 × 8⌉ = 6): `precision@8 = 1/8`, exit 1. Planted pairs ranked 4, 22, 24, 34, 39, 54, 176, 342 of 978; two scored below zero because their tags embedded as more similar than their notes.
- Interpretation: falsified on an independent corpus. bge-small places most tags at cosine 0.5–0.65, so the tag penalty swamps a signal of a few hundredths, and the original 5/7 likely depended on the author repeating words within each analogy. Embeddings of notes as written track shared wording and topic, not shared structure.

## E7: embed LLM-written domain-free mechanisms (`e7_mechanism.py`)

- Hypothesis: rewriting each note as a domain-free mechanism (configured OpenAI model, `gpt-6.1-sol`), embedding the rewrites, and ranking E6's candidate pairs by their cosine puts ≥ ⌈5/7 × planted⌉ planted analogies in the top `planted`. Falsifier: fewer.
- Raw rewrites: `e7_abstractions.json` (a replay with this file skips the API).
- Observation, independent corpus: `precision@8 = 1/8 gate=6`, exit 1; planted ranks 3, 9, 38, 54, 63, 71, 143, 296 of 978. Top pairs: cooking ~ pottery 0.815, pottery ~ immunology 0.806.
- Observation, original corpus: `precision@7 = 1/7 gate=5`, exit 1; planted ranks 2, 30, 33, 36, 72, 75, 274 of 547.
- Interpretation: falsified on both. Abstract rewrites converge on generic causal vocabulary, so unrelated notes also look alike. Embedding similarity, raw or abstracted, does not rank cross-domain analogies; an LLM must judge candidate pairs directly.
