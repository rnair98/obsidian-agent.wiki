# Connect workflow

Status: implemented on `codex/connect-workflow` at `889d475`, not merged into `dev`.

## Evidence before the implementation plan

The bounded synthetic E9 experiment and independent review are recorded in
[Embedding retrieval records](Embedding-retrieval-records). They support a pilot,
not reliable discovery, factual verification or automatic source-note edits.

E1 tests the assumption that domain tags are necessary to bound candidates. The
bias is treating topic tags as field identities. SCAN's
[primary paper](https://arxiv.org/abs/2211.15268) studies relational mappings across
dissimilar domains, whereas semantic neighborhoods principally retrieve similarity.
The [structured-output contract](https://docs.langchain.com/oss/python/langchain/structured-output)
validates schema, not the truth of a mapping. Neither source establishes quality
in this application.

Hypothesis and falsifier were stated before running
`experiments/connect/e1_candidate_scope.py`: without tag filtering, retain at least
six of E9's eight planted pairs within 288 candidates, preserve source quotes and
clean up the temporary vault/index/server. From the application root:

```sh
uv run --frozen python -I .wiki/experiments/connect/e1_candidate_scope.py /path/to/bge-small-en-v1.5-f16.gguf
```

The model hash and fixture hash are checked by the script. It uses localhost,
the locked application packages, synthetic notes and saved judgments; no model API
call. On macOS, the first attempt reached the index-location assertion but compared
`/tmp` with its resolved `/private/tmp` alias and failed. The corrected run resolves
the temporary root. Author and independent replay then both exited 0:

```text
notes=36 candidate_pairs=161 planted_retained=8 saved_judgment_hits=8 valid_quotes=16
model_calls=0 vault_unchanged=true index_outside_vault=true
vault_and_index_removed=true embedding_server_stopped=true
```

This changes the retrieval filter only. Fresh judgments, long-note quality,
private vaults, model variance and concurrent writers remain untested by E1.

## Implementation plan

Deliver `POST /api/v1/workflows/run/connect` through the existing authenticated
workflow registry. Use the existing request's topic as the judgment focus and its
approved vault as the source. Examine at most 36 Markdown notes under `notes/`;
retrieve each note's top eight neighbors at the existing 0.5 floor; exclude self
pairs and pairs linked within two undirected hops. Tags are not supplied as field identities; the judge reads source text. Bound evidence to 1,500 body characters per note and
mark truncation.

One tool-free `AgentSpec` uses the existing `ProviderStrategy` adapter and returns
at most eight proposals. Reject unknown/self/duplicate/out-of-pool pairs and quotes
outside the supplied source excerpts. Recheck source hashes before writing.
Write one schema-validated, run-owned JSON report under `outputs/connect/`; every
proposal is a draft `Hypothesis`. Existing notes, reports and graph links are not
edited. Empty input/candidates produce an explicit empty report without a model
call. HTTP responses expose its artifact reference.

Keep candidate construction and validation free of LangChain/LangGraph. Add only
thin graph/node/workflow adapters using already-kept primitives. Do not add a
ResearchState field, checkpoint record, new tool or dependency. Test the public
executor across source layouts, dependency failures and hostile model responses,
then run `just check` and the independent §11.3 review. Preserve model-quality
evaluation separately from deterministic correctness.


## Implementation validation

The live acceptance script is `experiments/connect/e2_workflow_live.py`. It
creates an approved temporary synthetic vault, calls the authenticated HTTP
route once with an empty vault and then with E9's 36 notes, and tears down the
vault, derived index and local embedding server. The live model receives no
answer key. The accepted run used the configured `gpt-6.1-sol`, one model
invocation, at most eight proposals and no provider retries. The report and
observation are `e2_report.json` and `e2_observation.json` in that directory.

```text
HTTP=200 sources=36 candidates=161 returned=8 known_pair_hits=8 gate=6
model_calls=1 source_files_unchanged=true
vault_and_index_removed=true embedding_server_stopped=true
```

Initial live attempts were rejected before a judgment: an empty
`context_management` override is invalid, and this model does not accept
`temperature`. Connect now inherits the existing nonempty context-management
setting and omits temperature through its per-agent null override. A first
transport diagnostic patched HTTPX, but that did not intercept the configured
SDK's transport; the accepted runner counts model invocations instead. The
configured zero-retry policy bounds the model request count.

Independent code review found that a nested `create_agent` call inherited the
outer checkpointer. The saver-level regression failed with a nested checkpoint
namespace and serialized `ConnectOutput`; after explicitly passing
`checkpointer=False` to the judgment graph, it passed. The outer workflow still
checkpoints its original state. This guards §12's file-owned records rule.

The adapter factory gained the explicit checkpoint option. Touching that file
also exposed an existing cognitive-complexity score of 30 in its stream runner.
Stream-chunk consumption was extracted without changing its protocol. The
comparison in `experiments/connect/e3_stream_equivalence.py` loads the baseline
function from `3a64d97` and checks old/new results and fallback-call counts over
180 full-product worlds (seed 42): three structured output models × three stream
mode sets × five event patterns × streaming on/off × logging on/off. Setup
attempts first omitted required SummarizerOutput fields and instantiated bare
BaseModel; those harness errors were corrected before the successful run.

```text
seed=42 worlds=180 identical_results=true identical_fallback_counts=true model_calls=0
```

The project gate passed 188 tests, Ruff, Pyright and four import contracts.
Connect's deterministic proof covers all 132 source/provider worlds with seed 42,
including malformed evidence, ineligible pairs, oversize source/focus input,
changed notes, embedding/provider errors and interrupted report writes. Every
edited Python function is at or below cognitive complexity 15.

The prototype's operating bounds are now 36 source notes, 64 KiB per source,
200 title characters and 1,500 body characters of model evidence, a 1,500-character
focus, 288 possible candidates and eight proposals. Truncation is explicit.
Output is one run-owned JSON report of draft Hypothesis proposals, not automatic
source-note edits or graph links. Concurrent writers, crash recovery, semantic
correctness and real-vault discovery value remain outside these checks. E9 is a
reused synthetic fixture; 8/8 is not a fresh holdout or a complete precision score.


Independent final review found no remaining code cuts or breaks after checkpoint
isolation. It independently reproduced the saver regression by restoring inherited
checkpointing, then verified that the fixed proof passed. A separate read-only
review reconstructed all 16 source hashes and quotes in E2, confirmed that all
returned pairs match the eight planted targets, and found no unsupported actor or
effect-direction transfer in their mechanisms or limitations. That review did not
repeat the live generation, source-unchanged observation or teardown. It also
replayed E3 and obtained the same 180-world result. Final failure coverage adds
malformed embedding response shapes and guards provider construction as part of
the judgment boundary. These refinements do not establish real-vault quality.

Baseline HTTP replay at `3a64d97` rejected `/connect` with 422 and created no vault. The new live route returned 200 with the run-owned artifact.
