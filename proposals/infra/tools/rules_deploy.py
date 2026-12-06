#!/usr/bin/env python3
"""Proposed location: tools/rules_deploy.py (on security-hardening-v1 and staging/security-hardening-v1)

Realtime Database rules for the NON-PRODUCTION instances only, through the database REST API
(/.settings/rules.json) with the short-lived access token from Workload Identity Federation (env ACCESS_TOKEN,
never printed, never put in a URL).

  rules_deploy.py backup  --env sec|stg --out DIR          save the live rules (raw text + sha256) before any change
  rules_deploy.py deploy  --env sec|stg --file RULES.json  publish RULES.json (refuses unless a backup was taken in this run)
  rules_deploy.py verify  --env sec|stg --file RULES.json  live rules must equal RULES.json (parsed JSON equality)
  rules_deploy.py restore --env sec|stg --file BACKUP.txt  rollback: publish a saved backup (same checks as deploy)

The instance URL is fixed per environment here; production can never be named.
"""
import argparse, hashlib, json, os, re, sys, urllib.error, urllib.request

INSTANCES = {
    "sec": ("darts-scorer-security", "https://darts-scorer-security-default-rtdb.firebaseio.com"),
    "stg": ("darts-scorer-staging",  "https://darts-scorer-staging-default-rtdb.firebaseio.com"),
}
FORBIDDEN = ("darts-scorer-c9db4", "1060133831533")
MARK = os.path.join(os.environ.get("RUNNER_TEMP", "/tmp"), "rules-backup-taken")

def die(m): print("STOP:", m); sys.exit(1)

def strip_comments(t):
    """Rules may contain // and /* */ comments; remove them outside strings before parsing."""
    out, i, n, s = [], 0, len(t), None
    while i < n:
        ch = t[i]
        if s:
            out.append(ch)
            if ch == "\\" and i + 1 < n: out.append(t[i + 1]); i += 2; continue
            if ch == s: s = None
        elif ch in "\"'": s = ch; out.append(ch)
        elif t.startswith("//", i): i = t.find("\n", i); i = n if i < 0 else i; continue
        elif t.startswith("/*", i): j = t.find("*/", i + 2); i = n if j < 0 else j + 2; continue
        else: out.append(ch)
        i += 1
    return "".join(out)

def parse(t):
    return json.loads(strip_comments(t))

def call(method, url, body=None):
    tok = os.environ.get("ACCESS_TOKEN") or die("ACCESS_TOKEN not set")
    req = urllib.request.Request(url, data=body, method=method,
                                 headers={"Authorization": "Bearer " + tok, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")[:500]

def target(env):
    proj, base = INSTANCES[env]
    tb = os.environ.get("RULES_TEST_BASE", "")          # tests only: a local mock server, never a remote host
    if tb:
        if not re.fullmatch(r"http://127\.0\.0\.1:\d+", tb): die("RULES_TEST_BASE must be http://127.0.0.1:<port>")
        base = tb
    if any(f in base for f in FORBIDDEN): die("production instance refused")
    if os.environ.get("EXPECT_PROJECT") != proj: die(f"EXPECT_PROJECT must be {proj}")
    return proj, base + "/.settings/rules.json"

def get_live(url):
    code, text = call("GET", url)
    if code != 200: die(f"reading the live rules returned HTTP {code} (permission problem? do NOT widen permissions; report)")
    return text

def load_rules_file(path):
    if not os.path.isfile(path): die(f"{path} not found")
    text = open(path, encoding="utf-8").read()
    for f in FORBIDDEN:
        if f in text: die(f"{path} mentions production")
    try: tree = parse(text)
    except Exception as e: die(f"{path} is not valid rules JSON: {e}")
    if not isinstance(tree, dict) or "rules" not in tree: die(f"{path} has no top-level 'rules'")
    return text, tree

def publish(url, text):
    if not os.path.exists(MARK): die("no backup taken in this run; refusing to publish")
    code, resp = call("PUT", url, text.encode("utf-8"))
    if code != 200: die(f"publishing returned HTTP {code}: {resp[:200]}")
    print(f"published ({len(text)} bytes, sha256 {hashlib.sha256(text.encode()).hexdigest()})")

ap = argparse.ArgumentParser()
ap.add_argument("action", choices=["backup", "deploy", "verify", "restore"])
ap.add_argument("--env", required=True, choices=list(INSTANCES))
ap.add_argument("--file"); ap.add_argument("--out")
a = ap.parse_args()
proj, url = target(a.env)
print(f"{a.action}: {a.env} = {proj} ({url.split('/.settings')[0]})")

if a.action == "backup":
    live = get_live(url)
    os.makedirs(a.out, exist_ok=True)
    sha = hashlib.sha256(live.encode()).hexdigest()
    with open(os.path.join(a.out, f"{proj}-rules-before.txt"), "w", encoding="utf-8") as f: f.write(live)
    with open(os.path.join(a.out, f"{proj}-rules-before.sha256"), "w") as f: f.write(f"{sha}  {proj}-rules-before.txt\n")
    open(MARK, "w").write(sha)
    try: parse(live); parsed = "parses"
    except Exception: parsed = "does NOT parse as JSON (kept verbatim)"
    print(f"backup saved: {len(live)} bytes, sha256 {sha}, {parsed}")
elif a.action in ("deploy", "restore"):
    text, _ = load_rules_file(a.file)
    publish(url, text)
elif a.action == "verify":
    _, want = load_rules_file(a.file)
    live = get_live(url)
    try: got = parse(live)
    except Exception as e: die(f"live rules do not parse: {e}")
    if got != want: die("live rules differ from " + a.file)
    print(f"verified: live rules equal {a.file} (live sha256 {hashlib.sha256(live.encode()).hexdigest()})")
