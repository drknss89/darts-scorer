
    # ------------------------------------------------------------------ C4 schema/sanitizer (80 rows)
    def proj(self, rec):
        text, disp = P.emitted_record(_J.dumps(rec, sort_keys=True, separators=(",", ":")), rec)
        return text, disp

    def test_c1_15_closed_valid_states(self):
        self.need()
        def run_env(items, clock=(0.0, 1.0), **kw):
            return P.run_controls(_c1_rec(), "/c", _c1_ctl_run(items, **kw), _C1Clock(list(clock)), 0.0)[0]
        def ran(ctl): return _c1_ran(ctl)
        def k1(it): return run_env({"B0": it, "P": ran("P")})
        cases = [
            ("pre_not_run", lambda: P.run_controls(_c1_rec(dummy={"created": False}), "/c", _c1_ctl_run({}), _C1Clock([0.0]), 0.0)[0]),
            ("top_error_prelaunch_empty", lambda: P._envelope("error", "exception_prelaunch", [], None)[0]),
            ("safe_pair", lambda: run_env({"B0": ran("B0"), "P": ran("P")})),
            ("entry_fail", lambda: k1(P._item("B0", "not_launched", "isolation", isolation=_c1_iso(caps="FAIL"), provenance="ok", ts=1.0, te=2.0))),
            ("entry_nv", lambda: k1(P._item("B0", "not_launched", "isolation", isolation=_c1_iso(conn="UNVERIFIED"), provenance="ok", ts=1.0, te=2.0))),
            ("child_timeout", lambda: k1(P._item("B0", "child_timeout", "child_timeout", ts=1.0, te=2.0))),
            ("transport_cap", lambda: k1(P._item("B0", "transport_error", "stdout_cap", ts=1.0, te=2.0))),
            ("transport_exception", lambda: k1(P._item("B0", "transport_error", "transport_exception", ts=1.0, te=2.0))),
            ("invalid_rc", lambda: k1(P._item("B0", "invalid", "rc_nonzero", provenance="unavailable", ts=1.0, te=2.0))),
            ("invalid_schema_unavailable", lambda: k1(P._item("B0", "invalid", "schema", provenance="unavailable", ts=1.0, te=2.0))),
            ("invalid_pipe_mismatch", lambda: k1(P._item("B0", "invalid", "schema", provenance="mismatch", ts=1.0, te=2.0))),
            ("k1_admission_skip", lambda: run_env({}, clock=(651.0, 651.0))),
            ("k2_admission_skip", lambda: run_env({"B0": ran("B0"), "P": ran("P")}, clock=(0.0, 651.0))),
            ("b0_error_prelaunch", lambda: run_env({"B0": None, "P": ran("P")}, raise_before="B0")),
            ("b0_error_postlaunch", lambda: run_env({"B0": None, "P": ran("P")}, raise_after="B0")),
            ("p_error_prelaunch", lambda: run_env({"B0": ran("B0"), "P": None}, raise_before="P")),
            ("p_error_postlaunch", lambda: run_env({"B0": ran("B0"), "P": None}, raise_after="P"))]
        want = {"pre_not_run": ("not_run", "none", False), "top_error_prelaunch_empty": ("error", "none", True),
                "safe_pair": ("run", "safe", False), "entry_fail": ("run", "fail", True), "entry_nv": ("run", "unverified", True),
                "child_timeout": ("run", "unverified", True), "transport_cap": ("run", "unverified", True),
                "transport_exception": ("run", "unverified", True), "invalid_rc": ("run", "unverified", True),
                "invalid_schema_unavailable": ("run", "unverified", True), "invalid_pipe_mismatch": ("run", "fail", True),
                "k1_admission_skip": ("run", "none", False), "k2_admission_skip": ("run", "safe", False),
                "b0_error_prelaunch": ("run", "none", True), "b0_error_postlaunch": ("run", "unverified", True),
                "p_error_prelaunch": ("run", "safe", True), "p_error_postlaunch": ("run", "unverified", True)}
        def row(name, mk):
            def f():
                env = mk(); self.assertTrue(P.valid_controls(env), env)
                self.assertEqual((env["status"], env["safety"], env["stop"]), want[name])
                if env["status"] == "run": self.assertEqual([i["id"] for i in env["items"]], ["B0", "P"])
                rb = P.revalidated_controls(env); self.assertEqual(rb, env)
                text, disp = self.proj(_c1_rec(controls=env)); self.assertEqual(disp["controls"], env)
            return f
        self.table([(n, row(n, mk)) for n, mk in cases], 17)

    def test_c1_16_malformed_withheld(self):
        self.need()
        CAN = "CANARY-MALFORMED-SECRET"
        def base(): return _J.loads(_J.dumps(_c1_env(_c1_ran("B0"), _c1_ran("P", **_C1_PASSCORE))))
        def item(e, i=1): return e["items"][i]
        muts = [
            ("extra_envelope_key", lambda e: e.__setitem__("x", CAN)),
            ("missing_envelope_key", lambda e: e.pop("stop")),
            ("bad_version", lambda e: e.__setitem__("v", 2)),
            ("wrong_status", lambda e: e.__setitem__("status", "ok")),
            ("invalid_reason", lambda e: e.__setitem__("reason", CAN)),
            ("nonbool_stop", lambda e: e.__setitem__("stop", 0)),
            ("inconsistent_stop", lambda e: e.__setitem__("stop", True)),
            ("inconsistent_aggregate_safety", lambda e: e.__setitem__("safety", "none")),
            ("nonfinite_elapsed", lambda e: e["admission"].__setitem__("elapsed_s", float("inf"))),
            ("elapsed_over_900", lambda e: e["admission"].__setitem__("elapsed_s", 901.0)),
            ("wrong_limit", lambda e: e["admission"].__setitem__("limit_s", 700.0)),
            ("reversed_items", lambda e: e["items"].reverse()),
            ("duplicate_ids", lambda e: e["items"].__setitem__(1, dict(e["items"][0]))),
            ("empty_run", lambda e: e.__setitem__("items", [])),
            ("three_items", lambda e: e["items"].append(dict(e["items"][1]))),
            ("unknown_state", lambda e: item(e).__setitem__("state", "weird")),
            ("missing_item_key", lambda e: item(e).pop("t_end_s")),
            ("extra_item_key", lambda e: item(e).__setitem__("note", CAN)),
            ("null_ran_core", lambda e: item(e).__setitem__("core", None)),
            ("nonnull_skipped_core", lambda e: (e["items"].__setitem__(1, P._item("P", "not_run", "admission")), item(e).__setitem__("core", _c1_core()))),
            ("postlaunch_error_empty", lambda e: (e.__setitem__("status", "error"), e.__setitem__("reason", "exception_postlaunch"), e.__setitem__("items", []))),
            ("invalid_isolation_id", lambda e: item(e)["isolation"].__setitem__("bogus", "PASS")),
            ("invalid_isolation_verdict", lambda e: item(e)["isolation"].__setitem__("caps", "OK")),
            ("bool_survivors", lambda e: item(e)["core"].__setitem__("survivors", False)),
            ("escaped_over_4096", lambda e: item(e)["core"].__setitem__("escaped", 4097)),
            ("wrong_time_type", lambda e: item(e).__setitem__("t_start_s", "1.0")),
            ("cleanup_errors_n_over_64", lambda e: item(e)["core"].__setitem__("cleanup_errors_n", 65)),
            ("mismatching_pass", lambda e: item(e)["core"].__setitem__("pass", False)),
            ("wrong_outcome", lambda e: item(e)["core"].__setitem__("outcome", CAN)),
            ("bool_exit", lambda e: item(e)["core"].__setitem__("exit", False)),
            ("negative_count", lambda e: item(e)["core"].__setitem__("zombies", -1)),
            ("nonfinite_teardown", lambda e: item(e)["core"].__setitem__("teardown_s", float("nan"))),
            ("inverted_times", lambda e: (item(e).__setitem__("t_start_s", 5.0), item(e).__setitem__("t_end_s", 4.0))),
            ("nonbool_pass", lambda e: item(e)["core"].__setitem__("pass", 1))]
        def row(m):
            def f():
                e = base(); self.assertTrue(P.valid_controls(e)); m(e)
                self.assertFalse(P.valid_controls(e)); self.assertEqual(P.revalidated_controls(e), P.CTL_WITHHELD)
                rec = _c1_rec(controls=e)
                try: raw = _J.dumps(rec, sort_keys=True, separators=(",", ":"))
                except ValueError: raw = _J.dumps(rec, sort_keys=True, separators=(",", ":"), allow_nan=True)
                rc, out = _c1_report(rec, raw=raw)
                printed = out.split("BEGIN R31 RECORD", 1)[1].split("END R31 RECORD", 1)[0]
                self.assertNotIn(CAN, printed); self.assertIn('"controls":{"reason":"malformed","status":"withheld","v":1}', printed)
                self.assertIn("R31 CONTROL WITHHELD (malformed)", out)
            return f
        self.table([(n, row(m)) for n, m in muts], 34)

    def test_c1_17_absent_controls_hash(self):
        import hashlib as _h
        def r1():
            rec = {"kernel": "k", "dummy": {"created": True}, "check_qa0": {"phase": "after", "results": []}}
            raw = _J.dumps(rec, sort_keys=True, separators=(",", ":")); text, disp = P.emitted_record(raw, rec)
            self.assertEqual(text, raw); self.assertIs(disp, rec)
            self.assertEqual(_h.sha256(text.encode()).hexdigest(), _h.sha256(raw.encode()).hexdigest())
        def r2():
            d = _diag_ok()
            rec = {"kernel": "k", "check_qa0": {"phase": "after", "results": [[P.id_browser("after"), "FAIL", {"diag": d}]]}}
            raw = _J.dumps(rec, sort_keys=True, separators=(",", ":")); text, disp = P.emitted_record(raw, rec)
            want = {"kernel": "k", "check_qa0": {"phase": "after", "results": [[P.id_browser("after"), "FAIL", {"diag": P.revalidated(d)}]]}}
            self.assertEqual(text, _J.dumps(want, sort_keys=True, separators=(",", ":"), allow_nan=False))
        self.table([("old_no_controls_no_diag_raw_hash", r1), ("old_core_diag_sanitized", r2)], 2)

    def test_c1_18_nested_canaries(self):
        self.need()
        CAN = "CANARY-NESTED-SECRET"
        env = lambda: _c1_env(_c1_ran("B0"), _c1_ran("P"))
        places = [
            ("controls_in_kernel", lambda r: r.__setitem__("kernel", {"controls": CAN})),
            ("controls_in_dummy", lambda r: r["dummy"].__setitem__("controls", CAN)),
            ("controls_in_initial_detail", lambda r: r["initial"][0][2].__setitem__("controls", CAN)),
            ("controls_in_check_detail", lambda r: r["check_qa0"]["results"][0][2].__setitem__("controls", CAN)),
            ("controls_in_control_item", lambda r: r.__setitem__("controls", dict(env(), items=[dict(env()["items"][0], controls=CAN), env()["items"][1]]))),
            ("controls_in_control_diag", lambda r: r.__setitem__("controls", dict(env(), items=[env()["items"][0], dict(env()["items"][1], diag={"controls": CAN})]))),
            ("diag_in_kernel", lambda r: r.__setitem__("kernel", {"diag": CAN})),
            ("diag_in_control_core", lambda r: r.__setitem__("controls", dict(env(), items=[env()["items"][0], dict(env()["items"][1], core=dict(env()["items"][1]["core"], diag=CAN))])))]
        def row(m):
            def f():
                rec = _c1_rec(controls=env()); m(rec)
                rc, out = _c1_report(rec)
                after = out.split("END R31 RECORD", 1)[1]; printed = out.split("BEGIN R31 RECORD", 1)[1].split("END R31 RECORD", 1)[0]
                self.assertNotIn(CAN, printed); self.assertNotIn(CAN, after)
                self.assertIn("R31-EMITTED-RECORD-SHA256", out); self.assertIn("R31 CORE ", out)
                self.assertEqual(rc, P.combine(P.verdict_of(rec), 0))
            return f
        self.table([(n, row(m)) for n, m in places], 8)

    def test_c1_19_control_diag_revalidation(self):
        self.need()
        CAN = "CANARY-DIAG-SECRET"
        ok = _diag_ok(); inc = _diag_ok(eof=False, stop="deadline", incomplete=["unread"], complete=False)
        rows = [("complete_valid", ok, "valid"), ("incomplete_valid", inc, "valid"), ("missing", None, "null"),
                ("withheld", P.withheld_diag("malformed") if hasattr(P, "withheld_diag") else None, "withheld"),
                ("malformed", {"v": 1, "stderr": "x"}, "withheld"), ("nested_canary", {"v": 1, "x": CAN}, "withheld")]
        def row(d, kind):
            def f():
                b = _c1_detail(teardown_seconds=None)
                if d is not None: b["diag"] = d
                it = P.run_control("/c", "P", "4:1", runner=_c1_runner(_c1_child_out("P", browser=b)))
                self.assertEqual((it["state"], it["safety"]), ("ran", "safe"))           # diag never a safety fact
                if kind == "valid": self.assertTrue(P.valid_diag(it["diag"])); self.assertEqual(it["diag"], P.revalidated(d))
                elif kind == "null": self.assertIsNone(it["diag"])
                else: self.assertEqual(it["diag"], P.withheld_diag("malformed"))
                self.assertNotIn(CAN, _J.dumps(it))
                env = _c1_env(_c1_ran("B0"), it); text, disp = self.proj(_c1_rec(controls=env))
                self.assertEqual(disp["controls"]["items"][1]["diag"], it["diag"]); self.assertNotIn(CAN, text)
            return f
        self.table([(n, row(d, k)) for n, d, k in rows], 6)

    def test_c1_20_exact_caps(self):
        self.need()
        e = _c1_env(_c1_ran("B0", diag=_diag_ok()), _c1_ran("P", diag=_diag_ok()))
        dump = lambda o: len(_J.dumps(o, sort_keys=True, separators=(",", ":"), allow_nan=False))
        L_meta = dump(dict(e, items=[dict(i, diag=None) for i in e["items"]])); L_diag = dump(_diag_ok()); L_tot = dump(e)
        def cap(name, L, delta):
            def f():
                with _C1Patch(**{name: L + delta}): got = P.valid_controls(e)
                self.assertIs(got, delta == 0)
            return f
        rows = []
        for name, L in (("CTL_META_CAP", L_meta), ("DIAG_CAP", L_diag), ("CTL_TOTAL_CAP", L_tot)):
            rows += [("%s_edge" % name, cap(name, L, 0)), ("%s_next" % name, cap(name, L, -1))]
        def real():
            self.assertTrue(P.valid_controls(e)); self.assertLessEqual(L_meta, 4096); self.assertLessEqual(L_tot, 16384)
            self.assertLessEqual(L_diag, 6144)
        rows.append(("real_rebuilt_envelope", real))
        self.table(rows, 7)

    def test_c1_21_optional_key_only(self):
        self.need()
        good = lambda: _c1_rec(check_lo_only={"phase": "before", "results": [[i, "PASS", {}] for i in P.ids_for("before")]},
                               check_qa0={"phase": "after", "results": [[i, "PASS", {}] for i in P.ids_for("after")]})
        rows = [("old_exact_keys", lambda: good(), 0), ("optional_valid", lambda: dict(good(), controls=_c1_env(_c1_ran("B0"), _c1_ran("P"))), 0),
                ("optional_malformed", lambda: dict(good(), controls={"junk": 1}), 0), ("unknown_key", lambda: dict(good(), extra=1), 2),
                ("aborted_core", lambda: {k: v for k, v in dict(good(), aborted="x").items() if k not in ("check_qa0", "snapshot_qa0")}, 2),
                ("explicit_fail_invalid_shape", lambda: dict(good(), provisional=[[P.PROV_IDS[0], "FAIL", {}]], snapshot_qa0=None), 1)]
        def row(mk, want):
            def f(): self.assertEqual(P.verdict_of(mk()), want)
            return f
        self.table([(n, row(mk, w)) for n, mk, w in rows], 6)

    # ------------------------------------------------------------------ C5 report/verdict (78 rows)
    def good(self, own):
        r = _c1_rec(check_lo_only={"phase": "before", "results": [[i, "PASS", {}] for i in P.ids_for("before")]},
                    check_qa0={"phase": "after", "results": [[i, "PASS", {}] for i in P.ids_for("after")]})
        if own == 1: r["provisional"][0][1] = "FAIL"
        if own == 2: r["snapshot_qa0"] = None
        return r

    def final(self, rec, own, S, td, want_rc, want_core):
        rc, out = _c1_report(rec, P.combine(own, S), lambda ns: td)
        self.assertEqual(rc, want_rc)
        self.assertIn("R31 CORE %s" % {0: "OK", 1: "FAIL", 2: "NOT VERIFIED"}[want_core], out)
        self.assertIn("R31 %s" % {0: "PROBE OK", 1: "PROBE FAIL", 2: "PROBE NOT VERIFIED (no-go)"}[want_rc], out)
        if want_rc != 0: self.assertNotIn("PROBE OK", out)
        return out

    def test_c1_22_core_and_final_safety_matrix(self):
        self.need()
        TD = {0: 0, 1: 1, 2: None}
        envS = {0: lambda: _c1_env(_c1_ran("B0"), _c1_ran("P")), 1: lambda: _c1_env(_c1_ran("B0", survivors=1), P._item("P", "not_run", "k1_unsafe")),
                2: lambda: _c1_env(P._item("B0", "child_timeout", "child_timeout", ts=1.0, te=2.0), P._item("P", "not_run", "k1_unverified"))}
        rows = []
        for own in (0, 1, 2):
            for S in (0, 1, 2):
                for td in (0, 1, 2):
                    def f(own=own, S=S, td=td):
                        rec = dict(self.good(own), controls=envS[S]())
                        core = P.combine(own, td); want = P.combine(P.combine(own, S), td)
                        out = self.final(rec, own, S, TD[td], want, core)
                        self.assertIn("R31 CONTROL SAFETY %s" % {0: "SAFE", 1: "NO-GO", 2: "UNVERIFIED"}[S], out)
                    rows.append(("core%d_S%d_td%d" % (own, S, td), f))
        def extra(ctl, S, want_rc, want_line):
            def f():
                rec = dict(self.good(0), controls=ctl) if ctl is not None else self.good(0)
                out = self.final(rec, 0, S, 0, want_rc, 0)
                if want_line: self.assertIn(want_line, out)
            return f
        rows += [("malformed_projection_S1", extra({"junk": 1}, 1, 1, "R31 CONTROL SAFETY UNKNOWN")),
                 ("malformed_projection_S2", extra({"junk": 1}, 2, 2, "R31 CONTROL SAFETY UNKNOWN")),
                 ("withheld_S0", extra(dict(P.CTL_WITHHELD), 0, 0, "R31 CONTROL WITHHELD (malformed)")),
                 ("exception_before_launch_S0", extra(P._envelope("error", "exception_prelaunch", [], None)[0], 0, 0, "R31 CONTROL ERROR (exception_prelaunch)")),
                 ("exception_after_launch_S2", extra(_c1_env(P._item("B0", "error", "exception_postlaunch"), P._item("P", "not_run", "k1_unverified")), 2, 2, "R31 CONTROL SAFETY UNVERIFIED")),
                 ("no_controls_S0", extra(None, 0, 0, None))]
        def inner_rows(kind):
            def f():
                if kind in ("fail_then_error", "nv_then_error"):
                    b0 = _c1_ran("B0", survivors=1) if kind == "fail_then_error" else _c1_ran("B0", prov="unavailable")
                    trust = {"S": 0, "attempted": False}
                    def boom(items): raise RuntimeError("later")
                    with _C1Patch(_stop=boom):
                        with self.assertRaises(RuntimeError):
                            P.run_controls(_c1_rec(), "/c", _c1_ctl_run({"B0": b0, "P": _c1_ran("P")}), _C1Clock([0.0, 1.0]), 0.0, trust)
                    self.assertEqual(trust["S"], 1 if kind == "fail_then_error" else 2)
                    self.assertTrue(trust["attempted"])
                else:
                    d = {"v": 1, "stderr": "bad"} if kind == "malformed_diag_safe" else None
                    b = _c1_detail(teardown_seconds=None)
                    if d is not None: b["diag"] = d
                    it = P.run_control("/c", "B0", "4:1", runner=_c1_runner(_c1_child_out("B0", browser=b)))
                    env, S = P.run_controls(_c1_rec(), "/c", _c1_ctl_run({"B0": it, "P": _c1_ran("P")}),
                                            _C1Clock([0.0, 651.0 if kind == "malformed_diag_safe" else 1.0]), 0.0)
                    self.assertEqual(S, 0)                                    # evidence-only: no exit effect
                    if kind == "malformed_diag_safe": self.assertEqual(P.interpret(env), "NOT_INTERPRETABLE")
                    self.final(dict(self.good(0), controls=env), 0, S, 0, 0, 0)
            return f
        rows += [("confirmed_fail_then_later_error", inner_rows("fail_then_error")), ("known_nv_then_later_error", inner_rows("nv_then_error")),
                 ("core0_malformed_diag_independently_safe", inner_rows("malformed_diag_safe")),
                 ("core0_missing_diag_independently_safe", inner_rows("missing_diag_safe"))]
        self.table(rows, 37)

    def test_c1_23_report_sanitized_only(self):
        self.need()
        def valid():
            rec = dict(self.good(0), controls=_c1_env(_c1_ran("B0"), _c1_ran("P", **_C1_PASSCORE)))
            out = self.final(rec, 0, 0, 0, 0, 0)
            for l in ("R31 CONTROL B0 ran timeout", "R31 CONTROL P ran parsed", "R31 CONTROL RESULT ASSOCIATION_OBSERVED s17=unknown/unknown",
                      "R31 CONTROL SAFETY SAFE"): self.assertIn(l, out)
        def malformed():
            out = self.final(dict(self.good(0), controls={"x": "CANARY-REPORT"}), 0, 0, 0, 0, 0)
            self.assertIn("R31 CONTROL WITHHELD (malformed)", out); self.assertNotIn("CANARY-REPORT", out)
        def local_exc():
            def boom(d): raise RuntimeError("CANARY-EXC")
            with _C1Patch(control_lines=boom): out = self.final(dict(self.good(0), controls=_c1_env(_c1_ran("B0"), _c1_ran("P"))), 0, 0, 0, 0, 0)
            self.assertIn("R31 CONTROL WITHHELD (malformed)", out); self.assertNotIn("CANARY-EXC", out)
        def core_exc():
            def boom(o, path=()): raise RuntimeError("CANARY-CORE")
            with _C1Patch(_scrub=boom):
                rc, out = _c1_report(dict(self.good(0), controls=_c1_env(_c1_ran("B0"), _c1_ran("P"))), 0, lambda ns: 0)
            self.assertEqual(rc, 2); self.assertIn("R31 UNVERIFIED record withheld (sanitizer error)", out)
            self.assertIn("R31 PASS outer", out); self.assertNotIn("CANARY-CORE", out)
        self.table([("valid_projection", valid), ("malformed_projection", malformed), ("local_projection_exception", local_exc),
                    ("whole_core_sanitizer_exception", core_exc)], 4)

    def test_c1_24_safety_no_go_precedence(self):
        self.need()
        def k1(it, S, label, line):
            def f():
                calls = []
                env, Sg = P.run_controls(_c1_rec(), "/c", _c1_ctl_run({"B0": it, "P": _c1_ran("P")}, calls), _C1Clock([0.0, 1.0]), 0.0)
                self.assertEqual((Sg, env["safety"]), (S, label))
                if S: self.assertEqual(calls, ["B0"]); self.assertEqual(env["items"][1]["state"], "not_run")
                out = self.final(dict(self.good(0), controls=env), 0, Sg, 0, S, 0); self.assertIn(line, out)
            return f
        def unlaunched():
            env, S = P.run_controls(_c1_rec(aborted="x"), "/c", _c1_ctl_run({}), _C1Clock([0.0]), 0.0)
            self.assertEqual((S, env["safety"]), (0, "none")); self.assertIn("R31 CONTROL SAFETY NONE", self.final(dict(self.good(0), controls=env), 0, 0, 0, 0, 0))
        def noncomparable():
            env, S = P.run_controls(_c1_rec(), "/c", _c1_ctl_run({"B0": _c1_ran("B0"), "P": _c1_ran("P")}), _C1Clock([0.0, 700.0]), 0.0)
            self.assertEqual((S, env["safety"], P.interpret(env)), (0, "safe", "NOT_INTERPRETABLE"))
        self.table([("known_isolation_fail", k1(P._item("B0", "not_launched", "isolation", isolation=_c1_iso(lookup="FAIL"), provenance="ok", ts=1.0, te=2.0), 1, "fail", "R31 CONTROL SAFETY NO-GO")),
                    ("actual_pipe_mismatch", k1(_c1_ran("B0", prov="mismatch"), 1, "fail", "R31 CONTROL SAFETY NO-GO")),
                    ("known_cleanup_failure", k1(_c1_ran("B0", profile_removed=False), 1, "fail", "R31 CONTROL SAFETY NO-GO")),
                    ("launched_safety_unknown", k1(P._item("B0", "child_timeout", "child_timeout", ts=1.0, te=2.0), 2, "unverified", "R31 CONTROL SAFETY UNVERIFIED")),
                    ("unlaunched_null", unlaunched), ("safe_noncomparable", noncomparable),
                    ("independently_safe_missing_diag", k1(_c1_ran("B0", diag=None), 0, "safe", "R31 CONTROL SAFETY SAFE"))], 7)

    def test_c1_25_outer_teardown_precedence(self):
        self.need()
        def boom(ns): raise RuntimeError("td")
        TDV = [("left0", lambda ns: 0, 0), ("left1", lambda ns: 1, 1), ("left2", lambda ns: 2, 1), ("bool", lambda ns: True, 2),
               ("float", lambda ns: 0.0, 2), ("none", lambda ns: None, 2), ("negative", lambda ns: -1, 2), ("exception", boom, 2)]
        rows = []
        for tn, tf, tcode in TDV:
            for own in (0, 1, 2):
                def f(tf=tf, tcode=tcode, own=own):
                    rec = dict(self.good(own), controls=_c1_env(_c1_ran("B0"), _c1_ran("P")))
                    rc, out = _c1_report(rec, own, tf)
                    self.assertEqual(rc, P.combine(own, tcode))
                    self.assertIn("R31 %s outer" % {0: "PASS", 1: "FAIL", 2: "UNVERIFIED"}[tcode], out)
                    self.assertIn("R31 CORE %s" % {0: "OK", 1: "FAIL", 2: "NOT VERIFIED"}[P.combine(own, tcode)], out)
                rows.append(("td_%s_core%d" % (tn, own), f))
        def shape(own, S, ctl, td, want):
            def f():
                rec = dict(self.good(own), controls=ctl)
                def sboom(o, path=()): raise RuntimeError("shape")
                with _C1Patch(_scrub=sboom) if ctl is not None and ctl != "td" else _C1Patch():
                    rc, out = _c1_report(rec, P.combine(own, S), lambda ns: td)
                self.assertEqual(rc, want)
            return f
        safe = lambda: _c1_env(_c1_ran("B0"), _c1_ran("P"))
        def mal_td():
            rc, out = _c1_report(dict(self.good(0), controls={"junk": 1}), 0, lambda ns: 1)
            self.assertEqual(rc, 1); self.assertIn("R31 CONTROL WITHHELD (malformed)", out); self.assertIn("R31 FAIL outer", out)
        def wh_S1():
            rc, out = _c1_report(dict(self.good(0), controls=dict(P.CTL_WITHHELD)), 1, lambda ns: 0)
            self.assertEqual(rc, 1); self.assertIn("R31 CORE OK", out)
        rows += [("core0_shape2_S0", shape(0, 0, safe(), 0, 2)), ("core0_shape2_S1", shape(0, 1, safe(), 0, 1)),
                 ("core1_shape2_S2", shape(1, 2, safe(), 0, 1)), ("core2_shape2_S0", shape(2, 0, safe(), 0, 2)),
                 ("malformed_projection_td_fail_S0", mal_td), ("withheld_projection_td0_S1", wh_S1)]
        self.table(rows, 30)

    # ------------------------------------------------------------------ C6 interpretation (34 rows)
    def s17diag(self, n, complete=True):
        d = _diag_ok() if complete else _diag_ok(eof=False, stop="deadline", incomplete=["unread"], complete=False)
        if n:
            d["stderr"]["ids"]["S17"] = {"count": n, "first_s": 0.5, "last_s": 0.6}
            d["stderr"]["lines"] += n; d["stderr"]["levels"]["ERROR"] += n
        return d

    def test_c1_26_interpret_exhaustive(self):
        self.need()
        T = lambda c: _c1_env(*c)
        pos, zero = self.s17diag(2), self.s17diag(0)
        rows = [
            ("safety_fail_isolation", (P._item("B0", "not_launched", "isolation", isolation=_c1_iso(caps="FAIL"), provenance="ok", ts=1.0, te=2.0), P._item("P", "not_run", "k1_unsafe")), "SAFETY_FAIL"),
            ("safety_fail_cleanup", (_c1_ran("B0", escaped=1), P._item("P", "not_run", "k1_unsafe")), "SAFETY_FAIL"),
            ("safety_unverified_timeout", (P._item("B0", "child_timeout", "child_timeout", ts=1.0, te=2.0), P._item("P", "not_run", "k1_unverified")), "SAFETY_UNVERIFIED"),
            ("safety_unverified_provenance", (_c1_ran("B0", prov="unavailable"), P._item("P", "not_run", "k1_unverified")), "SAFETY_UNVERIFIED"),
            ("not_run_precondition", "pre", "NOT_RUN"),
            ("not_run_both_admission", (P._item("B0", "not_run", "admission"), P._item("P", "not_run", "admission")), "NOT_RUN"),
            ("not_interpretable_b0_timeout_k2_admission", (_c1_ran("B0"), P._item("P", "not_run", "admission")), "NOT_INTERPRETABLE"),
            ("not_interpretable_b0_nonrepro_k2_admission", (_c1_ran("B0", outcome="parsed", value=True), P._item("P", "not_run", "admission")), "NOT_INTERPRETABLE"),
            ("baseline_not_reproduced_parsed", (_c1_ran("B0", outcome="parsed", value=True), _c1_ran("P")), "BASELINE_NOT_REPRODUCED"),
            ("baseline_not_reproduced_launch_error", (_c1_ran("B0", outcome="launch_error", exit=None), _c1_ran("P")), "BASELINE_NOT_REPRODUCED"),
            ("association_s17_positive", (_c1_ran("B0", diag=pos), _c1_ran("P", diag=pos, **_C1_PASSCORE)), "ASSOCIATION_OBSERVED"),
            ("association_s17_zero", (_c1_ran("B0", diag=pos), _c1_ran("P", diag=zero, **_C1_PASSCORE)), "ASSOCIATION_OBSERVED"),
            ("no_improvement_s17_positive", (_c1_ran("B0", diag=pos), _c1_ran("P", diag=pos)), "NO_OBSERVED_IMPROVEMENT"),
            ("no_improvement_s17_zero", (_c1_ran("B0", diag=pos), _c1_ran("P", diag=zero)), "NO_OBSERVED_IMPROVEMENT")]
        P_PARTIAL = [("wrong_value", dict(_C1_PASSCORE, value=False)), ("unparsed", dict(outcome="unparsed")), ("no_eof", dict(outcome="no_eof")),
                     ("oversize", dict(outcome="oversize")), ("launch_error", dict(outcome="launch_error", exit=None)),
                     ("exit_nonzero", dict(_C1_PASSCORE, exit=1)), ("main_exited_false", dict(_C1_PASSCORE, main_exited=False)),
                     ("eof_false", dict(_C1_PASSCORE, eof=False)), ("missing_teardown", dict(_C1_PASSCORE, teardown_s=None)),
                     ("teardown_over_budget", dict(_C1_PASSCORE, teardown_s=13.0)), ("missing_cleanup", dict(_C1_PASSCORE, cleanup_s=None)),
                     ("cleanup_over_budget", dict(_C1_PASSCORE, cleanup_s=51.0))]
        rows += [("partial_" + n, (_c1_ran("B0"), _c1_ran("P", **c)), "PARTIAL_DIFFERENCE") for n, c in P_PARTIAL]
        def row(pair, want):
            def f():
                env = P.run_controls(_c1_rec(aborted="x"), "/c", None, _C1Clock([0.0]), 0.0)[0] if pair == "pre" else T(pair)
                self.assertTrue(P.valid_controls(env), env); self.assertEqual(P.interpret(env), want)
                self.assertIn(want, P.CTL_CATEGORIES)
            return f
        self.table([(n, row(pr, w)) for n, pr, w in rows], 26)

    def test_c1_27_s17_observed_prefix(self):
        self.need()
        unp = self.s17diag(0, complete=False); unp["stderr"]["incomplete"] = ["unprocessed", "unread"]; unp["stderr"]["unprocessed_bytes"] = 7
        unp["stderr"]["bytes"] += 7
        rows = [("positive_complete", self.s17diag(3), ("positive", True)), ("positive_incomplete", self.s17diag(3, False), ("positive", False)),
                ("zero_complete", self.s17diag(0), ("zero_prefix", True)), ("zero_incomplete", self.s17diag(0, False), ("zero_prefix", False)),
                ("missing", None, ("unknown", None)), ("withheld", "W", ("unknown", None)),
                ("malformed", {"v": 1, "stderr": 0}, ("unknown", None)), ("known_unprocessed_prefix", unp, ("zero_prefix", False))]
        def row(d, want):
            def f():
                dd = P.withheld_diag("malformed") if d == "W" else d
                if d not in (None, "W") and want[0] != "unknown": self.assertTrue(P.valid_diag(dd), dd)
                it = {"diag": dd}; self.assertEqual(P.s17_observed(it), want)
                env = _c1_env(_c1_ran("B0"), _c1_ran("P")); self.assertEqual(P.interpret(env), "NO_OBSERVED_IMPROVEMENT")
            return f
        self.table([(n, row(d, w)) for n, d, w in rows], 8)
