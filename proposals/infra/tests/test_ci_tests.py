"""Revision 23 (owner decision N2 = option C): credential-free emulator CI. Static workflow checks, targets, isolation
check, evidence sanitizer, dependency helpers. No network, no GitHub."""
import contextlib, io, json, os, re, shutil, subprocess, sys, tempfile, unittest
from unittest import mock
import yaml
HERE = os.path.dirname(os.path.abspath(__file__)); CI = os.path.join(HERE, "..", "ci"); WF = os.path.join(HERE, "..", "workflows", "ci-tests")
sys.path.insert(0, CI); sys.path.insert(0, os.path.join(HERE, "..", "inspect"))
import ci_isolation_check as IC, evidence_sanitize as ES, ci_targets as CT, emulator_runner as ER, lockfile_review as LR

FILES = ("emulator-deps-prepare.yml", "emulator-tests.yml")
GATE = ("${{ github.repository_id == 1447799420 && github.ref == 'refs/heads/main' && github.event_name == 'workflow_dispatch' "
        "&& github.triggering_actor == 'drknss89' && vars.DARTS_EMULATOR_CI == 'enabled' }}")
AS_TEST = "sudo -u darts-test env -i HOME=/home/darts-test"
PINS = {"actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1", "actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9"}
def load(n): return yaml.safe_load(open(os.path.join(WF, n)))
def text(n): return "\n".join(l for l in open(os.path.join(WF, n)).read().splitlines() if not l.lstrip().startswith("#"))
def quiet(f, *a):
    o = io.StringIO()
    with contextlib.redirect_stdout(o): r = f(*a)
    return r, o.getvalue()

class Workflows(unittest.TestCase):
    def test_triggers_permissions_no_credentials(self):
        for n in FILES:
            w, t = load(n), text(n)
            self.assertEqual(w[True], {"workflow_dispatch": {}}, n + ": manual dispatch only, no inputs")
            self.assertEqual(w["permissions"], {})
            (j,) = w["jobs"].values()
            self.assertEqual(j["permissions"], {"contents": "read"}, n)
            self.assertEqual(j["if"], GATE, n)
            self.assertNotIn("environment", j); self.assertEqual(j["runs-on"], "ubuntu-24.04")
            for bad in ("id-token", "secrets.", "google-github-actions", "pull_request", "self-hosted", "GITHUB_TOKEN", "github.token", "inputs."):
                self.assertNotIn(bad, t, "%s: %s" % (n, bad))
            self.assertEqual(set(re.findall(r"vars\.(\w+)", t)), {"DARTS_EMULATOR_CI"})
            self.assertEqual(w["concurrency"], {"group": "darts-emulator-ci", "cancel-in-progress": False})
    def test_actions_pinned_and_checkouts_not_persisted(self):
        for n in FILES:
            (j,) = load(n)["jobs"].values()
            for s in j["steps"]:
                if "uses" in s:
                    self.assertIn(s["uses"], PINS, n)
                    if "checkout" in s["uses"]:
                        self.assertIs(s["with"]["persist-credentials"], False); self.assertNotIn("token", s["with"]); self.assertNotIn("repository", s["with"])
    def _steps(self, n):
        (j,) = load(n)["jobs"].values(); return j["steps"]
    def test_order_isolation_before_third_party_code(self):
        tp = re.compile(r"(^|\s)(npm|npx|node|pip|playwright|emulator_runner\.py)\b")
        for n in FILES:
            st = self._steps(n); names = [s["name"] for s in st]
            sb = names.index("Sandbox (root, trusted, before any third-party code)"); iso = names.index("Demonstrate credential isolation (fail closed)")
            self.assertLess(sb, iso)
            for i, s in enumerate(st):
                r = s.get("run", "")
                if tp.search(r):
                    self.assertGreater(i, iso, "%s: third-party step before the isolation proof: %s" % (n, s["name"]))
                    self.assertIn(AS_TEST, r, "%s: third-party code must run as darts-test with an empty environment" % n)
                    self.assertEqual(r.count("emulator_runner.py"), 1); self.assertNotIn("sudo npm", r); self.assertNotIn("sudo pip", r)
            self.assertIn(AS_TEST, st[iso]["run"]); self.assertIn("ci_isolation_check.py", st[iso]["run"])
            for d in ('--deny "$HOME"', '--deny "$GITHUB_WORKSPACE"', '--deny "$RUNNER_TEMP"', '--deny "$GITHUB_EVENT_PATH"'): self.assertIn(d, st[iso]["run"])
    def test_runtime_token_steps_only_after_all_sandbox_processes_are_killed(self):
        for n in FILES:
            st = self._steps(n); names = [s["name"] for s in st]
            k = [i for i, s in enumerate(st) if s.get("id") == "kill"][0]
            self.assertEqual(st[k]["if"], "${{ always() }}"); self.assertIn("pkill -KILL -u darts-test", st[k]["run"]); self.assertIn("pgrep -u darts-test", st[k]["run"])
            up = [i for i, s in enumerate(st) if "upload-artifact" in s.get("uses", "")]
            self.assertEqual(len(up), 1); self.assertGreater(up[0], k)
            self.assertIn("steps.kill.outcome == 'success'", st[up[0]]["if"])
            w = st[up[0]]["with"]; self.assertEqual(w["retention-days"], 14); self.assertEqual(w["if-no-files-found"], "error")
            self.assertEqual(w["path"], "${{ runner.temp }}/evidence")
            ev = [s for s in st if s.get("id") == "ev"][0]; self.assertIn("evidence_sanitize.py", ev["run"])
            self.assertIn("sudo -u darts-test env -i PATH=/usr/bin:/bin tar -C /home/darts-test/w -cf -", ev["run"]); self.assertNotIn("sudo cp", ev["run"])
            for s in st[k + 1:]:
                r = s.get("run", "").replace("sudo -u darts-test env -i PATH=/usr/bin:/bin tar -C /home/darts-test/w -cf -", "")
                self.assertNotIn("darts-test env", r, "after the kill step only the trusted tar runs as darts-test")
                self.assertNotRegex(r, r"(^|\s)(npm|npx|node|pip|emulator_runner)", "no third-party code after the kill step")

