"""Tests for inspect/verify_findings.py (revision 10 proposal) against the in-memory fake gcloud."""
import contextlib, io, json, os, sys, tempfile, unittest
from datetime import datetime, timezone
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "inspect"), os.path.join(HERE, "..", "setup"), HERE]
os.environ.setdefault("DARTS_INFRA_DIR", tempfile.mkdtemp())
import verify_findings as VF, darts_infra as D
from test_review import observed_cloud, ADMINSDK
ME = "owner.person@gmail.com"
NOW = datetime(2026, 12, 7, tzinfo=timezone.utc)

def cloud():
    return observed_cloud()       # owner.person@gmail.com (ME) + second.person on LIVE; Admin SDK Token Creator in each project

class LogCloud:
    def __init__(self, f, logs): self.f, self.logs = f, logs
    def __call__(self, args):
        if args[0] == "logging": return self.logs.get(args[args.index("--project") + 1], (0, "[]", ""))
        return self.f(args)

def go(f, audit=False, me=ME, logs=None):
    return VF.run(D.Gcloud(LogCloud(f, logs or {}) if audit else f), me, audit, NOW)

class Verify(unittest.TestCase):
    def test_baseline_admin_sdk_is_eligible_but_never_accepted(self):
        out, code = go(cloud()); self.assertEqual(code, 0, out)
        self.assertEqual(out.count("data criteria MET; eligible for YOUR decision"), 8, out)   # 4 findings + 4 summary lines
        self.assertEqual(out.count("[OWNER]"), 3 + 3, out)   # console match per Admin SDK + 3 user items
        self.assertIn("U1 (you): you (gcloud account): YES", out); self.assertIn("U2: you (gcloud account): no", out); self.assertNotIn("example.org", out); self.assertNotIn(ME, out)
        self.assertNotIn("firebase-adminsdk-ab12c", out); self.assertIn("Nothing was accepted or changed", out)
        self.assertIn("NEW (not reported in revision 9)", out)   # fake ids differ from the real ones
    def test_extra_role_keys_foreign_and_cross_env_are_not_met(self):
        f = cloud(); e = ADMINSDK["darts-scorer-staging"]
        f.p["darts-scorer-staging"]["iam"]["bindings"].append({"role": "roles/editor", "members": ["serviceAccount:" + e]})
        f.p["darts-scorer-staging"]["sas"][e]["keys"] = ["abcdef123"]
        f.p["darts-scorer-staging"]["sas"][e]["iam"]["bindings"].append(
            {"role": "roles/iam.serviceAccountTokenCreator", "members": ["serviceAccount:x@darts-scorer-security.iam.gserviceaccount.com"]})
        f.p["darts-scorer-security"]["iam"]["bindings"].append({"role": "roles/viewer", "members": ["serviceAccount:" + e]})
        out, code = go(f)
        stg = out.split("Finding ")[[i for i, b in enumerate(out.split("Finding ")) if " STG (" in b.split("\n")[0]][0]]
        self.assertIn("extra: roles/editor", stg); self.assertIn("[OWNER] every key is accounted for", stg); self.assertIn("user-managed keys: 1 (ages in days: 17)", stg)
        self.assertIn("[NOT MET] nobody from another project", stg); self.assertIn("[NOT MET] it holds no role in another Darts project", stg)
        self.assertIn("NOT ELIGIBLE", stg); self.assertNotIn("abcdef", out)
    def test_wrong_project_admin_sdk_and_google_agent(self):
        f = cloud(); other = ADMINSDK["darts-scorer-c9db4"]
        f.p["darts-scorer-security"]["iam"]["bindings"].append({"role": "roles/iam.serviceAccountTokenCreator", "members": ["serviceAccount:" + other]})
        out, _ = go(f); self.assertIn("[NOT MET] it is the Firebase Admin SDK account of THIS project (SEC)", out)
    def test_unknown_account_and_incomplete_inventory(self):
        out, code = go(cloud(), me=None); self.assertIn("[OWNER] one of them is the account running this check", out)
        f = cloud(); f.faults = [("projects get-iam-policy darts-scorer-security", (1, "", "ERROR: PERMISSION_DENIED"))]
        out, code = go(f); self.assertEqual(code, 2); self.assertIn("INVENTORY INCOMPLETE", out); self.assertIn("NOT FOUND now", out)
    def test_third_user_is_not_met(self):
        f = cloud(); f.p["darts-scorer-c9db4"]["iam"]["bindings"].append({"role": "roles/editor", "members": ["user:third@example.net"]})
        out, _ = go(f); self.assertIn("[NOT MET] exactly the two users", out); self.assertIn("U3:", out); self.assertNotIn("example.net", out)
    def test_audit_labels_only(self):
        e = ADMINSDK["darts-scorer-c9db4"]
        ev = [{"timestamp": "2026-03-01T10:00:00Z", "protoPayload": {"authenticationInfo": {"principalEmail": ME},
               "serviceData": {"policyDelta": {"bindingDeltas": [{"action": "ADD", "role": "roles/owner", "member": "user:second.person@example.org"},
                                                                  {"action": "ADD", "role": "roles/viewer", "member": "user:nobody@x.org"}]}}}},
              {"timestamp": "2026-03-02T10:00:00Z", "protoPayload": {"authenticationInfo": {"principalEmail": "stranger@evil.example"},
               "serviceData": {"policyDelta": {"bindingDeltas": [{"action": "REMOVE", "role": "roles/iam.serviceAccountTokenCreator", "member": "serviceAccount:" + e}]}}}}]
        out, code = go(cloud(), True, logs={"darts-scorer-c9db4": (0, json.dumps(ev), "")}); self.assertEqual(code, 0, out)
        self.assertIn("LIVE: 2 SetIamPolicy events, 2 relevant", out); self.assertIn("another user", out); self.assertIn("LIVE Admin SDK", out)
        for bad in ("example.org", "evil", "x.org", ME): self.assertNotIn(bad, out)
        out, code = go(cloud(), True, logs={"darts-scorer-staging": (1, "", "PERMISSION_DENIED")}); self.assertEqual(code, 2); self.assertIn("STG: UNKNOWN", out)
    def test_help(self):
        o = io.StringIO()
        with contextlib.redirect_stdout(o), self.assertRaises(SystemExit) as cm: VF.main(["--help"])
        self.assertEqual(cm.exception.code, 0); self.assertIn("READ-ONLY", o.getvalue())

if __name__ == "__main__":
    unittest.main()
