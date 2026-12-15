#!/usr/bin/env python3
"""QA runner (Option B, design patch; NOT ACTIVE). .github/ci/qa_report.py on main. Trusted, standard library only.
Never executes, imports or evaluates anything from the evidence: it parses JSON with bounded sizes and a strict schema.

  qa_report.py build  --bundle FILE --trusted FILE --request FILE --out-dir DIR --github-output FILE
      Runner user, after the sandbox is cleaned up. FILE --request is the TRUSTED copy written by qa_request.py
      outside the sandbox (the sandbox's own copy is never used for the verdict). QA rev 3 (finding 1): the verdict
      comes from FILE --trusted, the runner's record lines (QAREC head/step/end, one random nonce) extracted by root
      from the runner's own stdout file, which no test process can open; the sandbox-written qa-summary.json in the
      bundle must agree with that record exactly, or the run is a FAIL. Re-judges every suite against the trusted
      manifest: PASS only if every requested suite, in order, has exit 0, no reasons, no failures, no missing
      required names and at least min_pass passing tests, and the record ends with its `end` line. Writes evidence
      (qa-summary.json, qa-record.txt, request.json, report.md, files.sha256) and outputs class=pass|fail|diagnostic
      and report_b64 (the fixed-template report).
  qa_report.py status --request-id ID --request-sha SHA --result R --github-output FILE
      For a tests job that ended without evidence (cancelled, timed out, refused): class=incomplete, a report that
      can never read as a pass.
  qa_report.py post   --report-b64 B64 --issue N --repo OWNER/NAME --tests-result R --run-id N --run-attempt N
                      --workflow-sha SHA --artifact-digest D --request-id ID --request-sha SHA   (token: env GITHUB_TOKEN)
      Report job (issues: write only, trusted code only): decodes, re-validates size and characters. QA rev 3
      (finding 2): a PASS is posted only when the tests job result is `success` and the evidence artifact's sha256
      digest is known; otherwise it is replaced by an INCOMPLETE report (PASS withheld). Every report gets a trailer
      with the run id + attempt, the trusted workflow commit and the artifact digest. Posts one comment.
Exit 0 ok; 1 evidence rejected (published as diagnostic); 2 cannot verify.
"""
import argparse, base64, binascii, hashlib, json, os, re, sys, urllib.request

MAX_BUNDLE, MAX_SUMMARY, MAX_REPORT, MAX_RECORD = 2 * 1024 * 1024, 512 * 1024, 60 * 1024, 2 * 1024 * 1024
SHA = re.compile(r"\A[0-9a-f]{40}\Z"); RID = re.compile(r"\A[a-z0-9][a-z0-9-]{2,39}\Z")
SAFE = re.compile(r"\A[A-Za-z0-9 _.:/()#,+=-]{0,120}\Z")      # same allowlist as emulator_runner.safe_name (no @ ` < > [ ])
WHY = re.compile(r"\A[A-Za-z0-9 _.:/()#,+=`%-]{1,80}\Z")
REPORT_OK = re.compile(r"\A[\x09\x0a\x20-\x7e]*\Z")             # printable ASCII + tab/newline only
RESULTS = {"success", "failure", "cancelled", "skipped"}
SKEYS = {"suite", "exit", "verdict", "why", "passed", "failed", "fails", "missing"}
TKEYS = {"request_id", "request_sha", "candidate", "pr", "harness", "suites", "candidate_files", "harness_files", "reviewer_files", "env_clean", "sdk", "steps"}
# r3: offline SDK facts in the head (checked) and diagnostic counters at the end (shown, never part of the verdict)
SDK_KEYS = {"pins", "axe_sha256", "python", "venv_python", "key_files_removed", "chrome_sha256", "previous_rules"}
SDK_PATH = re.compile(r"\A/firebasejs/\d{1,3}\.\d{1,3}\.\d{1,3}/firebase-(app|database|auth)-compat\.js\Z")
SDK_REASONS = ("served", "method", "target", "host", "framing", "oversize", "timeout", "tls_failed", "malformed", "over_capacity")
PYVER = re.compile(r"\A3\.\d{1,2}\.\d{1,3}\Z"); PYBIN = re.compile(r"\Apython3(\.\d{1,2})?\Z")
SWITCH = re.compile(r"\A(?:[a-z0-9][a-z0-9-]{0,80}|\(unusual\))\Z")

