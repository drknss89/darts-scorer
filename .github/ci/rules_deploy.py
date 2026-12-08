#!/usr/bin/env python3
"""Proposed location: .github/ci/rules_deploy.py on main. Realtime Database rules for ONE non-production instance.
Run only by trusted-rules-deploy.yml (approval-gated job); helpers also used by rules_attest.py and deploy_monitor.py.

  prepare --env E --target F --caller-dir D --tested-sha256 H --out evidence.json      (NO credential; GitHub API only)
  release --env E --target F --caller-dir D --tested-sha256 H --evidence evidence.json --evidence-digest X --outcome outcome.json
  verify  --env E                                                                      (integrity check, read-only)

prepare: decides which live states the write may start from ("before candidates"), from trusted evidence only, and
  writes the pre-write evidence (evidence.py) which the workflow signs, persists and verifies BEFORE the credential.
    * GitHub deployment records of this environment, all pages, newest first, provenance-checked (created by GitHub
      Actions; status links to a run of this repository, at the same commit, that used trusted-rules-deploy.yml on
      main; run attempt resolved through the jobs API, so a re-run never mistakes an earlier attempt for itself):
        success -> authoritative, stop | failure/error -> its signed evidence decides (below) |
        in_progress/queued/pending/waiting/no status (another run or attempt) -> STOP | inactive first -> STOP
    * unsuccessful run with signed pre-write evidence: outcome ok -> authoritative (its target) | unchanged/rejected
      -> no effect | unresolved/unknown/no outcome -> UNRESOLVED WRITE, unless rules-resolutions.json (main, owner
      PR) records a decision for that run attempt. Unsuccessful run without pre-write evidence: it never had the
      credential, so it cannot have written.
    * UNRESOLVED writes block every deployment except one with the SAME target (completing it). No automatic overwrite.
    * no authoritative record: owner-reviewed baselines (rules-known-states.json); plus owner-authorized
      'accept_live' states (rules-resolutions.json, D6 reconciliation).
release: re-derives the same plan (STOP if it changed), checks the evidence is the published one for this run,
  then (credential) reads the live rules: they must equal a before candidate. Writes, then RECONCILES with bounded
  re-reads (RECONCILE_READS x RECONCILE_DELAY s) and writes outcome.json for signing:
     == target -> ok, exit 0
     == before after a DEFINITIVE rejection (HTTP 400/401/403/404/412) -> rejected, exit 1
     == before after a timeout / 5xx / no answer -> UNRESOLVED (a delayed write may still apply), exit 4
     anything else or unreadable -> UNKNOWN, exit 3
  Never restores, never overwrites a state it cannot attribute. Recovery = owner decision (resolutions file).
verify: credentialed read, compare the COMPLETE canonical rules with the authoritative / accepted state; reports
  hashes and marker consistency only. Never writes. This is the complete-integrity check that the credential-free
  marker probe cannot give.
Exit codes: 0 ok | 1 stopped (nothing written) or verified rejected | 3 unknown state | 4 unresolved write
"""
import argparse, base64, hashlib, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import evidence as EV, rules_marker as MK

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
DEFINITIVE = (400, 401, 403, 404, 412)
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

def _no_dups(pairs):
    keys = [k for k, _ in pairs]
    if len(keys) != len(set(keys)): raise ValueError("duplicate key")
    return dict(pairs)

def parse_tree(text):
    """Strict: duplicate keys are refused (parsers disagree on which one wins, so a hash would not be meaningful)."""
    try: tree = json.loads(strip_comments(text), object_pairs_hook=_no_dups)
    except ValueError as e: raise Stop("not valid rules JSON or duplicate keys (%s)" % e.__class__.__name__)
    if not isinstance(tree, dict) or set(tree) != {"rules"} or not isinstance(tree["rules"], dict):
        raise Stop("not a rules document (must be exactly {\"rules\": {...}})")
    return tree

def canonical(text):
    return hashlib.sha256(json.dumps(parse_tree(text), sort_keys=True, separators=(",", ":")).encode()).hexdigest()

def try_canonical(text):
    try: return canonical(text)
    except Stop: return None

