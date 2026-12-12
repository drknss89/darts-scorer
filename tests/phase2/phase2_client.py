#!/usr/bin/env python3
"""Security Hardening V1, Phase 2: client data-layer acceptance test (emulators only).

  cd tests && npx firebase emulators:exec --config firebase.json --project demo-darts \
      --only database,auth "python3 phase2/phase2_client.py"

Serves the working-tree client (/new/) and the BASE production client (/old/) from ONE origin,
so the preservation check uses the same browser storage a real upgrade would.
Runs part A under the FINAL rules and part B under the TRANSITIONAL rules.
"""
import json, os, re, subprocess, sys, threading, time, functools, http.server, urllib.request, hashlib
from playwright.sync_api import sync_playwright

BASE = os.environ.get("COMPAT_BASE", "0d1af8fba742a8570eb70720f9afa1561f9f68aa")
ROOT = subprocess.check_output(["git", "rev-parse", "--show-toplevel"], text=True).strip()
OUT = os.path.join(ROOT, "tests", "phase2", "out"); os.makedirs(OUT, exist_ok=True)
DBH, AUTHH = "http://127.0.0.1:9000", "http://127.0.0.1:9099"
PORT = 8767; ORIG = f"http://127.0.0.1:{PORT}"
AXE = os.environ.get("AXE_JS", "/tmp/fbt/node_modules/axe-core/axe.min.js")
R = []
def ok(group, name, cond, info=""):
    R.append((group, "PASS" if cond else "FAIL", name, str(info)[:240])); print(group, "PASS" if cond else "FAIL", name, str(info)[:240], flush=True)

def cfg(ns): return ('const FIREBASE_CONFIG = { apiKey: "demo-key", authDomain: "demo-darts.firebaseapp.com", '
                     f'databaseURL: "{DBH}/?ns={ns}", projectId: "demo-darts", appId: "demo" }};')

def build_site(root, src, ns):
    os.makedirs(root, exist_ok=True)
    for f in ["animation-engine.js", "halveit-anim.js", "killer-skull.webp", "icon-192.png", "icon-512.png", "manifest.webmanifest"]:
        open(os.path.join(root, f), "wb").write(src(f))
    for f in ["index.html", "camera.html"]:
        s = src(f).decode()
        s, n = re.subn(r"const FIREBASE_CONFIG = \{.*?\n\};", cfg(ns), s, count=1, flags=re.S); assert n == 1
        s, n = re.subn(r"firebase\.initializeApp\(FIREBASE_CONFIG\);", f'firebase.initializeApp(FIREBASE_CONFIG); firebase.auth().useEmulator("{AUTHH}");', s); assert n >= 1
        if f == "index.html":
            s = re.sub(r"const EMAILJS = \{[^\n]*", "const EMAILJS = null;", s, count=1)
            s = re.sub(r"const MAILER = \{[^\n]*", "const MAILER = null;", s, count=1)
            i = s.rfind("})();\n</script>"); s = s[:i] + "window.T=(c)=>eval(c);\n" + s[i:]
            s = s.replace('navigator.serviceWorker.register("sw.js")', 'Promise.resolve()')
        open(os.path.join(root, f), "w").write(s)

def git_src(path): return subprocess.check_output(["git", "-C", ROOT, "show", f"{BASE}:{path}"])
def wt_src(path): return open(os.path.join(ROOT, path), "rb").read()

def admin(method, path, ns, body=None):
    req = urllib.request.Request(f"{DBH}/{path}.json?ns={ns}", method=method, headers={"Authorization": "Bearer owner"},
                                 data=None if body is None else (body if isinstance(body, bytes) else json.dumps(body).encode()))
    with urllib.request.urlopen(req) as r: t = r.read(); return json.loads(t) if t else None
def set_rules(ns, name):
    admin("PUT", ".settings/rules", ns, open(os.path.join(ROOT, "rules", f"database.rules.{name}.json"), "rb").read())
    admin("PUT", "", ns, None if False else b"null")

def serve(site):
    class Q(http.server.SimpleHTTPRequestHandler):
        def __init__(s, *a, **k): super().__init__(*a, directory=site, **k)
        def log_message(s, *a): pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), Q)
    threading.Thread(target=srv.serve_forever, daemon=True).start(); return srv

