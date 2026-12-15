#!/usr/bin/env python3
"""r3.1 hosted probe (design rev 3, §6 step 2): RECORD-ONLY discovery on a fresh GitHub-hosted VM.

Answers three questions, nothing more:
  1. Does the hosted kernel let root create a dummy interface `qa0` (192.0.2.1/32, IPv6 off) in a fresh network
     namespace?
  2. With it, do the provisional isolation checks hold, as an unprivileged user with no capabilities and
     no_new_privs (route lookups, connect/send errnos, local control, capabilities, namespace owner, fds, raw sockets)?
  3. Does the pinned Chromium report navigator.onLine false with loopback only (control) and true with qa0?
It also RECORDS the kernel's exact links, addresses, routes, rules and nexthops (before and after) for the later
reviewed allowlist (§8.1). The record does not certify isolation: discovery is input to review, never an allowlist.

Modes:
  outer  --chrome PATH                 root, outside: check the Chromium path is root-owned, record its sha256, then run
                                       `inner` in a new network namespace
  inner  --chrome PATH                  root, inside the new net ns: set up, record, run `check` before/after
  check  --chrome PATH --phase P --userns DEV:INO   unprivileged (setpriv: nobody, no caps, no_new_privs)
Exit: 0 = PROBE OK (all three answered yes); 1 = a check FAILED; 2 = NOT VERIFIED / no-go (e.g. dummy refused).
"""
import errno, fcntl, hashlib, json, os, re, selectors, signal, socket, stat, struct, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import r31_netlink as N

NS_GET_USERNS = 0xB701
SETPRIV = ["/usr/bin/setpriv", "--reuid=nobody", "--regid=nogroup", "--clear-groups", "--no-new-privs",
           "--inh-caps=-all", "--bounding-set=-all", "--"]
PUBLIC4 = [("1.1.1.1", 443), ("8.8.8.8", 53), ("140.82.112.3", 443), ("192.0.2.2", 443), ("198.51.100.1", 443),
           ("203.0.113.1", 443)]
PUBLIC6 = [("2606:4700:4700::1111", 443), ("2001:4860:4860::8888", 53)]
UNREACH_OK = {"ENETUNREACH", "EHOSTUNREACH"}
RT_UNREACHABLE, RT_PROHIBIT, RT_BLACKHOLE, RT_LOCAL, RT_UNICAST = 7, 8, 6, 2, 1
RTA_GATEWAY, RTA_MULTIPATH, RTA_VIA, RTA_NH_ID, RTA_ENCAP_TYPE, RTA_ENCAP, RTA_TABLE = 5, 9, 18, 30, 21, 22, 15
BAD_RTA = {RTA_GATEWAY: "gateway", RTA_MULTIPATH: "multipath", RTA_VIA: "via", RTA_NH_ID: "nh_id",
           RTA_ENCAP_TYPE: "encap_type", RTA_ENCAP: "encap"}
PAGE = "data:text/html,<body><script>document.body.textContent=String(navigator.onLine)</script></body>"
BROWSER_DEADLINE, BROWSER_CAP = 30, 4096


def ename(e): return errno.errorcode.get(e, str(e))


# ---------------------------------------------------------------- unprivileged checks
def fd_report():
    """Open fds at entry, before anything else is opened; the listing's own fd is excluded by comparing twice."""
    names = os.listdir("/proc/self/fd")
    out = {}
    for n in names:
        try: st = os.stat("/proc/self/fd/" + n); tgt = os.readlink("/proc/self/fd/" + n)
        except OSError: continue                  # the listing fd itself (already closed)
        kind = "socket" if stat.S_ISSOCK(st.st_mode) else "fifo" if stat.S_ISFIFO(st.st_mode) else \
            "chr" if stat.S_ISCHR(st.st_mode) else "reg" if stat.S_ISREG(st.st_mode) else "other"
        out[int(n)] = (kind, tgt if kind in ("chr", "reg") else kind)
    return out


def status_caps():
    d = {}
    with open("/proc/self/status") as f:
        for line in f:
            k, _, v = line.partition(":")
            if k in ("CapInh", "CapPrm", "CapEff", "CapBnd", "CapAmb", "NoNewPrivs", "Uid", "Gid"): d[k] = v.split()
    return d


def ns_owner():
    """(dev, ino) of the user namespace that owns our network namespace, and of our own user namespace."""
    fd = os.open("/proc/self/ns/net", os.O_RDONLY | os.O_CLOEXEC)
    try:
        ufd = fcntl.ioctl(fd, NS_GET_USERNS)
        try: st = os.fstat(ufd); owner = (st.st_dev, st.st_ino)
        finally: os.close(ufd)
    finally: os.close(fd)
    fd = os.open("/proc/self/ns/user", os.O_RDONLY | os.O_CLOEXEC)
    try: st = os.fstat(fd); own = (st.st_dev, st.st_ino)
    finally: os.close(fd)
    return owner, own


