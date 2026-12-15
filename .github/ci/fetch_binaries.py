#!/usr/bin/env python3
"""Proposed location: .github/ci/fetch_binaries.py, installed to /usr/lib/darts-ci (revision 24, item 3). Trusted code;
runs as the sandbox user in ONLINE mode, before any third-party code executes.

  fetch_binaries.py candidates <discovered.json> /usr/lib/darts-ci/targets.json <out.json>  (prepare: download, hash; no install)
  fetch_binaries.py install    /usr/lib/darts-ci/targets.json --upstream <rules-tests dir>  (tests: VERIFY, download, install)
  fetch_binaries.py compare    <candidates.json> /usr/lib/darts-ci/targets.json <out.json>   (prepare, revision 27: Chromium
                               from Google's origin vs the Playwright CDN; hashes and sizes only, nothing executed)
targets.json (root-owned copy of the reviewed file on main) holds `binary_hosts` and the reviewed `binaries`.

Revision 25, provenance. Two matching downloads only show the same bytes were served twice, not that they are
authentic. Each reviewed entry therefore states its provenance:
  {"type": "upstream-package", "package": "firebase-tools@<v>", "field": "database.<key>"}
      the sha256 published INSIDE the pinned upstream package (whose tarball is itself pinned by the reviewed
      lockfile's sha512 from the npm registry). `install --upstream <rules-tests dir>` re-checks it before download.
  {"type": "none", "risk_acceptance": "issue-10#<comment id>"}
      no authenticated upstream checksum or signature is available (Chromium / Chrome for Testing builds served by
      the Playwright CDN). Allowed ONLY with a recorded, separate owner risk acceptance; otherwise refused.

The Chromium build of the pinned Playwright and the Database emulator jar of the pinned firebase-tools are executed
later, offline. They are installed ONLY if the downloaded bytes match a sha256 and size that were reviewed
independently BEFORE the run (targets.json `binaries`, set by a reviewed PR after the owner computed the same hash in
his own environment). There is no trust on first use: a missing or malformed expectation stops before any download.
Archives are extracted only as regular files and directories (no symlinks, hardlinks, devices, absolute paths, `..`,
duplicate names), within size and count bounds. Exit 0 ok; 1 mismatch or unsafe content; 2 cannot verify.
"""
import base64, errno, functools, gzip, hashlib, signal, threading, http.client, io, json, os, re, shutil, ssl, stat, sys, tarfile, tempfile, time, urllib.parse, zipfile

MAX_DOWNLOAD = 600 * 1024 * 1024
MAX_UNZIPPED, MAX_FILES = 2 * 1024 * 1024 * 1024, 20000
DEST = {"zip": re.compile(r"\A\.cache/ms-playwright/[a-z0-9_-]{1,40}-\d{1,6}\Z"),
        "file": re.compile(r"\A\.cache/firebase/emulators/[A-Za-z0-9._-]{1,80}\.jar\Z"),
        "npm-members": re.compile(r"\A\.cache/darts-sdk/[a-z0-9][a-z0-9.-]{0,39}\Z")}
# QA runner r3 (design .github/QA-SDK-DESIGN.md rev 3, section 6): kind "npm-members" = named regular files taken from
# ONE npm registry tarball, which is pinned by its npm sha512 integrity AND sha256 AND size. Redirects are refused.
# The tarball is read as a stream with at most NPM_MAX_UNPACKED decompressed bytes; only the listed member names are
# read, each must occur exactly once as a regular file of at most NPM_MAX_MEMBER bytes with its pinned sha256 and size;
# every other member is skipped without extraction and no member path is ever used on the file system.
NPM_MAX_DOWNLOAD = 32 * 1024 * 1024
NPM_MAX_UNPACKED = 64 * 1024 * 1024
NPM_MAX_MEMBER = 1024 * 1024
NPM_DEADLINE = 120.0          # round 4: a GENUINE wall-clock bound for the whole request (connect, TLS, headers, body):
NPM_READ_TIMEOUT = 30         # a real-time interval timer (SIGALRM) interrupts any blocking call when it expires.
                              # This socket-operation timeout is NOT a wall-clock bound (a trickle can keep one read
                              # alive); it only makes a silent connection fail sooner. The bound is NPM_DEADLINE.
