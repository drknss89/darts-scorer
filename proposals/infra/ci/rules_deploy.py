#!/usr/bin/env python3
"""Proposed location: .github/ci/rules_deploy.py on main (run only by the approval-gated job of
trusted-rules-deploy.yml; helpers also used by rules_attest.py). Realtime Database rules for ONE non-production
instance, in a single process.

  rules_deploy.py release --env sec|stg --target rules/database.rules.final.json --caller-dir caller --tested-sha256 HEX

1. environment -> project and instance from the trusted map (never from inputs); must match the caller ref.
2. the target must be the exact bytes the TRUSTED test job tested (hash from that job's output).
3. evidence of what must be live now, from GitHub deployment records of this environment, all pages, newest first.
   Each record's provenance is checked: its status log_url must point to a run of THIS repository whose
   referenced_workflows include trusted-rules-deploy.yml@refs/heads/main.
     success                       -> authoritative; stop scanning
     failure | error               -> unsuccessful (may have written before failing); collected
     in_progress | queued | pending | waiting (not this run) -> another deployment is running or stuck: STOP
     inactive before any success   -> inconsistent history: STOP
     any API failure               -> STOP (never treated as "no evidence")
   No success at all -> trusted baselines (rules-known-states.json).
4. live rules (3 reads) must equal that state. If they equal the target of a newer unsuccessful run, that run
   wrote before failing: if THIS run's target is the same content, this run completes it (no write, exit 0);
   otherwise STOP for the owner. Anything else: STOP, nothing written.
5. DURABLE RECOVERY EVIDENCE is written to the job summary BEFORE the write: run id/attempt, the before hash and
   its provenance (a git commit + path or a named baseline, i.e. content that is in the repository), the target hash.
   No rules text, no data, no token.
6. publish; the outcome is decided only by reading back (3 reads):
     == target -> exit 0 | == before -> exit 1 (verified unchanged) | anything else or unreadable -> exit 3:
     NOT RECOVERED / UNKNOWN STATE. There is NO automatic restore: a third state may be a legitimate concurrent change
     whose ownership cannot be established here. Recovery = owner decision, using the evidence from step 5.
Exit codes: 0 ok | 1 stopped, nothing written or verified unchanged | 3 unknown state after a write, act now
"""
import argparse, base64, hashlib, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_FULL = "drknss89/darts-scorer"
TRUSTED_RULES_WF = "drknss89/darts-scorer/.github/workflows/trusted-rules-deploy.yml"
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

def parse_tree(text):
    try: tree = json.loads(strip_comments(text))
    except ValueError as e: raise Stop("not valid rules JSON (%s)" % e.__class__.__name__)
    if not isinstance(tree, dict) or set(tree) != {"rules"} or not isinstance(tree["rules"], dict):
        raise Stop("not a rules document (must be exactly {\"rules\": {...}})")
    return tree

def canonical(text):
    return hashlib.sha256(json.dumps(parse_tree(text), sort_keys=True, separators=(",", ":")).encode()).hexdigest()

def try_canonical(text):
    try: return canonical(text)
    except Stop: return None

def http(method, url, token, body=None, headers=None):
    h = {"Authorization": "Bearer " + token} if token else {}
    h.update(headers or {})
    req = urllib.request.Request(url, data=body, method=method, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=30) as r: return r.status, r.read()
    except urllib.error.HTTPError as e: return e.code, b""
    except (urllib.error.URLError, OSError): return 0, b""   # timeout / reset: outcome unknown

def instance_url(env):
    base = ENVS[env]["instance"]
    tb = os.environ.get("RULES_TEST_BASE", "")
    if tb:  # tests only: a local mock, never a remote host
        if not re.fullmatch(r"http://127\.0\.0\.1:\d+", tb): raise Stop("RULES_TEST_BASE must be http://127.0.0.1:<port>")
        base = tb
    if any(f in base for f in FORBIDDEN): raise Stop("production refused")
    return base + "/.settings/rules.json"

def read_live(url, tok, tries=3):
    """(status, canonical hash or None, text or None)."""
    delay = float(os.environ.get("RULES_RETRY_DELAY", "3")); last = 0
    for i in range(tries):
        code, body = http("GET", url, tok); last = code
        if code == 200:
            text = body.decode("utf-8", "replace"); c = try_canonical(text)
            if c: return code, c, text
        if code in (401, 403): return code, None, None
        if i + 1 < tries: time.sleep(delay)
    return last, None, None

# ---------------- GitHub evidence ----------------
def gh(path, token, allow404=False):
    code, body = http("GET", API + path, token, headers={"Accept": "application/vnd.github+json"})
    if allow404 and code == 404: return None
    if code != 200: raise Stop("GitHub API %s returned HTTP %s (evidence unavailable)" % (path.split("?")[0], code))
    try: return json.loads(body)
    except ValueError: raise Stop("GitHub API %s returned unparseable data" % path.split("?")[0])

