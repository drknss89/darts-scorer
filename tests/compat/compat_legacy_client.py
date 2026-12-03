#!/usr/bin/env python3
"""S13: the CURRENT production client (index.html + camera.html at BASE) must keep working
under the transitional rules, and must be cleanly refused by the final rules.

Runs against the Firebase emulators only (database :9000, auth :9099, project demo-darts):
  cd tests && npx firebase emulators:exec --config firebase.json --project demo-darts \
      --only database,auth "python3 compat/compat_legacy_client.py"

The client files are taken from git (BASE) and changed only to point at the emulators
(config + auth.useEmulator) and to expose a test hook; email is disabled.
"""
import json, os, re, subprocess, sys, threading, time, functools, http.server, urllib.request
from playwright.sync_api import sync_playwright

BASE = os.environ.get("COMPAT_BASE", "0d1af8fba742a8570eb70720f9afa1561f9f68aa")
ROOT = subprocess.check_output(["git", "rev-parse", "--show-toplevel"], text=True).strip()
OUT = os.path.join(ROOT, "tests", "compat", "out"); os.makedirs(OUT, exist_ok=True)
DBH, AUTHH, NS = "http://127.0.0.1:9000", "http://127.0.0.1:9099", "demo-darts-compat"
PORT = 8766; ORIG = f"http://127.0.0.1:{PORT}"
CFG = ('const FIREBASE_CONFIG = { apiKey: "demo-key", authDomain: "demo-darts.firebaseapp.com", '
       f'databaseURL: "{DBH}/?ns={NS}", projectId: "demo-darts", appId: "demo" }};')

R = []
def ok(name, cond, info=""):
    R.append(("PASS" if cond else "FAIL", name, str(info)[:200])); print("PASS" if cond else "FAIL", name, str(info)[:200], flush=True)

def git_show(path): return subprocess.check_output(["git", "-C", ROOT, "show", f"{BASE}:{path}"])

def prepare():
    site = os.path.join(OUT, "site"); os.makedirs(site, exist_ok=True)
    for f in ["animation-engine.js", "halveit-anim.js", "killer-skull.webp", "icon-192.png", "icon-512.png", "manifest.webmanifest"]:
        open(os.path.join(site, f), "wb").write(git_show(f))
    for f in ["index.html", "camera.html"]:
        s = git_show(f).decode()
        s, n = re.subn(r"const FIREBASE_CONFIG = \{.*?\n\};", CFG, s, count=1, flags=re.S); assert n == 1, f
        s, n = re.subn(r"firebase\.initializeApp\(FIREBASE_CONFIG\);", 'firebase.initializeApp(FIREBASE_CONFIG); firebase.auth().useEmulator("%s");' % AUTHH, s); assert n >= 1, f
        if f == "index.html":
            s = re.sub(r"const EMAILJS = \{[^\n]*", "const EMAILJS = null;", s, count=1)
            s = re.sub(r"const MAILER = \{[^\n]*", "const MAILER = null;", s, count=1)
            i = s.rfind("})();\n</script>"); s = s[:i] + "window.T=(c)=>eval(c);\n" + s[i:]
            s = s.replace('navigator.serviceWorker.register("sw.js")', 'Promise.resolve()')
        open(os.path.join(site, f), "w").write(s)
    return site

def set_rules(name):
    rules = open(os.path.join(ROOT, "rules", f"database.rules.{name}.json"), "rb").read()
    req = urllib.request.Request(f"{DBH}/.settings/rules.json?ns={NS}", data=rules, method="PUT", headers={"Authorization": "Bearer owner"})
    with urllib.request.urlopen(req) as r: assert r.status == 200
    req = urllib.request.Request(f"{DBH}/.json?ns={NS}", data=b"null", method="PUT", headers={"Authorization": "Bearer owner"})
    urllib.request.urlopen(req).read()

def db_admin(path):
    with urllib.request.urlopen(urllib.request.Request(f"{DBH}/{path}.json?ns={NS}", headers={"Authorization": "Bearer owner"})) as r:
        return json.loads(r.read())