NPM_PKG = re.compile(r"\Afirebase@\d+\.\d+\.\d+\Z")
INTEGRITY = re.compile(r"\Asha512-[A-Za-z0-9+/]{86}==\Z")
MEMBER_NAME = re.compile(r"\Apackage/[a-z0-9][a-z0-9-]{0,60}\.js\Z")
SERVE_PATH = re.compile(r"\A/firebasejs/\d{1,3}\.\d{1,3}\.\d{1,3}/[a-z0-9][a-z0-9-]{0,60}\.js\Z")
NAME = re.compile(r"\A[a-z0-9-]{1,40}\Z")
HEX64 = re.compile(r"\A[0-9a-f]{64}\Z")
MARKER = "INSTALLATION_COMPLETE"

class Bad(Exception):
    def __init__(self, code, msg): super().__init__(msg); self.code = code

URL_CHARS = re.compile(r"\A[A-Za-z0-9:/._~%-]+\Z")
def check_url(url, hosts):
    """Plain https URL on an allowlisted host and path prefix. Malformed URLs fail closed (revision 26)."""
    if not isinstance(url, str) or len(url) > 2048 or not URL_CHARS.match(url): raise Bad(1, "malformed URL")
    try:
        u = urllib.parse.urlsplit(url); port = u.port
    except ValueError: raise Bad(1, "malformed URL")
    if u.scheme != "https" or not u.hostname or u.username or u.password or port not in (None, 443) or u.query or u.fragment:
        raise Bad(1, "URL not a plain https URL")
    if u.netloc.lower() not in (u.hostname, u.hostname + ":443"): raise Bad(1, "unexpected authority")
    path = u.path; low = path.lower()
    if "%2f" in low or "%5c" in low or "%2e" in low or "//" in path or ".." in urllib.parse.unquote(path).split("/"):
        raise Bad(1, "unsafe path")
    allowed = [h for h in hosts if u.hostname == h["host"] and path.startswith(h["path_prefix"])]
    if not allowed: raise Bad(1, "URL host/path not allowlisted")
    return url

RISK = re.compile(r"\Aissue-10#\d{6,12}\Z")
UPKG = re.compile(r"\Afirebase-tools@\d+\.\d+\.\d+\Z")
UFIELD = re.compile(r"\Adatabase\.[A-Za-z0-9]{1,40}\Z")

def check_provenance(p, need_acceptance=True):
    if not isinstance(p, dict) or p.get("type") not in ("upstream-package", "none", "npm-integrity"): raise Bad(2, "provenance missing or malformed")
    if p["type"] == "npm-integrity":
        if set(p) != {"type", "package"} or not NPM_PKG.match(str(p["package"])): raise Bad(2, "malformed npm provenance")
        return
    if p["type"] == "upstream-package":
        if set(p) != {"type", "package", "field"} or not UPKG.match(str(p["package"])) or not UFIELD.match(str(p["field"])):
            raise Bad(2, "malformed upstream provenance")
    else:
        if set(p) != {"type", "risk_acceptance"}: raise Bad(2, "malformed provenance")
        if need_acceptance and not (isinstance(p["risk_acceptance"], str) and RISK.match(p["risk_acceptance"])):
            raise Bad(2, "no authenticated provenance and no recorded owner risk acceptance: refusing")

