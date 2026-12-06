"""Runs selected `run:` steps of the proposed workflows locally in bash (no GitHub, no credentials), to test the
build hand-over integrity checks, and statically checks every workflow for pinning, permissions and triggers."""
import os, re, shutil, subprocess, tempfile, unittest, yaml
HERE = os.path.dirname(os.path.abspath(__file__)); WF = os.path.join(HERE, "..", "workflows")
def load(p): return yaml.safe_load(open(os.path.join(WF, p)))
def step(wf, job, name):
    for s in wf["jobs"][job]["steps"]:
        if s.get("name", "").startswith(name): return s["run"]
    raise KeyError(name)

class Handover(unittest.TestCase):
    def setUp(self):
        src = "/tmp/stgt"
        if not os.path.isdir(os.path.join(src, "dist")): self.skipTest("staging build not present")
        self.w = tempfile.mkdtemp(); shutil.copytree(os.path.join(src, "dist"), os.path.join(self.w, "dist"))
        shutil.copy(os.path.join(WF, "caller", "firebase.stg.json"), self.w)
        out = os.path.join(self.w, "out.txt")
        r = subprocess.run(["bash", "-c", step(load("caller/stg-hosting.yml"), "build", "File manifest")], cwd=self.w,
                           env=dict(os.environ, GITHUB_OUTPUT=out), capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr); self.sha = open(out).read().split("=")[1].strip()
        os.makedirs(os.path.join(self.w, "x", "build", "stg-site"))
        for n in ("dist", "dist-manifest.txt", "dist-config.json"): shutil.move(os.path.join(self.w, n), os.path.join(self.w, "x", "build", "stg-site", n))
    def check(self, want=None):
        return subprocess.run(["bash", "-c", step(load("main/trusted-stg-hosting.yml"), "deploy", "Check manifest")], cwd=os.path.join(self.w, "x"),
                              env=dict(os.environ, WANT=want or self.sha), capture_output=True, text=True)
    def test_good(self):
        r = self.check(); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(os.path.isfile(os.path.join(self.w, "x", "site", "index.html")))
    def test_tampered_file(self):
        with open(os.path.join(self.w, "x", "build", "stg-site", "dist", "sw.js"), "a") as f: f.write("//x")
        r = self.check(); self.assertNotEqual(r.returncode, 0); self.assertIn("file hash mismatch", r.stdout)
    def test_extra_file(self):
        with open(os.path.join(self.w, "x", "build", "stg-site", "dist", "evil.js"), "w") as f: f.write("x")
        r = self.check(); self.assertNotEqual(r.returncode, 0)
    def test_manifest_hash_mismatch(self):
        r = self.check(want="0" * 64); self.assertNotEqual(r.returncode, 0); self.assertIn("manifest hash mismatch", r.stdout)
    def test_config_swapped(self):
        p = os.path.join(self.w, "x", "build", "stg-site", "dist-config.json"); s = open(p).read().replace("darts-scorer-staging", "darts-scorer-c9db4")
        open(p, "w").write(s); r = self.check(); self.assertNotEqual(r.returncode, 0)

class Static(unittest.TestCase):
    def test_all_workflows(self):
        for root, _, names in os.walk(WF):
            for n in names:
                if not n.endswith(".yml"): continue
                p = os.path.join(root, n); wf = yaml.safe_load(open(p)); txt = open(p).read()
                self.assertEqual(wf.get("permissions"), {}, n + ": top-level permissions must be {}")
                for u in re.findall(r"uses:\s*(\S+)", txt):
                    self.assertTrue(re.search(r"@[0-9a-f]{40}$", u) or re.fullmatch(r"drknss89/darts-scorer/\.github/workflows/trusted-[\w-]+\.yml@main", u), n + ": " + u)
                for j, job in wf["jobs"].items():
                    perms = job.get("permissions", {})
                    if perms.get("id-token") == "write":
                        self.assertTrue("environment" in job or "uses" in job, "%s/%s: credentials only in an environment-gated or trusted job" % (n, j))
                    if "steps" in job and perms.get("id-token") == "write":
                        names = [s.get("name", "") for s in job["steps"]]
                        auth = next(i for i, s in enumerate(job["steps"]) if "google-github-actions/auth" in s.get("uses", ""))
                        oidc = next(i for i, s in enumerate(job["steps"]) if "check_oidc.py" in s.get("run", ""))
                        self.assertLess(oidc, auth, n + ": claims checked before authentication")
                        self.assertFalse([s for s in job["steps"][auth:] if "npm " in s.get("run", "")], n + ": no npm after authentication")
                        a = job["steps"][auth]["with"]
                        self.assertFalse(a.get("create_credentials_file"), n + ": no credentials file")
                        self.assertEqual(a.get("access_token_lifetime"), "300s")
                on = wf.get(True) or wf.get("on")
                self.assertNotIn("pull_request_target", on); self.assertNotIn("pull_request", on)

if __name__ == "__main__":
    unittest.main(verbosity=1)
