"""Revision 20: fail-closed user-managed key counts on every service account (STG, SEC, LIVE)."""
import contextlib, io, os, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "inspect"), os.path.join(HERE, "..", "setup"), HERE]
os.environ.setdefault("DARTS_INFRA_DIR", tempfile.mkdtemp())
import sa_key_counts as K, darts_infra as D
from fake_gcloud import FakeCloud
STG, SEC, LIVE = "darts-scorer-staging", "darts-scorer-security", "darts-scorer-c9db4"

def sa(f, pid, email, keys=()):
    f.p[pid]["sas"][email] = {"description": "", "disabled": False, "keys": list(keys), "iam": {"bindings": []}}

def run(f): return K.count(D.Gcloud(f))

class KeyCounts(unittest.TestCase):
    def cloud(self):
        f = FakeCloud()
        sa(f, LIVE, "firebase-adminsdk-ab12c@%s.iam.gserviceaccount.com" % LIVE)
        sa(f, LIVE, "%s@appspot.gserviceaccount.com" % LIVE)
        sa(f, LIVE, "1060133831533-compute@developer.gserviceaccount.com")
        sa(f, SEC, "mailer-helper@%s.iam.gserviceaccount.com" % SEC)
        return f
    def test_all_zero_is_complete(self):
        out, code = run(self.cloud()); self.assertEqual(code, 0, out)
        self.assertIn("LIVE: 3 service accounts, user-managed keys: 0", out); self.assertIn("RESULT: complete, no user-managed keys", out)
    def test_keys_are_reported_by_label_only(self):
        f = self.cloud(); f.p[SEC]["sas"]["mailer-helper@%s.iam.gserviceaccount.com" % SEC]["keys"] = ["abcdef0123456789"]
        f.p[LIVE]["sas"]["%s@appspot.gserviceaccount.com" % LIVE]["keys"] = ["k1", "k2"]
        out, code = run(f); self.assertEqual(code, 1, out)
        self.assertIn("SEC: 2 service accounts, user-managed keys: 1", out); self.assertIn("LIVE: 3 service accounts, user-managed keys: 2", out)
        self.assertIn("other account #1: 1 key(s)", out); self.assertIn("App Engine default: 2 key(s)", out)
        for bad in ("abcdef0123456789", "mailer-helper", "1060133831533-compute", "@"): self.assertNotIn(bad, out)
    def test_unreadable_account_list_is_unknown_not_zero(self):
        f = self.cloud(); f.faults = [("iam service-accounts list --project " + LIVE, (1, "", "ERROR: PERMISSION_DENIED"))]
        out, code = run(f); self.assertEqual(code, 2, out)
        self.assertIn("LIVE: UNVERIFIED - service-account list not readable", out); self.assertIn("keys UNKNOWN", out)
        self.assertNotIn("LIVE: 0", out); self.assertIn("INCOMPLETE", out)
    def test_one_unreadable_key_list_makes_the_project_unknown(self):
        f = self.cloud(); e = "1060133831533-compute@developer.gserviceaccount.com"
        f.faults = [("keys list --iam-account " + e, (1, "", "ERROR: PERMISSION_DENIED"))]
        out, code = run(f); self.assertEqual(code, 2, out)
        self.assertIn("LIVE: UNVERIFIED - 1 of 3 accounts' key lists not readable (Compute Engine default)", out)
        self.assertNotIn("LIVE: 3 service accounts, user-managed keys: 0", out)
    def test_malformed_output_is_unverified(self):
        f = self.cloud(); orig = f.__class__.__call__
        def call(self_, args):
            if args[:3] == ["iam", "service-accounts", "list"] and STG in args: return (0, '{"not": "a list"}', "")
            return orig(self_, args)
        f.__class__ = type("F", (FakeCloud,), {"__call__": call})
        out, code = run(f); self.assertEqual(code, 2); self.assertIn("STG: UNVERIFIED", out)
    def test_help(self):
        o = io.StringIO()
        with contextlib.redirect_stdout(o), self.assertRaises(SystemExit) as cm: K.main(["--help"])
        self.assertEqual(cm.exception.code, 0); self.assertIn("READ-ONLY", o.getvalue())

if __name__ == "__main__":
    unittest.main()
