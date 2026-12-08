#!/usr/bin/env bash
# Proposed location: .github/ci/ci_run.sh, installed to /usr/lib/darts-ci by ci_sandbox.sh (revisions 24-26, C1.1).
# The ONLY way any command runs as the sandbox user. Run as root:
#   /usr/bin/sudo /usr/bin/bash /usr/lib/darts-ci/ci_run.sh online|offline <name> <limit-seconds> [--show isolation] -- <command...>
# 0. C1.1 (P3): a fixed PATH (/usr/sbin:/usr/bin) and absolute interpreters; nothing resolves through a writable
#    directory (the hosted image makes /usr/local/bin 0777 and sudo's secure_path searches it first);
# 1. re-verifies /usr/lib/darts-ci (trusted_path.py), the ancestors of the state directory, and the recorded root
#    execution closure (exec_trust.py --verify: programs, symlink chains, loader, libraries, Python stdlib) before
#    every use, and refuses to start while ANY sandbox process is alive or the process state cannot be determined
#    (revision 26: pgrep 0/1/other distinguished, ci_lib.sh);
# 2. drops to darts-test with setpriv (no PAM, no new privileges, all capabilities dropped, supplementary groups
#    cleared) and an EMPTY environment except HOME/PATH/LANG/JAVA_HOME;
# 3. stdin /dev/null; stdout+stderr go to /var/lib/darts-ci/<name>.out (root-only, umask 077, 0700 directory), so no
#    third-party byte reaches the public Actions log and the runner's own log pipe is never inherited;
# 4. C1.1 (P4): EVERY step (online and offline) runs in a NEW mount namespace (offline also a new network namespace,
#    loopback only, empty /run) in which sandbox_fs.py makes the whole system read-only except an explicit allowlist
#    (fresh private /tmp, /var/tmp, /dev/shm; the sandbox home). INSIDE THAT SAME NAMESPACE, as the same dropped
#    identity, ci_isolation_check.py runs immediately before the workload (I15 proves the read-only view, revision 25
#    offline checks as before); if it does not PASS the workload never starts (exit 97). Its output goes to a
#    separate root-only file (<name>.pre) that the workload cannot open, and only that is shown publicly;
# 5. revision 25, fail-closed cleanup: a hard time limit (timeout, TERM then KILL), traps for INT/TERM/HUP, and on
#    EVERY exit path all sandbox processes are killed and their absence verified. Only then is <name>.clean written.
#    <name>.started is written before anything runs; cleanup_verify.py refuses (and the workflow then uploads
#    nothing) if any started step lacks its .clean marker, e.g. because this wrapper itself was SIGKILLed;
# 6. prints only "<name> exit=<n>" plus the vocabulary lines, inside a ::stop-commands:: block.
set -uo pipefail
export PATH=/usr/sbin:/usr/bin LC_ALL=C
T=/usr/lib/darts-ci; PY=(/usr/bin/python3 -I -S)
MODE="${1:-}"; NAME="${2:-}"; LIMIT="${3:-}"; shift 3 2>/dev/null || { echo "usage error"; exit 2; }
SHOW=""; if [ "${1:-}" = "--show" ]; then SHOW="${2:-}"; shift 2; fi
[ "${1:-}" = "--" ] || { echo "usage error"; exit 2; }; shift
[[ "$MODE" =~ ^(online|offline)$ && "$NAME" =~ ^[a-z0-9-]{1,40}$ && "$LIMIT" =~ ^[0-9]{1,5}$ ]] || { echo "usage error"; exit 2; }
[ -z "$SHOW" ] || [[ "$SHOW" = isolation && "$MODE" = online && "${1:-}" = /usr/bin/python3 && "${2:-}" = -I && "${3:-}" = -S && "${4:-}" = "$T/ci_isolation_check.py" ]] \
  || { echo "usage error: --show only for the online isolation check"; exit 2; }
[ "$(id -u)" = 0 ] || { echo "$NAME: must run as root"; exit 2; }
umask 077
"${PY[@]}" "$T/trusted_path.py" "$T" >/dev/null || { echo "$NAME: trusted tools NOT verified"; exit 2; }
"${PY[@]}" "$T/trusted_path.py" --ancestors-only /var/lib/darts-ci >/dev/null || { echo "$NAME: state directory NOT verified"; exit 2; }
"${PY[@]}" "$T/exec_trust.py" --verify /var/lib/darts-ci/exec-closure.json >/dev/null || { echo "$NAME: root execution closure NOT verified"; exit 2; }
PGREP=/usr/bin/pgrep; PKILL=/usr/bin/pkill
# shellcheck source=ci_lib.sh
. "$T/ci_lib.sh"    # verified by trusted_path.py above
procs_state; st=$?
if [ "$st" = 1 ]; then echo "$NAME: sandbox processes alive before start"; exit 2; fi
if [ "$st" != 0 ]; then echo "$NAME: sandbox process state NOT VERIFIED (pgrep failed); not starting"; exit 2; fi
S=/var/lib/darts-ci; OUT="$S/$NAME.out"; PRE="$S/$NAME.pre"; MARK="$S/$NAME.clean"
for f in "$OUT" "$PRE" "$MARK" "$S/$NAME.started" "$S/$NAME.status"; do [ -e "$f" ] && { echo "$NAME: state file exists"; exit 2; }; done
: > "$S/$NAME.started"
# Java 21 from the runner image, found here because sudo drops the runner's environment; exactly one, or stop
JS=(/usr/lib/jvm/temurin-21-jdk-*); [ "${#JS[@]}" = 1 ] && [ -x "${JS[0]}/bin/java" ] || { echo "$NAME: Java 21 not found"; exit 2; }
J="${JS[0]}"
DROP=(/usr/bin/setpriv --reuid=darts-test --regid=darts-test --clear-groups --no-new-privs --inh-caps=-all --bounding-set=-all
      /usr/bin/env -i HOME=/home/darts-test "PATH=$J/bin:/usr/local/bin:/usr/bin:/bin" LANG=C.UTF-8 "JAVA_HOME=$J")

