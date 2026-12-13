#!/usr/bin/env bash
# PR #40 acceptance run (ChatGPT review 7667434944, F-4). Run as root in the disposable Claude workspace container:
#   bash run_acceptance.sh
# Aborts on any failed preflight. Test exit statuses are recorded and returned, never masked.
set -euo pipefail
CAND=b5f92918beab186b27648e1c48a59b220d9574f5        # PR #40 head under acceptance
HARN=b2cae83cc77c38fb77740c5d4b52ac134738ba5a        # qa/acceptance/pr40, harness rev 2
abort() { echo "ABORT: $*"; exit 3; }

W=$(mktemp -d /tmp/acc-XXXXXX); chmod 755 "$W"; cd "$W"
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
chmod -R a+rX "$W"
id accrun >/dev/null 2>&1 || useradd -M -d /nonexistent -s /usr/sbin/nologin accrun

# ---- Phase 1: unprivileged, network-isolated. Preflight, harness and self-tests share ONE network namespace.
echo "== phase 1 (accrun, own network namespace)"
set +e
unshare --net -- env -i PATH=/opt/node22/bin:/usr/local/bin:/usr/bin:/bin LANG=C.UTF-8 W="$W" bash -uo pipefail -c '
  ifs=$(tail -n +3 /proc/self/net/dev | cut -d: -f1 | tr -d " " | tr "\n" " ")
  [ "$ifs" = "lo " ] || { echo "ABORT: interfaces in the namespace: $ifs"; exit 4; }
  [ "$(tail -n +2 /proc/self/net/route | wc -l)" = 0 ] || { echo "ABORT: IPv4 routes present"; exit 4; }
  [ ! -s /proc/self/net/ipv6_route ] || [ "$(grep -vc " lo$" /proc/self/net/ipv6_route)" = 0 ] || { echo "ABORT: IPv6 routes present"; exit 4; }
  RUN="setpriv --reuid=accrun --regid=accrun --clear-groups --no-new-privs env -i PATH=/opt/node22/bin:/usr/local/bin:/usr/bin:/bin LANG=C.UTF-8 TMPDIR=/tmp"
  $RUN python3 -I -c "
import os, socket, sys
st = dict(l.split(\":\", 1) for l in open(\"/proc/self/status\") if \":\" in l)
assert os.getuid() != 0 and os.geteuid() != 0, \"root\"
assert st[\"NoNewPrivs\"].strip() == \"1\", \"no_new_privs not set\"
assert st[\"CapEff\"].strip() == \"0000000000000000\", \"capabilities present\"
assert sorted(os.environ) == [\"LANG\", \"PATH\", \"TMPDIR\"], sorted(os.environ)
assert os.path.isdir(os.path.join(sys.argv[1], \"cand\")) and not os.access(os.path.join(sys.argv[1], \"cand\"), os.W_OK), \"candidate writable or missing\"
for h in (\"140.82.112.3\", \"1.1.1.1\"):
    try: socket.create_connection((h, 443), 3); sys.exit(\"network reachable\")
    except OSError: pass
print(\"PREFLIGHT OK uid=%d NoNewPrivs=1 CapEff=0 env=LANG,PATH,TMPDIR ifaces=lo routes=0 candidate read-only\" % os.getuid())
" "$W" || { echo "ABORT: preflight"; exit 4; }
  $RUN python3 -I "$W/harness.py" --candidate-dir "$W/cand" \
    --expect-request-sha256 200a411ad35991d2a891cd6b8e728b08ff5ea740a26ee66b3160c55803fcaac5 \
    --expect-report-sha256 20773f588f362c131091c105cbd7a33305244bc73c49ffa49992be62971481f8 > "$W/acceptance.log" 2>&1
  echo "harness exit=$?"
  (cd "$W/cand" && $RUN python3 -I .github/qa-selftest/test_qa_tools.py -v) > "$W/selftests.log" 2>&1
  echo "selftests exit=$?"
' | tee "$W/phase1.txt"
p1=${PIPESTATUS[0]}
set -e
[ "$p1" = 0 ] || abort "phase 1 preflight (exit $p1)"
grep -q "^PREFLIGHT OK" "$W/phase1.txt" || abort "phase 1 preflight did not report OK"

# ---- Phase 2: root sandbox integration (needs root by design: creates the C1.1 sandbox users and namespaces in this
# container and restores them). Sanitised environment, own network + mount namespace, boundary evidence first.
echo "== phase 2 (root, sanitised env, own network + mount namespace)"
echo "-- container boundary evidence"
echo "pid1 cgroup: $(head -1 /proc/1/cgroup)"; findmnt -rno TARGET,FSTYPE | grep -vE "^/(proc|sys|dev)" || true
for s in /var/run/docker.sock /run/docker.sock /run/containerd/containerd.sock; do [ -e "$s" ] && abort "container runtime socket $s present"; done
echo "session credential variables (names only), NOT passed to phase 2: $(env | cut -d= -f1 | grep -iE 'token|secret|key_id|access_key|askpass' | sort | tr '\n' ' ')"
set +e
(cd "$W/cand" && unshare --net --mount --propagation private -- env -i PATH=/usr/sbin:/usr/bin:/sbin:/bin LANG=C.UTF-8 DARTS_CI_INTEGRATION=1 bash -uo pipefail -c '
  ifs=$(tail -n +3 /proc/self/net/dev | cut -d: -f1 | tr -d " " | tr "\n" " ")
  [ "$ifs" = "lo " ] || { echo "ABORT: interfaces in the namespace: $ifs"; exit 4; }
  [ "$(tail -n +2 /proc/self/net/route | wc -l)" = 0 ] || { echo "ABORT: IPv4 routes present"; exit 4; }
  [ "$(env | cut -d= -f1 | sort | tr "\n" " ")" = "DARTS_CI_INTEGRATION LANG PATH PWD SHLVL _ " ] || { echo "ABORT: environment: $(env | cut -d= -f1 | tr "\n" " ")"; exit 4; }
  echo "PREFLIGHT OK root integration: ifaces=lo routes=0 env=DARTS_CI_INTEGRATION,LANG,PATH"
  bash .github/qa-selftest/integration_qa.sh
') > "$W/integration.log" 2>&1
p2=$?
set -e
grep -q "^PREFLIGHT OK root integration" "$W/integration.log" || abort "phase 2 preflight: $(head -3 "$W/integration.log")"

echo "== results"
cat "$W/phase1.txt"; echo "integration exit=$p2"
echo "-- acceptance.log"; cat "$W/acceptance.log"
echo "-- self-tests"; grep -E "^(Ran|OK|FAILED)" "$W/selftests.log"; grep -E "skipped" "$W/selftests.log" || true
echo "-- integration"; grep -E "^(PASS|FAIL) |^integration QA" "$W/integration.log"
echo "== workdir $W"
h=$(grep -o "harness exit=[0-9]*" "$W/phase1.txt" | cut -d= -f2); s=$(grep -o "selftests exit=[0-9]*" "$W/phase1.txt" | cut -d= -f2)
[ "$h" = 0 ] && [ "$s" = 0 ] && [ "$p2" = 0 ] && { echo "ACCEPTANCE RUN: all exits 0"; exit 0; }
echo "ACCEPTANCE RUN: harness=$h selftests=$s integration=$p2"; exit 1
