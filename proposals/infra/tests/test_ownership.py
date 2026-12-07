"""Revision 13: strict reconciliation of project ownership invitations and acceptances (LIVE, 2026-11-06)."""
import json, os, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "inspect"), os.path.join(HERE, "..", "setup"), HERE]
os.environ.setdefault("DARTS_INFRA_DIR", tempfile.mkdtemp())
import ownership_history as OH, verify_findings as VF, darts_infra as D
from test_verify import r11_cloud, agent_grants, go, ME
from test_history import oh, U2, LIVE
NUM = "1060133831533"

def e(ts, method, actor, request=None, project=LIVE, status=None, severity="NOTICE", resource_name=True, deltas=None):
    pp = {"methodName": method, "serviceName": "cloudresourcemanager.googleapis.com", "authenticationInfo": {"principalEmail": actor}}
    if resource_name: pp["resourceName"] = "projects/" + project
    if request is not None: pp["request"] = request
    if status is not None: pp["status"] = status
    if deltas: pp["serviceData"] = {"policyDelta": {"bindingDeltas": [{"action": a, "role": r, "member": m} for a, r, m in deltas]}}
    return {"timestamp": ts, "severity": severity, "resource": {"type": "project", "labels": {"project_id": project}}, "protoPayload": pp}

def seq():
    """The sequence the owner found (times 2026-11-06, UTC as reported)."""
    d = "2026-11-06T"
    return [e(d + "03:31:48.100Z", "CreateProject", U2),
            e(d + "08:57:46.200Z", "InsertProjectOwnershipInviteForPantheon", U2, {"projectOwnerInvitee": ME}),
            e(d + "08:57:46.300Z", "InsertProjectOwnershipInvite", U2, {"projectOwnerInvitee": ME}),
            e(d + "08:58:13.000Z", "AcceptProjectOwnership", ME),
            e(d + "09:02:03.000Z", "SetIamPolicy", U2, deltas=[("ADD", "roles/admin", "user:" + ME), ("REMOVE", "roles/owner", "user:" + ME)]),
            e(d + "09:06:31.000Z", "CheckInvitationRequired", U2),
            e(d + "09:06:48.000Z", "InsertProjectOwnershipInvite", U2, {"projectOwnerInvitee": ME}),
            e(d + "09:06:49.000Z", "AcceptProjectOwnership", ME)]

def with_(entries, i=None, new=None, drop=()):
    s = [x for k, x in enumerate(entries) if k not in drop]
    if i is not None: s[i] = new
    return s

def vlogs(live):
    L = {"darts-scorer-staging": agent_grants("darts-scorer-staging", "743665199590", "2026-12-02"),
         "darts-scorer-security": agent_grants("darts-scorer-security", "77242497342", "2026-12-06"),
         "darts-scorer-c9db4": agent_grants(LIVE, NUM, "2026-11-06") + live}
    return {k: (0, json.dumps(list(reversed(v))), "") for k, v in L.items()}

def u1_owner(out): return [l for l in out.splitlines() if l.strip().startswith("U1 (you) roles/owner")][0]
def ug(out): return [l for l in out.splitlines() if "U-g" in l][0]

