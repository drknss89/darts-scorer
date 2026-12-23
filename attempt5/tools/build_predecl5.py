"""Build the D06-C C-1 Rev2.2 attempt-5 predeclaration (static only: original frozen JSON, AST, text, hashes).
usage (from attempt5/): python3 -I tools/build_predecl5.py <workdir> <candidate-commit>"""
import sys, os, json, hashlib, ast, subprocess

C1 = "TestD06CControls."
P9, P24 = "test_c1_09_parent_pipe_provenance", "test_c1_24_safety_no_go_precedence"
NEW9 = ["fds_alias_collision_unavailable", "fds_alias_only_unavailable", "fds_dict_value_unavailable", "fds_string_value_unavailable",
        "fds_three_item_list_unavailable", "fds_malformed_plus_entry_fail", "rc_nonzero_entry_fail", "rc_nonzero_browser_adverse",
        "rc_nonzero_pipe_mismatch", "rc_nonzero_safe_looking", "rc_nonzero_wrong_id", "timeout_adverse_bytes_unattributed",
        "rc_nonzero_malformed_report", "cap_adverse_bytes_unattributed"]
NEW24 = ["producer_safe_item_after_trusted_fail_withheld", "producer_safe_item_after_trusted_nv_withheld",
         "producer_valid_safe_envelope_trusted_fail_withheld", "producer_valid_safe_envelope_trusted_nv_withheld"]
# Effects on the 18 NEW rows (every other new row PASS); existing 367-row expectations are the frozen originals.
NEWF = {"MC2": {P24: [NEW24[0], NEW24[2]]},                          # inner exit from interpret(WITHHELD)=2, rows expect 1
        "MC6": {P9: list(NEW9), P24: [NEW24[0], NEW24[1]]},           # both K2 gates bypassed: P invoked
        "MC9": {P9: ["rc_nonzero_safe_looking"], P24: list(NEW24)},   # verdict shape: final() core/exit differ
        "MC11": {P9: ["rc_nonzero_safe_looking"]},                   # no facts-first report: companion trusted S 2, not 0
        "MC15": {P9: NEW9[0:4]}, "MC16": {P9: NEW9[6:9]}, "MC17": {P9: ["rc_nonzero_safe_looking"]},
        "MC18": {P24: [NEW24[0], NEW24[1]]}, "MC19": {P24: [NEW24[2], NEW24[3]]}}
TARGET = {"MC15": (P9, "fds_alias_collision_unavailable"), "MC16": (P9, "rc_nonzero_entry_fail"), "MC17": (P9, "rc_nonzero_safe_looking"),
          "MC18": (P24, NEW24[0]), "MC19": (P24, NEW24[2])}


def sha(b): return hashlib.sha256(b if isinstance(b, bytes) else b.encode()).hexdigest()
def fsha(p): return sha(open(p, "rb").read())
def load(p): return json.load(open(p, encoding="utf-8"))
def dump(o, p):
    with open(p, "w", encoding="utf-8") as f: json.dump(o, f, indent=1, sort_keys=True)
def literal(path, name):
    for n in ast.parse(open(path).read()).body:
        if isinstance(n, ast.Assign) and n.targets[0].id == name: return ast.literal_eval(n.value)


