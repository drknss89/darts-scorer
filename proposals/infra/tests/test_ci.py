"""Local tests for the proposed CI tools (rules_deploy, hosting_deploy, stg_compat, verify_env, check_oidc,
env_isolation_check) against a 127.0.0.1 mock. No real GitHub, Google Cloud or Firebase is contacted."""
import base64, contextlib, copy, gzip, hashlib, io, json, os, re, subprocess, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__)); CI = os.path.join(HERE, "..", "ci")
sys.path[:0] = [CI, HERE, os.path.join(HERE, "..", "setup")]
from mockserver import Mock
import rules_deploy as RD, hosting_deploy as HD, stg_compat as SC, verify_env as VE, check_oidc as CO, darts_infra as DI, rules_attest as RA
os.environ["RULES_RETRY_DELAY"] = "0"

TOKEN = "ya29.SECRET-TOKEN-VALUE"
DENY = '{"rules": {".read": false, ".write": false}}'
FINAL = open(os.path.join(HERE, "fixtures", "final.json")).read() if os.path.exists(os.path.join(HERE, "fixtures", "final.json")) else \
        '{\n  "rules": {".read": false, ".write": false, "games": {"$c": {".read": "auth != null"}}}\n}\n'

def capture(fn, *a):
    out = io.StringIO()
    with contextlib.redirect_stdout(out): code = fn(*a)
    return code, out.getvalue()

