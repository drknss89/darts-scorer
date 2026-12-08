"""Revision 22: fail-closed owner runner (no network, no npm, no real repository)."""
import contextlib, io, os, stat, sys, tempfile, time, unittest
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "inspect"))
import owner_r22 as O

def mkwork(home, prefix="darts-r22."):
    """Like `mktemp -d "$HOME/darts-r22.XXXXXX"` (letters and digits only; tempfile may use '_')."""
    import secrets
    p = os.path.join(home, prefix + secrets.token_hex(6)); os.mkdir(p, 0o700); return p

def quiet(f, *a, **k):
    o = io.StringIO()
    with contextlib.redirect_stdout(o): r = f(*a, **k)
    return r, o.getvalue()

class Verdicts(unittest.TestCase):
    OK = "TAP version 13\nok 1 - a\n# tests 2\n# suites 1\n# pass 2\n# fail 0\n# cancelled 0\n# skipped 0\n# todo 0\n"
    def test_node_pass(self): self.assertEqual(O.judge_node(0, self.OK, None), [])
    def test_node_failures_never_pass(self):
        cases = {"exit 1": (1, self.OK, None), "not ok": (0, self.OK + "not ok 3 - x\n", None),
                 "fail 1": (0, self.OK.replace("# fail 0", "# fail 1"), None), "no summary": (0, "ok 1\n", None),
                 "pass 0": (0, self.OK.replace("# pass 2", "# pass 0"), None), "no fail line": (0, self.OK.replace("# fail 0\n", ""), None),
                 "stopped": (0, self.OK, "not ok 1"), "cancelled": (0, self.OK.replace("# cancelled 0", "# cancelled 1"), None),
                 "killed": (-15, self.OK, None), "two summaries": (0, self.OK + "# pass 3\n", None)}
        for why, args in cases.items(): self.assertTrue(O.judge_node(*args), why)
    def test_totals(self):
        self.assertEqual(O.judge_totals(0, "x PASS a\nTOTAL 5/5 PASS\n", None, 1), [])
        self.assertEqual(O.judge_totals(0, "TOTAL 5/5 PASS\nTOTAL 2/2 PASS\nTOTAL 9/9 PASS\n", None, 3), [])
        bad = {"exit": (1, "TOTAL 5/5 PASS\n", None, 1), "partial": (0, "TOTAL 4/5 PASS\n", None, 1), "missing": (0, "", None, 1),
               "too few": (0, "TOTAL 5/5 PASS\n", None, 3), "zero": (0, "TOTAL 0/0 PASS\n", None, 1),
               "fail line": (0, "G FAIL x\nTOTAL 5/5 PASS\n", None, 1), "stopped": (0, "TOTAL 5/5 PASS\n", "FAIL x", 1),
               "audit exit": (2, "screens: 3\n", None, None), "audit traceback": (0, "Traceback (most recent call last)\n", None, None)}
        for why, args in bad.items(): self.assertTrue(O.judge_totals(*args), why)
        self.assertEqual(O.judge_totals(0, "branch screens: 40\n", None, None), [])
    def test_fail_regex(self):
        for l in ("not ok 4 - S3", "FAIL F2: x", "B FAIL join", "Traceback (most recent call last):"): self.assertTrue(O.FAIL_RE.search(l), l)
        for l in ("ok 4 - S3", "PASS F2", "B PASS FAILS later? no", "TOTAL 3/3 PASS", "# fail 0"): self.assertFalse(O.FAIL_RE.search(l), l)
    def test_java(self):
        self.assertEqual(O.java_major('openjdk version "21.0.5" 2024-10-15'), 21)
        self.assertEqual(O.java_major('openjdk version "17.0.2"'), 17)
        self.assertEqual(O.java_major('java version "1.8.0_392"'), 8)
        self.assertIsNone(O.java_major("bash: java: command not found"))

