"""qa:sdk_offline - hosted qualification of QA runner r3 (PR #41): the real app loads the real Firebase SDK offline.

Runs as a reviewer suite (`python3 -I` under `firebase emulators:exec --only database,auth`) in the offline QA step.
It reuses the ADOPTED harness's phase 2 helpers (site build with the emulator config, static server, one browser
context per device) and launches the browser through $CHROME, i.e. the runner's `chrome-offline` launcher.

rev 2 (review 7722548693): every response is observed (not only finished requests) and the app's web-font request
must be seen failing; plain HTTP is probed directly on the loopback port (with a TLS positive control on the same
port), separately from the browser's view; browser reachability checks are named as browser observations (network
isolation itself is shown by the runner's namespace evidence, not here); the SPKI must re-encode canonically; any
unexpected error anywhere (setup, checks, browser close, server shutdown) fails the suite.
rev 4 (hosted run 49459942847: all 11 passed but no required name matched, because the detail was printed on the
PASS line): each PASS/FAIL line is now exactly the check's name, with the detail on a separate 'SDK info:' line.
rev 3 (review 7722715525): strict probe outcomes (EOF/reset/TLS alert only; timeout, overflow, partial or unknown
bytes fail), an exact read cap, one deadline across every probe step, bounded browser fetches with timeout told
apart from refusal, check 4 judged last over the whole session, and a failure total always above the pass count.

Checks (every one must PASS):
  1. the runner set CHROME / QA_SDK_PORT / QA_SDK_SPKI in their canonical forms;
  2. the real app reaches its sign-in screen with Firebase SDK 10.12.2 loaded (app, database, auth);
  3. each of the three SDK scripts got status 200 over HTTPS and its bytes match the npm-pinned sha256 (the same
     pins as .github/ci-tests/targets.json, verified in the owner's Cloud Shell);
  4. (judged last, over the whole session including the negatives) every response the device's browser context saw
     came from the local app server, the two emulators or those three SDK URLs, and the app's web-font stylesheet
     request was attempted and failed with no response;
  5. sign-up through the auth emulator reaches the home screen;
  6. the new profile is in the database emulator;
  negatives:
  7. an unpinned path on the SDK host gets 404 from the runner's server;
  8. direct loopback probe of QA_SDK_PORT (one 5 s deadline across connect, handshake, send and reads; reads capped):
     TLS (SNI www.gstatic.com) gets a complete 200 with the pinned bytes and an orderly close, while plain HTTP to the
     same port gets nothing but an orderly close or reset, optionally after well-formed TLS alert records; a timeout,
     overflow, partial or unknown bytes fail;
  9. browser observation: a plain http fetch to the SDK host fails (an AbortController timeout is not a refusal);
 10. browser observation: fetches to fonts.gstatic.com and example.com fail (same rule);
 11. no JavaScript errors on the device.
"""
import base64, hashlib, os, re, socket, ssl, sys, time

PINS = {  # firebase@10.12.2 compat members (npm tarball sha512 integrity pinned in targets.json)
    "https://www.gstatic.com/firebasejs/10.12.2/firebase-app-compat.js":
        "24a1fd90a9424647636669f59013201ba385eff82a58f88c76a7d400d4d71139",
    "https://www.gstatic.com/firebasejs/10.12.2/firebase-database-compat.js":
        "274e3b01a7b86dc52441f9d0980ba765b7df6e5eff6e2d05a5ae62980140eca8",
    "https://www.gstatic.com/firebasejs/10.12.2/firebase-auth-compat.js":
        "277f6ef70525168247921e7a51fe995ecc66f9c3cf56c97f0d2bc262f74b5906",
}
APP_PATH = "/firebasejs/10.12.2/firebase-app-compat.js"
FONT_CSS = "https://fonts.googleapis.com/css2?"
NS = "demo-qa-sdk"
G = "SDK"
NAMES = [
    "runner environment: CHROME, QA_SDK_PORT and QA_SDK_SPKI are set and canonical",
    "real app reaches sign-in with Firebase SDK 10.12.2 loaded offline",
    "all three SDK scripts served over HTTPS with status 200 and bytes matching the npm pins",
    "whole session: only the local app, emulators and pinned SDK URLs responded, web-font request failed",
    "sign-up through the auth emulator reaches the home screen",
    "the new profile is stored in the database emulator",
    "negative: an unpinned path on the SDK host gets 404",
    "negative: loopback probe, TLS gets the pinned bytes but plain HTTP gets no HTTP response",
    "negative (browser): plain http to the SDK host gives no response in the page",
    "negative (browser): fonts.gstatic.com and example.com give no response in the page",
    "no JavaScript errors on the device",
]
SPKI_RE = re.compile(r"\A[A-Za-z0-9+/]{43}=\Z")
PROBE_TIMEOUT = 5.0
PROBE_CAP = 1 << 20
FETCH_TIMEOUT_MS = 5000


