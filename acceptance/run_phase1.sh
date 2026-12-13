#!/usr/bin/env bash
# PR #40 acceptance, PHASE 1 ONLY (ChatGPT review 7667512187, F-5): unprivileged, network-, process- and
# filesystem-isolated. Run as root in Claude's workspace container:
#   bash run_phase1.sh                  # preflight, then harness + self-tests
#   bash run_phase1.sh --preflight-only # preflight only (command validation; never an acceptance result)
# Aborts on any failed preflight. Test exit statuses are recorded and returned, never masked.
set -euo pipefail
CAND=b5f92918beab186b27648e1c48a59b220d9574f5        # PR #40 head under acceptance
HARN=b2cae83cc77c38fb77740c5d4b52ac134738ba5a        # qa/acceptance/pr40, harness rev 2 (sha256 6888ff68…)
MODE=${1:-full}
abort() { echo "ABORT: $*"; exit 3; }

W=$(mktemp -d /var/tmp/acc-XXXXXX); chmod 755 "$W"; cd "$W"
echo "== environment"; uname -r; python3 --version; git --version
echo "== exact checkout"
git clone -q --no-checkout https://github.com/drknss89/darts-scorer.git cand
git -C cand fetch -q origin "$CAND" "$HARN"
git -C cand -c advice.detachedHead=false checkout -q --detach "$CAND"
[ "$(git -C cand rev-parse HEAD)" = "$CAND" ] || abort "candidate checkout is not $CAND"
[ -z "$(git -C cand status --porcelain --ignored)" ] || abort "candidate checkout not clean"
git -C cand show "$HARN:acceptance/accept_pr40_resolver.py" > harness.py
cat > SHA256SUMS <<'EOF'
6888ff68ae02c9716b4acbde6ac8a058d0fd56f9e24e26513c695fae722bb873  harness.py
200a411ad35991d2a891cd6b8e728b08ff5ea740a26ee66b3160c55803fcaac5  cand/.github/ci/qa_request.py
20773f588f362c131091c105cbd7a33305244bc73c49ffa49992be62971481f8  cand/.github/ci/qa_report.py
EOF
sha256sum -c --strict SHA256SUMS || abort "sha256 mismatch"
id accrun >/dev/null 2>&1 || useradd -M -d /nonexistent -s /usr/sbin/nologin accrun
chown -R root:root "$W/cand" "$W/harness.py"; chmod -R go-w,a+rX "$W/cand" "$W/harness.py"
mkdir -m 700 "$W/home"; chown accrun:accrun "$W/home"
cat > "$W/preflight.py" <<'PY'
import os, socket, stat, sys
W = sys.argv[1]
st = dict(l.split(":", 1) for l in open("/proc/self/status") if ":" in l)
assert os.getuid() != 0 and os.geteuid() != 0, "root"
assert st["NoNewPrivs"].strip() == "1", "no_new_privs not set"
assert st["CapEff"].strip() == st["CapPrm"].strip() == st["CapInh"].strip() == "0000000000000000", "capabilities present"
assert sorted(os.environ) == ["HOME", "LANG", "PATH", "TMPDIR"], sorted(os.environ)
h = os.environ["HOME"]; hs = os.stat(h)
assert h == os.path.join(W, "home") and hs.st_uid == os.getuid() and stat.S_IMODE(hs.st_mode) == 0o700 and os.listdir(h) == [], "HOME not clean"
fds = sorted(int(x) for x in os.listdir("/proc/self/fd")); fds = [f for f in fds if os.path.exists("/proc/self/fd/%d" % f)]
assert fds == [0, 1, 2], "inherited descriptors: %s" % fds
assert os.readlink("/proc/self/fd/0") == "/dev/null", "stdin is not /dev/null"
pids = [p for p in os.listdir("/proc") if p.isdigit()]
assert len(pids) <= 8, "PID namespace not isolated: %d processes visible" % len(pids)
for p in ("/home/claude", "/mnt/user-data", "/mnt/attach", "/run/sandbox-telemetry", "/opt/env-runner/.", "/root/.ccr", "/tmp/cc-socks"):
    assert not os.path.exists(p) or os.listdir(p) == [], "session path visible: %s" % p
for d in ("/tmp", "/home", "/mnt", "/srv"):
    assert not os.path.isdir(d) or os.listdir(d) == [], "%s not empty" % d
assert os.listdir("/run") in ([], ["mount"]) and (not os.path.isdir("/run/mount") or set(os.listdir("/run/mount")) <= {"utab"}), \
    "/run holds more than util-linux mount bookkeeping: %s" % os.listdir("/run")
unix = open("/proc/self/net/unix").read().splitlines()[1:]
assert unix == [], "unix sockets visible in this network namespace: %d" % len(unix)
for d, ds, fs in os.walk(os.path.join(W, "cand")):
    for n in [d] + [os.path.join(d, f) for f in fs]:
        assert os.lstat(n).st_uid == 0 and not os.access(n, os.W_OK), "candidate path writable or not root-owned: %s" % n
