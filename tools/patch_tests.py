"""Rev3.3 test edits (applied once to acceptance/test_r31.py). Original 190 definitions untouched; subcases only."""
import sys
p = sys.argv[1]; s = open(p).read()
def rep(a, b):
    global s
    assert s.count(a) == 1, (s.count(a), a[:90]); s = s.replace(a, b)

# --- helpers: setup+unprocessed is contradictory (setup => nothing read); 204 distinct underlying fixtures
rep('''    if "setup" in r and eof: return None
''', '''    if "setup" in r and (eof or "unprocessed" in r): return None     # Rev3.3: setup => nothing read => no unprocessed
''')
rep('''def _schedules(n=200):
    """n DISTINCT generated schedules (exit time x stdout kind x stdout close x stderr kind)."""
    exits = (None, 0.05, 0.3, 0.5, 1.0, 1.7, 2.0, 2.6, 3.3, 4.0, 4.9, 5.5, 5.8, 5.95, 6.2)
    out = [(x, o, c, e) for x in exits for o in ("ok", "bad", "none", "big") for c in ("exit", "never", 0.2)
           for e in ("none", "flood")]
    seen = []
    for s in out:
        if s not in seen: seen.append(s)
    return seen[:n]
''', '''SCHED_EXITS = (None, 0.05, 0.3, 0.5, 1.0, 1.7, 2.0, 2.6, 3.3, 4.0, 4.5, 4.9, 5.5, 5.8, 5.95, 5.99, 6.2)


def _schedules():
    """Rev3.3 P3: the 204 DISTINCT underlying fixtures (exit time x stdout kind x stdout close) = 17 x 4 x 3. The stderr
    mode and the reader cost are separate comparison axes, never part of the fixture count."""
    out = [(x, o, c) for x in SCHED_EXITS for o in ("ok", "bad", "none", "big") for c in ("exit", "never", 0.2)]
    assert len(out) == len(set(out)) == 204
    return out
''')
# --- TA1(1)/(2): exact pending-fragment oracle (all flood lines have the same length)
rep('''        if e["stop"] == "eof": self.assertEqual((e["lines"], e["complete"]), (16000, True))
        else: self.assertEqual(e["incomplete"], ["unread"])
''', '''        if e["stop"] == "eof": self.assertEqual((e["lines"], e["complete"], e["unprocessed_bytes"]), (16000, True, 0))
        else: self.check_pending(e)                         # Rev3.3 P1 oracle: pending = bytes - lines * line length
''')
rep('''    def test_02_flood_without_stdout_is_timeout(self):
        r = self.run_fake(self.FLOOD + "time.sleep(30)\\n")
        self.assertEqual((r["outcome"], r["main_exited"]), ("timeout", False))
        e = self.assert_consistent(r); self.assertEqual((e["stop"], e["incomplete"]), ("deadline", ["unread"]))
''', '''    FLOOD_LEN = len(b"[1:2:1219/000000.000000:ERROR:x.cc(1)] filler line for the flood test\\n")

    def check_pending(self, e):
        """Rev3.3 P1 exact oracle for the flood fixture (no cap reached, no long line, no error): every complete line is
        decided; the only undecided bytes are the pending fragment of an unfinished line."""
        pend = e["bytes"] - e["lines"] * self.FLOOD_LEN
        self.assertTrue(0 <= pend < self.FLOOD_LEN, (e["bytes"], e["lines"])); self.assertEqual(e["unprocessed_bytes"], pend)
        self.assertEqual(e["incomplete"], ["unprocessed", "unread"] if pend else ["unread"])

    def test_02_flood_without_stdout_is_timeout(self):
        r = self.run_fake(self.FLOOD + "time.sleep(30)\\n")
        self.assertEqual((r["outcome"], r["main_exited"]), ("timeout", False))
        e = self.assert_consistent(r); self.assertEqual(e["stop"], "deadline"); self.check_pending(e)
''')
# --- TA1(8): hook signature follows _build_diag (Rev3.3 P2 efb argument)
rep('''        def capture(E, sigrec, res, p, setup_failed=False):
            seen["inc"] = sorted(E._reasons()) if E is not None else None; seen["err"] = E.err if E is not None else "x"
            return real_build(E, sigrec, res, p, setup_failed)''', '''        def capture(E, sigrec, res, p, setup_failed=False, efb=()):
            seen["inc"] = sorted(E._reasons()) if E is not None else None; seen["err"] = E.err if E is not None else "x"
            return real_build(E, sigrec, res, p, setup_failed, efb)''')
