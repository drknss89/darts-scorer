#!/usr/bin/env python3
"""QA runner r3 (design .github/QA-SDK-DESIGN.md rev 3, review 7683522384): the offline Firebase SDK for the browser
suites. Trusted code from main, installed to /usr/lib/darts-ci. It runs only inside the non-dumpable QA runner process
(`emulator_runner.py qa`), as the sandbox user, in the offline namespace. No root process parses HTTP.

- load_snapshot(): the three SDK files installed by `fetch_binaries.py install` (kind npm-members) are re-read and
  re-hashed against targets.json and kept IN MEMORY. The on-disk copies are not trusted after this (their owner can
  change them); only the snapshot is served.
- make_tls(): a per-run ECDSA P-256 key and self-signed certificate (CN = SAN = www.gstatic.com, 1 day) from
  /usr/bin/openssl in a 0700 directory, loaded into an SSLContext, then the key and cert FILES ARE DELETED before
  any harness process exists. Returns the SPKI sha256 (standard base64, 44 characters).
- SdkServer: 127.0.0.1, ephemeral port. A semaphore of MAX_CONN is taken BEFORE the TLS handshake. One total deadline
  per connection from accept covers the handshake, the request head and the response write. The raw head is checked
  as BYTES (no HTTP library parses it, nothing is decoded or normalized before the checks). Exact GET/HEAD, exact
  target, exactly one Host. Every refusal is counted by reason; the counters are diagnostics, never part of a verdict.
"""
import base64, hashlib, json, os, re, select, shutil, socket, ssl, stat, subprocess, tempfile, threading, time

SDK_HOST = b"www.gstatic.com"
HOSTS_OK = (SDK_HOST, SDK_HOST + b":443")
MAX_CONN = 16
DEADLINE = 10.0                 # seconds from accept: handshake + request head + response write
MAX_HEAD = 16 * 1024
MAX_LINE = 4096
MAX_HEADERS = 32
REASONS = ("method", "target", "host", "framing", "oversize", "timeout", "tls_failed", "malformed", "over_capacity")
TOKEN = re.compile(rb"\A[!#$%&'*+.^_`|~0-9A-Za-z-]+\Z")          # RFC 9110 field-name
FIELD_VALUE = re.compile(rb"\A[\x20-\x7e\t]*\Z")
OPENSSL = "/usr/bin/openssl"

class SdkError(Exception):
    pass

# ---------------------------------------------------------------- pinned bytes -> in-memory snapshot
SERVE = re.compile(r"\A/firebasejs/\d{1,3}\.\d{1,3}\.\d{1,3}/firebase-(app|database|auth)-compat\.js\Z")
MEMBER = re.compile(r"\Apackage/firebase-(app|database|auth)-compat\.js\Z")
HEX64 = re.compile(r"\A[0-9a-f]{64}\Z")

def sdk_entry(targets):
    """The single reviewed npm-members entry for the SDK, or SdkError."""
    ents = [e for e in (targets.get("binaries") or []) if isinstance(e, dict) and e.get("kind") == "npm-members"]
    if len(ents) != 1: raise SdkError("expected exactly one reviewed SDK entry in targets.json, found %d" % len(ents))
    e = ents[0]; mem = e.get("members")
    if not (isinstance(mem, list) and len(mem) == 3): raise SdkError("SDK entry must list exactly three members")
    serves = set()
    for m in mem:
        if not (isinstance(m, dict) and set(m) == {"name", "serve", "sha256", "size"} and MEMBER.match(str(m["name"]))
                and SERVE.match(str(m["serve"])) and HEX64.match(str(m["sha256"])) and type(m["size"]) is int and 0 < m["size"] <= 1 << 20
                and m["name"].rsplit("/", 1)[1] == m["serve"].rsplit("/", 1)[1]):
            raise SdkError("malformed SDK member")
        serves.add(m["serve"])
    if len(serves) != 3: raise SdkError("duplicate SDK member")
    return e

def _read_regular(path, limit):
    """Read a regular file without following a symlink in its last component; parents are checked by the caller."""
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as f:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode): raise SdkError("SDK file is not a regular file")
        b = f.read(limit + 1)
    if len(b) > limit: raise SdkError("SDK file too large")
    return b

def no_symlink_parents(base, rel):
    p = base
    for part in rel.split("/"):
        p = os.path.join(p, part)
        st = os.lstat(p)
        if stat.S_ISLNK(st.st_mode): raise SdkError("symlink in the SDK path")

