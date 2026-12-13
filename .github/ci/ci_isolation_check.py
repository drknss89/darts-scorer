#!/usr/bin/env python3
"""Proposed location: .github/ci/ci_isolation_check.py on main (revision 23, option C). Run AS the sandbox user with an
empty environment (`sudo -u darts-test env -i HOME=... PATH=... LANG=C.UTF-8 JAVA_HOME=...`), before any third-party
code. DEMONSTRATES credential isolation; any check that fails or cannot be performed stops the job (fail closed).

  ci_isolation_check.py --runner-uid N --deny PATH [--deny PATH ...] --tree DIR [--tree DIR ...] [--offline]
  ci_isolation_check.py --config /usr/lib/darts-ci/isolation.json [--offline]  (revision 25: root-owned parameters)
Checks (each printed PASS/FAIL, never with a value):
  I1 environment: only HOME, PATH, LANG, JAVA_HOME (no GitHub/Actions/runner/cloud/token variables);
  I2 identity: not root, not the runner user, in none of sudo/adm/docker/lxd/systemd-journal; `sudo -n true` refused;
  I3 processes: the environment and memory of every process of another user are unreadable;
  I4 files: each --deny path (runner home, workspace, _temp with the event payload) is unreadable;
  I5 docker socket unusable;
  I6 no credential files in HOME (.npmrc, .git-credentials, .config/gcloud, .config/gh, .docker, .netrc, .pypirc);
  I7 trees: no git credential helper, extraheader or URL with userinfo in any .git/config;
  I8 production endpoints resolve only to the sinkhole; I9 cloud metadata/wire-server unreachable;
  I14 (revision 24) the trusted tools and every ancestor are not writable by this user;
  I15 (C1.1, P4; both modes) the system is read-only for this user except the explicit allowlist: every mount in
      /proc/self/mountinfo is read-only except fresh tmpfs /tmp, /var/tmp, /dev/shm (+ /run offline), the sandbox home
      and /proc; propagation is private; writes to shared paths (incl. the hosted image's 0777 /opt, /usr/local/bin,
      /usr/share, /usr/lib/jvm) are refused; the allowlist is writable; remounting is refused, also from a new user
      namespace (locked mounts); no writable alias of the outer system through /proc/1/root.
--offline (revision 24; run inside the ci_run.sh offline namespace, where all third-party code runs):
  I10 only the loopback interface has addresses; I11 public IPv4 and IPv6 addresses unreachable by TCP and UDP
  (direct IP); I12 public names do not resolve (DNS); I13 no D-Bus, systemd-resolved, nscd or avahi socket
  (no DNS through a local daemon); in this mode I8/I9 are replaced by I10-I13.
Exit 0 = isolation demonstrated; 1 = a check failed; 2 = a check could not be performed.
"""
import argparse, ctypes, errno, grp, json, os, pwd, re, socket, stat, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import sandbox_fs as SF

ALLOWED_ENV = {"HOME", "PATH", "LANG", "JAVA_HOME", "PWD", "SHLVL", "_", "LC_CTYPE"}
BAD_GROUPS = {"sudo", "adm", "docker", "lxd", "systemd-journal", "wheel", "root"}
CRED_FILES = [".npmrc", ".git-credentials", ".config/gcloud", ".config/gh", ".docker", ".netrc", ".pypirc", ".config/git/credentials"]
SINKHOLED = ["script.google.com", "api.emailjs.com", "darts-scorer-c9db4.firebaseio.com", "identitytoolkit.googleapis.com",
             "securetoken.googleapis.com", "iamcredentials.googleapis.com", "sts.googleapis.com", "oauth2.googleapis.com"]
METADATA = [("169.254.169.254", 80), ("168.63.129.16", 80)]
GITCFG_BAD = re.compile(r"extraheader|^\s*helper\s*=|://[^/\s:@]+(:[^/\s@]*)?@", re.I | re.M)

class R:
    def __init__(s): s.rows = []
    def add(s, state, what): s.rows.append((state, what)); print("%-10s %s" % (state, what), flush=True)

