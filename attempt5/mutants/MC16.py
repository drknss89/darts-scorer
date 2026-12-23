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


# ---------- R31-D06-A (Rev3.1): instrumentation only. Evidence, never a verdict input. ----------
# Browser stderr is CLASSIFIED into fixed category IDs; no raw stderr byte is retained, persisted or published.
# Bounds: line buffer 4 KiB, <= 16 x 4 KiB reads per pump, 4 MiB classified, serialized diag <= 6144 bytes.
# Residual confounds (disclosed, not removed): fd 2 is a pipe instead of /dev/null; pump adds bounded work before the
# existing select, so an exit within one pump of the deadline may be seen one iteration later; once draining stops
# (loop end for any reason, or a stderr read failure) the browser may block on a full stderr pipe until the session ends.
DIAG_LINE_CAP, DIAG_PUMP_READS, DIAG_PUMP_CHUNK = 4096, 16, 4096
DIAG_PROCESS_CAP, DIAG_CAP, DIAG_COUNT_MAX, DIAG_T_MAX, DIAG_SIG_T_MAX = 4 * 1024 * 1024, 6144, 2 ** 31 - 1, 31.0, 240.0
DIAG_TABLE = (("S01", (b"Failed to connect to the bus",)), ("S02", (b"system_bus_socket",)), ("S03", (b"XDG_RUNTIME_DIR",)),
              ("S04", (b"GPU process exited", b"GPU process isn't usable")), ("S05", (b"gpu_init", b"Failed to initialize GPU")),
              ("S06", (b"Network service crashed",)), ("S07", (b"/dev/shm", b"shared memory")), ("S08", (b"Fontconfig",)),
              ("S09", (b"crashpad",)), ("S10", (b"zygote", b"Zygote")), ("S11", (b"sandbox", b"Sandbox")),
              ("S12", (b"Check failed",)), ("S13", (b"Received signal",)), ("S14", (b"inotify",)),
              ("S15", (b"DevTools listening",)), ("S16", (b"headless", b"Headless")), ("S17", (b"proxy", b"Proxy")),
              ("S18", (b"getaddrinfo", b"HostResolver")))
DIAG_IDS = tuple(i for i, _ in DIAG_TABLE)
DIAG_LEVELS = ("INFO", "WARNING", "ERROR", "FATAL", "VERBOSE", "none")
DIAG_INCOMPLETE = ("read", "process", "unprocessed", "stopped", "unread", "setup")   # declaration order = canonical order
# Rev3.2 semantics: complete <=> EOF observed AND no gap. "unread" = handling stopped before an observed EOF (only a
# prefix was categorized); "setup" = stderr setup failed (nothing read). A pending fragment is classified only at a TRUE
# EOF (as one unterminated line); fragments at the processing cap, in discard mode or without EOF are never classified.
# Rev3.3: "unprocessed" <=> KNOWN read-but-undecided bytes exist (cap excess or cap-cut fragment, reads in discard mode,
# the line/chunk a processing failure stopped, a fragment dropped without true EOF); unprocessed_bytes = saturated count.
DIAG_STOP = ("deadline", "main_exit", "oversize", "eof", "error")
DIAG_ERRNO = ("ok", "ESRCH", "EPERM", "other")
DIAG_RC_SEEN = ("loop_poll", "reap", "never")
DIAG_WITHHELD_REASONS = ("malformed", "unexpected_location")
DIAG_STATUS_ONLY = ("missing", "unavailable")               # status-line reasons only (never stored in a record)


def _canon(reasons):
    """The one canonical, unique reason list (DIAG_INCOMPLETE declaration order) used by every producer/validator/status."""
    return [x for x in DIAG_INCOMPLETE if x in reasons]


def _sat(n):
    return min(int(n), DIAG_COUNT_MAX)


def _clamp(x, hi):
    return min(hi, max(0.0, float(x)))


class StderrEvidence:
    """Bounded, fair, classification-only reader for the browser's stderr (R31-D06-A A1/A2). Never raises out of pump()
    or finalize(); a read failure unregisters fd 2 and marks the evidence incomplete ("read"); a classification failure
    switches to discard mode (keep draining, drop bytes) and marks it incomplete ("process")."""

    def __init__(self, fd, t0, clock, unregister=lambda fd: None, reader=None):
        self.fd, self.t0, self.clock, self.unregister = fd, t0, clock, unregister
        self.reader = reader if reader is not None else os.read
        self.buf = bytearray(); self.skipping = False; self.mode = "classify"     # classify | discard | closed
        self.lines = self.bytes = self.unknown_lines = self.unknown_bytes = self.long_lines = 0
        self.unterminated = self.unprocessed = self.processed = 0
        self.levels = dict.fromkeys(DIAG_LEVELS, 0); self.ids = {}; self.last_t = 0.0
        self.eof = False; self.err = None; self.incomplete = set(); self.stop = None; self.stop_s = None
        self.capped = False; self.flushed = False
        self._obs = self._dec = 0     # Rev3.3 P1: bytes returned by read (clamped) / bytes with a successful final decision

    def _close(self):
        if self.mode != "closed":
            self.mode = "closed"
            try: self.unregister(self.fd)
            except Exception: pass                          # noqa: BLE001 - evidence only

    def pump(self, stop_at):
        """At most DIAG_PUMP_READS non-blocking reads; the stop time is checked before EVERY read."""
        try:
            for _ in range(DIAG_PUMP_READS):
                if self.mode == "closed" or self.clock() >= stop_at: return
                try: chunk = self.reader(self.fd, DIAG_PUMP_CHUNK)
                except BlockingIOError: return
                except Exception:                           # noqa: BLE001 - stderr-attributed read failure
                    self.err = self.err or "read"; self.incomplete.add("read")
                    if self.stop is None: self._stop("error")
                    self._close(); return
                if not chunk:
                    self.eof = True
                    if self.stop is None: self._stop("eof")
                    self._eof_flush()                               # exactly once, BEFORE closing (Rev3.2 C2)
                    self._close(); return
                self._obs = min(self._obs + len(chunk), DIAG_COUNT_MAX + DIAG_PROCESS_CAP)   # Rev3.3 P1: FIRST
                self.bytes = _sat(self._obs); self.last_t = self.clock() - self.t0
                if self.mode == "classify":
                    try: self._feed(chunk)
                    except Exception:                       # noqa: BLE001 - stderr-attributed processing failure
                        self.mode = "discard"; self.err = self.err or "process"; self.incomplete.add("process")
        except Exception:                                   # noqa: BLE001 - never escapes into the browser loop
            self.mode = "discard" if self.mode != "closed" else "closed"
            self.err = self.err or "process"; self.incomplete.add("process")

    def _feed(self, chunk):
        room = DIAG_PROCESS_CAP - self.processed
        if room <= 0:
            self.unprocessed = _sat(self.unprocessed + len(chunk)); self.incomplete.add("unprocessed")
            self.capped = True; return
        part = chunk[:room]
        if len(chunk) > room:
            self.unprocessed = _sat(self.unprocessed + len(chunk) - room); self.incomplete.add("unprocessed")
            self.capped = True                              # the pending fragment is cut: never classified as a line
        self.processed += len(part)
        start = 0
        while start <= len(part):
            nl = part.find(b"\n", start)
            seg = part[start:nl if nl >= 0 else len(part)]
            if self.skipping:                               # skipped overlong tail: decided as it passes, incl. its "\n"
                if nl < 0: self._dec += len(seg); return
                self._dec += len(seg) + 1; self.skipping = False; start = nl + 1; continue
            if len(self.buf) + len(seg) > DIAG_LINE_CAP:
                self.lines = _sat(self.lines + 1); self.long_lines = _sat(self.long_lines + 1)
                self._dec += len(self.buf) + len(seg) + (1 if nl >= 0 else 0); self.buf.clear()
                if nl < 0: self.skipping = True; return
                start = nl + 1; continue
            self.buf += seg
            if nl < 0: return
            n = len(self.buf); self._line(bytes(self.buf)); self._dec += n + 1      # decided only after _line succeeds
            self.buf.clear(); start = nl + 1

    def _line(self, line):
        self.lines = _sat(self.lines + 1)
        lvl = "none"
        if line.startswith(b"["):
            parts = line[1:].split(b":", 4)
            if len(parts) == 5 and parts[0].isdigit() and parts[1].isdigit():
                tok = parts[3]
                if tok in (b"INFO", b"WARNING", b"ERROR", b"FATAL"): lvl = tok.decode("ascii")
                elif tok.startswith(b"VERBOSE") and (tok[7:].isdigit() or tok[7:] == b""): lvl = "VERBOSE"
        self.levels[lvl] = _sat(self.levels[lvl] + 1)
        for cid, subs in DIAG_TABLE:
            if any(x in line for x in subs):
                t = _clamp(self.last_t, DIAG_T_MAX)
                e = self.ids.get(cid)
                if e is None: self.ids[cid] = [1, t, t]
                else: e[0] = _sat(e[0] + 1); e[2] = t
                return
        self.unknown_lines = _sat(self.unknown_lines + 1); self.unknown_bytes = _sat(self.unknown_bytes + len(line))

    def _stop(self, why):
        self.stop = why; self.stop_s = _clamp(self.clock() - self.t0, DIAG_T_MAX)

    def _eof_flush(self):
        """TRUE EOF only, exactly once: the final unterminated line (<= 4 KiB) is classified; an overlong one is only
        counted (already counted in lines/long_lines). Nothing is classified in discard mode or after the processing cap."""
        if self.flushed: return
        self.flushed = True
        try:
            if self.mode == "classify" and not self.capped:
                if self.skipping: self.unterminated = _sat(self.unterminated + 1)
                elif self.buf:
                    self.unterminated = _sat(self.unterminated + 1); n = len(self.buf); self._line(bytes(self.buf))
                    self._dec += n                                  # Rev3.3 P1: decided only after _line succeeds
        except Exception:                                   # noqa: BLE001
            self.err = self.err or "process"; self.incomplete.add("process")
        finally:
            self.buf.clear(); self.skipping = False

    def finalize(self, why):
        """Bounded, never raises. Without an observed EOF the pending fragment belongs to an unfinished line: it is
        dropped (never classified) and the evidence is marked "unread" (only a prefix was categorized)."""
        try:
            if self.stop is None: self._stop(why)
            if not self.eof: self.incomplete.add("unread")
            self.buf.clear(); self.skipping = False
        except Exception:                                   # noqa: BLE001
            self.err = self.err or "process"; self.incomplete.add("process")

    def _reasons(self):
        """Reported reasons: whatever path ended handling, an unobserved EOF is always "unread" (never implied complete)."""
        r = set(self.incomplete); r.discard("unprocessed")
        if self._obs - self._dec > 0: r.add("unprocessed")  # Rev3.3 P1: iff KNOWN read-but-undecided bytes exist
        if not self.eof: r.add("unread")
        return r

    def _unprocessed(self):
        """Rev3.3 P1: saturated known-unprocessed count. _dec <= processed <= DIAG_PROCESS_CAP and _obs is clamped at
        DIAG_COUNT_MAX + DIAG_PROCESS_CAP, so the difference saturates exactly. Inconsistent counters -> -1 (invalid:
        the record is withheld as malformed, never fabricated)."""
        if not (0 <= self._dec <= self.processed <= DIAG_PROCESS_CAP and self._dec <= self._obs): return -1
        return _sat(self._obs - self._dec)

    def as_dict(self):
        return {"lines": self.lines, "bytes": self.bytes, "unknown_lines": self.unknown_lines,
                "unknown_bytes": self.unknown_bytes, "long_lines": self.long_lines, "unterminated": self.unterminated,
                "unprocessed_bytes": self._unprocessed(), "levels": dict(self.levels),
                "ids": {k: {"count": v[0], "first_s": v[1], "last_s": v[2]} for k, v in sorted(self.ids.items())},
                "eof": self.eof, "err": self.err, "complete": bool(self.eof and not self._reasons()),
                "incomplete": _canon(self._reasons()), "stop": self.stop if self.stop in DIAG_STOP else "error",
                "stop_s": self.stop_s}


