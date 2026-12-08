"""Static checks of every proposed workflow (revision 4): pinning, permissions, triggers, no caller inputs, trusted
tools pinned to job_workflow_sha, credentialed jobs run only trusted code, serialization by a job-level group owned
by the trusted workflows (never by callers), evidence signed and verified before the rules credential, read-only
monitor, and every credentialed job checks claims before authenticating."""
import json, os, re, unittest, yaml
HERE = os.path.dirname(os.path.abspath(__file__)); WF = os.path.join(HERE, "..", "workflows")
def load(p): return yaml.safe_load(open(os.path.join(WF, p)))
def on(wf): return wf.get(True) or wf.get("on")
def all_wf():
    for root, _, names in os.walk(WF):
        for n in names:
            if n.endswith(".yml"): yield os.path.relpath(os.path.join(root, n), WF), yaml.safe_load(open(os.path.join(root, n))), open(os.path.join(root, n)).read()
TRUSTED = ("main/trusted-stg-hosting.yml", "main/trusted-rules-deploy.yml")
CALLERS = ("caller/stg-hosting.yml", "caller/rules.yml")
CRED_JOBS = [(TRUSTED[0], "deploy"), (TRUSTED[0], "rollback"), (TRUSTED[1], "deploy"), (TRUSTED[1], "integrity")]
TRUSTED_RUN = re.compile(r"^(python3 trusted/\.github/ci/[\w]+\.py|bash trusted/\.github/ci/[\w]+\.sh|TRUSTED_SHA=\"\$\(git -C trusted rev-parse HEAD\)\" python3 trusted/\.github/ci/check_oidc\.py)")

