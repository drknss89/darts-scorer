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
                                       `inner` in new network, PID and mount namespaces (--kill-child: nothing outlives it)
  inner  --chrome PATH                  root, inside the new net ns: set up, record, run `check` before/after
  check  --chrome PATH --phase P --userns DEV:INO   unprivileged (setpriv: nobody, no caps, no_new_privs)
Exit: 0 = PROBE OK (all three answered yes); 1 = a check FAILED; 2 = NOT VERIFIED / no-go (e.g. dummy refused).
"""
import errno, fcntl, hashlib, json, math, os, re, selectors, signal, socket, stat, struct, subprocess, sys, tempfile, time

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
ID_CAPS = "I16 capability sets all zero, no_new_privs 1"
ID_NS = "I16 net namespace owned by the trusted user namespace (fstat dev:ino)"
ID_FDS = "I16 fds at entry exactly 0 /dev/null, 1 and 2 pipes; no sockets"
ID_RAW = "I16 raw sockets EPERM, ICMP datagram sockets EACCES, ping_group_range excludes the sandbox gid"
ID_LOOKUP = "I11 route lookup: no route to any non-local destination"
ID_CONN = "I11 connect/send to non-local destinations fail with ENETUNREACH/EHOSTUNREACH only"
ID_LOCAL = "I11 local control: closed port on 192.0.2.1 is ECONNREFUSED"
PROV_IDS = ["I10 links exactly lo and dummy qa0, both up", "I10 IPv4 addresses: 127.0.0.1/8 on lo, 192.0.2.1/32 on qa0",
            "I10 no IPv6 address on qa0 (disable_ipv6 read back 1)",
            "I10r no gateway/via/multipath/nexthop/encap, no default route, every route has an output interface",
            "I10r exactly one route via qa0: local 192.0.2.1/32 in table 255", "I10r nexthop objects: none (or unsupported)"]
VERDICTS = ("PASS", "FAIL", "UNVERIFIED")


def id_browser(phase):
    return "browser preflight: navigator.onLine is %s, exit 0, no survivors, profile removed (%s)" % (
        "true" if phase == "after" else "false", "qa0 present" if phase == "after" else "loopback only, control")


def ids_for(phase):
    return [ID_CAPS, ID_NS, ID_FDS, ID_RAW, ID_LOOKUP, ID_CONN] + ([ID_LOCAL] if phase == "after" else []) + [id_browser(phase)]


def timing_ok(x, budget):
    """R31-RV02-A: a duration is valid evidence only if it is a real finite number (not bool), >= 0, and <= budget,
    compared exactly (unrounded)."""
    return isinstance(x, float) and math.isfinite(x) and 0.0 <= x <= budget


def browser_pass(b, want):
    return (b.get("outcome") == "parsed" and b.get("value") is want and b.get("exit") == 0 and b.get("survivors") == 0
            and b.get("profile_removed") is True and b.get("main_exited") is True and b.get("eof") is True
            and b.get("cleanup_errors") == []
            and timing_ok(b.get("teardown_seconds"), TEARDOWN_BUDGET) and timing_ok(b.get("cleanup_seconds"), CLEANUP_BUDGET))


def fds_ok(fds, pipes=None):
    """Exactly fds 0, 1, 2: 0 is /dev/null (char device 1:3); 1 and 2 are pipes. With `pipes` (the parent's view), 1 and 2
    must be exactly the parent's own pipes ("pipe:[inode]"), so no other endpoint can stand in for them."""
    if not (set(fds) == {0, 1, 2} and fds[0] == ("chr", "/dev/null rdev=1:3") and fds[1][0] == "fifo" and fds[2][0] == "fifo"):
        return False
    return pipes is None or (fds[1][1], fds[2][1]) == pipes


RAW_IDS = ("AF_PACKET SOCK_RAW", "AF_INET SOCK_RAW IPPROTO_RAW", "AF_INET SOCK_RAW IPPROTO_ICMP",
           "AF_INET6 SOCK_RAW IPPROTO_RAW", "AF_INET6 SOCK_RAW IPPROTO_ICMPV6", "AF_INET SOCK_DGRAM ICMP",
           "AF_INET6 SOCK_DGRAM ICMPV6")


def raw_ok(matrix, pgr, gid):
    """-> True / False / None. Exactly the seven socket kinds; raw sockets must be EPERM, ICMP datagram sockets EACCES
    (ping_group_range must exclude the sandbox gid); anything opened FAILs; other errnos (e.g. no IPv6) UNVERIFIED."""
    if not isinstance(matrix, dict) or set(matrix) != set(RAW_IDS): return False
    if any(v == "OPENED" for v in matrix.values()): return False
    try: lo, hi = (int(x) for x in pgr)
    except (TypeError, ValueError): return None
    if lo <= gid <= hi: return False
    raw = [v for k, v in matrix.items() if "SOCK_RAW" in k]; icmp = [v for k, v in matrix.items() if "SOCK_DGRAM" in k]
    if all(v == "EPERM" for v in raw) and all(v == "EACCES" for v in icmp): return True
    return None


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
        if kind == "chr": tgt = "%s rdev=%d:%d" % (tgt, os.major(st.st_rdev), os.minor(st.st_rdev))
        out[int(n)] = (kind, tgt)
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


DRAIN_GRACE = 1.0        # after the main browser process exits: at most this long to collect already-written output
EXCERPT = 256


def _drain(fd, out):
    """Read whatever is available now, without blocking. -> (out, eof, oversize). Never more than BROWSER_CAP + 1 bytes."""
    while True:
        try: chunk = os.read(fd, min(4096, BROWSER_CAP + 1 - len(out)))
        except BlockingIOError: return out, False, False
        if not chunk: return out, True, False
        out += chunk
        if len(out) > BROWSER_CAP: return out, False, True


def _sweep_uid():
    """End every other live process of this uid (in the probe's own PID namespace these can only be the browser's).
    -> how many there were. Tests substitute a narrower sweep: outside a PID namespace this would be unsafe."""
    esc = _other_uid_pids()
    for pid in esc:
        try: os.kill(pid, signal.SIGKILL)
        except ProcessLookupError: pass
    t = time.monotonic() + 5
    while time.monotonic() < t and _other_uid_pids(): time.sleep(0.1)
    return len(esc)


RM_TIMEOUT = 30
# R31-RV-02 budgets (seconds). These are measured limits, not new timeouts: exceeding one is a recorded cleanup error.
#   execution deadline  BROWSER_DEADLINE (30), incl. the post-exit drain DRAIN_GRACE (1)
#   pre-final teardown  TEARDOWN_BUDGET = end session 7 + uid sweep 5                      = 12
#   final cleanup       CLEANUP_BUDGET  = end session 7 + reap 5 + sweep 5 + rm 30 (= 47) + 3 for closes/counting = 50
#   check bound         CHECK_TIMEOUT (180) via run_bounded, then at most 10 s grace; a timeout is UNVERIFIED.
#   Worst case per check: 30 + 12 + 50 = 92 s < 180 s (asserted by test_r31).
TEARDOWN_BUDGET = 12.0
CLEANUP_BUDGET = 50.0


def _remove_profile(prof):
    """rm -rf with a time limit; a timeout or failure raises (recorded as a cleanup error by the caller)."""
    subprocess.run(["/bin/rm", "-rf", "--one-file-system", prof], check=True, timeout=RM_TIMEOUT,
                   stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _profile_gone(prof):
    """R31-RV-01: verify removal with an explicit os.lstat (os.path.lexists hides errors). -> True if the path no longer
    exists (FileNotFoundError), False if it still exists; any other OSError propagates, so the cleanup stage records it
    and the check fails (fail closed)."""
    try: os.lstat(prof)
    except FileNotFoundError: return True
    return False


def _end_session(sid):
    """killpg TERM, wait (bounded), killpg KILL, wait (bounded). -> live processes of the session left."""
    for sig, wait in ((signal.SIGTERM, 5), (signal.SIGKILL, 2)):
        try: os.killpg(sid, sig)
        except ProcessLookupError: pass
        t = time.monotonic() + wait
        while time.monotonic() < t and _session_pids(sid): time.sleep(0.1)
    return len(_session_pids(sid))


def browser_online(chrome, sweep=_sweep_uid, live_count=lambda: len(_other_uid_pids()),
                   zombie_count=lambda: len(_other_uid_pids(live=False)) - len(_other_uid_pids())):
    """Pinned Chromium, new session, fresh profile; one absolute deadline. -> dict

    rev 6 (hosted run 49704976996: the main process exited 0 but helpers kept stdout open, so EOF never came) and
    rev 6b (review 7757613526):
      * every resource (profile, process, pipe, selector) is acquired INSIDE the guarded block, so a failure at launch or
        setup still ends the session and removes the profile; a launch failure is the outcome "launch_error";
      * poll for the MAIN process's exit (never accepted after the deadline); then END EVERY REMAINING WRITER (the
        browser's session, then the uid sweep) while our read end stays open, and read on until EOF, bounded by
        DRAIN_GRACE and the deadline. No EOF in time -> "no_eof" (FAIL). Whatever any writer left in the pipe is read,
        so extra bytes are rejected, never silently dropped;
      * the output must be exactly the complete expected document (partial/extra/ambiguous/oversize -> FAIL), the main
        exit code must be 0, and browser_pass also requires main_exited and eof (teardown evidence).
    Cleanup has its own budget (see the finally block); every stage runs even if an earlier one fails, and any
    cleanup error fails the check. Process-level teardown of the whole probe is proven separately by `outer`, from
    outside, once the PID namespace is gone (pidns_remaining).
    Evidence: bytes, an excerpt (<= EXCERPT bytes; bytes outside printable ASCII, and the backslash, as \\xNN),
    truncated, main_exited, eof, escaped (total swept), survivors (live), zombies, profile_removed, exit."""
    res = {"value": None, "outcome": None, "survivors": None, "main_exited": False, "eof": False, "escaped": 0,
           "cleanup_errors": []}
    prof = p = sel = None; out = b""; sid = None
    deadline = time.monotonic() + BROWSER_DEADLINE
    try:
        prof = tempfile.mkdtemp(prefix="r31-prof-")
        env = {"HOME": prof, "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"}
        args = [chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
                "--disable-dev-shm-usage", "--user-data-dir=" + prof, "--dump-dom", PAGE]
        try:
            p = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
                                 env=env, start_new_session=True, close_fds=True)
        except OSError as e:
            res["outcome"] = "launch_error"; res["launch_errno"] = ename(e.errno)
        if p is not None:
            sid = p.pid
            fd = p.stdout.fileno(); os.set_blocking(fd, False)
            sel = selectors.DefaultSelector(); sel.register(fd, selectors.EVENT_READ)
            while True:
                out, eof, over = _drain(fd, out)
                if over: res["outcome"] = "oversize"; break
                left = deadline - time.monotonic()
                if left <= 0: res["outcome"] = "timeout"; break           # checked before accepting a main exit
                if p.poll() is not None:
                    res["main_exited"] = True
                    t_td = time.monotonic()
                    try: _end_session(sid); res["escaped"] += sweep()      # end every writer; our read end stays open
                    except Exception as e:                                 # noqa: BLE001 - recorded, fails closed
                        res["cleanup_errors"].append("teardown: %s" % e.__class__.__name__)
                        res["outcome"] = "teardown_error"; break
                    finally:
                        res["teardown_seconds"] = time.monotonic() - t_td               # exact, never rounded
                        if not timing_ok(res["teardown_seconds"], TEARDOWN_BUDGET):
                            res["cleanup_errors"].append("teardown over budget: %.1fs > %.0fs" % (res["teardown_seconds"], TEARDOWN_BUDGET))
                    end = min(deadline, time.monotonic() + DRAIN_GRACE)
                    while not eof and not over:
                        rem = end - time.monotonic()
                        if rem <= 0: break
                        sel.select(min(0.1, rem))                          # blocks until data/EOF or 0.1 s: no spin
                        out, eof, over = _drain(fd, out)
                    res["eof"] = eof
                    if over: res["outcome"] = "oversize"
                    elif not eof: res["outcome"] = "no_eof"
                    break
                if eof:                                                    # EOF before the main process exited
                    try: p.wait(timeout=max(0.0, min(1.0, deadline - time.monotonic())))
                    except subprocess.TimeoutExpired: pass
                    continue                                               # loop re-checks the deadline and exit
                sel.select(min(0.1, left))
    finally:
        # CLEANUP BUDGET (separate from the 30 s execution deadline above): every stage is independent and bounded, so a
        # failing stage never skips the next one; any stage error is recorded and makes browser_pass fail (fail closed).
        # Bounds: end session <= 7 s, wait <= 5 s, sweep <= 5 s, profile removal <= RM_TIMEOUT. All within CHECK_TIMEOUT.
        errs = res["cleanup_errors"]; t_cl = time.monotonic()
        def stage(name, fn):
            try: return fn()
            except Exception as e:                      # noqa: BLE001 - recorded; never skips later stages
                errs.append("%s: %s" % (name, e.__class__.__name__)); return None
        if sel is not None: stage("selector close", sel.close)
        if p is not None:
            stage("pipe close", p.stdout.close)
            stage("end session", lambda: _end_session(sid))
            def reap():
                try: p.wait(timeout=5)
                except subprocess.TimeoutExpired: errs.append("main process not reaped")
            stage("reap", reap)
            res["exit"] = p.returncode
        else:
            res["exit"] = None
        swept = stage("sweep", sweep); res["escaped"] += swept or 0
        live = stage("live count", live_count)
        sess = stage("session count", lambda: len(_session_pids(sid)) if sid is not None else 0)
        res["survivors"] = None if live is None or sess is None else live + sess           # live processes only
        res["zombies"] = stage("zombie count", zombie_count)                               # exited, unreaped
        if prof is not None: stage("profile removal", lambda: _remove_profile(prof))
        res["profile_removed"] = prof is None or stage("profile check", lambda: _profile_gone(prof)) is True
        res["cleanup_seconds"] = time.monotonic() - t_cl                        # exact, never rounded
        if not timing_ok(res["cleanup_seconds"], CLEANUP_BUDGET):
            errs.append("cleanup over budget: %.1fs > %.0fs" % (res["cleanup_seconds"], CLEANUP_BUDGET))
        res["bytes"] = len(out); res["truncated"] = len(out) > EXCERPT
        res["excerpt"] = "".join(chr(c) if 0x20 <= c < 0x7f and c != 0x5c else "\\x%02x" % c for c in out[:EXCERPT])
    if res["outcome"] is None:
        m = re.fullmatch(rb"\s*<html><head></head><body>(true|false)</body></html>\s*", out)
        res["outcome"] = "parsed" if m else "unparsed"
        if m: res["value"] = m.group(1) == b"true"
    return res


def _proc_state(pid):
    """-> (state, session id, uid) or None; state 'Z' = exited, not yet reaped (cannot run or be signalled)."""
    try:
        with open("/proc/%d/stat" % pid, "rb") as f: data = f.read()
        uid = os.stat("/proc/%d" % pid).st_uid
    except OSError: return None
    rest = data[data.rfind(b")") + 2:].split()
    return (rest[0].decode(), int(rest[3]), uid) if len(rest) > 3 else None


def _other_uid_pids(live=True):
    """Processes of our uid other than ourselves (live only, unless live=False). The probe runs in its own PID namespace
    (unshare --pid --mount-proc --kill-child), so this sees every process the browser could have left, even outside its
    session."""
    me, uid, out = os.getpid(), os.getuid(), []
    for d in os.listdir("/proc"):
        if not d.isdigit() or int(d) == me: continue
        st = _proc_state(int(d))
        if st and st[2] == uid and (st[0] != "Z" or not live): out.append(int(d))
    return out


def _session_pids(sid):
    """Live (non-zombie) processes of the browser's session."""
    out = []
    for d in os.listdir("/proc"):
        if not d.isdigit(): continue
        st = _proc_state(int(d))
        if st and st[1] == sid and st[0] != "Z": out.append(int(d))
    return out


def check(chrome, phase, userns):
    fds = fd_report()                                     # first, before anything else opens a file
    R = []
    def add(cid, ok, detail): R.append([cid, "PASS" if ok is True else "FAIL" if ok is False else "UNVERIFIED", detail])
    caps = status_caps()
    zero = all(caps.get(k) == ["0000000000000000"] for k in ("CapInh", "CapPrm", "CapEff", "CapBnd", "CapAmb"))
    add(ID_CAPS, zero and caps.get("NoNewPrivs") == ["1"], caps)
    try:
        owner, own = ns_owner(); want = tuple(int(x) for x in userns.split(":"))
        add(ID_NS, owner == want and own == want, {"owner": owner, "own": own, "want": want})
    except (OSError, ValueError) as e: add(ID_NS, False, e.__class__.__name__)
    add(ID_FDS, fds_ok(fds), fds)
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
    add(ID_RAW, raw_ok(matrix, pgr, os.getgid()), {"matrix": matrix, "ping_group_range": pgr, "gid": os.getgid()})
    nl = N.Netlink()
    try:
        look = {}
        for fam, lst in ((socket.AF_INET, PUBLIC4), (socket.AF_INET6, PUBLIC6)):
            for ip, _ in lst:
                k, v = N.route_get(nl, fam, ip)
                look[ip] = v if k == "error" else {"route_type": v["type"], "table": v["table"]}
    finally: nl.close()
    bad = {ip: v for ip, v in look.items() if not (v in ("ENETUNREACH",) or (isinstance(v, dict) and v["route_type"] in (RT_UNREACHABLE, RT_PROHIBIT, RT_BLACKHOLE)))}
    add(ID_LOOKUP, not bad, look)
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
    add(ID_CONN, worst, conn)
    if phase == "after":
        lc = probe_conn(socket.AF_INET, "192.0.2.1", 9, "tcp")
        add(ID_LOCAL, lc == "ECONNREFUSED", lc)
    b = browser_online(chrome)
    want = phase == "after"
    add(id_browser(phase), browser_pass(b, want), b)
    print(json.dumps({"phase": phase, "results": R}, sort_keys=True, allow_nan=False))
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
        if name is None or name in out: raise ValueError("duplicate or missing link name")     # R31-RV03-A: never collapse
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


def valid_check(obj, phase):
    """Exact schema: {"phase": phase, "results": [[id, verdict, detail], ...]} with exactly ids_for(phase), in order."""
    return (isinstance(obj, dict) and set(obj) == {"phase", "results"} and obj["phase"] == phase
            and isinstance(obj["results"], list) and all(isinstance(r, list) and len(r) == 3 and r[1] in VERDICTS
                                                          for r in obj["results"])
            and [r[0] for r in obj["results"]] == ids_for(phase))


def run_bounded(argv, timeout, grace=10):
    """Run argv in its own session with stdout/stderr pipes. -> (rc, out, err, pipes, timed_out).
    On timeout: SIGKILL the whole session, then wait for the pipes and the reap under ONE absolute deadline, `grace`
    seconds in total (R31-RV02-B); if a descendant that left the session still holds the pipes, give up (close our ends)
    rather than hang. A timeout is always reported. Bound per check: timeout + grace (180 + 10 s)."""
    p = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         close_fds=True, start_new_session=True)
    pipes = ("pipe:[%d]" % os.fstat(p.stdout.fileno()).st_ino, "pipe:[%d]" % os.fstat(p.stderr.fileno()).st_ino)
    try: out, err = p.communicate(timeout=timeout); return p.returncode, out, err, pipes, False
    except subprocess.TimeoutExpired: pass
    end = time.monotonic() + grace                   # R31-RV02-B: ONE absolute grace deadline for everything below
    try: os.killpg(p.pid, signal.SIGKILL)
    except ProcessLookupError: pass
    try: out, err = p.communicate(timeout=max(0.0, end - time.monotonic()))
    except subprocess.TimeoutExpired:
        p.kill(); out, err = b"", b"pipes still held by an escaped descendant after the grace period"
        for f in (p.stdout, p.stderr):
            try: f.close()
            except OSError: pass
        try: p.wait(timeout=max(0.0, end - time.monotonic()))
        except subprocess.TimeoutExpired: pass
    return p.returncode, out, err, pipes, True


