"""D06-C C-1 Rev2 test edits (static text edits only): 53 new rows (#42 7931216234), corrected Rev1 assertions,
5 rows pending the #27 7934246212 ruling (as proposed there). The 247 originals and the main guard are not touched."""
import sys
p = sys.argv[1]; s = open(p).read()
def rep(a, b):
    global s
    assert s.count(a) == 1, (s.count(a), a[:120]); s = s.replace(a, b)

# ---------------------------------------------------------------- module helpers (after _C1Patch)
rep('''class TestD06CControls(unittest.TestCase):
    NEED = ("CONTROLS", "control", "control_argv", "run_capped", "run_control", "run_controls", "control_preconditions",
            "valid_controls", "revalidated_controls", "interpret", "s17_observed", "control_lines", "ADMISSION_LIMIT")''',
'''class _C1RaiseClock:
    """Like _C1Clock; an exception instance in the sequence is raised instead of returned (Rev2 admission rows)."""
    def __init__(self, seq): self.seq = list(seq); self.n = 0; self.last = None
    def __call__(self):
        v = self.seq[min(self.n, len(self.seq) - 1)]; self.n += 1
        if isinstance(v, BaseException): raise v
        self.last = v; return v


def _c1_raw(obj): return (_J.dumps(obj, sort_keys=True) + "\\n").encode()


def _c1_out_obj(ctl="B0", entry_over=None, browser=None, extra=None):
    o = _J.loads(_c1_child_out(ctl, entry_over, browser)); o.update(extra or {}); return o


def _c1_real_run(outs, pipes=("pipe:[11]", "pipe:[12]")):
    """ctl_run for run_controls that goes through the REAL parent run_control (trusted report path) with a fake runner."""
    def run(chrome, ctl, userns, clock, t0, attempt):
        out = outs.get(ctl) if ctl in outs else _c1_child_out(ctl)
        return P.run_control(chrome, ctl, userns, clock=clock, t0=t0, attempt=attempt, runner=_c1_runner(out, pipes=pipes))
    return run


class TestD06CControls(unittest.TestCase):
    NEED = ("CONTROLS", "control", "control_argv", "run_capped", "run_control", "run_controls", "control_preconditions",
            "valid_controls", "revalidated_controls", "interpret", "s17_observed", "control_lines", "ADMISSION_LIMIT",
            "FACT_KEYS", "extract_facts", "facts_safety")''')

# ---------------------------------------------------------------- C1.2 +14 (and stop/validity on the retained rows)
rep('''                self.assertEqual(env["admission"], {"elapsed_s": e, "limit_s": 650.0})
                self.assertEqual(P.CHECK_TIMEOUT, 180)
            return f''', '''                self.assertEqual(env["admission"], {"elapsed_s": e, "limit_s": 650.0})
                self.assertEqual(P.CHECK_TIMEOUT, 180)
                self.assertIs(env["stop"], not admitted); self.assertTrue(P.valid_controls(env), env)
            return f''')