def gh_file(repo, path, sha, token, allow404=False):
    d = gh("/repos/%s/contents/%s?ref=%s" % (repo, urllib.parse.quote(path), sha), token, allow404)
    if d is None: return None
    if d.get("encoding") != "base64" or "content" not in d: raise Stop("cannot read %s at %s" % (path, sha[:12]))
    return base64.b64decode(d["content"]).decode("utf-8")

def deployed(env, repo, sha, token, must_exist):
    """The rules file a deployment at `sha` targeted. None only when deploy-target.json does not exist there (such a
    run had no valid target and cannot have written). API failures always raise."""
    raw = gh_file(repo, "rules/deploy-target.json", sha, token, allow404=not must_exist)
    if raw is None: return None
    try: tgt = json.loads(raw)
    except ValueError: raise Stop("deploy-target.json at %s is not JSON" % sha[:12])
    if tgt.get("env") != env or tgt.get("file") not in ALLOWED_TARGETS: raise Stop("deployment %s has an invalid deploy-target.json" % sha[:12])
    text = gh_file(repo, tgt["file"], sha, token)
    return {"sha": sha, "file": tgt["file"], "hash": canonical(text), "class": ALLOWED_TARGETS[tgt["file"]], "text": text}

def run_id_of(status):
    m = re.search(r"/actions/runs/(\d+)", status.get("log_url") or status.get("target_url") or "")
    return m.group(1) if m else None

def check_provenance(repo, token, rid, dep, state):
    """A deployment record counts only if GitHub Actions created it (not a person or app through the API), its status
    links to a run of this repository that used the trusted rules workflow on main, at the same commit, and - for a
    success - that run concluded successfully. Write access to the repository can create deployment records, so none
    of these fields is taken on trust alone."""
    if (dep.get("creator") or {}).get("login") != "github-actions[bot]": raise Stop("deployment %s was not created by GitHub Actions" % dep.get("id"))
    if not rid: raise Stop("deployment status has no run link: provenance unknown")
    run = gh("/repos/%s/actions/runs/%s" % (repo, rid), token)
    if (run.get("repository") or {}).get("full_name") != REPO_FULL: raise Stop("deployment run %s is not from this repository" % rid)
    if run.get("head_sha") != dep.get("sha"): raise Stop("deployment %s commit differs from its run's commit" % dep.get("id"))
    if state == "success" and run.get("conclusion") not in ("success", None):
        raise Stop("deployment %s says success but its run concluded %r" % (dep.get("id"), run.get("conclusion")))
    refs = [w.get("path", "") for w in run.get("referenced_workflows") or []]
    if not any(p == TRUSTED_RULES_WF + "@refs/heads/main" for p in refs):
        raise Stop("deployment run %s did not use %s@refs/heads/main" % (rid, TRUSTED_RULES_WF))

def history(env, repo, token):
    """(last_success or None, [unsuccessful newer ones]); see module docstring for the rules."""
    own = os.environ.get("GITHUB_RUN_ID"); page, newer = 1, []
    while True:
        deps = gh("/repos/%s/deployments?environment=%s&per_page=100&page=%d" % (repo, ENVS[env]["gh_env"], page), token)
        if not isinstance(deps, list): raise Stop("unexpected deployments response")
        for d in deps:  # newest first
            sts = gh("/repos/%s/deployments/%d/statuses?per_page=1" % (repo, d["id"]), token)
            if not isinstance(sts, list): raise Stop("unexpected statuses response")
            st = sts[0] if sts else {}; state = st.get("state", "none"); rid = run_id_of(st) if sts else None
            if own and rid == own: continue                                   # this run's own deployment
            if state == "success":
                check_provenance(repo, token, rid, d, state)
                return deployed(env, repo, d["sha"], token, must_exist=True), newer
            if state in ("failure", "error"):
                check_provenance(repo, token, rid, d, state)
                n = deployed(env, repo, d["sha"], token, must_exist=False)
                if n: newer.append(n)
            elif state in ("in_progress", "queued", "pending", "waiting", "none"):
                raise Stop("another %s deployment (%s, status %s) is running or incomplete; wait or resolve it first" % (ENVS[env]["gh_env"], d["sha"][:12], state))
            elif state == "inactive":
                raise Stop("an inactive deployment (%s) is newer than any successful one: inconsistent history, owner to resolve" % d["sha"][:12])
            else:
                raise Stop("unknown deployment status %r" % state)
        if len(deps) < 100: return None, newer
        page += 1

def last_success(env, repo, token, current_run_sha=None):
    s, _ = history(env, repo, token)
    return None if s is None else (s["sha"], s["file"], s["hash"])

def baselines(env):
    """{name: {"sha256", "class", "marker"(optional)}} from the trusted known-states file."""
    with open(os.path.join(HERE, "rules-known-states.json")) as f: ks = json.load(f)
    if ks.get("version") != 3: raise Stop("unknown known-states format")
    return ks[env]["baselines"]

