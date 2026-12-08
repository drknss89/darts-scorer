#!/usr/bin/env python3
"""READ-ONLY check of the verifier environments sec-verify and stg-verify (revision 22, ChatGPT item 6). Safe to paste:
prints environment names, PASS/FAIL per criterion and counts only (no logins, ids, secret or variable names/values).

  python3 proposals/infra/inspect/verifier_envs.py [--activated]

Run where `gh` is signed in as the repository owner (read-only token, as in I3). GET requests only (github_inspect.GH).
Expected configuration (plan section 41), for EACH of sec-verify and stg-verify:
  V1 exists with exactly this lower-case name (WIF compares names exactly);
  V2 deployment branches: custom policy (not "protected branches"), exactly one policy: branch `main`;
  V3 protection rules: only the branch policy. No required reviewers and no wait timer (scheduled read-only checks run
     unattended; the boundary is main's ruleset + the WIF condition + the read-only role);
  V4 no environment secrets and no environment variables;
and for the repository:
  V5 the schedule activation variable DARTS_SCHEDULED_CHECKS is ABSENT (use --activated only after the separately
     approved activation, when it must be exactly present).
Exit: 0 all PASS; 1 any FAIL; 2 anything DENIED/UNVERIFIED (nothing concluded). Missing environment = FAIL.
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import github_inspect as GI

REPO, REPO_ID = GI.REPO, GI.REPO_ID
ENVS = ("sec-verify", "stg-verify")
SCHED_VAR = "DARTS_SCHEDULED_CHECKS"

def check_env(g, name):
    """-> list of (state, criterion, detail); state PASS/FAIL/UNVERIFIED."""
    out = []
    e = g.get("repos/%s/environments/%s" % (REPO, name))
    if e.state == "NOT_FOUND": return [("FAIL", "V1 exists", "missing: a job naming it would auto-create it UNPROTECTED")]
    if not e.ok: return [("UNVERIFIED", "V1 exists", e.state)]
    d = e.data if isinstance(e.data, dict) else {}
    out.append(("PASS" if d.get("name") == name else "FAIL", "V1 exact name", "" if d.get("name") == name else "name differs (case?)"))
    dbp = d.get("deployment_branch_policy")
    if not (isinstance(dbp, dict) and dbp.get("custom_branch_policies") is True and dbp.get("protected_branches") is False):
        out.append(("FAIL", "V2 custom branch policy", "all branches allowed or protected-branches mode"))
    else:
        bp = g.pages("repos/%s/environments/%s/deployment-branch-policies" % (REPO, name), "branch_policies")
        if not bp.ok: out.append(("UNVERIFIED", "V2 branch policies", bp.state))
        else:
            pol = [(x.get("name"), x.get("type", "branch")) for x in bp.data if isinstance(x, dict)]
            ok = pol == [("main", "branch")] and len(bp.data) == 1
            out.append(("PASS" if ok else "FAIL", "V2 branch policy exactly main", "" if ok else "%d policy(ies), not exactly branch main" % len(bp.data)))
    rules = d.get("protection_rules")
    if not isinstance(rules, list): out.append(("UNVERIFIED", "V3 protection rules", "malformed"))
    else:
        types = sorted(r.get("type", "?") for r in rules if isinstance(r, dict))
        rev = sum(len(r.get("reviewers") or []) for r in rules if isinstance(r, dict) and r.get("type") == "required_reviewers")
        wt = [r.get("wait_timer") for r in rules if isinstance(r, dict) and r.get("type") == "wait_timer"]
        ok = set(types) <= {"branch_policy"} and len(types) == len(rules)
        out.append(("PASS" if ok else "FAIL", "V3 only the branch policy",
                    "" if ok else "rule types %s, reviewers %d, wait timer %s" % (types, rev, wt or "none")))
    for kind in ("secrets", "variables"):
        a = g.pages("repos/%s/environments/%s/%s" % (REPO, name, kind), kind)
        if not a.ok: out.append(("UNVERIFIED", "V4 no environment %s" % kind, a.state))
        else: out.append(("PASS" if not a.data else "FAIL", "V4 no environment %s" % kind, "" if not a.data else "%d present" % len(a.data)))
    return out

def run(g, activated=False):
    rows = []
    r = g.get("repos/" + REPO)
    if not r.ok or not isinstance(r.data, dict) or r.data.get("id") != REPO_ID:
        return [("UNVERIFIED", "repository", "unreadable or unexpected id")]
    if not (r.data.get("permissions") or {}).get("admin"):
        rows.append(("UNVERIFIED", "caller is repository admin", "environment settings may be incomplete"))
    for n in ENVS: rows += [(s, "%s %s" % (n, c), d) for s, c, d in check_env(g, n)]
    v = g.pages("repos/%s/actions/variables" % REPO, "variables")
    if not v.ok: rows.append(("UNVERIFIED", "V5 schedule activation variable", v.state))
    else:
        present = [x for x in v.data if isinstance(x, dict) and x.get("name") == SCHED_VAR]
        if activated:
            ok = len(present) == 1 and present[0].get("value") == "enabled"
            rows.append(("PASS" if ok else "FAIL", "V5 schedule activation variable present and exactly 'enabled'", ""))
        else:
            rows.append(("PASS" if not present else "FAIL", "V5 schedule activation variable absent (schedules cannot run)", "" if not present else "present before approval"))
    return rows

def main(argv=None, runner=GI.gh_runner):
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] in ("-h", "--help"): print(__doc__); return 0
    if [a for a in argv if a != "--activated"]: print(__doc__); return 2
    rows = run(GI.GH(runner), "--activated" in argv)
    for s, c, d in rows: print("%-10s %s%s" % (s, c, (" - " + d) if d else ""))
    bad = [x for x in rows if x[0] == "UNVERIFIED"]; fail = [x for x in rows if x[0] == "FAIL"]
    print("RESULT: %s" % ("UNVERIFIED (%d)" % len(bad) if bad else "FAIL (%d)" % len(fail) if fail else "PASS"))
    return 2 if bad else 1 if fail else 0

if __name__ == "__main__":
    sys.exit(main())
