#!/usr/bin/env python3
"""Owner-side runner for the revision 22 checks (issue #10). Fail-closed by construction (ChatGPT review items 1-3):

  * every step's verdict comes from the real exit status of the command it ran (no pipes, no `| tail`, no `| grep`);
    output is written to a log file and only summary lines are echoed;
  * a test command counts as passed only if it exited 0 AND printed a positive summary (node: `# pass N>0` and
    `# fail 0`; client suites: the expected number of `TOTAL a/a PASS` lines) AND printed no failure line;
  * test runs stop at the FIRST failed test (a `not ok`, `FAIL` or Traceback line): the whole process group is stopped,
    the full log and the suite's own `out/` diagnostics are kept, and the last 40 log lines are shown for review;
  * all work happens inside one private working directory created by `mktemp -d "$HOME/darts-r22.XXXXXX"` (mode 0700,
    checked here); nothing is ever deleted, and no existing directory is reused or overwritten.

Usage (W = the directory printed by the preparation command):
  python3 owner_r22.py java
  python3 owner_r22.py keycounts                 --work W
  python3 owner_r22.py r0-prepare                --work W
  python3 owner_r22.py r0-rules                  --work W
  python3 owner_r22.py r0-clients                --work W
  python3 owner_r22.py lockfile                  --work W
  python3 owner_r22.py p3 --upload-commit SHA    --work W
  python3 owner_r22.py pages
Exit status: 0 PASS; 1 FAIL (a check or test failed); 2 could not run or verify (nothing concluded).
Third-party code (npm packages, Playwright, the emulator) runs only in r0-rules, r0-clients, lockfile and p3: run those
AFTER the credentialed steps and after `gh auth logout` (finding N2, plan section 41).
"""
import hashlib, json, os, re, signal, stat, subprocess, sys, time, urllib.error, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "ci"))
# Revision 23: the fail-closed core (stream, verdicts, suites) is shared with the credential-free CI runner.
from emulator_runner import (Stop, EXIT_PASS, EXIT_FAIL, EXIT_ERR, SUITES, FAIL_RE, SHOW_RE, stream, _stop, tail, read,  # noqa: F401
                             judge_node, judge_totals, judge_audit)
REPO_URL = "https://github.com/drknss89/darts-scorer.git"
R0_SHA = "e034d14d018d59546967451f1174e14528f357d8"          # security-hardening-v1, reviewed (H1 R0 target)
I4_SHA = "1310b48e38b06633e71a4e92acbedf600c51e6a2"          # infra/i4-review, revision 22 (before the lockfile)
LOCK = ".github/rules-tests/package-lock.json"
PINNED = {"@firebase/rules-unit-testing": "5.0.2", "firebase": "12.19.0", "firebase-tools": "15.37.0"}
JAVA_MIN = 21                                                 # firebase-tools 15 emulators [expected; verified by this check]
WORK_RE = re.compile(r"darts-r22\.[A-Za-z0-9]{6,}")
PAGES = [(".github/CODEOWNERS", 404), (".github/", 404), ("index.html", 200)]
SITE = "https://drknss89.github.io/darts-scorer/"

def say(*a): print(*a, flush=True)

# ---------------------------------------------------------------- working directory (item 3)
def check_work(w):
    if not w: raise Stop(EXIT_ERR, "--work is required (the directory printed by the preparation command)")
    home = os.path.realpath(os.path.expanduser("~"))
    if os.path.islink(w): raise Stop(EXIT_ERR, "working directory is a symlink")
    p = os.path.realpath(w)
    if os.path.dirname(p) != home or not WORK_RE.fullmatch(os.path.basename(p)):
        raise Stop(EXIT_ERR, "working directory must be $HOME/darts-r22.XXXXXX made by mktemp -d")
    st = os.lstat(p)
    if not stat.S_ISDIR(st.st_mode) or st.st_uid != os.getuid() or st.st_mode & 0o077:
        raise Stop(EXIT_ERR, "working directory must be yours, a directory, mode 0700")
    os.makedirs(os.path.join(p, "logs"), mode=0o700, exist_ok=True)
    return p

def new_dir(w, name):
    p = os.path.join(w, name)
    if os.path.lexists(p): raise Stop(EXIT_ERR, "%s already exists: start a NEW working directory (nothing is overwritten)" % name)
    return p