# ====================================================================================================================
class Rules(unittest.TestCase):
    def setUp(self):
        self.m = Mock(); self.live = {"text": DENY}; self.deps = []; self.files = {}
        self.m.on("GET", r"/\.settings/rules\.json", lambda m, b, q: (200, self.live["text"].encode()))
        def put(m, b, q): self.live["text"] = b.decode(); return 200, {}
        self.m.on("PUT", r"/\.settings/rules\.json", put)
        def deps(m, b, q):
            page = int(q.get("page", ["1"])[0]); per = int(q.get("per_page", ["30"])[0])
            return 200, self.deps[(page - 1) * per: page * per]
        self.m.on("GET", r"/gh/repos/drknss89/darts-scorer/deployments", deps)
        self.m.on("GET", r"/gh/repos/drknss89/darts-scorer/deployments/(\d+)/statuses",
                  lambda m, b, q: (200, [{"state": next(d["_state"] for d in self.deps if d["id"] == int(m.group(1)))}]))
        def contents(m, b, q):
            k = (m.group(1), q["ref"][0])
            if k not in self.files: return 404, {}
            return 200, {"encoding": "base64", "content": base64.b64encode(self.files[k].encode()).decode()}
        self.m.on("GET", r"/gh/repos/drknss89/darts-scorer/contents/(.+)", contents)
        self.tmp = tempfile.mkdtemp(); os.makedirs(os.path.join(self.tmp, "rules"))
        with open(os.path.join(self.tmp, "rules", "database.rules.final.json"), "w") as f: f.write(FINAL)
        self.sha = hashlib.sha256(FINAL.encode()).hexdigest()
        self.env = {"RULES_TEST_BASE": self.m.base, "GITHUB_API_URL": self.m.base + "/gh", "ACCESS_TOKEN": TOKEN,
                    "GITHUB_TOKEN": "ghs_FAKE", "GITHUB_REPOSITORY": "drknss89/darts-scorer", "GITHUB_REF": "refs/heads/security-hardening-v1",
                    "GITHUB_SHA": "c" * 40, "GITHUB_RUN_ID": "1", "GITHUB_RUN_ATTEMPT": "1"}
        self.old = dict(os.environ); os.environ.update(self.env); os.environ.pop("GITHUB_STEP_SUMMARY", None)
    def tearDown(self): os.environ.clear(); os.environ.update(self.old); self.m.close()
    def rel(self, env="sec", sha=None):
        RD.API = os.environ["GITHUB_API_URL"]
        return capture(RD.main, ["release", "--env", env, "--target", "rules/database.rules.final.json", "--caller-dir", self.tmp, "--tested-sha256", sha or self.sha])
    def puts(self): return self.m.calls("PUT")

    def test_baseline_release_and_verify(self):
        code, out = self.rel(); self.assertEqual(code, 0, out)
        self.assertEqual(RD.canonical(self.live["text"]), RD.canonical(FINAL)); self.assertIn("firebase-locked-mode-default", out)
        self.assertNotIn(TOKEN, out); self.assertNotIn("auth != null", out, "no rules text in logs")
    def test_unexpected_live_change_blocks_without_write(self):
        self.live["text"] = '{"rules": {".read": true, ".write": false}}'
        code, out = self.rel(); self.assertEqual(code, 1); self.assertIn("changed outside", out); self.assertEqual(self.puts(), [])
    def test_previous_successful_deployment_is_the_expected_state(self):
        old = '{"rules": {".read": false, ".write": false, "x": {".read": true}}}'
        self.deps = [{"id": 2, "sha": "b" * 40, "_state": "in_progress"}, {"id": 1, "sha": "a" * 40, "_state": "success"}]
        self.files[("rules/deploy-target.json", "a" * 40)] = json.dumps({"env": "sec", "file": "rules/database.rules.transitional.json"})
        self.files[("rules/database.rules.transitional.json", "a" * 40)] = old
        code, out = self.rel(); self.assertEqual(code, 1, "live still deny-all but record says 'old' -> STOP"); self.assertEqual(self.puts(), [])
        self.live["text"] = old; code, out = self.rel(); self.assertEqual(code, 0, out); self.assertIn("last successful deployment aaaaaaaaaaaa", out)
    def test_deployments_are_paged(self):
        self.deps = [{"id": i, "sha": "%040d" % i, "_state": "failure"} for i in range(150, 1, -1)] + [{"id": 1, "sha": "a" * 40, "_state": "success"}]
        self.files[("rules/deploy-target.json", "a" * 40)] = json.dumps({"env": "sec", "file": "rules/database.rules.final.json"})
        self.files[("rules/database.rules.final.json", "a" * 40)] = DENY
        code, out = self.rel(); self.assertEqual(code, 0, out)
        self.assertTrue(any("deployments?" in c[1] and "page=2" in c[1] for c in self.m.log), "second page requested")
    def test_github_api_failure_blocks(self):
        self.m.on("GET", r"/gh/repos/drknss89/darts-scorer/deployments", lambda m, b, q: (500, {}))
        code, out = self.rel(); self.assertEqual(code, 1); self.assertIn("cannot establish", out); self.assertEqual(self.puts(), [])
    def test_record_for_other_environment_rejected(self):
        self.deps = [{"id": 1, "sha": "a" * 40, "_state": "success"}]
        self.files[("rules/deploy-target.json", "a" * 40)] = json.dumps({"env": "stg", "file": "rules/database.rules.final.json"})
        code, out = self.rel(); self.assertEqual(code, 1); self.assertIn("invalid deploy-target", out)
    def test_untested_bytes_rejected(self):
        code, out = self.rel(sha="0" * 64); self.assertEqual(code, 1); self.assertIn("exact file the tests ran on", out); self.assertEqual(self.m.log, [])
    def test_cross_environment_attempt_rejected(self):
        code, out = self.rel(env="stg"); self.assertEqual(code, 1); self.assertIn("may only be released from", out); self.assertEqual(self.m.log, [])
    def test_symlink_and_disallowed_target(self):
        p = os.path.join(self.tmp, "rules", "database.rules.final.json"); os.remove(p); os.symlink("/etc/hostname", p)
        code, out = self.rel(); self.assertEqual(code, 1)
    def test_read_denied_reports_without_widening(self):
        self.m.on("GET", r"/\.settings/rules\.json", lambda m, b, q: (403, {}))
        code, out = self.rel(); self.assertEqual(code, 1); self.assertIn("do NOT widen", out)
    def test_malformed_live_rules_blocks(self):
        self.live["text"] = '{"rules": '
        code, out = self.rel(); self.assertEqual(code, 1); self.assertEqual(self.puts(), [])
    def test_wrong_state_after_write_is_restored_and_verified(self):
        def put(m, b, q):
            self.live["text"] = '{"rules": {".read": true}}' if "games" in b.decode() else b.decode(); return 200, {}
        self.m.on("PUT", r"/\.settings/rules\.json", put)
        code, out = self.rel(); self.assertEqual(code, 2, out); self.assertIn("RESTORED and verified", out)
        self.assertEqual(RD.canonical(self.live["text"]), RD.canonical(DENY))
    def test_ambiguous_write_that_took_effect_is_success(self):
        def put(m, b, q): self.live["text"] = b.decode(); return 503, {}
        self.m.on("PUT", r"/\.settings/rules\.json", put)
        code, out = self.rel(); self.assertEqual(code, 0, out); self.assertIn("read back equal the target", out)
    def test_ambiguous_write_without_effect_is_verified_unchanged(self):
        self.m.on("PUT", r"/\.settings/rules\.json", lambda m, b, q: (504, {}))
        code, out = self.rel(); self.assertEqual(code, 1); self.assertIn("verified UNCHANGED", out)
        self.assertEqual(RD.canonical(self.live["text"]), RD.canonical(DENY))
    def test_malformed_verification_reads_lead_to_verified_restore(self):
        st = {"after_write": False, "bad": 0}
        def put(m, b, q):
            self.live["text"] = b.decode(); st["after_write"] = "games" in b.decode(); return 200, {}
        def get(m, b, q):
            if st["after_write"] and st["bad"] < 3: st["bad"] += 1; return 200, b'{"rules": '
            return 200, self.live["text"].encode()
        self.m.on("PUT", r"/\.settings/rules\.json", put); self.m.on("GET", r"/\.settings/rules\.json", get)
        code, out = self.rel(); self.assertEqual(code, 2, out); self.assertIn("UNREADABLE", out)
        self.assertEqual(RD.canonical(self.live["text"]), RD.canonical(DENY))
    def test_failed_restore_is_reported_not_recovered(self):
        def put(m, b, q):
            if "games" in b.decode(): self.live["text"] = '{"rules": {".read": true}}'; return 200, {}
            return 500, {}            # the restore write fails
        self.m.on("PUT", r"/\.settings/rules\.json", put)
        code, out = self.rel(); self.assertEqual(code, 3); self.assertIn("NOT RECOVERED", out); self.assertNotIn("RESTORED", out)
    def test_interrupted_previous_run_is_diagnosed(self):
        old = '{"rules": {".read": false, ".write": false, "y": {".read": true}}}'
        self.deps = [{"id": 2, "sha": "b" * 40, "_state": "failure"}]
        self.files[("rules/deploy-target.json", "b" * 40)] = json.dumps({"env": "sec", "file": "rules/database.rules.transitional.json"})
        self.files[("rules/database.rules.transitional.json", "b" * 40)] = old
        self.live["text"] = old
        code, out = self.rel(); self.assertEqual(code, 1); self.assertIn("UNSUCCESSFUL newer run bbbbbbbbbbbb", out); self.assertEqual(self.puts(), [])
    def test_production_never_reachable(self):
        self.assertTrue(all("c9db4" not in v["instance"] for v in RD.ENVS.values()))
        os.environ["RULES_TEST_BASE"] = "https://darts-scorer-c9db4-default-rtdb.firebaseio.com"
        code, out = self.rel(); self.assertEqual(code, 1)