def _is_int(x, hi=DIAG_COUNT_MAX):
    return type(x) is int and 0 <= x <= hi


def _is_t(x, hi):
    return type(x) is float and math.isfinite(x) and 0.0 <= x <= hi


def valid_diag(d):
    """R31-D06-A A5: strict schema for one browser check's diag (exact keys/types, finite bounded numbers, enums,
    ID set within S01-S18, serialized <= DIAG_CAP). Any exception counts as invalid. -> bool"""
    try:
        if not (isinstance(d, dict) and set(d) == {"v", "stderr", "sig"} and d["v"] == 1 and type(d["v"]) is int): return False
        e = d["stderr"]
        keys = {"lines", "bytes", "unknown_lines", "unknown_bytes", "long_lines", "unterminated", "unprocessed_bytes",
                "levels", "ids", "eof", "err", "complete", "incomplete", "stop", "stop_s"}
        if not (isinstance(e, dict) and set(e) == keys): return False
        if not all(_is_int(e[k]) for k in ("lines", "bytes", "unknown_lines", "unknown_bytes", "long_lines",
                                            "unterminated", "unprocessed_bytes")): return False
        if not (isinstance(e["levels"], dict) and set(e["levels"]) == set(DIAG_LEVELS)
                and all(_is_int(v) for v in e["levels"].values())): return False
        if not (isinstance(e["ids"], dict) and set(e["ids"]) <= set(DIAG_IDS)): return False
        for v in e["ids"].values():
            if not (isinstance(v, dict) and set(v) == {"count", "first_s", "last_s"} and _is_int(v["count"]) and v["count"] >= 1
                    and _is_t(v["first_s"], DIAG_T_MAX) and _is_t(v["last_s"], DIAG_T_MAX) and v["first_s"] <= v["last_s"]):
                return False
        if not (type(e["eof"]) is bool and e["err"] in (None, "read", "process") and type(e["complete"]) is bool): return False
        inc = e["incomplete"]
        if not (isinstance(inc, list) and all(isinstance(x, str) and x in DIAG_INCOMPLETE for x in inc)
                and inc == _canon(inc) and len(inc) == len(set(inc))): return False
        if not (e["stop"] in DIAG_STOP and (e["stop_s"] is None or _is_t(e["stop_s"], DIAG_T_MAX))): return False
        # Rev3.2: contradictory states are rejected
        if e["complete"] != (e["eof"] and not inc): return False             # complete <=> observed EOF and no gap
        if e["eof"] == ("unread" in inc): return False                       # exactly one of: EOF observed / unread
        if e["eof"] != (e["stop"] == "eof"): return False
        if "setup" in inc and (e["bytes"] or e["eof"]): return False         # setup failure: nothing was read
        if (e["err"] is None) != (not ({"read", "process"} & set(inc))) or (e["err"] is not None and e["err"] not in inc):
            return False
        if bool(e["unprocessed_bytes"]) != ("unprocessed" in inc): return False   # Rev3.3 P1: reason <=> known bytes
        if e["unprocessed_bytes"] > e["bytes"]: return False                        # never more than observed
        if max(e["lines"], e["bytes"]) < DIAG_COUNT_MAX:                    # unsaturated counters must add up
            if sum(e["levels"].values()) + e["long_lines"] != e["lines"]: return False
            if e["unknown_lines"] + sum(v["count"] for v in e["ids"].values()) != sum(e["levels"].values()): return False
            if e["unknown_bytes"] > e["bytes"] or e["unterminated"] > e["lines"] or e["long_lines"] > e["lines"]: return False
        g = d["sig"]
        if not (isinstance(g, dict) and set(g) == {"term", "kill", "rc", "rc_seen_by", "recorded"}
                and type(g["recorded"]) is bool): return False
        for k in ("term", "kill"):
            a = g[k]
            if not (isinstance(a, dict) and set(a) == {"attempted_s", "errno"}): return False
            if a["attempted_s"] is None:
                if a["errno"] is not None: return False
            elif not (_is_t(a["attempted_s"], DIAG_SIG_T_MAX) and a["errno"] in DIAG_ERRNO): return False
        if not ((g["rc"] is None or (type(g["rc"]) is int and -255 <= g["rc"] <= 255)) and g["rc_seen_by"] in DIAG_RC_SEEN):
            return False
        return len(json.dumps(d, sort_keys=True, separators=(",", ":"), allow_nan=False)) <= DIAG_CAP
    except Exception:                                       # noqa: BLE001 - invalid, never a crash
        return False


def rebuild_diag(d):
    """A NEW object built only from validated, allowlisted fields (never the input object). Call only if valid_diag(d)."""
    e, g = d["stderr"], d["sig"]
    st = {k: int(e[k]) for k in ("lines", "bytes", "unknown_lines", "unknown_bytes", "long_lines", "unterminated",
                                  "unprocessed_bytes")}
    st["levels"] = {k: int(e["levels"][k]) for k in DIAG_LEVELS}
    st["ids"] = {k: {"count": int(e["ids"][k]["count"]), "first_s": float(e["ids"][k]["first_s"]),
                     "last_s": float(e["ids"][k]["last_s"])} for k in DIAG_IDS if k in e["ids"]}
    st["eof"] = bool(e["eof"]); st["err"] = {"read": "read", "process": "process"}.get(e["err"])
    st["incomplete"] = _canon(e["incomplete"]); st["complete"] = bool(st["eof"] and not st["incomplete"])
    st["stop"] = DIAG_STOP[DIAG_STOP.index(e["stop"])]; st["stop_s"] = None if e["stop_s"] is None else float(e["stop_s"])
    sig = {}
    for k in ("term", "kill"):
        a = g[k]
        sig[k] = {"attempted_s": None if a["attempted_s"] is None else float(a["attempted_s"]),
                  "errno": None if a["errno"] is None else DIAG_ERRNO[DIAG_ERRNO.index(a["errno"])]}
    sig["rc"] = None if g["rc"] is None else int(g["rc"]); sig["rc_seen_by"] = DIAG_RC_SEEN[DIAG_RC_SEEN.index(g["rc_seen_by"])]
    sig["recorded"] = bool(g["recorded"])
    return {"v": 1, "stderr": st, "sig": sig}


def revalidated(d):
    """Rev3.2 C1: a valid diag is rebuilt and the REBUILT object is validated again; otherwise the withheld marker."""
    if not valid_diag(d): return withheld_diag("malformed")
    r = rebuild_diag(d)
    return r if valid_diag(r) else withheld_diag("malformed")


def withheld_diag(reason):
    return {"v": 1, "status": "withheld", "reason": reason}


def _sig_errno(e):
    if e is None: return "ok"
    return {errno.ESRCH: "ESRCH", errno.EPERM: "EPERM"}.get(getattr(e, "errno", None), "other")


def _end_session(sid, sigrec=None):
    """killpg TERM, wait (bounded), killpg KILL, wait (bounded). -> live processes of the session left.
    R31-D06-A A4: with `sigrec`, the FIRST attempt of each signal is recorded (time from sigrec["t0"], errno class).
    Attempted is not delivered: no causation is inferred from it."""
    for sig, wait in ((signal.SIGTERM, 5), (signal.SIGKILL, 2)):
        err = None
        try: os.killpg(sid, sig)
        except ProcessLookupError as e: err = e
        except OSError as e:
            err = e
            _sig_try(sigrec, sig, err)
            raise
        _sig_try(sigrec, sig, err)
        t = time.monotonic() + wait
        while time.monotonic() < t and _session_pids(sid): time.sleep(0.1)
    return len(_session_pids(sid))


def _sig_try(sigrec, sig, err):
    """Evidence only: a recording failure never affects ending the session."""
    if sigrec is None: return
    try: _sig_note(sigrec, sig, err)
    except Exception:                                       # noqa: BLE001 - Rev3.2: explicit, never silent
        try: sigrec["fail"] = True
        except Exception: pass                              # noqa: BLE001


