#!/usr/bin/env python3
"""Proposed location: .github/ci/emulator_runner.py on main (revision 23, owner decision N2 = option C).
Credential-free emulator tests. In CI it runs ONLY through ci_run.sh (revision 24): as the unprivileged sandbox user
with an empty environment, after ci_isolation_check.py has passed, and offline whenever package code runs. Its
fail-closed core is shared with inspect/owner_r22.py (owner fallback on a credential-free machine, option B).

Fail-closed rules (revision 22 items 1-2, kept):
  * no shell, no pipes: the verdict is the command's own exit status plus a positive summary
    (node: exactly one `# pass N>0` and `# fail 0`; client suites: the expected number of `TOTAL a/a PASS` lines);
  * the first `not ok` / `FAIL` / traceback stops the whole process group; logs and the suites' out/ are kept;
  * a missing tool, timeout or unexpected state = NOT VERIFIED (exit 2), never PASS.
Dependency policy (revision 23): every npm install is `npm ci --ignore-scripts` from a REVIEWED lockfile (lifecycle
scripts never run); Python packages come only as wheels with `--require-hashes --only-binary=:all: --no-deps` from a
reviewed requirements file; Chromium and the Database emulator jar are installed by fetch_binaries.py only after
matching independently reviewed sha256 values (revision 24). Third-party code runs only OFFLINE (ci_run.sh).

  emulator_runner.py locks    --r0 DIR --i4 DIR --out DIR --playwright V            (online, no package code)
  emulator_runner.py deps     --r0 DIR --i4 DIR --venv DIR --logs DIR --playwright V (--locks DIR | --prepare --out DIR)
                                                                                     (online, no package code)
  emulator_runner.py discover --i4 DIR --venv DIR --logs DIR --out DIR              (OFFLINE)
  emulator_runner.py tests    --r0 DIR --i4 DIR --venv DIR --logs DIR               (OFFLINE)
Revision 24: Chromium and the Database emulator are NOT fetched here; fetch_binaries.py installs them only after
verifying independently reviewed sha256 values. All output of this tool goes to a root-only file (ci_run.sh), never
to the public log; the public summary is summary.json (fixed vocabulary, integers, a strictly filtered test name).
Exit: 0 PASS, 1 FAIL, 2 NOT VERIFIED.
"""
import argparse, base64, ctypes, hashlib, json, os, re, secrets, selectors, shutil, signal, stat, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
EXIT_PASS, EXIT_FAIL, EXIT_ERR = 0, 1, 2
SUITES = [("compat", 1), ("phase2", 1), ("phase3", 1), ("phase4", 3), ("phase4b", 2), ("phase5", 2), ("phase6", 1), ("audits", None)]
FAIL_RE = re.compile(r"^\s*not ok \d+|^(?:[A-Za-z0-9_.-]+ )?FAIL\b|^Traceback \(most recent call last\)")
SHOW_RE = re.compile(r"^# (tests|suites|pass|fail|cancelled|skipped|todo) \d+|^TOTAL \d+/\d+ PASS|^\S+ screens: |low-contrast element kinds:")
R0_PINNED = {"@firebase/rules-unit-testing": "5.0.2", "firebase": "12.19.0", "firebase-tools": "15.37.0", "axe-core": "4.11.0"}
RT_PINNED = {"@firebase/rules-unit-testing": "5.0.2", "firebase": "12.19.0", "firebase-tools": "15.37.0"}
NPM_CI = ["npm", "ci", "--ignore-scripts", "--no-audit", "--no-fund"]
JAVA_MIN, NODE_MIN = 21, 20
VERSION_RE = re.compile(r"\A\d+\.\d+\.\d+\Z")

class Stop(Exception):
    def __init__(self, code, msg): super().__init__(msg); self.code = code

def say(*a): print(*a, flush=True)

# ---------------------------------------------------------------- running commands
STREAM_LOG_CAP = 64 * 1024 * 1024     # per command; more output = stopped, fail-closed
STREAM_LINE_CAP = 1024 * 1024         # a partial line longer than this is written out as it is (never buffered without bound)

def stream(cmd, cwd, log, env=None, fail_re=FAIL_RE, grace=15, timeout=3600, keep=None, drain=10):
    """Copy every output line to `log`, echo summary lines, stop the WHOLE process group at the first failure line.
    Returns (exit status, first failure line or None).
    QA rev 4/5 (reviews 7664702483, 7664891182): the time limit is enforced by the clock, not by output. One monotonic
    deadline covers reading AND waiting: a silent or hung command, or one that closed its output and kept running, is
    stopped at `timeout` (never earlier). Once the command itself has exited, output is read for at most `drain` more
    seconds; if the end of the output was not seen (a process that left the group still holds the pipe) the result is
    marked incomplete, which every caller treats as a failure. Output over STREAM_LOG_CAP is a failure too. Every wait
    is bounded; a process that survives SIGKILL is reported, never waited on forever."""
    first, stopped, size = None, False, 0
    try:
        p = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
    except FileNotFoundError: raise Stop(EXIT_ERR, "%s is not installed" % cmd[0])
    fd = p.stdout.fileno(); os.set_blocking(fd, False)
    sel = selectors.DefaultSelector(); sel.register(fd, selectors.EVENT_READ)
    deadline = time.monotonic() + timeout
    def halt(why):
        nonlocal first, stopped
        if first is None: first = why; say("   " + why[:200])
        if not stopped: stopped = True; _stop(p, grace)
    with open(log, "w") as f:
        def put(line, check=True):
            nonlocal size
            if size >= STREAM_LOG_CAP: return
            size += len(line); f.write(line); f.flush()
            if keep is not None:      # QA rev 3: the verdict is judged from THIS copy (runner memory), never from the log file
                if keep[0] + len(line) <= QA_TEXT_CAP: keep[1].append(line); keep[0] += len(line)
                else: keep[2] = True
            if size >= STREAM_LOG_CAP: halt("OUTPUT over %d MB" % (STREAM_LOG_CAP >> 20)); return
            if not check: return
            if SHOW_RE.search(line): say("   " + line.rstrip())
            if first is None and fail_re.search(line):
                say("   STOPPED at the first failed test: " + line.rstrip()[:200]); halt(line.rstrip())
        def pump(until, check):
            """Read until EOF, `until` (monotonic) or a stop; returns True at EOF."""
            buf = b""
            while time.monotonic() < until and not (check and stopped):
                for _ in sel.select(timeout=max(0.0, min(1.0, until - time.monotonic()))):
                    try: chunk = os.read(fd, 65536)
                    except BlockingIOError: continue
                    if not chunk:
                        if buf: put(buf.decode("utf-8", "replace"), check)
                        return True
                    buf += chunk
                    while b"\n" in buf and not (check and stopped):
                        line, buf = buf.split(b"\n", 1); put(line.decode("utf-8", "replace") + "\n", check)
                    if len(buf) > STREAM_LINE_CAP: put(buf.decode("utf-8", "replace"), check); buf = b""
                if check and p.poll() is not None and until > time.monotonic() + drain:
                    until = time.monotonic() + drain          # the command exited: drain briefly, never wait on escaped holders
            if buf: put(buf.decode("utf-8", "replace"), False)
            return False
        eof = pump(deadline, True)
        if not eof and not stopped:
            if p.poll() is None: halt("TIMEOUT after %ds" % timeout)
            else: halt("OUTPUT INCOMPLETE: end of output not seen %ds after exit (pipe still held)" % drain)
        if not eof: pump(time.monotonic() + drain, False)     # what is left after a stop, briefly, unjudged
    sel.close(); p.stdout.close()
    if not stopped:                                           # EOF seen: the command may still run; same deadline
        try: return p.wait(timeout=max(0.0, deadline - time.monotonic())), first
        except subprocess.TimeoutExpired: halt("TIMEOUT after %ds" % timeout)
    try: return p.wait(timeout=grace + 5), first
    except subprocess.TimeoutExpired: return -9, first or "did not exit after SIGKILL"

