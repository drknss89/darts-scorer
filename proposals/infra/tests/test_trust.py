"""Revision 3 trust-boundary tests: the WIF attribute conditions + service-account bindings evaluated over a claim
matrix (positive and negative), the trusted build (build_site.py) and the trusted rules target validation
(rules_target.py) against adversarial caller checkouts. Local only."""
import contextlib, hashlib, io, itertools, json, os, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__)); CI = os.path.join(HERE, "..", "ci")
sys.path[:0] = [CI, HERE, os.path.join(HERE, "..", "setup")]
import cel, darts_infra as DI, build_site as B, rules_target as RT, rules_marker as M, verify_env as VE

W = "drknss89/darts-scorer/.github/workflows/"
HOST, RULES, VERIFY = W + "trusted-stg-hosting.yml@refs/heads/main", W + "trusted-rules-deploy.yml@refs/heads/main", W + "env-verify.yml@refs/heads/main"
def claims(**kw):
    c = {"repository_id": "1447799420", "event_name": "push", "runner_environment": "github-hosted"}; c.update(kw); return c

def can_impersonate(project, c):
    """Which service accounts a token with claims c can obtain: provider condition, then principalSet bindings."""
    if not cel.evaluate(DI.CONDITIONS[project], c): return set()
    return {sa for sa, (env, _, envs) in DI.SAS.items() if env == project and c.get("environment") in envs}

POSITIVE = [
    ("stg", claims(environment="stg-hosting-live", ref="refs/heads/staging/live", job_workflow_ref=HOST), {"github-stg-hosting"}),
    ("stg", claims(environment="stg-hosting-preview", ref="refs/heads/staging/security-hardening-v1", job_workflow_ref=HOST), {"github-stg-hosting"}),
    ("stg", claims(environment="stg-hosting-live", ref="refs/heads/staging/live", event_name="workflow_dispatch", job_workflow_ref=HOST), {"github-stg-hosting"}),
    ("stg", claims(environment="stg-hosting-preview", ref="refs/heads/staging/security-hardening-v1", event_name="workflow_dispatch", job_workflow_ref=HOST), {"github-stg-hosting"}),
    ("stg", claims(environment="stg-rules", ref="refs/heads/staging/security-hardening-v1", job_workflow_ref=RULES), {"github-stg-rules"}),
    ("stg", claims(environment="stg-verify", ref="refs/heads/main", event_name="workflow_dispatch", job_workflow_ref=VERIFY), {"github-stg-verify"}),
    ("sec", claims(environment="sec-rules", ref="refs/heads/security-hardening-v1", job_workflow_ref=RULES), {"github-sec-rules"}),
    ("sec", claims(environment="sec-rules", ref="refs/heads/security-hardening-v1", event_name="workflow_dispatch", job_workflow_ref=RULES), {"github-sec-rules"}),
    ("stg", claims(environment="stg-rules", ref="refs/heads/staging/security-hardening-v1", event_name="workflow_dispatch", job_workflow_ref=RULES), {"github-stg-rules"}),
    ("stg", claims(environment="stg-verify", ref="refs/heads/main", event_name="schedule", job_workflow_ref=VERIFY), {"github-stg-verify"}),
    ("sec", claims(environment="sec-verify", ref="refs/heads/main", event_name="schedule", job_workflow_ref=VERIFY), {"github-sec-verify"}),
    ("sec", claims(environment="sec-verify", ref="refs/heads/main", event_name="workflow_dispatch", job_workflow_ref=VERIFY), {"github-sec-verify"}),
]

