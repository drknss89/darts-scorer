#!/usr/bin/env bash
# Revisions 25-28, C1.1: LOCAL integration demonstration of ci_sandbox.sh / ci_run.sh / cleanup_verify.py (NOT a
# GitHub-hosted runner). Opt-in and destructive to the machine it runs on (creates users, /usr/lib/darts-ci,
# /var/lib/darts-ci, /etc/hosts entries, iptables rules, and C1.1: temporarily gives /opt, /usr/local/bin, /usr/share
# and /usr/lib/jvm the hosted image's mode 0777); it restores all of that at the end. Run only in a throwaway
# container, as root:   DARTS_CI_INTEGRATION=1 bash integration_ci_run.sh
# Hosted-permission reproduction (C1.1): the hosted ubuntu-24.04 image runs `chmod -R 777` on /opt, /usr/share,
# /usr/local/bin, /usr/lib/jvm (actions/runner-images build scripts; /opt observed in run 48165005558). This script
# reproduces the TOP-LEVEL modes of those directories (not recursively), which is what the ancestor checks, the
# planting scenarios and I15 exercise.
set -uo pipefail
[ "${DARTS_CI_INTEGRATION:-}" = 1 ] && [ "$(id -u)" = 0 ] || { echo "skipped (opt-in, root only)"; exit 0; }
HERE="$(cd "$(dirname "$0")" && pwd)"; CI="$HERE/../ci"
fails=0; ok() { echo "PASS $1"; }; bad() { echo "FAIL $1"; fails=$((fails+1)); }
TL=/usr/lib/darts-ci; S=/var/lib/darts-ci; PY=(/usr/bin/python3 -I -S)
HOSTED=(/opt /usr/local/bin /usr/share /usr/lib/jvm); declare -A MODE0
for d in "${HOSTED[@]}" /usr/lib; do MODE0[$d]=$(stat -c %a "$d"); done
cp /etc/hosts /tmp/hosts.itest; JL=""; TW=""; CANARIES=(/usr/local/bin/python3 /usr/local/bin/cat /usr/local/bin/timeout)
restore_sys() {
  for d in "${!MODE0[@]}"; do chmod "${MODE0[$d]}" "$d"; done
  for c in "${CANARIES[@]}"; do if [ -e "$c.itest-canary" ]; then rm -f "$c" "$c.itest-canary"; [ -e "$c.itest-orig" ] || [ -L "$c.itest-orig" ] && mv "$c.itest-orig" "$c"; fi; done
  [ -e /tmp/pgrep.real ] && cp -p /tmp/pgrep.real /usr/bin/pgrep
  [ -n "$TW" ] && chmod "$TW" /usr/bin/timeout
}
undo_sandbox() {   # remove everything a (partial) sandbox setup may have created
  pkill -KILL -u darts-test 2>/dev/null; sleep 0.5
  cp /tmp/hosts.itest /etc/hosts
  for ip in 169.254.169.254 168.63.129.16; do while iptables -D OUTPUT -m owner --uid-owner darts-test -d $ip -j REJECT 2>/dev/null; do :; done; done
  userdel -r darts-test 2>/dev/null; rm -rf /opt/darts-ci "$TL" "$S"
}
trap 'restore_sys' EXIT
if ! ls -d /usr/lib/jvm/temurin-21-jdk-* >/dev/null 2>&1; then JL=/usr/lib/jvm/temurin-21-jdk-itest; ln -s "$(ls -d /usr/lib/jvm/java-21-openjdk-* | head -n1)" "$JL"; fi
useradd -m runnerx; R=/home/runnerx; runuser -u runnerx -- mkdir -p $R/work/_temp/_github_workflow $R/work/ws
runuser -u runnerx -- sh -c "echo {} > $R/work/_temp/_github_workflow/event.json"
T=$(mktemp -d); chmod 0755 "$T"; mkdir -p $T/trusted/.github/ci $T/trusted/.github/ci-tests $T/r0/.git $T/i4/.git $T/old/.github/ci $T/old/.github/ci-tests
for f in "$CI"/*; do [ -f "$f" ] && cp "$f" $T/trusted/.github/ci/; done
cp "$HERE/../inspect/lockfile_review.py" $T/trusted/.github/ci/; cp "$HERE/../ci-tests/targets.json" $T/trusted/.github/ci-tests/
printf '[remote "origin"]\n\turl = https://github.com/drknss89/darts-scorer\n' | tee $T/r0/.git/config > $T/i4/.git/config
SBX=(bash $T/trusted/.github/ci/ci_sandbox.sh runnerx $T/trusted /home/darts-test/w --deny $R --deny $R/work/ws --deny $R/work/_temp
     --deny $R/work/_temp/_github_workflow/event.json --src $T/r0 --src $T/i4)

# ---- hosted-image permissions (top level) -------------------------------------------------------------------------
for d in "${HOSTED[@]}"; do chmod 0777 "$d"; done

# L: the merged C1 layout reproduces the hosted failure (run 48165005558) exactly
C1=17943c79166289b8d3bad39ec0be99b4abd87632
GR="$(git -C "$HERE" rev-parse --show-toplevel)"
if git -C "$GR" cat-file -e $C1 2>/dev/null; then
  for f in $(git -C "$GR" ls-tree --name-only $C1 .github/ci/); do git -C "$GR" show $C1:$f > $T/old/$f; done
  git -C "$GR" show $C1:.github/ci-tests/targets.json > $T/old/.github/ci-tests/targets.json
  out=$(bash $T/old/.github/ci/ci_sandbox.sh runnerx $T/old /home/darts-test/w --deny $R --src $T/r0 2>&1); rc=$?
  [ $rc = 1 ] && grep -q "^TRUSTED-PATH FAIL ancestor /opt writable by group/others$" <<<"$out" && grep -q "NOT verified (1 failed, 0 inconclusive)" <<<"$out" \
    && ok "L merged C1 under hosted /opt 0777: same failure as the hosted run (exit 1, 'ancestor /opt writable by group/others')" || bad "L ($rc)"
  undo_sandbox
else bad "L (merged C1 commit not available locally)"; fi

# M: P2 preflight stops BEFORE any system change (untrusted ancestor; untrusted program in the closure)
chmod 0775 /usr/lib; out=$("${SBX[@]}" 2>&1); rc=$?; chmod "${MODE0[/usr/lib]}" /usr/lib
! id darts-test >/dev/null 2>&1 && [ ! -e $TL ] && [ ! -e $S ] && cmp -s /etc/hosts /tmp/hosts.itest && [ $rc = 2 ] \
  && grep -q "TRUSTED-PATH FAIL ancestor /usr/lib writable by group/others" <<<"$out" && grep -q "stopped at stage 1/8" <<<"$out" \
  && ok "M1 preflight: /usr/lib 0775 -> stopped at stage 1/8, no user, no tool or state dir, /etc/hosts unchanged" || { bad "M1 ($rc)"; undo_sandbox; }
TW=$(stat -c %a /usr/bin/timeout); chmod g+w /usr/bin/timeout; out=$("${SBX[@]}" 2>&1); rc=$?; chmod "$TW" /usr/bin/timeout; TW=""
! id darts-test >/dev/null 2>&1 && [ ! -e $TL ] && [ $rc = 2 ] && grep -q "EXEC-TRUST FAIL /usr/bin/timeout writable by group/others" <<<"$out" \
  && ok "M2 preflight: a group-writable program in the root closure -> stopped at stage 1/8, nothing changed" || { bad "M2 ($rc)"; undo_sandbox; }
useradd -M darts-test; out=$("${SBX[@]}" 2>&1); rc=$?; userdel darts-test
[ $rc = 2 ] && grep -q "user darts-test already exists" <<<"$out" && grep -q "stopped at stage 1/8 (exit 2)" <<<"$out" && ok "M3 partial-setup report: fixed stage line" || bad "M3 ($rc)"

# the corrected setup succeeds with the hosted permissions in place
out=$("${SBX[@]}" 2>&1); rc=$?
[ $rc = 0 ] && [ -f $S/exec-closure.json ] && [ "$(stat -c '%U %a' $S/exec-closure.json)" = "root 600" ] && "${PY[@]}" $TL/trusted_path.py $TL >/dev/null \
  && ok "S sandbox setup under hosted permissions: tools in $TL verified, closure recorded root-only" || { bad "S ($rc): $out"; }
runuser -u runnerx -- sleep 900 & RP=$!
RUN="/usr/bin/bash $TL/ci_run.sh"
alive() { pgrep -u darts-test | wc -l; }

# A: normal offline run; pre-check (I13, I15) in the same namespace shown publicly; marker written
out=$($RUN offline a-normal 60 -- python3 -c 'import socket
try: socket.create_connection(("1.1.1.1",443),timeout=2); print("NET")
except OSError: print("offline")'); rc=$?
[ $rc = 0 ] && [ -e $S/a-normal.clean ] && grep -q "^PASS       I13" <<<"$out" && grep -q "^PASS       I15 only the allowlisted mounts are writable" <<<"$out" && grep -q "^offline$" $S/a-normal.out \
  && ok "A normal offline run: pre-check PASS (I13, I15) shown, workload offline, cleanup marker" || bad "A ($rc)"
# A2: online run now also has its in-namespace pre-check (I8/I9 + I15)
out=$($RUN online a2-online 120 -- true); rc=$?
grep -q "^PASS       I15 shared paths refuse writes" <<<"$out" && grep -qE "^(PASS|FAIL|UNVERIFIED) +I8" <<<"$out" && [ -e $S/a2-online.clean ] \
  && ok "A2 online step: in-namespace pre-check with I15 shown (exit $rc; I8/I9 depend on this container's network)" || bad "A2 ($rc)"
# B: pre-check fails in the namespace -> workload never starts
chmod 0755 $R
$RUN offline b-precheck 60 -- python3 -c 'open("/home/darts-test/ran","w").write("x")' >/tmp/b.txt; rc=$?
chmod 0750 $R
[ $rc = 97 ] && [ ! -e /home/darts-test/ran ] && [ -e $S/b-precheck.clean ] && grep -q "workload NOT started" /tmp/b.txt && ok "B failed pre-check: workload not started (exit 97), cleanup marker" || bad "B ($rc)"
# C: time limit
t0=$(date +%s); $RUN offline c-timeout 3 -- sleep 600 >/tmp/c.txt; rc=$?; t=$(( $(date +%s) - t0 ))
[ $rc = 124 ] && [ $t -lt 60 ] && [ "$(alive)" = 0 ] && [ -e $S/c-timeout.clean ] && ok "C time limit: exit 124 after ${t}s, no sandbox process, cleanup marker" || bad "C ($rc, ${t}s)"
# D: signal to the wrapper (cancellation)
$RUN offline d-signal 600 -- sleep 600 >/tmp/d.txt & W=$!; sleep 6; kill -TERM $W; wait $W; rc=$?
[ $rc = 3 ] && [ "$(alive)" = 0 ] && [ -e $S/d-signal.clean ] && grep -q "interrupted" /tmp/d.txt && ok "D SIGTERM (cancellation): exit 3, cleaned, marker" || bad "D ($rc)"
# E: abnormal exit of the workload
$RUN offline e-abnormal 60 -- python3 -c 'import os,signal; os.kill(os.getpid(), signal.SIGKILL)' >/dev/null; rc=$?
[ $rc != 0 ] && [ -e $S/e-abnormal.clean ] && [ "$(alive)" = 0 ] && ok "E workload killed by SIGKILL: non-zero exit ($rc), cleaned, marker" || bad "E ($rc)"
# F: daemon left behind
$RUN offline f-daemon 60 -- python3 -c 'import subprocess; subprocess.Popen(["sleep","600"], start_new_session=True)' >/dev/null; rc=$?
[ $rc = 0 ] && [ "$(alive)" = 0 ] && [ -e $S/f-daemon.clean ] && ok "F detached daemon: killed, no sandbox process, marker" || bad "F ($rc)"
# G: wrapper itself SIGKILLed -> no marker -> cleanup_verify refuses (and the workflow uploads nothing)
"${PY[@]}" $TL/cleanup_verify.py >/tmp/g0.txt; rc0=$?
$RUN offline g-killed 600 -- sleep 600 >/dev/null & W=$!; sleep 6; kill -KILL $W; wait $W 2>/dev/null
"${PY[@]}" $TL/cleanup_verify.py >/tmp/g.txt; rc=$?
[ $rc0 = 0 ] && [ $rc = 1 ] && [ ! -e $S/g-killed.clean ] && grep -q "without verified cleanup" /tmp/g.txt && [ "$(alive)" = 0 ] && ok "G wrapper SIGKILLed: marker missing, cleanup_verify exit 1 (before: exit 0)" || bad "G ($rc0/$rc)"
# H: refuses to start while a sandbox process is alive
runuser -u darts-test -- sleep 60 & sleep 1
$RUN offline h-alive 60 -- true >/tmp/h.txt; rc=$?
[ $rc = 2 ] && grep -q "alive before start" /tmp/h.txt && ok "H refuses to start while a sandbox process is alive" || bad "H ($rc)"
pkill -KILL -u darts-test; sleep 0.5

# N: planting into the hosted image's 0777 directories is impossible from the sandbox (P4), online and offline
for m in online offline; do
  $RUN $m n-plant-$m 60 -- bash -c 'for p in /usr/local/bin/python3 /usr/local/bin/cat /usr/local/bin/timeout /opt/x /usr/share/x /usr/lib/jvm/x; do
    if echo "#!/bin/sh" > $p 2>/dev/null; then echo "WROTE $p"; else echo "refused $p"; fi; done' >/dev/null; rc=$?
  [ $rc = 0 ] && ! grep -q WROTE $S/n-plant-$m.out && [ "$(grep -c '^refused' $S/n-plant-$m.out)" = 6 ] && [ ! -e /opt/x ] && [ ! -e /usr/local/bin/cat ] \
    && ok "N1 $m: writes to 0777 /usr/local/bin, /opt, /usr/share, /usr/lib/jvm refused (read-only view)" || bad "N1 $m ($rc)"
done
# N2: even if a program WERE planted (simulated by root, i.e. with P4 bypassed), no root or runner-side step runs it.
for c in "${CANARIES[@]}"; do : > "$c.itest-canary"; if [ -e "$c" ] || [ -L "$c" ]; then mv "$c" "$c.itest-orig"; fi
  printf '#!/bin/sh\ntouch /tmp/itest-canary-ran\nexit 0\n' > "$c"; chmod 0755 "$c"; done
rm -f /tmp/itest-canary-ran
sudo -n python3 -c pass 2>/dev/null; legacy=$([ -e /tmp/itest-canary-ran ] && echo ran || echo no); rm -f /tmp/itest-canary-ran
$RUN offline n2-root 60 -- true >/dev/null; r1=$?
"${PY[@]}" $TL/cleanup_verify.py >/dev/null 2>&1
/usr/bin/sudo /usr/bin/cat /etc/hostname >/dev/null; /usr/bin/sudo /usr/bin/python3 -I -S -c pass
[ "$legacy" = ran ] && [ $r1 = 0 ] && [ ! -e /tmp/itest-canary-ran ] \
  && ok "N2 planted /usr/local/bin/{python3,cat,timeout}: the C1 form 'sudo python3' runs it (risk reproduced); C1.1 absolute calls never do" || bad "N2 (legacy=$legacy, $r1)"
for c in "${CANARIES[@]}"; do rm -f "$c" "$c.itest-canary"; if [ -e "$c.itest-orig" ] || [ -L "$c.itest-orig" ]; then mv "$c.itest-orig" "$c"; fi; done

# O: I15 negative cases (each detected; nothing else changed)
o1=$(runuser -u darts-test -- env -i HOME=/home/darts-test PATH=/usr/bin "${PY[@]}" $TL/ci_isolation_check.py --config $TL/isolation.json 2>&1); r=$?
[ $r != 0 ] && grep -q "^FAIL       I15 only the allowlisted mounts are writable" <<<"$o1" && grep -q "^FAIL       I15 shared paths refuse writes" <<<"$o1" \
  && ok "O1 I15 outside the read-only namespace: FAIL (writable mounts and a written 0777 path detected)" || bad "O1 ($r)"
o2=$(/usr/bin/unshare --mount --fork -- /usr/bin/bash -c "mount --make-rprivate /; cd /home/darts-test; /usr/bin/setpriv --reuid=darts-test --regid=darts-test --clear-groups --no-new-privs --inh-caps=-all --bounding-set=-all /usr/bin/env -i HOME=/home/darts-test PATH=/usr/bin ${PY[*]} $TL/ci_isolation_check.py --config $TL/isolation.json" 2>&1); r=$?
[ $r != 0 ] && grep -q "^FAIL       I15 only the allowlisted mounts are writable" <<<"$o2" && ok "O2 I15 in a private namespace WITHOUT the read-only view: FAIL" || bad "O2 ($r)"
O=$(stat -L -c %i /proc/self/ns/mnt); o3=$("${PY[@]}" $TL/sandbox_fs.py online /home/darts-test "$O" 2>&1); r=$?
[ $r = 1 ] && grep -q "REFUSED (not in a private mount namespace)" <<<"$o3" && touch /opt/.o3 && rm -f /opt/.o3 \
  && ok "O3 sandbox_fs.py refuses to run in the outer mount namespace (host mounts untouched)" || bad "O3 ($r)"
o4=$(/usr/bin/unshare --mount --fork -- /usr/bin/bash -c "mount --make-rshared /; ${PY[*]} $TL/sandbox_fs.py online /home/darts-test $O" 2>&1); r=$?
[ $r = 1 ] && grep -q "REFUSED (mount propagation not private)" <<<"$o4" && ok "O4 sandbox_fs.py refuses while mount propagation is shared (nothing made read-only)" || bad "O4 ($r)"
out=$($RUN offline o5-userns 60 -- bash -c 'unshare -Urm sh -c "mount -o remount,rw / 2>/dev/null || mount -o remount,bind,rw / 2>/dev/null; touch /opt/u && echo WROTE || echo refused"' 2>&1); rc=$?
[ ! -e /opt/u ] && ! grep -q WROTE $S/o5-userns.out && ok "O5 a new user namespace cannot make the read-only view writable (locked mounts)" || bad "O5 ($rc)"
rm -f /opt/u

# P: tampering after setup is refused before use
chmod o+w $TL/emulator_runner.py; $RUN offline p1 60 -- true >/tmp/p1.txt; r1=$?; chmod 0644 $TL/emulator_runner.py
TW=$(stat -c %a /usr/bin/timeout); chmod g+w /usr/bin/timeout; $RUN offline p2 60 -- true >/tmp/p2.txt; r2=$?; chmod "$TW" /usr/bin/timeout; TW=""
[ $r1 = 2 ] && grep -q "trusted tools NOT verified" /tmp/p1.txt && [ $r2 = 2 ] && grep -q "root execution closure NOT verified" /tmp/p2.txt && [ ! -e $S/p1.started ] && [ ! -e $S/p2.started ] \
  && ok "P tool file or root program made writable after setup: refused before start (exit 2)" || bad "P ($r1/$r2)"

# Q: normal workload compatibility in the read-only view (both modes)
for m in online offline; do
  $RUN $m q-work-$m 300 -- bash -c 'set -e
    /usr/bin/python3 -m venv /home/darts-test/w/venv-'$m' && /home/darts-test/w/venv-'$m'/bin/python -m pip --version >/dev/null && echo venv
    /usr/bin/python3 -c "import multiprocessing as m; l=m.Lock(); l.acquire(); l.release(); print(\"shm\")"
    "$JAVA_HOME/bin/java" -version 2>/dev/null && echo java
    t=$(mktemp); echo x > $t && echo tmp; echo y > /dev/null && echo devnull
    /usr/bin/python3 -c "import socket,threading; s=socket.socket(); s.bind((\"127.0.0.1\",0)); s.listen(); p=s.getsockname()[1]; threading.Thread(target=lambda: s.accept()[0].sendall(b\"ok\")).start(); c=socket.create_connection((\"127.0.0.1\",p)); print(\"loopback\" if c.recv(2)==b\"ok\" else \"no\")"
    mkdir -p /home/darts-test/w/cache && echo keep > /home/darts-test/w/cache/k && echo home' >/dev/null; rc=$?
  n=$(grep -cE '^(venv|shm|java|tmp|devnull|loopback|home)$' $S/q-work-$m.out)
  [ $rc = 0 ] && [ "$n" = 7 ] && ok "Q $m normal workload: venv+pip, /dev/shm semaphores, Java, /tmp, /dev/null, loopback sockets, home writes" || bad "Q $m ($rc, $n/7)"
done
$RUN offline q-persist 60 -- bash -c 'cat /home/darts-test/w/cache/k; ls -A /tmp | wc -l' >/dev/null
[ "$(head -n1 $S/q-persist.out)" = keep ] && [ "$(sed -n 2p $S/q-persist.out)" = 0 ] && ok "Q2 home persists between steps; /tmp is fresh per step" || bad "Q2"

# K (revision 28): the real exit status is recorded only after verified cleanup, and read back by cleanup_verify
"${PY[@]}" $TL/cleanup_verify.py --status-json /tmp/k-status.json --steps a-normal,c-timeout,d-signal,g-killed >/dev/null; kr=$?
python3 -c 'import json,sys; s=json.load(open("/tmp/k-status.json"))["steps"]
want={"a-normal":{"rc":0,"clean":True},"c-timeout":{"rc":124,"clean":True},"d-signal":{"rc":3,"clean":True},"g-killed":{"rc":None,"clean":False}}
sys.exit(0 if s==want else 1)' && ok "K run status: a=0, timeout=124, signal=3, SIGKILLed wrapper=none (cleanup_verify exit $kr)" || bad "K"
rm -f /tmp/k-status.json
# I/J (revision 26): pgrep cannot determine the state -> NOT VERIFIED, no marker. Swapping /usr/bin/pgrep (throwaway
# container only, restored right after) now ALSO breaks the root execution closure (C1.1), which refuses first;
# either refusal is acceptable and the observed one is asserted. J exercises ci_lib.sh's cleanup path directly.
cp -p /usr/bin/pgrep /tmp/pgrep.real
printf '#!/bin/bash\nexit 3\n' > /usr/bin/pgrep
$RUN offline i-pgrep-start 60 -- true >/tmp/i.txt; rc=$?
cp -p /tmp/pgrep.real /usr/bin/pgrep
[ $rc = 2 ] && grep -qE "NOT VERIFIED \(pgrep failed\); not starting|root execution closure NOT verified" /tmp/i.txt && [ ! -e $S/i-pgrep-start.started ] && ok "I pgrep replaced/failing before start: refused (exit 2), nothing started" || bad "I ($rc)"
( . $TL/ci_lib.sh; PKILL=/usr/bin/pkill; POLL_SLEEP=0; PGREP=/tmp/fake-pgrep; printf '#!/bin/bash\nexit 2\n' > $PGREP; chmod +x $PGREP
  cleanup_marker /tmp/j-mark 2; exit $? ); jr=$?
[ $jr = 2 ] && [ ! -e /tmp/j-mark ] && ok "J pgrep error during cleanup (ci_lib.sh): NOT VERIFIED (2), no marker" || bad "J ($jr)"
rm -f /tmp/fake-pgrep /tmp/j-mark
cmp -s /usr/bin/pgrep /tmp/pgrep.real && rm -f /tmp/pgrep.real || bad "pgrep not restored"

# restore
kill $RP 2>/dev/null; pkill -u runnerx; sleep 1
undo_sandbox; userdel -r runnerx 2>/dev/null; rm -rf "$T"; [ -n "$JL" ] && rm -f "$JL"
restore_sys
for d in "${!MODE0[@]}"; do [ "$(stat -c %a "$d")" = "${MODE0[$d]}" ] || bad "mode of $d not restored"; done
echo "integration: $fails failure(s)"; exit $(( fails > 0 ))
