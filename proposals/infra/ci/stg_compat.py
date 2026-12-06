#!/usr/bin/env python3
"""Proposed location: .github/ci/stg_compat.py on main (run by trusted-stg-hosting.yml BEFORE any credential).

Keeps the old deploy-preview.sh safeguard: a Hosting build may only go out when the SHARED staging database runs
rules that build is compatible with. The Hosting identity cannot read rules (that needs data access), so the state
is taken from evidence GitHub holds: the rules file deployed by the last successful `stg-rules` deployment
(see rules_deploy.py). No successful CI rules deployment yet -> state "original" (Ryan's rules, as observed).

  stg_compat.py --target live|preview      exit 0 = compatible, 1 = STOP
Limits: this is the RECORDED state. Rules changed outside CI are not visible here; the rules workflow refuses to run
on top of such a change, and both Hosting environments require Ryan's approval, which shows this state.
"""
import argparse, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rules_deploy as R

COMPAT = {  # which rules each staging client works with (SECURITY-V1-RELEASE.md)
    "live":    {"original", "transitional"},   # permanent staging site: the older client
    "preview": {"transitional", "final"},      # security-v1 channel: the Security V1 client
}
STATE_OF = {"rules/database.rules.final.json": "final", "rules/database.rules.transitional.json": "transitional"}

def recorded_state(repo, token):
    prev = R.last_success("stg", repo, token, None)
    return ("original", None) if prev is None else (STATE_OF[prev[1]], prev[0])

def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--target", required=True, choices=list(COMPAT)); a = ap.parse_args(argv)
    try:
        state, sha = recorded_state(os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"])
    except R.Stop as e:
        print("STOP: staging rules state cannot be established:", e); return 1
    line = "Staging database rules (recorded): **%s**%s; %s build needs one of %s" % (
        state, " (deployed from %s)" % sha[:12] if sha else " (no CI rules deployment yet)", a.target, sorted(COMPAT[a.target]))
    print(line)
    s = os.environ.get("GITHUB_STEP_SUMMARY")
    if s:
        with open(s, "a") as f: f.write(line + "\n\n")
    if state not in COMPAT[a.target]:
        print("STOP: incompatible with the shared staging database rules"); return 1
    return 0

if __name__ == "__main__":
    sys.exit(main())