assert not os.access(os.path.join(W, "harness.py"), os.W_OK), "harness writable"
for h in ("140.82.112.3", "1.1.1.1", "2606:4700:4700::1111"):
    try: socket.create_connection((h, 443), 3); sys.exit("network reachable: %s" % h)
    except OSError: pass
print("PREFLIGHT OK uid=%d NoNewPrivs=1 caps=0 env=HOME,LANG,PATH,TMPDIR home=clean fds=0,1,2 pids=%d ifaces=lo routes=0 "
      "unix_sockets=0 session_paths=hidden candidate=read-only network=unreachable" % (os.getuid(), len(pids)), flush=True)
PY
chmod 644 "$W/preflight.py"

# Own network, mount and PID namespaces. Inside, as root BEFORE dropping privileges: empty tmpfs over every place that
# holds session state, credentials, outputs or sockets (/tmp /home /mnt /run /root /opt/env-runner /srv), so the
# unprivileged user cannot see the host files underneath; /proc is remounted for the new PID namespace.
echo "== phase 1 (accrun; own net + mount + pid namespaces; hidden session paths)"
set +e
unshare --net --mount --pid --fork --mount-proc --propagation private -- \
  env -i PATH=/opt/node22/bin:/usr/local/bin:/usr/bin:/bin LANG=C.UTF-8 W="$W" MODE="$MODE" bash -uo pipefail -c '
  for d in /tmp /home /mnt /run /root /opt/env-runner /srv; do
    [ -d "$d" ] && { mount -t tmpfs -o mode=755,nosuid,nodev tmpfs "$d" || { echo "ABORT: cannot hide $d"; exit 4; }; }
  done
  chmod 1777 /tmp
  ifs=$(tail -n +3 /proc/self/net/dev | cut -d: -f1 | tr -d " " | tr "\n" " ")
  [ "$ifs" = "lo " ] || { echo "ABORT: interfaces in the namespace: $ifs"; exit 4; }
  [ "$(tail -n +2 /proc/self/net/route | wc -l)" = 0 ] || { echo "ABORT: IPv4 routes present"; exit 4; }
  if [ -e /proc/self/net/ipv6_route ]; then [ "$(grep -vc " lo$" /proc/self/net/ipv6_route)" = 0 ] || { echo "ABORT: IPv6 routes present"; exit 4; }; fi
  RUN="setpriv --reuid=accrun --regid=accrun --clear-groups --no-new-privs env -i PATH=/opt/node22/bin:/usr/local/bin:/usr/bin:/bin LANG=C.UTF-8 TMPDIR=/tmp HOME=$W/home"
  $RUN python3 -I "$W/preflight.py" "$W" </dev/null || { echo "ABORT: preflight"; exit 4; }
  [ "$MODE" = "--preflight-only" ] && { echo "preflight only: no tests run"; exit 0; }
  $RUN python3 -I "$W/harness.py" --candidate-dir "$W/cand" \
    --expect-request-sha256 200a411ad35991d2a891cd6b8e728b08ff5ea740a26ee66b3160c55803fcaac5 \
    --expect-report-sha256 20773f588f362c131091c105cbd7a33305244bc73c49ffa49992be62971481f8 </dev/null > "$W/acceptance.log" 2>&1
  echo "harness exit=$?"
  (cd "$W/cand" && $RUN python3 -I .github/qa-selftest/test_qa_tools.py -v </dev/null) > "$W/selftests.log" 2>&1
  echo "selftests exit=$?"
' </dev/null | tee "$W/phase1.txt"
p1=${PIPESTATUS[0]}
set -e
[ "$p1" = 0 ] || abort "phase 1 (exit $p1)"
grep -q "^PREFLIGHT OK" "$W/phase1.txt" || abort "phase 1 preflight did not report OK"
[ "$MODE" = "--preflight-only" ] && { echo "== workdir $W (preflight only)"; exit 0; }

echo "== results"
cat "$W/phase1.txt"
echo "-- acceptance.log"; cat "$W/acceptance.log"
echo "-- self-tests"; grep -E "^(Ran|OK|FAILED)" "$W/selftests.log"; grep -E "skipped" "$W/selftests.log" || echo "(no skips)"
echo "== workdir $W"
h=$(grep -o "harness exit=[0-9]*" "$W/phase1.txt" | cut -d= -f2); s=$(grep -o "selftests exit=[0-9]*" "$W/phase1.txt" | cut -d= -f2)
[ "$h" = 0 ] && [ "$s" = 0 ] && { echo "PHASE 1: harness and self-tests exit 0"; exit 0; }
echo "PHASE 1: harness=$h selftests=$s"; exit 1