class Wif(unittest.TestCase):
    def test_positive(self):
        for project, c, want in POSITIVE:
            self.assertEqual(can_impersonate(project, c), want, (project, c))

    def test_negative_mutations_of_every_positive_case(self):
        mutations = {
            "environment": ["STG-Rules", "stg-rules ", "Stg-Hosting-Live", "stg-rules-attest", "github-pages", "", None, "sec-rules", "stg-hosting"],
            "ref": ["refs/heads/main", "refs/heads/staging/live2", "refs/heads/feature", "refs/tags/staging/live", "refs/pull/1/merge", None],
            "job_workflow_ref": [W + "trusted-stg-hosting.yml@refs/heads/staging/live", W + "trusted-rules-deploy.yml@refs/heads/feature",
                                 W + "trusted-rules-deploy.yml@" + "a" * 40, W + "stg-hosting.yml@refs/heads/staging/live",
                                 W + "rules.yml@refs/heads/security-hardening-v1", "someone/fork/.github/workflows/trusted-rules-deploy.yml@refs/heads/main", None],
            "event_name": ["pull_request", "pull_request_target", "workflow_dispatch", "repository_dispatch", "workflow_run", None],
            "runner_environment": ["self-hosted", None],
            "repository_id": ["1", "14477994200", None],
        }
        checked = 0
        for project, base, want in POSITIVE:
            for k, vals in mutations.items():
                for v in vals:
                    c = dict(base)
                    if v is None: c.pop(k, None)
                    else: c[k] = v
                    if c == base: continue
                    got = can_impersonate(project, c)
                    # a mutation may only land on another legitimate positive case (e.g. schedule vs workflow_dispatch for verify)
                    legit = [w for p, pc, w in POSITIVE if p == project and pc == c]
                    self.assertEqual(got, legit[0] if legit else set(), "%s %s=%r gave %s" % (project, k, v, got)); checked += 1
        self.assertGreater(checked, 200)

    def test_cross_identity_never(self):
        # a token valid for one environment can never reach another environment's service account
        for project, c, want in POSITIVE:
            for other in DI.SAS:
                if other not in want: self.assertNotIn(other, can_impersonate(project, c))
        # combining a valid environment with another workflow's ref/branch
        bad = [("stg", claims(environment="stg-rules", ref="refs/heads/staging/security-hardening-v1", job_workflow_ref=HOST)),
               ("stg", claims(environment="stg-hosting-live", ref="refs/heads/staging/security-hardening-v1", job_workflow_ref=HOST)),
               ("stg", claims(environment="stg-hosting-preview", ref="refs/heads/staging/live", job_workflow_ref=HOST)),
               ("stg", claims(environment="stg-rules", ref="refs/heads/staging/live", job_workflow_ref=RULES)),
               ("sec", claims(environment="sec-rules", ref="refs/heads/staging/security-hardening-v1", job_workflow_ref=RULES)),
               ("stg", claims(environment="stg-verify", ref="refs/heads/staging/live", job_workflow_ref=VERIFY)),
               ("stg", claims(environment="sec-rules", ref="refs/heads/security-hardening-v1", job_workflow_ref=RULES))]
        for project, c in bad: self.assertEqual(can_impersonate(project, c), set(), c)

    def test_no_identity_reads_production_or_has_reader_role(self):
        self.assertFalse(any(p in json.dumps(DI.CONDITIONS) for p in DI.PROD))
        self.assertEqual(set(DI.ROLES_FOR["stg"]), {DI.RULES_ROLE, DI.VERIFY_ROLE, DI.HOSTING_ROLE})
        self.assertFalse([p for p in DI.ROLE_PERMS[DI.HOSTING_ROLE] if not p.startswith("firebasehosting.")])
        self.assertNotIn("firebasedatabase.instances.get", DI.ROLE_PERMS[DI.VERIFY_ROLE])
        self.assertEqual(VE.EXPECT["stg"]["condition"], DI.CONDITIONS["stg"])

    def test_evaluator_refuses_unknown_syntax(self):
        for bad in ("assertion.ref.startsWith('x')", "assertion.ref == \"x\"", "true", "assertion.ref == 'a' &&"):
            with self.assertRaises(ValueError): cel.evaluate(bad, {})

# ====================================================================================================================
def caller_tree():
    d = tempfile.mkdtemp()
    for n in B.ALLOW:
        with open(os.path.join(d, n), "wb") as f: f.write(("content of %s" % n).encode())
    return d

def quiet(fn, *a):
    o = io.StringIO()
    with contextlib.redirect_stdout(o), contextlib.redirect_stderr(o): c = fn(*a)
    return c, o.getvalue()