# ====================================================================================================================
class Hosting(unittest.TestCase):
    def setUp(self):
        self.m = Mock(); self.ch = {"live": "sites/darts-scorer-staging/versions/OLD", "security-v1": "sites/darts-scorer-staging/versions/PV"}
        self.versions = {"sites/darts-scorer-staging/versions/OLD": "FINALIZED"}; self.uploaded = set(); self.upload_url = None
        self.m.on("GET", r"/sites/darts-scorer-staging/channels/([\w-]+)", lambda m, b, q:
                  (200, {"release": {"version": {"name": self.ch[m.group(1)]}}, "url": "https://x.web.app"}) if m.group(1) in self.ch else (404, {}))
        def newv(m, b, q):
            n = "sites/darts-scorer-staging/versions/V%d" % len(self.versions); self.versions[n] = "CREATED"; return 200, {"name": n}
        self.m.on("POST", r"/sites/darts-scorer-staging/versions", newv)
        self.m.on("POST", r"/sites/darts-scorer-staging/versions/(\w+):populateFiles", lambda m, b, q:
                  (200, {"uploadRequiredHashes": list(json.loads(b)["files"].values())[:2], "uploadUrl": self.upload_url or self.m.base + "/upload"}))
        def up(m, b, q):
            self.assertEqual(hashlib.sha256(b).hexdigest(), m.group(1)); self.uploaded.add(m.group(1)); return 200, {}
        self.m.on("POST", r"/upload/(\w+)", up)
        def patchv(m, b, q):
            n = "sites/darts-scorer-staging/versions/" + m.group(1); self.versions[n] = "FINALIZED"; return 200, {"status": "FINALIZED"}
        self.m.on("PATCH", r"/sites/darts-scorer-staging/versions/(\w+)", patchv)
        self.m.on("PATCH", r"/sites/darts-scorer-staging/channels/([\w-]+)", lambda m, b, q: (200, {}))
        self.m.on("GET", r"/sites/darts-scorer-staging/versions/(\w+)", lambda m, b, q: (200, {"status": self.versions.get("sites/darts-scorer-staging/versions/" + m.group(1))}))
        def rel(m, b, q):
            self.ch[m.group(1)] = q["versionName"][0]; return 200, {}
        self.m.on("POST", r"/sites/darts-scorer-staging/channels/([\w-]+)/releases", rel)
        self.d = tempfile.mkdtemp()
        for n in ("index.html", "sw.js", "a.png"):
            with open(os.path.join(self.d, n), "w") as f: f.write("content " + n)
        self.cfg = os.path.join(HERE, "..", "workflows", "caller", "firebase.stg.json")
        self.old = dict(os.environ); os.environ.update({"HOSTING_TEST_BASE": self.m.base, "ACCESS_TOKEN": TOKEN})
        self.out = os.path.join(self.d, "..", "result-%d.json" % id(self))
    def tearDown(self): os.environ.clear(); os.environ.update(self.old); self.m.close()
    def deploy(self, site="darts-scorer-staging", ch="live"):
        return capture(HD.main, ["deploy", "--site", site, "--channel", ch, "--dir", self.d, "--config", self.cfg, "--message", "m", "--out", self.out])
    def test_deploy_live(self):
        code, out = self.deploy(); self.assertEqual(code, 0, out)
        r = json.load(open(self.out)); self.assertEqual(r["previous_version"], "sites/darts-scorer-staging/versions/OLD")
        self.assertEqual(self.ch["live"], r["version"]); self.assertEqual(len(self.uploaded), 2); self.assertNotIn(TOKEN, out)
        hdrs = json.loads(self.m.calls("POST", "/versions")[0][3])["config"]["headers"]
        self.assertTrue(any(h["headers"].get("X-Robots-Tag") == "noindex, nofollow" for h in hdrs))
    def test_preview_updates_existing_channel_with_ttl(self):
        code, out = self.deploy(ch="security-v1"); self.assertEqual(code, 0, out)
        ttl = [json.loads(c[3]) for c in self.m.calls("PATCH", "/channels/security-v1")]; self.assertEqual(ttl, [{"ttl": "1209600s"}])
    def test_missing_preview_channel_never_created(self):
        del self.ch["security-v1"]; code, out = self.deploy(ch="security-v1"); self.assertEqual(code, 1); self.assertIn("never created", out)
        self.assertEqual(self.m.calls("POST"), [])
    def test_target_allowlist(self):
        for site, ch in (("darts-scorer-security", "live"), ("darts-scorer-staging", "other"), ("darts-scorer-c9db4", "live")):
            code, out = self.deploy(site, ch); self.assertEqual(code, 1); self.assertIn("not an allowed target", out)
        self.assertEqual(self.m.log, [])
    def test_token_not_sent_to_foreign_upload_host(self):
        self.upload_url = "https://evil.example/upload"
        code, out = self.deploy(); self.assertEqual(code, 1); self.assertIn("refusing to send the token", out)
    def test_rollback_checks(self):
        code, out = capture(HD.main, ["rollback", "--site", "darts-scorer-staging", "--channel", "live", "--version", "sites/darts-scorer-security/versions/OLD", "--expect-current", "x"])
        self.assertEqual(code, 1); self.assertIn("another site", out)
        code, out = capture(HD.main, ["rollback", "--site", "darts-scorer-staging", "--channel", "live", "--version", "sites/darts-scorer-staging/versions/OLD", "--expect-current", "sites/darts-scorer-staging/versions/NOPE"])
        self.assertEqual(code, 1); self.assertIn("not the expected", out)
        self.deploy(); new = self.ch["live"]
        code, out = capture(HD.main, ["rollback", "--site", "darts-scorer-staging", "--channel", "live", "--version", "sites/darts-scorer-staging/versions/OLD", "--expect-current", new])
        self.assertEqual(code, 0, out); self.assertEqual(self.ch["live"], "sites/darts-scorer-staging/versions/OLD")

