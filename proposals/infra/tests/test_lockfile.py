"""Revision 21: lockfile review (D7)."""
import contextlib, io, json, os, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "inspect"))
import lockfile_review as LR
PKG = {"devDependencies": dict(LR.PINNED)}

def tgz(name, ver): return "https://registry.npmjs.org/%s/-/%s-%s.tgz" % (name, name.split("/")[-1], ver)
def good():
    pk = {"": {"name": "x", "devDependencies": dict(LR.PINNED)}}
    for n, v in LR.PINNED.items(): pk["node_modules/" + n] = {"version": v, "resolved": tgz(n, v), "integrity": "sha512-AAA=", "dev": True}
    pk["node_modules/firebase-tools/node_modules/re2"] = {"version": "1.0.0", "resolved": tgz("re2", "1.0.0"), "integrity": "sha512-BBB=", "hasInstallScript": True}
    return {"name": "x", "lockfileVersion": 3, "packages": pk}

class Lockfile(unittest.TestCase):
    def test_good(self):
        p, i = LR.review(json.dumps(good()), PKG); self.assertEqual(p, []); self.assertIn("packages: 4", i); self.assertIn("1 - re2", i[1])
    def test_bad_cases(self):
        cases = {"lockfileVersion": lambda L: L.update(lockfileVersion=2),
                 "git": lambda L: L["packages"]["node_modules/firebase"].update(resolved="git+https://github.com/x/y.git#abc"),
                 "other registry": lambda L: L["packages"]["node_modules/firebase"].update(resolved="https://evil.example/firebase-12.19.0.tgz"),
                 "sha1": lambda L: L["packages"]["node_modules/firebase"].update(integrity="sha1-abc"),
                 "link": lambda L: L["packages"].update({"node_modules/zz": {"link": True, "resolved": "../zz"}}),
                 "version": lambda L: L["packages"]["node_modules/firebase-tools"].update(version="15.38.0"),
                 "root": lambda L: L["packages"][""]["devDependencies"].update(firebase="^12.19.0")}
        for why, mut in cases.items():
            L = good(); mut(L); p, _ = LR.review(json.dumps(L), PKG); self.assertTrue(p, why)
        p, _ = LR.review("{not json", PKG); self.assertEqual(p, ["lockfile is not JSON"])
        p, _ = LR.review(json.dumps(good()), {"devDependencies": {"firebase": "12.19.0"}}); self.assertTrue(p)
    def test_cli(self):
        d = tempfile.mkdtemp(); json.dump(good(), open(os.path.join(d, "package-lock.json"), "w")); json.dump(PKG, open(os.path.join(d, "package.json"), "w"))
        o = io.StringIO()
        with contextlib.redirect_stdout(o): code = LR.main([os.path.join(d, "package-lock.json")])
        self.assertEqual(code, 0, o.getvalue()); self.assertIn("RESULT: PASS", o.getvalue()); self.assertIn("sha256 ", o.getvalue())
        with contextlib.redirect_stdout(io.StringIO()): self.assertEqual(LR.main([os.path.join(d, "missing.json")]), 2)

if __name__ == "__main__":
    unittest.main()
