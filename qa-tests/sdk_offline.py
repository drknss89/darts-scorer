"""qa:sdk_offline - hosted qualification of QA runner r3 (PR #41): the real app loads the real Firebase SDK offline.

Runs as a reviewer suite (`python3 -I` under `firebase emulators:exec --only database,auth`) in the offline QA step.
It reuses the ADOPTED harness's phase 2 helpers (site build with the emulator config, static server, one browser
context per device) and launches the browser through $CHROME, i.e. the runner's `chrome-offline` launcher.

rev 2 (review 7722548693): every response is observed (not only finished requests) and the app's web-font request
must be seen failing; plain HTTP is probed directly on the loopback port (with a TLS positive control on the same
port), separately from the browser's view; browser reachability checks are named as browser observations (network
isolation itself is shown by the runner's namespace evidence, not here); the SPKI must re-encode canonically; any
unexpected error anywhere (setup, checks, browser close, server shutdown) fails the suite.

Checks (every one must PASS):
  1. the runner set CHROME / QA_SDK_PORT / QA_SDK_SPKI in their canonical forms;
  2. the real app reaches its sign-in screen with Firebase SDK 10.12.2 loaded (app, database, auth);
  3. each of the three SDK scripts got status 200 over HTTPS and its bytes match the npm-pinned sha256 (the same
     pins as .github/ci-tests/targets.json, verified in the owner's Cloud Shell);
  4. every response the browser saw came from the local app server, the two emulators or those three SDK URLs, and
     the app's web-font stylesheet request was attempted and failed with no response;
  5. sign-up through the auth emulator reaches the home screen;
  6. the new profile is in the database emulator;
  negatives:
  7. an unpinned path on the SDK host gets 404 from the runner's server;
  8. direct loopback probe of QA_SDK_PORT: TLS (SNI www.gstatic.com) gets 200 with the pinned bytes, while plain
     HTTP to the same port gets no HTTP response and none of the SDK bytes;
  9. browser observation: plain http to the SDK host gets no response in the page;
 10. browser observation: fonts.gstatic.com and example.com give no response in the page;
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
    "only the local app, the emulators and the pinned SDK URLs responded, and the web-font request failed",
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


def env_ok(env):
    port, spki, chrome = env.get("QA_SDK_PORT", ""), env.get("QA_SDK_SPKI", ""), env.get("CHROME", "")
    try: raw = base64.b64decode(spki, validate=True) if SPKI_RE.match(spki) else b""
    except ValueError: raw = b""
    canon = len(raw) == 32 and base64.b64encode(raw).decode("ascii") == spki
    good_port = re.fullmatch(r"[1-9][0-9]{3,4}", port) is not None and 1024 <= int(port) <= 65535
    return (good_port and canon and os.path.isabs(chrome) and os.path.basename(chrome) == "chrome-offline"), (port, os.path.basename(chrome))


def _read_all(s, deadline):
    buf = b""
    while len(buf) < PROBE_CAP:
        left = deadline - time.monotonic()
        if left <= 0: break
        s.settimeout(left)
        try: chunk = s.recv(65536)
        except (socket.timeout, OSError): break
        if not chunk: break
        buf += chunk
    return buf


def probe_plain(port):
    """Plain HTTP request straight to the loopback port. -> bytes received (bounded by size and time)."""
    deadline = time.monotonic() + PROBE_TIMEOUT
    with socket.create_connection(("127.0.0.1", port), timeout=PROBE_TIMEOUT) as s:
        s.sendall(b"GET " + APP_PATH.encode() + b" HTTP/1.1\r\nHost: www.gstatic.com\r\nConnection: close\r\n\r\n")
        return _read_all(s, deadline)


def probe_tls(port):
    """The same request over TLS (SNI www.gstatic.com; the per-run certificate is not trusted here, so no verification:
    this is a positive control that the probe reaches the server, not an authentication test). -> (status, body sha256)"""
    deadline = time.monotonic() + PROBE_TIMEOUT
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
    with socket.create_connection(("127.0.0.1", port), timeout=PROBE_TIMEOUT) as raw:
        with ctx.wrap_socket(raw, server_hostname="www.gstatic.com") as s:
            s.sendall(b"GET " + APP_PATH.encode() + b" HTTP/1.1\r\nHost: www.gstatic.com\r\nConnection: close\r\n\r\n")
            data = _read_all(s, deadline)
    head, _, body = data.partition(b"\r\n\r\n")
    m = re.match(rb"HTTP/1\.[01] (\d{3}) ", head)
    return (int(m.group(1)) if m else 0), hashlib.sha256(body).hexdigest()


def plain_ok(data):
    """No HTTP response and none of the SDK's bytes in whatever came back (a TLS alert or nothing is fine)."""
    return not data.startswith(b"HTTP/") and b"firebase" not in data.lower()


def allowed_prefixes(P):
    """Origins whose responses are expected: the local app server and the two emulators (plus data: URLs)."""
    return (P.ORIG + "/", P.DBH + "/", P.AUTHH + "/", "data:")


def reached(pg, url):
    """True if a no-cors fetch from the page gets ANY response (an opaque response still means a connection)."""
    return pg.evaluate("async u => { try { await fetch(u, {mode: 'no-cors', cache: 'no-store'}); return true }"
                       " catch (e) { return false } }", url)


def run(P, sync_playwright, env):
    ok = P.ok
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
                allowed = allowed_prefixes(P)
                stray = sorted({r.url for r in resps if not (r.url.startswith(allowed) or r.url in PINS)})
                font_failed = any(u.startswith(FONT_CSS) for u in failed)
                font_answered = any(r.url.startswith(FONT_CSS) for r in resps)
                ok(G, NAMES[3], not stray and font_failed and not font_answered,
                   (stray[:5], len(resps), font_failed, font_answered))
                N = br.new_page()        # Chromium reports an empty 404 page as a navigation error, so read the response
                bad = "https://www.gstatic.com/firebasejs/10.12.2/firebase-firestore-compat.js"
                codes = []
                N.on("response", lambda r: codes.append(r.status) if r.url == bad else None)
                try: N.goto(bad, timeout=15000)
                except Exception: pass             # noqa: BLE001 - judged by the response seen below
                finally: N.close()
                ok(G, NAMES[6], codes == [404], codes)
                if port:
                    tls = probe_tls(port); plain = probe_plain(port)
                    pin = PINS["https://www.gstatic.com" + APP_PATH]
                    ok(G, NAMES[7], tls == (200, pin) and plain_ok(plain), (tls[0], tls[1][:12], plain[:16]))
                else:
                    ok(G, NAMES[7], False, "no valid port")
                plain_b = reached(D.pg, "http://www.gstatic.com" + APP_PATH)
                ok(G, NAMES[8], plain_b is False, plain_b)
                others = {u: reached(D.pg, u) for u in ("https://fonts.gstatic.com/", "https://example.com/")}
                ok(G, NAMES[9], not any(others.values()), others)
                ok(G, NAMES[10], not D.errs, D.errs[:3])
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
    print("TOTAL %d/%d PASS" % (passed, len(NAMES) if full else len(NAMES) + 1), flush=True)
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