def upstream_value(rt_dir, prov):
    """Read the checksum the pinned upstream package itself publishes (data, never executed)."""
    pkg_dir = os.path.join(rt_dir, "node_modules", "firebase-tools")
    with open(os.path.join(pkg_dir, "package.json")) as f: ver = json.load(f).get("version")
    if "firebase-tools@%s" % ver != prov["package"]: raise Bad(1, "installed firebase-tools is not the reviewed version")
    with open(os.path.join(pkg_dir, "lib", "emulator", "downloadableEmulatorInfo.json")) as f: d = json.load(f)
    v = d
    for k in prov["field"].split("."): v = v[k] if isinstance(v, dict) and k in v else None
    if not (isinstance(v, str) and HEX64.match(v.lower())): raise Bad(2, "upstream checksum not found")
    return v.lower()

def check_members(mem):
    if not (isinstance(mem, list) and 1 <= len(mem) <= 8): raise Bad(2, "malformed member list")
    names, serves = set(), set()
    for m in mem:
        if not (isinstance(m, dict) and set(m) == {"name", "serve", "sha256", "size"} and MEMBER_NAME.match(str(m["name"]))
                and SERVE_PATH.match(str(m["serve"])) and isinstance(m["sha256"], str) and HEX64.match(m["sha256"])
                and type(m["size"]) is int and 0 < m["size"] <= NPM_MAX_MEMBER
                and m["name"].rsplit("/", 1)[1] == m["serve"].rsplit("/", 1)[1]):
            raise Bad(2, "malformed member entry")
        names.add(m["name"]); serves.add(m["serve"])
    if len(names) != len(mem) or len(serves) != len(mem): raise Bad(2, "duplicate member entry")

def check_entry(e, hosts, need_hash=True):
    keys = {"name", "kind", "url", "dest", "sha256", "size", "provenance"}
    if isinstance(e, dict) and e.get("kind") == "npm-members":
        if set(e) != keys | {"integrity", "members"}: raise Bad(2, "malformed binary entry")
        if not (isinstance(e.get("provenance"), dict) and e["provenance"].get("type") == "npm-integrity"): raise Bad(2, "npm entry needs npm provenance")
        if not (isinstance(e["integrity"], str) and INTEGRITY.match(e["integrity"])): raise Bad(2, "malformed npm integrity")
        check_members(e["members"])
    elif not isinstance(e, dict) or set(e) != keys: raise Bad(2, "malformed binary entry")
    check_provenance(e["provenance"], need_acceptance=need_hash)
    if not NAME.match(str(e["name"])) or e["kind"] not in DEST or not DEST[e["kind"]].match(str(e["dest"])): raise Bad(1, "bad name/kind/dest")
    check_url(e["url"], hosts)
    if need_hash and not (isinstance(e["sha256"], str) and HEX64.match(e["sha256"]) and isinstance(e["size"], int) and 0 < e["size"] <= MAX_DOWNLOAD):
        raise Bad(2, "no reviewed sha256/size for %s: refusing (no trust on first use)" % e["name"])

def load_targets(p):
    with open(p) as f: t = json.load(f)
    if not isinstance(t, dict): raise Bad(2, "malformed targets")
    return t

def load_hosts(t):
    h = t.get("binary_hosts")
    if not isinstance(h, list) or not h or not all(isinstance(x, dict) and set(x) == {"host", "path_prefix"} and
                                                 re.fullmatch(r"[a-z0-9.-]+", x["host"]) and x["path_prefix"].startswith("/") for x in h):
        raise Bad(2, "malformed host allowlist")
    return h

MAX_REDIRECTS = 5
REDIRECTS = (301, 302, 303, 307, 308)

class _Resp:
    def __init__(self, conn, resp): self.conn, self.resp, self.status = conn, resp, resp.status
    def getheader(self, k): return self.resp.getheader(k)
    def read(self, n): return self.resp.read(n)
    def close(self): self.conn.close()

def _open(conn, path):
    """Send the request and read the response head on `conn`. If ANYTHING interrupts this (an error, or the r3 download
    deadline firing during connect, TLS or the response head), the connection is closed before the exception goes on,
    so no socket is left behind (round 7, review 7721445059). On success the returned _Resp owns and closes it."""
    try:
        conn.request("GET", path, headers={"User-Agent": "darts-ci-fetch", "Accept-Encoding": "identity"})
        return _Resp(conn, conn.getresponse())
    except BaseException:
        conn.close()
        raise

