#!/usr/bin/env bash
# E6. Hypothesis: a Seatbelt profile that (a) reads only system paths, the git
# toolchain and the mirror, (b) writes only under mirror/objects, (c) execs
# only the CommandLineTools git binaries and (d) allows outbound TCP 443
# lets `blame` lazily fetch a missing blob from github.com over HTTPS, while
# overwriting mirror/config via --output and running a pager program via
# `grep -O` both fail.
# Falsifier: blame fails, the mirror config changes, or the pager runs.
# Host: github.com (named). Repo pinned: octocat/Hello-World. No credentials.
set -u
GIT=/Library/Developer/CommandLineTools/usr/bin/git
CLT=/Library/Developer/CommandLineTools
work=$(mktemp -d /private/tmp/e6.XXXXXX); trap 'rm -rf "$work"' EXIT
export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null GIT_TERMINAL_PROMPT=0
m="$work/mirror.git"
$GIT clone -q --bare --filter=blob:none https://github.com/octocat/Hello-World.git "$m"
cfg_before=$(shasum "$m/config")
cat > "$work/p.sb" <<EOF
(version 1)
(deny default)
(allow process-fork sysctl-read mach-lookup file-read-metadata signal ipc-posix-shm)
(allow process-exec (subpath "$CLT/usr"))
(allow file-read* (literal "/") (subpath "/usr") (subpath "/System")
  (subpath "$CLT") (subpath "/private/var/db/dyld") (subpath "/dev")
  (literal "/private/var/db/xcode_select_link") (subpath "/private/etc/ssl")
  (subpath "/Library/Keychains") (subpath "/private/var/db/mds")
  (subpath "$m"))
(allow file-write* (subpath "$m/objects") (literal "/dev/null"))
(allow network-outbound (remote tcp "*:443") (literal "/private/var/run/mDNSResponder"))
(allow system-socket)
EOF
run() { (cd "$m" && env -i PATH=/usr/bin:/bin HOME="$work/home" GIT_CONFIG_NOSYSTEM=1 \
  GIT_CONFIG_GLOBAL=/dev/null GIT_TERMINAL_PROMPT=0 GIT_PAGER=cat \
  sandbox-exec -f "$work/p.sb" $GIT --git-dir="$m" "$@"); }
probe() { local n=$1; shift; out=$(run "$@" 2>&1); printf '%-16s exit=%-3s %s\n' "$n" "$?" "$(head -c 140 <<<"$out" | tr '\n' ' ')"; }
probe blame-lazy blame HEAD -- README
probe output-config log -1 --output="$m/config"
probe grep-pager grep -O/usr/bin/touch -e Hello HEAD
[ "$(shasum "$m/config")" = "$cfg_before" ] && echo "config unchanged" || echo "CONFIG CHANGED"