# --- TA1(10): 204 underlying fixtures, quiet vs flood (zero cost) + supplemental reference
rep('''        sch = _schedules(200); self.assertEqual(len(set(sch)), 200)
        got = {s: _simulate(P, *s) for s in sch}                     # every one of the 200 distinct schedules
        diffs, refd, outs = [], [], set()
        for (x, o, c, e), tup in got.items():
            outs.add(tup[0])
            twin = (x, o, c, "flood" if e == "none" else "none")
            if twin in got and got[twin] != tup: diffs.append(((x, o, c, e), tup, got[twin]))
            ref = _rev6i_reference(x, o, c)
            if tup[:4] != ref: refd.append(((x, o, c, e), tup[:4], ref))
''', '''        sch = _schedules(); self.assertEqual(len(set(sch)), 204)    # Rev3.3 P3: 204 distinct underlying fixtures
        diffs, refd, outs = [], [], set()
        for (x, o, c) in sch:
            quiet = _simulate(P, x, o, c, "none"); flood = _simulate(P, x, o, c, "flood")
            outs.add(quiet[0])
            if quiet != flood: diffs.append(((x, o, c), quiet, flood))
            ref = _rev6i_reference(x, o, c)
            if quiet[:4] != ref: refd.append(((x, o, c), quiet[:4], ref))
''')
rep('''        """200 DISTINCT generated schedules. (a) candidate stress''', '''        """204 DISTINCT underlying fixtures (Rev3.3 P3). (a) candidate stress''')
# --- TA2(7): no-EOF fragment is known-unprocessed
rep('''        self.assertEqual(d2["stderr"]["incomplete"], ["unread"])
''', '''        self.assertEqual((d2["stderr"]["incomplete"], d2["stderr"]["bytes"], d2["stderr"]["unprocessed_bytes"]),
                         (["unprocessed", "unread"], 23, 19))                  # Rev3.3 P1: the 19-byte fragment, exactly
''')
# --- TA2(9): cap accounting oracle (public count vs internal cap counter)
rep('''        self.assertEqual(E.processed, 1001); self.assertEqual(E.processed + E.unprocessed, E.bytes)
''', '''        self.assertEqual(E.processed, 1001); self.assertEqual(E.processed + E.unprocessed, E.bytes)
        # Rev3.3 P1 oracle: 400 x "a\\n" (800) + 18 x "Fontconfig\\n" (198) decided; 3-byte cap-cut fragment + 899 excess not
        self.assertEqual((E.bytes, d["stderr"]["unprocessed_bytes"], E.unprocessed), (1900, 902, 899))
''')
# --- TA2(13): exact discard / failure / cap / overlong / finalize / saturation subcases
rep('''        _drain_all(E2); self.assertEqual((E2.lines, E2.unterminated, list(E2.ids)), (0, 0, []))   # discard: never classified
''', '''        _drain_all(E2); self.assertEqual((E2.lines, E2.unterminated, list(E2.ids)), (0, 0, []))   # discard: never classified
        self.assertEqual((_bd(E2)["stderr"]["bytes"], _bd(E2)["stderr"]["unprocessed_bytes"]), (17, 17))   # Rev3.3: 17/17
        self.rev33_accounting()
''')
rep('''    def test_13_eof_overlong_discard_and_combined_reasons(self):''', '''    @staticmethod
    def _fail_line(E, nth):
        """Make the nth _line call of E raise (instance override; the real method is used otherwise)."""
        real = E._line; n = {"c": 0}
        def f(line):
            n["c"] += 1
            if n["c"] == nth: raise RuntimeError("injected _line")
            return real(line)
        E._line = f

    def rev33_accounting(self):
        """Rev3.3 P1: every observed byte is either decided (complete line incl. its newline, counted overlong line and its
        skipped tail, true-EOF flushed line) or known-unprocessed; exact oracles from the scripted input bytes."""
        def st(E, **k): return _bd(E, **k)["stderr"]
        # mid-chunk failure: "abcdef\\n" decided (7); failing "xyz\\n" + "TAIL" + 5 discarded bytes are not (13)
        E = _ev([b"abc", b"def\\nxyz\\nTAIL", b"more\\n"], end="eof"); self._fail_line(E, 2); _drain_all(E); e = st(E)
        self.assertEqual((e["bytes"], e["unprocessed_bytes"], e["incomplete"], e["err"]), (20, 13, ["process", "unprocessed"], "process"))
        self.assertTrue(P.valid_diag(_bd(E)))
        # failure on a line with earlier buffered bytes: "ok\\n" decided (3); "ab" + "cd\\n" + "rest" are not (9)
        E = _ev([b"ok\\nab", b"cd\\nrest"], end="eof"); self._fail_line(E, 2); _drain_all(E); e = st(E)
        self.assertEqual((e["bytes"], e["unprocessed_bytes"]), (12, 9)); self.assertTrue(P.valid_diag(_bd(E)))
        # failed true-EOF flush: "line\\n" decided (5); the 4-byte final fragment is not
        E = _ev([b"line\\nfrag"], end="eof"); self._fail_line(E, 2); _drain_all(E); e = st(E)
        self.assertEqual((e["bytes"], e["unprocessed_bytes"], e["incomplete"]), (9, 4, ["process", "unprocessed"]))
        self.assertTrue(P.valid_diag(_bd(E)))
        # processing cap 10: "0123\\n" decided (5); cap-cut "56789" (5) + excess "abc\\n" (4) are not, with and without EOF
        old = P.DIAG_PROCESS_CAP; P.DIAG_PROCESS_CAP = 10
        try:
            E = _drain_all(_ev([b"0123\\n56789abc\\n"], end="eof")); e = st(E)
            self.assertEqual((e["bytes"], e["unprocessed_bytes"], e["incomplete"], e["unterminated"]), (14, 9, ["unprocessed"], 0))
            E = _drain_all(_ev([b"0123\\n56789abc\\n"], end="block")); E.finalize("deadline"); e = st(E, main_exited=False)
            self.assertEqual((e["bytes"], e["unprocessed_bytes"], e["incomplete"]), (14, 9, ["unprocessed", "unread"]))
        finally: P.DIAG_PROCESS_CAP = old
        # overlong line + skipped tail + newline, and the newline found immediately after a full buffer: all decided
        for chunks, lines, long_ in (([b"x" * 5000 + b"\\nok\\n"], 2, 1), ([b"ok\\n" + b"q" * 9000], 2, 1),
                                     ([b"y" * 4096, b"z\\n"], 1, 1), ([b"y" * 4096, b"\\n"], 1, 0)):
            E = _drain_all(_ev(chunks, end="eof")); e = st(E)
            self.assertEqual((e["bytes"], e["unprocessed_bytes"], e["lines"], e["long_lines"], e["complete"]),
                             (sum(map(len, chunks)), 0, lines, long_, True), chunks)
        # repeated finalize is idempotent
        E = _drain_all(_ev([b"one\\ntwo"], end="block")); E.finalize("deadline"); a = st(E, main_exited=False)
        E.finalize("deadline"); self.assertEqual(st(E, main_exited=False), a); self.assertEqual(a["unprocessed_bytes"], 3)
        # saturation after prior decided bytes: known discarded bytes never collapse to 0 (naive bytes - decided would)
        oldmax = P.DIAG_COUNT_MAX; P.DIAG_COUNT_MAX = 50
        try:
            E = _ev([b"abcd\\n" * 8, b"Z" * 30, b"Z" * 40], end="eof")       # 40 decided, then 70 read in discard mode
            E.pump(1e9 if False else 0) if False else None
            E.reader.chunks = [b"abcd\\n" * 8]; _drain_all(E)                # decided part first (blocked, not EOF yet)
            E.mode = "discard"; E.err = "process"; E.incomplete.add("process")
            E.reader.chunks = [b"Z" * 30]; E.reader.end = "block"; _drain_all(E); e = st(E)
            self.assertEqual((e["bytes"], e["unprocessed_bytes"]), (50, 30))  # observed 70 (saturated), 30 known
            E.reader.chunks = [b"Z" * 40]; E.reader.end = "eof"; _drain_all(E); e = st(E)
            self.assertEqual((e["bytes"], e["unprocessed_bytes"], e["incomplete"]), (50, 50, ["process", "unprocessed"]))
            self.assertTrue(P.valid_diag(_bd(E)))                             # saturated: sum checks skipped, bound kept
        finally: P.DIAG_COUNT_MAX = oldmax

    def test_13_eof_overlong_discard_and_combined_reasons(self):''')
