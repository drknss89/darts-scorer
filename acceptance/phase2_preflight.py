#!/usr/bin/env python3
"""PR #40 acceptance phase 2: preflight INSIDE the test namespaces (root; own net + mount + pid namespaces).
Run by run_phase2.sh after it verified this file's sha256. Exit 0 only if every check passes; prints counts and mount
types, and (rev 9) a description of any refused entry from predeclared strings and integers only (area, name class,
capped depth, type, uid, size, known-candidate ID); never raw path text, path hashes or file contents. `classify` is pure and unit-tested (test_phase2_mounts.py).

Mount rule (review 7667900970): a mount is acceptable only if
  * it is VISIBLE at its mount point (the kernel's mnt_id of the opened path, from /proc/self/fdinfo) and allowlisted:
    "/" itself, one of our fresh empty tmpfs covers, kernel-virtual types under /proc /sys /dev, or a READ-ONLY
    /boot* or /snap/* mount; or
  * it is HIDDEN: its mount point is beneath one of our covers (or the cover itself, stacked below it), and it is not
    in the cover's subtree (parent chain), and the path through the cover cannot reach it (the cover is empty).
Mount ids are never compared for ordering. A mount whose visibility can't be established is rejected.
rev 6 (first hosted run 49136262285 failed closed here): the hosted image has a WRITABLE /boot (ext4) + /boot/efi
(vfat), now covered by an empty tmpfs like the other dirs; and the host /proc carried binfmt_misc (autofs +
binfmt_misc) submounts, which run_phase2.sh now detaches with the old /proc before mounting a fresh one."""
import os, re, socket, stat, sys

HIDE = ("/home", "/mnt", "/run", "/root", "/tmp", "/srv", "/media", "/etc/sudoers.d", "/boot",   # /boot: rev 6
        "/usr/share/miniconda/pkgs")   # rev 11: conda package cache (diagnostic area), unused by the integration
# rev 12 (F14): covers that must be READ-ONLY, with these options present on the visible mount
RO_COVERS = {"/usr/share/miniconda/pkgs"}
RO_OPTS = {"ro", "nosuid", "nodev", "noexec"}
VIRT = {"proc", "sysfs", "cgroup", "cgroup2", "devtmpfs", "devpts", "mqueue", "securityfs", "debugfs", "tracefs", "bpf",
        "pstore", "hugetlbfs", "configfs", "fusectl", "binfmt_misc", "efivarfs", "autofs"}
EXACT_CRED = {".runner", ".netrc", "hosts.yml", ".git-credentials", ".docker", "config.json.gh", ".credentials"}

def fail(m): sys.exit("PREFLIGHT FAIL: " + m)

# rev 9/10 (F13 follow-up, review 7676582838): a refused entry is described ONLY with predeclared strings and integers.
# No raw path text and no hashes of path components (unsalted hashes allow dictionary guesses). `area` is the longest
# predeclared public runner-image directory that contains the entry (else the top-level class), `known` is the ID of
# a predeclared candidate path (else none). Contents are never opened; the refusal that follows is unchanged.
AREAS = ("/bin", "/boot", "/etc", "/etc/docker", "/etc/skel", "/imagegeneration", "/lib", "/opt", "/opt/acc-p2",
         "/opt/actionarchivecache", "/opt/az", "/opt/google", "/opt/hostedtoolcache", "/opt/microsoft", "/opt/mssql-tools",
         "/opt/pipx", "/opt/pipx_bin", "/opt/post-generation", "/opt/R", "/opt/runner", "/opt/runner-cache", "/opt/vcpkg",
         "/sbin", "/snap", "/srv", "/usr", "/usr/include", "/usr/lib", "/usr/lib/python3", "/usr/libexec", "/usr/local",
         "/usr/local/bin", "/usr/local/lib", "/usr/local/share", "/usr/share", "/usr/share/doc", "/usr/src", "/var",
         "/var/cache", "/var/lib", "/var/lib/docker", "/var/log", "/var/tmp",
         # rev 10: run 49139681568 reported area=/usr/share class=.netrc depth=10; the image's /usr/share subtrees
         "/usr/share/ant", "/usr/share/ca-certificates", "/usr/share/doc", "/usr/share/dotnet", "/usr/share/dotnet/packs",
         "/usr/share/dotnet/sdk", "/usr/share/dotnet/shared", "/usr/share/git-core", "/usr/share/java",
         "/usr/share/keyrings", "/usr/share/miniconda", "/usr/share/miniconda/lib", "/usr/share/miniconda/pkgs",
         "/usr/share/perl", "/usr/share/perl5", "/usr/share/python3", "/usr/share/ruby", "/usr/share/sbt",
         "/usr/share/swift", "/usr/share/zoneinfo")