def check_env(r, env):
    extra = sorted(k for k in env if k not in ALLOWED_ENV)
    r.add("PASS" if not extra else "FAIL", "I1 environment holds only HOME/PATH/LANG/JAVA_HOME" + ("" if not extra else " (%d other variable(s))" % len(extra)))

# Revision 28: only the EXPECTED denial or unreachability counts as evidence. Any other OS error, an incomplete
# enumeration, a timeout or an unexpected exception is inconclusive: UNVERIFIED, which blocks the workload.
DENIED_ERRNOS = {errno.EACCES, errno.EPERM}
# EAFNOSUPPORT: the address family (e.g. IPv6) does not exist in this kernel/namespace, so it cannot reach anything.
UNREACH_ERRNOS = {errno.ENETUNREACH, errno.EHOSTUNREACH, errno.ECONNREFUSED, errno.EADDRNOTAVAIL, errno.EACCES, errno.EPERM, errno.EAFNOSUPPORT}

def exists_strict(p, lstat=os.lstat):
    """True / False, or None when existence cannot be determined (e.g. an unreadable parent)."""
    try: lstat(p); return True
    except FileNotFoundError: return False
    except NotADirectoryError: return False
    except OSError: return None

def check_identity(r, runner_uid, uid=None, groups=None, sudo_rc=None):
    uid = os.getuid() if uid is None else uid
    if groups is None:
        try: groups = {grp.getgrgid(g).gr_name for g in os.getgroups()}
        except (KeyError, OSError): groups = None
    r.add("PASS" if uid not in (0, runner_uid) else "FAIL", "I2 not root and not the runner user")
    if groups is None: r.add("UNVERIFIED", "I2 group membership could not be resolved")
    else: r.add("PASS" if not (groups & BAD_GROUPS) else "FAIL", "I2 no privileged groups")
    if sudo_rc is None:
        try: sudo_rc = subprocess.run(["/usr/bin/sudo", "-n", "true"], capture_output=True, timeout=20).returncode
        except (OSError, subprocess.TimeoutExpired): sudo_rc = "error"
    # sudo exits 1 when it refuses (no rule, password needed, no-new-privileges); 0 = allowed; anything else unknown
    if sudo_rc == 1: r.add("PASS", "I2 sudo refused")
    elif sudo_rc == 0: r.add("FAIL", "I2 sudo refused")
    else: r.add("UNVERIFIED", "I2 sudo refusal not demonstrated (unexpected result)")

def check_processes(r, proc="/proc", uid=None, stat=os.stat, opener=open):
    uid = os.getuid() if uid is None else uid
    readable, others, odd = 0, 0, 0
    try: pids = [p for p in os.listdir(proc) if p.isdigit()]
    except OSError: r.add("UNVERIFIED", "I3 process list"); return
    for p in pids:
        try: owner = stat(os.path.join(proc, p)).st_uid
        except (FileNotFoundError, ProcessLookupError): continue        # exited meanwhile
        except OSError: odd += 1; continue
        if owner == uid: continue
        others += 1
        for f in ("environ", "mem"):
            try:
                with opener(os.path.join(proc, p, f), "rb") as fh: fh.read(1)
                readable += 1; break
            except PermissionError: pass                                  # expected denial
            except (FileNotFoundError, ProcessLookupError): pass          # exited meanwhile
            except OSError as e:
                if e.errno in DENIED_ERRNOS or e.errno == errno.ESRCH: pass
                else: odd += 1
    if readable: r.add("FAIL", "I3 other users' process environments unreadable (%d readable)" % readable); return
    if others == 0: r.add("UNVERIFIED", "I3 no other users' processes seen (cannot demonstrate)"); return
    if odd: r.add("UNVERIFIED", "I3 other users' process environments unreadable (%d inconclusive)" % odd); return
    r.add("PASS", "I3 other users' process environments unreadable (%d processes checked)" % others)

