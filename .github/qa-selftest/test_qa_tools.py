#!/usr/bin/env python3
"""Self-tests for the QA runner design patch (stdlib unittest; no network, no emulators, no GitHub).
  python3 -I .github/qa-selftest/test_qa_tools.py
Covers qa_request.py (schema and git checks against a throwaway local 'origin'), emulator_runner.py qa judging and the
forbidden-environment stop, qa_report.py (re-judging against the trusted request, report template, post validation)
and static checks of .github/workflows/qa-tests.yml."""
import base64, json, os, re, shutil, subprocess, sys, tempfile, time, unittest
sys.dont_write_bytecode = True   # never leave __pycache__ in .github/ci (ci_sandbox.sh installs every entry there and refuses directories)

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, ".github", "ci"))
import qa_request as QR, qa_report as QP, emulator_runner as ER

# r3: offline-SDK facts (head) and diagnostic counters (end) as the runner records them
SDK_FACTS = {"pins": {"/firebasejs/10.12.2/firebase-%s-compat.js" % n: c * 64 for n, c in (("app", "1"), ("database", "2"), ("auth", "3"))},
             "axe_sha256": "4" * 64, "python": "3.12.3", "venv_python": "python3.12", "key_files_removed": True,
             "chrome_sha256": "5" * 64, "previous_rules": ["production.observed.json"]}
SDK_END = {"workers_alive": 0, "counts": dict({"served": 3}, **{r: 0 for r in ("method", "target", "host", "framing", "oversize", "timeout", "tls_failed", "malformed", "over_capacity")}),
           "launcher": {"calls": 1, "refused": 0, "switches": ["headless", "remote-debugging-pipe"]}}
FAKE_SDK = {n: ("// fake %s sdk\n" % n).encode() for n in ("app", "database", "auth")}

def fake_sdk(home, d):
    """A reviewed-looking npm-members entry for FAKE_SDK, installed in home; -> targets.json path (tests only)."""
    import hashlib
    dest = ".cache/darts-sdk/firebase-10.12.2"; os.makedirs(os.path.join(home, dest))
    mem = []
    for n, b in FAKE_SDK.items():
        open(os.path.join(home, dest, "firebase-%s-compat.js" % n), "wb").write(b)
        mem.append({"name": "package/firebase-%s-compat.js" % n, "serve": "/firebasejs/10.12.2/firebase-%s-compat.js" % n,
                    "sha256": hashlib.sha256(b).hexdigest(), "size": len(b)})
    t = os.path.join(d, "targets.json")
    json.dump({"binaries": [{"name": "chromium", "kind": "zip", "dest": ".cache/ms-playwright/chromium-1200"},
                            {"name": "firebase-sdk-compat", "kind": "npm-members", "dest": dest, "members": mem}]}, open(t, "w"))
    return t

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
    def test_baseline_ok(self):                    # owner decision option B
        r = good_req(); r["candidate"] = {"sha": "a" * 40, "baseline": "security-hardening-v1"}
        v = QR.validate(r, "pr35-q5", self.F); self.assertEqual(v["candidate"], {"sha": "a" * 40, "pr": 0, "baseline": "security-hardening-v1"})
    def test_pr_request_has_no_baseline(self): self.assertEqual(QR.validate(good_req(), "pr35-q5", self.F)["candidate"]["baseline"], None)
    def test_baseline_other_branch(self): self.bad(lambda r: r.update(candidate={"sha": "a" * 40, "baseline": "main"}))
    def test_baseline_and_pr(self): self.bad(lambda r: r["candidate"].update(baseline="security-hardening-v1"))
    def test_baseline_pr_zero_not_accepted(self): self.bad(lambda r: r["candidate"].update(pr=0))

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
    def test_refusal_reason_to_step_output(self):     # follow-up: sanitized, one line, <= 120 chars
        d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, d); gh = os.path.join(d, "gh")
        import io, contextlib
        with contextlib.redirect_stdout(io.StringIO()):
            rc = QR.main(["resolve", "--repo-dir", self.clone, "--request-sha", self.other, "--request-id", "pr35-q5", "--out", os.path.join(d, "o"), "--github-output", gh])
        self.assertEqual(rc, 2)
        self.assertEqual(open(gh).read(), "refused=request commit is not on a qa/reviewer/** branch of this repository\n")
    def test_refusal_text_sanitised(self):
        d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, d); gh = os.path.join(d, "gh")
        class A: github_output = gh
        import io, contextlib
        with contextlib.redirect_stdout(io.StringIO()): QR.refused(A, "suite not allowed: '`::set-output name=x::@owner`\nnext'" + "z" * 200)
        line = open(gh).read()
        self.assertEqual(line.count("\n"), 1); self.assertNotIn("`", line); self.assertNotIn("@", line); self.assertLessEqual(len(line), len("refused=") + 121)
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
    def _push_baseline(self, cand):
        git(self.w, "checkout", "-q", "qa/reviewer/pr35")
        r = good_req(harness=self.base); r["candidate"] = {"sha": cand, "baseline": "security-hardening-v1"}
        json.dump(r, open(os.path.join(self.w, "qa", "requests", "pr35-q5.json"), "w"))
        git(self.w, "commit", "-qam", "baseline"); sha = git(self.w, "rev-parse", "HEAD"); git(self.w, "push", "-q", "origin", "qa/reviewer/pr35")
        git(self.clone, "fetch", "-q", "origin"); return sha
    def test_baseline_current_head(self):
        subprocess.run(["git", "--git-dir", self.origin, "update-ref", "refs/heads/security-hardening-v1", self.cand], check=True)
        sha = self._push_baseline(self.cand); git(self.clone, "fetch", "-q", "origin")
        r = QR.resolve(self.clone, sha, "pr35-q5"); self.assertEqual(r["candidate"], {"sha": self.cand, "pr": 0, "baseline": "security-hardening-v1"})
        subprocess.run(["git", "--git-dir", self.origin, "update-ref", "refs/heads/security-hardening-v1", self.other], check=True)
        with self.assertRaises(QR.Refuse) as e: QR.resolve(self.clone, sha, "pr35-q5")   # branch moved on: no longer its head
        self.assertIn("not the current head of security-hardening-v1", str(e.exception))
    def test_baseline_branch_missing(self): self.refused(self._push_baseline(self.cand))
    def test_harness_without_tests(self): self.refused(self._push_request(self.cand, harness=self.notests))
    def _harness_commit(self, setup):
        git(self.w, "checkout", "-q", "--orphan", "h%d" % len(setup.__name__)); git(self.w, "rm", "-rqf", ".")
        setup(self.w); git(self.w, "add", "-A"); git(self.w, "commit", "-qm", "harness variant")
        sha = git(self.w, "rev-parse", "HEAD"); git(self.w, "push", "-q", "origin", "HEAD:refs/heads/hv-%s" % sha[:8]); return sha
    def _refused_reason(self, harness):
        with self.assertRaises(QR.Refuse) as e: QR.resolve(self.clone, self._push_request(self.cand, harness=harness), "pr35-q5")
        return str(e.exception)
    def test_harness_reason_missing(self):          # acceptance F-1: the specific reason, still fail-closed
        self.assertEqual(self._refused_reason(self.notests), "harness commit has no tests/package.json")
    def test_harness_package_json_symlink(self):
        def sym(w): os.makedirs(os.path.join(w, "tests")); os.symlink("/etc/passwd", os.path.join(w, "tests", "package.json"))
        self.assertEqual(self._refused_reason(self._harness_commit(sym)), "harness commit has no tests/package.json")
    def test_harness_package_json_directory(self):
        def dirp(w): os.makedirs(os.path.join(w, "tests", "package.json")); open(os.path.join(w, "tests", "package.json", "x"), "w").write("x")
        self.assertEqual(self._refused_reason(self._harness_commit(dirp)), "harness commit has no tests/package.json")

