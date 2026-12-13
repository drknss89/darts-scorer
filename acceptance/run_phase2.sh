#!/usr/bin/env bash
# PR #40 acceptance, PHASE 2 (root sandbox integration) on a fresh GitHub-hosted VM (owner decision 2026-12-13,
# option 1), revision 2 (ChatGPT review 7667768522, F6-F8). Called by qa-phase2-acceptance.yml only after that
# workflow verified THIS file's sha256. Trust statement (F8): the integration needs real root; root inside the test
# namespaces could undo mount or network isolation, so the guarantee rests on running ONLY pinned, reviewed code:
# the candidate is fetched by exact SHA and every file the integration executes or copies is sha256-pinned below.
set -euo pipefail
CAND=b5f92918beab186b27648e1c48a59b220d9574f5        # PR #40 head under acceptance
MODE=${1:-}                                          # rev 9: --full or --diagnostic (preflight only), nothing else
abort() { echo "ABORT: $*"; exit 3; }
[ "$(id -u)" = 0 ] || abort "must run as root (sudo)"
case "$MODE" in --full|--diagnostic) ;; *) abort "mode must be --full or --diagnostic";; esac
GITENV=(env -i PATH=/usr/bin:/bin HOME=/nonexistent GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null GIT_TERMINAL_PROMPT=0)

W=/opt/acc-p2; rm -rf "$W"; mkdir -p "$W"; cd "$W"
echo "== environment"; uname -r; . /etc/os-release; echo "$PRETTY_NAME"; /usr/bin/python3 --version; git --version
echo "== exact checkout (anonymous HTTPS, no credentials)"
"${GITENV[@]}" git clone -q --no-checkout https://github.com/drknss89/darts-scorer.git cand
"${GITENV[@]}" git -C cand fetch -q origin "$CAND"
"${GITENV[@]}" git -C cand -c advice.detachedHead=false checkout -q --detach "$CAND"
[ "$(git -C cand rev-parse HEAD)" = "$CAND" ] || abort "candidate checkout is not $CAND"
[ -z "$(git -C cand status --porcelain --ignored)" ] || abort "candidate checkout not clean"
# F7: every file the integration executes or copies, pinned (the full .github/ci set: no extra, none missing)
cat > SHA256SUMS <<'EOF'
36fdb590b32a84da9a104adb911f07e7b178f2a7b7c93b66b401736f9d5ff0f3  cand/.github/ci-tests/targets.json
05022eabcd30241d34846cd68e28da21d91acd1fd48e825264fde8a25d7bd8f3  cand/.github/ci/ci_isolation_check.py
1cd4a4b467e29bc43c3fd3125bd88f85ec3b20ce6a3eb8acb8b48c9f24017c51  cand/.github/ci/ci_lib.sh
e2eb9975f4b9c74d24de4d2957669eb88ae79c1247ea445187890c0eec7ebf16  cand/.github/ci/ci_run.sh
e3d1c16ef16b53dcd418bbe60728a7f90a46fd7c65b71883ee3dba8f5ee0a71f  cand/.github/ci/ci_sandbox.sh
f898a6a2562dcf3d068c4b24dfa687318e44907fff1522a579250b21e6665ea8  cand/.github/ci/ci_targets.py
7d8514e7a67432898dc6ccef977db5518a42d53963d18205a71e53d6246ff46d  cand/.github/ci/cleanup_verify.py
7302eae7b3972f5c48305aba6b3e291087d4dfb6e58142261459e0fdd325ede9  cand/.github/ci/emulator_runner.py
efb956a163d670d815a96716fa90a3a7b7027713af5e0bde0193cefb39efb8f0  cand/.github/ci/evidence_collect.py
77550050a4cb303adc770658c3e3384d8154111d26f2f472a6bfaf147484e5e3  cand/.github/ci/evidence_publish.py
0fe7f04b07fb55aae097639a95d15b2f3b023f5432cc90c00a62cc7e4f634dfd  cand/.github/ci/exec_trust.py
468b77a8ad0295484d00624b41467abc6fc3647edfed3c05273d3f482e982d09  cand/.github/ci/fetch_binaries.py
b3563443d39c48850c3f3c7990d82ae4fc3272ef7335416b8a6b9459529ffa97  cand/.github/ci/lockfile_review.py
0cac8ac7970875eac5c77dd94b332806d3eb7cc74cd6087db915bdf8253a3867  cand/.github/ci/netns_lo_up.py
20773f588f362c131091c105cbd7a33305244bc73c49ffa49992be62971481f8  cand/.github/ci/qa_report.py
200a411ad35991d2a891cd6b8e728b08ff5ea740a26ee66b3160c55803fcaac5  cand/.github/ci/qa_request.py
586c5405a0c2d0fb46fb911b9780e844342008af50dbf55a0514d52953b607cc  cand/.github/ci/sandbox_fs.py
181d567dc98af472c0049b72522e16d498718af29758404c947c0e9ab61ab432  cand/.github/ci/trusted_path.py
a84b230e750822d60bdaaa56ff2ae440030c5a889755181f5ea6095293c014d4  cand/.github/qa-selftest/integration_qa.sh
EOF
sha256sum -c --strict --quiet SHA256SUMS || abort "pinned digest mismatch"
[ "$(ls cand/.github/ci | sort | tr '\n' ' ')" = "$(grep -o 'cand/.github/ci/[^ ]*' SHA256SUMS | sed 's#cand/.github/ci/##' | sort | tr '\n' ' ')" ] \
  || abort ".github/ci file set differs from the pinned list"
