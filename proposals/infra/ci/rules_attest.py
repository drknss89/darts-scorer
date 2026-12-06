#!/usr/bin/env python3
"""Proposed location: .github/ci/rules_attest.py on main (run by the `attest` job of trusted-stg-hosting.yml).

Establishes the ACTUAL rules on the shared staging database, read-only, with its own identity
(github-stg-rules-reader, custom role dartsRtdbRulesReader). The Hosting identity never gets database access; this
job hands the Hosting job only a class name and a hash.

  rules_attest.py --env stg [--expect-hash HEX]

1. read the live rules (GET /.settings/rules.json; 3 tries; malformed or unreadable -> UNVERIFIED, exit 1)
2. name them by comparing the canonical hash with trusted evidence only:
     - the rules file of the last SUCCESSFUL `stg-rules` deployment (GitHub record + the file at that commit), and
     - the trusted baselines in rules-known-states.json (owner-reviewed on main)
   Caller-branch files are never used to name a state.
3. writes `class=<original|transitional|final>` and `hash=<sha256>` to $GITHUB_OUTPUT; exit 0.
   No match -> class=UNKNOWN, exit 1 (the Hosting job does not run).
--expect-hash (post-deploy re-check): exit 1 if the live rules changed since the first attestation.
Nothing is printed except hashes, names and HTTP status codes.
"""
import argparse, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rules_deploy as R

def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--env", required=True, choices=["stg"]); ap.add_argument("--expect-hash")
    a = ap.parse_args(argv)
    out = os.environ.get("GITHUB_OUTPUT")
    def emit(k, v):
        if out:
            with open(out, "a") as f: f.write("%s=%s\n" % (k, v))
    try:
        url = R.instance_url(a.env)
        code, live, _ = R.read_live(url, os.environ["ACCESS_TOKEN"])
        if live is None:
            print("UNVERIFIED: live rules not readable (HTTP %s)%s" % (code, "; do NOT widen permissions; report" if code in (401, 403) else ""))
            emit("class", "UNVERIFIED"); return 1
        if a.expect_hash:
            same = live == a.expect_hash
            print("re-check: live %s, attested %s: %s" % (live[:16], a.expect_hash[:16], "UNCHANGED" if same else "CHANGED DURING THE DEPLOY"))
            return 0 if same else 1
        known = {}
        s, _ = R.history(a.env, os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"])
        if s: known["last successful stg-rules deployment %s (%s)" % (s[0][:12], s[1])] = (s[2], s[3])
        known.update({"baseline " + k: v for k, v in R.baselines(a.env).items()})
        hit = [(n, c) for n, (h, c) in known.items() if h == live]
        if not hit:
            print("UNKNOWN: live rules %s match no trusted state" % live[:16]); emit("class", "UNKNOWN"); emit("hash", live); return 1
        name, cls = hit[0]
        print("live rules %s = %s (class %s)" % (live[:16], name, cls)); emit("class", cls); emit("hash", live)
        s2 = os.environ.get("GITHUB_STEP_SUMMARY")
        if s2:
            with open(s2, "a") as f: f.write("Staging database rules (attested, read-only): **%s** (`%s`, %s)\n\n" % (cls, live, name))
        return 0
    except R.Stop as e:
        print("UNVERIFIED:", e); emit("class", "UNVERIFIED"); return 1

if __name__ == "__main__":
    sys.exit(main())