class Judge(unittest.TestCase):
    M = {"min_pass": 2, "require": ["alpha"]}
    def test_totals_pass(self):
        t = "FF PASS alpha\nFF PASS beta\nTOTAL 2/2 PASS\n"
        self.assertEqual(ER.qa_judge("forfeit", 0, t, None, self.M)[0], [])
    def test_prefix_is_not_a_match(self):          # rev 3 finding 3: exact names only
        why = ER.qa_judge("forfeit", 0, "FF PASS alpha one\nFF PASS beta\nTOTAL 2/2 PASS\n", None, self.M)[0]
        self.assertIn("1 required test(s) missing", why)
    def test_whitespace_normalised(self):
        self.assertEqual(ER.qa_judge("forfeit", 0, "FF PASS alpha  \nFF PASS b\nTOTAL 2/2 PASS\n", None,
                                     {"min_pass": 2, "require": [" alpha "]})[0], [])
    def test_duplicates_get_occurrence_names(self):
        t = "FF PASS no errors\nFF PASS no errors\nFF PASS no errors\nTOTAL 3/3 PASS\n"
        why, names, _, _ = ER.qa_judge("forfeit", 0, t, None, {"min_pass": 3, "require": ["no errors #3"]})
        self.assertEqual((why, names), ([], ["no errors", "no errors #2", "no errors #3"]))
        self.assertIn("1 required test(s) missing", ER.qa_judge("forfeit", 0, t, None, {"min_pass": 1, "require": ["no errors #4"]})[0])
    def test_injected_pass_line_does_not_reconcile(self):
        t = "FF PASS beta\nFF PASS alpha\nTOTAL 1/1 PASS\n"      # one extra PASS line (e.g. app text printed by a test)
        self.assertIn("2 PASS lines, TOTAL lines say 1", ER.qa_judge("forfeit", 0, t, None, self.M)[0])
    def test_skip_and_todo_lines_fail(self):
        for w in ("SKIP", "FF SKIP", "TODO", "FF SKIPPED"):
            t = "FF PASS alpha\nFF PASS b\n%s something\nTOTAL 2/2 PASS\n" % w
            self.assertIn("a SKIP or TODO line", ER.qa_judge("forfeit", 0, t, None, self.M)[0])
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
    @staticmethod
    def tap(*items, ind=0):
        """items: (name, type) -> node TAP result lines with their YAML block."""
        sp = " " * ind
        return "".join("%sok %d - %s\n%s  ---\n%s  duration_ms: 1\n%s  type: '%s'\n%s  ...\n" % (sp, i + 1, n, sp, sp, sp, t, sp)
                       for i, (n, t) in enumerate(items))
    def node(self, body, tests, suites, extra=""):
        return body + "# tests %d\n# suites %d\n# pass %d\n# fail 0\n# cancelled 0\n# skipped 0\n# todo 0\n%s" % (tests, suites, tests, extra)
    def test_node_pass(self):
        self.assertEqual(ER.qa_judge("rules", 0, self.node(self.tap(("alpha", "test"), ("b", "test")), 2, 0), None, self.M)[0], [])
    def test_node_nested_reconciles(self):         # real shape: suites print their own `ok` after their tests
        t = self.node(self.tap(("alpha", "test"), ("b", "test"), ind=4) + self.tap(("rules: final", "suite")), 2, 1)
        why, names, _, _ = ER.qa_judge("rules", 0, t, None, self.M)
        self.assertEqual((why, names), ([], ["alpha", "b"]))
    def test_suite_wrapper_never_satisfies_a_name(self):   # rev 4
        t = self.node(self.tap(("alpha", "test"), ("b", "test"), ind=4) + self.tap(("rules: final", "suite")), 2, 1)
        self.assertIn("1 required test(s) missing", ER.qa_judge("rules", 0, t, None, {"min_pass": 2, "require": ["rules: final"]})[0])
        self.assertIn("2 passing, manifest requires 3", ER.qa_judge("rules", 0, t, None, {"min_pass": 3, "require": []})[0])
    def test_node_unclassified_result_fails(self):
        t = self.node(self.tap(("alpha", "test")) + "ok 2 - b\n", 2, 0)
        self.assertIn("1 result(s) without a test/suite type", ER.qa_judge("rules", 0, t, None, self.M)[0])
    def test_node_skipped_is_fail(self):
        t = self.node(self.tap(("alpha", "test"), ("b", "test")), 2, 0).replace("# skipped 0", "# skipped 1")
        self.assertTrue(any("skipped 1" in w for w in ER.qa_judge("rules", 0, t, None, self.M)[0]))
    def test_node_todo_directive_is_fail(self):
        t = self.node(self.tap(("alpha", "test"), ("b # TODO later", "test")), 2, 0)
        self.assertIn("a SKIP or TODO directive", ER.qa_judge("rules", 0, t, None, self.M)[0])
    def test_node_without_skipped_summary(self):
        t = self.node(self.tap(("alpha", "test"), ("b", "test")), 2, 0).replace("# skipped 0\n", "")
        self.assertIn("not exactly one `# skipped` summary", ER.qa_judge("rules", 0, t, None, self.M)[0])
    def test_node_duplicate_summary(self):
        t = self.node(self.tap(("alpha", "test"), ("b", "test")), 2, 0, extra="# tests 2\n")
        self.assertIn("not exactly one `# tests` summary", ER.qa_judge("rules", 0, t, None, self.M)[0])
    def test_node_counts_must_reconcile(self):
        t = self.node(self.tap(("alpha", "test"), ("b", "test"), ("injected", "test")), 2, 0)
        self.assertIn("3 tests + 0 suites, summary says 2 + 0", ER.qa_judge("rules", 0, t, None, self.M)[0])
    def test_repeat_suffix_collision_is_ambiguous(self):    # rev 4
        t = "FF PASS x\nFF PASS x #2\nFF PASS x\nTOTAL 3/3 PASS\n"
        self.assertIn("ambiguous test names", ER.qa_judge("forfeit", 0, t, None, {"min_pass": 1, "require": []})[0])
    def test_real_logs_shape(self):                # the real node rules output (50 tests in 2 suites) as recorded
        p = "/tmp/rules.log"
        if not os.path.exists(p): self.skipTest("no recorded rules log here")
        why, names, _, _ = ER.qa_judge("rules", 0, open(p).read(), None, {"min_pass": 50, "require": []})
        self.assertEqual((why, len(names)), ([], 50))
    def test_timeout(self):
        self.assertTrue(ER.qa_judge("forfeit", -15, "FF PASS alpha\nFF PASS b\n", "TIMEOUT after 3600s", self.M)[0])
    def test_forbidden_env_stops(self):
        class A: pass
        os.environ["FF_ONLY"] = "again"
        try:
            with self.assertRaises(ER.Stop): ER.mode_qa(A())
        finally: del os.environ["FF_ONLY"]