echo "pinned inputs verified: $(wc -l < SHA256SUMS) files"
# the in-namespace preflight (pure Python, unit-tested by test_phase2_mounts.py), digest enforced before use
PREFLIGHT_SHA256=00fd1df9abdefd1587e8886ce05fec8307f4047bf42dbd2cecaa9f5c3c1a393c
install -m 644 "$(dirname "$(readlink -f "$0")")/phase2_preflight.py" "$W/phase2_preflight.py"
echo "$PREFLIGHT_SHA256  $W/phase2_preflight.py" | sha256sum -c --strict --quiet || abort "phase2_preflight.py digest"
chown -R root:root "$W"; chmod -R go-w "$W"

echo "== boundary evidence before isolation (counts only)"
echo "credential-like environment variable names in this step: $(env | cut -d= -f1 | grep -ciE 'token|secret|key|pass|cred' || true) (none are passed on)"

if [ "$MODE" = --diagnostic ]; then touch "$W/DIAGNOSTIC"; echo "== scope: DIAGNOSTIC (preflight only)"; else echo "== scope: FULL"; fi
echo "== phase 2 (root; own net + mount + pid namespaces, /proc remounted; runner state hidden)"
set +e
unshare --net --mount --pid --fork --propagation private -- \
  env -i PATH=/usr/sbin:/usr/bin:/sbin:/bin LANG=C.UTF-8 DARTS_CI_INTEGRATION=1 W="$W" bash -uo pipefail -c '
  # rev 6: detach the host /proc WITH its submounts (binfmt_misc autofs) and mount a fresh one for this PID namespace
  umount -l /proc || { echo "ABORT: cannot detach host /proc"; exit 4; }
  mount -t proc -o nosuid,nodev,noexec proc /proc || { echo "ABORT: cannot mount /proc"; exit 4; }
  # descriptors: keep only 0,1,2 (F8)
  for fd in $(ls /proc/$$/fd); do [ "$fd" -gt 2 ] && eval "exec $fd>&-" 2>/dev/null; done
  for d in /home /mnt /run /root /tmp /srv /media /etc/sudoers.d /var/run /boot; do
    [ -d "$d" ] && [ ! -L "$d" ] && { mount -t tmpfs -o mode=755,nosuid,nodev tmpfs "$d" || { echo "ABORT: cannot hide $d"; exit 4; }; }
  done
  chmod 1777 /tmp; chmod 700 /root
  # rev 11: diagnostic runs 49139681568/49140912700 found a credential-named file in the image conda package cache
  # (area=/usr/share/miniconda/pkgs). The integration never uses conda: cover that one subtree, empty and READ-ONLY.
  if [ -d /usr/share/miniconda/pkgs ] && [ ! -L /usr/share/miniconda/pkgs ]; then
    mount -t tmpfs -o ro,mode=755,nosuid,nodev,noexec,size=64k tmpfs /usr/share/miniconda/pkgs || { echo "ABORT: cannot hide the conda package cache"; exit 4; }
  fi
  /usr/bin/python3 -I "$W/phase2_preflight.py" </dev/null || { echo "ABORT: preflight"; exit 4; }
  if [ -e "$W/DIAGNOSTIC" ]; then echo "diagnostic scope: preflight only, integration not started"; exit 0; fi
  cd "$W/cand" && bash .github/qa-selftest/integration_qa.sh
' </dev/null > "$W/integration.log" 2>&1
p2=$?
set -e
cat "$W/integration.log"
grep -q "^PREFLIGHT OK phase2" "$W/integration.log" || abort "phase 2 preflight (exit $p2)"
if [ "$MODE" = --diagnostic ]; then
  [ "$p2" = 0 ] || abort "diagnostic scope: namespace exit $p2"
  grep -qx "diagnostic scope: preflight only, integration not started" "$W/integration.log" || abort "diagnostic stop marker missing"
  grep -q "integration QA" "$W/integration.log" && abort "diagnostic scope but integration output present"
  echo "PHASE 2 DIAGNOSTIC: preflight OK; integration NOT run (diagnostic scope, never a pass)"; exit 2
fi
echo "== result: integration exit=$p2"
[ "$p2" = 0 ] && grep -q "^integration QA: all PASS" "$W/integration.log" && { echo "PHASE 2: integration exit 0, all PASS"; exit 0; }
echo "PHASE 2: integration exit $p2"; exit 1
