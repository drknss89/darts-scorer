#!/usr/bin/env python3
"""Self-tests for QA runner r3 (design .github/QA-SDK-DESIGN.md rev 3): the offline SDK server, the browser launcher,
the npm-members fetch, the two historical rules files, the axe check, reviewer-tree hygiene and the record schema.
stdlib unittest; loopback only (no network); needs /usr/bin/openssl.
  python3 -I .github/qa-selftest/test_qa_r3.py"""
import base64, gzip, hashlib, io, json, os, signal, socket, ssl, sys, tarfile, tempfile, threading, time, unittest
sys.dont_write_bytecode = True

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, ".github", "ci"))
import qa_sdk as S, chrome_offline as CO, fetch_binaries as F, emulator_runner as ER, qa_request as QR, qa_report as QP

def _put(path, mode, data):
    """Write a fixture file and close it (no ResourceWarning)."""
    with open(path, mode) as f: f.write(data)

def _get(path, mode="r"):
    with open(path, mode) as f: return f.read()

APP = b"/firebasejs/10.12.2/firebase-app-compat.js"
FILES = {APP: b"// app\n", b"/firebasejs/10.12.2/firebase-database-compat.js": b"// db\n", b"/firebasejs/10.12.2/firebase-auth-compat.js": b"// auth\n"}

def head(*lines):
    return ("\r\n".join(lines) + "\r\n\r\n").encode("latin-1")

class HeadCheck(unittest.TestCase):
    def ok(self, h): self.assertEqual(S.check_head(h, FILES)[0], "ok", h)
    def no(self, h, reason): self.assertEqual(S.check_head(h, FILES), ("refused", reason), h)
    def test_accepted(self):
        self.ok(head("GET %s HTTP/1.1" % APP.decode(), "Host: www.gstatic.com"))
        self.ok(head("HEAD %s HTTP/1.1" % APP.decode(), "host:www.gstatic.com:443", "Accept: */*"))
        self.ok(head("GET %s HTTP/1.1" % APP.decode(), "Host:  www.gstatic.com \t", "Content-Length: 0"))
    def test_method(self):
        for m in ("POST", "PUT", "OPTIONS", "get", "DELETE"): self.no(head("%s %s HTTP/1.1" % (m, APP.decode()), "Host: www.gstatic.com"), "method")
    def test_target_exact_bytes(self):
        for t in ("//firebasejs/10.12.2/firebase-app-compat.js", "/firebasejs/10.12.2/%2e%2e/firebase-app-compat.js",
                  "/firebasejs/10.12.2/firebase-app-compat.js?x=1", "/firebasejs/10.12.2/firebase-app-compat.js#f",
                  "/FIREBASEJS/10.12.2/firebase-app-compat.js", "/firebasejs/10.12.2/../10.12.2/firebase-app-compat.js",
                  "https://www.gstatic.com/firebasejs/10.12.2/firebase-app-compat.js", "/firebasejs/10.12.2/other.js", "*"):
            self.no(head("GET %s HTTP/1.1" % t, "Host: www.gstatic.com"), "target")
        self.no(head("CONNECT www.gstatic.com:443 HTTP/1.1", "Host: www.gstatic.com"), "method")
    def test_host(self):
        g = "GET %s HTTP/1.1" % APP.decode()
        self.no(head(g), "host")
        self.no(head(g, "Host: www.gstatic.com", "Host: www.gstatic.com"), "host")
        for h in ("example.com", "www.gstatic.com.", "127.0.0.1:8443", "WWW.GSTATIC.COM:443x", "fonts.gstatic.com", "www.gstatic.com:80"):
            self.no(head(g, "Host: " + h), "host")
    def test_framing(self):
        g = "GET %s HTTP/1.1" % APP.decode()
        self.no(head(g, "Host: www.gstatic.com", "Transfer-Encoding: chunked"), "framing")
        self.no(head(g, "Host: www.gstatic.com", "Expect: 100-continue"), "framing")
        self.no(head(g, "Host: www.gstatic.com", "Content-Length: 5"), "framing")
        self.no(head(g, "Host: www.gstatic.com", "Content-Length: 0", "Content-Length: 0"), "framing")
    def test_malformed(self):
        g = "GET %s HTTP/1.1" % APP.decode()
        self.no(("%s\nHost: www.gstatic.com\r\n\r\n" % g).encode(), "malformed")          # bare LF
        self.no(("%s\r\nHost: www.gstatic.com\rX: y\r\n\r\n" % g).encode(), "malformed")  # bare CR
        self.no(head(g, "Host : www.gstatic.com"), "malformed")                             # space before ':'
        self.no(head(g, "Host: www.gstatic.com", " folded"), "malformed")                  # obs-fold
        self.no(head(g, "Host: www.gstatic.com", "NoColon"), "malformed")
        self.no(head("GET  %s HTTP/1.1" % APP.decode(), "Host: www.gstatic.com"), "malformed")
        self.no(head("GET %s HTTP/1.0" % APP.decode(), "Host: www.gstatic.com"), "malformed")
        self.no(head(g, "Host: www.gstatic.com", *["X%d: y" % i for i in range(40)]), "malformed")
        self.no(("%s\r\nHost: www.gstatic.com\r\nX: é\r\n\r\n" % g).encode("latin-1"), "malformed")
    def test_oversize(self):
        self.no(head("GET /%s HTTP/1.1" % ("a" * 5000), "Host: www.gstatic.com"), "oversize")
        self.no(head("GET %s HTTP/1.1" % APP.decode(), "Host: www.gstatic.com", "X: " + "a" * 17000), "oversize")

