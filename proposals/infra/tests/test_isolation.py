"""Tests for inspect/staging_isolation.py with a fake reader (no cloud, no Firebase, no network)."""
import contextlib, io, json, os, sys, unittest
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "inspect"))
import staging_isolation as SI

CREATED = "2026-12-02T12:00:00.000Z"
def ms(iso): return str(int(SI.ts(iso) * 1000))

class Fake:
    def __init__(self):
        self.users = {SI.STG: [{"localId": "stgUid1", "email": "ryan+stg1@example.com", "createdAt": ms("2026-12-03T10:00:00Z")},
                               {"localId": "stgUid2", "email": "owner@example.com", "createdAt": ms("2026-12-03T11:00:00Z")}],
                      SI.PROD: [{"localId": "prodUid1", "email": "player@example.com", "createdAt": ms("2026-10-01T10:00:00Z")},
                                {"localId": "prodUid2", "email": "owner@example.com", "createdAt": ms("2026-10-02T10:00:00Z")}]}
        self.keys = {"users": ["stgUid1", "stgUid2"], "games": ["ABCD"], "cams": []}
        self.fail = set(); self.calls = []
    def project_created(self, pid):
        self.calls.append(("created", pid))
        if "created" in self.fail: raise SI.Unverified("denied")
        return CREATED
    def auth_users(self, pid):
        self.calls.append(("auth", pid))
        if ("auth", pid) in self.fail: raise SI.Unverified("HTTP 403")
        return self.users[pid]
    def staging_shallow_keys(self, path):
        self.calls.append(("keys", path))
        if path in self.fail: raise SI.Unverified("exit 1")
        return self.keys[path]

def go(fake, compare=False, own=()):
    res = SI.run(fake, compare, own); return res, SI.report(res)

class Isolation(unittest.TestCase):
    def test_default_mode_never_reads_production(self):
        f = Fake(); res, out = go(f); self.assertEqual(res["exit"], 0, out)
        self.assertFalse([c for c in f.calls if SI.PROD in c], "production is not read by default")
        self.assertIn("NOT proof of isolation", out); self.assertIn("staging only", out)
    def test_cli_default_and_unconfirmed_comparison(self):
        f = Fake(); o = io.StringIO()
        with contextlib.redirect_stdout(o): code = SI.main([], reader=f, interactive=False)
        self.assertEqual(code, 0); self.assertFalse([c for c in f.calls if SI.PROD in c])
        f = Fake(); o = io.StringIO()
        import builtins; orig = builtins.input; builtins.input = lambda *a: "yes"
        try:
            old = sys.stdin.isatty; sys.stdin.isatty = lambda: True
            with contextlib.redirect_stdout(o): code = SI.main(["--compare-production"], reader=f)
        finally: builtins.input = orig; sys.stdin.isatty = old
        self.assertEqual(code, 2); self.assertEqual(f.calls, [], "nothing is read without the exact typed confirmation")
    def test_comparison_with_owner_email_excluded(self):
        res, out = go(Fake(), True, ["Owner@Example.com"]); self.assertEqual(res["exit"], 0, out)
        res, out = go(Fake(), True); self.assertEqual(res["exit"], 1, "owner e-mail in both projects is an indicator unless excluded")
        self.assertIn("investigate", out); self.assertIn("not proof", out)
    def test_indicators_not_proof(self):
        f = Fake(); f.users[SI.STG].append({"localId": "prodUid1", "email": "player@example.com", "createdAt": ms("2026-10-01T10:00:00Z")})
        res, out = go(f, True, ["owner@example.com"]); self.assertEqual(res["exit"], 1)
        self.assertEqual(res["indicators"]["I-C staging Auth ids equal to production Auth ids"], 1)
        self.assertEqual(res["indicators"]["I-A staging accounts created before the staging project"], 1)
        self.assertNotIn("EVIDENCE", out); self.assertNotIn("PROOF", out.upper().replace("NOT PROOF", ""))
        f = Fake(); f.keys["users"].append("prodUid2")
        res, out = go(f, True, ["owner@example.com"]); self.assertEqual(res["indicators"]["I-D staging /users keys equal to production Auth ids"], 1)
        f = Fake(); f.keys["users"].append("orphan")
        res, out = go(f); self.assertEqual(res["exit"], 1); self.assertEqual(res["indicators"]["I-B staging /users keys without a staging account"], 1)
    def test_any_failed_read_is_unverified_never_pass(self):
        for compare, fail in ((False, {("auth", SI.STG)}), (False, {"users"}), (False, {"created"}), (True, {("auth", SI.PROD)})):
            f = Fake(); f.fail = fail; res, out = go(f, compare, ["owner@example.com"])
            self.assertEqual(res["exit"], 2, fail); self.assertIn("not a pass", out)
    def test_report_contains_no_identifiers(self):
        f = Fake(); f.users[SI.STG].append({"localId": "prodUid1", "email": "player@example.com", "createdAt": "1"})
        res, out = go(f, True, ["owner@example.com"])
        for secret in ("stgUid1", "prodUid1", "player@example.com", "owner@example.com", "ryan+stg1", "ABCD"):
            self.assertNotIn(secret, out)
    def test_source_has_no_write_or_production_database_access(self):
        import inspect as I
        src = I.getsource(SI)
        for bad in ("database:set", "database:update", "database:push", "database:remove", "auth:export", "auth:import", " open(",
                    "method=\"POST\"", "DELETE", "c9db4-default-rtdb"):
            self.assertNotIn(bad, src, bad)

