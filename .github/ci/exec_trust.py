#!/usr/bin/env python3
"""Proposed location: .github/ci/exec_trust.py, installed to /usr/lib/darts-ci (C1.1, P3).
Verifies that every program run AS ROOT once the sandbox user exists (and the interpreter and libraries it loads)
cannot have been replaced by an unprivileged user. The hosted ubuntu-24.04 image makes /usr/local/bin 0777 (and
sudo's secure_path puts it before /usr/bin), so commands are called by absolute path AND their whole resolution is
checked here:
  * every path is resolved component by component from "/": every directory traversed must be root-owned and not
    group/other-writable; every symlink met (e.g. /usr/bin/python3 -> python3.12, /lib -> usr/lib) must be
    root-owned and is followed inside the same rules (at most 40 links); the final object must be a root-owned
    regular file that is not group/other-writable;
  * ELF programs: their program interpreter (PT_INTERP) and every shared library the loader resolves
    (`<interp> --list`, which maps but does not run the program) are checked the same way;
  * /usr/bin/python3 -I -S: every directory on its sys.path is walked; every entry must be root-owned and not
    group/other-writable; symlink entries are resolved with the rules above; lib-dynload modules get their
    libraries checked too.
  exec_trust.py --check                -> compute and verify (preflight, before any system change; nothing written)
  exec_trust.py --record OUT.json      -> compute, verify, write the closure (root-only state directory)
  exec_trust.py --verify CLOSURE.json  -> stat-only re-verification of a recorded closure (before every use;
                                          nothing is executed)
Exit 0 verified, 1 a property failed, 2 inconclusive. Prints paths and properties only.
Not enumerated (disclosed): modules a program loads at run time by dlopen from configuration (PAM, NSS, sudo
plugins, gconv). Those live in root-owned system directories and are protected from the sandbox user by P4 (read-only
system view for every sandbox step); their directories are checked shallowly (SHALLOW_DIRS).
"""
import json, os, re, stat, struct, subprocess, sys

ROOT_EXECS = ["/usr/bin/sudo", "/usr/bin/bash", "/usr/bin/stat", "/usr/bin/python3", "/usr/bin/setpriv", "/usr/bin/env",
              "/usr/bin/timeout", "/usr/bin/unshare", "/usr/bin/mount", "/usr/bin/pgrep", "/usr/bin/pkill",
              "/usr/bin/sleep", "/usr/bin/chmod", "/usr/bin/grep", "/usr/bin/head", "/usr/bin/id", "/usr/bin/cat"]
PYTHON = "/usr/bin/python3"
SHALLOW_DIRS = ["/usr/lib/x86_64-linux-gnu", "/usr/lib/x86_64-linux-gnu/security", "/usr/libexec/sudo",
                "/usr/lib/x86_64-linux-gnu/gconv", "/etc", "/etc/sudoers.d", "/etc/pam.d", "/etc/ld.so.conf.d"]
MAXLINKS = 40

class Bad(Exception): pass          # a property was observed to be wrong
class Unknown(Exception): pass      # could not be examined

def _st(p, lstat):
    try: return lstat(p)
    except FileNotFoundError: raise Bad("%s does not exist" % p)
    except OSError: raise Unknown("%s could not be examined" % p)

def _trusted_dir(p, st):
    if st.st_uid != 0: raise Bad("directory %s not owned by root" % p)
    if st.st_mode & 0o022: raise Bad("directory %s writable by group/others" % p)