def main(work, commit):
    A5 = os.getcwd(); ROOT = os.path.dirname(A5); acc = os.path.join(work, "acceptance")
    assert os.path.basename(A5) == "attempt5"
    os.makedirs("expected"); os.makedirs("mutants")
    pd = load(os.path.join(ROOT, "predeclaration-c1-rev2.json")); E = lambda n: load(os.path.join(ROOT, "expected", n + ".json"))
    # ---- static inventory (AST only)
    tsrc = open(os.path.join(acc, "test_r31.py")).read(); t = ast.parse(tsrc)
    defs = ["%s.%s" % (c.name, x.name) for c in t.body if isinstance(c, ast.ClassDef) for x in c.body
            if isinstance(x, ast.FunctionDef) and x.name.startswith("test")]
    cand0 = E("candidate"); assert sorted(defs) == sorted(cand0["definitions"]) and len(defs) == 274
    for rid in NEW9 + NEW24: assert tsrc.count('"%s"' % rid) == 1, rid
    rows = {d: dict(v) for d, v in cand0["rows"].items()}
    for rid in NEW9: assert rid not in rows[C1 + P9]; rows[C1 + P9][rid] = ["PASS", None]
    for rid in NEW24: assert rid not in rows[C1 + P24]; rows[C1 + P24][rid] = ["PASS", None]
    assert sum(len(v) for d, v in rows.items() if d.startswith(C1)) == 385
    c1rows = {d[len(C1):]: sorted(v) for d, v in rows.items() if d.startswith(C1)}
    counts = {}
    for c in t.body:
        if isinstance(c, ast.ClassDef) and c.name == "TestD06CControls":
            for x in c.body:
                if isinstance(x, ast.FunctionDef) and x.name.startswith("test"):
                    for n in ast.walk(x):
                        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "table": counts[x.name] = n.args[1].value
    assert all(len(c1rows[m]) == n for m, n in counts.items()) and sum(counts.values()) == 385
    def expect(name, d_, r_, ran): dump({"definitions": d_, "rows": r_, "ran": ran}, os.path.join("expected", name + ".json"))
    expect("candidate", dict(cand0["definitions"]), rows, 274)
    b = E("baseline"); expect("baseline", b["definitions"], b["rows"], b["ran"])
    probe = open(os.path.join(acc, "r31_probe.py")).read()
    MC = literal(os.path.join(A5, "tools", "muts3.py"), "MC"); M = literal(os.path.join(A5, "tools", "m_hist.py"), "MUT")
    NAMED = literal(os.path.join(A5, "tools", "m_hist.py"), "NAMED"); FULL = literal(os.path.join(A5, "tools", "m_hist.py"), "FULL")
    D06A = ["D06A_TA1_Drain", "D06A_TA2_Classify", "D06A_TA3_Invariants", "D06A_TA4_Signals", "D06A_TA5_Report", "D06A_TA6_Cleanup"]
    mut = {}
    for group in (MC, M):
        for n, edits in group.items():
            s = probe
            for a, bb in edits:
                assert s.count(a) == 1, (n, s.count(a)); s = s.replace(a, bb)
            open(os.path.join("mutants", n + ".py"), "w").write(s); mut[n] = {"sha256": sha(s), "edits": edits}
    seq = [{"name": "candidate", "probe": "candidate", "probe_sha256": sha(probe), "selection": []},
           {"name": "baseline", "probe": "pinned_rev33", "probe_sha256": fsha(os.path.join(ROOT, "pinned-rev33-r31_probe.py")), "selection": []}]
    mcfail = {}
    for n in MC:
        base = E(n) if os.path.exists(os.path.join(ROOT, "expected", n + ".json")) else None
        fail = {}
        if base:
            for d, rr in base["rows"].items():
                for k, v in rr.items():
                    if v[0] != "PASS": fail.setdefault(d[len(C1):], []).append(k)
        for m, rs in NEWF.get(n, {}).items():
            for rid in rs: assert rid in c1rows[m]; fail.setdefault(m, []).append(rid)
        if n in TARGET: assert TARGET[n][1] in fail[TARGET[n][0]], n
        r_ = {C1 + m: {k: [("FAIL" if k in fail.get(m, []) else "PASS"), None] for k in rs} for m, rs in c1rows.items()}
        d_ = {C1 + m: ("FAIL" if fail.get(m) else "PASS") for m in c1rows}
        if base: assert {k: v for k, v in d_.items()} == {k: ("FAIL" if (base["definitions"][k] == "FAIL" or fail.get(k[len(C1):])) else "PASS") for k in d_}
        mcfail[n] = {m: sorted(v) for m, v in fail.items()}
        expect(n, d_, r_, 27); seq.append({"name": n, "probe": n, "probe_sha256": mut[n]["sha256"], "selection": ["TestD06CControls"]})
    for n in M:
        e = E(n); expect(n, e["definitions"], e["rows"], e["ran"])
        seq.append({"name": n, "probe": n, "probe_sha256": mut[n]["sha256"], "selection": D06A if n in FULL else NAMED[n]})
    assert len(seq) == 32 and len(mut) == 30
    git = lambda *a: subprocess.run(["git", "-C", work] + list(a), capture_output=True, check=True).stdout.decode().strip()
    assert git("rev-parse", "HEAD") == commit
    files = {f: fsha(os.path.join(acc, f)) for f in ("r31_probe.py", "test_r31.py", "r31_netlink.py", "r31_fetch.py")}
    p4 = load(os.path.join(ROOT, "attempt4", "predeclaration-attempt4.json"))
    pd5 = {"title": "D06-C C-1 Rev2.2 attempt-5 predeclaration (strict Option A; written before ANY attempt-5 execution)",
           "authority": ["#27 7937750904", "#27 7939334195", "#27 7958072069", "#27 7963532239",
                         "owner A&P relayed #27 7974098879, confirmed directly in chat (#27 7974164037)"],
           "parent_stop_commit": "63e21bea4cff4dbe168a7d9d43aa22d2ceb12c9c",
           "parent_note": "key name kept for mechanical harness reuse; the parent is the attempt-4 RESULT commit (not a STOP)",
           "original": p4["original"], "prior": dict(p4["prior"], attempt4={"freeze": "e2469af81772239c438fbc8c14d866bc9c5980b3",
                    "result": "63e21bea4cff4dbe168a7d9d43aa22d2ceb12c9c", "predeclaration_sha256": fsha(os.path.join(ROOT, "attempt4", "predeclaration-attempt4.json"))}),
           "candidate": {"branch": "qa/acceptance/r31-probe-d06c-rev2.2", "parent": "a05d5df3f8686df586ab198e3dbb08d961c636c4", "commit": commit,
                         "tree": git("rev-parse", "HEAD^{tree}"), "workflow_sha256": fsha(os.path.join(work, ".github/workflows/qa-r31-probe.yml")),
                         "files": files},
           "inventory": {"definitions": 274, "c1_definitions": 27, "c1_rows": 385, "retained_rows": 367, "new_rows": {P9: NEW9, P24: NEW24},
                         "mutants": 30, "invocations": 32, "c1_rows_by_definition": c1rows},
           "mutants": mut, "mc_targets": TARGET, "mc_fail_sets": mcfail, "new_row_effects": NEWF,
           "expected_sha256": {f[:-5]: fsha(os.path.join("expected", f)) for f in sorted(os.listdir("expected"))},
           "sequence": seq, "sequence_names": [x["name"] for x in seq],
           "tools": {f: fsha(os.path.join("tools", f)) for f in sorted(os.listdir("tools"))},
           "byte_identical_to_attempt4": {f: fsha(os.path.join(ROOT, "attempt4", "tools", f)) for f in ("iso3.sh", "runner2.py", "preflight3.py", "m_hist.py")},
           "outputs": ["attempt5/runs/<invocation>/", "attempt5/summary.json", "attempt5/harness.log"],
           "run_command": "cd attempt5/tools && python3 -I harness5.py <attempt-5 freeze commit>",
           "runner_exit_contract": pd["runner_exit_contract"], "stop_rule": pd["stop_rule"]}
    for f, h in pd5["byte_identical_to_attempt4"].items(): assert pd5["tools"][f] == h
    dump(pd5, "predeclaration-attempt5.json"); print("attempt-5 predeclaration: 32 invocations, 385 C-1 rows, 30 mutants")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