rep('''            self.assertEqual(env["admission"]["elapsed_s"], 654.0)
        rows.append(("late_after_initial", late))
        self.table(rows, 7)''', '''            self.assertEqual(env["admission"]["elapsed_s"], 654.0)
            self.assertIs(env["stop"], True); self.assertTrue(P.valid_controls(env), env)
        rows.append(("late_after_initial", late))
        def bad(target, v):
            def f():
                calls = []
                seq = [v, v] if target == "B0" else [0.0, v]
                env, S = P.run_controls(_c1_rec(), "/c", _c1_ctl_run(safe, calls), _C1RaiseClock(seq), 0.0)
                i = 0 if target == "B0" else 1
                self.assertEqual((env["items"][i]["state"], env["items"][i]["reason"]), ("not_run", "admission_clock"))
                self.assertEqual(calls, [] if target == "B0" else ["B0"])
                self.assertIsNone(env["admission"]); self.assertIs(env["stop"], True); self.assertEqual(S, 0)
                if target == "B0":
                    self.assertEqual(env["items"][1]["reason"], "k1_not_comparable"); self.assertEqual(env["safety"], "none")
                else:
                    self.assertEqual(env["items"][0]["safety"], "safe"); self.assertEqual(env["safety"], "safe")
                self.assertTrue(P.valid_controls(env), env); self.assertEqual(P.revalidated_controls(env), env)
            return f
        inv = [("negative_elapsed", -1.0), ("nan_elapsed", float("nan")), ("negative_inf_elapsed", float("-inf")),
               ("positive_inf_elapsed", float("inf")), ("elapsed_over_900", 900.5)]
        rows += [("%s_%s" % (t, n), bad(t, v)) for t in ("B0", "P") for n, v in inv]
        rows += [("P_invalid_clock_after_safe_B0", bad("P", RuntimeError("injected clock"))),
                 ("B0_wrong_type_clock", bad("B0", 5)), ("P_wrong_type_clock", bad("P", 5)),
                 ("B0_clock_exception", bad("B0", RuntimeError("injected clock")))]
        self.table(rows, 21)''')

# ---------------------------------------------------------------- C1.3 +3
rep('''        self.table([(n, row(k, e, r, s)) for n, k, e, r, s in cases], 12)''',
'''        def real(out, want_state, want_reason, p_reason, patch=None):
            def f():
                calls = []; run = _c1_real_run({"B0": out})
                def counted(c, ctl, *a): calls.append(ctl); return run(c, ctl, *a)
                with (patch() if patch else _C1Patch()):
                    env, S = P.run_controls(_c1_rec(), "/c", counted, _C1Clock([0.0, 1.0, 2.0]), 0.0)
                self.assertEqual((calls, S), (["B0"], 1))
                self.assertEqual((env["items"][0]["state"], env["items"][0]["reason"]), (want_state, want_reason))
                self.assertEqual((env["items"][1]["state"], env["items"][1]["reason"]), ("not_run", p_reason))
                self.assertIs(env["stop"], True); self.assertTrue(P.valid_controls(env), env)
            return f
        orig_item = P._item if hasattr(P, "_item") else None
        def ran_boom():
            def w(ctl, state, *a, **k):
                if state == "ran": raise RuntimeError("injected item construction")
                return orig_item(ctl, state, *a, **k)
            return _C1Patch(_item=w)
        extra = [("invalid_K1_validated_isolation_fail", real(_c1_child_out(entry_over={"caps": "FAIL"}), "invalid", "schema", "k1_unsafe")),
                 ("invalid_K1_confirmed_browser_fact", real(_c1_raw(_c1_out_obj(browser=_c1_detail(survivors=2), extra={"x": 1})), "invalid", "schema", "k1_unsafe")),
                 ("K1_confirmed_fail_item_construction_exception", real(_c1_child_out(browser=_c1_detail(survivors=1)), "error",
                                                                         "exception_postlaunch", "k1_unverified", ran_boom))]
        self.table([(n, row(k, e, r, s)) for n, k, e, r, s in cases] + extra, 15)''')