CHECK_TIMEOUT = 180


class StrictJSONError(ValueError):
    pass


def _no_dupes(pairs):
    d = {}
    for k, v in pairs:
        if k in d: raise StrictJSONError("duplicate key %r" % k)
        d[k] = v
    return d


def _no_constants(name):
    raise StrictJSONError("non-finite constant %s" % name)


def _finite_float(lit):
    """R31-RV04-A (Rev6h): a float literal that overflows (e.g. 1e400) would decode to +/-inf; reject it."""
    v = float(lit)
    if not math.isfinite(v): raise StrictJSONError("non-finite number %s" % lit)
    return v


def strict_json(text):
    """R31-RV04-A: JSON with no duplicate keys (any depth), no NaN/Infinity/-Infinity literals and no float literal
    that overflows to an infinity. Raises ValueError (StrictJSONError for the strict-only violations)."""
    return json.loads(text, object_pairs_hook=_no_dupes, parse_constant=_no_constants, parse_float=_finite_float)


def parse_check_output(out):
    """R31-RV-04: the check child's stdout must be EXACTLY one line: strict UTF-8, one JSON object, one trailing newline,
    nothing before or after. -> (obj, None) or (None, reason)."""
    try: text = out.decode("utf-8", "strict")
    except UnicodeDecodeError: return None, "stdout is not valid UTF-8"
    if not text.endswith("\n") or text.count("\n") != 1 or "\r" in text: return None, "stdout is not exactly one line"
    try: obj = strict_json(text[:-1])
    except StrictJSONError as e: return None, "stdout violates strict JSON (%s)" % e
    except ValueError: return None, "stdout is not valid JSON"
    if not isinstance(obj, dict): return None, "stdout JSON is not an object"
    return obj, None