def try_socket(fam, ty, proto):
    try: s = socket.socket(fam, ty, proto)
    except OSError as e: return ename(e.errno)
    s.close(); return "OPENED"


def probe_conn(fam, ip, port, kind, bind=None):
    try: s = socket.socket(fam, socket.SOCK_STREAM if kind == "tcp" else socket.SOCK_DGRAM)
    except OSError as e: return "socket " + ename(e.errno)      # e.g. no IPv6 in this kernel: never a pass
    s.settimeout(3)
    try:
        if bind: s.bind((bind, 0))
        if kind == "tcp": s.connect((ip, port))
        else: s.sendto(b"\0" * 12, (ip, port))
        return "SUCCEEDED"
    except socket.timeout: return "TIMEOUT"
    except OSError as e: return ename(e.errno)
    finally: s.close()


def browser_online(chrome):
    """Pinned Chromium, new session, fresh profile, bounded output and time; full process cleanup. -> dict"""
    prof = tempfile.mkdtemp(prefix="r31-prof-")
    env = {"HOME": prof, "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"}
    args = [chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
            "--disable-dev-shm-usage", "--user-data-dir=" + prof, "--dump-dom", PAGE]
    res = {"value": None, "outcome": None, "survivors": None}
    p = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, env=env,
                         start_new_session=True, close_fds=True)
    sid, out, deadline = p.pid, b"", time.monotonic() + BROWSER_DEADLINE
    sel = selectors.DefaultSelector(); sel.register(p.stdout, selectors.EVENT_READ)
    try:
        while True:
            left = deadline - time.monotonic()
            if left <= 0: res["outcome"] = "timeout"; break
            if not sel.select(left): continue
            chunk = os.read(p.stdout.fileno(), 4096)
            if not chunk: break                                   # EOF: the browser closed its output
            out += chunk
            if len(out) > BROWSER_CAP: res["outcome"] = "oversize"; break
        if res["outcome"] is None:
            try: p.wait(timeout=max(0.1, deadline - time.monotonic()))
            except subprocess.TimeoutExpired: res["outcome"] = "timeout"
    finally:
        p.stdout.close()
        for sig, wait in ((signal.SIGTERM, 5), (signal.SIGKILL, 2)):
            try: os.killpg(sid, sig)
            except ProcessLookupError: pass
            t = time.monotonic() + wait
            while time.monotonic() < t and _session_pids(sid): time.sleep(0.1)
        try: p.wait(timeout=5)
        except subprocess.TimeoutExpired: pass
        res["survivors"] = len(_session_pids(sid))
        subprocess.run(["/bin/rm", "-rf", "--one-file-system", prof], check=False)
    if res["outcome"] is None:
        m = re.fullmatch(rb"\s*<html><head></head><body>(true|false)</body></html>\s*", out)
        res["outcome"] = "parsed" if m else "unparsed"
        if m: res["value"] = m.group(1) == b"true"
    res["exit"] = p.returncode
    return res


def _session_pids(sid):
    pids = []
    for d in os.listdir("/proc"):
        if not d.isdigit(): continue
        try:
            with open("/proc/%s/stat" % d, "rb") as f: data = f.read()
        except OSError: continue
        rest = data[data.rfind(b")") + 2:].split()
        if len(rest) > 3 and int(rest[3]) == sid: pids.append(int(d))
    return pids


