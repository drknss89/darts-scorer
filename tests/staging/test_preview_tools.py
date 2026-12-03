#!/usr/bin/env python3
"""Regression tests for scripts/preview-url.sh and scripts/verify-preview.sh (staging/security-hardening-v1).

Background: the Security V1 preview host is darts-scorer-staging--security-v1-baol9ycz.web.app (lower-case L after "bao").
It was mistranscribed as "...bao19ycz..." (digit 1) in hard-coded instructions, which made a verification run report 44
failures against a non-existent host. These tests make sure the URL comes from Firebase, is validated, and that a wrong
URL stops early with a clear message. A fake Firebase CLI and local stand-in hosts are used; nothing real is contacted.
"""
import datetime, functools, http.server, json, os, re, subprocess, sys, tempfile, threading

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
RESOLVE = os.path.join(ROOT, "scripts", "preview-url.sh")
VERIFY = os.path.join(ROOT, "scripts", "verify-preview.sh")
R = []
def ok(name, cond, detail=""):
    R.append(bool(cond)); print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  {str(detail)[:400]}"), flush=True)

FUT = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=10)).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
PAST = "2020-01-01T00:00:00Z"
GOOD = "https://darts-scorer-staging--security-v1-baol9ycz.web.app"
def chan(cid="security-v1", url=GOOD, site="darts-scorer-staging", proj=None, exp=FUT):
    name = (f"projects/{proj}/" if proj else "") + f"sites/{site}/channels/{cid}"
    return {"name": name, "url": url, "expireTime": exp}
LIVE = {"name": "sites/darts-scorer-staging/channels/live", "url": "https://darts-scorer-staging.web.app"}

def fake_cli(tmp, payload, rc=0, raw=None):
    """a fake `firebase` printing the given hosting:channel:list --json payload and logging its arguments"""
    p = os.path.join(tmp, "firebase"); log = os.path.join(tmp, "calls.log")
    body = raw if raw is not None else json.dumps(payload)
    open(p, "w").write(f"""#!/usr/bin/env python3
import os, sys
open({log!r}, "a").write(" ".join(sys.argv[1:]) + " quota=" + os.environ.get("GOOGLE_CLOUD_QUOTA_PROJECT", "") + "\\n")
sys.stdout.write({body!r}); sys.exit({rc})
""")
    os.chmod(p, 0o755); return p, log

def resolve(payload=None, rc=0, raw=None, args=(), env=None):
    with tempfile.TemporaryDirectory() as tmp:
        fb, log = fake_cli(tmp, payload, rc, raw)
        e = dict(os.environ, FIREBASE_BIN=fb); e.pop("GOOGLE_CLOUD_QUOTA_PROJECT", None); e.update(env or {})
        p = subprocess.run(["bash", RESOLVE, *args], capture_output=True, text=True, env=e, timeout=60)
        calls = open(log).read() if os.path.exists(log) else ""
    return p.returncode, p.stdout.strip(), p.stderr.strip(), calls

def ok_payload(*chs): return {"status": "success", "result": {"channels": list(chs)}}

def part_resolver():
    rc, out, err, calls = resolve(ok_payload(LIVE, chan()))
    ok("resolver: returns exactly the URL Firebase reports (…baol9ycz…, lower-case L), nothing else on stdout", rc == 0 and out == GOOD, (rc, out, err))
    ok("resolver: asks Firebase for project darts-scorer-staging, site darts-scorer-staging, JSON, with the staging quota project",
       "hosting:channel:list --project darts-scorer-staging --site darts-scorer-staging --json quota=darts-scorer-staging" in calls, calls)
    rc, out, _, _ = resolve(ok_payload(chan(url="https://darts-scorer-staging--security-v1-bao19ycz.web.app")))
    ok("resolver: never 'corrects' or guesses; it passes through whatever Firebase says", out.endswith("bao19ycz.web.app"))
    rc, out, _, _ = resolve(ok_payload(chan(proj="darts-scorer-staging")))
    ok("resolver: accepts the projects/darts-scorer-staging/sites/… name form", rc == 0 and out == GOOD)
    rc, out, _, _ = resolve(ok_payload(chan(cid="other", url="https://darts-scorer-staging--other-abcd1234.web.app")), args=("other",))
    ok("resolver: other channel ids work when asked for explicitly", rc == 0 and out.endswith("--other-abcd1234.web.app"))
    bad = [
        ("CLI exits non-zero", dict(payload=ok_payload(chan()), rc=1)),
        ("CLI output is not JSON", dict(raw="Error: HTTP 403")),
        ("CLI reports an error status", dict(payload={"status": "error", "error": "x"})),
        ("channel missing", dict(payload=ok_payload(LIVE))),
        ("two channels with that id", dict(payload=ok_payload(chan(), chan()))),
        ("channel on another site", dict(payload=ok_payload(chan(site="darts-scorer-c9db4")))),
        ("channel in another project", dict(payload=ok_payload(chan(proj="darts-scorer-c9db4")))),
        ("URL on another site (production project host)", dict(payload=ok_payload(chan(url="https://darts-scorer-c9db4--security-v1-baol9ycz.web.app")))),
        ("URL for another channel", dict(payload=ok_payload(chan(url="https://darts-scorer-staging--other-baol9ycz.web.app")))),
        ("URL not https", dict(payload=ok_payload(chan(url="http://darts-scorer-staging--security-v1-baol9ycz.web.app")))),
        ("URL with a path or extra host part", dict(payload=ok_payload(chan(url="https://darts-scorer-staging--security-v1-baol9ycz.web.app.evil.example/x")))),
        ("URL with upper-case hash", dict(payload=ok_payload(chan(url="https://darts-scorer-staging--security-v1-BAOL9YCZ.web.app")))),
        ("expired channel", dict(payload=ok_payload(chan(exp=PAST)))),
        ("invalid channel id argument", dict(payload=ok_payload(chan()), args=("Security_V1",))),
        ("'live' asked as a preview channel", dict(payload=ok_payload(LIVE), args=("live",))),
        ("a different GOOGLE_CLOUD_QUOTA_PROJECT already set", dict(payload=ok_payload(chan()), env={"GOOGLE_CLOUD_QUOTA_PROJECT": "darts-scorer-c9db4"})),
    ]
    for name, kw in bad:
        rc, out, err, _ = resolve(**kw)
        ok(f"resolver fails safely: {name} (non-zero exit, nothing on stdout, a reason on stderr)", rc != 0 and out == "" and err.startswith("preview-url:"), (rc, out, err))