def _sig_note(sigrec, sig, err):
    k = "term" if sig == signal.SIGTERM else "kill"
    if sigrec.get(k) is None:
        sigrec[k] = {"attempted_s": _clamp(time.monotonic() - sigrec["t0"], DIAG_SIG_T_MAX), "errno": _sig_errno(err)}


def browser_online(chrome, sweep=_sweep_uid, live_count=lambda: len(_other_uid_pids()),
                   zombie_count=lambda: len(_other_uid_pids(live=False)) - len(_other_uid_pids()), ctl=None):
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
    t0 = time.monotonic(); deadline = t0 + BROWSER_DEADLINE
    E = None; sigrec = {"t0": t0, "term": None, "kill": None}; loop_done = False   # R31-D06-A evidence state
    setup_failed = False; efb = set()                    # Rev3.3 P2: evidence-only fallback reasons while E is None
    try:
        prof = tempfile.mkdtemp(prefix="r31-prof-")
        env = {"HOME": prof, "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"}
        args = [chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
                "--disable-dev-shm-usage", "--user-data-dir=" + prof, "--dump-dom", PAGE]
        if ctl is not None: args = control_argv(args, ctl)          # D06-C: fixed table only; acceptance passes None
        try:
            p = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL,
                                 env=env, start_new_session=True, close_fds=True)
        except OSError as e:
            res["outcome"] = "launch_error"; res["launch_errno"] = ename(e.errno)
        if p is not None:
            sid = p.pid
            fd = p.stdout.fileno(); os.set_blocking(fd, False)
            sel = selectors.DefaultSelector(); sel.register(fd, selectors.EVENT_READ)
            efd = None                                                    # R31-D06-A A1: same selector
            try:                                                          # Rev3.2 C3: stderr-only setup is contained
                efd = p.stderr.fileno(); os.set_blocking(efd, False)
                sel.register(efd, selectors.EVENT_READ)
                E = StderrEvidence(efd, t0, time.monotonic, unregister=sel.unregister)
            except Exception:                                             # noqa: BLE001 - evidence only
                E = None; setup_failed = True
                if type(efd) is int and efd >= 0 and efd != fd:           # Rev3.3 P2: known, distinct stderr fd only
                    try:
                        if efd in sel.get_map(): sel.unregister(efd)      # also undoes a register that stored, then raised
                    except Exception:                                     # noqa: BLE001 - original selector kept;
                        efb.add("stopped")                                # residual ready-fd spin disclosed (evidence only)
                # the read end is NOT closed here (no new EPIPE/SIGPIPE confound): it closes in the original cleanup
            while True:
                out, eof, over = _drain(fd, out)
                if over: res["outcome"] = "oversize"; loop_done = True; break
                left = deadline - time.monotonic()
                if left <= 0: res["outcome"] = "timeout"; loop_done = True; break   # checked before accepting a main exit
                if p.poll() is not None:
                    res["main_exited"] = True
                    t_td = time.monotonic()
                    try: _end_session(sid, sigrec); res["escaped"] += sweep()   # end every writer; our read end stays open
                    except Exception as e:                                 # noqa: BLE001 - recorded, fails closed
                        res["cleanup_errors"].append("teardown: %s" % e.__class__.__name__)
                        res["outcome"] = "teardown_error"; loop_done = True; break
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
                        if E is not None: E.pump(end)                      # R31-D06-A: after the stdout drain
                    res["eof"] = eof
                    if over: res["outcome"] = "oversize"
                    elif not eof: res["outcome"] = "no_eof"
                    loop_done = True; break
                if eof:                                                    # EOF before the main process exited
                    try: p.wait(timeout=max(0.0, min(1.0, deadline - time.monotonic())))
                    except subprocess.TimeoutExpired: pass
                    continue                                               # loop re-checks the deadline and exit
                if E is not None: E.pump(deadline)                         # R31-D06-A: bounded, before the select
                left = deadline - time.monotonic()                         # Rev3.2 C4: recomputed after the pump
                if left <= 0: continue                                     # back to the original stdout-first loop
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
        def dstage(fn):                                    # R31-D06-A: evidence-only stage; never a cleanup error
            try: return fn()
            except Exception:                              # noqa: BLE001 - marks the evidence incomplete only
                if E is not None: E.incomplete.add("stopped")
                else: efb.add("stopped")                   # Rev3.3 P2: e.g. an eventual stderr close failure after setup failure
                return None
        if E is not None:                                  # R31-D06-A: why stderr handling stopped (no causation)
            why = ("main_exit" if res["main_exited"] else "deadline" if res["outcome"] == "timeout"
                   else "oversize" if res["outcome"] == "oversize" else "error")
            if not loop_done: E.incomplete.add("stopped")
            dstage(lambda: E.finalize(why))
        if sel is not None: stage("selector close", sel.close)
        if p is not None:
            stage("pipe close", p.stdout.close)
            if p.stderr is not None: dstage(p.stderr.close)
            stage("end session", lambda: _end_session(sid, sigrec))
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
        res["diag"] = dstage(lambda: _build_diag(E, sigrec, res, p, setup_failed, efb)) or withheld_diag("malformed")
        res["cleanup_seconds"] = time.monotonic() - t_cl                        # exact, never rounded (diag build inside)
        if not timing_ok(res["cleanup_seconds"], CLEANUP_BUDGET):
            errs.append("cleanup over budget: %.1fs > %.0fs" % (res["cleanup_seconds"], CLEANUP_BUDGET))
        res["bytes"] = len(out); res["truncated"] = len(out) > EXCERPT
        res["excerpt"] = "".join(chr(c) if 0x20 <= c < 0x7f and c != 0x5c else "\\x%02x" % c for c in out[:EXCERPT])
    if res["outcome"] is None:
        m = re.fullmatch(rb"\s*<html><head></head><body>(true|false)</body></html>\s*", out)
        res["outcome"] = "parsed" if m else "unparsed"
        if m: res["value"] = m.group(1) == b"true"
    return res


def _empty_stderr(reasons):
    """Evidence when no stderr reader exists (launch error, or Rev3.2 C3 setup failure). Built without StderrEvidence."""
    return {"lines": 0, "bytes": 0, "unknown_lines": 0, "unknown_bytes": 0, "long_lines": 0, "unterminated": 0,
            "unprocessed_bytes": 0, "levels": dict.fromkeys(DIAG_LEVELS, 0), "ids": {}, "eof": False, "err": None,
            "complete": False, "incomplete": _canon(reasons), "stop": "error", "stop_s": None}


def _build_diag(E, sigrec, res, p, setup_failed=False, efb=()):
    """R31-D06-A A5: producer side. Rebuilt and revalidated before it is emitted; otherwise the withheld marker."""
    st = E.as_dict() if E is not None else _empty_stderr(({"setup", "unread"} if setup_failed else {"stopped", "unread"})
                                                         | set(efb))      # Rev3.3 P2: fixed existing enums only
    rc = p.returncode if p is not None else None
    seen = "loop_poll" if res.get("main_exited") else ("reap" if rc is not None else "never")
    d = {"v": 1, "stderr": st,
         "sig": {"term": sigrec.get("term") or {"attempted_s": None, "errno": None},
                 "kill": sigrec.get("kill") or {"attempted_s": None, "errno": None},
                 "rc": rc if (type(rc) is int and -255 <= rc <= 255) else None, "rc_seen_by": seen,
                 "recorded": not sigrec.get("fail")}}
    return revalidated(d)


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


def _entry_results(phase, userns, fds, add):
    """D06-C: check's pre-browser entry sequence, extracted mechanically (no behaviour change); also used by
    `control` with phase "after"."""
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


def check(chrome, phase, userns):
    fds = fd_report()                                     # first, before anything else opens a file
    R = []
    def add(cid, ok, detail): R.append([cid, "PASS" if ok is True else "FAIL" if ok is False else "UNVERIFIED", detail])
    _entry_results(phase, userns, fds, add)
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


# ---------------------------------------------------------------- R31-D06-C Stage C-1: record-only controls
# Two fixed controls run AFTER both acceptance checks, each in its own fresh unprivileged check child with the SAME entry
# isolation as `after`: B0 = the exact acceptance launch repeated; P = the same launch plus ONE token. Never chosen from
# input. Controls never change the core record verdict; their containment safety S reaches the exit through inner's rc.
CONTROLS = (("B0", ()), ("P", ("--no-proxy-server",)))
CONTROL_IDS = tuple(i for i, _ in CONTROLS)
CTL_ISO = (("caps", ID_CAPS), ("ns", ID_NS), ("fds", ID_FDS), ("raw", ID_RAW), ("lookup", ID_LOOKUP), ("conn", ID_CONN),
           ("local", ID_LOCAL))
OUTER_TIMEOUT = 900; RUN_GRACE = 10; FINAL_RESERVE = 60.0
ADMISSION_LIMIT = float(OUTER_TIMEOUT - CHECK_TIMEOUT - RUN_GRACE - FINAL_RESERVE)            # 650.0
CTL_STDOUT_CAP = 65536; CTL_READ_CHUNK = 4096; CTL_READS_PER_ITER = 16; CTL_COUNT_MAX = 2 ** 31 - 1
CTL_META_CAP = 4096; CTL_TOTAL_CAP = 16384; CTL_INT_MAX = 4096
CTL_STATES = ("not_run", "not_launched", "ran", "child_timeout", "transport_error", "invalid", "error")
CTL_PRE = ("aborted", "dummy", "ipv6", "initial", "provisional", "valid_before", "valid_after", "nonbrowser_before",
           "nonbrowser_after", "child_timeout_before", "child_timeout_after", "unsafe_before", "unsafe_after",
           "safety_detail_malformed")