class Server(unittest.TestCase):
    """The real server on loopback with a per-run key; a TLS client that does not verify (the browser pins the SPKI)."""
    def setUp(self):
        self.old = (S.DEADLINE, S.MAX_CONN)
        S.DEADLINE, S.MAX_CONN = 1.5, 3
        self.ctx, self.spki = S.make_tls()
        self.srv = S.SdkServer(FILES, self.ctx).start()
        self.addCleanup(self.srv.stop)
    def tearDown(self): S.DEADLINE, S.MAX_CONN = self.old
    def client(self):
        c = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT); c.check_hostname = False; c.verify_mode = ssl.CERT_NONE
        s = socket.create_connection(("127.0.0.1", self.srv.port), timeout=5)
        return c.wrap_socket(s, server_hostname="www.gstatic.com"), c
    def ask(self, raw):
        t, _ = self.client(); t.sendall(raw); data = b""
        try:
            while True:
                b = t.recv(65536)
                if not b: break
                data += b
        except (socket.timeout, ssl.SSLError, OSError): pass
        t.close(); return data
    def wait_count(self, k, n, secs=4):
        end = time.time() + secs
        while time.time() < end and self.srv.snapshot()[k] < n: time.sleep(0.05)
        return self.srv.snapshot()[k]
    def test_spki_is_canonical(self):
        self.assertTrue(CO.valid_spki(self.spki))
    def test_get_and_head(self):
        r = self.ask(head("GET %s HTTP/1.1" % APP.decode(), "Host: www.gstatic.com"))
        self.assertTrue(r.startswith(b"HTTP/1.1 200 OK\r\n")); self.assertTrue(r.endswith(FILES[APP]))
        r = self.ask(head("HEAD %s HTTP/1.1" % APP.decode(), "Host: www.gstatic.com"))
        self.assertTrue(r.startswith(b"HTTP/1.1 200 OK\r\n")); self.assertTrue(r.endswith(b"\r\n\r\n"))
        self.assertEqual(self.wait_count("served", 2), 2)
    def test_direct_ip_with_valid_target_refused_on_host(self):
        r = self.ask(head("GET %s HTTP/1.1" % APP.decode(), "Host: 127.0.0.1:%d" % self.srv.port))
        self.assertTrue(r.startswith(b"HTTP/1.1 400 ")); self.assertEqual(self.wait_count("host", 1), 1); self.assertEqual(self.srv.snapshot()["served"], 0)
    def test_unknown_path_and_body(self):
        self.assertTrue(self.ask(head("GET /x.js HTTP/1.1", "Host: www.gstatic.com")).startswith(b"HTTP/1.1 404 "))
        self.assertTrue(self.ask(head("GET %s HTTP/1.1" % APP.decode(), "Host: www.gstatic.com") + b"extra").startswith(b"HTTP/1.1 400 "))
        self.assertEqual(self.wait_count("target", 1), 1); self.assertEqual(self.wait_count("framing", 1), 1)
    def test_slow_head_times_out(self):
        t, _ = self.client(); t.sendall(b"GET " + APP); time.sleep(S.DEADLINE + 0.8); t.close()
        self.assertEqual(self.wait_count("timeout", 1), 1)
    def test_no_handshake_times_out(self):
        s = socket.create_connection(("127.0.0.1", self.srv.port)); time.sleep(S.DEADLINE + 0.8); s.close()
        self.assertGreaterEqual(self.wait_count("timeout", 1) + self.srv.snapshot()["tls_failed"], 1)
    def test_plain_http_is_tls_failure(self):
        s = socket.create_connection(("127.0.0.1", self.srv.port)); s.sendall(head("GET %s HTTP/1.1" % APP.decode(), "Host: www.gstatic.com"))
        time.sleep(0.5); s.close()
        self.assertEqual(self.wait_count("tls_failed", 1), 1)
    def test_capacity_before_handshake(self):
        idle = [socket.create_connection(("127.0.0.1", self.srv.port)) for _ in range(S.MAX_CONN)]
        time.sleep(0.3)
        extra = socket.create_connection(("127.0.0.1", self.srv.port))
        self.assertEqual(self.wait_count("over_capacity", 1), 1)
        for s in idle + [extra]: s.close()
    def test_split_body_never_read(self):
        t, _ = self.client(); t.sendall(head("GET %s HTTP/1.1" % APP.decode(), "Host: www.gstatic.com")); time.sleep(0.3)
        data = b""
        try:
            t.sendall(b"GET /x.js HTTP/1.1\r\nHost: www.gstatic.com\r\n\r\n")       # a delayed "second request"
            while True:
                b = t.recv(65536)
                if not b: break
                data += b
        except (OSError, ssl.SSLError): pass
        t.close()
        self.assertEqual(data.count(b"HTTP/1.1 "), 1)                      # answered once, then closed; never read
        self.assertEqual(self.wait_count("served", 1), 1); self.assertEqual(self.srv.snapshot()["target"], 0)
    def test_stop_joins_workers_and_counts_are_final(self):
        s = socket.create_connection(("127.0.0.1", self.srv.port)); time.sleep(0.2)      # a worker waiting for a handshake
        self.assertEqual(self.srv.stop(), 0); s.close()
        before = self.srv.snapshot(); time.sleep(0.3); self.assertEqual(self.srv.snapshot(), before)
        self.assertEqual(before["timeout"] + before["tls_failed"], 1)
    def test_wrong_key_refused_by_pinning_client(self):
        other_ctx, other_spki = S.make_tls()
        self.assertNotEqual(other_spki, self.spki)                         # a different key = a different pin