# ---------------------------------------------------------------- C1.4 +4
rep('''                 ("established_nv_later_projection_exception", established("nv", "projection"))]
        self.table(rows, 16)''', '''                 ("established_nv_later_projection_exception", established("nv", "projection"))]
        bad_fds = {"0": ["chr", "/dev/null rdev=1:3"], "1": "garbage", "2": ["fifo", "pipe:[12]"]}
        def real(kind):
            def f():
                ops = ops_for(0)
                if kind == "fail":
                    outs = {"B0": _c1_child_out(browser=_c1_detail(survivors=1))}
                    def boom(b): raise RuntimeError("injected normalize")
                    ctx = _C1Patch(normalize_core=boom)
                elif kind == "nv":
                    outs = {"B0": _c1_child_out(fds=bad_fds)}
                    def boom(c): raise RuntimeError("injected projection")
                    ctx = _C1Patch(revalidated_controls=boom)
                elif kind == "diag":
                    outs = {c: _c1_child_out(c, browser=_c1_detail(teardown_seconds=None, diag=_diag_ok())) for c in ("B0", "P")}
                    def boom(d): raise RuntimeError("injected diag rebuild")
                    ctx = _C1Patch(revalidated=boom)
                else:
                    outs = {c: _c1_child_out(c) for c in ("B0", "P")}; ctx = _C1Patch()
                ops.run_control = staticmethod(_c1_real_run(outs))
                with ctx: rec, rc = run_inner(ops)
                c = rec["controls"]
                if kind == "fail":
                    self.assertEqual(rc, 1); self.assertTrue(P.valid_controls(c), c)
                    self.assertEqual((c["items"][0]["state"], c["items"][0]["reason"]), ("error", "exception_postlaunch"))
                    self.assertEqual(c["items"][1]["reason"], "k1_unverified")
                elif kind == "nv":
                    self.assertEqual((rc, c), (2, P.CTL_WITHHELD))
                else:
                    self.assertEqual(rc, 0); self.assertTrue(P.valid_controls(c), c)
                    self.assertEqual([(i["state"], i["safety"]) for i in c["items"]], [("ran", "safe"), ("ran", "safe")])
                    want = P.withheld_diag("malformed") if kind == "diag" else None
                    self.assertEqual([i["diag"] for i in c["items"]], [want, want])
            return f
        rows += [("confirmed_fail_before_construction", real("fail")), ("known_nv_before_projection_exception", real("nv")),
                 ("verified_safe_diag_rebuild_fault", real("diag")), ("provisional_then_verified_safe", real("safe"))]
        self.table(rows, 20)''')

# ---------------------------------------------------------------- C1.5: corrected r5/r6/r11, +3
rep('''        def r5():
            reads = []
            clk = _C1Clock([0.0, 0.0, 0.0] + [100.0] * 50)
            def wrap(real):
                def rd(fd, n): reads.append(clk.last); return real(fd, n)
                return rd
            r, k = go(_C1FakeProc(out=b"y" * 200000, close_out=False, waits=("ok",)), timeout=1.0, clock=clk, wrap_read=wrap)
            self.assertEqual(r["state"], "timeout"); self.assertTrue(all(t < 1.0 for t in reads)); self.assertEqual(k, [signal.SIGKILL])
        def r6():
            reads = []
            def wrap(real):
                def rd(fd, n): reads.append(1); return real(fd, n)
                return rd
            r, k = go(_C1FakeProc(out=b"z" * 10, waits=("ok",)), timeout=1.0, clock=_C1Clock([0.0, 5.0, 5.0, 5.0]), wrap_read=wrap)
            self.assertEqual((r["state"], reads), ("timeout", []))''',
'''        class DetProc:                                                  # Rev2 (#42 7934857222 items 1-2): deterministic
            """No writer thread: stdout is written up front (<= one pipe buffer) and its writer is kept open or closed;
            stderr is EOF at once; wait() always reaps."""
            def __init__(self, out, close_out):
                ro, self.wo = os.pipe(); re_, we = os.pipe(); os.write(self.wo, out); os.close(we)
                if close_out: os.close(self.wo); self.wo = None
                self.stdout = _C1Wrap(ro, False); self.stderr = _C1Wrap(re_, False); self.pid = 2 ** 22 + 7
            def wait(self, timeout=None): return 0
            def finish(self):
                if self.wo is not None: os.close(self.wo); self.wo = None
                for f in (self.stdout, self.stderr): f.close()
        def phase_clock(pre, step, killed):
            """Scripted clock: the `pre` values (last one repeated) until the SIGKILL, then last + step per call."""
            st = {"n": 0, "k": 0, "last": None}
            def clk():
                if killed: st["k"] += 1; v = pre[-1] + step * st["k"]
                else: v = pre[min(st["n"], len(pre) - 1)]; st["n"] += 1
                st["last"] = v; return v
            clk.st = st; return clk
        def det(out, close_out, pre, step):
            killed, reads = [], []
            clk = phase_clock(pre, step, killed); proc = DetProc(out, close_out); so, se = proc.stdout.fileno(), proc.stderr.fileno()
            def wrap(real):
                def rd(fd, n):
                    b = real(fd, n); reads.append((fd, b, clk.st["last"], bool(killed))); return b
                return rd
            r, k = go(proc, timeout=1.0, grace=0.5, clock=clk, wrap_read=wrap, killpg=lambda: killed.append(1))
            return r, k, reads, so, se
        def r5():                                                       # Rev2 R03 (#27 7934246212 item 1, as ruled)
            r, k, reads, so, se = det(b"y" * 8192, False, [0.0, 0.0, 0.0, 0.0, 5.0], 0.2)
            pump = [x for x in reads if not x[3]]
            self.assertEqual((r["state"], k), ("transport", [signal.SIGKILL])); self.assertIn("open_writer", r["faults"])
            self.assertTrue(all(t < 1.0 for _, _, t, _ in pump))        # no pump read at/after the deadline, none in the gap before the kill
            self.assertEqual(r["out"], b"".join(b for fd, b, _, _ in pump if fd == so))   # retained = observed pump stdout only
            self.assertEqual(r["err_n"], 0)
        def r6():                                                       # Rev2 R03 (#27 7934246212 item 2, as ruled)
            r, k, reads, so, se = det(b"z" * 10, True, [0.0, 5.0], 0.01)
            self.assertEqual(([x for x in reads if not x[3]], r["out"], r["faults"], k), ([], b"", [], [signal.SIGKILL]))
            eof = {fd for fd, b, _, after in reads if after and b == b""}
            self.assertEqual(eof, {so, se}); self.assertEqual(r["state"], "timeout")     # timeout only with both EOF + reap''')