def env_ok(env):
    port, spki, chrome = env.get("QA_SDK_PORT", ""), env.get("QA_SDK_SPKI", ""), env.get("CHROME", "")
    try: raw = base64.b64decode(spki, validate=True) if SPKI_RE.match(spki) else b""
    except ValueError: raw = b""
    canon = len(raw) == 32 and base64.b64encode(raw).decode("ascii") == spki
    good_port = re.fullmatch(r"[1-9][0-9]{3,4}", port) is not None and 1024 <= int(port) <= 65535
    return (good_port and canon and os.path.isabs(chrome) and os.path.basename(chrome) == "chrome-offline"), (port, os.path.basename(chrome))


class ProbeError(Exception):
    pass


def _left(deadline):
    """Seconds left before the probe's total deadline (connect, handshake, send and every read share it)."""
    left = deadline - time.monotonic()
    if left <= 0: raise ProbeError("timeout")
    return left


def _read_all(s, deadline):
    """-> (bytes, end) with end "eof" (orderly close), "reset" (connection reset), "timeout" or "overflow".
    Never reads more than PROBE_CAP + 1 bytes; a timeout is reported, never treated as an answer."""
    buf = b""
    while True:
        try: s.settimeout(_left(deadline))
        except ProbeError: return buf, "timeout"
        try: chunk = s.recv(min(65536, PROBE_CAP + 1 - len(buf)))
        except socket.timeout: return buf, "timeout"
        except ConnectionResetError: return buf, "reset"
        if not chunk: return buf, "eof"
        buf += chunk
        if len(buf) > PROBE_CAP: return buf[:PROBE_CAP + 1], "overflow"


TLS_ALERT = re.compile(rb"\A(?:\x15\x03[\x00-\x04]\x00\x02[\x01\x02][\x00-\xff])+\Z")


def plain_verdict(data, end):
    """The plain-HTTP probe passes only when the server sends nothing and closes or resets, or sends nothing but
    well-formed TLS alert records and then closes or resets. Timeouts, overflow, partial or unknown bytes all fail."""
    if end not in ("eof", "reset"): return False, end
    if data == b"": return True, end
    return (True, "alert+" + end) if TLS_ALERT.match(data) else (False, "unknown bytes")


def probe_plain(port):
    """Plain HTTP request straight to the loopback port. -> (bytes received, how the read ended)"""
    deadline = time.monotonic() + PROBE_TIMEOUT
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=_left(deadline)) as s:
            s.settimeout(_left(deadline))
            s.sendall(b"GET " + APP_PATH.encode() + b" HTTP/1.1\r\nHost: www.gstatic.com\r\nConnection: close\r\n\r\n")
            return _read_all(s, deadline)
    except (ProbeError, socket.timeout): return b"", "timeout"
    except (ConnectionResetError, BrokenPipeError): return b"", "reset"     # closed on us while sending: refused