class Targets(unittest.TestCase):
    def tree(self, t, locks=True):
        d = tempfile.mkdtemp(); os.makedirs(os.path.join(d, ".github", "ci-tests", "r0"))
        json.dump(t, open(os.path.join(d, ".github", "ci-tests", "targets.json"), "w"))
        if locks:
            open(os.path.join(d, ".github", "ci-tests", "r0", "package-lock.json"), "w").close(); open(os.path.join(d, ".github", "ci-tests", "requirements.txt"), "w").close()
        return d
    def test_proposed_file(self):
        t = json.load(open(os.path.join(HERE, "..", "ci-tests", "targets.json")))
        d = self.tree(t, locks=False)
        self.assertEqual(CT.targets("prepare", d), {"r0": ER_R0, "i4": t["i4_base_sha"], "playwright": t["playwright"]})
        with self.assertRaises(SystemExit): CT.targets("tests", d)          # no i4_test_sha, no reviewed locks yet
    def test_tests_mode(self):
        t = json.load(open(os.path.join(HERE, "..", "ci-tests", "targets.json"))); t["i4_test_sha"] = "a" * 40
        self.assertEqual(CT.targets("tests", self.tree(t))["i4"], "a" * 40)
        with self.assertRaises(SystemExit): CT.targets("tests", self.tree(t, locks=False))
        for mut in ({"extra": 1}, {"r0_sha": "e034d14"}, {"playwright": "^1.59.0"}, {"i4_test_sha": "main"}):
            t2 = dict(t, **mut)
            with self.assertRaises(SystemExit, msg=str(mut)): CT.targets("tests", self.tree(t2))
ER_R0 = "e034d14d018d59546967451f1174e14528f357d8"