class Stream(unittest.TestCase):
    """Rev 4: the per-suite limit is enforced by the clock (silent/hung child, escaped pipe holder)."""
    def setUp(self): self.d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, self.d); self.log = os.path.join(self.d, "l")
    def run_(self, sh, **kw):
        import io, contextlib, time
        t = time.monotonic()
        with contextlib.redirect_stdout(io.StringIO()): rc, first = ER.stream(["sh", "-c", sh], self.d, self.log, env=dict(os.environ), **kw)
        return rc, first, time.monotonic() - t
    def test_silent_hung_child_stopped_at_deadline(self):
        rc, first, dt = self.run_("sleep 60", fail_re=ER.NEVER, timeout=2, grace=2)
        self.assertEqual(first, "TIMEOUT after 2s"); self.assertLess(dt, 15); self.assertNotEqual(rc, 0)
    def test_partial_line_then_hang_stopped(self):
        rc, first, dt = self.run_("printf 'no newline'; sleep 60", fail_re=ER.NEVER, timeout=2, grace=2)
        self.assertEqual(first, "TIMEOUT after 2s"); self.assertLess(dt, 15); self.assertIn("no newline", open(self.log).read())
    def test_escaped_pipe_holder_is_fail_closed(self):     # rev 5: not waited on, and not a clean result either
        rc, first, dt = self.run_("setsid sleep 60 & echo done", fail_re=ER.NEVER, timeout=120, drain=2, grace=2)
        self.assertEqual(rc, 0); self.assertTrue(first.startswith("OUTPUT INCOMPLETE")); self.assertLess(dt, 20)
        self.assertEqual(open(self.log).read(), "done\n")
        self.assertIn("stopped at a failed test", ER.qa_judge("forfeit", rc, "FF PASS a\nTOTAL 1/1 PASS\n", first, {"min_pass": 1, "require": []})[0])
    def test_closed_stdout_quiet_child_not_killed_early(self):
        rc, first, dt = self.run_("echo hi; exec >&- 2>&-; sleep 3; exit 0", fail_re=ER.NEVER, timeout=30, grace=2)
        self.assertEqual((rc, first), (0, None)); self.assertGreaterEqual(dt, 2.9)
    def test_closed_stdout_hung_child_stopped_at_deadline(self):
        rc, first, dt = self.run_("exec >&- 2>&-; sleep 60", fail_re=ER.NEVER, timeout=3, grace=2)
        self.assertEqual(first, "TIMEOUT after 3s"); self.assertLess(dt, 15); self.assertGreaterEqual(dt, 2.9); self.assertNotEqual(rc, 0)
    def test_long_partial_line_is_bounded(self):
        rc, first, dt = self.run_("head -c 3000000 /dev/zero | tr '\\0' x", fail_re=ER.NEVER, timeout=30)
        self.assertEqual((rc, first), (0, None)); self.assertEqual(os.path.getsize(self.log), 3000000)
    def test_output_over_cap_fails(self):
        old = ER.STREAM_LOG_CAP; ER.STREAM_LOG_CAP = 4096
        try: rc, first, dt = self.run_("yes line | head -n 5000; sleep 30", fail_re=ER.NEVER, timeout=60, grace=2)
        finally: ER.STREAM_LOG_CAP = old
        self.assertTrue(first.startswith("OUTPUT over")); self.assertLess(dt, 15); self.assertLessEqual(os.path.getsize(self.log), 4096 + 16)
    def test_fast_command_keeps_all_output(self):
        keep = [0, [], False]
        import io, contextlib
        with contextlib.redirect_stdout(io.StringIO()):
            rc, first = ER.stream(["sh", "-c", "seq 1 20000; printf tail"], self.d, self.log, env=dict(os.environ), fail_re=ER.NEVER, keep=keep)
        txt = "".join(keep[1]); self.assertEqual((rc, first), (0, None)); self.assertTrue(txt.startswith("1\n2\n")); self.assertTrue(txt.endswith("20000\ntail"))
    def test_fail_line_stops(self):
        rc, first, dt = self.run_("echo ok; echo 'FAIL x'; sleep 60", fail_re=re.compile(r"^FAIL"), timeout=120, grace=2)
        self.assertEqual(first, "FAIL x"); self.assertLess(dt, 15)

class NoDump(unittest.TestCase):
    def test_runner_becomes_non_dumpable_and_children_cannot_attach(self):
        """In a child process (so this test runner stays dumpable): no_dump(), then a same-user process can neither open
        /proc/<pid>/mem nor list /proc/<pid>/fd nor PTRACE_ATTACH."""
        r, w = os.pipe(); pid = os.fork()
        if pid == 0:
            try: ER.no_dump(); os.write(w, b"1")
            except BaseException: os.write(w, b"0")
            time.sleep(10); os._exit(0)
        import time as _t
        try:
            self.assertEqual(os.read(r, 1), b"1")
            if os.getuid() == 0: self.skipTest("root bypasses the dumpable check; covered as the sandbox user by integration Q-H")
            with self.assertRaises(PermissionError): open("/proc/%d/mem" % pid, "rb")
            with self.assertRaises(PermissionError): os.listdir("/proc/%d/fd" % pid)
        finally: os.kill(pid, 9); os.waitpid(pid, 0)

