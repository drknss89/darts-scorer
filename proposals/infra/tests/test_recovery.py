"""Revision 4 regression tests: rules release with signed remote evidence, bounded reconciliation and unresolved
writes (rules_deploy + evidence), credential-free marker presence attestation and its limits (rules_marker,
rules_attest), the complete integrity check, and the secondary overlap check (run_lock). Everything runs against a
127.0.0.1 mock of the database REST API and the GitHub API; signing is simulated (fake_verifier.py)."""
import base64, contextlib, hashlib, io, json, os, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__)); CI = os.path.join(HERE, "..", "ci")
sys.path[:0] = [CI, HERE]
from mockserver import Mock
import rules_deploy as RD, rules_attest as RA, rules_marker as M, run_lock as RL, evidence as EV
os.environ.update({"RULES_RETRY_DELAY": "0", "RECONCILE_DELAY": "0"})

TOKEN = "ya29.SECRET-TOKEN-VALUE"
DENY = '{"rules": {".read": false, ".write": false}}'
TWF = "drknss89/darts-scorer/.github/workflows/trusted-rules-deploy.yml@refs/heads/main"
TSHA = "f" * 40
PROBE_RX = r"/((?!\.settings/|gh/)[^?]*?)\.json"
def marked(rules): return json.dumps(M.add_marker({"rules": rules}), indent=2)
FINAL = marked({".read": False, ".write": False, "games": {"$c": {".read": "auth != null"}}})
TRANS = marked({".read": False, ".write": False, "games": {"$c": {".read": "auth != null", ".write": "auth != null"}}})

def capture(fn, *a):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out): code = fn(*a)
    return code, out.getvalue()

def readable(rules, path):
    """Unauthenticated read under cascading Realtime Database rules (enough of the semantics for these tests)."""
    node = rules
    for seg in [""] + [s for s in path.split("/") if s]:
        if seg:
            if not isinstance(node, dict): return False
            nxt = node.get(seg)
            if nxt is None: nxt = next((v for k, v in node.items() if k.startswith("$")), None)
            node = nxt
        if not isinstance(node, dict): return False
        if node.get(".read") is True: return True
    return False