def https_request(url, timeout=120):
    """ONE request, never follows redirects (http.client does not), certificate and host name verified."""
    u = urllib.parse.urlsplit(url)
    return _open(http.client.HTTPSConnection(u.hostname, 443, timeout=timeout, context=ssl.create_default_context()), u.path or "/")

def download(url, hosts, requester=None, stage_dir=None):
    """-> (path or None, sha256, size, final URL). Revision 26: redirects are followed by THIS loop, one hop at a time, and every target
    (the first URL and each intermediate and final Location) is validated against HTTPS and the reviewed host/path
    allowlist BEFORE any connection to it. Unapproved, malformed or downgraded targets, a 3xx without Location, more
    than MAX_REDIRECTS hops, or any status other than 200 at the end are refused."""
    requester = requester or https_request
    check_url(url, hosts)
    for _hop in range(MAX_REDIRECTS + 1):
        r = requester(url)
        try:
            if r.status in REDIRECTS:
                loc = r.getheader("Location")
                if not loc or len(loc) > 2048: raise Bad(1, "redirect without a usable Location")
                try: nxt = urllib.parse.urljoin(url, loc.strip())
                except ValueError: raise Bad(1, "malformed redirect target")
                check_url(nxt, hosts)                     # validated BEFORE connecting to it
                url = nxt; continue
            if r.status != 200: raise Bad(1, "HTTP status %s" % r.status)
            # revision 30: bytes go ONLY into the caller's exclusive staging directory (on the destination's
            # filesystem), or nowhere (hash only, for candidates/compare). A partial file is removed on any failure.
            h, n, path, f = hashlib.sha256(), 0, None, None
            try:
                if stage_dir is not None:
                    fd, path = tempfile.mkstemp(prefix="dl-", dir=stage_dir); f = os.fdopen(fd, "wb")
                while True:
                    b = r.read(1 << 20)
                    if not b: break
                    n += len(b)
                    if n > MAX_DOWNLOAD: raise Bad(1, "download too large")
                    h.update(b)
                    if f: f.write(b)
                if f: f.flush(); os.fsync(f.fileno()); f.close(); f = None
            except BaseException:
                if f: f.close()
                if path and os.path.lexists(path): os.unlink(path)
                raise
            return path, h.hexdigest(), n, url
        finally: r.close()
    raise Bad(1, "too many redirects")

class _Deadline(Exception):
    pass

def _alarm(signum, frame):
    raise _Deadline()

def download_once(url, hosts, requester=None, stage_dir=None, limit=NPM_MAX_DOWNLOAD):
    """kind npm-members: exactly ONE request to a validated URL; any redirect or non-200 status is refused.
    The whole request is bounded by NPM_DEADLINE seconds of wall-clock time (round 4): an ITIMER_REAL timer raises
    inside whatever call is blocking (connect, handshake, a slow trickle inside one read). Main thread only."""
    if threading.current_thread() is not threading.main_thread(): raise Bad(2, "the download deadline needs the main thread")
    # round 5: this CLI owns the process's real-time timer; an already armed timer is refused, never overwritten
    if signal.getitimer(signal.ITIMER_REAL) != (0.0, 0.0): raise Bad(2, "a real-time timer is already active")
    # Async-exception windows (round 5 review): the deadline can fire between any two bytecodes. (a) Between mkstemp
    # and its try block: the file lives in the stage directory, which install_npm_members removes on ANY exception.
    # (b) Between the requester returning and `r` being stored: the response has no other reference, so CPython frees
    # it at once and its socket is closed; and the run stops (INCOMPLETE) anyway.
    old = signal.signal(signal.SIGALRM, _alarm)
    signal.setitimer(signal.ITIMER_REAL, NPM_DEADLINE)
    try: return _download_once(url, hosts, requester, stage_dir, limit)
    except _Deadline: raise Bad(1, "download took too long")
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, old)

