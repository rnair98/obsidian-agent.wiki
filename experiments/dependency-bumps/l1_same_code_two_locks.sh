#!/usr/bin/env bash
# L1. Hypothesis: with the code at ce50894, pinning the LangChain family back
# to the pre-bump versions changes no check outcome: ruff, pyright,
# lint-imports and every pytest result are identical under both locks.
# Falsifier: any check exit code or any single test outcome differs.
# Run from an obsidian-agent checkout. Uses two temporary worktrees, deleted on exit.
# Network: PyPI for `uv lock`/`uv sync` only. No seed (the suite's proofs use fixed seeds).
set -u
repo=$(git rev-parse --show-toplevel)
work=$(mktemp -d /private/tmp/l1.XXXXXX)
cleanup() { git -C "$repo" worktree remove --force "$work/old" 2>/dev/null; git -C "$repo" worktree remove --force "$work/new" 2>/dev/null; rm -rf "$work"; }
trap cleanup EXIT
git -C "$repo" worktree add -q --detach "$work/old" ce50894
git -C "$repo" worktree add -q --detach "$work/new" ce50894
(cd "$work/old" && python3 - <<'PY'
s = open("pyproject.toml").read()
pins = '''constraint-dependencies = [
    "langchain==1.3.1", "langchain-core==1.4.0", "langchain-groq==1.1.2",
    "langchain-openai==1.2.2", "langgraph==1.2.1", "langgraph-checkpoint==4.1.1",
    "langgraph-checkpoint-postgres==3.1.0", "langgraph-prebuilt==1.1.0",
]
'''
for old, new in [
    ('"langgraph>=1.2.22"', '"langgraph>=1.0.5"'),
    ('"langchain-openai>=1.8.0"', '"langchain-openai>=1.1.7"'),
    ('"langchain>=1.5.0"', '"langchain>=1.2.7"'),
    ('"langgraph-checkpoint-postgres>=3.2.1"', '"langgraph-checkpoint-postgres>=3.0.4"'),
    ('"langchain-groq>=1.1.3"', '"langchain-groq>=1.1.2"'),
    ("[tool.uv]\n", "[tool.uv]\n" + pins),
]:
    assert s.count(old) == 1, old
    s = s.replace(old, new)
open("pyproject.toml", "w").write(s)
PY
uv lock -q)
for side in old new; do
  (cd "$work/$side" && uv sync -q
   uv run -q ruff check app tests .cursor/hooks >/dev/null 2>&1; echo "$side ruff exit=$?"
   uv run -q pyright >/dev/null 2>&1; echo "$side pyright exit=$?"
   uv run -q lint-imports >/dev/null 2>&1; echo "$side lint-imports exit=$?"
   uv run -q pytest -q -rA -p no:cacheprovider 2>/dev/null \
     | grep -E "^(PASSED|FAILED|ERROR|SKIPPED|XFAIL|XPASS) " | sort > "$work/$side.outcomes"
   echo "$side tests: $(cut -d' ' -f1 "$work/$side.outcomes" | sort | uniq -c | tr '\n' ' ')")
done
diff "$work/old.outcomes" "$work/new.outcomes" && echo "IDENTICAL per-test outcomes"
