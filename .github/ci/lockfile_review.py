#!/usr/bin/env python3
"""READ-ONLY review of the trusted rules-test lockfile (D7; revision 21). Safe to paste.

  python3 proposals/infra/inspect/lockfile_review.py <path>/.github/rules-tests/package-lock.json [package.json]

Checks (each failure is listed; any failure -> exit 1, unreadable input -> exit 2):
  * lockfileVersion 3; the root entry ("") declares exactly the devDependencies of package.json, same versions;
  * the three direct dependencies resolve to exactly the pinned versions;
  * EVERY package entry: resolved from https://registry.npmjs.org/ (no git, file, link, http or other registry) and
    exactly ONE integrity value that is a complete SHA-512 Subresource Integrity string (revision 22): the prefix
    "sha512-", then canonical standard Base64 (A-Z a-z 0-9 + /, padding "=="), 88 characters, decoding to exactly
    64 bytes; nothing else (no second hash, no options, no whitespace, no URL-safe alphabet). No "link": true
    entries. Entries marked "inBundle": true carry no resolved/integrity of their own (they are inside the parent's
    verified tarball); they are accepted only that way and counted;
  * reports (does not fail on) the number of packages and those that declare install scripts (npm ci runs with
    --ignore-scripts, so they are not executed).
Prints the file's SHA-256 so it can be compared with the owner's Cloud Shell value. No network access.
"""
import base64, binascii, hashlib, json, os, re, sys

PINNED = {"@firebase/rules-unit-testing": "5.0.2", "firebase": "12.19.0", "firebase-tools": "15.37.0"}
SRI512 = re.compile(r"\Asha512-([A-Za-z0-9+/]{86}==)\Z")

def sha512_sri_ok(v):
    """Revision 22: full validation, not just the prefix. True only for one canonical sha512 SRI value."""
    if not isinstance(v, str): return False
    m = SRI512.match(v)
    if not m: return False
    try: raw = base64.b64decode(m.group(1), validate=True)
    except (binascii.Error, ValueError): return False
    return len(raw) == 64 and base64.b64encode(raw).decode("ascii") == m.group(1)

REG = re.compile(r"^https://registry\.npmjs\.org/[@A-Za-z0-9._/%-]+/-/[A-Za-z0-9._%-]+\.tgz$")

R0_PINNED = {"@firebase/rules-unit-testing": "5.0.2", "firebase": "12.19.0", "firebase-tools": "15.37.0", "axe-core": "4.11.0"}
EXACT = re.compile(r"\A\d+\.\d+\.\d+\Z")

def review(lock_text, pkg, pinned=None):
    """pinned: the exact direct devDependencies expected (default: the trusted rules-test set). Revision 23 also uses
    R0_PINNED for the security branch's tests/package.json. Every pinned version must be exact (no ranges)."""
    pinned = PINNED if pinned is None else pinned
    problems, info = [], []
    if not all(isinstance(v, str) and EXACT.match(v) for v in pinned.values()): return ["pinned versions must be exact"], info
    if (pkg or {}).get("dependencies") or (pkg or {}).get("optionalDependencies"): problems.append("package.json has non-dev dependencies")
    try: L = json.loads(lock_text)
    except ValueError: return ["lockfile is not JSON"], info
    if L.get("lockfileVersion") != 3: problems.append("lockfileVersion is %r, want 3" % L.get("lockfileVersion"))
    pk = L.get("packages")
    if not isinstance(pk, dict) or "" not in pk: return problems + ["no packages map with a root entry"], info
    want = (pkg or {}).get("devDependencies") or {}
    if want != pinned: problems.append("package.json devDependencies differ from the pinned set")
    if pk[""].get("devDependencies") != want: problems.append("root entry devDependencies differ from package.json")
    for name, ver in pinned.items():
        e = pk.get("node_modules/" + name)
        if not isinstance(e, dict) or e.get("version") != ver: problems.append("%s resolves to %r, want %s" % (name, (e or {}).get("version"), ver))
    scripts, n, bundled = [], 0, 0
    for path, e in pk.items():
        if path == "": continue
        n += 1
        if not isinstance(e, dict): problems.append("%s: malformed entry" % path); continue
        if e.get("link"): problems.append("%s: link entry" % path); continue
        r, i = e.get("resolved"), e.get("integrity")
        if e.get("inBundle") is True and r is None and i is None:
            bundled += 1; continue
        if not isinstance(r, str) or not REG.match(r): problems.append("%s: resolved %r is not a registry.npmjs.org tarball" % (path, r))
        if not sha512_sri_ok(i): problems.append("%s: integrity is not exactly one valid sha512 value (prefix, Base64, 64-byte digest)" % path)
        if e.get("hasInstallScript"): scripts.append(path.split("node_modules/")[-1])
    info.append("packages: %d (bundled inside a parent tarball: %d)" % (n, bundled))
    info.append("declare install scripts (not run: npm ci --ignore-scripts): %d%s" % (len(scripts), (" - " + ", ".join(sorted(scripts))) if scripts else ""))
    return problems, info

def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv or argv[0] in ("-h", "--help"): print(__doc__); return 0 if argv else 2
    lock = argv[0]; pkgp = argv[1] if len(argv) > 1 else os.path.join(os.path.dirname(lock), "package.json")
    try:
        raw = open(lock, "rb").read(); pkg = json.load(open(pkgp))
    except (OSError, ValueError) as e:
        print("RESULT: UNREADABLE (%s)" % e.__class__.__name__); return 2
    problems, info = review(raw.decode("utf-8", "replace"), pkg)
    print("sha256 %s  %s" % (hashlib.sha256(raw).hexdigest(), os.path.basename(lock)))
    for x in info: print("  " + x)
    for p in problems[:50]: print("  PROBLEM " + p)
    if len(problems) > 50: print("  ... %d more problems" % (len(problems) - 50))
    print("RESULT: %s" % ("PASS" if not problems else "FAIL (%d problems)" % len(problems)))
    return 0 if not problems else 1

if __name__ == "__main__":
    sys.exit(main())
