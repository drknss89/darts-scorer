#!/usr/bin/env bash
# PR #40 acceptance, PHASE 1 with an ALLOWLISTED ROOT FILESYSTEM (ChatGPT reviews 7667630526 / 7668040572).
# Run as root in Claude's workspace container:
#   bash run_phase1_allowlisted.sh                   # preflight, then resolver harness + QA self-tests
#   bash run_phase1_allowlisted.sh --preflight-only  # command validation only (never an acceptance result)
# The tests run as the unprivileged user accrun after pivot_root into an empty tmpfs root that contains ONLY:
#   /usr (read-only bind: binaries, libraries, python), the usr-merged /bin /lib /lib64 /sbin symlinks,
#   /opt/node22 (read-only), a generated minimal /etc (+ read-only copies of ld.so cache/config, alternatives and the
#   java config, which hold no secrets), a fresh /dev (null zero random urandom), a fresh /proc, an empty /tmp,
#   /work (read-only: the exact candidate checkout, the harness, the preflight) and /work/home (empty, accrun's HOME).
# Own net + mount + PID namespaces: no network route, no host processes, the old root is detached.
# rev 2 (review 7668170114): F10 every setup step fails closed (inner shell errexit; test exits captured explicitly);
# F11 the complete self-test dependency set (.github/ci, .github/qa-selftest, .github/ci-tests, .github/workflows and
# .github/QA-REFERENCE.md: 28 files; rev 3 adds the reference + 3 workflows the reference test reads) is pinned by
# sha256 with file-set equality before anything runs; F12 an EXIT trap preserves the evidence, removes the work and
# root directories and the accrun account only if this run created it, and verifies they are gone. rev 3: the work dir
# is deleted only after every evidence copy is verified against the sanitized source (else kept, exit 5).
# The self-test test_real_logs_shape needs a recorded rules log that does not exist in the clean root: it must be the
# only skip, and it is reported as NOT RUN, never counted as a pass.
set -euo pipefail
CAND=b5f92918beab186b27648e1c48a59b220d9574f5        # PR #40 head under acceptance
HARN=b2cae83cc77c38fb77740c5d4b52ac134738ba5a        # qa/acceptance/pr40, harness rev 2 (sha256 6888ff68…)
MODE=${1:-full}
abort() { echo "ABORT: $*"; exit 3; }
[ "$(id -u)" = 0 ] || abort "must run as root"

