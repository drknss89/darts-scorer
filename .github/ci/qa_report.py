#!/usr/bin/env python3
"""QA runner (Option B, design patch; NOT ACTIVE). .github/ci/qa_report.py on main. Trusted, standard library only.
Never executes, imports or evaluates anything from the evidence: it parses JSON with bounded sizes and a strict schema.

  qa_report.py build  --bundle FILE --request FILE --out-dir DIR --github-output FILE
      Runner user, after the sandbox is cleaned up. FILE --request is the TRUSTED copy written by qa_request.py
      outside the sandbox (the sandbox's own copy is never used for the verdict). Re-judges every suite against the
      trusted manifest: PASS only if every requested suite, in order, has exit 0, no reasons, no failures, no missing
      required names and at least min_pass passing tests. Writes evidence (qa-summary.json, request.json,
      report.md, files.sha256) and outputs class=pass|fail|diagnostic and report_b64 (the fixed-template report).
  qa_report.py status --request-id ID --request-sha SHA --result R --github-output FILE
      For a tests job that ended without evidence (cancelled, timed out, refused): class=incomplete, a report that
      can never read as a pass.
  qa_report.py post   --report-b64 B64 --issue N --repo OWNER/NAME   (token from env GITHUB_TOKEN; --dry-run prints)
      Report job (issues: write only, trusted code only): decodes, re-validates size and characters, posts one comment.
Exit 0 ok; 1 evidence rejected (published as diagnostic); 2 cannot verify.
"""
import argparse, base64, binascii, hashlib, json, os, re, sys, urllib.request

MAX_BUNDLE, MAX_SUMMARY, MAX_REPORT = 2 * 1024 * 1024, 512 * 1024, 60 * 1024
SHA = re.compile(r"\A[0-9a-f]{40}\Z"); RID = re.compile(r"\A[a-z0-9][a-z0-9-]{2,39}\Z")
SAFE = re.compile(r"\A[A-Za-z0-9 _.:/()#,+=-]{0,120}\Z")      # same allowlist as emulator_runner.safe_name (no @ ` < > [ ])
WHY = re.compile(r"\A[A-Za-z0-9 _.:/()#,+=`%-]{1,80}\Z")
REPORT_OK = re.compile(r"\A[\x09\x0a\x20-\x7e]*\Z")             # printable ASCII + tab/newline only
RESULTS = {"success", "failure", "cancelled", "skipped"}
SKEYS = {"suite", "exit", "verdict", "why", "passed", "failed", "fails", "missing"}
TKEYS = {"request_id", "request_sha", "candidate", "pr", "harness", "suites", "candidate_files", "harness_files", "reviewer_files", "env_clean", "steps"}

class Reject(Exception): pass

def _digest(d):
    if not (isinstance(d, dict) and set(d) == {"sha256", "count"} and isinstance(d["sha256"], str) and re.fullmatch(r"[0-9a-f]{64}", d["sha256"])
            and type(d["count"]) is int and 0 < d["count"] <= 100000): raise Reject("bad file digest")

def judge(summary, req):
    """-> (class, steps) where class is 'pass' or 'fail'. Raises Reject on anything malformed or inconsistent."""
    if not isinstance(summary, dict) or set(summary) != TKEYS: raise Reject("bad summary keys")
    for k, v in (("request_id", req["id"]), ("request_sha", req["request_sha"]), ("candidate", req["candidate"]["sha"]), ("pr", req["candidate"]["pr"]), ("harness", req["harness"]["sha"])):
        if summary[k] != v: raise Reject("summary %s does not match the trusted request" % k)
    if summary["suites"] != req["suites"]: raise Reject("summary suites differ from the trusted request")
    _digest(summary["candidate_files"]); _digest(summary["harness_files"]); _digest(summary["reviewer_files"])
    if summary["env_clean"] is not True: raise Reject("environment not clean")
    steps = summary["steps"]
    if not isinstance(steps, list) or len(steps) > len(req["suites"]): raise Reject("bad steps")
    ok = len(steps) == len(req["suites"])
    for i, s in enumerate(steps):
        if not isinstance(s, dict) or set(s) != SKEYS: raise Reject("bad step keys")
        if s["suite"] != req["suites"][i]: raise Reject("step order differs from the request")
        if not (type(s["exit"]) is int and -255 <= s["exit"] <= 255 and s["verdict"] in ("PASS", "FAIL")): raise Reject("bad exit/verdict")
        for k in ("passed", "failed"):
            if not (type(s[k]) is int and 0 <= s[k] <= 10**6): raise Reject("bad count")
        for k, lim, rx in (("why", 10, WHY), ("fails", 20, SAFE), ("missing", 50, SAFE)):
            if not (isinstance(s[k], list) and len(s[k]) <= lim and all(isinstance(x, str) and rx.match(x) for x in s[k])): raise Reject("bad %s" % k)
        man = req["manifest"][s["suite"]]
        # re-judged here from the trusted manifest: the sandbox's own verdict can only make a step WORSE, never better
        good = (s["verdict"] == "PASS" and s["exit"] == 0 and not s["why"] and s["failed"] == 0 and not s["fails"] and not s["missing"]
                and s["passed"] >= man["min_pass"])
        if s["verdict"] == "PASS" and not good: raise Reject("step %s claims PASS without the evidence for it" % s["suite"])
        ok = ok and good
    return ("pass" if ok else "fail"), steps

