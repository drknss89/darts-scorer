#!/usr/bin/env python3
"""Proposed location: .github/ci/deploy_monitor.py on main, run by .github/workflows/deploy-monitor.yml (schedule +
manual). Owner decision D5: detect cancelled, superseded, failed or missed deployments and compare what each branch
intends with what is actually served. READ-ONLY: no cloud credential, no id-token, no database data (Hosting files
are public; rules are checked only through the credential-free marker probe), never deploys or re-runs anything.
LIVE (production / GitHub Pages) is deliberately out of scope (LIVE/STG/SEC isolation).

Per target, state is one of:
  OK                 served == the branch head (Hosting files byte-identical / rules marker of the head target present)
  DEPLOYING          a run for the head is queued or in progress (younger than MONITOR_STUCK_MIN)       [expected]
  PENDING_APPROVAL   a rules run for the head waits for Ryan's approval                                   [expected]
  JUST_PUSHED        no run yet, head younger than MONITOR_GRACE_MIN                                      [expected]
  NOT_MONITORABLE    rules target carries no marker (complete check = approval-gated integrity check)     [info]
  CANCELLED          the head's run was cancelled (e.g. a pending run replaced by GitHub) -> re-run it by hand
  FAILED / MISSED / STUCK / MISMATCH (run succeeded but served differs) / UNRESOLVED_WRITE / ERROR
Exit 1 when any target is in a non-expected state, so the scheduled run fails and GitHub notifies the owner.
"""
import base64, datetime, json, os, re, sys, urllib.error, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rules_deploy as R, rules_marker as M, evidence as EV

REPO = "drknss89/darts-scorer"
FILES = ("index.html", "camera.html", "sw.js", "manifest.webmanifest", "animation-engine.js", "halveit-anim.js")
TARGETS = [
    {"name": "STG permanent site", "kind": "hosting", "branch": "staging/live", "workflow": ".github/workflows/stg-hosting.yml",
     "url": "https://darts-scorer-staging.web.app"},
    {"name": "STG preview channel", "kind": "hosting", "branch": "staging/security-hardening-v1", "workflow": ".github/workflows/stg-hosting.yml",
     "url_from_env": "stg-hosting-preview"},
    {"name": "SEC site (existing automation)", "kind": "hosting", "branch": "security-hardening-v1", "workflow": ".github/workflows/sec-hosting-deploy.yml",
     "url": "https://darts-scorer-security.web.app"},
    {"name": "SEC rules", "kind": "rules", "branch": "security-hardening-v1", "workflow": ".github/workflows/rules.yml", "db": "sec"},
    {"name": "STG rules", "kind": "rules", "branch": "staging/security-hardening-v1", "workflow": ".github/workflows/rules.yml", "db": "stg"},
]
EXPECTED = {"OK", "DEPLOYING", "PENDING_APPROVAL", "JUST_PUSHED", "NOT_MONITORABLE"}
FORBIDDEN_HOSTS = ("darts-scorer-c9db4", "drknss89.github.io")

def now(): return datetime.datetime.now(datetime.timezone.utc)
def age_min(ts): return (now() - datetime.datetime.fromisoformat(ts.replace("Z", "+00:00"))).total_seconds() / 60

def fetch(url):
    if any(f in url for f in FORBIDDEN_HOSTS): raise R.Stop("production is out of scope")
    sep = "&" if "?" in url else "?"
    code, body = R.http("GET", "%s%sv=%d" % (url, sep, int(now().timestamp())), None)
    if code != 200: raise R.Stop("served %s HTTP %s" % (url.rsplit("/", 1)[-1], code))
    return body

def site_url(t, tok):
    tb = R.test_mode()
    if t.get("url_from_env"):
        deps = R.gh("/repos/%s/deployments?environment=%s&per_page=20" % (REPO, t["url_from_env"]), tok)
        for d in deps:
            st = R.gh("/repos/%s/deployments/%d/statuses?per_page=1" % (REPO, d["id"]), tok)
            if st and st[0].get("state") == "success" and st[0].get("environment_url"):
                u = st[0]["environment_url"].rstrip("/")
                if not re.fullmatch(r"https://darts-scorer-staging--[a-z0-9-]+\.web\.app", u) and not tb: raise R.Stop("unexpected preview URL")
                return (tb + "/site/preview") if tb else u
        raise R.Stop("no successful preview deployment recorded yet")
    return (tb + "/site/" + t["branch"].replace("/", "_")) if tb else t["url"]

def runs_for(t, tok, sha=None):
    q = "branch=%s&per_page=50" % urllib.parse.quote(t["branch"]) + ("&head_sha=%s" % sha if sha else "")
    d = R.gh("/repos/%s/actions/runs?%s" % (REPO, q), tok)
    rs = [r for r in d.get("workflow_runs", []) if r.get("path") == t["workflow"]]
    return sorted(rs, key=lambda r: (r.get("created_at", ""), r.get("run_attempt", 0)), reverse=True)