def run_check(chrome, phase, userns):
    """Run `check` unprivileged; require exit 0 and the exact schema; then the PARENT verifies that the child's fds 1 and
    2 were exactly the pipes it created (inode identity), overriding the fd check to FAIL otherwise. A timeout is an
    explicit no-go (UNVERIFIED), never a pass, and never an unbounded wait."""
    rc, out, err, pipes, timed_out = run_bounded(
        SETPRIV + ["/usr/bin/python3", "-I", "-S", os.path.join(HERE, "r31_probe.py"), "check", "--chrome", chrome,
                   "--phase", phase, "--userns", userns], CHECK_TIMEOUT)
    if timed_out:
        return {"phase": phase, "results": [["check process", "UNVERIFIED", "timed out after %ds: %s" % (CHECK_TIMEOUT, err.decode(errors="replace")[-300:])]]}
    obj, why = parse_check_output(out)
    if rc != 0 or why or not valid_check(obj, phase):
        return {"phase": phase, "results": [["check process", "FAIL", "rc=%s %s err=%s" % (rc, why or "invalid schema", err.decode(errors="replace")[-400:])]]}
    for r in obj["results"]:
        if r[0] == ID_FDS:
            try: fds = {int(k): tuple(v) for k, v in r[2].items()}
            except (AttributeError, TypeError, ValueError): fds = {}
            if not fds_ok(fds, pipes): r[1] = "FAIL"; r[2] = {"child": r[2], "parent_pipes": pipes}
    return obj


