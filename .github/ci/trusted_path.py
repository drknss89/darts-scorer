#!/usr/bin/env python3
"""Proposed location: .github/ci/trusted_path.py (installed to /usr/lib/darts-ci by ci_sandbox.sh). Revision 24, item 4.
Verifies that trusted tools cannot be changed by the sandbox user: every ancestor of the tool directory and every
entry under it is owned by root, is not a symlink, is not group- or world-writable, and every file is a regular file
with exactly one link. Run as root immediately before each use (ci_run.sh). Exit 0 verified, 1 a property failed,
2 inconclusive (could not be examined, incomplete enumeration). Any non-zero exit blocks use.
Because every ancestor is root-owned and not writable by others, nothing can be renamed or substituted after the
check (no time-of-check/time-of-use gap for unprivileged users).
C1.1 (P2): `trusted_path.py --ancestors-only DIR...` applies exactly the same ancestor rules to each DIR and its
ancestors (DIR included) without walking its contents: the read-only preflight run before any system change. The
rules are unchanged (no sticky-bit or group exception): the hosted image's /opt (0777) fails, as it must.
"""
import os, stat, sys

def ancestors(root, lstat=os.lstat):
    """C1.1: the ancestor rules of check() for root and every ancestor (root included), no walk. -> (failures, inconclusive)"""
    fail, unk = [], []
    parts = os.path.abspath(root).split(os.sep)
    for i in range(1, len(parts) + 1):
        d = os.sep.join(parts[:i]) or os.sep
        try: st = lstat(d)
        except OSError: unk.append("ancestor %s could not be examined" % d); continue
        if stat.S_ISLNK(st.st_mode): fail.append("ancestor %s is a symlink" % d)
        elif not stat.S_ISDIR(st.st_mode): fail.append("ancestor %s not a directory" % d)
        if st.st_uid != 0: fail.append("ancestor %s not owned by root" % d)
        if st.st_mode & 0o022: fail.append("ancestor %s writable by group/others" % d)
    return fail, unk

def check(root, lstat=os.lstat, walk=os.walk):
    """-> (failures, inconclusive). Revision 28: a property that is observed to be wrong is a FAILURE; anything that
    could not be observed (lstat error, a walk error = incomplete enumeration, an empty tree) is INCONCLUSIVE.
    Either one blocks use (exit 1 / exit 2)."""
    root = os.path.abspath(root)
    fail, unk = ancestors(root, lstat)
    errs, n = [], 0
    for base, dirs, files in walk(root, onerror=errs.append):
        for name in dirs + files:
            n += 1
            f = os.path.join(base, name)
            try: st = lstat(f)
            except OSError: unk.append("%s could not be examined" % f); continue
            if st.st_uid != 0: fail.append("%s not owned by root" % f)
            if st.st_mode & 0o022: fail.append("%s writable by group/others" % f)
            if stat.S_ISDIR(st.st_mode): continue
            if not stat.S_ISREG(st.st_mode): fail.append("%s is not a regular file" % f)
            elif st.st_nlink != 1: fail.append("%s has %d links" % (f, st.st_nlink))
    if errs: unk.append("incomplete enumeration (%d error(s))" % len(errs))
    if n == 0 and not errs: unk.append("tool directory empty")
    return fail, unk

def problems(root, lstat=os.lstat, walk=os.walk):
    f, u = check(root, lstat, walk)
    return f + u

if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) >= 2 and a[0] == "--ancestors-only":
        fail, unk = [], []
        for d in a[1:]:
            f, u = ancestors(d); fail += f; unk += u
    elif len(a) == 1 and not a[0].startswith("-"):
        fail, unk = check(a[0])
    else: print("usage: trusted_path.py DIR | --ancestors-only DIR..."); sys.exit(2)
    for x in fail[:20]: print("TRUSTED-PATH FAIL %s" % x)
    for x in unk[:20]: print("TRUSTED-PATH UNVERIFIED %s" % x)
    print("trusted path %s" % ("verified" if not (fail or unk) else "NOT verified (%d failed, %d inconclusive)" % (len(fail), len(unk))))
    sys.exit(1 if fail else 2 if unk else 0)
