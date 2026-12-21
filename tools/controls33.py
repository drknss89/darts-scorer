"""Rev3.3 contributor controls. Every run uses a TEMPORARY COPY; nothing is imported from the working tree.
usage: controls33.py hashes | baselines | mutations | compare | edges"""
import os, sys, shutil, subprocess, tempfile, json, re, importlib.util, hashlib
SRC = "/tmp/r33/acceptance"; EV = "/tmp/r33ev"; PIN = EV + "/pinned/"
CLASSES = ["D06A_TA1_Drain", "D06A_TA2_Classify", "D06A_TA3_Invariants", "D06A_TA4_Signals", "D06A_TA5_Report", "D06A_TA6_Cleanup"]
SHORT = dict(zip(CLASSES, ["TA1", "TA2", "TA3", "TA4", "TA5", "TA6"]))
def snapshot(probe=None):
    d = tempfile.mkdtemp(prefix="r33-ctl-")
    for f in ("r31_probe.py", "test_r31.py", "r31_netlink.py", "r31_fetch.py"): shutil.copy(os.path.join(SRC, f), d)
    if probe: shutil.copy(probe, os.path.join(d, "r31_probe.py"))
    return d
def key(cls, name): return "%s.%s" % (SHORT.get(cls, cls), name.split("_")[1])
def run(d, tests, logname):
    p = subprocess.run([sys.executable, "-I", "-W", "error::ResourceWarning", os.path.join(d, "test_r31.py"), "-v"] + tests,
                       capture_output=True, text=True, timeout=1800, cwd="/tmp")
    log = p.stdout + p.stderr; open(os.path.join(EV, "logs", logname), "w").write(log)
    res, cur = {}, None
    for line in log.splitlines():                          # progress lines
        m = re.match(r"^(test_\w+) \(__main__\.(\w+)\.\1\)", line)
        if m: cur = (m.group(2), m.group(1))
        m2 = re.search(r"\.\.\. (ok|FAIL|ERROR)$", line)
        if m2 and cur: res[key(*cur)] = {"ok": "PASS"}.get(m2.group(1), m2.group(1))
    for m in re.finditer(r"^(FAIL|ERROR): (test_\w+) \(__main__\.(\w+)\.\2\)", log, re.M):   # summary blocks (subtests too)
        k = key(m.group(3), m.group(2)); st = m.group(1)
        if res.get(k) != "ERROR": res[k] = st                  # ERROR takes precedence over FAIL
    return p.returncode, res, hashlib.sha256(log.encode()).hexdigest()
# ---- mutations (exact text edits on a temp copy of the frozen candidate probe)
MUT = {
 "M1": [("if E is not None: E.pump(end)", "pass"), ("if E is not None: E.pump(deadline)", "pass")],
 "M2": [("        print(text)\n", "        print(raw)\n")],
 "M3": [('if self.mode == "closed" or self.clock() >= stop_at: return', 'if self.mode == "closed": return')],
 "M4": [('            if not loop_done: E.incomplete.add("stopped")\n', '            if not loop_done: E.incomplete.add("read"); E.err = "read"\n')],
 "M5": [('            and b.get("cleanup_errors") == []\n', '            and b.get("cleanup_errors") == [] and "stderr" in (b.get("diag") or {})\n')],
 "M6": [("allow_nan=False)) <= DIAG_CAP", "allow_nan=False)) <= 10 ** 9")],
 "M7": [("                    self._eof_flush()                               # exactly once, BEFORE closing (Rev3.2 C2)\n                    self._close(); return",
         "                    self._close(); self._eof_flush(); return")],
 "M8": [("                        try: pd = disp[sect][\"results\"][i][2] if isinstance(disp, dict) else None   # sanitized only",
         "                        try: pd = d"),
        ('st, why = diag_status(pd) if isinstance(disp, dict) and pd is not None else ("NOT VERIFIED", "unavailable")',
         'st, why = diag_status(pd)')],
 "M9": [("n = len(self.buf); self._line(bytes(self.buf)); self._dec += n + 1",
         "n = len(self.buf); self._line(bytes(self.buf)); self._line(bytes(self.buf)); self._dec += n + 1")],
 "M10": [('                        self.mode = "discard"; self.err = self.err or "process"; self.incomplete.add("process")\n',
          '                        self.mode = "discard"; self.err = self.err or "process"; self.incomplete.add("process")\n'
          '                        self._dec = min(self._obs, self.processed)      # M10: raising-chunk remainder marked decided\n')],
 "M11": [('            efd = None                                                    # R31-D06-A A1: same selector\n',
          '            efd = None; ereg = False                                      # M11: old success-only flag\n'),
         ('                sel.register(efd, selectors.EVENT_READ)\n                E = StderrEvidence',
          '                sel.register(efd, selectors.EVENT_READ); ereg = True\n                E = StderrEvidence'),
         ('                        if efd in sel.get_map(): sel.unregister(efd)      # also undoes a register that stored, then raised',
          '                        if ereg: sel.unregister(efd)                      # M11: no map check')],
}
FULL = {"M7", "M8", "M9", "M10", "M11"}
NAMED = {"M1": ["D06A_TA1_Drain.test_01_flood_with_correct_stdout_still_passes"],
         "M2": ["D06A_TA5_Report.test_04_malicious_diag_secrets_never_printed"],
         "M3": ["D06A_TA1_Drain.test_09_stop_at_checked_before_every_read"],
         "M4": ["D06A_TA1_Drain.test_08_selector_error_propagates_unattributed"],
         "M5": ["D06A_TA5_Report.test_10_browser_pass_parity"],
         "M6": ["D06A_TA5_Report.test_03_malformed_and_contradictory_withheld"],
         "M7": ["D06A_TA2_Classify.test_07_true_eof_unterminated_final_line", "D06A_TA2_Classify.test_13_eof_overlong_discard_and_combined_reasons"],
         "M8": ["D06A_TA5_Report.test_09_multi_reason_emitted_canonical_and_revalidated", "D06A_TA5_Report.test_17_sanitizer_failure_status_unavailable_fail_precedence_teardown"],
         "M9": ["D06A_TA2_Classify.test_12_measured_operation_counts"],
         "M10": ["D06A_TA2_Classify.test_13_eof_overlong_discard_and_combined_reasons"],
         "M11": ["D06A_TA6_Cleanup.test_05_stderr_setup_failures_contained"]}
