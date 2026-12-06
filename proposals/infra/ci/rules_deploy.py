#!/usr/bin/env python3
"""Proposed location: .github/ci/rules_deploy.py on main (run only by trusted-rules-deploy.yml; helpers also used by
rules_attest.py). Realtime Database rules for ONE non-production instance, in a single process.

  rules_deploy.py release --env sec|stg --target rules/database.rules.final.json --caller-dir caller --tested-sha256 HEX

Steps
  1. environment -> project and instance from the trusted map (never from inputs); must match the caller ref
  2. the target file must be the exact bytes the emulator tests ran on
  3. the state that must be live NOW is established from evidence: the file of the last SUCCESSFUL deployment of this
     environment (GitHub deployment records, all pages) or, if none, a trusted baseline (rules-known-states.json)
  4. live rules are read; they must equal (3). If they instead equal the target of a newer FAILED/cancelled run, the
     previous run was interrupted after writing: STOP with that diagnosis (owner decides). Anything else: STOP.
  5. publish; every outcome is resolved by READING the live rules again, never by trusting the write status:
       write OK or ambiguous (timeout, 5xx, network) -> re-read up to 3 times
       write rejected (4xx)                          -> re-read to confirm nothing changed
  6. live == target -> success. Live == before -> nothing changed. Otherwise or unreadable -> recovery: write the
     before text (proven to be a known state in step 4) and verify it by reading; only a verified read counts.

Exit codes: 0 published and verified (or already equal) | 1 stopped, live rules verified unchanged or no write made |
            2 publish failed, previous rules RESTORED and verified | 3 NOT RECOVERED: live state unknown or wrong, act now
Nothing is printed except hashes, state names and HTTP status codes: no rules text, no token.
Environment: ACCESS_TOKEN (database scope), GITHUB_TOKEN (deployments:read, contents:read), GITHUB_REPOSITORY,
             GITHUB_REF, GITHUB_RUN_ID, GITHUB_RUN_ATTEMPT, GITHUB_SHA. RULES_RETRY_DELAY (seconds, default 3).
"""
import argparse, base64, hashlib, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ENVS = {  # trusted map: the only place an instance is named
    "sec": {"project": "darts-scorer-security", "instance": "https://darts-scorer-security-default-rtdb.firebaseio.com",
            "gh_env": "sec-rules", "branch": "refs/heads/security-hardening-v1"},
    "stg": {"project": "darts-scorer-staging", "instance": "https://darts-scorer-staging-default-rtdb.firebaseio.com",
            "gh_env": "stg-rules", "branch": "refs/heads/staging/security-hardening-v1"},
}
ALLOWED_TARGETS = {"rules/database.rules.final.json": "final", "rules/database.rules.transitional.json": "transitional"}
FORBIDDEN = ("darts-scorer-c9db4", "1060133831533")
API = os.environ.get("GITHUB_API_URL", "https://api.github.com")

class Stop(Exception):
    def __init__(self, msg, code=1): super().__init__(msg); self.code = code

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

def try_canonical(text):
    try: return canonical(text)
    except Stop: return None

def http(method, url, token, body=None, headers=None):
    h = {"Authorization": "Bearer " + token}; h.update(headers or {})
    req = urllib.request.Request(url, data=body, method=method, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=30) as r: return r.status, r.read()
    except urllib.error.HTTPError as e: return e.code, b""
    except (urllib.error.URLError, OSError): return 0, b""   # timeout / reset / DNS: outcome unknown

def instance_url(env):
    base = ENVS[env]["instance"]
    tb = os.environ.get("RULES_TEST_BASE", "")
    if tb:  # tests only: a local mock, never a remote host
        if not re.fullmatch(r"http://127\.0\.0\.1:\d+", tb): raise Stop("RULES_TEST_BASE must be http://127.0.0.1:<port>")
        base = tb
    if any(f in base for f in FORBIDDEN): raise Stop("production refused")
    return base + "/.settings/rules.json"

