# Git archaeology through Code Mode (plan and §9 records)

Status: implemented on `dev` (uncommitted at time of writing), 2026-11-15. Current behavior is defined by [ARCHITECTURE.md](https://github.com/rnair98/obsidian-agent/blob/dev/ARCHITECTURE.md) §§2, 8, 9 and 10.

## Outcome

Research agents run ad hoc history queries (`log -L`, `log -S`, `blame`, `shortlog`, `diff`) against GitHub repositories, from the shell or from Monty code through `git(*args)`, without a host shell.

## Assumption and the competing accounts

- Assumption: the real git CLI behind the harness beats both a host bash shell and typed history functions.
- Bias: git is familiar, and typed functions feel safer.
- Typed functions lose on the stated requirement (ad hoc), because every unforeseen query needs a new parameter. Bash loses the harness boundary (ARCHITECTURE.md §2 item 7). Flag lists lose to the long tail of git options that read or write host paths (`diff --no-index`, `blame --contents`, `--output`, `-O`, `--ignore-revs-file`). Confinement therefore comes from the OS (Seatbelt), not from argv filtering.
- A tarball has no history. A blobless bare mirror keeps every commit and tree and fetches blobs on demand. Treeless is the documented alternative for checkout-only work.

## Records

Scripts are in [`experiments/git-archaeology/`](https://github.com/rnair98/obsidian-agent/wiki). Run the shell scripts with `bash <script>` on macOS with the Command Line Tools installed. Run E7b from a repository checkout with `PYTHONPATH=. uv run python <script>`. Every script creates and deletes its own temporary directory.

### E4: Seatbelt confines git reads and writes (offline)

- Hypothesis and falsifier: see the header of `e4b_seatbelt.sh`.
- E4a (first command): every probe exited 134 (abort). The profile lacked a read of `/`, and the working directory was unreadable. Changing the command started E4b.
- E4b observation:

```
log                    exit=0   leak=no  06a2607 second fcb7fcb first
blame-lazyfetch        exit=0   leak=no  ^fcb7fcb (a ... 1) one 06a26071 (a ... 2) two
show                   exit=0   leak=no  one two
diff-no-index          exit=128 leak=no  error: open(".../outside/secret.txt"): Operation not permitted
blame-contents         exit=128 leak=no  fatal: cannot open or read '.../outside/secret.txt': Operation not permitted
cat-file-path          exit=128 leak=no  fatal: relative path syntax can't be used outside working tree
output-write           exit=128 leak=no  fatal: could not open '.../outside/written.txt' for writing: Operation not permitted
```

- Interpretation: agrees. Uncovered: the network (the promisor was `file://`).

### E1: blobless vs treeless for an archaeology workload (github.com, psf/requests)

- Hypothesis and falsifier: see the header of `e1b_filters.sh`.
- E1a: the pinned path did not exist at `v2.31.0` (setup error).
- E1b observation: blobless finished the whole workload at 10,344 KB on disk. Treeless reached 39,076 KB and was still in the first workload step (`log --follow -- requests/sessions.py`) after more than 15 minutes, when it was stopped. The blobless timing line was lost to output buffering (`| tail`).
- E1c observation (blobless only, unbuffered):

```
blob:none clone=20.5s workload=89.3s total=109.8s clone_kb=3840 total_kb=10364
  log=333 blame_lines=833 show_lines=761 diff=' 102 files changed, 4880 insertions(+), 4760 deletions(-)'
```

- Interpretation: agrees; treeless is worse on both bytes and time. Most of blobless's 89 s is `log --follow`, which fetches blobs for rename detection. That is close to the 120 s command timeout.

### E6: Seatbelt with network, write and exec limits (github.com, octocat/Hello-World)

- Hypothesis and falsifier: see the header of `e6_network.sh`.
- Observation:

```
blame-lazy       exit=0   76294131 (Johnneylee Jack Rollins 2011-09-13 21:42:41 -0700 1) Hello World!
output-config    exit=128 fatal: could not open '.../mirror.git/config' for writing: Operation not permitted
grep-pager       exit=128 fatal: --open-files-in-pager only works on the worktree
config unchanged
```

- Interpretation: lazy HTTPS fetch works, and the mirror config cannot be rewritten. The exec limit was not witnessed: git rejected `-O` before executing anything.

### E7: shipped code end to end (github.com, octocat/Hello-World)

- Hypothesis and falsifier: see the header of `e7b_product.py`.
- E7a: blame exited 128 with `Unable to read current working directory: Operation not permitted`. The Seatbelt `MIRROR` parameter was a symlinked temp path (`/var/folders` → `/private/var/folders`). `run_git` now resolves the mirror path; `tests/engine/test_git_history.py` gained a resolved/symlinked root axis that fails without the fix.
- E7b observation:

```
clone 0 ['cloned octocat/Hello-World to /repos/octocat/Hello-World.git']
missing_blobs_before 2
blame 0 76294131 (Johnneylee Jack Rollins 2011-09-13 21:42:41 -0700 1) Hello World!
monty 0 0 7fd1a60
refetch 0 ['fetched octocat/Hello-World to /repos/octocat/Hello-World.git']
```

- Interpretation: agrees.

### Review (ARCHITECTURE.md §11.3) and E7c

The adversarial reviewer found that E6's exec limit was too wide. `log --output=objects/x.py` followed by `grep --no-index -O<toolchain>/python3` ran agent-written Python inside the sandbox, which read the token from `GIT_CONFIG_*`. The reviewer also found that a repeat `clone --bare` never moved branches (a bare clone has no fetch refspec), and that the tarball download had lost its timeout. Fixes:

- Exec is limited to the `git` binary and `git-remote-http`. `test_sandbox_denies_exec_of_other_programs` runs the reviewer's exec step below the argv check, and it fails with the old toolchain-wide rule.
- `--output`, `-O`/`--open-files-in-pager` and `--no-index`, including abbreviations, are rejected as a second layer.
- The refresh fetches `refs/heads/*` and `refs/tags/*` explicitly. `test_repeat_mirror_clone_moves_branches_forward` fails without that.
- The refresh refuses a mirror with `objects/info/alternates`.
- githubkit requests time out at 90 s.

E7c reran `e7c_product.py` on the fixed code (same command as E7b):

```
clone 0 ['cloned octocat/Hello-World to /repos/octocat/Hello-World.git']
missing_blobs_before 2
blame 0 76294131 (Johnneylee Jack Rollins 2011-09-13 21:42:41 -0700 1) Hello World!
monty 0 0 7fd1a60
refetch 0 ['fetched octocat/Hello-World to /repos/octocat/Hello-World.git']
```

Interpretation: lazy fetch still works with the narrowed exec rule.

### Second review and E7d

A second adversarial review confirmed the fixes above and found four more problems, each reproduced:

- git inherited the server's stdin. `cat-file --batch-check` echoed piped host input, and in a terminal it could read keystrokes. Now `stdin` is `/dev/null` on every git call.
- A mirror could get stuck permanently. After an upstream default-branch rename, or a clone killed by the timeout, `HEAD` pointed nowhere, and agents cannot delete mirrors. Now the first clone goes to a `.partial` directory that is renamed into place only on success, and each refresh re-points `HEAD` from `ls-remote --symref`.
- `--op` (a 2-character abbreviation of `--open-files-in-pager`) passed the argv check. The minimum abbreviation length is now 2.
- `(subpath "/usr")` exposed `/usr/local` and `/usr/share`. Reads are now limited to `/usr/lib`.

Each fix has a test that fails when the fix is reverted; all five reverts were run. ARCHITECTURE.md §10 now names the two permissions that stay wide (`mach-lookup`, TCP 443 to any host), the lack of a Monty call budget, and disk use from lazy fetches.

E7d reran the end-to-end script on the fixed code (`e7d_product.py`, same command as E7c):

```
clone 0 ['cloned octocat/Hello-World to /repos/octocat/Hello-World.git']
missing_blobs_before 2
blame 0 76294131 (Johnneylee Jack Rollins 2011-09-13 21:42:41 -0700 1) Hello World!
monty 0 0 7fd1a60
refetch 0 ['fetched octocat/Hello-World to /repos/octocat/Hello-World.git']
```

Interpretation: agrees.

### Not run

- E5, Code Mode vs bash on graded archaeology questions (correctness, turns, tokens, wall time). This needs a model eval fixture and provider credentials. Until it runs, the claim that Code Mode reduces tool calls is unmeasured; only the safety argument is evidenced.
- Private-repository fetch with an installation token: no GitHub App credentials were used.
- Linux: `run_git` fails closed (`SandboxUnavailableError`).

## Follow-ups

- Replace the Seatbelt wrapper with swe-term's fail-closed sandbox argv wrapper when it ships (cross-project request OA-005).
- An agent can still write into the mirror's object store (short-option clusters pass the argv layer). The worst case is a corrupted mirror; deleting it and running `git clone --bare` again recovers.
- Concurrent `git clone --bare` of the same repository has no per-mirror lock. A losing clone fails visibly, and a retry fetches.
- Consider exposing other harness commands to Monty the same way, if E5 shows that Code Mode earns it.