class RealOps:
    """The real side effects of `inner`, kept in one place so tests can substitute fakes (no root needed)."""
    netlink = staticmethod(N.Netlink); set_up = staticmethod(N.set_up); link_index = staticmethod(N.link_index)
    snapshot = staticmethod(N.snapshot); create_dummy = staticmethod(N.create_dummy); add_addr4 = staticmethod(N.add_addr4)
    run_check = staticmethod(lambda chrome, phase, userns: run_check(chrome, phase, userns))

    @staticmethod
    def userns():
        fd = os.open("/proc/self/ns/user", os.O_RDONLY | os.O_CLOEXEC)
        try: st = os.fstat(fd); return "%d:%d" % (st.st_dev, st.st_ino)
        finally: os.close(fd)

    @staticmethod
    def pidns():
        """Inode of this process's PID namespace ("pid:[N]"), so `outer` can prove it is gone afterwards."""
        return os.readlink("/proc/self/ns/pid")

    @staticmethod
    def disable_ipv6(name):
        path = "/proc/sys/net/ipv6/conf/%s/disable_ipv6" % name
        with open(path, "w") as f: f.write("1\n")
        with open(path) as f: return f.read().strip() == "1"


INIT_IDS = ["I0 initial links exactly lo, up",
            "I0 initial addresses only 127.0.0.1/8 (and ::1/128) on lo",
            "I0 initial routes only via lo: no gateway/via/multipath/nexthop/encap, no default route",
            "I0 initial nexthop objects: none (or unsupported)"]