class Build(unittest.TestCase):
    def build(self, src):
        out = tempfile.mkdtemp(); os.rmdir(out)
        return quiet(B.main, ["build", "--src", src, "--out", out]) + (out,)
    def test_good_and_verify(self):
        code, log, out = self.build(caller_tree()); self.assertEqual(code, 0, log)
        sha = log.split("sha=")[1].strip()
        self.assertEqual(quiet(B.main, ["verify", "--site", out + "/site", "--manifest", out + "/manifest.txt", "--sha", sha])[0], 0)
        with open(out + "/site/sw.js", "ab") as f: f.write(b"//x")
        self.assertEqual(quiet(B.main, ["verify", "--site", out + "/site", "--manifest", out + "/manifest.txt", "--sha", sha])[0], 1)
    def test_extra_caller_files_are_not_published(self):
        d = caller_tree(); open(os.path.join(d, "evil.js"), "w").write("x"); os.makedirs(os.path.join(d, "dist")); open(os.path.join(d, "dist", "index.html"), "w").write("x")
        code, log, out = self.build(d); self.assertEqual(code, 0); self.assertEqual(sorted(os.listdir(out + "/site")), sorted(B.ALLOW))
    def test_symlinks_and_special_files_rejected(self):
        for n, make in (("sw.js", lambda p: os.symlink("/etc/passwd", p)), ("index.html", lambda p: os.symlink("camera.html", p)),
                        ("sw.js", lambda p: os.mkdir(p)), ("sw.js", lambda p: os.mkfifo(p))):
            d = caller_tree(); os.remove(os.path.join(d, n)); make(os.path.join(d, n))
            code, log, _ = self.build(d); self.assertEqual(code, 1, n); self.assertIn("STOP", log)
    def test_missing_and_oversized(self):
        d = caller_tree(); os.remove(os.path.join(d, "camera.html")); self.assertEqual(self.build(d)[0], 1)
        d = caller_tree(); open(os.path.join(d, "index.html"), "wb").write(b"x" * (B.MAX_BYTES + 1)); self.assertEqual(self.build(d)[0], 1)
    def test_tampered_downloads_rejected(self):
        code, log, out = self.build(caller_tree()); sha = log.split("sha=")[1].strip()
        v = lambda: quiet(B.main, ["verify", "--site", out + "/site", "--manifest", out + "/manifest.txt", "--sha", sha])[0]
        open(out + "/site/extra.js", "w").write("x"); self.assertEqual(v(), 1); os.remove(out + "/site/extra.js")
        os.makedirs(out + "/site/sub"); self.assertEqual(v(), 1); os.rmdir(out + "/site/sub")
        os.rename(out + "/site/sw.js", out + "/sw.bak"); os.symlink(out + "/sw.bak", out + "/site/sw.js"); self.assertEqual(v(), 1)
        os.remove(out + "/site/sw.js"); os.rename(out + "/sw.bak", out + "/site/sw.js"); self.assertEqual(v(), 0)
        m = open(out + "/manifest.txt").read(); open(out + "/manifest.txt", "w").write(m + "0" * 64 + "  ../x\n")
        self.assertEqual(v(), 1, "a changed manifest no longer matches the trusted build job's hash")

class Target(unittest.TestCase):
    def tree(self, target=None, text=None, env="stg"):
        d = tempfile.mkdtemp(); os.makedirs(os.path.join(d, "rules"))
        open(os.path.join(d, "rules", "deploy-target.json"), "w").write(json.dumps(target or {"env": env, "file": "rules/database.rules.final.json"}))
        open(os.path.join(d, "rules", "database.rules.final.json"), "w").write(text if text is not None else json.dumps(M.add_marker({"rules": {".read": False}})))
        return d
    def run_(self, d, env="stg"): return quiet(RT.main, ["--caller", d, "--env", env])
    def test_good(self):
        code, out = self.run_(self.tree()); self.assertEqual(code, 0, out); self.assertIn("class=final", out)
    def test_adversarial(self):
        cases = {
            "extra key": self.tree(target={"env": "stg", "file": "rules/database.rules.final.json", "x": 1}),
            "wrong env": self.tree(target={"env": "sec", "file": "rules/database.rules.final.json"}),
            "path escape": self.tree(target={"env": "stg", "file": "../rules/database.rules.final.json"}),
            "other file": self.tree(target={"env": "stg", "file": "rules/build_rules.py"}),
            "not json": self.tree(text='{"rules": '),
            "not rules doc": self.tree(text='{"rules": {}, "extra": 1}'),
            "unmarked staging rules": self.tree(text='{"rules": {".read": false}}'),
            "production": self.tree(text=json.dumps(M.add_marker({"rules": {"x": {".read": "darts-scorer-c9db4"}}}))),
            "duplicate key in rules": self.tree(text=json.dumps(M.add_marker({"rules": {".read": False}}))[:-2] + ', ".read": true}}'),
            "wildcard marker": self.tree(text='{"rules": {".read": false, "_rulesver": {"$v": {".read": true}}}}'),
        }
        for name, d in cases.items(): self.assertEqual(self.run_(d)[0], 1, name)
        d = self.tree(); p = os.path.join(d, "rules", "database.rules.final.json"); os.rename(p, p + ".x"); os.symlink(p + ".x", p)
        self.assertEqual(self.run_(d)[0], 1, "symlinked target")
        d = self.tree(); p = os.path.join(d, "rules", "deploy-target.json"); os.remove(p); os.symlink("/etc/hostname", p)
        self.assertEqual(self.run_(d)[0], 1, "symlinked deploy-target")
        d = self.tree(); real = tempfile.mkdtemp(); os.rename(os.path.join(d, "rules"), os.path.join(real, "rules")); os.symlink(os.path.join(real, "rules"), os.path.join(d, "rules"))
        self.assertEqual(self.run_(d)[0], 1, "symlinked directory")
        d = self.tree(); open(os.path.join(d, "rules", "deploy-target.json"), "w").write('{"env": "stg", "file": "rules/database.rules.final.json", "env": "sec"}')
        self.assertEqual(self.run_(d)[0], 1, "duplicate key in deploy-target")
    def test_sec_may_be_unmarked(self):
        self.assertEqual(self.run_(self.tree(env="sec", text='{"rules": {".read": false}}'), env="sec")[0], 0)

