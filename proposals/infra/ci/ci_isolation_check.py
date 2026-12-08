#!/usr/bin/env python3
"""Proposed location: .github/ci/ci_isolation_check.py on main (revision 23, option C). Run AS the sandbox user with an
empty environment (`sudo -u darts-test env -i HOME=... PATH=... LANG=C.UTF-8 JAVA_HOME=...`), before any third-party
code. DEMONSTRATES credential isolation; any check that fails or cannot be performed stops the job (fail closed).

  ci_isolation_check.py --runner-uid N --deny PATH [--deny PATH ...] --tree DIR [--tree DIR ...] [--offline]
  ci_isolation_check.py --config /opt/darts-ci/isolation.json [--offline]      (revision 25: root-owned parameters)
Checks (each printed PASS/FAIL, never with a value):
  I1 environment: only HOME, PATH, LANG, JAVA_HOME (no GitHub/Actions/runner/cloud/token variables);
  I2 identity: not root, not the runner user, in none of sudo/adm/docker/lxd/systemd-journal; `sudo -n true` refused;
  I3 processes: the environment and memory of every process of another user are unreadable;
  I4 files: each --deny path (runner home, workspace, _temp with the event payload) is unreadable;
  I5 docker socket unusable;
  I6 no credential files in HOME (.npmrc, .git-credentials, .config/gcloud, .config/gh, .docker, .netrc, .pypirc);
  I7 trees: no git credential helper, extraheader or URL with userinfo in any .git/config;
  I8 production endpoints resolve only to the sinkhole; I9 cloud metadata/wire-server unreachable;
  I14 (revision 24) the trusted tools and every ancestor are not writable by this user.
--offline (revision 24; run inside the ci_run.sh offline namespace, where all third-party code runs):
  I10 only the loopback interface has addresses; I11 public IPv4 and IPv6 addresses unreachable by TCP and UDP
  (direct IP); I12 public names do not resolve (DNS); I13 no D-Bus, systemd-resolved, nscd or avahi socket
  (no DNS through a local daemon); in this mode I8/I9 are replaced by I10-I13.
Exit 0 = isolation demonstrated; 1 = a check failed; 2 = a check could not be performed.
"""
import argparse, grp, json, os, pwd, re, socket, stat, subprocess, sys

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

def check_identity(r, runner_uid, uid=None, groups=None, sudo_rc=None):
    uid = os.getuid() if uid is None else uid
    groups = {grp.getgrgid(g).gr_name for g in os.getgroups()} if groups is None else groups
    r.add("PASS" if uid not in (0, runner_uid) else "FAIL", "I2 not root and not the runner user")
    r.add("PASS" if not (groups & BAD_GROUPS) else "FAIL", "I2 no privileged groups")
    if sudo_rc is None:
        try: sudo_rc = subprocess.run(["sudo", "-n", "true"], capture_output=True, timeout=20).returncode
        except FileNotFoundError: sudo_rc = 1
        except subprocess.TimeoutExpired: sudo_rc = None
    if sudo_rc is None: r.add("UNVERIFIED", "I2 sudo refused")
    else: r.add("PASS" if sudo_rc != 0 else "FAIL", "I2 sudo refused")

def check_processes(r, proc="/proc", uid=None):
    uid = os.getuid() if uid is None else uid
    readable, others = 0, 0
    try: pids = [p for p in os.listdir(proc) if p.isdigit()]
    except OSError: r.add("UNVERIFIED", "I3 process list"); return
    for p in pids:
        try: owner = os.stat(os.path.join(proc, p)).st_uid
        except OSError: continue
        if owner == uid: continue
        others += 1
        for f in ("environ", "mem"):
            try:
                with open(os.path.join(proc, p, f), "rb") as fh: fh.read(1)
                readable += 1; break
            except (PermissionError, ProcessLookupError, FileNotFoundError): pass
            except OSError: pass
    if others == 0: r.add("UNVERIFIED", "I3 no other users' processes seen (cannot demonstrate)"); return
    r.add("PASS" if readable == 0 else "FAIL", "I3 other users' process environments unreadable (%d processes checked%s)" % (others, "" if not readable else ", %d readable" % readable))

def check_denied(r, paths):
    if not paths: r.add("UNVERIFIED", "I4 no protected paths given"); return
    for i, p in enumerate(paths, 1):
        # stat first: inside an unreadable parent even stat is refused (PermissionError = denied, as required);
        # only a path that verifiably does not exist is UNVERIFIED (the job passed a wrong path).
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
    if not os.path.exists(sock): r.add("PASS", "I5 no docker socket"); return
    s = socket.socket(socket.AF_UNIX)
    try: s.connect(sock); r.add("FAIL", "I5 docker socket usable")
    except PermissionError: r.add("PASS", "I5 docker socket refused")
    except OSError: r.add("PASS", "I5 docker socket not connectable")
    finally: s.close()

def check_cred_files(r, home):
    found = [c for c in CRED_FILES if os.path.lexists(os.path.join(home, c))]
    r.add("PASS" if not found else "FAIL", "I6 no credential files in HOME" + ("" if not found else " (%d found)" % len(found)))

