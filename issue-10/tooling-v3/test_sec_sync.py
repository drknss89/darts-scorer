#!/usr/bin/env python3
"""Simulation of sec-sync.sh (issue #10 tooling v3) in a throw-away HOME: a local 'origin' with the real staging branch,
~/darts-security behind it, a sealed ~/stg-backup, a fake Firebase CLI that logs every call (argv + quota project), and
a fake curl that maps the two staging hosts to local stand-in servers (all other URLs go to the real curl).
Nothing real is contacted.   usage: python3 test_sec_sync.py <path to darts-scorer git repo> [sec-sync.sh]"""
import functools, hashlib, http.server, json, os, shutil, stat, subprocess, sys, tempfile, threading

REPO = os.path.abspath(sys.argv[1]); HERE = os.path.dirname(os.path.abspath(__file__))
SYNC = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else os.path.join(HERE, "sec-sync.sh")
APPROVED = next(l.split("=")[1].strip() for l in open(SYNC) if l.startswith("APPROVED="))
BRANCH = "staging/security-hardening-v1"; START = "3740b23b61111d0247ea5cf28811c95da500605e"   # the deployed preview commit
PREVIEW = "https://darts-scorer-staging--security-v1-baol9ycz.web.app"; PERM = "https://darts-scorer-staging.web.app"
R = []
def ok(name, cond, detail=""):
    R.append(bool(cond)); print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  {str(detail)[-900:]}"), flush=True)
def git(*a, cwd=None): return subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()

class Q(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, root=None, robots="noindex", mode="ok", **k):
        self.robots, self.mode = robots, mode; super().__init__(*a, directory=root, **k)
    def do_GET(self):
        if self.mode == "404": self.send_response(404); self.end_headers(); return
        super().do_GET()
    def end_headers(self):
        p = self.path.split("?")[0]
        if p.endswith((".html", ".js", ".webmanifest")) or p == "/": self.send_header("Cache-Control", "no-cache")
        if p.endswith((".png", ".webp")): self.send_header("Cache-Control", "public, max-age=3600")
        self.send_header("X-Robots-Tag", self.robots); super().end_headers()
    def log_message(self, *a): pass
def serve(root, **k):
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Q, root=root, **k))
    threading.Thread(target=s.serve_forever, daemon=True).start(); return s, s.server_address[1]

FAKE_FB = r'''#!/usr/bin/env python3
import json, os, sys
st = os.environ["FAKE_STATE"]; a = sys.argv[1:]
open(os.path.join(st, "fb.log"), "a").write(json.dumps({"argv": a, "quota": os.environ.get("GOOGLE_CLOUD_QUOTA_PROJECT")}) + "\n")
def opt(k): return a[a.index(k) + 1] if k in a else None
c = a[0]
if c == "login:list": print("Logged in as owner@example.com"); sys.exit(0)
if c == "projects:list": print("│ darts-scorer-staging │ 743665199590 │"); sys.exit(0)
if c == "database:instances:list": print("│ darts-scorer-staging-default-rtdb │ us-central1 │ ACTIVE │"); sys.exit(0)
if c == "hosting:channel:list":
    if "--json" in a:
        print(json.dumps({"status": "success", "result": {"channels": [
            {"name": "projects/743665199590/sites/darts-scorer-staging/channels/live", "url": "https://darts-scorer-staging.web.app"},
            {"name": "projects/743665199590/sites/darts-scorer-staging/channels/security-v1", "url": os.environ["FAKE_PREVIEW"], "expireTime": "2099-01-01T00:00:00Z"}]}}))
    else: print("live  https://darts-scorer-staging.web.app\nsecurity-v1  " + os.environ["FAKE_PREVIEW"])
    sys.exit(0)
if c == "database:get":
    out = opt("--output"); src = "rules.json" if a[1] == "/.settings/rules" else "data.json"
    open(out, "w").write(open(os.path.join(st, src)).read()); sys.exit(0)
if c in ("deploy", "hosting:channel:deploy"): open(os.path.join(st, "DEPLOYED"), "w").write("x"); sys.exit(0)
print("unexpected " + c, file=sys.stderr); sys.exit(9)
'''
FAKE_CURL = r'''#!/usr/bin/env python3
import os, sys
m = {os.environ["FAKE_PREVIEW"]: os.environ["MAP_PREVIEW"], "https://darts-scorer-staging.web.app": os.environ["MAP_PERM"]}
args = []
for x in sys.argv[1:]:
    for k, v in m.items():
        if x.startswith(k): x = v + x[len(k):]; open(os.path.join(os.environ["FAKE_STATE"], "curl.log"), "a").write(x + "\n")
    args.append(x)
os.execv("/usr/bin/curl", ["curl"] + args)
'''
ORIG_RULES = '{\n  // pre-Security-V1 staging rules\n  "rules": { ".read": false, ".write": false }\n}\n'

