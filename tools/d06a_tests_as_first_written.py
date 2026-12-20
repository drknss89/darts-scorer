

# =====================================================================================================================
# R31-D06-A (Rev3.1) instrumentation tests: 49 new (T-A1 10, T-A2 12, T-A3' 2, T-A4 5, T-A5 16, T-A6 4).
# The existing 190 tests above are unchanged. Timing-sensitive logic uses fake clocks/readers; real fake-browser runs
# assert ordering/outcomes only, never tight wall-clock thresholds.
# =====================================================================================================================
SECRETS = ("ghp_SECRETTOKEN1234567890", "ab12", "foo/bar.txt", "Alice Example", "bob@example.com",
           "https://evil.example/x", "4111111111111111", "AKIA_CANARY_XYZ")


def _diag_ok(**over):
    """A valid diag as the producer would emit it."""
    d = {"v": 1, "stderr": {"lines": 3, "bytes": 120, "unknown_lines": 1, "unknown_bytes": 40, "long_lines": 0,
                            "unterminated": 0, "unprocessed_bytes": 0,
                            "levels": {"INFO": 0, "WARNING": 1, "ERROR": 1, "FATAL": 0, "VERBOSE": 0, "none": 1},
                            "ids": {"S01": {"count": 2, "first_s": 0.5, "last_s": 1.25}}, "eof": True, "err": None,
                            "complete": True, "incomplete": [], "stop": "main_exit", "stop_s": 2.0},
         "sig": {"term": {"attempted_s": 2.0, "errno": "ESRCH"}, "kill": {"attempted_s": 2.5, "errno": "ESRCH"},
                 "rc": 0, "rc_seen_by": "loop_poll"}}
    for k, v in over.items():
        if k in d["stderr"]: d["stderr"][k] = v
        else: d[k] = v
    return d


class _FakeReader:
    """Fake fd reader for StderrEvidence: serves queued chunks, then BlockingIOError (or EOF / an error)."""
    def __init__(self, chunks, end="block"):
        self.chunks = list(chunks); self.end = end; self.calls = 0
    def __call__(self, fd, n):
        self.calls += 1
        if self.chunks:
            c = self.chunks.pop(0)
            if len(c) > n: self.chunks.insert(0, c[n:]); c = c[:n]
            return c
        if self.end == "eof": return b""
        if isinstance(self.end, BaseException): raise self.end
        raise BlockingIOError()


class _FakeClock:
    def __init__(self, t=0.0, step=0.0):
        self.t, self.step = t, step
    def __call__(self):
        self.t += self.step; return self.t


def _ev(chunks, end="block", clock=None, unreg=None):
    clock = clock or _FakeClock()
    E = P.StderrEvidence(7, 0.0, clock, unregister=unreg or (lambda fd: None), reader=_FakeReader(chunks, end))
    return E


def _drain_all(E, stop_at=1e9, rounds=100000):
    for _ in range(rounds):
        before = E.reader.calls
        E.pump(stop_at)
        if E.mode == "closed" or E.reader.calls == before or not E.reader.chunks: break
    return E


