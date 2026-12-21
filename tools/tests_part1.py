

# ======================================================================================================================
# R31-D06-C Stage C-1 (record-only controls B0/P). 27 definitions, 314 named fixture rows, fakes/injection only: no real
# browser, process, netlink or network. Every definition except test_c1_17 first asserts the C-1 interface explicitly,
# so against an older probe it FAILS (never ERRORs).
# ======================================================================================================================
import contextlib as _cl, io as _io, json as _J, threading as _th


def _c1_ids(phase):
    return [i for i in P.ids_for(phase) if i != P.id_browser(phase)]


def _c1_detail(outcome="timeout", **kw):
    d = {"outcome": outcome, "value": None, "exit": 0, "main_exited": False, "eof": False, "survivors": 0, "escaped": 0,
         "zombies": 11, "profile_removed": True, "cleanup_errors": [], "cleanup_seconds": 0.13}
    d.update(kw); return d


def _c1_check(phase, browser_verdict="FAIL", detail=None):
    return {"phase": phase, "results": [[i, "PASS", {}] for i in _c1_ids(phase)]
            + [[P.id_browser(phase), browser_verdict, _c1_detail() if detail is None else detail]]}


_C1_SNAP = {"links": [{"index": 1}], "addrs4": [], "addrs6": [], "routes4": [{"type": 2}], "routes6": [], "rules4": [],
            "rules6": "unsupported", "nexthops": []}


def _c1_rec(**kw):
    r = {"kernel": "k", "trusted_userns": "4:1", "pid_ns": "pid:[4026532000]", "snapshot_lo_only": dict(_C1_SNAP),
         "snapshot_qa0": dict(_C1_SNAP), "initial": [[i, "PASS", {}] for i in P.INIT_IDS],
         "dummy": {"created": True, "ipv6_disabled": True}, "provisional": [[i, "PASS", {}] for i in P.PROV_IDS],
         "check_lo_only": _c1_check("before"), "check_qa0": _c1_check("after")}
    r.update(kw); return r


def _c1_core(**kw):
    c = {"outcome": "timeout", "value": None, "exit": 0, "main_exited": False, "eof": False, "survivors": 0, "escaped": 0,
         "zombies": 11, "profile_removed": True, "cleanup_errors_n": 0, "teardown_s": None, "cleanup_s": 0.13, "pass": False}
    c.update(kw); c["pass"] = P.core_pass(c); return c


_C1_PASSCORE = dict(outcome="parsed", value=True, exit=0, main_exited=True, eof=True, teardown_s=0.5, cleanup_s=0.2)
_C1_ISO = None


def _c1_iso(**over):
    d = {k: "PASS" for k, _ in P.CTL_ISO}; d.update(over); return d


def _c1_ran(ctl, prov="ok", diag=None, **core):
    return P._item(ctl, "ran", None, isolation=_c1_iso(), provenance=prov, core=_c1_core(**core), diag=diag, ts=1.0, te=2.0)


def _c1_env(b0, p, admission=None):
    env, S = P._envelope("run", None, [b0, p], admission if admission is not None else {"elapsed_s": 70.0, "limit_s": P.ADMISSION_LIMIT})
    return env


class _C1Clock:
    def __init__(self, seq): self.seq = list(seq); self.n = 0
    def __call__(self):
        v = self.seq[min(self.n, len(self.seq) - 1)]; self.n += 1; return v


class _C1FakeProc:
    """Real pipes (no process): writer threads feed stdout/stderr; wait() is scripted."""
    def __init__(self, out=b"", err=b"", close_out=True, close_err=True, waits=("ok",), rc=0, bad_close=False):
        ro, self._wo = os.pipe(); re_, self._we = os.pipe()
        self.stdout = _C1Wrap(ro, bad_close); self.stderr = _C1Wrap(re_, False)
        self.pid = 2 ** 22 + 7; self.waits = list(waits); self.rc = rc; self.threads = []
        for fd, data, close in ((self._wo, out, close_out), (self._we, err, close_err)):
            t = _th.Thread(target=self._feed, args=(fd, data, close), daemon=True); t.start(); self.threads.append(t)
    def _feed(self, fd, data, close):
        try:
            while data:
                n = os.write(fd, data[:65536]); data = data[n:]
        except OSError: pass
        if close:
            try: os.close(fd)
            except OSError: pass
    def finish(self):
        for fd in (self._wo, self._we):
            try: os.close(fd)
            except OSError: pass
        for t in self.threads: t.join(5)
    def wait(self, timeout=None):
        w = self.waits.pop(0) if self.waits else "ok"
        if w == "ok": return self.rc
        if w == "hang": raise subprocess.TimeoutExpired("fake", timeout)
        raise OSError(errno.EIO, "injected wait")


class _C1Wrap:
    def __init__(self, fd, bad_close): self.fd = fd; self.bad = bad_close; self.closed = False
    def fileno(self): return self.fd
    def close(self):
        if self.closed: return
        self.closed = True; os.close(self.fd)
        if self.bad: raise OSError(errno.EIO, "injected close")