rep('''        def r11():
            t = time.monotonic()
            r, k = go(_C1FakeProc(out=b"partial", close_out=False, waits=("ok", "ok")), timeout=0.4, grace=0.2)
            self.assertEqual(r["state"], "timeout"); self.assertEqual(k, [signal.SIGKILL]); self.assertLess(time.monotonic() - t, 3.0)
        self.table([("stdout_65536", r1), ("stdout_65537", r2), ("stderr_flood", r3), ("fair_pump", r4),
                    ("deadline_before_read", r5), ("deadline_before_iteration", r6), ("stderr_saturating", r7),
                    ("kill_error", r8), ("close_error", r9), ("reap_error", r10), ("escaped_writer", r11)], 11)''',
'''        def r11():                                                      # Rev2 R03: open writer is not a plain timeout
            t = time.monotonic()
            r, k = go(_C1FakeProc(out=b"partial", close_out=False, waits=("ok", "ok")), timeout=0.4, grace=0.2)
            self.assertEqual(r["state"], "transport"); self.assertIn("open_writer", r["faults"]); self.assertEqual(k, [signal.SIGKILL])
            self.assertLess(time.monotonic() - t, 3.0)
            it = P.run_control("/c", "B0", "4:1", clock=_C1Clock([1.0, 2.0]), runner=lambda argv, attempt=None: dict(r))
            self.assertEqual((it["state"], it["reason"], it["safety"]), ("transport_error", "transport_exception", "unverified"))
        def r12():
            spy, att = [], {"popen": False}
            with self.assertRaises(P.ControlPrelaunch): P.run_capped([], popen=lambda *a, **k: spy.append(1), attempt=att)
            self.assertEqual((spy, att["popen"]), ([], False))
            it = P.run_control("/c", "B0", "4:1", clock=_C1Clock([1.0, 2.0]), runner=lambda argv, attempt=None: P.run_capped([], attempt=attempt))
            self.assertEqual((it["state"], it["reason"], it["safety"]), ("error", "exception_prelaunch", "none"))
        def r13():
            seen, att = [], {"popen": False}
            def bad(argv, **k): seen.append(list(argv)); raise OSError(errno.EAGAIN, "injected popen")
            with self.assertRaises(OSError): P.run_capped(["fake"], popen=bad, attempt=att)
            self.assertEqual((seen, att["popen"]), ([["fake"]], True))
            def run(c, ctl, u, clk, t0, a):
                return P.run_control(c, ctl, u, clock=clk, t0=t0, attempt=a,
                                     runner=lambda argv, attempt=None: P.run_capped(argv, popen=bad, attempt=attempt))
            env, S = P.run_controls(_c1_rec(), "/c", run, _C1Clock([0.0, 1.0]), 0.0)
            i0 = env["items"][0]
            self.assertEqual((i0["state"], i0["reason"], i0["safety"], S), ("error", "exception_postlaunch", "unverified", 2))
            self.assertEqual(env["items"][1]["reason"], "k1_unverified"); self.assertTrue(P.valid_controls(env), env)
        def r14():
            r, k = go(_C1FakeProc(out=b"x", waits=("hang", "ok")), timeout=0.5)
            self.assertEqual((r["state"], r["faults"], r["out"], k), ("timeout", [], b"x", [signal.SIGKILL]))
            r2, k2 = go(_C1FakeProc(out=b"x", waits=("hang", "hang")), timeout=0.5)
            self.assertEqual(r2["state"], "transport"); self.assertIn("reap", r2["faults"]); self.assertNotIn("open_writer", r2["faults"])
        self.table([("stdout_65536", r1), ("stdout_65537", r2), ("stderr_flood", r3), ("fair_pump", r4),
                    ("deadline_before_read", r5), ("deadline_before_iteration", r6), ("stderr_saturating", r7),
                    ("kill_error", r8), ("close_error", r9), ("reap_error", r10), ("escaped_writer", r11),
                    ("proven_pre_popen_fault", r12), ("attempted_popen_raises_unknown", r13), ("deadline_both_eof_reaped", r14)], 14)''')

