#!/usr/bin/env python3
"""QA runner r3 (design rev 3 section 5): the Chromium launcher for the offline browser suites. Trusted code from main,
installed to /usr/lib/darts-ci and started through /usr/lib/darts-ci/chrome-offline (CHROME points there).

It execs ONE fixed browser: the pinned Chromium installed by fetch_binaries.py in the sandbox user's home (found from
the password database, never from the environment), after:
- refusing (exit 64) any argument whose switch name, normalized for both POSIX prefixes ('--', '-') and 'name=value',
  is in DENY, a bare '--', or any argument containing a newline or NUL;
- validating QA_SDK_PORT (canonical decimal, 1024-65535) and QA_SDK_SPKI (44 characters of standard base64 that
  round-trip canonically to 32 bytes);
- removing proxy, keylog and CHROME_*/GOOGLE_* variables from the environment;
- adding exactly --no-proxy-server, the host-resolver rules and the one-key SPKI exception.
The denylist is defence in depth, NOT the security boundary: containment rests on the per-run key staying secret
(non-dumpable runner memory) and on the offline network namespace.
If QA_WRAPPER_LOG names a file, the SWITCH NAMES (never values) it received are appended there, one JSON line, for the
runner's record.
"""
import base64, json, os, pwd, re, sys

DENY = {"proxy-server", "proxy-pac-url", "proxy-auto-detect", "proxy-bypass-list", "no-proxy-server", "host-resolver-rules",
        "host-rules", "ignore-certificate-errors", "ignore-certificate-errors-spki-list", "ignore-ssl-errors",
        "allow-insecure-localhost", "disable-web-security", "user-agent", "remote-debugging-port", "remote-debugging-address",
        "load-extension", "disable-extensions-except"}
STRIP_ENV = re.compile(r"\A(?:(?:http|https|all|no)_proxy|sslkeylogfile|chrome_.*|google_.*)\Z", re.I)
PORT = re.compile(r"\A[1-9][0-9]{3,4}\Z")
SWITCH = re.compile(r"\A[a-z0-9][a-z0-9-]{0,80}\Z")
EXIT_REFUSED = 64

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

def chrome_path():
    home = pwd.getpwuid(os.getuid()).pw_dir
    base = os.path.join(home, ".cache", "ms-playwright")
    found = []
    if os.path.isdir(base) and not os.path.islink(base):
        for d in sorted(os.listdir(base)):
            c = os.path.join(base, d, "chrome-linux64", "chrome")
            if re.fullmatch(r"chromium-\d{1,6}", d) and os.path.isfile(c) and not os.path.islink(c) and os.access(c, os.X_OK): found.append(c)
    return found[0] if len(found) == 1 else None

def build(args, env):
    """-> (argv list, clean env) or raises SystemExit(64) with a message on stderr."""
    ok, why, names = check_args(args)
    port, spki = env.get("QA_SDK_PORT"), env.get("QA_SDK_SPKI")
    if ok and not valid_port(port): ok, why = False, "QA_SDK_PORT invalid"
    if ok and not valid_spki(spki): ok, why = False, "QA_SDK_SPKI invalid"
    log = env.get("QA_WRAPPER_LOG")
    if log and os.path.isabs(log):
        try:
            with open(log, "a") as f: f.write(json.dumps({"ok": ok, "switches": sorted(set(names))[:200]}) + "\n")
        except OSError: pass
    if not ok:
        sys.stderr.write("chrome-offline: refused (%s)\n" % why); raise SystemExit(EXIT_REFUSED)
    chrome = chrome_path()
    if not chrome: sys.stderr.write("chrome-offline: pinned Chromium not found\n"); raise SystemExit(EXIT_REFUSED)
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