def _stop(p, grace):
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try: os.killpg(p.pid, sig)
        except ProcessLookupError: return
        try: p.wait(timeout=grace); return
        except subprocess.TimeoutExpired: continue

def quiet(cmd, what, cwd=None, log=None, env=None, timeout=1800):
    """Run a setup command to a log; any non-zero exit stops with NOT VERIFIED (or FAIL when told)."""
    try:
        with open(log, "w") as f: rc = subprocess.run(cmd, cwd=cwd, stdout=f, stderr=subprocess.STDOUT, env=env, timeout=timeout).returncode
    except FileNotFoundError: raise Stop(EXIT_ERR, "%s is not installed" % cmd[0])
    except subprocess.TimeoutExpired: raise Stop(EXIT_ERR, "%s timed out" % what)
    if rc != 0: tail(log); raise Stop(EXIT_ERR, "%s failed (exit %d); log %s" % (what, rc, log))

def tail(log, n=40):
    try:
        with open(log, errors="replace") as f: lines = f.readlines()
    except OSError: return
    say("   --- last %d lines of %s ---" % (min(n, len(lines)), os.path.basename(log)))
    for l in lines[-n:]: say("   | " + l.rstrip()[:300])

def read(log):
    with open(log, errors="replace") as f: return f.read()

def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()

# ---------------------------------------------------------------- verdicts
def judge_node(rc, text, first):
    why = []
    if first: why.append("stopped at a failed test")
    if rc != 0: why.append("exit %d" % rc)
    if re.search(r"^\s*not ok \d+", text, re.M): why.append("a test is `not ok`")
    p = [int(x) for x in re.findall(r"^# pass (\d+)$", text, re.M)]
    f = [int(x) for x in re.findall(r"^# fail (\d+)$", text, re.M)]
    if len(p) != 1 or p[0] <= 0: why.append("no positive `# pass` summary")
    if len(f) != 1 or f[0] != 0: why.append("`# fail` summary missing or non-zero")
    for k in ("cancelled", "todo"):
        n = [int(x) for x in re.findall(r"^# %s (\d+)$" % k, text, re.M)]
        if n and n[0] != 0: why.append("%s %d" % (k, n[0]))
    return why

def judge_totals(rc, text, first, expected):
    why = []
    if first: why.append("stopped at a failed test")
    if rc != 0: why.append("exit %d" % rc)
    if expected is None:
        if re.search(r"^(?:[A-Za-z0-9_.-]+ )?FAIL\b|^Traceback", text, re.M): why.append("failure text")
        return why
    t = re.findall(r"^TOTAL (\d+)/(\d+) PASS$", text, re.M)
    if len(t) != expected: why.append("%d TOTAL line(s), expected %d" % (len(t), expected))
    for a, b in t:
        if a != b or int(b) <= 0: why.append("TOTAL %s/%s" % (a, b))
    if re.search(r"^(?:[A-Za-z0-9_.-]+ )?FAIL\b", text, re.M): why.append("a FAIL line")
    return why

# Revision 28: audits count as PASSING evidence only with a POSITIVE summary per audit; otherwise their result is
# INFORMATIONAL (never PASS). The audit scripts at the pinned security commit print reports, not such a summary, so
# today they are informational. A failure (exit != 0, failure text, stop) is still a FAIL.
AUDIT_OK = re.compile(r"^AUDIT (a11y|contrast) PASS checked=([1-9]\d{0,6}) violations=0$", re.M)
AUDIT_INFO = "no positive audit summary (informational)"
def judge_audit(rc, text, first):
    """-> (verdict, why): FAIL on any failure, PASS only with a positive summary for BOTH audits, else INFO."""
    why = judge_totals(rc, text, first, None)
    if why: return "FAIL", why
    if {m.group(1) for m in AUDIT_OK.finditer(text)} == {"a11y", "contrast"}: return "PASS", []
    return "INFO", [AUDIT_INFO]

def installed_versions(nm, pinned):
    out = {}
    for k in pinned:
        try:
            with open(os.path.join(nm, k, "package.json")) as f: out[k] = json.load(f).get("version")
        except (OSError, ValueError): out[k] = None
    return out

def tool_major(cmd, text_re):
    try: r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    except (FileNotFoundError, subprocess.TimeoutExpired): return None, ""
    t = (r.stdout or "") + (r.stderr or "")
    m = re.search(text_re, t)
    if r.returncode != 0 or not m: return None, t.strip().splitlines()[0] if t.strip() else ""
    major = int(m.group(1))
    if major == 1 and m.lastindex and m.lastindex >= 2 and m.group(2): major = int(m.group(2))
    return major, t.strip().splitlines()[0]

def check_toolchain():
    j, jl = tool_major(["java", "-version"], r'version "(\d+)(?:\.(\d+))?')
    n, nl = tool_major(["node", "--version"], r"v(\d+)\.")
    say("java: %s" % jl); say("node: %s" % nl)
    if j is None or n is None: raise Stop(EXIT_ERR, "java or node missing/unreadable")
    if j < JAVA_MIN or n < NODE_MIN: raise Stop(EXIT_ERR, "toolchain too old (java %s < %d or node %s < %d)" % (j, JAVA_MIN, n, NODE_MIN))

# ---------------------------------------------------------------- requirements with hashes
REQ_LINE = re.compile(r"\A([A-Za-z0-9][A-Za-z0-9._-]*)==(\d+(?:\.\d+)*(?:[a-z0-9.+-]*)?) --hash=sha256:([0-9a-f]{64})\Z")
WHEEL = re.compile(r"\A([A-Za-z0-9_.]+)-(\d[^-]*)-(?:\d[^-]*-)?[^-]+-[^-]+-[^-]+\.whl\Z")

def requirements_from_wheels(wheel_dir):
    """Build `name==version --hash=sha256:...` lines from downloaded wheels. Anything that is not a wheel = error."""
    lines = []
    for n in sorted(os.listdir(wheel_dir)):
        m = WHEEL.match(n)
        if not m: raise Stop(EXIT_FAIL, "not a wheel (sdists are refused: building them runs package code): %s" % n)
        name = m.group(1).replace("_", "-").lower()
        lines.append("%s==%s --hash=sha256:%s" % (name, m.group(2), sha256(os.path.join(wheel_dir, n))))
    if not lines: raise Stop(EXIT_ERR, "no wheels downloaded")
    return lines