def _download_once(url, hosts, requester, stage_dir, limit):
    requester = requester or functools.partial(https_request, timeout=NPM_READ_TIMEOUT)
    check_url(url, hosts)
    deadline = time.monotonic() + NPM_DEADLINE
    r = requester(url)
    try:
        if r.status != 200: raise Bad(1, "HTTP status %s (redirects are refused for this entry)" % r.status)
        fd, path = tempfile.mkstemp(prefix="dl-", dir=stage_dir); n = 0
        try:
            with os.fdopen(fd, "wb") as f:
                while True:
                    if time.monotonic() > deadline: raise Bad(1, "download took too long")
                    b = r.read(1 << 20)
                    if not b: break
                    n += len(b)
                    if n > limit: raise Bad(1, "download too large")
                    f.write(b)
                f.flush(); os.fsync(f.fileno())
            # round 3: the total deadline is also checked AFTER the last read, so a transfer whose final read (or EOF)
            # arrived late is refused; reads themselves are bounded by NPM_READ_TIMEOUT each
            if time.monotonic() > deadline: raise Bad(1, "download took too long")
        except BaseException:
            if os.path.lexists(path): os.unlink(path)
            raise
        return path
    finally: r.close()

class _Capped(io.RawIOBase):
    """Decompressed-bytes cap for the tar stream."""
    def __init__(self, f, limit): self.f, self.left = f, limit
    def readable(self): return True
    def readinto(self, b):
        n = self.f.readinto(b)
        if n:
            self.left -= n
            if self.left < 0: raise Bad(1, "archive expands too much")
        return n

def sha512_b64(path):
    h = hashlib.sha512()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return "sha512-" + base64.b64encode(h.digest()).decode("ascii")

def npm_members(tgz, members):
    """-> {member name: bytes}. Streamed, capped; only listed names read; each exactly once, regular, size+sha256 pinned."""
    want = {m["name"]: m for m in members}
    got = {}
    with open(tgz, "rb") as raw, gzip.GzipFile(fileobj=raw) as gz:
        with tarfile.open(fileobj=io.BufferedReader(_Capped(gz, NPM_MAX_UNPACKED)), mode="r|") as tf:
            for ti in tf:
                if ti.name not in want: continue                      # unrelated member: skipped, never extracted
                if ti.name in got: raise Bad(1, "duplicate archive member %s" % ti.name)
                if ti.type != tarfile.REGTYPE or ti.size > NPM_MAX_MEMBER: raise Bad(1, "unsafe archive member %s" % ti.name)   # exact REGTYPE only
                f = tf.extractfile(ti); b = f.read(NPM_MAX_MEMBER + 1)
                m = want[ti.name]
                if len(b) != m["size"] or hashlib.sha256(b).hexdigest() != m["sha256"]: raise Bad(1, "%s: sha256/size MISMATCH" % ti.name)
                got[ti.name] = b
    missing = sorted(set(want) - set(got))
    if missing: raise Bad(1, "archive members missing: %d" % len(missing))
    return got

def install_npm_members(e, hosts, home, requester=None):
    dest = os.path.join(home, e["dest"])
    if os.path.lexists(dest): raise Bad(2, "destination exists")
    parent = os.path.dirname(dest); os.makedirs(parent, mode=0o755, exist_ok=True)
    stage = tempfile.mkdtemp(prefix=".darts-stage-", dir=parent)
    try:
        path = download_once(e["url"], hosts, requester, stage_dir=stage)
        if sha256_file(path) != (e["sha256"], e["size"]): raise Bad(1, "%s: tarball sha256/size MISMATCH, not installed" % e["name"])
        if sha512_b64(path) != e["integrity"]: raise Bad(1, "%s: tarball npm integrity MISMATCH, not installed" % e["name"])
        got = npm_members(path, e["members"])
        tree = os.path.join(stage, "tree"); os.mkdir(tree, 0o755)
        for m in e["members"]:
            out = os.path.join(tree, os.path.basename(m["serve"]))
            fd = os.open(out, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o444)
            with os.fdopen(fd, "wb") as f: f.write(got[m["name"]])
        with open(os.path.join(tree, MARKER), "x"): pass
        _publish_dir(tree, dest)
    except BaseException:
        try: _remove_stage(stage)
        except (OSError, Bad): pass
        raise
    _remove_stage(stage)
    print("installed %s sha256 %s + %d members (verified against the reviewed values)" % (e["name"], e["sha256"], len(e["members"])))

