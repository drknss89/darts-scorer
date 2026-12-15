"""qa:sdk_offline - hosted qualification of QA runner r3 (PR #41): the real app loads the real Firebase SDK offline.

Runs as a reviewer suite (`python3 -I` under `firebase emulators:exec --only database,auth`) in the offline QA step.
It reuses the ADOPTED harness's phase 2 helpers (site build with the emulator config, static server, one browser
context per device) and launches the browser through $CHROME, i.e. the runner's `chrome-offline` launcher.

Checks (every one must PASS):
  1. the runner set CHROME / QA_SDK_PORT / QA_SDK_SPKI in their canonical forms;
  2. the real app reaches its sign-in screen with Firebase SDK 10.12.2 loaded (app, database, auth);
  3. each of the three SDK scripts came from www.gstatic.com over HTTPS with status 200, and its bytes match the
     npm-pinned sha256 (the same pins as .github/ci-tests/targets.json, verified in the owner's Cloud Shell);
  4. nothing answered the page except the local app server, the two emulators and those three SDK URLs (the app's
     other external requests, e.g. its web fonts, must fail);
  5. sign-up through the auth emulator reaches the home screen;
  6. the new profile is in the database emulator;
  negatives (inside the same offline sandbox):
  7. an unpinned path on the SDK host gets 404 from the runner's server;
  8. plain HTTP to the SDK host is refused (the server speaks TLS only);
  9. other hosts (fonts.gstatic.com, example.com) cannot be reached;
 10. no JavaScript errors on the device.
Reads nothing from the candidate except through the harness helpers; writes only the harness's own output folder.
"""
import base64, hashlib, os, re, sys, time

PINS = {  # firebase@10.12.2 compat members (npm tarball sha512 integrity pinned in targets.json)
    "https://www.gstatic.com/firebasejs/10.12.2/firebase-app-compat.js":
        "24a1fd90a9424647636669f59013201ba385eff82a58f88c76a7d400d4d71139",
    "https://www.gstatic.com/firebasejs/10.12.2/firebase-database-compat.js":
        "274e3b01a7b86dc52441f9d0980ba765b7df6e5eff6e2d05a5ae62980140eca8",
    "https://www.gstatic.com/firebasejs/10.12.2/firebase-auth-compat.js":
        "277f6ef70525168247921e7a51fe995ecc66f9c3cf56c97f0d2bc262f74b5906",
}
NS = "demo-qa-sdk"
G = "SDK"
NAMES = [
    "runner environment: CHROME, QA_SDK_PORT and QA_SDK_SPKI are set and canonical",
    "real app reaches sign-in with Firebase SDK 10.12.2 loaded offline",
    "all three SDK scripts served over HTTPS with status 200 and bytes matching the npm pins",
    "only the local app, the emulators and the three pinned SDK URLs answered any request",
    "sign-up through the auth emulator reaches the home screen",
    "the new profile is stored in the database emulator",
    "negative: an unpinned path on the SDK host gets 404",
    "negative: plain HTTP to the SDK host is refused",
    "negative: other hosts are unreachable (fonts.gstatic.com, example.com)",
    "no JavaScript errors on the device",
]
SPKI_RE = re.compile(r"\A[A-Za-z0-9+/]{43}=\Z")


def fail_all(why):
    for n in NAMES: print("%s FAIL %s %s" % (G, n, why[:200]), flush=True)
    print("TOTAL 0/%d PASS" % len(NAMES), flush=True)
    sys.exit(1)


def env_ok():
    port, spki, chrome = os.environ.get("QA_SDK_PORT", ""), os.environ.get("QA_SDK_SPKI", ""), os.environ.get("CHROME", "")
    try: raw = base64.b64decode(spki, validate=True) if SPKI_RE.match(spki) else b""
    except ValueError: raw = b""
    return (re.fullmatch(r"[1-9][0-9]{3,4}", port) is not None and 1024 <= int(port) <= 65535 and len(raw) == 32
            and os.path.isabs(chrome) and os.path.basename(chrome) == "chrome-offline"), (port, os.path.basename(chrome))


def reached(pg, url):
    """True if a no-cors fetch from the page gets ANY response (an opaque response still means a connection)."""
    return pg.evaluate("async u => { try { await fetch(u, {mode: 'no-cors', cache: 'no-store'}); return true }"
                       " catch (e) { return false } }", url)