# ---------------------------------------------------------------- C2.4 +8 (local functions only: no new class definitions)
rep('''        bad_fds = {"0": ["chr", "/dev/null rdev=1:3"], "1": "garbage", "2": ["fifo", "pipe:[12]"]}
        self.table([("matching", row(_c1_child_out(), ("pipe:[11]", "pipe:[12]"), "ok", "safe")),''',
'''        bad_fds = {"0": ["chr", "/dev/null rdev=1:3"], "1": "garbage", "2": ["fifo", "pipe:[12]"]}
        def adverse(obj, pipes, state, prov, safety, S_want, facts, withheld):
            def f():
                out = _c1_raw(obj)
                it = P.run_control("/c", "B0", "4:1", clock=_C1Clock([1.0, 2.0]), runner=_c1_runner(out, pipes=pipes))
                self.assertEqual((it["state"], it["reason"], it["provenance"], it["safety"]), (state, "schema", prov, safety))
                if facts: self.assertEqual({k: it["facts"][k] for k in facts}, facts)
                self.assertNotIn("pipe:[", _J.dumps(it))
                calls = []; run = _c1_real_run({"B0": out}, pipes)
                def counted(c, ctl, *a): calls.append(ctl); return run(c, ctl, *a)
                env, S = P.run_controls(_c1_rec(), "/c", counted, _C1Clock([0.0, 1.0, 2.0]), 0.0)
                self.assertEqual((calls, S), (["B0"], S_want))
                if withheld: self.assertFalse(P.valid_controls(env)); self.assertEqual(P.revalidated_controls(env), P.CTL_WITHHELD)
                else: self.assertTrue(P.valid_controls(env), env)
            return f
        ok, bad = ("pipe:[11]", "pipe:[12]"), ("pipe:[11]", "pipe:[99]")
        D = _c1_detail
        nulls = {k: None for k in ("isolation", "survivors", "escaped", "profile_removed", "cleanup_errors_n")}
        ADV = [
            ("mismatch_unrelated_malformed", _c1_out_obj(extra={"x": 1}), bad, "invalid", "mismatch", "fail", 1, None, False),
            ("entry_fail_nonnull_browser", _c1_out_obj(entry_over={"caps": "FAIL"}), ok, "invalid", "ok", "fail", 1,
             {"isolation": _c1_iso(caps="FAIL")}, False),
            ("survivors_fail_bad_timing", _c1_out_obj(browser=D(survivors=1, cleanup_seconds="bad")), ok, "invalid", "ok", "fail", 1,
             {"survivors": 1}, False),
            ("escaped_fail_bad_cleanup", _c1_out_obj(browser=D(escaped=2, cleanup_errors="x")), ok, "invalid", "ok", "fail", 1,
             {"escaped": 2, "cleanup_errors_n": None}, False),
            ("profile_false_bad_survivor", _c1_out_obj(browser=D(profile_removed=False, survivors="x")), ok, "invalid", "ok", "fail", 1,
             {"profile_removed": False, "survivors": None}, False),
            ("cleanup_nonempty_unrelated_invalid", _c1_out_obj(browser=D(outcome="bogus", cleanup_errors=["rm"])), ok, "invalid", "ok",
             "fail", 1, {"cleanup_errors_n": 1}, False),
            ("adverse_count_over_cap", _c1_out_obj(browser=D(survivors=5000)), ok, "invalid", "ok", "fail", 1, {"survivors": 5000}, True),
            ("unattributable_ctl_with_fail_entry", _c1_out_obj("P", entry_over={"caps": "FAIL"}), ok, "invalid", "unavailable",
             "unverified", 2, nulls, False)]
        self.table([("matching", row(_c1_child_out(), ("pipe:[11]", "pipe:[12]"), "ok", "safe")),''')