# --- TA5(3): impossible counts / reason mismatch are withheld
rep('''        d = _diag_ok(lines=4); bad.append(d)                                                     # counts don't add up
''', '''        d = _diag_ok(lines=4); bad.append(d)                                                     # counts don't add up
        d = _diag_ok(unprocessed_bytes=130, incomplete=["unprocessed"], complete=False); bad.append(d)   # Rev3.3: > bytes
        d = _diag_ok(unprocessed_bytes=5); bad.append(d)                                         # Rev3.3: bytes, no reason
        d = _diag_ok(incomplete=["unprocessed"], complete=False); bad.append(d)                  # Rev3.3: reason, no bytes
''')
# --- TA5(9): setup + unprocessed is contradictory and must be rejected
rep('''        self.assertGreater(seen, 40)
''', '''        self.assertGreater(seen, 40)
        d = _diag_with(["unread", "setup"]); d["stderr"]["incomplete"] = ["unprocessed", "unread", "setup"]
        d["stderr"]["unprocessed_bytes"] = 1; self.assertFalse(P.valid_diag(d))    # Rev3.3: setup read nothing
''')
# --- TA6(5): new setup-failure modes on the same selector
rep('''        for mode in ("fileno", "set_blocking", "register", "constructor"):''',
    '''        for mode in ("fileno", "set_blocking", "register", "constructor"):     # Rev3.2 modes (Rev3.3 modes below)''')
