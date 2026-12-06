"""Local tests for github_inspect.py with a fake `gh api` (no network)."""
import contextlib, io, json, os, re, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
os.environ["DARTS_GH_SNAP_DIR"] = tempfile.mkdtemp()
import github_inspect as GI

class Fake:
    def __init__(self):
        self.calls = []; self.fail = {}
        self.d = {
          "repos/drknss89/darts-scorer": {"id": 1447799420, "full_name": "drknss89/darts-scorer", "permissions": {"admin": True}},
          "user": {"login": "drknss89"},
          "collaborators": [{"login": "u%d" % i, "role_name": "write"} for i in range(150)],
          "secrets": [{"name": "OTHER", "updated_at": "x"}],
          "envs": [{"name": "staging", "protection_rules": [], "deployment_branch_policy": None}],
          "envsecrets": {"staging": []},
          "installations": [{"id": 7, "app_slug": "claude", "repository_selection": "all", "permissions": {"contents": "write", "administration": "write"}}],
        }
    def page(self, items, q):
        p = int(q.get("page", 1)); n = int(q.get("per_page", 30)); return items[(p - 1) * n: p * n]
    def __call__(self, path):
        self.calls.append(path)
        for k, v in self.fail.items():
            if k in path: return v
        base, _, qs = path.partition("?"); q = dict(x.split("=") for x in qs.split("&") if x)
        J = lambda o: (0, json.dumps(o), "")
        if base in self.d and isinstance(self.d[base], dict): return J(self.d[base])
        if base.endswith("/collaborators"): return J(self.page(self.d["collaborators"], q))
        if base.endswith("/invitations"): return J([])
        if base.endswith("/rulesets"): return J([])
        if base.endswith("/branches"): return J([])
        if base.endswith("/environments"): ch = self.page(self.d["envs"], q); return J({"total_count": len(self.d["envs"]), "environments": ch})
        m = re.fullmatch(r"repos/drknss89/darts-scorer/environments/([^/]+)/secrets", base)
        if m: s = self.d["envsecrets"][m.group(1)]; return J({"total_count": len(s), "secrets": self.page(s, q)})
        if base.endswith("/actions/secrets"): return J({"total_count": len(self.d["secrets"]), "secrets": self.page(self.d["secrets"], q)})
        if base.endswith(("/dependabot/secrets", "/codespaces/secrets")): return J({"total_count": 0, "secrets": []})
        if base.endswith("/actions/variables"): return J({"total_count": 0, "variables": []})
        if base.endswith(("/keys", "/hooks")): return J([])
        if base.endswith("/actions/permissions"): return J({"enabled": True, "allowed_actions": "all"})
        if base.endswith("/actions/permissions/workflow"): return J({"default_workflow_permissions": "read", "can_approve_pull_request_reviews": False})
        if base.endswith("/pages"): return J({"source": {"branch": "main", "path": "/"}, "build_type": "legacy"})
        if base == "user/installations": return J({"total_count": len(self.d["installations"]), "installations": self.page(self.d["installations"], q)})
        return (1, "", "gh: Not Found (HTTP 404)")

def run(f):
    out = io.StringIO()
    with contextlib.redirect_stdout(out): code = GI.main(f, write=True)
    return code, out.getvalue()

