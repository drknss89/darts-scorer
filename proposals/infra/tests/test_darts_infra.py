"""Local tests for setup/darts_infra.py against an in-memory fake gcloud. No network, no real cloud."""
import contextlib, copy, io, json, os, shutil, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "setup"), HERE]
os.environ["DARTS_INFRA_DIR"] = tempfile.mkdtemp(prefix="darts-infra-test-")
import darts_infra as D
from fake_gcloud import FakeCloud, Crash

def gate_report(states=("PASS", "PASS"), age_h=0):
    import datetime
    t = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=age_h)).strftime("%Y%m%dT%H%M%SZ")
    p = tempfile.mktemp(suffix=".json")
    json.dump({"taken": t, "rows": [[states[0], "approval gate sec-rules", "", True], [states[1], "approval gate stg-rules", "", True]]}, open(p, "w"))
    return p

def run1(fake, *argv):
    out = io.StringIO(); code = None
    with contextlib.redirect_stdout(out):
        try: code = D.main(list(argv) + ["--yes"] if argv[0] in ("apply", "rollback") else list(argv), g=D.Gcloud(fake))
        except SystemExit as e: code = ("STOP", str(e))
    return code, out.getvalue()

def run(fake, *argv):
    """Tests written for a single full setup: `apply` = base phase, then rules phase (fresh PASS gate report) in the
    same run; `plan`/`verify` default to the full (rules) state unless --phase is given."""
    argv = list(argv)
    if argv[0] == "plan" and "--phase" not in argv: argv += ["--phase", "base"]
    if argv[0] == "verify" and "--phase" not in argv: argv += ["--phase", "rules"]
    if argv[0] == "apply" and "--phase" not in argv:
        resume = argv[argv.index("--resume") + 1] if "--resume" in argv else None
        code, out = run1(fake, *(argv + ["--phase", "base"]))
        if code != 0: return code, out
        rid = resume or last_run()
        code2, out2 = run1(fake, "apply", "--phase", "rules", "--resume", rid, "--gate-report", gate_report())
        return code2, out + out2
    return run1(fake, *argv)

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

    def test_hosting_role_unsupported_stops_without_admin_fallback(self):
        for p in ("firebasehosting.sites.update", "firebasehosting.sites.get"):
            f = FakeCloud(); f.testable_unsupported = {p}
            code, out = run1(f, "plan", "--phase", "base"); self.assertEqual(code[0], "STOP", p); self.assertIn("no substitution", code[1])
            self.assertEqual(f.writes, []); self.assertFalse([l for l in out.splitlines() if "WOULD" in l and "firebasehosting.admin" in l])
    def test_hosting_role_is_least_privilege(self):
        self.assertEqual(sorted(D.ROLE_PERMS[D.HOSTING_ROLE]), ["firebasehosting.sites.get", "firebasehosting.sites.update"])
        self.assertTrue(D.SAS["github-stg-hosting"][1].endswith("/roles/" + D.HOSTING_ROLE))
        self.assertNotIn("roles/firebasehosting.admin", json.dumps(D.SAS))
        self.assertIn(D.HOSTING_ROLE, D.roles_for("stg", "base"))
    def test_extra_admin_binding_on_hosting_identity_fails_verify(self):
        rid = self.applied(); e = "github-stg-hosting@darts-scorer-staging.iam.gserviceaccount.com"
        self.f.p["darts-scorer-staging"]["iam"]["bindings"].append({"role": "roles/firebasehosting.admin", "members": ["serviceAccount:" + e]})
        code, out = run(self.f, "verify", "--run", rid); self.assertEqual(code, 1); self.assertIn("project roles exactly", out)

    def test_effective_access_indicators(self):
        P = self.f.p["darts-scorer-c9db4"]["iam"]["bindings"]
        P.append({"role": "roles/viewer", "members": ["allUsers"]})
        code, out = run(self.f, "inspect"); self.assertEqual(code, 1); self.assertIn("no public principal", out)
        P.pop()
        self.f.deny_fail = {("deny", "darts-scorer-staging")}
        code, out = run(self.f, "inspect"); self.assertIn("deny policies", out)
        self.assertEqual(code, 2, "revision 7: a deny-policy read failure is never a pass")

    def test_deny_policy_outputs_and_error_categories(self):
        ok = {"[]": None, "": "Listed 0 items.\n"}
        for out, err in ok.items():
            f = FakeCloud(); f.deny_mode = {p: (0, out, err or "") for p in f.p}
            code, txt = run(f, "inspect"); self.assertEqual(code, 0, (out, txt)); self.assertIn("IAM deny policies — 0", txt)
        cases = {"API_DISABLED": "ERROR: (gcloud.iam.policies.list) PERMISSION_DENIED: Identity and Access Management (IAM) API has not been used in project 1 before or it is disabled. SERVICE_DISABLED",
                 "PERMISSION_DENIED": "ERROR: (gcloud.iam.policies.list) PERMISSION_DENIED: Permission 'iam.denypolicies.list' denied",
                 "SYNTAX": "ERROR: (gcloud.iam.policies.list) INVALID_ARGUMENT: Invalid attachment point",
                 "UNSUPPORTED_RESOURCE": "ERROR: (gcloud.iam.policies.list) NOT_FOUND: Requested entity was not found.",
                 "UNAUTHENTICATED": "ERROR: (gcloud.iam.policies.list) There was a problem refreshing your current auth tokens; run gcloud auth login",
                 "OTHER": "ERROR: something unexpected"}
        for cat, err in cases.items():
            f = FakeCloud(); f.deny_mode = {"darts-scorer-staging": (1, "", err)}
            code, txt = run(f, "inspect"); self.assertEqual(code, 2, cat); self.assertIn("deny policies could not be listed — %s" % cat, txt)
        for out, err, cat in (("", "", "EMPTY_UNCONFIRMED"), ("{oops", "", "MALFORMED"), ('{"a": 1}', "", "UNKNOWN_SCHEMA")):
            f = FakeCloud(); f.deny_mode = {"darts-scorer-security": (0, out, err)}
            code, txt = run(f, "inspect"); self.assertEqual(code, 2, cat); self.assertIn(cat, txt)
        f = FakeCloud(); run(f, "inspect")

    def test_cross_environment_relevance_blocks_until_owner_accepts(self):
        import re as _re
        cases = [("darts-scorer-c9db4", {"role": "roles/editor", "members": ["group:team@example.com"]}, "[a]"),
                 ("darts-scorer-staging", {"role": "roles/owner", "members": ["user:someone@example.com"],
                                           "condition": {"title": "t", "expression": "request.time < timestamp('2030-01-01T00:00:00Z')"}}, "[b]"),
                 ("darts-scorer-security", {"role": "roles/iam.serviceAccountTokenCreator",
                                            "members": ["serviceAccount:firebase-adminsdk-x@darts-scorer-security.iam.gserviceaccount.com"]}, "[c]"),
                 ("darts-scorer-c9db4", {"role": "roles/owner", "members": ["user:second@example.com"]}, "[e]")]
        for pid, binding, cat in cases:
            f = FakeCloud(); f.p[pid]["iam"]["bindings"].append(binding)
            code, out = run(f, "inspect"); self.assertEqual(code, 2, cat); self.assertIn(cat, out)
            self.assertFalse([x for x in ("team@example.com", "someone@", "firebase-adminsdk-x", "second@") if x in out], "no identity printed")
            code, _ = run(f, "plan"); self.assertEqual(code, 2, "plan blocked by an unevaluated relevant finding")
            acc = [x for fid in sorted(set(_re.findall(r"--accept-binding (\w{12})", out))) for x in ("--accept-binding", fid)]
            code, out2 = run(f, "inspect", *acc[:2]) if len(acc) > 2 else (None, None)
            if out2 is not None: self.assertEqual(code, 2, "accepting only some findings still blocks")
            code, out = run(f, "inspect", *acc); self.assertEqual(code, 0, out); self.assertIn("accepted by the owner", out)
            code, _ = run(f, "plan", *acc); self.assertEqual(code, 0)
            self.assertEqual(f.writes, [])
    def test_deny_listing_schema_revision9(self):
        P = D.parse_deny_listing
        ok = {"{}": 0, '{"policies": []}': 0, '{"policies": [{"name": "policies/x/denypolicies/a"}]}': 1,
              '[{"name": "policies/x/denypolicies/a"}, {"name": "policies/x/denypolicies/b"}]': 2, "[]": 0, '{"nextPageToken": ""}': 0}
        for out, n in ok.items():
            r = P(0, out, ""); self.assertEqual((r.status, len(r.data)), ("OK", n), out)
        bad = {'{"policies": [], "nextPageToken": "abc"}': "INCOMPLETE", '{"policies": "x"}': "MALFORMED", "null": "MALFORMED",
               '"text"': "MALFORMED", "[1]": "MALFORMED", '[{"uid": "1"}]': "MALFORMED", '{"policies": [], "extra": 1}': "UNKNOWN_SCHEMA",
               '{"nextPageToken": 5}': "MALFORMED"}
        for out, st in bad.items(): self.assertEqual(P(0, out, "").status, st, out)
        self.assertEqual(P(0, "", "Listed 0 items.").status, "OK"); self.assertEqual(P(0, "", "").status, "EMPTY_UNCONFIRMED")
        f = FakeCloud(); f.deny_mode = {p: (0, "{}\n", "") for p in f.p}
        code, txt = run(f, "inspect"); self.assertEqual(code, 0, txt)

    def test_plan_rejects_duplicate_permission_metadata(self):
        f = FakeCloud(); orig = f.__class__.__call__
        def call(self_, args):
            if args[:2] == ["iam", "list-testable-permissions"]:
                import json as _j
                es = [{"name": x} for v in D.ROLE_PERMS.values() for x in v] + [{"name": "firebasehosting.sites.get"}]
                return (0, _j.dumps(es), "")
            return orig(self_, args)
        f.__class__ = type("F3", (FakeCloud,), {"__call__": call})
        code, out = run1(f, "plan", "--phase", "base"); self.assertEqual(code[0], "STOP"); self.assertIn("DUPLICATE", code[1])
        self.assertEqual(f.writes, [])

    def test_privileged_user_id_is_bound_to_the_exact_set(self):
        import re as _re
        def fid(extra, order=False):
            f = FakeCloud(); b = f.p["darts-scorer-c9db4"]["iam"]["bindings"]
            b += [dict(x) for x in extra]
            if order: b.reverse(); [x["members"].reverse() for x in b]
            out = io.StringIO()
            with contextlib.redirect_stdout(out): D.main(["inspect"], g=D.Gcloud(f))
            m = _re.findall(r"\[e\] \d+ distinct users.*?--accept-binding (\w{12})", out.getvalue())
            return m[0] if m else None
        base = fid([{"role": "roles/owner", "members": ["user:second@example.org"]}])
        self.assertIsNotNone(base)
        self.assertNotEqual(base, fid([{"role": "roles/owner", "members": ["user:third@example.org"]}]), "same-count replacement changes the id")
        self.assertNotEqual(base, fid([{"role": "roles/editor", "members": ["user:second@example.org"]}]), "role change changes the id")
        self.assertNotEqual(base, fid([{"role": "roles/owner", "members": ["user:second@example.org"], "condition": {"title": "t", "expression": "e"}}]), "condition change")
        self.assertNotEqual(base, fid([{"role": "roles/owner", "members": ["user:second@example.org"]}, {"role": "roles/iam.securityAdmin", "members": ["user:second@example.org"]}]), "added role")
        self.assertEqual(base, fid([{"role": "roles/owner", "members": ["user:second@example.org"]}], order=True), "ordering independent")
        self.assertEqual(base, fid([{"role": "roles/owner", "members": ["user:second@example.org"]}, {"role": "roles/viewer", "members": ["user:x@example.org"]}]),
                         "non-privileged bindings do not affect it")

    def test_testable_status_rules(self):
        T = D.testable_status
        self.assertEqual(T({"name": "p"}), (True, "SUPPORTED (field omitted = API default)"))
        self.assertTrue(T({"name": "p", "customRolesSupportLevel": "TESTING"})[0])
        for bad in ({"customRolesSupportLevel": None}, {"customRolesSupportLevel": ""}, {"customRolesSupportLevel": 3},
                    {"customRolesSupportLevel": "NOT_SUPPORTED"}, {"customRolesSupportLevel": "NEW_VALUE"}, {"apiDisabled": True},
                    {"apiDisabled": "false"}, {"onlyInPredefinedRoles": True}, {"onlyInPredefinedRoles": None}):
            self.assertFalse(T(dict({"name": "p"}, **bad))[0], bad)
        self.assertFalse(T({"customRolesSupportLevel": "SUPPORTED"})[0], "missing name")
        f = FakeCloud(); orig = f.__class__.__call__
        def call(self_, args):
            if args[:2] == ["iam", "list-testable-permissions"]:
                import json as _j
                return (0, _j.dumps([{"name": x, "apiDisabled": x == "firebasehosting.sites.update"} for v in D.ROLE_PERMS.values() for x in v]), "")
            return orig(self_, args)
        f.__class__ = type("F2", (FakeCloud,), {"__call__": call})
        code, out = run1(f, "plan", "--phase", "base"); self.assertEqual(code[0], "STOP", "plan uses the same rule: apiDisabled is not usable")

    def test_sa_level_and_agent_classification(self):
        f = FakeCloud(); e = "github-security-deployer@darts-scorer-security.iam.gserviceaccount.com"
        f.p["darts-scorer-security"]["sas"][e]["iam"]["bindings"].append({"role": "roles/iam.serviceAccountUser", "members": ["group:ops@example.com"]})
        code, out = run(f, "inspect"); self.assertEqual(code, 2); self.assertIn("[d]", out)
        f = FakeCloud(); f.p["darts-scorer-staging"]["iam"]["bindings"].append(
            {"role": "roles/editor", "members": ["serviceAccount:743665199590@cloudservices.gserviceaccount.com"]})
        code, out = run(f, "inspect"); self.assertEqual(code, 0, out); self.assertIn("Google-managed service agents", out)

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
        self.f.p["darts-scorer-staging"]["iam"]["bindings"].append({"role": "projects/darts-scorer-staging/roles/dartsHostingDeployer", "members": ["serviceAccount:" + e]})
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