CTL_SKIP = ("admission", "admission_clock", "k1_unsafe", "k1_unverified", "k1_not_comparable")
CTL_OUTCOMES = ("parsed", "unparsed", "timeout", "no_eof", "oversize", "launch_error")
CTL_SAFETY = ("safe", "none", "fail", "unverified")
ITEM_KEYS = ("id", "state", "reason", "isolation", "provenance", "core", "diag", "t_start_s", "t_end_s", "safety", "facts")
FACT_KEYS = ("isolation", "survivors", "escaped", "profile_removed", "cleanup_errors_n")      # Rev2 R01: closed safety facts
CTL_DRAIN_ITERS = 100                                     # Rev2 R03: hard bound (x 0.1 s select) within the 10 s grace
CORE_KEYS = ("outcome", "value", "exit", "main_exited", "eof", "survivors", "escaped", "zombies", "profile_removed",
             "cleanup_errors_n", "teardown_s", "cleanup_s", "pass")
ENV_KEYS = ("v", "status", "reason", "stop", "safety", "admission", "items")
CTL_WITHHELD = {"v": 1, "status": "withheld", "reason": "malformed"}
CTL_CATEGORIES = ("SAFETY_FAIL", "SAFETY_UNVERIFIED", "NOT_RUN", "NOT_INTERPRETABLE", "BASELINE_NOT_REPRODUCED",
                  "ASSOCIATION_OBSERVED", "PARTIAL_DIFFERENCE", "NO_OBSERVED_IMPROVEMENT")


def control_argv(args, ctl):
    """B0: exactly the acceptance argv. P: + its ONE table token immediately before --user-data-dir. Unknown: KeyError."""
    tokens = dict(CONTROLS)[ctl]
    i = next(n for n, a in enumerate(args) if a.startswith("--user-data-dir="))
    return list(args[:i]) + list(tokens) + list(args[i:])


def control(chrome, ctl, userns):
    """Unprivileged control child. Unknown id: no output, rc 2. Entry = `after` entry; any entry result other than PASS
    means the browser is NOT started (fail closed). Prints exactly one JSON line."""
    table = dict(CONTROLS)
    if not isinstance(ctl, str) or ctl not in table: return 2
    fds = fd_report()                                     # first, before anything else opens a file
    R = []
    def add(cid, ok, detail): R.append([cid, "PASS" if ok is True else "FAIL" if ok is False else "UNVERIFIED", detail])
    _entry_results("after", userns, fds, add)
    b = browser_online(chrome, ctl=ctl) if all(r[1] == "PASS" for r in R) else None
    print(json.dumps({"ctl": ctl, "entry": R, "browser": b}, sort_keys=True, allow_nan=False))
    return 0


class ControlPrelaunch(Exception):
    """Known unlaunched: the failure happened BEFORE Popen was invoked."""


def _drain_eof(fds, gend, clock, mksel):
    """Rev2 R03: bounded fair non-blocking discard reads until every fd reaches EOF or the (single, existing) grace ends.
    -> True only if EOF was verified on every fd. Nothing is retained."""
    live = set(fds)
    if not live: return True
    s = None
    try:
        s = mksel()
        for fd in live: s.register(fd, selectors.EVENT_READ)
        for _ in range(CTL_DRAIN_ITERS):
            if not live: break
            now = clock()
            if now >= gend: break
            for key, _ in s.select(min(0.1, gend - now)):
                for _ in range(CTL_READS_PER_ITER):
                    if clock() >= gend: break
                    try: ch = os.read(key.fd, CTL_READ_CHUNK)
                    except BlockingIOError: break
                    if not ch: s.unregister(key.fd); live.discard(key.fd); break
    except Exception: return False                        # noqa: BLE001
    finally:
        if s is not None:
            try: s.close()
            except Exception: pass                        # noqa: BLE001
    return not live


def run_capped(argv, timeout=None, grace=None, clock=time.monotonic, popen=None, killpg=None, mksel=None, pipe_ids=None,
               attempt=None):
    """Optional-control transport ONLY (acceptance keeps run_bounded). Fair bounded pump: the deadline is checked before
    every iteration and every read; <= CTL_READS_PER_ITER reads of <= CTL_READ_CHUNK bytes per ready fd per iteration;
    stdout is capped BEFORE retention; stderr is counted (saturating), never retained. On timeout/cap/error: SIGKILL the
    session, then ONE absolute grace for kill/reap/EOF-verification/close. -> dict with fixed enums only (no child text).
    Rev2 R03: the launch attempt is marked BEFORE Popen is invoked (a Popen exception propagates: attempted, unknown);
    a plain timeout is reported only when EOF was verified on every pipe within the grace (else fault open_writer)."""
    timeout = CHECK_TIMEOUT if timeout is None else timeout; grace = RUN_GRACE if grace is None else grace
    popen = popen or subprocess.Popen; killpg = killpg or os.killpg; mksel = mksel or selectors.DefaultSelector
    pipe_ids = pipe_ids or (lambda p: ("pipe:[%d]" % os.fstat(p.stdout.fileno()).st_ino,
                                       "pipe:[%d]" % os.fstat(p.stderr.fileno()).st_ino))
    if not (isinstance(argv, list) and argv and all(isinstance(a, str) for a in argv)): raise ControlPrelaunch()
    res = {"state": "transport", "rc": None, "out": b"", "err_n": 0, "pipes": None, "faults": []}
    if attempt is not None: attempt["popen"] = True       # BEFORE invocation: from here on, safety is unestablished
    p = popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, close_fds=True,
              start_new_session=True)
    out = bytearray(); sel = None; finished = False; live = {}
    try:
        res["pipes"] = pipe_ids(p)
        sel = mksel()
        for f, which in ((p.stdout, "out"), (p.stderr, "err")):
            fd = f.fileno(); os.set_blocking(fd, False); sel.register(fd, selectors.EVENT_READ, which); live[fd] = which
        end = clock() + timeout; state = None
        while live and state is None:
            now = clock()
            if now >= end: state = "timeout"; break
            for key, _ in sel.select(min(0.1, end - now)):
                fd, which = key.fd, key.data
                if fd not in live: continue
                for _ in range(CTL_READS_PER_ITER):
                    if clock() >= end: state = "timeout"; break
                    try: chunk = os.read(fd, CTL_READ_CHUNK)
                    except BlockingIOError: break
                    if not chunk: sel.unregister(fd); del live[fd]; break
                    if which == "out":
                        room = CTL_STDOUT_CAP - len(out)
                        if len(chunk) > room: out += chunk[:room]; state = "cap"; break      # cap BEFORE retention
                        out += chunk
                    else: res["err_n"] = min(res["err_n"] + len(chunk), CTL_COUNT_MAX)
                if state: break
        if state is None:
            try: res["rc"] = p.wait(timeout=max(0.0, end - clock())); state = "ok"
            except subprocess.TimeoutExpired: state = "timeout"
        res["state"] = state; finished = state == "ok"
    except Exception:                                     # noqa: BLE001 - after launch: fixed category only
        res["state"] = "transport"
    finally:
        if not finished:
            gend = clock() + grace
            try: killpg(p.pid, signal.SIGKILL)
            except ProcessLookupError: pass
            except Exception: res["faults"].append("kill")     # noqa: BLE001
            try: p.wait(timeout=max(0.0, gend - clock()))
            except subprocess.TimeoutExpired: res["faults"].append("reap")
            except Exception: res["faults"].append("reap")     # noqa: BLE001
            if res["state"] == "timeout" and not _drain_eof(list(live), gend, clock, mksel):
                res["faults"].append("open_writer")       # evidence only: not proof of an escape, no cause implied
        if sel is not None:
            try: sel.close()
            except Exception: res["faults"].append("close")    # noqa: BLE001
        for f in (p.stdout, p.stderr):
            try: f.close()
            except Exception: res["faults"].append("close")    # noqa: BLE001
    if res["faults"] and res["state"] in ("ok", "timeout"): res["state"] = "transport"
    res["out"] = bytes(out)
    return res


def _t(clock, t0):
    v = float(clock() - t0)
    return v if math.isfinite(v) and 0.0 <= v <= OUTER_TIMEOUT else None


def _null_facts(): return {k: None for k in FACT_KEYS}


def _derive_facts(isolation, core):
    """Facts implied by already-validated isolation/core (used when no separately extracted facts are given)."""
    f = _null_facts()
    if isinstance(isolation, dict): f["isolation"] = dict(isolation)
    if isinstance(core, dict):
        for k in ("survivors", "escaped", "profile_removed", "cleanup_errors_n"): f[k] = core.get(k)
    return f


def _item(ctl, state, reason=None, isolation=None, provenance=None, core=None, diag=None, ts=None, te=None, facts=None):
    it = {"id": ctl, "state": state, "reason": reason, "isolation": isolation, "provenance": provenance, "core": core,
          "diag": diag, "t_start_s": ts, "t_end_s": te, "safety": "none",
          "facts": facts if facts is not None else _derive_facts(isolation, core)}
    it["safety"] = item_safety(it); return it


def _ctl_int(x, lo=0, hi=CTL_INT_MAX): return type(x) is int and lo <= x <= hi
def _is_time(x): return type(x) is float and math.isfinite(x) and 0.0 <= x <= OUTER_TIMEOUT


def normalize_core(b):
    """The original browser tuple -> closed core facts (types checked; None only where the original allows it). The
    redundant `pass` is the ORIGINAL browser_pass(b, True) on the same tuple. -> dict or None (invalid)."""
    if not isinstance(b, dict) or b.get("outcome") not in CTL_OUTCOMES: return None
    ce = b.get("cleanup_errors")
    if not isinstance(ce, list) or len(ce) > 64: return None
    td, cs = b.get("teardown_seconds"), b.get("cleanup_seconds")
    c = {"outcome": b["outcome"], "value": b.get("value"), "exit": b.get("exit"), "main_exited": b.get("main_exited"),
         "eof": b.get("eof"), "survivors": b.get("survivors"), "escaped": b.get("escaped"), "zombies": b.get("zombies"),
         "profile_removed": b.get("profile_removed"), "cleanup_errors_n": len(ce),
         "teardown_s": td if td is not None else None, "cleanup_s": cs if cs is not None else None,
         "pass": browser_pass(b, True)}
    return c if valid_core(c) else None