class Ownership(unittest.TestCase):
    def test_exact_owner_sequence_is_explained(self):
        out, code = oh(r11_cloud(), seq()); self.assertEqual(code, 0, out)
        self.assertIn("EXPLAINED (last change ACCEPT 2026-11-06T09:06:49", u1_owner(out))
        self.assertIn("ACCEPT Owner U1 (you) (accepted invite of 2026-11-06T09:06:48", out)
        self.assertIn("ACCEPT Owner U1 (you) (accepted invite of 2026-11-06T08:57:46", out)
        self.assertIn("U2 roles/owner: held now=yes; NO EVIDENCE", out)
        out, code = go(r11_cloud(), True, logs=vlogs(seq())); self.assertEqual(code, 0, out)
        self.assertIn("[MET] U-g", ug(out)); self.assertIn("history U1 (you) roles/owner: OK - held now; last logged change ACCEPT 2026-11-06T09:06:49", out)
        self.assertIn("AcceptProjectOwnership: accepted invite of 2026-11-06T09:06:48", out)
        for bad in (ME, U2, "example.org"): self.assertNotIn(bad, out)
    def test_failed_acceptance_counts_for_nothing(self):
        for bad in (e("2026-11-06T09:06:49.000Z", "AcceptProjectOwnership", ME, status={"code": 7, "message": "PERMISSION_DENIED"}),
                    e("2026-11-06T09:06:49.000Z", "AcceptProjectOwnership", ME, severity="ERROR")):
            s = with_(seq(), 7, bad)
            out, _ = oh(r11_cloud(), s); self.assertIn("UNEXPLAINED (last change REMOVE", u1_owner(out)); self.assertIn("failed", out)
            out, _ = go(r11_cloud(), True, logs=vlogs(s)); self.assertIn("[NOT MET] U-g", ug(out))
    def test_unrelated_project_or_principal(self):
        s = with_(seq(), 7, e("2026-11-06T09:06:49.000Z", "AcceptProjectOwnership", ME, project="some-other-project"))
        out, _ = oh(r11_cloud(), s); self.assertIn("UNEXPLAINED (last change REMOVE", u1_owner(out)); self.assertIn("other or unknown project", out)
        s = with_(seq(), 7, e("2026-11-06T09:06:49.000Z", "AcceptProjectOwnership", U2))
        out, _ = oh(r11_cloud(), s); self.assertIn("UNEXPLAINED (last change REMOVE", u1_owner(out))
        s = with_(seq(), 6, e("2026-11-06T09:06:48.000Z", "InsertProjectOwnershipInvite", U2, {"projectOwnerInvitee": "someone@else.example"}))
        out, _ = oh(r11_cloud(), s); self.assertIn("UNEXPLAINED (ambiguous ownership event", u1_owner(out))
    def test_acceptance_without_a_fresh_invite_is_ambiguous(self):
        s = with_(seq(), drop=(6,))                       # second invite missing: the first one was already consumed
        out, _ = oh(r11_cloud(), s); self.assertIn("UNEXPLAINED (ambiguous ownership event", u1_owner(out))
        out, _ = go(r11_cloud(), True, logs=vlogs(s)); self.assertIn("[NOT MET] U-g", ug(out)); self.assertIn("ambiguous ownership event", out)
        s = with_(seq(), 6, e("2026-11-06T09:06:49.000Z", "InsertProjectOwnershipInvite", U2, {"projectOwnerInvitee": ME}))  # same instant
        out, _ = oh(r11_cloud(), s); self.assertIn("UNEXPLAINED (ambiguous ownership event", u1_owner(out))
    def test_unidentifiable_or_double_invitee(self):
        for req in ({}, {"projectOwnerInvitee": [ME, U2]}, {"a": {"projectOwnerInvitee": ME}, "b": {"inviteeEmail": U2}}):
            s = with_(seq(), 6, e("2026-11-06T09:06:48.000Z", "InsertProjectOwnershipInvite", U2, req))
            out, _ = oh(r11_cloud(), s); self.assertIn("UNEXPLAINED", u1_owner(out), req)
    def test_invitee_field_must_match_the_actor(self):
        s = with_(seq(), 7, e("2026-11-06T09:06:49.000Z", "AcceptProjectOwnership", ME, {"projectOwnerInvitee": U2}))
        out, _ = oh(r11_cloud(), s); self.assertIn("UNEXPLAINED (ambiguous ownership event", u1_owner(out))
    def test_cancelled_invite_then_acceptance(self):
        s = seq()[:7] + [e("2026-11-06T09:06:48.500Z", "DeleteProjectOwnershipInvite", U2, {"projectOwnerInvitee": ME}), seq()[7]]
        out, _ = oh(r11_cloud(), s); self.assertIn("invite(s) cancelled", out); self.assertIn("UNEXPLAINED (ambiguous ownership event", u1_owner(out))
    def test_subsequent_revocation_or_unknown_ownership_event_overrides(self):
        later = e("2026-11-06T09:10:00.000Z", "SetIamPolicy", U2, deltas=[("REMOVE", "roles/owner", "user:" + ME)])
        out, _ = oh(r11_cloud(), seq() + [later]); self.assertIn("UNEXPLAINED (last change REMOVE 2026-11-06T09:10", u1_owner(out))
        out, _ = go(r11_cloud(), True, logs=vlogs(seq() + [later])); self.assertIn("[NOT MET] U-g", ug(out))
        odd = e("2026-11-06T09:12:00.000Z", "TransferProjectOwnership", U2, {"projectOwnerInvitee": ME})
        out, _ = oh(r11_cloud(), seq() + [odd]); self.assertIn("UNEXPLAINED (ambiguous ownership event", u1_owner(out))
    def test_structure_dump_has_no_values(self):
        out, _ = OH.run(D.Gcloud(__import__("test_history").Hist(r11_cloud(), seq())), "live", "2026-11-01", ME, True)
        st = out.split("STRUCTURE")[1]
        self.assertIn("protoPayload.request.projectOwnerInvitee=<U1>", st); self.assertIn("resource.labels.project_id=<project-id>", st)
        self.assertIn("protoPayload.authenticationInfo.principalEmail=<U2>", st)
        for bad in (ME, U2, "example.org"): self.assertNotIn(bad, out)

if __name__ == "__main__":
    unittest.main()