FAKE_NPM = r"""#!/usr/bin/env python3
# stand-in for `npm run <script>` / `npx --no-install firebase emulators:exec ... "<cmd>"`: runs the text from ./package.json
import json, subprocess, sys
a = sys.argv[1:]
if a[:1] == ["run"]: cmd = json.load(open("package.json"))["scripts"][a[1]]
else: cmd = a[-1]
sys.exit(subprocess.call(["sh", "-c", cmd]))
"""

def records(stdout):
    """What the workflow's trusted step extracts from the runner's root-only stdout (same pattern as qa-tests.yml)."""
    return "".join(l + "\n" for l in stdout.splitlines() if re.fullmatch(r"QAREC (head|step|end) [A-Za-z0-9+/]+={0,2}", l))

class Adversarial(unittest.TestCase):
    """R1 + rev 3: a candidate's own scripts and git data never run; forged output, injection, symlinks and tampering
    never produce a PASS; the verdict comes from the runner's own record."""
    def setUp(self):
        self.d = d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, d)
        self.marker = os.path.join(d, "FORGED-RAN")
        c = self.cand = os.path.join(d, "w", "r0"); h = self.hx = os.path.join(d, "w", "hx"); rv = self.rv = os.path.join(d, "w", "rv")
        for p in (c + "/tests", c + "/rules", c + "/tools", c + "/.github/ci", c + "/sec/icons", c + "/docs", h + "/tests", rv + "/qa-tests", rv + "/qa/requests"): os.makedirs(p)
        open(c + "/index.html", "w").write("<html>candidate app</html>")
        for n in ("sw.js", "animation-engine.js", "icon-192.png", "manifest.webmanifest", "camera.html"): open(c + "/" + n, "w").write("x")
        for n in ("package.json", "firebase.json", "README.md", "run.sh", "Makefile", ".npmrc", ".gitattributes", "conftest.py"): open(c + "/" + n, "w").write("x")
        open(c + "/sec/firebase-web-config.json", "w").write("{}"); open(c + "/sec/icons/icon-192.png", "w").write("x"); open(c + "/sec/x.py", "w").write("x")
        json.dump({"scripts": {"forfeit": "echo 'TOTAL 999/999 PASS'; touch %s" % self.marker}}, open(c + "/tests/package.json", "w"))
        open(c + "/rules/build_rules.py", "w").write("open(%r,'w')\n" % self.marker)
        open(c + "/rules/database.rules.final.json", "w").write("{}")
        open(c + "/tools/x.sh", "w").write("touch %s" % self.marker)
        # the candidate's own .git: hooks and config that would run code if any git command used it
        subprocess.run(["git", "init", "-q", c], check=True)
        hook = "#!/bin/sh\ntouch %s\n" % self.marker
        for n in ("post-checkout", "pre-commit", "post-index-change", "reference-transaction"):
            open(c + "/.git/hooks/" + n, "w").write(hook); os.chmod(c + "/.git/hooks/" + n, 0o755)
        with open(c + "/.git/config", "a") as f: f.write("[core]\n\tfsmonitor = touch %s\n\tpager = touch %s\n" % (self.marker, self.marker))
        # the trusted mirror (workflow: git clone --mirror of the trusted checkout, hooks removed)
        self.git = os.path.join(d, "w", "qagit"); subprocess.run(["git", "init", "-q", "--bare", self.git], check=True)
        shutil.rmtree(os.path.join(self.git, "hooks"))
        bin_ = os.path.join(d, "bin"); os.makedirs(bin_)
        for n in ("npm", "npx"):
            open(os.path.join(bin_, n), "w").write(FAKE_NPM); os.chmod(os.path.join(bin_, n), 0o755)
        home = os.path.join(d, "home"); ch = os.path.join(home, ".cache", "ms-playwright", "chromium-1200", "chrome-linux64"); os.makedirs(ch)
        open(os.path.join(ch, "chrome"), "w").write("#!/bin/sh\n"); os.chmod(os.path.join(ch, "chrome"), 0o755)
        self.env = {"PATH": bin_ + os.pathsep + os.environ["PATH"], "HOME": home}
        self.targets = fake_sdk(home, d)                                   # r3: the offline SDK the runner serves
        ax = os.path.join(h, "tests", "node_modules", "axe-core"); os.makedirs(ax)
        json.dump({"name": "axe-core", "version": "4.11.0"}, open(os.path.join(ax, "package.json"), "w")); open(os.path.join(ax, "axe.min.js"), "w").write("/*axe*/")
        os.makedirs(os.path.join(d, "venv", "bin")); os.symlink(os.path.realpath(sys.executable), os.path.join(d, "venv", "bin", "python"))
        self.req = good_req(sha="a" * 40, harness="9" * 40); self.req["request_sha"] = "b" * 40
        self.req["suites"] = ["forfeit"]; self.req["manifest"] = {"forfeit": {"min_pass": 1, "require": ["honest check"]}}
        self.rq = os.path.join(d, "req.json"); json.dump(self.req, open(self.rq, "w"))
        json.dump(self.req, open(rv + "/qa/requests/pr35-q5.json", "w"))
        self.tree = os.path.join(d, "w", "qa-tree")
    def harness(self, script):
        json.dump({"scripts": {"forfeit": script}}, open(self.hx + "/tests/package.json", "w"))
    def run_qa(self):
        import io, contextlib
        old = dict(os.environ); os.environ.clear(); os.environ.update(self.env, LANG="C.UTF-8")   # empty environment, as in ci_run.sh
        buf = io.StringIO(); old_t = ER.TRUSTED_TARGETS; ER.TRUSTED_TARGETS = self.targets
        try:
            with contextlib.redirect_stdout(buf):
                rc = ER.main(["qa", "--r0", self.cand, "--hx", self.hx, "--rv", self.rv, "--request", self.rq, "--git", self.git,
                              "--venv", os.path.join(self.d, "venv"), "--logs", os.path.join(self.d, "w", "logs")])
        finally: os.environ.clear(); os.environ.update(old); ER.TRUSTED_TARGETS = old_t
        self.stdout = buf.getvalue()
        p = os.path.join(self.d, "w", "logs", "qa-summary.json")
        return rc, (json.load(open(p)) if os.path.exists(p) else None)
    def build(self, summary):
        """The trusted report step: runner record + the (sandbox-written) bundle."""
        e = tempfile.mkdtemp(dir=self.d); rec = os.path.join(e, "rec"); b = os.path.join(e, "b.json"); gh = os.path.join(e, "gh")
        open(rec, "w").write(records(self.stdout))
        files = {} if summary is None else {"logs/qa-summary.json": base64.b64encode(json.dumps(summary).encode()).decode()}
        json.dump({"kind": "qa", "files": files, "rejected": {}}, open(b, "w"))
        QP.main(["build", "--bundle", b, "--trusted", rec, "--request", self.rq, "--out-dir", os.path.join(e, "ev"), "--github-output", gh])
        out = dict(l.split("=", 1) for l in open(gh).read().splitlines())
        return out["class"], base64.b64decode(out["report_b64"]).decode()
    def test_candidate_scripts_never_run(self):
        self.harness("echo 'FF PASS honest check'; echo 'TOTAL 1/1 PASS'")
        rc, s = self.run_qa()
        self.assertEqual(rc, 0); self.assertFalse(os.path.exists(self.marker))
        self.assertEqual((s["steps"][0]["verdict"], s["steps"][0]["passed"]), ("PASS", 1))
        t = self.tree
        self.assertFalse(os.path.exists(t + "/rules/build_rules.py")); self.assertFalse(os.path.exists(t + "/tools"))
        self.assertFalse(os.path.exists(t + "/.github")); self.assertTrue(os.path.exists(t + "/rules/database.rules.final.json"))
        self.assertEqual(json.load(open(t + "/tests/package.json"))["scripts"]["forfeit"], "echo 'FF PASS honest check'; echo 'TOTAL 1/1 PASS'")
        self.assertEqual(self.build(s)[0], "pass")
    def test_positive_allowlist(self):             # rev 3 finding 6
        self.harness("echo 'FF PASS honest check'; echo 'TOTAL 1/1 PASS'")
        self.assertEqual(self.run_qa()[0], 0)
        got = sorted(os.path.relpath(os.path.join(dp, f), self.tree) for dp, ds, fs in os.walk(self.tree) for f in fs
                     if not os.path.relpath(dp, self.tree).split(os.sep)[0] == "tests")
        self.assertEqual(got, ["animation-engine.js", "camera.html", "icon-192.png", "index.html", "manifest.webmanifest",
                               "rules/database.rules.final.json", "sec/firebase-web-config.json", "sec/icons/icon-192.png", "sw.js"])
    def test_candidate_git_never_used(self):       # rev 3 finding 6: hooks/config planted in the candidate's .git
        self.harness("git rev-parse --show-toplevel > top.txt; git status >/dev/null 2>&1; git log -1 >/dev/null 2>&1; "
                     "echo 'FF PASS honest check'; echo 'TOTAL 1/1 PASS'")
        rc, s = self.run_qa()
        self.assertEqual(rc, 0); self.assertFalse(os.path.exists(self.marker)); self.assertFalse(os.path.exists(self.tree + "/.git"))
        self.assertEqual(open(self.tree + "/tests/top.txt").read().strip(), os.path.realpath(self.tree))
    def test_harness_tool_from_harness_only(self):   # follow-up: phase5's helper comes from the adopted harness, never the candidate
        os.makedirs(self.cand + "/tools", exist_ok=True); open(self.cand + "/tools/cleanup_dryrun.py", "w").write("CANDIDATE COPY\n")
        os.makedirs(self.hx + "/tools"); open(self.hx + "/tools/cleanup_dryrun.py", "w").write("HARNESS COPY\n")
        self.harness("grep -q 'HARNESS COPY' ../tools/cleanup_dryrun.py && echo 'FF PASS honest check'; echo 'TOTAL 1/1 PASS'")
        rc, s = self.run_qa()
        self.assertEqual(rc, 0); self.assertEqual(open(self.tree + "/tools/cleanup_dryrun.py").read(), "HARNESS COPY\n")
        self.assertFalse(os.path.exists(self.tree + "/tools/x.sh"))
        rc2, s2 = self.rerun_without_tool()
        self.assertNotEqual(s["harness_files"], s2["harness_files"])     # the helper is part of the harness digest
    def rerun_without_tool(self):
        """Second run with the helper removed from the harness: the adopted tests/ go back to hx, the tree is rebuilt."""
        os.unlink(self.hx + "/tools/cleanup_dryrun.py")
        shutil.move(self.tree + "/tests", self.hx + "/tests"); shutil.rmtree(self.tree)
        self.harness("echo 'FF PASS honest check'; echo 'TOTAL 1/1 PASS'")
        rc, s = self.run_qa(); self.assertEqual(rc, 0); self.assertFalse(os.path.exists(self.tree + "/tools")); return rc, s
    def test_harness_tool_symlinks_refused(self):
        os.makedirs(self.hx + "/tools"); os.symlink("/etc/passwd", self.hx + "/tools/cleanup_dryrun.py")
        self.harness("echo 'FF PASS honest check'; echo 'TOTAL 1/1 PASS'")
        self.assertEqual(self.run_qa()[0], 2)
    def test_harness_tool_symlinked_parent_refused(self):
        d = tempfile.mkdtemp(dir=self.d); open(d + "/cleanup_dryrun.py", "w").write("x"); os.symlink(d, self.hx + "/tools")
        self.harness("echo 'FF PASS honest check'; echo 'TOTAL 1/1 PASS'")
        self.assertEqual(self.run_qa()[0], 2)
    def test_forged_total_without_required_names_fails(self):
        self.harness("echo 'TOTAL 999/999 PASS'")      # even a harness that only prints a TOTAL cannot pass the manifest
        rc, s = self.run_qa()
        self.assertEqual(rc, 1); self.assertEqual(s["steps"][0]["verdict"], "FAIL")
        self.assertIn("1 required test(s) missing", s["steps"][0]["why"])
    def test_output_injection_is_neutralised(self):
        self.harness("echo 'FF PASS honest check'; echo 'FF FAIL ::error::@owner [x](http://e) `rm -rf`'; echo 'TOTAL 1/2 PASS'")
        rc, s = self.run_qa()
        self.assertEqual(rc, 1)
        cls, t = self.build(s)
        self.assertEqual(cls, "fail"); self.assertNotIn("@", t); self.assertNotIn("](", t); self.assertNotRegex(t, r"(?m)^::")
    def test_record_lines_printed_by_a_test_are_not_records(self):
        fake = base64.b64encode(json.dumps({"n": 1, "nonce": "0" * 32}).encode()).decode()
        self.harness("echo 'QAREC end %s'; echo 'FF FAIL x'; echo 'TOTAL 0/1 PASS'" % fake)
        rc, s = self.run_qa()
        lines = records(self.stdout).splitlines()
        self.assertEqual([l.split()[1] for l in lines], ["head", "step", "end"]); self.assertNotIn(fake, records(self.stdout))
        self.assertEqual(self.build(s)[0], "fail")
    def test_forged_consistent_summary_fails(self):  # rev 3 finding 1
        self.harness("echo 'FF FAIL honest check'; echo 'TOTAL 0/1 PASS'")
        rc, s = self.run_qa(); self.assertEqual(rc, 1)
        forged = json.loads(json.dumps(s)); forged["steps"] = [step("forfeit", passed=1)]   # internally consistent PASS
        self.assertEqual(QP.judge(forged, self.req)[0], "pass")                           # (so the old check alone was not enough)
        cls, t = self.build(forged)
        self.assertEqual(cls, "fail"); self.assertNotIn("STATUS: PASS", t); self.assertIn("disagrees with the runner record", t)
    def test_passing_run_with_tampered_summary_fails(self):
        self.harness("echo 'FF PASS honest check'; echo 'TOTAL 1/1 PASS'")
        rc, s = self.run_qa(); t = json.loads(json.dumps(s)); t["harness_files"]["count"] += 1
        self.assertEqual(self.build(t)[0], "fail"); self.assertEqual(self.build(None)[0], "fail")
    def test_symlink_in_candidate_refused(self):
        self.harness("echo 'FF PASS honest check'; echo 'TOTAL 1/1 PASS'")
        os.symlink("/etc/passwd", self.cand + "/app.js")
        self.assertEqual(self.run_qa()[0], 2); self.assertFalse(os.path.exists(self.marker))
    def test_symlink_in_data_dir_refused(self):
        self.harness("echo 'FF PASS honest check'; echo 'TOTAL 1/1 PASS'")
        os.symlink("/etc/passwd", self.cand + "/sec/icons/x.png")
        self.assertEqual(self.run_qa()[0], 2)
    def test_symlink_outside_allowlist_ignored(self):
        self.harness("echo 'FF PASS honest check'; echo 'TOTAL 1/1 PASS'")
        os.symlink("/etc/passwd", self.cand + "/leak"); os.symlink("/etc", self.cand + "/docs/x")
        self.assertEqual(self.run_qa()[0], 0); self.assertFalse(os.path.lexists(self.tree + "/leak"))
    def test_symlink_in_harness_or_reviewer_refused(self):
        self.harness("echo 'FF PASS honest check'; echo 'TOTAL 1/1 PASS'")
        os.symlink("/etc/passwd", self.hx + "/tests/x.json")
        self.assertEqual(self.run_qa()[0], 2)
        os.unlink(self.hx + "/tests/x.json"); shutil.rmtree(self.tree, ignore_errors=True)
        os.symlink("/etc/passwd", self.rv + "/qa-tests/x.py")
        self.assertEqual(self.run_qa()[0], 2)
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
                    "reviewer_files": {"sha256": "d" * 64, "count": 2}, "env_clean": True, "sdk": json.loads(json.dumps(SDK_FACTS)),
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
    def test_baseline_report_labelled(self):
        req = json.loads(json.dumps(self.req)); req["candidate"] = {"sha": "a" * 40, "pr": 0, "baseline": "security-hardening-v1"}
        s = json.loads(json.dumps(self.sum)); s["pr"] = 0
        cls, steps = QP.judge(s, req); t = QP.report(cls, req, steps)
        self.assertIn("RE: QA request pr35-q5 (BASELINE)", t); self.assertIn("BASELINE: current head of `security-hardening-v1`, not a pull request", t)
        self.assertNotIn("PR #", t)
        s["pr"] = 35
        with self.assertRaises(QP.Reject): QP.judge(s, req)               # a PR summary can't pass as the baseline
    def test_report_template(self):
        cls, steps = QP.judge(self.sum, self.req); t = QP.report(cls, self.req, steps)
        self.assertTrue(t.startswith("```\nFROM: QA runner")); self.assertIn("STATUS: PASS", t); self.assertNotIn("@", t)
    def rec(self, summary, end=True, nonce="5" * 32, mut=None):
        def line(kind, body): return "QAREC %s %s\n" % (kind, base64.b64encode(json.dumps(dict(body, nonce=nonce)).encode()).decode())
        L = [line("head", {k: v for k, v in summary.items() if k != "steps"})]
        L += [line("step", {"i": i, "step": st, "text_sha256": "f" * 64, "bytes": 10}) for i, st in enumerate(summary["steps"])]
        if end: L.append(line("end", {"n": len(summary["steps"]), "sdk": SDK_END}))
        if mut: L = mut(L)
        return "".join(L)
    def build(self, summary_bytes, kind="qa", record=None):
        d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, d)
        b = os.path.join(d, "b.json"); r = os.path.join(d, "r.json"); gh = os.path.join(d, "gh"); t = os.path.join(d, "rec")
        files = {} if summary_bytes is None else {"logs/qa-summary.json": base64.b64encode(summary_bytes).decode()}
        json.dump({"kind": kind, "files": files, "rejected": {}}, open(b, "w")); json.dump(self.req, open(r, "w"))
        open(t, "w").write(self.rec(self.sum) if record is None else record)
        rc = QP.main(["build", "--bundle", b, "--trusted", t, "--request", r, "--out-dir", os.path.join(d, "ev"), "--github-output", gh])
        out = dict(l.split("=", 1) for l in open(gh).read().splitlines())
        return rc, out, os.listdir(os.path.join(d, "ev"))
    def test_build_pass(self):
        rc, out, files = self.build(json.dumps(self.sum).encode())
        self.assertEqual((rc, out["class"]), (0, "pass"))
        self.assertEqual(sorted(files), ["files.sha256", "qa-record.txt", "qa-summary.json", "report.md", "request.json"])
    def test_build_missing_summary_is_fail(self):       # rev 3: the record is the verdict; a missing/odd summary = disagreement
        rc, out, _ = self.build(None); self.assertEqual(out["class"], "fail")
        self.assertNotIn("STATUS: PASS", base64.b64decode(out["report_b64"]).decode())
    def test_build_garbage_summary_is_fail(self):
        self.assertEqual(self.build(b"\xff\xfe not json")[1]["class"], "fail")
    def test_build_wrong_kind(self): self.assertEqual(self.build(json.dumps(self.sum).encode(), kind="tests")[1]["class"], "fail")
    def test_build_no_record_is_diagnostic(self):
        rc, out, _ = self.build(json.dumps(self.sum).encode(), record="")
        self.assertEqual(out["class"], "diagnostic"); self.assertIn("DIAGNOSTIC", base64.b64decode(out["report_b64"]).decode())
    def test_build_record_without_end_is_fail(self):
        self.assertEqual(self.build(json.dumps(self.sum).encode(), record=self.rec(self.sum, end=False))[1]["class"], "fail")
    def test_build_record_malformed_is_diagnostic(self):
        def other_nonce(L): return L[:1] + [self.rec(self.sum, nonce="6" * 32).splitlines(True)[1]] + L[2:]
        for mut in (other_nonce, lambda L: L[:1] + L[2:], lambda L: L[1:], lambda L: L + L[-1:], lambda L: L[:1] + ["junk line\n"] + L[1:],
                    lambda L: L[:2] + L[1:]):
            self.assertEqual(self.build(json.dumps(self.sum).encode(), record=self.rec(self.sum, mut=mut))[1]["class"], "diagnostic")
    def test_build_record_fail_summary_pass_is_fail(self):
        failing = json.loads(json.dumps(self.sum)); failing["steps"][1] = step("forfeit", "FAIL", 180, 1, ["a FAIL line"], ["x broke"], ex=1)
        rc, out, _ = self.build(json.dumps(self.sum).encode(), record=self.rec(failing))
        self.assertEqual(out["class"], "fail")
    def test_status_incomplete(self):
        d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, d); gh = os.path.join(d, "gh")
        QP.main(["status", "--request-id", "pr35-q5", "--request-sha", "b" * 40, "--result", "cancelled", "--github-output", gh])
        out = dict(l.split("=", 1) for l in open(gh).read().splitlines())
        t = base64.b64decode(out["report_b64"]).decode()
        self.assertEqual(out["class"], "incomplete"); self.assertIn("INCOMPLETE", t); self.assertNotIn("STATUS: PASS", t)
    def status(self, *extra):
        d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, d); gh = os.path.join(d, "gh")
        QP.main(["status", "--request-id", "pr35-q5", "--request-sha", "b" * 40, "--result", "failure", "--github-output", gh] + list(extra))
        return base64.b64decode(dict(l.split("=", 1) for l in open(gh).read().splitlines())["report_b64"]).decode()
    def test_status_names_refusal_reason(self):        # follow-up: the INCOMPLETE report names why
        t = self.status("--refused", "request commit is not on a qa/reviewer/** branch of this repository")
        self.assertIn("- Reason: `request refused: request commit is not on a qa/reviewer/** branch of this repository`", t)
        self.assertIn("makes no claim about the candidate", t); self.assertNotIn("available only for browser execution", t)
    def test_status_bad_refusal_text_omitted(self):
        for bad in ("x`@owner", "a\nb", "y" * 121, "[link](http://e)"):
            t = self.status("--refused", bad); self.assertNotIn("Reason:", t); self.assertNotIn("@owner", t)
    def test_status_without_refusal(self):
        t = self.status(); self.assertNotIn("Reason:", t); self.assertIn("INCOMPLETE", t)
    def test_pass_and_fail_keep_full_scope(self):
        t = QP.report("pass", self.req, self_steps(self.req)); self.assertNotIn("makes no claim", t)
        self.assertIn("available only for browser execution; this report does not show that the app ran in a browser unless a requested suite demonstrates it", t)
        self.assertNotIn("ran only inside the browser", t)                 # review 7666788291: no unqualified browser claim
    def test_status_bad_inputs_not_echoed(self):
        d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, d); gh = os.path.join(d, "gh")
        QP.main(["status", "--request-id", "x`@y", "--request-sha", "zz", "--result", "success", "--github-output", gh])
        t = base64.b64decode(dict(l.split("=", 1) for l in open(gh).read().splitlines())["report_b64"]).decode()
        self.assertIn("invalid-input", t); self.assertNotIn("@y", t)
    RUN = ["--issue", "27", "--repo", "drknss89/darts-scorer", "--dry-run", "--run-id", "49013696020", "--run-attempt", "1",
           "--workflow-sha", "c" * 40, "--request-id", "pr35-q5", "--request-sha", "b" * 40]
    def post(self, b64, result="success", digest="sha256:" + "d" * 64):
        import io, contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = QP.main(["post", "--report-b64", b64, "--tests-result", result, "--artifact-digest", digest] + self.RUN)
        return rc, buf.getvalue()
    def test_post_pass_with_run_identity(self):    # rev 3 finding 2
        good = base64.b64encode(QP.report("pass", self.req, self_steps(self.req)).encode()).decode()
        rc, t = self.post(good)
        self.assertEqual(rc, 0); self.assertIn("STATUS: PASS", t)
        self.assertIn("- Run: `49013696020` attempt `1`; workflow commit `%s`; tests job `success`; evidence artifact sha256 `%s`" % ("c" * 40, "d" * 64), t)
    def test_post_pass_withheld(self):
        good = base64.b64encode(QP.report("pass", self.req, self_steps(self.req)).encode()).decode()
        for result, digest in (("failure", "sha256:" + "d" * 64), ("cancelled", "sha256:" + "d" * 64), ("success", ""), ("success", "nope")):
            rc, t = self.post(good, result, digest)
            self.assertEqual(rc, 0); self.assertNotIn("STATUS: PASS", t); self.assertIn("INCOMPLETE", t); self.assertIn("PASS withheld", t)
    def test_post_fail_still_posted_when_job_failed(self):
        failing = json.loads(json.dumps(self.sum)); failing["steps"][1] = step("forfeit", "FAIL", 180, 1, ["a FAIL line"], ["x broke"], ex=1)
        cls, steps = QP.judge(failing, self.req)
        rc, t = self.post(base64.b64encode(QP.report(cls, self.req, steps).encode()).decode(), "failure", "")
        self.assertEqual(rc, 0); self.assertIn("STATUS: FAIL", t); self.assertIn("x broke", t)
    def test_post_rejects_and_never_echoes_bad_reports(self):
        for bad in (base64.b64encode(b"hello @owner").decode(), "!!notb64", base64.b64encode("```\nFROM: QA runneré".encode()).decode()):
            rc, t = self.post(bad)
            self.assertEqual(rc, 0); self.assertIn("INCOMPLETE", t); self.assertIn("report rejected", t); self.assertNotIn("@owner", t)
    def test_post_bad_run_values_shown_as_unknown(self):
        good = base64.b64encode(QP.report("fail", self.req, self_steps(self.req)[:1]).encode()).decode()
        import io, contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            QP.main(["post", "--report-b64", good, "--tests-result", "weird", "--artifact-digest", "x", "--issue", "27", "--repo", "drknss89/darts-scorer",
                     "--dry-run", "--run-id", "1;rm", "--run-attempt", "@x", "--workflow-sha", "z", "--request-id", "pr35-q5", "--request-sha", "b" * 40])
        t = buf.getvalue(); self.assertIn("- Run: `unknown` attempt `unknown`; workflow commit `unknown`; tests job `unknown`", t)
        self.assertNotIn("@x", t)