rep('''                    ("unavailable", row(_c1_child_out(fds=bad_fds), ("pipe:[11]", "pipe:[12]"), "unavailable", "unverified"))], 3)''',
'''                    ("unavailable", row(_c1_child_out(fds=bad_fds), ("pipe:[11]", "pipe:[12]"), "unavailable", "unverified"))]
                   + [(n, adverse(o, pp, st, prv, sf, S, fc, wh)) for n, o, pp, st, prv, sf, S, fc, wh in ADV], 11)''')

# ---------------------------------------------------------------- C4.1 +3 and the k2_admission_skip stop correction
rep('''            ("p_error_postlaunch", lambda: run_env({"B0": ran("B0"), "P": None}, raise_after="P"))]''',
'''            ("p_error_postlaunch", lambda: run_env({"B0": ran("B0"), "P": None}, raise_after="P")),
            ("invalid_item_validated_facts_fail", lambda: k1(P._item("B0", "invalid", "schema", provenance="ok", ts=1.0, te=2.0,
                                                                     facts=dict({k: None for k in P.FACT_KEYS}, survivors=1)))),
            ("invalid_item_missing_fact_nv", lambda: k1(P._item("B0", "invalid", "schema", provenance="ok", ts=1.0, te=2.0,
                                                                facts={"isolation": _c1_iso(), "survivors": 0, "escaped": 0,
                                                                       "profile_removed": True, "cleanup_errors_n": None}))),
            ("launch_error_unknown_survivors_profile", lambda: k1(_c1_ran("B0", outcome="launch_error", exit=None, survivors=None,
                                                                          profile_removed=None)))]''')
rep('''                "k1_admission_skip": ("run", "none", True), "k2_admission_skip": ("run", "safe", False),''',
    '''                "k1_admission_skip": ("run", "none", True), "k2_admission_skip": ("run", "safe", True),''')
rep('''                "p_error_prelaunch": ("run", "safe", True), "p_error_postlaunch": ("run", "unverified", True)}''',
    '''                "p_error_prelaunch": ("run", "safe", True), "p_error_postlaunch": ("run", "unverified", True),
                "invalid_item_validated_facts_fail": ("run", "fail", True), "invalid_item_missing_fact_nv": ("run", "unverified", True),
                "launch_error_unknown_survivors_profile": ("run", "unverified", True)}''')