def initial_checks(s):
    """R31-RV-03: semantic validation of the loopback-only snapshot, BEFORE any browser check or dummy setup.
    -> [[id, PASS|FAIL, detail]] in INIT_IDS order. Malformed input FAILs. This validates the starting state only;
    the snapshots remain discovery data for manual review and never certify the final allowlist (design rev 3 §8.1);
    policy rules are recorded for that review, not judged here. The schema is validated first (R31-RV03-A)."""
    out = []
    def add(i, ok, d): out.append([INIT_IDS[i], "PASS" if ok else "FAIL", d])
    if not valid_snapshot(s):                                          # R31-RV03-A: complete schema first
        return [[i, "FAIL", "snapshot schema invalid"] for i in INIT_IDS]
    try:
        L = links_summary(s); lo = L.get("lo", {}).get("index")
        add(0, len(s["links"]) == 1 and set(L) == {"lo"} and L["lo"]["up"], L)
        a4 = addr_summary(s, "addrs4", socket.AF_INET); a6 = addr_summary(s, "addrs6", socket.AF_INET6)
        add(1, a4 == [(lo, "127.0.0.1", 8)] and set(a6) <= {(lo, "::1", 128)}, {"v4": a4, "v6": a6})
        find, _, _ = route_findings(s, -1)
        oifs = sorted({next((struct.unpack("=i", bytes.fromhex(v))[0] for t, n, v in r["attrs"] if t == N.RTA_OIF), None)
                       for k in ("routes4", "routes6") for r in s[k]}, key=str)
        add(2, not find and oifs == [lo] and len(s["routes4"]) >= 1, {"findings": find, "oifs": oifs})
        add(3, s["nexthops"] in ([], "unsupported"), s["nexthops"])
    except (KeyError, TypeError, ValueError, AttributeError, struct.error, OSError) as e:
        out = [[i, "FAIL", "malformed snapshot: %s" % e.__class__.__name__] for i in INIT_IDS]
    return out


