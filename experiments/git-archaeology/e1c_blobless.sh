#!/usr/bin/env bash
# E1c (blobless only; E1b treeless killed after >15 min in log --follow at 39 MB). Hypothesis: for an archaeology workload (path-limited log --follow,
# blame, show at an old rev, diff --stat between two old revs), a blobless
# bare mirror finishes with fewer total bytes on disk and less wall time
# than a treeless bare mirror, counting clone + workload.
# Falsifier: treeless is lower on both bytes and wall time.
# Host: github.com (named by the question). Repo pinned: psf/requests,
# revs pinned below. No credentials. No seed (deterministic).
set -eu
GIT=/Library/Developer/CommandLineTools/usr/bin/git
URL=https://github.com/psf/requests.git
FILE=requests/sessions.py
OLD=v2.20.0; NEW=v2.31.0
work=$(mktemp -d /private/tmp/e1.XXXXXX); trap 'rm -rf "$work"' EXIT
export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null GIT_TERMINAL_PROMPT=0 GIT_PAGER=cat

for filter in blob:none; do
  m="$work/${filter%%:*}.git"
  t0=$(python3 -c 'import time;print(time.time())')
  $GIT clone -q --bare --filter=$filter "$URL" "$m"
  t1=$(python3 -c 'import time;print(time.time())')
  clone_kb=$(du -sk "$m" | cut -f1)
  g() { $GIT --git-dir="$m" "$@"; }
  n_log=$(g log --follow --format=%h "$NEW" -- "$FILE" | wc -l)
  n_blame=$(g blame --line-porcelain "$NEW" -- "$FILE" | grep -c '^author ')
  n_show=$(g show "$OLD:requests/sessions.py" | wc -l)
  n_diff=$(g diff --stat "$OLD" "$NEW" | tail -1)
  t2=$(python3 -c 'import time;print(time.time())')
  total_kb=$(du -sk "$m" | cut -f1)
  python3 -c "print(f'$filter clone={$t1-$t0:.1f}s workload={$t2-$t1:.1f}s total={$t2-$t0:.1f}s clone_kb=$clone_kb total_kb=$total_kb')"
  echo "  log=$n_log blame_lines=$n_blame show_lines=$n_show diff='$n_diff'"
done
