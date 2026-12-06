#!/usr/bin/env python3
"""Proposed location: .github/ci/rules_deploy.py on main (run only by trusted-rules-deploy.yml).

Publishes Realtime Database rules to ONE non-production instance in a single process, so there is no marker file to
go stale and no window between the check and the write beyond one HTTP round trip:

  1. environment -> project and instance come from the trusted map below (never from inputs or the caller branch)
  2. the target file must hash to the exact bytes the emulator tests ran on (--tested-sha256)
  3. the rules expected to be live NOW are established from evidence, not assumed:
       a) the rules file deployed by the last SUCCESSFUL run of this environment (GitHub deployment record ->
          deploy-target.json and the rules file at that commit), or
       b) if no run ever succeeded, one of the trusted baseline states for this environment
  4. live rules are read and must equal (3) after canonicalisation; otherwise STOP with no write
     (live rules changed outside this workflow, or the record is incomplete)
  5. publish, read back, compare; on mismatch restore the exact pre-deploy text (already proven equal to a
     known state in step 4), read back again, and STOP
Nothing is printed except hashes, state names and HTTP status codes: no rules text, no token.

  rules_deploy.py release --env sec|stg --target rules/database.rules.final.json --caller-dir caller --tested-sha256 HEX
Environment: ACCESS_TOKEN (database scope, from WIF), GITHUB_TOKEN (deployments:read, contents:read),
             GITHUB_REPOSITORY, GITHUB_RUN_ID, GITHUB_RUN_ATTEMPT, GITHUB_SHA
"""
import argparse, base64, hashlib, json, os, re, sys, urllib.error, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ENVS = {  # trusted map: the only place an instance is named
    "sec": {"project": "darts-scorer-security", "instance": "https://darts-scorer-security-default-rtdb.firebaseio.com",
            "gh_env": "sec-rules", "branch": "refs/heads/security-hardening-v1"},
    "stg": {"project": "darts-scorer-staging", "instance": "https://darts-scorer-staging-default-rtdb.firebaseio.com",
            "gh_env": "stg-rules", "branch": "refs/heads/staging/security-hardening-v1"},
}
ALLOWED_TARGETS = {"rules/database.rules.final.json", "rules/database.rules.transitional.json"}
FORBIDDEN = ("darts-scorer-c9db4", "1060133831533")
API = os.environ.get("GITHUB_API_URL", "https://api.github.com")

class Stop(Exception): pass

def strip_comments(t):
    out, i, n, q = [], 0, len(t), None
    while i < n:
        ch = t[i]
        if q:
            out.append(ch)
            if ch == "\\" and i + 1 < n: out.append(t[i + 1]); i += 2; continue
            if ch == q: q = None
        elif ch in "\"'": q = ch; out.append(ch)
        elif t.startswith("//", i): j = t.find("\n", i); i = n if j < 0 else j; continue
        elif t.startswith("/*", i): j = t.find("*/", i + 2); i = n if j < 0 else j + 2; continue
        else: out.append(ch)
        i += 1
    return "".join(out)

def canonical(text):
    """sha256 of the parsed rules with sorted keys; raises Stop if not a rules document."""
    try: tree = json.loads(strip_comments(text))
    except ValueError as e: raise Stop("not valid rules JSON (%s)" % e.__class__.__name__)
    if not isinstance(tree, dict) or set(tree) != {"rules"} or not isinstance(tree["rules"], dict):
        raise Stop("not a rules document (must be exactly {\"rules\": {...}})")
    return hashlib.sha256(json.dumps(tree, sort_keys=True, separators=(",", ":")).encode()).hexdigest()

def http(method, url, token, body=None, headers=None):
    h = {"Authorization": "Bearer " + token}; h.update(headers or {})
    req = urllib.request.Request(url, data=body, method=method, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=30) as r: return r.status, r.read()
    except urllib.error.HTTPError as e: return e.code, b""
    except (urllib.error.URLError, OSError) as e: return 0, b""

def instance_url(env):
    base = ENVS[env]["instance"]
    tb = os.environ.get("RULES_TEST_BASE", "")
    if tb:  # tests only: a local mock, never a remote host
        if not re.fullmatch(r"http://127\.0\.0\.1:\d+", tb): raise Stop("RULES_TEST_BASE must be http://127.0.0.1:<port>")
        base = tb
    if any(f in base for f in FORBIDDEN): raise Stop("production refused")
    return base + "/.settings/rules.json"

# ---------------- GitHub evidence of the last successful deployment ----------------
def gh(path, token):
    url = API + path
    code, body = http("GET", url, token, headers={"Accept": "application/vnd.github+json"})
    if code != 200: raise Stop("GitHub API %s returned HTTP %s (cannot establish the expected live rules)" % (path.split("?")[0], code))
    try: return json.loads(body)
    except ValueError: raise Stop("GitHub API %s returned unparseable data" % path.split("?")[0])

def gh_file(repo, path, sha, token):
    d = gh("/repos/%s/contents/%s?ref=%s" % (repo, urllib.parse.quote(path), sha), token)
    if d.get("encoding") != "base64" or "content" not in d: raise Stop("cannot read %s at %s" % (path, sha[:12]))
    return base64.b64decode(d["content"]).decode("utf-8")