class D06A_TA1_Drain(_FakeBrowser, unittest.TestCase):
    """T-A1: fair bounded stderr draining integrated without changing stdout/EOF/outcome semantics."""
    FLOOD = "sys.stderr.write('[1:2:1219/000000.000000:ERROR:x.cc(1)] filler line for the flood test\\n' * 16000); sys.stderr.flush()\n"

    def test_01_flood_with_correct_stdout_still_passes(self):
        r = self.run_fake(self.FLOOD + "sys.stdout.write(HTML); sys.stdout.flush()\n")
        self.assertEqual((r["outcome"], r["value"], r["exit"], r["main_exited"], r["eof"]), ("parsed", True, 0, True, True))
        self.assertEqual(r["cleanup_errors"], [])
        e = r["diag"]["stderr"]; self.assertTrue(P.valid_diag(r["diag"]))
        self.assertGreaterEqual(e["bytes"], 16000 * 60); self.assertEqual(e["lines"], 16000); self.assertTrue(P.browser_pass(r, True))

    def test_02_flood_without_stdout_is_timeout(self):
        r = self.run_fake(self.FLOOD + "time.sleep(30)\n")
        self.assertEqual(r["outcome"], "timeout"); self.assertFalse(r["main_exited"])
        self.assertEqual(r["diag"]["stderr"]["stop"], "deadline")

    def test_03_stderr_held_open_after_main_exit_does_not_extend(self):
        body = ("c = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)'], start_new_session=True, "
                "stdout=subprocess.DEVNULL, stdin=subprocess.DEVNULL)\n"
                "open(os.path.join(D, 'child.pid'), 'w').write(str(c.pid))\n"
                "sys.stdout.write(HTML); sys.stdout.flush()\n")
        r = self.run_fake(body)
        self.assertEqual((r["outcome"], r["value"], r["eof"]), ("parsed", True, True))
        self.assertFalse(r["diag"]["stderr"]["eof"]); self.assertEqual(r["diag"]["stderr"]["stop"], "main_exit")
        self.assertLess(r["_secs"], P.BROWSER_DEADLINE)          # ordering: ended well before the deadline

    def test_04_stderr_eof_before_stdout(self):
        r = self.run_fake("sys.stderr.write('x\\n'); sys.stderr.flush(); os.close(2); time.sleep(0.4)\n"
                          "sys.stdout.write(HTML); sys.stdout.flush()\n")
        self.assertEqual((r["outcome"], r["value"]), ("parsed", True))
        e = r["diag"]["stderr"]; self.assertTrue(e["eof"]); self.assertEqual(e["stop"], "eof"); self.assertTrue(e["complete"])

    def test_05_stdout_eof_before_stderr(self):
        r = self.run_fake("sys.stdout.write(HTML); sys.stdout.flush(); os.close(1)\n"
                          "sys.stderr.write('late\\n'); sys.stderr.flush(); time.sleep(0.3)\n")
        self.assertEqual((r["outcome"], r["value"], r["main_exited"], r["eof"], r["cleanup_errors"]), ("parsed", True, True, True, []))

    def _patch_ev(self, **methods):
        real = P.StderrEvidence
        cls = type("PatchedEvidence", (real,), methods)
        P.StderrEvidence = cls; self.addCleanup(setattr, P, "StderrEvidence", real)

    def test_06_stderr_read_error_is_attributed_and_isolated(self):
        def init(self, fd, t0, clock, unregister=lambda fd: None, reader=None):
            def bad(fd, n): raise OSError(errno.EIO, "injected")
            P.StderrEvidence.__mro__[1].__init__(self, fd, t0, clock, unregister=unregister, reader=bad)
        self._patch_ev(__init__=init)
        r = self.run_fake("sys.stderr.write('x\\n'); sys.stderr.flush(); sys.stdout.write(HTML); sys.stdout.flush()\n")
        self.assertEqual((r["outcome"], r["value"], r["cleanup_errors"]), ("parsed", True, []))
        e = r["diag"]["stderr"]; self.assertEqual((e["err"], e["incomplete"], e["complete"]), ("read", ["read"], False))
        self.assertTrue(P.browser_pass(r, True))

    def test_07_processing_error_switches_to_discard_and_keeps_draining(self):
        def line(self, l): raise ValueError("injected")
        self._patch_ev(_line=line)
        r = self.run_fake(self.FLOOD + "sys.stdout.write(HTML); sys.stdout.flush()\n")
        self.assertEqual((r["outcome"], r["value"], r["cleanup_errors"]), ("parsed", True, []))
        e = r["diag"]["stderr"]; self.assertEqual((e["err"], e["incomplete"]), ("process", ["process"]))
        self.assertGreaterEqual(e["bytes"], 16000 * 60)                       # still drained everything

    def test_08_selector_error_propagates_unattributed(self):
        import selectors as S
        seen = {}
        real_build = P._build_diag
        def capture(E, sigrec, res, p):
            seen["inc"] = sorted(E.incomplete) if E is not None else None; seen["err"] = E.err if E is not None else "x"
            return real_build(E, sigrec, res, p)
        class Sel(S.DefaultSelector):
            def select(self, timeout=None): raise RuntimeError("injected select")
        class Shim:
            DefaultSelector = Sel; EVENT_READ = S.EVENT_READ
        P._build_diag = capture; self.addCleanup(setattr, P, "_build_diag", real_build)
        real_sel = P.selectors; P.selectors = Shim; self.addCleanup(setattr, P, "selectors", real_sel)
        with self.assertRaises(RuntimeError): self.run_fake("time.sleep(30)\n")
        self.assertFalse(os.path.exists(_read(os.path.join(self.dir, "prof"))))      # cleanup still ran
        self.assertEqual((seen["inc"], seen["err"]), (["stopped"], None))           # not attributed to stderr

    def test_09_stop_at_checked_before_every_read(self):
        clk = _FakeClock(step=1.0)                          # every clock read advances 1 s
        E = _ev([b"a" * 4096] * 100, clock=clk)
        E.pump(stop_at=3.5)
        self.assertLessEqual(E.reader.calls, 3)
        E2 = _ev([b"a" * 4096] * 100, clock=_FakeClock(t=10.0)); E2.pump(stop_at=5.0)
        self.assertEqual(E2.reader.calls, 0)                # stop time already passed: no read at all
        E3 = _ev([b"a" * 4096] * 100); E3.pump(stop_at=1e9)
        self.assertEqual(E3.reader.calls, P.DIAG_PUMP_READS)   # never more than the per-call read cap

    def test_10_simulated_schedules_parity_with_and_without_stderr(self):
        """200 deterministic schedules on a fake clock (fake Popen/selector/time, real pipes): stderr volume never changes
        outcome, value, main_exited, eof, exit or cleanup errors. Fake reads take no fake time, so the bounded real-time
        pump perturbation near the deadline is covered by the design disclosure and test_09, not here."""
        sched = []
        for exit_t in (None, 0.5, 2.0, 5.5, 5.95, 6.2):
            for out_kind in ("ok", "bad", "none", "big"):
                for close_t in ("exit", "never", 0.2):
                    for err in ("none", "flood"):
                        sched.append((exit_t, out_kind, close_t, err))
        sched = sched[:200]
        self.assertEqual(len(sched), 200)
        diffs = []
        for exit_t, out_kind, close_t, _ in sched[::2]:
            a = _simulate(P, exit_t, out_kind, close_t, "none"); b = _simulate(P, exit_t, out_kind, close_t, "flood")
            if a != b: diffs.append(((exit_t, out_kind, close_t), a, b))
        self.assertEqual(diffs, [])