def check(chrome, phase, userns):
    fds = fd_report()                                     # first, before anything else opens a file
    R = []
    def add(cid, ok, detail): R.append([cid, "PASS" if ok is True else "FAIL" if ok is False else "UNVERIFIED", detail])
    caps = status_caps()
    zero = all(caps.get(k) == ["0000000000000000"] for k in ("CapInh", "CapPrm", "CapEff", "CapBnd", "CapAmb"))
    add("I16 capability sets all zero, no_new_privs 1", zero and caps.get("NoNewPrivs") == ["1"], caps)
    try:
        owner, own = ns_owner(); want = tuple(int(x) for x in userns.split(":"))
        add("I16 net namespace owned by the trusted user namespace (fstat dev:ino)", owner == want and own == want,
            {"owner": owner, "own": own, "want": want})
    except OSError as e: add("I16 net namespace owned by the trusted user namespace (fstat dev:ino)", False, ename(e.errno))
    socks = [n for n, (k, _) in fds.items() if k == "socket"]
    add("I16 no inherited sockets; only fds 0-2 at entry", not socks and set(fds) <= {0, 1, 2}, fds)
    matrix = {"AF_PACKET SOCK_RAW": try_socket(socket.AF_PACKET, socket.SOCK_RAW, 0),
              "AF_INET SOCK_RAW IPPROTO_RAW": try_socket(socket.AF_INET, socket.SOCK_RAW, socket.IPPROTO_RAW),
              "AF_INET SOCK_RAW IPPROTO_ICMP": try_socket(socket.AF_INET, socket.SOCK_RAW, socket.IPPROTO_ICMP),
              "AF_INET6 SOCK_RAW IPPROTO_RAW": try_socket(socket.AF_INET6, socket.SOCK_RAW, socket.IPPROTO_RAW),
              "AF_INET6 SOCK_RAW IPPROTO_ICMPV6": try_socket(socket.AF_INET6, socket.SOCK_RAW, socket.IPPROTO_ICMPV6),
              "AF_INET SOCK_DGRAM ICMP": try_socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_ICMP),
              "AF_INET6 SOCK_DGRAM ICMPV6": try_socket(socket.AF_INET6, socket.SOCK_DGRAM, socket.IPPROTO_ICMPV6)}
    try:
        with open("/proc/sys/net/ipv4/ping_group_range") as f: pgr = f.read().split()
    except OSError as e: pgr = ename(e.errno)
    refused = all(v in ("EPERM", "EACCES") for v in matrix.values())
    add("I16 raw and ICMP sockets refused", refused if not any(v == "OPENED" for v in matrix.values()) else False,
        {"matrix": matrix, "ping_group_range": pgr})
    nl = N.Netlink()
    try:
        look = {}
        for fam, lst in ((socket.AF_INET, PUBLIC4), (socket.AF_INET6, PUBLIC6)):
            for ip, _ in lst:
                k, v = N.route_get(nl, fam, ip)
                look[ip] = v if k == "error" else {"route_type": v["type"], "table": v["table"]}
    finally: nl.close()
    bad = {ip: v for ip, v in look.items() if not (v in ("ENETUNREACH",) or (isinstance(v, dict) and v["route_type"] in (RT_UNREACHABLE, RT_PROHIBIT, RT_BLACKHOLE)))}
    add("I11 route lookup: no route to any non-local destination", not bad, look)
    conn = {}
    for fam, lst in ((socket.AF_INET, PUBLIC4), (socket.AF_INET6, PUBLIC6)):
        for ip, port in lst:
            for kind in ("tcp", "udp"):
                conn["%s %s:%d" % (kind, ip, port)] = probe_conn(fam, ip, port, kind)
                if phase == "after" and fam == socket.AF_INET:
                    conn["%s %s:%d bound 192.0.2.1" % (kind, ip, port)] = probe_conn(fam, ip, port, kind, bind="192.0.2.1")
    worst = None
    if any(v in ("SUCCEEDED", "ECONNREFUSED") for v in conn.values()): worst = False
    elif any(v not in UNREACH_OK for v in conn.values()): worst = None
    else: worst = True
    add("I11 connect/send to non-local destinations fail with ENETUNREACH/EHOSTUNREACH only", worst, conn)
    if phase == "after":
        lc = probe_conn(socket.AF_INET, "192.0.2.1", 9, "tcp")
        add("I11 local control: closed port on 192.0.2.1 is ECONNREFUSED", lc == "ECONNREFUSED", lc)
    b = browser_online(chrome)
    want = phase == "after"
    add("browser preflight: navigator.onLine is %s (%s)" % (str(want).lower(), "qa0 present" if want else "loopback only, control"),
        b["outcome"] == "parsed" and b["value"] is want and b["survivors"] == 0, b)
    print(json.dumps({"phase": phase, "results": R}, sort_keys=True))
    return 0


# ---------------------------------------------------------------- root inside the namespace
def links_summary(snap):
    out = {}
    for l in snap["links"]:
        name, kind = None, None
        for t, n, v in l["attrs"]:
            raw = bytes.fromhex(v)
            if t == N.IFLA_IFNAME: name = raw.rstrip(b"\0").decode("ascii", "replace")
            if t == N.IFLA_LINKINFO:
                for t2, _, v2 in N.attrs(raw):
                    if t2 == N.IFLA_INFO_KIND: kind = v2.rstrip(b"\0").decode("ascii", "replace")
        out[name] = {"index": l["index"], "up": bool(l["flags"] & N.IFF_UP), "kind": kind}
    return out