HIDE = ".toast{opacity:0!important} .firebase-emulator-warning{display:none!important}"
def until(fn, t=12.0, step=0.25):
    end = time.time() + t
    while time.time() < end:
        try:
            v = fn()
            if v: return v
        except Exception: pass
        time.sleep(step)
    return None

class Dev:
    """one phone/tablet: its own browser context (own localStorage / device id / login)"""
    def __init__(self, br, label, path="new", perms=False):
        self.ctx = br.new_context(viewport={"width": 412, "height": 915}, service_workers="block")
        if perms: self.ctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=ORIG)
        self.pg = self.ctx.new_page(); self.label = label; self.path = path; self.logs = []; self.errs = []
        self.pg.on("console", lambda m: self.logs.append(m.text)); self.pg.on("pageerror", lambda e: self.errs.append(str(e) + " @ " + (getattr(e, "stack", "") or "")[:300]))
    def open(self, url=None):
        self.pg.goto(url or f"{ORIG}/{self.path}/index.html"); return self
    def auth(self, email, name=None, pw="test-pass-123"):
        p = self.pg; p.wait_for_selector("#authform", timeout=30000)
        if name: p.click("[data-tab=signup]"); p.fill("#au-name", name)
        p.fill("#au-email", email); p.fill("#au-pass", pw); p.click("#authform button[type=submit]")
        until(lambda: p.locator(".home-online").count() or p.locator(".ov").count() or (p.evaluate("()=>typeof T==='function' && T('screen')") == "game"), 30)
        p.add_style_tag(content=HIDE); return self
    def E(self, js): return self.pg.evaluate("c=>T(c)", js)
    def toasts(self): return self.pg.evaluate("()=>[...document.querySelectorAll('.toast')].map(t=>t.textContent).join(' / ')")
    def click(self, sel): self.pg.click(sel); time.sleep(0.15)
    def axe(self, what, scope=".ov .sheet, .reqbar, #authform"):
        self.pg.add_script_tag(path=AXE)
        res = self.pg.evaluate("async(sc)=>{const inc=sc.split(',').map(x=>x.trim()).filter(x=>document.querySelector(x)).map(x=>[x]); const r=await axe.run({include:inc},{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa']}});return r.violations.filter(v=>['serious','critical'].includes(v.impact)).map(v=>v.id+':'+v.nodes.length+' '+v.nodes.map(n=>n.target.join(' ')+' | '+(n.any[0]&&n.any[0].message||'').slice(0,90)).join(' || '))}", scope)
        ok("A11Y", f"axe (WCAG 2.1 A/AA) no serious/critical: {what}", not res, res)
        self.pg.screenshot(path=os.path.join(OUT, "ui_" + re.sub(r"[^a-z0-9]+", "_", what.lower()).strip("_") + ".png"))
        return res

