"""Revision 3 regression tests: database rules release / recovery (rules_deploy), credential-free attestation
(rules_marker, rules_attest) and exclusion (run_lock), against a 127.0.0.1 mock of the database REST endpoints and
the GitHub API. No real GitHub, Google Cloud or Firebase is contacted."""
import base64, contextlib, hashlib, io, json, os, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__)); CI = os.path.join(HERE, "..", "ci")
sys.path[:0] = [CI, HERE]
from mockserver import Mock
import rules_deploy as RD, rules_attest as RA, rules_marker as M, run_lock as RL
os.environ["RULES_RETRY_DELAY"] = "0"

TOKEN = "ya29.SECRET-TOKEN-VALUE"
DENY = '{"rules": {".read": false, ".write": false}}'
TWF = "drknss89/darts-scorer/.github/workflows/trusted-rules-deploy.yml@refs/heads/main"
def marked(rules): return json.dumps(M.add_marker({"rules": rules}), indent=2)
FINAL = marked({".read": False, ".write": False, "games": {"$c": {".read": "auth != null"}}})
TRANS = marked({".read": False, ".write": False, "games": {"$c": {".read": "auth != null", ".write": "auth != null"}}})

def capture(fn, *a):
    out = io.StringIO()
    with contextlib.redirect_stdout(out): code = fn(*a)
    return code, out.getvalue()

class GitHubDB:
    """Mock: database rules + marker probes, deployments/statuses with run links, runs with provenance, contents."""
    def setUp(self):
        self.m = Mock(); self.live = {"text": DENY}; self.deps = []; self.files = {}; self.runs = {}; self.events = []
        def get_rules(m, b, q): self.events.append("GET"); return 200, self.live["text"].encode()
        def put(m, b, q): self.events.append("PUT"); self.live["text"] = b.decode(); return 200, {}
        self.m.on("GET", r"/\.settings/rules\.json", get_rules); self.m.on("PUT", r"/\.settings/rules\.json", put)
        def probe(m, b, q):   # emulate the database: an unauthenticated read of /_rulesver/<id> obeys the live rules
            try: r = json.loads(RD.strip_comments(self.live["text"]))["rules"]
            except Exception: return 500, {}
            if r.get(".read") is True: return 200, b"null"
            return (200, b"null") if (r.get("_rulesver") or {}).get(m.group(1), {}).get(".read") is True else (401, {"error": "Permission denied"})
        self.m.on("GET", r"/_rulesver/([^/]+)\.json", probe)
        def deps(m, b, q):
            page = int(q.get("page", ["1"])[0]); per = int(q.get("per_page", ["30"])[0])
            return 200, [{"id": d["id"], "sha": d["sha"], "creator": {"login": d.get("_creator", "github-actions[bot]")}} for d in self.deps[(page - 1) * per: page * per]]
        self.m.on("GET", r"/gh/repos/drknss89/darts-scorer/deployments", deps)
        def statuses(m, b, q):
            d = next(d for d in self.deps if d["id"] == int(m.group(1)))
            if d.get("_state") is None: return 200, []
            return 200, [{"state": d["_state"], "log_url": "https://github.com/drknss89/darts-scorer/actions/runs/%s/job/9" % d.get("_run", d["id"] + 100)}]
        self.m.on("GET", r"/gh/repos/drknss89/darts-scorer/deployments/(\d+)/statuses", statuses)
        def run(m, b, q):
            rid = m.group(1)
            if rid in self.runs: return 200, self.runs[rid]
            d = next((d for d in self.deps if str(d.get("_run", d["id"] + 100)) == rid), {})
            return 200, {"id": int(rid), "repository": {"full_name": "drknss89/darts-scorer"}, "head_sha": d.get("_head", d.get("sha")),
                         "conclusion": d.get("_concl"), "referenced_workflows": [{"path": TWF, "sha": "f" * 40}]}
        self.m.on("GET", r"/gh/repos/drknss89/darts-scorer/actions/runs/(\d+)", run)
        def contents(m, b, q):
            k = (m.group(1), q["ref"][0])
            if k not in self.files: return 404, {}
            return 200, {"encoding": "base64", "content": base64.b64encode(self.files[k].encode()).decode()}
        self.m.on("GET", r"/gh/repos/drknss89/darts-scorer/contents/(.+)", contents)
        self.summary = tempfile.mktemp(); self.out = tempfile.mktemp()
        self.old = dict(os.environ)
        os.environ.update({"RULES_TEST_BASE": self.m.base, "GITHUB_API_URL": self.m.base + "/gh", "ACCESS_TOKEN": TOKEN,
                           "GITHUB_TOKEN": "ghs_FAKE", "GITHUB_REPOSITORY": "drknss89/darts-scorer", "GITHUB_REF": "refs/heads/security-hardening-v1",
                           "GITHUB_SHA": "c" * 40, "GITHUB_RUN_ID": "1", "GITHUB_RUN_ATTEMPT": "1", "GITHUB_STEP_SUMMARY": self.summary,
                           "GITHUB_OUTPUT": self.out})
        RD.API = RL.API = os.environ["GITHUB_API_URL"]
    def tearDown(self): os.environ.clear(); os.environ.update(self.old); self.m.close()
    def dep(self, i, sha, state, env="sec", file="rules/database.rules.final.json", text=None, run=None, target=True, **extra):
        d = {"id": i, "sha": sha, "_state": state}; d.update({"_" + k: v for k, v in extra.items()})
        if run: d["_run"] = run
        self.deps.append(d)
        if target: self.files[("rules/deploy-target.json", sha)] = json.dumps({"env": env, "file": file})
        if text is not None: self.files[(file, sha)] = text
    def puts(self): return self.m.calls("PUT")
    def outputs(self): return dict(l.strip().split("=", 1) for l in open(self.out)) if os.path.exists(self.out) else {}

