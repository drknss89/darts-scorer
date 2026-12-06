#!/usr/bin/env python3
"""Proposed location: .github/ci/stg_compat.py on main (run by trusted-stg-hosting.yml BEFORE the Hosting credential).

Keeps the old deploy-preview.sh safeguard: a Hosting build may only go out when the SHARED staging database runs
rules that build works with. The state comes from rules_attest.py in the same job (the ACTUAL live rules, attested
without any credential through the rules version marker), never from the caller.

  stg_compat.py --target live|preview --state <class from the attest job>     exit 0 = compatible, 1 = STOP
"""
import argparse, os, sys

COMPAT = {  # which rules each staging client works with (SECURITY-V1-RELEASE.md)
    "live":    {"original", "transitional"},   # permanent staging site: the older client
    "preview": {"transitional", "final"},      # security-v1 channel: the Security V1 client
}

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", required=True, choices=list(COMPAT)); ap.add_argument("--state", required=True)
    a = ap.parse_args(argv)
    ok = a.state in COMPAT[a.target]
    line = "Staging rules (attested): **%s**; %s build needs one of %s: %s" % (a.state, a.target, sorted(COMPAT[a.target]), "OK" if ok else "STOP")
    print(line)
    s = os.environ.get("GITHUB_STEP_SUMMARY")
    if s:
        with open(s, "a") as f: f.write(line + "\n\n")
    return 0 if ok else 1

if __name__ == "__main__":
    sys.exit(main())