# revision 26: cleanup = cleanup_marker (ci_lib.sh): marker only after "none found" was positively observed
finish() {    # the only way out after start: cleanup, then the public lines
  local rc="$1"
  trap '' INT TERM HUP
  if [ -n "$CH" ]; then kill -TERM "$CH" 2>/dev/null || true; fi
  cleanup_marker "$MARK"; local c=$?
  if [ "$c" = 1 ]; then echo "$NAME: CLEANUP NOT VERIFIED (sandbox processes survive)"; exit 2; fi
  if [ "$c" != 0 ]; then echo "$NAME: CLEANUP NOT VERIFIED (process detection failed)"; exit 2; fi
  # revision 28: the step's real exit status, recorded root-only and ONLY after verified cleanup (evidence classes)
  printf '%s\n' "$rc" > "$S/$NAME.status"
  [ -e "$OUT" ] && chmod 0600 "$OUT"; [ -e "$PRE" ] && chmod 0600 "$PRE"
  TOK="$("${PY[@]}" -c 'import secrets; print(secrets.token_hex(16))')"
  echo "::stop-commands::$TOK"
  VOCAB="^(PASS|FAIL|UNVERIFIED) +I[0-9]{1,2} [A-Za-z0-9 /(),#._'-]{1,120}\$|^RESULT: (PASS|FAIL|UNVERIFIED) \(credential isolation [a-zA-Z :]{1,60}\)\$|^sandbox fs: [A-Za-z0-9 /(),.'-]{1,100}\$"
  if [ -e "$PRE" ]; then grep -E "$VOCAB" "$PRE" | head -n 70 || true; fi
  if [ "$SHOW" = isolation ] && [ -e "$OUT" ]; then grep -E "$VOCAB" "$OUT" | head -n 70 || true; fi
  if [ "$rc" = 97 ]; then echo "$NAME: $MODE isolation NOT demonstrated in this namespace; workload NOT started"; fi
  if [ "$rc" = 124 ]; then echo "$NAME: time limit ${LIMIT}s reached; stopped"; fi
  if [ "$rc" = 3 ]; then echo "$NAME: interrupted (signal); cleaned up"; fi
  echo "$NAME exit=$rc"
  echo "::$TOK::"
  exit "$rc"
}
CH=""
# A signal must interrupt the wait at once (bash defers traps while a FOREGROUND child runs), so the child runs in
# the background and the wrapper waits for it; the trap stops the child's tree and then cleans up by user id.
trap 'trap "" INT TERM HUP; [ -n "$CH" ] && kill -TERM "$CH" 2>/dev/null; finish 3' INT TERM HUP

rc=0
# C1.1 (P4): both modes run in their own mount namespace (offline: also their own network namespace). The outer mount
# namespace inode is passed in so sandbox_fs.py can refuse to touch anything but the new namespace. <name>.pre is
# opened HERE (fd 4) because the state directory is read-only inside; fd 4 is closed before the workload starts.
ONS="$(stat -L -c %i /proc/self/ns/mnt)" || { echo "$NAME: mount namespace unknown"; finish 2; }
NETNS=(); [ "$MODE" = offline ] && NETNS=(--net)
timeout --signal=TERM --kill-after=20 "$LIMIT" /usr/bin/unshare "${NETNS[@]}" --mount --fork --kill-child -- /usr/bin/bash -c '
  set -e
  MODE="$1"; ONS="$2"; T="$3"; shift 3
  mount --make-rprivate /
  if [ "$MODE" = offline ]; then /usr/bin/python3 -I -S "$T/netns_lo_up.py"; fi
  /usr/bin/python3 -I -S "$T/sandbox_fs.py" "$MODE" /home/darts-test "$ONS" >&4 2>&4 || exit 97
  cd /home/darts-test
  n=0; for a in "$@"; do n=$((n+1)); [ "$a" = "--workload--" ] && break; done
  drop=("${@:1:$((n-1))}"); shift "$n"
  OFF=(); if [ "$MODE" = offline ]; then OFF=(--offline); fi
  "${drop[@]}" /usr/bin/python3 -I -S "$T/ci_isolation_check.py" --config "$T/isolation.json" "${OFF[@]}" >&4 2>&4 || exit 97
  exec 4>&-
  exec "${drop[@]}" "$@"' bash "$MODE" "$ONS" "$T" "${DROP[@]}" --workload-- "$@" </dev/null >"$OUT" 2>&1 4>"$PRE" &
CH=$!
wait "$CH" || rc=$?
finish "$rc"