W=$(mktemp -d /var/tmp/acc-XXXXXX); chmod 755 "$W"; R="$W.root"; mkdir -m 700 "$R"
EVID=$(mktemp -d /var/tmp/acc-evidence-XXXXXX); MADE_USER=0
cleanup() {
  rc=$?; set +e; cd /
  ev=1
  for f in phase1.txt SHA256SUMS MANIFEST; do
    [ -f "$W/$f" ] || continue
    sed "s#$W#<work>#g" "$W/$f" > "$EVID/$f"
    a=$(sed "s#$W#<work>#g" "$W/$f" | sha256sum | cut -d" " -f1); b=$(sha256sum < "$EVID/$f" | cut -d" " -f1)
    if [ -s "$EVID/$f" ] && [ "$a" = "$b" ]; then echo "evidence $f sha256 $b"; else ev=0; echo "EVIDENCE COPY FAILED: $f"; fi
  done
  if [ "$ev" = 1 ]; then rm -rf "$W"; else echo "work dir kept: $W"; fi
  rmdir "$R" 2>/dev/null
  [ "$MADE_USER" = 1 ] && userdel accrun
  ok=$ev; [ -e "$W" ] && ok=0; [ -e "$R" ] && ok=0; [ "$MADE_USER" = 1 ] && id accrun >/dev/null 2>&1 && ok=0
  if [ "$ok" = 1 ]; then echo "CLEANUP OK: work and root dirs removed; account $(if [ "$MADE_USER" = 1 ]; then echo "removed (created by this run)"; elif id accrun >/dev/null 2>&1; then echo "pre-existing, kept"; else echo "none created"; fi); evidence in $EVID"
  else echo "CLEANUP FAILED"; [ "$rc" = 0 ] && rc=5; fi
  exit "$rc"
}
trap cleanup EXIT
cd "$W"
echo "== environment"; uname -r; python3 --version; git --version
echo "== exact checkout"
GITENV=(env -i PATH=/usr/bin:/bin HOME=/nonexistent GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null GIT_TERMINAL_PROMPT=0)
"${GITENV[@]}" git clone -q --no-checkout https://github.com/drknss89/darts-scorer.git cand
"${GITENV[@]}" git -C cand fetch -q origin "$CAND" "$HARN"
"${GITENV[@]}" git -C cand -c advice.detachedHead=false checkout -q --detach "$CAND"
[ "$(git -C cand rev-parse HEAD)" = "$CAND" ] || abort "candidate checkout is not $CAND"
[ -z "$(git -C cand status --porcelain --ignored)" ] || abort "candidate checkout not clean"
git -C cand show "$HARN:acceptance/accept_pr40_resolver.py" > harness.py
cat > SHA256SUMS <<'EOF'
6888ff68ae02c9716b4acbde6ac8a058d0fd56f9e24e26513c695fae722bb873  harness.py
200a411ad35991d2a891cd6b8e728b08ff5ea740a26ee66b3160c55803fcaac5  cand/.github/ci/qa_request.py
20773f588f362c131091c105cbd7a33305244bc73c49ffa49992be62971481f8  cand/.github/ci/qa_report.py
EOF
sha256sum -c --strict SHA256SUMS || abort "sha256 mismatch"
echo "== self-test dependency manifest (F11)"
cat > MANIFEST <<'EOF'
d7b2eb9de0206b863d1fb54ad589937e9266fe0883a63917e74b78dbfc52b841  cand/.github/QA-REFERENCE.md
2b8a30772136e57d1814d27904fcc7ce642342b1da4766d1dba290cdbfb7ca20  cand/.github/workflows/emulator-deps-prepare.yml
30e2027a95d8aae450259b86dbe2f0c2bef12d0a897aa3b77edf9da78113685c  cand/.github/workflows/emulator-tests.yml
081c09a6e400ed0cfbe0778163f8b206b0d096ce9f335499e3ca6d0a61d941d9  cand/.github/workflows/qa-tests.yml
2fc29e9a43adc26886e596b378c420cdc96f9b098405e626e20103ddf7a8b8b5  cand/.github/ci-tests/BINARIES-PROPOSED.md
8abfa6db372ab0e623e0db97dbb61d3fe13d0b9d33a98eb7dcbe484b3f07ee59  cand/.github/ci-tests/r0/package-lock.json
8e97e0ca57b03e409e146d5a9ba78c8e8616f8386430ec3c7ec00cc6d8f84c87  cand/.github/ci-tests/requirements.txt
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
129c35811f1df2628619c72990bff80bc29d7ec8ed6c274809e99a7fa4427ec5  cand/.github/qa-selftest/C1.1-R3-to-QA.diff
a84b230e750822d60bdaaa56ff2ae440030c5a889755181f5ea6095293c014d4  cand/.github/qa-selftest/integration_qa.sh
0759ebf074e6b96ec7e5c6b1f495ef071766a48defea156610583bdcec9c42e8  cand/.github/qa-selftest/test_qa_tools.py
EOF
sha256sum -c --strict --quiet MANIFEST || abort "self-test dependency digest mismatch"
[ "$(git -C cand ls-tree -r "$CAND" -- .github/ci .github/qa-selftest .github/ci-tests .github/workflows .github/QA-REFERENCE.md | awk '$1 != "100644" || $2 != "blob"' | wc -l)" = 0 ] || abort "non-regular entry in the self-test dependency set"
diff <(git -C cand ls-tree -r --name-only "$CAND" -- .github/ci .github/qa-selftest .github/ci-tests .github/workflows .github/QA-REFERENCE.md | sed 's#^#cand/#' | LC_ALL=C sort) \
     <(awk '{print $2}' MANIFEST | LC_ALL=C sort) >/dev/null || abort "self-test dependency set differs from the manifest"
