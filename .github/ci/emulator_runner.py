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
import argparse, hashlib, json, os, re, shutil, signal, subprocess, sys, time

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
def stream(cmd, cwd, log, env=None, fail_re=FAIL_RE, grace=15, timeout=3600):
    """Copy every output line to `log`, echo summary lines, stop the WHOLE process group at the first failure line.
    Returns (exit status, first failure line or None)."""
    first = None
    try:
        p = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                             errors="replace", start_new_session=True)
    except FileNotFoundError: raise Stop(EXIT_ERR, "%s is not installed" % cmd[0])
    t0 = time.time()
    with open(log, "w") as f:
        for line in p.stdout:
            f.write(line); f.flush()
            if SHOW_RE.search(line): say("   " + line.rstrip())
            if first is None and fail_re.search(line):
                first = line.rstrip(); say("   STOPPED at the first failed test: " + first[:200]); _stop(p, grace); break
            if time.time() - t0 > timeout:
                first = "TIMEOUT after %ds" % timeout; say("   " + first); _stop(p, grace); break
        try: rest = p.stdout.read()
        except (OSError, ValueError): rest = ""
        if rest: f.write(rest)
    return p.wait(), first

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

def qa_judge(suite, rc, text, first, man):
    """-> (why, passes, fails, missing). `suite` is a candidate suite name or qa:<name> (reviewer, one TOTAL line)."""
    if suite == "rules":
        why = judge_node(rc, text, first)
        n = [int(x) for x in re.findall(r"^# skipped (\d+)$", text, re.M)]
        if not n or n[0] != 0: why.append("skipped %d" % (n[0] if n else -1) if n else "no `# skipped` summary")
        passes, fails = NODE_OK.findall(text), NODE_NOT_OK.findall(text)
    else:
        why = judge_totals(rc, text, first, QA_TOTALS.get(suite, 1))
        passes, fails = PASS_LINE.findall(text), FAIL_LINE.findall(text)
        if re.search(r"^Traceback \(most recent call last\)", text, re.M) and "a traceback" not in why: why.append("a traceback")
    if fails and "a FAIL line" not in why: why.append("a FAIL line")
    if len(passes) < man["min_pass"]: why.append("%d passing, manifest requires %d" % (len(passes), man["min_pass"]))
    missing = [r for r in man["require"] if not any(p.strip().startswith(r) for p in passes)]
    if missing: why.append("%d required test(s) missing" % len(missing))
    return why, passes, fails, missing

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

# R1 (review 7662554450): candidate-authored CODE never runs here. The tree the suites run in is the candidate's app
# files (data: served to the browser, rules JSON loaded into the emulator) plus the harness the reviewer adopted
# (tests/ at harness.sha, with its reviewed node_modules) and the reviewer's qa-tests/. Excluded from the candidate:
# its tests/, every script under rules/ (the committed rules JSON is what is tested, as it is what gets published),
# tools/, .github/ and any qa-tests/. The rules suite runs the adopted node tests directly (no build_rules.py).
QA_EXCLUDE = ("tests", "tools", ".github", "qa-tests", "qa")
QA_RULES_DATA = re.compile(r"\Adatabase\.rules\.[a-z]+\.json\Z")

def assemble(cand, harness_tests, dest):
    """dest = candidate app files (minus QA_EXCLUDE; rules/ only its database.rules.*.json) + the adopted tests/."""
    if os.path.lexists(dest): raise Stop(EXIT_ERR, "QA tree exists")
    def ignore(d, names):
        rel = os.path.relpath(d, cand)
        if rel == ".": return [n for n in names if n in QA_EXCLUDE]
        if rel == "rules": return [n for n in names if not QA_RULES_DATA.match(n)]
        return []
    shutil.copytree(cand, dest, symlinks=True, ignore=ignore)
    for d, ds, fs in os.walk(dest):            # no symlink may lead out of the tree (or anywhere)
        for n in ds + fs:
            if os.path.islink(os.path.join(d, n)): raise Stop(EXIT_ERR, "symlink in the candidate tree")
    shutil.move(harness_tests, os.path.join(dest, "tests"))
    return dest

def mode_qa(a):
    bad = [k for k in QA_FORBID if k in os.environ]
    if bad: raise Stop(EXIT_ERR, "test-shortening switches set in the environment: " + ", ".join(bad))
    check_toolchain()
    with open(a.request) as f: req = json.load(f)
    rv = a.rv
    os.makedirs(a.logs, exist_ok=True)
    hdig, hn = tree_digest(a.hx, ["tests"])
    tree = assemble(a.r0, os.path.join(a.hx, "tests"), os.path.join(os.path.dirname(a.logs.rstrip("/")), "qa-tree"))
    ct = os.path.join(tree, "tests")
    env = dict(os.environ, PATH=os.path.join(a.venv, "bin") + os.pathsep + os.environ.get("PATH", ""),
               CHROME=find_chrome(os.path.expanduser("~")), QA_ROOT=tree, QA_REVIEWER=rv)
    cdig, cn = tree_digest(tree, [n for n in sorted(os.listdir(tree)) if n not in (".git", "tests")])
    rdig, rn = tree_digest(rv, ["qa-tests", "qa/requests/%s.json" % req["id"]])
    out = {"request_id": req["id"], "request_sha": req["request_sha"], "candidate": req["candidate"]["sha"], "pr": req["candidate"]["pr"],
           "harness": req["harness"]["sha"], "suites": req["suites"], "candidate_files": {"sha256": cdig, "count": cn},
           "harness_files": {"sha256": hdig, "count": hn}, "reviewer_files": {"sha256": rdig, "count": rn}, "env_clean": True, "steps": []}
    def write():
        with open(os.path.join(a.logs, "qa-summary.json"), "w") as f: json.dump(out, f, indent=1)
    write()
    failed = 0
    for suite in req["suites"]:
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
        rc, first = stream(cmd, ct, log, env=env, fail_re=NEVER, timeout=QA_SUITE_TIMEOUT)
        text = read(log)
        why, passes, fails, missing = qa_judge(suite, rc, text, first, man)
        out["steps"].append({"suite": suite, "exit": max(-255, min(255, rc)), "verdict": "FAIL" if why else "PASS", "why": why[:10],
                             "passed": min(len(passes), 10**6), "failed": min(len(fails), 10**6),
                             "fails": [safe_name(x) for x in fails[:20]], "missing": [safe_name(x) for x in missing[:50]]})
        write()
        failed += bool(why)
    if failed: raise Stop(EXIT_FAIL, "%d suite(s) failed" % failed)
    say("PASS all %d requested suites" % len(req["suites"]))

def main(argv=None):
    ap = argparse.ArgumentParser(description="credential-free emulator tests (revision 23)")
    ap.add_argument("mode", choices=["locks", "deps", "discover", "tests", "qa"])
    for k in ("--r0", "--i4", "--out", "--locks", "--venv", "--logs", "--playwright", "--rv", "--request", "--hx"): ap.add_argument(k)
    ap.add_argument("--prepare", action="store_true")
    a = ap.parse_args(argv)
    need = {"locks": ("r0", "i4", "out", "playwright"), "deps": ("r0", "i4", "venv", "logs", "playwright") + (("out",) if a.prepare else ("locks",)),
            "discover": ("i4", "venv", "logs", "out"), "tests": ("r0", "i4", "venv", "logs"), "qa": ("r0", "hx", "rv", "request", "venv", "logs")}[a.mode]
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