def extract_facts(obj, ctl):
    """Rev2 R01: attributable safety facts, each validated ON ITS OWN (unrelated malformed fields never hide a validated
    adverse fact; nothing is clamped or invented). -> (attributable, facts, fd detail or None)."""
    f = _null_facts()
    if not (isinstance(obj, dict) and type(obj.get("ctl")) is str and obj["ctl"] == ctl): return False, f, None
    e, fdd = obj.get("entry"), None
    if (isinstance(e, list) and len(e) == len(CTL_ISO) and all(isinstance(x, list) and len(x) == 3 for x in e)
            and [x[0] for x in e] == [i for _, i in CTL_ISO] and all(x[1] in VERDICTS for x in e)):
        f["isolation"] = {k: x[1] for (k, _), x in zip(CTL_ISO, e)}; fdd = e[2][2]
    b = obj.get("browser")
    if isinstance(b, dict):
        if type(b.get("survivors")) is int and b["survivors"] >= 0: f["survivors"] = b["survivors"]
        if type(b.get("escaped")) is int and b["escaped"] >= 0: f["escaped"] = b["escaped"]
        if type(b.get("profile_removed")) is bool: f["profile_removed"] = b["profile_removed"]
        if isinstance(b.get("cleanup_errors"), list): f["cleanup_errors_n"] = len(b["cleanup_errors"])
    return True, f, fdd


def _provenance(fdd, pipes):
    """Rev2.2 A1: the child's raw fd report must be exactly {"0","1","2"} -> [str, str] BEFORE any conversion; anything
    else is unavailable (never ok, never a false mismatch). A valid report whose pipes differ from the parent's: mismatch."""
    try:
        if not (type(fdd) is dict and set(fdd) == {"0", "1", "2"}                                  # A1 shape gate
                and all(type(v) is list and len(v) == 2 and all(type(x) is str for x in v) for v in fdd.values())): return "unavailable"
        fds = {int(k): tuple(v) for k, v in fdd.items()}
        if pipes is None: return "unavailable"
        return "ok" if fds_ok(fds, pipes) else "mismatch"
    except Exception: return "unavailable"                # noqa: BLE001


def facts_safety(f, prov):
    """fail: any validated adverse fact (or provenance mismatch); safe: every fact present and safe; else unverified."""
    iso = f.get("isolation") if isinstance(f, dict) else None
    g = (lambda k: f.get(k)) if isinstance(f, dict) else (lambda k: None)
    fail = ((isinstance(iso, dict) and any(v == "FAIL" for v in iso.values())) or prov == "mismatch"
            or (type(g("survivors")) is int and g("survivors") > 0) or (type(g("escaped")) is int and g("escaped") > 0)
            or g("profile_removed") is False or (type(g("cleanup_errors_n")) is int and g("cleanup_errors_n") > 0))
    if fail: return "fail"
    safe = (isinstance(iso, dict) and len(iso) == len(CTL_ISO) and all(v == "PASS" for v in iso.values()) and prov == "ok"
            and g("survivors") == 0 and type(g("survivors")) is int and g("escaped") == 0 and type(g("escaped")) is int
            and g("profile_removed") is True and g("cleanup_errors_n") == 0 and type(g("cleanup_errors_n")) is int)
    return "safe" if safe else "unverified"


def valid_core(c):
    try:
        return (isinstance(c, dict) and tuple(sorted(c)) == tuple(sorted(CORE_KEYS)) and c["outcome"] in CTL_OUTCOMES
                and (c["value"] is None or type(c["value"]) is bool)
                and (c["exit"] is None or _ctl_int(c["exit"], -255, 255))
                and type(c["main_exited"]) is bool and type(c["eof"]) is bool
                and (c["survivors"] is None or _ctl_int(c["survivors"])) and _ctl_int(c["escaped"])
                and (c["zombies"] is None or _ctl_int(c["zombies"]))
                and (c["profile_removed"] is None or type(c["profile_removed"]) is bool)
                and _ctl_int(c["cleanup_errors_n"], 0, 64)
                and (c["teardown_s"] is None or _is_time(c["teardown_s"]))
                and (c["cleanup_s"] is None or _is_time(c["cleanup_s"]))
                and type(c["pass"]) is bool and c["pass"] is core_pass(c)
                and (c["outcome"] == "launch_error" or (c["survivors"] is not None and c["profile_removed"] is not None)))
    except Exception: return False                        # noqa: BLE001


def core_pass(c):
    """browser_pass(b, True) re-evaluated on the normalized facts (same predicate, same budgets)."""
    return (c["outcome"] == "parsed" and c["value"] is True and c["exit"] == 0 and c["survivors"] == 0
            and c["profile_removed"] is True and c["main_exited"] is True and c["eof"] is True and c["cleanup_errors_n"] == 0
            and timing_ok(c["teardown_s"], TEARDOWN_BUDGET) and timing_ok(c["cleanup_s"], CLEANUP_BUDGET))


def item_safety(it):
    """Parent-derived containment safety of one control item (never copied from the child). Rev2: ONLY the closed facts,
    the parent provenance and the state decide it. none: nothing launched; fail: a validated adverse fact; safe: every
    fact present and safe; otherwise unverified."""
    st = it.get("state")
    if st == "not_run" or (st == "error" and it.get("reason") == "exception_prelaunch"): return "none"
    sf = facts_safety(it.get("facts"), it.get("provenance"))
    return "unverified" if (sf == "safe" and st != "ran") else sf                     # Rev2.2 A2: safe only when ran


S_CODE = {"none": 0, "safe": 0, "fail": 1, "unverified": 2}


def _trust_set(trust, ctl, code, final):
    """Rev2 R01 per-attempt trusted safety: provisional (attempted, unestablished = 2) -> final. A confirmed FAIL is
    irreversible; a final result is frozen; trust["S"] = strict aggregate (1 > 2 > 0) over the attempts."""
    A = trust.setdefault("attempts", {})
    a = A.get(ctl)
    if a is None: a = A[ctl] = {"stage": "provisional", "code": 2}
    if a["code"] == 1: pass
    elif code == 1: a["code"], a["stage"] = 1, "final"
    elif a["stage"] != "final": a["code"], a["stage"] = code, ("final" if final else "provisional")
    S = 0
    for v in A.values(): S = combine(S, v["code"])
    trust["S"] = S


def aggregate_safety(items):
    codes = [S_CODE.get(i.get("safety"), 2) for i in items]
    S = 1 if 1 in codes else 2 if 2 in codes else 0
    lab = "fail" if S == 1 else "unverified" if S == 2 else "safe" if any(i.get("safety") == "safe" for i in items) else "none"
    return S, lab


def run_control(chrome, ctl, userns, clock=time.monotonic, t0=0.0, attempt=None, runner=None):
    """Parent side of one control: launch via run_capped, then derive every safety fact itself. -> item. Rev2: the
    attributable safety code is reported (attempt["report"]) as soon as it is derived, before anything else can fail."""
    runner = runner or run_capped; attempt = attempt if attempt is not None else {}
    report = attempt.get("report") or (lambda code, final: None)
    argv = SETPRIV + ["/usr/bin/python3", "-I", "-S", os.path.join(HERE, "r31_probe.py"), "control", "--chrome", chrome,
                      "--ctl", ctl, "--userns", userns]
    ts = _t(clock, t0)
    try: r = runner(argv, attempt=attempt)
    except ControlPrelaunch: report(0, True); return _item(ctl, "error", "exception_prelaunch")
    te = _t(clock, t0)
    if r["state"] == "timeout": report(2, True); return _item(ctl, "child_timeout", "child_timeout", ts=ts, te=te)
    if r["state"] == "cap": report(2, True); return _item(ctl, "transport_error", "stdout_cap", ts=ts, te=te)
    if r["state"] != "ok": report(2, True); return _item(ctl, "transport_error", "transport_exception", ts=ts, te=te)
    if r["rc"] != 0: report(2, True); return _item(ctl, "invalid", "rc_nonzero", provenance="unavailable", ts=ts, te=te)   # MC16
    obj, why = parse_check_output(r["out"])                  # bounded: run_capped kept at most CTL_STDOUT_CAP bytes
    attributable, facts, fdd = extract_facts(None if why else obj, ctl)
    prov = _provenance(fdd, r["pipes"]) if facts["isolation"] is not None else "unavailable"
    code = S_CODE[facts_safety(facts, prov)] if attributable else 2
    if r["rc"] != 0:                                         # Rev2.2 A2: validated adverse facts survive a nonzero exit
        if code != 1: report(2, True); return _item(ctl, "invalid", "rc_nonzero", provenance="unavailable", ts=ts, te=te)
        report(1, True); return _item(ctl, "invalid", "rc_nonzero", provenance=prov, ts=ts, te=te, facts=facts)
    report(code, True)                                    # facts-first: BEFORE normalization, diag and item construction
    ok = attributable and not why and set(obj) == {"ctl", "entry", "browser"} and facts["isolation"] is not None
    if not ok: return _item(ctl, "invalid", "schema", provenance=prov, ts=ts, te=te, facts=facts)
    iso = facts["isolation"]
    if any(v != "PASS" for v in iso.values()):
        if obj["browser"] is not None: return _item(ctl, "invalid", "schema", provenance=prov, ts=ts, te=te, facts=facts)
        return _item(ctl, "not_launched", "isolation", isolation=iso, provenance=prov, ts=ts, te=te, facts=facts)
    core = normalize_core(obj["browser"])
    if core is None: return _item(ctl, "invalid", "schema", provenance=prov, ts=ts, te=te, facts=facts)
    d = obj["browser"].get("diag")
    try: diag = None if d is None else revalidated(d)
    except Exception: diag = withheld_diag("malformed")  # noqa: BLE001 - evidence only, never a safety fact
    return _item(ctl, "ran", None, isolation=iso, provenance=prov, core=core, diag=diag, ts=ts, te=te, facts=facts)


