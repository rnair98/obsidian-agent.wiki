# Dependency bump records (§9)

[ARCHITECTURE.md §9](https://github.com/rnair98/obsidian-agent/blob/dev/ARCHITECTURE.md) records for dependency upgrades. Scripts are in [`experiments/dependency-bumps/`](https://github.com/rnair98/obsidian-agent/wiki). Every script creates and deletes its own temporary state.

## LangChain and LangGraph (commit `ce50894`, 2026-11-15)

The bump moved `langgraph` 1.2.1 → 1.2.22, `langgraph-checkpoint` 4.1.1 → 4.3.2, `langgraph-checkpoint-postgres` 3.1.0 → 3.2.1, `langgraph-prebuilt` 1.1.0 → 1.1.2, `langchain` 1.3.1 → 1.5.0, `langchain-core` 1.4.0 → 1.8.1, `langchain-openai` 1.2.2 → 1.8.0 and `langchain-groq` 1.1.2 → 1.1.3. The resolver also moved `openai` (to 3.51.0) and `langsmith`. Nothing in `app/` imports the OpenAI SDK directly.

### Assumption

The bump was made because "LangGraph 1.2 writes `ResearchState.messages` as a `DeltaChannel`", so the 1.2.x delta-channel fixes (for example 1.2.15 #9275, "give every message written to a messages DeltaChannel an id") would matter here. Bias: the changelog read as a list of fixes for a channel assumed to be in use. The repository never calls `update_state`, resumes or replays. Each run uses a fresh `thread_id` with `MemorySaver` or `AsyncPostgresSaver`.

### L2: does the cited benefit apply? (`l2_message_ids.py`)

- Hypothesis and falsifier: in the script header. Run with `uv run --no-project --isolated --python 3.13 --with langgraph==<v> --with langchain-core==<v> --with langgraph-checkpoint==<v> python -I l2_message_ids.py` for (1.2.1, 1.4.0, 4.1.1) and (1.2.22, 1.8.1, 4.3.2).
- Observation:

```
langgraph 1.2.1 core 1.4.0 channel BinaryOperatorAggregate
returned_ids [True, True, True, True] stored_ids [True, True, True, True] count 4
langgraph 1.2.22 core 1.8.1 channel BinaryOperatorAggregate
returned_ids [True, True, True, True] stored_ids [True, True, True, True] count 4
```

- A follow-up check compiled the real `ResearchState` under 1.2.22: `{'messages': 'BinaryOperatorAggregate'}`. Nothing in `app/` or `tests/` references `DeltaChannel`.
- Interpretation: **falsified.** `add_messages` without an explicit `DeltaChannel` stays a `BinaryOperatorAggregate`, and ids were already assigned on 1.2.1. The delta-channel fixes, including the 1.2.18 snapshot-frequency change, do not apply to this repository. The bump is maintenance only.

### L1: no regression (`l1_same_code_two_locks.sh`)

- Hypothesis and falsifier: in the script header. Same code (`ce50894`); the old lock pins the pre-bump versions through `constraint-dependencies`.
- Observation:

```
old ruff exit=0   old pyright exit=0   old lint-imports exit=0   old tests: 167 PASSED
new ruff exit=0   new pyright exit=0   new lint-imports exit=0   new tests: 167 PASSED
IDENTICAL per-test outcomes
```

- The first run reported ruff `exit=2` on both sides because the shell did not split the command string; ruff never ran. The rerun above passes ruff its arguments separately.
- The old lock resolved `openai` to 2.54.0, not the original 2.38.0, because the pins do not include `openai`.
- Interpretation: agrees, within what the suite covers.

### Uncovered

- The holistic path `vault_profiler → researcher → summarizer → zettelkasten → persist` through the compiled graph with a stub model is not in the suite (tests/README.md).
- `AsyncPostgresSaver` against a real Postgres was not run.
- `langchain-core` 1.7 streams tool-call arguments as `tool-call-delta` slices. The stream reader in `app/engine/nodes/builders/agent.py` keeps only reasoning blocks, so the log path should be unaffected. No live model run confirmed this.

### Decision

Keep the bump as maintenance: it stays on supported releases, and L1 found no regression. Do not cite the delta-channel fixes as a reason. Not adopted: `aprune` (no resume endpoint; §12) and `ToolErrorMiddleware` (no trace has shown a tool exception aborting a run).

## Polars 1.41.0 → 2.1.0 (2026-11-15)

1.41.0 is yanked on PyPI, and 2.1.0 is a major release. The repository's only product use is `CsvSourceStore`: `pl.DataFrame` from six string columns, then `write_csv()`. Two tests read the result with `pl.read_csv`. The [2.0 upgrade guide](https://docs.pola.rs/releases/upgrade/2/) lists no `write_csv` change, and it reroutes `read_csv` through `scan_csv`.

### P1: CSV output is unchanged (`p1_csv.py`)

- Hypothesis and falsifier: in the script header. 2.1.0 ran with `uv run --no-project --isolated --with polars==2.1.0 python -I p1_csv.py`. uv refuses to resolve the yanked 1.41.0 for an ad hoc run, so 1.41.0 ran from the project venv at the pre-upgrade lock.
- Observation (identical on both versions):

```
plain 147de605d922 [{"id": 1, "title": "A", "url": "https://x", "notes": "n", "provider": "exa", "score": 0.5}]
missing 67744481a6ff [{"id": 2, "title": "", "url": "", "notes": "", "provider": "", "score": ""}]
tricky 010920fd1ef0 [{"id": 3, "title": "he said \"hi\", ok", "url": "https://x/?a=1,2", "notes": "line1\nline2", "provider": "", "score": ""}]
unicode 0d04d34ea35b [{"id": 4, "title": "naïve — 量子", "url": "", "notes": "  padded  ", "provider": "", "score": 1}]
mixed_scores ERROR TypeError unexpected value while building Series of type Float64; found value of type String: ""
```

- Interpretation: agrees. Output bytes and read-back match. `mixed_scores` fails on **both** versions: a source list where some entries have a numeric `score` and others have none makes `pl.DataFrame` raise. This is an existing bug in `CsvSourceStore`, not caused by the upgrade.
- After the upgrade, `just check` passed (169 tests) on the working tree.