def _c1_child_out(ctl="B0", entry_over=None, browser=None, fds=None, launched=True):
    fds = fds if fds is not None else {"0": ["chr", "/dev/null rdev=1:3"], "1": ["fifo", "pipe:[11]"], "2": ["fifo", "pipe:[12]"]}
    entry = []
    for k, cid in P.CTL_ISO:
        v = (entry_over or {}).get(k, "PASS"); entry.append([cid, v, fds if k == "fds" else {}])
    b = (browser if browser is not None else _c1_detail(teardown_seconds=None)) if launched else None
    return (_J.dumps({"ctl": ctl, "entry": entry, "browser": b}, sort_keys=True) + "\n").encode()


def _c1_runner(out=None, state="ok", rc=0, pipes=("pipe:[11]", "pipe:[12]"), popen=True):
    def run(argv, attempt=None, **kw):
        if not popen: raise P.ControlPrelaunch()
        if attempt is not None: attempt["popen"] = True
        return {"state": state, "rc": rc, "out": out if out is not None else _c1_child_out(), "err_n": 0, "pipes": pipes, "faults": []}
    return run


def _c1_ctl_run(items, calls=None, raise_after=None, raise_before=None):
    """Fake ctl_run for run_controls: returns a prepared item per id, or raises before/after a launch attempt."""
    def run(chrome, ctl, userns, clock, t0, attempt):
        if calls is not None: calls.append(ctl)
        if raise_before == ctl: raise RuntimeError("injected prelaunch")
        attempt["popen"] = True
        if raise_after == ctl: raise RuntimeError("injected postlaunch")
        return items[ctl]
    return run


def _c1_report(rec, inner_rc=0, teardown=lambda ns: 0, raw=None):
    buf = _io.StringIO(); raw = raw if raw is not None else _J.dumps(rec, sort_keys=True, separators=(",", ":"))
    with _cl.redirect_stdout(buf): rc = P.report(raw, rec, inner_rc, teardown)
    return rc, buf.getvalue()


class _C1Patch:
    """Temporarily replace module attributes of P (restored even on failure)."""
    def __init__(self, **kw): self.kw = kw; self.old = {}
    def __enter__(self):
        for k, v in self.kw.items(): self.old[k] = getattr(P, k); setattr(P, k, v)
        return self
    def __exit__(self, *a):
        for k, v in self.old.items(): setattr(P, k, v)