def check_requirements(text, playwright):
    """Reviewed requirements: one pinned line with one sha256 per package, playwright at the pinned version."""
    probs, names = [], set()
    lines = [l for l in text.splitlines() if l.strip() and not l.startswith("#")]
    for l in lines:
        m = REQ_LINE.match(l)
        if not m: probs.append("malformed line: %s" % l[:80]); continue
        if m.group(1).lower() in names: probs.append("duplicate %s" % m.group(1))
        names.add(m.group(1).lower())
    if not any(REQ_LINE.match(l) and REQ_LINE.match(l).group(1).lower() == "playwright" and REQ_LINE.match(l).group(2) == playwright for l in lines):
        probs.append("playwright==%s missing" % playwright)
    return probs

# ---------------------------------------------------------------- modes
SAFE_NAME = re.compile(r"[^A-Za-z0-9 _.:/()#,+=-]")
def safe_name(line):
    """A failing test's name for the PUBLIC summary: strict character allowlist, bounded, never a workflow command."""
    t = SAFE_NAME.sub("_", (line or "").strip())[:120]
    return t.lstrip(":") if t else ""

def counts(text):
    c = {}
    p = re.findall(r"^# pass (\d+)$", text, re.M); f = re.findall(r"^# fail (\d+)$", text, re.M)
    if p: c["pass"] = min(int(p[-1]), 10**6)
    if f: c["fail"] = min(int(f[-1]), 10**6)
    t = re.findall(r"^TOTAL (\d+)/(\d+) PASS$", text, re.M)
    if t: c["totals"] = len(t); c["totals_ok"] = sum(1 for x, y in t if x == y)
    return c

def lr():
    sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "inspect"))   # .github/ci on main / proposal layout
    import lockfile_review as LR
    return LR

def mode_locks(a):
    """Prepare, ONLINE, no package code: lockfiles (npm --package-lock-only --ignore-scripts) and wheels (pip download,
    wheels only). Outputs are reviewed by people before anything is committed."""
    LR = lr()
    if not VERSION_RE.match(a.playwright or ""): raise Stop(EXIT_ERR, "--playwright must be an exact version")
    os.makedirs(a.out, exist_ok=False); logs = os.path.join(a.out, "logs"); os.mkdir(logs)
    bad = 0
    for name, d, pinned in (("r0", os.path.join(a.r0, "tests"), R0_PINNED), ("rules-tests", os.path.join(a.i4, ".github", "rules-tests"), RT_PINNED)):
        if os.path.exists(os.path.join(d, "package-lock.json")): raise Stop(EXIT_ERR, "%s already has a lockfile" % name)
        quiet(["npm", "install", "--package-lock-only", "--ignore-scripts", "--no-audit", "--no-fund"], "%s lockfile" % name, cwd=d,
              log=os.path.join(logs, "%s-lock.log" % name))
        dst = os.path.join(a.out, "%s-package-lock.json" % name); shutil.copyfile(os.path.join(d, "package-lock.json"), dst)
        with open(dst) as f: lock = f.read()
        with open(os.path.join(d, "package.json")) as f: pkg = json.load(f)
        probs, _ = LR.review(lock, pkg, pinned); bad += len(probs)
    wd = os.path.join(a.out, ".wheels"); os.mkdir(wd)
    quiet([sys.executable, "-m", "pip", "download", "--only-binary=:all:", "--no-cache-dir", "--dest", wd, "playwright==" + a.playwright],
          "pip download (wheels only)", log=os.path.join(logs, "pip-download.log"))
    req = requirements_from_wheels(wd)
    with open(os.path.join(a.out, "requirements.txt"), "w") as f:
        f.write("# Reviewed Python requirements for the emulator client tests (revision 23). Wheels only, hashes pinned.\n" + "\n".join(req) + "\n")
    if bad: raise Stop(EXIT_FAIL, "lockfile review: %d problem(s)" % bad)

def install_node(d, lock, logs):
    if lock:
        if os.path.exists(os.path.join(d, "package-lock.json")): raise Stop(EXIT_ERR, "unexpected lockfile in the tree")
        shutil.copyfile(lock, os.path.join(d, "package-lock.json"))
    if not os.path.isfile(os.path.join(d, "package-lock.json")): raise Stop(EXIT_ERR, "no lockfile for %s" % d)
    if os.path.exists(os.path.join(d, "node_modules")): raise Stop(EXIT_ERR, "node_modules already present")
    quiet(NPM_CI, "npm ci", cwd=d, log=os.path.join(logs, "npm-ci-%s.log" % os.path.basename(d)))

def mode_deps(a):
    """ONLINE acquisition, no package code: npm ci --ignore-scripts from the lockfiles, wheels with pinned hashes.
    --prepare uses the just-generated (not yet reviewed) files and local wheels, only to make the offline discovery
    possible; the tests job uses the reviewed files from main."""
    check_toolchain()
    r0t, rt = os.path.join(a.r0, "tests"), os.path.join(a.i4, ".github", "rules-tests")
    logs = a.logs; os.makedirs(logs, exist_ok=True)
    if a.prepare:
        install_node(r0t, None, logs); install_node(rt, None, logs)
        req, extra = os.path.join(a.out, "requirements.txt"), ["--no-index", "--find-links", os.path.join(a.out, ".wheels")]
    else:
        install_node(r0t, os.path.join(a.locks, "r0-package-lock.json"), logs); install_node(rt, None, logs)
        req, extra = os.path.join(a.locks, "requirements.txt"), []
    for d, pinned in ((r0t, R0_PINNED), (rt, RT_PINNED)):
        if installed_versions(os.path.join(d, "node_modules"), pinned) != pinned: raise Stop(EXIT_ERR, "installed versions differ from the pinned ones")
    with open(req) as f: probs = check_requirements(f.read(), a.playwright)
    if probs: raise Stop(EXIT_FAIL, "requirements.txt: %d problem(s)" % len(probs))
    quiet([sys.executable, "-m", "venv", a.venv], "python venv", log=os.path.join(logs, "venv.log"))
    quiet([os.path.join(a.venv, "bin", "python"), "-m", "pip", "install", "--no-cache-dir", "--require-hashes", "--only-binary=:all:", "--no-deps"]
          + extra + ["-r", req], "pip install (hashes required)", log=os.path.join(logs, "pip-install.log"))