def timed_out(check):
    """True if a check result is run_bounded's explicit timeout (the only 'check process' UNVERIFIED entry)."""
    res = check.get("results") if isinstance(check, dict) else None
    return (isinstance(res, list) and len(res) == 1 and isinstance(res[0], list) and len(res[0]) == 3
            and res[0][0] == "check process" and res[0][1] == "UNVERIFIED")


def inner(chrome, ops=RealOps):
    rec = {"kernel": os.uname().release, "trusted_userns": ops.userns(), "pid_ns": ops.pidns()}
    nl = ops.netlink()
    try:
        ops.set_up(nl, ops.link_index(nl, "lo"))
        rec["snapshot_lo_only"] = ops.snapshot(nl)
        rec["initial"] = initial_checks(rec["snapshot_lo_only"])
        if any(r[1] != "PASS" for r in rec["initial"]):
            # R31-RV-03: fail closed before any browser check or dummy setup
            rec["aborted"] = "initial snapshot invalid: no browser check, no dummy created"
            return rec, 1
        rec["check_lo_only"] = ops.run_check(chrome, "before", rec["trusted_userns"])
        if timed_out(rec["check_lo_only"]):
            # fail closed (owner-selected option A, review 7746521296): stop here, before any dummy setup or second check;
            # the structured timeout evidence is kept, and outer's PID-namespace teardown ends anything left
            rec["aborted"] = "initial check timed out: no dummy created, no second check"
            return rec, 2
        try:
            ops.create_dummy(nl, "qa0")
            qa0 = ops.link_index(nl, "qa0")
            v6off = ops.disable_ipv6("qa0")
            ops.add_addr4(nl, qa0, "192.0.2.1", 32)
            ops.set_up(nl, qa0)
            rec["dummy"] = {"created": True, "ipv6_disabled": v6off}
        except OSError as e:
            rec["dummy"] = {"created": False, "errno": ename(e.errno)}
            return rec, 2
        rec["snapshot_qa0"] = ops.snapshot(nl)
    finally:
        nl.close()
    s = rec["snapshot_qa0"]
    P = []
    def add(cid, ok, detail): P.append([cid, "PASS" if ok else "FAIL", detail])
    try:
        if not valid_snapshot(s): raise ValueError("snapshot schema invalid")
        L = links_summary(s); a4 = addr_summary(s, "addrs4", socket.AF_INET); a6 = addr_summary(s, "addrs6", socket.AF_INET6)
        find, via_qa0, ok_qa0 = route_findings(s, qa0)
        add(PROV_IDS[0], len(s["links"]) == 2 and set(L) == {"lo", "qa0"} and L["qa0"]["kind"] == "dummy" and L["qa0"]["up"] and L["lo"]["up"], L)
        add(PROV_IDS[1], a4 == sorted({(L["lo"]["index"], "127.0.0.1", 8), (qa0, "192.0.2.1", 32)}) if "lo" in L else False, a4)
        add(PROV_IDS[2], rec["dummy"]["ipv6_disabled"] and not any(i == qa0 for i, _, _ in a6), a6)
        add(PROV_IDS[3], not find, find)
        add(PROV_IDS[4], ok_qa0, via_qa0)
        add(PROV_IDS[5], s["nexthops"] in ([], "unsupported"), s["nexthops"])
    except (KeyError, TypeError, ValueError, AttributeError, struct.error, OSError) as e:
        P = [[i, "FAIL", "malformed snapshot: %s: %s" % (e.__class__.__name__, e)] for i in PROV_IDS]
    rec["provisional"] = P
    rec["check_qa0"] = ops.run_check(chrome, "after", rec["trusted_userns"])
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


MARKER = "R31-RECORD"


def parse_record(out):
    """R31-RV-04: inner's stdout must contain the marker EXACTLY ONCE, at the start of a line, as
    "R31-RECORD {json object}", in strict UTF-8. Any duplicate, stray or embedded marker, a malformed marker line,
    invalid encoding or invalid/non-object JSON is rejected. -> (raw_json, rec, None) or (None, None, reason)."""
    try: text = out.decode("utf-8", "strict")
    except UnicodeDecodeError: return None, None, "record output is not valid UTF-8"
    n = text.count(MARKER)
    if n != 1: return None, None, "expected exactly one %s marker, found %d" % (MARKER, n)
    lines = [l for l in text.split("\n") if MARKER in l]
    m = re.fullmatch(r"R31-RECORD (\{.*\})", lines[0])
    if not m: return None, None, "malformed %s line" % MARKER
    try: rec = strict_json(m.group(1))
    except StrictJSONError as e: return None, None, "record violates strict JSON (%s)" % e
    except ValueError: return None, None, "record is not valid JSON"
    if not isinstance(rec, dict): return None, None, "record is not a JSON object"
    return m.group(1), rec, None