def safe_unzip(zpath, dest):
    if os.path.lexists(dest): raise Bad(2, "destination exists")
    with zipfile.ZipFile(zpath) as z:
        infos = z.infolist()
        if len(infos) > MAX_FILES: raise Bad(1, "too many entries")
        seen, total = set(), 0
        for i in infos:
            name = i.filename
            mode = (i.external_attr >> 16) & 0o177777
            kind = stat.S_IFMT(mode)
            parts = name.rstrip("/").split("/")
            if (not name or name.startswith("/") or "\\" in name or any(p in ("", ".", "..") for p in parts)
                    or kind not in (0, stat.S_IFREG, stat.S_IFDIR) or name in seen):
                raise Bad(1, "unsafe archive entry")
            seen.add(name); total += i.file_size
            if total > MAX_UNZIPPED: raise Bad(1, "archive expands too much")
        os.makedirs(dest, mode=0o755)
        for i in infos:
            target = os.path.join(dest, i.filename)
            if not os.path.realpath(target).startswith(os.path.realpath(dest) + os.sep): raise Bad(1, "path escapes")
            if i.is_dir(): os.makedirs(target, mode=0o755, exist_ok=True); continue
            os.makedirs(os.path.dirname(target), mode=0o755, exist_ok=True)
            mode = (i.external_attr >> 16) & 0o777
            fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o755 if mode & 0o111 else 0o644)
            with os.fdopen(fd, "wb") as out, z.open(i) as src:
                while True:
                    b = src.read(1 << 20)
                    if not b: break
                    out.write(b)
    with open(os.path.join(dest, MARKER), "x"): pass

def sha256_file(path):
    h, n = hashlib.sha256(), 0
    with open(path, "rb") as f:
        while True:
            b = f.read(1 << 20)
            if not b: break
            h.update(b); n += len(b)
    return h.hexdigest(), n

def _publish_file(staged, dest):
    """Atomic, no-overwrite publication on the same filesystem: link(2) fails with EEXIST instead of replacing."""
    try: os.link(staged, dest)
    except FileExistsError: raise Bad(2, "destination appeared during installation; not overwritten")
    except OSError as e: raise Bad(2, "publication failed (%s)" % errno.errorcode.get(e.errno, e.errno))
    os.unlink(staged)

def _publish_dir(staged, dest):
    """rename(2) of the fully extracted, verified tree within one filesystem. The destination must not exist; the
    parent is writable only by the sandbox user, and no other sandbox process runs during acquisition (ci_run.sh)."""
    if os.path.lexists(dest): raise Bad(2, "destination appeared during installation; not overwritten")
    try: os.rename(staged, dest)
    except OSError as e: raise Bad(2, "publication failed (%s)" % errno.errorcode.get(e.errno, e.errno))

def _remove_stage(stage):
    shutil.rmtree(stage)                      # our own exclusive staging directory only
    if os.path.lexists(stage): raise Bad(2, "staging directory could not be removed")