rep('''        class BadOut(real):
            def __init__(s, *a, **k):
                super().__init__(*a, **k); orig = s.stdout''', '''        self.rev33_setup_modes(real)
        class BadOut(real):
            def __init__(s, *a, **k):
                super().__init__(*a, **k); orig = s.stdout''')
rep('''    def test_06_diag_build_inside_cleanup_measurement(self):''', '''    def rev33_setup_modes(self, real):
        """Rev3.3 P2: partial stderr registration on the SAME selector. Predeclared per mode: the core result stays
        parsed/True (the fixture keeps stdout readable), stdout is never unregistered, stderr is closed exactly once and
        only in the original cleanup (after the selector and stdout), every cleanup stage runs, and the evidence is the
        exact fallback below."""
        import io, selectors as S
        WANT = {"register_after_store": ["unread", "setup"], "get_map_fails": ["stopped", "unread", "setup"],
                "unregister_fails": ["stopped", "unread", "setup"], "stderr_close_fails": ["stopped", "unread", "setup"]}
        for mode, want in WANT.items():
            with self.subTest(mode=mode):
                ev, calls = [], {"reg": [], "unreg": []}
                class Pop(real):
                    def __init__(s, *a, **k):
                        super().__init__(*a, **k); oe, oo = s.stderr, s.stdout
                        class EW(io.RawIOBase):
                            def fileno(self): return oe.fileno()
                            def close(self):
                                ev.append("err_close"); oe.close()
                                if mode == "stderr_close_fails": raise OSError(errno.EIO, "injected stderr close")
                        class OW(io.RawIOBase):
                            def fileno(self): return oo.fileno()
                            def read(self, *x): return oo.read(*x)
                            def close(self): ev.append("out_close"); oo.close()
                        s.stderr = EW(); s.stdout = OW(); s._keep = (oe, oo)
                class Sub:
                    Popen = Pop; PIPE = subprocess.PIPE; DEVNULL = subprocess.DEVNULL; TimeoutExpired = subprocess.TimeoutExpired
                    run = staticmethod(subprocess.run)
                class Sel(S.DefaultSelector):
                    def register(s, fo, evm, data=None):
                        calls["reg"].append(fo); k = super().register(fo, evm, data)
                        if len(calls["reg"]) == 2 and mode != "stderr_close_fails": raise ValueError("injected after store")
                        return k
                    def unregister(s, fo):
                        calls["unreg"].append(fo)
                        if mode == "unregister_fails": raise KeyError("injected unregister")
                        return super().unregister(fo)
                    def get_map(s):
                        if mode == "get_map_fails": raise RuntimeError("injected get_map")
                        return super().get_map()
                    def close(s): ev.append("sel_close"); return super().close()
                class Shim:
                    DefaultSelector = Sel; EVENT_READ = S.EVENT_READ
                saved = (P.subprocess, P.selectors, P.StderrEvidence)
                try:
                    P.subprocess = Sub; P.selectors = Shim
                    if mode == "stderr_close_fails":
                        class Bad(saved[2]):
                            def __init__(self, *a, **k): raise RuntimeError("injected constructor")
                        P.StderrEvidence = Bad
                    r = self.run_fake(self.OK)
                finally: P.subprocess, P.selectors, P.StderrEvidence = saved
                self.check_ok(r); self.assertEqual((r["outcome"], r["value"], r["exit"]), ("parsed", True, 0))
                d = r["diag"]; self.assertTrue(P.valid_diag(d), d)
                self.assertEqual((d["stderr"]["incomplete"], d["stderr"]["bytes"]), (want, 0))
                out_fd, err_fd = calls["reg"][0], calls["reg"][1]
                self.assertNotIn(out_fd, calls["unreg"])                        # stdout never unregistered
                if mode in ("register_after_store", "unregister_fails"): self.assertEqual(calls["unreg"], [err_fd])
                if mode == "get_map_fails": self.assertEqual(calls["unreg"], [])
                self.assertEqual(ev, ["sel_close", "out_close", "err_close"])  # no premature close; original cleanup order

    def test_06_diag_build_inside_cleanup_measurement(self):''')
open(p, "w").write(s); print("patched")
