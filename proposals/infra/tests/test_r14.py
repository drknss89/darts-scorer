"""Revision 14: provenance vs observations, request.member invitations, exact timestamps, id transitions, O3 reason."""
import json, os, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "inspect"), os.path.join(HERE, "..", "setup"), HERE]
os.environ.setdefault("DARTS_INFRA_DIR", tempfile.mkdtemp())
import verify_findings as VF, darts_infra as D
from test_verify import r11_cloud, go, ME, ADMINSDK, PROVISIONED
from test_history import oh, U2, LIVE
from test_ownership import e, seq, vlogs, u1_owner, ug, NUM
AGENT = "service-%s@gcp-sa-firebase.iam.gserviceaccount.com"
NUMS = {"darts-scorer-staging": "743665199590", "darts-scorer-security": "77242497342", LIVE: NUM}

def grant(pid, ts, actor=None, roles=PROVISIONED, action="ADD", policy=None):
    x = e(ts, "SetIamPolicy", actor or AGENT % NUMS[pid], project=pid,
          deltas=[(action, r, "serviceAccount:" + ADMINSDK[pid]) for r in roles])
    if policy is not None: x["protoPayload"]["response"] = {"bindings": policy}
    return x

def full_policy(pid, with_sdk=True, extra_owner=()):
    b = [{"role": "roles/owner", "members": ["user:" + ME] + ["user:" + u for u in extra_owner]}]
    if with_sdk: b += [{"role": r, "members": ["serviceAccount:" + ADMINSDK[pid]]} for r in PROVISIONED]
    return b

def human_change(pid, ts, actor=ME, with_sdk=True):
    """An unrelated human policy change (adds a viewer) whose recorded response policy still contains the Admin SDK roles."""
    x = e(ts, "SetIamPolicy", actor, project=pid, deltas=[("ADD", "roles/viewer", "user:viewer.person@example.net")])
    x["protoPayload"]["response"] = {"bindings": full_policy(pid, with_sdk) + [{"role": "roles/viewer", "members": ["user:viewer.person@example.net"]}]}
    return x

def logs(per):
    base = {p: [grant(p, d + "T10:00:00.000Z")] for p, d in (("darts-scorer-staging", "2026-12-02"), ("darts-scorer-security", "2026-12-06"),
                                                          (LIVE, "2026-11-06"))}
    for p, extra in per.items(): base[p] = extra if isinstance(extra, list) and extra and extra[0] == "REPLACE" and extra.pop(0) else base[p] + extra
    return {k: (0, json.dumps(list(reversed(v))), "") for k, v in base.items()}

def block(out, env):
    return [b for b in out.split("Finding ")[1:] if (" %s (" % env) in b.split("\n")[0] and "Admin SDK" in b][0]

M = lambda: [x if x["protoPayload"].get("request") is None else
             dict(x, protoPayload=dict(x["protoPayload"], request={"member": "user:" + x["protoPayload"]["request"]["projectOwnerInvitee"]}))
             for x in seq()]