# versioned image directories: a whole component matching the pattern is shown by its fixed label only
AREA_PATTERNS = ((re.compile(r"\A/usr/share/az_[0-9][0-9.]*\Z"), "/usr/share/az_*"),
                 (re.compile(r"\A/usr/share/gradle-[0-9][0-9.]*\Z"), "/usr/share/gradle-*"),
                 (re.compile(r"\A/usr/share/apache-maven-[0-9][0-9.]*\Z"), "/usr/share/apache-maven-*"),
                 (re.compile(r"\A/usr/share/miniconda/lib/python3\.[0-9]{1,2}\Z"), "/usr/share/miniconda/lib/python3.*"),
                 (re.compile(r"\A/usr/share/miniconda/lib/python3\.[0-9]{1,2}/site-packages\Z"),
                  "/usr/share/miniconda/lib/python3.*/site-packages"))
KNOWN = {"/etc/skel/.docker": "skel-docker", "/etc/skel/.netrc": "skel-netrc", "/opt/runner/.runner": "opt-runner",
         "/opt/runner-cache/.runner": "runner-cache"}
TYPES = {stat.S_IFDIR: "dir", stat.S_IFREG: "file", stat.S_IFLNK: "link", stat.S_IFSOCK: "socket"}
DEPTH_CAP = 32
MATCH_LINE = re.compile(r"\APREFLIGHT MATCH (name|socket) area=(other|/[A-Za-z0-9_/.*-]+) class=[a-z0-9.*-]+ "
                        r"depth=\d{1,2}\+? type=[a-z]+ uid=\d{1,10} size=\d{1,20} known=[a-z-]+\Z")
MAX_LINE = 200

def describe(kind, path, mode, uid, size):
    """One bounded line from predeclared strings + integers only."""
    parts = [x for x in path.split("/") if x]
    norm = "/" + "/".join(parts)
    area = max((a for a in AREAS if norm == a or norm.startswith(a + "/")), key=len, default="other")
    for i in range(len(parts), 0, -1):          # a deeper versioned image directory wins over a shallower fixed area
        pre = "/" + "/".join(parts[:i]); lab = next((l for r, l in AREA_PATTERNS if r.match(pre)), None)
        if lab:
            if i > (len([x for x in area.split("/") if x]) if area != "other" else 0): area = lab
            break
    name = parts[-1] if parts else ""
    if kind == "socket": cls = "socket"
    elif name in EXACT_CRED: cls = name
    elif name.startswith(".credentials"): cls = ".credentials*"
    else: cls = "other"
    depth = "%d" % len(parts) if len(parts) <= DEPTH_CAP else "%d+" % DEPTH_CAP
    line = "PREFLIGHT MATCH %s area=%s class=%s depth=%s type=%s uid=%d size=%d known=%s" % (
        "socket" if kind == "socket" else "name", area, cls, depth, TYPES.get(stat.S_IFMT(mode), "other"),
        int(uid), int(size), KNOWN.get(norm, "none"))
    if len(line) > MAX_LINE or not MATCH_LINE.match(line): return "PREFLIGHT MATCH unrepresentable"
    return line