class Evidence(unittest.TestCase):
    def test_schema_is_strict_and_free_of_rules_text(self):
        import evidence as EV
        good = {"kind": "pre-write", "env": "stg", "run_id": "1", "run_attempt": 1, "trusted_sha": "f" * 40, "commit": "c" * 40,
                "target_file": "rules/database.rules.final.json", "target_sha256": "a" * 64,
                "before_candidates": [{"name": "n", "sha256": "b" * 64, "provenance": "p"}]}
        EV.validate(dict(good))
        for k, v in (("rules", "{}"), ("token", "x")):
            with self.assertRaises(EV.Stop): EV.validate(dict(good, **{k: v}))
        for bad in (dict(good, env="prod"), dict(good, run_id="x"), dict(good, target_sha256="zz"), dict(good, before_candidates=[]),
                    dict(good, before_candidates=[{"name": "n", "sha256": "b" * 64}]), dict(good, commit="main"), dict(good, kind="other")):
            with self.assertRaises(EV.Stop): EV.validate(bad)
    def test_test_verifier_cannot_be_used_outside_tests(self):
        import evidence as EV
        old = dict(os.environ)
        try:
            os.environ["EVIDENCE_TEST_VERIFIER"] = "/bin/true"; os.environ["RULES_TEST_BASE"] = ""
            with self.assertRaises(EV.Stop): EV.verify_signature(__file__)
        finally: os.environ.clear(); os.environ.update(old)