def check_sdk(d):
    if not (isinstance(d, dict) and set(d) == SDK_KEYS and isinstance(d["pins"], dict) and len(d["pins"]) == 3
            and all(isinstance(k, str) and SDK_PATH.match(k) and isinstance(v, str) and re.fullmatch(r"[0-9a-f]{64}", v) for k, v in d["pins"].items())
            and isinstance(d["axe_sha256"], str) and re.fullmatch(r"[0-9a-f]{64}", d["axe_sha256"])
            and isinstance(d["python"], str) and PYVER.match(d["python"]) and isinstance(d["venv_python"], str) and PYBIN.match(d["venv_python"])
            and d["key_files_removed"] is True and isinstance(d["chrome_sha256"], str) and re.fullmatch(r"[0-9a-f]{64}", d["chrome_sha256"])
            and isinstance(d["previous_rules"], list) and len(set(d["previous_rules"])) == len(d["previous_rules"])
            and all(x in ("production.observed.json", "staging.observed.json") for x in d["previous_rules"])):
        raise Reject("bad SDK facts")

def check_sdk_end(d):
    if not (isinstance(d, dict) and set(d) == {"counts", "workers_alive", "launcher"} and type(d["workers_alive"]) is int and 0 <= d["workers_alive"] <= 64
            and isinstance(d["counts"], dict) and set(d["counts"]) == set(SDK_REASONS)
            and all(type(v) is int and 0 <= v <= 10**9 for v in d["counts"].values())):
        raise Reject("bad SDK counters")
    l = d["launcher"]
    if not (isinstance(l, dict) and set(l) == {"calls", "refused", "switches"} and type(l["calls"]) is int and type(l["refused"]) is int
            and 0 <= l["refused"] <= l["calls"] <= 1000 and isinstance(l["switches"], list) and len(l["switches"]) <= 200
            and all(isinstance(x, str) and SWITCH.match(x) for x in l["switches"])):
        raise Reject("bad launcher record")

class Reject(Exception): pass

REC_LINE = re.compile(r"\AQAREC (head|step|end) ([A-Za-z0-9+/]{1,700000}={0,2})\Z")
NONCE = re.compile(r"\A[0-9a-f]{32}\Z")

def read_record(path, req):
    """The runner's record (finding 1) -> a summary in the qa-summary.json shape. Raises Reject when malformed: exactly one
    head (first), steps numbered 0.. in order, at most one end (last), one nonce throughout. Steps may be fewer than the
    request when the run stopped early (then the verdict is FAIL, never PASS); `end` must then be absent."""
    if os.path.getsize(path) > MAX_RECORD: raise Reject("runner record too large")
    with open(path, encoding="ascii") as f: lines = [l.rstrip("\n") for l in f]
    if not lines: raise Reject("runner record missing")
    head, steps, end, nonce = None, [], None, None
    for n, line in enumerate(lines):
        m = REC_LINE.match(line)
        if not m: raise Reject("bad runner record line")
        try: body = json.loads(base64.b64decode(m.group(2), validate=True).decode("utf-8"))
        except (binascii.Error, ValueError, UnicodeDecodeError): raise Reject("bad runner record encoding")
        if not isinstance(body, dict): raise Reject("bad runner record line")
        nn = body.pop("nonce", None)
        if not (isinstance(nn, str) and NONCE.match(nn)): raise Reject("runner record without nonce")
        if nonce is None: nonce = nn
        elif nn != nonce: raise Reject("runner record nonce differs")
        kind = m.group(1)
        if end is not None: raise Reject("runner record continues after end")
        if kind == "head":
            if n != 0: raise Reject("runner record head not first")
            head = body
        elif head is None: raise Reject("runner record without head")
        elif kind == "step":
            if set(body) != {"i", "step", "text_sha256", "bytes"} or body["i"] != len(steps): raise Reject("runner record steps out of order")
            if not (isinstance(body["text_sha256"], str) and re.fullmatch(r"[0-9a-f]{64}", body["text_sha256"]) and type(body["bytes"]) is int):
                raise Reject("bad runner record step")
            steps.append(body["step"])
        else:
            if set(body) != {"n", "sdk"} or body["n"] != len(steps): raise Reject("runner record end does not match its steps")
            check_sdk_end(body["sdk"])
            end = body
    summary = dict(head, steps=steps)
    return summary, end