def resolve(path, lstat=os.lstat, readlink=os.readlink):
    """-> (final path, [every path examined]). Raises Bad / Unknown. Root-owned symlinks in trusted directories are
    followed; anything an unprivileged user could change on the way is a failure."""
    if not path.startswith("/"): raise Bad("%s is not absolute" % path)
    todo = [c for c in path.split("/") if c]
    cur, seen, links = "/", ["/"], 0
    _trusted_dir("/", _st("/", lstat))
    while todo:
        c = todo.pop(0)
        if c == ".": continue
        if c == "..": cur = os.path.dirname(cur) or "/"; continue
        nxt = os.path.join(cur, c); st = _st(nxt, lstat); seen.append(nxt)
        if stat.S_ISLNK(st.st_mode):
            if st.st_uid != 0: raise Bad("symlink %s not owned by root" % nxt)
            links += 1
            if links > MAXLINKS: raise Bad("%s: too many symlinks" % path)
            try: t = readlink(nxt)
            except OSError: raise Unknown("%s could not be read" % nxt)
            if t.startswith("/"): cur = "/"
            todo = [x for x in t.split("/") if x] + todo
            continue
        if todo:
            if not stat.S_ISDIR(st.st_mode): raise Bad("%s is not a directory" % nxt)
            _trusted_dir(nxt, st)
        cur = nxt
    return cur, seen

def check_file(path, lstat=os.lstat, readlink=os.readlink):
    final, seen = resolve(path, lstat, readlink)
    st = _st(final, lstat)
    if not stat.S_ISREG(st.st_mode): raise Bad("%s is not a regular file" % final)
    if st.st_uid != 0: raise Bad("%s not owned by root" % final)
    if st.st_mode & 0o022: raise Bad("%s writable by group/others" % final)
    return final, seen

def check_dir_shallow(path, lstat=os.lstat, readlink=os.readlink):
    final, seen = resolve(path, lstat, readlink)
    st = _st(final, lstat)
    if not stat.S_ISDIR(st.st_mode): raise Bad("%s is not a directory" % final)
    _trusted_dir(final, st)
    return final

def check_tree(path, lstat=os.lstat, readlink=os.readlink, walk=os.walk):
    """Every entry root-owned and not group/other-writable; symlink entries resolved by the rules above."""
    root = check_dir_shallow(path, lstat, readlink)
    errs, n = [], 0
    for base, dirs, files in walk(root, onerror=errs.append):
        for name in dirs + files:
            n += 1; p = os.path.join(base, name); st = _st(p, lstat)
            if stat.S_ISLNK(st.st_mode):
                if st.st_uid != 0: raise Bad("symlink %s not owned by root" % p)
                try: final, _ = resolve(p, lstat, readlink)
                except Bad as e:
                    if "does not exist" in str(e): continue     # a dangling root-owned link cannot be loaded from
                    raise
                tst = _st(final, lstat)
                if tst.st_uid != 0 or tst.st_mode & 0o022: raise Bad("%s -> %s is not a trusted target" % (p, final))
                continue
            if st.st_uid != 0: raise Bad("%s not owned by root" % p)
            if st.st_mode & 0o022: raise Bad("%s writable by group/others" % p)
            if not (stat.S_ISDIR(st.st_mode) or stat.S_ISREG(st.st_mode)): raise Bad("%s is not a file or directory" % p)
    if errs: raise Unknown("%s: incomplete enumeration" % path)
    if n == 0: raise Unknown("%s is empty" % path)
    return root

def elf_interp(path):
    """PT_INTERP of a 64-bit little-endian ELF file, or None (not ELF / static)."""
    with open(path, "rb") as f:
        h = f.read(64)
        if h[:4] != b"\x7fELF": return None
        if h[4] != 2 or h[5] != 1: raise Bad("%s: unsupported ELF class" % path)
        phoff, = struct.unpack_from("<Q", h, 32); phentsize, phnum = struct.unpack_from("<HH", h, 54)
        for i in range(phnum):
            f.seek(phoff + i * phentsize); ph = f.read(56)
            ptype, = struct.unpack_from("<I", ph, 0)
            if ptype == 3:
                off, = struct.unpack_from("<Q", ph, 8); size, = struct.unpack_from("<Q", ph, 32)
                f.seek(off); return f.read(size).rstrip(b"\0").decode()
    return None

LIB = re.compile(r"=>\s+(/\S+)\s+\(0x|^\s*(/\S+)\s+\(0x")