class TestD06CControls(unittest.TestCase):
    NEED = ("CONTROLS", "control", "control_argv", "run_capped", "run_control", "run_controls", "control_preconditions",
            "valid_controls", "revalidated_controls", "interpret", "s17_observed", "control_lines", "ADMISSION_LIMIT")

    def need(self):
        for n in self.NEED: self.assertTrue(hasattr(P, n), "C-1 interface absent: %s" % n)

    def table(self, rows, n):
        self.assertEqual(len(rows), n, "exact fixture row count")
        self.assertEqual(len({r for r, _ in rows}), n, "unique row ids")
        for rid, fn in rows:
            with self.subTest(row=rid): fn()

    # ------------------------------------------------------------------ C1 admission/transport (47 rows)
    def test_c1_01_admission_constants(self):
        self.need()
        def r():
            self.assertEqual((P.OUTER_TIMEOUT, P.CHECK_TIMEOUT, P.RUN_GRACE, P.FINAL_RESERVE), (900, 180, 10, 60.0))
            self.assertEqual(P.ADMISSION_LIMIT, 650.0); self.assertEqual(P.BROWSER_DEADLINE, 30)
            import inspect; self.assertIn("timeout=900", inspect.getsource(P.outer))
        self.table([("constants", r)], 1)

    def test_c1_02_admission_each_boundary(self):
        self.need()
        safe = {"B0": _c1_ran("B0"), "P": _c1_ran("P")}
        def row(target, e):
            def f():
                calls = []
                seq = [e, e] if target == "B0" else [0.0, e]
                env, S = P.run_controls(_c1_rec(), "/c", _c1_ctl_run(safe, calls), _C1Clock(seq), 0.0)
                admitted = e <= 650.0
                if target == "B0":
                    self.assertEqual(calls, ["B0", "P"] if admitted else [])
                    if not admitted:
                        self.assertEqual((env["items"][0]["state"], env["items"][0]["reason"]), ("not_run", "admission"))
                else:
                    self.assertEqual(calls, ["B0", "P"] if admitted else ["B0"])
                    if not admitted: self.assertEqual((env["items"][1]["state"], env["items"][1]["reason"]), ("not_run", "admission"))
                self.assertEqual(env["admission"], {"elapsed_s": e, "limit_s": 650.0})
                self.assertEqual(P.CHECK_TIMEOUT, 180)
            return f
        rows = [("%s_%s" % (t, e), row(t, e)) for t in ("B0", "P") for e in (649.999, 650.0, 650.000001)]
        def late():
            calls = []
            env, S = P.run_controls(_c1_rec(), "/c", _c1_ctl_run(safe, calls), _C1Clock([649.0, 654.0]), 0.0)
            self.assertEqual(calls, ["B0"]); self.assertEqual(env["items"][1]["reason"], "admission")
            self.assertEqual(env["admission"]["elapsed_s"], 654.0)
        rows.append(("late_after_initial", late))
        self.table(rows, 7)

    def test_c1_03_k2_suppressed_unsafe_k1(self):
        self.need()
        cases = [
            ("safe_timeout", _c1_ran("B0"), True, None, 0),
            ("safe_nonreproduction", _c1_ran("B0", outcome="parsed", value=True), True, None, 0),
            ("isolation_fail", P._item("B0", "not_launched", "isolation", isolation=_c1_iso(ns="FAIL"), provenance="ok", ts=1.0, te=2.0), False, "k1_unsafe", 1),
            ("pipe_mismatch", _c1_ran("B0", prov="mismatch"), False, "k1_unsafe", 1),
            ("unsafe_cleanup", _c1_ran("B0", survivors=1), False, "k1_unsafe", 1),
            ("unavailable_provenance", _c1_ran("B0", prov="unavailable"), False, "k1_unverified", 2),
            ("entry_unverified", P._item("B0", "not_launched", "isolation", isolation=_c1_iso(raw="UNVERIFIED"), provenance="ok", ts=1.0, te=2.0), False, "k1_unverified", 2),
            ("child_timeout", P._item("B0", "child_timeout", "child_timeout", ts=1.0, te=2.0), False, "k1_unverified", 2),
            ("transport_error", P._item("B0", "transport_error", "transport_exception", ts=1.0, te=2.0), False, "k1_unverified", 2),
            ("invalid_schema", P._item("B0", "invalid", "schema", provenance="unavailable", ts=1.0, te=2.0), False, "k1_unverified", 2),
            ("post_attempt_exception", "post", False, "k1_unverified", 2),
            ("prelaunch_exception", "pre", False, "k1_not_comparable", 0)]
        def row(k1, eligible, reason, S_want):
            def f():
                calls = []
                items = {"B0": k1 if isinstance(k1, dict) else None, "P": _c1_ran("P")}
                run = _c1_ctl_run(items, calls, raise_after="B0" if k1 == "post" else None, raise_before="B0" if k1 == "pre" else None)
                env, S = P.run_controls(_c1_rec(), "/c", run, _C1Clock([0.0, 1.0]), 0.0)
                self.assertEqual(calls, ["B0", "P"] if eligible else ["B0"])
                self.assertEqual(S, S_want); self.assertEqual(env["items"][0]["id"], "B0")
                if not eligible:
                    self.assertEqual((env["items"][1]["state"], env["items"][1]["reason"]), ("not_run", reason))
                    self.assertTrue(env["stop"])
                    self.assertEqual(env["safety"], {0: "none", 1: "fail", 2: "unverified"}[S_want])
                else:
                    self.assertEqual(env["items"][1]["state"], "ran")
                if k1 is cases[1][1]: self.assertTrue(env["stop"])          # nonreproduction: stop before C-2
                self.assertTrue(P.valid_controls(env), env)
            return f
        self.table([(n, row(k, e, r, s)) for n, k, e, r, s in cases], 12)

    def test_c1_04_exception_core_preserved(self):
        self.need()
        def ops_for(core, raise_before=None, raise_after=None, items=None):
            bv = {0: "PASS", 1: "FAIL", 2: "UNVERIFIED"}[core]
            det = _c1_detail("parsed", value=True, exit=0, main_exited=True, eof=True, teardown_seconds=0.5, cleanup_seconds=0.2) if core == 0 else _c1_detail()
            class Ops:
                calls = []
                netlink = staticmethod(lambda: type("NL", (), {"close": lambda self: None})())
                userns = staticmethod(lambda: "4:1"); pidns = staticmethod(lambda: "pid:[1]")
                set_up = staticmethod(lambda nl, i: None); link_index = staticmethod(lambda nl, n: {"lo": 1, "qa0": 2}[n])
                create_dummy = staticmethod(lambda nl, n: Ops.calls.append("dummy")); add_addr4 = staticmethod(lambda *a: None)
                disable_ipv6 = staticmethod(lambda n: True); clock = staticmethod(_C1Clock([0.0, 1.0, 2.0, 3.0]))
                run_check = staticmethod(lambda c, ph, u: _c1_check(ph, bv, det))
                run_control = staticmethod(_c1_ctl_run(items or {"B0": _c1_ran("B0"), "P": _c1_ran("P")}, None, raise_after, raise_before))
            return Ops
        def run_inner(ops):
            with _C1Patch(initial_checks=lambda s: [[i, "PASS", {}] for i in P.INIT_IDS],
                          valid_snapshot=lambda s: True, links_summary=lambda s: {"lo": {"index": 1, "up": True, "kind": None}, "qa0": {"index": 2, "up": True, "kind": "dummy"}},
                          addr_summary=lambda s, k, f: sorted({(1, "127.0.0.1", 8), (2, "192.0.2.1", 32)}) if k == "addrs4" else [],
                          route_findings=lambda s, q: ([], [], True)):
                ops.snapshot = staticmethod(lambda nl: {"links": [0, 0], "nexthops": []})
                return P.inner("/c", ops)
        rows = []
        for ctl in ("B0", "P"):
            for when in ("before", "after"):
                for core in (0, 1, 2):
                    def f(ctl=ctl, when=when, core=core):
                        kw = {"raise_before": ctl} if when == "before" else {"raise_after": ctl}
                        rec, rc = run_inner(ops_for(core, **kw))
                        c = rec["controls"]; self.assertTrue(P.valid_controls(c), c)
                        it = c["items"][0 if ctl == "B0" else 1]
                        self.assertEqual((it["state"], it["reason"]), ("error", "exception_%s" % ("prelaunch" if when == "before" else "postlaunch")))
                        S = 0 if when == "before" else 2
                        self.assertEqual(rc, P.combine(core, S))
                        self.assertEqual(P.verdict_of({k: v for k, v in rec.items() if k != "controls"}), P.verdict_of(rec))
                        self.assertEqual([r[1] for r in rec["check_qa0"]["results"]][-1], {0: "PASS", 1: "FAIL", 2: "UNVERIFIED"}[core])
                    rows.append(("%s_%s_core%d" % (ctl, when, core), f))
        def established(first, later):
            def f():
                b0 = _c1_ran("B0", survivors=1) if first == "fail" else _c1_ran("B0", prov="unavailable")
                ops = ops_for(0, items={"B0": b0, "P": _c1_ran("P")})
                if later == "envelope":
                    def boom(items): raise RuntimeError("injected later")
                    with _C1Patch(_stop=boom): rec, rc = run_inner(ops)
                    self.assertEqual(rec["controls"], P.CTL_WITHHELD)
                    self.assertEqual(rc, 1 if first == "fail" else 2)
                else:
                    rec, rc = run_inner(ops); raw = _J.dumps(rec, sort_keys=True, separators=(",", ":"))
                    def boom(d): raise RuntimeError("injected projection")
                    with _C1Patch(control_lines=boom):
                        frc, out = _c1_report(rec, rc, raw=raw)
                    self.assertEqual(frc, 1 if first == "fail" else 2); self.assertIn("R31 CONTROL WITHHELD (malformed)", out)
                    self.assertNotIn("PROBE OK", out)
            return f
        rows += [("established_fail_later_exception", established("fail", "envelope")),
                 ("established_nv_later_exception", established("nv", "envelope")),
                 ("confirmed_fail_later_projection_exception", established("fail", "projection")),
                 ("established_nv_later_projection_exception", established("nv", "projection"))]
        self.table(rows, 16)

    def test_c1_05_capped_fair_transport(self):
        self.need()
        CAN = b"CANARY-STDERR-SECRET"
        def go(proc, timeout=5.0, grace=0.5, clock=None, killpg=None, wrap_read=None):
            kills = []
            def kp(pid, sig):
                kills.append(sig)
                if killpg: killpg()
            try:
                if wrap_read:
                    real = os.read; os.read = wrap_read(real)
                try:
                    r = P.run_capped(["fake"], timeout=timeout, grace=grace, clock=clock or time.monotonic,
                                     popen=lambda *a, **k: proc, killpg=kp, pipe_ids=lambda p: ("pipe:[11]", "pipe:[12]"))
                finally:
                    if wrap_read: os.read = real
            finally: proc.finish()
            self.assertNotIn(CAN, repr(r).encode()); self.assertEqual(set(r), {"state", "rc", "out", "err_n", "pipes", "faults"})
            return r, kills
        def r1():
            r, k = go(_C1FakeProc(out=b"x" * 65536)); self.assertEqual((r["state"], len(r["out"])), ("ok", 65536))
        def r2():
            r, k = go(_C1FakeProc(out=b"x" * 65537, close_out=False, waits=("hang", "ok")))
            self.assertEqual((r["state"], len(r["out"])), ("cap", 65536)); self.assertEqual(k, [signal.SIGKILL])
        def r3():
            r, k = go(_C1FakeProc(out=b"ok", err=CAN * 50000)); self.assertEqual((r["state"], r["err_n"]), ("ok", len(CAN) * 50000))
        def r4():
            log = []
            class FairSel(selectors.DefaultSelector):
                def select(s, t=None): log.append("sel"); return super().select(t)
            def wrap(real):
                def rd(fd, n): log.append((fd, n)); return real(fd, n)
                return rd
            proc = _C1FakeProc(out=b"o" * 300000, err=CAN * 40000)
            with _C1Patch(): pass
            kills = []
            real = os.read; os.read = wrap(real)
            try:
                r = P.run_capped(["fake"], timeout=10.0, grace=0.5, popen=lambda *a, **k: proc, killpg=lambda *a: None,
                                 mksel=FairSel, pipe_ids=lambda p: ("a", "b"))
            finally: os.read = real; proc.finish()
            self.assertEqual(r["state"], "cap")                          # 300000 > cap: stdout kept up to the cap
            self.assertEqual(len(r["out"]), 65536)
            per, cur = [], {}
            for e in log:
                if e == "sel": per.append(cur); cur = {}
                else:
                    self.assertLessEqual(e[1], 4096); cur[e[0]] = cur.get(e[0], 0) + 1
            per.append(cur)
            self.assertTrue(all(v <= 16 for c in per for v in c.values()))
            self.assertTrue(any(len(c) == 2 for c in per))               # both fds served in the same iteration
        def r5():
            reads = []
            clk = _C1Clock([0.0, 0.0, 0.0] + [100.0] * 50)
            def wrap(real):
                def rd(fd, n): reads.append(clk.seq[min(clk.n, len(clk.seq) - 1)]); return real(fd, n)
                return rd
            r, k = go(_C1FakeProc(out=b"y" * 200000, close_out=False, waits=("ok",)), timeout=1.0, clock=clk, wrap_read=wrap)
            self.assertEqual(r["state"], "timeout"); self.assertTrue(all(t < 1.0 for t in reads)); self.assertEqual(k, [signal.SIGKILL])
        def r6():
            reads = []
            def wrap(real):
                def rd(fd, n): reads.append(1); return real(fd, n)
                return rd
            r, k = go(_C1FakeProc(out=b"z" * 10, waits=("ok",)), timeout=1.0, clock=_C1Clock([0.0, 5.0, 5.0, 5.0]), wrap_read=wrap)
            self.assertEqual((r["state"], reads), ("timeout", []))
        def r7():
            with _C1Patch(CTL_COUNT_MAX=100):
                r, k = go(_C1FakeProc(out=b"ok", err=CAN * 100))
            self.assertEqual(r["err_n"], 100)
        def r8():
            def bad(): raise PermissionError(errno.EPERM, "injected kill")
            r, k = go(_C1FakeProc(out=b"", close_out=False, waits=("hang", "ok")), timeout=0.3, killpg=bad)
            self.assertEqual(r["state"], "transport"); self.assertIn("kill", r["faults"])
        def r9():
            r, k = go(_C1FakeProc(out=b"ok", bad_close=True)); self.assertEqual(r["state"], "transport"); self.assertIn("close", r["faults"])
        def r10():
            r, k = go(_C1FakeProc(out=b"", close_out=False, waits=("hang", "error")), timeout=0.3)
            self.assertEqual(r["state"], "transport"); self.assertIn("reap", r["faults"])
        def r11():
            t = time.monotonic()
            r, k = go(_C1FakeProc(out=b"partial", close_out=False, waits=("ok", "ok")), timeout=0.4, grace=0.2)
            self.assertEqual(r["state"], "timeout"); self.assertEqual(k, [signal.SIGKILL]); self.assertLess(time.monotonic() - t, 3.0)
        self.table([("stdout_65536", r1), ("stdout_65537", r2), ("stderr_flood", r3), ("fair_pump", r4),
                    ("deadline_before_read", r5), ("deadline_before_iteration", r6), ("stderr_saturating", r7),
                    ("kill_error", r8), ("close_error", r9), ("reap_error", r10), ("escaped_writer", r11)], 11)

    # ------------------------------------------------------------------ C2 gating/isolation (69 rows)
    def test_c1_06_all_preconditions(self):
        self.need()
        def bad_check(ph, i): c = _c1_check(ph); c["results"][i][1] = "FAIL"; return c
        def to(ph): return {"phase": ph, "results": [["check process", "UNVERIFIED", "timed out after 180s"]]}
        breaks = [
            ("aborted", lambda r: r.__setitem__("aborted", "x")),
            ("dummy", lambda r: r["dummy"].__setitem__("created", False)),
            ("ipv6", lambda r: r["dummy"].__setitem__("ipv6_disabled", False)),
            ("initial", lambda r: r["initial"][1].__setitem__(1, "FAIL")),
            ("provisional", lambda r: r["provisional"][2].__setitem__(1, "FAIL")),
            ("valid_before", lambda r: r["check_lo_only"]["results"].pop(0)),
            ("valid_after", lambda r: r["check_qa0"]["results"].pop(0)),
            ("nonbrowser_before", lambda r: r.__setitem__("check_lo_only", bad_check("before", 3))),
            ("nonbrowser_after", lambda r: r.__setitem__("check_qa0", bad_check("after", 6))),
            ("child_timeout_before", lambda r: r.__setitem__("check_lo_only", to("before"))),
            ("child_timeout_after", lambda r: r.__setitem__("check_qa0", to("after"))),
            ("unsafe_before", lambda r: r["check_lo_only"]["results"][-1][2].__setitem__("survivors", 1)),
            ("unsafe_after", lambda r: r["check_qa0"]["results"][-1][2].__setitem__("escaped", 2)),
            ("safety_detail_malformed", lambda r: r["check_qa0"]["results"][-1].__setitem__(2, {}))]
        def guard(reason, brk):
            def f():
                rec = _c1_rec(); brk(rec); calls = []
                self.assertEqual(P.control_preconditions(rec), reason)
                env, S = P.run_controls(rec, "/c", _c1_ctl_run({}, calls), _C1Clock([0.0]), 0.0)
                self.assertEqual((calls, env["status"], env["reason"], S, env["items"], env["stop"], env["admission"]),
                                 ([], "not_run", reason, 0, [], False, None))
                self.assertTrue(P.valid_controls(env))
            return f
        rows = [("pre_" + n, guard(n, b)) for n, b in breaks]
        def order(both):
            def f():
                calls = []
                class Ops:
                    netlink = staticmethod(lambda: type("NL", (), {"close": lambda self: None})())
                    userns = staticmethod(lambda: "4:1"); pidns = staticmethod(lambda: "pid:[1]")
                    set_up = staticmethod(lambda nl, i: None); link_index = staticmethod(lambda nl, n: {"lo": 1, "qa0": 2}[n])
                    create_dummy = staticmethod(lambda nl, n: None); add_addr4 = staticmethod(lambda *a: None)
                    disable_ipv6 = staticmethod(lambda n: True); clock = staticmethod(_C1Clock([0.0, 1.0, 2.0]))
                    snapshot = staticmethod(lambda nl: {"links": [0, 0], "nexthops": []})
                    @staticmethod
                    def run_check(c, ph, u):
                        calls.append(ph)
                        return _c1_check(ph) if (both or ph == "after") else to("before")
                    run_control = staticmethod(_c1_ctl_run({"B0": _c1_ran("B0"), "P": _c1_ran("P")}, calls))
                with _C1Patch(initial_checks=lambda s: [[i, "PASS", {}] for i in P.INIT_IDS], valid_snapshot=lambda s: True,
                              links_summary=lambda s: {"lo": {"index": 1, "up": True, "kind": None}, "qa0": {"index": 2, "up": True, "kind": "dummy"}},
                              addr_summary=lambda s, k, f: sorted({(1, "127.0.0.1", 8), (2, "192.0.2.1", 32)}) if k == "addrs4" else [],
                              route_findings=lambda s, q: ([], [], True)):
                    rec, rc = P.inner("/c", Ops)
                self.assertEqual(calls, ["before", "after", "B0", "P"] if both else ["before"])
                if not both: self.assertNotIn("controls", rec)
            return f
        rows += [("order_after_both_checks", order(True)), ("order_abort_no_controls", order(False))]
        variants = [("survivors", lambda d: d.__setitem__("survivors", 1), "unsafe"),
                    ("escaped", lambda d: d.__setitem__("escaped", 1), "unsafe"),
                    ("profile_false", lambda d: d.__setitem__("profile_removed", False), "unsafe"),
                    ("errors_nonempty", lambda d: d.__setitem__("cleanup_errors", ["rm"]), "unsafe"),
                    ("missing_detail", lambda d: d.pop("survivors"), "malformed"),
                    ("bool_count", lambda d: d.__setitem__("escaped", True), "malformed")]
        for ph, sect in (("before", "check_lo_only"), ("after", "check_qa0")):
            for verdict in ("PASS", "FAIL"):
                for vn, mut, kind in variants:
                    def f(ph=ph, sect=sect, verdict=verdict, mut=mut, kind=kind):
                        rec = _c1_rec(); rec[sect]["results"][-1][1] = verdict; mut(rec[sect]["results"][-1][2]); calls = []
                        want = "unsafe_" + ph if kind == "unsafe" else "safety_detail_malformed"
                        self.assertEqual(P.control_preconditions(rec), want)
                        env, S = P.run_controls(rec, "/c", _c1_ctl_run({}, calls), _C1Clock([0.0]), 0.0)
                        self.assertEqual((calls, env["reason"]), ([], want))
                        own = P.verdict_of(rec); self.assertIn(own, (0, 1, 2))
                    rows.append(("%s_%s_%s" % (ph, verdict, vn), f))
        self.table(rows, 40)

    def test_c1_07_safe_timeout_eligible(self):
        self.need()
        def f(ph):
            def g():
                rec = _c1_rec(); det = rec["check_lo_only" if ph == "before" else "check_qa0"]["results"][-1][2]
                self.assertNotIn("teardown_seconds", det)
                self.assertIsNone(P.control_preconditions(rec))
                self.assertFalse(P.browser_pass(det, ph == "after"))         # admission only, never a browser pass
                calls = []
                env, S = P.run_controls(rec, "/c", _c1_ctl_run({"B0": _c1_ran("B0"), "P": _c1_ran("P")}, calls), _C1Clock([0.0, 1.0]), 0.0)
                self.assertEqual(calls, ["B0", "P"])
            return g
        self.table([("before_timeout", f("before")), ("after_timeout_no_teardown", f("after"))], 2)

    def entry_env(self, over, browser_calls):
        def fake_entry(phase, userns, fds, add):
            for k, cid in P.CTL_ISO: add(cid, {"PASS": True, "FAIL": False, "UNVERIFIED": None}[over.get(k, "PASS")], fds if k == "fds" else {})
        def fake_browser(chrome, **kw): browser_calls.append(kw); return _c1_detail(teardown_seconds=None)
        return _C1Patch(_entry_results=fake_entry, browser_online=fake_browser,
                        fd_report=lambda: {0: ("chr", "/dev/null rdev=1:3"), 1: ("fifo", "pipe:[11]"), 2: ("fifo", "pipe:[12]")})

    def test_c1_08_entry_gate(self):
        self.need()
        def row(k, v):
            def f():
                bc = []; buf = _io.StringIO()
                with self.entry_env({k: v}, bc), _cl.redirect_stdout(buf): rc = P.control("/c", "B0", "4:1")
                self.assertEqual((rc, bc), (0, []))
                out = buf.getvalue().encode(); self.assertIsNone(_J.loads(out)["browser"])
                it = P.run_control("/c", "B0", "4:1", runner=_c1_runner(out))
                self.assertEqual((it["state"], it["reason"]), ("not_launched", "isolation"))
                self.assertEqual(it["safety"], "fail" if v == "FAIL" else "unverified")
                calls = []
                env, S = P.run_controls(_c1_rec(), "/c", _c1_ctl_run({"B0": it, "P": _c1_ran("P")}, calls), _C1Clock([0.0, 1.0]), 0.0)
                self.assertEqual(calls, ["B0"]); self.assertEqual(S, 1 if v == "FAIL" else 2)
            return f
        self.table([("%s_%s" % (k, v), row(k, v)) for k, _ in (P.CTL_ISO if hasattr(P, "CTL_ISO") else [(x, 0) for x in ("caps", "ns", "fds", "raw", "lookup", "conn", "local")])
                    for v in ("FAIL", "UNVERIFIED")], 14)

    def test_c1_09_parent_pipe_provenance(self):
        self.need()
        def row(out, pipes, want, safety):
            def f():
                it = P.run_control("/c", "B0", "4:1", runner=_c1_runner(out, pipes=pipes))
                self.assertEqual((it["provenance"], it["safety"]), (want, safety))
                self.assertNotIn("pipe:[", _J.dumps(it))
                calls = []
                env, S = P.run_controls(_c1_rec(), "/c", _c1_ctl_run({"B0": it, "P": _c1_ran("P")}, calls), _C1Clock([0.0, 1.0]), 0.0)
                self.assertEqual(calls, ["B0", "P"] if safety == "safe" else ["B0"]); self.assertEqual(S, P.S_CODE[safety])
            return f
        bad_fds = {"0": ["chr", "/dev/null rdev=1:3"], "1": "garbage", "2": ["fifo", "pipe:[12]"]}
        self.table([("matching", row(_c1_child_out(), ("pipe:[11]", "pipe:[12]"), "ok", "safe")),
                    ("nonmatching", row(_c1_child_out(), ("pipe:[11]", "pipe:[99]"), "mismatch", "fail")),
                    ("unavailable", row(_c1_child_out(fds=bad_fds), ("pipe:[11]", "pipe:[12]"), "unavailable", "unverified"))], 3)

    def test_c1_10_control_id_closed(self):
        self.need()
        def row(argv, want_rc, want_out):
            def f():
                bc = []; buf = _io.StringIO()
                with self.entry_env({}, bc), _cl.redirect_stdout(buf): rc = P.main(argv)
                self.assertEqual(rc, want_rc)
                if want_out: self.assertEqual(_J.loads(buf.getvalue())["ctl"], argv[4]); self.assertEqual(bc, [{"ctl": argv[4]}])
                else: self.assertEqual((buf.getvalue(), bc), ("", []))
            return f
        base = ["control", "--chrome", "/c", "--ctl", "%s", "--userns", "4:1"]
        mk = lambda c: [x % c if "%s" in x else x for x in base]
        self.table([("B0", row(mk("B0"), 0, True)), ("P", row(mk("P"), 0, True)), ("unknown", row(mk("Z9"), 2, False)),
                    ("missing", row(["control", "--chrome", "/c", "--userns", "4:1"], 2, False)),
                    ("extra_flag", row(mk("B0") + ["--extra"], 2, False)),
                    ("unexpected_phase", row(["control", "--chrome", "/c", "--phase", "after", "--userns", "4:1"], 2, False))], 6)

    def golden_env(self, log):
        def conn(fam, ip, port, kind, bind=None): log.append(("conn", ip, port, kind, bind)); return "ENETUNREACH" if ip != "192.0.2.1" else "ECONNREFUSED"
        class NL:
            def close(self): pass
        class FakeN:
            Netlink = NL
            @staticmethod
            def route_get(nl, fam, ip): log.append(("route", ip)); return "error", "ENETUNREACH"
        return _C1Patch(status_caps=lambda: {k: ["0000000000000000"] for k in ("CapInh", "CapPrm", "CapEff", "CapBnd", "CapAmb")} | {"NoNewPrivs": ["1"]},
                        ns_owner=lambda: ((4, 1), (4, 1)), try_socket=lambda *a: "EPERM", raw_ok=lambda m, p, g: True,
                        probe_conn=conn, N=FakeN, fd_report=lambda: {0: ("chr", "/dev/null rdev=1:3"), 1: ("fifo", "pipe:[1]"), 2: ("fifo", "pipe:[2]")},
                        browser_online=lambda chrome, **kw: log.append(("browser", tuple(sorted(kw.items())))) or _c1_detail())

    def test_c1_11_entry_golden_equivalence(self):
        self.need()
        def golden(ph):
            def f():
                log = []; buf = _io.StringIO()
                with self.golden_env(log), _cl.redirect_stdout(buf): P.check("/c", ph, "4:1")
                obj = _J.loads(buf.getvalue())
                self.assertEqual([r[0] for r in obj["results"]], P.ids_for(ph))
                self.assertEqual([r[1] for r in obj["results"]][:-1], ["PASS"] * (len(P.ids_for(ph)) - 1))
                bound = [e for e in log if e[0] == "conn" and e[4] == "192.0.2.1"]
                local = [e for e in log if e[0] == "conn" and e[1] == "192.0.2.1"]
                self.assertEqual(len(bound), 2 * len(P.PUBLIC4) if ph == "after" else 0)
                self.assertEqual(len(local), 1 if ph == "after" else 0)
                self.assertEqual([e for e in log if e[0] == "browser"], [("browser", ())])   # acceptance: no control token
                self.assertEqual(log.index([e for e in log if e[0] == "browser"][0]), len(log) - 1)
            return f
        def same():
            la, lc = [], []; ba, bc = _io.StringIO(), _io.StringIO()
            with self.golden_env(la), _cl.redirect_stdout(ba): P.check("/c", "after", "4:1")
            with self.golden_env(lc), _cl.redirect_stdout(bc): P.control("/c", "P", "4:1")
            a = _J.loads(ba.getvalue()); c = _J.loads(bc.getvalue())
            self.assertEqual(a["results"][:-1], c["entry"]); self.assertEqual(la[:-1], lc[:-1])
            self.assertEqual(lc[-1], ("browser", (("ctl", "P"),)))
        def no_real():
            called = []
            with _C1Patch(run_control=lambda *a, **k: called.append(1)):
                class Old:                                                       # an old fake: no control hook
                    netlink = staticmethod(lambda: type("NL", (), {"close": lambda self: None})())
                    userns = staticmethod(lambda: "4:1"); pidns = staticmethod(lambda: "pid:[1]")
                    set_up = staticmethod(lambda nl, i: None); link_index = staticmethod(lambda nl, n: {"lo": 1, "qa0": 2}[n])
                    create_dummy = staticmethod(lambda nl, n: None); add_addr4 = staticmethod(lambda *a: None)
                    disable_ipv6 = staticmethod(lambda n: True); snapshot = staticmethod(lambda nl: {"links": [0, 0], "nexthops": []})
                    run_check = staticmethod(lambda c, ph, u: {"phase": ph, "results": [[i, "PASS", {}] for i in P.ids_for(ph)]})
                with _C1Patch(initial_checks=lambda s: [[i, "PASS", {}] for i in P.INIT_IDS], valid_snapshot=lambda s: True,
                              links_summary=lambda s: {"lo": {"index": 1, "up": True, "kind": None}, "qa0": {"index": 2, "up": True, "kind": "dummy"}},
                              addr_summary=lambda s, k, f: sorted({(1, "127.0.0.1", 8), (2, "192.0.2.1", 32)}) if k == "addrs4" else [],
                              route_findings=lambda s, q: ([], [], True)):
                    rec, rc = P.inner("/c", Old)
                    self.assertNotIn("controls", rec); self.assertEqual(called, [])
                    class Placeholder(Old):                                      # placeholder {} details cannot authorize
                        clock = staticmethod(_C1Clock([0.0]))
                        run_control = staticmethod(lambda *a: called.append(1))
                    rec, rc = P.inner("/c", Placeholder)
                    self.assertEqual((rec["controls"]["status"], rec["controls"]["reason"], called), ("not_run", "safety_detail_malformed", []))
        self.table([("before_golden", golden("before")), ("after_golden", golden("after")), ("control_entry_equals_after", same),
                    ("old_fakes_never_real", no_real)], 4)

    # ------------------------------------------------------------------ C3 argv/env (6 rows)
    def launch_capture(self, **kw):
        cap = []
        class Sub:
            PIPE = subprocess.PIPE; DEVNULL = subprocess.DEVNULL; TimeoutExpired = subprocess.TimeoutExpired
            @staticmethod
            def Popen(args, **k): cap.append((list(args), dict(k["env"]))); raise OSError(errno.ENOENT, "fake launch")
            run = staticmethod(lambda *a, **k: None)
        import shutil
        with _C1Patch(subprocess=Sub, _remove_profile=lambda prof: shutil.rmtree(prof)):
            r = P.browser_online("/c", sweep=lambda: 0, live_count=lambda: 0, zombie_count=lambda: 0, **kw)
        self.assertEqual(r["outcome"], "launch_error"); self.assertIs(r.get("profile_removed"), True)
        args, env = cap[0]; prof = env["HOME"]
        return [a.replace(prof, "<PROF>") for a in args], {k: (v.replace(prof, "<PROF>")) for k, v in env.items()}, prof

    def test_c1_12_b0_argv_exact(self):
        self.need()
        def r1():
            a, ea, pa = self.launch_capture(); b, eb, pb = self.launch_capture(ctl="B0"); self.assertEqual(a, b)
        def r2():
            a, ea, pa = self.launch_capture(ctl="B0"); b, eb, pb = self.launch_capture(ctl="B0")
            self.assertNotEqual(pa, pb); self.assertFalse(os.path.exists(pa) or os.path.exists(pb))
        self.table([("matched_argv", r1), ("fresh_profile_each", r2)], 2)

    def test_c1_13_p_one_proxy_token(self):
        self.need()
        def r():
            a, _, _ = self.launch_capture(); b, _, _ = self.launch_capture(ctl="P")
            i = next(n for n, x in enumerate(a) if x.startswith("--user-data-dir="))
            self.assertEqual(b, a[:i] + ["--no-proxy-server"] + a[i:]); self.assertEqual(len(b), len(a) + 1)
        self.table([("singleton_before_user_data_dir", r)], 1)

    def test_c1_14_env_acceptance_unchanged(self):
        self.need()
        def acc(ph):
            def f():
                log = []; buf = _io.StringIO()
                with self.golden_env(log), _cl.redirect_stdout(buf): P.check("/c", ph, "4:1")
                self.assertEqual([e for e in log if e[0] == "browser"], [("browser", ())])
                a, ea, _ = self.launch_capture(); self.assertEqual(ea, {"HOME": "<PROF>", "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"})
                self.assertEqual((P.BROWSER_DEADLINE, P.TEARDOWN_BUDGET, P.CLEANUP_BUDGET), (30, 12.0, 50.0))
            return f
        def parity():
            _, ea, _ = self.launch_capture(); _, eb, _ = self.launch_capture(ctl="B0"); _, ep, _ = self.launch_capture(ctl="P")
            self.assertEqual(ea, eb); self.assertEqual(ea, ep)
        self.table([("acceptance_before", acc("before")), ("acceptance_after", acc("after")), ("b0_p_env_parity", parity)], 3)
