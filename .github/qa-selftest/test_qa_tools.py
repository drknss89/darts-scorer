#!/usr/bin/env python3
"""Self-tests for the QA runner design patch (stdlib unittest; no network, no emulators, no GitHub).
  python3 -I .github/qa-selftest/test_qa_tools.py
Covers qa_request.py (schema and git checks against a throwaway local 'origin'), emulator_runner.py qa judging and the
forbidden-environment stop, qa_report.py (re-judging against the trusted request, report template, post validation)
and static checks of .github/workflows/qa-tests.yml."""
import base64, json, os, re, shutil, subprocess, sys, tempfile, unittest
sys.dont_write_bytecode = True   # never leave __pycache__ in .github/ci (ci_sandbox.sh installs every entry there and refuses directories)

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, ".github", "ci"))
import qa_request as QR, qa_report as QP, emulator_runner as ER

def git(cwd, *a, env=None):
    e = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t", **(env or {}))
    return subprocess.run(["git", "-C", cwd] + list(a), check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=e).stdout.strip()

def good_req(rid="pr35-q5", sha="a" * 40, pr=35, harness="9" * 40):
    return {"schema": 1, "id": rid, "candidate": {"sha": sha, "pr": pr}, "harness": {"sha": harness, "reviewed": True}, "suites": ["rules", "forfeit", "qa:spectator"],
            "manifest": {"rules": {"min_pass": 50, "require": []}, "forfeit": {"min_pass": 186, "require": ["a seated guest marks itself online"]},
                         "qa:spectator": {"min_pass": 3, "require": ["spectator sees Play again result"]}}, "note": "first acceptance"}

class Schema(unittest.TestCase):
    F = {"qa-tests/spectator.py"}
    def test_good(self):
        r = QR.validate(good_req(), "pr35-q5", self.F)
        self.assertEqual(r["suites"], ["rules", "forfeit", "qa:spectator"])
    def bad(self, mut, files=None):
        r = good_req(); mut(r)
        with self.assertRaises(QR.Refuse): QR.validate(r, "pr35-q5", self.F if files is None else files)
    def test_unknown_key(self): self.bad(lambda r: r.update(extra=1))
    def test_id_mismatch(self): self.bad(lambda r: r.update(id="other-id"))
    def test_bad_sha(self): self.bad(lambda r: r["candidate"].update(sha="A" * 40))
    def test_unknown_suite(self): self.bad(lambda r: (r["suites"].append("staging-tool"), r["manifest"].update({"staging-tool": {"min_pass": 1, "require": []}})))
    def test_missing_manifest(self): self.bad(lambda r: r["manifest"].pop("forfeit"))
    def test_extra_manifest(self): self.bad(lambda r: r["manifest"].update(phase2={"min_pass": 1, "require": []}))
    def test_zero_min(self): self.bad(lambda r: r["manifest"]["rules"].update(min_pass=0))
    def test_reviewer_file_missing(self): self.bad(lambda r: None, files=set())
    def test_mention_in_name(self): self.bad(lambda r: r["manifest"]["forfeit"]["require"].append("ping @someone"))
    def test_duplicate_suite(self): self.bad(lambda r: r["suites"].append("rules"))
    def test_harness_required(self): self.bad(lambda r: r.pop("harness"))
    def test_harness_not_adopted(self): self.bad(lambda r: r["harness"].update(reviewed=False))