class Static(unittest.TestCase):
    def test_all_workflows_basics(self):
        for n, wf, txt in all_wf():
            self.assertEqual(wf.get("permissions"), {}, n + ": top-level permissions must be {}")
            for u in re.findall(r"^\s*(?:-\s*)?uses:\s*(\S+)", txt, re.M):
                self.assertTrue(re.search(r"@[0-9a-f]{40}$", u) or re.fullmatch(r"drknss89/darts-scorer/\.github/workflows/trusted-[\w-]+\.yml@main", u), n + ": " + u)
            self.assertNotIn("pull_request_target", on(wf)); self.assertNotIn("pull_request", on(wf))
            self.assertNotIn("self-hosted", txt, n)

    def test_trusted_workflows_take_no_inputs(self):
        for n in TRUSTED:
            wf = load(n)
            self.assertEqual(on(wf), {"workflow_call": {}}, n + ": no inputs, no secrets, no other trigger")
            self.assertFalse(re.search(r"\$\{\{[^}]*inputs\.", open(os.path.join(WF, n)).read()), n + ": no inputs used")

    def test_serialization_is_the_trusted_job_level_group(self):
        groups = {}
        for n in TRUSTED:
            wf = load(n); self.assertNotIn("concurrency", wf, n + ": no workflow-level group in a called workflow")
            for j, job in wf["jobs"].items():
                if (job.get("permissions") or {}).get("id-token") == "write" and "environment" in job:
                    c = job.get("concurrency"); self.assertIsNotNone(c, "%s/%s: credentialed job must hold the lock" % (n, j))
                    self.assertIs(c["cancel-in-progress"], False); groups["%s/%s" % (n, j)] = c["group"]
                else:
                    self.assertNotIn("concurrency", job, "%s/%s: only credentialed jobs lock" % (n, j))
        self.assertEqual(groups["main/trusted-stg-hosting.yml/deploy"], "darts-trusted-stg-db")
        for k in ("main/trusted-rules-deploy.yml/deploy", "main/trusted-rules-deploy.yml/integrity"):
            self.assertIn("'darts-trusted-stg-db'", groups[k]); self.assertIn("'darts-trusted-sec-db'", groups[k])
        for n, wf, txt in all_wf():
            if n.startswith("caller/"):
                self.assertNotIn("concurrency", wf, n); self.assertNotIn("darts-trusted-", json.dumps(wf, default=str), n + ": callers must not use the trusted lock names")

    def test_callers_only_call(self):
        for n in CALLERS:
            wf = load(n)
            self.assertEqual(list(wf["jobs"]), ["deploy"], n + ": the caller only calls the trusted workflow")
            job = wf["jobs"]["deploy"]
            self.assertTrue(job["uses"].endswith("@main")); self.assertNotIn("with", job); self.assertNotIn("secrets", job)
        self.assertIn("workflow_dispatch", on(load(CALLERS[1])), "manual integrity check")
        self.assertIn("workflow_dispatch", on(load(CALLERS[0])), "manual rollback")
        jobs = load(TRUSTED[0])["jobs"]
        self.assertEqual(jobs["deploy"]["if"], "${{ github.event_name == 'push' }}"); self.assertEqual(jobs["build"]["if"], "${{ github.event_name == 'push' }}")
        self.assertEqual(jobs["rollback"]["if"], "${{ github.event_name == 'workflow_dispatch' }}")
        rb = " ".join(s_.get("run", "") for s_ in jobs["rollback"]["steps"])
        self.assertIn("rollback-previous", rb); self.assertNotIn("hosting_deploy.py deploy", rb); self.assertNotIn("caller", rb)

    def test_monitor_is_read_only(self):
        wf = load("main/deploy-monitor.yml"); job = wf["jobs"]["monitor"]
        self.assertEqual(job["permissions"], {"contents": "read", "actions": "read", "deployments": "read", "statuses": "read"})
        self.assertFalse([s for s in job["steps"] if "google-github-actions" in s.get("uses", "")])
        self.assertEqual(set(on(wf)), {"workflow_dispatch"}, "revision 22: no schedule until the activation PR")
        self.assertNotIn("environment", job)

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
        for n, j in CRED_JOBS:
            job = load(n)["jobs"][j]; steps = job["steps"]
            idx = lambda f: next(i for i, s in enumerate(steps) if f(s))
            auth = idx(lambda s: "google-github-actions/auth" in s.get("uses", ""))
            oidc = idx(lambda s: "check_oidc.py" in s.get("run", ""))
            self.assertLess(oidc, auth)
            pc = idx(lambda s: "perm_check.py" in s.get("run", ""))
            self.assertEqual(pc, auth + 1, "%s/%s: permission self-check immediately after authentication" % (n, j))
            a = steps[auth]["with"]
            self.assertFalse(a.get("create_credentials_file")); self.assertFalse(a.get("export_environment_variables"))
            self.assertEqual(a.get("access_token_lifetime"), "300s")
            scopes = a.get("access_token_scopes", "").split(",")
            self.assertTrue({"https://www.googleapis.com/auth/cloud-platform", "https://www.googleapis.com/auth/cloud-platform.read-only"} & set(scopes),
                            "%s/%s: token needs a scope accepted by testIamPermissions" % (n, j))
            for s in steps:
                if "uses" in s:
                    self.assertTrue(any(x in s["uses"] for x in ("actions/checkout@", "actions/download-artifact@", "actions/attest@", "google-github-actions/auth@")), n + s["uses"])
                if "run" in s:
                    for line in [l.strip() for l in s["run"].splitlines() if l.strip()]:
                        self.assertNotRegex(line, r"(^|\s)(npm|npx|node|bash caller|caller/|\./caller)", "%s: caller or package code in a credentialed job: %s" % (n, line))
                        if re.match(r"^(python3|bash)\b", line) and "-c " not in line:
                            self.assertRegex(line, TRUSTED_RUN, "%s: only trusted tools are run: %s" % (n, line))
        txt = open(os.path.join(WF, TRUSTED[0])).read()
        self.assertIn("--config trusted/.github/ci/firebase.stg.json", txt, "Hosting config comes from main, not the caller")
        self.assertIn("--expect-version", txt, "re-attestation in the same job")

    def test_rules_deploy_order_before_credentials(self):
        jobs = load(TRUSTED[1])["jobs"]; steps = jobs["deploy"]["steps"]
        idx = lambda f: next(i for i, s in enumerate(steps) if f(s))
        order = [idx(lambda s: s.get("name", "").startswith("Same target and bytes")),
                 idx(lambda s: "rules_deploy.py prepare" in s.get("run", "")),
                 idx(lambda s: "actions/attest@" in s.get("uses", "")),
                 idx(lambda s: "evidence.py publish --file evidence.json" in s.get("run", "")),
                 idx(lambda s: "google-github-actions/auth" in s.get("uses", "")),
                 idx(lambda s: "rules_deploy.py release" in s.get("run", ""))]
        self.assertEqual(sorted(order), order, "test bytes -> evidence -> sign -> verify remotely -> credential -> write")
        self.assertEqual(steps[order[2]]["with"]["subject-path"], "evidence.json")
        self.assertIn("steps.ev.outputs.digest", steps[order[5]]["env"]["DIGEST"])
        self.assertEqual(jobs["deploy"]["permissions"]["attestations"], "write")
        self.assertEqual(jobs["integrity"]["if"], "${{ github.event_name == 'workflow_dispatch' }}")
        self.assertEqual(jobs["deploy"]["if"], "${{ github.event_name == 'push' }}")
        self.assertFalse([s for s in jobs["integrity"]["steps"] if "release" in s.get("run", "") or "prepare" in s.get("run", "")], "integrity never writes")
        self.assertIn("EXPECT_EVENTS", str(jobs["integrity"]["steps"])); self.assertIn("workflow_dispatch", str(jobs["integrity"]["steps"][1]["env"]["EXPECT_EVENTS"]))



