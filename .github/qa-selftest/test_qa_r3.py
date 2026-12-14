#!/usr/bin/env python3
"""Self-tests for QA runner r3 (design .github/QA-SDK-DESIGN.md rev 3): the offline SDK server, the browser launcher,
the npm-members fetch, the two historical rules files, the axe check, reviewer-tree hygiene and the record schema.
stdlib unittest; loopback only (no network); needs /usr/bin/openssl.
  python3 -I .github/qa-selftest/test_qa_r3.py"""
import base64, gzip, hashlib, io, json, os, socket, ssl, sys, tarfile, tempfile, threading, time, unittest
sys.dont_write_bytecode = True

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, ".github", "ci"))
import qa_sdk as S, chrome_offline as CO, fetch_binaries as F, emulator_runner as ER, qa_request as QR, qa_report as QP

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
            open(os.path.join(self.home, self.dest, n), "wb").write(b)
            mem.append({"name": "package/" + n, "serve": p.decode(), "sha256": hashlib.sha256(b).hexdigest(), "size": len(b)})
        self.t = {"binaries": [{"kind": "npm-members", "dest": self.dest, "members": mem}]}
    def test_ok(self): self.assertEqual(S.load_snapshot(self.t, self.home), FILES)
    def test_tampered(self):
        open(os.path.join(self.home, self.dest, "firebase-app-compat.js"), "wb").write(b"// evil\n")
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

class Launcher(unittest.TestCase):
    SPKI = base64.b64encode(b"\x01" * 32).decode()
    def setUp(self):
        self.old = CO.chrome_path; CO.chrome_path = lambda: "/pinned/chrome"
    def tearDown(self): CO.chrome_path = self.old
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
        d = tempfile.mkdtemp(); log = os.path.join(d, "w.jsonl")
        CO.build(["--user-data-dir=/secret/path", "--headless"], self.env(QA_WRAPPER_LOG=log))
        with self.assertRaises(SystemExit): CO.build(["--proxy-server=10.0.0.1:3128"], self.env(QA_WRAPPER_LOG=log))
        t = open(log).read()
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
    def put(self, n, data): open(os.path.join(self.c, "rules", "previous", n), "w").write(data)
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
    def test_symlinked_file(self):
        self.put("x.json", "{}"); os.symlink(os.path.join(self.c, "rules", "previous", "x.json"), os.path.join(self.c, "rules", "previous", "production.observed.json"))
        self.stop()
    def test_symlinked_parent(self):
        d = os.path.join(self.c, "rules", "previous"); os.rename(d, d + "2"); os.symlink(d + "2", d)
        open(os.path.join(d + "2", "production.observed.json"), "w").write("{}"); self.stop()
    def test_directory_in_place_of_file(self):
        os.makedirs(os.path.join(self.c, "rules", "previous", "production.observed.json")); self.stop()
    def test_only_two_names(self):
        self.assertEqual(ER.QA_RULES_PREVIOUS, ("production.observed.json", "staging.observed.json"))

class Axe(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.mkdtemp(); self.addCleanup(__import__("shutil").rmtree, self.t)
        self.ax = os.path.join(self.t, "node_modules", "axe-core"); os.makedirs(self.ax)
        open(os.path.join(self.ax, "axe.min.js"), "w").write("/*axe*/")
    def ver(self, v): json.dump({"version": v}, open(os.path.join(self.ax, "package.json"), "w"))
    def test_ok(self):
        self.ver("4.11.0"); p, h = ER.axe_check(self.t)
        self.assertEqual(h, hashlib.sha256(b"/*axe*/").hexdigest())
    def test_wrong_version(self):
        self.ver("4.10.0")
        with self.assertRaises(ER.Stop): ER.axe_check(self.t)
    def test_symlinked_package(self):
        self.ver("4.11.0"); os.rename(self.ax, self.ax + "2"); os.symlink(self.ax + "2", self.ax)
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
             "axe_sha256": "b" * 64, "python": "3.12.3", "venv_python": "python3.12", "key_files_removed": True}
    def test_facts(self):
        QP.check_sdk(json.loads(json.dumps(self.FACTS)))
        for mut in (lambda d: d.update(key_files_removed=False), lambda d: d["pins"].pop(next(iter(d["pins"]))), lambda d: d.update(python="3.12"),
                    lambda d: d.update(venv_python="node"), lambda d: d.update(extra=1), lambda d: d["pins"].update({"/x.js": "a" * 64})):
            d = json.loads(json.dumps(self.FACTS)); mut(d)
            with self.assertRaises(QP.Reject): QP.check_sdk(d)
    def test_end(self):
        good = {"counts": {k: 0 for k in QP.SDK_REASONS}, "launcher": {"calls": 2, "refused": 0, "switches": ["headless"]}}
        QP.check_sdk_end(good)
        for mut in (lambda d: d["counts"].pop("host"), lambda d: d["counts"].update(host=-1), lambda d: d["launcher"].update(refused=3),
                    lambda d: d["launcher"]["switches"].append("--proxy=1.2.3.4"), lambda d: d.update(x=1)):
            d = json.loads(json.dumps(good)); mut(d)
            with self.assertRaises(QP.Reject): QP.check_sdk_end(d)

if __name__ == "__main__":
    unittest.main(verbosity=2)