# ====================================================================================================================
class Compat(unittest.TestCase):
    def test_matrix(self):
        for st, live, prev in (("original", 0, 1), ("transitional", 0, 0), ("final", 1, 0), ("UNKNOWN", 1, 1), ("UNVERIFIED", 1, 1), ("", 1, 1)):
            self.assertEqual(capture(SC.main, ["--target", "live", "--state", st])[0], live, st)
            self.assertEqual(capture(SC.main, ["--target", "preview", "--state", st])[0], prev, st)

class Attest(unittest.TestCase):
    def setUp(self):
        self.m = Mock(); self.live = {"text": "", "code": 200}; self.deps = []; self.files = {}
        self.m.on("GET", r"/\.settings/rules\.json", lambda m, b, q: (self.live["code"], self.live["text"].encode()))
        self.m.on("GET", r"/gh/repos/drknss89/darts-scorer/deployments", lambda m, b, q: (200, self.deps if q.get("page", ["1"])[0] == "1" else []))
        self.m.on("GET", r"/gh/repos/drknss89/darts-scorer/deployments/(\d+)/statuses", lambda m, b, q: (200, [{"state": "success"}]))
        self.m.on("GET", r"/gh/repos/drknss89/darts-scorer/contents/(.+)", lambda m, b, q:
                  (200, {"encoding": "base64", "content": base64.b64encode(self.files[m.group(1)].encode()).decode()}))
        self.out = tempfile.mktemp()
        self.old = dict(os.environ); os.environ.update({"GITHUB_TOKEN": "x", "GITHUB_REPOSITORY": "drknss89/darts-scorer", "RULES_TEST_BASE": self.m.base,
                                                         "ACCESS_TOKEN": TOKEN, "GITHUB_OUTPUT": self.out}); RD.API = self.m.base + "/gh"
    def tearDown(self): os.environ.clear(); os.environ.update(self.old); self.m.close()
    def outputs(self): return dict(l.strip().split("=", 1) for l in open(self.out)) if os.path.exists(self.out) else {}
    def test_baseline_names_class(self):
        self.live["text"] = open(os.path.join(HERE, "fixtures", "staging.observed.json")).read() if os.path.exists(os.path.join(HERE, "fixtures", "staging.observed.json")) else None
        if self.live["text"] is None: self.skipTest("fixture missing")
        code, out = capture(RA.main, ["--env", "stg"]); self.assertEqual(code, 0, out); self.assertEqual(self.outputs()["class"], "original")
        self.assertNotIn(TOKEN, out)
    def test_last_successful_deployment_names_class(self):
        f = '{"rules": {"z": {".read": false}}}'
        self.deps = [{"id": 1, "sha": "a" * 40}]; self.files = {"rules/deploy-target.json": json.dumps({"env": "stg", "file": "rules/database.rules.final.json"}), "rules/database.rules.final.json": f}
        self.live["text"] = f; code, out = capture(RA.main, ["--env", "stg"]); self.assertEqual(code, 0, out); self.assertEqual(self.outputs()["class"], "final")
    def test_unknown_live_rules(self):
        self.live["text"] = '{"rules": {"surprise": {".read": true}}}'
        code, out = capture(RA.main, ["--env", "stg"]); self.assertEqual(code, 1); self.assertEqual(self.outputs()["class"], "UNKNOWN")
        self.assertNotIn("surprise", out, "no rules text in logs")
    def test_unreadable_or_denied(self):
        self.live.update(code=403); code, out = capture(RA.main, ["--env", "stg"]); self.assertEqual(code, 1); self.assertIn("do NOT widen", out)
        self.assertEqual(self.outputs()["class"], "UNVERIFIED")
        os.remove(self.out); self.live.update(code=200, text='{"rules": '); code, out = capture(RA.main, ["--env", "stg"]); self.assertEqual(code, 1)
    def test_github_failure_is_unverified(self):
        self.live["text"] = DENY; self.m.on("GET", r"/gh/repos/drknss89/darts-scorer/deployments", lambda m, b, q: (502, {}))
        code, out = capture(RA.main, ["--env", "stg"]); self.assertEqual(code, 1); self.assertEqual(self.outputs()["class"], "UNVERIFIED")
    def test_recheck(self):
        self.live["text"] = DENY; h = RD.canonical(DENY)
        self.assertEqual(capture(RA.main, ["--env", "stg", "--expect-hash", h])[0], 0)
        self.assertEqual(capture(RA.main, ["--env", "stg", "--expect-hash", "0" * 64])[0], 1)