BROWSER = re.compile(r"^browser: ([a-z0-9-]{1,40}) version [0-9.]{1,30}$")
LOCATION = re.compile(r"^\s+Install location:\s+(\S{1,300})$")
URL = re.compile(r"^\s+Download url:\s+(https://\S{1,300})$")
def parse_dry_run(text, home):
    """Untrusted Playwright output -> candidate entries (validated again by fetch_binaries.py)."""
    out, cur = [], None
    for line in text.splitlines():
        m = BROWSER.match(line)
        if m: cur = {"name": m.group(1)}; continue
        if cur is None: continue
        m = LOCATION.match(line)
        if m:
            p = os.path.normpath(m.group(1))
            if not p.startswith(os.path.join(home, ".cache", "ms-playwright") + os.sep): raise Stop(EXIT_FAIL, "unexpected install location")
            cur["dest"] = os.path.relpath(p, home); continue
        m = URL.match(line)
        if m and "dest" in cur and cur["name"].startswith("chromium"):
            # revision 25: no authenticated upstream checksum is known for these builds -> needs owner risk acceptance
            out.append({"name": cur["name"], "kind": "zip", "url": m.group(1), "dest": cur["dest"],
                        "provenance": {"type": "none", "risk_acceptance": None}}); cur = None
    if not out: raise Stop(EXIT_FAIL, "no Chromium download found in the dry run")
    return out

def emulator_entry(rt):
    """Read the pinned firebase-tools' own emulator download description (data, not code). [path to confirm in the
    first prepare run; a missing or different file stops the run]."""
    p = os.path.join(rt, "node_modules", "firebase-tools", "lib", "emulator", "downloadableEmulatorInfo.json")
    try:
        with open(p) as f: d = json.load(f)["database"]
        url, rel = d["remoteUrl"], d["downloadPathRelativeToCacheDir"]
    except (OSError, ValueError, KeyError, TypeError): raise Stop(EXIT_FAIL, "Database emulator download description not found")
    if not isinstance(url, str) or not isinstance(rel, str): raise Stop(EXIT_FAIL, "malformed emulator description")
    with open(os.path.join(rt, "node_modules", "firebase-tools", "package.json")) as f: ver = json.load(f).get("version")
    e = {"name": "database-emulator", "kind": "file", "url": url, "dest": ".cache/firebase/emulators/" + os.path.basename(rel)}
    # revision 25: prefer a sha256 published inside the pinned firebase-tools package (authenticated through the
    # reviewed lockfile's sha512 of that tarball). [key name to confirm in the first prepare run; md5 is not accepted]
    for key in ("expectedChecksumSHA256", "expectedChecksumSha256", "sha256"):
        v = d.get(key)
        if isinstance(v, str) and re.fullmatch(r"[0-9a-fA-F]{64}", v):
            return dict(e, upstream_sha256=v.lower(), provenance={"type": "upstream-package", "package": "firebase-tools@%s" % ver, "field": "database." + key})
    return dict(e, provenance={"type": "none", "risk_acceptance": None})

def mode_discover(a):
    """OFFLINE (package code runs here, without network): ask the pinned Playwright where Chromium comes from."""
    log = os.path.join(a.logs, "playwright-dry-run.log")
    with open(log, "w") as f:
        rc = subprocess.run([os.path.join(a.venv, "bin", "python"), "-m", "playwright", "install", "--dry-run", "chromium"],
                            stdout=f, stderr=subprocess.STDOUT, timeout=300).returncode
    if rc != 0: raise Stop(EXIT_ERR, "playwright dry run failed (exit %d)" % rc)
    found = parse_dry_run(read(log), os.path.expanduser("~")) + [emulator_entry(os.path.join(a.i4, ".github", "rules-tests"))]
    with open(os.path.join(a.out, "discovered.json"), "x") as f: json.dump(found, f, indent=1)

def mode_tests(a):
    check_toolchain()
    r0t, rt = os.path.join(a.r0, "tests"), os.path.join(a.i4, ".github", "rules-tests")
    os.makedirs(a.logs, exist_ok=True)
    env = dict(os.environ, PATH=os.path.join(a.venv, "bin") + os.pathsep + os.environ.get("PATH", ""), BASE="origin/main")
    results = []
    def record(step, rc, verdict, why, log, first):
        results.append({"step": step, "exit": max(-255, min(255, rc)), "verdict": verdict, "why": why,
                        "counts": counts(read(log)), "first_fail": safe_name(first) if first else ""})
        with open(os.path.join(a.logs, "summary.json"), "w") as f: json.dump(results, f, indent=1)
    def run_step(step, cmd, cwd, judge, extra_env=None, audit=False):
        log = os.path.join(a.logs, step + ".log"); say("== " + step)
        rc, first = stream(cmd, cwd, log, env=dict(env, **(extra_env or {})))
        if audit: verdict, why = judge_audit(rc, read(log), first)
        else:
            why = judge(rc, read(log), first); verdict = "PASS" if not why else "FAIL"
        record(step, rc, verdict, why, log, first)
        if verdict == "FAIL": raise Stop(EXIT_FAIL, "%s failed (later steps NOT run)" % step)
    run_step("r0-rules", ["npm", "run", "rules"], r0t, judge_node)
    for name, expected in SUITES:
        run_step("r0-" + name, ["npm", "run", name], r0t, lambda rc, t, f, e=expected: judge_totals(rc, t, f, e), audit=(expected is None))
    for cls in ("final", "transitional"):
        rules = os.path.join(a.r0, "rules", "database.rules.%s.json" % cls)
        if not os.path.isfile(rules): raise Stop(EXIT_ERR, "missing rules file " + cls)
        run_step("p3-" + cls, ["npx", "--no-install", "firebase", "emulators:exec", "--only", "database", "--project", "demo-darts-trusted",
                               "node --test run.test.mjs"], rt, judge_node, {"RULES_FILE": rules, "RULES_CLASS": cls})
    say("PASS R0 (rules, client suites) and P3 (final, transitional); audits: %s" % results[[r["step"] for r in results].index("r0-audits")]["verdict"])

# ---------------------------------------------------------------- QA runner (Option B design patch; NOT ACTIVE)
# `qa` runs the suites a reviewer's request names (validated earlier by the trusted qa_request.py) against a candidate
# commit, OFFLINE, and judges every suite against the reviewer's manifest. Unlike `tests` it does not stop at the
# first failure (the reviewer needs every failing name), but each suite has a hard timeout and any failure = FAIL.
QA_FORBID = ("FF_ONLY", "FF_MIX_S", "P3_STEPS", "P4_ONLY", "P4E_ONLY", "P4E_GAMES", "P4M_ONLY", "P4B_ONLY", "P5_EXTREME_LEGS",
             "COMPAT_BASE", "PLAYWRIGHT_BROWSERS_PATH", "NODE_OPTIONS", "PYTHONPATH")   # switches that shorten or skip tests
QA_TOTALS = {"rules": None, "compat": 1, "phase2": 1, "phase3": 1, "phase4": 3, "phase4b": 2, "phase5": 2, "phase6": 1, "sec04": 1, "forfeit": 1}
NEVER = re.compile(r"(?!x)x")
PASS_LINE = re.compile(r"^(?:[A-Za-z0-9_.-]+ )?PASS (.+)$", re.M)
FAIL_LINE = re.compile(r"^(?:[A-Za-z0-9_.-]+ )?FAIL (.+)$", re.M)
NODE_OK = re.compile(r"^\s*ok \d+ - (.+)$", re.M)
NODE_NOT_OK = re.compile(r"^\s*not ok \d+ - (.+)$", re.M)
QA_SUITE_TIMEOUT = 3600
QA_TEXT_CAP = 16 * 1024 * 1024          # per suite, in runner memory; more output = FAIL (never judged on a partial copy)
QA_WS = re.compile(r"\s+")
QA_SKIP_LINE = re.compile(r"^(?:[A-Za-z0-9_.-]+ )?(?:SKIP|SKIPPED|TODO)\b", re.M)
NODE_DIRECTIVE = re.compile(r"^\s*(?:not )?ok \d+ - .*#\s*(?:SKIP|TODO)\b", re.M | re.I)