def last_success(env, repo, token, current_run_sha):
    """(sha, target_path, canonical_hash) of the newest deployment of this environment whose latest status is
    'success', or None if there has never been one. Pages through all deployments; any API failure -> Stop."""
    page = 1
    while True:
        deps = gh("/repos/%s/deployments?environment=%s&per_page=100&page=%d" % (repo, ENVS[env]["gh_env"], page), token)
        if not isinstance(deps, list): raise Stop("unexpected deployments response")
        for d in deps:  # newest first
            sts = gh("/repos/%s/deployments/%d/statuses?per_page=1" % (repo, d["id"]), token)
            if not isinstance(sts, list): raise Stop("unexpected statuses response")
            if sts and sts[0].get("state") == "success":
                tgt = json.loads(gh_file(repo, "rules/deploy-target.json", d["sha"], token))
                if tgt.get("env") != env or tgt.get("file") not in ALLOWED_TARGETS:
                    raise Stop("last successful deployment %s has an invalid deploy-target.json" % d["sha"][:12])
                text = gh_file(repo, tgt["file"], d["sha"], token)
                return d["sha"], tgt["file"], canonical(text)
        if len(deps) < 100: return None
        page += 1

def baselines(env):
    with open(os.path.join(HERE, "rules-known-states.json")) as f: ks = json.load(f)
    if ks.get("version") != 1: raise Stop("unknown known-states format")
    return ks[env]["baselines"]

# ---------------- release ----------------
def release(a):
    env = a.env; E = ENVS[env]
    if os.environ.get("GITHUB_REF") != E["branch"]: raise Stop("environment %s may only be released from %s" % (env, E["branch"]))
    if a.target not in ALLOWED_TARGETS: raise Stop("target %s not allowed" % a.target)
    path = os.path.join(a.caller_dir, a.target)
    if not os.path.isfile(path) or os.path.islink(path): raise Stop("target file missing or a link")
    raw = open(path, "rb").read()
    if hashlib.sha256(raw).hexdigest() != a.tested_sha256: raise Stop("target file is not the exact file the tests ran on")
    text = raw.decode("utf-8")
    if any(f in text for f in FORBIDDEN): raise Stop("target mentions production")
    target_c = canonical(text)
    repo, gtok, tok = os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"], os.environ["ACCESS_TOKEN"]
    prev = last_success(env, repo, gtok, os.environ.get("GITHUB_SHA"))
    if prev: expected = {"last successful deployment %s (%s)" % (prev[0][:12], prev[1]): prev[2]}
    else: expected = {"baseline " + k: v for k, v in baselines(env).items()}
    url = instance_url(env)
    code, body = http("GET", url, tok)
    if code != 200: raise Stop("reading live rules returned HTTP %s (permission problem? do NOT widen permissions; report)" % code)
    before_text = body.decode("utf-8"); before_c = canonical(before_text)
    match = [k for k, v in expected.items() if v == before_c]
    print("live rules before: %s (%s)" % (before_c[:16], match[0] if match else "UNKNOWN"))
    if not match: raise Stop("live rules differ from every expected state; they changed outside this workflow. Nothing written.")
    if before_c == target_c:
        print("live rules already equal the target; nothing to publish"); return {"before": before_c, "after": before_c, "state": match[0], "changed": False}
    code, _ = http("PUT", url, tok, text.encode("utf-8"), {"Content-Type": "application/json"})
    if code != 200: raise Stop("publishing returned HTTP %s; live rules unchanged or unknown, check with a re-run (read-only first)" % code)
    code, body = http("GET", url, tok)
    after_c = canonical(body.decode("utf-8")) if code == 200 else None
    if after_c != target_c:
        rc, _ = http("PUT", url, tok, before_text.encode("utf-8"), {"Content-Type": "application/json"})
        vc, vb = http("GET", url, tok)
        restored = vc == 200 and canonical(vb.decode("utf-8")) == before_c
        raise Stop("verification failed after publish; restore of the previous rules %s" % ("SUCCEEDED" if restored else "FAILED: act now"))
    print("published and verified: %s -> %s" % (before_c[:16], after_c[:16]))
    return {"before": before_c, "after": after_c, "state": match[0], "changed": True}

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["release"])
    ap.add_argument("--env", required=True, choices=list(ENVS))
    ap.add_argument("--target", required=True); ap.add_argument("--caller-dir", required=True)
    ap.add_argument("--tested-sha256", required=True)
    a = ap.parse_args(argv)
    try:
        r = release(a)
    except Stop as e:
        print("STOP:", e); return 1
    s = os.environ.get("GITHUB_STEP_SUMMARY")
    if s:
        with open(s, "a") as f:
            f.write("### Database rules: %s (%s)\n| | |\n|---|---|\n" % (a.env, ENVS[a.env]["instance"].split("//")[1]))
            f.write("| Run | %s attempt %s, commit `%s` |\n" % (os.environ.get("GITHUB_RUN_ID"), os.environ.get("GITHUB_RUN_ATTEMPT"), os.environ.get("GITHUB_SHA")))
            f.write("| Before | `%s` = %s |\n| After | `%s` |\n| Target | `%s` (tested sha256 `%s`) |\n" % (r["before"], r["state"], r["after"], a.target, a.tested_sha256))
    return 0

if __name__ == "__main__":
    sys.exit(main())