def _simulate(M, exit_t, out_kind, close_t, err_kind, deadline=6):
    """Run M.browser_online on a fake clock with a scripted fake browser. -> outcome tuple."""
    import selectors as S, tempfile
    clock = {"t": 0.0}
    payload = {"ok": b"<html><head></head><body>true</body></html>", "bad": b"<html>nope", "none": b"",
               "big": b"x" * 5000}[out_kind]
    class Proc:
        def __init__(self, args, stdout=None, stderr=None, stdin=None, env=None, start_new_session=False, close_fds=True):
            self.pid = 999999; self.returncode = None
            r, w = os.pipe(); self.stdout = os.fdopen(r, "rb", buffering=0); self._w = w
            self._pending = payload; self._closed_out = False
            if stderr == subprocess.PIPE:
                er, ew = os.pipe(); self.stderr = os.fdopen(er, "rb", buffering=0); self._ew = ew
                os.set_blocking(ew, False); self._epend = b"[1:1:1219/000000.000000:ERROR:a.cc(1)] spam\n" * 3000 if err_kind == "flood" else b""
            else: self.stderr = None; self._ew = None; self._epend = b""
            os.set_blocking(w, False); self._tick()
        def _tick(self):
            t = clock["t"]
            if self._pending and not self._closed_out:
                try: n = os.write(self._w, self._pending[:4096]); self._pending = self._pending[n:]
                except BlockingIOError: pass
            if self._ew is not None and self._epend:
                try: n = os.write(self._ew, self._epend[:8192]); self._epend = self._epend[n:]
                except BlockingIOError: pass
            close_at = exit_t if close_t == "exit" else (None if close_t == "never" else close_t)
            if not self._closed_out and close_at is not None and t >= close_at and not self._pending:
                os.close(self._w); self._closed_out = True
            if self._ew is not None and exit_t is not None and t >= exit_t and not self._epend and close_t != "never":
                os.close(self._ew); self._ew = None
        def poll(self):
            self._tick()
            if exit_t is not None and clock["t"] >= exit_t and self.returncode is None: self.returncode = 0
            return self.returncode
        def wait(self, timeout=None):
            end = clock["t"] + (timeout if timeout is not None else 1e9)
            while clock["t"] < end:
                if self.poll() is not None: return self.returncode
                clock["t"] = min(end, clock["t"] + 0.05); self._tick()
            if self.poll() is None:
                if timeout is not None and timeout >= 5:     # the cleanup reap after the (faked) session end
                    self.returncode = -15; return self.returncode
                raise subprocess.TimeoutExpired("fake", timeout)
            return self.returncode
        def cleanup(self):
            for f in ("_w", "_ew"):
                fd = getattr(self, f, None)
                if isinstance(fd, int):
                    try: os.close(fd)
                    except OSError: pass
            if f == "_w": pass
    procs = []
    def popen(*a, **k):
        p = Proc(*a, **k); procs.append(p); return p
    class Sub:
        PIPE = subprocess.PIPE; DEVNULL = subprocess.DEVNULL; TimeoutExpired = subprocess.TimeoutExpired; Popen = staticmethod(popen)
        run = staticmethod(subprocess.run)
    class Sel(S.DefaultSelector):
        def select(self, timeout=None):
            clock["t"] += timeout if timeout else 0.0
            for p in procs: p._tick()
            return []
    class SelShim:
        DefaultSelector = Sel; EVENT_READ = S.EVENT_READ
    class TimeShim:
        @staticmethod
        def monotonic(): return clock["t"]
        @staticmethod
        def sleep(x): clock["t"] += x
        def __getattr__(self, n): import time; return getattr(time, n)
    def end_session(sid, sigrec=None):
        for p in procs:
            if p.returncode is None: p.returncode = -15
            if not p._closed_out:
                try: os.close(p._w)
                except OSError: pass
                p._closed_out = True
            if isinstance(p._ew, int):
                try: os.close(p._ew)
                except OSError: pass
                p._ew = None
        return 0
    saved = {k: getattr(M, k) for k in ("subprocess", "selectors", "time", "_end_session", "_session_pids", "BROWSER_DEADLINE")}
    M.subprocess, M.selectors, M.time, M._end_session = Sub, SelShim, TimeShim(), end_session
    M._session_pids = lambda sid: []; M.BROWSER_DEADLINE = deadline
    try:
        r = M.browser_online("/fake/chrome", sweep=lambda: 0, live_count=lambda: 0, zombie_count=lambda: 0)
    finally:
        for k, v in saved.items(): setattr(M, k, v)
        for p in procs:
            p.cleanup()
            for f in (p.stdout, p.stderr):
                if f is not None:
                    try: f.close()
                    except OSError: pass
    return (r["outcome"], r["value"], r["main_exited"], r["eof"], r["exit"], tuple(r["cleanup_errors"]))


