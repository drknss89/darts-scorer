#!/usr/bin/env python3
"""Proposed location: .github/ci/ci_targets.py on main (revision 23). Reads the REVIEWED targets file
(.github/ci-tests/targets.json, changed only by code-owner-reviewed PRs) and prints step outputs. Fails closed.
  ci_targets.py prepare|tests <trusted-root>     -> r0=<sha> i4=<sha> playwright=<version>  (GITHUB_OUTPUT format)
prepare uses i4_base_sha (no lockfile yet); tests needs i4_test_sha (the reviewed lockfile commit), the reviewed
R0 lockfile and requirements in .github/ci-tests/, and reviewed binary sha256 values (revision 24).
"""
import json, os, re, sys
SHA, VER = re.compile(r"\A[0-9a-f]{40}\Z"), re.compile(r"\A\d+\.\d+\.\d+\Z")
KEYS = {"_comment", "r0_sha", "i4_base_sha", "i4_test_sha", "playwright", "binary_hosts", "binaries"}

def targets(mode, root):
    with open(os.path.join(root, ".github", "ci-tests", "targets.json")) as f: t = json.load(f)
    if set(t) != KEYS: raise SystemExit("STOP: unexpected keys in targets.json")
    if not SHA.match(t["r0_sha"] or "") or not VER.match(t["playwright"] or ""): raise SystemExit("STOP: malformed r0_sha or playwright")
    if mode == "prepare":
        i4 = t["i4_base_sha"]
    else:
        i4 = t["i4_test_sha"]
        for rel in ("r0/package-lock.json", "requirements.txt"):
            if not os.path.isfile(os.path.join(root, ".github", "ci-tests", rel)): raise SystemExit("STOP: reviewed %s missing on main" % rel)
        b = t["binaries"]
        if not (isinstance(b, list) and b and all(isinstance(e, dict) and re.fullmatch(r"[0-9a-f]{64}", str(e.get("sha256"))) for e in b)):
            raise SystemExit("STOP: no independently reviewed binary sha256 values (no trust on first use)")
        for e in b:   # revision 25: authenticated upstream provenance, or a recorded owner risk acceptance
            p = e.get("provenance") or {}
            if p.get("type") == "upstream-package": continue
            if p.get("type") == "npm-integrity" and e.get("kind") == "npm-members" and re.fullmatch(r"sha512-[A-Za-z0-9+/]{86}==", str(e.get("integrity"))):
                continue          # r3: npm registry tarball pinned by its sha512 integrity + sha256 (fetch_binaries.py)
            if not (p.get("type") == "none" and re.fullmatch(r"issue-10#\d{6,12}", str(p.get("risk_acceptance")))):
                raise SystemExit("STOP: %s has no authenticated provenance and no recorded owner risk acceptance" % e.get("name"))
    if not SHA.match(i4 or ""): raise SystemExit("STOP: %s not set to a full commit SHA" % ("i4_base_sha" if mode == "prepare" else "i4_test_sha"))
    return {"r0": t["r0_sha"], "i4": i4, "playwright": t["playwright"]}

if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("prepare", "tests"): raise SystemExit("usage: ci_targets.py prepare|tests <trusted-root>")
    for k, v in targets(sys.argv[1], sys.argv[2]).items(): print("%s=%s" % (k, v))