# ====================================================================================================================
class Release(GitHubDB, unittest.TestCase):
    def setUp(self):
        GitHubDB.setUp(self)
        self.tmp = tempfile.mkdtemp(); os.makedirs(os.path.join(self.tmp, "rules"))
        self.target(FINAL)
    def target(self, text):
        with open(os.path.join(self.tmp, "rules", "database.rules.final.json"), "w") as f: f.write(text)
        self.sha = hashlib.sha256(text.encode()).hexdigest()
    def rel(self, env="sec", sha=None):
        return capture(RD.main, ["release", "--env", env, "--target", "rules/database.rules.final.json", "--caller-dir", self.tmp, "--tested-sha256", sha or self.sha])

    def test_baseline_release_verified_and_no_secrets_in_logs(self):
        code, out = self.rel(); self.assertEqual(code, 0, out)
        self.assertEqual(RD.canonical(self.live["text"]), RD.canonical(FINAL))
        log = out + open(self.summary).read()
        self.assertNotIn(TOKEN, log); self.assertNotIn("auth != null", log, "no rules text in logs or summary")
    def test_recovery_evidence_is_written_before_the_write(self):
        sizes = []
        def put(m, b, q):
            sizes.append(open(self.summary).read()); self.live["text"] = b.decode(); return 200, {}
        self.m.on("PUT", r"/\.settings/rules\.json", put)
        code, out = self.rel(); self.assertEqual(code, 0, out)
        s = sizes[0]
        self.assertIn("Recovery evidence (written before the change)", s, "evidence existed when the PUT arrived")
        self.assertIn(RD.canonical(DENY), s); self.assertIn(RD.canonical(FINAL), s); self.assertIn("trusted baseline", s)
        self.assertNotIn(TOKEN, s)
    def test_third_state_after_write_is_NOT_restored(self):
        def put(m, b, q):  # a concurrent legitimate change lands right after our write
            self.live["text"] = '{"rules": {".read": false, ".write": false, "other": {".read": true}}}'; return 200, {}
        self.m.on("PUT", r"/\.settings/rules\.json", put)
        code, out = self.rel(); self.assertEqual(code, 3, out); self.assertIn("NOT RECOVERED / UNKNOWN STATE", out)
        self.assertEqual(len(self.puts()), 1, "no automatic restore write")
        self.assertIn("other", self.live["text"], "the concurrent change is left in place")
        self.assertIn("ACT NOW", open(self.summary).read())
    def test_unreadable_after_write_is_unknown_not_restored(self):
        st = {"w": False}
        def put(m, b, q): st["w"] = True; self.live["text"] = b.decode(); return 200, {}
        def get(m, b, q): return (503, {}) if st["w"] else (200, self.live["text"].encode())
        self.m.on("PUT", r"/\.settings/rules\.json", put); self.m.on("GET", r"/\.settings/rules\.json", get)
        code, out = self.rel(); self.assertEqual(code, 3, out); self.assertIn("UNREADABLE", out); self.assertEqual(len(self.puts()), 1)
    def test_ambiguous_write_that_took_effect_is_success(self):
        def put(m, b, q): self.live["text"] = b.decode(); return 503, {}
        self.m.on("PUT", r"/\.settings/rules\.json", put)
        code, out = self.rel(); self.assertEqual(code, 0, out); self.assertIn("read back equal the target", out)
    def test_delayed_write_without_effect_is_verified_unchanged(self):
        self.m.on("PUT", r"/\.settings/rules\.json", lambda m, b, q: (504, {}))
        code, out = self.rel(); self.assertEqual(code, 1); self.assertIn("verified UNCHANGED", out)
    def test_unexpected_live_change_blocks_without_write(self):
        self.live["text"] = '{"rules": {".read": true, ".write": false}}'
        code, out = self.rel(); self.assertEqual(code, 1); self.assertIn("changed outside", out); self.assertEqual(self.puts(), [])
    def test_malformed_live_rules_blocks(self):
        self.live["text"] = '{"rules": '
        code, out = self.rel(); self.assertEqual(code, 1); self.assertEqual(self.puts(), [])
    def test_read_denied_reports_without_widening(self):
        self.m.on("GET", r"/\.settings/rules\.json", lambda m, b, q: (403, {}))
        code, out = self.rel(); self.assertEqual(code, 1); self.assertIn("do NOT widen", out)
    # ---- deployment-history provenance and status classification
    def test_last_success_is_authoritative_and_stale_baseline_refused(self):
        old = marked({".read": False, ".write": False, "x": {".read": True}})
        self.dep(1, "a" * 40, "success", file="rules/database.rules.transitional.json", text=old)
        code, out = self.rel(); self.assertEqual(code, 1, "live = deny-all baseline, but the latest authoritative deployment says 'old'")
        self.assertEqual(self.puts(), [])
        self.live["text"] = old; code, out = self.rel(); self.assertEqual(code, 0, out); self.assertIn("last successful deployment aaaaaaaaaaaa", out)
    def test_other_running_deployment_blocks(self):
        for st in ("in_progress", "queued", "pending", "waiting", None):
            self.deps = []; self.dep(2, "b" * 40, st); self.dep(1, "a" * 40, "success", text=DENY)
            code, out = self.rel(); self.assertEqual(code, 1, st); self.assertIn("running or incomplete", out); self.assertEqual(self.puts(), [])
    def test_own_in_progress_deployment_is_skipped(self):
        self.dep(2, "c" * 40, "in_progress", run=1); self.dep(1, "a" * 40, "success", text=DENY)
        code, out = self.rel(); self.assertEqual(code, 0, out)
    def test_inactive_before_success_is_inconsistent(self):
        self.dep(2, "b" * 40, "inactive"); self.dep(1, "a" * 40, "success", text=DENY)
        code, out = self.rel(); self.assertEqual(code, 1); self.assertIn("inconsistent history", out)
    def test_unknown_status_blocks(self):
        self.dep(1, "a" * 40, "weird"); code, out = self.rel(); self.assertEqual(code, 1); self.assertIn("unknown deployment status", out)
    def test_success_without_trusted_workflow_provenance_is_refused(self):
        self.dep(1, "a" * 40, "success", text=DENY, run=77)
        self.runs["77"] = {"id": 77, "repository": {"full_name": "drknss89/darts-scorer"}, "head_sha": "a" * 40,
                           "referenced_workflows": [{"path": "drknss89/darts-scorer/.github/workflows/trusted-rules-deploy.yml@refs/heads/evil"}]}
        code, out = self.rel(); self.assertEqual(code, 1); self.assertIn("did not use", out)
        self.runs["77"] = {"id": 77, "repository": {"full_name": "someone/fork"}, "head_sha": "a" * 40, "referenced_workflows": [{"path": TWF}]}
        code, out = self.rel(); self.assertEqual(code, 1); self.assertIn("not from this repository", out)
    def test_forged_deployment_records_are_refused(self):
        # anyone with write access can create deployment records through the API; they must not count
        self.dep(1, "a" * 40, "success", text=DENY, creator="drknss89-claude")
        code, out = self.rel(); self.assertEqual(code, 1); self.assertIn("not created by GitHub Actions", out)
        self.deps = []; self.dep(1, "a" * 40, "success", text=DENY, head="b" * 40)
        code, out = self.rel(); self.assertEqual(code, 1); self.assertIn("differs from its run's commit", out)
        self.deps = []; self.dep(1, "a" * 40, "success", text=DENY, concl="failure")
        code, out = self.rel(); self.assertEqual(code, 1); self.assertIn("concluded", out)
    def test_status_without_run_link_is_refused(self):
        self.dep(1, "a" * 40, "success", text=DENY)
        self.m.on("GET", r"/gh/repos/drknss89/darts-scorer/deployments/(\d+)/statuses", lambda m, b, q: (200, [{"state": "success"}]))
        code, out = self.rel(); self.assertEqual(code, 1); self.assertIn("provenance unknown", out)
    def test_github_errors_are_never_swallowed(self):
        # contents API failure while classifying an UNSUCCESSFUL newer run used to be ignored; now it stops
        self.dep(2, "b" * 40, "failure"); self.dep(1, "a" * 40, "success", text=DENY)
        self.m.on("GET", r"/gh/repos/drknss89/darts-scorer/contents/(.+)", lambda m, b, q: (500, {}))
        code, out = self.rel(); self.assertEqual(code, 1); self.assertIn("evidence unavailable", out); self.assertEqual(self.puts(), [])
        for rx in (r"/gh/repos/drknss89/darts-scorer/deployments", r"/gh/repos/drknss89/darts-scorer/actions/runs/(\d+)"):
            GitHubDB.tearDown(self); GitHubDB.setUp(self); self.dep(1, "a" * 40, "success", text=DENY)
            self.m.on("GET", rx, lambda m, b, q: (502, {}))
            code, out = self.rel(); self.assertEqual(code, 1, rx); self.assertEqual(self.puts(), [])
    def test_failed_run_without_target_file_cannot_have_written(self):
        self.dep(2, "b" * 40, "failure", target=False); self.dep(1, "a" * 40, "success", text=DENY)
        code, out = self.rel(); self.assertEqual(code, 0, out)
    def test_deployments_are_paged(self):
        for i in range(150, 1, -1): self.dep(i, "%040d" % i, "failure", target=False)
        self.dep(1, "a" * 40, "success", text=DENY)
        code, out = self.rel(); self.assertEqual(code, 0, out)
        self.assertTrue(any("deployments?" in c[1] and "page=2" in c[1] for c in self.m.log))
    # ---- interrupted runs
    def test_interrupted_run_with_same_target_is_completed_without_write(self):
        self.dep(2, "b" * 40, "failure", text=FINAL); self.dep(1, "a" * 40, "success", text=DENY)
        self.live["text"] = FINAL
        code, out = self.rel(); self.assertEqual(code, 0, out); self.assertIn("completing it (no write)", out); self.assertEqual(self.puts(), [])
    def test_interrupted_run_with_other_target_stops_for_owner(self):
        self.dep(2, "b" * 40, "error", file="rules/database.rules.transitional.json", text=TRANS); self.dep(1, "a" * 40, "success", text=DENY)
        self.live["text"] = TRANS
        code, out = self.rel(); self.assertEqual(code, 1); self.assertIn("UNSUCCESSFUL newer run bbbbbbbbbbbb", out); self.assertEqual(self.puts(), [])
    def test_cancelled_after_write_is_detected_by_next_run(self):
        # run 2 was cancelled right after its PUT (GitHub marks the deployment failure/error); run 3 must not overwrite blindly
        self.dep(2, "b" * 40, "failure", file="rules/database.rules.transitional.json", text=TRANS); self.dep(1, "a" * 40, "success", text=DENY)
        self.live["text"] = TRANS; code, out = self.rel(); self.assertEqual(code, 1)
    # ---- input validation
    def test_untested_bytes_rejected(self):
        code, out = self.rel(sha="0" * 64); self.assertEqual(code, 1); self.assertIn("exact file the trusted tests ran on", out); self.assertEqual(self.m.log, [])
    def test_cross_environment_attempt_rejected(self):
        code, out = self.rel(env="stg"); self.assertEqual(code, 1); self.assertIn("may only be released from", out); self.assertEqual(self.m.log, [])
    def test_symlink_target_rejected(self):
        p = os.path.join(self.tmp, "rules", "database.rules.final.json"); os.remove(p); os.symlink("/etc/hostname", p)
        code, out = self.rel(); self.assertEqual(code, 1); self.assertEqual(self.m.log, [])
    def test_production_never_reachable(self):
        self.assertTrue(all("c9db4" not in v["instance"] for v in RD.ENVS.values()))
        os.environ["RULES_TEST_BASE"] = "https://darts-scorer-c9db4-default-rtdb.firebaseio.com"
        code, out = self.rel(); self.assertEqual(code, 1)