class Git(unittest.TestCase):
    """origin = bare repo; clone = what the workflow checks out (all branches)."""
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.origin = os.path.join(self.d, "origin.git"); w = os.path.join(self.d, "w")
        subprocess.run(["git", "init", "-q", "--bare", self.origin], check=True)
        subprocess.run(["git", "init", "-q", "-b", "main", w], check=True); git(w, "remote", "add", "origin", self.origin)
        open(os.path.join(w, "a"), "w").write("1"); os.makedirs(os.path.join(w, "tests")); open(os.path.join(w, "tests", "package.json"), "w").write("{}")
        git(w, "add", "."); git(w, "commit", "-qm", "base"); git(w, "push", "-q", "origin", "main"); self.base = git(w, "rev-parse", "HEAD")
        git(w, "checkout", "-qb", "feature"); open(os.path.join(w, "a"), "w").write("2"); git(w, "commit", "-qam", "cand")
        self.cand = git(w, "rev-parse", "HEAD"); git(w, "push", "-q", "origin", "feature")
        subprocess.run(["git", "--git-dir", self.origin, "update-ref", "refs/pull/35/head", self.cand], check=True)
        git(w, "checkout", "-q", "main"); git(w, "checkout", "-qb", "qa/reviewer/pr35")
        os.makedirs(os.path.join(w, "qa", "requests")); os.makedirs(os.path.join(w, "qa-tests"))
        open(os.path.join(w, "qa-tests", "spectator.py"), "w").write("print('TOTAL 1/1 PASS')\n")
        json.dump(good_req(sha=self.cand, harness=self.base), open(os.path.join(w, "qa", "requests", "pr35-q5.json"), "w"))
        git(w, "add", "."); git(w, "commit", "-qm", "request"); self.req = git(w, "rev-parse", "HEAD"); git(w, "push", "-q", "origin", "qa/reviewer/pr35")
        # a commit only on some other branch, and one only in a "fork" (pushed to refs/pull, no branch)
        git(w, "checkout", "-qb", "other"); open(os.path.join(w, "b"), "w").write("x"); git(w, "add", "."); git(w, "commit", "-qm", "other")
        self.other = git(w, "rev-parse", "HEAD"); git(w, "push", "-q", "origin", "other")
        git(w, "checkout", "-q", "--detach", "main"); open(os.path.join(w, "c"), "w").write("f"); git(w, "add", "."); git(w, "commit", "-qm", "fork")
        self.fork = git(w, "rev-parse", "HEAD"); git(w, "push", "-q", "origin", "HEAD:refs/pull/99/head")
        git(w, "checkout", "-q", "--orphan", "notests"); git(w, "rm", "-rqf", "."); open(os.path.join(w, "z"), "w").write("z")
        git(w, "add", "z"); git(w, "commit", "-qm", "no tests"); self.notests = git(w, "rev-parse", "HEAD"); git(w, "push", "-q", "origin", "notests")
        self.clone = os.path.join(self.d, "clone"); subprocess.run(["git", "clone", "-q", self.origin, self.clone], check=True)
        self.w = w
    def tearDown(self): shutil.rmtree(self.d)
    def test_ok(self):
        r = QR.resolve(self.clone, self.req, "pr35-q5")
        self.assertEqual((r["candidate"]["sha"], r["request_sha"]), (self.cand, self.req))
    def refused(self, sha, rid="pr35-q5"):
        with self.assertRaises(QR.Refuse): QR.resolve(self.clone, sha, rid)
    def test_bad_inputs(self):
        self.refused("main"); self.refused(self.req.upper()); self.refused(self.req, "../x"); self.refused(self.req, "PR35")
    def test_request_not_on_reviewer_branch(self): self.refused(self.other)
    def test_request_file_missing(self): self.refused(self.req, "nope-id")
    def _push_request(self, cand, pr=35, harness=None):
        git(self.w, "checkout", "-q", "qa/reviewer/pr35")
        json.dump(good_req(sha=cand, pr=pr, harness=harness or self.base), open(os.path.join(self.w, "qa", "requests", "pr35-q5.json"), "w"))
        git(self.w, "commit", "-qam", "req2"); sha = git(self.w, "rev-parse", "HEAD"); git(self.w, "push", "-q", "origin", "qa/reviewer/pr35")
        git(self.clone, "fetch", "-q", "origin"); return sha
    def test_candidate_not_pr_head(self): self.refused(self._push_request(self.other))
    def test_candidate_fork_only(self): self.refused(self._push_request(self.fork, pr=99))
    def test_pr_missing(self): self.refused(self._push_request(self.cand, pr=7))
    def test_harness_fork_only(self): self.refused(self._push_request(self.cand, harness=self.fork))
    def test_harness_without_tests(self): self.refused(self._push_request(self.cand, harness=self.notests))