class Provenance(unittest.TestCase):
    def test_google_add_then_unrelated_human_changes_keeps_provenance(self):
        L = logs({"darts-scorer-staging": [human_change("darts-scorer-staging", "2026-12-03T08:00:00Z"),
                                           human_change("darts-scorer-staging", "2026-12-04T08:00:00.5Z", actor=U2)]})
        out, code = go(r11_cloud(), True, logs=L); self.assertEqual(code, 0, out); b = block(out, "STG")
        self.assertIn("[MET] T3b", b, "a recorded policy must not re-attribute the grant to the human who changed something else")
        self.assertIn("ADD 2026-12-02T10:00:00.000Z by Google agent gcp-sa-firebase; 2 later recorded policies consistent", b)
    def test_removal_and_regrant_by_a_different_actor(self):
        L = logs({"darts-scorer-security": [grant("darts-scorer-security", "2026-12-06T11:00:00Z", ME, action="REMOVE"),
                                            grant("darts-scorer-security", "2026-12-06T11:05:00Z", ME)]})
        b = block(go(r11_cloud(), True, logs=L)[0], "SEC"); self.assertIn("[NOT MET] T3b", b); self.assertIn("ADD 2026-12-06T11:05:00Z by U1 (you)", b)
        L = logs({"darts-scorer-security": [grant("darts-scorer-security", "2026-12-06T11:00:00Z", ME, action="REMOVE"),
                                            grant("darts-scorer-security", "2026-12-06T11:05:00Z")]})
        self.assertIn("[MET] T3b", block(go(r11_cloud(), True, logs=L)[0], "SEC"), "a genuine re-grant by the Google agent is fine")
    def test_unlogged_removal_or_regrant_is_a_contradiction(self):
        L = logs({LIVE: [human_change(LIVE, "2026-11-07T08:00:00Z", with_sdk=False)]})           # ABSENT, no REMOVE logged
        b = block(go(r11_cloud(), True, logs=L)[0], "LIVE"); self.assertIn("[NOT MET] T3b", b); self.assertIn("shows ABSENT but the last logged change ADD", b)
        L = logs({LIVE: [human_change(LIVE, "2026-11-07T08:00:00Z", with_sdk=False), human_change(LIVE, "2026-11-08T08:00:00Z")]})
        self.assertIn("[NOT MET] T3b", block(go(r11_cloud(), True, logs=L)[0], "LIVE"), "re-appearing without a logged ADD stays a contradiction")
    def test_same_instant_conflicts(self):
        t = "2026-12-02T10:00:00.000Z"
        L = logs({"darts-scorer-staging": [grant("darts-scorer-staging", t, ME, action="REMOVE")]})
        b = block(go(r11_cloud(), True, logs=L)[0], "STG"); self.assertIn("opposite changes at the same instant", b); self.assertIn("[NOT MET] T3b", b)
        L = logs({"darts-scorer-staging": [grant("darts-scorer-staging", t, ME)]})
        b = block(go(r11_cloud(), True, logs=L)[0], "STG"); self.assertIn("changes by different actors at the same instant", b); self.assertIn("[NOT MET] T3b", b)
    def test_missing_or_incomplete_evidence(self):
        L = logs({"darts-scorer-staging": ["REPLACE"]})
        b = block(go(r11_cloud(), True, logs=L)[0], "STG"); self.assertIn("no grant logged", b); self.assertIn("[NOT MET] T3b", b)
        bad = grant("darts-scorer-security", "06/12/2026 10:00"); L = logs({"darts-scorer-security": [bad]})
        out, code = go(r11_cloud(), True, logs=L); self.assertEqual(code, 2); self.assertIn("entries without valid timestamps", out)
        L = logs({}); L[LIVE] = (1, "", "ERROR: PERMISSION_DENIED")
        out, code = go(r11_cloud(), True, logs=L); self.assertEqual(code, 2); self.assertIn("[NOT MET] T3b", block(out, "LIVE"))

