#!/usr/bin/env python3
"""Proposed location: .github/ci/cleanup_verify.py, installed to /opt/darts-ci (revision 25). Run as root by the
workflow's "Verify cleanup" step (if: always()) BEFORE any step that holds a runtime token. Kills any remaining
sandbox process, then requires: (1) no process of the sandbox user exists; (2) every step that ci_run.sh started
(<name>.started) also has its <name>.clean marker, which ci_run.sh writes only after it verified that all sandbox
processes were gone. A missing marker means a wrapper was killed before its own cleanup (e.g. SIGKILL on timeout or
cancellation): the result is FAIL and the workflow uploads nothing. Prints fixed text and counts only.
Exit 0 verified; 1 not verified.
"""
import os, re, subprocess, sys, time

STATE, USER = "/var/lib/darts-ci", "darts-test"

def alive(user=USER):
    r = subprocess.run(["pgrep", "-u", user], capture_output=True, text=True)
    return [p for p in r.stdout.split() if p.strip()] if r.returncode == 0 else []

def verify(state=STATE, kill=True, alive=alive, sleep=time.sleep):
    if kill:
        subprocess.run(["pkill", "-KILL", "-u", USER], capture_output=True)
        for _ in range(10):
            if not alive(): break
            sleep(1)
    problems = []
    if alive(): problems.append("sandbox processes still running")
    try: names = os.listdir(state)
    except OSError: return ["state directory unreadable"]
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
