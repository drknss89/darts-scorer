"""Rev3.2 contributor controls. Every run uses a TEMPORARY COPY; nothing is imported from the working tree."""
import os, sys, shutil, subprocess, tempfile, json, re, importlib.util, hashlib
SRC = "/tmp/r32/acceptance"; EV = "/tmp/r32ev"
PIN6I = EV + "/pinned-rev6i-r31_probe.py"; PIN31 = EV + "/pinned-rev31-r31_probe.py"
def snapshot():
    d = tempfile.mkdtemp(prefix="r32-ctl-")
    for f in ("r31_probe.py", "test_r31.py", "r31_netlink.py", "r31_fetch.py"): shutil.copy(os.path.join(SRC, f), d)
    return d
CLASSES = ["D06A_TA1_Drain", "D06A_TA2_Classify", "D06A_TA3_Invariants", "D06A_TA4_Signals", "D06A_TA5_Report", "D06A_TA6_Cleanup"]
SHORT = {"D06A_TA1_Drain": "TA1", "D06A_TA2_Classify": "TA2", "D06A_TA3_Invariants": "TA3", "D06A_TA4_Signals": "TA4",
         "D06A_TA5_Report": "TA5", "D06A_TA6_Cleanup": "TA6"}
def run(d, tests, logname):
    p = subprocess.run([sys.executable, "-I", "-W", "error::ResourceWarning", os.path.join(d, "test_r31.py"), "-v"] + tests,
                       capture_output=True, text=True, timeout=900, cwd="/tmp")
    log = p.stdout + p.stderr; open(os.path.join(EV, logname), "w").write(log)
    res = {}
    for m in re.finditer(r"^(test_\w+) \(__main__\.(\w+)\.\1\)(?:\n.*?)??\s\.\.\. (ok|FAIL|ERROR)$", log, re.M | re.S):
        pass
    for line in log.splitlines():
        m = re.match(r"^(test_\w+) \(__main__\.(\w+)\.\1\)", line)
        if m: cur = (m.group(2), m.group(1))
        m2 = re.search(r"\.\.\. (ok|FAIL|ERROR)$", line)
        if m2 and 'cur' in dir():
            res["%s.%s" % (SHORT.get(cur[0], cur[0]), cur[1].split("_")[1])] = {"ok": "PASS"}.get(m2.group(1), m2.group(1))
    return p.returncode, res, hashlib.sha256(log.encode()).hexdigest()
out = {}
# ---- baselines: the candidate's 57 new definitions against the pinned Rev6i and Rev3.1 probes
for name, pin in (("rev6i", PIN6I), ("rev31", PIN31)):
    d = snapshot(); shutil.copy(pin, os.path.join(d, "r31_probe.py"))
    rc, res, h = run(d, CLASSES, "control2-baseline-%s.log" % name); shutil.rmtree(d)
    out["baseline_" + name] = {"rc": rc, "log_sha256": h, "n": len(res), "results": res}