def elf_libs(path, interp, run=subprocess.run):
    """The loader's resolution of every library (maps, never runs the program). Empty environment."""
    try: r = run([interp, "--list", path], capture_output=True, text=True, timeout=60, env={})
    except (OSError, subprocess.TimeoutExpired): raise Unknown("%s: loader listing failed" % path)
    if r.returncode != 0: raise Unknown("%s: loader listing exit %d" % (path, r.returncode))
    out = []
    for line in r.stdout.splitlines():
        if "not found" in line: raise Bad("%s: a library is not found" % path)
        m = LIB.search(line)
        if m: out.append(m.group(1) or m.group(2))
    return out

def python_dirs(run=subprocess.run):
    try: r = run([PYTHON, "-I", "-S", "-c", "import sys, json; print(json.dumps(sys.path))"], capture_output=True, text=True, timeout=60, env={})
    except (OSError, subprocess.TimeoutExpired): raise Unknown("python sys.path could not be read")
    if r.returncode != 0: raise Unknown("python sys.path exit %d" % r.returncode)
    return [p for p in json.loads(r.stdout) if p and os.path.isdir(p)]

def compute(run=subprocess.run):
    """-> closure dict. Verifies everything on the way (raises Bad / Unknown)."""
    files, dirs = set(), set()
    def add_elf(p):
        final, seen = check_file(p); files.update(x for x in seen if x != "/"); files.add(final)
        interp = elf_interp(final)
        if interp:
            fi, s2 = check_file(interp); files.update(x for x in s2 if x != "/"); files.add(fi)
            for lib in elf_libs(final, fi, run):
                fl, s3 = check_file(lib); files.update(x for x in s3 if x != "/"); files.add(fl)
    for p in ROOT_EXECS: add_elf(p)
    for d in python_dirs(run):
        root = check_tree(d); dirs.add(root)
        for base, _, names in os.walk(root):
            for n in names:
                if n.endswith(".so") and "lib-dynload" in base: add_elf(os.path.join(base, n))
    shallow = [d for d in SHALLOW_DIRS if os.path.lexists(d)]
    for d in shallow: check_dir_shallow(d)
    return {"version": 1, "files": sorted(files), "trees": sorted(dirs), "shallow": shallow}

def verify(closure, lstat=os.lstat, readlink=os.readlink, walk=os.walk):
    """Stat-only re-verification; nothing is executed. Raises Bad / Unknown."""
    if not (isinstance(closure, dict) and closure.get("version") == 1 and closure.get("files") and closure.get("trees")):
        raise Unknown("closure malformed or empty")
    for p in closure["files"]:          # programs, libraries and every directory/symlink on their resolution paths
        final, _ = resolve(p, lstat, readlink); st = _st(final, lstat)
        if stat.S_ISDIR(st.st_mode): _trusted_dir(final, st)
        elif stat.S_ISREG(st.st_mode): check_file(final, lstat, readlink)
        else: raise Bad("%s is neither a directory nor a regular file" % final)
    for d in closure["trees"]: check_tree(d, lstat, readlink, walk)
    for d in closure.get("shallow", []): check_dir_shallow(d, lstat, readlink)

def main(argv):
    try:
        if argv == ["--check"]: c = compute(); print("exec trust verified (%d files, %d trees)" % (len(c["files"]), len(c["trees"]))); return 0
        if len(argv) == 2 and argv[0] == "--record":
            c = compute()
            fd = os.open(argv[1], os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, "w") as f: json.dump(c, f, indent=1)
            print("exec trust recorded (%d files, %d trees)" % (len(c["files"]), len(c["trees"]))); return 0
        if len(argv) == 2 and argv[0] == "--verify":
            try:
                with open(argv[1], "rb") as f: c = json.loads(f.read().decode())
            except (OSError, ValueError): raise Unknown("closure could not be read")
            verify(c); print("exec trust verified"); return 0
        print("usage: exec_trust.py --check | --record OUT.json | --verify CLOSURE.json"); return 2
    except Bad as e: print("EXEC-TRUST FAIL %s" % e); print("exec trust NOT verified"); return 1
    except Unknown as e: print("EXEC-TRUST UNVERIFIED %s" % e); print("exec trust NOT verified"); return 2

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
