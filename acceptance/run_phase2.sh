#!/usr/bin/env bash
# PR #40 acceptance, PHASE 2 (root sandbox integration) on a fresh GitHub-hosted VM (owner decision 2026-12-13,
# option 1: free, disposable, real root). Called by .github/workflows/qa-phase2-acceptance.yml (permissions: {},
# no secrets, no actions). Everything is fetched by exact SHA over anonymous HTTPS, verified, then the test runs as
# root in its own network + mount namespace with: no network route, a sanitised environment, and empty tmpfs over
# every place that holds runner state, credentials or sockets. Aborts on any failed preflight.
set -euo pipefail
CAND=b5f92918beab186b27648e1c48a59b220d9574f5        # PR #40 head under acceptance
abort() { echo "ABORT: $*"; exit 3; }
[ "$(id -u)" = 0 ] || abort "must run as root (sudo)"

W=/opt/acc-p2; rm -rf "$W"; mkdir -p "$W"; cd "$W"
echo "== environment"; uname -r; . /etc/os-release; echo "$PRETTY_NAME"; /usr/bin/python3 --version; git --version
echo "== exact checkout (anonymous HTTPS, no credentials)"
env -i PATH=/usr/bin:/bin HOME=/nonexistent GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null GIT_TERMINAL_PROMPT=0 \
  git clone -q --no-checkout https://github.com/drknss89/darts-scorer.git cand
env -i PATH=/usr/bin:/bin HOME=/nonexistent GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null GIT_TERMINAL_PROMPT=0 \
  git -C cand fetch -q origin "$CAND"
git -C cand -c advice.detachedHead=false checkout -q --detach "$CAND"
[ "$(git -C cand rev-parse HEAD)" = "$CAND" ] || abort "candidate checkout is not $CAND"
[ -z "$(git -C cand status --porcelain --ignored)" ] || abort "candidate checkout not clean"
cat > SHA256SUMS <<'EOF'
200a411ad35991d2a891cd6b8e728b08ff5ea740a26ee66b3160c55803fcaac5  cand/.github/ci/qa_request.py
20773f588f362c131091c105cbd7a33305244bc73c49ffa49992be62971481f8  cand/.github/ci/qa_report.py
EOF
sha256sum -c --strict SHA256SUMS || abort "sha256 mismatch"
( cd cand && sha256sum .github/qa-selftest/integration_qa.sh .github/ci/* .github/ci-tests/targets.json )   # printed for the record
chown -R root:root "$W"; chmod -R go-w "$W"

echo "== container boundary evidence (outside the test namespace; names only)"
echo "credential-like variables in this step's environment (names only, NOT passed on): $(env | cut -d= -f1 | grep -iE 'token|secret|key|pass|cred' | sort | tr '\n' ' ')"
echo "sockets before hiding: $(find / -xdev \( -path /proc -o -path /sys \) -prune -o -type s -print 2>/dev/null | wc -l)"

echo "== phase 2 (root; own net + mount namespaces; hidden runner state)"
set +e
unshare --net --mount --propagation private -- env -i PATH=/usr/sbin:/usr/bin:/sbin:/bin LANG=C.UTF-8 DARTS_CI_INTEGRATION=1 W="$W" bash -uo pipefail -c '
  for d in /home /mnt /run /root /tmp /srv /media /etc/sudoers.d; do
    [ -d "$d" ] && { mount -t tmpfs -o mode=755,nosuid,nodev tmpfs "$d" || { echo "ABORT: cannot hide $d"; exit 4; }; }
  done
  chmod 1777 /tmp; chmod 700 /root
  ifs=$(tail -n +3 /proc/self/net/dev | cut -d: -f1 | tr -d " " | tr "\n" " ")
  [ "$ifs" = "lo " ] || { echo "ABORT: interfaces in the namespace: $ifs"; exit 4; }
  [ "$(tail -n +2 /proc/self/net/route | wc -l)" = 0 ] || { echo "ABORT: IPv4 routes present"; exit 4; }
  if [ -e /proc/self/net/ipv6_route ]; then [ "$(grep -vc " lo$" /proc/self/net/ipv6_route)" = 0 ] || { echo "ABORT: IPv6 routes present"; exit 4; }; fi
  [ "$(env | cut -d= -f1 | sort | tr "\n" " ")" = "DARTS_CI_INTEGRATION LANG PATH PWD SHLVL W _ " ] || { echo "ABORT: environment: $(env | cut -d= -f1 | tr "\n" " ")"; exit 4; }
  for s in /var/run/docker.sock /run/docker.sock /run/containerd/containerd.sock; do [ -e "$s" ] && { echo "ABORT: runtime socket $s visible"; exit 4; }; done
  creds=$(find / -xdev \( -path /proc -o -path /sys -o -path "$W" \) -prune -o \( -name ".credentials*" -o -name ".runner" -o -name ".netrc" -o -name "hosts.yml" -o -name ".git-credentials" \) -print 2>/dev/null | head -5)
  [ -z "$creds" ] || { echo "ABORT: credential files visible: $creds"; exit 4; }
  socks=$(find / -xdev \( -path /proc -o -path /sys \) -prune -o -type s -print 2>/dev/null | head -5)
  [ -z "$socks" ] || { echo "ABORT: unix sockets visible: $socks"; exit 4; }
  [ "$(tail -n +2 /proc/self/net/unix | wc -l)" = 0 ] || { echo "ABORT: unix sockets in this network namespace"; exit 4; }
  python3 -I -c "import socket,sys
for h in (\"140.82.112.3\",\"1.1.1.1\",\"2606:4700:4700::1111\"):
    try: socket.create_connection((h,443),3); sys.exit(\"network reachable: \"+h)
    except OSError: pass" || { echo "ABORT: network"; exit 4; }
  echo "PREFLIGHT OK phase2: root in own net+mount ns, ifaces=lo routes=0 env=DARTS_CI_INTEGRATION,LANG,PATH,W runner-state=hidden credential-files=0 sockets=0 network=unreachable"
  cd "$W/cand" && bash .github/qa-selftest/integration_qa.sh
' </dev/null 2>&1 | tee "$W/integration.log"
p2=${PIPESTATUS[0]}
set -e
grep -q "^PREFLIGHT OK phase2" "$W/integration.log" || abort "phase 2 preflight (exit $p2)"
echo "== result: integration exit=$p2"
grep -E "^(PASS|FAIL) |^integration QA" "$W/integration.log" || true
[ "$p2" = 0 ] && { echo "PHASE 2: integration exit 0"; exit 0; }
echo "PHASE 2: integration exit $p2"; exit 1