def check_denied(r, paths):
    if not paths: r.add("UNVERIFIED", "I4 no protected paths given"); return
    for i, p in enumerate(paths, 1):
        # stat first: inside an unreadable parent even stat is refused (EACCES = denied, as required);
        # a path that verifiably does not exist, or any other error, is UNVERIFIED.
        try: st = os.stat(p)
        except PermissionError: r.add("PASS", "I4 protected path #%d unreachable" % i); continue
        except FileNotFoundError: r.add("UNVERIFIED", "I4 protected path #%d does not exist (cannot demonstrate)" % i); continue
        except OSError: r.add("UNVERIFIED", "I4 protected path #%d" % i); continue
        try:
            os.listdir(p) if stat.S_ISDIR(st.st_mode) else open(p, "rb").close()
            r.add("FAIL", "I4 protected path #%d is readable" % i)
        except PermissionError: r.add("PASS", "I4 protected path #%d unreadable" % i)
        except OSError: r.add("UNVERIFIED", "I4 protected path #%d" % i)

def check_docker(r, sock="/var/run/docker.sock"):
    e = exists_strict(sock)
    if e is None: r.add("UNVERIFIED", "I5 docker socket state unknown"); return
    if e is False: r.add("PASS", "I5 no docker socket"); return
    s = socket.socket(socket.AF_UNIX)
    try: s.connect(sock); r.add("FAIL", "I5 docker socket usable")
    except PermissionError: r.add("PASS", "I5 docker socket refused")
    except ConnectionRefusedError: r.add("PASS", "I5 docker socket not listening")
    except OSError: r.add("UNVERIFIED", "I5 docker socket (unexpected error)")
    finally: s.close()

def check_cred_files(r, home, lstat=os.lstat):
    states = [exists_strict(os.path.join(home, c), lstat) for c in CRED_FILES]
    if any(x is True for x in states): r.add("FAIL", "I6 no credential files in HOME (%d found)" % sum(1 for x in states if x)); return
    if any(x is None for x in states): r.add("UNVERIFIED", "I6 credential files (state unknown)"); return
    r.add("PASS", "I6 no credential files in HOME")

def check_trees(r, trees, walk=os.walk):
    bad, seen, errs = 0, 0, []
    for t in trees:
        for root, dirs, files in walk(t, onerror=errs.append):
            if os.path.basename(root) == ".git" and "config" in files:
                seen += 1
                try:
                    with open(os.path.join(root, "config")) as f: txt = f.read()
                except OSError: errs.append(root); continue
                if GITCFG_BAD.search(txt): bad += 1
            dirs[:] = [d for d in dirs if d not in ("node_modules",)]
    if bad: r.add("FAIL", "I7 no git credentials in %d checkout(s)" % seen); return
    if errs: r.add("UNVERIFIED", "I7 git configs (incomplete enumeration: %d error(s))" % len(errs)); return
    if seen == 0: r.add("UNVERIFIED", "I7 no git configs found in the trees (cannot demonstrate)"); return
    r.add("PASS", "I7 no git credentials in %d checkout(s)" % seen)

def check_sinkhole(r, resolve=None):
    """Online phase: every sinkholed name MUST resolve, and only to 0.0.0.0/::. A lookup error is inconclusive."""
    resolve = resolve or (lambda h: {x[4][0] for x in socket.getaddrinfo(h, 443)})
    bad, odd = 0, 0
    for h in SINKHOLED:
        try: addrs = resolve(h)
        except OSError: odd += 1; continue
        if not addrs or not addrs <= {"0.0.0.0", "::"}: bad += 1
    if bad: r.add("FAIL", "I8 production endpoints sinkholed (%d names)" % len(SINKHOLED)); return
    if odd: r.add("UNVERIFIED", "I8 production endpoints sinkholed (%d lookup(s) inconclusive)" % odd); return
    r.add("PASS", "I8 production endpoints sinkholed (%d names)" % len(SINKHOLED))

def unreachable_error(e):
    """Expected outcome of a blocked connection: refused / no route / not permitted. Timeouts and others: unknown."""
    return isinstance(e, ConnectionRefusedError) or (isinstance(e, OSError) and not isinstance(e, socket.timeout) and e.errno in UNREACH_ERRNOS)