class GitHubDB:
    def setUp(self):
        self.m = Mock(); self.live = {"text": DENY}; self.deps = []; self.files = {}; self.runs = {}; self.data = {}
        self.cstat = {}; self.att = {}; self.signed = tempfile.mktemp(); open(self.signed, "w").close()
        def get_rules(m, b, q): return 200, self.live["text"].encode()
        def put(m, b, q): self.live["text"] = b.decode(); return 200, {}
        self.m.on("GET", r"/\.settings/rules\.json", get_rules); self.m.on("PUT", r"/\.settings/rules\.json", put)
        def probe(m, b, q):
            path = m.group(1)
            try: r = json.loads(RD.strip_comments(self.live["text"]))["rules"]
            except Exception: return 500, {}
            if not readable(r, path): return 401, {"error": "Permission denied"}
            return 200, json.dumps(self.data.get(path)).encode()
        self.m.on("GET", PROBE_RX, probe)
        def deps(m, b, q):
            page = int(q.get("page", ["1"])[0]); per = int(q.get("per_page", ["30"])[0])
            return 200, [{"id": d["id"], "sha": d["sha"], "creator": {"login": d.get("_creator", "github-actions[bot]")}}
                         for d in self.deps[(page - 1) * per: page * per]]
        self.m.on("GET", r"/gh/repos/drknss89/darts-scorer/deployments", deps)
        def dstatuses(m, b, q):
            d = next(d for d in self.deps if d["id"] == int(m.group(1)))
            if d.get("_state") is None: return 200, []
            link = d.get("_link", "https://github.com/drknss89/darts-scorer/actions/runs/%s/job/%s" % (d["_run"], d["_job"]))
            return 200, [{"state": d["_state"], "log_url": link}]
        self.m.on("GET", r"/gh/repos/drknss89/darts-scorer/deployments/(\d+)/statuses", dstatuses)
        def run(m, b, q):
            rid = m.group(1)
            if rid in self.runs: return 200, self.runs[rid]
            d = next((d for d in self.deps if str(d["_run"]) == rid), {})
            return 200, {"id": int(rid), "repository": {"full_name": "drknss89/darts-scorer"}, "head_sha": d.get("_head", d.get("sha")),
                         "conclusion": d.get("_concl"), "referenced_workflows": [{"path": TWF, "sha": TSHA}]}
        self.m.on("GET", r"/gh/repos/drknss89/darts-scorer/actions/runs/(\d+)", run)
        def job(m, b, q):
            d = next((d for d in self.deps if str(d["_job"]) == m.group(1)), None)
            return (200, {"id": int(m.group(1)), "run_id": int(d["_run"]), "run_attempt": d["_attempt"]}) if d else (404, {})
        self.m.on("GET", r"/gh/repos/drknss89/darts-scorer/actions/jobs/(\d+)", job)
        def contents(m, b, q):
            k = (m.group(1), q["ref"][0])
            if k not in self.files: return 404, {}
            return 200, {"encoding": "base64", "content": base64.b64encode(self.files[k].encode()).decode()}
        self.m.on("GET", r"/gh/repos/drknss89/darts-scorer/contents/(.+)", contents)
        def cst_get(m, b, q):
            page = int(q.get("page", ["1"])[0]); lst = self.cstat.get(m.group(1), [])
            return 200, lst[(page - 1) * 100: page * 100]
        def cst_post(m, b, q):
            self.cstat.setdefault(m.group(1), []).insert(0, json.loads(b)); self.events.append("STATUS"); return 201, {}
        self.m.on("GET", r"/gh/repos/drknss89/darts-scorer/commits/([0-9a-f]{40})/statuses", cst_get)
        self.m.on("POST", r"/gh/repos/drknss89/darts-scorer/statuses/([0-9a-f]{40})", cst_post)
        def attest(m, b, q):
            st = self.att.get(m.group(1))
            if not st: return 404, {}
            return 200, {"attestations": [{"bundle": {"dsseEnvelope": {"payload": base64.b64encode(json.dumps(st).encode()).decode()}}}]}
        self.m.on("GET", r"/gh/repos/drknss89/darts-scorer/attestations/sha256:([0-9a-f]{64})", attest)
        self.events = []
        orig_put = put
        def put_logged(m, b, q): self.events.append("PUT"); return orig_put(m, b, q)
        self.m.on("PUT", r"/\.settings/rules\.json", put_logged)
        self.summary = tempfile.mktemp(); self.out = tempfile.mktemp(); self.dir = tempfile.mkdtemp()
        self.old = dict(os.environ)
        os.environ.update({"RULES_TEST_BASE": self.m.base, "GITHUB_API_URL": self.m.base + "/gh", "ACCESS_TOKEN": TOKEN,
                           "GITHUB_TOKEN": "ghs_FAKE", "GITHUB_REPOSITORY": "drknss89/darts-scorer", "GITHUB_REF": "refs/heads/security-hardening-v1",
                           "GITHUB_SHA": "c" * 40, "GITHUB_RUN_ID": "1", "GITHUB_RUN_ATTEMPT": "1", "GITHUB_STEP_SUMMARY": self.summary,
                           "GITHUB_OUTPUT": self.out, "GITHUB_EVENT_NAME": "push", "TRUSTED_SHA": TSHA, "RECONCILE_READS": "3",
                           "EVIDENCE_TEST_VERIFIER": os.path.join(HERE, "fake_verifier.py"), "FAKE_SIGNED": self.signed})
        RD.API = RL.API = EV.API = os.environ["GITHUB_API_URL"]
    def tearDown(self): os.environ.clear(); os.environ.update(self.old); self.m.close()

    # -- simulation of actions/attest with the trusted workflow identity
    def sign(self, pred, trusted=True):
        b = EV.canonical(pred); dg = hashlib.sha256(b).hexdigest()
        self.att[dg] = {"_type": "https://in-toto.io/Statement/v1", "subject": [{"name": "evidence.json", "digest": {"sha256": dg}}],
                        "predicateType": EV.PREDICATE_TYPE, "predicate": pred}
        if trusted: open(self.signed, "a").write(dg + "\n")
        return dg
    def point(self, sha, run, attempt, kind, dg, env="sec"):
        self.cstat.setdefault(sha, []).insert(0, {"context": EV.CTX % (env, run, attempt), "description": "%s sha256:%s" % (kind, dg)})
    def dep(self, i, sha, state, env="sec", file="rules/database.rules.final.json", text=None, run=None, attempt=1, target=True, **extra):
        d = {"id": i, "sha": sha, "_state": state, "_run": run or i + 100, "_job": (run or i + 100) * 10 + attempt, "_attempt": attempt}
        d.update({"_" + k: v for k, v in extra.items()}); self.deps.append(d)
        if target: self.files[("rules/deploy-target.json", sha)] = json.dumps({"env": env, "file": file})
        if text is not None: self.files[(file, sha)] = text
        return d
    def prior_write(self, d, before, target_text, outcome=None, env="sec", file="rules/database.rules.final.json", trusted=True):
        """Signed pre-write (and optional outcome) evidence of an earlier run attempt, as its workflow would publish."""
        pre = {"kind": "pre-write", "env": env, "run_id": str(d["_run"]), "run_attempt": d["_attempt"], "trusted_sha": TSHA, "commit": d["sha"],
               "target_file": file, "target_sha256": RD.canonical(target_text),
               "before_candidates": [{"name": "x", "sha256": RD.canonical(before), "provenance": "p"}]}
        dg = self.sign(pre, trusted); self.point(d["sha"], d["_run"], d["_attempt"], "pre-write", dg, env)
        if outcome:
            out = {"kind": "outcome", "env": env, "run_id": str(d["_run"]), "run_attempt": d["_attempt"], "trusted_sha": TSHA, "commit": d["sha"],
                   "pre_digest": dg, "state": outcome, "after_sha256": None, "write_status": 504}
            self.point(d["sha"], d["_run"], d["_attempt"], "outcome", self.sign(out), env)
    def outputs(self): return dict(l.strip().split("=", 1) for l in open(self.out)) if os.path.exists(self.out) else {}
    def puts(self): return self.m.calls("PUT")

