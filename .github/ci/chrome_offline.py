#!/usr/bin/env python3
"""QA runner r3 (design rev 3 section 5): the Chromium launcher for the offline browser suites. Trusted code from main,
installed to /usr/lib/darts-ci and started through /usr/lib/darts-ci/chrome-offline (CHROME points there).

It execs ONE fixed browser: the pinned Chromium at the exact `dest` of the reviewed `chromium` entry in the root-owned
/usr/lib/darts-ci/targets.json, under the sandbox user's home from the password database (never the environment).
Every path component must be a real directory (lstat), the binary a regular executable file, and its sha256 must equal
QA_CHROME_SHA256, which the trusted runner computed before any harness process existed (PR #41 review 7684607135).
Trust note: a same-user process could still swap the file between this check and exec; the harness is trusted as
reviewed (as for the rest of the QA tree) and the candidate never runs code outside the browser. After:
- refusing (exit 64) any argument whose switch name, normalized for both POSIX prefixes ('--', '-') and 'name=value',
  is in DENY, a bare '--', or any argument containing a newline or NUL;
- validating QA_SDK_PORT (canonical decimal, 1024-65535) and QA_SDK_SPKI (44 characters of standard base64 that
  round-trip canonically to 32 bytes);
- removing proxy, keylog and CHROME_*/GOOGLE_* variables from the environment;
- adding exactly --no-proxy-server, the host-resolver rules and the one-key SPKI exception.
The denylist is defence in depth, NOT the security boundary: containment rests on the per-run key staying secret
(non-dumpable runner memory) and on the offline network namespace.
If QA_WRAPPER_LOG names a file called qa-wrapper.jsonl in a real directory owned by this user, the SWITCH NAMES (never
values) are appended there, one JSON line, opened O_APPEND|O_NOFOLLOW|O_NONBLOCK and only if it is a regular file.
Those lines are UNTRUSTED diagnostics (the sandbox user can write them); they never affect a verdict.
"""
import base64, hashlib, json, os, pwd, re, stat, sys

DENY = {"proxy-server", "proxy-pac-url", "proxy-auto-detect", "proxy-bypass-list", "no-proxy-server", "host-resolver-rules",
        "host-rules", "ignore-certificate-errors", "ignore-certificate-errors-spki-list", "ignore-ssl-errors",
        "allow-insecure-localhost", "disable-web-security", "user-agent", "remote-debugging-port", "remote-debugging-address",
        "load-extension", "disable-extensions-except"}
STRIP_ENV = re.compile(r"\A(?:(?:http|https|all|no)_proxy|sslkeylogfile|chrome_.*|google_.*)\Z", re.I)
PORT = re.compile(r"\A[1-9][0-9]{3,4}\Z")
SWITCH = re.compile(r"\A[a-z0-9][a-z0-9-]{0,80}\Z")
EXIT_REFUSED = 64
MAX_CHROME = 1 << 30                    # round 2: the binary is read bounded (the pinned build is about 250 MB)
TARGETS = "/usr/lib/darts-ci/targets.json"
LOG_NAME = "qa-wrapper.jsonl"
HEX64 = re.compile(r"\A[0-9a-f]{64}\Z")
CHROME_DEST = re.compile(r"\A\.cache/ms-playwright/chromium-\d{1,6}\Z")

def switch_name(arg):
    """'--name=value', '-name' -> 'name'; None for a non-switch argument (Playwright passes none, but URLs are allowed)."""
    if not arg.startswith("-"): return None
    s = arg[2:] if arg.startswith("--") else arg[1:]
    return s.split("=", 1)[0]

def valid_port(v):
    return isinstance(v, str) and bool(PORT.match(v)) and 1024 <= int(v) <= 65535

def valid_spki(v):
    if not (isinstance(v, str) and len(v) == 44): return False
    try: raw = base64.b64decode(v, validate=True)
    except (ValueError, TypeError): return False
    return len(raw) == 32 and base64.b64encode(raw).decode("ascii") == v

def check_args(args):
    """-> (ok, reason, switch names)."""
    names = []
    for a in args:
        if "\n" in a or "\r" in a or "\x00" in a: return False, "argument with a control character", names
        if a == "--": return False, "end-of-switches marker", names
        n = switch_name(a)
        if n is None: continue
        if n in DENY: return False, "denied switch %s" % n, names
        names.append(n if SWITCH.match(n) else "(unusual)")
    return True, "", names

def pinned_rel(targets_path=TARGETS):
    """The exact relative path of the pinned Chromium from the reviewed `chromium` entry, or None."""
    try:
        with open(targets_path) as f: t = json.load(f)
        e = [x for x in t.get("binaries") or [] if isinstance(x, dict) and x.get("name") == "chromium" and x.get("kind") == "zip"]
    except (OSError, ValueError): return None
    if len(e) != 1 or not CHROME_DEST.match(str(e[0].get("dest"))): return None
    return e[0]["dest"] + "/chrome-linux64/chrome"