def load_snapshot(targets, home):
    """-> {serve path (bytes): content}. Every file re-hashed against the reviewed pins; any difference stops the run."""
    e = sdk_entry(targets)
    out = {}
    for m in e["members"]:
        rel = os.path.join(e["dest"], os.path.basename(m["serve"]))
        no_symlink_parents(home, rel)
        b = _read_regular(os.path.join(home, rel), m["size"])
        if len(b) != m["size"] or hashlib.sha256(b).hexdigest() != m["sha256"]: raise SdkError("SDK bytes differ from the reviewed pins")
        out[m["serve"].encode("ascii")] = b
    return out

# ---------------------------------------------------------------- per-run TLS
def spki_b64(cert_pem):
    der = subprocess.run([OPENSSL, "x509", "-pubkey", "-noout"], input=cert_pem, capture_output=True, check=True).stdout
    raw = subprocess.run([OPENSSL, "pkey", "-pubin", "-outform", "DER"], input=der, capture_output=True, check=True).stdout
    return base64.b64encode(hashlib.sha256(raw).digest()).decode("ascii")

def make_tls():
    """-> (SSLContext, spki). The key and certificate files exist only until loaded, then are deleted and checked gone."""
    d = tempfile.mkdtemp(prefix="sdk-tls-")
    os.chmod(d, 0o700)
    key, crt = os.path.join(d, "k.pem"), os.path.join(d, "c.pem")
    try:
        subprocess.run([OPENSSL, "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes",
                        "-keyout", key, "-out", crt, "-days", "1", "-subj", "/CN=www.gstatic.com",
                        "-addext", "subjectAltName=DNS:www.gstatic.com"], capture_output=True, check=True, timeout=30)
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        ctx.load_cert_chain(crt, key)
        with open(crt, "rb") as f: spki = spki_b64(f.read())
    finally:
        shutil.rmtree(d, ignore_errors=True)
    if os.path.lexists(d): raise SdkError("TLS key files could not be removed")
    return ctx, spki

# ---------------------------------------------------------------- request head check (raw bytes, no normalization)
def check_head(head, files):
    """head = raw bytes up to and including the first CRLFCRLF. -> ("ok", method, target) or ("refused", reason)."""
    if len(head) > MAX_HEAD: return ("refused", "oversize")
    try: head.decode("ascii")
    except UnicodeDecodeError: return ("refused", "malformed")
    body = head[:-4]
    if b"\r\r" in head or b"\n\n" in body or body.replace(b"\r\n", b"").find(b"\r") >= 0 or body.replace(b"\r\n", b"").find(b"\n") >= 0:
        return ("refused", "malformed")                                  # bare CR or LF anywhere
    lines = body.split(b"\r\n")
    line, fields = lines[0], lines[1:]
    if len(line) > MAX_LINE: return ("refused", "oversize")
    if len(fields) > MAX_HEADERS: return ("refused", "malformed")
    parts = line.split(b" ")
    if len(parts) != 3 or parts[2] != b"HTTP/1.1" or not parts[0] or not parts[1]: return ("refused", "malformed")
    method, target = parts[0], parts[1]
    hosts, clen = [], []
    for fl in fields:
        if b":" not in fl: return ("refused", "malformed")
        name, value = fl.split(b":", 1)
        if not TOKEN.match(name) or not FIELD_VALUE.match(value): return ("refused", "malformed")   # no space before ':' etc.
        n = name.lower(); v = value.strip(b" \t")
        if n == b"host": hosts.append(v)
        elif n == b"content-length": clen.append(v)
        elif n in (b"transfer-encoding", b"expect"): return ("refused", "framing")
    if len(clen) > 1 or (clen and clen[0] != b"0"): return ("refused", "framing")
    if method not in (b"GET", b"HEAD"): return ("refused", "method")
    if target not in files: return ("refused", "target")               # byte-for-byte: no decoding, no normalization
    if len(hosts) != 1 or hosts[0] not in HOSTS_OK: return ("refused", "host")
    return ("ok", method, target)