# ====================================================================================================================
class Release(GitHubDB, unittest.TestCase):
    def setUp(self):
        GitHubDB.setUp(self); self.tmp = tempfile.mkdtemp(); os.makedirs(os.path.join(self.tmp, "rules")); self.target(FINAL)
    def target(self, text):
        with open(os.path.join(self.tmp, "rules", "database.rules.final.json"), "w") as f: f.write(text)
        self.sha = hashlib.sha256(text.encode()).hexdigest()
    def args(self, env="sec", sha=None):
        return ["--env", env, "--target", "rules/database.rules.final.json", "--caller-dir", self.tmp, "--tested-sha256", sha or self.sha]
    def pipeline(self, env="sec", sign=True, sha=None):
        """prepare -> attest (simulated) -> evidence publish -> release -> outcome attest + publish, as the workflow does."""
        ev, outc = os.path.join(self.dir, "evidence.json"), os.path.join(self.dir, "outcome.json")
        for p in (ev, outc):
            if os.path.exists(p): os.remove(p)
        code, out = capture(RD.main, ["prepare"] + self.args(env, sha) + ["--out", ev])
        if code: return code, out
        if sign: self.sign(json.loads(open(ev).read()))
        code2, out2 = capture(EV.main, ["publish", "--file", ev]); out += out2
        if code2: return ("NO-CREDENTIAL", out)
        dg = hashlib.sha256(open(ev, "rb").read()).hexdigest()
        code, out3 = capture(RD.main, ["release"] + self.args(env, sha) + ["--evidence", ev, "--evidence-digest", dg, "--outcome", outc]); out += out3
        if os.path.exists(outc):
            self.sign(json.loads(open(outc).read())); capture(EV.main, ["publish", "--file", outc])
            self.last_outcome = json.loads(open(outc).read())
        return code, out

    def test_release_ok_with_signed_evidence_and_outcome(self):
        code, out = self.pipeline(); self.assertEqual(code, 0, out)
        self.assertEqual(RD.canonical(self.live["text"]), RD.canonical(FINAL)); self.assertEqual(self.last_outcome["state"], "ok")
        ctxs = [s["description"].split()[0] for s in self.cstat["c" * 40]]; self.assertEqual(sorted(ctxs), ["outcome", "pre-write"])
        log = out + open(self.summary).read() + json.dumps(self.att)
        self.assertNotIn(TOKEN, log); self.assertNotIn("auth != null", log, "no rules text in logs, summary or evidence")
    def test_evidence_is_remote_and_verified_before_the_write(self):
        code, out = self.pipeline(); self.assertEqual(code, 0, out)
        self.assertLess(self.events.index("STATUS"), self.events.index("PUT"), "pointer to signed evidence exists before the write")
        pre = [v for v in self.att.values() if v["predicate"]["kind"] == "pre-write"][0]["predicate"]
        self.assertEqual(pre["before_candidates"][0]["sha256"], RD.canonical(DENY)); self.assertEqual(pre["target_sha256"], RD.canonical(FINAL))
        self.assertEqual((pre["run_id"], pre["run_attempt"], pre["trusted_sha"], pre["env"]), ("1", 1, TSHA, "sec"))
    def test_unsigned_or_unretrievable_evidence_means_no_credential(self):
        code, out = self.pipeline(sign=False); self.assertEqual(code, "NO-CREDENTIAL"); self.assertIn("not retrievable", out); self.assertEqual(self.puts(), [])
        ev = os.path.join(self.dir, "evidence.json"); self.sign(json.loads(open(ev).read()), trusted=False)   # signed by another workflow
        code, out = capture(EV.main, ["publish", "--file", ev]); self.assertEqual(code, 1); self.assertIn("signature verification failed", out)
        self.m.on("POST", r"/gh/repos/drknss89/darts-scorer/statuses/([0-9a-f]{40})", lambda m, b, q: (500, {}))
        code, out = self.pipeline(); self.assertEqual(code, "NO-CREDENTIAL"); self.assertIn("pointer not created", out); self.assertEqual(self.puts(), [])
    def test_release_refuses_other_or_stale_evidence(self):
        ev, outc = os.path.join(self.dir, "evidence.json"), os.path.join(self.dir, "outcome.json")
        capture(RD.main, ["prepare"] + self.args() + ["--out", ev]); dg = hashlib.sha256(open(ev, "rb").read()).hexdigest()
        code, out = capture(RD.main, ["release"] + self.args() + ["--evidence", ev, "--evidence-digest", "0" * 64, "--outcome", outc])
        self.assertEqual(code, 1); self.assertIn("not the published", out)
        self.dep(5, "a" * 40, "success", text=DENY)            # history changes between prepare and release
        code, out = capture(RD.main, ["release"] + self.args() + ["--evidence", ev, "--evidence-digest", dg, "--outcome", outc])
        self.assertEqual(code, 1); self.assertIn("changed since the evidence", out); self.assertEqual(self.puts(), [])
    # ---- ambiguous and delayed writes
    def test_third_state_after_write_is_unknown_and_not_restored(self):
        def put(m, b, q): self.events.append("PUT"); self.live["text"] = marked({"other": {".read": False}}); return 200, {}
        self.m.on("PUT", r"/\.settings/rules\.json", put)
        code, out = self.pipeline(); self.assertEqual(code, 3, out); self.assertEqual(self.last_outcome["state"], "unknown")
        self.assertEqual(len(self.puts()), 1, "no restore write"); self.assertIn("other", self.live["text"])
    def test_unreadable_after_write_is_unknown(self):
        st = {"w": False}
        def put(m, b, q): self.events.append("PUT"); st["w"] = True; self.live["text"] = b.decode(); return 200, {}
        def get(m, b, q): return (503, {}) if st["w"] else (200, self.live["text"].encode())
        self.m.on("PUT", r"/\.settings/rules\.json", put); self.m.on("GET", r"/\.settings/rules\.json", get)
        code, out = self.pipeline(); self.assertEqual(code, 3, out); self.assertIn("UNREADABLE", out)
    def test_5xx_write_that_took_effect_is_ok(self):
        def put(m, b, q): self.events.append("PUT"); self.live["text"] = b.decode(); return 503, {}
        self.m.on("PUT", r"/\.settings/rules\.json", put)
        code, out = self.pipeline(); self.assertEqual(code, 0, out)
    def test_delayed_write_found_by_bounded_reconciliation(self):
        st = {"body": None, "reads": 0}
        def put(m, b, q): self.events.append("PUT"); st["body"] = b.decode(); return 504, {}
        def get(m, b, q):
            if st["body"]:
                st["reads"] += 1
                if st["reads"] >= 3: self.live["text"] = st["body"]      # the write lands late
            return 200, self.live["text"].encode()
        self.m.on("PUT", r"/\.settings/rules\.json", put); self.m.on("GET", r"/\.settings/rules\.json", get)
        code, out = self.pipeline(); self.assertEqual(code, 0, out); self.assertEqual(self.last_outcome["state"], "ok")
    def test_timeout_then_unchanged_is_UNRESOLVED_not_failed(self):
        for wcode in (504, 0, 500, 200):
            self.m.on("PUT", r"/\.settings/rules\.json", lambda m, b, q, c=wcode: (self.events.append("PUT"), (c or 504, {}))[1])
            code, out = self.pipeline(); self.assertEqual(code, 4, (wcode, out)); self.assertEqual(self.last_outcome["state"], "unresolved")
            self.assertIn("UNRESOLVED WRITE", out); self.cstat = {}
    def test_definitive_rejection_unchanged_is_rejected(self):
        self.m.on("PUT", r"/\.settings/rules\.json", lambda m, b, q: (self.events.append("PUT"), (400, {}))[1])
        code, out = self.pipeline(); self.assertEqual(code, 1); self.assertEqual(self.last_outcome["state"], "rejected")
    # ---- before-state checks
    def test_unexpected_live_change_blocks_without_write(self):
        self.live["text"] = '{"rules": {".read": true, ".write": false}}'
        code, out = self.pipeline(); self.assertEqual(code, 1); self.assertIn("differ from every permitted", out); self.assertEqual(self.puts(), [])
    def test_malformed_or_duplicate_key_live_rules_block(self):
        for bad in ('{"rules": ', '{"rules": {".read": false, ".read": true, ".write": false}}'):
            self.live["text"] = bad; code, out = self.pipeline(); self.assertEqual(code, 1, bad); self.assertEqual(self.puts(), [])
    def test_duplicate_keys_in_target_rejected(self):
        self.target('{"rules": {".read": false, ".write": false, ".write": true}}')
        code, out = self.pipeline(); self.assertEqual(code, 1); self.assertIn("duplicate", out)
    def test_read_denied_reports_without_widening(self):
        self.m.on("GET", r"/\.settings/rules\.json", lambda m, b, q: (403, {}))
        code, out = self.pipeline(); self.assertEqual(code, 1); self.assertIn("do NOT widen", out)
    # ---- history, provenance, re-runs
    def test_last_success_is_authoritative_and_stale_baseline_refused(self):
        old = marked({".read": False, ".write": False, "x": {".read": False}})
        self.dep(1, "a" * 40, "success", file="rules/database.rules.transitional.json", text=old)
        code, out = self.pipeline(); self.assertEqual(code, 1); self.assertEqual(self.puts(), [])
        self.live["text"] = old; code, out = self.pipeline(); self.assertEqual(code, 0, out)
    def test_other_running_or_waiting_deployment_blocks(self):
        for st in ("in_progress", "queued", "pending", "waiting", None):
            self.deps = []; self.dep(2, "b" * 40, st); self.dep(1, "a" * 40, "success", text=DENY)
            code, out = self.pipeline(); self.assertEqual(code, 1, st); self.assertEqual(self.puts(), [])
    def test_reruns_distinguish_attempts(self):
        self.dep(2, "c" * 40, "in_progress", run=1, attempt=1); self.dep(1, "a" * 40, "success", text=DENY)
        code, out = self.pipeline(); self.assertEqual(code, 0, out)          # own attempt: skipped
        self.deps = []; self.dep(3, "c" * 40, "in_progress", run=1, attempt=1); self.dep(1, "a" * 40, "success", text=DENY)
        os.environ["GITHUB_RUN_ATTEMPT"] = "2"; self.live["text"] = DENY
        code, out = self.pipeline(); self.assertEqual(code, 1, "attempt 1 of the same run is another deployment"); self.assertIn("attempt 1", out)
    def test_rerun_after_lost_runner_is_blocked_by_unresolved_write(self):
        d = self.dep(2, "c" * 40, "failure", run=1, attempt=1, file="rules/database.rules.transitional.json", text=TRANS)
        self.prior_write(d, DENY, TRANS, outcome=None, file="rules/database.rules.transitional.json")   # runner lost after the write
        self.dep(1, "a" * 40, "success", text=DENY); os.environ["GITHUB_RUN_ATTEMPT"] = "2"
        code, out = self.pipeline(); self.assertEqual(code, 1); self.assertIn("UNRESOLVED rules write by run 1/1", out); self.assertEqual(self.puts(), [])
    def test_inactive_first_or_unknown_status_blocks(self):
        for st in ("inactive", "weird"):
            self.deps = []; self.dep(2, "b" * 40, st); self.dep(1, "a" * 40, "success", text=DENY)
            code, out = self.pipeline(); self.assertEqual(code, 1, st)
    def test_provenance_checks(self):
        cases = [dict(creator="drknss89-claude"), dict(head="b" * 40), dict(concl="failure"), dict(link="https://github.com/x")]
        for c in cases:
            self.deps = []; self.dep(1, "a" * 40, "success", text=DENY, **c)
            code, out = self.pipeline(); self.assertEqual(code, 1, c); self.assertEqual(self.puts(), [])
        self.deps = []; self.dep(1, "a" * 40, "success", text=DENY, run=77)
        for r in ({"repository": {"full_name": "drknss89/darts-scorer"}, "head_sha": "a" * 40, "referenced_workflows": [{"path": TWF.replace("main", "evil")}]},
                  {"repository": {"full_name": "someone/fork"}, "head_sha": "a" * 40, "referenced_workflows": [{"path": TWF}]}):
            self.runs["77"] = r; code, out = self.pipeline(); self.assertEqual(code, 1)
    def test_github_errors_are_never_swallowed(self):
        d = self.dep(2, "b" * 40, "failure"); self.dep(1, "a" * 40, "success", text=DENY)
        for rx in (r"/gh/repos/drknss89/darts-scorer/deployments", r"/gh/repos/drknss89/darts-scorer/actions/runs/(\d+)",
                   r"/gh/repos/drknss89/darts-scorer/actions/jobs/(\d+)", r"/gh/repos/drknss89/darts-scorer/commits/([0-9a-f]{40})/statuses"):
            saved = list(self.m.routes); self.m.on("GET", rx, lambda m, b, q: (502, {}))
            code, out = self.pipeline(); self.assertEqual(code, 1, rx); self.assertEqual(self.puts(), []); self.m.routes = saved
    def test_failed_run_without_pre_write_evidence_could_not_write(self):
        self.dep(2, "b" * 40, "failure"); self.dep(1, "a" * 40, "success", text=DENY)
        code, out = self.pipeline(); self.assertEqual(code, 0, out)
    def test_deployments_are_paged(self):
        for i in range(150, 1, -1): self.dep(i, "%040d" % i, "failure", target=False)
        self.dep(1, "a" * 40, "success", text=DENY)
        code, out = self.pipeline(); self.assertEqual(code, 0, out)
        self.assertTrue(any("deployments?" in c[1] and "page=2" in c[1] for c in self.m.log))
    # ---- unresolved writes, signed outcomes, owner resolutions
    def test_unresolved_same_target_completes_or_rewrites(self):
        d = self.dep(2, "b" * 40, "failure", text=FINAL); self.prior_write(d, DENY, FINAL, outcome="unresolved"); self.dep(1, "a" * 40, "success", text=DENY)
        self.live["text"] = FINAL; code, out = self.pipeline(); self.assertEqual(code, 0, out); self.assertEqual(self.puts(), [], "already live: no write")
        self.live["text"] = DENY; code, out = self.pipeline(); self.assertEqual(code, 0, out); self.assertEqual(len(self.puts()), 1, "same target may be re-written")
    def test_unresolved_blocks_other_targets_until_owner_resolution(self):
        d = self.dep(2, "b" * 40, "failure", file="rules/database.rules.transitional.json", text=TRANS)
        self.prior_write(d, DENY, TRANS, outcome="unresolved", file="rules/database.rules.transitional.json")
        self.dep(1, "a" * 40, "success", text=DENY)
        code, out = self.pipeline(); self.assertEqual(code, 1); self.assertIn("rules-resolutions.json", out); self.assertEqual(self.puts(), [])
        orig = RD.resolutions
        try:
            RD.resolutions = lambda env: {"runs": {"102/1": {"decision": "abandoned"}}, "accept_live": []}
            code, out = self.pipeline(); self.assertEqual(code, 0, out)
            self.live["text"] = TRANS
            RD.resolutions = lambda env: {"runs": {"102/1": {"decision": "completed"}}, "accept_live": []}
            code, out = self.pipeline(); self.assertEqual(code, 0, out)          # its target is now the authoritative before-state
        finally: RD.resolutions = orig
    def test_signed_outcomes_decide(self):
        d = self.dep(2, "b" * 40, "failure", file="rules/database.rules.transitional.json", text=TRANS)
        self.prior_write(d, DENY, TRANS, outcome="ok", file="rules/database.rules.transitional.json"); self.dep(1, "a" * 40, "success", text=DENY)
        self.live["text"] = TRANS; code, out = self.pipeline(); self.assertEqual(code, 0, out)
        self.deps, self.cstat = [], {}
        d = self.dep(2, "b" * 40, "failure"); self.prior_write(d, DENY, TRANS, outcome="rejected", file="rules/database.rules.transitional.json")
        self.files[("rules/database.rules.transitional.json", "b" * 40)] = TRANS; self.dep(1, "a" * 40, "success", text=DENY)
        self.live["text"] = DENY; code, out = self.pipeline(); self.assertEqual(code, 0, out)
    def test_forged_or_foreign_evidence_pointers_fail_closed(self):
        d = self.dep(2, "b" * 40, "failure", text=FINAL); self.dep(1, "a" * 40, "success", text=DENY)
        self.prior_write(d, DENY, TRANS, trusted=False)            # pointer to evidence NOT signed by the trusted workflow
        code, out = self.pipeline(); self.assertEqual(code, 1); self.assertIn("signature verification failed", out)
        self.cstat = {}; self.point("b" * 40, 102, 1, "pre-write", "0" * 64)
        code, out = self.pipeline(); self.assertEqual(code, 1)
        self.cstat = {}; self.cstat["b" * 40] = [{"context": EV.CTX % ("sec", 102, 1), "description": "garbage"}]
        code, out = self.pipeline(); self.assertEqual(code, 1); self.assertIn("malformed evidence pointer", out)
    def test_owner_accepted_live_state(self):
        odd = marked({".read": False, ".write": False, "emergency": {".read": False}}); self.live["text"] = odd
        orig = RD.resolutions
        try:
            RD.resolutions = lambda env: {"runs": {}, "accept_live": [{"sha256": RD.canonical(odd), "class": "final", "marker": None, "note": "D6"}]}
            code, out = self.pipeline(); self.assertEqual(code, 0, out)
        finally: RD.resolutions = orig
    # ---- input validation
    def test_input_validation(self):
        self.assertEqual(self.pipeline(sha="0" * 64)[0], 1)
        self.assertEqual(self.pipeline(env="stg")[0], 1, "cross-environment")
        os.environ["GITHUB_EVENT_NAME"] = "workflow_dispatch"; self.assertEqual(self.pipeline()[0], 1, "no writes on dispatch")
        os.environ["GITHUB_EVENT_NAME"] = "push"
        p = os.path.join(self.tmp, "rules", "database.rules.final.json"); os.remove(p); os.symlink("/etc/hostname", p)
        self.assertEqual(self.pipeline()[0], 1); self.assertEqual(self.puts(), [])
    def test_production_never_reachable(self):
        self.assertTrue(all("c9db4" not in v["instance"] for v in RD.ENVS.values()))
        os.environ["RULES_TEST_BASE"] = "https://darts-scorer-c9db4-default-rtdb.firebaseio.com"
        self.assertEqual(capture(RD.main, ["verify", "--env", "sec"])[0], 1)