def under(mp, d): return mp == d or mp.startswith(d.rstrip("/") + "/")

def parse_mountinfo(text):
    out = []
    for line in text.splitlines():
        f = line.split(); i = f.index("-")
        out.append({"id": int(f[0]), "parent": int(f[1]), "root": f[3], "mp": f[4].replace("\\040", " "),
                    "opts": f[5].split(","), "type": f[i + 1]})
    return out

def ancestors(m, by_id):
    seen, cur = set(), m
    while cur is not None and cur["id"] not in seen:
        seen.add(cur["id"]); cur = by_id.get(cur["parent"])
    return seen

def classify(ms, visible, covers, cover_empty):
    """ms: parsed mountinfo; visible: {mount point -> mnt_id seen when opening it, or None if it can't be opened};
    covers: {hide dir -> mnt_id seen when opening it}; cover_empty: {hide dir -> bool}.
    Returns (ok_count, hidden_count, problems)."""
    by_id = {m["id"]: m for m in ms}
    problems, ok, hidden = [], 0, 0
    for d in HIDE:
        if d not in covers: continue
        c = by_id.get(covers[d])
        if not (c and c["mp"] == d and c["type"] == "tmpfs" and c["root"] == "/"): problems.append("cover %s is not our tmpfs" % d); continue
        if not cover_empty.get(d): problems.append("cover %s not empty" % d)
        if d in RO_COVERS and not RO_OPTS <= set(c["opts"]): problems.append("cover %s lacks %s" % (d, ",".join(sorted(RO_OPTS - set(c["opts"])))))
    for m in ms:
        mp, t, vis = m["mp"], m["type"], visible.get(m["mp"])
        cov = [d for d in covers if under(mp, d)]
        if vis == m["id"]:                                             # visible: must be allowlisted
            if any(covers.get(d) == m["id"] and mp == d for d in cov): ok += 1; continue
            if cov: problems.append("%s mounted inside a cover" % t); continue
            if mp == "/" and m["root"] == "/": ok += 1; continue
            if any(under(mp, x) for x in ("/proc", "/sys", "/dev")) and (t in VIRT or (t == "tmpfs" and (under(mp, "/dev") or under(mp, "/sys/fs/cgroup")))):
                ok += 1; continue
            if (under(mp, "/boot") or under(mp, "/snap")) and m["root"] == "/" and "ro" in m["opts"] and t in ("ext4", "vfat", "xfs", "squashfs"):
                ok += 1; continue
            problems.append("%s on /%s" % (t, mp.strip("/").split("/")[0])); continue
        # stacked beneath an allowlisted kernel-virtual mount at the same mount point (e.g. two devpts at /dev/pts)
        top = by_id.get(vis) if vis is not None else None
        if top and top["mp"] == mp and any(under(mp, x) for x in ("/proc", "/sys", "/dev")) and t in VIRT | {"tmpfs"} and top["type"] in VIRT | {"tmpfs"}:
            hidden += 1; continue
        # not visible at its own mount point: acceptable only beneath one of our (empty) covers and outside its subtree
        if cov and all(covers[d] not in ancestors(m, by_id) for d in cov) and all(cover_empty.get(d) for d in cov):
            hidden += 1; continue
        problems.append("ambiguous %s mount at /%s" % (t, mp.strip("/").split("/")[0]))
    return ok, hidden, problems

def mnt_id(path):
    try: fd = os.open(path, os.O_PATH | os.O_NOFOLLOW)
    except OSError: return None
    try:
        for line in open("/proc/self/fdinfo/%d" % fd):
            if line.startswith("mnt_id:"): return int(line.split()[1])
    finally: os.close(fd)
    return None

