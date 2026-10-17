# Development history

Archived 2026-10-17 from repository commit `be9349371378a5b5be1df01ec19e944cba86d3d0`. Statements below describe the recorded state, not newly verified results.

## Architecture integration record

In-flight Refactors (Read the Git Log Before Trusting These)

This section records remaining integration work and known inconsistencies.
Reconcile it with the current code when changing these contracts.

**Research-system planning (not implemented):** the source-grounded
[Feynman audit](https://github.com/rnair98/obsidian-agent/wiki/Feynman-audit) and
[OpenResearch audit](https://github.com/rnair98/obsidian-agent/wiki/OpenResearch-audit) inform the
[roadmap](https://github.com/rnair98/obsidian-agent/wiki/Roadmap).
It proposes shared run/evidence contracts, safe vault publication, and later
authorized experiment execution so both CLIs can eventually be retired. These
are target capabilities, not current APIs or permission changes. The existing
virtual shell remains non-host execution; any experiment runner needs a separate
explicit capability boundary and corresponding updates to §§5, 9 and 10.

**swe-term convergence (proposed, not implemented):** the
[roadmap](https://github.com/rnair98/obsidian-agent/wiki/Roadmap#platform-convergence-swe-term) proposes replacing LangGraph
and LangChain with the sibling `swe-term` harness and its agent SDK. swe-term has
no agent loop, SDK or wire protocol yet (its `ARCHITECTURE.md` §4, §12 items 7–8),
so nothing here changes the current runtime, §9 adoption gate or §10 invariants.
Until the roadmap's C4 cutover, do not add records to `ResearchState` or LangGraph
checkpoints. Write new run, evidence and receipt records as schema-validated
files, and keep new domain code (`evidence`, `artifacts`, `obsidian`, `vaults`,
`parsing`, `codesearch`) free of `langchain*` and `langgraph*` imports. Treat
`Runner`, host-hosted tools and the Python SDK client as target names, not APIs.
Remove or rewrite this paragraph, and §§1, 2, 4, 8, 9 and 12, in the cutover change.

Node consolidation, artifact stores, graph-based vault profiling, and the
OpenAI/Groq factory are implemented (see §§2–10). Remaining integration work:

- **Researcher prompt versus harness behavior.** The default prompt forbids
  shell fetching/analysis and incorrectly describes shell `curl` as raw host
  networking. `workspace_commands/curl.py` actually calls Jina Reader; the
  virtual harness dispatches shell commands. The prior-memory manifest also
  suggests `ls /memory` on overflow while the default prompt forbids `ls`.
  These are code/prompt inconsistencies, not alternative runtime contracts.
- **Tool surface.** Keep workflow persistence in `nodes/persist.py` and
  `engine/artifacts/`. Workspace commands remain implemented when default
  prompts route elsewhere. Do not add direct REST-shaped, fetch-shaped, or
  experiment-shaped tools. Command changes must update `CommandSpec`,
  registration, shell docstring, grammar tests, and unsupported-flag tests.
- **Obsidian-semantic operations.** `app/engine/obsidian.py`
  (`ObsidianVaultOperations`) has dedicated tests and provides a library for headless
  vault reads/writes (notes, tags, backlinks, frontmatter properties), but
  no node, tool, or graph consumes it yet. When wiring it into a future
  shell subcommand (e.g., `vault note <op>`) or a deterministic
  materialization node, route through this module rather than re-rolling
  frontmatter or wikilink parsing. Remove this bullet in the PR that ships
  the first agent-facing consumer.


## Workflow access rollout record


Tests reject missing/wrong credentials before execution, unapproved local paths,
symlink aliases, non-approved Git destinations and cached URL rewrites. They
also verify the Git process environment does not inherit proxy/Git overrides.
Positive tests cover approved local access and a simulated approved Git vault;
they do not contact GitHub or paid model providers.

Before deployment, configure credentials and approved paths, run tests, and
review the saved security diff. Rollback means reverting only that diff and
restoring the prior local configuration. No database or user vault migration is
part of this change. Reverting reintroduces the access-boundary findings.