# ====================================================================================================================
class Marker(unittest.TestCase):
    def test_id_ignores_marker_and_roundtrips(self):
        t = {"rules": {".read": False, "a": {".read": True}}}
        self.assertEqual(M.version_id(t), M.version_id(M.add_marker(t)))
        self.assertEqual(M.marker_of(M.add_marker(t)), M.version_id(t))
        self.assertEqual(M.version_id(t), M.version_id(json.loads(json.dumps(t, indent=4))), "formatting does not matter")
    def test_tampered_or_stale_marker_rejected(self):
        t = M.add_marker({"rules": {"a": {".read": True}}})
        t2 = json.loads(json.dumps(t)); t2["rules"]["a"][".read"] = False
        self.assertIsNone(M.marker_of(t2), "marker no longer matches the rules")
        t3 = json.loads(json.dumps(t)); (k,) = t3["rules"]["_rulesver"]; t3["rules"]["_rulesver"][k] = {".read": True, ".write": True}
        self.assertIsNone(M.marker_of(t3), "marker that allows writes")
        t4 = json.loads(json.dumps(t)); t4["rules"]["_rulesver"]["0" * 32] = {".read": True}
        self.assertIsNone(M.marker_of(t4), "two markers")
        self.assertIsNone(M.marker_of({"rules": {}}))