class Isolation(unittest.TestCase):
    def rows(self, f, *a):
        r = IC.R()
        with contextlib.redirect_stdout(io.StringIO()): f(r, *a)
        return [s for s, _ in r.rows]
    def test_env(self):
        self.assertEqual(self.rows(IC.check_env, {"HOME": "/h", "PATH": "/b", "LANG": "C", "JAVA_HOME": "/j"}), ["PASS"])
        for k in ("GITHUB_TOKEN", "ACTIONS_RUNTIME_TOKEN", "ACTIONS_ID_TOKEN_REQUEST_TOKEN", "RUNNER_TEMP", "GOOGLE_APPLICATION_CREDENTIALS", "X"):
            self.assertEqual(self.rows(IC.check_env, {"HOME": "/h", k: "v"}), ["FAIL"], k)
    def test_identity(self):
        self.assertEqual(self.rows(IC.check_identity, 1001, 1002, {"darts-test"}, 1), ["PASS", "PASS", "PASS"])
        self.assertIn("FAIL", self.rows(IC.check_identity, 1001, 0, {"darts-test"}, 1))
        self.assertIn("FAIL", self.rows(IC.check_identity, 1001, 1001, {"darts-test"}, 1))
        for g in ("docker", "sudo", "adm"): self.assertIn("FAIL", self.rows(IC.check_identity, 1001, 1002, {"darts-test", g}, 1))
        self.assertIn("FAIL", self.rows(IC.check_identity, 1001, 1002, {"darts-test"}, 0))
    def test_denied(self):
        d = tempfile.mkdtemp()
        self.assertEqual(self.rows(IC.check_denied, [d]), ["FAIL"])                      # readable
        with mock.patch("os.listdir", side_effect=PermissionError): self.assertEqual(self.rows(IC.check_denied, [d]), ["PASS"])
        with mock.patch("os.stat", side_effect=PermissionError): self.assertEqual(self.rows(IC.check_denied, [d]), ["PASS"])
        self.assertEqual(self.rows(IC.check_denied, [os.path.join(d, "missing")]), ["UNVERIFIED"])
        self.assertEqual(self.rows(IC.check_denied, []), ["UNVERIFIED"])
    def test_processes(self):
        d = tempfile.mkdtemp(); os.makedirs(os.path.join(d, "1")); open(os.path.join(d, "1", "environ"), "w").write("A=1")
        with mock.patch("os.stat", return_value=mock.Mock(st_uid=0)):
            self.assertEqual(self.rows(IC.check_processes, d, 1002), ["FAIL"])          # another user's environ readable
            os.chmod(os.path.join(d, "1", "environ"), 0)
            with mock.patch("builtins.open", side_effect=PermissionError):
                self.assertEqual(self.rows(IC.check_processes, d, 1002), ["PASS"])
        self.assertEqual(self.rows(IC.check_processes, tempfile.mkdtemp(), 1002), ["UNVERIFIED"])
    def test_cred_files_and_trees(self):
        h = tempfile.mkdtemp(); self.assertEqual(self.rows(IC.check_cred_files, h), ["PASS"])
        open(os.path.join(h, ".npmrc"), "w").close(); self.assertEqual(self.rows(IC.check_cred_files, h), ["FAIL"])
        t = tempfile.mkdtemp(); os.makedirs(os.path.join(t, "a", ".git"))
        cfg = os.path.join(t, "a", ".git", "config")
        open(cfg, "w").write('[remote "origin"]\n\turl = https://github.com/drknss89/darts-scorer\n'); self.assertEqual(self.rows(IC.check_trees, [t]), ["PASS"])
        for bad in ('[http "https://github.com/"]\n\textraheader = AUTHORIZATION: basic x\n', "[credential]\n\thelper = store\n",
                    '[remote "origin"]\n\turl = https://x-access-token:abc@github.com/drknss89/darts-scorer\n'):
            open(cfg, "w").write(bad); self.assertEqual(self.rows(IC.check_trees, [t]), ["FAIL"], bad)
        self.assertEqual(self.rows(IC.check_trees, [tempfile.mkdtemp()]), ["UNVERIFIED"])
    def test_network(self):
        self.assertEqual(self.rows(IC.check_sinkhole, lambda h: {"0.0.0.0", "::"}), ["PASS"])
        self.assertEqual(self.rows(IC.check_sinkhole, lambda h: {"142.250.1.1"}), ["FAIL"])
        def refused(ip, port): raise ConnectionRefusedError()
        self.assertEqual(self.rows(IC.check_metadata, refused), ["PASS", "PASS"])
        self.assertEqual(self.rows(IC.check_metadata, lambda ip, port: None), ["FAIL", "FAIL"])
    def test_sandbox_script(self):
        s = open(os.path.join(CI, "ci_sandbox.sh")).read()
        self.assertEqual(subprocess.run(["bash", "-n", os.path.join(CI, "ci_sandbox.sh")]).returncode, 0)
        self.assertNotIn("rm -", s); self.assertIn("set -euo pipefail", s); self.assertIn("useradd", s); self.assertIn('chmod 0750 "$RH"', s)
        for h in IC.SINKHOLED: self.assertIn(h, s, h)
        for ip, _ in IC.METADATA: self.assertIn(ip, s)

