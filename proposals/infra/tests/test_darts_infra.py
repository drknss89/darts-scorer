"""Local tests for setup/darts_infra.py against an in-memory fake gcloud. No network, no real cloud."""
import contextlib, copy, io, json, os, shutil, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "setup"), HERE]
os.environ["DARTS_INFRA_DIR"] = tempfile.mkdtemp(prefix="darts-infra-test-")
import darts_infra as D
from fake_gcloud import FakeCloud, Crash

def run(fake, *argv):
    out = io.StringIO(); code = None
    with contextlib.redirect_stdout(out):
        try: code = D.main(list(argv) + ["--yes"] if argv[0] in ("apply", "rollback") else list(argv), g=D.Gcloud(fake))
        except SystemExit as e: code = ("STOP", str(e))
    return code, out.getvalue()

def last_run():
    d = os.path.join(D.STATE_DIR, "runs")
    return max(os.listdir(d), key=lambda r: os.stat(os.path.join(d, r)).st_ctime_ns)

class T(unittest.TestCase):
    def setUp(self):
        shutil.rmtree(os.path.join(D.STATE_DIR, "runs"), ignore_errors=True)
        self.f = FakeCloud(); self.orig = self.f.comparable()

    def applied(self):
        code, out = run(self.f, "apply"); self.assertEqual(code, 0, out); return last_run()

    # ---------------- success, idempotency, pre-existing resources ----------------
    def test_success_then_verify_pass_and_idempotent(self):
        rid = self.applied()
        code, out = run(self.f, "verify", "--run", rid); self.assertEqual(code, 0, out)
        self.assertNotIn("FAIL ", out); self.assertNotIn("UNVERIFIED", out)
        n = len(self.f.writes); code, out = run(self.f, "apply"); self.assertEqual(code, 0, out)
        self.assertEqual(len(self.f.writes), n, "a second run must make no change")
        self.assertIn("already exactly configured", out)
        code, out = run(self.f, "rollback", "--run", last_run()); self.assertEqual(code, 0, out)
        code, out = run(self.f, "verify", "--run", rid); self.assertEqual(code, 0, "rollback of a no-op run must remove nothing")
        self.assertFalse([w for w in self.f.writes if "darts-scorer-c9db4" in w or "1060133831533" in w], "never writes production")

    def test_plan_makes_no_writes(self):
        code, out = run(self.f, "plan"); self.assertEqual(code, 0, out); self.assertEqual(self.f.writes, []); self.assertIn("WOULD", out)

    def test_preexisting_same_name_service_account_stops_without_writes(self):
        self.f.p["darts-scorer-staging"]["sas"]["github-stg-rules@darts-scorer-staging.iam.gserviceaccount.com"] = {
            "description": "someone else's", "disabled": False, "keys": [], "iam": {"bindings": []}}
        code, out = run(self.f, "apply")
        self.assertEqual(code[0], "STOP"); self.assertIn("existed before this run", code[1])

    def test_preexisting_exact_role_reused_and_never_rolled_back(self):
        self.f.p["darts-scorer-staging"]["roles"][D.RULES_ROLE] = {"includedPermissions": sorted(D.ROLE_PERMS[D.RULES_ROLE]), "stage": "GA", "description": "made by hand"}
        orig = self.f.comparable(); rid = self.applied()
        code, out = run(self.f, "rollback", "--run", rid); self.assertEqual(code, 0, out)
        self.assertEqual(self.f.comparable(), orig, "rollback must restore exactly the pre-run state")
        self.assertIn(D.RULES_ROLE, self.f.p["darts-scorer-staging"]["roles"]); self.assertFalse(self.f.p["darts-scorer-staging"]["roles"][D.RULES_ROLE].get("deleted"))

    def test_role_with_different_permissions_stops(self):
        self.f.p["darts-scorer-security"]["roles"][D.VERIFY_ROLE] = {"includedPermissions": ["iam.roles.get"], "stage": "GA", "description": ""}
        code, _ = run(self.f, "apply"); self.assertEqual(code[0], "STOP"); self.assertIn("different permissions", code[1])

    def test_permission_not_allowed_in_custom_roles_stops(self):
        self.f.testable_unsupported = {"firebasedatabase.instances.update"}
        code, _ = run(self.f, "apply"); self.assertEqual(code[0], "STOP"); self.assertIn("no substitution", code[1])

    # ---------------- inspection failures never look like absence ----------------
    def test_service_account_list_denied_blocks(self):
        self.f.faults = [("service-accounts list --project darts-scorer-staging", (1, "", "ERROR: PERMISSION_DENIED: no"))]
        code, out = run(self.f, "inspect"); self.assertEqual(code, 2)
        self.assertNotIn("verified: no user-managed", out); self.assertIn("UNVERIFIED", out)
        code, out = run(self.f, "apply"); self.assertEqual(code, 2); self.assertEqual(self.f.writes, [])

    def test_key_list_denied_is_not_absence(self):
        self.f.p["darts-scorer-staging"]["sas"]["gh-staging-deploy@darts-scorer-staging.iam.gserviceaccount.com"] = {
            "description": "", "disabled": False, "keys": ["abc123456"], "iam": {"bindings": []}}
        self.f.faults = [("keys list --iam-account gh-staging-deploy", (1, "", "ERROR: (gcloud) PERMISSION_DENIED"))]
        code, out = run(self.f, "inspect")
        self.assertEqual(code, 2); self.assertNotIn("verified: no user-managed", out)
        self.assertIn("keys of 1 STG service account(s) could not be listed", out)

    def test_existing_staging_key_reported(self):
        self.f.p["darts-scorer-staging"]["sas"]["gh-staging-deploy@darts-scorer-staging.iam.gserviceaccount.com"] = {
            "description": "", "disabled": False, "keys": ["abcdef1234"], "iam": {"bindings": []}}
        code, out = run(self.f, "inspect"); self.assertIn("user-managed key on gh-staging-deploy", out)

    def test_unknown_error_and_command_not_found_are_errors_not_absence(self):
        for err in ((127, "", "gcloud: command not found"), (1, "", "ERROR: network unreachable"), (1, "", "service not found locally")):
            self.f.faults = [("workload-identity-pools list --location global --project darts-scorer-security", err)]
            code, out = run(self.f, "inspect"); self.assertEqual(code, 2, err); self.assertIn("UNVERIFIED", out)
            self.assertEqual(D.classify(err[0], err[1], err[2], True).status, "ERROR")

    def test_malformed_and_truncated_responses_block(self):
        for bad in ('[{"email": "x@y"', '{"not": "a list"}', '[{"no_email": 1}]'):
            self.f.faults = [("service-accounts list --project darts-scorer-security", (0, bad, ""))]
            code, out = run(self.f, "apply"); self.assertEqual(code, 2, bad); self.assertEqual(self.f.writes, [])
        self.f.faults = [("providers list --workload-identity-pool github-actions-security", (0, '[{"state":"ACTIVE"}]', ""))]
        code, out = run(self.f, "inspect"); self.assertEqual(code, 2); self.assertIn("malformed", out)

    def test_production_iam_denied_makes_isolation_unverified(self):
        self.f.faults = [("projects get-iam-policy darts-scorer-c9db4", (1, "", "ERROR: PERMISSION_DENIED"))]
        code, out = run(self.f, "inspect"); self.assertEqual(code, 2)
        self.assertIn("cross-project members (IAM policy unavailable)", out)

    def test_inherited_policy_parent_is_unverified(self):
        self.f.p["darts-scorer-staging"]["parent"] = {"type": "organization", "id": "123"}
        code, out = run(self.f, "inspect"); self.assertEqual(code, 2); self.assertIn("inherited IAM is NOT inspected", out)

    # ---------------- exact verification ----------------
    def mutate_and_verify(self, fn, expect):
        rid = self.applied(); fn(self.f.p)
        code, out = run(self.f, "verify", "--run", rid)
        self.assertNotEqual(code, 0, out); self.assertIn(expect, out); return out

    def test_verify_extra_role_permission(self):
        self.mutate_and_verify(lambda p: p["darts-scorer-staging"]["roles"][D.VERIFY_ROLE]["includedPermissions"].append("firebaseauth.configs.get"),
                               "custom role dartsReadOnlyVerifier permissions exact")
    def test_verify_extra_impersonation_principal(self):
        e = "github-sec-rules@darts-scorer-security.iam.gserviceaccount.com"
        self.mutate_and_verify(lambda p: p["darts-scorer-security"]["sas"][e]["iam"]["bindings"].append(
            {"role": "roles/iam.serviceAccountTokenCreator", "members": ["user:someone@gmail.com"]}), "impersonable ONLY by")
    def test_verify_wrong_environment_principal(self):
        e = "github-stg-hosting@darts-scorer-staging.iam.gserviceaccount.com"
        def f(p): p["darts-scorer-staging"]["sas"][e]["iam"]["bindings"][0]["members"][0] = D.member_for("stg", "stg-rules")
        self.mutate_and_verify(f, "impersonable ONLY by")
    def test_verify_conditional_or_extra_project_role(self):
        e = "github-stg-verify@darts-scorer-staging.iam.gserviceaccount.com"
        self.mutate_and_verify(lambda p: p["darts-scorer-staging"]["iam"]["bindings"].append(
            {"role": "roles/viewer", "members": ["serviceAccount:" + e]}), "project roles exactly")
    def test_verify_provider_mapping_audience_condition_disabled(self):
        pr = lambda p: p["darts-scorer-staging"]["pools"]["github-stg"]["providers"]["github"]
        for fn, msg in ((lambda p: pr(p)["attributeMapping"].pop("attribute.job_workflow_ref"), "attribute mapping exact"),
                        (lambda p: pr(p)["oidc"].__setitem__("allowedAudiences", ["x"]), "audience = default"),
                        (lambda p: pr(p).__setitem__("attributeCondition", "true"), "condition exact"),
                        (lambda p: pr(p).__setitem__("disabled", True), "active providers exactly")):
            self.setUp(); self.mutate_and_verify(fn, msg)
    def test_verify_unexpected_pool_and_provider(self):
        self.mutate_and_verify(lambda p: p["darts-scorer-security"]["pools"].__setitem__("rogue", {"state": "ACTIVE", "description": "", "providers": {}}),
                               "active pools exactly")
        self.setUp()
        self.mutate_and_verify(lambda p: p["darts-scorer-security"]["pools"]["github-sec-ops"]["providers"].__setitem__(
            "other", {"name": "x/other", "state": "ACTIVE", "attributeCondition": "true", "oidc": {}}), "active providers exactly")
    def test_verify_key_on_ci_account(self):
        self.mutate_and_verify(lambda p: p["darts-scorer-security"]["sas"]["github-sec-verify@darts-scorer-security.iam.gserviceaccount.com"]["keys"].append("k1"),
                               "has no user-managed keys")
    def test_verify_existing_sec_hosting_changed(self):
        self.mutate_and_verify(lambda p: p["darts-scorer-security"]["pools"]["github-actions-security"]["providers"]["github-actions"]["attributeMapping"].__setitem__("x", "y"),
                               "existing SEC Hosting provider identical to the pre-run snapshot")
    def test_cross_project_member(self):
        self.mutate_and_verify(lambda p: p["darts-scorer-c9db4"]["iam"]["bindings"].append(
            {"role": "roles/viewer", "members": ["serviceAccount:github-stg-hosting@darts-scorer-staging.iam.gserviceaccount.com"]}),
            "no project-level member from another Darts project")
    def test_prod_pool_detected(self):
        self.mutate_and_verify(lambda p: p["darts-scorer-c9db4"]["pools"].__setitem__("x", {"state": "ACTIVE", "description": "", "providers": {}}),
                               "production has no active Workload Identity pool")

    # ---------------- interruption, resume, rollback ----------------
    def test_interrupted_then_resume_then_verify(self):
        self.f.crash_after = 6
        with self.assertRaises(Crash): run(self.f, "apply")
        rid = last_run()
        with open(os.path.join(D.STATE_DIR, "runs", rid, "manifest.json")) as fh: m = json.load(fh)
        self.assertTrue(any(o["state"] == "started" for o in m["ops"]), "interrupted op recorded as started")
        self.f.crash_after = None
        code, out = run(self.f, "apply", "--resume", rid); self.assertEqual(code, 0, out)
        code, out = run(self.f, "verify", "--run", rid); self.assertEqual(code, 0, out)

    def test_rollback_full_restores_exact_pre_state(self):
        rid = self.applied()
        n = len(self.f.writes); code, out = run(self.f, "rollback-plan", "--run", rid); self.assertEqual(code, 0)
        self.assertEqual(n, len(self.f.writes), "rollback-plan must not write"); self.assertIn("WOULD", out)
        code, out = run(self.f, "rollback", "--run", rid); self.assertEqual(code, 0, out)
        self.assertEqual(self.f.comparable(), self.orig)
        code, out = run(self.f, "rollback", "--run", rid); self.assertEqual(code, 0, "rollback is re-runnable")

    def test_rollback_after_interruption(self):
        for n in (1, 4, 9, 15):
            self.setUp(); self.f.crash_after = n
            with self.assertRaises(Crash): run(self.f, "apply")
            self.f.crash_after = None
            code, out = run(self.f, "rollback", "--run", last_run()); self.assertEqual(code, 0, out)
            self.assertEqual(self.f.comparable(), self.orig, "after crash at write %d" % n)

    def test_rollback_keeps_binding_that_existed_before(self):
        e = "github-stg-hosting@darts-scorer-staging.iam.gserviceaccount.com"
        # a project binding for this member existed before (e.g. added by hand); the SA itself is new
        self.f.p["darts-scorer-staging"]["iam"]["bindings"].append({"role": "roles/firebasehosting.admin", "members": ["serviceAccount:" + e]})
        orig = self.f.comparable(); rid = self.applied()
        code, out = run(self.f, "rollback", "--run", rid); self.assertEqual(code, 0, out)
        self.assertIn("binding existed before the run; left in place", out)
        self.assertEqual(self.f.comparable(), orig)

    def test_rollback_refuses_resource_without_our_tag(self):
        rid = self.applied()
        e = "github-sec-rules@darts-scorer-security.iam.gserviceaccount.com"
        self.f.p["darts-scorer-security"]["sas"][e]["description"] = "replaced by someone"
        code, out = run(self.f, "rollback", "--run", rid)
        self.assertEqual(code[0], "STOP"); self.assertIn("not ours to remove", code[1])
        self.assertIn(e, self.f.p["darts-scorer-security"]["sas"])

    def test_rollback_ownership_check_failure_stops(self):
        rid = self.applied()
        self.f.faults = [("roles describe dartsReadOnlyVerifier --project darts-scorer-security", (1, "", "ERROR: PERMISSION_DENIED"))]
        code, out = run(self.f, "rollback", "--run", rid); self.assertEqual(code[0], "STOP"); self.assertIn("cannot confirm ownership", code[1])

    # ---------------- safety and leakage ----------------
    def test_production_write_refused(self):
        with self.assertRaises(SystemExit): D.Gcloud(self.f).write("projects", "add-iam-policy-binding", "darts-scorer-c9db4")
    def test_no_personal_address_in_output(self):
        rid = self.applied()
        self.f.p["darts-scorer-staging"]["sas"]["github-stg-rules@darts-scorer-staging.iam.gserviceaccount.com"]["iam"]["bindings"].append(
            {"role": "roles/iam.serviceAccountUser", "members": ["user:owner.person@gmail.com"]})
        for mode in (("inspect",), ("verify", "--run", rid)):
            _, out = run(self.f, *mode); self.assertNotIn("owner.person@gmail.com", out)
    def test_manifest_is_private(self):
        rid = self.applied(); d = os.path.join(D.STATE_DIR, "runs", rid)
        self.assertEqual(os.stat(d).st_mode & 0o077, 0); self.assertEqual(os.stat(os.path.join(d, "manifest.json")).st_mode & 0o077, 0)

if __name__ == "__main__":
    unittest.main(verbosity=1)