class Phases(unittest.TestCase):
    def setUp(self):
        shutil.rmtree(os.path.join(D.STATE_DIR, "runs"), ignore_errors=True); self.f = FakeCloud()
    def test_base_creates_no_database_identity_and_verifies(self):
        code, out = run1(self.f, "apply", "--phase", "base"); self.assertEqual(code, 0, out)
        self.assertFalse([w for w in self.f.writes if "-rules@" in w or "github-stg-rules" in w or "github-sec-rules" in w or D.RULES_ROLE in w])
        rid = last_run(); code, out = run1(self.f, "verify", "--phase", "base", "--run", rid); self.assertEqual(code, 0, out)
        self.assertIn("absent until the rules phase", out)
    def test_rules_phase_refused_without_passing_fresh_gate(self):
        run1(self.f, "apply", "--phase", "base"); rid = last_run(); n = len(self.f.writes)
        for args in ([], ["--gate-report", "/nonexistent"], ["--gate-report", gate_report(("PASS", "FAIL"))],
                     ["--gate-report", gate_report(("PASS", "UNVERIFIED"))], ["--gate-report", gate_report(age_h=30)]):
            code, out = run1(self.f, "apply", "--phase", "rules", "--resume", rid, *args)
            self.assertNotEqual(code, 0, args); self.assertEqual(len(self.f.writes), n, args)
        code, out = run1(self.f, "apply", "--phase", "rules", "--resume", rid, "--gate-report", gate_report()); self.assertEqual(code, 0, out)
        self.assertTrue([w for w in self.f.writes if "github-sec-rules" in w])
    def test_rules_phase_requires_base(self):
        os.makedirs(os.path.join(D.STATE_DIR, "runs"), exist_ok=True)
        with contextlib.redirect_stdout(io.StringIO()): snap = D.snapshot(D.Gcloud(self.f), D.Report())
        m = D.Manifest.new(snap)
        code, out = run1(self.f, "apply", "--phase", "rules", "--resume", m.data["run"], "--gate-report", gate_report())
        self.assertNotEqual(code, 0); self.assertFalse(self.f.writes)
    def test_phase_is_mandatory(self):
        for mode in ("plan", "apply", "verify"):
            with self.assertRaises(SystemExit): D.main([mode, "--yes"], g=D.Gcloud(self.f))

if __name__ == "__main__":
    unittest.main(verbosity=1)
