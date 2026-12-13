#!/usr/bin/env python3
"""PR #40 resolver acceptance (ChatGPT handoff 7667236519). Standalone, standard library + git only.

  python3 -I accept_pr40_resolver.py --candidate-dir DIR --expect-request-sha256 HEX --expect-report-sha256 HEX

DIR is a checkout of the exact candidate commit (PR #40 head). Before anything runs, the sha256 of both
DIR/.github/ci/qa_request.py and DIR/.github/ci/qa_report.py must equal the expected values (both mandatory, F-2),
or the run stops. No bytecode is written into DIR.

Everything happens in a fresh temporary directory: a bare git "origin", a work tree that pushes branches and
refs/pull/<n>/head to it, and a clone of it ("the repository the workflow sees"). The resolver CLI is run as a
subprocess (python3 -I -S qa_request.py resolve ...) with fresh --out / --github-output paths per case and an
environment holding only PATH, LANG, a temporary HOME and fixture git identity; every git process (fixture and
resolver) runs with GIT_CONFIG_NOSYSTEM=1 and GIT_CONFIG_GLOBAL=/dev/null (F-3). No network, no credentials, no GitHub: `git ls-remote origin` reads the
local bare repository. Report-label checks import the candidate's qa_report.py from DIR by explicit path.

Prints one line per assertion ("PASS <case>: <assertion>" / "FAIL ..."), then "TOTAL <passed>/<all> PASS".
Exit 0 only if every assertion passed."""
import argparse, hashlib, importlib.util, json, os, re, shutil, subprocess, sys, tempfile
sys.dont_write_bytecode = True        # never leave __pycache__ in the candidate checkout

RESULTS = []

def check(case, what, ok, detail=""):
    RESULTS.append(bool(ok))
    print("%s %s: %s%s" % ("PASS" if ok else "FAIL", case, what, "" if ok or not detail else " [%s]" % detail[:200]), flush=True)

def sha256(path):
    with open(path, "rb") as f: return hashlib.sha256(f.read()).hexdigest()

ENV = {"PATH": "/usr/local/bin:/usr/bin:/bin", "LANG": "C.UTF-8", "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
       "GIT_AUTHOR_NAME": "fixture", "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
       "GIT_COMMITTER_NAME": "fixture", "GIT_COMMITTER_EMAIL": "fixture@example.invalid"}

def git(cwd, *a):
    r = subprocess.run(["git", "-C", cwd] + list(a), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=ENV)
    if r.returncode != 0: raise SystemExit("fixture git failed: %s: %s" % (" ".join(a), r.stderr.strip()[:300]))
    return r.stdout.strip()

def request(cand_sha, *, pr=35, baseline=None, harness, suites=("rules",), extra=None, both=False):
    c = {"sha": cand_sha}
    if both: c.update(pr=pr, baseline=baseline)
    elif baseline is not None: c["baseline"] = baseline
    else: c["pr"] = pr
    r = {"schema": 1, "id": "acc-case", "candidate": c, "harness": {"sha": harness, "reviewed": True},
         "suites": list(suites), "manifest": {s: {"min_pass": 1, "require": []} for s in suites}, "note": "acceptance fixture"}
    if extra: extra(r)
    return r