def summary(lines):
    s = os.environ.get("GITHUB_STEP_SUMMARY")
    if s:
        with open(s, "a") as f: f.write("\n".join(lines) + "\n"); f.flush(); os.fsync(f.fileno())

# ---------------- release ----------------
def release(a):
    env = a.env; E = ENVS[env]
    if os.environ.get("GITHUB_REF") != E["branch"]: raise Stop("environment %s may only be released from %s" % (env, E["branch"]))
    if a.target not in ALLOWED_TARGETS: raise Stop("target %s not allowed" % a.target)
    path = os.path.join(a.caller_dir, a.target)
    if not os.path.isfile(path) or os.path.islink(path): raise Stop("target file missing or a link")
    raw = open(path, "rb").read()
    if hashlib.sha256(raw).hexdigest() != a.tested_sha256: raise Stop("target file is not the exact file the trusted tests ran on")
    text = raw.decode("utf-8")
    if any(f in text for f in FORBIDDEN): raise Stop("target mentions production")
    target_c = canonical(text)
    repo, gtok, tok = os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"], os.environ["ACCESS_TOKEN"]
    s, newer = history(env, repo, gtok)
    if s: expected = {"last successful deployment %s (%s)" % (s["sha"][:12], s["file"]): (s["hash"], "commit %s path %s" % (s["sha"], s["file"]))}
    else: expected = {"baseline " + n: (b["sha256"], "trusted baseline '%s'" % n) for n, b in baselines(env).items()}
    url = instance_url(env)
    code, before_c, _ = read_live(url, tok)
    if before_c is None:
        raise Stop("reading live rules failed (HTTP %s)%s. Nothing written." % (code, "; permission problem? do NOT widen permissions; report" if code in (401, 403) else ""))
    match = [k for k, v in expected.items() if v[0] == before_c]
    print("live rules before: %s (%s)" % (before_c[:16], match[0] if match else "UNKNOWN"))
    if not match:
        n = next((x for x in newer if x["hash"] == before_c), None)
        if n and n["hash"] == target_c:
            print("live rules already equal this run's target, written by the interrupted run %s; completing it (no write)" % n["sha"][:12])
            return {"before": before_c, "after": before_c, "state": "interrupted run %s completed" % n["sha"][:12], "changed": False}
        if n:
            raise Stop("live rules equal the target of an UNSUCCESSFUL newer run %s (%s): it wrote before failing. Nothing written; "
                       "the owner decides (re-run that commit to complete it, or deploy the previous file)." % (n["sha"][:12], n["file"]))
        raise Stop("live rules differ from every expected state; they changed outside this workflow. Nothing written.")
    if before_c == target_c:
        print("live rules already equal the target; nothing to publish")
        return {"before": before_c, "after": before_c, "state": match[0], "changed": False}
    summary(["#### Recovery evidence (written before the change)",
             "| | |", "|---|---|", "| Run | %s attempt %s |" % (os.environ.get("GITHUB_RUN_ID"), os.environ.get("GITHUB_RUN_ATTEMPT")),
             "| Before (live) | `%s` = %s; content: %s |" % (before_c, match[0], expected[match[0]][1]),
             "| Target | `%s` (`%s`) |" % (target_c, a.target), ""])
    wcode, _ = http("PUT", url, tok, text.encode("utf-8"), {"Content-Type": "application/json"})
    rcode, now_c, _ = read_live(url, tok)
    print("write HTTP %s; live after: %s" % (wcode, now_c[:16] if now_c else "UNREADABLE"))
    if now_c == target_c:
        if wcode != 200: print("note: write status %s, but the live rules read back equal the target" % wcode)
        print("published and verified: %s -> %s" % (before_c[:16], now_c[:16]))
        return {"before": before_c, "after": now_c, "state": match[0], "changed": True}
    if now_c == before_c:
        raise Stop("publish did not take effect (write HTTP %s); live rules verified UNCHANGED (%s)" % (wcode, before_c[:16]), 1)
    raise Stop("NOT RECOVERED / UNKNOWN STATE after the write: live rules are %s (read HTTP %s). Not restoring automatically "
               "(ownership of that state cannot be established). Owner: use the recovery evidence above (before = %s)."
               % (now_c[:16] if now_c else "UNREADABLE", rcode, before_c[:16]), 3)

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
        label = {1: "STOPPED (no change)", 3: "NOT RECOVERED: ACT NOW"}[e.code]
        print("%s: %s" % (label, e)); summary(head + ["**%s**: %s" % (label, e)]); return e.code
    summary(head + ["| | |", "|---|---|", "| Before | `%s` = %s |" % (r["before"], r["state"]), "| After | `%s` |" % r["after"],
                    "| Target | `%s` (tested sha256 `%s`) |" % (a.target, a.tested_sha256), "| Changed | %s |" % r["changed"]])
    return 0

if __name__ == "__main__":
    sys.exit(main())