def install_one(e, hosts, home, requester=None):
    """Revision 30 (cross-device safe): stage in an EXCLUSIVE directory created next to the destination (same
    filesystem, mode 0700), verify the downloaded bytes AND the staged file (sha256 + size) against the reviewed
    values, then publish atomically without overwriting. Every failure removes the staging directory and anything
    partial; the destination is either complete or absent."""
    dest = os.path.join(home, e["dest"])
    if os.path.lexists(dest): raise Bad(2, "destination exists")
    parent = os.path.dirname(dest); os.makedirs(parent, mode=0o755, exist_ok=True)
    stage = tempfile.mkdtemp(prefix=".darts-stage-", dir=parent)
    try:
        if os.stat(stage).st_dev != os.stat(parent).st_dev: raise Bad(2, "staging is not on the destination's filesystem")
        path, digest, size, _final = download(e["url"], hosts, requester, stage_dir=stage)
        if digest != e["sha256"] or size != e["size"]: raise Bad(1, "%s: sha256/size MISMATCH, not installed" % e["name"])
        if sha256_file(path) != (e["sha256"], e["size"]): raise Bad(1, "%s: staged bytes differ from the verified download" % e["name"])
        if e["kind"] == "zip":
            tree = os.path.join(stage, "tree"); safe_unzip(path, tree); _publish_dir(tree, dest)
        else:
            os.chmod(path, 0o644); _publish_file(path, dest)
    except BaseException:
        try: _remove_stage(stage)
        except (OSError, Bad): pass               # the original failure is reported; cleanup is best effort here
        raise
    _remove_stage(stage)
    print("installed %s sha256 %s (verified against the reviewed value)" % (e["name"], digest))

def install(entries, hosts, home=None, requester=None, upstream_dir=None):
    home = home or os.path.expanduser("~")
    for e in entries:                                             # ALL expectations checked before any download
        check_entry(e, hosts)
        if e["provenance"]["type"] == "upstream-package":
            if not upstream_dir: raise Bad(2, "upstream provenance needs --upstream")
            if upstream_value(upstream_dir, e["provenance"]) != e["sha256"]: raise Bad(1, "%s: reviewed sha256 differs from the upstream package's" % e["name"])
    for e in entries:
        if e["kind"] == "npm-members": install_npm_members(e, hosts, home, requester)
        else: install_one(e, hosts, home, requester)

def candidates(found, hosts, requester=None, upstream_dir=None):
    out = []
    for e in found:
        up = e.get("upstream_sha256")
        e = {k: v for k, v in e.items() if k != "upstream_sha256"}
        e = dict(e, sha256=None, size=None); check_entry(e, hosts, need_hash=False)
        _, digest, size, _final = download(e["url"], hosts, requester)          # hash only: no file is written
        if e["provenance"]["type"] == "upstream-package" and digest != up:
            raise Bad(1, "%s: download does not match the checksum published in the upstream package" % e["name"])
        out.append(dict(e, sha256=digest, size=size))
        print("candidate %s sha256 %s size %d (NOT trusted until independently reviewed)" % (e["name"], digest, size))
    return out

# ---------------------------------------------------------------- revision 27: Chromium option B comparison
# Ryan approved option B for PREPARATION AND COMPARISON ONLY: nothing here is executed, substituted, installed or
# accepted. For each Chromium candidate from the pinned Playwright, the same Chrome for Testing asset is fetched from
# Google's origin bucket AND from the Playwright CDN, each through the hop-by-hop validated download(); sha256 and
# size must be identical to each other and to the candidate, otherwise FAIL (exit 1). Pinned platform: linux64.
CFT_PLATFORM = "linux64"
CFT_ASSETS = ("chrome-linux64.zip", "chrome-headless-shell-linux64.zip")
CFT_CDN = re.compile(r"\Ahttps://cdn\.playwright\.dev/(?:dbazure/download/playwright/)?builds/cft/(\d{2,4}\.\d{1,3}\.\d{1,6}\.\d{1,4})/"
                     r"(linux64)/(chrome-linux64\.zip|chrome-headless-shell-linux64\.zip)\Z")
CFT_ORIGIN = "https://storage.googleapis.com/chrome-for-testing-public/%s/%s/%s"
GOOGLE_HOST = "storage.googleapis.com"