# ====================================================================================================================
def good_cloud(env="sec"):
    E = VE.EXPECT[env]; P, N = E["id"], E["num"]
    sas = {"%s@%s.iam.gserviceaccount.com" % (s, P): v for s, v in E["sas"].items()}
    binds = [{"role": "roles/owner", "members": ["user:owner.person@gmail.com"]}] + [
        {"role": r, "members": ["serviceAccount:" + e]} for e, (r, _) in sas.items()]
    def sapol(e):
        envs = sas[e][1]
        if envs is None: return {"bindings": [{"role": "roles/iam.workloadIdentityUser", "members": ["principalSet://iam.googleapis.com/projects/%s/locations/global/workloadIdentityPools/github-actions-security/attribute.repository_id/1447799420" % N]}]}
        return {"bindings": [{"role": "roles/iam.workloadIdentityUser", "members": [
            "principalSet://iam.googleapis.com/projects/%s/locations/global/workloadIdentityPools/%s/attribute.environment/%s" % (N, E["pool"], g)]} for g in envs]}
    provs = {}
    for pn, names in E["pools"].items():
        provs[pn] = [{"name": "x/%s/providers/%s" % (pn, n), "state": "ACTIVE", "oidc": {"issuerUri": VE.ISSUER},
                      "attributeCondition": E["existing"].get("%s/%s" % (pn, n), E["condition"]), "attributeMapping": dict(VE.MAPPING)} for n in names]
    return {"P": P, "N": N, "project": {"projectNumber": N}, "iam": {"bindings": binds}, "sas": [{"email": e} for e in sas] + [{"email": "other@%s.iam.gserviceaccount.com" % P}],
            "sapol": {e: sapol(e) for e in sas}, "keys": {}, "pools": [{"name": "x/" + p, "state": "ACTIVE"} for p in E["pools"]], "provs": provs,
            "roles": {r: {"includedPermissions": list(p), "stage": "GA"} for r, p in VE.ROLE_PERMS.items()},
            "webapps": [{"appId": E["web"]["appId"]}], "webcfg": {"apiKey": E["web"]["apiKey"], "projectId": P},
            "auth1": {"projectId": P, "authorizedDomains": sorted(E["domains"]) + ["localhost"]},
            "auth3": {"projectId": P, "allowPasswordUser": True, "idpConfig": [{"provider": "GOOGLE", "enabled": True, "clientId": "123.apps"}]},
            "sites": [{"name": "projects/%s/sites/%s" % (P, E["site"])}], "channels": [{"name": "sites/x/channels/live", "release": {"version": {"name": "v/1"}}}],
            "instances": [{"name": "projects/%s/locations/us-central1/instances/%s-default-rtdb" % (N, P)}], "page_size": 100}

