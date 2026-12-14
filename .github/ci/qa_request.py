#!/usr/bin/env python3
"""QA runner (Option B, design patch; NOT ACTIVE). .github/ci/qa_request.py on main. Trusted, standard library only.

Resolves ONE run request before any third-party code exists on the runner, and fails closed:

  qa_request.py resolve --repo-dir DIR --request-sha SHA --request-id ID --out FILE [--github-output FILE]

  * the inputs are checked first (40-hex SHA, request id [a-z0-9-]{3,40}); they come from the owner's dispatch;
  * DIR is a full clone (all branches) checked out by the workflow without credentials;
  * the request commit must be on a branch qa/reviewer/** of THIS repository (not a fork, not any other branch):
    the reviewer's tests and assertions are that commit, so they cannot be changed after the owner dispatches;
  * the request file is qa/requests/<ID>.json AT THAT COMMIT (never a branch tip), strict schema, bounded size;
  * the candidate SHA must be on a branch of this repository AND equal the head of the named pull request
    (refs/pull/<n>/head, read anonymously with `git ls-remote`; no API token needed);
  * suites come from a fixed allowlist; every suite needs a manifest entry (minimum PASS count; required names).
Writes the validated request (normalised JSON) to FILE and step outputs (candidate, pr, request_sha, suites).
Exit 0 ok; 2 refused (nothing is run).
"""
import argparse, json, os, re, subprocess, sys

SHA = re.compile(r"\A[0-9a-f]{40}\Z")
RID = re.compile(r"\A[a-z0-9][a-z0-9-]{2,39}\Z")
NAME = re.compile(r"\A[A-Za-z0-9 _.:/()#,+=…'-]{1,100}\Z")
REVIEWER_REF = re.compile(r"\Aorigin/qa/reviewer/[A-Za-z0-9._/-]{1,80}\Z")
# candidate suites (npm scripts in the candidate's tests/) and how many TOTAL lines each prints when it passes;
# "rules" is node --test (judged by # pass / # fail / # skipped). Reviewer suites are qa-tests/<name>.py (one TOTAL).
CANDIDATE_SUITES = {"rules": None, "compat": 1, "phase2": 1, "phase3": 1, "phase4": 3, "phase4b": 2, "phase5": 2,
                    "phase6": 1, "sec04": 1, "forfeit": 1}
REVIEWER_SUITE = re.compile(r"\Aqa:[a-z0-9_]{1,40}\Z")
REVIEWER_FILE = re.compile(r"\Aqa-tests/(?:[a-z0-9_]+/)*[a-z0-9_]{1,60}\.(?:py|json)\Z")
MAX_REQUEST = 64 * 1024
# Baseline runs (owner decision 2026-12-13, option B): instead of a PR, a request may name one of these protected
# branches; the candidate must then be that branch's CURRENT head (git ls-remote at run time), like a PR head.
BASELINE_BRANCHES = ("security-hardening-v1",)
KEYS = {"schema", "id", "candidate", "harness", "suites", "manifest", "note"}
MKEYS = {"min_pass", "require"}

class Refuse(Exception): pass

def git(repo, *args):
    r = subprocess.run(["git", "-C", repo] + list(args), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=120)
    if r.returncode != 0: raise Refuse("git %s failed" % args[0])
    return r.stdout

def branches_containing(repo, sha):
    out = git(repo, "branch", "-r", "--contains", sha, "--format=%(refname:short)")
    return [l.strip() for l in out.splitlines() if l.strip() and not l.strip().endswith("/HEAD")]

def pr_head(repo, pr):
    out = git(repo, "ls-remote", "origin", "refs/pull/%d/head" % pr)
    heads = [l.split("\t")[0] for l in out.splitlines() if l.endswith("refs/pull/%d/head" % pr)]
    if len(heads) != 1 or not SHA.match(heads[0]): raise Refuse("pull request %d head not found" % pr)
    return heads[0]

def branch_head(repo, branch):
    if branch not in BASELINE_BRANCHES: raise Refuse("not a baseline branch")
    out = git(repo, "ls-remote", "origin", "refs/heads/%s" % branch)
    heads = [l.split("\t")[0] for l in out.splitlines() if l.endswith("\trefs/heads/%s" % branch)]
    if len(heads) != 1 or not SHA.match(heads[0]): raise Refuse("baseline branch head not found")
    return heads[0]

