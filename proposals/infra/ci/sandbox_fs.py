#!/usr/bin/env python3
"""Proposed location: .github/ci/sandbox_fs.py, installed to /usr/lib/darts-ci (C1.1, P4).
Run by ci_run.sh AS ROOT inside the NEW mount namespace of a sandbox step (online and offline), before the identity
is dropped:  sandbox_fs.py online|offline <sandbox-home> <outer-mount-namespace-inode>
1. refuses unless this process is in a mount namespace different from the one ci_run.sh started in (its inode is
   passed in; so the real system's mount table is never touched) and
   every mount is private (ci_run.sh ran `mount --make-rprivate /`), so nothing propagates in or out;
2. makes EVERY mount read-only, recursively and atomically (mount_setattr(2) with AT_RECURSIVE, so nested mounts are
   covered and no mount is missed);
3. adds the explicit writable allowlist, and nothing else:
     /tmp, /var/tmp, /dev/shm  fresh private tmpfs (1777, nosuid, nodev): nothing written there outlives the step
     <sandbox-home>             a bind of itself made writable (nosuid, nodev): the sandbox's own data
     /proc                      the existing proc mount keeps its previous writability (kernel interface, no storage;
                                its sub-mounts stay read-only)
     /run (offline only)        fresh tmpfs, as before (no daemon sockets)
4. verifies the result from /proc/self/mountinfo: every mount is read-only except exactly the allowlist.
The sandbox user then runs with no capabilities and no_new_privs (setpriv), so it can neither remount nor unmount;
mounts made read-only here are locked against change from any user namespace it might create (kernel rule for less
privileged mount namespaces). ci_isolation_check.py I15 proves all of this as the sandbox user before the workload.
Exit 0 ready; 1 refused / not as expected. Fixed messages only.
"""
import ctypes, os, sys

SYS_MOUNT_SETATTR = 442                     # x86_64 and aarch64 (asm-generic) alike
AT_FDCWD, AT_RECURSIVE = -100, 0x8000
ATTR_RDONLY, ATTR_NOSUID, ATTR_NODEV = 0x1, 0x2, 0x4
MS_BIND, MS_NOSUID, MS_NODEV = 4096, 2, 4
TMPFS = ["/tmp", "/var/tmp", "/dev/shm"]

class MountAttr(ctypes.Structure):
    _fields_ = [("attr_set", ctypes.c_uint64), ("attr_clr", ctypes.c_uint64), ("propagation", ctypes.c_uint64), ("userns_fd", ctypes.c_uint64)]

_libc = None
def libc():
    global _libc
    if _libc is None: _libc = ctypes.CDLL(None, use_errno=True)
    return _libc

def setattr_(path, set_=0, clr=0, recursive=False):
    a = MountAttr(set_, clr, 0, 0)
    r = libc().syscall(SYS_MOUNT_SETATTR, AT_FDCWD, path.encode(), AT_RECURSIVE if recursive else 0, ctypes.byref(a), ctypes.sizeof(a))
    if r != 0:
        e = ctypes.get_errno(); raise OSError(e, os.strerror(e), path)

def mount(src, target, fstype, flags, data):
    r = libc().mount(src.encode() if src else None, target.encode(), fstype.encode() if fstype else None, ctypes.c_ulong(flags), data.encode() if data else None)
    if r != 0:
        e = ctypes.get_errno(); raise OSError(e, os.strerror(e), target)

def unescape(s):
    out, i = "", 0
    while i < len(s):
        if s[i] == "\\" and i + 3 < len(s) and s[i + 1:i + 4].isdigit(): out += chr(int(s[i + 1:i + 4], 8)); i += 4
        else: out += s[i]; i += 1
    return out