class Verify(unittest.TestCase):
    def serve(self, C):
        m = Mock(); P, N = C["P"], C["N"]
        def paged(items, key):
            def h(mm, b, q):
                ps = C["page_size"]; start = int(q.get("pageToken", ["0"])[0]); chunk = items[start:start + ps]
                d = {key: chunk}
                if start + ps < len(items): d["nextPageToken"] = str(start + ps)
                return 200, d
            return h
        m.on("GET", r"/cloudresourcemanager.googleapis.com/v1/projects/%s" % P, lambda *_: (200, C["project"]))
        m.on("POST", r"/cloudresourcemanager.googleapis.com/v1/projects/%s:getIamPolicy" % P, lambda *_: (C.get("iam_code", 200), C["iam"]))
        m.on("GET", r"/iam.googleapis.com/v1/projects/%s/serviceAccounts" % P, paged(C["sas"], "accounts"))
        m.on("GET", r"/iam.googleapis.com/v1/projects/%s/serviceAccounts/([^/]+)/keys" % P, lambda mm, b, q: (200, {"keys": C["keys"].get(mm.group(1), [])}))
        m.on("POST", r"/iam.googleapis.com/v1/projects/%s/serviceAccounts/([^/]+):getIamPolicy" % P, lambda mm, b, q: (200, C["sapol"][mm.group(1)]))
        m.on("GET", r"/iam.googleapis.com/v1/projects/%s/locations/global/workloadIdentityPools" % N, paged(C["pools"], "workloadIdentityPools"))
        for pn, lst in C["provs"].items():
            m.on("GET", r"/iam.googleapis.com/v1/projects/%s/locations/global/workloadIdentityPools/%s/providers" % (N, pn), paged(lst, "workloadIdentityPoolProviders"))
        m.on("GET", r"/iam.googleapis.com/v1/projects/%s/roles/(\w+)" % P, lambda mm, b, q: (200, C["roles"][mm.group(1)]))
        m.on("GET", r"/firebase.googleapis.com/v1beta1/projects/%s/webApps" % P, paged(C["webapps"], "apps"))
        m.on("GET", r"/firebase.googleapis.com/v1beta1/projects/%s/webApps/[^/]+/config" % P, lambda *_: (200, C["webcfg"]))
        m.on("GET", r"/identitytoolkit.googleapis.com/v1/projects", lambda *_: (200, C["auth1"]))
        m.on("GET", r"/www.googleapis.com/identitytoolkit/v3/relyingparty/getProjectConfig", lambda *_: (200, C["auth3"]))
        m.on("GET", r"/firebasehosting.googleapis.com/v1beta1/projects/%s/sites" % P, paged(C["sites"], "sites"))
        m.on("GET", r"/firebasehosting.googleapis.com/v1beta1/sites/[^/]+/channels", paged(C["channels"], "channels"))
        m.on("GET", r"/firebasedatabase.googleapis.com/v1beta/projects/%s/locations/-/instances" % N, paged(C["instances"], "instances"))
        return m
    def go(self, C, env="sec"):
        m = self.serve(C); old = dict(os.environ)
        os.environ.update({"VERIFY_TEST_BASE": m.base, "ACCESS_TOKEN": TOKEN}); os.environ.pop("GITHUB_STEP_SUMMARY", None)
        try: return capture(VE.main, ["--env", env]) + (m,)
        finally: os.environ.clear(); os.environ.update(old); m.close()
    def test_all_pass_both_envs_with_pagination(self):
        for env in ("sec", "stg"):
            C = good_cloud(env); C["page_size"] = 1
            code, out, m = self.go(C, env); self.assertEqual(code, 0, out)
            self.assertNotIn("owner.person@gmail.com", out); self.assertNotIn(TOKEN, out); self.assertNotIn("123.apps", out)
    def test_failed_page_is_unverified_not_pass(self):
        C = good_cloud(); C["page_size"] = 1; m = self.serve(C)
        m.on("GET", r"/iam.googleapis.com/v1/projects/%s/serviceAccounts" % C["P"], lambda mm, b, q: (500, {}) if q.get("pageToken") else (200, {"accounts": C["sas"][:1], "nextPageToken": "1"}))
        old = dict(os.environ); os.environ.update({"VERIFY_TEST_BASE": m.base, "ACCESS_TOKEN": TOKEN})
        try: code, out = capture(VE.main, ["--env", "sec"])
        finally: os.environ.clear(); os.environ.update(old); m.close()
        self.assertEqual(code, 2); self.assertIn("UNVERIFIED service accounts", out.replace("  ", " ").replace("UNVERIFIED ", "UNVERIFIED "))
    def test_iam_denied_blocks(self):
        C = good_cloud(); C["iam_code"] = 403; code, out, _ = self.go(C); self.assertEqual(code, 2)
    def test_detects_each_deviation(self):
        E = VE.EXPECT["sec"]
        cases = [
          (lambda C: C["roles"]["dartsReadOnlyVerifier"]["includedPermissions"].append("firebaseauth.configs.get"), "custom role dartsReadOnlyVerifier exact"),
          (lambda C: C["provs"]["github-sec-ops"].append({"name": "x/y/providers/extra", "state": "ACTIVE", "oidc": {}}), "active providers exactly"),
          (lambda C: C["pools"].append({"name": "x/rogue", "state": "ACTIVE"}), "active pools exactly"),
          (lambda C: C["provs"]["github-sec-ops"][0]["attributeMapping"].pop("attribute.job_workflow_ref"), "attribute mapping exact"),
          (lambda C: C["provs"]["github-sec-ops"][0]["oidc"].__setitem__("allowedAudiences", ["a"]), "default audience"),
          (lambda C: C["provs"]["github-actions-security"][0].__setitem__("attributeCondition", "true"), "existing provider"),
          (lambda C: C["sapol"]["github-sec-rules@darts-scorer-security.iam.gserviceaccount.com"]["bindings"].append(
              {"role": "roles/iam.serviceAccountTokenCreator", "members": ["user:x@gmail.com"]}), "impersonable ONLY"),
          (lambda C: C["iam"]["bindings"].append({"role": "roles/viewer", "members": ["serviceAccount:github-sec-verify@darts-scorer-security.iam.gserviceaccount.com"]}), "project roles exactly"),
          (lambda C: C["iam"]["bindings"].append({"role": "roles/viewer", "members": ["serviceAccount:a@darts-scorer-staging.iam.gserviceaccount.com"]}), "another Darts project"),
          (lambda C: C["keys"].__setitem__("github-sec-verify@darts-scorer-security.iam.gserviceaccount.com", [{"name": "k"}]), "no user-managed keys"),
          (lambda C: C["auth1"]["authorizedDomains"].append("darts-scorer-c9db4.firebaseapp.com"), "no other Darts project's domain"),
        ]
        for fn, msg in cases:
            C = good_cloud(); fn(C); code, out, _ = self.go(C)
            self.assertEqual(code, 1, msg); self.assertRegex(out, r"FAIL\s+.*" + re.escape(msg))
    def test_secret_looking_auth_field_fails_and_is_not_printed(self):
        C = good_cloud(); C["auth3"]["idpConfig"][0]["secret"] = "TOPSECRET"
        code, out, _ = self.go(C); self.assertEqual(code, 1); self.assertNotIn("TOPSECRET", out)
    def test_auth_public_endpoint_missing_is_unverified_nonblocking(self):
        C = good_cloud(); m = self.serve(C); m.on("GET", r"/www.googleapis.com/identitytoolkit/v3/relyingparty/getProjectConfig", lambda *_: (404, {}))
        old = dict(os.environ); os.environ.update({"VERIFY_TEST_BASE": m.base, "ACCESS_TOKEN": TOKEN})
        try: code, out = capture(VE.main, ["--env", "sec"])
        finally: os.environ.clear(); os.environ.update(old); m.close()
        self.assertEqual(code, 0); self.assertIn("UNVERIFIED sign-in providers", re.sub(r"\s+", " ", out))
    def test_constants_identical_to_setup_tool(self):
        for env in ("sec", "stg"):
            self.assertEqual(VE.EXPECT[env]["condition"], DI.CONDITIONS[env])
            self.assertEqual(VE.EXPECT[env]["pool"], DI.POOLS[env])
        self.assertEqual(VE.MAPPING, DI.MAPPING)
        self.assertEqual({k: sorted(v) for k, v in VE.ROLE_PERMS.items()}, {k: sorted(v) for k, v in DI.ROLE_PERMS.items()})
        self.assertEqual(VE.ROLES_FOR, DI.ROLES_FOR)
        self.assertEqual(DI.ROLE_PERMS[DI.READER_ROLE], ["firebase.projects.get", "firebasedatabase.instances.get"])
        for sa, (env, role, envs) in DI.SAS.items(): self.assertEqual(VE.EXPECT[env]["sas"][sa], (role, envs))
        self.assertNotIn("firebaseauth.configs.get", DI.ROLE_PERMS[DI.VERIFY_ROLE]); self.assertNotIn("firebasedatabase.instances.get", DI.ROLE_PERMS[DI.VERIFY_ROLE])

