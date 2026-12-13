#!/usr/bin/env python3
"""Proposed location: .github/ci/evidence_collect.py, installed to /usr/lib/darts-ci (revision 24, item 5). Runs AS THE
SANDBOX USER (ci_run.sh, offline), after every other sandbox process has been killed, so it can read only what that
user can read and never needs a privileged read of attacker-controlled paths.

  evidence_collect.py tests|prepare|qa <work-dir>     -> one JSON bundle on stdout (ci_run.sh stores it root-only)

Only an ALLOWLIST of names is read. Each is opened component by component with O_NOFOLLOW from the work directory
(symlinked or renamed ancestors are refused), must be a regular file with exactly one link, owned by the sandbox
user, and at most the bound for its type; reads are bounded; content must be strict UTF-8 without NUL. Anything
else is reported as rejected (by name class only), never read.
"""
import base64, json, os, stat, sys

ALLOW = {"tests": {"logs/summary.json": 256 * 1024},
         "qa": {"logs/qa-summary.json": 512 * 1024},   # QA runner (design patch, NOT ACTIVE)
         "prepare": {"out/r0-package-lock.json": 8 * 1024 * 1024, "out/rules-tests-package-lock.json": 8 * 1024 * 1024,
                     "out/requirements.txt": 64 * 1024, "out/binaries-candidates.json": 64 * 1024,
                     "out/chromium-origin-comparison.json": 64 * 1024}}

def read_safely(root_fd, rel, bound, uid):
    parts = rel.split("/")
    fd = os.dup(root_fd)
    try:
        for d in parts[:-1]:
            nfd = os.open(d, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=fd); os.close(fd); fd = nfd
        f = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC, dir_fd=fd)
    finally: os.close(fd)
    try:
        st = os.fstat(f)
        if not stat.S_ISREG(st.st_mode): return None, "not a regular file"
        if st.st_nlink != 1: return None, "hard-linked"
        if st.st_uid != uid: return None, "unexpected owner"
        if st.st_size > bound: return None, "too large"
        data = b""
        while len(data) <= bound:
            b = os.read(f, min(1 << 20, bound + 1 - len(data)))
            if not b: break
            data += b
        if len(data) > bound: return None, "too large"
    finally: os.close(f)
    try: text = data.decode("utf-8", "strict")
    except UnicodeDecodeError: return None, "not UTF-8"
    if "\x00" in text: return None, "contains NUL"
    return text, None

def main(argv=None):
    a = sys.argv[1:] if argv is None else argv
    if len(a) != 2 or a[0] not in ALLOW: print(json.dumps({"error": "usage"})); return 2
    uid = os.getuid()
    root = os.open(a[1], os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    files, rejected = {}, {}
    for rel, bound in ALLOW[a[0]].items():
        try: text, why = read_safely(root, rel, bound, uid)
        except FileNotFoundError: text, why = None, "missing"
        except OSError: text, why = None, "unreadable or symlinked path"
        if why: rejected[rel] = why
        else: files[rel] = base64.b64encode(text.encode("utf-8")).decode("ascii")
    sys.stdout.write(json.dumps({"kind": a[0], "files": files, "rejected": rejected}, sort_keys=True)); sys.stdout.flush()
    return 0

if __name__ == "__main__":
    sys.exit(main())
