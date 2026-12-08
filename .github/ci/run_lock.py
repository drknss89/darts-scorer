#!/usr/bin/env python3
"""Proposed location: .github/ci/run_lock.py on main. SECONDARY, advisory overlap check (revision 4: it is NOT the
lock). The lock is the job-level concurrency group in the trusted workflows (darts-trusted-stg-db / -sec-db),
enforced by GitHub server-side. This check only adds a second, independent signal; GitHub's run listing is
eventually consistent, so it can miss a run that started a moment ago.

Why: concurrency groups live in the CALLER workflows (workflow level; see CONCURRENCY.md). A caller branch could drop
its concurrency key, so trusted code does not rely on it. This lists every queued / in-progress / waiting run in
the repository that is IN PROGRESS and STOPS if any other run (not this one) references one of the trusted workflows
that change or depend on that database (STG: Hosting + rules; SEC: rules). Two runs that overlap both see each other
and both stop (fail closed); never both proceed. Queued / pending / waiting runs are not counted: they are what
the caller concurrency group holds back BEHIND this run, and when they start they perform this same check.

  run_lock.py --scope stg|sec
  Owner, before and after any manual Cloud Shell rules change (no token needed, public repository):
    python3 proposals/infra/ci/run_lock.py --scope stg

It is advisory exclusion (a race between two checks is possible); the database-side guarantees are the rules version
re-attestation (Hosting) and the read-back + no-automatic-restore design (rules). Any GitHub API failure = STOP.
"""
import argparse, json, os, sys, urllib.error, urllib.request

API = os.environ.get("GITHUB_API_URL", "https://api.github.com")
W = "drknss89/darts-scorer/.github/workflows/"
SCOPES = {  # trusted workflows (any ref) that write to the scope's database or depend on its rules
    "stg": (W + "trusted-stg-hosting.yml@", W + "trusted-rules-deploy.yml@"),
    "sec": (W + "trusted-rules-deploy.yml@",),
}

class Stop(Exception): pass

def gh(path, tok):
    h = {"Accept": "application/vnd.github+json"}
    if tok: h["Authorization"] = "Bearer " + tok      # optional for the owner's manual check (public repository)
    req = urllib.request.Request(API + path, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=30) as r: return json.loads(r.read())
    except (urllib.error.URLError, OSError, ValueError) as e:
        raise Stop("GitHub API %s failed (%s)" % (path.split("?")[0], e.__class__.__name__))

def others(scope, repo, tok, own):
    hits = []
    for status in ("in_progress",):
        page = 1
        while True:
            d = gh("/repos/%s/actions/runs?status=%s&per_page=100&page=%d" % (repo, status, page), tok)
            runs = d.get("workflow_runs")
            if not isinstance(runs, list): raise Stop("unexpected runs response")
            for r in runs:
                if str(r.get("id")) == str(own): continue
                refs = [w.get("path", "") for w in r.get("referenced_workflows") or []]
                if any(p.startswith(pre) for p in refs for pre in SCOPES[scope]):
                    hits.append("%s run %s (%s, %s)" % (r.get("name"), r.get("id"), r.get("head_branch"), status))
            if len(runs) < 100: break
            page += 1
    return hits

def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--scope", required=True, choices=list(SCOPES)); a = ap.parse_args(argv)
    try:
        h = others(a.scope, os.environ.get("GITHUB_REPOSITORY", "drknss89/darts-scorer"), os.environ.get("GITHUB_TOKEN", ""),
                   os.environ.get("GITHUB_RUN_ID", "0"))
    except Stop as e:
        print("STOP: exclusion unverified:", e); return 1
    if h:
        print("STOP: another run may change the %s database at the same time:\n  %s" % (a.scope, "\n  ".join(h))); return 1
    print("no other %s run in progress" % a.scope); return 0

if __name__ == "__main__":
    sys.exit(main())
