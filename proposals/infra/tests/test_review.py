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
        self.assertIn("user-managed keys=1", out); self.assertIn("principals from other projects: 1", out)
        self.assertIn("account policy: 1 actAs service account", out)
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

class DenyVerdict(unittest.TestCase):
    def test_pass_only_when_required_form_lists_everywhere(self):
        import diagnose_deny as DD
        ok = lambda args: (0, "iam.googleapis.com\n", "") if args[0] == "services" else (0, "[]", "")
        out, code = DD.run(ok); self.assertEqual(code, 0); self.assertIn("VERDICT PASS", out)
        def alt_only(args):
            if args[0] in ("services", "config"): return (0, "iam.googleapis.com\n", "")
            ap = [a for a in args if a.startswith("--attachment-point=")][0]
            return (0, "[]", "") if "darts-scorer" in ap else (1, "", "ERROR: INVALID_ARGUMENT")
        out, code = DD.run(alt_only); self.assertEqual(code, 1, "a working alternative form never turns a failure into a pass")
        def boom(args): raise OSError("no gcloud")
        o = io.StringIO()
        with contextlib.redirect_stdout(o): self.assertEqual(DD.main([], boom), 2)

class Revision8(unittest.TestCase):
    def test_capabilities_per_role_custom_and_conditional(self):
        f = observed_cloud(); e = ADMINSDK["darts-scorer-staging"]; P = f.p["darts-scorer-staging"]
        P["roles"]["impersonator"] = {"name": "projects/darts-scorer-staging/roles/impersonator", "includedPermissions": ["iam.serviceAccounts.getAccessToken"], "stage": "GA"}
        P["sas"][e]["iam"]["bindings"] += [
            {"role": "roles/iam.serviceAccountTokenCreator", "members": ["serviceAccount:a@darts-scorer-staging.iam.gserviceaccount.com"]},
            {"role": "roles/iam.serviceAccountUser", "members": ["serviceAccount:b@darts-scorer-staging.iam.gserviceaccount.com"],
             "condition": {"title": "t", "expression": "x"}},
            {"role": "roles/viewer", "members": ["serviceAccount:c@darts-scorer-staging.iam.gserviceaccount.com"]},
            {"role": "projects/darts-scorer-staging/roles/impersonator", "members": ["serviceAccount:d@darts-scorer-staging.iam.gserviceaccount.com"]},
            {"role": "roles/some.unknownRole", "members": ["serviceAccount:x@darts-scorer-staging.iam.gserviceaccount.com"]}]
        P["iam"]["bindings"].append({"role": "roles/iam.serviceAccountUser", "members": ["serviceAccount:p@darts-scorer-security.iam.gserviceaccount.com"]})
        out = RF.review(D.Gcloud(f), None, False, "owner.person@gmail.com")[0]
        block = out.split("Finding ")[[i for i, b in enumerate(out.split("Finding ")) if "STG (darts-scorer-staging)" in b and "[c]" in b][0]]
        self.assertIn("account policy: 1 actAs service account, 2 token service account", block, "viewer is not counted; custom role evaluated")
        self.assertIn("UNKNOWN effect: 1 (roles: roles/some.unknownRole)", block)
        self.assertIn("conditional (condition not evaluated): 1", block)
        self.assertIn("project policy (applies to all accounts): 1 actAs service account", block, "project-level inherited access is evaluated")
        self.assertIn("principals from other projects: 1", block)
    def test_unreadable_custom_role_is_unknown(self):
        f = observed_cloud(); e = ADMINSDK["darts-scorer-security"]
        f.p["darts-scorer-security"]["sas"][e]["iam"]["bindings"].append({"role": "projects/darts-scorer-security/roles/missing", "members": ["serviceAccount:z@darts-scorer-security.iam.gserviceaccount.com"]})
        out = RF.review(D.Gcloud(f), None, False, None)[0]; self.assertIn("projects/darts-scorer-security/roles/missing", out); self.assertIn("UNKNOWN effect", out)
        self.assertIn("you (gcloud account): UNKNOWN", out)
    def test_incomplete_inventory_is_never_none(self):
        f = observed_cloud(); e = ADMINSDK["darts-scorer-staging"]
        f.faults = [("iam service-accounts get-iam-policy " + e, (1, "", "ERROR: PERMISSION_DENIED"))]
        code, out = go(f); self.assertEqual(code, 2); self.assertIn("INVENTORY INCOMPLETE", out); self.assertIn("account policy: UNKNOWN (unreadable)", out)
        self.assertIn("REVIEW DATA: INCOMPLETE", out)
        f = observed_cloud(); f.faults = [("projects get-iam-policy darts-scorer-c9db4", (1, "", "ERROR: PERMISSION_DENIED"))]
        code, out = go(f); self.assertEqual(code, 2); self.assertIn("LIVE: UNKNOWN (policy unreadable)", out)
        f = observed_cloud(); f.faults = [("iam service-accounts keys list --iam-account " + e, (1, "", "ERROR: 500"))]
        code, out = go(f); self.assertEqual(code, 2); self.assertIn("user-managed keys=UNKNOWN", out)
        f = observed_cloud(); f.p["darts-scorer-staging"]["parent"] = {"type": "folder", "id": "1"}
        code, out = go(f); self.assertEqual(code, 2); self.assertIn("inherited policies not read", out)
    def test_default_output_is_masked(self):
        import checks_lib as CL
        self.assertEqual(CL.sanitize("x someone@example.org ya29.abcDEF123 ghp_" + "a" * 30), "x <email> <token> <token>")
        self.assertIn("github-stg-hosting@darts-scorer-staging.iam.gserviceaccount.com", CL.sanitize("github-stg-hosting@darts-scorer-staging.iam.gserviceaccount.com"))