def parse_mountinfo(text):
    """-> [(mount point, writable, optional fields, fstype, root)] in mountinfo order."""
    rows = []
    for line in text.splitlines():
        if not line.strip(): continue
        left, sep, right = line.partition(" - ")
        if not sep: raise ValueError("malformed mountinfo")
        f = left.split(" ")
        if len(f) < 6: raise ValueError("malformed mountinfo")
        opts = f[5].split(",")
        rows.append((unescape(f[4]), "rw" in opts, f[6:], right.split(" ")[0], unescape(f[3])))
    return rows

def expected_writable(mode, home):
    w = set(TMPFS) | {home, "/proc"}
    if mode == "offline": w.add("/run")
    return w

def check(rows, mode, home):
    """-> list of problems (empty = as expected). The LAST mount at a mount point is the visible one."""
    allow, probs, top = expected_writable(mode, home), [], {}
    for mp, rw, opt, fstype, root in rows: top[mp] = (rw, fstype, root)
    for mp, rw, opt, fstype, root in rows:
        if any(o.startswith(("shared:", "master:")) for o in opt): probs.append("mount propagation not private")
    for mp, (rw, fstype, root) in sorted(top.items()):
        if rw and mp not in allow: probs.append("writable mount outside the allowlist")
    for mp in sorted(allow):
        if mp not in top: probs.append("allowlisted mount missing"); continue
        rw, fstype, root = top[mp]
        if not rw: probs.append("allowlisted mount not writable")
        if mp in TMPFS or mp == "/run":
            if fstype != "tmpfs": probs.append("allowlisted temporary mount is not a fresh tmpfs")
        elif mp == "/proc":
            if fstype != "proc": probs.append("/proc is not proc")
        elif mp == home and not root.rstrip("/").endswith("/" + os.path.basename(home.rstrip("/"))): probs.append("sandbox home bind has an unexpected source")
    if "/" not in top or top["/"][0]: probs.append("root mount not read-only")
    return sorted(set(probs))

def own_mount_ns(outer):
    try: return outer.isdigit() and os.stat("/proc/self/ns/mnt").st_ino != int(outer)
    except OSError: return False

def main(argv):
    if len(argv) != 3 or argv[0] not in ("online", "offline") or not argv[1].startswith("/home/"):
        print("usage: sandbox_fs.py online|offline /home/<sandbox-user> <outer-mount-ns-inode>"); return 1
    mode, home, outer = argv
    if os.geteuid() != 0: print("sandbox fs: must run as root"); return 1
    if not own_mount_ns(outer): print("sandbox fs: REFUSED (not in a private mount namespace)"); return 1
    try:
        rows = parse_mountinfo(open("/proc/self/mountinfo").read())
        if any(o.startswith(("shared:", "master:")) for r in rows for o in r[2]): print("sandbox fs: REFUSED (mount propagation not private)"); return 1
        proc_rw = any(mp == "/proc" and rw for mp, rw, *_ in rows)
        setattr_("/", set_=ATTR_RDONLY, recursive=True)
        for d in TMPFS:
            if os.path.isdir(d): mount("tmpfs", d, "tmpfs", MS_NOSUID | MS_NODEV, "mode=1777")
        if mode == "offline": mount("tmpfs", "/run", "tmpfs", MS_NOSUID | MS_NODEV, "mode=0755")
        mount(home, home, None, MS_BIND, None)
        setattr_(home, set_=ATTR_NOSUID | ATTR_NODEV, clr=ATTR_RDONLY)
        if proc_rw: setattr_("/proc", clr=ATTR_RDONLY)
        probs = check(parse_mountinfo(open("/proc/self/mountinfo").read()), mode, home)
    except (OSError, ValueError) as e:
        print("sandbox fs: NOT ready (%s)" % (e.strerror if isinstance(e, OSError) and e.strerror else "mount table")); return 1
    if probs:
        for p in probs: print("sandbox fs: %s" % p)
        print("sandbox fs: NOT ready"); return 1
    print("sandbox fs: read-only system view ready (%s)" % mode); return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
