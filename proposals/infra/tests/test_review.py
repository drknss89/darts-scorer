"""Tests for inspect/review_findings.py (revision 7) against the in-memory fake gcloud."""
import contextlib, io, os, re, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "inspect"), os.path.join(HERE, "..", "setup"), HERE]
os.environ.setdefault("DARTS_INFRA_DIR", tempfile.mkdtemp())
import review_findings as RF, darts_infra as D
from fake_gcloud import FakeCloud

ADMINSDK = {p: "firebase-adminsdk-ab12c@%s.iam.gserviceaccount.com" % p for p in ("darts-scorer-staging", "darts-scorer-security", "darts-scorer-c9db4")}

def observed_cloud():
    """Shape of the four real Phase I1 findings: project-level Token Creator for a Firebase Admin SDK account in each
    project, and a second privileged user on LIVE."""
    f = FakeCloud()
    for pid, e in ADMINSDK.items():
        f.p[pid]["sas"][e] = {"description": "", "disabled": False, "keys": [], "iam": {"bindings": []}}
        f.p[pid]["iam"]["bindings"].append({"role": "roles/iam.serviceAccountTokenCreator", "members": ["serviceAccount:" + e]})
    f.p["darts-scorer-c9db4"]["iam"]["bindings"].append({"role": "roles/owner", "members": ["user:second.person@example.org"]})
    return f

def go(f, *args, isatty=False, me="owner.person@gmail.com"):
    os.environ["REVIEW_TEST_ACCOUNT"] = me
    o = io.StringIO()
    with contextlib.redirect_stdout(o): code = RF.main(list(args), g=D.Gcloud(f), isatty=isatty)
    return code, o.getvalue()

class Review(unittest.TestCase):
    def test_observed_findings_are_classified_without_identities(self):
        code, out = go(observed_cloud()); self.assertEqual(code, 0, out)
        self.assertEqual(out.count("Firebase Admin SDK service account"), 3)
        self.assertEqual(out.count("cross-environment (home differs from this project): NO"), 3)
        self.assertIn("user #1: you (gcloud account): YES", out); self.assertIn("user #2: you (gcloud account): no", out)
        self.assertIn("other domain", out); self.assertIn("Nothing was accepted or changed", out)
        for secret in ("firebase-adminsdk-ab12c", "owner.person", "second.person", "example.org"): self.assertNotIn(secret, out)
    def test_ids_match_inspect_and_filter(self):
        f = observed_cloud(); out = io.StringIO()
        with contextlib.redirect_stdout(out): D.main(["inspect"], g=D.Gcloud(f))
        ids = sorted(set(re.findall(r"--accept-binding (\w{12})", out.getvalue())))
        self.assertEqual(len(ids), 4, "the four Phase I1 finding types")
        code, rout = go(f, "--id", ids[0]); self.assertEqual(rout.count("Finding "), 1); self.assertIn(ids[0], rout)
        code, rout = go(f, "--id", "0" * 12); self.assertEqual(code, 1); self.assertIn("Not found now", rout)
    def test_cross_environment_service_account_is_flagged(self):
        f = FakeCloud(); e = ADMINSDK["darts-scorer-security"]
        f.p["darts-scorer-security"]["sas"][e] = {"description": "", "disabled": False, "keys": ["k1"],
                                                  "iam": {"bindings": [{"role": "roles/iam.serviceAccountUser", "members": ["serviceAccount:x@darts-scorer-staging.iam.gserviceaccount.com"]}]}}
        f.p["darts-scorer-c9db4"]["iam"]["bindings"].append({"role": "roles/iam.serviceAccountTokenCreator", "members": ["serviceAccount:" + e]})
        code, out = go(f)
        self.assertIn("home project: SEC; cross-environment (home differs from this project): YES", out)
        self.assertIn("user-managed keys=1", out); self.assertIn("of which from other projects: 1", out)
        self.assertNotIn("firebase-adminsdk-ab12c", out)
    def test_private_identities_only_on_a_terminal(self):
        code, out = go(observed_cloud(), "--private-identities", isatty=False); self.assertEqual(code, 2); self.assertNotIn("@", out)
        code, out = go(observed_cloud(), "--private-identities", isatty=True); self.assertEqual(code, 0)
        self.assertIn("PRIVATE OUTPUT", out); self.assertIn("second.person@example.org", out)
    def test_never_writes_or_accepts(self):
        f = observed_cloud(); go(f); go(f, "--private-identities", isatty=True); self.assertEqual(f.writes, [])
        src = open(RF.__file__).read()
        for bad in ("accept_binding", "ACCEPTED.add", "remove-iam-policy-binding", "add-iam-policy-binding", "open("): self.assertNotIn(bad, src.split('"""', 2)[2])
    def test_classification_forms(self):
        cases = {"firebase-adminsdk-q1w2e@darts-scorer-c9db4.iam.gserviceaccount.com": ("Firebase Admin SDK", "prod"),
                 "darts-scorer-staging@appspot.gserviceaccount.com": ("App Engine default", "stg"),
                 "77242497342-compute@developer.gserviceaccount.com": ("Compute Engine default", "sec"),
                 "service-1060133831533@gcp-sa-firebase.iam.gserviceaccount.com": ("Google-managed", "prod"),
                 "deployer@some-other-proj.iam.gserviceaccount.com": ("user-created", "other"),
                 "weird@example.com": ("unrecognized", None)}
        for e, (cls, home) in cases.items():
            c, h = RF.classify_sa(e); self.assertIn(cls, c, e); self.assertEqual(h, home, e)

class DenyDiagnosis(unittest.TestCase):
    def test_forms_and_categories_masked(self):
        import diagnose_deny as DD
        def runner(args):
            if args[0] == "services": return (0, "iam.googleapis.com\n", "") if "darts-scorer-staging" in args else (0, "", "")
            ap = [a for a in args if a.startswith("--attachment-point=")][0]
            if "%2F" in ap: return (1, "", "ERROR: (gcloud.iam.policies.list) INVALID_ARGUMENT: bad attachment point for me@example.com")
            if ap.endswith("743665199590"): return (0, "", "Listed 0 items.\n")
            if ap.endswith("77242497342"): return (0, "", "")
            if "c9db4" in ap: return (1, "", "ERROR: PERMISSION_DENIED: Permission 'iam.denypolicies.list' denied for someone@example.com")
            return (0, "[]", "")
        out = DD.run(runner)
        self.assertIn("iam.googleapis.com enabled", out); self.assertIn("NOT enabled", out)
        for cat in ("OK(0 policies)", "EMPTY_UNCONFIRMED", "SYNTAX", "PERMISSION_DENIED"): self.assertIn(cat, out)
        self.assertNotIn("example.com", out); self.assertIn("<email>", out)

if __name__ == "__main__":
    unittest.main(verbosity=1)