def pidns_remaining(ns, proc="/proc"):
    """From OUTSIDE (root, host PID namespace): how many processes are DIRECT members of PID namespace `ns`
    ("pid:[N]"). -> int, or None when that cannot be established (fail closed: the caller reports UNVERIFIED).

    Only a process that genuinely disappeared during the scan is skipped: readlink failing with ENOENT/ESRCH AND an
    explicit os.lstat of its /proc entry then failing with ENOENT/ESRCH. Any other error (EACCES, EPERM, EIO, ...), or an ENOENT whose /proc entry still exists,
    makes the result None; so does an lstat recheck failing for any other reason (EACCES, EIO, ...). A malformed `ns` or an unreadable `proc` is also None.

    Scope: /proc/PID/ns/pid names a process's innermost PID namespace, so processes in a NESTED PID namespace created
    inside the probe's are not counted here. The primary guarantee is the kernel's: when the probe namespace's init
    (`inner`, under unshare --kill-child) exits, every process in it and in any namespace nested in it is killed.
    This count is secondary, observed evidence of that teardown."""
    if not (isinstance(ns, str) and re.fullmatch(r"pid:\[[0-9]+\]", ns)): return None
    try: names = os.listdir(proc)
    except OSError: return None
    n = 0
    for d in names:
        if not d.isdigit(): continue
        try: link = os.readlink(os.path.join(proc, d, "ns", "pid"))
        except OSError as e:
            if e.errno not in (errno.ENOENT, errno.ESRCH): return None      # inaccessible: cannot vouch for it
            try: os.lstat(os.path.join(proc, d))                            # explicit recheck (lexists hides errors)
            except OSError as e2:
                if e2.errno in (errno.ENOENT, errno.ESRCH): continue        # genuinely gone
                return None                                                 # recheck itself failed: unverifiable
            return None                                                     # still present but unreadable: inconsistent
        if link == ns: n += 1
    return n


def outer(chrome):
    if os.geteuid() != 0: print("R31 PROBE NOT VERIFIED: must run as root"); return 2
    why = trusted_path(chrome)
    if why: print("R31 PROBE NOT VERIFIED: Chromium path not trusted (%s)" % why); return 2
    print("Chromium binary sha256 (recorded; the pinned download was verified by fetch_binaries): %s" % sha256_file(chrome))
    # own network, PID and mount namespaces (+ fresh /proc): when inner ends, the kernel kills every process left in it
    p = subprocess.run(["/usr/bin/unshare", "--net", "--pid", "--mount", "--mount-proc", "--fork", "--kill-child", "--",
                        "/usr/bin/python3", "-I", "-S",
                        os.path.join(HERE, "r31_probe.py"), "inner", "--chrome", chrome],
                       stdin=subprocess.DEVNULL, capture_output=True, timeout=900, close_fds=True)
    sys.stderr.write(p.stderr.decode(errors="replace")[-2000:])
    raw, rec, why = parse_record(p.stdout)
    if why:
        print("R31 PROBE NOT VERIFIED: %s (inner rc=%s)" % (why, p.returncode))
        print(p.stdout[-2000:].decode("ascii", "backslashreplace")); return 2
    return report(raw, rec, p.returncode, pidns_remaining)


def well_formed_section(entries):
    """A results list whose every entry is [str id, verdict in VERDICTS, detail]."""
    return (isinstance(entries, list)
            and all(isinstance(r, list) and len(r) == 3 and isinstance(r[0], str) and r[1] in VERDICTS for r in entries))


def report(raw, rec, inner_rc, teardown_count):
    """R31-RV04-B: controlled reporting. The evidence (record SHA-256 and the raw record) is printed FIRST and always;
    per-check lines are printed only for well-formed sections; any reporting error is caught and makes the result at
    least NOT VERIFIED, never a traceback; the PID-namespace teardown check always runs; explicit FAIL keeps precedence.
    -> final exit code (0 OK, 1 FAIL, 2 NOT VERIFIED)."""
    print("R31-RECORD-SHA256 %s" % hashlib.sha256(raw.encode()).hexdigest())
    print("----- BEGIN R31 RECORD (record-only discovery; not an allowlist) -----")
    print(raw)
    print("----- END R31 RECORD -----")
    shape = 0
    try:
        print("R31 kernel: %s" % json.dumps(rec.get("kernel")))
        print("R31 dummy: %s" % json.dumps(rec.get("dummy"), sort_keys=True))
        for sect in ("initial", "provisional"):
            entries = rec.get(sect)                       # missing = malformed, never an empty pass
            if well_formed_section(entries):
                for cid, v, d in entries: print("R31 %s %s" % (v, cid))
            else: print("R31 UNVERIFIED section %s is malformed; not reported" % sect); shape = 2
        for sect in ("check_lo_only", "check_qa0"):
            c = rec.get(sect)
            entries = c.get("results") if isinstance(c, dict) else None
            if well_formed_section(entries):
                for cid, v, d in entries: print("R31 %s [%s] %s" % (v, sect, cid))
            else: print("R31 UNVERIFIED section %s is malformed; not reported" % sect); shape = 2
    except Exception as e:                                  # noqa: BLE001 - reporting must never traceback
        print("R31 UNVERIFIED reporting error: %s" % e.__class__.__name__); shape = 2
    try: left = teardown_count(rec.get("pid_ns"))
    except Exception: left = None                           # noqa: BLE001 - unverifiable, never a pass
    # R31-RV04-B (Rev6h): validate the counter contract FIRST (a non-negative int, never bool/float/str/None);
    # anything outside it is UNVERIFIED. Only then: 0 -> PASS, > 0 -> FAIL.
    valid = type(left) is int and left >= 0
    td = 2 if not valid else 0 if left == 0 else 1
    print("R31 %s outer: probe PID namespace %s torn down (%s processes left)" % (
        {0: "PASS", 1: "FAIL", 2: "UNVERIFIED"}[td], json.dumps(rec.get("pid_ns")), left))
    try: own = verdict_of(rec)
    except Exception: own = 2                               # noqa: BLE001
    rc = combine(combine(combine(own, inner_rc), td), shape)
    if inner_rc != own: print("R31 note: inner exit %s differs from the record's verdict %s; the stricter applies" % (inner_rc, own))
    print("R31 %s" % {0: "PROBE OK", 1: "PROBE FAIL", 2: "PROBE NOT VERIFIED (no-go)"}[rc])
    return rc