class Attest(GitHubDB, unittest.TestCase):
    def setUp(self):
        GitHubDB.setUp(self); os.environ["GITHUB_REF"] = "refs/heads/staging/live"
        self.ks = RD.baselines
    def tearDown(self): RD.baselines = self.ks; GitHubDB.tearDown(self)
    def att(self, *a): return capture(RA.main, ["--env", "stg"] + list(a))
    def test_pre_marker_baselines_are_unknown(self):
        self.live["text"] = open(os.path.join(HERE, "fixtures", "staging.observed.json")).read()
        code, out = self.att(); self.assertEqual(code, 1); self.assertEqual(self.outputs()["class"], "UNKNOWN")
    def test_marked_baseline_attested_without_credentials(self):
        RD.baselines = lambda env: {"b": {"sha256": RD.canonical(TRANS), "class": "transitional", "marker": M.marker_of(json.loads(TRANS))}}
        self.live["text"] = TRANS; os.environ.pop("ACCESS_TOKEN")
        code, out = self.att(); self.assertEqual(code, 0, out); self.assertEqual(self.outputs()["class"], "transitional")
        self.assertEqual(self.m.calls("GET", "/.settings/rules.json"), [], "attestation never reads the rules (needs no credential)")
        self.assertTrue(all("Authorization" not in c[2] for c in self.m.calls("GET", "/_rulesver/")), "probes carry no credential")
    def test_last_success_overrides_baselines(self):
        RD.baselines = lambda env: {"b": {"sha256": RD.canonical(TRANS), "class": "transitional", "marker": M.marker_of(json.loads(TRANS))}}
        self.dep(1, "a" * 40, "success", env="stg", text=FINAL)
        self.live["text"] = TRANS
        code, out = self.att(); self.assertEqual(code, 1, "stale baseline must not be accepted over the latest deployment")
        self.live["text"] = FINAL; os.remove(self.out)
        code, out = self.att(); self.assertEqual(code, 0, out); self.assertEqual(self.outputs()["class"], "final")
    def test_last_success_without_marker_is_unverified(self):
        self.dep(1, "a" * 40, "success", env="stg", text=DENY)
        code, out = self.att(); self.assertEqual(code, 1); self.assertEqual(self.outputs()["class"], "UNVERIFIED")
    def test_broad_read_rule_is_ambiguous(self):
        self.dep(1, "a" * 40, "success", env="stg", text=FINAL)
        self.live["text"] = json.dumps({"rules": {".read": True}})
        code, out = self.att(); self.assertEqual(code, 1); self.assertEqual(self.outputs()["class"], "AMBIGUOUS")
    def test_probe_errors_are_errors(self):
        self.dep(1, "a" * 40, "success", env="stg", text=FINAL)
        self.m.on("GET", r"/_rulesver/([^/]+)\.json", lambda m, b, q: (500, {}))
        code, out = self.att(); self.assertEqual(code, 1); self.assertEqual(self.outputs()["class"], "ERROR")
        self.m.on("GET", r"/_rulesver/([^/]+)\.json", lambda m, b, q: (200, b'{"data": 1}'))
        os.remove(self.out); code, out = self.att(); self.assertEqual(code, 1, "200 with data is not a marker answer")
    def test_pending_rules_deployment_blocks_hosting(self):
        self.dep(2, "b" * 40, "waiting", env="stg"); self.dep(1, "a" * 40, "success", env="stg", text=FINAL)
        self.live["text"] = FINAL
        code, out = self.att(); self.assertEqual(code, 1); self.assertEqual(self.outputs()["class"], "UNVERIFIED")
    def test_github_failure_is_unverified(self):
        self.m.on("GET", r"/gh/repos/drknss89/darts-scorer/deployments", lambda m, b, q: (502, {}))
        code, out = self.att(); self.assertEqual(code, 1); self.assertEqual(self.outputs()["class"], "UNVERIFIED")
    def test_reattest_detects_change_during_deploy(self):
        self.live["text"] = FINAL; vid = M.marker_of(json.loads(FINAL))
        self.assertEqual(self.att("--expect-version", vid)[0], 0)
        self.live["text"] = TRANS        # e.g. a manual Cloud Shell publish during the Hosting deploy
        code, out = self.att("--expect-version", vid); self.assertEqual(code, 1); self.assertIn("NO LONGER LIVE", out)
        self.live["text"] = json.dumps(M.add_marker({"rules": {"x": {".read": False}}}))   # unmarked-by-us manual publish
        self.assertEqual(self.att("--expect-version", vid)[0], 1)