rep('''        self.table([(n, row(n, mk)) for n, mk in cases], 17)''', '''        self.table([(n, row(n, mk)) for n, mk in cases], 20)''')

# ---------------------------------------------------------------- C4.2 +13
rep('''            ("nonbool_pass", lambda e: item(e)["core"].__setitem__("pass", 1))]''',
'''            ("nonbool_pass", lambda e: item(e)["core"].__setitem__("pass", 1))]
        def fix(e): e["safety"] = P.aggregate_safety(e["items"])[1]; e["stop"] = P._stop(e["items"])
        def js(x): return _J.loads(_J.dumps(x))
        def pair(b0=None, p=None, adm="keep"):
            def m(e):
                if b0 is not None: e["items"][0] = js(b0)
                if p is not None: e["items"][1] = js(p)
                if adm != "keep": e["admission"] = adm
                fix(e)
            return m
        A651 = {"elapsed_s": 651.0, "limit_s": 650.0}
        def facts_core(e): item(e)["facts"]["survivors"] = 1; item(e)["safety"] = "fail"; fix(e)
        muts += [
            ("unsafe_B0_ran_P", pair(b0=_c1_ran("B0", survivors=1))),
            ("unverified_B0_ran_P", pair(b0=_c1_ran("B0", prov="unavailable"))),
            ("noncomparable_B0_ran_P", pair(b0=P._item("B0", "error", "exception_prelaunch"))),
            ("mismatched_K2_skip_reason", pair(b0=_c1_ran("B0", survivors=1), p=P._item("P", "not_run", "k1_unverified"))),
            ("safe_B0_unjustified_k1_unsafe", pair(p=P._item("P", "not_run", "k1_unsafe"))),
            ("B0_admission_P_wrong_reason", pair(b0=P._item("B0", "not_run", "admission"), p=P._item("P", "not_run", "admission"), adm=A651)),
            ("invoked_pair_elapsed_over_650", pair(adm=A651)),
            ("admission_refusal_elapsed_le_650", pair(p=P._item("P", "not_run", "admission"))),
            ("invoked_pair_null_metadata", pair(adm=None)),
            ("facts_core_mismatch", facts_core),
            ("bool_fact_count", lambda e: item(e)["facts"].__setitem__("escaped", False)),
            ("extra_facts_key", lambda e: item(e)["facts"].__setitem__("note", CAN)),
            ("invalid_admission_clock_envelope", pair(b0=P._item("B0", "not_run", "admission_clock"), p=P._item("P", "not_run", "k1_not_comparable")))]''')
rep('''        self.table([(n, row(m)) for n, m in muts], 34)''', '''        self.table([(n, row(m)) for n, m in muts], 47)''')

# ---------------------------------------------------------------- C4.5 +3 (raw outer input, not producer-cleaned)
rep('''        self.table([(n, row(d, k)) for n, d, k in rows], 6)''', '''        def raw_outer(kind):
            def f():
                env = _c1_env(_c1_ran("B0"), _c1_ran("P", diag=_diag_ok()))
                self.assertTrue(P.valid_controls(env), env)
                raw = _J.loads(_J.dumps(env)); ctx = _C1Patch()
                if kind == "malformed": raw["items"][1]["diag"] = {"v": 1, "stderr": "x"}
                elif kind == "canary": raw["items"][1]["diag"] = {"v": 1, "x": CAN}
                else:
                    def boom(d): raise RuntimeError("injected diag rebuild")
                    ctx = _C1Patch(revalidated=boom)
                with ctx: text, disp = self.proj(_c1_rec(controls=raw))
                c = disp["controls"]
                self.assertTrue(P.valid_controls(c), c)
                self.assertEqual([i["diag"] for i in c["items"]], [None, P.withheld_diag("malformed")])
                nod = lambda x: dict(x, items=[dict(i, diag=None) for i in x["items"]])
                self.assertEqual(nod(c), nod(env)); self.assertEqual(c["safety"], env["safety"]); self.assertNotIn(CAN, text)
            return f
        self.table([(n, row(d, k)) for n, d, k in rows] + [("raw_outer_malformed_diag", raw_outer("malformed")),
                    ("raw_outer_nested_diag_canary", raw_outer("canary")), ("outer_diag_revalidation_fault", raw_outer("fault"))], 9)''')