class PermCheck(unittest.TestCase):
    def setUp(self):
        from mockserver import Mock
        import perm_check as PC; self.PC = PC
        self.m = Mock(); self.grants = {}
        def tip(m, b, q):
            p = m.group(1); want = json.loads(b)["permissions"]
            if p not in self.grants: return 403, {}
            return 200, {"permissions": [x for x in want if x in self.grants[p]]}
        self.m.on("POST", r"/v1/projects/([^/:]+):testIamPermissions", tip)
        self.old = dict(os.environ); os.environ.update({"PERM_TEST_BASE": self.m.base, "ACCESS_TOKEN": "ya29.T"})
    def tearDown(self): os.environ.clear(); os.environ.update(self.old); self.m.close()
    def run_(self, prof="stg-hosting"): return quiet(self.PC.main, ["--profile", prof])
    def test_least_privilege_hosting_passes(self):
        self.grants = {"darts-scorer-staging": {"firebasehosting.sites.get", "firebasehosting.sites.update"}}
        code, out = self.run_(); self.assertEqual(code, 0, out); self.assertNotIn("ya29", out)
        self.assertIn("TESTED", out); self.assertIn("Not a proof of complete isolation", out); self.assertIn("no visibility", out)
    def test_admin_role_or_extra_permissions_stop(self):
        for extra in ("firebasehosting.sites.create", "firebasehosting.sites.delete", "firebasehosting.sites.list",
                      "firebasedatabase.instances.get", "iam.serviceAccounts.actAs", "resourcemanager.projects.setIamPolicy"):
            self.grants = {"darts-scorer-staging": {"firebasehosting.sites.get", "firebasehosting.sites.update", extra}}
            code, out = self.run_(); self.assertEqual(code, 1, extra); self.assertIn(extra, out)
    def test_missing_required_or_cross_project_stop(self):
        self.grants = {"darts-scorer-staging": {"firebasehosting.sites.get"}}
        self.assertEqual(self.run_()[0], 1)
        for other in ("darts-scorer-security", "darts-scorer-c9db4"):
            self.grants = {"darts-scorer-staging": {"firebasehosting.sites.get", "firebasehosting.sites.update"}, other: {"firebasehosting.sites.update"}}
            code, out = self.run_(); self.assertEqual(code, 1, other); self.assertIn("cross-project", out)
    def test_rules_profiles_and_errors(self):
        self.grants = {"darts-scorer-security": {"firebasedatabase.instances.get", "firebasedatabase.instances.update"}}
        self.assertEqual(self.run_("sec-rules")[0], 0)
        self.grants["darts-scorer-security"].add("firebasehosting.sites.update"); self.assertEqual(self.run_("sec-rules")[0], 1)
        self.m.on("POST", r"/v1/projects/([^/:]+):testIamPermissions", lambda m, b, q: (500, {}))
        code, out = self.run_("sec-rules"); self.assertEqual(code, 1); self.assertIn("UNVERIFIED", out)
        self.m.on("POST", r"/v1/projects/([^/:]+):testIamPermissions", lambda m, b, q: (200, {"permissions": ["something.else"]}))
        self.assertEqual(self.run_("sec-rules")[0], 1)

    def err(self, code, status, reason=None, msg=""):
        body = {"error": {"code": code, "status": status, "message": msg, "details": ([{"reason": reason}] if reason else [])}}
        self.m.on("POST", r"/v1/projects/([^/:]+):testIamPermissions", lambda m, b, q: (code, body))
    def test_failure_kinds_are_distinguished_and_stop(self):
        for args, kind in (((403, "PERMISSION_DENIED", "ACCESS_TOKEN_SCOPE_INSUFFICIENT"), "SCOPE_INSUFFICIENT"),
                           ((403, "PERMISSION_DENIED", "SERVICE_DISABLED"), "API_DISABLED"),
                           ((400, "INVALID_ARGUMENT", None, "Permission x is not valid for this resource."), "UNSUPPORTED_TEST"),
                           ((403, "PERMISSION_DENIED"), "DENIED on own project"), ((401, "UNAUTHENTICATED"), "ERROR"),
                           ((429, "RESOURCE_EXHAUSTED"), "ERROR")):
            self.err(*args); code, out = self.run_(); self.assertEqual(code, 1, kind); self.assertIn(kind.split()[0], out)
    def test_cross_project_failure_other_than_denial_stops(self):
        self.grants = {"darts-scorer-staging": {"firebasehosting.sites.get", "firebasehosting.sites.update"}}
        own = self.m.routes[0][2]
        def tip(m, b, q):
            if m.group(1) == "darts-scorer-c9db4":
                return 403, {"error": {"status": "PERMISSION_DENIED", "details": [{"reason": "ACCESS_TOKEN_SCOPE_INSUFFICIENT"}]}}
            return own(m, b, q)
        self.m.on("POST", r"/v1/projects/([^/:]+):testIamPermissions", tip)
        code, out = self.run_(); self.assertEqual(code, 1); self.assertIn("SCOPE_INSUFFICIENT on darts-scorer-c9db4", out)

class BuildRulesPatch(unittest.TestCase):
    def test_proposed_build_rules_marker_equals_trusted_helper(self):
        diff = open(os.path.join(HERE, "..", "rules-patch", "build_rules-marker.diff")).read()
        src = "\n".join(l[1:] for l in diff.splitlines() if l.startswith("+") and not l.startswith("+++"))
        ns = {"json": json}; exec(src[src.index("def add_marker"):], ns)
        for t in ({"rules": {".read": False}}, {"rules": {"a": {"$b": {".validate": "x"}}, "_rulesver": {"0" * 32: {".read": True}}}}):
            self.assertEqual(ns["add_marker"](t), M.add_marker(t))
            self.assertIsNotNone(M.marker_of(ns["add_marker"](t)))

if __name__ == "__main__":
    unittest.main(verbosity=1)
