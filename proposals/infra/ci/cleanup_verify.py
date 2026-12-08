#!/usr/bin/env python3
"""Proposed location: .github/ci/cleanup_verify.py, installed to /opt/darts-ci (revision 25). Run as root by the
workflow's "Verify cleanup" step (if: always()) BEFORE any step that holds a runtime token. Kills any remaining
sandbox process, then requires: (1) no process of the sandbox user exists, POSITIVELY observed (revision 26: pgrep
exit 1; exit 0 = found; any other exit or no answer = NOT VERIFIED, as is a pkill error); (2) every step that ci_run.sh started
(<name>.started) also has its <name>.clean marker, which ci_run.sh writes only after it verified that all sandbox
processes were gone. A missing marker means a wrapper was killed before its own cleanup (e.g. SIGKILL on timeout or
cancellation): the result is FAIL and the workflow uploads nothing. Prints fixed text and counts only.
Exit 0 verified; 1 not verified.
"""
import os, re, subprocess, sys, time

STATE, USER = "/var/lib/darts-ci", "darts-test"
PGREP, PKILL = "/usr/bin/pgrep", "/usr/bin/pkill"

class NotVerified(Exception): pass

def run(cmd):
    try: return subprocess.run(cmd, capture_output=True, text=True, timeout=30).returncode
    except (OSError, subprocess.TimeoutExpired): return None

def procs_state(run=run):
    """Revision 26: pgrep exit 0 = found, 1 = none, anything else (or no answer) = NOT VERIFIED."""
    rc = run([PGREP, "-u", USER])
    if rc == 1: return "none"
    if rc == 0: return "found"
    raise NotVerified("pgrep exit %s" % rc)

def verify(state=STATE, kill=True, run=run, sleep=time.sleep, polls=10):
    problems = []
    try:
        if kill:
            k = run([PKILL, "-KILL", "-u", USER])
            if k not in (0, 1): raise NotVerified("pkill exit %s" % k)
            for _ in range(polls):
                if procs_state(run) == "none": break
                sleep(1)
        if procs_state(run) != "none": problems.append("sandbox processes still running")
    except NotVerified as e:
        problems.append("process state NOT VERIFIED (%s)" % e)
    try: names = os.listdir(state)
    except OSError: return problems + ["state directory unreadable"]
    started = {n[:-8] for n in names if n.endswith(".started") and re.fullmatch(r"[a-z0-9-]{1,40}\.started", n)}
    cleaned = {n[:-6] for n in names if n.endswith(".clean")}
    if not started: problems.append("no step was started (nothing to verify)")
    missing = sorted(started - cleaned)
    if missing: problems.append("%d step(s) without verified cleanup" % len(missing))
    return problems

if __name__ == "__main__":
    if os.getuid() != 0: print("cleanup NOT verified: must run as root"); sys.exit(1)
    p = verify()
    for x in p: print("cleanup problem: %s" % x)
    print("cleanup %s" % ("verified" if not p else "NOT verified: no evidence will be uploaded"))
    sys.exit(0 if not p else 1)