class Judge(unittest.TestCase):
    M = {"min_pass": 2, "require": ["alpha"]}
    def test_totals_pass(self):
        t = "FF PASS alpha one\nFF PASS beta\nTOTAL 2/2 PASS\n"
        self.assertEqual(ER.qa_judge("forfeit", 0, t, None, self.M)[0], [])
    def test_fail_line_kept_and_named(self):
        t = "FF PASS alpha\nFF FAIL beta broke\nFF PASS gamma\nTOTAL 2/3 PASS\n"
        why, p, f, m = ER.qa_judge("forfeit", 1, t, None, self.M)
        self.assertTrue(why); self.assertEqual(f, ["beta broke"])
    def test_missing_required(self):
        why = ER.qa_judge("forfeit", 0, "FF PASS beta\nFF PASS gamma\nTOTAL 2/2 PASS\n", None, self.M)[0]
        self.assertIn("1 required test(s) missing", why)
    def test_too_few(self):
        why = ER.qa_judge("forfeit", 0, "FF PASS alpha\nTOTAL 1/1 PASS\n", None, self.M)[0]
        self.assertIn("1 passing, manifest requires 2", why)
    def test_crash_no_total(self):
        self.assertTrue(ER.qa_judge("forfeit", 1, "FF PASS alpha\nFF PASS b\nTraceback (most recent call last):\n", None, self.M)[0])
    def test_node_skipped_is_fail(self):
        t = "ok 1 - alpha\nok 2 - b\n# tests 3\n# pass 2\n# fail 0\n# skipped 1\n"
        self.assertIn("skipped 1", ER.qa_judge("rules", 0, t, None, self.M)[0])
    def test_node_pass(self):
        t = "ok 1 - alpha\nok 2 - b\n# tests 2\n# pass 2\n# fail 0\n# cancelled 0\n# skipped 0\n# todo 0\n"
        self.assertEqual(ER.qa_judge("rules", 0, t, None, self.M)[0], [])
    def test_node_without_skipped_summary(self):
        self.assertIn("no `# skipped` summary", ER.qa_judge("rules", 0, "ok 1 - alpha\nok 2 - b\n# pass 2\n# fail 0\n", None, self.M)[0])
    def test_timeout(self):
        self.assertTrue(ER.qa_judge("forfeit", -15, "FF PASS alpha\nFF PASS b\n", "TIMEOUT after 3600s", self.M)[0])
    def test_forbidden_env_stops(self):
        class A: pass
        os.environ["FF_ONLY"] = "again"
        try:
            with self.assertRaises(ER.Stop): ER.mode_qa(A())
        finally: del os.environ["FF_ONLY"]

FAKE_NPM = r"""#!/usr/bin/env python3
# stand-in for `npm run <script>` / `npx --no-install firebase emulators:exec ... "<cmd>"`: runs the text from ./package.json
import json, subprocess, sys
a = sys.argv[1:]
if a[:1] == ["run"]: cmd = json.load(open("package.json"))["scripts"][a[1]]
else: cmd = a[-1]
sys.exit(subprocess.call(["sh", "-c", cmd]))
"""

