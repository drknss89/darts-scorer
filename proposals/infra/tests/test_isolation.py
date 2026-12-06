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
        self.keys = {(SI.STG, "users"): ["stgUid1", "stgUid2"], (SI.STG, "games"): ["ABCD"], (SI.STG, "cams"): [],
                     (SI.PROD, "users"): ["prodUid1", "prodUid2"], (SI.PROD, "games"): ["WXYZ", "QRST"], (SI.PROD, "cams"): ["QRST"]}
        self.fail = set()
    def project_created(self, pid):
        if "created" in self.fail: raise SI.Unverified("denied")
        return CREATED
    def auth_users(self, pid):
        if ("auth", pid) in self.fail: raise SI.Unverified("HTTP 403")
        return self.users[pid]
    def shallow_keys(self, pid, path):
        if (pid, path) in self.fail: raise SI.Unverified("exit 1")
        return self.keys[(pid, path)]

def go(fake, own=()):
    res = SI.run(fake, own); return res, SI.report(res)

class Isolation(unittest.TestCase):
    def test_clean_staging_with_owner_email_excluded(self):
        res, out = go(Fake(), ["Owner@Example.com"]); self.assertEqual(res["exit"], 0, out)
        res, out = go(Fake()); self.assertEqual(res["exit"], 3, "owner e-mail in both projects needs review unless excluded")
    def test_imported_auth_ids(self):
        f = Fake(); f.users[SI.STG].append({"localId": "prodUid1", "email": "player@example.com", "createdAt": ms("2026-10-01T10:00:00Z")})
        res, out = go(f, ["owner@example.com"]); self.assertEqual(res["exit"], 1)
        self.assertEqual(res["evidence"]["E1 staging Auth ids equal to production Auth ids"], 1)
        self.assertEqual(res["evidence"]["E2 staging accounts created before the staging project"], 1)
    def test_copied_user_data(self):
        f = Fake(); f.keys[(SI.STG, "users")].append("prodUid2")
        res, out = go(f, ["owner@example.com"]); self.assertEqual(res["exit"], 1)
        self.assertEqual(res["evidence"]["E3 staging /users keys equal to production Auth ids"], 1)
    def test_production_database_is_never_read(self):
        f = Fake(); calls = []
        orig = f.shallow_keys
        f.shallow_keys = lambda pid, path: (calls.append(pid), orig(pid, path))[1]
        res, out = go(f, ["owner@example.com"]); self.assertEqual(res["exit"], 0, out)
        self.assertEqual(set(calls), {SI.STG}, "only staging database keys are read")
    def test_any_failed_read_is_unverified_never_pass(self):
        for fail in ({("auth", SI.PROD)}, {(SI.STG, "users")}, {"created"}, {("auth", SI.STG)}):
            f = Fake(); f.fail = fail; res, out = go(f, ["owner@example.com"])
            self.assertEqual(res["exit"], 2, fail); self.assertIn("UNVERIFIED", out)
    def test_report_contains_no_identifiers(self):
        f = Fake(); f.users[SI.STG].append({"localId": "prodUid1", "email": "player@example.com", "createdAt": "1"})
        res, out = go(f, ["owner@example.com"])
        for secret in ("stgUid1", "prodUid1", "player@example.com", "owner@example.com", "ryan+stg1", "ABCD", "WXYZ", "QRST"):
            self.assertNotIn(secret, out)
    def test_never_writes(self):
        import inspect as I
        src = I.getsource(SI)
        for bad in ("database:set", "database:update", "database:push", "database:remove", "auth:export", "auth:import", " open(", "PUT", "POST", "DELETE"):
            self.assertNotIn(bad, src, bad)

if __name__ == "__main__":
    unittest.main(verbosity=1)