def http(method, url, token, body=None, headers=None, timeout=30):
    h = {"Authorization": "Bearer " + token} if token else {}
    h.update(headers or {})
    req = urllib.request.Request(url, data=body, method=method, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r: return r.status, r.read()
    except urllib.error.HTTPError as e: return e.code, b""
    except (urllib.error.URLError, OSError): return 0, b""   # timeout / reset: outcome unknown

def test_mode():
    tb = os.environ.get("RULES_TEST_BASE", "")
    if tb and not re.fullmatch(r"http://127\.0\.0\.1:\d+", tb): raise Stop("RULES_TEST_BASE must be http://127.0.0.1:<port>")
    return tb

def instance_base(env):
    base = test_mode() or ENVS[env]["instance"]
    if any(f in base for f in FORBIDDEN): raise Stop("production refused")
    return base

def instance_url(env): return instance_base(env) + "/.settings/rules.json"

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

def at_commit(env, repo, sha, file, token, want_hash=None):
    if file not in ALLOWED_TARGETS: raise Stop("record names a file outside the allowlist")
    text = gh_file(repo, file, sha, token); h = canonical(text)
    if want_hash and h != want_hash: raise Stop("file at %s does not match its signed evidence" % sha[:12])
    return {"sha": sha, "file": file, "hash": h, "class": ALLOWED_TARGETS[file], "text": text}

def deployed(env, repo, sha, token):
    raw = gh_file(repo, "rules/deploy-target.json", sha, token)
    try: tgt = json.loads(raw, object_pairs_hook=_no_dups)
    except ValueError: raise Stop("deploy-target.json at %s is not JSON" % sha[:12])
    if tgt.get("env") != env or tgt.get("file") not in ALLOWED_TARGETS: raise Stop("deployment %s has an invalid deploy-target.json" % sha[:12])
    return at_commit(env, repo, sha, tgt["file"], token)

def run_link(status):
    m = re.search(r"/actions/runs/(\d+)(?:/job/(\d+))?", status.get("log_url") or status.get("target_url") or "")
    return (m.group(1), m.group(2)) if m else (None, None)

def provenance(repo, token, rid, jid, dep, state):
    """Counted only if GitHub Actions created the record, its status links to a run (and job) of this repository at
    the same commit that used the trusted rules workflow on main, and (success) that run did not conclude otherwise.
    Returns the run attempt of the linked job."""
    if (dep.get("creator") or {}).get("login") != "github-actions[bot]": raise Stop("deployment %s was not created by GitHub Actions" % dep.get("id"))
    if not rid or not jid: raise Stop("deployment status has no run/job link: provenance unknown")
    run = gh("/repos/%s/actions/runs/%s" % (repo, rid), token)
    if (run.get("repository") or {}).get("full_name") != REPO_FULL: raise Stop("deployment run %s is not from this repository" % rid)
    if run.get("head_sha") != dep.get("sha"): raise Stop("deployment %s commit differs from its run's commit" % dep.get("id"))
    if not any(w.get("path", "") == TRUSTED_RULES_WF + "@refs/heads/main" for w in run.get("referenced_workflows") or []):
        raise Stop("deployment run %s did not use %s@refs/heads/main" % (rid, TRUSTED_RULES_WF))
    if state == "success" and run.get("conclusion") not in ("success", None):
        raise Stop("deployment %s says success but its run concluded %r" % (dep.get("id"), run.get("conclusion")))
    job = gh("/repos/%s/actions/jobs/%s" % (repo, jid), token)
    if str(job.get("run_id")) != str(rid) or not isinstance(job.get("run_attempt"), int): raise Stop("deployment job %s malformed" % jid)
    return job["run_attempt"]

def resolutions(env):
    with open(os.path.join(HERE, "rules-resolutions.json")) as f: r = json.load(f, object_pairs_hook=_no_dups)
    if r.get("version") != 1: raise Stop("unknown rules-resolutions format")
    return r[env]

def history(env, repo, token):
    """{'authoritative': record|None, 'unresolved': [record + evidence], 'source': str}. Any API failure raises."""
    own = (os.environ.get("GITHUB_RUN_ID"), os.environ.get("GITHUB_RUN_ATTEMPT")); page = 1; unresolved = []
    res = resolutions(env)["runs"]
    while True:
        deps = gh("/repos/%s/deployments?environment=%s&per_page=100&page=%d" % (repo, ENVS[env]["gh_env"], page), token)
        if not isinstance(deps, list): raise Stop("unexpected deployments response")
        for d in deps:  # newest first
            sts = gh("/repos/%s/deployments/%d/statuses?per_page=1" % (repo, d["id"]), token)
            if not isinstance(sts, list): raise Stop("unexpected statuses response")
            st = sts[0] if sts else {}; state = st.get("state", "none"); rid, jid = run_link(st) if sts else (None, None)
            if state == "none": raise Stop("a %s deployment (%s) has no status yet: running or incomplete" % (ENVS[env]["gh_env"], d["sha"][:12]))
            attempt = provenance(repo, token, rid, jid, d, state)
            if (rid, str(attempt)) == own: continue                           # this run attempt's own record
            if state == "success":
                return {"authoritative": dict(deployed(env, repo, d["sha"], token), source="deployment %s (run %s/%s)" % (d["id"], rid, attempt)),
                        "unresolved": unresolved}
            if state in ("in_progress", "queued", "pending", "waiting"):
                raise Stop("another %s deployment (%s, run %s attempt %s, %s) is running or waiting; wait or resolve it first"
                           % (ENVS[env]["gh_env"], d["sha"][:12], rid, attempt, state))
            if state == "inactive":
                raise Stop("an inactive deployment (%s) is newer than any successful one: inconsistent history, owner to resolve" % d["sha"][:12])
            if state not in ("failure", "error"): raise Stop("unknown deployment status %r" % state)
            recs = EV.records(env, rid, attempt, d["sha"], token)
            if "pre-write" not in recs: continue                              # never had the credential: cannot have written
            pre = recs["pre-write"]; out = recs.get("outcome")
            key = "%s/%s" % (rid, attempt); dec = (res.get(key) or {}).get("decision")
            rec = dict(at_commit(env, repo, d["sha"], pre["target_file"], token, pre["target_sha256"]), run=rid, attempt=attempt,
                       before=[c["sha256"] for c in pre["before_candidates"]], outcome=(out or {}).get("state", "missing"))
            if dec == "abandoned": continue
            if dec == "completed" or (out and out["state"] == "ok"):
                rec["source"] = "signed outcome of run %s" % key if not dec else "owner resolution for run %s" % key
                return {"authoritative": rec, "unresolved": unresolved}
            if dec is not None: raise Stop("unknown resolution %r for run %s" % (dec, key))
            if out and out["state"] in ("unchanged", "rejected"): continue
            unresolved.append(rec)
        if len(deps) < 100: return {"authoritative": None, "unresolved": unresolved}
        page += 1

def baselines(env):
    with open(os.path.join(HERE, "rules-known-states.json")) as f: ks = json.load(f, object_pairs_hook=_no_dups)
    if ks.get("version") != 3: raise Stop("unknown known-states format")
    return ks[env]["baselines"]

def plan(env, repo, token, target_c):
    """Ordered before candidates [{name, sha256, provenance}] the write may start from; STOP on unresolved conflicts."""
    h = history(env, repo, token)
    if h["unresolved"]:
        bad = [u for u in h["unresolved"] if u["hash"] != target_c]
        if bad:
            raise Stop("UNRESOLVED rules write by run %s (outcome %s, target %s): only a deployment of that same target may run; "
                       "otherwise the owner records a decision in rules-resolutions.json" % (bad[0]["run"] + "/" + str(bad[0]["attempt"]), bad[0]["outcome"], bad[0]["file"]))
        u = h["unresolved"][0]
        cands = [{"name": "unresolved run %s/%s before-state" % (u["run"], u["attempt"]), "sha256": b, "provenance": "signed pre-write evidence of run %s/%s" % (u["run"], u["attempt"])} for b in sorted(set(x for v in h["unresolved"] for x in v["before"]))]
        cands.append({"name": "unresolved run target (same as this target)", "sha256": target_c, "provenance": "commit %s path %s" % (u["sha"], u["file"])})
        return cands, h
    if h["authoritative"]:
        a = h["authoritative"]
        cands = [{"name": a["source"], "sha256": a["hash"], "provenance": "commit %s path %s" % (a["sha"], a["file"])}]
    else:
        cands = [{"name": "baseline " + n, "sha256": b["sha256"], "provenance": "trusted baseline '%s'" % n} for n, b in baselines(env).items()]
    for x in resolutions(env)["accept_live"]:
        cands.append({"name": "owner-accepted live state (%s)" % x.get("note", ""), "sha256": x["sha256"], "provenance": "rules-resolutions.json on main"})
    return cands, h

def summary(lines):
    s = os.environ.get("GITHUB_STEP_SUMMARY")
    if s:
        with open(s, "a") as f: f.write("\n".join(lines) + "\n")

# ---------------- actions ----------------
def check_target(a):
    env = a.env; E = ENVS[env]
    if os.environ.get("GITHUB_REF") != E["branch"]: raise Stop("environment %s may only be released from %s" % (env, E["branch"]))
    if os.environ.get("GITHUB_EVENT_NAME", "push") != "push": raise Stop("writes only on push (dispatch = integrity check only)")
    if a.target not in ALLOWED_TARGETS: raise Stop("target %s not allowed" % a.target)
    path = os.path.join(a.caller_dir, a.target)
    if not os.path.isfile(path) or os.path.islink(path): raise Stop("target file missing or a link")
    raw = open(path, "rb").read()
    if hashlib.sha256(raw).hexdigest() != a.tested_sha256: raise Stop("target file is not the exact file the trusted tests ran on")
    text = raw.decode("utf-8")
    if any(f in text for f in FORBIDDEN): raise Stop("target mentions production")
    tree = parse_tree(text)
    if env == "stg" and not MK.marker_of(tree): raise Stop("staging rules must carry a valid version marker")
    return text, canonical(text)

def pre_evidence(a, target_c, cands):
    return {"kind": "pre-write", "env": a.env, "run_id": os.environ["GITHUB_RUN_ID"], "run_attempt": int(os.environ["GITHUB_RUN_ATTEMPT"]),
            "trusted_sha": os.environ["TRUSTED_SHA"], "commit": os.environ["GITHUB_SHA"], "target_file": a.target,
            "target_sha256": target_c, "before_candidates": cands}

def prepare(a):
    _, target_c = check_target(a)
    cands, _ = plan(a.env, os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"], target_c)
    dg = EV.write(a.out, pre_evidence(a, target_c, cands))
    print("pre-write evidence %s: target %s, %d permitted before-state(s): %s" % (dg[:16], target_c[:16], len(cands), "; ".join(c["name"] for c in cands)))
    return 0

def reconcile(url, tok, target_c, before_c):
    n, d = int(os.environ.get("RECONCILE_READS", "6")), float(os.environ.get("RECONCILE_DELAY", "10")); last = None
    for i in range(n):
        _, now_c, _ = read_live(url, tok); last = now_c
        if now_c == target_c: return now_c
        if i + 1 < n: time.sleep(d)
    return last

def release(a):
    text, target_c = check_target(a)
    repo, gtok, tok = os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"], os.environ["ACCESS_TOKEN"]
    raw = open(a.evidence, "rb").read()
    if hashlib.sha256(raw).hexdigest() != a.evidence_digest: raise Stop("evidence file is not the published, verified one")
    ev = EV.validate(json.loads(raw))
    cands, _ = plan(a.env, repo, gtok, target_c)
    if ev != pre_evidence(a, target_c, cands): raise Stop("history or target changed since the evidence was recorded; nothing written")
    allowed = {c["sha256"]: c["name"] for c in cands}
    url = instance_url(a.env)
    code, before_c, _ = read_live(url, tok)
    if before_c is None:
        raise Stop("reading live rules failed (HTTP %s)%s. Nothing written." % (code, "; permission problem? do NOT widen permissions; report" if code in (401, 403) else ""))
    print("live rules before: %s (%s)" % (before_c[:16], allowed.get(before_c, "NOT A PERMITTED BEFORE-STATE")))
    outcome = {"kind": "outcome", "env": a.env, "run_id": ev["run_id"], "run_attempt": ev["run_attempt"], "trusted_sha": ev["trusted_sha"],
               "commit": ev["commit"], "pre_digest": a.evidence_digest, "after_sha256": None, "write_status": None}
    if before_c not in allowed:
        raise Stop("live rules differ from every permitted before-state; they changed outside this workflow or by an unresolved write. Nothing written.")
    if before_c == target_c:
        EV.write(a.outcome, dict(outcome, state="ok", after_sha256=before_c, write_status=0))
        print("live rules already equal the target; nothing to publish"); return before_c, before_c, False
    wcode, _ = http("PUT", url, tok, text.encode("utf-8"), {"Content-Type": "application/json"})
    now_c = reconcile(url, tok, target_c, before_c)
    def done(state, code_=1, msg=""):
        EV.write(a.outcome, dict(outcome, state=state, after_sha256=now_c, write_status=wcode))
        if state != "ok": raise Stop(msg, code_)
    print("write HTTP %s; live after reconciliation: %s" % (wcode, now_c[:16] if now_c else "UNREADABLE"))
    if now_c == target_c:
        done("ok"); print("published and verified: %s -> %s" % (before_c[:16], now_c[:16])); return before_c, now_c, True
    if now_c == before_c and wcode in DEFINITIVE:
        done("rejected", 1, "publish REJECTED (HTTP %s); live rules verified unchanged (%s)" % (wcode, before_c[:16]))
    if now_c == before_c:
        done("unresolved", 4, "UNRESOLVED WRITE: no definitive answer (HTTP %s) and the rules still read as before after %s re-reads; "
             "a delayed write may still apply. Further deployments of other targets are blocked until the owner records a decision "
             "in rules-resolutions.json (run %s/%s)." % (wcode, os.environ.get("RECONCILE_READS", "6"), ev["run_id"], ev["run_attempt"]))
    done("unknown", 3, "NOT RECOVERED / UNKNOWN STATE after the write: live rules are %s. Not restoring automatically (ownership cannot "
         "be established). Owner: use the signed evidence (permitted before-states, target) and record a decision." % (now_c[:16] if now_c else "UNREADABLE"))

def verify_live(a):
    repo, gtok, tok = os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"], os.environ["ACCESS_TOKEN"]
    h = history(a.env, repo, gtok)
    cands = {}
    if h["authoritative"]: cands[h["authoritative"]["hash"]] = h["authoritative"]["source"]
    else: cands.update({b["sha256"]: "baseline " + n for n, b in baselines(a.env).items()})
    for x in resolutions(a.env)["accept_live"]: cands[x["sha256"]] = "owner-accepted live state"
    code, live_c, text = read_live(instance_url(a.env), tok)
    if live_c is None: raise Stop("reading live rules failed (HTTP %s); do NOT widen permissions" % code)
    mk = MK.marker_of(parse_tree(text))
    lines = ["### Rules integrity check: %s" % a.env, "| | |", "|---|---|", "| Live (complete, canonical) | `%s` |" % live_c,
             "| Matches | %s |" % cands.get(live_c, "**NOTHING EXPECTED**"), "| Marker in live rules | %s |" % (mk or "none or inconsistent"),
             "| Unresolved writes | %s |" % (", ".join("%s/%s" % (u["run"], u["attempt"]) for u in h["unresolved"]) or "none")]
    summary(lines); print("\n".join(lines))
    return 0 if live_c in cands and not h["unresolved"] else 1

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["prepare", "release", "verify"])
    ap.add_argument("--env", required=True, choices=list(ENVS))
    ap.add_argument("--target"); ap.add_argument("--caller-dir"); ap.add_argument("--tested-sha256")
    ap.add_argument("--out"); ap.add_argument("--evidence"); ap.add_argument("--evidence-digest"); ap.add_argument("--outcome")
    a = ap.parse_args(argv)
    need = {"prepare": ("target", "caller_dir", "tested_sha256", "out"), "release": ("target", "caller_dir", "tested_sha256", "evidence", "evidence_digest", "outcome"), "verify": ()}
    miss = [k for k in need[a.action] if not getattr(a, k)]
    if miss: ap.error("missing %s" % miss)
    head = ["### Database rules %s: %s (%s), run %s attempt %s, commit `%s`" % (a.action, a.env, ENVS[a.env]["instance"].split("//")[1],
            os.environ.get("GITHUB_RUN_ID"), os.environ.get("GITHUB_RUN_ATTEMPT"), os.environ.get("GITHUB_SHA"))]
    try:
        if a.action == "prepare": return prepare(a)
        if a.action == "verify": return verify_live(a)
        before, after, changed = release(a)
    except (Stop, EV.Stop) as e:
        code = getattr(e, "code", 1)
        label = {1: "STOPPED (nothing written, or verified rejected)", 3: "NOT RECOVERED: ACT NOW", 4: "UNRESOLVED WRITE: OWNER DECISION NEEDED"}[code]
        print("%s: %s" % (label, e)); summary(head + ["**%s**: %s" % (label, e)]); return code
    summary(head + ["| | |", "|---|---|", "| Before | `%s` |" % before, "| After | `%s` |" % after,
                    "| Target | `%s` (tested sha256 `%s`) |" % (a.target, a.tested_sha256), "| Changed | %s |" % changed])
    return 0

if __name__ == "__main__":
    sys.exit(main())