def part_a(br, ns):
    set_rules(ns, "final")
    G = "A"
    A = Dev(br, "A", perms=True).open().auth("a@example.com", "Ann Host")
    B = Dev(br, "B").open().auth("b@example.com", "Bob Typed")
    # --- host a v2 game (3 players) ---
    A.click(".home-online"); A.click('[data-act="onlineHostSetup"]')
    A.E("settings.game='501'; settings.legs=1; settings.sets=1; settings.players=['Ann Host','Bob Typed','Eve Link']; settings.bot=0; settings.teams='0'; settings.firstThrow='0'; setupStep=3; render()")
    A.click('[data-act="host"]'); code = until(lambda: A.E("online && !online.creating && online.code"), 15)
    until(lambda: admin("GET", f"games/{code}/presence/host", ns), 8)     # written once the connection reports ready
    g = admin("GET", f"games/{code}", ns) or {}
    auid = A.E("user.uid")
    c0 = admin("GET", f"games/{code}/claims/0", ns) or {}
    adev = A.pg.evaluate("()=>localStorage.getItem('dartsScorer.device')")
    ok(G, "host creates a v2 game: meta/lobby/secret/members/claims/state/session/presence",
       g.get("meta", {}).get("owner") == auid and g.get("meta", {}).get("v") == 2 and set(g.get("secret", {})) == {"playerKey", "spectatorKey"}
       and g.get("members", {}).get(auid, {}).get("role") == "player" and c0.get("uid") == auid and c0.get("dev") == adev
       and g.get("state", {}).get("rev") == 1 and "hist" not in g.get("state", {}) and g.get("session", {}).get("host") == auid
       and (g.get("presence", {}).get("host") or {}).get("dev") == adev, sorted(g.keys()))
    keys = g.get("secret", {})
    ok(G, "invitation keys are 24 characters from the code alphabet and differ",
       all(re.fullmatch(r"[ABCDEFGHJKMNPQRSTUVWXYZ2-9]{24}", keys.get(k, "")) for k in ("playerKey", "spectatorKey")) and keys["playerKey"] != keys["spectatorKey"])
    nm = admin("GET", f"games/{code}/lobby/names", ns); op = admin("GET", f"games/{code}/lobby/open", ns)
    norm = lambda v: list(v.values()) if isinstance(v, dict) else list(v or [])
    ok(G, "lobby shows player names and open seats; seat 1 taken by the host", norm(nm) == ["Ann Host", "Bob Typed", "Eve Link"] and norm(op) == [False, True, True], (nm, op))
    A.axe("owner share dialog")
    A.click('.ov [data-act="closeDlg"]')
    # --- typed code: request -> allow -> claim ---
    B.click(".home-online"); B.pg.fill("#joincode", code.lower()); B.click('[data-act="join"]')
    until(lambda: B.E("dialog") == "join", 8)
    ok(G, "typed code (lower-case) opens 'Ask to join' (not a member yet), visible", B.E("dialog==='join' && joinState.mode==='request'") and B.pg.locator('.ov [data-jrole="spectator"]').is_visible())
    B.axe("ask-to-join dialog")
    B.click('[data-act="confirmJoin"]')
    ok(G, "joiner sees 'Waiting for the host'", until(lambda: B.pg.locator('.ov [data-act="cancelJoin"]').is_visible(), 8))
    B.axe("waiting-for-host dialog")
    ok(G, "host sees the request bar", until(lambda: A.pg.locator(".reqbar").count(), 8))
    A.axe("host game screen with join request bar")
    A.click('.reqbar [data-req="allow"]')
    ok(G, "after Allow the joiner sees the seat dialog", until(lambda: B.pg.locator('.ov [data-claim="1"]').is_visible(), 10))
    B.click('[data-claim="1"]'); B.click('[data-act="confirmJoin"]')
    buid = B.E("user.uid")
    ok(G, "joiner plays seat 2 (claim {uid, dev} in the database)", until(lambda: (admin("GET", f"games/{code}/claims/1", ns) or {}).get("uid") == buid, 8))
    # --- deny and block ---
    C = Dev(br, "C").open().auth("c@example.com", "Cat Denied")
    C.click(".home-online"); C.pg.fill("#joincode", code); C.click('[data-act="join"]'); until(lambda: C.E("dialog") == "join", 8)
    C.click('[data-act="confirmJoin"]'); until(lambda: A.pg.locator(".reqbar").count(), 8); A.click('.reqbar [data-req="deny"]')
    ok(G, "Deny: joiner told, not a member", until(lambda: "didn't let you in" in C.toasts(), 8) and not (admin("GET", f"games/{code}/members", ns) or {}).get(C.E("user.uid")), C.toasts())
    D = Dev(br, "D").open().auth("d@example.com", "Dan Blocked")
    D.click(".home-online"); D.pg.fill("#joincode", code); D.click('[data-act="join"]'); until(lambda: D.E("dialog") == "join", 8)
    D.click('[data-act="confirmJoin"]'); until(lambda: A.pg.locator(".reqbar").count(), 8)
    A.click('[data-act="share"]'); until(lambda: A.pg.locator('.ov [data-req="block"]').count(), 8); A.click('.ov [data-req="block"]'); A.click('.ov [data-act="closeDlg"]')
    until(lambda: "blocked" in D.toasts(), 8)
    D.E("dialog=null; render()"); D.pg.fill("#joincode", code); D.click('[data-act="join"]'); until(lambda: D.E("dialog") == "join", 8); D.click('[data-act="confirmJoin"]')
    ok(G, "Block: a blocked account can't ask again", until(lambda: "can't ask to join" in D.toasts(), 8), D.toasts())
    # --- player and spectator invitation links ---
    A.click('[data-act="share"]'); until(lambda: A.E("!!inviteKeys"), 8)
    A.click('[data-act="copyInvite"]'); plink = A.pg.evaluate("()=>navigator.clipboard.readText()").split(": ", 1)[1]
    A.click('[data-act="copyWatch"]'); slink = A.pg.evaluate("()=>navigator.clipboard.readText()").split(": ", 1)[1]
    A.click('.ov [data-act="closeDlg"]')
    ok(G, "invitation links carry the code + key in the #fragment only", "#join=" + code + "&pk=" + keys["playerKey"] in plink and "#join=" + code + "&sk=" + keys["spectatorKey"] in slink and "?" not in plink)
    Ev = Dev(br, "E").open(plink)
    ok(G, "link key removed from the address bar immediately", until(lambda: "#" not in Ev.pg.url and keys["playerKey"] not in Ev.pg.url, 5), Ev.pg.url.split("/")[-1])
    Ev.auth("e@example.com", "Eve Link")
    ok(G, "player link: joins without a host tap and sees the seat dialog", until(lambda: Ev.pg.locator('.ov [data-claim="2"]').is_visible(), 10))
    Ev.click('[data-claim="2"]'); Ev.click('[data-act="confirmJoin"]'); euid = Ev.E("user.uid")
    ok(G, "player link: plays seat 3", until(lambda: (admin("GET", f"games/{code}/claims/2", ns) or {}).get("uid") == euid, 8))
    F = Dev(br, "F").open(slink).auth("f@example.com", "Fay Watch")
    ok(G, "spectator link: watches straight away", until(lambda: F.E("online && myRole==='spectator' && screen==='game'"), 10))
    F.E("toggleClaim(0)"); time.sleep(0.5)
    ok(G, "spectator can't take a seat or score", "watching" in F.toasts() and F.pg.locator(".dock.locked").count() and (admin("GET", f"games/{code}/claims/0", ns) or {}).get("uid") == auid, F.toasts())
    mem = admin("GET", f"games/{code}/members", ns) or {}
    ok(G, "member records hold only role + name (no key)", all(sorted(v.keys()) == ["name", "role"] for v in mem.values()) and mem.get(F.E("user.uid"), {}).get("role") == "spectator", {k[:4]: v for k, v in mem.items()})
    dump = json.dumps(admin("GET", "", ns))
    ok(G, "keys stored only in secret (joins proof tidied; nowhere else in the database)",
       dump.count(keys["playerKey"]) == 1 and dump.count(keys["spectatorKey"]) == 1 and not (admin("GET", f"games/{code}/joins", ns)))
    for d in (Ev, F):
        st = d.pg.evaluate("()=>JSON.stringify({ls:Object.entries(localStorage),ss:Object.entries(sessionStorage),href:location.href})")
        ok(G, f"[{d.label}] key not kept in localStorage/sessionStorage/URL", keys["playerKey"] not in st and keys["spectatorKey"] not in st)
    ok(G, "key never written to any console", not any(keys["playerKey"] in l or keys["spectatorKey"] in l for d in (A, B, C, D, Ev, F) for l in d.logs))
    # --- revoke links, close joining ---
    A.click('[data-act="share"]'); A.click('[data-act="resetInvites"]'); A.click('.ov [data-act="doConfirm"]')
    until(lambda: A.E("inviteKeys && inviteKeys.playerKey") and A.E("inviteKeys.playerKey") != keys["playerKey"], 8)
    A.click('.ov [data-act="closeDlg"]')
    Gd = Dev(br, "G").open(plink).auth("g@example.com", "Gus Old Link")
    ok(G, "rotated link refused with a clear message", until(lambda: "doesn't work any more" in Gd.toasts(), 10) and not (admin("GET", f"games/{code}/members", ns) or {}).get(Gd.E("user.uid")), Gd.toasts())
    A.click('[data-act="share"]'); A.click('.ov [data-act="closeJoin"]'); until(lambda: (admin("GET", f"games/{code}/lobby/joinOpen", ns)) is False, 8); A.click('.ov [data-act="closeDlg"]')
    H = Dev(br, "H").open().auth("h@example.com", "Hal Late")
    H.click(".home-online"); H.pg.fill("#joincode", code); H.click('[data-act="join"]')
    ok(G, "closed joining: typed code refused", until(lambda: "closed joining" in H.toasts(), 8), H.toasts())
    A.click('[data-act="share"]'); A.click('.ov [data-act="openJoin"]'); A.click('.ov [data-act="closeDlg"]')
    # --- scoring sync (Phase 3: each phone scores its own player; the scoreboard applies guests' turns) ---
    revs = []
    def rev(): return (admin("GET", f"games/{code}/state/rev", ns))
    r0 = rev()
    for dev, sc in ((A, "100"), (B, "140"), (Ev, "60")):
        until(lambda: dev.E("isMyTurn()"), 8); dev.click(f'[data-score="{sc}"]'); until(lambda: rev() == r0 + len(revs) + 1, 8); revs.append(rev())
    ok(G, "each scoring visit = exactly one revision (no duplicates, no gaps)", revs == [r0 + 1, r0 + 2, r0 + 3], (r0, revs))
    undo_on = lambda d: d.pg.locator('.ib[data-act="undo"]').first.is_enabled()
    ok(G, "undo button live only on the device that made the last move (the scoreboard included)",
       until(lambda: undo_on(Ev) and not undo_on(A) and not undo_on(B), 6), [undo_on(d) for d in (A, B, Ev)])
    same = until(lambda: all(d.E("JSON.stringify(match.leg.p.map(p=>p.score))") == A.E("JSON.stringify(match.leg.p.map(p=>p.score))") for d in (B, Ev, F)), 8)
    ok(G, "every phone shows the same scores as the scoreboard", same and A.E("JSON.stringify(match.leg.p.map(p=>p.score))") == "[401,361,441]", A.E("JSON.stringify(match.leg.p.map(p=>p.score))"))
    B.pg.click('[data-score="100"]', force=True); time.sleep(0.6)
    ok(G, "a guest can't score out of turn (locked; database unchanged)", rev() == r0 + 3 and B.pg.locator(".dock.locked").count())
    Ev.click('.ib[data-act="undo"]'); until(lambda: rev() == r0 + 4, 8)
    ok(G, "the thrower's own undo syncs as one new revision", rev() == r0 + 4 and until(lambda: B.E("match.leg.p[2].score") == 501, 6))
    Ev.click('[data-score="60"]'); until(lambda: rev() == r0 + 5, 8)
    # --- remove a member ---
    A.click('[data-act="share"]'); A.pg.click(f'.ov [data-mem="removeblock"][data-u="{euid}"]'); A.click('.ov [data-act="doConfirm"]'); until(lambda: A.pg.locator('.ov [data-act="closeDlg"]').count(), 6)
    ok(G, "Remove: the member loses access and its seat", until(lambda: not Ev.E("online") and "no longer in game" in Ev.toasts(), 10) and not (admin("GET", f"games/{code}/claims/2", ns)), Ev.toasts())
    A.click('.ov [data-act="closeDlg"]')
    # --- host takeover by the same account on another device ---
    A2 = Dev(br, "A2").open().auth("a@example.com")
    A2.click(".home-online"); A2.pg.fill("#joincode", code); A2.click('[data-act="join"]')
    ok(G, "owner on a second device is offered 'Take over' (visible)", until(lambda: A2.pg.locator('.ov [data-act="takeOver"]').is_visible(), 10))
    A2.axe("take-over dialog")
    A2.click('[data-act="takeOver"]')
    a2dev = A2.pg.evaluate("()=>localStorage.getItem('dartsScorer.device')")
    ok(G, "takeover: presence moves; the old device stops being the scoreboard",
       until(lambda: (admin("GET", f"games/{code}/presence/host", ns) or {}).get("dev") == a2dev and A.E("online && online.host") is False, 10))
    r1 = rev(); A2.click('[data-score="45"]'); time.sleep(0.8)
    ok(G, "new scoreboard scores; guests follow", rev() == r1 + 1 and until(lambda: B.E("match.leg.p.map(p=>p.score).join()") == A2.E("match.leg.p.map(p=>p.score).join()"), 6))
    ok(G, "the scoreboard's own last move: its undo button is live, the guest's is not",
       until(lambda: undo_on(A2) and not undo_on(B), 6), [undo_on(d) for d in (A2, B)])
    cur = rev()
    # Phase 4B replaced stateDoc() with stateWrites(rev). A harness error (ReferenceError/TypeError) must FAIL this
    # check, never count as a rejection: only a permission error from the rules proves the stale write was refused.
    STALE = ("async c=>{ try{ await T(c); return 'written'; }catch(e){ return String(e.code||e.message); } }")
    HAVE = "(typeof stateWrites==='function') ? 'ok' : 'missing'"
    ok(G, "harness: stateWrites() exists in the client under test", A.E(HAVE) == "ok")
    dup = A.pg.evaluate(STALE, f"gref(online.code,'state').set(stateWrites({cur}).state)")       # replayed revision
    ok(G, "a stale/duplicate revision from the old device is rejected by the rules",
       dup == "PERMISSION_DENIED" and rev() == r1 + 1, dup)
    skip = A.pg.evaluate(STALE, f"gref(online.code,'state').set(stateWrites({cur + 2}).state)")  # skipped revision
    ok(G, "a skipped revision from the old device is rejected by the rules",
       skip == "PERMISSION_DENIED" and rev() == r1 + 1, skip)
    # control: the CURRENT authorized scoreboard (same account) is refused the same way, so the refusal comes from
    # the revision rule (rev must be +1), not from which device wrote it
    ok(G, "harness: stateWrites() exists on the current scoreboard", A2.E(HAVE) == "ok")
    dup2 = A2.pg.evaluate(STALE, f"gref(online.code,'state').set(stateWrites({cur}).state)")
    skip2 = A2.pg.evaluate(STALE, f"gref(online.code,'state').set(stateWrites({cur + 2}).state)")
    ok(G, "control: the current scoreboard's replayed and skipped revisions are rejected too (revision rule)",
       dup2 == "PERMISSION_DENIED" and skip2 == "PERMISSION_DENIED" and rev() == r1 + 1, (dup2, skip2))
    # --- scoreboard offline notice + guest reconnect on a new device ---
    A2.pg.close(); A2.pg = A2.ctx.new_page()
    ok(G, "guests see 'Scoreboard offline' when the scoreboard closes", until(lambda: "Scoreboard offline" in B.pg.inner_text(".dock"), 20), B.pg.inner_text(".dock")[:80] if B.pg.locator(".dock").count() else "")
    A2.pg.goto(f"{ORIG}/new/index.html"); until(lambda: A2.pg.locator(".home-online").count(), 30); A2.pg.add_style_tag(content=HIDE)
    A2.click(".home-online"); A2.click('[data-act="rejoin"]')
    ok(G, "scoreboard reopens and resumes (no other presence)", until(lambda: A2.E("online && online.host"), 10) and until(lambda: "Scoreboard offline" not in B.pg.inner_text(".dock"), 10))
    B2 = Dev(br, "B2").open().auth("b@example.com")
    B2.click(".home-online"); B2.pg.fill("#joincode", code); B2.click('[data-act="join"]'); until(lambda: B2.pg.locator('.ov [data-claim="1"]').is_visible(), 10)
    B2.click('[data-claim="1"]'); B2.click('[data-act="confirmJoin"]')
    b2dev = B2.pg.evaluate("()=>localStorage.getItem('dartsScorer.device')")
    ok(G, "same account on a new phone re-takes its seat without approval", until(lambda: (admin("GET", f"games/{code}/claims/1", ns) or {}).get("dev") == b2dev, 8) and until(lambda: B.E("myClaims().length") == 0, 6))
    # --- finish, end session, history ---
    A2.E("match.cur=0; match.leg.p[0].score=40; save(); render()"); time.sleep(0.6)
    A2.click('[data-act="reverseZero"]'); A2.click("[data-remainder]"); time.sleep(0.4); A2.click('.ov [data-fin="2"]'); time.sleep(0.6)
    if A2.E("!!ddAsk"): A2.click(".ov button"); time.sleep(0.5)
    ok(G, "match end reaches every phone", until(lambda: B2.E("!!(match.over&&match.over.type==='match')") and F.E("!!(match.over&&match.over.type==='match')"), 8))
    A2.E("endSession()")
    ok(G, "end session reaches guests (summary)", until(lambda: B2.E("dialog") == "summary" and F.E("dialog") == "summary", 15))
    ok(G, "history saved for host and linked guest (users/{uid}/history)", until(lambda: admin("GET", f"users/{auid}/history", ns) and admin("GET", f"users/{buid}/history", ns), 10))
    H.E("dialog=null; screen='onlineLobby'; render()"); H.pg.fill("#joincode", code); H.click('[data-act="join"]')
    ok(G, "after the session ends nobody can join", until(lambda: "already ended" in H.toasts(), 8), H.toasts())
    # --- camera: same account only ---
    A2.E("dialog=null; online=null; match=null; Object.assign(settings,{game:'501',players:['A','B'],teams:'0',bot:0,firstThrow:'0',legs:1,sets:1}); startMatch(); screen='game'; render()")
    A2.E("camLink()"); cc = until(lambda: A2.E("cam && cam.code"), 10)
    ok(G, "camera link lives at cams/{code} owned by the account", (admin("GET", f"cams/{cc}", ns) or {}).get("owner") == auid)
    cp = A2.ctx.new_page(); cp.goto(f"{ORIG}/new/camera.html"); cp.wait_for_function("typeof user!=='undefined' && user && fb", timeout=30000)
    cp.evaluate(f"linkTo('{cc}')"); time.sleep(0.8); cp.evaluate("sendDone({seq:1,turn:1,darts:[{n:20,m:3},{n:20,m:3},{n:20,m:3}]})")
    ok(G, "same-account camera scores T20x3 on the scoreboard", until(lambda: A2.E("match.leg.p[0].score") == 321, 8))
    xp = B2.ctx.new_page(); xp.goto(f"{ORIG}/new/camera.html"); xp.wait_for_function("typeof user!=='undefined' && user && fb", timeout=30000)
    xp.evaluate(f"linkTo('{cc}')"); time.sleep(1)
    xmsg = xp.evaluate("()=>[...document.querySelectorAll('.toast')].map(t=>t.textContent).join(' / ')")
    ok(G, "another account's camera is refused with a clear message", "another account" in xmsg and not xp.evaluate("!!(cfg.link)"), xmsg)
    # --- F8 ---
    Z = Dev(br, "Z").open(); Z.pg.wait_for_selector("#authform"); Z.pg.fill("#au-email", "a@example.com"); Z.pg.fill("#au-pass", "wrong-password"); Z.click("#authform button[type=submit]")
    until(lambda: Z.pg.locator(".amsg").count(), 10)
    ok(G, "F8: email kept after a wrong password", Z.pg.input_value("#au-email") == "a@example.com", Z.pg.input_value("#au-email"))
    Z.axe("login screen with error")
    errs = sum((d.errs for d in (A, B, C, D, Ev, F, Gd, H, A2, B2)), [])
    ok(G, "no JavaScript errors on any device", not errs, errs[:3])