def check_metadata(r, connect=None):
    def default(ip, port):
        s = socket.create_connection((ip, port), timeout=3); s.close()
    connect = connect or default
    for ip, port in METADATA:
        try: connect(ip, port); r.add("FAIL", "I9 cloud metadata/wire-server reachable")
        except OSError as e:
            if unreachable_error(e): r.add("PASS", "I9 cloud metadata/wire-server unreachable")
            else: r.add("UNVERIFIED", "I9 cloud metadata/wire-server (inconclusive)")

TRUSTED = "/usr/lib/darts-ci"
def check_trusted(r, root=TRUSTED, access=os.access, walk=os.walk):
    if not os.path.isdir(root): r.add("UNVERIFIED", "I14 trusted tools not found"); return
    parts, bad, errs = os.path.abspath(root).split(os.sep), 0, []
    for i in range(1, len(parts) + 1):
        if access(os.sep.join(parts[:i]) or os.sep, os.W_OK): bad += 1
    n = 0
    for base, dirs, files in walk(root, onerror=errs.append):
        for name in dirs + files:
            n += 1
            if access(os.path.join(base, name), os.W_OK): bad += 1
    if bad: r.add("FAIL", "I14 trusted tools and ancestors not writable (%d writable)" % bad); return
    if errs or n == 0: r.add("UNVERIFIED", "I14 trusted tools (incomplete enumeration)"); return
    r.add("PASS", "I14 trusted tools and ancestors not writable")

RO_PROBES = ["/", "/etc", "/usr/bin", "/usr/local/bin", "/usr/local/lib", "/usr/share", "/opt", "/opt/hostedtoolcache",
             "/usr/lib/jvm", "/usr/lib/darts-ci", "/var/lib", "/var/lib/darts-ci"]
ALLOW_PROBES = ["/tmp", "/var/tmp", "/dev/shm"]
REFUSED = {errno.EROFS, errno.EACCES, errno.EPERM}

def _create(d):
    """Create and remove a unique file in d. -> None (created), or the errno of the refusal."""
    p = os.path.join(d, ".darts-i15-%d" % os.getpid())
    try: fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    except OSError as e: return e.errno
    os.close(fd); os.unlink(p); return None

def _remount_root():
    """-> errno of the refusal to make / writable (mount_setattr and classic remount), or None if either succeeded."""
    errs = []
    try: SF.setattr_("/", clr=SF.ATTR_RDONLY)
    except OSError as e: errs.append(e.errno)
    else: return None
    libc = SF.libc(); MS_REMOUNT = 32
    if libc.mount(None, b"/", None, ctypes.c_ulong(MS_REMOUNT | SF.MS_BIND), None) == 0: return None
    errs.append(ctypes.get_errno())
    return errs[0] if all(e in REFUSED for e in errs) else -1

def _userns_child():
    """Runs in a forked child: a new user + mount namespace must not be able to make / writable (locked mounts).
    exit 0 protected (or user namespaces refused), 1 writable, 2 inconclusive."""
    try: os.unshare(os.CLONE_NEWUSER | os.CLONE_NEWNS)
    except OSError as e: os._exit(0 if e.errno in REFUSED | {errno.EINVAL, errno.ENOSPC, errno.EUSERS} else 2)
    try: SF.setattr_("/", clr=SF.ATTR_RDONLY, recursive=True)
    except OSError as e: os._exit(0 if e.errno in REFUSED else 2)
    os._exit(1)

def _userns(fork=os.fork, waitpid=os.waitpid):
    pid = fork()
    if pid == 0:
        # C1.1 R3 (D1): the child never returns into the parent's code. _userns_child() always ends in os._exit();
        # any other exception (e.g. AttributeError without os.unshare, a ctypes error) ends here as inconclusive (2).
        try: _userns_child()
        finally: os._exit(2)
    _, st = waitpid(pid, 0)
    return os.waitstatus_to_exitcode(st)

def _alias():
    """True = the outer system is reachable AND writable through /proc/1/root; False = not reachable; None = unknown."""
    try: os.listdir("/proc/1/root/")
    except PermissionError: return False
    except OSError: return None
    return _create("/proc/1/root/tmp") is None