class KeyFiles(unittest.TestCase):
    def test_key_files_deleted(self):
        made = []
        real = tempfile.mkdtemp
        def spy(*a, **k): d = real(*a, **k); made.append(d); return d
        S.tempfile.mkdtemp = spy
        try: S.make_tls()
        finally: S.tempfile.mkdtemp = real
        self.assertEqual(len(made), 1); self.assertFalse(os.path.lexists(made[0]))

class Snapshot(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp(); self.addCleanup(__import__("shutil").rmtree, self.home)
        self.dest = ".cache/darts-sdk/firebase-10.12.2"; os.makedirs(os.path.join(self.home, self.dest))
        mem = []
        for p, b in FILES.items():
            n = p.decode().rsplit("/", 1)[1]
            _put(os.path.join(self.home, self.dest, n), "wb", b)
            mem.append({"name": "package/" + n, "serve": p.decode(), "sha256": hashlib.sha256(b).hexdigest(), "size": len(b)})
        self.t = {"binaries": [{"kind": "npm-members", "dest": self.dest, "members": mem}]}
    def test_ok(self): self.assertEqual(S.load_snapshot(self.t, self.home), FILES)
    def test_tampered(self):
        _put(os.path.join(self.home, self.dest, "firebase-app-compat.js"), "wb", b"// evil\n")
        with self.assertRaises(S.SdkError): S.load_snapshot(self.t, self.home)
    def test_missing(self):
        os.unlink(os.path.join(self.home, self.dest, "firebase-auth-compat.js"))
        with self.assertRaises((S.SdkError, OSError)): S.load_snapshot(self.t, self.home)
    def test_symlinked_file(self):
        p = os.path.join(self.home, self.dest, "firebase-app-compat.js"); q = p + ".real"; os.rename(p, q); os.symlink(q, p)
        with self.assertRaises((S.SdkError, OSError)): S.load_snapshot(self.t, self.home)
    def test_symlinked_parent(self):
        d = os.path.join(self.home, ".cache", "darts-sdk"); os.rename(d, d + "2"); os.symlink(d + "2", d)
        with self.assertRaises(S.SdkError): S.load_snapshot(self.t, self.home)
    def test_entry_count(self):
        with self.assertRaises(S.SdkError): S.load_snapshot({"binaries": []}, self.home)
        with self.assertRaises(S.SdkError): S.load_snapshot({"binaries": self.t["binaries"] * 2}, self.home)

class LauncherFiles(unittest.TestCase):
    """The exact pinned Chromium (targets.json dest), lstat on every component, sha256 against the runner's value;
    the untrusted log is only ever <own real dir>/qa-wrapper.jsonl, appended without following links or blocking."""
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.addCleanup(__import__("shutil").rmtree, self.d)
        self.t = os.path.join(self.d, "targets.json")
        _put(self.t, "w", json.dumps({"binaries": [{"name": "chromium", "kind": "zip", "dest": ".cache/ms-playwright/chromium-1217"}]}))
        self.rel = CO.pinned_rel(self.t)
        c = os.path.join(self.d, self.rel); os.makedirs(os.path.dirname(c)); _put(c, "wb", b"#!/bin/sh\n"); os.chmod(c, 0o755)
        self.c = c
    def test_pinned_rel(self):
        self.assertEqual(self.rel, ".cache/ms-playwright/chromium-1217/chrome-linux64/chrome")
        for bad in ([], [{"name": "chromium", "kind": "zip", "dest": "../x"}], [{"name": "chromium", "kind": "zip", "dest": ".cache/ms-playwright/chromium-1"}] * 2):
            _put(self.t, "w", json.dumps({"binaries": bad})); self.assertIsNone(CO.pinned_rel(self.t))
    def test_real_path_and_hash(self):
        self.assertEqual(CO.real_path(self.d, self.rel), self.c)
        self.assertEqual(CO.file_sha256(self.c), hashlib.sha256(b"#!/bin/sh\n").hexdigest())
    def test_symlinked_parent_or_binary(self):
        p = os.path.join(self.d, ".cache", "ms-playwright"); os.rename(p, p + "2"); os.symlink(p + "2", p)
        self.assertIsNone(CO.real_path(self.d, self.rel))
        os.unlink(p); os.rename(p + "2", p)
        os.rename(self.c, self.c + ".real"); os.symlink(self.c + ".real", self.c)
        self.assertIsNone(CO.real_path(self.d, self.rel))
    def test_hash_never_blocks_and_is_bounded(self):
        fifo = os.path.join(self.d, "fifo"); os.mkfifo(fifo); done = []
        th = threading.Thread(target=lambda: done.append(CO.file_sha256(fifo)), daemon=True); th.start(); th.join(3)
        self.assertEqual(done, [None])
        self.assertIsNone(CO.file_sha256(self.c, limit=4))                   # larger than the bound
    def test_not_executable(self):
        os.chmod(self.c, 0o644); self.assertIsNone(CO.real_path(self.d, self.rel))
    def test_hash_mismatch_refused(self):
        old_rel, old_pw = CO.pinned_rel, CO.pwd.getpwuid
        CO.pinned_rel = lambda *a: self.rel
        class P: pw_dir = self.d
        CO.pwd.getpwuid = lambda uid: P
        try:
            self.assertEqual(CO.chrome_path(CO.file_sha256(self.c)), self.c)
            self.assertIsNone(CO.chrome_path("0" * 64)); self.assertIsNone(CO.chrome_path(None)); self.assertIsNone(CO.chrome_path("x"))
            env = {"QA_SDK_PORT": "18443", "QA_SDK_SPKI": base64.b64encode(b"\x01" * 32).decode(), "QA_CHROME_SHA256": "0" * 64}
            with self.assertRaises(SystemExit): CO.build(["--headless"], env)
        finally: CO.pinned_rel, CO.pwd.getpwuid = old_rel, old_pw
    def test_log_restrictions(self):
        line = json.dumps({"ok": True, "switches": ["headless"]}) + "\n"
        old_pw = CO.pwd.getpwuid; d = self.d
        class P: pw_dir = d
        CO.pwd.getpwuid = lambda uid: P
        self.addCleanup(setattr, CO.pwd, "getpwuid", old_pw)
        outside = tempfile.mkdtemp(); self.addCleanup(__import__("shutil").rmtree, outside)
        CO.append_log(os.path.join(outside, "qa-wrapper.jsonl"), line)          # outside the sandbox user's home
        self.assertFalse(os.path.exists(os.path.join(outside, "qa-wrapper.jsonl")))
        os.makedirs(os.path.join(self.d, "w", "logs"))
        CO.append_log(os.path.join(self.d, "w", "..", "w", "logs", "qa-wrapper.jsonl"), line)   # not normalized
        self.assertFalse(os.path.exists(os.path.join(self.d, "w", "logs", "qa-wrapper.jsonl")))
        os.symlink(os.path.join(self.d, "w"), os.path.join(self.d, "wl"))
        CO.append_log(os.path.join(self.d, "wl", "logs", "qa-wrapper.jsonl"), line)           # symlinked ancestor
        self.assertFalse(os.path.exists(os.path.join(self.d, "w", "logs", "qa-wrapper.jsonl")))
        CO.append_log(os.path.join(self.d, "w", "logs", "qa-wrapper.jsonl"), line)            # the real place: written
        self.assertEqual(_get(os.path.join(self.d, "w", "logs", "qa-wrapper.jsonl")), line)
        if os.getuid() == 0:                                                 # ownership is checked on the opened fds
            f = os.path.join(self.d, "w", "logs", "qa-wrapper.jsonl"); os.chown(f, 65534, 65534)
            CO.append_log(f, line); self.assertEqual(_get(f), line)   # foreign-owned file: not appended
            os.chown(f, 0, 0); os.chown(os.path.join(self.d, "w"), 65534, 65534)
            CO.append_log(f, line); self.assertEqual(_get(f), line)   # foreign-owned directory: not appended
            os.chown(os.path.join(self.d, "w"), 0, 0)
        os.unlink(os.path.join(self.d, "w", "logs", "qa-wrapper.jsonl")); os.mkdir(os.path.join(self.d, "w", "logs", "qa-wrapper.jsonl"))
        CO.append_log(os.path.join(self.d, "w", "logs", "qa-wrapper.jsonl"), line)           # a directory in its place: nothing
        CO.append_log(os.path.join(self.d, "other.jsonl"), line); self.assertFalse(os.path.exists(os.path.join(self.d, "other.jsonl")))
        CO.append_log("relative/qa-wrapper.jsonl", line)
        tgt = os.path.join(self.d, "target.txt"); _put(tgt, "w", "keep")
        os.symlink(tgt, os.path.join(self.d, "qa-wrapper.jsonl")); CO.append_log(os.path.join(self.d, "qa-wrapper.jsonl"), line)
        self.assertEqual(_get(tgt), "keep")                         # a link is never followed
        os.unlink(os.path.join(self.d, "qa-wrapper.jsonl")); os.mkfifo(os.path.join(self.d, "qa-wrapper.jsonl"))
        done = []
        th = threading.Thread(target=lambda: (CO.append_log(os.path.join(self.d, "qa-wrapper.jsonl"), line), done.append(1)), daemon=True)
        th.start(); th.join(3); self.assertEqual(done, [1])                # a FIFO never blocks
    def test_runner_reader_skips_malformed_lines(self):
        log = os.path.join(self.d, "m.jsonl")
        _put(log, "w", "\n".join([json.dumps({"ok": True, "switches": 1}), "not json", json.dumps([1, 2]),
                                        json.dumps({"ok": True, "switches": ["headless", 5, "--x=1"]}), json.dumps({"switches": None})]) + "\n")
        self.assertEqual(ER.wrapper_switches(log), {"calls": 1, "refused": 0, "switches": ["headless"]})
    def test_runner_reader_deep_nesting_and_long_lines(self):
        log = os.path.join(self.d, "n.jsonl")
        _put(log, "w", "[" * 5000 + "]" * 5000 + "\n" + json.dumps({"switches": ["a"] * 9000}) + "\n"
                             + json.dumps({"ok": True, "switches": ["headless"]}) + "\n")
        self.assertEqual(ER.wrapper_switches(log), {"calls": 1, "refused": 0, "switches": ["headless"]})
    def test_runner_reader_is_safe(self):
        fifo = os.path.join(self.d, "fifo.jsonl"); os.mkfifo(fifo)
        done = []
        th = threading.Thread(target=lambda: done.append(ER.wrapper_switches(fifo)), daemon=True); th.start(); th.join(3)
        self.assertEqual(done, [{"calls": 0, "refused": 0, "switches": []}])
        tgt = os.path.join(self.d, "real.jsonl"); _put(tgt, "w", json.dumps({"ok": True, "switches": ["x"]}) + "\n")
        ln = os.path.join(self.d, "link.jsonl"); os.symlink(tgt, ln)
        self.assertEqual(ER.wrapper_switches(ln)["calls"], 0)

class Launcher(unittest.TestCase):
    SPKI = base64.b64encode(b"\x01" * 32).decode()
    def setUp(self):
        self.old = CO.chrome_path; CO.chrome_path = lambda *a: "/pinned/chrome"
        self.home = tempfile.mkdtemp(); self.old_pw = CO.pwd.getpwuid
        home = self.home
        class P: pw_dir = home
        CO.pwd.getpwuid = lambda uid: P
    def tearDown(self):
        CO.chrome_path = self.old; CO.pwd.getpwuid = self.old_pw; __import__("shutil").rmtree(self.home)
    def env(self, **k): return dict({"QA_SDK_PORT": "18443", "QA_SDK_SPKI": self.SPKI, "PATH": "/usr/bin"}, **k)
    def refused(self, args, env=None):
        with self.assertRaises(SystemExit) as c: CO.build(args, env or self.env())
        self.assertEqual(c.exception.code, CO.EXIT_REFUSED)
    def test_playwright_args_accepted(self):
        args = ["--disable-field-trial-config", "--headless", "--no-sandbox", "--user-data-dir=/tmp/p", "--remote-debugging-pipe", "--no-startup-window",
                "--enable-features=CDPScreenshotNewSurface", "about:blank"]
        argv, env = CO.build(args, self.env(http_proxy="x", HTTPS_PROXY="y", SSLKEYLOGFILE="z", CHROME_X="1", Google_Y="2", KEEP="1"))
        self.assertEqual(argv[0], "/pinned/chrome")
        self.assertEqual(argv[1:4], ["--no-proxy-server",
            "--host-resolver-rules=MAP www.gstatic.com 127.0.0.1:18443, MAP * ~NOTFOUND, EXCLUDE 127.0.0.1, EXCLUDE localhost",
            "--ignore-certificate-errors-spki-list=" + self.SPKI])
        self.assertEqual(argv[4:], args)
        self.assertEqual(set(env), {"QA_SDK_PORT", "QA_SDK_SPKI", "PATH", "KEEP"})
    def test_denied_in_every_form(self):
        for n in CO.DENY:
            for a in ("--" + n, "-" + n, "--%s=x" % n, "-%s=1.2.3.4:80" % n):
                self.refused(["--headless", a])
    def test_split_form_refused_by_name(self):
        self.refused(["--proxy-server", "1.2.3.4:80"])
    def test_terminator_and_controls(self):
        self.refused(["--", "--proxy-server=x"]); self.refused(["--user-data-dir=/a\nb"]); self.refused(["--x=\x00"])
    def test_port(self):
        for p in ("0999", "1023", "999", "65536", "01024", "+2000", "2000 ", "", "1e4", "70000"):
            self.refused(["--headless"], self.env(QA_SDK_PORT=p))
        for p in ("1024", "65535", "18443"): CO.build(["--headless"], self.env(QA_SDK_PORT=p))
        self.refused(["--headless"], {k: v for k, v in self.env().items() if k != "QA_SDK_PORT"})
    def test_spki(self):
        good = self.SPKI
        for v in (good[:-1], good + "=", good.replace("=", "A"), "A" * 44, good.lower() if good.lower() != good else good[:-2] + "x=",
                  base64.b64encode(b"\x01" * 31).decode(), base64.urlsafe_b64encode(b"\xfb" * 32).decode(), " " + good[1:]):
            if v == good: continue
            self.refused(["--headless"], self.env(QA_SDK_SPKI=v))
        self.assertFalse(CO.valid_spki("AQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQF="))    # non-canonical padding bits
    def test_log_has_names_never_values(self):
        d = os.path.join(self.home, "w", "logs"); os.makedirs(d); log = os.path.join(d, "qa-wrapper.jsonl")
        CO.build(["--user-data-dir=/secret/path", "--headless"], self.env(QA_WRAPPER_LOG=log))
        with self.assertRaises(SystemExit): CO.build(["--proxy-server=10.0.0.1:3128"], self.env(QA_WRAPPER_LOG=log))
        t = _get(log)
        self.assertIn("user-data-dir", t); self.assertNotIn("/secret/path", t); self.assertNotIn("10.0.0.1", t)
        self.assertEqual([json.loads(l)["ok"] for l in t.splitlines()], [True, False])
        r = ER.wrapper_switches(log); self.assertEqual((r["calls"], r["refused"]), (2, 1)); self.assertIn("headless", r["switches"])

def tgz(members):
    """members: list of (name, bytes or None for a symlink, type)."""
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w") as t:
        for name, data, kind in members:
            ti = tarfile.TarInfo(name)
            if kind == "sym": ti.type = tarfile.SYMTYPE; ti.linkname = "/etc/passwd"; t.addfile(ti)
            elif kind == "dir": ti.type = tarfile.DIRTYPE; t.addfile(ti)
            else: ti.size = len(data); t.addfile(ti, io.BytesIO(data))
    return gzip.compress(raw.getvalue())

class FakeResp:
    def __init__(self, status, body=b"", loc=None): self.status, self.body, self.loc = status, io.BytesIO(body), loc
    def getheader(self, k): return self.loc if k == "Location" else None
    def read(self, n): return self.body.read(n)
    def close(self): pass

class NpmMembers(unittest.TestCase):
    HOSTS = [{"host": "registry.npmjs.org", "path_prefix": "/firebase/-/"}]
    URL = "https://registry.npmjs.org/firebase/-/firebase-10.12.2.tgz"
    def entry(self, blob, mem=None):
        mem = mem or [{"name": "package/firebase-%s-compat.js" % n, "serve": "/firebasejs/10.12.2/firebase-%s-compat.js" % n,
                       "sha256": hashlib.sha256(b"// %s\n" % n.encode()).hexdigest(), "size": len(b"// %s\n" % n.encode())} for n in ("app", "database", "auth")]
        return {"name": "firebase-sdk-compat", "kind": "npm-members", "url": self.URL, "dest": ".cache/darts-sdk/firebase-10.12.2",
                "sha256": hashlib.sha256(blob).hexdigest(), "size": len(blob), "members": mem,
                "integrity": "sha512-" + base64.b64encode(hashlib.sha512(blob).digest()).decode(), "provenance": {"type": "npm-integrity", "package": "firebase@10.12.2"}}
    def good_members(self): return [("package/firebase-%s-compat.js" % n, b"// %s\n" % n.encode(), "reg") for n in ("app", "database", "auth")]
    def install(self, blob, e=None, resp=None):
        home = tempfile.mkdtemp(); self.addCleanup(__import__("shutil").rmtree, home)
        e = e or self.entry(blob)
        F.install([e], self.HOSTS, home=home, requester=lambda url: resp or FakeResp(200, blob))
        return home, e
    def test_ok_with_unrelated_members_ignored(self):
        blob = tgz([("package/package.json", b"{}", "reg"), ("package/dist", None, "dir"), ("package/evil-link", None, "sym")] + self.good_members()
                   + [("../../escape.js", b"x", "reg")])
        home, e = self.install(blob)
        d = os.path.join(home, e["dest"])
        self.assertEqual(sorted(os.listdir(d)), ["INSTALLATION_COMPLETE", "firebase-app-compat.js", "firebase-auth-compat.js", "firebase-database-compat.js"])
        self.assertEqual(oct(os.stat(os.path.join(d, "firebase-app-compat.js")).st_mode & 0o777), "0o444")
    def bad(self, blob, e=None, resp=None):
        with self.assertRaises(F.Bad): self.install(blob, e, resp)
    def test_duplicate_target(self): self.bad(tgz(self.good_members() + [self.good_members()[0]]))
    def test_target_is_symlink(self): self.bad(tgz([("package/firebase-app-compat.js", None, "sym")] + self.good_members()[1:]))
    def test_target_not_plain_regtype(self):
        for t in (tarfile.AREGTYPE, tarfile.CONTTYPE, tarfile.GNUTYPE_SPARSE):
            raw = io.BytesIO()
            with tarfile.open(fileobj=raw, mode="w", format=tarfile.GNU_FORMAT) as tf:
                for name, data, _ in self.good_members():
                    ti = tarfile.TarInfo(name); ti.size = len(data)
                    if name.endswith("app-compat.js"): ti.type = t
                    tf.addfile(ti, io.BytesIO(data))
            self.bad(gzip.compress(raw.getvalue()))
    def test_download_deadline(self):
        blob = tgz(self.good_members())
        class Slow(FakeResp):
            def read(s, n): time.sleep(0.3); return s.body.read(64)
        old = F.NPM_DEADLINE; F.NPM_DEADLINE = 0.5
        try: self.bad(blob, resp=Slow(200, blob))
        finally: F.NPM_DEADLINE = old
    def test_download_deadline_after_last_read(self):
        blob = tgz(self.good_members())
        class LateEof(FakeResp):
            def read(s, n):
                b = s.body.read(n)
                if not b: time.sleep(0.8)                                  # the final EOF arrives after the deadline
                return b
        old = F.NPM_DEADLINE; F.NPM_DEADLINE = 0.5
        try: self.bad(blob, resp=LateEof(200, blob))
        finally: F.NPM_DEADLINE = old
    def test_genuine_wall_clock_deadline_real_socket(self):
        """Round 4: a server trickling bytes faster than the 0.2 s socket timeout can't stretch the request past the
        deadline: the interval timer interrupts the blocking read itself."""
        import http.client
        lsock = socket.socket(); lsock.bind(("127.0.0.1", 0)); lsock.listen(1); port = lsock.getsockname()[1]
        stop = threading.Event()
        def trickle():
            c, _ = lsock.accept()
            c.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: 100000\r\n\r\n")
            while not stop.is_set():
                try: c.sendall(b"x" * 5)
                except OSError: break
                time.sleep(0.12)
            c.close()
        th = threading.Thread(target=trickle, daemon=True); th.start()
        def requester(url):                                                    # the production request path, over plain loopback
            return F._open(http.client.HTTPConnection("127.0.0.1", port, timeout=0.2), "/firebase/-/x.tgz")
        old = F.NPM_DEADLINE; F.NPM_DEADLINE = 0.6
        t0 = time.monotonic()
        try:
            with self.assertRaises(F.Bad): F.download_once(self.URL, self.HOSTS, requester, stage_dir=tempfile.mkdtemp())
        finally: F.NPM_DEADLINE = old; stop.set(); lsock.close()
        self.assertLess(time.monotonic() - t0, 1.2)
        self.assertEqual(signal.getitimer(signal.ITIMER_REAL), (0.0, 0.0))     # timer cleared, handler restored
    def test_deadline_during_response_head_closes_the_socket(self):
        """Round 7: the deadline fires while the server has not even sent the status line; the connection is closed."""
        import http.client, gc, warnings
        lsock = socket.socket(); lsock.bind(("127.0.0.1", 0)); lsock.listen(1); port = lsock.getsockname()[1]
        held = []
        th = threading.Thread(target=lambda: held.append(lsock.accept()[0]), daemon=True); th.start()
        conns = []
        def requester(url):
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=5); conns.append(c); return F._open(c, "/firebase/-/x.tgz")
        old = F.NPM_DEADLINE; F.NPM_DEADLINE = 0.4
        try:
            with warnings.catch_warnings(record=True) as w:
                warnings.simplefilter("always", ResourceWarning)
                with self.assertRaises(F.Bad): F.download_once(self.URL, self.HOSTS, requester, stage_dir=tempfile.mkdtemp())
                gc.collect()
            self.assertEqual([x for x in w if issubclass(x.category, ResourceWarning)], [])
            self.assertIsNone(conns[0].sock)                                  # closed by _open, not left to the GC
        finally:
            F.NPM_DEADLINE = old; lsock.close()
            for c in held: c.close()
    def test_existing_timer_refused_not_overwritten(self):
        blob = tgz(self.good_members())
        signal.setitimer(signal.ITIMER_REAL, 30.0)
        try:
            with self.assertRaises(F.Bad): F.download_once(self.URL, self.HOSTS, lambda url: FakeResp(200, blob), stage_dir=tempfile.mkdtemp())
            left = signal.getitimer(signal.ITIMER_REAL)[0]
        finally: signal.setitimer(signal.ITIMER_REAL, 0)
        self.assertGreater(left, 25.0)                                       # the existing timer is untouched
    def test_deadline_mid_stream_leaves_no_temp_file(self):
        blob = tgz(self.good_members())
        class Slow(FakeResp):
            def read(s, n): time.sleep(0.2); return s.body.read(32)
        d = tempfile.mkdtemp(); old = F.NPM_DEADLINE; F.NPM_DEADLINE = 0.5
        try:
            with self.assertRaises(F.Bad): F.download_once(self.URL, self.HOSTS, lambda url: Slow(200, blob), stage_dir=d)
        finally: F.NPM_DEADLINE = old
        self.assertEqual(os.listdir(d), [])
    def test_target_changed(self): self.bad(tgz([("package/firebase-app-compat.js", b"// evil\n", "reg")] + self.good_members()[1:]))
    def test_target_missing(self): self.bad(tgz(self.good_members()[1:]))
    def test_integrity_mismatch(self):
        blob = tgz(self.good_members()); e = self.entry(blob); e["integrity"] = "sha512-" + base64.b64encode(b"\0" * 64).decode()
        self.bad(blob, e)
    def test_sha256_mismatch(self):
        blob = tgz(self.good_members()); e = self.entry(blob); e["sha256"] = "0" * 64; self.bad(blob, e)
    def test_redirect_refused(self):
        blob = tgz(self.good_members()); self.bad(blob, resp=FakeResp(302, b"", self.URL))
    def test_decompression_cap(self):
        old = F.NPM_MAX_UNPACKED; F.NPM_MAX_UNPACKED = 64 * 1024
        try: self.bad(tgz([("package/big.bin", b"\0" * (512 * 1024), "reg")] + self.good_members()))
        finally: F.NPM_MAX_UNPACKED = old
    def test_entry_shape(self):
        blob = tgz(self.good_members())
        for mut in (lambda e: e.pop("integrity"), lambda e: e.update(integrity="sha256-x"), lambda e: e["provenance"].update(type="none"),
                    lambda e: e["members"].append(dict(e["members"][0])), lambda e: e["members"][0].update(serve="/other/x.js"),
                    lambda e: e.update(dest=".cache/elsewhere"), lambda e: e.update(url="https://example.com/firebase/-/x.tgz")):
            e = self.entry(blob); mut(e); self.bad(blob, e)