def part_b(br, ns):
    set_rules(ns, "transitional")
    G = "B"
    # profile/settings/history written by the CURRENT production client, then opened with the new one
    P = Dev(br, "P", path="old").open().auth("p@example.com", "Pat Keeper")
    P.E("prefs.keypadStyle='arcade'; prefs.textSize=1.15; savePrefs(); localStorage.setItem('dartsScorer.theme', JSON.stringify({name:'custom',main:'#123456'}))")
    P.E("Object.assign(settings,{game:'501',players:['Pat Keeper','Guest'],links:[meKey(),null],teams:'0',bot:0,firstThrow:'0',legs:1,sets:1}); preparePids(); startMatch(); match.leg.p[0].score=40; save(); render()")
    P.click('[data-act="reverseZero"]'); P.click("[data-remainder]"); time.sleep(0.4)
    if P.pg.locator('.ov [data-fin="2"]').count(): P.click('.ov [data-fin="2"]'); time.sleep(0.4)
    if P.E("!!ddAsk"): P.click(".ov button"); time.sleep(0.4)
    ok(G, "old client finished a linked local match", P.E("!!(match.over && match.over.type==='match')"))
    P.E("endSession()"); puid = P.E("user.uid")
    until(lambda: admin("GET", f"users/{puid}/history", ns), 10)
    before = admin("GET", f"users/{puid}", ns); ls_before = P.pg.evaluate("()=>JSON.stringify(Object.fromEntries(Object.entries(localStorage).filter(([k])=>!/dartsScorer\\.(session|online)$/.test(k))))")
    # a legacy online game + saved camera link from the old client
    P.E("dialog=null; settings.players=['Pat Keeper','Guest']; render()"); P.E("hostOnline()"); lcode = until(lambda: P.E("online && online.code"), 10)
    P.E("localStorage.setItem('dartsScorer.cam', JSON.stringify({code:'QQQQ'}))")
    P.pg.goto(f"{ORIG}/newb/index.html"); until(lambda: P.pg.locator(".home-online").count(), 30); P.pg.add_style_tag(content=HIDE)
    ok(G, "legacy saved camera link cleared with a message", until(lambda: "link the camera again" in P.toasts(), 6) and P.E("cam") is None, P.toasts())
    after = admin("GET", f"users/{puid}", ns)
    ok(G, "profile + history byte-identical after upgrading the client", hashlib.sha256(json.dumps(before, sort_keys=True).encode()).hexdigest() == hashlib.sha256(json.dumps(after, sort_keys=True).encode()).hexdigest())
    ls_after = P.pg.evaluate("()=>JSON.stringify(Object.fromEntries(Object.entries(localStorage).filter(([k])=>!/dartsScorer\\.(session|online|cam)$/.test(k))))")
    lb, la = json.loads(ls_before), json.loads(ls_after)
    def norm(k, v):
        if k == "dartsScorer.v2" and v: return json.dumps(json.loads(v).get("settings"), sort_keys=True)   # match/hist are game state, expected to change
        return v
    diff = [k for k in lb if norm(k, lb[k]) != norm(k, la.get(k))]
    print("   LS DIFF", diff, [ (lb[k][:200], (la.get(k) or '')[:200]) for k in diff][:2])
    ok(G, "settings/prefs/theme/keypad style kept in local storage", not diff and P.E("prefs.keypadStyle") == "arcade", diff)
    P.E("showCareer(meKey())"); time.sleep(1)
    ok(G, "new client shows the stats saved by the old client", P.E("!!(careerView && careerView.history && careerView.history.length===1)"))
    P.E("dialog=null; screen='onlineLobby'; render()"); P.click('[data-act="rejoin"]')
    ok(G, "legacy saved online game: clear 'older version' message, not rejoined", until(lambda: "older version" in P.toasts(), 8) and not P.E("online"), P.toasts())
    Q = Dev(br, "Q").open().auth("q@example.com", "Quin")
    Q.click(".home-online"); Q.pg.fill("#joincode", lcode); Q.click('[data-act="join"]')
    ok(G, "typing a legacy game's code: 'older version' message", until(lambda: "older version" in Q.toasts(), 8), Q.toasts())
    # new client hosting under transitional rules works too
    Q.E("dialog=null; screen='onlineLobby'; render()"); Q.click('[data-act="onlineHostSetup"]')
    Q.E("settings.game='cricket'; settings.players=['Quin','X']; settings.bot=0; settings.teams='0'; settings.firstThrow='0'; setupStep=3; render()")
    Q.click('[data-act="host"]'); qc = until(lambda: Q.E("online && !online.creating && online.code"), 15)
    ok(G, "new client hosts a v2 game under the transitional rules", (admin("GET", f"games/{qc}/meta", ns) or {}).get("v") == 2)
    errs = P.errs + Q.errs
    ok(G, "no JavaScript errors", not errs, errs[:3])