# ====================================================================================================================
class Oidc(unittest.TestCase):
    E = {"EXPECT_REPOSITORY_ID": "1447799420", "EXPECT_REPOSITORY": "drknss89/darts-scorer", "EXPECT_EVENTS": "push",
         "EXPECT_REF": "refs/heads/security-hardening-v1", "EXPECT_ENVIRONMENT": "sec-rules",
         "EXPECT_JOB_WORKFLOW_REF": "drknss89/darts-scorer/.github/workflows/trusted-rules-deploy.yml@refs/heads/main", "TRUSTED_SHA": "f" * 40}
    C = {"iss": "https://token.actions.githubusercontent.com", "repository_id": "1447799420", "repository": "drknss89/darts-scorer",
         "event_name": "push", "ref": "refs/heads/security-hardening-v1", "environment": "sec-rules",
         "job_workflow_ref": "drknss89/darts-scorer/.github/workflows/trusted-rules-deploy.yml@refs/heads/main", "job_workflow_sha": "f" * 40,
         "runner_environment": "github-hosted"}
    def test_good(self): self.assertEqual(CO.check(self.C, self.E), [])
    def test_each_mismatch(self):
        for k, v in (("job_workflow_ref", "drknss89/darts-scorer/.github/workflows/trusted-rules-deploy.yml@refs/heads/evil"), ("job_workflow_sha", "0" * 40),
                     ("environment", "stg-rules"), ("ref", "refs/heads/x"), ("event_name", "workflow_dispatch"), ("runner_environment", "self-hosted"),
                     ("repository_id", "1"), ("iss", "https://evil")):
            c = dict(self.C, **{k: v}); self.assertTrue(CO.check(c, self.E), k)
    def test_missing_expectation_fails(self):
        e = dict(self.E); e.pop("TRUSTED_SHA"); self.assertTrue(CO.check(self.C, e))

# ====================================================================================================================
class Isolation(unittest.TestCase):
    def test_on_real_builds_if_present(self):
        tool = os.path.join(CI, "env_isolation_check.py")
        for d, env, ok in (("/tmp/stgt/dist", "stg", True), ("/tmp/stgt/dist", "sec", False)):
            if not os.path.isdir(d): self.skipTest("staging build not present")
            r = subprocess.run([sys.executable, tool, "--env", env, d], capture_output=True, text=True)
            self.assertEqual(r.returncode == 0, ok, r.stdout)

if __name__ == "__main__":
    unittest.main(verbosity=1)