def _digest(d):
    if not (isinstance(d, dict) and set(d) == {"sha256", "count"} and isinstance(d["sha256"], str) and re.fullmatch(r"[0-9a-f]{64}", d["sha256"])
            and type(d["count"]) is int and 0 < d["count"] <= 100000): raise Reject("bad file digest")

def judge(summary, req, complete=True):
    """-> (class, steps) where class is 'pass' or 'fail'. Raises Reject on anything malformed or inconsistent.
    complete=False (the runner record has no `end` line) can never be a pass."""
    if not isinstance(summary, dict) or set(summary) != TKEYS: raise Reject("bad summary keys")
    for k, v in (("request_id", req["id"]), ("request_sha", req["request_sha"]), ("candidate", req["candidate"]["sha"]), ("pr", req["candidate"]["pr"]), ("harness", req["harness"]["sha"])):
        if summary[k] != v: raise Reject("summary %s does not match the trusted request" % k)
    if summary["suites"] != req["suites"]: raise Reject("summary suites differ from the trusted request")
    _digest(summary["candidate_files"]); _digest(summary["harness_files"]); _digest(summary["reviewer_files"])
    if summary["env_clean"] is not True: raise Reject("environment not clean")
    check_sdk(summary["sdk"])
    steps = summary["steps"]
    if not isinstance(steps, list) or len(steps) > len(req["suites"]): raise Reject("bad steps")
    ok = complete and len(steps) == len(req["suites"])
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