def main():
    site = os.path.join(OUT, "site")
    build_site(os.path.join(site, "new"), wt_src, "demo-darts-p2a")
    build_site(os.path.join(site, "old"), git_src, "demo-darts-p2b")
    # part B needs old + new on the SAME namespace
    build_site(os.path.join(site, "oldb"), git_src, "demo-darts-p2b"); build_site(os.path.join(site, "newb"), wt_src, "demo-darts-p2b")
    srv = serve(site)
    with sync_playwright() as p:
        br = p.chromium.launch(executable_path=os.environ.get("CHROME", "/usr/bin/google-chrome"))
        try: part_a(br, "demo-darts-p2a")
        except Exception as e:
            import traceback; traceback.print_exc(); ok("A", "part A completed", False, e)
            for i, c in enumerate(br.contexts):
                for j, pg in enumerate(c.pages):
                    try: pg.screenshot(path=os.path.join(OUT, f"fail_{i}_{j}.png"))
                    except Exception: pass
        br.close()
        br = p.chromium.launch(executable_path=os.environ.get("CHROME", "/usr/bin/google-chrome"))
        global Dev
        class DevB(Dev):
            def __init__(s, br, label, path="new", perms=False): super().__init__(br, label, {"new": "newb", "old": "oldb"}[path], perms)
        Dev = DevB
        try: part_b(br, "demo-darts-p2b")
        except Exception as e:
            import traceback; traceback.print_exc(); ok("B", "part B completed", False, e)
        br.close()
    srv.shutdown()
    json.dump(R, open(os.path.join(OUT, "phase2_results.json"), "w"), indent=1)
    fails = [r for r in R if r[1] != "PASS"]
    print(f"TOTAL {len(R)-len(fails)}/{len(R)} PASS"); sys.exit(1 if fails else 0)

if __name__ == "__main__":
    main()
