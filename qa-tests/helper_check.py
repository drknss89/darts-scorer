import hashlib, os, stat, sys

# Post-merge check of PR #40 item 1: the phase-5 helper in the QA tree comes from the ADOPTED HARNESS (80e2741),
# is the only entry under tools/, is a regular file, and none of the candidate's other tools/ files are present.
# Reads only the QA tree (never follows a symlink, never opens a special file); imports nothing from the candidate or
# the harness. rev 2 (review 7678586478): no-follow open + fstat, context managers, absolute QA_ROOT required first.
# rev 3 (review 7679586541): read/fstat errors after open are a named FAIL; the self-test cleans up its temp dirs.
EXPECT = "230784adf978bfdcee768d9972d9279d613c24236e9cde1f3ae14d59067a3e62"   # tools/cleanup_dryrun.py at 80e2741
NAMES = ("helper is the only file under tools", "helper is a regular file", "helper matches the adopted harness copy",
         "candidate tools are absent", "phase5 test that imports the helper is present")

def regular_sha256(path):
    """sha256 of a regular file opened without following symlinks and never blocking on a FIFO/device; else None."""
    try:
        st = os.lstat(path)
        if not stat.S_ISREG(st.st_mode): return None
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | getattr(os, "O_CLOEXEC", 0))
    except OSError: return None
    try:
        with os.fdopen(fd, "rb") as f:
            if not stat.S_ISREG(os.fstat(f.fileno()).st_mode): return None
            h = hashlib.sha256()
            for chunk in iter(lambda: f.read(1 << 16), b""): h.update(chunk)
            return h.hexdigest()
    except OSError: return None          # rev 3: a read/fstat error is a named FAIL, never an exception

def is_regular(path):
    try: return stat.S_ISREG(os.lstat(path).st_mode)
    except OSError: return False

def results(root):
    if not root or not os.path.isabs(root): return [False] * len(NAMES)
    tools = os.path.join(root, "tools")
    try: tdir = stat.S_ISDIR(os.lstat(tools).st_mode)
    except OSError: tdir = False
    try: listing = sorted(os.listdir(tools)) if tdir else None
    except OSError: listing = None
    p = os.path.join(tools, "cleanup_dryrun.py")
    reg = bool(listing) and is_regular(p)
    return [listing == ["cleanup_dryrun.py"],
            reg,
            reg and regular_sha256(p) == EXPECT,
            tdir and listing is not None and all(not os.path.lexists(os.path.join(tools, n))
                                                 for n in ("build_sec.py", "make_staging.py", "staging-rules.sh")),
            is_regular(os.path.join(root, "tests", "phase5", "cleanup_test.py"))]

if __name__ == "__main__":
    r = results(os.environ.get("QA_ROOT", ""))
    for ok, name in zip(r, NAMES): print(("PASS " if ok else "FAIL ") + name, flush=True)
    n = sum(r)
    print("TOTAL %d/%d %s" % (n, len(NAMES), "PASS" if n == len(NAMES) else "FAIL"), flush=True)
    sys.exit(0 if n == len(NAMES) else 1)