def read_live(url, tok, tries=3):
    """(status, canonical hash or None, text or None). None after `tries` failed or malformed reads."""
    delay = float(os.environ.get("RULES_RETRY_DELAY", "3")); last = 0
    for i in range(tries):
        code, body = http("GET", url, tok); last = code
        if code == 200:
            text = body.decode("utf-8", "replace"); c = try_canonical(text)
            if c: return code, c, text
        if code in (401, 403): return code, None, None          # permission: retrying won't help
        if i + 1 < tries: time.sleep(delay)
    return last, None, None

# ---------------- GitHub evidence ----------------
def gh(path, token):
    code, body = http("GET", API + path, token, headers={"Accept": "application/vnd.github+json"})
    if code != 200: raise Stop("GitHub API %s returned HTTP %s (cannot establish the expected live rules)" % (path.split("?")[0], code))
    try: return json.loads(body)
    except ValueError: raise Stop("GitHub API %s returned unparseable data" % path.split("?")[0])

def gh_file(repo, path, sha, token):
    d = gh("/repos/%s/contents/%s?ref=%s" % (repo, urllib.parse.quote(path), sha), token)
    if d.get("encoding") != "base64" or "content" not in d: raise Stop("cannot read %s at %s" % (path, sha[:12]))
    return base64.b64decode(d["content"]).decode("utf-8")

def deployed_file(env, repo, sha, token):
    tgt = json.loads(gh_file(repo, "rules/deploy-target.json", sha, token))
    if tgt.get("env") != env or tgt.get("file") not in ALLOWED_TARGETS:
        raise Stop("deployment %s has an invalid deploy-target.json" % sha[:12])
    return tgt["file"], canonical(gh_file(repo, tgt["file"], sha, token))

def history(env, repo, token):
    """(last_success, newer_unsuccessful), each (sha, file, hash, class) or None. Pages through everything; any API
    failure -> Stop. newer_unsuccessful = newest failure/error/inactive deployment newer than the last success (a
    possibly interrupted run). The current run's own deployment is in_progress and therefore ignored."""
    page, newer = 1, None
    while True:
        deps = gh("/repos/%s/deployments?environment=%s&per_page=100&page=%d" % (repo, ENVS[env]["gh_env"], page), token)
        if not isinstance(deps, list): raise Stop("unexpected deployments response")
        for d in deps:  # newest first
            sts = gh("/repos/%s/deployments/%d/statuses?per_page=1" % (repo, d["id"]), token)
            if not isinstance(sts, list): raise Stop("unexpected statuses response")
            state = sts[0].get("state") if sts else "none"
            if state == "success":
                f, c = deployed_file(env, repo, d["sha"], token)
                return (d["sha"], f, c, ALLOWED_TARGETS[f]), newer
            if newer is None and state in ("failure", "error", "inactive"):
                try:
                    f, c = deployed_file(env, repo, d["sha"], token); newer = (d["sha"], f, c, ALLOWED_TARGETS[f])
                except Stop: pass   # a run without a valid target cannot have written rules
        if len(deps) < 100: return None, newer
        page += 1

def last_success(env, repo, token, current_run_sha=None):
    s, _ = history(env, repo, token)
    return None if s is None else s[:3]

def baselines(env):
    """{name: (hash, class)} from the trusted known-states file."""
    with open(os.path.join(HERE, "rules-known-states.json")) as f: ks = json.load(f)
    if ks.get("version") != 2: raise Stop("unknown known-states format")
    return {k: (v["sha256"], v["class"]) for k, v in ks[env]["baselines"].items()}