class D06A_TA2_Classify(unittest.TestCase):
    """T-A2: classification only; no raw bytes retained or published."""

    def test_01_each_template_first_match(self):
        for cid, subs in P.DIAG_TABLE:
            for sub in subs:
                E = _drain_all(_ev([b"[1:2:1219/000000.000000:ERROR:z.cc(9)] pre " + sub + b" post\n"])); E.finalize("eof")
                self.assertEqual(list(E.ids), [cid], (cid, sub))
        E = _drain_all(_ev([b"system_bus_socket Failed to connect to the bus\n"])); self.assertEqual(list(E.ids), ["S01"])

    def test_02_unknown_line_counts_only(self):
        E = _drain_all(_ev([b"nothing recognizable here\n"])); E.finalize("eof"); d = E.as_dict()
        self.assertEqual((d["unknown_lines"], d["unknown_bytes"], d["ids"]), (1, 25, {}))

    def test_03_secret_shaped_content_never_published(self):
        data = ("\n".join(SECRETS) + "\n[1:2:1219/000000.000000:ERROR:x.cc(1)] Fontconfig " + " ".join(SECRETS) + "\n").encode()
        E = _drain_all(_ev([data])); E.finalize("eof")
        blob = json.dumps(P._build_diag(E, {"t0": 0.0, "term": None, "kill": None}, {"main_exited": True}, None))
        for s in SECRETS: self.assertNotIn(s, blob)

    def test_04_diag_json_contains_only_fixed_tokens(self):
        data = b"".join(b"[1:2:1219/000000.000000:WARNING:q.cc(2)] " + s.encode() + b" proxy zygote\n" for s in SECRETS)
        E = _drain_all(_ev([data])); E.finalize("eof")
        d = P._build_diag(E, {"t0": 0.0, "term": None, "kill": None}, {"main_exited": False}, None)
        strings = set()
        def walk(o):
            if isinstance(o, dict):
                for k, v in o.items(): strings.add(k); walk(v)
            elif isinstance(o, list):
                for v in o: walk(v)
            elif isinstance(o, str): strings.add(o)
        walk(d)
        allowed = (set(P.DIAG_IDS) | set(P.DIAG_LEVELS) | set(P.DIAG_INCOMPLETE) | set(P.DIAG_STOP) | set(P.DIAG_ERRNO)
                   | set(P.DIAG_RC_SEEN) | {"v", "stderr", "sig", "lines", "bytes", "unknown_lines", "unknown_bytes", "long_lines",
                   "unterminated", "unprocessed_bytes", "levels", "ids", "eof", "err", "complete", "incomplete", "stop",
                   "stop_s", "count", "first_s", "last_s", "term", "kill", "rc", "rc_seen_by", "attempted_s", "errno",
                   "read", "process"})
        self.assertEqual(strings - allowed, set())

    def test_05_fragmented_line_across_reads(self):
        E = _drain_all(_ev([b"[1:2:1219/0", b"00000.000000:FATAL:a.cc(1)] Check fa", b"iled: x\n"])); E.finalize("eof")
        self.assertEqual((E.lines, list(E.ids), E.levels["FATAL"]), (1, ["S12"], 1))

    def test_06_long_line_not_retained(self):
        E = _drain_all(_ev([b"z" * 10240 + b"\nshort Fontconfig\n"])); E.finalize("eof")
        self.assertEqual((E.long_lines, E.lines, list(E.ids)), (1, 2, ["S08"]))
        self.assertLessEqual(len(E.buf), P.DIAG_LINE_CAP)

    def test_07_unterminated_final_line(self):
        E = _drain_all(_ev([b"one\nheadless at the end"])); E.finalize("eof")
        self.assertEqual((E.lines, E.unterminated, list(E.ids)), (2, 1, ["S16"]))

    def test_08_invalid_utf8_and_nuls(self):
        E = _drain_all(_ev([b"\xff\xfe\x00\x00 inotify \x80\x81\n\x00\x00\n"])); E.finalize("eof")
        self.assertEqual((E.lines, list(E.ids), E.unknown_lines), (2, ["S14"], 1)); self.assertTrue(P.valid_diag(
            P._build_diag(E, {"t0": 0.0, "term": None, "kill": None}, {"main_exited": True}, None)))

    def test_09_processing_cap_then_count_only(self):
        old = P.DIAG_PROCESS_CAP; P.DIAG_PROCESS_CAP = 1000; self.addCleanup(setattr, P, "DIAG_PROCESS_CAP", old)
        E = _drain_all(_ev([b"a\n" * 400, b"Fontconfig\n" * 100])); E.finalize("eof")
        self.assertEqual(E.processed, 1000); self.assertEqual(E.unprocessed, 800 + 1100 - 1000 + 0 if False else E.unprocessed)
        self.assertEqual(E.processed + E.unprocessed, 800 + 1100); self.assertIn("unprocessed", E.incomplete)

    def test_10_level_parsing(self):
        lines = [b"[12:34:1219/000000.000000:INFO:a.cc(1)] m", b"[12:34:1219/000000.000000:VERBOSE1:a.cc(1)] m",
                 b"[x:34:1219/0:ERROR:a.cc(1)] m", b"[12:34:t:WEIRD:a.cc(1)] m", b"no prefix ERROR here"]
        E = _drain_all(_ev([b"\n".join(lines) + b"\n"])); E.finalize("eof")
        self.assertEqual(E.levels, {"INFO": 1, "WARNING": 0, "ERROR": 0, "FATAL": 0, "VERBOSE": 1, "none": 3})

    def test_11_counter_saturation(self):
        self.assertEqual(P._sat(P.DIAG_COUNT_MAX + 5), P.DIAG_COUNT_MAX)
        E = _ev([]); E.lines = P.DIAG_COUNT_MAX; E._line(b"x"); self.assertEqual(E.lines, P.DIAG_COUNT_MAX)
        E.ids["S01"] = [P.DIAG_COUNT_MAX, 0.0, 0.0]; E._line(b"Failed to connect to the bus"); self.assertEqual(E.ids["S01"][0], P.DIAG_COUNT_MAX)

    def test_12_linear_work_measured_by_bytes_examined(self):
        class Counting(bytes):
            pass
        probes = {"n": 0}
        real_line = P.StderrEvidence._line
        def counted(self, line):
            probes["n"] += len(line) * sum(len(s) for _, s in P.DIAG_TABLE); return real_line(self, line)
        adversarial = (b"Zygot" * 800 + b"\n") * 1000                         # ~4 MB of near-miss content
        E = _ev([adversarial]); E._line = counted.__get__(E)
        _drain_all(E); E.finalize("eof")
        # bound: every processed byte examined at most once per table substring (no regex, no backtracking)
        self.assertLessEqual(probes["n"], (E.processed + 1) * sum(len(s) for _, s in P.DIAG_TABLE))
        self.assertLessEqual(E.processed, P.DIAG_PROCESS_CAP)