def _check_timed_out(c):
    return (isinstance(c, dict) and isinstance(c.get("results"), list) and len(c["results"]) == 1
            and isinstance(c["results"][0], list) and len(c["results"][0]) == 3
            and c["results"][0][0] == "check process" and c["results"][0][1] == "UNVERIFIED")


def _browser_safe_detail(d):
    """-> "ok" | "unsafe" | "malformed" from the ACTUAL acceptance browser detail (never valid_check's structure)."""
    if not isinstance(d, dict) or not all(k in d for k in ("survivors", "escaped", "profile_removed", "cleanup_errors")):
        return "malformed"
    if type(d["survivors"]) is not int or type(d["escaped"]) is not int or type(d["profile_removed"]) is not bool \
            or not isinstance(d["cleanup_errors"], list): return "malformed"
    return "ok" if (d["survivors"] == 0 and d["escaped"] == 0 and d["profile_removed"] is True and d["cleanup_errors"] == []) \
        else "unsafe"


def control_preconditions(rec):
    """-> None (eligible) or the FIRST failing PRE reason. Pure; checks actual facts, fail closed on anything odd."""
    try:
        if not isinstance(rec, dict) or "aborted" in rec: return "aborted"
        dm = rec.get("dummy")
        if not (isinstance(dm, dict) and dm.get("created") is True): return "dummy"
        if dm.get("ipv6_disabled") is not True: return "ipv6"
        for key, ids, why in (("initial", INIT_IDS, "initial"), ("provisional", PROV_IDS, "provisional")):
            L = rec.get(key)
            if not (isinstance(L, list) and [r[0] if isinstance(r, list) and len(r) == 3 else None for r in L] == ids
                    and all(r[1] == "PASS" for r in L)): return why
        for sect, ph in (("check_lo_only", "before"), ("check_qa0", "after")):
            if _check_timed_out(rec.get(sect)): return "child_timeout_" + ph
        for sect, ph in (("check_lo_only", "before"), ("check_qa0", "after")):
            if not valid_check(rec.get(sect), ph): return "valid_" + ph
        for sect, ph in (("check_lo_only", "before"), ("check_qa0", "after")):
            if not all(r[1] == "PASS" for r in rec[sect]["results"] if r[0] != id_browser(ph)): return "nonbrowser_" + ph
        safe = {}
        for sect, ph in (("check_lo_only", "before"), ("check_qa0", "after")):
            safe[ph] = _browser_safe_detail(next(r[2] for r in rec[sect]["results"] if r[0] == id_browser(ph)))
        if "malformed" in safe.values(): return "safety_detail_malformed"
        for ph in ("before", "after"):
            if safe[ph] != "ok": return "unsafe_" + ph
        return None
    except Exception: return "safety_detail_malformed"   # noqa: BLE001


def _stop(items):
    if any(i["state"] == "not_run" for i in items): return True          # any suppressed/refused control
    if any(i["safety"] in ("fail", "unverified") or i["state"] == "error" for i in items): return True
    b0 = items[0] if items else None
    return bool(b0 and b0["state"] == "ran" and b0["safety"] == "safe" and b0["core"]["outcome"] != "timeout")


def _envelope(status, reason, items, admission):
    S, lab = aggregate_safety(items)
    stop = True if status == "error" else False if status == "not_run" else _stop(items)
    return {"v": 1, "status": status, "reason": reason, "stop": stop, "safety": lab, "admission": admission, "items": items}, S


def _admit(clock, t0):
    """Rev2 R02: -> elapsed (finite float, 0..900) or None (invalid: wrong type, exception, nonfinite, negative, >900)."""
    try:
        now = clock()
        if type(now) is not float or type(t0) is not float: return None
        v = now - t0
        return v if (math.isfinite(v) and 0.0 <= v <= OUTER_TIMEOUT) else None
    except Exception: return None                         # noqa: BLE001


def run_controls(rec, chrome, ctl_run, clock=time.monotonic, t0=0.0, trust=None):
    """-> (controls envelope, trusted S). Trusted S is per-attempt (provisional before launch, final as soon as the
    parent derives it, confirmed FAIL irreversible) and kept in `trust`, so a later exception or a malformed projection
    can never lower it, and a verified safe attempt is not left at its provisional value."""
    trust = trust if trust is not None else {}
    trust.setdefault("S", 0); trust.setdefault("attempted", False); trust.setdefault("attempts", {})
    why = control_preconditions(rec)
    if why: return _envelope("not_run", why, [], None)[0], trust["S"]
    items, admission, attempt = [], None, {"popen": False}
    try:
        for idx, ctl in enumerate(CONTROL_IDS):
            if idx == 1:
                k1 = items[0]
                if not (k1["state"] == "ran" and k1["safety"] == "safe"):
                    r = "k1_unsafe" if k1["safety"] == "fail" else "k1_unverified" if k1["safety"] == "unverified" \
                        else "k1_not_comparable"
                    items.append(_item(ctl, "not_run", r)); continue
                t1 = trust["attempts"].get(CONTROL_IDS[0])
                if not (t1 is not None and t1["stage"] == "final" and t1["code"] == 0):      # Rev2.2 A3 trusted K2 gate
                    items.append(_item(ctl, "not_run", "k1_unsafe" if t1 is not None and t1["code"] == 1 else "k1_unverified")); continue
            elapsed = _admit(clock, t0)
            if elapsed is None:
                admission = None; items.append(_item(ctl, "not_run", "admission_clock")); continue
            admission = {"elapsed_s": elapsed, "limit_s": ADMISSION_LIMIT}
            if elapsed > ADMISSION_LIMIT:
                items.append(_item(ctl, "not_run", "admission")); continue
            attempt["popen"] = False
            _trust_set(trust, ctl, 2, False)              # provisional: attempted, safety not yet established
            attempt["report"] = (lambda c, f, ctl=ctl: _trust_set(trust, ctl, c, f))
            try: it = ctl_run(chrome, ctl, rec["trusted_userns"], clock, t0, attempt)
            except Exception:                             # noqa: BLE001 - fixed category, no text
                it = _item(ctl, "error", "exception_postlaunch" if attempt["popen"] else "exception_prelaunch")
            trust["attempted"] = trust["attempted"] or attempt["popen"]
            _trust_set(trust, ctl, S_CODE.get(it["safety"], 2), True)
            items.append(it)
        env, S = _envelope("run", None, items, admission)
        return env, trust["S"]
    except Exception:                                     # noqa: BLE001
        trust["attempted"] = trust["attempted"] or attempt["popen"]
        if not items and not attempt["popen"]:
            return _envelope("error", "exception_prelaunch", [], admission)[0], trust["S"]
        while len(items) < 2:
            items.append(_item(CONTROL_IDS[len(items)], "error",
                               "exception_postlaunch" if (attempt["popen"] and not items) else "exception_prelaunch"))
        return _envelope("run", None, items[:2], admission)[0], trust["S"]


def _pair_ok(items, a):
    """Rev2 R02 cross-item rules: K2 gate/skip reason and admission metadata = the latest actual check."""
    b0, p = items
    k1_ok = b0["state"] == "ran" and b0["safety"] == "safe"
    if b0["state"] == "not_run" and b0["reason"] not in ("admission", "admission_clock"): return False
    if p["state"] == "not_run" and p["reason"] in ("k1_unsafe", "k1_unverified", "k1_not_comparable"):
        want = "k1_unsafe" if b0["safety"] == "fail" else "k1_unverified" if b0["safety"] == "unverified" else "k1_not_comparable"
        if k1_ok or p["reason"] != want: return False
        latest = b0
    else:
        if not k1_ok: return False
        latest = p
    if latest["state"] == "not_run" and latest["reason"] == "admission_clock": return a is None
    if latest["state"] == "not_run" and latest["reason"] == "admission": return a is not None and a["elapsed_s"] > ADMISSION_LIMIT
    return a is not None and a["elapsed_s"] <= ADMISSION_LIMIT


# ---- closed schema, rebuild and outer projection
def _valid_iso(x): return isinstance(x, dict) and tuple(x) and set(x) == {k for k, _ in CTL_ISO} and all(v in VERDICTS for v in x.values())


def _valid_facts(it):
    f = it["facts"]
    if not (isinstance(f, dict) and set(f) == set(FACT_KEYS)): return False
    if not (f["isolation"] is None or _valid_iso(f["isolation"])): return False
    if not (f["survivors"] is None or _ctl_int(f["survivors"])) or not (f["escaped"] is None or _ctl_int(f["escaped"])): return False
    if not (f["profile_removed"] is None or type(f["profile_removed"]) is bool): return False
    if not (f["cleanup_errors_n"] is None or _ctl_int(f["cleanup_errors_n"], 0, 64)): return False
    st = it["state"]
    if st in ("not_run", "error", "child_timeout", "transport_error"): return all(v is None for v in f.values())
    if st == "not_launched":
        return f["isolation"] == it["isolation"] and all(f[k] is None for k in FACT_KEYS if k != "isolation")
    if st == "ran":
        c = it["core"]
        return (f["isolation"] == it["isolation"] and isinstance(c, dict)
                and all(f[k] == c[k] and type(f[k]) is type(c[k]) for k in ("survivors", "escaped", "profile_removed", "cleanup_errors_n")))
    return True                                           # invalid: any individually validated facts