class Fixture:
    def __init__(self, root):
        self.root = root
        self.origin = os.path.join(root, "origin.git"); self.w = os.path.join(root, "w"); self.clone = os.path.join(root, "clone")
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", self.origin], check=True, env=ENV)
        subprocess.run(["git", "init", "-q", "-b", "main", self.w], check=True, env=ENV)
        git(self.w, "remote", "add", "origin", self.origin)
        self.write("index.html", "<html>app</html>"); self.write("tests/package.json", "{}")
        git(self.w, "add", "."); git(self.w, "commit", "-qm", "base"); git(self.w, "push", "-q", "origin", "main")
        self.base = git(self.w, "rev-parse", "HEAD")                                  # also the adopted harness
        # security-hardening-v1: two commits, so an older (still reachable) one exists
        git(self.w, "checkout", "-qb", "security-hardening-v1")
        self.write("index.html", "<html>sec 1</html>"); git(self.w, "commit", "-qam", "sec1"); self.sec_old = git(self.w, "rev-parse", "HEAD")
        self.write("index.html", "<html>sec 2</html>"); git(self.w, "commit", "-qam", "sec2"); self.sec = git(self.w, "rev-parse", "HEAD")
        git(self.w, "push", "-q", "origin", "security-hardening-v1")
        # PR #35 head on a feature branch, and a different commit on "other"
        git(self.w, "checkout", "-q", "-b", "feature", self.sec)
        self.write("index.html", "<html>pr35</html>"); git(self.w, "commit", "-qam", "pr35"); self.pr35 = git(self.w, "rev-parse", "HEAD")
        git(self.w, "push", "-q", "origin", "feature")
        subprocess.run(["git", "--git-dir", self.origin, "update-ref", "refs/pull/35/head", self.pr35], check=True, env=ENV)
        git(self.w, "checkout", "-q", "-b", "other", self.base)
        self.write("x", "other"); git(self.w, "add", "x"); git(self.w, "commit", "-qm", "other"); self.other = git(self.w, "rev-parse", "HEAD")
        git(self.w, "push", "-q", "origin", "other")
        # a commit without tests/package.json (invalid harness), on its own branch
        git(self.w, "checkout", "-q", "--orphan", "notests"); git(self.w, "rm", "-rqf", ".")
        self.write("z", "z"); git(self.w, "add", "z"); git(self.w, "commit", "-qm", "no tests"); self.notests = git(self.w, "rev-parse", "HEAD")
        git(self.w, "push", "-q", "origin", "notests")
        # reviewer branch (requests are committed here) and a non-reviewer branch
        git(self.w, "checkout", "-q", "-b", "qa/reviewer/acc", self.base); git(self.w, "push", "-q", "origin", "qa/reviewer/acc")
        git(self.w, "checkout", "-q", "-b", "qa/negative/acc", self.base); git(self.w, "push", "-q", "origin", "qa/negative/acc")
        subprocess.run(["git", "clone", "-q", self.origin, self.clone], check=True, env=ENV)
        self.n = 0

    def write(self, rel, text):
        p = os.path.join(self.w, rel); os.makedirs(os.path.dirname(p) or self.w, exist_ok=True)
        with open(p, "w") as f: f.write(text)

    def commit_request(self, req, branch="qa/reviewer/acc"):
        git(self.w, "checkout", "-q", branch)
        self.k = getattr(self, "k", 0) + 1; req = dict(req, note="acceptance fixture %d" % self.k)   # every request commit is distinct
        os.makedirs(os.path.join(self.w, "qa", "requests"), exist_ok=True)
        with open(os.path.join(self.w, "qa", "requests", "acc-case.json"), "w") as f: json.dump(req, f)
        git(self.w, "add", "qa"); git(self.w, "commit", "-qm", "request %d" % self.n)
        sha = git(self.w, "rev-parse", "HEAD"); git(self.w, "push", "-q", "origin", branch)
        self.fetch(); return sha

    def fetch(self): git(self.clone, "fetch", "-q", "--prune", "origin")

    def resolve(self, resolver, rsha):
        self.n += 1
        d = os.path.join(self.root, "case-%02d" % self.n); os.mkdir(d)
        out, gh = os.path.join(d, "request.json"), os.path.join(d, "github_output")
        r = subprocess.run([sys.executable, "-I", "-S", resolver, "resolve", "--repo-dir", self.clone, "--request-sha", rsha,
                            "--request-id", "acc-case", "--out", out, "--github-output", gh],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=dict(ENV))
        j = json.load(open(out)) if os.path.exists(out) else None
        lines = open(gh).read().splitlines() if os.path.exists(gh) else []
        return r.returncode, j, lines, r.stdout

def accepted(case, res, *, sha, pr, baseline, harness, rsha, suites=("rules",)):
    rc, j, lines, out = res
    check(case, "exit 0", rc == 0, out)
    check(case, "normalised candidate", j is not None and j["candidate"] == {"sha": sha, "pr": pr, "baseline": baseline}, json.dumps(j and j.get("candidate")))
    check(case, "accepted request fields", j is not None and j.get("request_sha") == rsha and j.get("id") == "acc-case" and j.get("harness") == {"sha": harness, "reviewed": True}
          and j.get("suites") == list(suites), json.dumps(j)[:200] if j else "none")
    want = ["candidate=%s" % sha, "pr=%d" % pr, "baseline=%s" % (baseline or ""), "harness=%s" % harness, "request_sha=%s" % rsha,
            "request_id=acc-case", "suites=%s" % ",".join(suites)]
    check(case, "step outputs exactly the 7 expected lines, in order", lines == want, " | ".join(lines))