[ ! -e cand/.github/inspect ] || abort "unexpected .github/inspect (emulator_runner would import from it)"
echo "manifest: $(wc -l < MANIFEST) files, digests and file set match"
if ! id accrun >/dev/null 2>&1; then useradd -M -d /nonexistent -s /usr/sbin/nologin accrun; MADE_USER=1; fi
AU=$(id -u accrun); AG=$(id -g accrun)
mkdir -m 700 home; chown accrun:accrun home
cat > preflight.py <<'PY'
import os, socket, stat, sys
def fail(m): sys.exit("PREFLIGHT FAIL: " + m)
TOP = {"bin", "dev", "etc", "lib", "lib64", "opt", "proc", "sbin", "tmp", "usr", "work"}
top = set(os.listdir("/"))
if top != TOP: fail("root entries differ: extra %d, missing %d" % (len(top - TOP), len(TOP - top)))
if os.listdir("/opt") != ["node22"]: fail("/opt holds more than node22")
st = dict(l.split(":", 1) for l in open("/proc/self/status") if ":" in l)
if os.getuid() == 0 or os.geteuid() == 0: fail("root")
if st["NoNewPrivs"].strip() != "1": fail("no_new_privs not set")
if not st["CapEff"].strip() == st["CapPrm"].strip() == st["CapInh"].strip() == st["CapBnd"].strip() == "0000000000000000": fail("capabilities")
if sorted(os.environ) != ["HOME", "LANG", "PATH", "TMPDIR"]: fail("environment keys %s" % sorted(os.environ))
h = os.environ["HOME"]; hs = os.stat(h)
if not (h == "/work/home" and hs.st_uid == os.getuid() and stat.S_IMODE(hs.st_mode) == 0o700 and os.listdir(h) == []): fail("HOME not clean")
fds = sorted(int(x) for x in os.listdir("/proc/self/fd") if os.path.exists("/proc/self/fd/" + x))
if fds != [0, 1, 2]: fail("descriptors %s" % fds)
if os.readlink("/proc/self/fd/0") != "/dev/null": fail("stdin is not /dev/null")
pids = [p for p in os.listdir("/proc") if p.isdigit()]
if len(pids) > 6: fail("PID namespace: %d processes visible" % len(pids))
ifs = [l.split(":")[0].strip() for l in open("/proc/self/net/dev").read().splitlines()[2:]]
if ifs != ["lo"]: fail("interfaces")
if open("/proc/self/net/route").read().splitlines()[1:]: fail("IPv4 routes")
if os.path.exists("/proc/self/net/ipv6_route") and [l for l in open("/proc/self/net/ipv6_route") if not l.rstrip().endswith(" lo")]: fail("IPv6 routes")
if open("/proc/self/net/unix").read().splitlines()[1:]: fail("unix sockets in this network namespace")
# every mount must be one this script made (the old root is detached; nothing from the host is reachable)
ALLOWED = {"/": "tmpfs", "/usr": None, "/opt/node22": None, "/dev": "tmpfs", "/dev/null": None, "/dev/zero": None,
           "/dev/random": None, "/dev/urandom": None, "/proc": "proc", "/tmp": "tmpfs", "/work": None, "/work/home": None, "/etc": None}
mps = []
for line in open("/proc/self/mountinfo"):
    f = line.split(); i = f.index("-"); mps.append((f[4], f[5].split(","), f[i + 1]))