class Q(http.server.SimpleHTTPRequestHandler):
    """stand-in host: serves a directory with Firebase-like headers, or 404 for every path (a non-existent site)"""
    def __init__(self, *a, root=None, mode="ok", robots="noindex", **k):
        self.mode, self.robots = mode, robots; super().__init__(*a, directory=root, **k)
    def do_GET(self):
        if self.mode == "404":
            self.send_response(404); self.end_headers(); self.wfile.write(b"Site Not Found"); return
        super().do_GET()
    def end_headers(self):
        p = self.path.split("?")[0]
        if self.mode != "404":
            if p.endswith((".html", ".js", ".webmanifest")) or p == "/": self.send_header("Cache-Control", "no-cache")
            if p.endswith((".png", ".webp")): self.send_header("Cache-Control", "public, max-age=3600")
            self.send_header("X-Robots-Tag", self.robots)
        super().end_headers()
    def log_message(self, *a): pass
def serve(root, mode="ok", robots="noindex"):
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Q, root=root, mode=mode, robots=robots))
    threading.Thread(target=s.serve_forever, daemon=True).start(); return s, s.server_address[1]

def verify(*args, env=None):
    e = dict(os.environ); e.pop("VERIFY_ALLOW_TEST_HOST", None); e.update(env or {})
    p = subprocess.run(["bash", VERIFY, *args], capture_output=True, text=True, env=e, timeout=300)
    return p.returncode, p.stdout + p.stderr