# ---------------------------------------------------------------- commands (item 1)
def run(cmd, cwd=None, log=None, env=None, timeout=1800):
    """Run without a shell; return the real exit status. Output goes to `log` (or is captured)."""
    try:
        if log:
            with open(log, "w") as f: return subprocess.run(cmd, cwd=cwd, stdout=f, stderr=subprocess.STDOUT, env=env, timeout=timeout).returncode
        return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, env=env, timeout=timeout)
    except FileNotFoundError: raise Stop(EXIT_ERR, "%s is not installed" % cmd[0])
    except subprocess.TimeoutExpired: raise Stop(EXIT_ERR, "%s timed out" % " ".join(cmd[:3]))

def must(cmd, what, cwd=None, log=None):
    rc = run(cmd, cwd=cwd, log=log)
    rc = rc if isinstance(rc, int) else rc.returncode
    if rc != 0: raise Stop(EXIT_ERR, "%s failed (exit %d)%s" % (what, rc, ("; log: " + log) if log else ""))




# ---------------------------------------------------------------- verdicts (item 1: failures never look successful)



# ---------------------------------------------------------------- steps
def java_major(text):
    m = re.search(r'version "(\d+)(?:\.(\d+))?', text or "")
    if not m: return None
    major = int(m.group(1))
    return int(m.group(2) or 0) if major == 1 else major       # "1.8.0" -> 8

def step_java(_a):
    r = run(["java", "-version"])
    v = java_major(r.stderr + r.stdout)
    first = (r.stderr or r.stdout).strip().splitlines()[:1]
    say("java: %s" % (first[0] if first else "?"))
    if r.returncode != 0 or v is None: raise Stop(EXIT_ERR, "java -version failed or unreadable")
    if v < JAVA_MIN: raise Stop(EXIT_FAIL, "Java %d is older than %d: install a newer JDK before R0/P3" % (v, JAVA_MIN))
    say("PASS Java %d >= %d" % (v, JAVA_MIN))

def step_keycounts(a):
    w = check_work(a.work)
    rc = run([sys.executable, os.path.join(HERE, "sa_key_counts.py")], log=os.path.join(w, "logs", "keycounts.log"))
    say(read(os.path.join(w, "logs", "keycounts.log")).rstrip())       # this tool's output is safe to post (labels/counts)
    if rc != 0: raise Stop(rc if rc in (1, 2) else EXIT_ERR, "sa_key_counts.py exit %d" % rc)

def clone_at(w, name, sha, branch=None):
    d = new_dir(w, name)
    cmd = ["git", "clone", "-q"] + (["-b", branch] if branch else []) + [REPO_URL, d]
    must(cmd, "git clone", log=os.path.join(w, "logs", name + "-clone.log"))
    must(["git", "-C", d, "checkout", "-q", "--detach", sha], "git checkout " + sha[:7])
    head = run(["git", "-C", d, "rev-parse", "HEAD"]).stdout.strip()
    if head != sha: raise Stop(EXIT_ERR, "checked-out commit %s is not %s" % (head[:12], sha[:12]))
    if run(["git", "-C", d, "status", "--porcelain"]).stdout.strip(): raise Stop(EXIT_ERR, "clone is not clean")
    say("%s at %s" % (name, head))
    return d

def step_r0_prepare(a):
    w = check_work(a.work); clone_at(w, "r0", R0_SHA)

def r0_dir(w):
    d = os.path.join(w, "r0")
    if run(["git", "-C", d, "rev-parse", "HEAD"]).stdout.strip() != R0_SHA: raise Stop(EXIT_ERR, "run r0-prepare first (r0 not at %s)" % R0_SHA[:12])
    return d

def installed_versions(nm):
    out = {}
    for k in PINNED:
        try: out[k] = json.load(open(os.path.join(nm, k, "package.json"))).get("version")
        except (OSError, ValueError): out[k] = None
    return out