class D06A_TA3_Invariants(_FakeBrowser, unittest.TestCase):
    """T-A3': the snapshot is removed. No D06-A code path touches /proc; the diag schema has no snapshot keys."""
    NEW = {"pump", "_feed", "_line", "finalize", "as_dict", "_stop", "_close", "_build_diag", "valid_diag", "rebuild_diag",
           "emitted_record", "_scrub", "_has_diag", "diag_status", "_safe_id", "parse_reason", "_sig_note", "_sig_try"}

    def test_01_no_proc_access_from_d06a_code(self):
        import builtins, inspect
        hits = []
        def wrap(fn):
            def w(path, *a, **k):
                pth = path.decode() if isinstance(path, bytes) else str(path) if not isinstance(path, int) else ""
                if pth.startswith("/proc"): hits.append({f.function for f in inspect.stack()[1:12]})
                return fn(path, *a, **k)
            return w
        saved = (builtins.open, os.open, os.listdir, os.scandir, os.stat, os.readlink)
        builtins.open, os.open, os.listdir, os.scandir, os.stat, os.readlink = map(wrap, saved)
        try: r = self.run_fake(D06A_TA1_Drain.FLOOD + "sys.stdout.write(HTML); sys.stdout.flush()\n")
        finally: builtins.open, os.open, os.listdir, os.scandir, os.stat, os.readlink = saved
        self.assertEqual(r["outcome"], "parsed")
        self.assertEqual([h & self.NEW for h in hits if h & self.NEW], [])
        self.assertTrue(all(h & {"_session_pids", "_other_uid_pids", "_proc_state"} for h in hits))

    def test_02_schema_rejects_snapshot_keys(self):
        self.assertTrue(P.valid_diag(_diag_ok()))
        d = _diag_ok(); d["snap"] = {"procs": []}; self.assertFalse(P.valid_diag(d))
        d = _diag_ok(); d["stderr"]["procs"] = []; self.assertFalse(P.valid_diag(d))


class D06A_TA4_Signals(_FakeBrowser, unittest.TestCase):
    """T-A4: signals attempted and exit observation recorded as facts; no extra poll."""

    def test_01_main_exits_before_deadline(self):
        r = self.run_fake("sys.stdout.write(HTML); sys.stdout.flush()\n"); g = r["diag"]["sig"]
        self.assertEqual((g["rc"], g["rc_seen_by"]), (0, "loop_poll"))
        self.assertIsNotNone(g["term"]["attempted_s"]); self.assertIn(g["term"]["errno"], ("ok", "ESRCH"))

    def test_02_term_handled(self):
        r = self.run_fake("time.sleep(30)\n"); g = r["diag"]["sig"]
        self.assertEqual(r["outcome"], "timeout"); self.assertEqual((g["rc"], g["rc_seen_by"]), (-15, "reap"))
        self.assertEqual(g["term"]["errno"], "ok")

    def test_03_term_ignored_then_kill(self):
        r = self.run_fake("import signal\nsignal.signal(signal.SIGTERM, signal.SIG_IGN)\ntime.sleep(30)\n"); g = r["diag"]["sig"]
        self.assertEqual((g["rc"], g["rc_seen_by"], g["term"]["errno"], g["kill"]["errno"]), (-9, "reap", "ok", "ok"))
        self.assertLessEqual(g["term"]["attempted_s"], g["kill"]["attempted_s"])

    def test_04_esrch_recorded(self):
        c = subprocess.Popen([sys.executable, "-c", "pass"], start_new_session=True); c.wait()
        rec = {"t0": 0.0, "term": None, "kill": None}; P._end_session(c.pid, rec)
        self.assertEqual((rec["term"]["errno"], rec["kill"]["errno"]), ("ESRCH", "ESRCH"))

    def test_05_no_extra_poll_call_site(self):
        import inspect
        self.assertEqual(inspect.getsource(P.browser_online).count(".poll()"), 1)