SAFE_LINE = re.compile(r"\Arefused=[A-Za-z0-9 _.:/()#,+=%*-]{1,120}\Z")

def refused(case, res, contains):
    rc, j, lines, out = res
    check(case, "exit 2", rc == 2, out)
    check(case, "no accepted request written", j is None)
    ref = [l for l in lines if l.startswith("refused=")]
    check(case, "exactly one sanitised refusal line, nothing else", len(ref) == 1 and len(lines) == 1 and SAFE_LINE.match(ref[0] or ""), " | ".join(lines))
    check(case, "reason: %s" % contains, bool(ref) and contains in ref[0], " | ".join(lines))

def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidate-dir", required=True)
    ap.add_argument("--expect-request-sha256", required=True)
    ap.add_argument("--expect-report-sha256", required=True)
    a = ap.parse_args()
    resolver = os.path.join(os.path.abspath(a.candidate_dir), ".github", "ci", "qa_request.py")
    reporter = os.path.join(os.path.abspath(a.candidate_dir), ".github", "ci", "qa_report.py")
    got = sha256(resolver)
    print("resolver sha256 %s" % got, flush=True)
    if got != a.expect_request_sha256: print("STOP: resolver sha256 differs from the expected candidate"); return 2
    if sha256(reporter) != a.expect_report_sha256: print("STOP: qa_report.py sha256 differs from the expected candidate"); return 2
    print("report sha256 %s" % sha256(reporter), flush=True)
    root = tempfile.mkdtemp(prefix="acc-pr40-")
    ENV["HOME"] = root                      # F-3: every subprocess (fixture git and the resolver) gets this HOME
    try:
        F = Fixture(root); H = F.base
        # 1 allowed baseline, current head
        rsha = F.commit_request(request(F.sec, baseline="security-hardening-v1", harness=H))
        accepted("C01 baseline current head", F.resolve(resolver, rsha), sha=F.sec, pr=0, baseline="security-hardening-v1", harness=H, rsha=rsha)
        # 2 ordinary PR, exact head
        rsha = F.commit_request(request(F.pr35, pr=35, harness=H))
        accepted("C02 PR exact head", F.resolve(resolver, rsha), sha=F.pr35, pr=35, baseline=None, harness=H, rsha=rsha)
        # 3 other baseline branch
        refused("C03 other baseline branch", F.resolve(resolver, F.commit_request(request(F.base, baseline="main", harness=H))), "candidate must be")
        # 4 both PR and baseline
        refused("C04 both pr and baseline", F.resolve(resolver, F.commit_request(request(F.sec, pr=35, baseline="security-hardening-v1", harness=H, both=True))), "candidate must be")
        # 5 explicit pr=0
        refused("C05 explicit pr 0", F.resolve(resolver, F.commit_request(request(F.sec, pr=0, harness=H))), "candidate must be")
        # 6 stale candidate, still reachable from the branch
        refused("C06 stale reachable candidate", F.resolve(resolver, F.commit_request(request(F.sec_old, baseline="security-hardening-v1", harness=H))),
                "not the current head of security-hardening-v1")
        # 7 request made at the current head, then the branch moves on
        rsha = F.commit_request(request(F.sec, baseline="security-hardening-v1", harness=H))
        accepted("C07a before the branch moves", F.resolve(resolver, rsha), sha=F.sec, pr=0, baseline="security-hardening-v1", harness=H, rsha=rsha)
        git(F.w, "checkout", "-q", "security-hardening-v1"); F.write("index.html", "<html>sec 3</html>"); git(F.w, "commit", "-qam", "sec3")
        git(F.w, "push", "-q", "origin", "security-hardening-v1"); F.fetch()
        refused("C07b after the branch moved", F.resolve(resolver, rsha), "not the current head of security-hardening-v1")
        # 8 branch missing on the remote (the candidate stays reachable through another branch)
        git(F.w, "push", "-q", "origin", "%s:refs/heads/keep-sec" % F.sec)
        rsha = F.commit_request(request(F.sec, baseline="security-hardening-v1", harness=H))
        git(F.w, "push", "-q", "origin", ":security-hardening-v1"); F.fetch()
        refused("C08 baseline branch missing", F.resolve(resolver, rsha), "baseline branch head not found")
        # 9 wrong PR head
        refused("C09 wrong PR head", F.resolve(resolver, F.commit_request(request(F.other, pr=35, harness=H))), "not the current head of PR #35")
        # 10 request outside a reviewer branch
        refused("C10 request outside qa/reviewer", F.resolve(resolver, F.commit_request(request(F.pr35, pr=35, harness=H), branch="qa/negative/acc")),
                "not on a qa/reviewer/** branch")
        # 11 invalid harness: no tests/package.json; and not adopted
        refused("C11a harness without tests/package.json", F.resolve(resolver, F.commit_request(request(F.pr35, pr=35, harness=F.notests))),
                "harness commit has no tests/package.json")
        refused("C11b harness not adopted", F.resolve(resolver, F.commit_request(request(F.pr35, pr=35, harness=H,
                extra=lambda r: r["harness"].update(reviewed=False)))), "harness must be")
        # 12 refusal output stays one sanitised, bounded line even for hostile text
        hostile = "x`\n::set-output name=pwn::@owner [l](http://e)" + "y" * 300
        res = F.resolve(resolver, F.commit_request(request(F.pr35, pr=35, harness=H, suites=(hostile,))))
        refused("C12 hostile suite name", res, "suite not allowed")
        line = (res[2] or [""])[0]
        # the value is written to the step-output FILE (never stdout); GitHub parses workflow commands only at the start of a
        # stdout line, so the bar here is: one line, no backtick/@/brackets/newline, bounded, and not starting with "::"
        check("C12 hostile suite name", "one bounded line without backtick, @, brackets, and no leading ::",
              not re.search(r"[`@\[\]\n\r]", line) and len(line) <= 128 and not line.split("=", 1)[-1].startswith("::"), line)
        check("C12 hostile suite name", "stdout refusal line keeps the hostile text on one line (repr)", res[3].count("\n") <= 1 and "\n::" not in res[3], res[3])
        # report labels and summary binding (candidate qa_report.py, imported by path)
        QP = load(reporter, "qa_report_candidate")
        steps = [{"suite": "rules", "exit": 0, "verdict": "PASS", "why": [], "passed": 5, "failed": 0, "fails": [], "missing": []}]
        def summary(req, pr): return {"request_id": req["id"], "request_sha": req["request_sha"], "candidate": req["candidate"]["sha"], "pr": pr,
                                      "harness": req["harness"]["sha"], "suites": ["rules"], "candidate_files": {"sha256": "c" * 64, "count": 3},
                                      "harness_files": {"sha256": "d" * 64, "count": 2}, "reviewer_files": {"sha256": "e" * 64, "count": 1},
                                      "env_clean": True, "steps": steps}
        base_req = {"id": "acc-case", "request_sha": "b" * 40, "candidate": {"sha": "a" * 40, "pr": 0, "baseline": "security-hardening-v1"},
                    "harness": {"sha": "9" * 40, "reviewed": True}, "suites": ["rules"], "manifest": {"rules": {"min_pass": 1, "require": []}}}
        pr_req = json.loads(json.dumps(base_req)); pr_req["candidate"] = {"sha": "a" * 40, "pr": 35, "baseline": None}
        cls, st = QP.judge(summary(base_req, 0), base_req); t = QP.report(cls, base_req, st)
        check("R1 baseline report", "PASS judged", cls == "pass")
        check("R1 baseline report", "labelled BASELINE, no PR number", "RE: QA request acc-case (BASELINE)" in t and
              "BASELINE: current head of `security-hardening-v1`, not a pull request" in t and "PR #" not in t)
        cls, st = QP.judge(summary(pr_req, 35), pr_req); t = QP.report(cls, pr_req, st)
        check("R2 PR report", "PASS judged", cls == "pass")
        check("R2 PR report", "labelled with the PR, no BASELINE", "(PR #35)" in t and "BASELINE" not in t)
        for name, s_pr, req in (("R3 PR summary against a baseline request", 35, base_req), ("R4 baseline summary against a PR request", 0, pr_req)):
            try: QP.judge(summary(req, s_pr), req); check(name, "rejected", False, "accepted")
            except QP.Reject: check(name, "rejected", True)
    finally:
        shutil.rmtree(root, ignore_errors=True)
    print("TOTAL %d/%d PASS" % (sum(RESULTS), len(RESULTS)), flush=True)
    return 0 if all(RESULTS) else 1

if __name__ == "__main__":
    sys.exit(main())