for mp, opts, typ in mps:
    if mp not in ALLOWED: fail("unexpected mount (%s)" % typ)
    if ALLOWED[mp] and typ != ALLOWED[mp]: fail("mount type at an allowlisted point")
    if mp in ("/usr", "/opt/node22", "/work", "/etc") and "ro" not in opts: fail("read-only bind is writable")
if sorted(set(m for m, _, _ in mps)) != sorted(ALLOWED): fail("allowlisted mounts missing")
for d, ds, fs in os.walk("/work/cand"):
    for n in [d] + [os.path.join(d, f) for f in fs]:
        if os.lstat(n).st_uid != 0 or os.access(n, os.W_OK): fail("candidate tree writable or not root-owned")
for p in ("/work/harness.py", "/work/preflight.py", "/usr", "/etc", "/opt/node22"):
    if os.access(p, os.W_OK): fail("writable: %s" % p)
creds = socks = 0
EXACT = {".runner", ".netrc", "hosts.yml", ".git-credentials", ".docker", "config.json.gh", ".credentials", "gitconfig"}
def err(e):
    if not isinstance(e, PermissionError): fail("filesystem scan error (%s)" % e.__class__.__name__)
for d, ds, fs in os.walk("/", onerror=err):
    ds[:] = [x for x in ds if os.path.join(d, x) not in ("/proc", "/dev")]
    for n in fs + ds:
        if n in EXACT or n.startswith(".credentials"): creds += 1
    for n in fs:
        try:
            if stat.S_ISSOCK(os.lstat(os.path.join(d, n)).st_mode): socks += 1
        except OSError: pass
if creds: fail("%d credential-named entries" % creds)
if socks: fail("%d socket files" % socks)
for h in ("140.82.112.3", "1.1.1.1", "2606:4700:4700::1111"):
    try: socket.create_connection((h, 443), 3); fail("network reachable")
    except OSError: pass
print("PREFLIGHT OK phase1 allowlisted root: top=%s mounts=%d (all script-made; /usr /opt/node22 /work read-only) uid=%d "
      "NoNewPrivs=1 caps=0 env=HOME,LANG,PATH,TMPDIR home=clean fds=0,1,2 stdin=/dev/null pids=%d ifaces=lo routes=0 "
      "unix_sockets=0 credential-names=0 sockets=0 candidate=read-only network=unreachable"
      % (",".join(sorted(TOP)), len(mps), os.getuid(), len(pids)), flush=True)
PY
chown -R root:root cand harness.py preflight.py SHA256SUMS; chmod -R go-w,a+rX cand harness.py preflight.py
sha256sum preflight.py