def main():
    root = os.environ.get("QA_ROOT", "")
    if not os.path.isabs(root): fail_all("QA_ROOT not set")
    sys.path.insert(0, os.path.join(root, "tests", "phase2"))
    try:
        import phase2_client as P
        from playwright.sync_api import sync_playwright
    except Exception as e:                         # noqa: BLE001 - reported as a failure, never a pass
        fail_all("harness import: %s" % e.__class__.__name__)
    ok = P.ok
    good, info = env_ok()
    ok(G, NAMES[0], good, info)
    site = "/tmp/qa-sdk-site"; os.makedirs(site, exist_ok=True)
    P.build_site(os.path.join(site, "new"), P.wt_src, NS)
    P.set_rules(NS, "final")
    srv = P.serve(site)
    try:
        with sync_playwright() as p:
            br = p.chromium.launch(executable_path=os.environ.get("CHROME", "/nonexistent"))
            try:
                D = P.Dev(br, "S")
                reqs, done = [], []
                D.pg.on("request", lambda r: reqs.append(r.url))
                D.pg.on("requestfinished", lambda r: done.append(r))
                D.open()
                signin = P.until(lambda: D.pg.locator("#authform").count(), 30)
                ver = D.pg.evaluate("() => window.firebase ? [firebase.SDK_VERSION, typeof firebase.database,"
                                    " typeof firebase.auth].join() : 'none'")
                ok(G, NAMES[1], bool(signin) and ver == "10.12.2,function,function", ver)
                got = {}
                for r in list(done):
                    if r.url in PINS:
                        resp = r.response()
                        got[r.url] = (resp.status if resp else 0, hashlib.sha256(resp.body()).hexdigest() if resp else "")
                good = all(got.get(u) == (200, h) for u, h in PINS.items())
                ok(G, NAMES[2], good, {u.rsplit("/", 1)[1]: (s, d[:12]) for u, (s, d) in got.items()})
                D.auth("sdk-qa@example.com", "Sid Kay")
                home = P.until(lambda: D.pg.locator(".home-online").count(), 15)
                ok(G, NAMES[4], bool(home), D.E("screen"))
                uid = D.E("user && user.uid")
                prof = P.until(lambda: (P.admin("GET", "users/%s" % uid, NS) or {}).get("name"), 10) if uid else None
                ok(G, NAMES[5], prof == "Sid Kay", prof)
                allowed = (P.ORIG + "/", P.DBH + "/", P.AUTHH + "/", "data:")
                stray = sorted({r.url for r in done if not (r.url.startswith(allowed) or r.url in PINS)})
                ok(G, NAMES[3], not stray, (stray[:5], len(reqs), len(done)))
                N = br.new_page()        # Chromium reports an empty 404 page as a navigation error, so read the response
                bad = "https://www.gstatic.com/firebasejs/10.12.2/firebase-firestore-compat.js"
                codes = []
                N.on("response", lambda r: codes.append(r.status) if r.url == bad else None)
                try: N.goto(bad, timeout=15000)
                except Exception: pass             # noqa: BLE001 - judged by the response seen below
                finally: N.close()
                ok(G, NAMES[6], codes == [404], codes)
                plain = reached(D.pg, "http://www.gstatic.com/firebasejs/10.12.2/firebase-app-compat.js")
                ok(G, NAMES[7], plain is False, plain)
                others = {u: reached(D.pg, u) for u in ("https://fonts.gstatic.com/", "https://example.com/")}
                ok(G, NAMES[8], not any(others.values()), others)
                ok(G, NAMES[9], not D.errs, D.errs[:3])
            finally:
                br.close()
    except Exception as e:                         # noqa: BLE001 - any crash is a failure, with the names not run
        print("%s FAIL unexpected error %s: %s" % (G, e.__class__.__name__, str(e).splitlines()[0][:160] if str(e) else ""), flush=True)
    finally:
        srv.shutdown()
    passed = sum(1 for g, v, n, _ in P.R if v == "PASS")
    seen = {n for _, _, n, _ in P.R}
    for n in NAMES:
        if n not in seen: print("%s FAIL %s (not reached)" % (G, n), flush=True)
    full = passed == len(NAMES) and len(P.R) == len(NAMES)
    print("TOTAL %d/%d PASS" % (passed, len(NAMES)), flush=True)
    sys.exit(0 if full else 1)


if __name__ == "__main__":
    main()