def serve(site):
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=site)
    class Q(h.func):
        def log_message(self, *a): pass
    s = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), functools.partial(Q, directory=site))
    threading.Thread(target=s.serve_forever, daemon=True).start(); return s

def run_flow(br, tag):
    """Full 3-device online flow with the old client. Returns True if hosting worked."""
    def mk(name):
        ctx = br.new_context(viewport={"width": 412, "height": 915}, service_workers="block"); pg = ctx.new_page()
        pg.errs = []; pg.on("pageerror", lambda e: pg.errs.append(str(e))); pg.ctx = ctx
        pg.goto(ORIG + "/index.html"); pg.wait_for_selector("#authform", timeout=30000)
        pg.click("[data-tab=signup]"); pg.fill("#au-name", name); pg.fill("#au-email", f"{name.lower().replace(' ','')}-{tag}@example.com"); pg.fill("#au-pass", "test-pass-123")
        pg.click("#authform button[type=submit]"); pg.wait_for_selector(".home-online", timeout=30000)
        pg.add_style_tag(content=".toast{opacity:0!important} .firebase-emulator-warning{display:none!important}")
        pg.E = lambda c: pg.evaluate("c=>T(c)", c)
        return pg
    H, G, W = mk("Host " + tag), mk("Guest " + tag), mk("Watch " + tag)
    H.click(".home-online"); H.wait_for_timeout(200); H.click('[data-act="onlineHostSetup"]'); H.wait_for_timeout(200)
    H.E(f"settings.game='501'; settings.legs=1; settings.sets=1; settings.players=['Host {tag}','Guest {tag}']; settings.bot=0; settings.teams='0'; settings.firstThrow='0'; setupStep=3; render()")
    H.click('[data-act="host"]'); H.wait_for_timeout(1500)
    code = H.E("online && online.code")
    hosted = bool(code) and bool((db_admin(f"games/{code}") or {}).get("state"))
    if not hosted:
        return False, (H, G, W), H.evaluate("()=>[...document.querySelectorAll('.toast')].map(t=>t.textContent).join(' / ')")
    if H.locator('.ov [data-act="closeDlg"]').count(): H.click('.ov [data-act="closeDlg"]')
    G.click(".home-online"); G.fill("#joincode", code.lower()); G.click('[data-act="join"]'); G.wait_for_timeout(1500)
    ok(f"[{tag}] join dialog via code", G.E("dialog") == "join")
    G.click('[data-claim="1"]'); G.wait_for_timeout(100)
    try: G.select_option('[data-jl="1"]', label=f"Me (Guest {tag})")
    except Exception: pass
    G.click('[data-act="confirmJoin"]'); G.wait_for_timeout(1500)
    ok(f"[{tag}] guest joins + claims player 2", G.E("screen") == "game" and G.E("myClaims().join()") == "1")
    W.click(".home-online"); W.fill("#joincode", code); W.click('[data-act="join"]'); W.wait_for_timeout(1500); W.click('[data-act="confirmJoin"]'); W.wait_for_timeout(1500)
    ok(f"[{tag}] spectator joins", W.E("screen") == "game" and W.E("myClaims().length") == 0)
    H.click('[data-score="100"]'); H.wait_for_timeout(1500)
    ok(f"[{tag}] host 100 syncs to guest + spectator", G.E("match.leg.p[0].score") == 401 and W.E("match.leg.p[0].score") == 401)
    G.click('[data-score="140"]'); G.wait_for_timeout(1500)
    ok(f"[{tag}] guest 140 syncs", H.E("match.leg.p[1].score") == 361)
    G.click('.ib[data-act="undo"]'); G.wait_for_timeout(1500)
    ok(f"[{tag}] guest undo syncs", H.E("match.leg.p[1].score") == 501)
    G.click('[data-score="140"]'); G.wait_for_timeout(1500)
    for ch in "301": H.click(f'.dock .pad .k[data-digit="{ch}"]')
    H.click("[data-remainder]"); H.wait_for_timeout(1500)
    ok(f"[{tag}] Tap-to-Set syncs", G.E("match.leg.p[0].score") == 301)
    G.reload(); G.wait_for_selector(".home-online", timeout=30000); G.add_style_tag(content=".toast{opacity:0!important} .firebase-emulator-warning{display:none!important}")
    G.click(".home-online"); G.wait_for_timeout(300); G.click('[data-act="rejoin"]'); G.wait_for_timeout(1500)
    ok(f"[{tag}] guest reconnect restores claim", G.E("screen") == "game" and G.E("myClaims().join()") == "1")
    G.click('[data-score="60"]'); G.wait_for_timeout(1500)
    H.E("match.leg.p[0].score=40; pushState(); render()"); H.wait_for_timeout(1000)
    H.click('[data-act="reverseZero"]'); H.click("[data-remainder]"); H.wait_for_timeout(500)
    H.click('.ov [data-fin="2"]'); H.wait_for_timeout(800)
    if H.E("!!ddAsk"): H.click(".ov button"); H.wait_for_timeout(800)
    H.wait_for_timeout(1000)
    ok(f"[{tag}] match end syncs", G.E("!!(match.over&&match.over.type==='match')"))
    H.E("endSession()"); H.wait_for_timeout(3000)
    ok(f"[{tag}] end session reaches guest", G.E("dialog") == "summary")
    hu = H.evaluate("()=>T('user.uid')"); gu = G.evaluate("()=>T('user.uid')")
    ok(f"[{tag}] history saved for host + guest", bool(db_admin(f"users/{hu}/history")) and bool(db_admin(f"users/{gu}/history")))
    # camera (old path games/{code}/cam)
    H.E("dialog=null; online=null; match=null; Object.assign(settings,{game:'501',players:['A','B'],teams:'0',bot:0,firstThrow:'0',legs:1,sets:1}); startMatch(); screen='game'; render()")
    H.evaluate("()=>T('camLink()')"); H.wait_for_timeout(1500); cc = H.E("cam && cam.code")
    cp = H.ctx.new_page(); cp.goto(ORIG + "/camera.html"); cp.wait_for_function("typeof user!=='undefined' && user && fb", timeout=30000)
    cp.evaluate(f"linkTo('{cc}')"); cp.wait_for_timeout(1500)
    cp.evaluate("sendDone({seq:1,turn:1,darts:[{n:20,m:3},{n:20,m:3},{n:20,m:3}]})"); H.wait_for_timeout(2000)
    ok(f"[{tag}] old camera link scores T20x3", H.E("match.leg.p[0].score") == 321)
    ok(f"[{tag}] no JS errors", not (H.errs or G.errs or W.errs), H.errs + G.errs + W.errs)
    return True, (H, G, W), ""

def main():
    site = prepare(); srv = serve(site)
    with sync_playwright() as p:
        br = p.chromium.launch(executable_path=os.environ.get("CHROME", "/usr/bin/google-chrome"))
        set_rules("transitional")
        try:
            hosted, _, _ = run_flow(br, "t")
        except Exception:
            for i, pg in enumerate([pp for c in br.contexts for pp in c.pages]):
                try: pg.screenshot(path=os.path.join(OUT, f"fail_{i}.png")); print("shot", i, pg.evaluate("()=>document.querySelector('.ov')?document.querySelector('.ov').innerText.slice(0,120):'no overlay'"))
                except Exception as e: print("shot err", e)
            raise
        ok("S13 transitional: old client can host", hosted)
        set_rules("final")
        hosted, (H, _, _), toast = run_flow(br, "f")
        ok("S13b final: old client is refused (cannot create a legacy game)", not hosted, toast)
        br.close()
    srv.shutdown()
    json.dump(R, open(os.path.join(OUT, "compat_results.json"), "w"), indent=1)
    fails = [r for r in R if r[0] != "PASS"]
    print(f"TOTAL {len(R)-len(fails)}/{len(R)} PASS"); sys.exit(1 if fails else 0)

if __name__ == "__main__":
    main()
