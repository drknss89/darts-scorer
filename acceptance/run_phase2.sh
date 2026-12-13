#!/usr/bin/env bash
# PR #40 acceptance, PHASE 2 (root sandbox integration) on a fresh GitHub-hosted VM (owner decision 2026-12-13,
# option 1), revision 2 (ChatGPT review 7667768522, F6-F8). Called by qa-phase2-acceptance.yml only after that
# workflow verified THIS file's sha256. Trust statement (F8): the integration needs real root; root inside the test
# namespaces could undo mount or network isolation, so the guarantee rests on running ONLY pinned, reviewed code:
# the candidate is fetched by exact SHA and every file the integration executes or copies is sha256-pinned below.
set -euo pipefail
CAND=b5f92918beab186b27648e1c48a59b220d9574f5        # PR #40 head under acceptance
abort() { echo "ABORT: $*"; exit 3; }
[ "$(id -u)" = 0 ] || abort "must run as root (sudo)"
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
chown -R root:root "$W"; chmod -R go-w "$W"

echo "== boundary evidence before isolation (counts only)"
echo "credential-like environment variable names in this step: $(env | cut -d= -f1 | grep -ciE 'token|secret|key|pass|cred' || true) (none are passed on)"

echo "== phase 2 (root; own net + mount + pid namespaces, /proc remounted; runner state hidden)"
set +e
unshare --net --mount --pid --fork --mount-proc --propagation private -- \
  env -i PATH=/usr/sbin:/usr/bin:/sbin:/bin LANG=C.UTF-8 DARTS_CI_INTEGRATION=1 W="$W" bash -uo pipefail -c '
  # descriptors: keep only 0,1,2 (F8)
  for fd in $(ls /proc/$$/fd); do [ "$fd" -gt 2 ] && eval "exec $fd>&-" 2>/dev/null; done
  for d in /home /mnt /run /root /tmp /srv /media /etc/sudoers.d /var/run; do
    [ -d "$d" ] && [ ! -L "$d" ] && { mount -t tmpfs -o mode=755,nosuid,nodev tmpfs "$d" || { echo "ABORT: cannot hide $d"; exit 4; }; }
  done
  chmod 1777 /tmp; chmod 700 /root
  /usr/bin/python3 -I - <<"PY" || { echo "ABORT: preflight"; exit 4; }
import os, socket, sys
fail = lambda m: sys.exit("PREFLIGHT FAIL: " + m)
ifs = [l.split(":")[0].strip() for l in open("/proc/self/net/dev").read().splitlines()[2:]]
if ifs != ["lo"]: fail("interfaces %d" % len(ifs))
if open("/proc/self/net/route").read().splitlines()[1:]: fail("IPv4 routes")
if os.path.exists("/proc/self/net/ipv6_route") and [l for l in open("/proc/self/net/ipv6_route") if not l.rstrip().endswith(" lo")]: fail("IPv6 routes")
if sorted(os.environ) != ["DARTS_CI_INTEGRATION", "LANG", "PATH", "PWD", "SHLVL", "W", "_"]: fail("environment keys %s" % sorted(os.environ))
fds = sorted(int(x) for x in os.listdir("/proc/self/fd") if os.path.exists("/proc/self/fd/" + x))
if fds != [0, 1, 2]: fail("descriptors %s" % fds)
pids = [p for p in os.listdir("/proc") if p.isdigit()]
if len(pids) > 6: fail("PID namespace: %d processes visible" % len(pids))
for p in pids:
    try: c = open("/proc/%s/comm" % p).read().strip()      # process names, not command lines (which hold this text)
    except OSError: continue
    if c.startswith(("Runner.", "hosted-compute", "provjobd", "dockerd", "containerd")): fail("runner agent process visible")
if [l for l in open("/proc/self/net/unix").read().splitlines()[1:]]: fail("unix sockets in this network namespace")
# mount inventory (review 7667835608): every mount in this namespace must be allowlisted, one of the fresh tmpfs we
# mounted, or shadowed by one of those (mounted earlier beneath it, so unreachable). Only counts/types are printed.
HIDE = ("/home", "/mnt", "/run", "/root", "/tmp", "/srv", "/media", "/etc/sudoers.d")
VIRT = {"proc", "sysfs", "cgroup", "cgroup2", "devtmpfs", "devpts", "mqueue", "securityfs", "debugfs", "tracefs", "bpf",
        "pstore", "hugetlbfs", "configfs", "fusectl", "binfmt_misc", "efivarfs", "autofs"}