# ====================================================================================================================
class Integrity(GitHubDB, unittest.TestCase):
    def test_complete_check_detects_what_the_marker_cannot(self):
        self.dep(1, "a" * 40, "success", text=FINAL); self.live["text"] = FINAL
        self.assertEqual(capture(RD.main, ["verify", "--env", "sec"])[0], 0)
        tree = json.loads(FINAL); tree["rules"]["games"]["$c"][".read"] = True     # changed, OLD marker kept
        self.live["text"] = json.dumps(tree)
        self.assertEqual(M.attest(self.m.base, {"x": (M.marker_of(json.loads(FINAL)), "final")})[0], "OK", "LIMITATION: the marker still answers")
        code, out = capture(RD.main, ["verify", "--env", "sec"]); self.assertEqual(code, 1); self.assertIn("NOTHING EXPECTED", out)
        self.assertNotIn("auth != null", out); self.assertNotIn(TOKEN, out)
    def test_unresolved_write_fails_the_check(self):
        d = self.dep(2, "b" * 40, "failure", text=FINAL); self.prior_write(d, DENY, FINAL, outcome="unresolved"); self.dep(1, "a" * 40, "success", text=DENY)
        code, out = capture(RD.main, ["verify", "--env", "sec"]); self.assertEqual(code, 1); self.assertIn("102/1", out)