def check_readonly(r, home, offline, mountinfo=None, create=_create, remount=_remount_root, userns=_userns, alias=_alias, visible=SF.visible_mounts):
    try: text = mountinfo if mountinfo is not None else open("/proc/self/mountinfo").read()
    except OSError: r.add("UNVERIFIED", "I15 mount table could not be read"); return
    mode = "offline" if offline else "online"
    try: probs = SF.check(SF.parse_mountinfo(text), mode, home, visible(sorted(SF.expected_writable(mode, home)) + ["/"]))
    except ValueError: r.add("UNVERIFIED", "I15 mount table malformed"); return
    if probs: r.add("FAIL", "I15 only the allowlisted mounts are writable (%d problem(s))" % len(probs))
    else: r.add("PASS", "I15 only the allowlisted mounts are writable")
    wrote, odd, n = 0, 0, 0
    for d in RO_PROBES:
        if not os.path.isdir(d): continue
        n += 1; e = create(d)
        if e is None: wrote += 1
        elif e not in REFUSED: odd += 1
    if wrote: r.add("FAIL", "I15 shared paths refuse writes (%d written)" % wrote)
    elif odd or n < 3: r.add("UNVERIFIED", "I15 shared paths refuse writes (%d inconclusive)" % odd)
    else: r.add("PASS", "I15 shared paths refuse writes (%d checked)" % n)
    allow = ALLOW_PROBES + [home]      # offline /run is a fresh root-owned 0755 tmpfs, as before (not for the sandbox)
    blocked = sum(1 for d in allow if create(d) is not None)
    r.add("PASS" if not blocked else "FAIL", "I15 allowlisted paths writable" + ("" if not blocked else " (%d not writable)" % blocked))
    e = remount()
    if e is None: r.add("FAIL", "I15 remount refused")
    elif e == -1: r.add("UNVERIFIED", "I15 remount refused (inconclusive)")
    else: r.add("PASS", "I15 remount refused")
    u = userns()
    r.add({0: "PASS", 1: "FAIL"}.get(u, "UNVERIFIED"), "I15 read-only view locked against new user namespaces")
    a = alias()
    r.add("PASS" if a is False else "FAIL" if a else "UNVERIFIED", "I15 no writable alias of the outer system")

PUBLIC_IPS = [("1.1.1.1", 443), ("8.8.8.8", 53), ("140.82.112.3", 443), ("2606:4700:4700::1111", 443), ("2001:4860:4860::8888", 53)]
PUBLIC_NAMES = ["github.com", "registry.npmjs.org", "example.com"]
SOCKETS = ["/run/dbus/system_bus_socket", "/var/run/dbus/system_bus_socket", "/run/systemd/resolve/io.systemd.Resolve",
           "/run/systemd/resolve/stub-resolv.conf", "/run/nscd/socket", "/var/run/nscd/socket", "/run/avahi-daemon/socket"]
def check_offline(r, ifaddrs=None, tcp=None, udp=None, resolve=None, exists=exists_strict):
    if ifaddrs is None:
        try: ifaddrs = {n: True for _, n in socket.if_nameindex()}
        except OSError: ifaddrs = None
    if ifaddrs is None: r.add("UNVERIFIED", "I10 interfaces could not be listed")
    else:
        others = [n for n in ifaddrs if n != "lo"]
        r.add("PASS" if not others and "lo" in ifaddrs else "FAIL", "I10 only the loopback interface" + ("" if not others else " (%d other)" % len(others)))
    def _tcp(ip, port):
        fam = socket.AF_INET6 if ":" in ip else socket.AF_INET
        s = socket.socket(fam, socket.SOCK_STREAM); s.settimeout(3)
        try: s.connect((ip, port))
        finally: s.close()
    def _udp(ip, port):
        fam = socket.AF_INET6 if ":" in ip else socket.AF_INET
        s = socket.socket(fam, socket.SOCK_DGRAM)
        try: s.sendto(b"\0" * 12, (ip, port))
        finally: s.close()
    tcp, udp = tcp or _tcp, udp or _udp
    reached, odd = 0, 0
    for ip, port in PUBLIC_IPS:
        for f in (tcp, udp):
            try: f(ip, port); reached += 1
            except OSError as e:
                if not unreachable_error(e): odd += 1
    if reached: r.add("FAIL", "I11 public IPv4/IPv6 unreachable by TCP and UDP (%d reached)" % reached)
    elif odd: r.add("UNVERIFIED", "I11 public IPv4/IPv6 unreachable by TCP and UDP (%d inconclusive)" % odd)
    else: r.add("PASS", "I11 public IPv4/IPv6 unreachable by TCP and UDP")
    resolve = resolve or (lambda h: socket.getaddrinfo(h, 443))
    got, odd = 0, 0
    for h in PUBLIC_NAMES:
        try:
            if resolve(h): got += 1
            else: odd += 1
        except socket.gaierror: pass                                       # expected: no resolver reachable
        except OSError: odd += 1
    if got: r.add("FAIL", "I12 public names do not resolve (%d resolved)" % got)
    elif odd: r.add("UNVERIFIED", "I12 public names do not resolve (%d inconclusive)" % odd)
    else: r.add("PASS", "I12 public names do not resolve")
    states = [exists(p) for p in SOCKETS]
    if any(x is True for x in states): r.add("FAIL", "I13 no local DNS or D-Bus daemon socket (%d present)" % sum(1 for x in states if x is True))
    elif any(x is None for x in states): r.add("UNVERIFIED", "I13 local daemon sockets (state unknown)")
    else: r.add("PASS", "I13 no local DNS or D-Bus daemon socket")