# ====================================================================================================================
class RunLock(unittest.TestCase):
    def setUp(self):
        self.m = Mock(); self.runs = []
        def runs(m, b, q):
            page = int(q["page"][0]); st = q["status"][0]
            sel = [r for r in self.runs if r["_status"] == st]
            return 200, {"workflow_runs": sel[(page - 1) * 100: page * 100]}
        self.m.on("GET", r"/gh/repos/drknss89/darts-scorer/actions/runs", runs)
        self.old = dict(os.environ); os.environ.update({"GITHUB_TOKEN": "x", "GITHUB_REPOSITORY": "drknss89/darts-scorer", "GITHUB_RUN_ID": "500"})
        RL.API = self.m.base + "/gh"
    def tearDown(self): os.environ.clear(); os.environ.update(self.old); self.m.close()
    def run_(self, rid, wf, status="in_progress", branch="staging/live"):
        self.runs.append({"id": rid, "name": "x", "head_branch": branch, "_status": status,
                          "referenced_workflows": [{"path": "drknss89/darts-scorer/.github/workflows/%s@refs/heads/main" % wf}] if wf else []})
    def lock(self, scope="stg"): return capture(RL.main, ["--scope", scope])
    def test_alone(self):
        self.run_(500, "trusted-stg-hosting.yml"); self.run_(9, None)
        self.assertEqual(self.lock()[0], 0)
    def test_concurrent_trusted_run_stops(self):
        self.run_(500, "trusted-stg-hosting.yml"); self.run_(501, "trusted-rules-deploy.yml", branch="staging/security-hardening-v1")
        code, out = self.lock(); self.assertEqual(code, 1); self.assertIn("501", out)
        os.environ["GITHUB_RUN_ID"] = "501"; self.assertEqual(self.lock()[0], 1, "both overlapping runs stop")
    def test_queued_behind_us_is_not_a_conflict(self):
        self.run_(500, "trusted-stg-hosting.yml"); self.run_(502, "trusted-stg-hosting.yml", status="queued"); self.run_(503, "trusted-rules-deploy.yml", status="waiting")
        self.assertEqual(self.lock()[0], 0)
    def test_paging_and_api_failure(self):
        for i in range(1, 130): self.run_(i, None)
        self.run_(600, "trusted-stg-hosting.yml")
        self.assertEqual(self.lock()[0], 1, "a conflicting run on page 2 is found")
        self.m.on("GET", r"/gh/repos/drknss89/darts-scorer/actions/runs", lambda m, b, q: (500, {}))
        code, out = self.lock(); self.assertEqual(code, 1); self.assertIn("exclusion unverified", out)

if __name__ == "__main__":
    unittest.main(verbosity=1)
