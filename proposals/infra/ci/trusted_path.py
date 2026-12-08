#!/usr/bin/env python3
"""Proposed location: .github/ci/trusted_path.py (installed to /opt/darts-ci by ci_sandbox.sh). Revision 24, item 4.
Verifies that trusted tools cannot be changed by the sandbox user: every ancestor of the tool directory and every
entry under it is owned by root, is not a symlink, is not group- or world-writable, and every file is a regular file
with exactly one link. Run as root immediately before each use (ci_run.sh). Exit 0 verified, 1 not.
Because every ancestor is root-owned and not writable by others, nothing can be renamed or substituted after the
check (no time-of-check/time-of-use gap for unprivileged users).
"""
import os, stat, sys

def problems(root, lstat=os.lstat, walk=os.walk):
    p = []
    root = os.path.abspath(root)
    parts = root.split(os.sep)
    for i in range(1, len(parts) + 1):
        d = os.sep.join(parts[:i]) or os.sep
        try: st = lstat(d)
        except OSError: p.append("ancestor %s unreadable" % d); continue
        if stat.S_ISLNK(st.st_mode): p.append("ancestor %s is a symlink" % d)
        elif not stat.S_ISDIR(st.st_mode): p.append("ancestor %s not a directory" % d)
        if st.st_uid != 0: p.append("ancestor %s not owned by root" % d)
        if st.st_mode & 0o022: p.append("ancestor %s writable by group/others" % d)
    for base, dirs, files in walk(root):
        for n in dirs + files:
            f = os.path.join(base, n)
            try: st = lstat(f)
            except OSError: p.append("%s unreadable" % f); continue
            if st.st_uid != 0: p.append("%s not owned by root" % f)
            if st.st_mode & 0o022: p.append("%s writable by group/others" % f)
            if stat.S_ISDIR(st.st_mode): continue
            if not stat.S_ISREG(st.st_mode): p.append("%s is not a regular file" % f)
            elif st.st_nlink != 1: p.append("%s has %d links" % (f, st.st_nlink))
    return p

if __name__ == "__main__":
    if len(sys.argv) != 2: print("usage: trusted_path.py DIR"); sys.exit(2)
    pr = problems(sys.argv[1])
    for x in pr[:20]: print("TRUSTED-PATH FAIL %s" % x)
    print("trusted path %s" % ("verified" if not pr else "NOT verified (%d problems)" % len(pr)))
    sys.exit(0 if not pr else 1)