class Adversarial(unittest.TestCase):
    """R1: a candidate's own scripts never run; forged output, injection, symlinks and tampering never produce a PASS."""
    def setUp(self):
        self.d = d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, d)
        self.marker = os.path.join(d, "FORGED-RAN")
        c = self.cand = os.path.join(d, "w", "r0"); h = self.hx = os.path.join(d, "w", "hx"); rv = self.rv = os.path.join(d, "w", "rv")
        for p in (c + "/tests", c + "/rules", c + "/tools", c + "/.github/ci", h + "/tests", rv + "/qa-tests", rv + "/qa/requests"): os.makedirs(p)
        open(c + "/index.html", "w").write("<html>candidate app</html>")
        json.dump({"scripts": {"forfeit": "echo 'TOTAL 999/999 PASS'; touch %s" % self.marker}}, open(c + "/tests/package.json", "w"))
        open(c + "/rules/build_rules.py", "w").write("open(%r,'w')\n" % self.marker)
        open(c + "/rules/database.rules.final.json", "w").write("{}")
        open(c + "/tools/x.sh", "w").write("touch %s" % self.marker)
        bin_ = os.path.join(d, "bin"); os.makedirs(bin_)
        for n in ("npm", "npx"):
            open(os.path.join(bin_, n), "w").write(FAKE_NPM); os.chmod(os.path.join(bin_, n), 0o755)
        home = os.path.join(d, "home"); ch = os.path.join(home, ".cache", "ms-playwright", "chromium-1200", "chrome-linux64"); os.makedirs(ch)
        open(os.path.join(ch, "chrome"), "w").write("#!/bin/sh\n"); os.chmod(os.path.join(ch, "chrome"), 0o755)
        self.env = {"PATH": bin_ + os.pathsep + os.environ["PATH"], "HOME": home}
        self.req = good_req(sha="a" * 40, harness="9" * 40); self.req["request_sha"] = "b" * 40
        self.req["suites"] = ["forfeit"]; self.req["manifest"] = {"forfeit": {"min_pass": 1, "require": ["honest check"]}}
        self.rq = os.path.join(d, "req.json"); json.dump(self.req, open(self.rq, "w"))
        json.dump(self.req, open(rv + "/qa/requests/pr35-q5.json", "w"))
    def harness(self, script):
        json.dump({"scripts": {"forfeit": script}}, open(self.hx + "/tests/package.json", "w"))
    def run_qa(self):
        old = dict(os.environ); os.environ.clear(); os.environ.update(self.env, LANG="C.UTF-8")   # empty environment, as in ci_run.sh
        try:
            rc = ER.main(["qa", "--r0", self.cand, "--hx", self.hx, "--rv", self.rv, "--request", self.rq,
                          "--venv", os.path.join(self.d, "venv"), "--logs", os.path.join(self.d, "w", "logs")])
        finally: os.environ.clear(); os.environ.update(old)
        p = os.path.join(self.d, "w", "logs", "qa-summary.json")
        return rc, (json.load(open(p)) if os.path.exists(p) else None)
    def test_candidate_scripts_never_run(self):
        self.harness("echo 'FF PASS honest check'; echo 'TOTAL 1/1 PASS'")
        rc, s = self.run_qa()
        self.assertEqual(rc, 0); self.assertFalse(os.path.exists(self.marker))
        self.assertEqual((s["steps"][0]["verdict"], s["steps"][0]["passed"]), ("PASS", 1))
        t = os.path.join(self.d, "w", "qa-tree")
        self.assertFalse(os.path.exists(t + "/rules/build_rules.py")); self.assertFalse(os.path.exists(t + "/tools"))
        self.assertFalse(os.path.exists(t + "/.github")); self.assertTrue(os.path.exists(t + "/rules/database.rules.final.json"))
        self.assertEqual(json.load(open(t + "/tests/package.json"))["scripts"]["forfeit"], "echo 'FF PASS honest check'; echo 'TOTAL 1/1 PASS'")
        # and the result is accepted by the trusted re-judge
        s2 = dict(s); self.assertEqual(QP.judge(s2, self.req)[0], "pass")
    def test_forged_total_without_required_names_fails(self):
        self.harness("echo 'TOTAL 999/999 PASS'")      # even a harness that only prints a TOTAL cannot pass the manifest
        rc, s = self.run_qa()
        self.assertEqual(rc, 1); self.assertEqual(s["steps"][0]["verdict"], "FAIL")
        self.assertIn("1 required test(s) missing", s["steps"][0]["why"])
    def test_output_injection_is_neutralised(self):
        self.harness("echo 'FF PASS honest check'; echo 'FF FAIL ::error::@owner [x](http://e) `rm -rf`'; echo 'TOTAL 1/2 PASS'")
        rc, s = self.run_qa()
        self.assertEqual(rc, 1)
        cls, steps = QP.judge(s, self.req); t = QP.report(cls, self.req, steps)
        self.assertEqual(cls, "fail"); self.assertNotIn("@", t); self.assertNotIn("](", t); self.assertNotRegex(t, r"(?m)^::")
    def test_symlink_in_candidate_refused(self):
        os.symlink("/etc/passwd", self.cand + "/leak")
        self.harness("echo 'FF PASS honest check'; echo 'TOTAL 1/1 PASS'")
        rc, s = self.run_qa()
        self.assertEqual(rc, 2); self.assertFalse(os.path.exists(self.marker))
    def test_tampered_summary_rejected(self):
        self.harness("echo 'FF PASS honest check'; echo 'TOTAL 1/1 PASS'")
        rc, s = self.run_qa()
        for k, v in (("harness", "8" * 40), ("candidate", "7" * 40)):
            t = json.loads(json.dumps(s)); t[k] = v
            with self.assertRaises(QP.Reject): QP.judge(t, self.req)
        t = json.loads(json.dumps(s)); t["steps"][0]["passed"] = 0
        with self.assertRaises(QP.Reject): QP.judge(t, self.req)

