"""Build the D06-C C-1 Rev2 predeclaration (static: text, hashes, counts; no project import or execution).
usage: python3 -I build_predecl2.py <workdir> <evidence-dir> <rev1-results-dir> <candidate-commit>"""
import sys, os, json, hashlib, ast, re, shutil

TOOLS = os.path.dirname(os.path.abspath(__file__))
C1 = "TestD06CControls."


def sha(b): return hashlib.sha256(b if isinstance(b, bytes) else b.encode()).hexdigest()


def fsha(p):
    with open(p, "rb") as f: return sha(f.read())


def load(p):
    with open(p, encoding="utf-8") as f: return json.load(f)


def dump(o, p):
    with open(p, "w", encoding="utf-8") as f: json.dump(o, f, indent=1, sort_keys=True)


def literal(path, name):
    with open(path, encoding="utf-8") as f: t = ast.parse(f.read())
    for n in t.body:
        if isinstance(n, ast.Assign) and n.targets[0].id == name: return ast.literal_eval(n.value)
    raise KeyError(name)


# ---- the 53 additions, exactly as named in #42 7931216234
NEW = {
 "test_c1_02_admission_each_boundary": ["B0_negative_elapsed", "B0_nan_elapsed", "B0_negative_inf_elapsed", "B0_positive_inf_elapsed",
     "B0_elapsed_over_900", "P_negative_elapsed", "P_nan_elapsed", "P_negative_inf_elapsed", "P_positive_inf_elapsed", "P_elapsed_over_900",
     "P_invalid_clock_after_safe_B0", "B0_wrong_type_clock", "P_wrong_type_clock", "B0_clock_exception"],
 "test_c1_03_k2_suppressed_unsafe_k1": ["invalid_K1_validated_isolation_fail", "invalid_K1_confirmed_browser_fact",
     "K1_confirmed_fail_item_construction_exception"],
 "test_c1_04_exception_core_preserved": ["confirmed_fail_before_construction", "known_nv_before_projection_exception",
     "verified_safe_diag_rebuild_fault", "provisional_then_verified_safe"],
 "test_c1_05_capped_fair_transport": ["proven_pre_popen_fault", "attempted_popen_raises_unknown", "deadline_both_eof_reaped"],
 "test_c1_09_parent_pipe_provenance": ["mismatch_unrelated_malformed", "entry_fail_nonnull_browser", "survivors_fail_bad_timing",
     "escaped_fail_bad_cleanup", "profile_false_bad_survivor", "cleanup_nonempty_unrelated_invalid", "adverse_count_over_cap",
     "unattributable_ctl_with_fail_entry"],
 "test_c1_15_closed_valid_states": ["invalid_item_validated_facts_fail", "invalid_item_missing_fact_nv", "launch_error_unknown_survivors_profile"],
 "test_c1_16_malformed_withheld": ["unsafe_B0_ran_P", "unverified_B0_ran_P", "noncomparable_B0_ran_P", "mismatched_K2_skip_reason",
     "safe_B0_unjustified_k1_unsafe", "B0_admission_P_wrong_reason", "invoked_pair_elapsed_over_650", "admission_refusal_elapsed_le_650",
     "invoked_pair_null_metadata", "facts_core_mismatch", "bool_fact_count", "extra_facts_key", "invalid_admission_clock_envelope"],
 "test_c1_19_control_diag_revalidation": ["raw_outer_malformed_diag", "raw_outer_nested_diag_canary", "outer_diag_revalidation_fault"],
 "test_c1_24_safety_no_go_precedence": ["invalid_confirmed_fact_malformed_projection", "invalid_unknown_fact_prior_fail"]}

ADV = ["mismatch_unrelated_malformed", "entry_fail_nonnull_browser", "survivors_fail_bad_timing", "escaped_fail_bad_cleanup",
       "profile_false_bad_survivor", "cleanup_nonempty_unrelated_invalid", "adverse_count_over_cap", "unattributable_ctl_with_fail_entry"]
B0_INV = ["B0_negative_elapsed", "B0_nan_elapsed", "B0_negative_inf_elapsed", "B0_positive_inf_elapsed", "B0_elapsed_over_900",
          "B0_wrong_type_clock", "B0_clock_exception"]
ISO = ["caps", "ns", "fds", "raw", "lookup", "conn", "local"]