def probe_tls(port):
    """The same request over TLS (SNI www.gstatic.com; the per-run certificate is not trusted here, so no verification:
    this is a positive control that the probe reaches the server, not an authentication test).
    -> (status, body sha256, how the read ended); anything but a complete response by orderly close is (0, "", why)."""
    deadline = time.monotonic() + PROBE_TIMEOUT
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=_left(deadline)) as raw:
            with ctx.wrap_socket(raw, server_hostname="www.gstatic.com", do_handshake_on_connect=False) as s:
                s.settimeout(_left(deadline)); s.do_handshake()
                s.settimeout(_left(deadline))
                s.sendall(b"GET " + APP_PATH.encode() + b" HTTP/1.1\r\nHost: www.gstatic.com\r\nConnection: close\r\n\r\n")
                data, end = _read_all(s, deadline)
    except (ProbeError, socket.timeout): return 0, "", "timeout"
    except (OSError, ssl.SSLError) as e: return 0, "", e.__class__.__name__
    if end != "eof": return 0, "", end
    head, _, body = data.partition(b"\r\n\r\n")
    m = re.match(rb"HTTP/1\.[01] (\d{3}) ", head)
    cl = re.search(rb"\r\ncontent-length: *(\d+)\r?$", head, re.I | re.M)
    if not (m and cl and int(cl.group(1)) == len(body)): return 0, "", "incomplete"
    return int(m.group(1)), hashlib.sha256(body).hexdigest(), end


def allowed_prefixes(P):
    """Origins whose responses are expected: the local app server and the two emulators (plus data: URLs)."""
    return (P.ORIG + "/", P.DBH + "/", P.AUTHH + "/", "data:")


def reached(pg, url):
    """A no-cors fetch from the page, aborted after FETCH_TIMEOUT ms. -> "response" (any response, even opaque, means
    a connection), "error" (refused or failed) or "timeout" (no answer in time: never counted as refused)."""
    return pg.evaluate("""async ([u, ms]) => { const c = new AbortController(); let late = false;
        const t = setTimeout(() => { late = true; c.abort() }, ms);
        try { await fetch(u, {mode: 'no-cors', cache: 'no-store', signal: c.signal}); return 'response' }
        catch (e) { return late ? 'timeout' : 'error' } finally { clearTimeout(t) } }""", [url, FETCH_TIMEOUT_MS])


