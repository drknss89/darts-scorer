#!/usr/bin/env python3
"""Proposed location: .github/ci/rules_target.py on main. Trusted validation of the caller's rules/deploy-target.json
and of the rules file it names, done before any test or credential. Prints shell-safe KEY=VALUE lines.

Rejects: a missing / symlinked / non-regular / oversized file, duplicate JSON keys anywhere, JSON other than exactly {"env", "file"}, an env that is
not the one derived from the ref by the trusted workflow, a file outside ALLOWED_TARGETS, rules that are not exactly
{"rules": {...}}, production identifiers, and (STG) rules without a valid self-consistent version marker.
"""
import argparse, hashlib, json, os, shutil, stat, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rules_deploy as R, rules_marker as M

MAX = 512 * 1024

def regular(root, rel):
    p = os.path.join(root, rel)
    if not os.path.lexists(p): raise R.Stop("%s missing" % rel)
    if not os.path.realpath(p).startswith(os.path.realpath(root) + os.sep): raise R.Stop("%s resolves outside the checkout" % rel)
    st = os.lstat(p)
    if stat.S_ISLNK(st.st_mode) or not stat.S_ISREG(st.st_mode): raise R.Stop("%s is not a regular file" % rel)
    parts = rel.split("/")
    for i in range(1, len(parts)):
        if os.path.islink(os.path.join(root, *parts[:i])): raise R.Stop("%s has a symlinked directory" % rel)
    if st.st_size > MAX: raise R.Stop("%s too large" % rel)
    return open(p, "rb").read()

def check(caller, env):
    try: t = json.loads(regular(caller, "rules/deploy-target.json"), object_pairs_hook=R._no_dups)
    except ValueError: raise R.Stop("deploy-target.json is not JSON")
    if not isinstance(t, dict) or set(t) != {"env", "file"} or t["env"] != env: raise R.Stop("deploy-target.json must be exactly {env: %s, file}" % env)
    if t["file"] not in R.ALLOWED_TARGETS: raise R.Stop("target %r not allowed" % t["file"])
    raw = regular(caller, t["file"]); text = raw.decode("utf-8")
    if any(f in text for f in R.FORBIDDEN): raise R.Stop("target mentions production")
    tree = R.parse_tree(text)
    if env == "stg" and not M.marker_of(tree): raise R.Stop("staging rules must carry a valid version marker (rules_marker.py)")
    return t["file"], R.ALLOWED_TARGETS[t["file"]], raw

def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--caller", required=True); ap.add_argument("--env", required=True, choices=list(R.ENVS))
    ap.add_argument("--copy-to")
    a = ap.parse_args(argv)
    try:
        f, cls, raw = check(a.caller, a.env)
    except R.Stop as e:
        print("STOP:", e, file=sys.stderr); return 1
    if a.copy_to:
        with open(a.copy_to, "xb") as o: o.write(raw)
    print("target=%s\nclass=%s\nsha256=%s" % (f, cls, hashlib.sha256(raw).hexdigest())); return 0

if __name__ == "__main__":
    sys.exit(main())