def mutated(name):
    s = open(os.path.join(SRC, "r31_probe.py")).read()
    for a, b in MUT[name]:
        assert s.count(a) == 1, (name, a[:60]); s = s.replace(a, b)
    return s
def load(d, name):
    sys.dont_write_bytecode = True; sys.path.insert(0, d)
    for m in ("r31_probe", "r31_netlink", "r31_fetch"): sys.modules.pop(m, None)
    spec = importlib.util.spec_from_file_location(name, os.path.join(d, "test_r31.py")); T = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(T); sys.path.remove(d); return T, sys.modules["r31_probe"]
cmd = sys.argv[1]; os.makedirs(EV + "/logs", exist_ok=True); out = {}
if cmd == "hashes":
    for n in MUT: out[n] = hashlib.sha256(mutated(n).encode()).hexdigest()
elif cmd == "baselines":
    for name in ("rev6i", "rev31", "rev32"):
        d = snapshot(PIN + name + "-r31_probe.py"); rc, res, h = run(d, CLASSES, "baseline-%s.log" % name); shutil.rmtree(d)
        out[name] = {"rc": rc, "log_sha256": h, "results": res}
elif cmd == "mutations":
    for name in MUT:
        d = snapshot(); s = mutated(name); open(os.path.join(d, "r31_probe.py"), "w").write(s)
        rc, res, h = run(d, CLASSES if name in FULL else NAMED[name], "mutation-%s.log" % name); shutil.rmtree(d)
        want = sorted(key(*t.split(".")) for t in NAMED[name])
        out[name] = {"rc": rc, "log_sha256": h, "mutant_sha256": hashlib.sha256(s.encode()).hexdigest(), "named": want,
                     "not_pass": sorted(k for k, v in res.items() if v != "PASS"), "errors": sorted(k for k, v in res.items() if v == "ERROR"),
                     "ran": len(res)}
elif cmd == "compare":
    pre = json.load(open(EV + "/predecl/predeclaration-rev33.json")); D = {f["id"]: f for f in pre["timed_D"]}
    oracle = {f["id"]: f for f in json.load(open(EV + "/predecl/oracle-rev6i-204.json"))["fixtures"]}
    d = snapshot(); T, P = load(d, "t_cand")
    assert hashlib.sha256(open(P.__file__, "rb").read()).hexdigest() == pre["candidate"]["r31_probe.py"]
    rows, unexpected = [], []
    for fid, f in oracle.items():
        x, o, c = f["exit"], f["stdout"], f["close"]; exp = f["rev6i"]
        for setname, err, cost in (("quiet", "none", 0.0), ("flood", "flood", 0.0), ("timed_flood", "flood", 0.002)):
            got = list(T._simulate(P, x, o, c, err, read_cost=cost)[:4])
            allowed = [exp] + ([D[fid]["allowed"][1]] if setname == "timed_flood" and fid in D else [])
            ok = got in allowed; rows.append({"id": fid, "set": setname, "oracle": exp, "candidate": got, "expected_ok": ok,
                                              "deviation": got != exp})
            if not ok: unexpected.append(rows[-1])
    shutil.rmtree(d)
    out = {"comparisons": len(rows), "per_set": {s: sum(1 for r in rows if r["set"] == s) for s in ("quiet", "flood", "timed_flood")},
           "deviations": [r for r in rows if r["deviation"]], "unexpected": unexpected, "rows": rows}
elif cmd == "edges":
    pre = json.load(open(EV + "/predecl/predeclaration-rev33.json"))
    d = snapshot(); T, P = load(d, "t_cand"); c = 0.002; W = P.DIAG_PUMP_READS * c; cand = {}
    for k in (0.0, 0.5, 1.0, 2.0, 4.0): cand[k] = list(T._simulate(P, 6 - k * W, "ok", "exit", "flood", read_cost=c)[:4])
    shutil.rmtree(d); d = snapshot(PIN + "rev6i-r31_probe.py"); T6, P6 = load(d, "t_rev6i")
    assert hashlib.sha256(open(P6.__file__, "rb").read()).hexdigest().startswith("e55c144e")
    rows = []
    for k in (0.0, 0.5, 1.0, 2.0, 4.0):
        r6 = list(T6._simulate(P6, 6 - k * W, "ok", "exit", "flood")[:4]); want = pre["edges"][str(k)]
        rows.append({"k": k, "exit_t": 6 - k * W, "W": W, "candidate": cand[k], "rev6i": r6,
                     "met": cand[k] == want["candidate"] and r6 == want["rev6i"]})
    shutil.rmtree(d); out = {"edges": rows}
json.dump(out, open(EV + "/results-%s.json" % cmd, "w"), indent=1, sort_keys=True)
print(json.dumps({k: v for k, v in out.items() if k not in ("rows",)}, sort_keys=True)[:3000])
