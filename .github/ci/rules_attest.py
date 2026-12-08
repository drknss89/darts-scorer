#!/usr/bin/env python3
"""Proposed location: .github/ci/rules_attest.py on main. Run INSIDE the STG Hosting deploy job, before and after
the deploy. Uses NO cloud credential and reads NO database data.

  rules_attest.py --env stg                       -> class=<original|transitional|final>, version=<id> to $GITHUB_OUTPUT
  rules_attest.py --env stg --expect-version ID   -> re-check after the deploy (exit 1 if the marker changed)

What OK means (revision 4, corrected): the marker of the LATEST COMPLETE, CREDENTIALED, SIGNED-OR-RECORDED rules state
is PRESENT in the live rules, no broad/wildcard read exists around it, and no rules write is unresolved. It does NOT
by itself prove the rest of the live document is unchanged; that relies on the trust assumptions in
IMPLEMENTATION-PLAN.md (only the approval-gated CI identity and the owner, emergency-only, can publish rules; any
manual change is followed by reconciliation). The complete check is `rules_deploy.py verify` (approval-gated).

Candidates come ONLY from trusted evidence:
  * the authoritative record (last successful deployment or signed ok outcome / owner resolution): ONLY its file;
  * otherwise owner-reviewed baselines with a marker; plus owner-accepted live states with a marker.
Exit 0 only for a single verified match. UNKNOWN / AMBIGUOUS / ERROR / unresolved write / evidence failure -> exit 1.
"""
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rules_deploy as R, rules_marker as M, evidence as EV

def candidates(env, repo, token):
    h = R.history(env, repo, token)
    if h["unresolved"]:
        u = h["unresolved"][0]
        raise R.Stop("an UNRESOLVED rules write exists (run %s/%s, outcome %s); Hosting waits for its resolution" % (u["run"], u["attempt"], u["outcome"]))
    out = {}
    a = h["authoritative"]
    if a:
        vid = M.marker_of(R.parse_tree(a["text"]))
        if not vid: raise R.Stop("the authoritative rules state (%s) carries no valid version marker" % a["source"])
        out["%s: %s at %s" % (a["source"], a["file"], a["sha"][:12])] = (vid, a["class"])
    else:
        out.update({"baseline " + n: (b["marker"], b["class"]) for n, b in R.baselines(env).items() if b.get("marker")})
    for x in R.resolutions(env)["accept_live"]:
        if x.get("marker"): out["owner-accepted live state"] = (x["marker"], x["class"])
    return out

def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--env", required=True, choices=["stg"]); ap.add_argument("--expect-version")
    a = ap.parse_args(argv)
    outp = os.environ.get("GITHUB_OUTPUT")
    def emit(k, v):
        if outp:
            with open(outp, "a") as f: f.write("%s=%s\n" % (k, v))
    try:
        base = R.instance_base(a.env)
        if a.expect_version:
            st = M.attest(base, {"expected": (a.expect_version, "?")})
            ok = st[0] == "OK"
            print("re-check: marker %s %s" % (a.expect_version[:12], "is STILL PRESENT" if ok else "is NO LONGER PRESENT (%s)" % st[0]))
            return 0 if ok else 1
        cands = candidates(a.env, os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"])
        if not cands:
            print("UNKNOWN: no attestable candidate (no marked baseline and no authoritative marked rules state)"); emit("class", "UNKNOWN"); return 1
        st, name, cls, vid = M.attest(base, cands)
        if st != "OK":
            print("%s: live staging rules not attested (%d candidate(s))" % (st, len(cands))); emit("class", st); return 1
        print("attested (marker present; complete integrity last established by: %s): %s, class %s" % (name, vid[:12], cls))
        emit("class", cls); emit("version", vid)
        s = os.environ.get("GITHUB_STEP_SUMMARY")
        if s:
            with open(s, "a") as f:
                f.write("Staging rules: marker `%s` present (class **%s**). Complete integrity last established by: %s. "
                        "Presence check only; see IMPLEMENTATION-PLAN.md, Trust assumptions.\n\n" % (vid, cls, name))
        return 0
    except (R.Stop, EV.Stop) as e:
        print("UNVERIFIED:", e); emit("class", "UNVERIFIED"); return 1

if __name__ == "__main__":
    sys.exit(main())
