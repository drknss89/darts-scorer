"""Revision 22: verifier environment check (fake gh, no network)."""
import contextlib, io, json, os, re, sys, unittest
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "inspect")); sys.path.insert(0, os.path.join(HERE, ".."))
import verifier_envs as VE

def good_env(n): return {"name": n, "can_admins_bypass": True, "deployment_branch_policy": {"protected_branches": False, "custom_branch_policies": True},
                         "protection_rules": [{"id": 1, "type": "branch_policy"}]}
class Fake:
    def __init__(self):
        self.envs = {n: good_env(n) for n in VE.ENVS}; self.pol = {n: [{"name": "main", "type": "branch"}] for n in VE.ENVS}
        self.sec = {n: [] for n in VE.ENVS}; self.var = {n: [] for n in VE.ENVS}; self.repovars = [{"name": "OTHER", "value": "x"}]
        self.fail = {}; self.calls = []; self.repo = {"id": 1447799420, "permissions": {"admin": True}}
    def __call__(self, path):
        self.calls.append(path)
        for k, v in self.fail.items():
            if k in path: return v
        base = path.partition("?")[0]; J = lambda o: (0, json.dumps(o), "")
        if base == "repos/drknss89/darts-scorer": return J(self.repo)
        m = re.fullmatch(r"repos/drknss89/darts-scorer/environments/([^/]+)(/.*)?", base)
        if m:
            n, rest = m.group(1), m.group(2) or ""
            if n not in self.envs: return (1, "", "gh: Not Found (HTTP 404)")
            if rest == "": return J(self.envs[n])
            if rest == "/deployment-branch-policies": return J({"total_count": len(self.pol[n]), "branch_policies": self.pol[n]})
            if rest == "/secrets": return J({"total_count": len(self.sec[n]), "secrets": self.sec[n]})
            if rest == "/variables": return J({"total_count": len(self.var[n]), "variables": self.var[n]})
        if base == "repos/drknss89/darts-scorer/actions/variables": return J({"total_count": len(self.repovars), "variables": self.repovars})
        return (1, "", "unexpected (HTTP 500)")

def go(f, *a):
    o = io.StringIO()
    with contextlib.redirect_stdout(o): rc = VE.main(list(a), runner=f)
    return rc, o.getvalue()

class Verifier(unittest.TestCase):
    def test_pass(self):
        f = Fake(); rc, out = go(f); self.assertEqual(rc, 0, out); self.assertIn("RESULT: PASS", out)
        self.assertEqual(out.count("PASS       sec-verify"), 5); self.assertEqual(out.count("PASS       stg-verify"), 5)
        self.assertFalse([c for c in f.calls if not re.fullmatch(r"[A-Za-z0-9_./?=&%-]+", c)])
    def test_fail_cases(self):
        muts = {"missing": lambda f: f.envs.pop("stg-verify"),
                "case": lambda f: f.envs["sec-verify"].update(name="sec-Verify"),
                "all branches": lambda f: f.envs["sec-verify"].update(deployment_branch_policy=None),
                "protected mode": lambda f: f.envs["sec-verify"].update(deployment_branch_policy={"protected_branches": True, "custom_branch_policies": False}),
                "other branch": lambda f: f.pol.__setitem__("sec-verify", [{"name": "staging/live", "type": "branch"}]),
                "two branches": lambda f: f.pol["sec-verify"].append({"name": "dev", "type": "branch"}),
                "wildcard": lambda f: f.pol.__setitem__("sec-verify", [{"name": "*", "type": "branch"}]),
                "tag": lambda f: f.pol.__setitem__("sec-verify", [{"name": "main", "type": "tag"}]),
                "reviewer": lambda f: f.envs["stg-verify"]["protection_rules"].append({"type": "required_reviewers", "reviewers": [{}]}),
                "wait timer": lambda f: f.envs["stg-verify"]["protection_rules"].append({"type": "wait_timer", "wait_timer": 5}),
                "env secret": lambda f: f.sec["stg-verify"].append({"name": "X"}),
                "env variable": lambda f: f.var["sec-verify"].append({"name": "X"}),
                "schedule var early": lambda f: f.repovars.append({"name": "DARTS_SCHEDULED_CHECKS", "value": "enabled"})}
        for why, m in muts.items():
            f = Fake(); m(f); rc, out = go(f); self.assertEqual(rc, 1, why + out); self.assertIn("RESULT: FAIL", out)
    def test_unverified(self):
        for k, v in (("/secrets", (1, "", "x (HTTP 403)")), ("/deployment-branch-policies", (1, "", "x (HTTP 502)")),
                     ("actions/variables", (0, "{not json", "")), ("environments/sec-verify", (1, "", "x (HTTP 403)"))):
            f = Fake(); f.fail[k] = v; rc, out = go(f); self.assertEqual(rc, 2, k + out); self.assertIn("RESULT: UNVERIFIED", out)
        f = Fake(); f.repo = {"id": 1}; self.assertEqual(go(f)[0], 2)
        f = Fake(); f.repo["permissions"] = {"admin": False}; self.assertEqual(go(f)[0], 2)
    def test_activated(self):
        f = Fake(); self.assertEqual(go(f, "--activated")[0], 1)
        f.repovars.append({"name": "DARTS_SCHEDULED_CHECKS", "value": "enabled"}); self.assertEqual(go(f, "--activated")[0], 0)
        f.repovars[-1]["value"] = "true"; self.assertEqual(go(f, "--activated")[0], 1)
    def test_no_identifiers_printed(self):
        f = Fake(); f.sec["stg-verify"].append({"name": "SECRETNAME"}); f.repovars.append({"name": "DARTS_SCHEDULED_CHECKS", "value": "enabled"})
        rc, out = go(f); self.assertNotIn("SECRETNAME", out); self.assertNotIn("enabled'", out.split("V5")[0])
    def test_args(self):
        self.assertEqual(go(Fake(), "--bogus")[0], 2); self.assertEqual(go(Fake(), "--help")[0], 0)

if __name__ == "__main__":
    unittest.main()