def main():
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
        try: c = open("/proc/%s/comm" % p).read().strip()
        except OSError: continue
        if c.startswith(("Runner.", "hosted-compute", "provjobd", "dockerd", "containerd")): fail("runner agent process visible")
    if open("/proc/self/net/unix").read().splitlines()[1:]: fail("unix sockets in this network namespace")
    ms = parse_mountinfo(open("/proc/self/mountinfo").read())
    covers = {d: mnt_id(d) for d in HIDE if os.path.isdir(d)}
    if None in covers.values(): fail("cover not identifiable")
    empty = {}
    for d in covers:      # /run may hold only util-linux mount bookkeeping (mount/utab)
        e = os.listdir(d)
        empty[d] = e == [] or (d == "/run" and e == ["mount"] and set(os.listdir("/run/mount")) <= {"utab"})
    visible = {m["mp"]: mnt_id(m["mp"]) for m in ms}
    ok, hidden, problems = classify(ms, visible, covers, empty)
    if problems: fail("%d mount problem(s): %s" % (len(problems), ", ".join(sorted(set(problems)))[:300]))
    # fail-closed scan of every reachable non-virtual, non-cover file system: credential-named entries and sockets
    creds = socks = 0; hits = []
    skip = {"/proc", "/sys", "/dev"} | set(covers)
    def err(e): fail("filesystem scan error (%s)" % e.__class__.__name__)
    for d, ds, fs in os.walk("/", onerror=err):
        ds[:] = [x for x in ds if os.path.join(d, x) not in skip]
        for n in fs + ds:
            if n in EXACT_CRED or n.startswith(".credentials"): creds += 1; hits.append(("name", os.path.join(d, n)))
        for n in fs:
            try:
                if stat.S_ISSOCK(os.lstat(os.path.join(d, n)).st_mode): socks += 1; hits.append(("socket", os.path.join(d, n)))
            except FileNotFoundError: pass
    # rev 7/8 (run 49137261163 failed closed: "1 credential-named file(s) visible"): describe each refused entry with
    # metadata only (lstat; contents are never opened), through describe() (F13: predeclared strings and integers only).
    for kind, pth in hits[:20]:
        try: st = os.lstat(pth); print(describe(kind, pth, st.st_mode, st.st_uid, st.st_size), flush=True)
        except OSError: print(describe(kind, pth, 0, 0, 0), flush=True)
    if creds: fail("%d credential-named file(s) visible" % creds)
    if socks: fail("%d unix socket file(s) visible" % socks)
    import pwd
    for u in ("darts-test", "runnerx"):
        try: pwd.getpwnam(u); fail("user %s already exists" % u)
        except KeyError: pass
    for pth in ("/usr/lib/darts-ci", "/var/lib/darts-ci", "/usr/lib/jvm/temurin-21-jdk-qa"):
        if os.path.lexists(pth): fail("pre-existing integration state")
    for h in ("140.82.112.3", "1.1.1.1", "2606:4700:4700::1111"):
        try: socket.create_connection((h, 443), 3); fail("network reachable")
        except OSError: pass
    roc = sorted(d for d in covers if d in RO_COVERS)
    oid = {x["id"]: x["opts"] for x in ms}      # the visible cover's ACTUAL mount options (kernel vocabulary only)
    print("PREFLIGHT EVIDENCE read-only covers=%d (%s)" % (len(roc), ";".join("%s:%s" % (d, ",".join(o for o in oid[covers[d]] if re.fullmatch(r"[a-z0-9_=]{1,24}", o))) for d in roc) or "none present"), flush=True)
    print("PREFLIGHT OK phase2: root; own net+mount+pid ns; ifaces=lo routes=0 env=allowlisted fds=0,1,2 pids=%d "
          "runner-agent=absent mounts=%d visible-allowlisted +%d hidden credential-files=0 sockets=0 network=unreachable "
          "no-prior-state" % (len(pids), ok, hidden), flush=True)

if __name__ == "__main__":
    main()
