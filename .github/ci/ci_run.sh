#!/usr/bin/env bash
# Proposed location: .github/ci/ci_run.sh, installed to /opt/darts-ci by ci_sandbox.sh (revisions 24-26).
# The ONLY way any command runs as the sandbox user. Run as root:
#   sudo bash /opt/darts-ci/ci_run.sh online|offline <name> <limit-seconds> [--show isolation] -- <command...>
# 1. re-verifies /opt/darts-ci (trusted_path.py) before every use, and refuses to start while ANY sandbox process is
#    alive or the process state cannot be determined (revision 26: pgrep 0/1/other distinguished, ci_lib.sh);
# 2. drops to darts-test with setpriv (no PAM, no new privileges, all capabilities dropped, supplementary groups
#    cleared) and an EMPTY environment except HOME/PATH/LANG/JAVA_HOME;
# 3. stdin /dev/null; stdout+stderr go to /var/lib/darts-ci/<name>.out (root-only, umask 077, 0700 directory), so no
#    third-party byte reaches the public Actions log and the runner's own log pipe is never inherited;
# 4. offline: a NEW network namespace (loopback only) and a new mount namespace with an empty /run. Revision 25:
#    INSIDE THAT SAME NAMESPACE, as the same dropped identity, ci_isolation_check.py --offline runs immediately before
#    the workload; if it does not PASS the workload never starts (exit 97). Its output goes to a separate root-only
#    file (<name>.pre) that the workload cannot open, and only that is shown publicly (fixed vocabulary);
# 5. revision 25, fail-closed cleanup: a hard time limit (timeout, TERM then KILL), traps for INT/TERM/HUP, and on
#    EVERY exit path all sandbox processes are killed and their absence verified. Only then is <name>.clean written.
#    <name>.started is written before anything runs; cleanup_verify.py refuses (and the workflow then uploads
#    nothing) if any started step lacks its .clean marker, e.g. because this wrapper itself was SIGKILLed;
# 6. prints only "<name> exit=<n>" plus the vocabulary lines, inside a ::stop-commands:: block.
set -uo pipefail
MODE="${1:-}"; NAME="${2:-}"; LIMIT="${3:-}"; shift 3 2>/dev/null || { echo "usage error"; exit 2; }
SHOW=""; if [ "${1:-}" = "--show" ]; then SHOW="${2:-}"; shift 2; fi
[ "${1:-}" = "--" ] || { echo "usage error"; exit 2; }; shift
[[ "$MODE" =~ ^(online|offline)$ && "$NAME" =~ ^[a-z0-9-]{1,40}$ && "$LIMIT" =~ ^[0-9]{1,5}$ ]] || { echo "usage error"; exit 2; }
[ -z "$SHOW" ] || [[ "$SHOW" = isolation && "$MODE" = online && "${1:-}" = python3 && "${2:-}" = -I && "${3:-}" = /opt/darts-ci/ci_isolation_check.py ]] \
  || { echo "usage error: --show only for the online isolation check"; exit 2; }
[ "$(id -u)" = 0 ] || { echo "$NAME: must run as root"; exit 2; }
umask 077
python3 -I /opt/darts-ci/trusted_path.py /opt/darts-ci >/dev/null || { echo "$NAME: trusted tools NOT verified"; exit 2; }
PGREP=/usr/bin/pgrep; PKILL=/usr/bin/pkill
# shellcheck source=ci_lib.sh
. /opt/darts-ci/ci_lib.sh    # verified by trusted_path.py above
procs_state; st=$?
if [ "$st" = 1 ]; then echo "$NAME: sandbox processes alive before start"; exit 2; fi
if [ "$st" != 0 ]; then echo "$NAME: sandbox process state NOT VERIFIED (pgrep failed); not starting"; exit 2; fi
S=/var/lib/darts-ci; OUT="$S/$NAME.out"; PRE="$S/$NAME.pre"; MARK="$S/$NAME.clean"
for f in "$OUT" "$PRE" "$MARK" "$S/$NAME.started" "$S/$NAME.status"; do [ -e "$f" ] && { echo "$NAME: state file exists"; exit 2; }; done
: > "$S/$NAME.started"
# Java 21 from the runner image, found here because sudo drops the runner's environment; exactly one, or stop
JS=(/usr/lib/jvm/temurin-21-jdk-*); [ "${#JS[@]}" = 1 ] && [ -x "${JS[0]}/bin/java" ] || { echo "$NAME: Java 21 not found"; exit 2; }
J="${JS[0]}"
DROP=(setpriv --reuid=darts-test --regid=darts-test --clear-groups --no-new-privs --inh-caps=-all --bounding-set=-all
      env -i HOME=/home/darts-test "PATH=$J/bin:/usr/local/bin:/usr/bin:/bin" LANG=C.UTF-8 "JAVA_HOME=$J")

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
  TOK="$(python3 -I -c 'import secrets; print(secrets.token_hex(16))')"
  echo "::stop-commands::$TOK"
  VOCAB="^(PASS|FAIL|UNVERIFIED) +I[0-9]{1,2} [A-Za-z0-9 /(),#._'-]{1,120}\$|^RESULT: (PASS|FAIL|UNVERIFIED) \(credential isolation [a-zA-Z :]{1,60}\)\$"
  if [ "$MODE" = offline ] && [ -e "$PRE" ]; then grep -E "$VOCAB" "$PRE" | head -n 60 || true; fi
  if [ "$SHOW" = isolation ] && [ -e "$OUT" ]; then grep -E "$VOCAB" "$OUT" | head -n 60 || true; fi
  if [ "$rc" = 97 ]; then echo "$NAME: offline isolation NOT demonstrated in this namespace; workload NOT started"; fi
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
if [ "$MODE" = online ]; then
  ( cd /home/darts-test && exec timeout --signal=TERM --kill-after=20 "$LIMIT" "${DROP[@]}" "$@" ) </dev/null >"$OUT" 2>&1 &
  CH=$!
else
  timeout --signal=TERM --kill-after=20 "$LIMIT" unshare --net --mount --fork --kill-child -- bash -c '
    set -e
    PRE="$1"; shift
    mount --make-rprivate /
    mount -t tmpfs -o mode=0755,nosuid,nodev tmpfs /run
    python3 -I /opt/darts-ci/netns_lo_up.py
    cd /home/darts-test
    n=0; for a in "$@"; do n=$((n+1)); [ "$a" = "--workload--" ] && break; done
    drop=("${@:1:$((n-1))}"); shift "$n"
    "${drop[@]}" python3 -I /opt/darts-ci/ci_isolation_check.py --config /opt/darts-ci/isolation.json --offline >"$PRE" 2>&1 || exit 97
    exec "${drop[@]}" "$@"' bash "$PRE" "${DROP[@]}" --workload-- "$@" </dev/null >"$OUT" 2>&1 &
  CH=$!
fi
wait "$CH" || rc=$?
finish "$rc"