def qa_norm(name): return QA_WS.sub(" ", name).strip()

def qa_names(raw):
    """QA rev 3 (finding 3): exact names. Whitespace-normalised; the k-th repeat of a name (k >= 2) is '<name> #k', so every
    name is unique and a required name matches exactly one test (real suites repeat checks such as `no JavaScript errors`).
    Rev 4: if that ever collides with a test literally named '<name> #k', the names are ambiguous (caller fails the suite)."""
    seen, out = {}, []
    for r in raw:
        n = qa_norm(r); seen[n] = seen.get(n, 0) + 1
        out.append(n if seen[n] == 1 else "%s #%d" % (n, seen[n]))
    return out

NODE_RESULT = re.compile(r"^(\s*)(not )?ok \d+ - (.*)$")
def node_results(text):
    """Rev 4 (review 7664702483): node TAP results split into tests and suite wrappers. Each result's YAML block names its
    type ('test' or 'suite'); a result without exactly one type is unclassified. -> (tests, suites, unclassified, failed)"""
    lines, tests, suites, unknown, failed = text.split("\n"), [], [], 0, []
    for i, l in enumerate(lines):
        m = NODE_RESULT.match(l)
        if not m: continue
        ind, kind = len(m.group(1)), []
        if i + 1 < len(lines) and lines[i + 1].strip() == "---" and len(lines[i + 1]) - len(lines[i + 1].lstrip()) == ind + 2:
            for y in lines[i + 2:]:
                if y.strip() == "...": break
                t = re.fullmatch(r"\s*type: '(test|suite)'", y)
                if t: kind.append(t.group(1))
        if m.group(2): failed.append(m.group(3))
        if kind == ["test"]: tests.append(m.group(3))
        elif kind == ["suite"]: suites.append(m.group(3))
        else: unknown += 1
    return tests, suites, unknown, failed

def _one(text, rx):
    v = [int(x) for x in re.findall(rx, text, re.M)]
    return v[0] if len(v) == 1 else None

def qa_judge(suite, rc, text, first, man):
    """-> (why, names, fails, missing). `suite` is a candidate suite name or qa:<name> (reviewer, one TOTAL line).
    Counts must reconcile exactly with the suite's own summary; any skip/todo, duplicate summary or prefix match fails."""
    if suite == "rules":
        why = judge_node(rc, text, first)
        k = {x: _one(text, r"^# %s (\d+)$" % x) for x in ("tests", "suites", "pass", "skipped", "todo")}
        for x in ("tests", "suites", "pass", "skipped", "todo"):
            if k[x] is None: why.append("not exactly one `# %s` summary" % x)
        if k["skipped"] not in (0, None) or k["todo"] not in (0, None): why.append("skipped %s, todo %s" % (k["skipped"], k["todo"]))
        passes, suites, unknown, fails = node_results(text)          # names come from TESTS only, never suite wrappers
        if NODE_DIRECTIVE.search(text): why.append("a SKIP or TODO directive")
        if unknown: why.append("%d result(s) without a test/suite type" % unknown)
        if None not in (k["tests"], k["suites"], k["pass"]):
            if k["pass"] != k["tests"]: why.append("`# pass` %d != `# tests` %d" % (k["pass"], k["tests"]))
            if len(passes) != k["tests"] or len(suites) != k["suites"]:
                why.append("%d tests + %d suites, summary says %d + %d" % (len(passes), len(suites), k["tests"], k["suites"]))
    else:
        why = judge_totals(rc, text, first, QA_TOTALS.get(suite, 1))
        passes, fails = PASS_LINE.findall(text), FAIL_LINE.findall(text)
        total = sum(int(b) for _, b in re.findall(r"^TOTAL (\d+)/(\d+) PASS$", text, re.M))
        if len(passes) != total: why.append("%d PASS lines, TOTAL lines say %d" % (len(passes), total))
        if QA_SKIP_LINE.search(text): why.append("a SKIP or TODO line")
        if re.search(r"^Traceback \(most recent call last\)", text, re.M) and "a traceback" not in why: why.append("a traceback")
    if fails and "a FAIL line" not in why: why.append("a FAIL line")
    names = qa_names(passes)
    if len(set(names)) != len(names): why.append("ambiguous test names")
    if len(names) < man["min_pass"]: why.append("%d passing, manifest requires %d" % (len(names), man["min_pass"]))
    have = set(names)
    missing = [r for r in man["require"] if qa_norm(r) not in have]
    if missing: why.append("%d required test(s) missing" % len(missing))
    return why, names, fails, missing

def tree_digest(root, rels):
    """sha256 over (path, sha256) of every regular file under the given relative paths (node_modules excluded)."""
    h, n = hashlib.sha256(), 0
    for rel in rels:
        base = os.path.join(root, rel)
        items = [base] if os.path.isfile(base) else sorted(os.path.join(d, f) for d, ds, fs in os.walk(base) for f in fs
                                                              if "node_modules" not in os.path.relpath(d, root).split(os.sep))
        for p in sorted(items):
            if os.path.islink(p) or not os.path.isfile(p): continue
            h.update(os.path.relpath(p, root).encode() + b"\0" + sha256(p).encode() + b"\n"); n += 1
    return h.hexdigest(), n

def find_chrome(home):
    """The pinned Chromium installed by fetch_binaries.py, never the image's own browser."""
    base = os.path.join(home, ".cache", "ms-playwright")
    found = []
    if os.path.isdir(base):
        for d in sorted(os.listdir(base)):
            c = os.path.join(base, d, "chrome-linux64", "chrome")
            if re.fullmatch(r"chromium-\d{1,6}", d) and os.path.isfile(c) and os.access(c, os.X_OK): found.append(c)
    if len(found) != 1: raise Stop(EXIT_ERR, "expected exactly one pinned Chromium, found %d" % len(found))
    return found[0]

