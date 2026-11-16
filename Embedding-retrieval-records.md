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
- Interpretation: falsified on both fixtures. Abstract rewrites converge on generic causal vocabulary, so unrelated notes also look alike. These model, prompt and ranking configurations failed the analogy gate. That does not rule out other embedding approaches or establish that direct LLM judgments will work.

## E8a: recall ceiling for a bounded candidate pool (`e8_candidates.py`)

- Assumption and bias: a direct LLM judge can find analogies among each note's top eight neighbors. The familiar retrieve-and-rerank pattern makes that assumption tempting, but a judge cannot recover a pair excluded by retrieval.
- Conflicting accounts: [Sentence Transformers' retrieve-and-rerank guide](https://www.sbert.net/examples/sentence_transformer/applications/retrieve_rerank/README.html) describes candidate retrieval before expensive pair scoring. The [SCAN paper abstract](https://arxiv.org/abs/2211.15268) distinguishes mappings across dissimilar domains from conventional analogies between similar domains. Neither establishes success here.
- Hypothesis, stated before running: the union of top-eight cosine neighborhoods, with the 0.5 floor, different domain tags and pairs within two graph hops excluded, retains at least `ceil(5/7 * planted)` planted analogies on both saved corpora. Self occupies one neighbor slot, matching a self-inclusive query.
- Falsifier: fewer than that gate on either corpus. No randomness; ties use the synthetic note ID.
- Inputs: E6's original corpus and E6b's independent corpus, unchanged. Model: cached `bge-small-en-v1.5` GGUF F16, CLS pooling. Body-only queries and documents; these are a proxy, not runtime-form notes. [`e8_runtime.json`](experiments/embedding-retrieval/e8_runtime.json) pins the application revision, lock hash, Python/SQLite/package versions, loaded sqlite-vec binary hash and debug identity, GGUF revision/hash, and llama-server build. The local path dependency is identified by its loaded binary, not assumed to match a clean sibling checkout.

From the project root, start the local sidecar in another terminal:

```sh
llama-server -hf unsloth/bge-small-en-v1.5-GGUF:F16 --embedding --pooling cls --host 127.0.0.1 --port 18933
uv run --frozen python -I .wiki/experiments/embedding-retrieval/e8_candidates.py .wiki/experiments/embedding-retrieval/e6b_independent_corpus.py 18933
uv run --frozen python -I .wiki/experiments/embedding-retrieval/e8_candidates.py .wiki/experiments/embedding-retrieval/e6_bridges.py 18933
```

The observed run used the same already-cached model through `-m`; it downloaded no weights. Stop the task-owned sidecar after replay.

Observation summaries (exact emitted JSON, stderr and exit codes for every final replay command are in [`e8_replay_observations.json`](experiments/embedding-retrieval/e8_replay_observations.json)):

```text
independent: notes=45 candidate_pairs=186 available=6 planted=8 gate=6 missing=[[ch,va],[pc,tp]] linked_analogy_excluded=true exit=0
original: notes=34 candidate_pairs=155 available=7 planted=7 gate=5 missing=[] linked_analogy_excluded=true exit=0
independent corpus sha256=b324bb9fe2a8ecb9ce972fd0ac8c559eb41f54cc7a2cec0e45920d063cc9d021
original corpus sha256=f37a96e79ebbadff64693a6e73a537409c9e45e0baf8ac62e61eeb0233434bc8
```

An independent agent replayed both commands and obtained the same counts, hashes and exit codes. Initial sandboxed attempts failed on loopback permissions; the successful replay had loopback access.

Named disturbance: `e8_runtime_replication.py` exercises actual `SimilarityIndex` with temporary vault and assets directories, synthetic IDs as filename-derived titles, and matching `title. body` queries. This also changes cosine storage to the runtime float32 sqlite-vec path:

```sh
uv run --frozen python -I .wiki/experiments/embedding-retrieval/e8_runtime_replication.py .wiki/experiments/embedding-retrieval/e6b_independent_corpus.py 18933
uv run --frozen python -I .wiki/experiments/embedding-retrieval/e8_runtime_replication.py .wiki/experiments/embedding-retrieval/e6_bridges.py 18933
```

```text
independent: notes=45 candidate_pairs=191 available=8 planted=8 gate=6 missing=[] linked_analogy_excluded=true exit=0
original: notes=34 candidate_pairs=142 available=7 planted=7 gate=5 missing=[] linked_analogy_excluded=true exit=0
```

Interpretation: the candidate gate survives these fixtures. The body-only independent result has no margin. Runtime-form candidates differ, so E8b's judge results below must not be presented as results on the runtime-form pool. Real titles, arbitrary queries, long notes, larger corpora and different embedding models remain untested. Domain and hop filters are proposed orchestration; `vault similar` itself does not apply them. Synthetic domain labels do not prove that two fields differ.

## E8b: direct LLM ranking within that pool (`e8_judge.py`)

- Hypothesis, stated before running: the configured OpenAI model ranks at least `ceil(5/7 * planted)` planted analogies in its first `planted` results, from E8a's bounded pool. Falsifiers: fewer hits on either corpus, malformed output, or an invalid pair.
- Bounds: at most 64 synthetic notes, 256 candidate pairs and eight returned bridges per call; two model calls in this run. Seed 42 assigns opaque IDs and note order. No private vault content is sent. Pair labels are withheld.
- The output carries a shared mechanism, a role mapping and a limitation for each pair. A schema and host checks reject unknown IDs, self-pairs, duplicate pairs, unlisted pairs and empty explanations. These checks validate the envelope, not the truth of the mapping.
- Model: `gpt-6.1-sol`. Full prompts, synthetic inputs, usage and parsed outputs are saved in `e8_independent_judgment.json` and `e8_original_judgment.json`. With those files present, replay uses no API or embedding service:

```sh
uv run --frozen python -I .wiki/experiments/embedding-retrieval/e8_judge.py .wiki/experiments/embedding-retrieval/e6b_independent_corpus.py .wiki/experiments/embedding-retrieval/e8_independent_judgment.json 18933
uv run --frozen python -I .wiki/experiments/embedding-retrieval/e8_judge.py .wiki/experiments/embedding-retrieval/e6_bridges.py .wiki/experiments/embedding-retrieval/e8_original_judgment.json 18933
```

To obtain a fresh model sample, use a new output path. That calls OpenAI and the local embedding service; do not delete the saved observations.

Observation summaries (exact replay output is in `e8_replay_observations.json`):

```text
independent: available=6 returned=8 hits=6 planted=8 gate=6 exit=0
pairs=[[mc,ns],[mx,ob],[ep,gp],[cb,fb],[dc,gc],[dp,ec],[ch,m2],[k1,o1]]
original: available=7 returned=7 hits=7 planted=7 gate=5 exit=0
pairs=[[gd,rf],[gr,wd],[bp,hf],[ma,sa],[ci,td],[me,pa],[ee,of]]
```

An independent agent replayed the saved responses, verified that inputs match corpus bytes and seed-42 IDs, and confirmed that pair identities were not leaked. Scratch mutations introducing a self-pair, duplicate pair or unknown ID each failed with exit 1. This is saved-output replication, not an independent new model sample.

Interpretation: the planted-pair ranking gate survives on these two fixtures. It does not establish factual accuracy, novelty, or discovery value. Review found that the original `ci–td` result treats interest earned as an obligation/burden, which the source does not support. The independent extra `ch–m2` pair may be a valid unplanted analogy; `k1–o1` is a weaker adjacent-computing match. Planted labels are therefore neither a complete truth set nor a factuality score.

The prompt also exposes the number of planted pairs through its requested result count (eight or seven), though it does not expose pair identities. A future holdout must use a fixed result budget, preserve source evidence, check unsupported transfers separately, and exercise the same candidate construction as the product. These experiments support further investigation of bounded direct judgments; they do not justify automatic merging, graph edits, or publication of model inferences as established facts.

## E9: independent holdout, runtime retrieval and quoted evidence

E8's successful ranking left three questions: a fresh corpus, the runtime candidate pool, and unsupported interpretations. E9 changes those disturbances together; it does not isolate which change causes a difference.

- Hypothesis, fixed before running: runtime top-eight neighborhoods retain at least six of eight planted analogies, and direct judgment returns at least six among its first eight results with valid verbatim quotes from both source notes. A smaller count, malformed response or invalid quote falsifies the gate.
- The result budget is always eight, independent of the answer key. Seed 42 assigns opaque model-facing IDs. The payload contains only note titles, domains, text and allowed candidate pairs.
- An independent agent authored `e9_holdout.json` without model, embedding or research calls: 36 notes, eight planted pairs, one already-linked pair, and 18 adjacent-field/vocabulary decoys. Descriptive titles and explicit assumptions replace E8's artificial ID titles. Fixture IDs and note order were randomized with seed 9134. The longest `title. body` is 480 characters.
- `e9_runtime_judge.py` creates temporary vault/assets directories, writes OKF frontmatter and the fixture's actual links, resolves links through `ObsidianVaultOperations.links`, and retrieves through `SimilarityIndex`. Proposed orchestration treats links as undirected when excluding pairs within two hops and requires different domain labels.
- Bounds: 36 notes, at most 252 candidate pairs, one model call and eight returned bridges. The model receives the fixture bodies as evidence; graph links affect retrieval and exclusion but are not sent as answers. The host rejects unknown IDs, self-pairs, duplicates, pairs outside the pool, and quotes that are not exact source substrings.
- Model: `gpt-6.1-sol`; local embeddings and runtime identities match E8. `e9_runtime.json` records the application revision and the fixture/script hashes as well as those runtime identities.

Start the same local sidecar as E8 only for a fresh run. The saved-response replay needs neither sidecar nor API access:

```sh
uv run --frozen python -I .wiki/experiments/embedding-retrieval/e9_runtime_judge.py .wiki/experiments/embedding-retrieval/e9_holdout.json .wiki/experiments/embedding-retrieval/e9_judgment.json 18933
```

For a new model sample, choose a new output path. The saved JSON retains the complete prompt, input, parsed output, candidates and usage. Do not replace it with a fresh sample. Temporary vault/index files are deleted by the runner.

First-run observation summary, exit 0:

```text
candidate_pairs=151 available=8 planted=8 gate=6
returned=8 hits=8 quotes_valid=true gate=6
fixture sha256=4334770091a2982d05a55d654e2f0250c3a1844ee9ecd942bc886542a8cad1c5
```

The exact saved-output replay stdout/stderr/exit are in `e9_replay_observation.json`. Returned mappings, strongest first:

1. Boltzmann weights ↔ multinomial logit, with energy mapped to negative utility.
2. Audio sampling ambiguity ↔ moiré patterns in textile images.
3. Radioactive decay ↔ constant-hazard subscription retention.
4. Kiln setup cost per piece ↔ packet header cost per payload byte.
5. Conservative work ↔ frictionless no-arbitrage currency cycles, using logarithms to compare multiplicative and additive paths.
6. Randomized fertilizer allocation ↔ randomized interface assignment.
7. Double-entry balance ↔ no-accumulation current balance, with bookkeeping convention distinguished from physical conservation.
8. Magnetic hysteresis ↔ thermostat switching deadband, with continuous material memory distinguished from discrete relay state.

An independent agent replayed the saved response, rebuilt the opaque-ID mapping, verified all 16 quotes and the absence of answer-key fields, and reviewed every mechanism, mapping and limitation. A scratch mutation introducing an unsupported quote failed with exit 1. Unlike E8's financial framing error, this review found no actor or effect-direction reversal. This is independent review of one saved sample, not an independent new generation or empirical verification of the transfers.

Interpretation: the bounded synthetic gate survives. The fixture is short and explanatory, and its decoys often state the relevant distinction explicitly. Positive labels are incomplete, several pairs share familiar mathematics, and none establishes novelty or useful discovery. Real titles/prose at larger scale, long notes, other models, prompt injection, model variance, batching and human acceptance remain untested. The result supports a reviewed Hypothesis-note pilot; it does not establish reliable discovery or authorize automatic edits to existing knowledge.