# ---------------------------------------------------------------- C5.3 +2 (local functions only)
rep('''        self.table([("known_isolation_fail", k1(''', '''        def inv_confirmed():
            env, S = P.run_controls(_c1_rec(), "/c", _c1_real_run({"B0": _c1_child_out(browser=_c1_detail(survivors=5000))}),
                                    _C1Clock([0.0, 1.0, 2.0]), 0.0)
            self.assertEqual(S, 1); self.assertFalse(P.valid_controls(env))
            out = self.final(dict(self.good(0), controls=env), 0, S, 0, 1, 0)
            self.assertIn("R31 CONTROL WITHHELD (malformed)", out); self.assertIn("R31 CONTROL SAFETY UNKNOWN (projection withheld)", out)
        def inv_unknown():
            def run(chrome, ctl, userns, clock, t0, attempt):
                attempt["popen"] = True; attempt["report"](1, True)         # confirmed FAIL derived, then an unknown terminal item
                return P._item(ctl, "invalid", "schema", provenance="unavailable", ts=1.0, te=2.0)
            env, S = P.run_controls(_c1_rec(), "/c", run, _C1Clock([0.0, 1.0]), 0.0)
            self.assertEqual((S, env["safety"], env["items"][1]["reason"]), (1, "unverified", "k1_unverified"))
            self.assertTrue(P.valid_controls(env), env)
            out = self.final(dict(self.good(0), controls=env), 0, S, 0, 1, 0); self.assertIn("R31 CONTROL SAFETY UNVERIFIED", out)
        self.table([("known_isolation_fail", k1(''')
rep('''                    ("independently_safe_missing_diag", k1(_c1_ran("B0", diag=None), 0, "safe", "R31 CONTROL SAFETY SAFE"))], 7)''',
'''                    ("independently_safe_missing_diag", k1(_c1_ran("B0", diag=None), 0, "safe", "R31 CONTROL SAFETY SAFE")),
                    ("invalid_confirmed_fact_malformed_projection", inv_confirmed), ("invalid_unknown_fact_prior_fail", inv_unknown)], 9)''')

# ---------------------------------------------------------------- C6.1 fixtures (#27 7934246212 items 3-5; categories unchanged)
A = '{"elapsed_s": 651.0, "limit_s": P.ADMISSION_LIMIT}'
rep('''            ("not_run_both_admission", (P._item("B0", "not_run", "admission"), P._item("P", "not_run", "admission")), "NOT_RUN"),
            ("not_interpretable_b0_timeout_k2_admission", (_c1_ran("B0"), P._item("P", "not_run", "admission")), "NOT_INTERPRETABLE"),
            ("not_interpretable_b0_nonrepro_k2_admission", (_c1_ran("B0", outcome="parsed", value=True), P._item("P", "not_run", "admission")), "NOT_INTERPRETABLE"),''',
'''            ("not_run_both_admission", (P._item("B0", "not_run", "admission"), P._item("P", "not_run", "k1_not_comparable"), %s), "NOT_RUN"),
            ("not_interpretable_b0_timeout_k2_admission", (_c1_ran("B0"), P._item("P", "not_run", "admission"), %s), "NOT_INTERPRETABLE"),
            ("not_interpretable_b0_nonrepro_k2_admission", (_c1_ran("B0", outcome="parsed", value=True), P._item("P", "not_run", "admission"), %s), "NOT_INTERPRETABLE"),''' % (A, A, A))
open(p, "w").write(s); print("patched")