def report(cls, req, steps=None, result=None, why=None):
    """Fixed template, printable ASCII only. Names are allowlisted text inside code spans (no mentions, no links)."""
    if cls == "pass" and (steps is None or [s["suite"] for s in steps] != req["suites"] or any(s["verdict"] != "PASS" for s in steps)):
        raise Reject("a PASS report needs every requested suite, in order, passing")
    head = {"pass": "PASS", "fail": "FAIL", "diagnostic": "DIAGNOSTIC (evidence rejected; not a pass)",
            "incomplete": "INCOMPLETE (no evidence; not a pass)"}[cls]
    L = ["```", "FROM: QA runner (workflow on main)", "TO: ChatGPT | Claude | Owner",
         "RE: QA request %s" % req["id"], "STATUS: %s" % head, "```",
         "- Request commit: `%s`" % req["request_sha"]]
    if req.get("candidate"):
        L.append("- Candidate: `%s` (PR #%d), app files only" % (req["candidate"]["sha"], req["candidate"]["pr"]))
    if req.get("harness"):
        L.append("- Harness adopted by the reviewer: `%s` (tests/)" % req["harness"]["sha"])
    if result: L.append("- Tests job result: `%s`" % result)
    if why: L.append("- Reason: `%s`" % why.replace("`", "'"))
    if steps is not None:
        L += ["", "| Suite | Verdict | Passed | Failed | Exit |", "|---|---|---|---|---|"]
        for s in steps:
            L.append("| `%s` | %s | %d | %d | %d |" % (s["suite"], s["verdict"], s["passed"], s["failed"], s["exit"]))
        missing_suites = req["suites"][len(steps):]
        for m in missing_suites: L.append("| `%s` | NOT RUN | 0 | 0 | - |" % m)
        for s in steps:
            for x in s["why"]: L.append("- `%s`: `%s`" % (s["suite"], x.replace("`", "'")))
            for x in s["fails"]: L.append("- `%s` failed: `%s`" % (s["suite"], x))
            for x in s["missing"]: L.append("- `%s` missing required: `%s`" % (s["suite"], x))
    L += ["", "Scope: no candidate-authored script ran; the candidate's app ran only inside the browser. A browser exploit, or an app "
              "written to deceive its tests, is outside what a test run can rule out (code review covers that)."]
    L += ["", "A green workflow alone is not approval: the reviewer checks this report against the evidence artifact."]
    text = "\n".join(L) + "\n"
    if len(text) > MAX_REPORT: text = text[:MAX_REPORT - 40] + "\n(report truncated)\n"
    if not REPORT_OK.match(text): raise Reject("report not printable ASCII")
    return text

def out(gh, **kv):
    with open(gh, "a") as f:
        for k, v in kv.items(): f.write("%s=%s\n" % (k, v))

