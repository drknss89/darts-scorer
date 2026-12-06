#!/usr/bin/env python3
"""Proposed location: .github/ci/rules_attest.py on main (run INSIDE the STG Hosting deploy job, before and after
the deploy). Uses NO cloud credential and reads NO database data: see rules_marker.py.

  rules_attest.py --env stg                       -> class=<original|transitional|final> + version=<id> to $GITHUB_OUTPUT
  rules_attest.py --env stg --expect-version ID   -> re-check after the deploy (exit 1 if changed)

Candidates come ONLY from trusted evidence, and never from caller files:
  * if any successful, provenance-checked `stg-rules` deployment exists: ONLY its rules file is acceptable (a stale
    baseline can never be accepted over the latest authoritative deployment);
  * otherwise the owner-reviewed baselines in rules-known-states.json that carry a self-consistent marker.
Exit 0 only for a single verified match. UNKNOWN / AMBIGUOUS / ERROR / GitHub-evidence failure -> exit 1.
"""
import argparse, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rules_deploy as R, rules_marker as M

def candidates(env, repo, token):
    s, _ = R.history(env, repo, token)
    if s:
        vid = M.marker_of(R.parse_tree(s["text"]))
        if not vid: raise R.Stop("the last successful deployment's rules carry no valid version marker")
        return {"last successful deployment %s (%s)" % (s["sha"][:12], s["file"]): (vid, s["class"])}
    return {"baseline " + n: (b["marker"], b["class"]) for n, b in R.baselines(env).items() if b.get("marker")}

def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--env", required=True, choices=["stg"]); ap.add_argument("--expect-version")
    a = ap.parse_args(argv)
    outp = os.environ.get("GITHUB_OUTPUT")
    def emit(k, v):
        if outp:
            with open(outp, "a") as f: f.write("%s=%s\n" % (k, v))
    try:
        base = R.instance_url(a.env)[: -len("/.settings/rules.json")]
        if a.expect_version:
            st = M.attest(base, {"expected": (a.expect_version, "?")})
            ok = st[0] == "OK"
            print("re-check: version %s %s" % (a.expect_version[:12], "is STILL LIVE" if ok else "is NO LONGER LIVE (%s)" % st[0]))
            return 0 if ok else 1
        cands = candidates(a.env, os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"])
        if not cands:
            print("UNKNOWN: no attestable candidate (no marked baseline and no successful CI rules deployment)"); emit("class", "UNKNOWN"); return 1
        st, name, cls, vid = M.attest(base, cands)
        if st != "OK":
            print("%s: live staging rules not attested (%d candidate(s))" % (st, len(cands))); emit("class", st); return 1
        print("attested: %s = %s (class %s)" % (vid[:12], name, cls)); emit("class", cls); emit("version", vid)
        s = os.environ.get("GITHUB_STEP_SUMMARY")
        if s:
            with open(s, "a") as f: f.write("Staging rules (attested without credentials): **%s**, version `%s` (%s)\n\n" % (cls, vid, name))
        return 0
    except R.Stop as e:
        print("UNVERIFIED:", e); emit("class", "UNVERIFIED"); return 1

if __name__ == "__main__":
    sys.exit(main())