def snapshot(root):
    out = {}
    for dp, dns, fns in os.walk(root):
        for n in [""] + dns + fns:
            p = os.path.join(dp, n) if n else dp; st = os.lstat(p)
            out[os.path.relpath(p, root)] = (stat.S_IMODE(st.st_mode), st.st_size, st.st_mtime_ns,
                                             hashlib.sha256(open(p, "rb").read()).hexdigest() if stat.S_ISREG(st.st_mode) else "")
    return out

class World:
    def __init__(self, live="transitional", origin_at=APPROVED, seal=True, preview_mode="ok"):
        self.base = tempfile.mkdtemp(prefix="secsync-"); b = self.base
        self.home = os.path.join(b, "home"); self.st = os.path.join(b, "state"); self.bin = os.path.join(b, "bin")
        for d in (self.home, self.st, self.bin): os.makedirs(d)
        self.origin = os.path.join(b, "origin.git"); git("clone", "-q", "--bare", "--no-local", REPO, self.origin)
        git("update-ref", f"refs/heads/{BRANCH}", origin_at, cwd=self.origin)
        self.ds = os.path.join(self.home, "darts-security"); git("clone", "-q", self.origin, self.ds)
        git("checkout", "-q", "-B", BRANCH, START, cwd=self.ds)
        git("config", "user.email", "t@example.com", cwd=self.ds); git("config", "user.name", "t", cwd=self.ds)
        bk = self.bk = os.path.join(self.home, "stg-backup"); os.makedirs(os.path.join(bk, "quarantine")); os.chmod(bk, 0o700); os.chmod(os.path.join(bk, "quarantine"), 0o700)
        def w(p, t): open(p, "w").write(t); os.chmod(p, 0o600)
        w(os.path.join(bk, "staging-rules-original.json"), ORIG_RULES)
        if seal: w(os.path.join(bk, "staging-rules-original.json.sha256"), hashlib.sha256(ORIG_RULES.encode()).hexdigest() + "  staging-rules-original.json\n")
        w(os.path.join(bk, "staging-data-20261203-190000.json"), '{"users": {}}')
        for n in ("184302", "184325"): w(os.path.join(bk, "quarantine", f"staging-data-20261203-{n}.json.quarantined-20261203-200000"), "")
        w(os.path.join(bk, ".lock"), "")
        rules = {"original": ORIG_RULES}.get(live) or git("show", f"{APPROVED}:rules/database.rules.{live}.json", cwd=REPO) + "\n"
        open(os.path.join(self.st, "rules.json"), "w").write(rules); open(os.path.join(self.st, "data.json"), "w").write('{"users": {}}')
        for n, t in (("firebase", FAKE_FB), ("curl", FAKE_CURL)):
            open(os.path.join(self.bin, n), "w").write(t); os.chmod(os.path.join(self.bin, n), 0o755)
        dist = os.path.join(b, "dist"); os.makedirs(dist)
        subprocess.run(["bash", os.path.join(self.ds, "scripts", "build-staging.sh")], check=True, capture_output=True, cwd=self.ds)
        shutil.copytree(os.path.join(self.ds, "dist"), dist, dirs_exist_ok=True); shutil.rmtree(os.path.join(self.ds, "dist"))
        self.s1, p1 = serve(dist, robots="noindex", mode=preview_mode); self.s2, p2 = serve(dist, robots="noindex, nofollow")
        self.env = {"PATH": self.bin + ":" + os.environ["PATH"], "HOME": self.home, "FAKE_STATE": self.st, "FAKE_PREVIEW": PREVIEW,
                    "MAP_PREVIEW": f"http://127.0.0.1:{p1}", "MAP_PERM": f"http://127.0.0.1:{p2}", "NO_PROXY": "127.0.0.1,localhost",
                    "no_proxy": "127.0.0.1,localhost", "LANG": "C.UTF-8", "TMPDIR": os.path.join(b, "tmp")}
        os.makedirs(self.env["TMPDIR"])
        for k in ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy", "CHROME"):
            if k in os.environ: self.env[k] = os.environ[k]
        shutil.copy(os.path.join(HERE, "sec-backup-check.sh"), os.path.join(self.home, "sec-backup-check.sh"))
    def run(self, script=SYNC, env=None, timeout=1800):
        e = dict(self.env); e.update(env or {})
        p = subprocess.run(["bash", script], capture_output=True, text=True, env=e, timeout=timeout, cwd=self.home)
        return p.returncode, p.stdout + p.stderr
    def fb(self):
        p = os.path.join(self.st, "fb.log"); return [json.loads(l) for l in open(p)] if os.path.exists(p) else []
    def head(self): return git("rev-parse", "HEAD", cwd=self.ds)
    def close(self): self.s1.shutdown(); self.s2.shutdown(); shutil.rmtree(self.base, ignore_errors=True)