class Stream(unittest.TestCase):
    def test_stops_at_first_failure_and_kills_the_group(self):
        d = tempfile.mkdtemp(); log = os.path.join(d, "t.log"); flag = os.path.join(d, "child-alive")
        child = "import time; time.sleep(3); open(%r, 'w').write('x')" % flag
        prog = ("import subprocess,sys,time\n"
                "subprocess.Popen([sys.executable, '-c', %r])\n"
                "print('ok 1 - a',flush=True); print('not ok 2 - b',flush=True); print('ok 3 - c',flush=True)\n"
                "time.sleep(60)\n") % child
        t = time.time()
        (rc, first), out = quiet(O.stream, [sys.executable, "-c", prog], d, log, grace=2)
        self.assertLess(time.time() - t, 20); self.assertEqual(first, "not ok 2 - b"); self.assertNotEqual(rc, 0)
        self.assertIn("STOPPED at the first failed test", out)
        self.assertIn("not ok 2 - b", open(log).read())
        time.sleep(4); self.assertFalse(os.path.exists(flag), "the whole process group must be stopped")
        self.assertTrue(O.judge_node(rc, open(log).read(), first))
    def test_exit_code_is_the_commands(self):
        d = tempfile.mkdtemp(); log = os.path.join(d, "t.log")
        (rc, first), _ = quiet(O.stream, [sys.executable, "-c", "print('# pass 1');print('# fail 0');raise SystemExit(3)"], d, log)
        self.assertEqual(rc, 3); self.assertIsNone(first); self.assertIn("exit 3", O.judge_node(rc, open(log).read(), first))
    def test_missing_program(self):
        with self.assertRaises(O.Stop) as c: O.stream(["definitely-not-a-program-xyz"], None, os.path.join(tempfile.mkdtemp(), "l"))
        self.assertEqual(c.exception.code, O.EXIT_ERR)

class Work(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp(); self.old = os.environ.get("HOME"); os.environ["HOME"] = self.home
    def tearDown(self):
        if self.old is None: os.environ.pop("HOME")
        else: os.environ["HOME"] = self.old
    def test_good(self):
        w = mkwork(self.home)
        self.assertEqual(O.check_work(w), os.path.realpath(w)); self.assertTrue(os.path.isdir(os.path.join(w, "logs")))
    def test_bad(self):
        cases = []
        cases.append(None); cases.append(mkwork(self.home, "other."))
        cases.append(mkwork(tempfile.mkdtemp()))                                  # not directly under $HOME
        w = mkwork(self.home); os.chmod(w, 0o755); cases.append(w)
        t = mkwork(self.home); l = os.path.join(self.home, "darts-r22.link12"); os.symlink(t, l); cases.append(l)
        f = os.path.join(self.home, "darts-r22.file12"); open(f, "w").close(); cases.append(f)
        for c in cases:
            with self.assertRaises(O.Stop, msg=str(c)) as e: O.check_work(c)
            self.assertEqual(e.exception.code, O.EXIT_ERR)
    def test_never_reuses(self):
        w = O.check_work(mkwork(self.home)); os.mkdir(os.path.join(w, "r0"))
        with self.assertRaises(O.Stop): O.new_dir(w, "r0")
        self.assertEqual(O.new_dir(w, "i4"), os.path.join(w, "i4"))
    def test_no_deletion_anywhere(self):
        src = open(os.path.join(HERE, "..", "inspect", "owner_r22.py")).read()
        for bad in ("rmtree", "os.remove", "os.unlink", "rm -rf", "os.rmdir", "shell=True", "| tail", "| grep"):
            self.assertNotIn(bad, src.split('"""', 2)[2], bad)

class Steps(unittest.TestCase):
    def test_pages(self):
        ok = {O.SITE + ".github/CODEOWNERS": 404, O.SITE + ".github/": 404, O.SITE + "index.html": 200}
        _, out = quiet(O.step_pages, None, get=ok.get); self.assertIn("PASS", out)
        bad = dict(ok); bad[O.SITE + ".github/CODEOWNERS"] = 200
        with self.assertRaises(O.Stop) as c: quiet(O.step_pages, None, get=bad.get)
        self.assertEqual(c.exception.code, O.EXIT_FAIL)
        none = dict(ok); none[O.SITE + "index.html"] = None
        with self.assertRaises(O.Stop) as c: quiet(O.step_pages, None, get=none.get)
        self.assertEqual(c.exception.code, O.EXIT_ERR)
    def test_main_exit_codes(self):
        rc, out = quiet(O.main, ["keycounts"]); self.assertEqual(rc, 2); self.assertIn("NOT VERIFIED", out)
        class A: work = None; upload_commit = "abc"
        with self.assertRaises(O.Stop): O.step_p3(A)
    def test_pinned_constants(self):
        import re
        self.assertRegex(O.R0_SHA, r"^[0-9a-f]{40}$"); self.assertRegex(O.I4_SHA, r"^[0-9a-f]{40}$")
        sys.path.insert(0, os.path.join(HERE, "..", "inspect")); import lockfile_review as LR
        self.assertEqual(O.PINNED, LR.PINNED)
        self.assertEqual([s for s, _ in O.SUITES], ["compat", "phase2", "phase3", "phase4", "phase4b", "phase5", "phase6", "audits"])

if __name__ == "__main__":
    unittest.main()