class PreviousRules(unittest.TestCase):
    def setUp(self):
        self.c = tempfile.mkdtemp(); self.addCleanup(__import__("shutil").rmtree, self.c)
        os.makedirs(os.path.join(self.c, "rules", "previous"))
    def put(self, n, data): _put(os.path.join(self.c, "rules", "previous", n), "w", data)
    def test_ok_and_absent(self):
        self.put("production.observed.json", '{"rules": {}}')
        self.assertEqual(ER._qa_previous(self.c, "production.observed.json"), "rules/previous/production.observed.json")
        self.assertIsNone(ER._qa_previous(self.c, "staging.observed.json"))
    def stop(self, n="production.observed.json"):
        with self.assertRaises(ER.Stop): ER._qa_previous(self.c, n)
    def test_not_json_or_not_object(self):
        self.put("production.observed.json", "nope"); self.stop()
        self.put("production.observed.json", "[1]"); self.stop()
    def test_too_large(self): self.put("production.observed.json", '{"a": "%s"}' % ("x" * (ER.QA_PREV_MAX + 1))); self.stop()
    def test_grows_after_lstat(self):
        self.put("production.observed.json", "{}")
        real = ER.os.lstat; p = os.path.join(self.c, "rules", "previous", "production.observed.json")
        def lying(path, *a, **k):
            st = real(path, *a, **k)
            if path == p: self.put("production.observed.json", '{"a": "%s"}' % ("x" * (ER.QA_PREV_MAX + 10)))
            return st
        ER.os.lstat = lying
        try: self.stop()                                                    # the length actually read is checked too
        finally: ER.os.lstat = real
    def test_fifo(self):
        os.mkfifo(os.path.join(self.c, "rules", "previous", "production.observed.json")); self.stop()
    def test_symlinked_file(self):
        self.put("x.json", "{}"); os.symlink(os.path.join(self.c, "rules", "previous", "x.json"), os.path.join(self.c, "rules", "previous", "production.observed.json"))
        self.stop()
    def test_symlinked_parent(self):
        d = os.path.join(self.c, "rules", "previous"); os.rename(d, d + "2"); os.symlink(d + "2", d)
        _put(os.path.join(d + "2", "production.observed.json"), "w", "{}"); self.stop()
    def test_directory_in_place_of_file(self):
        os.makedirs(os.path.join(self.c, "rules", "previous", "production.observed.json")); self.stop()
    def test_only_two_names(self):
        self.assertEqual(ER.QA_RULES_PREVIOUS, ("production.observed.json", "staging.observed.json"))

