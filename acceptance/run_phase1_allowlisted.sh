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
set -euo pipefail
CAND=b5f92918beab186b27648e1c48a59b220d9574f5        # PR #40 head under acceptance
HARN=b2cae83cc77c38fb77740c5d4b52ac134738ba5a        # qa/acceptance/pr40, harness rev 2 (sha256 6888ff68…)
MODE=${1:-full}
abort() { echo "ABORT: $*"; exit 3; }
[ "$(id -u)" = 0 ] || abort "must run as root"

W=$(mktemp -d /var/tmp/acc-XXXXXX); chmod 755 "$W"; cd "$W"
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
id accrun >/dev/null 2>&1 || useradd -M -d /nonexistent -s /usr/sbin/nologin accrun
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
unshare --net --mount --pid --fork --propagation private -- env -i PATH=/usr/sbin:/usr/bin:/sbin:/bin W="$W" AU="$AU" AG="$AG" MODE="$MODE" bash -uo pipefail -c '
  R=/var/tmp/acc-newroot-$$; mkdir -p "$R"; mount -t tmpfs -o mode=755 tmpfs "$R"
  robind() { mkdir -p "$2"; mount --bind "$1" "$2" && mount -o remount,bind,ro,nosuid,nodev "$2"; }
  robind /usr "$R/usr"; mkdir -p "$R/opt"; robind /opt/node22 "$R/opt/node22"
  for l in bin lib lib64 sbin; do ln -s "usr/$l" "$R/$l"; done
  mkdir -p "$R/etc" "$R/dev" "$R/proc" "$R/tmp" "$R/work"
  cp -a /etc/ld.so.cache /etc/ld.so.conf /etc/ld.so.conf.d /etc/alternatives /etc/java-21-openjdk "$R/etc/" 2>/dev/null
  [ -e /etc/java ] && cp -a /etc/java "$R/etc/"
  printf "root:x:0:0::/nonexistent:/usr/sbin/nologin\naccrun:x:%s:%s::/work/home:/usr/sbin/nologin\n" "$AU" "$AG" > "$R/etc/passwd"
  printf "root:x:0:\naccrun:x:%s:\n" "$AG" > "$R/etc/group"
  printf "passwd: files\ngroup: files\nhosts: files\n" > "$R/etc/nsswitch.conf"
  printf "127.0.0.1 localhost\n::1 localhost\n" > "$R/etc/hosts"
  chmod -R go-w "$R/etc"; mount --bind "$R/etc" "$R/etc" && mount -o remount,bind,ro "$R/etc"
  mount -t tmpfs -o mode=755,nosuid tmpfs "$R/dev"
  for d in null zero random urandom; do touch "$R/dev/$d"; mount --bind "/dev/$d" "$R/dev/$d"; done
  mount -t tmpfs -o mode=1777,nosuid,nodev tmpfs "$R/tmp"
  robind "$W" "$R/work"; mount --bind "$W/home" "$R/work/home"
  mkdir "$R/.old"; cd "$R"; pivot_root . .old || { echo "ABORT: pivot_root"; exit 4; }
  mount -t proc proc /proc; umount -l /.old && rmdir /.old || { echo "ABORT: old root still attached"; exit 4; }
  cd /work
  RUN="setpriv --reuid=$AU --regid=$AG --clear-groups --no-new-privs --inh-caps=-all --bounding-set=-all env -i PATH=/opt/node22/bin:/usr/local/bin:/usr/bin:/bin LANG=C.UTF-8 TMPDIR=/tmp HOME=/work/home"
  $RUN python3 -I /work/preflight.py </dev/null || { echo "ABORT: preflight"; exit 4; }
  [ "$MODE" = "--preflight-only" ] && { echo "preflight only: no tests run"; exit 0; }
  $RUN python3 -I /work/harness.py --candidate-dir /work/cand \
    --expect-request-sha256 200a411ad35991d2a891cd6b8e728b08ff5ea740a26ee66b3160c55803fcaac5 \
    --expect-report-sha256 20773f588f362c131091c105cbd7a33305244bc73c49ffa49992be62971481f8 </dev/null > /tmp/acceptance.log 2>&1
  echo "harness exit=$?"; cat /tmp/acceptance.log
  (cd /work/cand && $RUN python3 -I .github/qa-selftest/test_qa_tools.py -v </dev/null) > /tmp/selftests.log 2>&1
  echo "selftests exit=$?"; grep -E "^(Ran|OK|FAILED)|skipped|^(FAIL|ERROR):" /tmp/selftests.log
' </dev/null > "$W/phase1.txt" 2>&1
p1=$?
set -e
cat "$W/phase1.txt"
[ "$p1" = 0 ] || abort "phase 1 (exit $p1)"
grep -q "^PREFLIGHT OK phase1 allowlisted root" "$W/phase1.txt" || abort "phase 1 preflight did not report OK"
[ "$MODE" = "--preflight-only" ] && { echo "== workdir $W (preflight only)"; exit 0; }
h=$(grep -o "harness exit=[0-9]*" "$W/phase1.txt" | cut -d= -f2); s=$(grep -o "selftests exit=[0-9]*" "$W/phase1.txt" | cut -d= -f2)
echo "== workdir $W"
[ "$h" = 0 ] && [ "$s" = 0 ] && { echo "PHASE 1: harness and self-tests exit 0"; exit 0; }
echo "PHASE 1: harness=$h selftests=$s"; exit 1
