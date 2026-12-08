#!/usr/bin/env python3
"""Proposed location: .github/ci/evidence_publish.py (revision 24, item 5). Runs as the RUNNER user (unprivileged)
on the bundle produced by evidence_collect.py (copied out of the root-only file by `sudo cat`).

  evidence_publish.py tests|prepare <bundle.json> <out-dir> --run-status <file> --class-out <file>

Publishes ONLY validated evidence. Every file must pass a strict, type-specific schema; anything unexpected,
malformed or sensitive is REJECTED (never redacted and published): lockfiles must pass lockfile_review.py and an
entry-key allowlist and contain no credential-like value, e-mail address or web API key; requirements.txt must be
exactly the reviewed line format; summaries use a fixed vocabulary and integers only. Nothing is echoed from the
files themselves: the public log shows file names, sizes, sha256 values and counts.
Exit 0 published; 1 rejected content (evidence of a problem); 2 cannot verify.
"""
import base64, binascii, hashlib, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "inspect"))
import lockfile_review as LR
import emulator_runner as ER   # trusted runner: the suite order and expected positive counts come from it (revision 29)

MAX_BUNDLE = 40 * 1024 * 1024
HARD = [re.compile(r"gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,}"), re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
        re.compile(r"eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"), re.compile(r"ya29\.[A-Za-z0-9_-]{20,}"),
        re.compile(r"npm_[A-Za-z0-9]{30,}"), re.compile(r"AKIA[0-9A-Z]{16}")]
