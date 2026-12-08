#!/usr/bin/env bash
# Revision 25: LOCAL integration demonstration of ci_run.sh / cleanup_verify.py (NOT a GitHub-hosted runner).
# Opt-in and destructive to the machine it runs on (creates users, /opt/darts-ci, /var/lib/darts-ci, /etc/hosts
# entries, iptables rules); it restores them at the end. Run only in a throwaway container, as root:
#   DARTS_CI_INTEGRATION=1 bash integration_ci_run.sh
set -uo pipefail
[ "${DARTS_CI_INTEGRATION:-}" = 1 ] && [ "$(id -u)" = 0 ] || { echo "skipped (opt-in, root only)"; exit 0; }
HERE="$(cd "$(dirname "$0")" && pwd)"; CI="$HERE/../ci"
fails=0; ok() { echo "PASS $1"; }; bad() { echo "FAIL $1"; fails=$((fails+1)); }
cp /etc/hosts /tmp/hosts.itest; JL=""
trap '[ -e /tmp/pgrep.real ] && cp -p /tmp/pgrep.real /usr/bin/pgrep' EXIT
if ! ls -d /usr/lib/jvm/temurin-21-jdk-* >/dev/null 2>&1; then JL=/usr/lib/jvm/temurin-21-jdk-itest; ln -s "$(ls -d /usr/lib/jvm/java-21-openjdk-* | head -n1)" "$JL"; fi
useradd -m runnerx; R=/home/runnerx; runuser -u runnerx -- mkdir -p $R/work/_temp/_github_workflow $R/work/ws
runuser -u runnerx -- sh -c "echo {} > $R/work/_temp/_github_workflow/event.json"
T=$(mktemp -d); mkdir -p $T/trusted/.github/ci $T/trusted/.github/ci-tests $T/r0/.git $T/i4/.git
for f in "$CI"/*; do [ -f "$f" ] && cp "$f" $T/trusted/.github/ci/; done
cp "$HERE/../inspect/lockfile_review.py" $T/trusted/.github/ci/; cp "$HERE/../ci-tests/targets.json" $T/trusted/.github/ci-tests/
printf '[remote "origin"]\n\turl = https://github.com/drknss89/darts-scorer\n' | tee $T/r0/.git/config > $T/i4/.git/config
bash "$CI/ci_sandbox.sh" runnerx $T/trusted /home/darts-test/w --deny $R --deny $R/work/ws --deny $R/work/_temp --deny $R/work/_temp/_github_workflow/event.json --src $T/r0 --src $T/i4 >/dev/null || bad "sandbox"
runuser -u runnerx -- sleep 900 & RP=$!
RUN="bash /opt/darts-ci/ci_run.sh"; S=/var/lib/darts-ci
alive() { pgrep -u darts-test | wc -l; }

# A: normal offline run; pre-check in the same namespace shown publicly; marker written
out=$($RUN offline a-normal 60 -- python3 -c 'import socket
try: socket.create_connection(("1.1.1.1",443),timeout=2); print("NET")
except OSError: print("offline")'); rc=$?
[ $rc = 0 ] && [ -e $S/a-normal.clean ] && grep -q "^PASS       I13" <<<"$out" && grep -q "^offline$" $S/a-normal.out && ok "A normal run: pre-check PASS shown, workload offline, cleanup marker" || bad "A ($rc)"
# B: pre-check fails in the namespace -> workload never starts
chmod 0755 $R
$RUN offline b-precheck 60 -- python3 -c 'open("/home/darts-test/ran","w").write("x")' >/tmp/b.txt; rc=$?
chmod 0750 $R
[ $rc = 97 ] && [ ! -e /home/darts-test/ran ] && [ -e $S/b-precheck.clean ] && grep -q "workload NOT started" /tmp/b.txt && ok "B failed pre-check: workload not started (exit 97), cleanup marker" || bad "B ($rc)"
# C: time limit
t0=$(date +%s); $RUN offline c-timeout 3 -- sleep 600 >/tmp/c.txt; rc=$?; t=$(( $(date +%s) - t0 ))
[ $rc = 124 ] && [ $t -lt 40 ] && [ "$(alive)" = 0 ] && [ -e $S/c-timeout.clean ] && ok "C time limit: exit 124 after ${t}s, no sandbox process, cleanup marker" || bad "C ($rc, ${t}s)"
# D: signal to the wrapper (cancellation)
$RUN offline d-signal 600 -- sleep 600 >/tmp/d.txt & W=$!; sleep 4; kill -TERM $W; wait $W; rc=$?
[ $rc = 3 ] && [ "$(alive)" = 0 ] && [ -e $S/d-signal.clean ] && grep -q "interrupted" /tmp/d.txt && ok "D SIGTERM (cancellation): exit 3, cleaned, marker" || bad "D ($rc)"
# E: abnormal exit of the workload
$RUN offline e-abnormal 60 -- python3 -c 'import os,signal; os.kill(os.getpid(), signal.SIGKILL)' >/dev/null; rc=$?
[ $rc != 0 ] && [ -e $S/e-abnormal.clean ] && [ "$(alive)" = 0 ] && ok "E workload killed by SIGKILL: non-zero exit ($rc), cleaned, marker" || bad "E ($rc)"
# F: daemon left behind
$RUN offline f-daemon 60 -- python3 -c 'import subprocess; subprocess.Popen(["sleep","600"], start_new_session=True)' >/dev/null; rc=$?
[ $rc = 0 ] && [ "$(alive)" = 0 ] && [ -e $S/f-daemon.clean ] && ok "F detached daemon: killed, no sandbox process, marker" || bad "F ($rc)"
# G: wrapper itself SIGKILLed -> no marker -> cleanup_verify refuses (and the workflow uploads nothing)
python3 -I /opt/darts-ci/cleanup_verify.py >/tmp/g0.txt; rc0=$?
$RUN offline g-killed 600 -- sleep 600 >/dev/null & W=$!; sleep 4; kill -KILL $W; wait $W 2>/dev/null
python3 -I /opt/darts-ci/cleanup_verify.py >/tmp/g.txt; rc=$?
[ $rc0 = 0 ] && [ $rc = 1 ] && [ ! -e $S/g-killed.clean ] && grep -q "without verified cleanup" /tmp/g.txt && [ "$(alive)" = 0 ] && ok "G wrapper SIGKILLed: marker missing, cleanup_verify exit 1 (before: exit 0)" || bad "G ($rc0/$rc)"
# H: refuses to start while a sandbox process is alive
runuser -u darts-test -- sleep 60 & sleep 1
$RUN offline h-alive 60 -- true >/tmp/h.txt; rc=$?
[ $rc = 2 ] && grep -q "alive before start" /tmp/h.txt && ok "H refuses to start while a sandbox process is alive" || bad "H ($rc)"
pkill -KILL -u darts-test
# K (revision 28): the real exit status is recorded only after verified cleanup, and read back by cleanup_verify
python3 -I /opt/darts-ci/cleanup_verify.py --status-json /tmp/k-status.json --steps a-normal,c-timeout,d-signal,g-killed >/dev/null; kr=$?
python3 -c 'import json,sys; s=json.load(open("/tmp/k-status.json"))["steps"]
want={"a-normal":{"rc":0,"clean":True},"c-timeout":{"rc":124,"clean":True},"d-signal":{"rc":3,"clean":True},"g-killed":{"rc":None,"clean":False}}
sys.exit(0 if s==want else 1)' && ok "K run status: a=0, timeout=124, signal=3, SIGKILLed wrapper=none (cleanup_verify exit $kr)" || bad "K"
rm -f /tmp/k-status.json
# I/J (revision 26): pgrep cannot determine the state -> NOT VERIFIED, no marker. /usr/bin/pgrep is swapped for a
# failing script in this throwaway container only, and restored right after.
cp -p /usr/bin/pgrep /tmp/pgrep.real
printf '#!/bin/bash\nexit 3\n' > /usr/bin/pgrep
$RUN offline i-pgrep-start 60 -- true >/tmp/i.txt; rc=$?
[ $rc = 2 ] && grep -q "NOT VERIFIED (pgrep failed); not starting" /tmp/i.txt && [ ! -e $S/i-pgrep-start.started ] && ok "I pgrep error before start: refused (exit 2), nothing started" || bad "I ($rc)"
echo 0 > /tmp/pgrep.n
printf '#!/bin/bash\nn=$(cat /tmp/pgrep.n); echo $((n+1)) > /tmp/pgrep.n\n[ "$n" -lt 1 ] && exec /tmp/pgrep.real "$@"\nexit 2\n' > /usr/bin/pgrep
$RUN offline j-pgrep-cleanup 60 -- true >/tmp/j.txt; rc=$?
python3 -I /opt/darts-ci/cleanup_verify.py >/tmp/j2.txt; rc2=$?
cp -p /tmp/pgrep.real /usr/bin/pgrep
[ $rc = 2 ] && grep -q "CLEANUP NOT VERIFIED (process detection failed)" /tmp/j.txt && [ ! -e $S/j-pgrep-cleanup.clean ] && [ $rc2 = 1 ] && grep -q "NOT VERIFIED" /tmp/j2.txt \
  && ok "J pgrep error during cleanup: exit 2, no marker; cleanup_verify NOT VERIFIED (exit 1)" || bad "J ($rc/$rc2)"
cmp -s /usr/bin/pgrep /tmp/pgrep.real || bad "pgrep not restored"

# restore
kill $RP 2>/dev/null; pkill -u runnerx; sleep 1
cp /tmp/hosts.itest /etc/hosts
for ip in 169.254.169.254 168.63.129.16; do iptables -D OUTPUT -m owner --uid-owner darts-test -d $ip -j REJECT 2>/dev/null; done
userdel -r darts-test 2>/dev/null; userdel -r runnerx 2>/dev/null; rm -rf /opt/darts-ci /var/lib/darts-ci "$T"; [ -n "$JL" ] && rm -f "$JL"
echo "integration: $fails failure(s)"; exit $(( fails > 0 ))
