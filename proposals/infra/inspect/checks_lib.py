#!/usr/bin/env python3
"""Small helpers used by owner_checks.sh, kept in Python so they can be unit-tested (revision 8).

  checks_lib.py o4 < testable.json     -> one summary line; exit 0 PASS / 1 FAIL
  checks_lib.py sanitize < text        -> the same text with e-mail addresses and token-like strings masked

O4 uses darts_infra.testable_status, the SAME rule `plan` uses (revision 8): exact name, exactly one entry per
permission; absent level = SUPPORTED (API default, shown as such); SUPPORTED/TESTING usable; NOT_SUPPORTED, null,
empty, unknown or non-string level -> FAIL; onlyInPredefinedRoles or apiDisabled true -> FAIL; non-boolean flags,
duplicates or unparseable output -> FAIL. Metadata only: deploy and rollback are proven only by H3/H4.
"""
import json, os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "setup"))
import darts_infra as D

HOSTING = ("firebasehosting.sites.get", "firebasehosting.sites.update")
OUR_SA = re.compile(r"github-[a-z0-9-]+@darts-scorer-(?:staging|security)\.iam\.gserviceaccount\.com")
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")
TOKEN = re.compile(r"\b(?:ya29\.[A-Za-z0-9._-]+|gh[opsu]_[A-Za-z0-9]{10,}|github_pat_[A-Za-z0-9_]{10,}|AIza[0-9A-Za-z_-]{20,})")

def sanitize(text):
    text = TOKEN.sub("<token>", text)
    return EMAIL.sub(lambda m: m.group(0) if OUR_SA.fullmatch(m.group(0)) else "<email>", text)

def o4(text):
    try: d = json.loads(text)
    except ValueError: return False, "O4 output is not JSON (unparseable); no decision possible"
    if not isinstance(d, list): return False, "O4 output is not a JSON list"
    parts, ok = [], True
    for p in HOSTING:
        hits = [x for x in d if isinstance(x, dict) and x.get("name") == p]
        short = "sites." + p.split(".")[-1]
        if len(hits) != 1: parts.append("%s=%s" % (short, "ABSENT" if not hits else "DUPLICATE")); ok = False; continue
        usable, label = D.testable_status(hits[0]); ok = ok and usable
        parts.append("%s=%s" % (short, label))
    return ok, "; ".join(parts)

if __name__ == "__main__":
    if sys.argv[1:] == ["o4"]:
        ok, line = o4(sys.stdin.read()); print(line); sys.exit(0 if ok else 1)
    if sys.argv[1:] == ["sanitize"]:
        sys.stdout.write(sanitize(sys.stdin.read())); sys.exit(0)
    sys.exit("usage: checks_lib.py o4|sanitize < file")