def step_r0_rules(a):
    w = check_work(a.work); d = r0_dir(w); step_java(a)
    t = os.path.join(d, "tests")
    if os.path.exists(os.path.join(t, "node_modules")): raise Stop(EXIT_ERR, "node_modules already exists: use a new working directory")
    # security-hardening-v1 has no lockfile: direct versions are pinned in package.json, transitive ones resolve now (N3)
    must(["npm", "install", "--ignore-scripts", "--no-audit", "--no-fund"], "npm install", cwd=t, log=os.path.join(w, "logs", "r0-npm-install.log"))
    v = installed_versions(os.path.join(t, "node_modules"))
    say("installed: " + ", ".join("%s %s" % kv for kv in v.items()))
    if {k: v.get(k) for k in PINNED} != PINNED: raise Stop(EXIT_ERR, "installed versions differ from the pinned ones")
    log = os.path.join(w, "logs", "r0-rules.log")
    rc, first = stream(["npm", "run", "rules"], t, log)
    why = judge_node(rc, read(log), first)
    if why: tail(log); raise Stop(EXIT_FAIL, "R0 rules: " + "; ".join(why))
    say("PASS R0 rules (final + transitional); log %s" % log)

def step_r0_clients(a):
    w = check_work(a.work); d = r0_dir(w); t = os.path.join(d, "tests")
    if not os.path.isdir(os.path.join(t, "node_modules")): raise Stop(EXIT_ERR, "run r0-rules first")
    r = run([sys.executable, "-c", "import playwright.sync_api, importlib.metadata as m; print(m.version('playwright'))"])
    if r.returncode != 0: raise Stop(EXIT_ERR, "Python Playwright is not installed (see the owner step)")
    say("playwright %s" % r.stdout.strip())
    for name, expected in SUITES:
        log = os.path.join(w, "logs", "r0-%s.log" % name)
        say("== %s" % name)
        rc, first = stream(["npm", "run", name], t, log)
        if expected is None:                       # revision 28: audits are informational without a positive summary
            verdict, why = judge_audit(rc, read(log), first)
            if verdict != "FAIL":
                say("   exit=%d" % rc); say("   audits: %s%s" % (verdict, "" if verdict == "PASS" else " (not counted as passing evidence)")); continue
        else:
            why = judge_totals(rc, read(log), first, expected)
        say("   exit=%d" % rc)
        if why:
            tail(log)
            say("   diagnostics kept: %s and %s" % (log, os.path.join(t, "out")))
            raise Stop(EXIT_FAIL, "R0 %s: %s (later suites NOT run)" % (name, "; ".join(why)))
    say("PASS R0 client suites (audits reported separately: informational unless a positive audit summary exists)")

def sha256(p):
    with open(p, "rb") as f: return hashlib.sha256(f.read()).hexdigest()

def review_lock(path):
    sys.path.insert(0, HERE); import lockfile_review as LR
    with open(path, "rb") as f: raw = f.read()
    probs, info = LR.review(raw.decode("utf-8", "replace"), json.load(open(os.path.join(os.path.dirname(path), "package.json"))))
    for x in info: say("   " + x)
    for x in probs[:20]: say("   PROBLEM " + x)
    return probs

def step_lockfile(a):
    w = check_work(a.work)
    d = clone_at(w, "i4", I4_SHA, branch="infra/i4-review")
    rt = os.path.join(d, ".github", "rules-tests")
    if os.path.exists(os.path.join(d, LOCK)): raise Stop(EXIT_ERR, "a lockfile already exists on the review branch at this commit")
    must(["npm", "install", "--package-lock-only", "--ignore-scripts", "--no-audit", "--no-fund"], "npm lockfile generation",
         cwd=rt, log=os.path.join(w, "logs", "lockfile-npm.log"))
    if run(["git", "-C", d, "status", "--porcelain", "--untracked-files=all"]).stdout.strip().splitlines() != ["?? " + LOCK]:
        raise Stop(EXIT_ERR, "npm changed more than the lockfile")
    say("sha256 %s  package-lock.json" % sha256(os.path.join(d, LOCK)))
    probs = review_lock(os.path.join(d, LOCK))
    if probs: raise Stop(EXIT_FAIL, "lockfile review FAIL (%d problems): do NOT upload" % len(probs))
    say("PASS lockfile review. Upload this file: %s" % os.path.join(d, LOCK))