def part_verifier():
    rc, out = verify()
    ok("verifier: no URL and no --resolve → usage, exit 2 (there is no default URL any more)", rc == 2 and "usage" in out, out)
    for bad in ("https://drknss89.github.io/darts-scorer", "http://darts-scorer-staging--security-v1-baol9ycz.web.app",
                "https://darts-scorer-staging--security-v1-baol9ycz.web.app.evil.example", "https://darts-scorer-c9db4--security-v1-baol9ycz.web.app",
                "http://127.0.0.1:1"):
        rc, out = verify(bad)
        ok(f"verifier refuses a URL that isn't the staging site or a staging preview ({bad}) → exit 2, no checks run", rc == 2 and "PASS" not in out and "FAIL" not in out, out[-200:])
    dist = os.path.join(ROOT, "dist")
    if not os.path.isdir(dist): subprocess.run(["bash", os.path.join(ROOT, "scripts", "build-staging.sh")], check=True, capture_output=True)
    s404, p404 = serve(dist, mode="404")
    rc, out = verify(f"http://x--security-v1-bao19ycz.localhost:{p404}", env={"VERIFY_ALLOW_TEST_HOST": "1"})
    ok("verifier: a mistyped preview URL (host answers 404, like the 'bao19ycz' run) stops before any check with a clear message → exit 2, not 44 failures",
       rc == 2 and "Wrong, mistyped or expired preview URL" in out and out.count("FAIL") == 0, out[-300:])
    s, port = serve(dist)
    with tempfile.TemporaryDirectory() as tmp:
        fake = os.path.join(tmp, "resolver.sh"); open(fake, "w").write(f"#!/bin/bash\necho http://x--security-v1-baol9ycz.localhost:{port}\n")
        rc, out = verify("--resolve", env={"VERIFY_ALLOW_TEST_HOST": "1", "PREVIEW_RESOLVER": fake})
        ok("verifier --resolve: uses the resolver's URL and runs every check (0 failures on the approved build)",
           rc == 0 and "Resolved preview channel 'security-v1' via Firebase" in out and "RESULT: 0 failure(s)" in out and out.count("PASS") >= 50, out[-300:])
        failing = os.path.join(tmp, "fail.sh"); open(failing, "w").write("#!/bin/bash\necho 'preview-url: channel missing' >&2; exit 1\n")
        rc, out = verify("--resolve", env={"VERIFY_ALLOW_TEST_HOST": "1", "PREVIEW_RESOLVER": failing})
        ok("verifier --resolve: resolution failure stops before any check → exit 2", rc == 2 and "could not resolve" in out and "PASS" not in out, out)
    with tempfile.TemporaryDirectory() as tmp:
        # Deterministic in any environment (also Cloud Shell, where the real CLI could resolve and the real preview
        # would pass): the real scripts/preview-url.sh is pointed at a failing fake CLI, the override at a sentinel.
        sentinel = os.path.join(tmp, "sentinel.sh"); open(sentinel, "w").write("#!/bin/bash\necho http://sentinel--security-v1-zzzz9999.localhost:1\n")
        fb, _ = fake_cli(tmp, None, rc=1, raw="Error: not logged in")
        rc, out = verify("--resolve", env={"PREVIEW_RESOLVER": sentinel, "FIREBASE_BIN": fb})
    ok("verifier: PREVIEW_RESOLVER is ignored outside tests (real scripts/preview-url.sh is used; with a failing CLI it stops, exit 2)",
       "sentinel" not in out and rc == 2 and "could not resolve" in out, out[-300:])
    rc, out = verify(f"http://127.0.0.1:{port}", env={"VERIFY_ALLOW_TEST_HOST": "1"})
    ok("verifier: existing strict live-channel checks unchanged (preview headers on a live-style host fail X-Robots-Tag)", rc != 0 and "X-Robots-Tag 'noindex'" in out, out[-300:])
    s.shutdown(); s404.shutdown()

def part_lint():
    pat = re.compile(r"security-v1-[a-z0-9]{4,16}\.web\.app")
    hits = []
    for base, _, files in os.walk(ROOT):
        if any(x in base for x in ("/.git", "/node_modules", "/dist", "/tests/staging")): continue
        for f in files:
            if f.endswith((".sh", ".md", ".py", ".json", ".yml", ".html", ".js")):
                path = os.path.join(base, f)
                try: txt = open(path, encoding="utf-8", errors="ignore").read()
                except Exception: continue
                if pat.search(txt): hits.append(os.path.relpath(path, ROOT))
    ok("no hard-coded preview-channel URL anywhere in scripts, docs or served files (resolve it from Firebase instead)", not hits, hits)

def part_targeting():
    """Every Firebase CLI call in the owner's scripts targets darts-scorer-staging; quota project guarded; no gcloud
    project switch; no production project id anywhere in the scripts."""
    sd = os.path.join(ROOT, "scripts"); bad, guards = [], {}
    for f in sorted(os.listdir(sd)):
        if not f.endswith(".sh"): continue
        txt = open(os.path.join(sd, f)).read()
        fixed = re.search(r'^PROJECT="darts-scorer-staging"(;|$)', txt, re.M) is not None
        for i, line in enumerate(txt.splitlines(), 1):
            code = line.split(" #")[0]
            if code.lstrip().startswith("#"): continue
            m = re.search(r'"\$FB"\s+([a-z:]+)', code)
            if m and m.group(1) not in ("login:list", "projects:list") and not ('--project "$PROJECT"' in code and fixed):
                bad.append(f"{f}:{i}")
            if re.search(r"\bgcloud\s+config\s+set|firebase\s+use\b", code) or ("darts-scorer-c9db4" in code and "grep" not in code): bad.append(f"{f}:{i} (project switch / production id)")
        if "$FB" in txt: guards[f] = ('export GOOGLE_CLOUD_QUOTA_PROJECT="$PROJECT"' in txt and fixed)
    ok("every Firebase CLI call in scripts/*.sh names --project \"$PROJECT\" fixed to darts-scorer-staging (login:list/projects:list take none); no gcloud/firebase project switch; no production id (except in the build checks that refuse it)",
       not bad, bad)
    ok("every script that runs the Firebase CLI exports GOOGLE_CLOUD_QUOTA_PROJECT=darts-scorer-staging (and refuses another value)",
       guards and all(guards.values()), guards)

if __name__ == "__main__":
    part_resolver(); part_verifier(); part_lint(); part_targeting()
    print(f"TOTAL {sum(R)}/{len(R)} PASS"); sys.exit(0 if all(R) else 1)