def valid_item(it, ctl):
    try:
        if not (isinstance(it, dict) and set(it) == set(ITEM_KEYS) and it["id"] == ctl and it["state"] in CTL_STATES): return False
        st, r = it["state"], it["reason"]
        nulls = lambda *ks: all(it[k] is None for k in ks)
        times = (it["t_start_s"] is None and it["t_end_s"] is None) or (
            _is_time(it["t_start_s"]) and _is_time(it["t_end_s"]) and it["t_start_s"] <= it["t_end_s"])
        if not times: return False
        if st == "not_run":
            ok = r in CTL_SKIP and nulls("isolation", "provenance", "core", "diag", "t_start_s")
        elif st == "not_launched":
            ok = (r == "isolation" and _valid_iso(it["isolation"]) and any(v != "PASS" for v in it["isolation"].values())
                  and it["provenance"] in ("ok", "mismatch", "unavailable") and nulls("core", "diag") and it["t_start_s"] is not None)
        elif st == "ran":
            d = it["diag"]
            ok = (r is None and _valid_iso(it["isolation"]) and all(v == "PASS" for v in it["isolation"].values())
                  and it["provenance"] in ("ok", "mismatch", "unavailable") and valid_core(it["core"])
                  and (d is None or valid_diag(d) or d == withheld_diag("malformed") or d == withheld_diag("unexpected_location"))
                  and it["t_start_s"] is not None)
        elif st == "child_timeout":
            ok = r == "child_timeout" and nulls("isolation", "provenance", "core", "diag") and it["t_start_s"] is not None
        elif st == "transport_error":
            ok = r in ("stdout_cap", "transport_exception") and nulls("isolation", "provenance", "core", "diag") and it["t_start_s"] is not None
        elif st == "invalid":
            ok = (r in ("rc_nonzero", "schema") and it["provenance"] in ("ok", "mismatch", "unavailable")
                  and nulls("isolation", "core", "diag") and it["t_start_s"] is not None)
        else:
            ok = r in ("exception_prelaunch", "exception_postlaunch") and nulls("isolation", "provenance", "core", "diag")
        return bool(ok) and _valid_facts(it) and it["safety"] in CTL_SAFETY and it["safety"] == item_safety(it)
    except Exception: return False                        # noqa: BLE001


def _caps_ok(c):
    meta = dict(c, items=[dict(i, diag=None) for i in c["items"]])
    return (len(json.dumps(meta, sort_keys=True, separators=(",", ":"), allow_nan=False)) <= CTL_META_CAP
            and all(i["diag"] is None or len(json.dumps(i["diag"], sort_keys=True, separators=(",", ":"))) <= DIAG_CAP for i in c["items"])
            and len(json.dumps(c, sort_keys=True, separators=(",", ":"), allow_nan=False)) <= CTL_TOTAL_CAP)


def valid_controls(c):
    try:
        if not (isinstance(c, dict) and set(c) == set(ENV_KEYS) and c["v"] == 1 and type(c["v"]) is int
                and c["status"] in ("run", "not_run", "error") and type(c["stop"]) is bool and c["safety"] in CTL_SAFETY
                and isinstance(c["items"], list)): return False
        a = c["admission"]
        if a is not None and not (isinstance(a, dict) and set(a) == {"elapsed_s", "limit_s"} and _is_time(a["elapsed_s"])
                                  and type(a["limit_s"]) is float and a["limit_s"] == ADMISSION_LIMIT): return False
        if c["status"] == "not_run":
            ok = c["items"] == [] and c["reason"] in CTL_PRE and a is None and c["safety"] == "none" and c["stop"] is False
        elif c["status"] == "error":
            ok = c["items"] == [] and c["reason"] == "exception_prelaunch" and c["safety"] == "none" and c["stop"] is True
        else:
            ok = (c["reason"] is None and len(c["items"]) == 2
                  and all(valid_item(it, ctl) for it, ctl in zip(c["items"], CONTROL_IDS))
                  and _pair_ok(c["items"], a)
                  and c["safety"] == aggregate_safety(c["items"])[1] and c["stop"] is _stop(c["items"]))
        return bool(ok) and _caps_ok(c)
    except Exception: return False                        # noqa: BLE001


def rebuild_controls(c):
    """Fresh copy from allowlisted fields only (call on valid input); nested diag via the A rebuild gate."""
    def it(i):
        return {"id": i["id"], "state": i["state"], "reason": i["reason"],
                "isolation": None if i["isolation"] is None else {k: i["isolation"][k] for k, _ in CTL_ISO},
                "provenance": i["provenance"], "core": None if i["core"] is None else {k: i["core"][k] for k in CORE_KEYS},
                "diag": _diag_rebuild(i["diag"]),
                "t_start_s": i["t_start_s"], "t_end_s": i["t_end_s"], "safety": i["safety"],
                "facts": {"isolation": None if i["facts"]["isolation"] is None else {k: i["facts"]["isolation"][k] for k, _ in CTL_ISO},
                          **{k: i["facts"][k] for k in FACT_KEYS if k != "isolation"}}}
    return {"v": 1, "status": c["status"], "reason": c["reason"], "stop": c["stop"], "safety": c["safety"],
            "admission": None if c["admission"] is None else {"elapsed_s": c["admission"]["elapsed_s"], "limit_s": c["admission"]["limit_s"]},
            "items": [it(i) for i in c["items"]]}


def _diag_rebuild(d):
    """One permitted control diag through the existing A rebuild gate; any fault -> the fixed withheld marker."""
    if d is None: return None
    try: return revalidated(d)
    except Exception: return withheld_diag("malformed")  # noqa: BLE001


def _diag_local(c):
    """Rev2 R04: rebuild each item's diag independently; an invalid or unrebuildable diag becomes the fixed withheld
    marker (missing stays null). Everything else is left to the strict non-diag validation."""
    if not (isinstance(c, dict) and isinstance(c.get("items"), list)): return c
    out = dict(c); out["items"] = []
    for it in c["items"]:
        if isinstance(it, dict) and "diag" in it:
            it = dict(it); d = it["diag"]
            it["diag"] = _diag_rebuild(d)
        out["items"].append(it)
    return out


def revalidated_controls(c):
    """Producer and outer gate: diag-local rebuild, validate, rebuild, validate again; anything else -> withheld."""
    try:
        c = _diag_local(c)
        if not valid_controls(c): return dict(CTL_WITHHELD)
        r = rebuild_controls(c)
        return r if valid_controls(r) else dict(CTL_WITHHELD)
    except Exception: return dict(CTL_WITHHELD)          # noqa: BLE001


def s17_observed(it):
    """Annotation only: (positive | zero_prefix | unknown, complete flag or None). Never evidence of a mechanism."""
    d = it.get("diag") if isinstance(it, dict) else None
    if d is None or not valid_diag(d): return "unknown", None
    e = d["stderr"]; n = e["ids"].get("S17", {}).get("count", 0)
    return ("positive" if n > 0 else "zero_prefix"), e["complete"]


def interpret(c):
    """First-match category over a VALID projection (data only; association at most, never cause)."""
    if not isinstance(c, dict) or c.get("status") == "withheld": return "NOT_INTERPRETABLE"
    if c["safety"] == "fail": return "SAFETY_FAIL"
    if c["safety"] == "unverified": return "SAFETY_UNVERIFIED"
    if c["status"] in ("not_run", "error") or all(i["state"] == "not_run" for i in c["items"]): return "NOT_RUN"
    b0, p = c["items"]
    if not (b0["state"] == "ran" and b0["safety"] == "safe" and p["state"] == "ran" and p["safety"] == "safe"):
        return "NOT_INTERPRETABLE"
    if b0["core"]["outcome"] != "timeout": return "BASELINE_NOT_REPRODUCED"
    if p["core"]["pass"] is True: return "ASSOCIATION_OBSERVED"
    if p["core"]["outcome"] != "timeout": return "PARTIAL_DIFFERENCE"
    return "NO_OBSERVED_IMPROVEMENT"


def control_lines(disp):
    """Fixed report lines from the SANITIZED projection only. Raises nothing the caller can't contain."""
    c = disp.get("controls") if isinstance(disp, dict) else None
    if c is None: return []
    lab = {"safe": "SAFE", "none": "NONE", "fail": "NO-GO", "unverified": "UNVERIFIED"}
    if c == CTL_WITHHELD or not valid_controls(c):
        return ["R31 CONTROL WITHHELD (malformed)", "R31 CONTROL SAFETY UNKNOWN (projection withheld)"]
    L = []
    if c["status"] == "not_run": L.append("R31 CONTROL NOT RUN (%s)" % c["reason"])
    elif c["status"] == "error": L.append("R31 CONTROL ERROR (exception_prelaunch)")
    else:
        for i in c["items"]:
            L.append("R31 CONTROL %s %s %s" % (i["id"], i["state"], i["core"]["outcome"] if i["core"] else "-"))
            st, why = diag_status({"diag": i["diag"]}) if i["diag"] is not None else ("NOT VERIFIED", "missing")
            L.append("R31 CONTROL DIAG %s %s%s" % (i["id"], st, " (%s)" % why if why else ""))
        a = [s17_observed(i) for i in c["items"]]
        L.append("R31 CONTROL RESULT %s s17=%s/%s" % (interpret(c), a[0][0], a[1][0]))
        if c["stop"]: L.append("R31 CONTROL STOP")
        if c["safety"] == "fail": L.append("R31 CONTROL SAFETY NO-GO")
    L.append("R31 CONTROL SAFETY %s" % lab[c["safety"]])
    return L


class RealOps:
    """The real side effects of `inner`, kept in one place so tests can substitute fakes (no root needed)."""
    netlink = staticmethod(N.Netlink); set_up = staticmethod(N.set_up); link_index = staticmethod(N.link_index)
    snapshot = staticmethod(N.snapshot); create_dummy = staticmethod(N.create_dummy); add_addr4 = staticmethod(N.add_addr4)
    run_check = staticmethod(lambda chrome, phase, userns: run_check(chrome, phase, userns))
    run_control = staticmethod(lambda chrome, ctl, userns, clock, t0, attempt: run_control(chrome, ctl, userns, clock, t0, attempt))
    clock = staticmethod(time.monotonic)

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
    clock = getattr(ops, "clock", time.monotonic); t0 = clock()        # D06-C admission clock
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
    ctl_run = getattr(ops, "run_control", None)                 # D06-C: core rc is final BEFORE any control
    if ctl_run is not None:
        trust = {"S": 0, "attempted": False, "attempts": {}}
        try:
            env, _ = run_controls(rec, chrome, ctl_run, clock, t0, trust)
            rec["controls"] = revalidated_controls(env)            # Rev2 R02: producer gate before storage
            if trust["S"] != 0 and rec["controls"].get("safety") in ("safe", "none"): rec["controls"] = dict(CTL_WITHHELD)   # Rev2.2 A3
        except Exception:                                           # noqa: BLE001 - never lowers established safety
            rec["controls"] = dict(CTL_WITHHELD)
        return rec, combine(rc, trust["S"])                         # trusted channel: inner's exit code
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
        # R31-D06-A rev3.1: a FIXED safe reason (never input-derived text) and NO raw output tail in any variant;
        # only the inner stdout's length and hash, labelled as inner output (not a record). No record hash lines.
        print("R31 PROBE NOT VERIFIED: record unparseable (reason=%s, inner rc=%s)" % (parse_reason(why), p.returncode))
        print("R31 UNVERIFIED record unparseable; output withheld (inner stdout bytes=%d, sha256=%s)" % (
            len(p.stdout), hashlib.sha256(p.stdout).hexdigest())); return 2
    return report(raw, rec, p.returncode, pidns_remaining)


