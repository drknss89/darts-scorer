"""Tests for inspect/ownership_history.py and the revision-12 reconciliation fixes."""
import contextlib, io, json, os, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "inspect"), os.path.join(HERE, "..", "setup"), HERE]
os.environ.setdefault("DARTS_INFRA_DIR", tempfile.mkdtemp())
import ownership_history as OH, verify_findings as VF, darts_infra as D
from test_verify import r11_cloud, r11_logs, go, ME, LogCloud
LIVE = "darts-scorer-c9db4"; U2 = "second.person@example.org"

def ev(ts, method, svc="cloudresourcemanager.googleapis.com", actor=U2, deltas=None, policy=None, where="serviceData", extra=None):
    pp = {"methodName": method, "serviceName": svc, "resourceName": "projects/" + LIVE, "authenticationInfo": {"principalEmail": actor}}
    if deltas is not None: pp[where] = {"policyDelta": {"bindingDeltas": [{"action": a, "role": r, "member": m} for a, r, m in deltas]}}
    if policy is not None: pp["response"] = {"bindings": [{"role": r, "members": ms} for r, ms in policy.items()]}
    if extra: pp.update(extra)
    return {"timestamp": ts, "protoPayload": pp}

NOV6 = ev("2026-11-06T11:00:00Z", "SetIamPolicy", deltas=[("ADD", "roles/admin", "user:" + ME), ("REMOVE", "roles/owner", "user:" + ME)])

class Hist(LogCloud):
    def __init__(self, f, act, sysev=None, asset=None):
        super().__init__(f, {}); self.act, self.sysev, self.asset = act, sysev or [], asset
    def __call__(self, args):
        if args[0] == "logging":
            flt = args[2]
            if "system_event" in flt: return (0, json.dumps(self.sysev), "") if self.sysev is not None else (1, "", "ERROR")
            return (0, json.dumps(self.act), "") if self.act is not None else (1, "", "ERROR: PERMISSION_DENIED")
        if args[:2] == ["asset", "get-history"]: return (0, json.dumps(self.asset), "")
        return self.f(args)

def oh(f, act, **kw):
    return OH.run(D.Gcloud(Hist(f, act, **kw)), "live", "2026-11-01", ME)