SOFT = [re.compile(r"AIza[0-9A-Za-z_-]{35}"), re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")]
CTRL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")
STEPS = re.compile(r"\A(r0-rules|r0-(compat|phase2|phase3|phase4|phase4b|phase5|phase6|audits)|p3-(final|transitional))\Z")
WHY = re.compile(r"\A(no positive audit summary \(informational\)|stopped at a failed test|exit -?\d{1,3}|a test is `not ok`|no positive `# pass` summary|`# fail` summary missing or non-zero|"
                 r"(cancelled|todo) \d{1,6}|\d{1,3} TOTAL line\(s\), expected \d{1,2}|TOTAL \d{1,6}/\d{1,6}|a FAIL line|failure text)\Z")
SAFE_NAME = re.compile(r"\A[A-Za-z0-9 _.:/()#,+=-]{0,120}\Z")
ENTRY_KEYS = {"version", "resolved", "integrity", "dev", "optional", "devOptional", "peer", "license", "engines", "bin", "cpu", "os", "libc",
              "funding", "hasInstallScript", "inBundle", "dependencies", "optionalDependencies", "peerDependencies", "peerDependenciesMeta",
              "bundleDependencies", "hasShrinkwrap", "name", "deprecated"}

class Reject(Exception): pass

def sensitive(text, soft=True):
    if CTRL.search(text): return "control characters"
    if any(r.search(text) for r in HARD): return "credential-like value"
    if soft and any(r.search(text) for r in SOFT): return "e-mail address or API key"
    return None

# Revision 29: the summary must be consistent with what the TRUSTED runner (emulator_runner.py) can produce.
ORDER = ["r0-rules"] + ["r0-" + n for n, _ in ER.SUITES] + ["p3-final", "p3-transitional"]   # exact run order
NODE_STEPS = {"r0-rules", "p3-final", "p3-transitional"}                                    # node --test: "# pass N", "# fail 0"
TOTALS_STEPS = {"r0-" + n: e for n, e in ER.SUITES if e is not None}                        # client suites: N "TOTAL a/a PASS"
AUDIT_STEP = "r0-audits"
FAILURE_REASONS = {"failure text", "a FAIL line", "stopped at a failed test"}

def positive_counts(step, c):
    """True if the counts are exactly what a passing step of this kind produces."""
    if step in NODE_STEPS:
        return set(c) == {"pass", "fail"} and c["pass"] >= 1 and c["fail"] == 0
    if step in TOTALS_STEPS:
        n = TOTALS_STEPS[step]
        return c.get("totals") == n and c.get("totals_ok") == n and c.get("fail", 0) == 0
    return c.get("fail", 0) == 0 and c.get("totals_ok", 0) == c.get("totals", 0)    # audits print reports, not test counts

def v_entry(e):
    if not isinstance(e, dict) or set(e) != {"step", "exit", "verdict", "why", "counts", "first_fail"}: raise Reject("bad keys")
    if not (isinstance(e["step"], str) and STEPS.match(e["step"])): raise Reject("bad step")
    if not (type(e["exit"]) is int and -255 <= e["exit"] <= 255) or e["verdict"] not in ("PASS", "FAIL", "INFO"): raise Reject("bad exit/verdict")
    if e["verdict"] == "INFO" and (e["step"] != AUDIT_STEP or e["why"] != ["no positive audit summary (informational)"]): raise Reject("INFO only for audits")
    if not (isinstance(e["why"], list) and len(e["why"]) <= 10 and all(isinstance(w, str) and WHY.match(w) for w in e["why"])): raise Reject("bad why")
    if len(set(e["why"])) != len(e["why"]): raise Reject("duplicate reasons")
    if (e["verdict"] == "PASS") != (not e["why"]): raise Reject("verdict inconsistent")
    if e["verdict"] == "FAIL" and "no positive audit summary (informational)" in e["why"]: raise Reject("verdict inconsistent")
    c = e["counts"]
    if not (isinstance(c, dict) and set(c) <= {"pass", "fail", "totals_ok", "totals"} and all(type(v) is int and 0 <= v <= 10**6 for v in c.values())):
        raise Reject("bad counts")
    if c.get("totals_ok", 0) > c.get("totals", 0) or ("totals_ok" in c) != ("totals" in c): raise Reject("inconsistent totals")
    if not (isinstance(e["first_fail"], str) and SAFE_NAME.match(e["first_fail"]) and not e["first_fail"].startswith("::")): raise Reject("bad first_fail")
    # consistency of verdict, exit, failure line, reasons and counts
    if e["verdict"] in ("PASS", "INFO"):
        if e["exit"] != 0: raise Reject("%s with non-zero exit" % e["verdict"])
        if e["first_fail"]: raise Reject("%s with a failing test name" % e["verdict"])
        if not positive_counts(e["step"], c): raise Reject("%s without the counts the runner requires" % e["verdict"])
    else:
        evidence_of_failure = (e["exit"] != 0 or e["first_fail"] or not positive_counts(e["step"], c)
                               or any(w in FAILURE_REASONS for w in e["why"]))
        if not evidence_of_failure: raise Reject("FAIL without any failure in exit, failing test or counts")
        if any(w.startswith("exit ") for w in e["why"]) and e["exit"] == 0: raise Reject("reason contradicts exit")
        if "stopped at a failed test" in e["why"] and not e["first_fail"]: raise Reject("reason contradicts failing test")
        if e["exit"] != 0 and ("exit %d" % e["exit"]) not in e["why"]: raise Reject("exit not stated in the reasons")

def v_summary(text, kind):
    """A summary is a PREFIX of the trusted run order (the runner stops at the first FAIL): no duplicates, no
    reordering, every entry before the last PASS (or INFO for audits), and only the last may be FAIL. A complete
    summary (all steps) is required for PASS classification (classify); a shorter valid prefix is a legitimate
    DIAGNOSTIC summary."""
    try: d = json.loads(text)
    except ValueError: raise Reject("not JSON")
    if not isinstance(d, list) or len(d) > len(ORDER): raise Reject("bad shape")
    for e in d: v_entry(e)
    steps = [e["step"] for e in d]
    if len(set(steps)) != len(steps): raise Reject("duplicate summary steps")
    if steps != ORDER[:len(steps)]: raise Reject("summary out of order or not from the trusted run order")
    if any(e["verdict"] == "FAIL" for e in d[:-1]): raise Reject("entries after a FAIL (the runner stops at the first failure)")
    return d

def strings(o):
    if isinstance(o, str): yield o
    elif isinstance(o, dict):
        for k, v in o.items(): yield k; yield from strings(v)
    elif isinstance(o, list):
        for v in o: yield from strings(v)

def v_lock(text, pinned):
    s = sensitive(text)
    if s: raise Reject(s)
    try: L = json.loads(text)
    except ValueError: raise Reject("not JSON")
    for x in strings(L):                      # JSON escapes (\u001b...) are checked after decoding too
        s = sensitive(x)
        if s: raise Reject(s)
    if set(L) - {"name", "version", "lockfileVersion", "requires", "packages"}: raise Reject("unexpected top-level keys")
    for p, e in (L.get("packages") or {}).items():
        if p and (not isinstance(e, dict) or set(e) - ENTRY_KEYS): raise Reject("unexpected package entry keys")
    pkg = {"devDependencies": dict(pinned)}
    probs, _ = LR.review(text, pkg, pinned)
    if probs: raise Reject("lockfile review: %d problem(s)" % len(probs))

REQ = re.compile(r"\A[a-z0-9][a-z0-9._-]{0,60}==\d+(\.\d+){0,4}([a-z0-9.+-]{0,20}) --hash=sha256:[0-9a-f]{64}\Z")
def v_requirements(text):
    lines = text.split("\n")
    if lines[-1] != "": raise Reject("no final newline")
    body = [l for l in lines[:-1]]
    if not body or not body[0].startswith("# Reviewed Python requirements"): raise Reject("bad header")
    if sensitive(body[0]) or len(body[0]) > 200: raise Reject("bad header")
    if not body[1:] or not all(REQ.match(l) for l in body[1:]): raise Reject("bad requirement line")

BIN_KEYS = {"name", "kind", "url", "dest", "sha256", "size", "provenance"}
def v_binaries(text):
    s = sensitive(text)
    if s: raise Reject(s)
    try: d = json.loads(text)
    except ValueError: raise Reject("not JSON")
    if any(sensitive(x) for x in strings(d)): raise Reject("sensitive or control content")
    if not isinstance(d, list) or not 1 <= len(d) <= 6: raise Reject("bad shape")
    for e in d:
        if not isinstance(e, dict) or set(e) != BIN_KEYS: raise Reject("bad keys")
        if not (isinstance(e["sha256"], str) and re.fullmatch(r"[0-9a-f]{64}", e["sha256"]) and type(e["size"]) is int): raise Reject("bad hash/size")
        for k in ("name", "kind", "url", "dest"):
            if not (isinstance(e[k], str) and re.fullmatch(r"[A-Za-z0-9:/._-]{1,200}", e[k])): raise Reject("bad %s" % k)
        p = e["provenance"]
        ok = isinstance(p, dict) and ((p.get("type") == "none" and set(p) == {"type", "risk_acceptance"} and p["risk_acceptance"] is None) or
                                      (p.get("type") == "upstream-package" and set(p) == {"type", "package", "field"} and
                                       re.fullmatch(r"firebase-tools@\d+\.\d+\.\d+", str(p["package"])) and re.fullmatch(r"database\.[A-Za-z0-9]{1,40}", str(p["field"]))))
        if not ok: raise Reject("bad provenance")

CMP_KEYS = {"asset", "cft_version", "platform", "cdn_url", "cdn_final_url", "cdn_sha256", "cdn_size", "origin_url", "origin_final_url",
            "origin_sha256", "origin_size", "candidate_sha256", "candidate_size", "match", "independent_paths"}
def v_comparison(text):
    """Revision 27: Chromium option B comparison record. Published only if every asset MATCHES (the producing step
    already failed closed otherwise)."""
    if sensitive(text): raise Reject("sensitive or control content")
    try: d = json.loads(text)
    except ValueError: raise Reject("not JSON")
    if not isinstance(d, list) or not 1 <= len(d) <= 4: raise Reject("bad shape")
    for e in d:
        if not isinstance(e, dict) or set(e) != CMP_KEYS: raise Reject("bad keys")
        if e["asset"] not in ("chrome-linux64.zip", "chrome-headless-shell-linux64.zip") or e["platform"] != "linux64": raise Reject("bad asset/platform")
        if not re.fullmatch(r"\d{2,4}\.\d{1,3}\.\d{1,6}\.\d{1,4}", str(e["cft_version"])): raise Reject("bad version")
        for k in ("cdn_sha256", "origin_sha256", "candidate_sha256"):
            if not (isinstance(e[k], str) and re.fullmatch(r"[0-9a-f]{64}", e[k])): raise Reject("bad hash")
        for k in ("cdn_size", "origin_size", "candidate_size"):
            if not (type(e[k]) is int and e[k] > 0): raise Reject("bad size")
        for k in ("cdn_url", "cdn_final_url", "origin_url", "origin_final_url"):
            if not (isinstance(e[k], str) and re.fullmatch(r"https://[A-Za-z0-9.-]+/[A-Za-z0-9/._~-]{1,300}", e[k])): raise Reject("bad URL")
        if not e["origin_url"].startswith("https://storage.googleapis.com/chrome-for-testing-public/"): raise Reject("bad origin URL")
        if e["match"] is not True or not (e["cdn_sha256"] == e["origin_sha256"] == e["candidate_sha256"] and e["cdn_size"] == e["origin_size"] == e["candidate_size"]):
            raise Reject("mismatch")
        if type(e["independent_paths"]) is not bool: raise Reject("bad independent_paths")

def validators(pinned):
    return {"logs/summary.json": lambda t: v_summary(t, "tests"),
            "out/r0-package-lock.json": lambda t: v_lock(t, pinned["r0"]), "out/rules-tests-package-lock.json": lambda t: v_lock(t, pinned["rules-tests"]),
            "out/requirements.txt": v_requirements, "out/binaries-candidates.json": v_binaries,
            "out/chromium-origin-comparison.json": v_comparison}
EXPECTED = {"tests": {"logs/summary.json"},
            "prepare": {"out/r0-package-lock.json", "out/rules-tests-package-lock.json", "out/requirements.txt", "out/binaries-candidates.json",
                        "out/chromium-origin-comparison.json"}}

# ---------------------------------------------------------------- revision 28: evidence classes
WORKLOAD_STEPS = {"tests": ["deps", "binaries", "tests"], "prepare": ["locks", "deps", "discover", "candidates", "compare"]}
GATING = [x for x in ORDER if x != AUDIT_STEP]
INTERRUPTED = {3, 124, 137}
class Excluded(Exception): pass

def classify(kind, status, summary, files_ok):
    """-> ("PASS" | "DIAGNOSTIC", reasons). Raises Excluded for timed-out or interrupted runs (nothing is published).
    PASS needs: every workload step completed with exit 0 after verified cleanup, every expected evidence file valid
    and, for tests, a complete summary whose gating steps all PASS (audits PASS or INFO; INFO is never passing)."""
    if not (isinstance(status, dict) and isinstance(status.get("steps"), dict)): raise Reject("run status missing or malformed")
    st = status["steps"]
    if set(st) != set(WORKLOAD_STEPS[kind]): raise Reject("run status has the wrong steps")
    reasons = []
    for n in WORKLOAD_STEPS[kind]:
        e = st[n]
        if not (isinstance(e, dict) and set(e) == {"rc", "clean"} and (e["rc"] is None or type(e["rc"]) is int) and type(e["clean"]) is bool):
            raise Reject("run status entry malformed")
        if e["rc"] in INTERRUPTED: raise Excluded("step %s timed out or was interrupted (exit %d)" % (n, e["rc"]))
        if e["rc"] is None: reasons.append("step %s did not complete" % n)
        elif e["rc"] != 0: reasons.append("step %s exit %d" % (n, e["rc"]))
        if e["rc"] is not None and not e["clean"]: reasons.append("step %s cleanup not verified" % n)
    if not files_ok: reasons.append("evidence files missing")
    if kind == "tests" and summary is not None:
        if [e["step"] for e in summary] != ORDER: reasons.append("summary incomplete or not in the trusted run order")
        by = {e["step"]: e for e in summary}
        for g in GATING:
            if g not in by: reasons.append("summary lacks %s" % g)
            elif by[g]["verdict"] != "PASS": reasons.append("%s %s" % (g, by[g]["verdict"]))
        if "r0-audits" not in by: reasons.append("summary lacks r0-audits")
        elif by["r0-audits"]["verdict"] == "FAIL": reasons.append("r0-audits FAIL")
    elif kind == "tests": reasons.append("no summary")
    return ("PASS" if not reasons else "DIAGNOSTIC"), reasons

def publish(kind, raw, out, pinned):
    if len(raw) > MAX_BUNDLE: raise Reject("bundle too large")
    try: b = json.loads(raw.decode("utf-8", "strict"))
    except (UnicodeDecodeError, ValueError): raise Reject("bundle not JSON")
    if not isinstance(b, dict) or set(b) != {"kind", "files", "rejected"} or b["kind"] != kind: raise Reject("bundle shape")
    if not isinstance(b["files"], dict) or not isinstance(b["rejected"], dict): raise Reject("bundle shape")
    if not all(isinstance(v, str) for v in b["rejected"].values()): raise Reject("bundle shape")
    if set(b["files"]) | set(b["rejected"]) != EXPECTED[kind] or set(b["files"]) & set(b["rejected"]): raise Reject("unexpected file set")
    V = validators(pinned); results, bad = [], 0
    os.makedirs(out)
    for name in sorted(EXPECTED[kind]):
        if name in b["rejected"]:
            if b["rejected"][name] == "missing":
                results.append((name, "absent")); continue                 # allowed: the run becomes DIAGNOSTIC
            results.append((name, "REJECTED by the collector")); bad += 1; continue
        try: data = base64.b64decode(b["files"][name], validate=True)
        except (binascii.Error, ValueError, TypeError): results.append((name, "REJECTED: bad encoding")); bad += 1; continue
        try:
            text = data.decode("utf-8", "strict"); V[name](text)
        except (UnicodeDecodeError, Reject) as e:
            results.append((name, "REJECTED: %s" % (e if isinstance(e, Reject) else "not UTF-8"))); bad += 1; continue
        dst = os.path.join(out, os.path.basename(name))
        with open(dst, "xb") as f: f.write(data)
        results.append((name, "published %d bytes sha256 %s" % (len(data), hashlib.sha256(data).hexdigest())))
    return results, bad

CLASS_TEXT = {"PASS": "PASS", "DIAGNOSTIC": "DIAGNOSTIC - NOT ACCEPTABLE AS PASSING EVIDENCE"}

def main(argv=None):
    """evidence_publish.py tests|prepare <bundle> <out-dir> --run-status <run-status.json> --class-out <GITHUB_OUTPUT>
    Revision 28: publishes ONLY validated files, plus status.json stating the evidence class; appends class=pass or
    class=diagnostic for the artifact name. Timed-out/interrupted runs are excluded: nothing is published (exit 1)."""
    a = sys.argv[1:] if argv is None else argv
    if len(a) != 7 or a[0] not in EXPECTED or a[3] != "--run-status" or a[5] != "--class-out": print("usage error"); return 2
    pinned = {"r0": LR.R0_PINNED, "rules-tests": LR.PINNED}
    try:
        with open(a[4]) as f: status = json.load(f)
        classify(a[0], status, [], True)          # exclusion and run-status shape are checked BEFORE anything is written
    except Excluded as e:
        print("evidence NOT published: EXCLUDED (%s)" % e); return 1
    except Reject as e: print("evidence NOT published: %s" % e); return 1
    except (OSError, ValueError) as e: print("evidence NOT published: %s" % e.__class__.__name__); return 2
    try:
        with open(a[1], "rb") as f: raw = f.read(MAX_BUNDLE + 1)
        results, bad = publish(a[0], raw, a[2], pinned)
        if bad: raise Reject("%d file(s) rejected" % bad)
        summary = None
        if a[0] == "tests" and os.path.exists(os.path.join(a[2], "summary.json")):
            with open(os.path.join(a[2], "summary.json")) as f: summary = json.load(f)
        files_ok = all(r != "absent" for _, r in results)
        cls, reasons = classify(a[0], status, summary, files_ok)
    except Excluded as e:
        print("evidence NOT published: EXCLUDED (%s)" % e); return 1
    except Reject as e: print("evidence NOT published: %s" % e); return 1
    except (OSError, ValueError) as e: print("evidence NOT published: %s" % e.__class__.__name__); return 2
    with open(os.path.join(a[2], "status.json"), "x") as f:
        audits = None
        if summary:
            au = [e["verdict"] for e in summary if e["step"] == "r0-audits"]
            audits = {"PASS": "pass (positive audit summary)", "INFO": "informational (no positive audit summary; not passing evidence)"}.get(au[0]) if au else None
        json.dump({"kind": a[0], "evidence_class": CLASS_TEXT[cls], "reasons": reasons, "audits": audits, "run_status": status}, f, indent=1)
    with open(a[6], "a") as f: f.write("class=%s\n" % cls.lower())
    for n, r in results: print("%-36s %s" % (n, r))
    for x in reasons: print("reason: %s" % x)
    print("EVIDENCE CLASS: %s" % CLASS_TEXT[cls])
    return 0

if __name__ == "__main__":
    sys.exit(main())