def classify_run(run, kind):
    st, concl = run.get("status"), run.get("conclusion")
    if st == "waiting": return "PENDING_APPROVAL" if kind == "rules" else "STUCK"
    if st in ("queued", "in_progress", "requested", "pending"):
        return "DEPLOYING" if age_min(run["created_at"]) < float(os.environ.get("MONITOR_STUCK_MIN", "90")) else "STUCK"
    if concl == "cancelled": return "CANCELLED"
    if concl == "success": return "MISMATCH"
    return "FAILED"

def head(t, tok):
    b = R.gh("/repos/%s/branches/%s" % (REPO, urllib.parse.quote(t["branch"], safe="")), tok)
    return b["commit"]["sha"], b["commit"]["commit"]["committer"]["date"]

def not_served(t, tok, sha, pushed):
    rs = runs_for(t, tok, sha)
    if rs: return classify_run(rs[0], t["kind"]), "run %s (%s/%s)" % (rs[0]["id"], rs[0].get("status"), rs[0].get("conclusion"))
    if age_min(pushed) < float(os.environ.get("MONITOR_GRACE_MIN", "30")): return "JUST_PUSHED", "no run yet"
    return "MISSED", "no %s run for the head commit" % t["workflow"].rsplit("/", 1)[-1]

def check_hosting(t, tok):
    sha, pushed = head(t, tok)
    url = site_url(t, tok)
    served = {f: fetch(url + "/" + f) for f in FILES}
    want = {f: R.gh_file(REPO, f, sha, tok).encode("utf-8") for f in FILES}
    if served == want: return "OK", "serving %s" % sha[:12]
    st, why = not_served(t, tok, sha, pushed)
    return st, "%s; head %s not served (%s)" % (why, sha[:12], ", ".join(f for f in FILES if served[f] != want[f]))

def check_rules(t, tok):
    sha, pushed = head(t, tok)
    try:
        h = R.history(t["db"], REPO, tok)
    except (R.Stop, EV.Stop) as e:
        if "running or waiting" in str(e):
            rs = runs_for(t, tok)
            return (classify_run(rs[0], "rules") if rs else "DEPLOYING"), str(e)
        raise
    if h["unresolved"]:
        u = h["unresolved"][0]; return "UNRESOLVED_WRITE", "run %s/%s outcome %s" % (u["run"], u["attempt"], u["outcome"])
    raw = R.gh_file(REPO, "rules/deploy-target.json", sha, tok, allow404=True)
    if raw is None: return "NOT_MONITORABLE", "no rules/deploy-target.json at the head"
    tgt = json.loads(raw)
    if tgt.get("file") not in R.ALLOWED_TARGETS: return "ERROR", "invalid deploy-target.json at the head"
    vid = M.marker_of(R.parse_tree(R.gh_file(REPO, tgt["file"], sha, tok)))
    if not vid: return "NOT_MONITORABLE", "target has no marker; use the approval-gated integrity check"
    st = M.attest(R.instance_base(t["db"]), {"head target": (vid, R.ALLOWED_TARGETS[tgt["file"]])})
    if st[0] == "OK": return "OK", "marker %s of %s present (presence check)" % (vid[:12], tgt["file"])
    if st[0] in ("AMBIGUOUS", "ERROR"): return "ERROR", "marker probe %s" % st[0]
    rs = runs_for(t, tok)
    if rs: return classify_run(rs[0], "rules"), "latest rules run %s (%s/%s); head target marker absent" % (rs[0]["id"], rs[0].get("status"), rs[0].get("conclusion"))
    return ("JUST_PUSHED" if age_min(pushed) < float(os.environ.get("MONITOR_GRACE_MIN", "30")) else "MISSED"), "head target marker absent, no rules run"

def main(argv=None):
    tok = os.environ.get("GITHUB_TOKEN", "")
    rows, bad = [], 0
    for t in TARGETS:
        try: st, why = (check_hosting if t["kind"] == "hosting" else check_rules)(t, tok)
        except (R.Stop, EV.Stop, KeyError, ValueError, TypeError) as e: st, why = "ERROR", str(e)
        rows.append((t["name"], t["branch"], st, why)); bad += st not in EXPECTED
    lines = ["### Deployment monitor (read-only; nothing is deployed or re-run)", "| Target | Branch | State | Detail |", "|---|---|---|---|"]
    lines += ["| %s | `%s` | %s%s | %s |" % (n, b, "" if s in EXPECTED else "**", s + ("" if s in EXPECTED else "**"), w.replace("|", "/")) for n, b, s, w in rows]
    lines.append("\n%s" % ("All targets as expected." if not bad else "%d target(s) need attention. CANCELLED/MISSED: re-run or re-push the intended "
                 "commit yourself after checking it is still wanted; rules still need your approval." % bad))
    print("\n".join(lines))
    s = os.environ.get("GITHUB_STEP_SUMMARY")
    if s:
        with open(s, "a") as f: f.write("\n".join(lines) + "\n")
    return 1 if bad else 0

if __name__ == "__main__":
    sys.exit(main())