class History(unittest.TestCase):
    def test_unexplained_when_only_the_removal_is_logged(self):
        out, code = oh(r11_cloud(), [NOV6]); self.assertEqual(code, 0, out)
        self.assertIn("U1 (you) roles/owner: held now=yes; UNEXPLAINED (last change REMOVE 2026-11-06", out)
        self.assertIn("U1 (you) roles/admin: held now=yes; EXPLAINED", out)
        self.assertIn("U2 roles/owner: held now=yes; NO EVIDENCE", out)
        self.assertIn("not enabled; this tool does not enable it", out)
        for bad in (ME, U2, "example.org"): self.assertNotIn(bad, out)
    def test_other_service_full_policy_and_case_explain_it(self):
        later = ev("2026-11-08T09:00:00Z", "SetIamPolicy", svc="firebase.googleapis.com", actor=ME,
                   policy={"roles/owner": ["user:" + ME.upper(), "user:" + U2], "roles/admin": ["user:" + ME]})
        out, _ = oh(r11_cloud(), [NOV6, later])
        self.assertIn("firebase.googleapis.com", out); self.assertIn("recorded: U1 (you) owner=yes", out)
        # revision 14: a recorded policy is an OBSERVATION; PRESENT after a logged REMOVE with no logged re-grant is a
        # contradiction (an unlogged re-grant), never an explanation
        self.assertIn("U1 (you) roles/owner: held now=yes; UNEXPLAINED (policy at 2026-11-08T09:00:00", out)
        self.assertIn("shows PRESENT but the last logged change REMOVE 2026-11-06", out)
    def test_invitation_like_entries_are_shown_but_do_not_explain(self):
        inv = ev("2026-11-07T08:00:00Z", "AcceptProjectInvitation", svc="cloudresourcemanager.googleapis.com", actor=ME,
                 extra={"request": {"invitee": ME}})
        out, _ = oh(r11_cloud(), [NOV6, inv])
        self.assertIn("AcceptProjectInvitation", out); self.assertIn("names U1 (you)", out); self.assertIn("UNEXPLAINED", out)
        sys_e = ev("2026-11-07T08:00:01Z", "SomeSystemThing", svc="iam.googleapis.com", actor="")
        out, _ = oh(r11_cloud(), [NOV6], sysev=[sys_e]); self.assertIn("system_event", out); self.assertNotIn("SomeSystemThing", out)
    def test_metadata_location_delta(self):
        later = ev("2026-11-09T09:00:00Z", "SetIamPolicy", where="metadata", deltas=[("ADD", "roles/owner", "user:" + ME)])
        out, _ = oh(r11_cloud(), [NOV6, later]); self.assertIn("EXPLAINED (last change ADD 2026-11-09", out)
    def test_asset_history_only_if_already_enabled(self):
        f = r11_cloud(); f.p[LIVE]["apis"].add("cloudasset.googleapis.com")
        win = [{"window": {"startTime": "2026-11-06T11:00:00Z"}, "asset": {"iamPolicy": {"bindings": [{"role": "roles/owner", "members": ["user:" + U2]}]}}},
               {"window": {"startTime": "2026-11-07T10:00:00Z"}, "asset": {"iamPolicy": {"bindings": [{"role": "roles/owner", "members": ["user:" + U2, "user:" + ME]}]}}}]
        out, code = oh(f, [NOV6], asset=win); self.assertEqual(code, 0)
        self.assertIn("from 2026-11-07T10:00:00: U1 (you) owner=yes", out); self.assertIn("from 2026-11-06T11:00:00: U1 (you) owner=no", out)
    def test_incomplete(self):
        out, code = oh(r11_cloud(), None); self.assertEqual(code, 2); self.assertIn("activity log: unreadable", out)
        out, code = oh(r11_cloud(), [NOV6] * OH.LIMIT); self.assertEqual(code, 2); self.assertIn("limit", out)
    def test_help_and_bad_since(self):
        o = io.StringIO()
        with contextlib.redirect_stdout(o), self.assertRaises(SystemExit) as cm: OH.main(["--help"])
        self.assertEqual(cm.exception.code, 0); self.assertIn("READ-ONLY", o.getvalue())
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as cm: OH.main(["--since", "yesterday"])
        self.assertEqual(cm.exception.code, 2)

class Reconcile(unittest.TestCase):
    def logs_with(self, *extra):
        return r11_logs(extra_live=extra)
    def test_case_insensitive_and_metadata_deltas(self):
        later = ev("2026-11-07T09:00:00Z", "SetIamPolicy", where="metadata", deltas=[("ADD", "roles/owner", "user:" + ME.upper())])
        out, _ = go(r11_cloud(), True, logs=self.logs_with(later))
        self.assertIn("history U1 (you) roles/owner: OK", out); self.assertIn("[MET] U-g", out)
    def test_same_timestamp_conflict_is_mismatch(self):
        tie = ev("2026-11-06T11:00:00Z", "SetIamPolicy", deltas=[("ADD", "roles/owner", "user:" + ME)])
        out, _ = go(r11_cloud(), True, logs=self.logs_with(tie))
        self.assertIn("roles/owner: MISMATCH - opposite changes at the same instant 2026-11-06T11:00:00", out); self.assertIn("[NOT MET] U-g", out)
    def test_distinct_principals_not_bindings(self):
        out, _ = go(r11_cloud(), True, logs=r11_logs())
        live = [b for b in out.split("Finding ") if " LIVE (" in b.split("\n")[0] and "Admin SDK" in b][0]
        self.assertIn("2 actAs user (3 bindings)", live, "U1 holds Owner and Admin: two users, three bindings")

if __name__ == "__main__":
    unittest.main()