class Marker(unittest.TestCase):
    def test_id_ignores_marker_and_roundtrips(self):
        t = {"rules": {".read": False, "a": {".read": True}}}
        self.assertEqual(M.version_id(t), M.version_id(M.add_marker(t))); self.assertEqual(M.marker_of(M.add_marker(t)), M.version_id(t))
    def test_file_with_modified_rules_and_old_marker_is_rejected(self):
        t = M.add_marker({"rules": {"a": {".read": False}}}); t["rules"]["a"][".read"] = True
        self.assertIsNone(M.marker_of(t))
        for bad in ({".read": True, ".write": True}, {".read": "auth != null"}):
            t3 = M.add_marker({"rules": {"a": {}}}); (k,) = t3["rules"]["_rulesver"]; t3["rules"]["_rulesver"][k] = bad
            self.assertIsNone(M.marker_of(t3))
        t4 = M.add_marker({"rules": {}}); t4["rules"]["_rulesver"]["0" * 32] = {".read": True}; self.assertIsNone(M.marker_of(t4))
        t5 = {"rules": {"_rulesver": {"$v": {".read": True}}}}; self.assertIsNone(M.marker_of(t5), "wildcard marker")

class Attest(GitHubDB, unittest.TestCase):
    def setUp(self): GitHubDB.setUp(self); os.environ["GITHUB_REF"] = "refs/heads/staging/live"; self.ks = RD.baselines
    def tearDown(self): RD.baselines = self.ks; GitHubDB.tearDown(self)
    def at_(self, *a): return capture(RA.main, ["--env", "stg"] + list(a))
    def auth_final(self): self.dep(1, "a" * 40, "success", env="stg", text=FINAL); self.live["text"] = FINAL
    def test_pre_marker_baselines_are_unknown(self):
        self.live["text"] = open(os.path.join(HERE, "fixtures", "staging.observed.json")).read()
        code, out = self.at_(); self.assertEqual(code, 1); self.assertIn(self.outputs()["class"], ("UNKNOWN", "AMBIGUOUS", "ERROR"))
    def test_marked_baseline_attested_without_credentials(self):
        RD.baselines = lambda env: {"b": {"sha256": RD.canonical(TRANS), "class": "transitional", "marker": M.marker_of(json.loads(TRANS))}}
        self.live["text"] = TRANS; os.environ.pop("ACCESS_TOKEN")
        code, out = self.at_(); self.assertEqual(code, 0, out); self.assertEqual(self.outputs()["class"], "transitional")
        self.assertEqual(self.m.calls("GET", "/.settings/rules.json"), []); self.assertIn("NOT", RA.__doc__)
        self.assertTrue(all("Authorization" not in c[2] for c in self.m.calls("GET", ".json?shallow")))
    def test_authoritative_overrides_stale_baseline(self):
        RD.baselines = lambda env: {"b": {"sha256": RD.canonical(TRANS), "class": "transitional", "marker": M.marker_of(json.loads(TRANS))}}
        self.dep(1, "a" * 40, "success", env="stg", text=FINAL); self.live["text"] = TRANS
        self.assertEqual(self.at_()[0], 1)
        self.live["text"] = FINAL; os.remove(self.out); code, out = self.at_(); self.assertEqual(code, 0, out); self.assertEqual(self.outputs()["class"], "final")
    def test_authoritative_without_marker_is_unverified(self):
        self.dep(1, "a" * 40, "success", env="stg", text=DENY)
        code, out = self.at_(); self.assertEqual(code, 1); self.assertEqual(self.outputs()["class"], "UNVERIFIED")
    def test_broad_wildcard_parent_and_public_reads_are_ambiguous(self):
        self.auth_final(); base = json.loads(FINAL)
        variants = []
        t = json.loads(FINAL); t["rules"][".read"] = True; variants.append(t)
        t = json.loads(FINAL); t["rules"]["_rulesver"]["$v"] = {".read": True}; variants.append(t)
        t = json.loads(FINAL); t["rules"]["_rulesver"][".read"] = True; variants.append(t)
        t = json.loads(FINAL); t["rules"]["games"][".read"] = True; variants.append(t)
        t = json.loads(FINAL); t["rules"]["users"] = {".read": True}; variants.append(t)
        for v in variants:
            self.live["text"] = json.dumps(v); code, out = self.at_(); self.assertEqual(code, 1, v); self.assertEqual(self.outputs()["class"], "AMBIGUOUS"); os.remove(self.out)
    def test_unexpected_data_under_marker_and_probe_errors(self):
        self.auth_final(); vid = M.marker_of(json.loads(FINAL))
        self.data["_rulesver/" + vid] = {"x": 1}
        code, out = self.at_(); self.assertEqual(code, 1); self.assertEqual(self.outputs()["class"], "ERROR")
        self.data = {}; os.remove(self.out); self.m.on("GET", PROBE_RX, lambda m, b, q: (500, {}))
        code, out = self.at_(); self.assertEqual(self.outputs()["class"], "ERROR")
    def test_modified_rules_keeping_marker_pass_presence_only(self):
        """LIMITATION (documented): presence cannot see the change; integrity check above does."""
        self.auth_final(); t = json.loads(FINAL); t["rules"]["games"]["$c"][".write"] = "auth != null"; self.live["text"] = json.dumps(t)
        code, out = self.at_(); self.assertEqual(code, 0, out); self.assertIn("marker present", out)
    def test_pending_and_unresolved_rules_writes_block_hosting(self):
        self.dep(2, "b" * 40, "waiting", env="stg"); self.auth_final()
        self.assertEqual(self.at_()[0], 1); self.assertEqual(self.outputs()["class"], "UNVERIFIED")
        self.deps = []; os.remove(self.out)
        d = self.dep(2, "b" * 40, "failure", env="stg", text=TRANS, file="rules/database.rules.transitional.json")
        self.prior_write(d, FINAL, TRANS, outcome="unresolved", env="stg", file="rules/database.rules.transitional.json")
        self.dep(1, "a" * 40, "success", env="stg", text=FINAL)
        code, out = self.at_(); self.assertEqual(code, 1); self.assertIn("UNRESOLVED", out)
    def test_github_failure_is_unverified(self):
        self.m.on("GET", r"/gh/repos/drknss89/darts-scorer/deployments", lambda m, b, q: (502, {}))
        code, out = self.at_(); self.assertEqual(code, 1); self.assertEqual(self.outputs()["class"], "UNVERIFIED")
    def test_reattest_detects_marker_change(self):
        self.live["text"] = FINAL; vid = M.marker_of(json.loads(FINAL))
        self.assertEqual(self.at_("--expect-version", vid)[0], 0)
        self.live["text"] = TRANS; code, out = self.at_("--expect-version", vid); self.assertEqual(code, 1); self.assertIn("NO LONGER PRESENT", out)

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
    def run_(self, rid, wf, status="in_progress"):
        self.runs.append({"id": rid, "name": "x", "head_branch": "b", "_status": status,
                          "referenced_workflows": [{"path": "drknss89/darts-scorer/.github/workflows/%s@refs/heads/main" % wf}] if wf else []})
    def lock(self, scope="stg"): return capture(RL.main, ["--scope", scope])
    def test_alone_and_overlap(self):
        self.run_(500, "trusted-stg-hosting.yml"); self.run_(9, None); self.assertEqual(self.lock()[0], 0)
        self.run_(501, "trusted-rules-deploy.yml"); self.assertEqual(self.lock()[0], 1)
        os.environ["GITHUB_RUN_ID"] = "501"; self.assertEqual(self.lock()[0], 1, "both overlapping runs stop")
    def test_queued_behind_us_is_not_a_conflict(self):
        self.run_(500, "trusted-stg-hosting.yml"); self.run_(502, "trusted-stg-hosting.yml", status="queued")
        self.assertEqual(self.lock()[0], 0)
    def test_paging_and_api_failure(self):
        for i in range(1, 130): self.run_(i, None)
        self.run_(600, "trusted-stg-hosting.yml"); self.assertEqual(self.lock()[0], 1)
        self.m.on("GET", r"/gh/repos/drknss89/darts-scorer/actions/runs", lambda m, b, q: (500, {}))
        code, out = self.lock(); self.assertEqual(code, 1); self.assertIn("exclusion unverified", out)

if __name__ == "__main__":
    unittest.main(verbosity=1)
