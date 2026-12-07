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

FIREBASE_META = {"roles/firebase.sdkAdminServiceAgent": {"firebase.projects.get", "firebasedatabase.instances.update"},
                 "roles/firebaseauth.admin": {"firebaseauth.users.create", "firebaseauth.users.get"},
                 "roles/firebasedatabase.admin": {"firebasedatabase.instances.update", "firebasedatabase.instances.get"}}
PROVISIONED = ["roles/firebase.sdkAdminServiceAgent", "roles/firebaseauth.admin", "roles/firebasedatabase.admin", "roles/iam.serviceAccountTokenCreator"]
ADMIN_PERMS = {"resourcemanager.projects.setIamPolicy", "iam.serviceAccounts.actAs", "iam.serviceAccountKeys.create", "firebase.projects.get"}

def r11_cloud():
    """Shape the owner reported for revision 10: four Firebase-provisioned roles on each Admin SDK account, U1 (the owner,
    running the check) holds Owner and Admin on LIVE, U2 holds Owner."""
    f = observed_cloud()
    for pid, e in ADMINSDK.items():
        for r in PROVISIONED[:3]: f.p[pid]["iam"]["bindings"].append({"role": r, "members": ["serviceAccount:" + e]})
    f.p["darts-scorer-c9db4"]["iam"]["bindings"].append({"role": "roles/admin", "members": ["user:" + ME]})
    f.predef = dict(FIREBASE_META, **{"roles/admin": ADMIN_PERMS})
    return f

def agent_grants(pid, num, day):
    return [{"timestamp": day + "T10:00:00Z", "protoPayload": {"serviceName": "cloudresourcemanager.googleapis.com", "resourceName": "projects/" + pid,
             "authenticationInfo": {"principalEmail": "service-%s@gcp-sa-firebase.iam.gserviceaccount.com" % num},
             "serviceData": {"policyDelta": {"bindingDeltas": [{"action": "ADD", "role": r, "member": "serviceAccount:" + ADMINSDK[pid]} for r in PROVISIONED]}}}}]

def r11_logs(extra_live=(), user_event=True):
    L = {"darts-scorer-staging": agent_grants("darts-scorer-staging", "743665199590", "2026-12-02"),
         "darts-scorer-security": agent_grants("darts-scorer-security", "77242497342", "2026-12-06"),
         "darts-scorer-c9db4": agent_grants("darts-scorer-c9db4", "1060133831533", "2026-11-06") + [
             {"timestamp": "2026-11-06T11:00:00Z", "protoPayload": {"serviceName": "cloudresourcemanager.googleapis.com", "resourceName": "projects/darts-scorer-c9db4",
              "authenticationInfo": {"principalEmail": "second.person@example.org"},
              "serviceData": {"policyDelta": {"bindingDeltas": [{"action": "ADD", "role": "roles/admin", "member": "user:" + ME},
                                                                 {"action": "REMOVE", "role": "roles/owner", "member": "user:" + ME}]}}}}][:1 if user_event else 0] + list(extra_live)}
    return {k: (0, json.dumps(list(reversed(v))), "") for k, v in L.items()}       # gcloud returns newest first

def go(f, audit=False, me=ME, logs=None):
    return VF.run(D.Gcloud(LogCloud(f, logs or {}) if audit else f), me, audit, NOW)