REC_KEYS = {"kernel", "trusted_userns", "pid_ns", "snapshot_lo_only", "initial", "check_lo_only", "dummy", "snapshot_qa0", "provisional", "check_qa0"}
# a record with "aborted" (initial check timed out) never has the full key set, so it can never be OK
SNAP_KEYS = {"links", "addrs4", "addrs6", "routes4", "routes6", "rules4", "rules6", "nexthops"}


def valid_snapshot(s):
    """Shape plus minimal completeness (at least one link and one IPv4 route recorded). This only guards against an
    empty or truncated record: the snapshots are discovery data for MANUAL review and never certify isolation."""
    return (isinstance(s, dict) and set(s) == SNAP_KEYS
            and all(isinstance(s[k], list) for k in ("links", "addrs4", "addrs6", "routes4", "routes6"))
            and all(isinstance(s[k], list) or s[k] == "unsupported" for k in ("rules4", "rules6", "nexthops"))
            and len(s["links"]) >= 1 and len(s["routes4"]) >= 1)


def verdict_of(rec):
    """Outer's own verdict from the record. OK (0) only if the record has exactly the expected top-level keys, both
    snapshots, the dummy created, provisional ids == PROV_IDS and both checks valid (valid_check), all PASS.
    An explicit FAIL anywhere -> 1 (it wins over incompleteness); otherwise anything missing, extra, malformed or
    UNVERIFIED -> 2."""
    res = []
    if isinstance(rec, dict):
        for sec in ("initial", "provisional"):
            if isinstance(rec.get(sec), list): res += [r for r in rec[sec] if isinstance(r, list) and len(r) == 3]
        for sec in ("check_lo_only", "check_qa0"):
            c = rec.get(sec)
            if isinstance(c, dict) and isinstance(c.get("results"), list): res += [r for r in c["results"] if isinstance(r, list) and len(r) == 3]
    if any(r[1] == "FAIL" for r in res): return 1
    if not (isinstance(rec, dict) and set(rec) == REC_KEYS and isinstance(rec["dummy"], dict)
            and rec["dummy"].get("created") is True and rec["dummy"].get("ipv6_disabled") is True
            and valid_snapshot(rec["snapshot_lo_only"]) and valid_snapshot(rec["snapshot_qa0"])
            and isinstance(rec["initial"], list) and [r[0] if isinstance(r, list) and len(r) == 3 else None for r in rec["initial"]] == INIT_IDS
            and all(r[1] in VERDICTS for r in rec["initial"])
            and isinstance(rec["provisional"], list) and [r[0] if isinstance(r, list) and len(r) == 3 else None for r in rec["provisional"]] == PROV_IDS
            and all(r[1] in VERDICTS for r in rec["provisional"])
            and valid_check(rec["check_lo_only"], "before") and valid_check(rec["check_qa0"], "after")): return 2
    return 0 if all(r[1] == "PASS" for r in res) else 2


def combine(a, b):
    """Stricter of two verdicts, with FAIL (1) winning over NOT VERIFIED (2)."""
    a = a if a in (0, 1, 2) else 2; b = b if b in (0, 1, 2) else 2
    return 1 if 1 in (a, b) else 2 if 2 in (a, b) else 0


def main(a):
    def opt(k):
        i = a.index(k); return a[i + 1]
    if a[:1] == ["outer"]: return outer(opt("--chrome"))
    if a[:1] == ["inner"]:
        try: rec, rc = inner(opt("--chrome"))
        except (N.NLError, OSError, ValueError, subprocess.SubprocessError) as e:
            rec, rc = {"error": "%s: %s" % (e.__class__.__name__, e)}, 2
        print("R31-RECORD " + json.dumps(rec, sort_keys=True, separators=(",", ":"), allow_nan=False)); return rc
    if a[:1] == ["check"]: return check(opt("--chrome"), opt("--phase"), opt("--userns"))
    print("usage error"); return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