def report(cls, req, steps=None, result=None, why=None, extra=None):
    """Fixed template, printable ASCII only. Names are allowlisted text inside code spans (no mentions, no links)."""
    if cls == "pass" and (steps is None or [s["suite"] for s in steps] != req["suites"] or any(s["verdict"] != "PASS" for s in steps)):
        raise Reject("a PASS report needs every requested suite, in order, passing")
    head = {"pass": "PASS", "fail": "FAIL", "diagnostic": "DIAGNOSTIC (evidence rejected; not a pass)",
            "incomplete": "INCOMPLETE (no evidence; not a pass)"}[cls]
    L = ["```", "FROM: QA runner (workflow on main)", "TO: ChatGPT | Claude | Owner",
         "RE: QA request %s%s" % (req["id"], " (BASELINE)" if (req.get("candidate") or {}).get("baseline") else ""), "STATUS: %s" % head, "```",
         "- Request commit: `%s`" % req["request_sha"]]
    if req.get("candidate"):
        if req["candidate"].get("baseline"):    # a baseline run: never to be read as a result for any PR
            L.append("- Candidate: `%s` (BASELINE: current head of `%s`, not a pull request), app files only" % (req["candidate"]["sha"], req["candidate"]["baseline"]))
        else:
            L.append("- Candidate: `%s` (PR #%d), app files only" % (req["candidate"]["sha"], req["candidate"]["pr"]))
    if req.get("harness"):
        L.append("- Harness adopted by the reviewer: `%s` (tests/)" % req["harness"]["sha"])
    if result: L.append("- Tests job result: `%s`" % result)
    if why: L.append("- Reason: `%s`" % why.replace("`", "'"))
    if extra and re.fullmatch(r"[A-Za-z0-9 _.:/()#,+=%*-]{1,300}", extra): L.append("- %s" % extra)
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
    if cls == "incomplete":
        L += ["", "Scope: no evidence was produced for this request, so this report makes no claim about the candidate, the harness "
                  "or the reviewer suites. Check the run log for how far it got."]
    else:
        L += ["", "Scope: no candidate-authored script ran. The candidate's app files were available only for browser execution; this report "
                  "does not show that the app ran in a browser unless a requested suite demonstrates it. The verdict is the runner's own "
                  "record (non-dumpable process, root-only output file); it trusts the harness and reviewer suites named above as reviewed, "
                  "not hostile code in them. A browser exploit, or an app written to deceive its tests, is outside what a test run can rule "
                  "out (code review covers that)."]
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
    cls, steps, why, end = "diagnostic", None, None, None
    try:
        record, end = read_record(a.trusted, req)                # the verdict's only source
        complete = end is not None
        with open(a.trusted, "rb") as f: raw_rec = f.read()
        with open(os.path.join(a.out_dir, "qa-record.txt"), "wb") as f: f.write(raw_rec)
        cls, steps = judge(record, req, complete)
        if not complete and why is None: why = "runner record has no end line (run stopped)"
        sandbox = None
        try:
            if os.path.getsize(a.bundle) > MAX_BUNDLE: raise Reject("bundle too large")
            with open(a.bundle) as f: b = json.load(f)
            if not (isinstance(b, dict) and b.get("kind") == "qa" and isinstance(b.get("files"), dict)): raise Reject("bad bundle")
            raw = b["files"].get("logs/qa-summary.json")
            if raw is None: raise Reject("qa-summary.json missing")
            data = base64.b64decode(raw, validate=True)
            if len(data) > MAX_SUMMARY: raise Reject("summary too large")
            sandbox = json.loads(data.decode("utf-8"))
            with open(os.path.join(a.out_dir, "qa-summary.json"), "wb") as f: f.write(data)
        except (Reject, OSError, ValueError, UnicodeDecodeError, binascii.Error) as e:
            sandbox, why = None, "sandbox summary unusable: " + (str(e)[:50] if isinstance(e, Reject) else e.__class__.__name__)
        if sandbox != record:
            cls = "fail"; why = why or "sandbox summary disagrees with the runner record"
    except (Reject, ValueError, UnicodeDecodeError, OSError) as e:
        cls, steps = "diagnostic", None
        why = str(e)[:80] if isinstance(e, Reject) else "evidence rejected"
    if why and not WHY.match(why[:80]): why = "evidence rejected"
    with open(os.path.join(a.out_dir, "request.json"), "w") as f: json.dump(req, f, sort_keys=True, indent=1)
    sdk_line = None
    try:
        if cls != "diagnostic" and end is not None:
            c, l = end["sdk"]["counts"], end["sdk"]["launcher"]
            sdk_line = ("Offline SDK (diagnostic only): served %d, refused %d (%s); browser launches %d, refused %d "
                        "(launcher lines are untrusted)" % (
                c["served"], sum(v for k, v in c.items() if k != "served"),
                ", ".join("%s %d" % (k, v) for k, v in c.items() if k != "served" and v) or "none", l["calls"], l["refused"]))
    except (NameError, KeyError, TypeError): sdk_line = None
    text = report(cls, req, steps, why=why[:80] if why else None, extra=sdk_line)
    with open(os.path.join(a.out_dir, "report.md"), "w") as f: f.write(text)
    with open(os.path.join(a.out_dir, "files.sha256"), "w") as f:
        for n in sorted(os.listdir(a.out_dir)):
            if n != "files.sha256":
                with open(os.path.join(a.out_dir, n), "rb") as g: f.write("%s  %s\n" % (hashlib.sha256(g.read()).hexdigest(), n))
    out(a.github_output, **{"class": cls, "report_b64": base64.b64encode(text.encode()).decode()})
    print("QA evidence class: %s" % cls)
    return 0          # the class (pass/fail/diagnostic) is the result; a rejected bundle is reported, never a pass

REFUSAL = re.compile(r"\A[A-Za-z0-9 _.:/()#,+=%*-]{1,120}\Z")