# ---- mutations
MUT = {
 "M1": ([("if E is not None: E.pump(end)", "pass"), ("if E is not None: E.pump(deadline)", "pass")], ["D06A_TA1_Drain.test_01_flood_with_correct_stdout_still_passes"], False),
 "M2": ([("        print(text)\n", "        print(raw)\n")], ["D06A_TA5_Report.test_04_malicious_diag_secrets_never_printed"], False),
 "M3": ([('if self.mode == "closed" or self.clock() >= stop_at: return', 'if self.mode == "closed": return')], ["D06A_TA1_Drain.test_09_stop_at_checked_before_every_read"], False),
 "M4": ([('            if not loop_done: E.incomplete.add("stopped")\n', '            if not loop_done: E.incomplete.add("read"); E.err = "read"\n')], ["D06A_TA1_Drain.test_08_selector_error_propagates_unattributed"], False),
 "M5": ([('            and b.get("cleanup_errors") == []\n', '            and b.get("cleanup_errors") == [] and "stderr" in (b.get("diag") or {})\n')], ["D06A_TA5_Report.test_10_browser_pass_parity"], False),
 "M6": ([("allow_nan=False)) <= DIAG_CAP", "allow_nan=False)) <= 10 ** 9")], ["D06A_TA5_Report.test_03_malformed_and_contradictory_withheld"], False),
 "M7": ([("                    self._eof_flush()                               # exactly once, BEFORE closing (Rev3.2 C2)\n                    self._close(); return",
          "                    self._close(); self._eof_flush(); return")], ["D06A_TA2_Classify.test_07_true_eof_unterminated_final_line", "D06A_TA2_Classify.test_13_eof_overlong_discard_and_combined_reasons"], True),
 "M8": ([("                        try: pd = disp[sect][\"results\"][i][2] if isinstance(disp, dict) else None   # sanitized only",
          "                        try: pd = d")], ["D06A_TA5_Report.test_09_multi_reason_emitted_canonical_and_revalidated", "D06A_TA5_Report.test_17_sanitizer_failure_status_unavailable_fail_precedence_teardown"], True),
 "M9": ([("            self._line(bytes(self.buf)); self.buf.clear(); start = nl + 1", "            self._line(bytes(self.buf)); self._line(bytes(self.buf)); self.buf.clear(); start = nl + 1")], ["D06A_TA2_Classify.test_12_measured_operation_counts"], True),
}
for name, (edits, tests, full) in MUT.items():
    d = snapshot(); p = os.path.join(d, "r31_probe.py"); s = open(p).read()
    for a, b in edits:
        assert s.count(a) == 1, (name, a[:60]); s = s.replace(a, b)
    if name == "M8":   # also make the status line use the original detail when disp is unavailable
        s = s.replace('st, why = diag_status(pd) if isinstance(disp, dict) and pd is not None else ("NOT VERIFIED", "unavailable")',
                      'st, why = diag_status(pd)')
    open(p, "w").write(s)
    rc, res, h = run(d, CLASSES if full else tests, "control2-%s.log" % name); shutil.rmtree(d)
    want = {"%s.%s" % (SHORT[t.split(".")[0]], t.split(".")[1].split("_")[1]) for t in tests}
    failing = {k for k, v in res.items() if v != "PASS"}
    errors = {k for k, v in res.items() if v == "ERROR"}
    out[name] = {"rc": rc, "log_sha256": h, "expected_failing": sorted(want), "observed_not_pass": sorted(failing), "errors": sorted(errors),
                 "named_detected": want <= failing, "exact_set": (failing == want) if full else None}
# ---- 200 distinct schedules: pinned Rev6i SOURCE vs candidate (same fixture), and near-deadline cases on both paths
d = snapshot(); shutil.copy(PIN6I, os.path.join(d, "rev6i_probe.py"))
def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(spec); sys.modules[name] = m
    spec.loader.exec_module(m); return m
sys.dont_write_bytecode = True
cand = load("r31_probe", os.path.join(d, "r31_probe.py")); old = load("rev6i_probe", os.path.join(d, "rev6i_probe.py"))
T = load("cand_tests", os.path.join(d, "test_r31.py"))
sch = T._schedules(200); assert len(set(sch)) == 200
tuples = []; diff = 0
for s in sch:
    a = old and T._simulate(old, *s)[:4]; b = T._simulate(cand, *s)[:4]
    tuples.append({"schedule": list(s), "rev6i": list(a), "candidate": list(b), "equal": a == b}); diff += a != b
out["rev6i_200"] = {"schedules": len(sch), "differences": diff, "tuples": tuples}
c = 0.002; W = cand.DIAG_PUMP_READS * c; near = []
for k, want in T.D06A_TA1_Drain.NEAR:
    ex = 6 - k * W
    a = T._simulate(old, ex, "ok", "exit", "flood")[:4]; b = T._simulate(cand, ex, "ok", "exit", "flood", read_cost=c)[:4]
    ok = (b == ("parsed", True, True, True) and a == b) if want == "parsed" else (b[0] in ("parsed", "timeout"))
    near.append({"k": k, "exit_t": ex, "W": W, "predeclared": want, "rev6i": list(a), "candidate": list(b), "met": ok})
out["near_deadline"] = near
shutil.rmtree(d)
json.dump(out, open(EV + "/controls-run2.json", "w"), indent=1, sort_keys=True)
print(json.dumps({k: (v if k not in ("rev6i_200",) else {"schedules": v["schedules"], "differences": v["differences"]})
                  for k, v in out.items() if not k.startswith("baseline")}, indent=1, sort_keys=True))
for b in ("baseline_rev6i", "baseline_rev31"):
    r = out[b]["results"]; print(b, "n", len(r), {x: sum(1 for v in r.values() if v == x) for x in ("PASS", "FAIL", "ERROR")})