def staging_only(calls):
    return all(c["quota"] == "darts-scorer-staging" and (c["argv"][0] in ("login:list", "projects:list")
               or ("--project" in c["argv"] and c["argv"][c["argv"].index("--project") + 1] == "darts-scorer-staging")) for c in calls)

def main():
    print(f"sec-sync.sh sha256 {hashlib.sha256(open(SYNC, 'rb').read()).hexdigest()}; APPROVED {APPROVED}")
    # 1. happy path (GOOGLE_CLOUD_QUOTA_PROJECT unset beforehand, as in a fresh Cloud Shell)
    W = World(); before = snapshot(W.bk); rc, out = W.run(env={"GOOGLE_CLOUD_QUOTA_PROJECT": ""})
    ok("happy path: SYNCED AND VERIFIED, exit 0, HEAD = approved, tree clean", rc == 0 and f"SYNCED AND VERIFIED: {APPROVED}" in out
       and W.head() == APPROVED and not git("status", "--porcelain", cwd=W.ds), out)
    ok("happy path: steps 1/7 … 7/7 all ran, four regression suites passed", all(f"{i}/7" in out for i in range(1, 8))
       and all(f"{t}: TOTAL" in out for t in ("test_preview_tools", "test_staging_rules", "test_deploy_preview", "test_backup_check")), out)
    calls = W.fb()
    ok("every Firebase CLI call: quota project darts-scorer-staging and --project darts-scorer-staging (login/projects:list take none)",
       calls and staging_only(calls), [c for c in calls if not staging_only([c])][:5])
    ok("nothing deployed (no deploy / hosting:channel:deploy call), only read commands",
       not os.path.exists(os.path.join(W.st, "DEPLOYED")) and {c["argv"][0] for c in calls} <= {"login:list", "projects:list", "database:instances:list", "hosting:channel:list", "database:get"},
       sorted({c["argv"][0] for c in calls}))
    ok("~/stg-backup unchanged by the whole sync (names, modes, sizes, mtimes, contents)", snapshot(W.bk) == before)
    ok("the preview was verified via the Firebase-resolved URL (…baol9ycz…) and the permanent site's headers were checked",
       f"   {PREVIEW}" in out and "RESULT: 0 failure(s)" in out, out[-1500:])
    W.close()

    def stopcase(name, world_kw=None, env=None, prep=None, expect=(), no_fb_after=None, script=SYNC):
        W = World(**(world_kw or {}))
        if prep: prep(W)
        h0 = W.head(); rc, out = W.run(script=script, env=env)
        calls = W.fb()
        good = rc != 0 and "STOP:" in out and "SYNCED AND VERIFIED" not in out and all(e in out for e in expect)
        if no_fb_after is not None: good = good and not [c for c in calls if c["argv"][0] in no_fb_after]
        ok(name, good and staging_only(calls) and not os.path.exists(os.path.join(W.st, "DEPLOYED")), (rc, out[-1200:]))
        W.close(); return h0
    stopcase("GOOGLE_CLOUD_QUOTA_PROJECT set to the production project: STOP before git or any Firebase call",
             env={"GOOGLE_CLOUD_QUOTA_PROJECT": "darts-scorer-c9db4"}, expect=("unset GOOGLE_CLOUD_QUOTA_PROJECT",),
             no_fb_after=("login:list", "projects:list", "database:get", "hosting:channel:list", "database:instances:list"))
    stopcase("live rules FINAL (not transitional): STOP at 5/7; preview not resolved", world_kw={"live": "final"},
             expect=("live rules are not transitional", "Phase B rules are live"))
    stopcase("live rules ORIGINAL: STOP at 5/7", world_kw={"live": "original"}, expect=("live rules are not transitional",))
    stopcase("original rules backup NOT sealed: STOP at 5/7 (status refuses; no seal created)", world_kw={"seal": False}, expect=("not sealed",))
    stopcase("origin branch not at the approved commit: STOP at 2/7, no merge", world_kw={"origin_at": "9044f1f981cd6a0d4dc269c150a84653307d81cd"},
             expect=("not the approved",))
    stopcase("dirty working tree: STOP at 1/7", prep=lambda W: open(os.path.join(W.ds, "STAGING.md"), "a").write("x"), expect=("not clean",))
    stopcase("~/sec-backup-check.sh differs from the approved scripts/sec-backup-check.sh: STOP at 3/7",
             prep=lambda W: open(os.path.join(W.home, "sec-backup-check.sh"), "a").write("# x\n"), expect=("differs from scripts/sec-backup-check.sh",))
    stopcase("preview host answers 404: STOP at 6/7 (verification), tests not run", world_kw={"preview_mode": "404"},
             expect=("preview verification failed",))
    # a failing regression test must stop the script (exit status not masked): approved commit = one with a failing test
    T = tempfile.mkdtemp(prefix="failcommit-"); s2 = os.path.join(T, "sec-sync-bad.sh")
    def adv(W):   # in the throw-away origin only: a child of the approved commit whose test_backup_check fails
        wt = os.path.join(W.base, "wt"); git("clone", "-q", "-b", BRANCH, W.origin, wt)
        tb = os.path.join(wt, "tests", "staging", "test_backup_check.py"); src = open(tb).read()
        open(tb, "w").write(src.replace("import fcntl", 'print("FAIL simulated failure"); print("TOTAL 0/1 PASS"); raise SystemExit(1)\nimport fcntl', 1))
        git("-c", "user.email=t@example.com", "-c", "user.name=t", "commit", "-q", "-am", "TEST ONLY: failing test", cwd=wt)
        git("push", "-q", "origin", BRANCH, cwd=wt); bad = git("rev-parse", "HEAD", cwd=wt)
        open(s2, "w").write(open(SYNC).read().replace(APPROVED, bad))
    stopcase("a regression test fails: STOP with its name and log (exit status not hidden by a pipe)", prep=adv, script=s2,
             expect=("test_backup_check failed",))
    shutil.rmtree(T, ignore_errors=True)
    print(f"TOTAL {sum(R)}/{len(R)} PASS"); sys.exit(0 if all(R) else 1)

if __name__ == "__main__":
    main()