# ---- statically derived per-row FAIL sets (every other row of the 27 definitions: PASS). Reasoning in the README.
MC_FAIL = {
 "MC1": {"test_c1_13_p_one_proxy_token": ["singleton_before_user_data_dir"]},
 "MC2": {"test_c1_04_exception_core_preserved": ["B0_after_core0", "B0_before_core0", "P_after_core0", "P_before_core0",
          "confirmed_fail_before_construction", "confirmed_fail_later_projection_exception", "established_fail_later_exception"],
         "test_c1_22_core_and_final_safety_matrix": ["core0_malformed_diag_independently_safe"]},
 "MC3": {"test_c1_06_all_preconditions": ["pre_nonbrowser_after"]},
 "MC4": {"test_c1_05_capped_fair_transport": ["stderr_flood", "stderr_saturating"]},
 "MC5": {"test_c1_02_admission_each_boundary": ["P_650.000001", "late_after_initial"],
         "test_c1_15_closed_valid_states": ["k2_admission_skip"],
         "test_c1_22_core_and_final_safety_matrix": ["core0_malformed_diag_independently_safe"],
         "test_c1_24_safety_no_go_precedence": ["safe_noncomparable"]},
 "MC6": {"test_c1_02_admission_each_boundary": ["B0_650.000001"] + B0_INV,
         "test_c1_03_k2_suppressed_unsafe_k1": ["entry_unverified", "invalid_schema", "isolation_fail", "pipe_mismatch", "post_attempt_exception",
          "prelaunch_exception", "transport_error", "unavailable_provenance", "unsafe_cleanup", "invalid_K1_validated_isolation_fail",
          "invalid_K1_confirmed_browser_fact", "K1_confirmed_fail_item_construction_exception"],
         "test_c1_04_exception_core_preserved": ["B0_after_core0", "B0_after_core1", "B0_after_core2", "B0_before_core0", "B0_before_core1",
          "B0_before_core2", "confirmed_fail_before_construction"],
         "test_c1_05_capped_fair_transport": ["attempted_popen_raises_unknown"],
         "test_c1_08_entry_gate": ["%s_%s" % (k, v) for k in ISO for v in ("FAIL", "UNVERIFIED")],
         "test_c1_09_parent_pipe_provenance": ["nonmatching", "unavailable"] + ADV,
         "test_c1_15_closed_valid_states": ["b0_error_postlaunch", "b0_error_prelaunch", "entry_fail", "entry_nv", "invalid_item_missing_fact_nv",
          "invalid_item_validated_facts_fail", "invalid_pipe_mismatch", "invalid_rc", "invalid_schema_unavailable", "k1_admission_skip",
          "launch_error_unknown_survivors_profile", "transport_cap", "transport_exception"],
         "test_c1_24_safety_no_go_precedence": ["actual_pipe_mismatch", "known_cleanup_failure", "known_isolation_fail", "invalid_unknown_fact_prior_fail"]},
 "MC7": {"test_c1_12_b0_argv_exact": ["matched_argv"]},
 "MC8": {"test_c1_19_control_diag_revalidation": ["malformed", "nested_canary"]},
 "MC9": {"test_c1_21_optional_key_only": ["optional_malformed", "optional_valid"],
         "test_c1_22_core_and_final_safety_matrix": ["core0_S0_td0", "core0_S1_td0", "core0_S2_td0", "core0_malformed_diag_independently_safe",
          "core0_missing_diag_independently_safe", "exception_after_launch_S2", "exception_before_launch_S0", "malformed_projection_S1",
          "malformed_projection_S2", "withheld_S0"],
         "test_c1_23_report_sanitized_only": ["local_projection_exception", "malformed_projection", "valid_projection"],
         "test_c1_24_safety_no_go_precedence": ["actual_pipe_mismatch", "independently_safe_missing_diag", "known_cleanup_failure",
          "known_isolation_fail", "launched_safety_unknown", "unlaunched_null", "invalid_confirmed_fact_malformed_projection",
          "invalid_unknown_fact_prior_fail"],
         "test_c1_25_outer_teardown_precedence": ["td_left0_core0", "withheld_projection_td0_S1"]},
 "MC10": {"test_c1_08_entry_gate": ["%s_%s" % (k, v) for k in ISO if k != "caps" for v in ("FAIL", "UNVERIFIED")]},
 "MC11": {"test_c1_03_k2_suppressed_unsafe_k1": ["K1_confirmed_fail_item_construction_exception"],
          "test_c1_04_exception_core_preserved": ["confirmed_fail_before_construction"]},
 "MC12": {"test_c1_16_malformed_withheld": ["B0_admission_P_wrong_reason", "admission_refusal_elapsed_le_650", "invalid_admission_clock_envelope",
          "invoked_pair_elapsed_over_650", "invoked_pair_null_metadata", "mismatched_K2_skip_reason", "noncomparable_B0_ran_P",
          "safe_B0_unjustified_k1_unsafe", "unsafe_B0_ran_P", "unverified_B0_ran_P"]},
 "MC13": {"test_c1_05_capped_fair_transport": ["deadline_before_read", "escaped_writer"]},
 "MC14": {"test_c1_19_control_diag_revalidation": ["raw_outer_malformed_diag", "raw_outer_nested_diag_canary"]}}