class DenyDiagnosis(unittest.TestCase):
    def test_forms_and_categories_masked(self):
        import diagnose_deny as DD
        def runner(args):
            if args[0] == "config": return (0, "(unset)\n", "")
            if args[0] == "services": return (0, "iam.googleapis.com\n", "") if "darts-scorer-staging" in args else (0, "", "")
            ap = [a for a in args if a.startswith("--attachment-point=")][0]
            if "%2F" in ap: return (1, "", "ERROR: (gcloud.iam.policies.list) INVALID_ARGUMENT: bad attachment point for me@example.com")
            if ap.endswith("743665199590"): return (0, "", "Listed 0 items.\n")
            if ap.endswith("77242497342"): return (0, "", "")
            if "c9db4" in ap: return (1, "", "ERROR: PERMISSION_DENIED: Permission 'iam.denypolicies.list' denied for someone@example.com")
            return (0, "[]", "")
        out, code = DD.run(runner); self.assertEqual(code, 1); self.assertIn("VERDICT FAIL", out)
        self.assertIn("iam.googleapis.com enabled (full list) / enabled (filtered query)", out); self.assertIn("not enabled", out)
        for cat in ("OK(0 policies)", "EMPTY_UNCONFIRMED", "SYNTAX", "PERMISSION_DENIED"): self.assertIn(cat, out)
        self.assertNotIn("example.com", out); self.assertIn("<email>", out)

class Revision9(unittest.TestCase):
    ENVELOPE = '{"policies": [{"name": "policies/x/denypolicies/secret-name", "uid": "u", "rules": [{"denyRule": {"deniedPrincipals": ["principal://goog/subject/me@example.com"]}}]}]}'
    def test_structure_report_has_no_values(self):
        import diagnose_deny as DD
        s = DD.structure(self.ENVELOPE)
        self.assertEqual(s, "object{policies: list[1] of object with keys {name,rules,uid}}")
        for bad in ("secret-name", "example.com", "denyRule"): self.assertNotIn(bad, s)
        self.assertEqual(DD.structure("{}"), "object{} (empty)"); self.assertEqual(DD.structure(""), "no output")
        self.assertEqual(DD.structure('{"policies": [], "nextPageToken": "tok"}'), "object{nextPageToken: string, policies: list[0] of nothing}")
        self.assertEqual(DD.structure('{"we ird": 1}'), "object{<non-standard key>: number}"); self.assertIn("not JSON", DD.structure("{x"))
    def test_envelope_is_accepted_and_paging_fails_closed(self):
        import diagnose_deny as DD
        def mk(answer):
            def r(args):
                if args[0] == "config": return (0, "darts-scorer-security\n", "")
                if args[0] == "services": return (0, "iam.googleapis.com\nsts.googleapis.com\n", "") if "darts-scorer-security" in args else (0, "firebase.googleapis.com\n", "")
                return (0, answer, "")
            return r
        out, code = DD.run(mk("{}\n")); self.assertEqual(code, 0, out); self.assertIn("OK(0 policies)", out)
        self.assertIn("gcloud active project: SEC; billing/quota_project: SEC", out)
        self.assertIn("SEC: iam.googleapis.com enabled (full list)", out); self.assertIn("STG: iam.googleapis.com not enabled (full list)", out)
        out, code = DD.run(mk(self.ENVELOPE)); self.assertEqual(code, 0); self.assertIn("OK(1 policies)", out); self.assertNotIn("secret-name", out)
        out, code = DD.run(mk('{"policies": [], "nextPageToken": "t"}')); self.assertEqual(code, 1); self.assertIn("INCOMPLETE", out)
        out, code = DD.run(mk('{"policies": [], "surprise": true}')); self.assertEqual(code, 1); self.assertIn("UNKNOWN_SCHEMA", out)
    def test_filter_disagreement_is_shown(self):
        import diagnose_deny as DD
        def r(args):
            if args[0] == "services": return (0, "iam.googleapis.com\n", "") if not any(a.startswith("--filter") for a in args) else (0, "", "")
            return (0, "[]", "")
        out, _ = DD.run(r); self.assertIn("DISAGREE", out)
    def test_help(self):
        import diagnose_deny as DD
        o = io.StringIO()
        with contextlib.redirect_stdout(o), self.assertRaises(SystemExit) as cm: DD.main(["--help"])
        self.assertEqual(cm.exception.code, 0); self.assertIn("READ-ONLY", o.getvalue())
        e = io.StringIO()
        with contextlib.redirect_stderr(e), self.assertRaises(SystemExit) as cm: DD.main(["--bogus"])
        self.assertEqual(cm.exception.code, 2)
    def test_review_propagates_unverified_inventory(self):
        f = observed_cloud(); f.deny_mode = {"darts-scorer-security": (0, '{"policies": [], "nextPageToken": "t"}', "")}
        code, out = go(f); self.assertEqual(code, 2, out); self.assertIn("inventory check UNVERIFIED", out); self.assertIn("REVIEW DATA: INCOMPLETE", out)
    def test_o4_and_plan_share_duplicate_rule(self):
        import checks_lib as CL, json as _j
        one = [{"name": "firebasehosting.sites.get"}, {"name": "firebasehosting.sites.update"}]
        self.assertTrue(CL.o4(_j.dumps(one))[0])
        ok, msg = CL.o4(_j.dumps(one + [{"name": "firebasehosting.sites.get"}])); self.assertFalse(ok); self.assertIn("get=DUPLICATE", msg)
        self.assertEqual(D.permission_support(one + [one[0]], ["firebasehosting.sites.get"])["firebasehosting.sites.get"], (False, "DUPLICATE"))

if __name__ == "__main__":
    unittest.main(verbosity=1)