def expected_states(env, repo, token):
    """What may be live now ({name: (hash, class)}), plus the possibly interrupted newer run."""
    s, newer = history(env, repo, token)
    if s: return {"last successful deployment %s (%s)" % (s[0][:12], s[1]): (s[2], s[3])}, newer
    return {"baseline " + k: v for k, v in baselines(env).items()}, newer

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
    expected, newer = expected_states(env, repo, gtok)
    url = instance_url(env)
    code, before_c, before_text = read_live(url, tok)
    if before_c is None:
        raise Stop("reading live rules failed (HTTP %s)%s. Nothing written." % (
            code, "; permission problem? do NOT widen permissions; report" if code in (401, 403) else ""))
    match = [k for k, v in expected.items() if v[0] == before_c]
    print("live rules before: %s (%s)" % (before_c[:16], match[0] if match else "UNKNOWN"))
    if not match:
        if newer and newer[2] == before_c:
            raise Stop("live rules equal the target of an UNSUCCESSFUL newer run %s (%s): it was interrupted or failed after "
                       "writing. Nothing written; the owner decides whether to accept or restore that state." % (newer[0][:12], newer[1]))
        raise Stop("live rules differ from every expected state; they changed outside this workflow. Nothing written.")
    res = {"before": before_c, "state": match[0], "target": target_c}
    if before_c == target_c:
        print("live rules already equal the target; nothing to publish"); res.update(after=before_c, changed=False); return res
    wcode, _ = http("PUT", url, tok, text.encode("utf-8"), {"Content-Type": "application/json"})
    rcode, now_c, _ = read_live(url, tok)
    print("write HTTP %s; live after: %s" % (wcode, now_c[:16] if now_c else "UNREADABLE"))
    if now_c == target_c:
        if wcode != 200: print("note: write status %s, but the live rules read back equal the target" % wcode)
        print("published and verified: %s -> %s" % (before_c[:16], now_c[:16]))
        res.update(after=now_c, changed=True); return res
    if now_c == before_c:
        raise Stop("publish did not take effect (write HTTP %s); live rules verified UNCHANGED (%s)" % (wcode, before_c[:16]), 1)
    print("live state after the write is %s; restoring the previous rules" % (now_c[:16] if now_c else "UNREADABLE"))
    http("PUT", url, tok, before_text.encode("utf-8"), {"Content-Type": "application/json"})
    vcode, back_c, _ = read_live(url, tok)
    if back_c == before_c:
        raise Stop("publish failed; previous rules RESTORED and verified (%s)" % before_c[:16], 2)
    raise Stop("NOT RECOVERED: live rules are %s (HTTP %s), expected previous %s. Act now: restore manually."
               % (back_c[:16] if back_c else "UNREADABLE", vcode, before_c[:16]), 3)

def summary(lines):
    s = os.environ.get("GITHUB_STEP_SUMMARY")
    if s:
        with open(s, "a") as f: f.write("\n".join(lines) + "\n")

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["release"])
    ap.add_argument("--env", required=True, choices=list(ENVS))
    ap.add_argument("--target", required=True); ap.add_argument("--caller-dir", required=True)
    ap.add_argument("--tested-sha256", required=True)
    a = ap.parse_args(argv)
    head = ["### Database rules: %s (%s), run %s attempt %s, commit `%s`" % (a.env, ENVS[a.env]["instance"].split("//")[1],
            os.environ.get("GITHUB_RUN_ID"), os.environ.get("GITHUB_RUN_ATTEMPT"), os.environ.get("GITHUB_SHA"))]
    try:
        r = release(a)
    except Stop as e:
        label = {1: "STOPPED (no change)", 2: "FAILED, previous rules RESTORED (verified)", 3: "NOT RECOVERED: ACT NOW"}[e.code]
        print("%s: %s" % (label, e)); summary(head + ["**%s**: %s" % (label, e)]); return e.code
    summary(head + ["| | |", "|---|---|", "| Before | `%s` = %s |" % (r["before"], r["state"]), "| After | `%s` |" % r["after"],
                    "| Target | `%s` (tested sha256 `%s`) |" % (a.target, a.tested_sha256), "| Changed | %s |" % r["changed"]])
    return 0

if __name__ == "__main__":
    sys.exit(main())