SCHED = ("main/env-verify.yml", "main/deploy-monitor.yml")
GATE = "(github.event_name == 'workflow_dispatch' || (github.event_name == 'schedule' && vars.DARTS_SCHEDULED_CHECKS == 'enabled'))"
class ScheduleActivation(unittest.TestCase):
    """Revision 22 (ChatGPT item 5): no scheduled execution can happen after the I4 merge until a separate activation
    PR adds the trigger AND the owner sets DARTS_SCHEDULED_CHECKS=enabled."""
    def test_no_workflow_on_main_has_a_schedule(self):
        for n, wf, txt in all_wf():
            if n.startswith("main/"): self.assertNotIn("schedule", on(wf), n)
    def test_every_job_is_gated(self):
        for n in SCHED:
            for j, job in load(n)["jobs"].items():
                self.assertTrue(job["if"].startswith("${{ github.repository_id == 1447799420 && github.ref == 'refs/heads/main' && "), n)
                self.assertTrue(job["if"].endswith(GATE + " }}"), "%s/%s: %s" % (n, j, job["if"]))
    def _apply(self):
        import shutil, subprocess, tempfile
        d = tempfile.mkdtemp(); os.makedirs(os.path.join(d, ".github", "workflows"))
        for n in SCHED: shutil.copy(os.path.join(WF, n), os.path.join(d, ".github", "workflows"))
        r = subprocess.run(["git", "apply", os.path.join(WF, "activation", "schedules.diff")], cwd=d, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return {n: yaml.safe_load(open(os.path.join(d, ".github", "workflows", os.path.basename(n)))) for n in SCHED}
    def test_activation_diff_only_adds_the_schedule_and_keeps_the_gate(self):
        after = self._apply()
        self.assertEqual(on(after["main/env-verify.yml"])["schedule"], [{"cron": "17 9 * * 1"}])
        self.assertEqual(on(after["main/deploy-monitor.yml"])["schedule"], [{"cron": "17 */6 * * *"}])
        for n in SCHED:
            before = load(n); a = after[n]
            self.assertEqual(a["jobs"], before["jobs"], n + ": jobs (and their gate) unchanged by activation")
            self.assertEqual({k: v for k, v in on(a).items() if k != "schedule"}, on(before))
    def test_gate_semantics(self):
        # GitHub evaluates an unset variable as ''. Only the exact value 'enabled' lets a scheduled event run.
        def runs(event, var):
            return event == "workflow_dispatch" or (event == "schedule" and var == "enabled")
        self.assertFalse(runs("schedule", "")); self.assertFalse(runs("schedule", "true")); self.assertFalse(runs("schedule", "Enabled"))
        self.assertTrue(runs("schedule", "enabled")); self.assertTrue(runs("workflow_dispatch", ""))
        self.assertFalse(runs("push", "enabled")); self.assertFalse(runs("pull_request", "enabled"))

class VerifierBoundary(unittest.TestCase):
    """Revision 22 (ChatGPT item 6): the verifier job's credential boundary in the workflow itself."""
    def test_env_verify_job(self):
        txt = open(os.path.join(WF, "main/env-verify.yml")).read(); job = load("main/env-verify.yml")["jobs"]["verify"]
        self.assertNotIn("secrets.", txt); self.assertNotIn("vars.", txt.replace("vars.DARTS_SCHEDULED_CHECKS", ""))
        self.assertEqual(job["permissions"], {"contents": "read", "id-token": "write"})
        self.assertEqual(job["environment"], "${{ matrix.gh_env }}")
        inc = job["strategy"]["matrix"]["include"]
        self.assertEqual([(x["env"], x["gh_env"]) for x in inc], [("sec", "sec-verify"), ("stg", "stg-verify")])
        for x in inc:
            self.assertEqual(x["sa"].split("@")[0], "github-%s-verify" % x["env"])
        steps = job["steps"]; names = [s.get("uses", s.get("run", "")) for s in steps]
        oidc = next(i for i, s in enumerate(names) if "check_oidc.py" in s); auth = next(i for i, s in enumerate(names) if "google-github-actions/auth@" in s)
        self.assertLess(oidc, auth)
        env = steps[oidc]["env"]
        self.assertEqual(env["EXPECT_ENVIRONMENT"], "${{ matrix.gh_env }}"); self.assertEqual(env["EXPECT_REF"], "refs/heads/main")
        self.assertEqual(env["EXPECT_JOB_WORKFLOW_REF"], "drknss89/darts-scorer/.github/workflows/env-verify.yml@refs/heads/main")
        a = steps[auth]["with"]
        self.assertEqual(a["access_token_lifetime"], "300s"); self.assertIs(a["create_credentials_file"], False); self.assertIs(a["export_environment_variables"], False)
        self.assertIn("persist-credentials", steps[0]["with"]); self.assertIs(steps[0]["with"]["persist-credentials"], False)
        for s in steps[auth + 1:]:
            self.assertNotIn("uses", s); self.assertTrue(s["run"].startswith("python3 trusted/.github/ci/verify_env.py"), s)
    def test_wif_condition_binds_verify_envs_to_env_verify_on_main(self):
        import sys; sys.path.insert(0, os.path.join(HERE, "..", "setup")); import darts_infra as D
        for key in ("stg", "sec"):
            c = D.CONDITIONS[key]; env = "%s-verify" % key
            part = [x for x in c.split(" || ") if "'%s'" % env in x]
            self.assertEqual(len(part), 1, c)
            self.assertIn("assertion.ref == 'refs/heads/main'", part[0]); self.assertIn("env-verify.yml@refs/heads/main", part[0])
            self.assertIn("'workflow_dispatch', 'schedule'", part[0]); self.assertIn("runner_environment == 'github-hosted'", part[0])
            self.assertEqual(D.SAS["github-%s-verify" % key][2], [env])

if __name__ == "__main__":
    unittest.main(verbosity=1)
