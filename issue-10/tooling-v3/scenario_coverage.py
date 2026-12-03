#!/usr/bin/env python3
"""Checks that a plan keeps all 59 physical scenarios of issue #10 comment 7394285599 and their original pass criteria.
usage: python3 scenario_coverage.py <original comment .md> <new plan .md>
Every id A1..I3 must appear exactly once as a table row; each row's Expected cell must contain the original Expected
text verbatim, except A7 and B2, which were replaced for safety (production credentials / production join) and must
say so ("Original criterion … retired")."""
import re, sys
def rows(md, start=None, end=None):
    if start: md = md[md.index(start):]
    if end: md = md[:md.index(end)]
    r = {}
    for line in md.splitlines():
        m = re.match(r"^\| ([A-I]\d+) \|(.*)\|\s*$", line)
        if m: r.setdefault(m.group(1), []).append([c.strip() for c in m.group(2).split(" | ")])
    return r
orig = rows(open(sys.argv[1]).read(), "## 3. Physical-device test plan", "**Minimum set before Phase B:**")
new = rows(open(sys.argv[2]).read())
bad = []
for i, (cells,) in sorted(orig.items()):
    if i not in new: bad.append(f"{i}: missing"); continue
    if len(new[i]) != 1: bad.append(f"{i}: {len(new[i])} rows"); continue
    exp = cells[-1]; row = " | ".join(new[i][0])
    if i in ("A7", "B2"):
        if "retired" not in row: bad.append(f"{i}: replacement does not state the retired original criterion")
    elif exp not in row: bad.append(f"{i}: original Expected text not found verbatim")
extra = sorted(set(new) - set(orig))
print(f"original scenarios: {len(orig)}; in plan: {len(set(new) & set(orig))}; extra ids: {extra or 'none'}")
for b in bad: print("FAIL", b)
print("RESULT:", "PASS (all 59 present; 57 original criteria verbatim; A7, B2 replaced with the retired criterion stated)" if not bad and len(orig) == 59 else "FAIL")
sys.exit(0 if not bad and len(orig) == 59 else 1)