class Revision16(unittest.TestCase):
    """O5 exit 2: classified, masked failure reasons; --diagnose; failed reads never become empty data."""
    def fake_run(self, code, out="", err=""):
        import subprocess as sp
        orig = sp.run
        def run(cmd, **kw):
            if isinstance(code, Exception): raise code
            return sp.CompletedProcess(cmd, code, out, err)
        SI.subprocess.run = run
        self.addCleanup(setattr, SI.subprocess, "run", orig)
    def test_cli_failure_is_classified_and_masked(self):
        self.fake_run(2, "", "i  database: reading\nError: Failed to authenticate, have you run firebase login? (owner.person@gmail.com ya29.a0AfB_secretTOKENvalue1234567890abcdef https://x.firebaseio.com/users.json?access_token=zz)")
        with self.assertRaises(SI.Unverified) as cm: SI.sh(["firebase", "database:get", "/users", "--shallow"])
        m = str(cm.exception); self.assertIn("exit 2, CLI_AUTH:", m)
        for bad in ("owner.person", "ya29", "access_token=zz"): self.assertNotIn(bad, m)
        self.assertIn("<email>", m); self.assertIn("users.json?<query>", m)
        for err, cls in (("Error: HTTP Error: 401, Unauthorized request", "PERMISSION"), ("Error: HTTP Error: 404, Not Found", "NOT_FOUND"),
                         ("error: unknown option '--shallow'", "CLI_USAGE"), ("Error: getaddrinfo ENOTFOUND", "NETWORK"), ("Error: boom", "OTHER")):
            self.assertEqual(SI.classify(err), cls, err)
    def test_missing_cli_and_timeout_are_unverified_not_a_crash(self):
        self.fake_run(FileNotFoundError("firebase"))
        with self.assertRaises(SI.Unverified) as cm: SI.sh(["firebase", "database:get", "/users"])
        self.assertIn("CLI_MISSING", str(cm.exception))
        import subprocess as sp
        self.fake_run(sp.TimeoutExpired("firebase", 300))
        with self.assertRaises(SI.Unverified) as cm: SI.sh(["firebase", "database:get", "/users"])
        self.assertIn("TIMEOUT", str(cm.exception))
    def test_failed_reads_are_never_empty_data(self):
        f = Fake(); f.fail = {"users", "games", "cams"}
        res, out = go(f); self.assertEqual(res["exit"], 2); self.assertIn("UNVERIFIED", out)
        self.assertNotIn("staging /users keys", "".join(res["counts"])); self.assertIsNone(res["indicators"]["I-B staging /users keys without a staging account"])
        f = Fake(); f.keys["users"] = []; res, out = go(f); self.assertEqual(res["counts"]["staging /users keys"], 0)   # a SUCCESSFUL empty read
    def diag(self, cli_auth=True, cli_read=0, inst_state="ACTIVE", rest=200, login_out="Logged in as owner.person@gmail.com"):
        db = '{"users": {"uidSecretA": true}, "games": {"ABCD": true}, "cams": true, "secretTopKey": true}'
        def run_cmd(cmd):
            if cmd[:2] == ["firebase", "--version"]: return 0, "15.1.0\n", ""
            if cmd[:2] == ["firebase", "login:list"]: return (0, login_out, "") if cli_auth else (0, "No authorized accounts, run firebase login", "")
            if cmd[:3] == ["gcloud", "config", "get-value"]: return 0, "owner.person@gmail.com\n", ""
            if cmd[:3] == ["gcloud", "auth", "print-access-token"]: return 0, "ya29.SECRETtoken\n", ""
            if cmd[:2] == ["firebase", "database:get"]:
                return (0, '{"users": true, "games": true, "cams": true, "secretTopKey": true}', "") if cli_read == 0 else \
                       (2, "", "Error: Failed to authenticate, have you run firebase login?")
            return 1, "", "unexpected"
        def http(url, headers):
            self.assertNotIn("ya29", url, "token only in a header")
            if "firebasedatabase.googleapis.com" in url:
                return 200, json.dumps({"instances": [{"name": "projects/743665199590/locations/us-central1/instances/" + SI.STG_INSTANCE,
                                                       "type": "DEFAULT_DATABASE", "state": inst_state,
                                                       "databaseUrl": "https://%s.firebaseio.com" % SI.STG_INSTANCE}]})
            self.assertIn(SI.STG_INSTANCE, url); self.assertNotIn("c9db4", url)
            return (200, '{"users": true, "games": true, "cams": true, "secretTopKey": true}') if rest == 200 else (rest, '{"error": "Unauthorized request."}')
        return SI.diagnose(run_cmd, http)
    def test_diagnose_reports_cause_without_data(self):
        out, code = self.diag(cli_auth=False, cli_read=2); self.assertEqual(code, 2, out)
        self.assertIn("FAIL Firebase CLI login", out); self.assertIn("CLI_AUTH", out)
        self.assertIn("OK   REST shallow read of / (gcloud token)", out); self.assertIn("4 top-level keys; users=yes games=yes cams=yes", out)
        self.assertIn("instance %s: type DEFAULT_DATABASE, state ACTIVE, location us-central1" % SI.STG_INSTANCE, out)
        for bad in ("secretTopKey", "uidSecretA", "ABCD", "owner.person", "ya29", "SECRET"): self.assertNotIn(bad, out)
    def test_diagnose_all_ok_and_failures(self):
        out, code = self.diag(); self.assertEqual(code, 0, out); self.assertIn("1 account(s) logged in", out)
        out, code = self.diag(inst_state="INACTIVE"); self.assertEqual(code, 2); self.assertIn("not found or not ACTIVE", out)
        out, code = self.diag(rest=401); self.assertEqual(code, 2); self.assertIn("HTTP 401: PERMISSION", out)
    def test_diagnose_is_staging_only(self):
        o, e = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(o), contextlib.redirect_stderr(e), self.assertRaises(SystemExit) as cm:
            SI.main(["--diagnose", "--compare-production"], reader=Fake(), interactive=False)
        self.assertEqual(cm.exception.code, 2)

if __name__ == "__main__":
    unittest.main(verbosity=1)