class Verify(unittest.TestCase):
    def test_baseline_admin_sdk_is_eligible_but_never_accepted(self):
        out, code = go(r11_cloud(), True, logs=r11_logs(user_event=False)); self.assertEqual(code, 0, out)
        self.assertEqual(out.count("data criteria MET; eligible for YOUR decision"), 8, out)   # 4 findings + 4 summary lines
        self.assertEqual(out.count("[OWNER]"), 3 * 2 + 3, out)   # T3c and T8 per Admin SDK; U-d, U-e, U-f
        self.assertIn("U1 (you): you (gcloud account): YES", out); self.assertIn("U2: you (gcloud account): no", out)
        self.assertIn("history U1 (you) roles/admin: PREDATES", out); self.assertNotIn("example.org", out); self.assertNotIn(ME, out)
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
        self.assertIn("outside it: roles/editor", stg); self.assertIn("[OWNER] T5 every key is accounted for", stg); self.assertIn("user-managed keys: 1 (ages in days: 17)", stg)
        self.assertIn("[NOT MET] T6 nobody from another project", stg); self.assertIn("[NOT MET] T7 it holds no role in another Darts project", stg)
        self.assertIn("NOT ELIGIBLE", stg); self.assertNotIn("abcdef", out)
    def test_wrong_project_admin_sdk_and_google_agent(self):
        f = cloud(); other = ADMINSDK["darts-scorer-c9db4"]
        f.p["darts-scorer-security"]["iam"]["bindings"].append({"role": "roles/iam.serviceAccountTokenCreator", "members": ["serviceAccount:" + other]})
        out, _ = go(f); self.assertIn("[NOT MET] T2 it is the Firebase Admin SDK account of THIS project (SEC)", out)
    def test_unknown_account_and_incomplete_inventory(self):
        out, code = go(cloud(), me=None); self.assertIn("[OWNER] U-c one of them is the account running this check", out)
        f = cloud(); f.faults = [("projects get-iam-policy darts-scorer-security", (1, "", "ERROR: PERMISSION_DENIED"))]
        out, code = go(f); self.assertEqual(code, 2); self.assertIn("INVENTORY INCOMPLETE", out); self.assertIn("NOT FOUND now", out)
    def test_third_user_is_not_met(self):
        f = cloud(); f.p["darts-scorer-c9db4"]["iam"]["bindings"].append({"role": "roles/editor", "members": ["user:third@example.net"]})
        out, _ = go(f); self.assertIn("[NOT MET] U-a exactly two users", out); self.assertIn("U3:", out); self.assertNotIn("example.net", out)
    def test_audit_labels_only(self):
        e = ADMINSDK["darts-scorer-c9db4"]
        ev = [{"timestamp": "2026-03-01T10:00:00Z", "protoPayload": {"authenticationInfo": {"principalEmail": ME},
               "serviceData": {"policyDelta": {"bindingDeltas": [{"action": "ADD", "role": "roles/owner", "member": "user:second.person@example.org"},
                                                                  {"action": "ADD", "role": "roles/viewer", "member": "user:nobody@x.org"}]}}}},
              {"timestamp": "2026-03-02T10:00:00Z", "protoPayload": {"authenticationInfo": {"principalEmail": "stranger@evil.example"},
               "serviceData": {"policyDelta": {"bindingDeltas": [{"action": "REMOVE", "role": "roles/iam.serviceAccountTokenCreator", "member": "serviceAccount:" + e}]}}}}]
        out, code = go(cloud(), True, logs={"darts-scorer-c9db4": (0, json.dumps(ev), "")}); self.assertEqual(code, 0, out)
        self.assertIn("LIVE: 2 events, 2 relevant", out); self.assertIn("another user", out); self.assertIn("LIVE Admin SDK", out)
        for bad in ("example.org", "evil", "x.org", ME): self.assertNotIn(bad, out)
        out, code = go(cloud(), True, logs={"darts-scorer-staging": (1, "", "PERMISSION_DENIED")}); self.assertEqual(code, 2); self.assertIn("STG: UNKNOWN", out)
    def test_r11_observed_shape(self):
        out, code = go(r11_cloud(), True, logs=r11_logs()); self.assertEqual(code, 0, out)
        self.assertIn("roles/admin: 4 permissions, capabilities over service accounts: actAs, iam-admin, keys", out)
        self.assertEqual(out.count("[MET] T3a every project role is in the Firebase-provisioned set"), 3, out)
        self.assertEqual(out.count("[MET] T3b each role was last granted by a Google-managed service agent"), 3, out)
        self.assertIn("by Google agent gcp-sa-firebase", out); self.assertEqual(out.count("[OWNER] T3c"), 3)
        live = [b for b in out.split("Finding ") if "privileged users" in b][0]
        self.assertIn("U1 (you): you (gcloud account): YES", live); self.assertIn("roles/admin", live)
        self.assertIn("history U1 (you) roles/owner: MISMATCH - held now, but the last logged evidence is REMOVE 2026-11-06", live)
        self.assertIn("[NOT MET] U-g", live); self.assertIn("NOT ELIGIBLE", live)
        self.assertRegex(out, r"2026-11-06  U2 +ADD +roles/admin +-> U1 \(you\)")
        for bad in ("example.org", ME, "firebase-adminsdk-ab12c", "service-1060133831533"): self.assertNotIn(bad, out)
    def test_r11_mismatch_resolved_by_a_later_logged_grant(self):
        later = [{"timestamp": "2026-11-07T09:00:00Z", "protoPayload": {"serviceName": "cloudresourcemanager.googleapis.com", "resourceName": "projects/darts-scorer-c9db4",
                  "authenticationInfo": {"principalEmail": "second.person@example.org"},
                  "serviceData": {"policyDelta": {"bindingDeltas": [{"action": "ADD", "role": "roles/owner", "member": "user:" + ME}]}}}}]
        out, code = go(r11_cloud(), True, logs=r11_logs(later)); live = [b for b in out.split("Finding ") if "privileged users" in b][0]
        self.assertIn("[MET] U-g", live); self.assertIn("history U1 (you) roles/owner: OK", live); self.assertIn("history U2 roles/owner: PREDATES", live)
    def test_r11_role_granted_by_a_user_or_unlogged_or_outside_set_is_not_met(self):
        logs = r11_logs(); ev = json.loads(logs["darts-scorer-staging"][1])
        ev[0]["protoPayload"]["authenticationInfo"]["principalEmail"] = ME                        # a human granted them
        logs["darts-scorer-staging"] = (0, json.dumps(ev), "")
        logs["darts-scorer-security"] = (0, "[]", "")                                            # nothing logged
        f = r11_cloud(); e = ADMINSDK["darts-scorer-c9db4"]
        f.p["darts-scorer-c9db4"]["iam"]["bindings"].append({"role": "roles/firebase.admin", "members": ["serviceAccount:" + e]})
        out, _ = go(f, True, logs=logs); blocks = [(b.split("\n")[0].split("  ")[1], b) for b in out.split("Finding ")[1:]]
        stg = [b for k, b in blocks if k.startswith("STG")][0]; sec = [b for k, b in blocks if k.startswith("SEC")][0]
        live = [b for k, b in blocks if k.startswith("LIVE") and "Admin SDK" in b][0]
        self.assertIn("by U1 (you)", stg); self.assertIn("[NOT MET] T3b", stg)
        self.assertIn("no grant logged", sec); self.assertIn("[NOT MET] T3b", sec)
        self.assertIn("outside it: roles/firebase.admin", live); self.assertIn("[NOT MET] T3a", live)
        out, _ = go(r11_cloud()); self.assertIn("[NOT MET] T3b each role was granted by a Google-managed service agent (needs --audit)", out)
    def test_r11_unknown_role_metadata_stays_unknown_and_incomplete(self):
        f = r11_cloud(); f.predef = {}
        out, code = go(f, True, logs=r11_logs()); self.assertEqual(code, 2, out)
        self.assertIn("roles/admin: UNREADABLE (effect stays UNKNOWN)", out); self.assertIn("UNKNOWN effect", out); self.assertIn("[NOT MET] T6", out)
    def test_r11_escalation_targets_and_workloads(self):
        f = r11_cloud(); pid = "darts-scorer-staging"; e = ADMINSDK[pid]
        comp = "743665199590-compute@developer.gserviceaccount.com"
        f.p[pid]["sas"][comp] = {"description": "", "disabled": False, "keys": [], "iam": {"bindings": []}}
        f.p[pid]["iam"]["bindings"].append({"role": "roles/editor", "members": ["serviceAccount:" + comp]})
        f.p[pid]["apis"] |= {"run.googleapis.com"}; f.workloads = {(pid, "run"): [{"spec": {"template": {"spec": {"serviceAccountName": e}}}}]}
        out, _ = go(f, True, logs=r11_logs()); stg = [b for b in out.split("Finding ") if " STG (" in b.split("\n")[0]][0]
        self.assertIn("Compute Engine default service account (STG) [roles/editor]", stg); self.assertIn("[NOT MET] T9", stg)
        self.assertIn("github-stg-hosting, github-stg-rules, github-stg-verify", stg)
        self.assertIn("run: 1 of 1", stg); self.assertIn("[NOT MET] T10", stg)
        sec = [b for b in out.split("Finding ") if " SEC (" in b.split("\n")[0]][0]
        self.assertIn("github-security-deployer [", sec); self.assertIn("[MET] T9", sec)
        f = r11_cloud(); f.p[pid]["apis"] |= {"cloudfunctions.googleapis.com"}; f.faults = [("functions list --project " + pid, (1, "", "ERROR: PERMISSION_DENIED"))]
        out, code = go(f, True, logs=r11_logs()); self.assertEqual(code, 2); self.assertIn("functions list unreadable", out)
    def test_r11_audit_limit_and_account_scope(self):
        logs = r11_logs(); logs["darts-scorer-c9db4"] = (0, json.dumps([{"timestamp": "2026-01-01T00:00:00Z", "protoPayload": {}}] * VF.AUDIT_LIMIT), "")
        out, code = go(r11_cloud(), True, logs=logs); self.assertEqual(code, 2); self.assertIn("limit reached", out)
    def test_r11_gate_treats_admin_and_writer_as_privileged(self):
        f = observed_cloud(); P = f.p["darts-scorer-c9db4"]
        before = D.privileged_user_set(P)
        P["iam"]["bindings"].append({"role": "roles/admin", "members": ["user:" + ME]})
        self.assertNotEqual(D.privileged_user_set(P), before, "an Admin grant changes the privileged-users id (fresh review)")
        P["iam"]["bindings"].append({"role": "roles/writer", "members": ["serviceAccount:x@darts-scorer-c9db4.iam.gserviceaccount.com"]})
        rows, _ = D.relevant_findings("prod", "darts-scorer-c9db4", P)
        self.assertTrue(any(c == "c" and "roles/writer" in w for c, _i, w in rows), rows)
    def test_help(self):
        o = io.StringIO()
        with contextlib.redirect_stdout(o), self.assertRaises(SystemExit) as cm: VF.main(["--help"])
        self.assertEqual(cm.exception.code, 0); self.assertIn("READ-ONLY", o.getvalue())

if __name__ == "__main__":
    unittest.main()