class T(unittest.TestCase):
    def test_complete_and_paged(self):
        f = Fake(); code, out = run(f); self.assertEqual(code, 0, out)
        self.assertIn("collaborator u149", out); self.assertIn("page=2", "".join(f.calls))
        self.assertIn("ABSENT      secret name exists nowhere", out); self.assertIn("ADMINISTRATION=write", out)
    def test_only_get(self):
        f = Fake(); run(f)
        import inspect; src = inspect.getsource(GI.gh_runner); self.assertIn('"-X", "GET"', src)
    def test_staging_secret_present_in_environment(self):
        f = Fake(); f.d["envsecrets"]["staging"] = [{"name": GI.STAGING_SECRET, "updated_at": "2026-12-01"}]
        code, out = run(f); self.assertIn("PRESENT     secret name exists — environment staging secrets", out)
    def test_denied_secret_list_is_not_absence(self):
        f = Fake(); f.fail["environments/staging/secrets"] = (1, "", "gh: Resource not accessible (HTTP 403)")
        code, out = run(f); self.assertEqual(code, 2)
        self.assertIn("DENIED      environment staging secrets", out); self.assertNotIn("exists nowhere", out); self.assertIn("presence UNKNOWN", out)
    def test_failed_second_page_is_unverified(self):
        f = Fake(); f.fail["collaborators?affiliation=all&per_page=100&page=2"] = (1, "", "gh: Server Error (HTTP 502)")
        code, out = run(f); self.assertEqual(code, 2); self.assertIn("UNVERIFIED  collaborators", out); self.assertNotIn("collaborator u0", out)
    def test_malformed_and_incomplete(self):
        f = Fake(); f.fail["actions/secrets"] = (0, "{not json", "")
        code, out = run(f); self.assertEqual(code, 2); self.assertIn("UNVERIFIED  repository Actions secrets", out)
        f = Fake(); f.fail["user/installations"] = (0, json.dumps({"total_count": 5, "installations": [{"id": 1}]}), "")
        code, out = run(f); self.assertEqual(code, 2); self.assertIn("incomplete", out)
    def test_network_failure_unverified(self):
        f = Fake(); f.fail["/hooks"] = (1, "", "error connecting to api.github.com")
        code, out = run(f); self.assertEqual(code, 2); self.assertIn("UNVERIFIED  webhooks", out)
    def test_wrong_user_flagged(self):
        f = Fake(); f.d["user"] = {"login": "someone"}; f.d["repos/drknss89/darts-scorer"]["permissions"] = {"admin": False}
        code, out = run(f); self.assertEqual(code, 2); self.assertIn("run this as drknss89", out)
    def test_snapshot_private_and_no_token(self):
        f = Fake(); code, out = run(f)
        p = re.search(r"Snapshot \(private, do not post\): (\S+)", out).group(1)
        self.assertEqual(os.stat(p).st_mode & 0o077, 0); self.assertEqual(os.stat(os.path.dirname(p)).st_mode & 0o077, 0)
        self.assertFalse(any("auth token" in c for c in f.calls))

class Gate(unittest.TestCase):
    def ok(self, n="stg-rules"):
        return {"protection_rules": [{"type": "required_reviewers", "prevent_self_review": False,
                                      "reviewers": [{"type": "User", "reviewer": {"login": "drknss89", "id": 93632931}}]}],
                "can_admins_bypass": False, "deployment_branch_policy": {"protected_branches": False, "custom_branch_policies": True},
                "branch_policies": [GI.GATES[n]]}
    def test_good(self):
        for n in GI.GATES: self.assertEqual(GI.approval_gate_problems(n, self.ok(n)), [])
    def test_bypasses(self):
        import copy
        muts = [lambda e: e["protection_rules"][0]["reviewers"].append({"type": "User", "reviewer": {"login": "drknss89-claude", "id": 365659927}}),
                lambda e: e["protection_rules"][0]["reviewers"].__setitem__(0, {"type": "Team", "reviewer": {"id": 93632931}}),
                lambda e: e.__setitem__("protection_rules", []),
                lambda e: e.__setitem__("can_admins_bypass", True), lambda e: e.pop("can_admins_bypass"),
                lambda e: e.__setitem__("deployment_branch_policy", None),
                lambda e: e.__setitem__("branch_policies", ["staging/security-hardening-v1", "staging/*"]),
                lambda e: e.__setitem__("branch_policies", {"_state": "DENIED"})]
        for i, m in enumerate(muts):
            e = copy.deepcopy(self.ok()); m(e); self.assertTrue(GI.approval_gate_problems("stg-rules", e), i)
        self.assertTrue(GI.approval_gate_problems("stg-rules", None))

if __name__ == "__main__":
    unittest.main(verbosity=1)