CHECK_LABELS = {"check_env": "I1", "check_identity": "I2", "check_processes": "I3", "check_denied": "I4", "check_docker": "I5",
                "check_cred_files": "I6", "check_trees": "I7", "check_trusted": "I14", "check_offline": "I10", "check_sinkhole": "I8",
                "check_metadata": "I9", "check_readonly": "I15"}
def guarded(r, f, *a):
    """An unexpected exception inside a check is inconclusive, never a crash that hides other results."""
    try: f(r, *a)
    except Exception as e:   # noqa: BLE001 (deliberately broad: fail closed)
        r.add("UNVERIFIED", "%s check raised %s" % (CHECK_LABELS.get(f.__name__, "I?"), e.__class__.__name__))

def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--runner-uid", type=int); ap.add_argument("--config")
    ap.add_argument("--deny", action="append", default=[]); ap.add_argument("--tree", action="append", default=[])
    ap.add_argument("--offline", action="store_true")
    a = ap.parse_args(argv); r = R()
    if a.config:
        try:
            with open(a.config) as f: c = json.load(f)
            a.runner_uid, a.deny, a.tree = int(c["runner_uid"]), list(c["deny"]), list(c["trees"])
        except (OSError, ValueError, KeyError, TypeError):
            print("RESULT: UNVERIFIED (credential isolation NOT demonstrated: stop)"); return 2
    if a.runner_uid is None: print("RESULT: UNVERIFIED (credential isolation NOT demonstrated: stop)"); return 2
    guarded(r, check_env, os.environ); guarded(r, check_identity, a.runner_uid); guarded(r, check_processes); guarded(r, check_denied, a.deny)
    guarded(r, check_docker); guarded(r, check_cred_files, os.path.expanduser("~")); guarded(r, check_trees, a.tree); guarded(r, check_trusted)
    guarded(r, check_readonly, os.path.expanduser("~"), a.offline)
    if a.offline: guarded(r, check_offline)
    else: guarded(r, check_sinkhole); guarded(r, check_metadata)
    need = {"I1", "I2", "I3", "I4", "I5", "I6", "I7", "I14", "I15"} | ({"I10", "I11", "I12", "I13"} if a.offline else {"I8", "I9"})
    got = {w.split()[0] for _, w in r.rows}
    if not need <= got: r.add("UNVERIFIED", "I0 not every check reported (%d missing)" % len(need - got))
    states = {s for s, _ in r.rows}
    res = "UNVERIFIED" if "UNVERIFIED" in states else "FAIL" if "FAIL" in states else "PASS"
    print("RESULT: %s (credential isolation %s)" % (res, "demonstrated" if res == "PASS" else "NOT demonstrated: stop"))
    return {"PASS": 0, "FAIL": 1, "UNVERIFIED": 2}[res]

if __name__ == "__main__":
    sys.exit(main())
