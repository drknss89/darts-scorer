import hashlib, os, stat, sys

# Post-merge check of PR #40 item 1: the phase-5 helper in the QA tree comes from the ADOPTED HARNESS (80e2741),
# is the only file under tools/, is a regular file, and none of the candidate's other tools/ files are present.
# Reads only the QA tree; imports nothing from the candidate or the harness.
EXPECT = "230784adf978bfdcee768d9972d9279d613c24236e9cde1f3ae14d59067a3e62"   # tools/cleanup_dryrun.py at 80e2741
root = os.environ.get("QA_ROOT", "")
ok = 0
def check(cond, name):
    global ok
    print(("PASS " if cond else "FAIL ") + name, flush=True)
    ok += bool(cond)
tools = os.path.join(root, "tools")
listing = sorted(os.listdir(tools)) if root and os.path.isdir(tools) and not os.path.islink(tools) else None
check(listing == ["cleanup_dryrun.py"], "helper is the only file under tools")
p = os.path.join(tools, "cleanup_dryrun.py")
st = os.lstat(p) if listing else None
check(st is not None and stat.S_ISREG(st.st_mode), "helper is a regular file")
check(st is not None and hashlib.sha256(open(p, "rb").read()).hexdigest() == EXPECT, "helper matches the adopted harness copy")
check(all(not os.path.lexists(os.path.join(tools, n)) for n in ("build_sec.py", "make_staging.py", "staging-rules.sh")),
      "candidate tools are absent")
check(os.path.isfile(os.path.join(root, "tests", "phase5", "cleanup_test.py")), "phase5 test that imports the helper is present")
print("TOTAL %d/5 %s" % (ok, "PASS" if ok == 5 else "FAIL"), flush=True)
sys.exit(0 if ok == 5 else 1)