def run(P, sync_playwright, env):
    def ok(group, name, cond, info=""):
        """The PASS/FAIL line is exactly the check's name (the runner matches required names exactly); the detail goes
        on its own 'SDK info' line, one line, so a runtime value can never change a name."""
        P.ok(group, name, cond, "")
        detail = re.sub(r"[\x00-\x1f\x7f]", " ", str(info))[:240]
        if detail: print("%s info: %s" % (group, detail), flush=True)
    good, info = env_ok(env)
    ok(G, NAMES[0], good, info)
    port = int(env["QA_SDK_PORT"]) if good else 0
    site = "/tmp/qa-sdk-site"; os.makedirs(site, exist_ok=True)
    P.build_site(os.path.join(site, "new"), P.wt_src, NS)
    P.set_rules(NS, "final")
    srv = P.serve(site)
    try:
        with sync_playwright() as p:
            br = p.chromium.launch(executable_path=env.get("CHROME", "/nonexistent"))
            try:
                D = P.Dev(br, "S")
                resps, failed = [], []
                D.ctx.on("response", lambda r: resps.append(r))          # every response, whatever its body
                D.ctx.on("requestfailed", lambda r: failed.append(r.url))
                D.open()
                signin = P.until(lambda: D.pg.locator("#authform").count(), 30)
                ver = D.pg.evaluate("() => window.firebase ? [firebase.SDK_VERSION, typeof firebase.database,"
                                    " typeof firebase.auth].join() : 'none'")
                ok(G, NAMES[1], bool(signin) and ver == "10.12.2,function,function", ver)
                got = {}
                for r in list(resps):
                    if r.url in PINS:
                        try: digest = hashlib.sha256(r.body()).hexdigest()
                        except Exception: digest = "no body"   # noqa: BLE001 - an unreadable body never matches a pin
                        got.setdefault(r.url, []).append((r.status, digest))
                good = all(got.get(u) == [(200, h)] for u, h in PINS.items())
                ok(G, NAMES[2], good, {u.rsplit("/", 1)[1]: [(s, d[:12]) for s, d in v] for u, v in got.items()})
                D.auth("sdk-qa@example.com", "Sid Kay")
                home = P.until(lambda: D.pg.locator(".home-online").count(), 15)
                ok(G, NAMES[4], bool(home), D.E("screen"))
                uid = D.E("user && user.uid")
                prof = P.until(lambda: (P.admin("GET", "users/%s" % uid, NS) or {}).get("name"), 10) if uid else None
                ok(G, NAMES[5], prof == "Sid Kay", prof)
                N = br.new_page()        # Chromium reports an empty 404 page as a navigation error, so read the response
                bad = "https://www.gstatic.com/firebasejs/10.12.2/firebase-firestore-compat.js"
                codes = []
                N.on("response", lambda r: codes.append(r.status) if r.url == bad else None)
                try: N.goto(bad, timeout=15000)
                except Exception: pass             # noqa: BLE001 - judged by the response seen below
                finally: N.close()
                ok(G, NAMES[6], codes == [404], codes)
                if port:
                    tls = probe_tls(port); data, end = probe_plain(port)
                    good, why = plain_verdict(data, end)
                    pin = PINS["https://www.gstatic.com" + APP_PATH]
                    ok(G, NAMES[7], tls == (200, pin, "eof") and good, (tls[0], tls[1][:12], tls[2], why, data[:16]))
                else:
                    ok(G, NAMES[7], False, "no valid port")
                plain_b = reached(D.pg, "http://www.gstatic.com" + APP_PATH)
                ok(G, NAMES[8], plain_b == "error", plain_b)
                others = {u: reached(D.pg, u) for u in ("https://fonts.gstatic.com/", "https://example.com/")}
                ok(G, NAMES[9], all(v == "error" for v in others.values()), others)
                ok(G, NAMES[10], not D.errs, D.errs[:3])
                # check 4 last, over every response the device saw in the whole session (negatives included)
                allowed = allowed_prefixes(P)
                stray = sorted({r.url for r in resps if not (r.url.startswith(allowed) or r.url in PINS)})
                font_failed = any(u.startswith(FONT_CSS) for u in failed)
                font_answered = any(r.url.startswith(FONT_CSS) for r in resps)
                ok(G, NAMES[3], not stray and font_failed and not font_answered,
                   (stray[:5], len(resps), font_failed, font_answered))
            finally:
                br.close()
    finally:
        srv.shutdown()


def finish(R, crashed):
    """-> exit code. PASS only if every name passed exactly once and nothing unexpected happened anywhere."""
    seen = [n for _, _, n, _ in R]
    for n in NAMES:
        if n not in seen: print("%s FAIL %s (not reached)" % (G, n), flush=True)
    passed = sum(1 for _, v, _, _ in R if v == "PASS")
    full = (not crashed and passed == len(NAMES) and len(R) == len(NAMES) and sorted(seen) == sorted(NAMES))
    den = len(NAMES) if full else max(len(NAMES), len(R), passed) + 1     # a failure never prints a/a
    print("TOTAL %d/%d PASS" % (passed, den), flush=True)
    return 0 if full else 1


def main():
    root = os.environ.get("QA_ROOT", "")
    crashed = False
    R = []
    try:
        if not os.path.isabs(root): raise RuntimeError("QA_ROOT not set")
        sys.path.insert(0, os.path.join(root, "tests", "phase2"))
        import phase2_client as P
        from playwright.sync_api import sync_playwright
        R = P.R
        run(P, sync_playwright, os.environ)
    except BaseException as e:                     # noqa: BLE001 - any error anywhere fails closed
        crashed = True
        msg = str(e).splitlines()[0][:160] if str(e) else ""
        print("%s FAIL unexpected error %s: %s" % (G, e.__class__.__name__, msg), flush=True)
    sys.exit(finish(R, crashed))


if __name__ == "__main__":
    main()