# R1 (review 7662554450) + QA rev 3 finding 6: candidate-authored CODE never runs here, and the candidate contributes
# by POSITIVE allowlist only. The tree the suites run in = the candidate's app files (data: served to the browser,
# rules JSON loaded into the emulator) + the harness the reviewer adopted (tests/ at harness.sha, with its reviewed
# node_modules) + the reviewer's qa-tests/. From the candidate: top-level app files (QA_TOP_FILE), rules/ only its
# database.rules.*.json, and the served data directory sec/ (QA_DATA_FILE, any depth). Nothing else: no .git, no
# dotfile or hidden directory, no package.json or script, no tests/, tools/, .github/, docs or Markdown. A symlink in
# anything that would be copied is refused. The harness's git commands (old-version comparisons) read a TRUSTED mirror
# of this repository (--git), never the candidate's .git; hooks are disabled and no system/global config is read.
QA_TOP_FILE = re.compile(r"\A[A-Za-z0-9][A-Za-z0-9_-]*(?:\.[A-Za-z0-9_-]+)*\.(?:html|js|mjs|css|webmanifest|png|webp|svg|ico|jpg|jpeg|gif|woff2)\Z")
QA_DATA_FILE = re.compile(r"\A[A-Za-z0-9][A-Za-z0-9_-]*(?:\.[A-Za-z0-9_-]+)*\.(?:json|png|webp|svg|ico|jpg|jpeg|gif|woff2)\Z")
QA_DATA_DIRS = ("sec",)
# QA follow-up (review 7666184280): helper modules some suites import from the repository's tools/ (phase5 imports
# tools/cleanup_dryrun.py) come from the ADOPTED HARNESS commit (same trust as its tests/), never from the candidate.
# Each is a regular file, included in the harness digest and the symlink check; a missing one is simply not provided.
QA_HARNESS_TOOLS = ("tools/cleanup_dryrun.py",)
QA_RULES_DATA = re.compile(r"\Adatabase\.rules\.[a-z]+\.json\Z")
# r3 (design rev 3 section 7): exactly these two historical rules files (phase6 loads them into the emulator as data).
# Every path component must be a real directory/regular file (lstat), at most QA_PREV_MAX bytes, a JSON object.
QA_RULES_PREVIOUS = ("production.observed.json", "staging.observed.json")
QA_PREV_MAX = 256 * 1024
# r3 (section 3-5): the offline Firebase SDK and the trusted browser launcher.
TRUSTED_TARGETS = "/usr/lib/darts-ci/targets.json"     # the root-owned copy of main's reviewed file (ci_sandbox.sh)
CHROME_OFFLINE = "/usr/lib/darts-ci/chrome-offline"
AXE_VERSION = "4.11.0"
SWITCH_NAME = re.compile(r"\A(?:[a-z0-9][a-z0-9-]{0,80}|\(unusual\))\Z")

def _qa_copy(src, dst):
    st = os.lstat(src)
    if stat.S_ISLNK(st.st_mode): raise Stop(EXIT_ERR, "symlink in the candidate tree")
    if not stat.S_ISREG(st.st_mode): raise Stop(EXIT_ERR, "not a regular file in the candidate tree")
    os.makedirs(os.path.dirname(dst), exist_ok=True); shutil.copyfile(src, dst, follow_symlinks=False)

def _qa_previous(cand, n):
    """rules/previous/<n> -> its relative path if present and valid, None if absent; Stop if unsafe or malformed."""
    rel = "rules/previous/" + n
    cur = cand
    for i, part in enumerate(rel.split("/")):
        cur = os.path.join(cur, part)
        try: st = os.lstat(cur)
        except FileNotFoundError: return None
        last = i == 2
        if stat.S_ISLNK(st.st_mode): raise Stop(EXIT_ERR, "symlink in the candidate tree")
        if (not last and not stat.S_ISDIR(st.st_mode)) or (last and not stat.S_ISREG(st.st_mode)):
            raise Stop(EXIT_ERR, "unexpected file type in the candidate rules")
        if last and st.st_size > QA_PREV_MAX: raise Stop(EXIT_ERR, "historical rules file too large")
    fd = os.open(cur, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    with os.fdopen(fd, "rb") as f:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode): raise Stop(EXIT_ERR, "unexpected file type in the candidate rules")
        data = f.read(QA_PREV_MAX + 1)
    if len(data) > QA_PREV_MAX: raise Stop(EXIT_ERR, "historical rules file too large")
    try: obj = json.loads(data.decode("utf-8"))
    except (ValueError, UnicodeDecodeError): raise Stop(EXIT_ERR, "historical rules file is not JSON")
    if not isinstance(obj, dict): raise Stop(EXIT_ERR, "historical rules file is not a JSON object")
    return rel

def _read_reg(path, limit):
    """A regular file (no symlink in the last component, never blocking), at most `limit` bytes, or Stop."""
    try: fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    except OSError: raise Stop(EXIT_ERR, "%s missing or a link" % os.path.basename(path))
    with os.fdopen(fd, "rb") as f:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode): raise Stop(EXIT_ERR, "%s is not a regular file" % os.path.basename(path))
        data = f.read(limit + 1)
    if len(data) > limit: raise Stop(EXIT_ERR, "%s too large" % os.path.basename(path))
    return data

def axe_check(tests_dir):
    """r3 (section 7): the harness's own axe-core from the reviewed lockfile: exact version; tests_dir, node_modules and
    axe-core real directories (lstat); package.json and axe.min.js regular and bounded; sha256 recorded."""
    for d in (tests_dir, os.path.join(tests_dir, "node_modules"), os.path.join(tests_dir, "node_modules", "axe-core")):
        try: st = os.lstat(d)
        except OSError: raise Stop(EXIT_ERR, "axe-core missing from the harness")
        if not stat.S_ISDIR(st.st_mode): raise Stop(EXIT_ERR, "symlink or non-directory on the axe-core path")
    base = os.path.join(tests_dir, "node_modules", "axe-core")
    try: ver = json.loads(_read_reg(os.path.join(base, "package.json"), 64 * 1024).decode("utf-8")).get("version")
    except (ValueError, UnicodeDecodeError, AttributeError): raise Stop(EXIT_ERR, "axe-core package.json unreadable")
    if ver != AXE_VERSION: raise Stop(EXIT_ERR, "axe-core is not the reviewed version")
    path = os.path.join(base, "axe.min.js")
    return path, hashlib.sha256(_read_reg(path, 8 * 1024 * 1024)).hexdigest()