def addr_summary(snap, key, fam):
    out = []
    for a in snap[key]:
        for t, n, v in a["attrs"]:
            if t == (N.IFA_LOCAL if fam == socket.AF_INET else N.IFA_ADDRESS):
                out.append((a["index"], socket.inet_ntop(fam, bytes.fromhex(v)), a["prefixlen"]))
    return sorted(set(out))


def route_findings(snap, qa0):
    find, via_qa0 = [], []
    for key in ("routes4", "routes6"):
        for r in snap[key]:
            tys = {t for t, n, v in r["attrs"]}
            oif = next((struct.unpack("=i", bytes.fromhex(v))[0] for t, n, v in r["attrs"] if t == N.RTA_OIF), None)
            table = next((struct.unpack("=I", bytes.fromhex(v))[0] for t, n, v in r["attrs"] if t == RTA_TABLE), r["table"])
            bad = sorted(BAD_RTA[t] for t in tys & set(BAD_RTA))
            if bad: find.append([key, "forbidden attributes", bad])
            if oif is None: find.append([key, "route without an output interface", {"type": r["type"], "table": table}])
            if r["dst_len"] == 0 and r["type"] == RT_UNICAST: find.append([key, "default route", {"table": table}])
            if oif == qa0: via_qa0.append({"family": key, "type": r["type"], "table": table, "dst_len": r["dst_len"],
                                           "dst": next((v for t, n, v in r["attrs"] if t == N.RTA_DST), None)})
    ok_qa0 = via_qa0 == [{"family": "routes4", "type": RT_LOCAL, "table": 255, "dst_len": 32,
                          "dst": socket.inet_aton("192.0.2.1").hex()}]
    return find, via_qa0, ok_qa0


def run_check(chrome, phase, userns):
    p = subprocess.run(SETPRIV + ["/usr/bin/python3", "-I", "-S", os.path.join(HERE, "r31_probe.py"), "check",
                                  "--chrome", chrome, "--phase", phase, "--userns", userns],
                       stdin=subprocess.DEVNULL, capture_output=True, timeout=180, close_fds=True)
    try: return json.loads(p.stdout.decode().strip().splitlines()[-1])
    except Exception: return {"phase": phase, "results": [["check process", "FAIL", "rc=%s err=%s" % (p.returncode, p.stderr.decode(errors="replace")[-400:])]]}


def inner(chrome):
    fd = os.open("/proc/self/ns/user", os.O_RDONLY | os.O_CLOEXEC)
    try: st = os.fstat(fd); userns = "%d:%d" % (st.st_dev, st.st_ino)
    finally: os.close(fd)
    rec = {"kernel": os.uname().release, "trusted_userns": userns}
    nl = N.Netlink()
    N.set_up(nl, N.link_index(nl, "lo"))
    rec["snapshot_lo_only"] = N.snapshot(nl)
    rec["check_lo_only"] = run_check(chrome, "before", userns)
    try:
        N.create_dummy(nl, "qa0")
        qa0 = N.link_index(nl, "qa0")
        with open("/proc/sys/net/ipv6/conf/qa0/disable_ipv6", "w") as f: f.write("1\n")
        with open("/proc/sys/net/ipv6/conf/qa0/disable_ipv6") as f: v6off = f.read().strip() == "1"
        N.add_addr4(nl, qa0, "192.0.2.1", 32)
        N.set_up(nl, qa0)
        rec["dummy"] = {"created": True, "ipv6_disabled": v6off}
    except OSError as e:
        rec["dummy"] = {"created": False, "errno": ename(e.errno)}
        nl.close(); return rec, 2
    rec["snapshot_qa0"] = N.snapshot(nl)
    nl.close()
    s = rec["snapshot_qa0"]
    L = links_summary(s); a4 = addr_summary(s, "addrs4", socket.AF_INET); a6 = addr_summary(s, "addrs6", socket.AF_INET6)
    find, via_qa0, ok_qa0 = route_findings(s, qa0)
    P = []
    def add(cid, ok, detail): P.append([cid, "PASS" if ok else "FAIL", detail])
    add("I10 links exactly lo and dummy qa0, both up", set(L) == {"lo", "qa0"} and L["qa0"]["kind"] == "dummy"
        and L["qa0"]["up"] and L["lo"]["up"], L)
    add("I10 IPv4 addresses: 127.0.0.1/8 on lo, 192.0.2.1/32 on qa0", a4 == sorted({(L["lo"]["index"], "127.0.0.1", 8), (qa0, "192.0.2.1", 32)}), a4)
    add("I10 no IPv6 address on qa0 (disable_ipv6 read back 1)", rec["dummy"]["ipv6_disabled"] and not any(i == qa0 for i, _, _ in a6), a6)
    add("I10r no gateway/via/multipath/nexthop/encap, no default route, every route has an output interface", not find, find)
    add("I10r exactly one route via qa0: local 192.0.2.1/32 in table 255", ok_qa0, via_qa0)
    add("I10r nexthop objects: none (or unsupported)", s["nexthops"] in ([], "unsupported"), s["nexthops"])
    rec["provisional"] = P
    rec["check_qa0"] = run_check(chrome, "after", userns)
    allres = P + rec["check_lo_only"]["results"] + rec["check_qa0"]["results"]
    rc = 1 if any(r[1] == "FAIL" for r in allres) else 2 if any(r[1] != "PASS" for r in allres) else 0
    return rec, rc