echo "== phase 1 (allowlisted root; accrun; own net + mount + pid namespaces)"
set +e
unshare --net --mount --pid --fork --propagation private -- env -i PATH=/usr/sbin:/usr/bin:/sbin:/bin W="$W" R="$R" AU="$AU" AG="$AG" MODE="$MODE" bash -euo pipefail -c '
  mount -t tmpfs -o mode=755 tmpfs "$R"
  robind() { mkdir -p "$2"; mount --bind "$1" "$2" && mount -o remount,bind,ro,nosuid,nodev "$2"; }
  robind /usr "$R/usr"; mkdir -p "$R/opt"; robind /opt/node22 "$R/opt/node22"
  for l in bin lib lib64 sbin; do ln -s "usr/$l" "$R/$l"; done
  mkdir -p "$R/etc" "$R/dev" "$R/proc" "$R/tmp" "$R/work"
  cp -a /etc/ld.so.cache /etc/ld.so.conf /etc/ld.so.conf.d /etc/alternatives /etc/java-21-openjdk "$R/etc/"
  if [ -e /etc/java ]; then cp -a /etc/java "$R/etc/"; fi
  printf "root:x:0:0::/nonexistent:/usr/sbin/nologin\naccrun:x:%s:%s::/work/home:/usr/sbin/nologin\n" "$AU" "$AG" > "$R/etc/passwd"
  printf "root:x:0:\naccrun:x:%s:\n" "$AG" > "$R/etc/group"
  printf "passwd: files\ngroup: files\nhosts: files\n" > "$R/etc/nsswitch.conf"
  printf "127.0.0.1 localhost\n::1 localhost\n" > "$R/etc/hosts"
  chmod -R go-w "$R/etc"; mount --bind "$R/etc" "$R/etc"; mount -o remount,bind,ro "$R/etc"
  mount -t tmpfs -o mode=755,nosuid tmpfs "$R/dev"
  for d in null zero random urandom; do touch "$R/dev/$d"; mount --bind "/dev/$d" "$R/dev/$d"; done
  mount -t tmpfs -o mode=1777,nosuid,nodev tmpfs "$R/tmp"
  robind "$W" "$R/work"; mount --bind "$W/home" "$R/work/home"
  mkdir "$R/.old"; cd "$R"; pivot_root . .old
  mount -t proc proc /proc; umount -l /.old; rmdir /.old
  cd /work
  RUN="setpriv --reuid=$AU --regid=$AG --clear-groups --no-new-privs --inh-caps=-all --bounding-set=-all env -i PATH=/opt/node22/bin:/usr/local/bin:/usr/bin:/bin LANG=C.UTF-8 TMPDIR=/tmp HOME=/work/home"
  $RUN python3 -I /work/preflight.py </dev/null
  if [ "$MODE" = "--preflight-only" ]; then echo "preflight only: no tests run"; exit 0; fi
  h=0; $RUN python3 -I /work/harness.py --candidate-dir /work/cand \
    --expect-request-sha256 200a411ad35991d2a891cd6b8e728b08ff5ea740a26ee66b3160c55803fcaac5 \
    --expect-report-sha256 20773f588f362c131091c105cbd7a33305244bc73c49ffa49992be62971481f8 </dev/null > /tmp/acceptance.log 2>&1 || h=$?
  echo "harness exit=$h"; cat /tmp/acceptance.log
  s=0; (cd /work/cand && $RUN python3 -I .github/qa-selftest/test_qa_tools.py -v </dev/null) > /tmp/selftests.log 2>&1 || s=$?
  echo "selftests exit=$s"; grep -E "^(Ran|OK|FAILED)|skipped|^(FAIL|ERROR):" /tmp/selftests.log || true
  sk=$(grep -c "\.\.\. skipped" /tmp/selftests.log || true)
  if [ "$s" = 0 ] && grep -qx "Ran 123 tests in .*" /tmp/selftests.log && grep -qx "OK (skipped=1)" /tmp/selftests.log && [ "$sk" = 1 ] \
     && grep -q "^test_real_logs_shape .*\.\.\. skipped .no recorded rules log here.$" /tmp/selftests.log; then
    echo "selftests: 123 run, 122 passed, 1 NOT RUN (test_real_logs_shape: no recorded rules log in the clean root; not counted as a pass)"
  else echo "selftests: unexpected result or skip set"; [ "$s" = 0 ] && s=6; fi
  echo "selftests verdict=$s"
' </dev/null > "$W/phase1.txt" 2>&1
p1=$?
set -e
cat "$W/phase1.txt"
[ "$p1" = 0 ] || abort "phase 1 (exit $p1)"
grep -q "^PREFLIGHT OK phase1 allowlisted root" "$W/phase1.txt" || abort "phase 1 preflight did not report OK"
[ "$MODE" = "--preflight-only" ] && { echo "== workdir $W (preflight only)"; exit 0; }
h=$(grep -o "harness exit=[0-9]*" "$W/phase1.txt" | cut -d= -f2); s=$(grep -o "selftests verdict=[0-9]*" "$W/phase1.txt" | cut -d= -f2)
echo "== workdir $W"
[ "$h" = 0 ] && [ "$s" = 0 ] && { echo "PHASE 1: harness and self-tests exit 0"; exit 0; }
echo "PHASE 1: harness=$h selftests=$s"; exit 1