def wrapper_switches(log):
    """Switch NAMES (never values) the launcher reported. UNTRUSTED diagnostics (the sandbox user can write the log):
    opened without following a link or blocking, regular files only, at most 1 MiB, vocabulary-checked; never a verdict."""
    names, calls, refused = set(), 0, 0
    try:
        fd = os.open(log, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
        with os.fdopen(fd, "rb") as f:
            if not stat.S_ISREG(os.fstat(f.fileno()).st_mode): raise OSError("not a regular file")
            lines = f.read(1 << 20).decode("ascii", "replace").splitlines()[:200]
    except OSError: return {"calls": 0, "refused": 0, "switches": []}
    for line in lines:
        if len(line) > 16384: continue                    # round 3: bounded lines; nesting depth errors are skipped too
        try: d = json.loads(line)
        except (ValueError, RecursionError): continue
        if not isinstance(d, dict): continue
        sw = d.get("switches")
        if not isinstance(sw, list): continue               # round 2: a malformed line is skipped, never an exception
        calls += 1; refused += d.get("ok") is not True
        for n in sw[:200]:
            if isinstance(n, str) and SWITCH_NAME.match(n): names.add(n)
    return {"calls": calls, "refused": refused, "switches": sorted(names)[:200]}

def assemble(cand, harness_tests, dest):
    """dest = allowlisted candidate app files + the adopted tests/. Returns the sorted list of copied relative paths."""
    if os.path.lexists(dest): raise Stop(EXIT_ERR, "QA tree exists")
    os.makedirs(dest); copied = []
    for name in sorted(os.listdir(cand)):
        if name.startswith("."): continue                      # .git, .github, .gitattributes, any dotfile: never copied
        p = os.path.join(cand, name)
        if os.path.islink(p):
            if QA_TOP_FILE.match(name) or name in QA_DATA_DIRS or name == "rules": raise Stop(EXIT_ERR, "symlink in the candidate tree")
            continue
        if os.path.isfile(p) and QA_TOP_FILE.match(name):
            _qa_copy(p, os.path.join(dest, name)); copied.append(name)
        elif os.path.isdir(p) and name == "rules":
            for n in sorted(os.listdir(p)):
                if QA_RULES_DATA.match(n) and not os.path.isdir(os.path.join(p, n)):
                    _qa_copy(os.path.join(p, n), os.path.join(dest, "rules", n)); copied.append("rules/" + n)
            for n in QA_RULES_PREVIOUS:
                rel = _qa_previous(cand, n)
                if rel: _qa_copy(os.path.join(cand, rel), os.path.join(dest, rel)); copied.append(rel)
        elif os.path.isdir(p) and name in QA_DATA_DIRS:
            for d, ds, fs in os.walk(p):
                ds[:] = sorted(x for x in ds if not x.startswith("."))
                for x in ds:
                    if os.path.islink(os.path.join(d, x)): raise Stop(EXIT_ERR, "symlink in the candidate tree")
                for f in sorted(fs):
                    if f.startswith(".") or not QA_DATA_FILE.match(f): continue
                    rel = os.path.relpath(os.path.join(d, f), cand)
                    _qa_copy(os.path.join(d, f), os.path.join(dest, rel)); copied.append(rel)
    if "index.html" not in copied: raise Stop(EXIT_ERR, "candidate has no index.html")
    shutil.move(harness_tests, os.path.join(dest, "tests"))
    hroot = os.path.dirname(harness_tests)
    for rel in QA_HARNESS_TOOLS:                       # from the harness checkout only (see QA_HARNESS_TOOLS)
        if os.path.lexists(os.path.join(hroot, rel)): _qa_copy(os.path.join(hroot, rel), os.path.join(dest, rel))
    return copied

def no_symlinks(root, rels, skip=("node_modules",)):
    """Harness and reviewer trees (finding 6): refuse any symlink (node_modules comes from the reviewed lockfile)."""
    for rel in rels:
        base = os.path.join(root, rel)
        parts = rel.split("/")
        for i in range(1, len(parts) + 1):            # every component, so a symlinked parent (tools -> /etc) is refused too
            if os.path.islink(os.path.join(root, *parts[:i])): raise Stop(EXIT_ERR, "symlink in " + rel)
        if not os.path.isdir(base): continue
        for d, ds, fs in os.walk(base):
            ds[:] = [x for x in ds if x not in skip]
            for n in ds + fs:
                if os.path.islink(os.path.join(d, n)): raise Stop(EXIT_ERR, "symlink in " + rel)

def git_env(gitdir, tree):
    """The harness's `git rev-parse` / `git show <old>:<path>` read the trusted mirror only. No hooks, no system or
    global config, no prompts; safe.directory names exactly this mirror (command-line level config via env)."""
    if not os.path.isfile(os.path.join(gitdir, "HEAD")): raise Stop(EXIT_ERR, "trusted git mirror missing")
    return {"GIT_DIR": gitdir, "GIT_WORK_TREE": tree, "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_ATTR_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0", "GIT_CONFIG_COUNT": "2",
            "GIT_CONFIG_KEY_0": "core.hooksPath", "GIT_CONFIG_VALUE_0": os.devnull,
            "GIT_CONFIG_KEY_1": "safe.directory", "GIT_CONFIG_VALUE_1": gitdir}

# QA rev 3 finding 1: the trusted observation boundary. Suite output reaches the runner through a pipe and is judged
# from the runner's own in-memory copy (never re-read from a file a test could rewrite). The runner then writes one
# record line per suite to ITS stdout, which ci_run.sh holds as a root-only file (/var/lib/darts-ci/qa.out) opened
# before the workload started; suite processes get only the pipe (close_fds), and the file is 0600 root, so they can
# neither re-open, truncate nor append to it. The trusted report step extracts these lines (with the run's random
# nonce) and judges them; logs/qa-summary.json (sandbox-writable) must agree exactly, or the run is a FAIL.
QA_REC = "QAREC"

def no_dump():
    """Rev 4 (review 7664702483): the runner makes itself non-dumpable before any suite starts. Processes of the same
    user then cannot ptrace it, read or write its memory (/proc/<pid>/mem, process_vm_writev) or open its descriptors
    (/proc/<pid>/fd becomes root-owned), whatever the kernel's Yama setting. Suites inherit no descriptor of the record
    file (Popen close_fds; stdout is a pipe). Children are dumpable again after exec, which does not affect the runner."""
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(4, 0, 0, 0, 0) != 0: raise Stop(EXIT_ERR, "could not make the runner non-dumpable")    # PR_SET_DUMPABLE
    if libc.prctl(3, 0, 0, 0, 0) != 0: raise Stop(EXIT_ERR, "runner is still dumpable")                    # PR_GET_DUMPABLE

def qa_emit(kind, nonce, body):
    sys.stdout.write("%s %s %s\n" % (QA_REC, kind, base64.b64encode(json.dumps(dict(body, nonce=nonce), sort_keys=True,
                     separators=(",", ":")).encode()).decode())); sys.stdout.flush()

def mode_qa(a):
    bad = [k for k in QA_FORBID if k in os.environ]
    if bad: raise Stop(EXIT_ERR, "test-shortening switches set in the environment: " + ", ".join(bad))
    check_toolchain()
    no_dump()
    nonce = secrets.token_hex(16)
    with open(a.request) as f: req = json.load(f)
    rv = a.rv
    os.makedirs(a.logs, exist_ok=True)
    hrels = ["tests"] + [t for t in QA_HARNESS_TOOLS if os.path.lexists(os.path.join(a.hx, t))]
    no_symlinks(a.hx, hrels); no_symlinks(rv, ["qa-tests", "qa/requests"])
    hdig, hn = tree_digest(a.hx, hrels)
    tree = os.path.join(os.path.dirname(a.logs.rstrip("/")), "qa-tree")
    copied = assemble(a.r0, os.path.join(a.hx, "tests"), tree)
    ct = os.path.join(tree, "tests")
    home = os.path.expanduser("~")                     # HOME is set by ci_run.sh (trusted), as for find_chrome before r3
    here = os.path.dirname(os.path.abspath(__file__))     # /usr/lib/darts-ci (trusted); -I does not add it to sys.path
    if here not in sys.path: sys.path.insert(0, here)
    import chrome_offline
    # PR #41 review: the exact pinned Chromium (targets.json `chromium` dest), every component lstat-checked, hashed NOW,
    # before any harness process exists; chrome-offline re-hashes it against this value before every exec
    crel = chrome_offline.pinned_rel(TRUSTED_TARGETS)
    cpath = chrome_offline.real_path(home, crel) if crel else None
    if not cpath: raise Stop(EXIT_ERR, "pinned Chromium not found at its reviewed path")
    chrome_sha = chrome_offline.file_sha256(cpath)
    if not chrome_sha: raise Stop(EXIT_ERR, "pinned Chromium is not a regular file")
    axe_path, axe_sha = axe_check(ct)
    # r3: the SDK snapshot is taken and the per-run key files are deleted BEFORE any harness process exists
    import qa_sdk
    with open(TRUSTED_TARGETS) as f: targets = json.load(f)
    try: sdk, sdk_port, sdk_spki, sdk_pins = qa_sdk.start(targets, home)
    except (qa_sdk.SdkError, OSError, subprocess.SubprocessError, ValueError) as e:
        raise Stop(EXIT_ERR, "offline SDK not available: %s" % (str(e)[:80] if isinstance(e, qa_sdk.SdkError) else e.__class__.__name__))
    wlog = os.path.join(a.logs, "qa-wrapper.jsonl")
    env = dict(os.environ, PATH=os.path.join(a.venv, "bin") + os.pathsep + os.environ.get("PATH", ""),
               CHROME=CHROME_OFFLINE, QA_CHROME_SHA256=chrome_sha, QA_SDK_PORT=str(sdk_port), QA_SDK_SPKI=sdk_spki, QA_WRAPPER_LOG=wlog, AXE_JS=axe_path,
               QA_ROOT=tree, QA_REVIEWER=rv, **git_env(a.git, tree))
    vpy = os.path.realpath(os.path.join(a.venv, "bin", "python"))
    cdig, cn = tree_digest(tree, copied)
    rdig, rn = tree_digest(rv, ["qa-tests", "qa/requests/%s.json" % req["id"]])
    out = {"request_id": req["id"], "request_sha": req["request_sha"], "candidate": req["candidate"]["sha"], "pr": req["candidate"]["pr"],
           "harness": req["harness"]["sha"], "suites": req["suites"], "candidate_files": {"sha256": cdig, "count": cn},
           "harness_files": {"sha256": hdig, "count": hn}, "reviewer_files": {"sha256": rdig, "count": rn}, "env_clean": True,
           "sdk": {"pins": sdk_pins, "axe_sha256": axe_sha, "python": sys.version.split()[0],
                   "venv_python": os.path.basename(vpy)[:40], "key_files_removed": True, "chrome_sha256": chrome_sha,
                   "previous_rules": sorted(os.path.basename(c) for c in copied if c.startswith("rules/previous/"))}, "steps": []}
    try:
        qa_emit("head", nonce, {k: v for k, v in out.items() if k != "steps"})
        def write():
            with open(os.path.join(a.logs, "qa-summary.json"), "w") as f: json.dump(out, f, indent=1)
        write()
        failed = 0
        for i, suite in enumerate(req["suites"]):
            man = req["manifest"][suite]
            log = os.path.join(a.logs, "qa-" + suite.replace(":", "-") + ".log"); say("== " + suite)
            if suite.startswith("qa:"):
                path = os.path.join(rv, "qa-tests", suite[3:] + ".py")
                cmd = ["npx", "--no-install", "firebase", "emulators:exec", "--config", "firebase.json", "--project", "demo-qa",
                       "--only", "database,auth", "python3 -I " + path]
            elif suite == "rules":    # the adopted node rules tests on the candidate's committed rules JSON (no build step)
                cmd = ["npx", "--no-install", "firebase", "emulators:exec", "--config", "firebase.json", "--project", "demo-darts",
                       "--only", "database", "node --test --test-concurrency=1 rules/final.test.mjs rules/transitional.test.mjs"]
            else:
                cmd = ["npm", "run", suite]      # the script text comes from the ADOPTED tests/package.json
            keep = [0, [], False]
            rc, first = stream(cmd, ct, log, env=env, fail_re=NEVER, timeout=QA_SUITE_TIMEOUT, keep=keep)
            text = "".join(keep[1])
            why, names, fails, missing = qa_judge(suite, rc, text, first, man)
            if keep[2]: why.append("output over %d MB" % (QA_TEXT_CAP >> 20))
            step = {"suite": suite, "exit": max(-255, min(255, rc)), "verdict": "FAIL" if why else "PASS", "why": why[:10],
                    "passed": min(len(names), 10**6), "failed": min(len(fails), 10**6),
                    "fails": [safe_name(x) for x in fails[:20]], "missing": [safe_name(x) for x in missing[:50]]}
            out["steps"].append(step)
            qa_emit("step", nonce, {"i": i, "step": step, "text_sha256": hashlib.sha256(text.encode("utf-8", "replace")).hexdigest(),
                                    "bytes": keep[0]})
            write()
            failed += bool(why)
        alive = sdk.stop()                                  # joins every worker, so the counters below are final
        sdk_end = {"counts": sdk.snapshot(), "workers_alive": alive, "launcher": wrapper_switches(wlog)}   # diagnostics only
        qa_emit("end", nonce, {"n": len(req["suites"]), "sdk": sdk_end})
    finally:
        sdk.stop()
    if failed: raise Stop(EXIT_FAIL, "%d suite(s) failed" % failed)
    say("PASS all %d requested suites" % len(req["suites"]))

def main(argv=None):
    ap = argparse.ArgumentParser(description="credential-free emulator tests (revision 23)")
    ap.add_argument("mode", choices=["locks", "deps", "discover", "tests", "qa"])
    for k in ("--r0", "--i4", "--out", "--locks", "--venv", "--logs", "--playwright", "--rv", "--request", "--hx", "--git"): ap.add_argument(k)
    ap.add_argument("--prepare", action="store_true")
    a = ap.parse_args(argv)
    need = {"locks": ("r0", "i4", "out", "playwright"), "deps": ("r0", "i4", "venv", "logs", "playwright") + (("out",) if a.prepare else ("locks",)),
            "discover": ("i4", "venv", "logs", "out"), "tests": ("r0", "i4", "venv", "logs"), "qa": ("r0", "hx", "rv", "request", "venv", "logs", "git")}[a.mode]
    miss = [k for k in need if not getattr(a, k)]
    if miss: say("RESULT: NOT VERIFIED - missing " + ", ".join("--" + k for k in miss)); return EXIT_ERR
    try:
        {"locks": mode_locks, "deps": mode_deps, "discover": mode_discover, "tests": mode_tests, "qa": mode_qa}[a.mode](a); say("RESULT: PASS"); return EXIT_PASS
    except Stop as e:
        say("RESULT: %s - %s" % ("FAIL" if e.code == EXIT_FAIL else "NOT VERIFIED", e)); return e.code
    except Exception as e:   # never a raw traceback: this output is private anyway (ci_run.sh), but keep it bounded
        say("RESULT: NOT VERIFIED - internal error %s" % e.__class__.__name__); return EXIT_ERR

if __name__ == "__main__":
    sys.exit(main())