# ---------------------------------------------------------------- root outside
def sha256_file(path):
    h = hashlib.sha256()
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode): raise OSError(errno.EINVAL, "not a regular file")
        while True:
            b = os.read(fd, 1 << 20)
            if not b: break
            h.update(b)
    finally: os.close(fd)
    return h.hexdigest()


def trusted_path(path):
    """Every component from / to the file: root-owned, not group/world-writable, no symlinks; the file is a regular
    executable. -> None or the reason it is not trusted."""
    cur = "/"
    for part in [x for x in path.split("/") if x]:
        cur = os.path.join(cur, part)
        st = os.lstat(cur)
        if stat.S_ISLNK(st.st_mode): return "symlink: " + cur
        if st.st_uid != 0 or st.st_mode & 0o022: return "not root-owned or writable by others: " + cur
    if not stat.S_ISREG(st.st_mode) or not st.st_mode & 0o111: return "not a regular executable"
    return None


def outer(chrome):
    if os.geteuid() != 0: print("R31 PROBE NOT VERIFIED: must run as root"); return 2
    why = trusted_path(chrome)
    if why: print("R31 PROBE NOT VERIFIED: Chromium path not trusted (%s)" % why); return 2
    print("Chromium binary sha256 (recorded; the pinned download was verified by fetch_binaries): %s" % sha256_file(chrome))
    p = subprocess.run(["/usr/bin/unshare", "--net", "--fork", "--kill-child", "--", "/usr/bin/python3", "-I", "-S",
                        os.path.join(HERE, "r31_probe.py"), "inner", "--chrome", chrome],
                       stdin=subprocess.DEVNULL, capture_output=True, timeout=900, close_fds=True)
    sys.stderr.write(p.stderr.decode(errors="replace")[-2000:])
    out = p.stdout.decode(errors="replace")
    m = re.search(r"^R31-RECORD (\{.*\})$", out, re.M)
    if not m: print("R31 PROBE NOT VERIFIED: no record (inner rc=%s)" % p.returncode); print(out[-2000:]); return 2
    rec = json.loads(m.group(1))
    print("R31 kernel: %s" % rec.get("kernel"))
    print("R31 dummy: %s" % json.dumps(rec.get("dummy"), sort_keys=True))
    for sect in ("provisional",):
        for cid, v, d in rec.get(sect, []): print("R31 %s %s" % (v, cid))
    for sect in ("check_lo_only", "check_qa0"):
        for cid, v, d in rec.get(sect, {}).get("results", []): print("R31 %s [%s] %s" % (v, sect, cid))
    print("R31-RECORD-SHA256 %s" % hashlib.sha256(m.group(1).encode()).hexdigest())
    print("----- BEGIN R31 RECORD (record-only discovery; not an allowlist) -----")
    print(m.group(1))
    print("----- END R31 RECORD -----")
    rc = p.returncode
    verdict = {0: "PROBE OK", 1: "PROBE FAIL", 2: "PROBE NOT VERIFIED (no-go)"}.get(rc, "PROBE NOT VERIFIED (inner rc=%s)" % rc)
    print("R31 %s" % verdict)
    return rc if rc in (0, 1, 2) else 2


def main(a):
    def opt(k):
        i = a.index(k); return a[i + 1]
    if a[:1] == ["outer"]: return outer(opt("--chrome"))
    if a[:1] == ["inner"]:
        try: rec, rc = inner(opt("--chrome"))
        except (N.NLError, OSError, ValueError, subprocess.SubprocessError) as e:
            rec, rc = {"error": "%s: %s" % (e.__class__.__name__, e)}, 2
        print("R31-RECORD " + json.dumps(rec, sort_keys=True, separators=(",", ":"))); return rc
    if a[:1] == ["check"]: return check(opt("--chrome"), opt("--phase"), opt("--userns"))
    print("usage error"); return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