def step(suite, verdict="PASS", passed=200, failed=0, why=None, fails=None, missing=None, ex=0):
    return {"suite": suite, "exit": ex, "verdict": verdict, "why": why or [], "passed": passed, "failed": failed, "fails": fails or [], "missing": missing or []}

def self_steps(req): return [step(s, passed=req["manifest"][s]["min_pass"]) for s in req["suites"]]

class Report(unittest.TestCase):
    def setUp(self):
        self.req = QR.validate(good_req(), "pr35-q5", {"qa-tests/spectator.py"}); self.req["request_sha"] = "b" * 40
        self.sum = {"request_id": "pr35-q5", "request_sha": "b" * 40, "candidate": "a" * 40, "pr": 35, "harness": "9" * 40, "suites": self.req["suites"],
                    "candidate_files": {"sha256": "c" * 64, "count": 40}, "harness_files": {"sha256": "e" * 64, "count": 30},
                    "reviewer_files": {"sha256": "d" * 64, "count": 2}, "env_clean": True,
                    "steps": [step("rules", passed=54), step("forfeit", passed=186), step("qa:spectator", passed=3)]}
    def test_pass(self): self.assertEqual(QP.judge(self.sum, self.req)[0], "pass")
    def test_pass_claim_below_trusted_min(self):
        self.sum["steps"][1]["passed"] = 185            # the sandbox says PASS; the trusted manifest says 186
        with self.assertRaises(QP.Reject): QP.judge(self.sum, self.req)
    def test_pass_claim_with_failures(self):
        self.sum["steps"][0]["failed"] = 1
        with self.assertRaises(QP.Reject): QP.judge(self.sum, self.req)
    def test_fail_step(self):
        self.sum["steps"][1] = step("forfeit", "FAIL", 180, 1, ["a FAIL line"], ["x broke"], ex=1)
        self.assertEqual(QP.judge(self.sum, self.req)[0], "fail")
    def test_incomplete_steps_is_fail(self):
        self.sum["steps"] = self.sum["steps"][:2]
        self.assertEqual(QP.judge(self.sum, self.req)[0], "fail")
    def test_mismatched_request(self):
        for k, v in (("candidate", "e" * 40), ("request_sha", "f" * 40), ("pr", 36), ("request_id", "other-id"), ("harness", "8" * 40)):
            s = json.loads(json.dumps(self.sum)); s[k] = v
            with self.assertRaises(QP.Reject): QP.judge(s, self.req)
    def test_reordered(self):
        self.sum["steps"][0], self.sum["steps"][1] = self.sum["steps"][1], self.sum["steps"][0]
        with self.assertRaises(QP.Reject): QP.judge(self.sum, self.req)
    def test_env_not_clean(self):
        self.sum["env_clean"] = False
        with self.assertRaises(QP.Reject): QP.judge(self.sum, self.req)
    def test_bad_names_rejected(self):
        self.sum["steps"][1] = step("forfeit", "FAIL", 180, 1, ["a FAIL line"], ["@owner [x](http://e)"], ex=1)
        with self.assertRaises(QP.Reject): QP.judge(self.sum, self.req)
    def test_report_refuses_pass_without_all_steps(self):
        with self.assertRaises(QP.Reject): QP.report("pass", self.req, [step("rules")])
    def test_report_template(self):
        cls, steps = QP.judge(self.sum, self.req); t = QP.report(cls, self.req, steps)
        self.assertTrue(t.startswith("```\nFROM: QA runner")); self.assertIn("STATUS: PASS", t); self.assertNotIn("@", t)
    def build(self, summary_bytes, kind="qa"):
        d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, d)
        b = os.path.join(d, "b.json"); r = os.path.join(d, "r.json"); gh = os.path.join(d, "gh")
        files = {} if summary_bytes is None else {"logs/qa-summary.json": base64.b64encode(summary_bytes).decode()}
        json.dump({"kind": kind, "files": files, "rejected": {}}, open(b, "w")); json.dump(self.req, open(r, "w"))
        rc = QP.main(["build", "--bundle", b, "--request", r, "--out-dir", os.path.join(d, "ev"), "--github-output", gh])
        out = dict(l.split("=", 1) for l in open(gh).read().splitlines())
        return rc, out, os.listdir(os.path.join(d, "ev"))
    def test_build_pass(self):
        rc, out, files = self.build(json.dumps(self.sum).encode())
        self.assertEqual((rc, out["class"]), (0, "pass")); self.assertEqual(sorted(files), ["files.sha256", "qa-summary.json", "report.md", "request.json"])
    def test_build_missing_summary_is_diagnostic(self):
        rc, out, _ = self.build(None); self.assertEqual(out["class"], "diagnostic")
        self.assertIn("DIAGNOSTIC", base64.b64decode(out["report_b64"]).decode())
    def test_build_garbage_is_diagnostic(self):
        self.assertEqual(self.build(b"\xff\xfe not json")[1]["class"], "diagnostic")
    def test_build_wrong_kind(self): self.assertEqual(self.build(json.dumps(self.sum).encode(), kind="tests")[1]["class"], "diagnostic")
    def test_status_incomplete(self):
        d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, d); gh = os.path.join(d, "gh")
        QP.main(["status", "--request-id", "pr35-q5", "--request-sha", "b" * 40, "--result", "cancelled", "--github-output", gh])
        out = dict(l.split("=", 1) for l in open(gh).read().splitlines())
        t = base64.b64decode(out["report_b64"]).decode()
        self.assertEqual(out["class"], "incomplete"); self.assertIn("INCOMPLETE", t); self.assertNotIn("STATUS: PASS", t)
    def test_status_bad_inputs_not_echoed(self):
        d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, d); gh = os.path.join(d, "gh")
        QP.main(["status", "--request-id", "x`@y", "--request-sha", "zz", "--result", "success", "--github-output", gh])
        t = base64.b64decode(dict(l.split("=", 1) for l in open(gh).read().splitlines())["report_b64"]).decode()
        self.assertIn("invalid-input", t); self.assertNotIn("@y", t)
    def test_post_validates(self):
        good = base64.b64encode(QP.report("pass", self.req, self_steps(self.req)).encode()).decode()
        self.assertEqual(QP.main(["post", "--report-b64", good, "--issue", "27", "--repo", "drknss89/darts-scorer", "--dry-run"]), 0)
        for bad in (base64.b64encode(b"hello @owner").decode(), "!!notb64", base64.b64encode("```\nFROM: QA runneré".encode()).decode()):
            self.assertEqual(QP.main(["post", "--report-b64", bad, "--issue", "27", "--repo", "drknss89/darts-scorer", "--dry-run"]), 2)