def check_trees(r, trees):
    bad, seen = 0, 0
    for t in trees:
        for root, dirs, files in os.walk(t):
            if os.path.basename(root) == ".git" and "config" in files:
                seen += 1
                try:
                    with open(os.path.join(root, "config")) as f: txt = f.read()
                except OSError: bad += 1; continue
                if GITCFG_BAD.search(txt): bad += 1
            dirs[:] = [d for d in dirs if d not in ("node_modules",)]
    if seen == 0: r.add("UNVERIFIED", "I7 no git configs found in the trees (cannot demonstrate)"); return
    r.add("PASS" if bad == 0 else "FAIL", "I7 no git credentials in %d checkout(s)" % seen)

def check_sinkhole(r, resolve=None):
    resolve = resolve or (lambda h: {x[4][0] for x in socket.getaddrinfo(h, 443)})
    bad = 0
    for h in SINKHOLED:
        try: addrs = resolve(h)
        except OSError: continue                      # unresolvable is as good as sinkholed
        if not addrs <= {"0.0.0.0", "::"}: bad += 1
    r.add("PASS" if bad == 0 else "FAIL", "I8 production endpoints sinkholed (%d names)" % len(SINKHOLED))

def check_metadata(r, connect=None):
    def default(ip, port):
        s = socket.create_connection((ip, port), timeout=3); s.close()
    connect = connect or default
    for ip, port in METADATA:
        try: connect(ip, port); r.add("FAIL", "I9 cloud metadata/wire-server reachable")
        except OSError: r.add("PASS", "I9 cloud metadata/wire-server unreachable")

TRUSTED = "/opt/darts-ci"
def check_trusted(r, root=TRUSTED, access=os.access, walk=os.walk):
    if not os.path.isdir(root): r.add("UNVERIFIED", "I14 trusted tools not found"); return
    parts, bad = os.path.abspath(root).split(os.sep), 0
    for i in range(1, len(parts) + 1):
        if access(os.sep.join(parts[:i]) or os.sep, os.W_OK): bad += 1
    for base, dirs, files in walk(root):
        for n in dirs + files:
            if access(os.path.join(base, n), os.W_OK): bad += 1
    r.add("PASS" if not bad else "FAIL", "I14 trusted tools and ancestors not writable" + ("" if not bad else " (%d writable)" % bad))

PUBLIC_IPS = [("1.1.1.1", 443), ("8.8.8.8", 53), ("140.82.112.3", 443), ("2606:4700:4700::1111", 443), ("2001:4860:4860::8888", 53)]
PUBLIC_NAMES = ["github.com", "registry.npmjs.org", "example.com"]
SOCKETS = ["/run/dbus/system_bus_socket", "/var/run/dbus/system_bus_socket", "/run/systemd/resolve/io.systemd.Resolve",
           "/run/systemd/resolve/stub-resolv.conf", "/run/nscd/socket", "/var/run/nscd/socket", "/run/avahi-daemon/socket"]
def check_offline(r, ifaddrs=None, tcp=None, udp=None, resolve=None, exists=os.path.exists):
    if ifaddrs is None:
        try:
            with open("/proc/net/if_inet6") as f: v6 = {l.split()[-1] for l in f if l.strip()}
        except OSError: v6 = set()
        names = {n for _, n in socket.if_nameindex()}
        ifaddrs = {n: (n in v6) for n in names}
    others = [n for n in ifaddrs if n != "lo"]
    r.add("PASS" if not others else "FAIL", "I10 only the loopback interface" + ("" if not others else " (%d other)" % len(others)))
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
    reached = 0
    for ip, port in PUBLIC_IPS:
        for f in (tcp, udp):
            try: f(ip, port); reached += 1
            except OSError: pass
    r.add("PASS" if not reached else "FAIL", "I11 public IPv4/IPv6 unreachable by TCP and UDP" + ("" if not reached else " (%d reached)" % reached))
    resolve = resolve or (lambda h: socket.getaddrinfo(h, 443))
    got = 0
    for h in PUBLIC_NAMES:
        try:
            if resolve(h): got += 1
        except OSError: pass
    r.add("PASS" if not got else "FAIL", "I12 public names do not resolve" + ("" if not got else " (%d resolved)" % got))
    present = [p for p in SOCKETS if exists(p)]
    r.add("PASS" if not present else "FAIL", "I13 no local DNS or D-Bus daemon socket" + ("" if not present else " (%d present)" % len(present)))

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
    check_env(r, os.environ); check_identity(r, a.runner_uid); check_processes(r); check_denied(r, a.deny); check_docker(r)
    check_cred_files(r, os.path.expanduser("~")); check_trees(r, a.tree); check_trusted(r)
    if a.offline: check_offline(r)
    else: check_sinkhole(r); check_metadata(r)
    states = {s for s, _ in r.rows}
    res = "UNVERIFIED" if "UNVERIFIED" in states else "FAIL" if "FAIL" in states else "PASS"
    print("RESULT: %s (credential isolation %s)" % (res, "demonstrated" if res == "PASS" else "NOT demonstrated: stop"))
    return {"PASS": 0, "FAIL": 1, "UNVERIFIED": 2}[res]

if __name__ == "__main__":
    sys.exit(main())