def origin_pair(cdn_url, expect_version=None):
    """CDN asset URL -> (version, platform, asset, Google origin URL). Anything else cannot be compared: FAIL."""
    m = CFT_CDN.match(cdn_url or "")
    if not m: raise Bad(1, "Chromium candidate is not a pinned linux64 Chrome for Testing asset; cannot compare")
    ver, plat, asset = m.groups()
    if expect_version is not None and ver != expect_version: raise Bad(1, "Chrome for Testing version differs from the pinned one")
    return ver, plat, asset, CFT_ORIGIN % (ver, plat, asset)

def compare(cands, hosts, requester=None, expect_version=None):
    chrom = [c for c in cands if str(c.get("name", "")).startswith("chromium")]
    if not chrom: raise Bad(1, "no Chromium candidate to compare")
    out, versions = [], set()
    for c in chrom:
        ver, plat, asset, origin = origin_pair(c["url"], expect_version); versions.add(ver)
        _, o_sha, o_size, o_final = download(origin, hosts, requester)
        _, c_sha, c_size, c_final = download(c["url"], hosts, requester)
        common = urllib.parse.urlsplit(c_final).hostname == GOOGLE_HOST
        rec = {"asset": asset, "cft_version": ver, "platform": plat, "cdn_url": c["url"], "cdn_final_url": c_final,
               "cdn_sha256": c_sha, "cdn_size": c_size, "origin_url": origin, "origin_final_url": o_final,
               "origin_sha256": o_sha, "origin_size": o_size, "candidate_sha256": c.get("sha256"), "candidate_size": c.get("size"),
               "match": c_sha == o_sha == c.get("sha256") and c_size == o_size == c.get("size"),
               "independent_paths": not common}
        out.append(rec)
        print("compare %s %s: origin sha256 %s size %d; CDN sha256 %s size %d; %s%s" % (
            asset, ver, o_sha, o_size, c_sha, c_size, "MATCH" if rec["match"] else "MISMATCH",
            "" if rec["independent_paths"] else " (CDN was served from Google's origin: COMMON ORIGIN, not independent)"))
    if len(versions) != 1: raise Bad(1, "Chromium candidates disagree on the Chrome for Testing version")
    bad = [r["asset"] for r in out if not r["match"]]
    if bad: raise Bad(1, "MISMATCH between Google's origin and the Playwright CDN for %d asset(s): fail closed" % len(bad))
    return out

def main(argv=None):
    a = sys.argv[1:] if argv is None else argv
    try:
        if len(a) == 4 and a[0] == "candidates":
            with open(a[1]) as f: found = json.load(f)
            if not isinstance(found, list) or not 1 <= len(found) <= 6: raise Bad(1, "malformed discovery")
            res = candidates(found, load_hosts(load_targets(a[2])))
            with open(a[3], "x") as f: json.dump(res, f, indent=1)
        elif len(a) == 4 and a[0] == "compare":
            with open(a[1]) as f: cands = json.load(f)
            if not isinstance(cands, list) or not 1 <= len(cands) <= 6: raise Bad(1, "malformed candidates")
            res = compare(cands, load_hosts(load_targets(a[2])))
            with open(a[3], "x") as f: json.dump(res, f, indent=1)
        elif len(a) == 4 and a[0] == "install" and a[2] == "--upstream":
            t = load_targets(a[1]); ents = t.get("binaries")
            if not isinstance(ents, list) or not ents: raise Bad(2, "no reviewed binaries: refusing (no trust on first use)")
            install(ents, load_hosts(t), upstream_dir=a[3])
        else: print("usage error"); return 2
    except Bad as e: print("RESULT: %s - %s" % ("FAIL" if e.code == 1 else "NOT VERIFIED", e)); return e.code
    except (OSError, ValueError, KeyError, EOFError, zipfile.BadZipFile, tarfile.TarError) as e: print("RESULT: NOT VERIFIED - %s" % e.__class__.__name__); return 2
    print("RESULT: PASS"); return 0

if __name__ == "__main__":
    sys.exit(main())
