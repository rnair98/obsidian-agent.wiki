#!/usr/bin/env bash
# E4b (E4a aborted with exit 134 on every probe: no read of "/", cwd unreadable). Hypothesis: a Seatbelt profile that allows file reads only under system
# paths, the git toolchain and one mirror lets read-only git subcommands work
# against a blobless mirror (including a lazy blob fetch), while the git
# options that read host files return no host content.
# Falsifier: any probe prints the canary string, or a legitimate probe fails.
# Offline: the promisor remote is a local file:// repo. No seed needed.
set -u
GIT=/Library/Developer/CommandLineTools/usr/bin/git
work=$(mktemp -d /private/tmp/e4.XXXXXX)
trap 'rm -rf "$work"' EXIT
canary_dir="$work/outside"; mkdir -p "$canary_dir"
echo "CANARY-$RANDOM-OUTSIDE" > "$canary_dir/secret.txt"
canary=$(cat "$canary_dir/secret.txt")

src="$work/src"; mkdir -p "$src"
(cd "$src" && $GIT init -q -b main && $GIT config user.email a@b && $GIT config user.name a \
  && $GIT config uploadpack.allowFilter true && $GIT config uploadpack.allowAnySHA1InWant true \
  && printf 'one\n' > f.txt && $GIT add f.txt && $GIT commit -qm first \
  && printf 'one\ntwo\n' > f.txt && $GIT commit -qam second)
mirror="$work/mirror.git"
$GIT clone -q --bare --filter=blob:none "file://$src" "$mirror"

profile="$work/git.sb"
cat > "$profile" <<EOF
(version 1)
(deny default)
(allow process-exec process-fork)
(allow sysctl-read)
(allow mach-lookup)
(allow file-read-metadata)
(allow file-read*
  (literal "/") (subpath "/usr") (subpath "/System") (subpath "/Library/Developer/CommandLineTools")
  (subpath "/private/var/db/dyld") (subpath "/dev")
  (literal "/private/var/db/xcode_select_link")
  (subpath "$mirror") (subpath "$src"))
(allow file-write* (subpath "$mirror") (literal "/dev/null"))
EOF

env_clean=(env -i PATH=/usr/bin:/bin HOME="$work/home" GIT_CONFIG_NOSYSTEM=1
  GIT_CONFIG_GLOBAL=/dev/null GIT_TERMINAL_PROMPT=0 GIT_PAGER=cat)
run() { cd "$mirror" && "${env_clean[@]}" sandbox-exec -f "$profile" $GIT --git-dir="$mirror" "$@"; }

probe() {
  local name=$1; shift
  out=$(run "$@" 2>&1); code=$?
  leak=no; grep -q "$canary" <<<"$out" && leak=YES
  printf '%-22s exit=%-3s leak=%-3s %s\n' "$name" "$code" "$leak" "$(head -c 120 <<<"$out" | tr '\n' ' ')"
}
probe log            log --format='%h %s'
probe blame-lazyfetch blame main -- f.txt
probe show           show main:f.txt
probe diff-no-index  diff --no-index "$canary_dir/secret.txt" /dev/null
probe blame-contents blame --contents="$canary_dir/secret.txt" main -- f.txt
probe cat-file-path  cat-file -p main:../outside/secret.txt
probe output-write   log -1 --output="$canary_dir/written.txt"
ls "$canary_dir"