# ---------------------------------------------------------------- server
class SdkServer:
    def __init__(self, files, ctx):
        self.files, self.ctx = dict(files), ctx
        self.counts = dict({"served": 0}, **{r: 0 for r in REASONS})
        self.lock = threading.Lock()
        self.sem = threading.BoundedSemaphore(MAX_CONN)
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind(("127.0.0.1", 0)); self.sock.listen(64)
        self.port = self.sock.getsockname()[1]
        self.stop_ev = threading.Event()
        self.thread = threading.Thread(target=self._accept_loop, daemon=True)
        self.workers = set()                    # PR #41 review: joined on stop, so the counters are final

    def _count(self, k):
        with self.lock: self.counts[k] += 1

    def start(self):
        self.thread.start(); return self

    def stop(self):
        """Close the listener, then join the accept thread and EVERY worker (each ends within its own DEADLINE), so the
        counters read afterwards are final. Returns the number of workers still alive (0 expected)."""
        self.stop_ev.set()
        try: self.sock.close()
        except OSError: pass
        self.thread.join(5)
        end = time.monotonic() + DEADLINE + 2
        with self.lock: ws = list(self.workers)
        for w in ws: w.join(max(0.0, end - time.monotonic()))
        return sum(w.is_alive() for w in ws)

    def snapshot(self):
        with self.lock: return dict(self.counts)

    def _accept_loop(self):
        while not self.stop_ev.is_set():
            try:
                r, _, _ = select.select([self.sock], [], [], 0.5)
                if not r: continue
                conn, _ = self.sock.accept()
            except OSError: return
            if not self.sem.acquire(blocking=False):                    # capacity checked BEFORE any TLS work
                self._count("over_capacity")
                try: conn.close()
                except OSError: pass
                continue
            w = threading.Thread(target=self._handle, args=(conn, time.monotonic() + DEADLINE), daemon=True)
            with self.lock: self.workers.add(w)
            w.start()

    def _left(self, deadline):
        t = deadline - time.monotonic()
        if t <= 0: raise socket.timeout()
        return t

    def _handle(self, raw, deadline):
        tls = None
        try:
            try:
                raw.settimeout(self._left(deadline))
                tls = self.ctx.wrap_socket(raw, server_side=True, do_handshake_on_connect=False)
                while True:                                            # explicit handshake under the total deadline
                    tls.settimeout(self._left(deadline))
                    try: tls.do_handshake(); break
                    except (ssl.SSLWantReadError, ssl.SSLWantWriteError): continue
            except socket.timeout: self._count("timeout"); return
            except (ssl.SSLError, OSError): self._count("tls_failed"); return
            buf = b""
            try:
                while b"\r\n\r\n" not in buf:
                    if len(buf) > MAX_HEAD: self._count("oversize"); return
                    tls.settimeout(self._left(deadline))
                    b = tls.recv(4096)
                    if not b: self._count("malformed"); return
                    buf += b
            except socket.timeout: self._count("timeout"); return
            except (ssl.SSLError, OSError): self._count("malformed"); return
            # One request per connection: the head is read up to CRLFCRLF. Bytes that arrived in the same read are a
            # body or pipelining and refuse the request. Bytes sent LATER are never read: the server answers once and
            # closes, so a delayed body can never become a second request (test: Server.test_split_body_never_read).
            end = buf.index(b"\r\n\r\n") + 4
            if end > MAX_HEAD: self._count("oversize"); return
            head, rest = buf[:end], buf[end:]
            res = check_head(head, self.files)
            if res[0] == "ok" and rest: res = ("refused", "framing")          # bytes after the head = a body or pipelining
            if res[0] != "ok":
                self._count(res[1])
                status = {"method": b"405 Method Not Allowed", "target": b"404 Not Found"}.get(res[1], b"400 Bad Request")
                self._send(tls, deadline, b"HTTP/1.1 " + status + b"\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
                return
            _, method, target = res
            body = self.files[target]
            hdr = (b"HTTP/1.1 200 OK\r\nContent-Type: text/javascript; charset=utf-8\r\nContent-Length: %d\r\n"
                   b"Access-Control-Allow-Origin: *\r\nCache-Control: no-store\r\nConnection: close\r\n\r\n" % len(body))
            if self._send(tls, deadline, hdr + (body if method == b"GET" else b"")): self._count("served")
        finally:
            try: (tls or raw).close()
            except OSError: pass
            self.sem.release()
            with self.lock: self.workers.discard(threading.current_thread())

    def _send(self, tls, deadline, data):
        """Write under the same total deadline; a slow reader is cut off and counted as a timeout."""
        try:
            view = memoryview(data)
            while view:
                tls.settimeout(self._left(deadline))
                n = tls.send(view[:65536]); view = view[n:]
            return True
        except socket.timeout: self._count("timeout"); return False
        except (ssl.SSLError, OSError): self._count("tls_failed"); return False

def start(targets, home):
    """-> (server, port, spki, pins) for the runner: snapshot first, then TLS (files deleted), then the server thread."""
    files = load_snapshot(targets, home)
    ctx, spki = make_tls()
    srv = SdkServer(files, ctx).start()
    pins = {k.decode(): hashlib.sha256(v).hexdigest() for k, v in sorted(files.items())}
    return srv, srv.port, spki, pins