MC_TARGET = {"MC1": "test_c1_13_p_one_proxy_token", "MC2": "test_c1_22_core_and_final_safety_matrix", "MC3": "test_c1_06_all_preconditions",
             "MC4": "test_c1_05_capped_fair_transport", "MC5": "test_c1_02_admission_each_boundary", "MC6": "test_c1_03_k2_suppressed_unsafe_k1",
             "MC7": "test_c1_12_b0_argv_exact", "MC8": "test_c1_19_control_diag_revalidation", "MC9": "test_c1_21_optional_key_only",
             "MC10": "test_c1_08_entry_gate", "MC11": "test_c1_04_exception_core_preserved", "MC12": "test_c1_16_malformed_withheld",
             "MC13": "test_c1_05_capped_fair_transport", "MC14": "test_c1_19_control_diag_revalidation"}
MC_ROW = {"MC11": "confirmed_fail_before_construction", "MC12": "unsafe_B0_ran_P", "MC13": "escaped_writer", "MC14": "raw_outer_malformed_diag"}


def main(work, ev, rev1, commit):
    acc = os.path.join(work, "acceptance"); os.makedirs(os.path.join(ev, "expected"), exist_ok=True)
    os.makedirs(os.path.join(ev, "mutants"), exist_ok=True)
    cand = load(os.path.join(rev1, "candidate-274.json")); base = load(os.path.join(rev1, "baseline-rev33-probe-274.json"))
    # ---- static inventory of the Rev2 tests (AST only)
    with open(os.path.join(acc, "test_r31.py"), encoding="utf-8") as f: tsrc = f.read()
    t = ast.parse(tsrc)
    defs = ["%s.%s" % (c.name, x.name) for c in t.body if isinstance(c, ast.ClassDef) for x in c.body
            if isinstance(x, ast.FunctionDef) and x.name.startswith("test")]
    assert len(defs) == 274 and sorted(defs) == sorted(cand["definitions"]), "definition inventory"
    counts = {}
    for c in t.body:
        if isinstance(c, ast.ClassDef) and c.name == "TestD06CControls":
            for x in c.body:
                if isinstance(x, ast.FunctionDef) and x.name.startswith("test"):
                    for n in ast.walk(x):
                        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "table": counts[x.name] = n.args[1].value
    rows314 = {d[len(C1):]: sorted(v) for d, v in cand["rows"].items() if d.startswith(C1)}
    c1rows = {m: sorted(rows314.get(m, []) + NEW.get(m, [])) for m in counts}
    for m, n in counts.items():
        assert len(c1rows[m]) == n == len(set(c1rows[m])), (m, len(c1rows[m]), n)
        for rid in NEW.get(m, []):
            assert ('"%s"' % rid) in tsrc or rid in B0_INV + ["P_negative_elapsed", "P_nan_elapsed", "P_negative_inf_elapsed",
                   "P_positive_inf_elapsed", "P_elapsed_over_900"], ("row id literal", rid)
    assert sum(len(v) for v in c1rows.values()) == 367 and sum(len(v) for v in rows314.values()) == 314
    nonc1 = {d: v for d, v in cand["rows"].items() if not d.startswith(C1)}
    for mc, sets in MC_FAIL.items():
        for m, rs in sets.items():
            for rid in rs: assert rid in c1rows[m], (mc, m, rid)
    # ---- expected records
    seq = []
    def expect(name, defs_, rows_, ran): dump({"definitions": defs_, "rows": rows_, "ran": ran}, os.path.join(ev, "expected", name + ".json"))
    rows_c = {d: {k: ["PASS", None] for k in v} for d, v in nonc1.items()}
    rows_c.update({C1 + m: {k: ["PASS", None] for k in rs} for m, rs in c1rows.items()})
    expect("candidate", {d: "PASS" for d in defs}, rows_c, 274)
    rows_b = {d: {k: [v[0], v[1] if k == "<definition>" else None] for k, v in rr.items()} for d, rr in base["rows"].items()}
    expect("baseline", dict(base["definitions"]), rows_b, 274)
    probe = open(os.path.join(acc, "r31_probe.py"), encoding="utf-8").read()
    pin = os.path.join(ev, "pinned-rev33-r31_probe.py")
    seq.append({"name": "candidate", "probe": "candidate", "probe_sha256": sha(probe), "selection": []})
    seq.append({"name": "baseline", "probe": "pinned_rev33", "probe_sha256": fsha(pin), "selection": []})
    MC = literal(os.path.join(TOOLS, "muts2.py"), "MC"); M = literal(os.path.join(TOOLS, "m_hist.py"), "MUT")
    NAMED = literal(os.path.join(TOOLS, "m_hist.py"), "NAMED"); FULL = literal(os.path.join(TOOLS, "m_hist.py"), "FULL")
    D06A = ["D06A_TA1_Drain", "D06A_TA2_Classify", "D06A_TA3_Invariants", "D06A_TA4_Signals", "D06A_TA5_Report", "D06A_TA6_Cleanup"]
    mut = {}
    for group in (MC, M):
        for n, edits in group.items():
            s = probe
            for a, b in edits:
                assert s.count(a) == 1, ("anchor", n, s.count(a)); s = s.replace(a, b)
            with open(os.path.join(ev, "mutants", n + ".py"), "w", encoding="utf-8") as f: f.write(s)
            mut[n] = {"sha256": sha(s), "edits": edits}
    for n in MC:
        fail = MC_FAIL[n]; d_ = {C1 + m: ("FAIL" if m in fail else "PASS") for m in counts}
        r_ = {C1 + m: {k: [("FAIL" if k in fail.get(m, []) else "PASS"), None] for k in rs} for m, rs in c1rows.items()}
        assert MC_TARGET[n] in fail, n
        if n in MC_ROW: assert MC_ROW[n] in fail[MC_TARGET[n]], n
        expect(n, d_, r_, 27); seq.append({"name": n, "probe": n, "probe_sha256": mut[n]["sha256"], "selection": ["TestD06CControls"]})
    for n in M:
        r = load(os.path.join(rev1, "mutation-%s.json" % n))
        expect(n, dict(r["definitions"]), {d: {k: [v[0], None] for k, v in rr.items()} for d, rr in r["rows"].items()}, r["ran"])
        seq.append({"name": n, "probe": n, "probe_sha256": mut[n]["sha256"], "selection": D06A if n in FULL else NAMED[n]})
    files = {f: fsha(os.path.join(acc, f)) for f in ("r31_probe.py", "test_r31.py", "r31_netlink.py", "r31_fetch.py")}
    tools = {f: fsha(os.path.join(TOOLS, f)) for f in ("runner2.py", "preflight2.py", "iso2.sh", "harness2.py", "muts2.py", "m_hist.py",
                                                         "build_predecl2.py", "patch_probe_rev2.py", "patch_tests_rev2.py")}
    pd = {"title": "D06-C C-1 Rev2 predeclaration (strict Option A: written before ANY project test execution or import)",
          "candidate": {"branch": "qa/acceptance/r31-probe-d06c-rev2", "parent": "f1015303ff2534d19a510450ef9c2b5c4f7260bb",
                        "commit": commit, "workdir": work, "files": files},
          "tools": tools, "mutants": mut, "mc_targets": {n: [MC_TARGET[n], MC_ROW.get(n)] for n in MC},
          "expected_sha256": {f[:-5]: fsha(os.path.join(ev, "expected", f)) for f in sorted(os.listdir(os.path.join(ev, "expected")))},
          "sequence": seq, "row_inventory": {"definitions": 274, "c1_definitions": 27, "c1_rows": 367, "retained_rev1_rows": 314,
                                             "new_rows": NEW, "c1_rows_by_definition": {m: c1rows[m] for m in sorted(c1rows)}},
          "runner_exit_contract": {"0": "structured record written (not a test verdict)", "3": "runner failure", "4": "isolation preflight failed (runner not started)",
                                   "5": "wrapper error"},
          "stop_rule": "After EACH invocation the harness compares exit, preflight, stderr (must be empty), warnings (must be none), duplicate/missing/"
                       "unexpected definitions and rows, every status, the predeclared need() details and the raw clean checks with this file; "
                       "the FIRST difference stops the sequence (no next invocation, no repair, rerun or reclassification) and is reported."}
    dump(pd, os.path.join(ev, "predeclaration-c1-rev2.json"))
    print("predeclaration written:", len(seq), "invocations; c1 rows 367; mutants", len(mut))


if __name__ == "__main__":
    main(*sys.argv[1:5])