def cmd_build(a):
    with open(a.request) as f: req = json.load(f)
    os.makedirs(a.out_dir, exist_ok=True)
    cls, steps, why = "diagnostic", None, None
    try:
        if os.path.getsize(a.bundle) > MAX_BUNDLE: raise Reject("bundle too large")
        with open(a.bundle) as f: b = json.load(f)
        if not (isinstance(b, dict) and b.get("kind") == "qa" and isinstance(b.get("files"), dict)): raise Reject("bad bundle")
        raw = b["files"].get("logs/qa-summary.json")
        if raw is None: raise Reject("qa-summary.json missing (%s)" % (b.get("rejected") or {}).get("logs/qa-summary.json", "absent"))
        try: data = base64.b64decode(raw, validate=True)
        except (binascii.Error, ValueError): raise Reject("bad encoding")
        if len(data) > MAX_SUMMARY: raise Reject("summary too large")
        summary = json.loads(data.decode("utf-8"))
        cls, steps = judge(summary, req)
        with open(os.path.join(a.out_dir, "qa-summary.json"), "wb") as f: f.write(data)
    except (Reject, ValueError, UnicodeDecodeError) as e:
        why = str(e)[:80] if WHY.match(str(e)[:80] or "x") else "evidence rejected"
    with open(os.path.join(a.out_dir, "request.json"), "w") as f: json.dump(req, f, sort_keys=True, indent=1)
    text = report(cls, req, steps, why=why)
    with open(os.path.join(a.out_dir, "report.md"), "w") as f: f.write(text)
    with open(os.path.join(a.out_dir, "files.sha256"), "w") as f:
        for n in sorted(os.listdir(a.out_dir)):
            if n != "files.sha256":
                with open(os.path.join(a.out_dir, n), "rb") as g: f.write("%s  %s\n" % (hashlib.sha256(g.read()).hexdigest(), n))
    out(a.github_output, **{"class": cls, "report_b64": base64.b64encode(text.encode()).decode()})
    print("QA evidence class: %s" % cls)
    return 0          # the class (pass/fail/diagnostic) is the result; a rejected bundle is reported, never a pass

def cmd_status(a):
    ok = RID.match(a.request_id or "") and SHA.match(a.request_sha or "") and a.result in RESULTS
    # malformed dispatch inputs are not echoed: the report says so instead (still INCOMPLETE, never a pass)
    req = {"id": a.request_id if ok else "invalid-input", "request_sha": a.request_sha if ok else "0" * 40, "suites": []}
    if not ok: a.result = "failure"
    text = report("incomplete", req, result=a.result)
    out(a.github_output, **{"class": "incomplete", "report_b64": base64.b64encode(text.encode()).decode()})
    return 0

def cmd_post(a):
    try: text = base64.b64decode(a.report_b64 or "", validate=True).decode("ascii")
    except (binascii.Error, ValueError, UnicodeDecodeError): print("report rejected: encoding"); return 2
    if not text or len(text) > MAX_REPORT or not REPORT_OK.match(text) or not text.startswith("```\nFROM: QA runner"): print("report rejected"); return 2
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,39}/[A-Za-z0-9_.-]{1,100}", a.repo) or not (1 <= a.issue <= 10**6): return 2
    if a.dry_run: sys.stdout.write(text); return 0
    tok = os.environ.get("GITHUB_TOKEN", "")
    if not tok: print("no token"); return 2
    rq = urllib.request.Request("https://api.github.com/repos/%s/issues/%d/comments" % (a.repo, a.issue), method="POST",
                                data=json.dumps({"body": text}).encode(), headers={"Authorization": "Bearer " + tok,
                                "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"})
    with urllib.request.urlopen(rq, timeout=30) as r:
        if r.status != 201: print("post failed %d" % r.status); return 2
    print("report posted"); return 0

def main(argv=None):
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    b = sp.add_parser("build"); [b.add_argument(k, required=True) for k in ("--bundle", "--request", "--out-dir", "--github-output")]
    s = sp.add_parser("status"); [s.add_argument(k, required=True) for k in ("--request-id", "--request-sha", "--result", "--github-output")]
    p = sp.add_parser("post"); p.add_argument("--report-b64", required=True); p.add_argument("--issue", type=int, required=True)
    p.add_argument("--repo", required=True); p.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    try: return {"build": cmd_build, "status": cmd_status, "post": cmd_post}[a.cmd](a)
    except Exception as e:
        print("qa_report: cannot verify (%s)" % e.__class__.__name__); return 2

if __name__ == "__main__":
    sys.exit(main())
