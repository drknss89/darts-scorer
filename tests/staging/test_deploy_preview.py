#!/usr/bin/env python3
"""Regression tests for scripts/deploy-preview.sh (guarded Security V1 preview deployment).

Runs the real script in a throw-away clone of this branch with a fake Firebase CLI and local stand-in hosts:
nothing real is deployed or contacted. Checks that every prerequisite, the live rules state, the Firebase-resolved
preview URL and the approved checksums are enforced BEFORE the deploy, and that post-deploy checks stop on failure.
"""
import functools, http.server, json, os, shutil, subprocess, sys, tempfile, threading, datetime

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
R = []
def ok(name, cond, detail=""):
    R.append(bool(cond)); print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  {str(detail)[-500:]}"), flush=True)

FUT = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=10)).strftime("%Y-%m-%dT%H:%M:%SZ")
FAKE = r'''#!/usr/bin/env python3
import json, os, sys
st = os.environ["FAKE_STATE"]; a = sys.argv[1:]
open(os.path.join(st, "calls.log"), "a").write(" ".join(a) + " quota=" + os.environ.get("GOOGLE_CLOUD_QUOTA_PROJECT", "") + "\n")
mode = open(os.path.join(st, "mode")).read().split()
deployed = os.path.exists(os.path.join(st, "deployed"))
def opt(k): return a[a.index(k) + 1] if k in a else None
if a[0] == "database:get":
    if "rulesfail" in mode: sys.exit(1)
    src = "rules_after" if deployed and os.path.exists(os.path.join(st, "rules_after")) else "rules_live"
    open(opt("--output"), "w").write(open(os.path.join(st, src)).read()); sys.exit(0)
if a[0] == "hosting:channel:list":
    url = "https://darts-scorer-staging--security-v1-baol9ycz.web.app"
    if deployed and "urlchange" in mode: url = "https://darts-scorer-staging--security-v1-zzzz9999.web.app"
    chans = [] if "nochannel" in mode else [{"name": "sites/darts-scorer-staging/channels/security-v1", "url": url, "expireTime": "%s"}]
    print(json.dumps({"status": "success", "result": {"channels": chans}})); sys.exit(0)
if a[0] == "hosting:channel:deploy":
    if "deployfail" in mode: sys.exit(1)
    open(os.path.join(st, "deployed"), "w").write("1"); sys.exit(0)
sys.exit(9)
''' % FUT

class Q(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, root=None, robots="noindex", missing=False, **k):
        self.robots, self.missing = robots, missing; super().__init__(*a, directory=root, **k)
    def do_GET(self):
        if self.missing: self.send_response(404); self.end_headers(); return
        super().do_GET()
    def end_headers(self):
        p = self.path.split("?")[0]
        if not self.missing:
            if p.endswith((".html", ".js", ".webmanifest")) or p == "/": self.send_header("Cache-Control", "no-cache")
            if p.endswith((".png", ".webp")): self.send_header("Cache-Control", "public, max-age=3600")
            self.send_header("X-Robots-Tag", self.robots)
        super().end_headers()
    def log_message(self, *a): pass
def serve(root, **kw):
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Q, root=root, **kw))
    threading.Thread(target=s.serve_forever, daemon=True).start(); return s, s.server_address[1]

