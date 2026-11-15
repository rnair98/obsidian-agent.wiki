# E7b (E7a: blame exit 128, Seatbelt MIRROR param was an unresolved symlinked path; run_git now resolves it). Hypothesis: through GitCommand (shipped code, transport config applied),
# `git clone --bare octocat/Hello-World` then `git -C ... blame HEAD -- README`
# succeeds, the blame lazily fetches its blob inside Seatbelt, and a Monty
# git() call returns the same log. Falsifier: any step exits non-zero, or the
# README blob was present before blame (no lazy fetch exercised).
# Host: github.com (named). No credentials. Scratch in a temp dir.
import subprocess, sys, tempfile
from pathlib import Path
from app.engine.workspace_commands.git import GitCommand
from app.engine.workspace_commands.python import PythonCommand
from app.harness.fs import InMemoryWorkspaceBackend
from app.harness.session import WorkspaceSession
from app.services.gh_client.mirror import git_binary

with tempfile.TemporaryDirectory() as root:
    s = WorkspaceSession.with_mounts({"/workspace": InMemoryWorkspaceBackend()},
        commands=[GitCommand(mirror_root=Path(root), token=lambda: None), PythonCommand()])
    r = s.run("git clone --bare octocat/Hello-World"); print("clone", r.exit_code, r.stdout.splitlines()[:1], r.stderr[:200])
    m = Path(root) / "octocat/Hello-World.git"
    missing = subprocess.run([str(git_binary()), "--git-dir", str(m), "rev-list", "--objects", "--missing=print", "HEAD"], capture_output=True, text=True).stdout.count("?")
    print("missing_blobs_before", missing)
    r = s.run("git -C /repos/octocat/Hello-World.git blame HEAD -- README"); print("blame", r.exit_code, r.stdout[:80].strip(), r.stderr[:200])
    r = s.run("python -c \"r = git('-C', '/repos/octocat/Hello-World.git', 'log', '--format=%h', '-n', '1'); print(r['exit_code'], r['stdout'].strip())\""); print("monty", r.exit_code, r.stdout.strip(), r.stderr[:200])
    r = s.run("git clone --bare octocat/Hello-World"); print("refetch", r.exit_code, r.stdout.splitlines()[:1])