PARSE_REASONS = (("record output is not valid UTF-8", "utf8"), ("expected exactly one ", "marker_count"),
                 ("malformed ", "marker_line"), ("record violates strict JSON", "strict_json"),
                 ("record is not valid JSON", "json"), ("record is not a JSON object", "not_object"))


def parse_reason(why):
    """Map parse_record's reason to a fixed category; parse_record's own contract and messages are unchanged."""
    for prefix, cat in PARSE_REASONS:
        if isinstance(why, str) and why.startswith(prefix): return cat
    return "other"


def _has_diag(o, depth=0):
    if depth > 64: return True                                # absurd nesting: treat as needing the sanitizer
    if isinstance(o, dict): return "diag" in o or any(_has_diag(v, depth + 1) for v in o.values())
    if isinstance(o, list): return any(_has_diag(v, depth + 1) for v in o)
    return False


def _scrub(o, path=()):
    """Copy of the record with every `diag` replaced: at the expected location (check_*.results[i][2].diag) a valid diag
    becomes a fresh rebuild from allowlisted fields, an invalid one the withheld marker; anywhere else the withheld
    marker (unexpected_location). Nothing from an input diag object is passed through."""
    if len(path) > 64: raise ValueError("nesting")
    if isinstance(o, dict):
        out = {}
        for k, v in o.items():
            if k == "controls":                           # D06-C: only the top-level key is a valid location
                out[k] = revalidated_controls(v) if path == () else {"v": 1, "status": "withheld", "reason": "unexpected_location"}
            elif k == "diag":
                expected = (len(path) == 4 and path[0] in ("check_lo_only", "check_qa0") and path[1] == "results"
                            and type(path[2]) is int and path[3] == 2)
                out[k] = revalidated(v) if expected \
                    else withheld_diag("unexpected_location")
            else: out[k] = _scrub(v, path + (k,))
        return out
    if isinstance(o, list): return [_scrub(v, path + (i,)) for i, v in enumerate(o)]
    return o


def _has_key(o, key, depth=0):
    if depth > 64: return True
    if isinstance(o, dict): return key in o or any(_has_key(v, key, depth + 1) for v in o.values())
    if isinstance(o, list): return any(_has_key(v, key, depth + 1) for v in o)
    return False


def emitted_record(raw, rec):
    """-> (emitted text, display object). Equal to the original raw text when the record has no `diag` and no `controls`
    key at all (D06-C: old records keep identical bytes and hash)."""
    if not _has_diag(rec) and not _has_key(rec, "controls"): return raw, rec
    sc = _scrub(rec)
    return json.dumps(sc, sort_keys=True, separators=(",", ":"), allow_nan=False), sc


KNOWN_IDS = None


def _safe_id(cid):
    global KNOWN_IDS
    if KNOWN_IDS is None: KNOWN_IDS = set(INIT_IDS) | set(PROV_IDS) | set(ids_for("before")) | set(ids_for("after"))
    return cid if isinstance(cid, str) and cid in KNOWN_IDS else "<unrecognized check id>"


def diag_status(detail):
    """-> (STATUS, reason) for the R31 DIAG line; called ONLY on the sanitized projection; enums only."""
    if not isinstance(detail, dict) or "diag" not in detail: return "NOT VERIFIED", "missing"
    d = detail["diag"]
    if valid_diag(d):
        e = d["stderr"]
        return ("OK", None) if e["complete"] else ("INCOMPLETE", ",".join(_canon(e["incomplete"])))
    if (isinstance(d, dict) and set(d) == {"v", "status", "reason"} and d.get("v") == 1 and d.get("status") == "withheld"
            and d.get("reason") in DIAG_WITHHELD_REASONS): return "NOT VERIFIED", d["reason"]
    return "NOT VERIFIED", "malformed"


def well_formed_section(entries):
    """A results list whose every entry is [str id, verdict in VERDICTS, detail]."""
    return (isinstance(entries, list)
            and all(isinstance(r, list) and len(r) == 3 and isinstance(r[0], str) and r[1] in VERDICTS for r in entries))


def report(raw, rec, inner_rc, teardown_count):
    """R31-RV04-B: controlled reporting. The evidence (record SHA-256 and the raw record) is printed FIRST and always;
    per-check lines are printed only for well-formed sections; any reporting error is caught and makes the result at
    least NOT VERIFIED, never a traceback; the PID-namespace teardown check always runs; explicit FAIL keeps precedence.
    -> final exit code (0 OK, 1 FAIL, 2 NOT VERIFIED)."""
    # R31-D06-A rev3.1: the record is SANITIZED before any record byte is printed. R31-RECORD-SHA256 = SHA-256 of the
    # original UTF-8 raw JSON text (unchanged meaning); R31-EMITTED-RECORD-SHA256 = SHA-256 of exactly the text printed
    # between the markers (equal when the record has no diag). If the sanitizer fails, no record bytes and no emitted
    # hash are printed. Core verdict and section checks still use the ORIGINAL parsed record; display uses the sanitized.
    print("R31-RECORD-SHA256 %s" % hashlib.sha256(raw.encode()).hexdigest())
    shape = 0
    try: text, disp = emitted_record(raw, rec)
    except Exception:                                       # noqa: BLE001 - no record bytes, no exception text
        text = disp = None
    if text is None:
        print("R31 EMITTED RECORD: none"); print("R31 UNVERIFIED record withheld (sanitizer error)"); shape = 2
    else:
        print("R31-EMITTED-RECORD-SHA256 %s" % hashlib.sha256(text.encode()).hexdigest())
        print("----- BEGIN R31 RECORD (record-only discovery; not an allowlist) -----")
        print(text)
        print("----- END R31 RECORD -----")
    try:
        if disp is not None:
            print("R31 kernel: %s" % json.dumps(disp.get("kernel")))
            print("R31 dummy: %s" % json.dumps(disp.get("dummy"), sort_keys=True))
        else: print("R31 kernel/dummy: withheld")
        for sect in ("initial", "provisional"):
            entries = rec.get(sect)                       # missing = malformed, never an empty pass
            if well_formed_section(entries):
                for cid, v, d in entries: print("R31 %s %s" % (v, _safe_id(cid)))
            else: print("R31 UNVERIFIED section %s is malformed; not reported" % sect); shape = 2
        for sect, phase in (("check_lo_only", "before"), ("check_qa0", "after")):
            c = rec.get(sect)
            entries = c.get("results") if isinstance(c, dict) else None
            if well_formed_section(entries):
                for cid, v, d in entries: print("R31 %s [%s] %s" % (v, sect, _safe_id(cid)))
                for i, (cid, v, d) in enumerate(entries):  # evidence status only: never changes the verdict or exit
                    if cid == id_browser(phase):
                        try: pd = disp[sect]["results"][i][2] if isinstance(disp, dict) else None   # sanitized only
                        except Exception: pd = None       # noqa: BLE001
                        st, why = diag_status(pd) if isinstance(disp, dict) and pd is not None else ("NOT VERIFIED", "unavailable")
                        print("R31 DIAG %s %s%s" % (st, phase, " (%s)" % why if why else ""))
            else: print("R31 UNVERIFIED section %s is malformed; not reported" % sect); shape = 2
    except Exception as e:                                  # noqa: BLE001 - reporting must never traceback
        print("R31 UNVERIFIED reporting error: %s" % e.__class__.__name__); shape = 2
    try: left = teardown_count(rec.get("pid_ns"))
    except Exception: left = None                           # noqa: BLE001 - unverifiable, never a pass
    # R31-RV04-B (Rev6h): validate the counter contract FIRST (a non-negative int, never bool/float/str/None);
    # anything outside it is UNVERIFIED. Only then: 0 -> PASS, > 0 -> FAIL.
    valid = type(left) is int and left >= 0
    td = 2 if not valid else 0 if left == 0 else 1
    shown_ns = json.dumps(disp.get("pid_ns")) if isinstance(disp, dict) else "withheld"
    print("R31 %s outer: probe PID namespace %s torn down (%s processes left)" % (
        {0: "PASS", 1: "FAIL", 2: "UNVERIFIED"}[td], shown_ns, left))
    try: own = verdict_of(rec)
    except Exception: own = 2                               # noqa: BLE001
    try:                                                    # D06-C: evidence/status lines only, never shape or rc
        for l in control_lines(disp): print(l)
    except Exception:                                       # noqa: BLE001
        print("R31 CONTROL WITHHELD (malformed)"); print("R31 CONTROL SAFETY UNKNOWN (projection withheld)")
    print("R31 CORE %s" % {0: "OK", 1: "FAIL", 2: "NOT VERIFIED"}[combine(combine(own, td), shape)])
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
    if not (isinstance(rec, dict) and set(rec) in (REC_KEYS, REC_KEYS | {"controls"}) and isinstance(rec["dummy"], dict)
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
    if a[:1] == ["control"]:                                    # D06-C: exact argv shape only, fixed ids only
        if len(a) != 7 or a[1::2] != ["--chrome", "--ctl", "--userns"]: return 2
        return control(a[2], a[4], a[6])
    print("usage error"); return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