def cmd_status(a):
    ok = RID.match(a.request_id or "") and SHA.match(a.request_sha or "") and a.result in RESULTS
    # malformed dispatch inputs are not echoed: the report says so instead (still INCOMPLETE, never a pass)
    req = {"id": a.request_id if ok else "invalid-input", "request_sha": a.request_sha if ok else "0" * 40, "suites": []}
    if not ok: a.result = "failure"
    # rev 2 follow-up: name the trusted resolver's refusal reason (validated again here; otherwise omitted)
    why = ("request refused: " + a.refused) if (a.refused and REFUSAL.match(a.refused)) else None
    text = report("incomplete", req, result=a.result, why=why)
    out(a.github_output, **{"class": "incomplete", "report_b64": base64.b64encode(text.encode()).decode()})
    return 0

DIGEST = re.compile(r"\A(?:sha256:)?([0-9a-f]{64})\Z"); NUM = re.compile(r"\A[1-9][0-9]{0,19}\Z")

def trailer(a):
    """Run identity (finding 2). Each value is shown only when it matches its strict pattern, else `unknown`."""
    d = DIGEST.match(a.artifact_digest or "")
    rid = a.run_id if NUM.match(a.run_id or "") else "unknown"; att = a.run_attempt if NUM.match(a.run_attempt or "") else "unknown"
    ws = a.workflow_sha if SHA.match(a.workflow_sha or "") else "unknown"
    return ("\n- Run: `%s` attempt `%s`; workflow commit `%s`; tests job `%s`; evidence artifact sha256 `%s`\n"
            % (rid, att, ws, a.tests_result if a.tests_result in RESULTS else "unknown", d.group(1) if d else "unknown")), bool(d)

def cmd_post(a):
    try: text = base64.b64decode(a.report_b64 or "", validate=True).decode("ascii")
    except (binascii.Error, ValueError, UnicodeDecodeError): text = ""
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,39}/[A-Za-z0-9_.-]{1,100}", a.repo) or not (1 <= a.issue <= 10**6): return 2
    tail, have_digest = trailer(a)
    valid = bool(text) and len(text) <= MAX_REPORT and REPORT_OK.match(text) and text.startswith("```\nFROM: QA runner")
    is_pass = valid and "\nSTATUS: PASS\n" in text
    if not valid or (is_pass and (a.tests_result != "success" or not have_digest)):
        ok = RID.match(a.request_id or "") and SHA.match(a.request_sha or "")
        req = {"id": a.request_id if ok else "invalid-input", "request_sha": a.request_sha if ok else "0" * 40, "suites": []}
        why = ("PASS withheld: tests job %s, artifact digest %s" % (a.tests_result if a.tests_result in RESULTS else "unknown",
               "known" if have_digest else "unknown")) if valid else "report rejected"
        text = report("incomplete", req, result=a.tests_result if a.tests_result in RESULTS else None, why=why)
    text = text + tail
    if len(text) > MAX_REPORT + 400 or not REPORT_OK.match(text): print("report rejected"); return 2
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
    b = sp.add_parser("build"); [b.add_argument(k, required=True) for k in ("--bundle", "--trusted", "--request", "--out-dir", "--github-output")]
    s = sp.add_parser("status"); [s.add_argument(k, required=True) for k in ("--request-id", "--request-sha", "--result", "--github-output")]
    s.add_argument("--refused", default="")
    p = sp.add_parser("post"); p.add_argument("--report-b64", required=True); p.add_argument("--issue", type=int, required=True)
    p.add_argument("--repo", required=True); p.add_argument("--dry-run", action="store_true")
    for k in ("--tests-result", "--run-id", "--run-attempt", "--workflow-sha", "--artifact-digest", "--request-id", "--request-sha"):
        p.add_argument(k, default="")
    a = ap.parse_args(argv)
    try: return {"build": cmd_build, "status": cmd_status, "post": cmd_post}[a.cmd](a)
    except Exception as e:
        print("qa_report: cannot verify (%s)" % e.__class__.__name__); return 2

if __name__ == "__main__":
    sys.exit(main())
