"""Revision 15: apiDisabled for APIs the plan itself enables (the exact revision-14 O3 failure), deferred validation,
apply-time revalidation before custom-role creation, no substitution, accepted fingerprints and O3 counts."""
import json, os, re, subprocess, sys, tempfile, unittest
os.environ.setdefault("DARTS_REVALIDATE_TRIES", "3"); os.environ.setdefault("DARTS_REVALIDATE_WAIT_S", "0")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "setup"), HERE]
os.environ.setdefault("DARTS_INFRA_DIR", tempfile.mkdtemp())
import darts_infra as D
from fake_gcloud import FakeCloud
from test_darts_infra import run1
import test_owner_checks as TOC
WIP = ("iam.workloadIdentityPools.list", "iam.workloadIdentityPools.get",
       "iam.workloadIdentityPoolProviders.list", "iam.workloadIdentityPoolProviders.get")
STG, SEC = "darts-scorer-staging", "darts-scorer-security"

def real_shape():
    """The owner-reported revision-14 state: STG lacks iam/iamcredentials/sts; level omitted when SUPPORTED; the four
    workload identity permissions report apiDisabled while iam.googleapis.com is off."""
    f = FakeCloud()
    f.p[SEC]["apis"] |= {"iamcredentials.googleapis.com", "sts.googleapis.com", "cloudresourcemanager.googleapis.com",
                         "firebasehosting.googleapis.com", "firebasedatabase.googleapis.com"}
    f.p[STG]["apis"] = {"firebase.googleapis.com", "firebasehosting.googleapis.com", "firebasedatabase.googleapis.com",
                        "cloudresourcemanager.googleapis.com"}
    f.omit_supported = True; f.api_disabled = {p: "iam.googleapis.com" for p in WIP}
    return f

def counts(out):
    w = [l for l in out.splitlines() if l.strip().startswith("WOULD")]
    c = lambda p: sum(1 for l in w if re.search(r"(--project|projects add-iam-policy-binding) %s( |$)" % p, l))
    return c(STG), c(SEC), c("darts-scorer-c9db4")

class Plan(unittest.TestCase):
    def test_exact_revision14_failure_is_reproduced_by_the_old_rule(self):
        f = real_shape(); entries = json.loads(f(["iam", "list-testable-permissions", "//cloudresourcemanager.googleapis.com/projects/" + STG, "--format=json"])[1])
        old = D.permission_support(entries, list(WIP))
        for p in WIP: self.assertEqual(old[p], (False, "SUPPORTED (field omitted = API default), apiDisabled"), p)
    def test_plan_defers_only_those_four_and_keeps_counts(self):
        f = real_shape(); code, out = run1(f, "plan", "--phase", "base"); self.assertEqual(code, 0, out)
        self.assertEqual(counts(out), (14, 6, 0))
        for api in ("iam.googleapis.com", "iamcredentials.googleapis.com", "sts.googleapis.com"):
            self.assertIn("WOULD  gcloud services enable %s --project %s" % (api, STG), out)
        d = [l for l in out.splitlines() if l.strip().startswith("DEFERRED")]
        self.assertEqual(len(d), 4, out); self.assertTrue(all("dartsReadOnlyVerifier" in l and "iam.googleapis.com is enabled by this plan" in l for l in d))
        self.assertIn("Deferred validation: 4 permission(s)", out); self.assertEqual(f.writes, [])
        self.assertFalse(any(SEC in l for l in d), "SEC already has the IAM API: nothing deferred there")
    def test_apidisabled_with_api_already_enabled_is_a_contradiction(self):
        f = real_shape(); f.p[STG]["apis"].add("iam.googleapis.com"); f.stale_reads = 99
        code, out = run1(f, "plan", "--phase", "base"); self.assertEqual(code[0], "STOP"); self.assertIn("already enabled (contradiction)", code[1])
    def test_apidisabled_for_an_api_the_plan_does_not_enable(self):
        f = real_shape(); f.api_disabled["serviceusage.services.list"] = "serviceusage.googleapis.com"
        code, out = run1(f, "plan", "--phase", "base"); self.assertEqual(code[0], "STOP"); self.assertIn("serviceusage.googleapis.com is not enabled by this plan", code[1])
    def test_genuinely_unsupported_is_never_deferred(self):
        P = D.plan_permission_status
        en, by = {"firebase.googleapis.com"}, {"iam.googleapis.com"}
        cases = {"NOT_SUPPORTED": {"name": WIP[0], "customRolesSupportLevel": "NOT_SUPPORTED", "apiDisabled": True},
                 "predefined only": {"name": WIP[0], "onlyInPredefinedRoles": True, "apiDisabled": True},
                 "malformed flag": {"name": WIP[0], "apiDisabled": "yes"},
                 "unknown level": {"name": WIP[0], "customRolesSupportLevel": "BETA", "apiDisabled": True}}
        for why, e in cases.items(): self.assertEqual(P([e], [WIP[0]], en, by)[WIP[0]][0], "STOP", why)
        self.assertEqual(P([{"name": WIP[0], "apiDisabled": True}] * 2, [WIP[0]], en, by)[WIP[0]], ("STOP", "DUPLICATE"))
        self.assertEqual(P([], [WIP[0]], en, by)[WIP[0]], ("STOP", "ABSENT"))
        self.assertEqual(P([{"name": "other.thing.get", "apiDisabled": True}], ["other.thing.get"], en, by)["other.thing.get"][0], "STOP")
        self.assertEqual(P([{"name": WIP[0], "apiDisabled": True}], [WIP[0]], en, by)[WIP[0]][0], "DEFERRED")
        self.assertEqual(P([{"name": WIP[0]}], [WIP[0]], en, by)[WIP[0]][0], "OK")
        self.assertEqual(D.perm_api("firebasehosting.sites.get"), "firebasehosting.googleapis.com")
        self.assertEqual(D.perm_api("firebase.projects.get"), "firebase.googleapis.com")
    def test_findings_gate_still_comes_first(self):
        f = real_shape(); f.p["darts-scorer-c9db4"]["iam"]["bindings"].append({"role": "roles/editor", "members": ["group:team@example.com"]})
        code, out = run1(f, "plan", "--phase", "base"); self.assertEqual(code, 2); self.assertIn("BLOCKED", out); self.assertNotIn("DEFERRED", out)
        fid = re.search(r"--accept-binding (\w{12})", out).group(1)
        code, out = run1(f, "plan", "--phase", "base", "--accept-binding", fid); self.assertEqual(code, 0, out); self.assertEqual(counts(out), (14, 6, 0))