def validate(req, rid, reviewer_files):
    """Schema only (no git): returns the normalised request."""
    if not isinstance(req, dict) or set(req) - KEYS or not {"schema", "id", "candidate", "harness", "suites", "manifest"} <= set(req):
        raise Refuse("unexpected or missing keys")
    if req["schema"] != 1: raise Refuse("unknown schema")
    if req["id"] != rid: raise Refuse("request id does not match its file name")
    c = req["candidate"]
    if not (isinstance(c, dict) and isinstance(c.get("sha"), str) and SHA.match(c["sha"]) and (
            (set(c) == {"sha", "pr"} and type(c["pr"]) is int and 1 <= c["pr"] <= 10**6) or
            (set(c) == {"sha", "baseline"} and c["baseline"] in BASELINE_BRANCHES))):
        raise Refuse("candidate must be {sha: 40-hex, pr: number} or {sha: 40-hex, baseline: %s}" % "|".join(BASELINE_BRANCHES))
    h = req["harness"]
    # R1: the test code that runs is the reviewer's own (qa-tests/) plus the harness the reviewer ADOPTED after reading
    # it: tests/ at harness.sha. The candidate contributes only app files (served to the browser) and committed rules
    # JSON (loaded into the emulator as data); none of its scripts run.
    if not (isinstance(h, dict) and set(h) == {"sha", "reviewed"} and isinstance(h["sha"], str) and SHA.match(h["sha"]) and h["reviewed"] is True):
        raise Refuse("harness must be {sha: 40-hex, reviewed: true}")
    s = req["suites"]
    if not (isinstance(s, list) and 1 <= len(s) <= 20 and len(set(s)) == len(s)): raise Refuse("suites must be 1-20 distinct names")
    for x in s:
        if not isinstance(x, str) or not (x in CANDIDATE_SUITES or REVIEWER_SUITE.match(x)): raise Refuse("suite not allowed: %r" % (x,))
        if REVIEWER_SUITE.match(x) and ("qa-tests/%s.py" % x[3:]) not in reviewer_files: raise Refuse("reviewer suite file missing: %s" % x)
    m = req["manifest"]
    if not isinstance(m, dict) or set(m) != set(s): raise Refuse("every suite (and only those) needs a manifest entry")
    for k, e in m.items():
        if not (isinstance(e, dict) and set(e) == MKEYS and type(e["min_pass"]) is int and 1 <= e["min_pass"] <= 100000):
            raise Refuse("manifest %s: needs min_pass >= 1 and require" % k)
        r = e["require"]
        if not (isinstance(r, list) and len(r) <= 200 and all(isinstance(n, str) and NAME.match(n) for n in r) and len(set(r)) == len(r)):
            raise Refuse("manifest %s: require must be distinct names (allowlisted characters, <=100 each)" % k)
    note = req.get("note", "")
    if not (isinstance(note, str) and len(note) <= 200 and NAME.match(note or "x")): raise Refuse("note: up to 200 allowlisted characters")
    cand = {"sha": c["sha"], "pr": c.get("pr", 0), "baseline": c.get("baseline")}     # pr 0 = a baseline run
    return {"schema": 1, "id": rid, "candidate": cand, "harness": {"sha": h["sha"], "reviewed": True}, "suites": list(s),
            "manifest": {k: {"min_pass": m[k]["min_pass"], "require": list(m[k]["require"])} for k in s}, "note": note}

