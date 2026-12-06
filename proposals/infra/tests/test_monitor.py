"""Revision 4 tests for the read-only deployment monitor (owner decision D5) against the 127.0.0.1 mock."""
import base64, datetime, json, os, sys, unittest
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(HERE, "..", "ci"), HERE]
from test_recovery import GitHubDB, capture, FINAL, TRANS, DENY, marked
import deploy_monitor as DM, rules_deploy as RD

FILES = DM.FILES
def ago(minutes): return (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%SZ")

class Monitor(GitHubDB, unittest.TestCase):
    def setUp(self):
        GitHubDB.setUp(self)
        self.heads = {}; self.site = {}; self.wruns = []; self.preview = []
        for i, t in enumerate(DM.TARGETS):
            b = t["branch"]
            if b in self.heads: continue
            sha = ("%x" % (i + 10)) * 40; sha = sha[:40]; self.heads[b] = (sha, ago(600))
            for f in FILES: self.files[(f, sha)] = "%s@%s" % (f, b)
            self.files[("rules/deploy-target.json", sha)] = json.dumps({"env": "x", "file": "rules/database.rules.final.json"})
            self.files[("rules/database.rules.final.json", sha)] = FINAL
            self.serve(b, sha)
        self.live["text"] = FINAL
        self.m.on("GET", r"/gh/repos/drknss89/darts-scorer/branches/(.+)", lambda m, b, q: (200, {"commit": {"sha": self.heads[m.group(1).replace("%2F", "/")][0],
                  "commit": {"committer": {"date": self.heads[m.group(1).replace("%2F", "/")][1]}}}}))
        def runs(m, b, q):
            br = q.get("branch", [""])[0]; hs = q.get("head_sha", [None])[0]
            return 200, {"workflow_runs": [r for r in self.wruns if r["head_branch"] == br and (hs is None or r["head_sha"] == hs)]}
        self.m.on("GET", r"/gh/repos/drknss89/darts-scorer/actions/runs", runs)
        self.m.on("GET", r"/site/([^/]+)/(.+)", lambda m, b, q: (200, self.site[(m.group(1), m.group(2))].encode())
                  if (m.group(1), m.group(2)) in self.site else (404, {}))
        def deps(m, b, q):   # environment-filtered: Hosting preview deployment vs rules deployments
            env = q.get("environment", [""])[0]
            if env == "stg-hosting-preview": return 200, [{"id": 900, "sha": "x" * 40, "creator": {"login": "github-actions[bot]"}}]
            return 200, []
        self.m.on("GET", r"/gh/repos/drknss89/darts-scorer/deployments", deps)
        self.m.on("GET", r"/gh/repos/drknss89/darts-scorer/deployments/900/statuses",
                  lambda m, b, q: (200, [{"state": "success", "environment_url": "https://darts-scorer-staging--security-v1-abc123.web.app"}]))
        self.m.on("GET", r"/site/preview/(.+)", lambda m, b, q: (200, self.site[("staging_security-hardening-v1", m.group(1))].encode()))
    def serve(self, branch, sha):
        for f in FILES: self.site[(branch.replace("/", "_"), f)] = self.files[(f, sha)]
    def push(self, branch, minutes_ago=600):
        sha = ("%040x" % (abs(hash(branch + str(minutes_ago))) % 16 ** 40)); self.heads[branch] = (sha, ago(minutes_ago))
        for f in FILES: self.files[(f, sha)] = "%s@%s new" % (f, branch)
        self.files[("rules/deploy-target.json", sha)] = json.dumps({"env": "x", "file": "rules/database.rules.final.json"})
        self.files[("rules/database.rules.final.json", sha)] = FINAL
        return sha
    def run_(self, branch, sha, wf, status="completed", concl=None, minutes_ago=5):
        self.wruns.append({"id": len(self.wruns) + 1, "head_branch": branch, "head_sha": sha, "path": wf, "status": status, "conclusion": concl,
                           "created_at": ago(minutes_ago), "run_attempt": 1})
    def mon(self):
        code, out = capture(DM.main, []); return code, {l.split("|")[1].strip(): l.split("|")[3].strip().strip("*") for l in out.splitlines() if l.startswith("| ") and "`" in l}, out

    def test_all_as_expected(self):
        code, st, out = self.mon(); self.assertEqual(code, 0, out); self.assertEqual(set(st.values()), {"OK"}, st)
    def test_cancelled_superseded_run_is_reported_not_redeployed(self):
        sha = self.push("staging/live"); self.run_("staging/live", sha, ".github/workflows/stg-hosting.yml", concl="cancelled")
        code, st, out = self.mon(); self.assertEqual(code, 1); self.assertEqual(st["STG permanent site"], "CANCELLED")
        self.assertIn("re-run or re-push", out)
        self.assertEqual([c for c in self.m.log if c[0] != "GET"], [], "monitor never writes, dispatches or re-runs")
    def test_missed_just_pushed_deploying_stuck_failed_mismatch(self):
        sha = self.push("staging/live"); self.assertEqual(self.mon()[1]["STG permanent site"], "MISSED")
        sha = self.push("staging/live", minutes_ago=3); c, st, _ = self.mon(); self.assertEqual(st["STG permanent site"], "JUST_PUSHED"); self.assertEqual(c, 0)
        self.run_("staging/live", sha, ".github/workflows/stg-hosting.yml", status="in_progress"); c, st, _ = self.mon()
        self.assertEqual(st["STG permanent site"], "DEPLOYING"); self.assertEqual(c, 0)
        self.wruns = []; self.run_("staging/live", sha, ".github/workflows/stg-hosting.yml", status="queued", minutes_ago=300)
        self.assertEqual(self.mon()[1]["STG permanent site"], "STUCK")
        self.wruns = []; self.run_("staging/live", sha, ".github/workflows/stg-hosting.yml", concl="failure"); self.assertEqual(self.mon()[1]["STG permanent site"], "FAILED")
        self.wruns = []; self.run_("staging/live", sha, ".github/workflows/stg-hosting.yml", concl="success"); self.assertEqual(self.mon()[1]["STG permanent site"], "MISMATCH")
    def test_preview_url_comes_from_the_recorded_deployment(self):
        sha = self.push("staging/security-hardening-v1"); self.files[("rules/database.rules.final.json", sha)] = FINAL
        self.run_("staging/security-hardening-v1", sha, ".github/workflows/stg-hosting.yml", concl="cancelled")
        st = self.mon()[1]; self.assertEqual(st["STG preview channel"], "CANCELLED")
    def test_rules_pending_approval_is_expected(self):
        self.live["text"] = TRANS
        sha = self.heads["security-hardening-v1"][0]
        self.run_("security-hardening-v1", sha, ".github/workflows/rules.yml", status="waiting")
        self.run_("staging/security-hardening-v1", self.heads["staging/security-hardening-v1"][0], ".github/workflows/rules.yml", status="waiting")
        code, st, out = self.mon(); self.assertEqual(st["SEC rules"], "PENDING_APPROVAL"); self.assertEqual(code, 0, out)
    def test_rules_failed_or_marker_missing(self):
        self.live["text"] = TRANS
        self.run_("security-hardening-v1", self.heads["security-hardening-v1"][0], ".github/workflows/rules.yml", concl="failure")
        code, st, _ = self.mon(); self.assertEqual(st["SEC rules"], "FAILED"); self.assertEqual(code, 1)
    def test_rules_unmarked_target_is_not_monitorable(self):
        sha = self.heads["security-hardening-v1"][0]; self.files[("rules/database.rules.final.json", sha)] = DENY
        st = self.mon()[1]; self.assertEqual(st["SEC rules"], "NOT_MONITORABLE")
    def test_read_only_no_database_data_no_credentials(self):
        self.mon()
        self.assertEqual(self.m.calls("GET", "/.settings/rules.json"), [], "never reads the rules document (needs a credential)")
        self.assertTrue(all("Authorization" not in c[2] for c in self.m.log if "/_rulesver" in c[1] or "/site/" in c[1]))
        probes = [c[1] for c in self.m.log if c[1].endswith("shallow=true")]
        ok = {"/.json", "/_rulesver.json", "/games.json", "/cams.json", "/users.json"}
        self.assertTrue(probes and all(p.split("?")[0] in ok or p.startswith("/_rulesver/") for p in probes), probes)
        with self.assertRaises(RD.Stop): DM.fetch("https://darts-scorer-c9db4.web.app/index.html")

if __name__ == "__main__":
    unittest.main(verbosity=1)
