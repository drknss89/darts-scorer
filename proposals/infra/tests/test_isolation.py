"""Tests for inspect/staging_isolation.py with a fake reader (no cloud, no Firebase, no network)."""
import contextlib, io, os, sys, unittest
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

if __name__ == "__main__":
    unittest.main(verbosity=1)