def sh(cwd, *cmd): return subprocess.run(list(cmd), cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()

class Env:
    def __init__(self):
        self.tmp = tempfile.mkdtemp(prefix="deptest-"); self.repo = os.path.join(self.tmp, "darts-security")
        subprocess.run(["git", "clone", "-q", "--no-hardlinks", ROOT, self.repo], check=True)
        sh(self.repo, "git", "config", "user.email", "t@example.com"); sh(self.repo, "git", "config", "user.name", "t")
        self.head = sh(self.repo, "git", "rev-parse", "HEAD")
        self.st = os.path.join(self.tmp, "state"); os.makedirs(self.st)
        shutil.copy(os.path.join(self.repo, "rules", "database.rules.transitional.json"), os.path.join(self.st, "rules_live"))
        fb = os.path.join(self.tmp, "firebase"); open(fb, "w").write(FAKE); os.chmod(fb, 0o755); self.fb = fb
        self.mode("")
        subprocess.run(["bash", "scripts/build-staging.sh"], cwd=self.repo, check=True, capture_output=True)
        self.prev, pp = serve(os.path.join(self.repo, "dist"))
        self.perm, pq = serve(os.path.join(self.repo, "dist"), robots="noindex, nofollow")
        self.res = os.path.join(self.tmp, "resolver.sh"); open(self.res, "w").write(f"#!/bin/bash\necho http://x--security-v1-baol9ycz.localhost:{pp}\n")
        self.perm_url = f"http://127.0.0.1:{pq}"
    def mode(self, m): open(os.path.join(self.st, "mode"), "w").write(m)
    def calls(self):
        p = os.path.join(self.st, "calls.log"); return open(p).read().splitlines() if os.path.exists(p) else []
    def deploys(self): return [c for c in self.calls() if c.startswith("hosting:channel:deploy")]
    def reset(self):
        for f in ("calls.log", "deployed", "rules_after"):
            p = os.path.join(self.st, f)
            if os.path.exists(p): os.remove(p)
        self.mode("")
    def run(self, approved=None, expect="transitional", env=None):
        e = dict(os.environ, FIREBASE_BIN=self.fb, FAKE_STATE=self.st, STG_BACKUP_DIR=os.path.join(self.tmp, "bk"),
                 VERIFY_ALLOW_TEST_HOST="1", PREVIEW_RESOLVER=self.res, TEST_PERMANENT_URL=self.perm_url, HOME=self.tmp)
        e.pop("GOOGLE_CLOUD_QUOTA_PROJECT", None); e.update(env or {})
        p = subprocess.run(["bash", "scripts/deploy-preview.sh", approved or self.head, expect], cwd=self.repo, capture_output=True, text=True, env=e, timeout=600)
        return p.returncode, p.stdout + p.stderr

def main():
    E = Env()
    rc, out = E.run()
    dep = E.deploys()
    ok("success: all checks pass, exactly one deploy of channel security-v1 to darts-scorer-staging (staging quota), then verified",
       rc == 0 and "DEPLOYED AND VERIFIED" in out and len(dep) == 1 and dep[0] == "hosting:channel:deploy security-v1 --project darts-scorer-staging --expires 14d quota=darts-scorer-staging", out)
    order = [c.split()[0] for c in E.calls()]
    first_deploy = order.index("hosting:channel:deploy") if "hosting:channel:deploy" in order else -1
    ok("order: rules read and preview URL resolved before the deploy", first_deploy > 0 and "database:get" in order[:first_deploy] and "hosting:channel:list" in order[:first_deploy], order)
    cases = [
        ("short / invalid commit SHA", dict(approved="3740b23"), "usage"),
        ("expected rules state not given correctly", dict(expect="Final"), "expected rules state"),
        ("live rules are transitional but 'final' is expected", dict(expect="final"), "expected 'final'"),
        ("a different GOOGLE_CLOUD_QUOTA_PROJECT is set", dict(env={"GOOGLE_CLOUD_QUOTA_PROJECT": "darts-scorer-c9db4"}), "GOOGLE_CLOUD_QUOTA_PROJECT"),
        ("HEAD is not the approved commit", dict(approved="0" * 40), "not the approved"),
    ]
    for name, kw, msg in cases:
        E.reset(); rc, out = E.run(**kw)
        ok(f"stops before any deploy: {name}", rc != 0 and msg in out and not E.deploys(), out)
    E.reset(); open(os.path.join(E.st, "rules_live"), "w").write('{"rules": {".read": true}}')
    rc, out = E.run()
    ok("stops before any deploy: UNKNOWN rules are live", rc != 0 and "live rules are 'unknown'" in out and not E.deploys(), out)
    shutil.copy(os.path.join(E.repo, "rules", "database.rules.transitional.json"), os.path.join(E.st, "rules_live"))
    for m, msg, name in (("rulesfail", "could not read the live rules state", "the live rules can't be read"),
                         ("nochannel", "could not resolve the preview URL", "the preview URL can't be resolved from Firebase")):
        E.reset(); E.mode(m); rc, out = E.run()
        ok(f"stops before any deploy: {name}", rc != 0 and msg in out and not E.deploys(), out)
    E.reset(); open(os.path.join(E.repo, "STAGING.md"), "a").write("x\n"); rc, out = E.run()
    ok("stops before any deploy: working tree not clean", rc != 0 and "not clean" in out and not E.calls(), out)
    sh(E.repo, "git", "checkout", "-q", "STAGING.md")
    # a commit whose served-file checksum list doesn't match the build
    sh(E.repo, "git", "checkout", "-q", "-b", "tmp-bad-sums")
    p = os.path.join(E.repo, "release", "preview-dist.sha256"); t = open(p).read(); open(p, "w").write("0" * 64 + t[64:])
    sh(E.repo, "git", "commit", "-qam", "bad sums"); bad = sh(E.repo, "git", "rev-parse", "HEAD")
    sh(E.repo, "git", "branch", "-qf", "staging/security-hardening-v1", bad); sh(E.repo, "git", "checkout", "-q", "staging/security-hardening-v1")
    E.reset(); rc, out = E.run(approved=bad)
    ok("stops before any deploy: a built file differs from release/preview-dist.sha256", rc != 0 and "differs from the approved checksums" in out and not E.deploys(), out)
    # a commit that changes a tooling file without updating release/tooling.sha256
    sh(E.repo, "git", "reset", "-q", "--hard", E.head)
    open(os.path.join(E.repo, "scripts", "verify-preview.sh"), "a").write("\n# tampered\n"); sh(E.repo, "git", "commit", "-qam", "tamper")
    tam = sh(E.repo, "git", "rev-parse", "HEAD"); E.reset(); rc, out = E.run(approved=tam)
    ok("stops before any deploy: a tooling script differs from release/tooling.sha256", rc != 0 and "differs from release/tooling.sha256" in out and not E.calls(), out)
    sh(E.repo, "git", "reset", "-q", "--hard", E.head)
    E.reset(); E.mode("deployfail"); rc, out = E.run()
    ok("deploy failure stops immediately (no verification claimed)", rc != 0 and "channel deploy failed" in out and "VERIFIED" not in out, out)
    E.reset(); E.mode("urlchange"); rc, out = E.run()
    ok("preview URL changing across the deploy stops", rc != 0 and "the preview URL changed" in out, out)
    E.reset(); bad_res = os.path.join(E.tmp, "bad.sh"); s404, p404 = serve(os.path.join(E.repo, "dist"), missing=True)
    open(bad_res, "w").write(f"#!/bin/bash\necho http://x--security-v1-baol9ycz.localhost:{p404}\n")
    rc, out = E.run(env={"PREVIEW_RESOLVER": bad_res})
    ok("post-deploy verification failure stops with 'PREVIEW VERIFICATION FAILED'", rc != 0 and "PREVIEW VERIFICATION FAILED" in out and "DEPLOYED AND VERIFIED" not in out, out)
    s404.shutdown()
    E.reset(); shutil.copy(os.path.join(E.repo, "rules", "database.rules.final.json"), os.path.join(E.st, "rules_after")); rc, out = E.run()
    ok("live rules changing during the deploy stops at the final rules check", rc != 0 and "live rules are now 'final'" in out, out)
    E.reset(); rc, out = E.run(env={"TEST_PERMANENT_URL": f"http://127.0.0.1:{E.prev.server_address[1]}"})
    ok("permanent-site header check failure stops", rc != 0 and "permanent staging header check failed" in out, out)
    E.reset(); rc, out = E.run(env={"VERIFY_ALLOW_TEST_HOST": ""})
    ok("test overrides are ignored outside tests: the verifier resolves through scripts/preview-url.sh (Firebase), never the test resolver",
       "Resolved preview channel 'security-v1' via Firebase: https://darts-scorer-staging--security-v1-baol9ycz.web.app" in out and "localhost" not in out, out)
    E.prev.shutdown(); E.perm.shutdown(); shutil.rmtree(E.tmp, ignore_errors=True)
    print(f"TOTAL {sum(R)}/{len(R)} PASS"); sys.exit(0 if all(R) else 1)

if __name__ == "__main__":
    main()