def step_p3(a):
    w = check_work(a.work); step_java(a)
    up = a.upload_commit or ""
    if not re.fullmatch(r"[0-9a-f]{40}", up): raise Stop(EXIT_ERR, "--upload-commit must be the full 40-character commit SHA")
    gen = os.path.join(w, "i4", LOCK)
    if not os.path.isfile(gen): raise Stop(EXIT_ERR, "run the lockfile step first (no generated lockfile in this working directory)")
    d = clone_at(w, "i4-uploaded", up, branch="infra/i4-review")
    if run(["git", "-C", d, "merge-base", "--is-ancestor", I4_SHA, up]).returncode != 0: raise Stop(EXIT_FAIL, "upload commit does not build on %s" % I4_SHA[:12])
    changed = run(["git", "-C", d, "diff", "--name-only", I4_SHA, up]).stdout.split()
    if changed != [LOCK]: raise Stop(EXIT_FAIL, "upload changed %d file(s); only %s is allowed" % (len(changed), LOCK))
    if sha256(os.path.join(d, LOCK)) != sha256(gen): raise Stop(EXIT_FAIL, "uploaded lockfile differs from the reviewed one")
    say("uploaded lockfile identical to the reviewed one: sha256 %s" % sha256(gen))
    if review_lock(os.path.join(d, LOCK)): raise Stop(EXIT_FAIL, "uploaded lockfile review FAIL")
    rt = os.path.join(d, ".github", "rules-tests")
    must(["npm", "ci", "--ignore-scripts", "--no-audit", "--no-fund"], "npm ci (lockfile must match package.json)", cwd=rt,
         log=os.path.join(w, "logs", "p3-npm-ci.log"))
    if installed_versions(os.path.join(rt, "node_modules")) != PINNED: raise Stop(EXIT_ERR, "installed versions differ from the pinned ones")
    r0 = r0_dir(w)
    for cls in ("final", "transitional"):
        rules = os.path.join(r0, "rules", "database.rules.%s.json" % cls)
        if not os.path.isfile(rules): raise Stop(EXIT_ERR, "missing %s" % rules)
        env = dict(os.environ, RULES_FILE=rules, RULES_CLASS=cls)
        log = os.path.join(w, "logs", "p3-%s.log" % cls); say("== P3 %s" % cls)
        rc, first = stream(["npx", "--no-install", "firebase", "emulators:exec", "--only", "database", "--project", "demo-darts-trusted",
                            "node --test run.test.mjs"], rt, log, env=env)
        why = judge_node(rc, read(log), first)
        say("   exit=%d" % rc)
        if why: tail(log); raise Stop(EXIT_FAIL, "P3 %s: %s" % (cls, "; ".join(why)))
    say("PASS P3: trusted suite against SEC final and transitional rules")

def http_status(url, timeout=20):
    req = urllib.request.Request(url, method="GET", headers={"User-Agent": "darts-owner-check"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r: return r.status
    except urllib.error.HTTPError as e: return e.code
    except (urllib.error.URLError, OSError): return None

def step_pages(_a, get=http_status):
    bad = []
    for path, want in PAGES:
        got = get(SITE + path)
        say("%-20s %s (want %d)" % (path, got if got is not None else "no answer", want))
        if got is None: raise Stop(EXIT_ERR, "network error: nothing concluded")
        if got != want: bad.append(path)
    if bad: raise Stop(EXIT_FAIL, "unexpected status for " + ", ".join(bad))
    say("PASS Pages: dot-directories not served, site up")

STEPS = {"java": step_java, "keycounts": step_keycounts, "r0-prepare": step_r0_prepare, "r0-rules": step_r0_rules,
         "r0-clients": step_r0_clients, "lockfile": step_lockfile, "p3": step_p3, "pages": step_pages}

def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="Revision 22 owner checks (fail-closed)")
    ap.add_argument("step", choices=sorted(STEPS)); ap.add_argument("--work"); ap.add_argument("--upload-commit")
    a = ap.parse_args(argv)
    try:
        STEPS[a.step](a); say("RESULT: PASS"); return EXIT_PASS
    except Stop as e:
        say("RESULT: %s - %s" % ("FAIL" if e.code == EXIT_FAIL else "NOT VERIFIED", e)); return e.code
    except KeyboardInterrupt:
        say("RESULT: NOT VERIFIED - interrupted"); return EXIT_ERR

if __name__ == "__main__":
    sys.exit(main())
