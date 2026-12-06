"""Static checks of every proposed workflow (revision 3): pinning, permissions, triggers, no caller inputs, trusted
tools pinned to job_workflow_sha, credentialed jobs run only trusted code, concurrency held at workflow level by the
callers only (no nested groups), and every credentialed job checks claims and exclusion before authenticating."""
import os, re, unittest, yaml
HERE = os.path.dirname(os.path.abspath(__file__)); WF = os.path.join(HERE, "..", "workflows")
def load(p): return yaml.safe_load(open(os.path.join(WF, p)))
def on(wf): return wf.get(True) or wf.get("on")
def all_wf():
    for root, _, names in os.walk(WF):
        for n in names:
            if n.endswith(".yml"): yield os.path.relpath(os.path.join(root, n), WF), yaml.safe_load(open(os.path.join(root, n))), open(os.path.join(root, n)).read()
TRUSTED = ("main/trusted-stg-hosting.yml", "main/trusted-rules-deploy.yml")
CALLERS = ("caller/stg-hosting.yml", "caller/rules.yml")
TRUSTED_RUN = re.compile(r"^(python3 trusted/\.github/ci/[\w]+\.py|bash trusted/\.github/ci/[\w]+\.sh|TRUSTED_SHA=\"\$\(git -C trusted rev-parse HEAD\)\" python3 trusted/\.github/ci/check_oidc\.py)")

class Static(unittest.TestCase):
    def test_all_workflows_basics(self):
        for n, wf, txt in all_wf():
            self.assertEqual(wf.get("permissions"), {}, n + ": top-level permissions must be {}")
            for u in re.findall(r"uses:\s*(\S+)", txt):
                self.assertTrue(re.search(r"@[0-9a-f]{40}$", u) or re.fullmatch(r"drknss89/darts-scorer/\.github/workflows/trusted-[\w-]+\.yml@main", u), n + ": " + u)
            self.assertNotIn("pull_request_target", on(wf)); self.assertNotIn("pull_request", on(wf))
            self.assertNotIn("self-hosted", txt, n)

    def test_trusted_workflows_take_no_inputs_and_no_job_concurrency(self):
        for n in TRUSTED:
            wf = load(n)
            self.assertEqual(on(wf), {"workflow_call": {}}, n + ": no inputs, no secrets, no other trigger")
            self.assertFalse(re.search(r"\$\{\{[^}]*inputs\.", open(os.path.join(WF, n)).read()), n + ": no inputs used")
            self.assertNotIn("concurrency", wf, n)
            for j, job in wf["jobs"].items(): self.assertNotIn("concurrency", job, "%s/%s: nested group would deadlock" % (n, j))

    def test_callers_hold_one_workflow_level_group_and_only_call(self):
        hosting, rules = load(CALLERS[0]), load(CALLERS[1])
        self.assertEqual(hosting["concurrency"], {"group": "stg-shared-database", "cancel-in-progress": False})
        self.assertEqual(rules["concurrency"]["cancel-in-progress"], False)
        self.assertIn("'stg-shared-database'", rules["concurrency"]["group"]); self.assertIn("'sec-database'", rules["concurrency"]["group"])
        for n, wf in ((CALLERS[0], hosting), (CALLERS[1], rules)):
            self.assertEqual(list(wf["jobs"]), ["deploy"], n + ": the caller only calls the trusted workflow")
            job = wf["jobs"]["deploy"]
            self.assertTrue(job["uses"].endswith("@main")); self.assertNotIn("with", job); self.assertNotIn("secrets", job)

    def test_trusted_tools_pinned_to_job_workflow_sha(self):
        for n in TRUSTED:
            wf = load(n)
            pin = wf["jobs"]["pin"]
            self.assertEqual(pin["permissions"], {"id-token": "write"}); self.assertNotIn("environment", pin)
            self.assertFalse([s for s in pin["steps"] if "uses" in s], n + ": pin job runs no action and checks out nothing")
            self.assertIn("job_workflow_sha", pin["steps"][0]["run"])
            for j, job in wf["jobs"].items():
                for s in job.get("steps", []):
                    w = s.get("with") or {}
                    if "actions/checkout" in s.get("uses", "") and w.get("path") == "trusted":
                        self.assertEqual(w.get("ref"), "${{ needs.pin.outputs.sha }}", "%s/%s: trusted checkout pinned" % (n, j))
                        self.assertIn("pin", job["needs"])
                    if "actions/checkout" in s.get("uses", ""):
                        self.assertFalse(w.get("persist-credentials"), "%s/%s: no persisted git credentials" % (n, j))
                        self.assertIn(w.get("path"), ("trusted", "caller"))

    def test_build_and_test_jobs_have_no_credentials(self):
        self.assertEqual(load(TRUSTED[0])["jobs"]["build"]["permissions"], {"contents": "read"})
        self.assertEqual(load(TRUSTED[1])["jobs"]["test"]["permissions"], {"contents": "read"})

    def test_credentialed_jobs_run_only_trusted_code_in_order(self):
        for n in TRUSTED:
            wf = load(n); job = wf["jobs"]["deploy"]
            self.assertEqual(job["permissions"]["id-token"], "write"); self.assertIn("environment", job)
            steps = job["steps"]
            idx = lambda f: next(i for i, s in enumerate(steps) if f(s))
            auth = idx(lambda s: "google-github-actions/auth" in s.get("uses", ""))
            oidc = idx(lambda s: "check_oidc.py" in s.get("run", ""))
            lock = max(i for i, s in enumerate(steps) if "run_lock.py" in s.get("run", "") and i < auth)
            self.assertLess(oidc, auth); self.assertLess(lock, auth)
            a = steps[auth]["with"]
            self.assertFalse(a.get("create_credentials_file")); self.assertFalse(a.get("export_environment_variables"))
            self.assertEqual(a.get("access_token_lifetime"), "300s")
            for s in steps:
                if "uses" in s:
                    self.assertTrue(any(x in s["uses"] for x in ("actions/checkout@", "actions/download-artifact@", "google-github-actions/auth@")), n + s["uses"])
                if "run" in s:
                    for line in [l.strip() for l in s["run"].splitlines() if l.strip()]:
                        self.assertNotRegex(line, r"(^|\s)(npm|npx|node|bash caller|caller/|\./caller)", "%s: caller or package code in a credentialed job: %s" % (n, line))
                        if re.match(r"^(python3|bash)\b", line) and "-c " not in line:
                            self.assertRegex(line, TRUSTED_RUN, "%s: only trusted tools are run: %s" % (n, line))
        txt = open(os.path.join(WF, TRUSTED[0])).read()
        self.assertIn("--config trusted/.github/ci/firebase.stg.json", txt, "Hosting config comes from main, not the caller")
        self.assertIn("--expect-version", txt, "re-attestation in the same job")

    def test_rules_deploy_rechecks_tested_bytes_before_credentials(self):
        steps = load(TRUSTED[1])["jobs"]["deploy"]["steps"]
        same = next(i for i, s in enumerate(steps) if s.get("name", "").startswith("Same target and bytes"))
        auth = next(i for i, s in enumerate(steps) if "google-github-actions/auth" in s.get("uses", ""))
        self.assertLess(same, auth)

if __name__ == "__main__":
    unittest.main(verbosity=1)