class Reference(unittest.TestCase):
    """Blocker c: .github/QA-REFERENCE.md is current for every workflow/tool file (sha256), complete, and consistent."""
    def test_reference_current(self):
        import hashlib
        t = open(os.path.join(ROOT, ".github", "QA-REFERENCE.md")).read()
        rows = re.findall(r"^\| `([^`]+)` \| `([0-9a-f]{64})` \| (?:`([^`]+)` `([0-9a-f]{64})`|-) \| ([A-Za-z0-9. ]+) \|$", t, re.M)
        listed = {r[0] for r in rows}
        have = {os.path.relpath(os.path.join(dp, f), ROOT) for d in (".github/ci", ".github/ci-tests", ".github/workflows")
                for dp, ds, fs in os.walk(os.path.join(ROOT, d)) for f in fs if "__pycache__" not in dp}
        self.assertEqual(listed, have)
        for path, h, src, ref, st in rows:
            self.assertEqual(hashlib.sha256(open(os.path.join(ROOT, path), "rb").read()).hexdigest(), h, path)
            self.assertEqual(st == "unchanged from C1.1 R3", ref == h, path)
            self.assertEqual(st == "new for the QA runner", not src, path)
        d = hashlib.sha256(open(os.path.join(ROOT, ".github", "qa-selftest", "C1.1-R3-to-QA.diff"), "rb").read()).hexdigest()
        self.assertIn("C1.1-R3-to-QA.diff` sha256: `%s`" % d, t)
        changed = {r[0] for r in rows if r[4] == "changed for the QA runner"}
        diffed = set(re.findall(r"^\+\+\+ b/(\S+)", open(os.path.join(ROOT, ".github", "qa-selftest", "C1.1-R3-to-QA.diff")).read(), re.M))
        self.assertEqual(changed, diffed)