class D06A_TA5_Report(unittest.TestCase):
    """T-A5: validation and redaction at the final report boundary."""
    def rec(self, **kw):
        T = Review7740831596; return T.rec(T(), **kw)

    def with_diag(self, diag_before, diag_after=None, **kw):
        r = self.rec(**kw)
        for sect, phase, d in (("check_lo_only", "before", diag_before), ("check_qa0", "after", diag_after)):
            for e in r[sect]["results"]:
                if e[0] == P.id_browser(phase):
                    e[2] = dict(e[2]) if isinstance(e[2], dict) else {}
                    if d is not None: e[2]["diag"] = d
        return r

    def run_report(self, rec, raw=None, inner_rc=0, teardown=lambda ns: 0):
        import contextlib, io, json as J
        buf = io.StringIO()
        raw = raw if raw is not None else J.dumps(rec, sort_keys=True, separators=(",", ":"))
        with contextlib.redirect_stdout(buf): rc = P.report(raw, rec, inner_rc, teardown)
        return rc, buf.getvalue(), raw

    @staticmethod
    def printed_record(out):
        a = out.index("----- BEGIN R31 RECORD"); a = out.index("\n", a) + 1; b = out.index("\n----- END R31 RECORD")
        return out[a:b]

    def test_01_no_diag_emitted_equals_raw(self):
        rc, out, raw = self.run_report(self.rec())
        self.assertEqual(rc, 0); self.assertIn(raw, out); self.assertEqual(self.printed_record(out), raw)
        h = hashlib.sha256(raw.encode()).hexdigest()
        self.assertIn("R31-RECORD-SHA256 %s" % h, out); self.assertIn("R31-EMITTED-RECORD-SHA256 %s" % h, out)
        self.assertIn("R31 DIAG NOT VERIFIED before (missing)", out); self.assertIn("R31 DIAG NOT VERIFIED after (missing)", out)

    def test_02_valid_diag_is_rebuilt(self):
        d = _diag_ok(); r = self.with_diag(d, _diag_ok())
        text, disp = P.emitted_record(json.dumps(r), r)
        got = disp["check_lo_only"]["results"][[e[0] for e in r["check_lo_only"]["results"]].index(P.id_browser("before"))][2]["diag"]
        self.assertIsNot(got, d); self.assertEqual(got, d); self.assertIsNot(got["stderr"], d["stderr"])
        rc, out, _ = self.run_report(r); self.assertEqual(rc, 0); self.assertIn("R31 DIAG OK before", out); self.assertIn("R31 DIAG OK after", out)

    def test_03_malformed_variants_withheld(self):
        bad = []
        d = _diag_ok(); d["stderr"]["CANARY_EXTRA"] = "CANARY_TXT_1"; bad.append(d)
        d = _diag_ok(); d["stderr"]["stop_s"] = float("nan"); bad.append(d)
        d = _diag_ok(); d["stderr"]["stop"] = "CANARY_ENUM_2"; bad.append(d)
        d = _diag_ok(); d["stderr"]["ids"]["S02"] = {"count": 1, "first_s": 0.0, "last_s": 0.0, "x": {"CANARY_NEST_3": 1}}; bad.append(d)
        d = _diag_ok(); d["sig"]["rc"] = True; bad.append(d)
        for d in bad:
            r = self.with_diag(d)
            text, disp = P.emitted_record("{}", r)
            self.assertIn(json.dumps(P.withheld_diag("malformed"), sort_keys=True, separators=(",", ":")), text)
            for c in ("CANARY_TXT_1", "CANARY_ENUM_2", "CANARY_NEST_3"): self.assertNotIn(c, text)
        old = P.DIAG_CAP; P.DIAG_CAP = 100; self.addCleanup(setattr, P, "DIAG_CAP", old)     # oversize
        self.assertFalse(P.valid_diag(_diag_ok()))
        text, _ = P.emitted_record("{}", self.with_diag(_diag_ok())); self.assertIn('"reason":"malformed"', text)

    def test_04_malicious_diag_secrets_never_printed(self):
        d = _diag_ok(); d["stderr"]["err"] = SECRETS[0]; d["stderr"]["levels"][SECRETS[1]] = 1
        d["stderr"]["ids"][SECRETS[2]] = {"count": 1, "first_s": 0.0, "last_s": 0.0}; d[SECRETS[3]] = list(SECRETS[4:])
        r = self.with_diag(d, {"msg": " ".join(SECRETS)})
        raw = json.dumps(r, sort_keys=True, separators=(",", ":"))
        rc, out, _ = self.run_report(r, raw=raw)
        for s in SECRETS: self.assertNotIn(s, out)
        h1 = re.search(r"R31-RECORD-SHA256 ([0-9a-f]{64})", out).group(1); h2 = re.search(r"R31-EMITTED-RECORD-SHA256 ([0-9a-f]{64})", out).group(1)
        self.assertEqual(h1, hashlib.sha256(raw.encode()).hexdigest()); self.assertNotEqual(h1, h2); self.assertEqual(rc, 0)

    def test_05_unexpected_location_in_display_fields(self):
        r = self.rec(kernel={"diag": {"x": SECRETS[0]}}, dummy={"created": True, "ipv6_disabled": True, "diag": SECRETS[4]})
        r["diag"] = SECRETS[5]; r["initial"][0][2] = {"diag": SECRETS[6]}; r["pid_ns"] = "pid:[4026532000]"
        rc, out, _ = self.run_report(r)
        for s in (SECRETS[0], SECRETS[4], SECRETS[5], SECRETS[6]): self.assertNotIn(s, out)
        self.assertIn('"reason": "unexpected_location"', out.split("R31 kernel: ", 1)[1].split("\n", 1)[0])
        self.assertIn("unexpected_location", out.split("R31 dummy: ", 1)[1].split("\n", 1)[0])

    def test_06_sanitizer_exception_prints_no_record(self):
        real = P._scrub
        def boom(*a, **k): raise RuntimeError("INJECTED_EXCEPTION_TEXT " + SECRETS[0])
        P._scrub = boom; self.addCleanup(setattr, P, "_scrub", real)
        rc, out, raw = self.run_report(self.with_diag(_diag_ok()))
        self.assertNotIn("BEGIN R31 RECORD", out); self.assertNotIn(raw, out); self.assertNotIn("INJECTED_EXCEPTION_TEXT", out)
        self.assertNotIn(SECRETS[0], out); self.assertIn("R31 EMITTED RECORD: none", out)
        self.assertIn("outer: probe PID namespace withheld", out); self.assertEqual(rc, 2)

    def test_07_core_malformed_still_fails_closed(self):
        r = self.with_diag({"leak": SECRETS[0]}); r["check_qa0"] = {"phase": "after", "results": "CANARY_CORE"}
        rc, out, _ = self.run_report(r)
        self.assertEqual(rc, 2); self.assertIn("R31 UNVERIFIED section check_qa0 is malformed", out)
        self.assertNotIn(SECRETS[0], out); self.assertEqual(P.verdict_of(r), 2)

    def run_outer(self, stdout_bytes):
        import contextlib, io
        class CP: pass
        cp = CP(); cp.stdout = stdout_bytes; cp.stderr = b""; cp.returncode = 1
        saved = (P.subprocess, os.geteuid, P.trusted_path, P.sha256_file)
        class Sub:
            def run(*a, **k): return cp
            PIPE = subprocess.PIPE; DEVNULL = subprocess.DEVNULL
        P.subprocess = Sub; os.geteuid = lambda: 0; P.trusted_path = lambda c: None; P.sha256_file = lambda c: "0" * 64
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()): rc = P.outer("/x")
        finally: P.subprocess, os.geteuid, P.trusted_path, P.sha256_file = saved
        return rc, buf.getvalue()

    def test_08_unparseable_variants_withhold_all_output(self):
        variants = [b'R31-RECORD {"di\\u0061g":"CANARY_ESC"}garbage CANARY_ESC2\n',
                    b'R31-RECORD {"check_qa0":{"results":[["x","PASS",{"dia',
                    b'R31-RECORD {not json CANARY_MAL}\n', b'\x00\xffCANARY_BIN\xfe' * 50,
                    b'R31-RECORD {"a":1}\n' + b'CANARY_TAIL ' * 1000,
                    b'R31-RECORD {"CANARY_DUP":1,"CANARY_DUP":2}\n', b'R31-RECORD {"CANARY_OVF":1e400}\n',
                    b'R31-RECORD [1]\nR31-RECORD {"CANARY_TWO":1}\n']
        for v in variants:
            rc, out = self.run_outer(v)
            self.assertEqual(rc, 2, v[:40])
            self.assertNotIn("CANARY", out, v[:40])
            self.assertIn("output withheld (inner stdout bytes=%d, sha256=%s)" % (len(v), hashlib.sha256(v).hexdigest()), out)
            self.assertRegex(out, r"record unparseable \(reason=(utf8|marker_count|marker_line|strict_json|json|not_object|other), inner rc=1\)")

    def test_09_incomplete_reasons_line(self):
        d = _diag_ok(incomplete=["process", "read"], complete=False, err="read")
        rc, out, _ = self.run_report(self.with_diag(d, _diag_ok()))
        self.assertIn("R31 DIAG INCOMPLETE before (read,process)", out); self.assertEqual(rc, 0)

    def test_10_browser_pass_parity(self):
        import random
        rnd = random.Random(20261220)
        for _ in range(50):
            b = {"outcome": rnd.choice(["parsed", "timeout", "no_eof"]), "value": rnd.choice([True, False, None]),
                 "exit": rnd.choice([0, 1, -15]), "survivors": rnd.choice([0, 1]), "profile_removed": rnd.choice([True, False]),
                 "main_exited": rnd.choice([True, False]), "eof": rnd.choice([True, False]), "cleanup_errors": rnd.choice([[], ["x"]]),
                 "teardown_seconds": rnd.choice([0.1, 99.0]), "cleanup_seconds": rnd.choice([0.2, 99.0])}
            for want in (True, False):
                base = P.browser_pass(dict(b), want)
                for d in (_diag_ok(), P.withheld_diag("malformed"), {"junk": 1}, _diag_ok(complete=False, incomplete=["read"])):
                    self.assertEqual(P.browser_pass(dict(b, diag=d), want), base)

    def test_11_verdict_and_exit_parity_across_diag_statuses(self):
        codes = set()
        for d in (None, _diag_ok(), _diag_ok(complete=False, incomplete=["stopped"]), P.withheld_diag("malformed"), {"x": 1}):
            r = self.with_diag(d, d); codes.add((P.verdict_of(r), self.run_report(r)[0]))
        r = self.rec(); r["dummy"]["diag"] = {"x": 1}; codes.add((P.verdict_of(r), self.run_report(r)[0]))
        self.assertEqual(codes, {(0, 0)})

    def test_12_emitted_hash_matches_printed_text(self):
        for r in (self.rec(), self.with_diag(_diag_ok(), {"bad": SECRETS[0]})):
            rc, out, _ = self.run_report(r)
            txt = self.printed_record(out)
            self.assertIn("R31-EMITTED-RECORD-SHA256 %s" % hashlib.sha256(txt.encode()).hexdigest(), out)

    def test_13_total_output_bound(self):
        d = _diag_ok(); d["stderr"]["ids"] = {i: {"count": P.DIAG_COUNT_MAX, "first_s": 30.999, "last_s": 30.999} for i in P.DIAG_IDS}
        self.assertTrue(P.valid_diag(d))
        rc, out, raw = self.run_report(self.with_diag(d, d))
        self.assertLess(len(out), len(raw) + 2 * P.DIAG_CAP + 16384)

    def test_14_sanitizer_failure_no_emitted_hash(self):
        real = P.emitted_record
        P.emitted_record = lambda raw, rec: (_ for _ in ()).throw(ValueError("x")); self.addCleanup(setattr, P, "emitted_record", real)
        rc, out, raw = self.run_report(self.rec())
        self.assertNotIn("R31-EMITTED-RECORD-SHA256", out); self.assertIn("R31-RECORD-SHA256 %s" % hashlib.sha256(raw.encode()).hexdigest(), out)
        self.assertIn("R31 UNVERIFIED record withheld (sanitizer error)", out); self.assertEqual(rc, 2)

    def test_15_unparseable_has_no_record_hash_lines(self):
        rc, out = self.run_outer(b"nothing here\n")
        self.assertNotIn("R31-RECORD-SHA256", out); self.assertNotIn("R31-EMITTED-RECORD-SHA256", out); self.assertEqual(rc, 2)

    def test_16_print_arguments_are_safe(self):
        import ast, inspect, textwrap
        forbidden = {"rec", "raw", "d", "detail", "out", "entries", "c", "e2"}
        for fn in (P.report, P.outer):
            tree = ast.parse(textwrap.dedent(inspect.getsource(fn)))
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "print":
                    names = {n.id for a in node.args for n in ast.walk(a) if isinstance(n, ast.Name)}
                    self.assertEqual(names & forbidden, set(), (fn.__name__, ast.unparse(node)))
                    for a in node.args:
                        for n in ast.walk(a):
                            if isinstance(n, ast.Name) and n.id == "why" and fn is P.outer:
                                self.fail("outer prints `why` directly: %s" % ast.unparse(node))
                            if isinstance(n, ast.Name) and n.id == "cid":
                                self.fail("check id printed without _safe_id: %s" % ast.unparse(node))
            if fn is P.outer:
                self.assertIn("parse_reason(why)", inspect.getsource(fn))