class Invitations(unittest.TestCase):
    def test_request_member_sequence_is_explained(self):
        s = M(); out, code = oh(r11_cloud(), s); self.assertEqual(code, 0, out)
        self.assertIn("EXPLAINED (last change ACCEPT 2026-11-06T09:06:49", u1_owner(out))
        self.assertNotIn("identifiable invitees", out); self.assertIn("U2 roles/owner: held now=yes; NO EVIDENCE", out)
        out, code = go(r11_cloud(), True, logs=vlogs(s)); self.assertEqual(code, 0, out); self.assertIn("[MET] U-g", ug(out))
        self.assertNotIn("U2 roles/owner: MISMATCH", out, "sending an invitation is not an ownership event for the sender")
        x = M(); x[6]["protoPayload"]["request"] = {"member": ME}                        # without the user: prefix
        self.assertIn("EXPLAINED (last change ACCEPT", u1_owner(oh(r11_cloud(), x)[0]))
    def test_failed_acceptance_with_member_schema(self):
        x = M(); x[7]["protoPayload"]["status"] = {"code": 9, "message": "FAILED_PRECONDITION"}
        out, _ = oh(r11_cloud(), x); self.assertIn("UNEXPLAINED (last change REMOVE 2026-11-06T09:02:03", u1_owner(out))
        self.assertIn("[NOT MET] U-g", ug(go(r11_cloud(), True, logs=vlogs(x))[0]))
    def test_duplicate_and_ambiguous(self):
        x = M() + [e("2026-11-06T09:07:30Z", "AcceptProjectOwnership", ME)]             # second acceptance, no new invite
        out, _ = oh(r11_cloud(), x); self.assertIn("UNEXPLAINED (ambiguous ownership event at 2026-11-06T09:07:30", u1_owner(out))
        x = M(); x[6]["protoPayload"]["request"] = {"member": "user:" + ME, "projectOwnerInvitee": U2}   # fields disagree
        self.assertIn("UNEXPLAINED (ambiguous ownership event", u1_owner(oh(r11_cloud(), x)[0]))
        x = M(); x[6]["protoPayload"]["request"] = {"member": "user:" + U2}                 # invite for someone else
        self.assertIn("UNEXPLAINED (ambiguous ownership event", u1_owner(oh(r11_cloud(), x)[0]))
    def test_exact_subsecond_order(self):
        x = M(); x[6]["timestamp"] = "2026-11-06T09:06:48.5Z"; x[7]["timestamp"] = "2026-11-06T09:06:48.50001Z"
        self.assertIn("EXPLAINED (last change ACCEPT 2026-11-06T09:06:48.50001", u1_owner(oh(r11_cloud(), x)[0]),
                      "0.50001 s is after 0.5 s although the string sorts first")
        x = M(); x[6]["timestamp"] = x[7]["timestamp"] = "2026-11-06T09:06:49.000Z"   # same instant: no ordering invented
        self.assertIn("UNEXPLAINED (ambiguous ownership event", u1_owner(oh(r11_cloud(), x)[0]))
        self.assertLess(VF.ts_key("2026-11-06T09:06:48.5Z"), VF.ts_key("2026-11-06T09:06:48.50001Z"))
        self.assertEqual(VF.ts_key("2026-11-06T04:06:48-05:00"), VF.ts_key("2026-11-06T09:06:48Z")); self.assertIsNone(VF.ts_key("yesterday"))

class Fingerprints(unittest.TestCase):
    def test_admin_rule_change_is_an_expected_transition(self):
        f = r11_cloud(); P = f.p[LIVE]
        old = D.finding_id(LIVE, "project", "privileged-users", D.privileged_user_set(P, VF.RULE_R10_PRIV), None)
        VF.PREVIOUS_IDS = {old: "prod"}
        try:
            out, _ = go(f, True, logs=vlogs(M()))
            self.assertIn("rows added by the rule change: U1 (you) roles/admin", out)
            self.assertIn("previous id %s: EXPECTED fingerprint change" % old, out)
            new = D.finding_id(LIVE, "project", "privileged-users", D.privileged_user_set(P), None)
            self.assertNotEqual(old, new); self.assertIn("current id %s" % new, out)
            P["iam"]["bindings"].append({"role": "roles/owner", "members": ["user:third@example.net"]})   # a real change
            out, _ = go(f, True, logs=vlogs(M())); self.assertIn("previous id %s: NOT reproduced" % old, out); self.assertNotIn("example.net", out)
        finally: VF.PREVIOUS_IDS = {"4863c61ea10d": "prod"}
    def test_token_creator_ids_are_stable(self):
        f = r11_cloud(); a = [x[1] for x in D.relevant_findings("stg", "darts-scorer-staging", f.p["darts-scorer-staging"])[0]]
        f.p["darts-scorer-staging"]["iam"]["bindings"].append({"role": "roles/viewer", "members": ["user:v@example.net"]})
        self.assertEqual(a, [x[1] for x in D.relevant_findings("stg", "darts-scorer-staging", f.p["darts-scorer-staging"])[0]])

if __name__ == "__main__":
    unittest.main()