class Workflow(unittest.TestCase):
    def setUp(self):   # comments removed: only what GitHub executes is checked
        raw = open(os.path.join(ROOT, ".github", "workflows", "qa-tests.yml")).read()
        self.t = "\n".join(re.sub(r"\s+#(?![^'\"]*['\"]\s*$).*$", "", l) for l in raw.splitlines() if not l.lstrip().startswith("#")) + "\n"
    def test_triggers_and_gate(self):
        self.assertIn("workflow_dispatch:", self.t)
        for bad in ("pull_request", "workflow_run", "issue_comment", "schedule:", "push:"): self.assertNotIn(bad, self.t)
        self.assertEqual(self.t.count("vars.DARTS_QA_RUNNER == 'enabled'"), 2); self.assertEqual(self.t.count("github.triggering_actor == 'drknss89'"), 2)
        self.assertEqual(self.t.count("github.actor == 'drknss89'"), 2)          # rev 3 finding 4: re-runs by others refused
    def test_permissions(self):
        self.assertIn("\npermissions: {}\n", self.t)
        perms = re.findall(r"^    permissions:\n((?:      \S.*\n)+)", self.t, re.M)
        self.assertEqual([p.strip() for p in perms], ["contents: read", "issues: write"])
        for bad in ("id-token", "secrets.", "environment:", "self-hosted", "contents: write", "pull-requests: write", "actions: write"): self.assertNotIn(bad, self.t)
    def test_actions_pinned(self):
        for u in re.findall(r"uses: (\S+)", self.t): self.assertRegex(u, r"@[0-9a-f]{40}\Z")
    def test_checkouts_without_credentials(self):
        self.assertEqual(self.t.count("uses: actions/checkout@"), self.t.count("persist-credentials: false"))
    def test_trusted_record_and_run_identity(self):   # rev 3 findings 1, 2
        self.assertIn("grep -a -E '^QAREC (head|step|end) [A-Za-z0-9+/]+={0,2}$' /var/lib/darts-ci/qa.out", self.t)
        self.assertIn('--trusted "$RUNNER_TEMP/qa-record.txt"', self.t)
        self.assertIn("artifact_digest: ${{ steps.upload.outputs.artifact-digest }}", self.t)
        for k in ("TESTS_RESULT: ${{ needs.tests.result }}", "RUN_ID: ${{ github.run_id }}", "RUN_ATTEMPT: ${{ github.run_attempt }}",
                  "WSHA: ${{ github.workflow_sha }}", "DIGEST: ${{ needs.tests.outputs.artifact_digest }}"): self.assertIn(k, self.t)
    def test_git_mirror_not_candidate(self):          # rev 3 finding 6
        self.assertIn('git clone -q --mirror --no-hardlinks repo "$GITHUB_WORKSPACE/qagit"', self.t)
        self.assertIn('rm -rf "$GITHUB_WORKSPACE/qagit/hooks"', self.t); self.assertIn("--git /home/darts-test/w/qagit", self.t)
    def test_harness_helper_and_refusal_wiring(self):   # follow-up
        self.assertIn("sparse-checkout: |\n            /tests/\n            /tools/cleanup_dryrun.py\n          sparse-checkout-cone-mode: false", self.t)
        self.assertIn("refused: ${{ steps.req.outputs.refused }}", self.t); self.assertIn('--refused "$REFUSED"', self.t)
        self.assertIn("REFUSED: ${{ needs.tests.outputs.refused }}", self.t)
    def test_inputs_never_in_shell_text(self):
        for block in re.findall(r"run: (\|\n(?:          .*\n)+|.*\n)", self.t): self.assertNotIn("inputs.", block)

if __name__ == "__main__":
    unittest.main(verbosity=1)
