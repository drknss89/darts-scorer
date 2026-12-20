"""D06-A contributor controls (not part of the candidate): M1-M6 mutations, baseline control, Rev6i simulation comparison."""
import os, sys, shutil, subprocess, tempfile, json, importlib.util
CAND = "/tmp/r31/acceptance"; REV6I = "/tmp/d06a-ev/rev6i_r31_probe.py"
def run(dirpath, tests):
    p = subprocess.run([sys.executable, "-I", "-W", "error::ResourceWarning", os.path.join(dirpath, "test_r31.py")] + tests,
                       capture_output=True, text=True, timeout=400, cwd="/tmp")
    shutil.rmtree(os.path.join(dirpath, "__pycache__"), ignore_errors=True)
    return p.returncode, p.stdout + p.stderr
def copy(probe_src=None):
    d = tempfile.mkdtemp(prefix="d06a-ctl-")
    for f in ("r31_probe.py", "test_r31.py", "r31_netlink.py", "r31_fetch.py"): shutil.copy(os.path.join(CAND, f), d)
    if probe_src: shutil.copy(probe_src, os.path.join(d, "r31_probe.py"))
    return d
MUT = {
 "M1 remove always-drain": ([("                E.pump(deadline)                                           # R31-D06-A: bounded, before the select\n", ""),
                             ("                        E.pump(end)                                        # R31-D06-A: after the stdout drain\n", "")],
                            ["D06A_TA1_Drain.test_01_flood_with_correct_stdout_still_passes"]),
 "M2 print raw record when diag present": ([("        print(text)\n", "        print(raw)\n")], ["D06A_TA5_Report.test_04_malicious_diag_secrets_never_printed"]),
 "M3 remove stop_at check between reads": ([('if self.mode == "closed" or self.clock() >= stop_at: return', 'if self.mode == "closed": return')],
                                           ["D06A_TA1_Drain.test_09_stop_at_checked_before_every_read"]),
 "M4 attribute selector error to stderr": ([('            if not loop_done: E.incomplete.add("stopped")\n',
                                             '            if not loop_done: E.incomplete.add("read"); E.err = "read"\n')],
                                           ["D06A_TA1_Drain.test_08_selector_error_propagates_unattributed"]),
 "M5 diag status changes browser_pass": ([('            and b.get("cleanup_errors") == []\n',
                                           '            and b.get("cleanup_errors") == [] and "stderr" in (b.get("diag") or {})\n')],
                                         ["D06A_TA5_Report.test_10_browser_pass_parity"]),
 "M6 drop the 6144-byte cap": ([("allow_nan=False)) <= DIAG_CAP", "allow_nan=False)) <= 10 ** 9")],
                               ["D06A_TA5_Report.test_03_malformed_variants_withheld"]),
}
out = {"mutations": {}, "baseline": None, "sim_vs_rev6i": None}
for name, (edits, tests) in MUT.items():
    d = copy(); p = os.path.join(d, "r31_probe.py"); s = open(p).read()
    for a, b in edits:
        assert s.count(a) == 1, (name, a); s = s.replace(a, b)
    open(p, "w").write(s)
    rc, log = run(d, tests)
    failed = [t for t in tests if ("FAIL: " + t.split(".")[1]) in log or ("ERROR: " + t.split(".")[1]) in log]
    out["mutations"][name] = {"rc": rc, "expected_failing": tests, "observed_failing": failed, "detected": rc != 0 and failed == tests}
    open("/tmp/d06a-ev/control-%s.log" % name.split()[0], "w").write(log); shutil.rmtree(d)
# baseline control: new tests vs the Rev6i probe
d = copy(REV6I)
classes = ["D06A_TA1_Drain", "D06A_TA2_Classify", "D06A_TA3_Invariants", "D06A_TA4_Signals", "D06A_TA5_Report", "D06A_TA6_Cleanup"]
rc, log = run(d, classes); open("/tmp/d06a-ev/control-baseline-rev6i.log", "w").write(log)
import re
m = re.search(r"Ran (\d+) tests", log); f = re.search(r"FAILED \((.*)\)", log)
fails = len(re.findall(r"^(FAIL|ERROR): ", log, re.M))
out["baseline"] = {"rc": rc, "ran": int(m.group(1)) if m else None, "summary": f.group(1) if f else "OK", "failing_tests": fails,
                   "passing_tests": (int(m.group(1)) - fails) if m else None}
rc0, log0 = run(d, []); out["baseline"]["existing_190_on_rev6i"] = re.search(r"Ran \d+ tests.*?\n\n(OK|FAILED.*)", log0, re.S).group(0).split("\n")[0] + " " + ("OK" if rc0 == 0 else "FAILED")
shutil.rmtree(d)
# simulation comparison: candidate (no stderr) vs Rev6i on the same 100 base schedules
sys.path.insert(0, CAND)
def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
cand = load("cand_probe", os.path.join(CAND, "r31_probe.py")); old = load("rev6i_probe", REV6I)
sys.modules["r31_probe"] = cand
T = load("cand_tests", os.path.join(CAND, "test_r31.py"))
base = [(x, o, c) for x in (None, 0.05, 0.5, 1.0, 2.0, 3.3, 5.5, 5.95, 6.2) for o in ("ok", "bad", "none", "big") for c in ("exit", "never", 0.2)][:100]
diff = []
for x, o, c in base:
    a = T._simulate(cand, x, o, c, "none"); b = T._simulate(old, x, o, c, "none")
    if a != b: diff.append([x, o, c, a, b])
out["sim_vs_rev6i"] = {"schedules": len(base), "differences": diff}
print(json.dumps(out, indent=1))
