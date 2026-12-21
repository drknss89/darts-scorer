"""D06-C C-1 contributor controls. Temp copies only; every execution through iso_py.sh (nonprivileged, no network).
usage: controls_c1.py hashes | candidate | baseline | mc | m"""
import os, sys, json, shutil, subprocess, tempfile, hashlib

SRC = "/tmp/c1/acceptance"; EV = "/tmp/c1ev"; TOOLS = "/tmp/c1tools"
PIN_REV33 = EV + "/pinned-rev33-r31_probe.py"
D06A = ["D06A_TA1_Drain", "D06A_TA2_Classify", "D06A_TA3_Invariants", "D06A_TA4_Signals", "D06A_TA5_Report", "D06A_TA6_Cleanup"]
C1 = "TestD06CControls"
def h(b): return hashlib.sha256(b if isinstance(b, bytes) else b.encode()).hexdigest()
def snapshot(probe_text=None):
    d = tempfile.mkdtemp(prefix="c1-ctl-")
    for f in ("r31_probe.py", "test_r31.py", "r31_netlink.py", "r31_fetch.py"): shutil.copy(os.path.join(SRC, f), d)
    if probe_text is not None: open(os.path.join(d, "r31_probe.py"), "w").write(probe_text)
    return d
def run(d, name, sel):
    out = os.path.join(EV, "results", name + ".json"); log = os.path.join(EV, "logs", name + ".log")
    rc = subprocess.run([TOOLS + "/iso_py.sh", d, log, TOOLS + "/runner.py", out] + sel, timeout=1800).returncode
    shutil.rmtree(d); r = json.load(open(out)); r["rc"] = rc; r["log_sha256"] = h(open(log, "rb").read()); return r
MC = {
 "MC1": [('CONTROLS = (("B0", ()), ("P", ("--no-proxy-server",)))', 'CONTROLS = (("B0", ()), ("P", ("--no-proxy-server", "--disable-background-networking")))')],
 "MC2": [('        return rec, combine(rc, S)                                  # trusted channel: inner\'s exit code',
          '        return rec, combine(rc, {"NOT_INTERPRETABLE": 2}.get(interpret(rec["controls"]), 0))   # MC2')],
 "MC3": [('''        for sect, ph in (("check_lo_only", "before"), ("check_qa0", "after")):
            if not all(r[1] == "PASS" for r in rec[sect]["results"] if r[0] != id_browser(ph)): return "nonbrowser_" + ph''',
          '''        for sect, ph in (("check_lo_only", "before"),):                                  # MC3
            if not all(r[1] == "PASS" for r in rec[sect]["results"] if r[0] != id_browser(ph)): return "nonbrowser_" + ph''')],
 "MC4": [('                    else: res["err_n"] = min(res["err_n"] + len(chunk), CTL_COUNT_MAX)',
          '                    else: res["err_n"] = min(res["err_n"] + len(chunk), CTL_COUNT_MAX); res.setdefault("reason", chunk[:64].decode("ascii", "replace"))   # MC4')],
 "MC5": [('            if not elapsed <= ADMISSION_LIMIT:', '            if idx == 0 and not elapsed <= ADMISSION_LIMIT:   # MC5')],
 "MC6": [('                if not (k1["state"] == "ran" and k1["safety"] == "safe"):', '                if k1["state"] == "child_timeout":   # MC6')],
 "MC7": [('    tokens = dict(CONTROLS)[ctl]\n', '    tokens = dict(CONTROLS)[ctl]; args = [a for a in args if not (ctl == "B0" and a == "--no-first-run")]   # MC7\n')],
 "MC8": [('    diag = None if d is None else revalidated(d)', '    diag = d   # MC8')],
 "MC9": [('set(rec) in (REC_KEYS, REC_KEYS | {"controls"})', 'set(rec) == REC_KEYS')],
 "MC10": [('    b = browser_online(chrome, ctl=ctl) if all(r[1] == "PASS" for r in R) else None',
           '    b = browser_online(chrome, ctl=ctl) if R[0][1] == "PASS" else None   # MC10')]}
MC_NAMED = {"MC1": "TestD06CControls.test_c1_13_p_one_proxy_token", "MC2": "TestD06CControls.test_c1_22_core_and_final_safety_matrix",
            "MC3": "TestD06CControls.test_c1_06_all_preconditions", "MC4": "TestD06CControls.test_c1_05_capped_fair_transport",
            "MC5": "TestD06CControls.test_c1_02_admission_each_boundary", "MC6": "TestD06CControls.test_c1_03_k2_suppressed_unsafe_k1",
            "MC7": "TestD06CControls.test_c1_12_b0_argv_exact", "MC8": "TestD06CControls.test_c1_19_control_diag_revalidation",
            "MC9": "TestD06CControls.test_c1_21_optional_key_only", "MC10": "TestD06CControls.test_c1_08_entry_gate"}
sys.path.insert(0, TOOLS); from m_hist import MUT as M_HIST, NAMED as M_NAMED_HIST, FULL as M_FULL   # verbatim: b71f344 tools/controls33.py blob 04a26aa0
def mutated(edits):
    s = open(os.path.join(SRC, "r31_probe.py")).read()
    for a, b in edits:
        if s.count(a) != 1: raise SystemExit("STOP: anchor count %d for %r" % (s.count(a), a[:70]))
        s = s.replace(a, b)
    return s
cmd = sys.argv[1]; os.makedirs(EV + "/results", exist_ok=True); os.makedirs(EV + "/logs", exist_ok=True); res = {}
if cmd == "hashes":
    res = {"MC": {n: h(mutated(e)) for n, e in MC.items()}, "M": {n: h(mutated(e)) for n, e in M_HIST.items()}}
elif cmd == "candidate":
    res = run(snapshot(), "candidate-274", [])
elif cmd == "baseline":
    res = run(snapshot(open(PIN_REV33).read()), "baseline-rev33-probe-274", [])
elif cmd == "mc":
    for n, e in MC.items():
        s = mutated(e); r = run(snapshot(s), "mutation-" + n, [C1]); r["mutant_sha256"] = h(s); res[n] = r
elif cmd == "m":
    for n, e in M_HIST.items():
        s = mutated(e); sel = D06A if n in M_FULL else M_NAMED_HIST[n]
        r = run(snapshot(s), "mutation-" + n, sel); r["mutant_sha256"] = h(s); r["selection"] = sel; res[n] = r
json.dump(res, open(EV + "/results/summary-%s.json" % cmd, "w"), indent=1, sort_keys=True)
print(json.dumps(res if cmd == "hashes" else {k: (v.get("counts") if isinstance(v, dict) and "counts" in v else v) for k, v in (res.items() if cmd in ("mc", "m") else [("result", res.get("counts"))])}, sort_keys=True)[:4000])