def real_path(base, rel):
    """base/rel with every component checked by lstat: directories, then a regular executable file. None otherwise."""
    p = base
    parts = rel.split("/")
    for i, part in enumerate(parts):
        p = os.path.join(p, part)
        try: st = os.lstat(p)
        except OSError: return None
        last = i == len(parts) - 1
        if stat.S_ISLNK(st.st_mode) or (not last and not stat.S_ISDIR(st.st_mode)) or (last and not (stat.S_ISREG(st.st_mode) and st.st_mode & 0o100)):
            return None
    return p

def file_sha256(path, limit=MAX_CHROME):
    """sha256 of a regular file opened without following a link and WITHOUT blocking (a FIFO swapped in after the
    lstat check cannot hang), read at most `limit` bytes; None if it is not a regular file or is larger."""
    h, n = hashlib.sha256(), 0
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    with os.fdopen(fd, "rb") as f:
        st = os.fstat(f.fileno())
        if not stat.S_ISREG(st.st_mode) or st.st_size > limit: return None
        for b in iter(lambda: f.read(1 << 20), b""):
            n += len(b)
            if n > limit: return None
            h.update(b)
    return h.hexdigest()

def chrome_path(expect_sha256):
    rel = pinned_rel()
    if not rel or not (isinstance(expect_sha256, str) and HEX64.match(expect_sha256)): return None
    p = real_path(pwd.getpwuid(os.getuid()).pw_dir, rel)
    if not p: return None
    try: return p if file_sha256(p) == expect_sha256 else None
    except OSError: return None

def append_log(log, line):
    """Untrusted diagnostics (round 3): only a file named qa-wrapper.jsonl inside the sandbox user's own home.
    The path is walked with directory file descriptors (openat, O_DIRECTORY|O_NOFOLLOW), so a directory swapped
    between checks is never followed. The home, every directory below it and the file itself must be owned by this
    user (checked with fstat on the opened descriptors). The file must be regular; it is opened O_NOFOLLOW|O_NONBLOCK.
    So the worst a misdirected path can do is append one names-only line to a file this user owns."""
    if not (isinstance(log, str) and os.path.isabs(log) and os.path.basename(log) == LOG_NAME): return
    uid = os.getuid()
    home = pwd.getpwuid(uid).pw_dir.rstrip("/")
    if os.path.normpath(log) != log or not log.startswith(home + "/"): return
    parts = log[len(home) + 1:].split("/")
    fds = []
    try:
        cur = os.open(home, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC); fds.append(cur)
        if os.fstat(cur).st_uid != uid: return
        for part in parts[:-1]:
            if part in ("", ".", ".."): return
            cur = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=cur); fds.append(cur)
            if os.fstat(cur).st_uid != uid: return
        fd = os.open(parts[-1], os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC, 0o600, dir_fd=cur)
        fds.append(fd)
        st = os.fstat(fd)
        if stat.S_ISREG(st.st_mode) and st.st_uid == uid: os.write(fd, line.encode("ascii", "replace")[:65536])
    except OSError: return
    finally:
        for f in fds:
            try: os.close(f)
            except OSError: pass

def build(args, env):
    """-> (argv list, clean env) or raises SystemExit(64) with a message on stderr."""
    ok, why, names = check_args(args)
    port, spki = env.get("QA_SDK_PORT"), env.get("QA_SDK_SPKI")
    if ok and not valid_port(port): ok, why = False, "QA_SDK_PORT invalid"
    if ok and not valid_spki(spki): ok, why = False, "QA_SDK_SPKI invalid"
    chrome = chrome_path(env.get("QA_CHROME_SHA256")) if ok else None
    if ok and not chrome: ok, why = False, "pinned Chromium not found or not the verified file"
    append_log(env.get("QA_WRAPPER_LOG"), json.dumps({"ok": ok, "switches": sorted(set(names))[:200]}) + "\n")
    if not ok:
        sys.stderr.write("chrome-offline: refused (%s)\n" % why); raise SystemExit(EXIT_REFUSED)
    clean = {k: v for k, v in env.items() if not STRIP_ENV.match(k)}
    extra = ["--no-proxy-server",
             "--host-resolver-rules=MAP www.gstatic.com 127.0.0.1:%s, MAP * ~NOTFOUND, EXCLUDE 127.0.0.1, EXCLUDE localhost" % port,
             "--ignore-certificate-errors-spki-list=%s" % spki]
    return [chrome] + extra + list(args), clean

def main():
    argv, env = build(sys.argv[1:], dict(os.environ))
    os.execve(argv[0], argv, env)

if __name__ == "__main__":
    main()