class Sanitizer(unittest.TestCase):
    def run_it(self, files):
        src = tempfile.mkdtemp(); out = os.path.join(tempfile.mkdtemp(), "ev")
        for n, c in files.items():
            os.makedirs(os.path.dirname(os.path.join(src, n)) or src, exist_ok=True); open(os.path.join(src, n), "w").write(c)
        rc, _ = quiet(ES.main, [src, out]); return rc, out
    def test_soft(self):
        rc, out = self.run_it({"a.log": "user bob@gmail.com key AIza" + "x" * 35 + " ok a@example.com\n"})
        self.assertEqual(rc, 0); t = open(os.path.join(out, "a.log")).read()
        self.assertNotIn("bob@gmail.com", t); self.assertIn("a@example.com", t); self.assertIn("[REDACTED:api-key]", t)
    def test_hard_fails(self):
        for tok in ("ghs_" + "a" * 36, "github_pat_" + "b" * 50, "ya29." + "c" * 30, "-----BEGIN PRIVATE KEY-----",
                    "eyJhbGciOiJSUzI1NiJ9.eyJzdWIiOiJ4eHh4eHgifQ.c2lnbmF0dXJlLXZhbHVl"):
            rc, out = self.run_it({"x/b.log": "leak " + tok + "\n"})
            self.assertEqual(rc, 1, tok); self.assertNotIn(tok, open(os.path.join(out, "x", "b.log")).read())
    def test_verbatim(self):
        lock = json.dumps({"lockfileVersion": 3, "author": "someone@gmail.com"})
        rc, out = self.run_it({"r0-package-lock.json": lock, "requirements.txt": "a==1 --hash=sha256:" + "0" * 64 + "\n"})
        self.assertEqual(rc, 0); self.assertEqual(open(os.path.join(out, "r0-package-lock.json")).read(), lock)
        rc, out = self.run_it({"r0-package-lock.json": lock + "ghp_" + "z" * 36})
        self.assertEqual(rc, 1); self.assertFalse(os.path.exists(os.path.join(out, "r0-package-lock.json")))
    def test_skips(self):
        src = tempfile.mkdtemp(); open(os.path.join(src, "a.log"), "w").write("x"); os.symlink("/etc/passwd", os.path.join(src, "p.log"))
        os.makedirs(os.path.join(src, ".wheels-not-for-upload")); open(os.path.join(src, ".wheels-not-for-upload", "w.txt"), "w").write("x")
        open(os.path.join(src, "shot.png"), "w").write("x")
        out = os.path.join(tempfile.mkdtemp(), "ev"); rc, _ = quiet(ES.main, [src, out])
        self.assertEqual(rc, 0); self.assertEqual(sorted(os.listdir(out)), ["a.log"])
        self.assertEqual(quiet(ES.main, [src, out])[0], 2, "existing output refused")
        self.assertEqual(quiet(ES.main, [tempfile.mkdtemp(), os.path.join(tempfile.mkdtemp(), "e")])[0], 2, "no evidence = not verified")

class Dependencies(unittest.TestCase):
    def test_pins_agree(self):
        self.assertEqual(ER.R0_PINNED, LR.R0_PINNED); self.assertEqual(ER.RT_PINNED, LR.PINNED)
        self.assertEqual(ER.NPM_CI[:3], ["npm", "ci", "--ignore-scripts"])
    def test_requirements_from_wheels(self):
        d = tempfile.mkdtemp()
        for n in ("playwright-1.59.0-py3-none-manylinux1_x86_64.whl", "greenlet-3.2.4-cp312-cp312-manylinux_2_24_x86_64.manylinux_2_28_x86_64.whl",
                  "typing_extensions-4.15.0-py3-none-any.whl"):
            open(os.path.join(d, n), "wb").write(n.encode())
        req = ER.requirements_from_wheels(d)
        self.assertEqual([l.split(" ")[0] for l in req], ["greenlet==3.2.4", "playwright==1.59.0", "typing-extensions==4.15.0"])
        self.assertEqual(ER.check_requirements("\n".join(req), "1.59.0"), [])
        open(os.path.join(d, "pyee-13.0.0.tar.gz"), "wb").write(b"x")
        with self.assertRaises(ER.Stop): ER.requirements_from_wheels(d)
    def test_check_requirements_negative(self):
        h = " --hash=sha256:" + "a" * 64
        for bad in ("playwright==1.59.0", "playwright>=1.59.0" + h, "playwright==1.58.0" + h, "playwright==1.59.0" + h + "\nplaywright==1.59.0" + h,
                    "playwright==1.59.0 --hash=sha256:" + "a" * 63, "playwright==1.59.0" + h + " --hash=sha256:" + "b" * 64, "x==1" + h):
            self.assertTrue(ER.check_requirements(bad, "1.59.0"), bad)

if __name__ == "__main__":
    unittest.main()