class Workflow(unittest.TestCase):
    def setUp(self):   # comments removed: only what GitHub executes is checked
        raw = open(os.path.join(ROOT, ".github", "workflows", "qa-tests.yml")).read()
        self.t = "\n".join(re.sub(r"\s+#(?![^'\"]*['\"]\s*$).*$", "", l) for l in raw.splitlines() if not l.lstrip().startswith("#")) + "\n"
    def test_triggers_and_gate(self):
        self.assertIn("workflow_dispatch:", self.t)
        for bad in ("pull_request", "workflow_run", "issue_comment", "schedule:", "push:"): self.assertNotIn(bad, self.t)
        self.assertEqual(self.t.count("vars.DARTS_QA_RUNNER == 'enabled'"), 2); self.assertEqual(self.t.count("github.triggering_actor == 'drknss89'"), 2)
    def test_permissions(self):
        self.assertIn("\npermissions: {}\n", self.t)
        perms = re.findall(r"^    permissions:\n((?:      \S.*\n)+)", self.t, re.M)
        self.assertEqual([p.strip() for p in perms], ["contents: read", "issues: write"])
        for bad in ("id-token", "secrets.", "environment:", "self-hosted", "contents: write", "pull-requests: write", "actions: write"): self.assertNotIn(bad, self.t)
    def test_actions_pinned(self):
        for u in re.findall(r"uses: (\S+)", self.t): self.assertRegex(u, r"@[0-9a-f]{40}\Z")
    def test_checkouts_without_credentials(self):
        self.assertEqual(self.t.count("uses: actions/checkout@"), self.t.count("persist-credentials: false"))
    def test_inputs_never_in_shell_text(self):
        for block in re.findall(r"run: (\|\n(?:          .*\n)+|.*\n)", self.t): self.assertNotIn("inputs.", block)

if __name__ == "__main__":
    unittest.main(verbosity=1)