ms = []
for line in open("/proc/self/mountinfo"):
    f = line.split(); i = f.index("-")
    ms.append({"id": int(f[0]), "root": f[3], "mp": f[4].replace("\\040", " "), "type": f[i + 1]})
under = lambda mp, d: mp == d or mp.startswith(d.rstrip("/") + "/")
ours = {}
for m in ms:
    if m["mp"] in HIDE and m["type"] == "tmpfs" and m["root"] == "/": ours[m["mp"]] = max(ours.get(m["mp"], 0), m["id"])
if set(ours) != {d for d in HIDE if os.path.isdir(d)}: fail("fresh tmpfs mounts missing")
bad, shadowed = [], 0
for m in ms:
    mp, t = m["mp"], m["type"]
    if any(under(mp, d) and m["id"] < ours.get(d, 0) for d in HIDE): shadowed += 1; continue      # beneath our tmpfs
    if mp in ours and m["id"] == ours[mp]: continue
    if mp == "/" and m["root"] == "/": continue
    if any(under(mp, d) for d in ("/proc", "/sys", "/dev")) and (t in VIRT or (t == "tmpfs" and (under(mp, "/dev") or under(mp, "/sys/fs/cgroup")))): continue
    if t in VIRT and under(mp, "/proc"): continue
    if (under(mp, "/boot") and t in ("ext4", "vfat", "xfs") and m["root"] == "/") or (under(mp, "/snap") and t == "squashfs"): continue
    bad.append("%s on /%s" % (t, mp.strip("/").split("/")[0]))
if bad: fail("%d unexpected mount(s): %s" % (len(bad), ", ".join(sorted(set(bad)))[:200]))
# no pre-existing integration state (the run must start from a clean VM)
import pwd
for u in ("darts-test", "runnerx"):
    try: pwd.getpwnam(u); fail("user %s already exists" % u)
    except KeyError: pass
for pth in ("/usr/lib/darts-ci", "/var/lib/darts-ci", "/usr/lib/jvm/temurin-21-jdk-qa"):
    if os.path.lexists(pth): fail("pre-existing integration state")
# fail-closed filesystem scan: any walk error aborts; only counts are printed (F8)
EXACT = {".runner", ".netrc", "hosts.yml", ".git-credentials", ".docker", "config.json.gh", ".credentials"}   # exact names
PREFIX = (".credentials",)                                                                                  # .credentials*
def err(e): fail("filesystem scan error (%s)" % e.__class__.__name__)
dev = os.stat("/").st_dev; creds = socks = 0
for d, ds, fs in os.walk("/", onerror=err):
    ds[:] = [x for x in ds if os.path.join(d, x) not in ("/proc", "/sys", "/dev") and os.lstat(os.path.join(d, x)).st_dev == dev]
    for n in fs + ds:
        if n in EXACT or n.startswith(PREFIX): creds += 1
    for n in fs:
        try:
            import stat as S
            if S.S_ISSOCK(os.lstat(os.path.join(d, n)).st_mode): socks += 1
        except FileNotFoundError: pass
if creds: fail("%d credential-named file(s) visible" % creds)
if socks: fail("%d unix socket file(s) visible" % socks)
for h in ("140.82.112.3", "1.1.1.1", "2606:4700:4700::1111"):
    try: socket.create_connection((h, 443), 3); fail("network reachable")
    except OSError: pass
print("PREFLIGHT OK phase2: root; own net+mount+pid ns; ifaces=lo routes=0 env=allowlisted fds=0,1,2 pids=%d runner-agent=absent "
      "mounts=%d allowlisted (+%d shadowed) credential-files=0 sockets=0 network=unreachable no-prior-state" % (len(pids), len(ms) - shadowed, shadowed), flush=True)
PY
  cd "$W/cand" && bash .github/qa-selftest/integration_qa.sh
' </dev/null > "$W/integration.log" 2>&1
p2=$?
set -e
cat "$W/integration.log"
grep -q "^PREFLIGHT OK phase2" "$W/integration.log" || abort "phase 2 preflight (exit $p2)"
echo "== result: integration exit=$p2"
[ "$p2" = 0 ] && grep -q "^integration QA: all PASS" "$W/integration.log" && { echo "PHASE 2: integration exit 0, all PASS"; exit 0; }
echo "PHASE 2: integration exit $p2"; exit 1