class Apply(unittest.TestCase):
    def apply(self, f):
        return run1(f, "apply", "--phase", "base")
    def test_revalidated_after_enabling_then_role_created(self):
        f = real_shape(); f.stale_reads = 2                       # propagation: two more reads still say apiDisabled
        code, out = self.apply(f); self.assertEqual(code, 0, out)
        en = [i for i, w in enumerate(f.writes) if "services enable iam.googleapis.com" in w and STG in w][0]
        rc = [i for i, w in enumerate(f.writes) if "roles create dartsReadOnlyVerifier" in w and STG in w][0]
        self.assertLess(en, rc, "the API is enabled before the role is created")
        self.assertGreaterEqual(f.testable_reads.count(STG), 3, "the role was created only after a clean re-read")
    def test_still_apidisabled_after_revalidation_stops_before_the_role(self):
        f = real_shape(); f.stale_reads = 99
        code, out = self.apply(f); self.assertEqual(code[0], "STOP"); self.assertIn("after revalidation", code[1]); self.assertIn("no substitution", code[1])
        self.assertTrue(any("services enable iam.googleapis.com" in w for w in f.writes))
        self.assertFalse(any("roles create dartsReadOnlyVerifier" in w and STG in w for w in f.writes))
        self.assertNotIn("dartsReadOnlyVerifier", f.p[STG]["roles"])
    def test_genuinely_unsupported_stops_at_once_without_waiting(self):
        f = real_shape(); f.testable_unsupported = {"iam.roles.get"}
        code, out = self.apply(f); self.assertEqual(code[0], "STOP"); self.assertIn("iam.roles.get (NOT_SUPPORTED)", code[1])
        self.assertEqual(f.testable_reads.count(STG), 1, "no retry loop for a real NOT_SUPPORTED")
    def test_no_broader_predefined_role_is_ever_granted(self):
        f = real_shape(); f.stale_reads = 99; self.apply(f)
        g = real_shape(); self.apply(g)
        for w in f.writes + g.writes:
            m = re.search(r"--role (\S+)", w)
            if m: self.assertTrue(m.group(1).startswith("projects/") or m.group(1) == "roles/iam.workloadIdentityUser", w)

class O3(unittest.TestCase):
    def test_o3_names_the_deferred_validation(self):
        t = TOC.OwnerChecks; t.setUpClass()
        case = t("test_all_pass_and_summary_is_short_and_private"); case.setUp()
        try:
            code, out, log = case.run_(); self.assertEqual(code, 0, out + log)
            self.assertIn("STG 14, SEC 6, LIVE 0 (nothing changed); 4 permission(s) DEFERRED to apply-time revalidation", out)
            self.assertEqual(len(re.findall(r"^\s+DEFERRED ", log, re.M)), 4)
            code, out, log = case.run_(scenario={"api_disabled": {}}); self.assertNotIn("DEFERRED", out)
        finally: case.tearDown()

if __name__ == "__main__":
    unittest.main()