class Axe(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.mkdtemp(); self.addCleanup(__import__("shutil").rmtree, self.t)
        self.ax = os.path.join(self.t, "node_modules", "axe-core"); os.makedirs(self.ax)
        _put(os.path.join(self.ax, "axe.min.js"), "w", "/*axe*/")
    def ver(self, v): _put(os.path.join(self.ax, "package.json"), "w", json.dumps({"version": v}))
    def test_ok(self):
        self.ver("4.11.0"); p, h = ER.axe_check(self.t)
        self.assertEqual(h, hashlib.sha256(b"/*axe*/").hexdigest())
    def test_wrong_version(self):
        self.ver("4.10.0")
        with self.assertRaises(ER.Stop): ER.axe_check(self.t)
    def test_symlinked_package(self):
        self.ver("4.11.0"); os.rename(self.ax, self.ax + "2"); os.symlink(self.ax + "2", self.ax)
        with self.assertRaises(ER.Stop): ER.axe_check(self.t)
    def test_symlinked_tests_dir_or_node_modules(self):
        self.ver("4.11.0"); ln = self.t + "-link"; os.symlink(self.t, ln)
        with self.assertRaises(ER.Stop): ER.axe_check(ln)
        nm = os.path.join(self.t, "node_modules"); os.rename(nm, nm + "2"); os.symlink(nm + "2", nm)
        with self.assertRaises(ER.Stop): ER.axe_check(self.t)
    def test_package_json_not_regular_or_too_big(self):
        os.mkfifo(os.path.join(self.ax, "package.json"))
        with self.assertRaises(ER.Stop): ER.axe_check(self.t)
        os.unlink(os.path.join(self.ax, "package.json")); _put(os.path.join(self.ax, "package.json"), "w", " " * 70000 + "{}")
        with self.assertRaises(ER.Stop): ER.axe_check(self.t)

class ReviewerHygiene(unittest.TestCase):
    def test_names(self):
        for ok in ("qa-tests/smoke_pass.py", "qa-tests/helper_check_selftest.py", "qa-tests/fixtures/data.json"):
            self.assertTrue(QR.REVIEWER_FILE.match(ok), ok)
        for bad in ("qa-tests/__pycache__/helper_check.cpython-313.pyc", "qa-tests/x.pyc", "qa-tests/run.sh", "qa-tests/.hidden.py",
                    "qa-tests/A.py", "qa-tests/x.py.bak", "qa-tests/../x.py"):
            self.assertFalse(QR.REVIEWER_FILE.match(bad), bad)

class RecordSchema(unittest.TestCase):
    FACTS = {"pins": {"/firebasejs/10.12.2/firebase-%s-compat.js" % n: "a" * 64 for n in ("app", "database", "auth")},
             "axe_sha256": "b" * 64, "python": "3.12.3", "venv_python": "python3.12", "key_files_removed": True,
             "chrome_sha256": "c" * 64, "previous_rules": ["production.observed.json", "staging.observed.json"]}
    def test_facts(self):
        QP.check_sdk(json.loads(json.dumps(self.FACTS)))
        for mut in (lambda d: d.update(key_files_removed=False), lambda d: d["pins"].pop(next(iter(d["pins"]))), lambda d: d.update(python="3.12"),
                    lambda d: d.update(venv_python="node"), lambda d: d.update(extra=1), lambda d: d["pins"].update({"/x.js": "a" * 64}),
                    lambda d: d.update(chrome_sha256="x"), lambda d: d.update(previous_rules=["other.json"]),
                    lambda d: d.update(previous_rules=["staging.observed.json"] * 2)):
            d = json.loads(json.dumps(self.FACTS)); mut(d)
            with self.assertRaises(QP.Reject): QP.check_sdk(d)
    def test_end(self):
        good = {"counts": {k: 0 for k in QP.SDK_REASONS}, "workers_alive": 0, "launcher": {"calls": 2, "refused": 0, "switches": ["headless"]}}
        QP.check_sdk_end(good)
        for mut in (lambda d: d["counts"].pop("host"), lambda d: d["counts"].update(host=-1), lambda d: d["launcher"].update(refused=3),
                    lambda d: d["launcher"]["switches"].append("--proxy=1.2.3.4"), lambda d: d.update(x=1), lambda d: d.pop("workers_alive"),
                    lambda d: d.update(workers_alive=-1)):
            d = json.loads(json.dumps(good)); mut(d)
            with self.assertRaises(QP.Reject): QP.check_sdk_end(d)

if __name__ == "__main__":
    unittest.main(verbosity=2)