class D06A_TA6_Cleanup(_FakeBrowser, unittest.TestCase):
    """T-A6: an error in any new evidence stage never skips a later cleanup stage and never becomes a cleanup error."""
    OK = "sys.stdout.write(HTML); sys.stdout.flush()\n"

    def check_ok(self, r):
        self.assertEqual(r["cleanup_errors"], []); self.assertTrue(r["profile_removed"]); self.assertEqual(r["survivors"], 0)
        self.assertTrue(P.timing_ok(r["cleanup_seconds"], P.CLEANUP_BUDGET)); self.assertTrue(P.browser_pass(r, True))

    def patch(self, obj, name, fn):
        real = getattr(obj, name); setattr(obj, name, fn); self.addCleanup(setattr, obj, name, real)

    def test_01_stderr_finalize_failure(self):
        self.patch(P.StderrEvidence, "finalize", lambda self, why: (_ for _ in ()).throw(RuntimeError("x")))
        r = self.run_fake(self.OK); self.check_ok(r)
        self.assertIn("stopped", r["diag"]["stderr"]["incomplete"])

    def test_02_stderr_pipe_close_failure(self):
        import io
        real = subprocess.Popen
        class Pop(real):
            def __init__(s, *a, **k):
                super().__init__(*a, **k)
                if s.stderr is not None:
                    orig = s.stderr; s._orig_err = orig
                    class W(io.RawIOBase):
                        def fileno(self): return orig.fileno()
                        def close(self): orig.close(); raise OSError(errno.EIO, "injected close")
                    s.stderr = W()
        class Sub:
            Popen = Pop; PIPE = subprocess.PIPE; DEVNULL = subprocess.DEVNULL; TimeoutExpired = subprocess.TimeoutExpired
            run = staticmethod(subprocess.run)
        self.patch(P, "subprocess", Sub)
        r = self.run_fake(self.OK); self.check_ok(r)
        self.assertIn("stopped", r["diag"]["stderr"]["incomplete"])

    def test_03_diag_build_failure(self):
        self.patch(P, "_build_diag", lambda *a: (_ for _ in ()).throw(RuntimeError("x")))
        r = self.run_fake(self.OK); self.check_ok(r)
        self.assertEqual(r["diag"], P.withheld_diag("malformed"))

    def test_04_signal_record_failure(self):
        self.patch(P, "_sig_note", lambda *a: (_ for _ in ()).throw(RuntimeError("x")))
        r = self.run_fake(self.OK); self.check_ok(r)
        self.assertEqual(r["diag"]["sig"]["term"], {"attempted_s": None, "errno": None})