def resolve(repo, rsha, rid):
    if not SHA.match(rsha or ""): raise Refuse("request SHA must be 40 lowercase hex characters")
    if not RID.match(rid or ""): raise Refuse("request id must match [a-z0-9][a-z0-9-]{2,39}")
    if git(repo, "cat-file", "-t", rsha).strip() != "commit": raise Refuse("request SHA is not a commit here")
    rb = branches_containing(repo, rsha)
    if not any(REVIEWER_REF.match(b) for b in rb): raise Refuse("request commit is not on a qa/reviewer/** branch of this repository")
    path = "qa/requests/%s.json" % rid
    size = git(repo, "cat-file", "-s", "%s:%s" % (rsha, path)).strip()
    if not size.isdigit() or int(size) > MAX_REQUEST: raise Refuse("request file missing or too large")
    try: req = json.loads(git(repo, "show", "%s:%s" % (rsha, path)))
    except ValueError: raise Refuse("request file is not JSON")
    files = set(git(repo, "ls-tree", "-r", "--name-only", rsha, "--", "qa-tests").split())
    # r3 (design rev 3 section 8): the reviewer tree holds only reviewed sources and fixtures: *.py and *.json under
    # qa-tests/, regular blobs, no __pycache__ or compiled bytecode or anything else
    bad = [f for f in files if not REVIEWER_FILE.match(f)]
    if bad: raise Refuse("reviewer tree has %d file(s) other than qa-tests/*.py or *.json (e.g. bytecode)" % len(bad))
    modes = git(repo, "ls-tree", "-r", rsha, "--", "qa-tests").splitlines()
    if any(not l.startswith("100644 blob ") for l in modes): raise Refuse("reviewer tree has an entry that is not a regular file")
    req = validate(req, rid, files)
    cand = req["candidate"]["sha"]
    if git(repo, "cat-file", "-t", cand).strip() != "commit": raise Refuse("candidate SHA is not a commit here")
    if not branches_containing(repo, cand): raise Refuse("candidate commit is not on a branch of this repository")
    if req["candidate"]["baseline"]:
        if branch_head(repo, req["candidate"]["baseline"]) != cand:
            raise Refuse("candidate SHA is not the current head of %s" % req["candidate"]["baseline"])
    elif pr_head(repo, req["candidate"]["pr"]) != cand: raise Refuse("candidate SHA is not the current head of PR #%d" % req["candidate"]["pr"])
    hs = req["harness"]["sha"]
    if git(repo, "cat-file", "-t", hs).strip() != "commit" or not branches_containing(repo, hs): raise Refuse("harness commit is not on a branch of this repository")
    # acceptance F-1: ls-tree lists nothing (exit 0) for a missing path, so the specific reason is reported; the entry
    # must still be a regular-file blob (mode 100644/100755: no symlink, no tree, no submodule), otherwise refused
    ent = git(repo, "ls-tree", hs, "--", "tests/package.json").split("\t")[0].split()
    if not (len(ent) == 3 and ent[0] in ("100644", "100755") and ent[1] == "blob"): raise Refuse("harness commit has no tests/package.json")
    req["request_sha"] = rsha
    return req

REFUSAL_SAFE = re.compile(r"[^A-Za-z0-9 _.:/()#,+=%*-]")

def refused(a, why):
    """Rev 2 (QA follow-up): the refusal reason also goes to the step output `refused`, so the report job can name it.
    Only allowlisted characters, one line, <= 120 characters (anything else becomes `_`); never a workflow command."""
    print("QA REQUEST REFUSED: %s" % why)
    if a.github_output:
        with open(a.github_output, "a") as f: f.write("refused=%s\n" % REFUSAL_SAFE.sub("_", why)[:120])
    return 2

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["resolve"])
    for k in ("--repo-dir", "--request-sha", "--request-id", "--out"): ap.add_argument(k, required=True)
    ap.add_argument("--github-output")
    a = ap.parse_args(argv)
    try: req = resolve(a.repo_dir, a.request_sha, a.request_id)
    except Refuse as e: return refused(a, str(e))
    except Exception as e: return refused(a, "internal error %s" % e.__class__.__name__)
    with open(a.out, "w") as f: json.dump(req, f, sort_keys=True)
    lines = ["candidate=%s" % req["candidate"]["sha"], "pr=%d" % req["candidate"]["pr"], "baseline=%s" % (req["candidate"]["baseline"] or ""), "harness=%s" % req["harness"]["sha"], "request_sha=%s" % req["request_sha"],
             "request_id=%s" % req["id"], "suites=%s" % ",".join(req["suites"])]
    if a.github_output:
        with open(a.github_output, "a") as f: f.write("\n".join(lines) + "\n")
    print("QA REQUEST OK: %s" % "; ".join(lines))
    return 0

if __name__ == "__main__":
    sys.exit(main())
