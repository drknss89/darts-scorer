#!/usr/bin/env bash
# Proposed location: .github/ci/ci_run.sh, installed to /opt/darts-ci by ci_sandbox.sh (revision 24, items 1, 2, 4).
# The ONLY way any command runs as the sandbox user. Run as root:
#   sudo bash /opt/darts-ci/ci_run.sh online|offline <name> [--show isolation] -- <command...>
# 1. re-verifies /opt/darts-ci (trusted_path.py) before every use;
# 2. drops to darts-test with setpriv (no PAM, no new privileges, all capabilities dropped, supplementary groups
#    cleared) and an EMPTY environment except HOME/PATH/LANG/JAVA_HOME;
# 3. stdin /dev/null; stdout+stderr go to /var/lib/darts-ci/<name>.out, a root-only file opened by root, so no
#    third-party byte reaches the public Actions log, and the runner's own log pipe is never inherited;
# 4. offline: a NEW network namespace (loopback only: no IPv4/IPv6 route, no DNS server, no direct-IP egress) and a
#    new mount namespace with an empty /run (no D-Bus, systemd-resolved, nscd or avahi sockets for DNS lookups);
# 5. prints only "<name> exit=<n>" and, for --show isolation, the isolation check's fixed-vocabulary lines, inside a
#    ::stop-commands:: block so nothing can be read as a workflow command.
set -uo pipefail
MODE="$1"; NAME="$2"; shift 2
SHOW=""; if [ "${1:-}" = "--show" ]; then SHOW="$2"; shift 2; fi
[ "${1:-}" = "--" ] || { echo "usage error"; exit 2; }; shift
[[ "$MODE" =~ ^(online|offline)$ && "$NAME" =~ ^[a-z0-9-]{1,40}$ ]] || { echo "usage error"; exit 2; }
[ "$(id -u)" = 0 ] || { echo "$NAME: must run as root"; exit 2; }
python3 -I /opt/darts-ci/trusted_path.py /opt/darts-ci >/dev/null || { echo "$NAME: trusted tools NOT verified"; exit 2; }
umask 077
OUT="/var/lib/darts-ci/$NAME.out"
[ -e "$OUT" ] && { echo "$NAME: output file exists"; exit 2; }
# Java 21 from the runner image, found here because sudo drops the runner's environment; exactly one, or stop
JS=(/usr/lib/jvm/temurin-21-jdk-*); [ "${#JS[@]}" = 1 ] && [ -x "${JS[0]}/bin/java" ] || { echo "$NAME: Java 21 not found"; exit 2; }
J="${JS[0]}"
DROP=(setpriv --reuid=darts-test --regid=darts-test --clear-groups --no-new-privs --inh-caps=-all --bounding-set=-all
      env -i HOME=/home/darts-test "PATH=$J/bin:/usr/local/bin:/usr/bin:/bin" LANG=C.UTF-8 "JAVA_HOME=$J")
rc=0
if [ "$MODE" = online ]; then
  ( cd /home/darts-test && "${DROP[@]}" "$@" ) </dev/null >"$OUT" 2>&1 || rc=$?
else
  unshare --net --mount --fork -- bash -c '
    set -e
    mount --make-rprivate /
    mount -t tmpfs -o mode=0755,nosuid,nodev tmpfs /run
    python3 -I /opt/darts-ci/netns_lo_up.py
    cd /home/darts-test
    exec "$@"' bash "${DROP[@]}" "$@" </dev/null >"$OUT" 2>&1 || rc=$?
fi
chmod 0600 "$OUT"
# every phase ends with NO sandbox process alive (nothing survives into the next phase or a token-holding step)
pkill -KILL -u darts-test >/dev/null 2>&1 || true
for _ in 1 2 3 4 5; do pgrep -u darts-test >/dev/null || break; sleep 1; done
if pgrep -u darts-test >/dev/null; then echo "$NAME: sandbox processes survive"; exit 2; fi
TOK="$(python3 -I -c 'import secrets; print(secrets.token_hex(16))')"
echo "::stop-commands::$TOK"
if [ "$SHOW" = isolation ]; then
  VOCAB="^(PASS|FAIL|UNVERIFIED) +I[0-9]{1,2} [A-Za-z0-9 /(),#._'-]{1,120}\$|^RESULT: (PASS|FAIL|UNVERIFIED) \(credential isolation [a-zA-Z :]{1,60}\)\$"
  grep -E "$VOCAB" "$OUT" | head -n 60 || true
fi
echo "$NAME exit=$rc"
echo "::$TOK::"
exit "$rc"
