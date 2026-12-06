"""Runs inspect/owner_checks.sh end to end against stub gcloud/gh (tests/bin) in a throw-away git checkout and HOME.
No cloud, no GitHub, no network."""
import json, os, re, shutil, stat, subprocess, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__)); INFRA = os.path.dirname(HERE)

class OwnerChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.repo = tempfile.mkdtemp()
        shutil.copytree(INFRA, os.path.join(cls.repo, "proposals", "infra"), ignore=shutil.ignore_patterns("__pycache__"))
        g = ["git", "-C", cls.repo, "-c", "user.name=t", "-c", "user.email=t@t"]
        subprocess.run(["git", "init", "-q", cls.repo], check=True)
        subprocess.run(g + ["add", "-A"], check=True); subprocess.run(g + ["commit", "-qm", "x"], check=True)
        cls.sha = subprocess.run(["git", "-C", cls.repo, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    def setUp(self):
        self.home = tempfile.mkdtemp(); self.writes = os.path.join(self.home, "writes")
    def run_(self, sha=None, scenario=None, env=None):
        e = dict(os.environ, HOME=self.home, PATH=os.path.join(HERE, "bin") + os.pathsep + os.environ["PATH"],
                 FAKE_WRITES=self.writes, FAKE_SCENARIO=json.dumps(scenario or {}), DARTS_INFRA_DIR=os.path.join(self.home, "infra"),
                 GIT_CONFIG_NOSYSTEM="1")
        e.update(env or {})
        r = subprocess.run(["bash", os.path.join(self.repo, "proposals", "infra", "inspect", "owner_checks.sh"), sha or self.sha],
                           capture_output=True, text=True, env=e, timeout=300)
        logs = sorted(os.listdir(os.path.join(self.home, "darts-owner-checks"))) if os.path.isdir(os.path.join(self.home, "darts-owner-checks")) else []
        log = open(os.path.join(self.home, "darts-owner-checks", logs[-1])).read() if logs else ""
        return r.returncode, r.stdout, log
    def status(self, out, k): return re.search(r"^%s\s+(\S+)" % k, out, re.M).group(1)

    def test_all_pass_and_summary_is_short_and_private(self):
        code, out, log = self.run_(); self.assertEqual(code, 0, out + log)
        for k in ("O1", "O2", "O3", "O4", "O6"): self.assertEqual(self.status(out, k), "PASS", k)
        self.assertIn("OVERALL PASS", out); self.assertIn(self.sha, out); self.assertIn("STG 14, SEC 6, LIVE 0", out)
        self.assertIn("O5  separate", out); self.assertLess(len(out.splitlines()), 15, "concise terminal summary")
        self.assertIn("WOULD", log, "detail only in the log")
        d = os.path.join(self.home, "darts-owner-checks"); lf = os.path.join(d, os.listdir(d)[0])
        self.assertEqual(stat.S_IMODE(os.stat(d).st_mode), 0o700); self.assertEqual(stat.S_IMODE(os.stat(lf).st_mode), 0o600)
        self.assertFalse(os.path.exists(self.writes), "owner checks never write")
        for s in (out, log): self.assertNotRegex(s, r"gh[opsu]_[A-Za-z0-9]{6}|owner\.person@")
    def test_never_reads_production_auth_or_database(self):
        src = open(os.path.join(INFRA, "inspect", "owner_checks.sh")).read()
        self.assertNotIn("staging_isolation", src.split("set -uo pipefail")[1])
        for bad in ("identitytoolkit", "database:get", "auth:export", "c9db4-default-rtdb"): self.assertNotIn(bad, src)
    def test_wrong_commit_bad_argument_and_dirty_tree(self):
        code, out, _ = self.run_(sha="0" * 40); self.assertEqual(code, 1); self.assertEqual(self.status(out, "O1"), "FAIL"); self.assertIn("OVERALL FAIL", out)
        self.assertEqual(self.run_(sha="main")[0], 2)
        p = os.path.join(self.repo, "proposals", "infra", "x.tmp"); open(p, "w").write("x")
        try:
            code, out, _ = self.run_(); self.assertEqual(code, 1); self.assertEqual(self.status(out, "O1"), "FAIL")
        finally: os.remove(p)
    def test_unsupported_hosting_permission_fails_o3_and_o4(self):
        code, out, _ = self.run_(scenario={"hosting_support": {"firebasehosting.sites.get": "SUPPORTED", "firebasehosting.sites.update": "NOT_SUPPORTED"},
                                           "unsupported": ["firebasehosting.sites.update"]})
        self.assertEqual(code, 1); self.assertEqual(self.status(out, "O4"), "FAIL"); self.assertEqual(self.status(out, "O3"), "FAIL")
        self.assertIn("no admin fallback", out)
        code, out, _ = self.run_(scenario={"hosting_support": {"firebasehosting.sites.get": "SUPPORTED"}}); self.assertEqual(self.status(out, "O4"), "FAIL")
        code, out, _ = self.run_(scenario={"o4_exit": 1}); self.assertEqual(self.status(out, "O4"), "FAIL")
    def test_relevant_finding_blocks_until_accepted(self):
        sc = {"extra_bindings": [["darts-scorer-c9db4", {"role": "roles/editor", "members": ["group:team@example.com"]}]]}
        code, out, log = self.run_(scenario=sc); self.assertEqual(code, 1)
        self.assertEqual(self.status(out, "O2"), "UNVERIFIED"); self.assertEqual(self.status(out, "O3"), "FAIL")
        self.assertNotIn("team@example.com", out + log)
        fid = re.search(r"--accept-binding (\w{12})", log).group(1)
        code, out, _ = self.run_(scenario=sc, env={"ACCEPT_BINDINGS": fid}); self.assertEqual(code, 0, out)
        self.assertEqual(self.run_(scenario=sc, env={"ACCEPT_BINDINGS": "not-an-id"})[0], 2)
    def test_o6_detects_only_the_drknss89_cli_login(self):
        g = lambda *a: subprocess.run(["git", "config", "--global"] + list(a), env=dict(os.environ, HOME=self.home), check=True)
        open(os.path.join(self.home, ".git-credentials"), "w").write("https://someone-else:x@github.com\nhttps://drknss89@gitlab.com\n")
        g("credential.https://example.com.helper", "store")
        code, out, _ = self.run_(); self.assertEqual(self.status(out, "O6"), "PASS", "unrelated credentials are left alone")
        g("--add", "credential.https://github.com.helper", ""); g("--add", "credential.https://github.com.helper", "!/usr/bin/gh auth git-credential")
        open(os.path.join(self.home, ".git-credentials"), "a").write("https://drknss89:" + "q" * 10 + "@github.com\n")
        code, out, log = self.run_(env={"FAKE_GH_LOGGED_IN": "1"}); self.assertEqual(code, 1); self.assertEqual(self.status(out, "O6"), "FAIL")
        for what in ("gh still logged in", "helper still configured", "git-credentials"): self.assertIn(what, out)
        self.assertNotIn("q" * 10, out + log); self.assertNotIn("gho_*", out + log)

if __name__ == "__main__":
    unittest.main(verbosity=1)
