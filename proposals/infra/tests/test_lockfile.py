"""Revision 21: lockfile review (D7)."""
import base64, contextlib, hashlib, io, json, os, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "inspect"))
import lockfile_review as LR
PKG = {"devDependencies": dict(LR.PINNED)}

def sri(seed): return "sha512-" + base64.b64encode(hashlib.sha512(seed.encode()).digest()).decode()
def tgz(name, ver): return "https://registry.npmjs.org/%s/-/%s-%s.tgz" % (name, name.split("/")[-1], ver)
def good():
    pk = {"": {"name": "x", "devDependencies": dict(LR.PINNED)}}
    for n, v in LR.PINNED.items(): pk["node_modules/" + n] = {"version": v, "resolved": tgz(n, v), "integrity": sri(n), "dev": True}
    pk["node_modules/firebase-tools/node_modules/re2"] = {"version": "1.0.0", "resolved": tgz("re2", "1.0.0"), "integrity": sri("re2"), "hasInstallScript": True}
    return {"name": "x", "lockfileVersion": 3, "packages": pk}

class Lockfile(unittest.TestCase):
    def test_good(self):
        p, i = LR.review(json.dumps(good()), PKG); self.assertEqual(p, []); self.assertIn("packages: 4 (bundled inside a parent tarball: 0)", i); self.assertIn("1 - re2", i[1])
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
    def test_sri_positive(self):
        for seed in ("a", "b", "firebase", ""):
            self.assertTrue(LR.sha512_sri_ok(sri(seed)), seed)
        self.assertTrue(LR.sha512_sri_ok("sha512-" + base64.b64encode(bytes(64)).decode()))
        self.assertTrue(LR.sha512_sri_ok("sha512-" + base64.b64encode(b"\xff" * 64).decode()))   # '+' and '/' alphabet
    def test_sri_negative(self):
        good = sri("x"); body = good[7:]
        bad = {"prefix only": "sha512-", "old prefix check would pass": "sha512-AAA=", "sha1": "sha1-" + base64.b64encode(hashlib.sha1(b"x").digest()).decode(),
               "sha384": "sha384-" + base64.b64encode(hashlib.sha384(b"x").digest()).decode(), "upper prefix": "SHA512-" + body,
               "32-byte digest": "sha512-" + base64.b64encode(bytes(32)).decode(), "65-byte digest": "sha512-" + base64.b64encode(bytes(65)).decode(),
               "63-byte digest": "sha512-" + base64.b64encode(bytes(63)).decode(),
               "missing padding": good.rstrip("="), "one pad": good[:-1], "extra pad": good + "=",
               "url-safe alphabet": "sha512-" + base64.urlsafe_b64encode(b"\xff" * 64).decode(),
               "invalid char": good[:20] + "*" + good[21:], "space inside": good[:20] + " " + good[21:],
               "leading space": " " + good, "trailing newline": good + "\n", "two hashes": good + " " + sri("y"),
               "option suffix": good + "?foo", "non-canonical pad bits": "sha512-" + body[:85] + chr(ord(body[85]) ^ 1) + "==",
               "not a string": None, "number": 512, "list": [good], "empty": ""}
        for why, v in bad.items():
            self.assertFalse(LR.sha512_sri_ok(v), why)
    def test_bad_integrity_fails_the_review(self):
        for v in ("sha512-AAA=", sri("x") + " " + sri("y"), "sha512-" + base64.b64encode(bytes(32)).decode()):
            L = good(); L["packages"]["node_modules/firebase"]["integrity"] = v
            p, _ = LR.review(json.dumps(L), PKG); self.assertTrue(any("integrity" in x for x in p), v)
    def test_bundled_entries(self):
        L = good(); L["packages"]["node_modules/firebase-tools/node_modules/b"] = {"version": "1.0.0", "inBundle": True}
        p, i = LR.review(json.dumps(L), PKG); self.assertEqual(p, []); self.assertIn("bundled inside a parent tarball: 1", i[0])
        L["packages"]["node_modules/firebase-tools/node_modules/b"]["resolved"] = "https://evil.example/b.tgz"
        p, _ = LR.review(json.dumps(L), PKG); self.assertTrue(p, "a bundled entry with its own resolved URL is checked normally")
        L = good(); L["packages"]["node_modules/c"] = {"version": "1.0.0", "inBundle": "yes"}
        p, _ = LR.review(json.dumps(L), PKG); self.assertTrue(p)
    def test_r0_pinned_set(self):
        pk = {"devDependencies": dict(LR.R0_PINNED)}
        L = good(); L["packages"][""]["devDependencies"] = dict(LR.R0_PINNED)
        L["packages"]["node_modules/axe-core"] = {"version": "4.11.0", "resolved": tgz("axe-core", "4.11.0"), "integrity": sri("axe")}
        self.assertEqual(LR.review(json.dumps(L), pk, LR.R0_PINNED)[0], [])
        self.assertTrue(LR.review(json.dumps(L), pk)[0], "default set is the rules-test set")
        self.assertTrue(LR.review(json.dumps(L), pk, {"axe-core": "^4.11.0"})[0], "ranges refused")
        self.assertTrue(LR.review(json.dumps(L), dict(pk, dependencies={"x": "1.0.0"}), LR.R0_PINNED)[0])
    def test_cli(self):
        d = tempfile.mkdtemp(); json.dump(good(), open(os.path.join(d, "package-lock.json"), "w")); json.dump(PKG, open(os.path.join(d, "package.json"), "w"))
        o = io.StringIO()
        with contextlib.redirect_stdout(o): code = LR.main([os.path.join(d, "package-lock.json")])
        self.assertEqual(code, 0, o.getvalue()); self.assertIn("RESULT: PASS", o.getvalue()); self.assertIn("sha256 ", o.getvalue())
        with contextlib.redirect_stdout(io.StringIO()): self.assertEqual(LR.main([os.path.join(d, "missing.json")]), 2)

if __name__ == "__main__":
    unittest.main()
