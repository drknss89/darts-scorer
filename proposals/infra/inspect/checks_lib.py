#!/usr/bin/env python3
"""Small parsers used by owner_checks.sh (revision 7), kept in Python so they can be unit-tested.

  checks_lib.py o4 < testable.json     -> one summary line; exit 0 PASS / 1 FAIL

O4 discrepancy found in revision 6: `--format='value(name,customRolesSupportLevel)'` prints an EMPTY second column
when the level is SUPPORTED, because the API omits an enum field that has its default value (SUPPORTED is the
default of CustomRolesSupportLevel). The awk parser read that empty column as "missing". Revision 7 requests JSON
and reads the metadata explicitly:
  * the exact permission name must be present (no substring match);
  * customRolesSupportLevel absent -> SUPPORTED (API default, reported as such); SUPPORTED or TESTING -> usable;
    NOT_SUPPORTED or any other value -> FAIL;
  * onlyInPredefinedRoles true -> FAIL;
  * unparseable or non-list output -> FAIL (never "missing", never PASS).
This is METADATA only; whether Hosting deploy and rollback work with the custom role is proven only by H3/H4.
"""
import json, sys

HOSTING = ("firebasehosting.sites.get", "firebasehosting.sites.update")

def o4(text):
    try: d = json.loads(text)
    except ValueError: return False, "O4 output is not JSON (unparseable); no decision possible"
    if not isinstance(d, list): return False, "O4 output is not a JSON list"
    by = {x.get("name"): x for x in d if isinstance(x, dict)}
    parts, ok = [], True
    for p in HOSTING:
        x = by.get(p)
        if x is None: parts.append("%s=ABSENT" % p.split(".")[-1]); ok = False; continue
        lvl = x.get("customRolesSupportLevel")
        shown = "SUPPORTED (field omitted = API default)" if lvl is None else lvl
        if x.get("onlyInPredefinedRoles"): shown += ", onlyInPredefinedRoles"; ok = False
        elif (lvl or "SUPPORTED") not in ("SUPPORTED", "TESTING"): ok = False
        if x.get("apiDisabled"): shown += ", apiDisabled"
        parts.append("sites.%s=%s" % (p.split(".")[-1], shown))
    return ok, "; ".join(parts)

if __name__ == "__main__":
    if sys.argv[1:] == ["o4"]:
        ok, line = o4(sys.stdin.read()); print(line); sys.exit(0 if ok else 1)
    sys.exit("usage: checks_lib.py o4 < file")
