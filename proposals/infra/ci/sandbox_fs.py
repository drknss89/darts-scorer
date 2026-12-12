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
4. verifies the result from /proc/self/mountinfo: EVERY writable entry, visible or hidden (stacked or moved), must
   be one of the allowlisted mounts, and the mount the kernel actually resolves at each allowlisted path (and at /),
   identified by its mount id from /proc/self/fdinfo, must have the required properties (C1.1 R3, D2: no reliance
   on mountinfo order, which is not visibility order after `mount --move`).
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
    """-> [(mount point, writable, optional fields, fstype, root, mount id)] in mountinfo order."""
    rows = []
    for line in text.splitlines():
        if not line.strip(): continue
        left, sep, right = line.partition(" - ")
        if not sep: raise ValueError("malformed mountinfo")
        f = left.split(" ")
        if len(f) < 6: raise ValueError("malformed mountinfo")
        opts = f[5].split(",")
        rows.append((unescape(f[4]), "rw" in opts, f[6:], right.split(" ")[0], unescape(f[3]), f[0]))
    return rows

def expected_writable(mode, home):
    w = set(TMPFS) | {home, "/proc"}
    if mode == "offline": w.add("/run")
    return w

def visible_mounts(paths):
    """-> {path: mount id the kernel resolves there} from /proc/self/fdinfo of an O_PATH descriptor. A path that
    cannot be examined is left out (check() then reports it: fail closed)."""
    out = {}
    for p in paths:
        try: fd = os.open(p, os.O_PATH | os.O_CLOEXEC)
        except OSError: continue
        try:
            for line in open("/proc/self/fdinfo/%d" % fd).read().splitlines():
                if line.startswith("mnt_id:"): out[p] = line.split(":", 1)[1].strip()
        except OSError: pass
        finally: os.close(fd)
    return out

def _props_ok(mp, fstype, root, home):
    if mp in TMPFS or mp == "/run": return fstype == "tmpfs"
    if mp == "/proc": return fstype == "proc"
    if mp == home: return root.rstrip("/").endswith("/" + os.path.basename(home.rstrip("/")))
    return False

def check(rows, mode, home, visible):
    """-> list of problems (empty = as expected). `visible` = {path: mount id} for the allowlist and / (visible_mounts).
    D2: every writable entry anywhere (visible, stacked or moved/hidden) must be an allowlisted mount with the
    required properties; the visible mount at each allowlisted path and at / is identified by mount id, never by
    its position in mountinfo."""
    allow, probs = expected_writable(mode, home), []
    by_id = {r[5]: r for r in rows}
    for mp, rw, opt, fstype, root, mid in rows:
        if any(o.startswith(("shared:", "master:")) for o in opt): probs.append("mount propagation not private")
        if rw and mp not in allow: probs.append("writable mount outside the allowlist")
        elif rw and not _props_ok(mp, fstype, root, home): probs.append("unexpected writable mount at an allowlisted path")
    for mp in sorted(allow) + ["/"]:
        if not any(r[0] == mp for r in rows):
            probs.append("allowlisted mount missing" if mp != "/" else "root mount not read-only"); continue
        v = by_id.get((visible or {}).get(mp))
        if v is None or v[0] != mp: probs.append("visible mount could not be identified"); continue
        if mp == "/":
            if v[1]: probs.append("root mount not read-only")
            continue
        if not v[1]: probs.append("allowlisted mount not writable")
        if not _props_ok(mp, v[3], v[4], home):
            probs.append("allowlisted temporary mount is not a fresh tmpfs" if (mp in TMPFS or mp == "/run") else
                         "/proc is not proc" if mp == "/proc" else "sandbox home bind has an unexpected source")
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
        proc_rw = any(r[0] == "/proc" and r[1] for r in rows)
        setattr_("/", set_=ATTR_RDONLY, recursive=True)
        for d in TMPFS:
            if os.path.isdir(d): mount("tmpfs", d, "tmpfs", MS_NOSUID | MS_NODEV, "mode=1777")
        if mode == "offline": mount("tmpfs", "/run", "tmpfs", MS_NOSUID | MS_NODEV, "mode=0755")
        mount(home, home, None, MS_BIND, None)
        setattr_(home, set_=ATTR_NOSUID | ATTR_NODEV, clr=ATTR_RDONLY)
        if proc_rw: setattr_("/proc", clr=ATTR_RDONLY)
        probs = check(parse_mountinfo(open("/proc/self/mountinfo").read()), mode, home, visible_mounts(sorted(expected_writable(mode, home)) + ["/"]))
    except (OSError, ValueError) as e:
        print("sandbox fs: NOT ready (%s)" % (e.strerror if isinstance(e, OSError) and e.strerror else "mount table")); return 1
    if probs:
        for p in probs: print("sandbox fs: %s" % p)
        print("sandbox fs: NOT ready"); return 1
    print("sandbox fs: read-only system view ready (%s)" % mode); return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
