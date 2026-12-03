#!/usr/bin/env python3
"""Phase A (transitional rules) live verification against the darts-scorer-STAGING Firebase project.

Never touches production: the only Firebase config used is the staging build's (checked at start). Creates disposable
accounts (…@example.com) and test games in staging; deletes nothing; never changes rules or hosting.

Pages are served from this machine (Firebase backend = live staging):
  site/exact/  the staging build exactly as deployed to the preview channel (dist/ of the staging commit)
  site/hooked/ the same files + one line exposing a test hook (window.T) so the test can drive and read the app
  site/perm/   the permanent staging site's client (byte-identical to https://darts-scorer-staging.web.app) + the hook
Run:  python3 phase_a_live.py <workdir>   (workdir holds site/ and creds.json; nothing secret is printed)
"""
import json, os, re, secrets, sys, time, urllib.error, urllib.request
from playwright.sync_api import sync_playwright

WORK = sys.argv[1] if len(sys.argv) > 1 else "/tmp/stg-live"
ORIG = "http://localhost:8898"
KEY = "AIzaSyCMNJID6i6ifj1aO7SGrSI_Ne4ium5ryps"           # darts-scorer-staging public web API key
DB = "https://darts-scorer-staging-default-rtdb.firebaseio.com"
PROXY = os.environ.get("HTTPS_PROXY")
RUN = time.strftime("%m%d%H%M%S")
R = []
def ok(group, name, cond, detail=""):
    st = "PASS" if cond else "FAIL"; R.append((group, st, name, str(detail)[:300] if not cond else ""))
    print(f"{group} {st} {name}" + ("" if cond else f"  {str(detail)[:300]}"), flush=True)
def skip(group, name, why): R.append((group, "SKIP", name, why)); print(f"{group} SKIP {name}  ({why})", flush=True)
def until(fn, t=15.0, step=0.3):
    end = time.time() + t
    while time.time() < end:
        try:
            v = fn()
            if v: return v
        except Exception: pass
        time.sleep(step)
    return None

# ---------- REST (rules probes) ----------
def idp(path, body):
    req = urllib.request.Request(f"https://identitytoolkit.googleapis.com/v1/{path}?key={KEY}", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r: return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e: return e.code, json.loads(e.read() or b"{}")
def token(acc):
    st, r = idp("accounts:signInWithPassword", {"email": acc["email"], "password": acc["pw"], "returnSecureToken": True})
    assert st == 200, ("sign-in", st); return r["idToken"], r["localId"]
def rest(method, path, tok=None, body=None):
    url = f"{DB}/{path}.json" + (f"?auth={tok}" if tok else "")
    req = urllib.request.Request(url, method=method, data=None if body is None else json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r: return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e: return e.code, None

# ---------- devices ----------
NORM = """()=>T(`(()=>{ if(!match) return null; const c=JSON.parse(JSON.stringify(match)); delete c.id; delete c.by; delete c.byu; delete c.started;
  if(c.tlog) c.tlog = c.tlog.map(e=>{ const x={...e}; delete x.t; return x; }); return JSON.stringify(c); })()`)"""
HIDE = ".toast{opacity:0!important}"
HOOK = """()=>T(`(()=>{ if(window.__said) return; window.__said = []; const a = announce; announce = function(t, ...r){ window.__said.push(String(t)); return a.call(this, t, ...r); };
  const m = msg; msg = function(t, ...r){ window.__said.push(String(t)); return m.call(this, t, ...r); }; })()`)"""
class Dev:
    def __init__(self, br, label, site="hooked"):
        self.ctx = br.new_context(viewport={"width": 412, "height": 915}, service_workers="block")
        self.pg = self.ctx.new_page(); self.label = label; self.site = site; self.errs = []
        self.pg.on("pageerror", lambda e: self.errs.append(str(e)[:200]))
    def open(self):
        self.pg.goto(f"{ORIG}/{self.site}/index.html"); self.pg.wait_for_selector("#authform", timeout=45000); return self
    def signup(self, acc):
        p = self.pg; p.click("[data-tab=signup]"); p.fill("#au-name", acc["name"]); p.fill("#au-email", acc["email"]); p.fill("#au-pass", acc["pw"])
        p.click("#authform button[type=submit]"); return until(lambda: p.locator(".home-online").count(), 45)
    def login(self, acc, pw=None):
        p = self.pg; p.fill("#au-email", acc["email"]); p.fill("#au-pass", pw or acc["pw"]); p.click("#authform button[type=submit]")
        return until(lambda: p.locator(".home-online").count(), 45)
    def ready(self):
        self.pg.add_style_tag(content=HIDE)
        if self.site != "exact":
            self.E("prefs.anim=false; prefs.caller='off'; savePrefs()"); self.pg.evaluate(HOOK)
        return self
    def E(self, js): return self.pg.evaluate("c=>T(c)", js)
    def said(self): return " / ".join(self.pg.evaluate("()=>window.__said||[]"))
    def click(self, sel): self.pg.click(sel); time.sleep(0.25)
    def norm(self): return self.pg.evaluate(NORM)
    def offline(self, off=True): self.ctx.set_offline(off); self.E("fb.goOffline()" if off else "fb.goOnline()")

def synced(devs, t=30):
    until(lambda: all(not d.E("online && online.host && commitsOut") for d in devs), t); time.sleep(0.5)
    host = [d for d in devs if d.E("online && online.host")]
    if not host: return False
    rev = host[0].E("online.rev")
    return until(lambda: all(d.E("online && online.rev") == rev for d in devs) and not any(d.E("gOut.length") for d in devs), t) and rev

def host_game(A, game, players, legs=3):
    A.click(".home-online"); A.click('[data-act="onlineHostSetup"]')
    links = json.dumps(["__ME__"] + [None] * (len(players) - 1)).replace('"__ME__"', "meKey()")
    A.E(f"settings.game='{game}'; settings.legs={legs}; settings.sets=1; settings.players={json.dumps(players)}; settings.links={links}; settings.bot=0; settings.teams='0'; settings.firstThrow='0'; settings.legStart='alt'; setupStep=3; render()")
    A.click('[data-act="host"]'); code = until(lambda: A.E("online && !online.creating && online.code"), 30)
    if A.pg.locator('.ov [data-act="closeDlg"]').count(): A.click('.ov [data-act="closeDlg"]')
    return code

def main():
    creds_p = os.path.join(WORK, "creds.json")
    creds = json.load(open(creds_p)) if os.path.exists(creds_p) else {}
    for role, name in (("A", "Stg Ann"), ("B", "Stg Bob"), ("C", "Stg Cat"), ("D", "Stg Dan"), ("L1", "Stg Leg1"), ("L2", "Stg Leg2")):
        creds[role] = {"email": f"claude.stg.{RUN}.{role.lower()}@example.com", "pw": secrets.token_urlsafe(18), "name": f"{name} {RUN[-4:]}"}
    open(creds_p, "w").write(json.dumps(creds)); os.chmod(creds_p, 0o600)

    # ---------- build identity ----------
    G = "BUILD"
    ex = open(os.path.join(WORK, "site", "exact", "index.html")).read()
    ok(G, "served pages carry exactly one robots noindex, nofollow meta tag", all(open(os.path.join(WORK, "site", "exact", f)).read().count('<meta name="robots" content="noindex, nofollow">') == 1 for f in ("index.html", "camera.html")))
    ok(G, "served staging build names only darts-scorer-staging (no production project, email off)",
       'projectId: "darts-scorer-staging"' in ex and "darts-scorer-c9db4" not in ex and "const MAILER = null;" in ex and "const EMAILJS = null;" in ex)
    st, _ = rest("GET", "", None); st2, _ = rest("GET", "games", None); st3, _ = rest("GET", "users", None)
    ok("RULES", "signed-out REST reads of /, /games, /users are refused (401)", (st, st2, st3) == (401, 401, 401), (st, st2, st3))

    with sync_playwright() as p:
        br = p.chromium.launch(executable_path="/usr/bin/google-chrome", proxy={"server": PROXY, "bypass": "localhost,127.0.0.1"} if PROXY else None,
                               args=["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"])
        # ---------- AUTH ----------
        G = "AUTH"
        X = Dev(br, "X", "exact").open()
        okx = X.signup(creds["D"])
        ok(G, "exact preview build: sign-up (email/password) reaches the home screen", okx)
        ban = X.pg.inner_text("#stg-banner")
        ok(G, "exact preview build: banner shows project darts-scorer-staging and the candidate commit", "darts-scorer-staging" in ban and os.environ.get("EXPECT_BASE", "61757ab") in ban, ban)
        conn = X.pg.evaluate("()=>new Promise(r=>{ try{ firebase.database().ref('.info/connected').on('value', s=>{ if(s.val()) r(true); }); setTimeout(()=>r(false), 20000);}catch(e){r(false)} })")
        ok(G, "exact preview build: realtime connection to the staging database", conn)
        X.pg.reload(); ok(G, "exact preview build: session persists after reload", until(lambda: X.pg.locator(".home-online").count(), 30))
        ok(G, "exact preview build: no JavaScript errors", not X.errs, X.errs)
        X.ctx.close()
        Y = Dev(br, "Y", "hooked").open()
        Y.pg.fill("#au-email", creds["D"]["email"]); Y.pg.fill("#au-pass", "wrong-" + creds["D"]["pw"]); Y.pg.click("#authform button[type=submit]")
        time.sleep(4)
        ok(G, "wrong password is refused (stays on the sign-in form)", Y.pg.locator("#authform").count() and not Y.pg.locator(".home-online").count())
        ok(G, "correct password signs in", Y.login(creds["D"]))
        Y.ctx.close()
        A = Dev(br, "A").open(); B = Dev(br, "B").open(); C = Dev(br, "C").open()
        ok(G, "three more accounts sign up (host, guest, spectator)", A.signup(creds["A"]) and B.signup(creds["B"]) and C.signup(creds["C"]))
        for d in (A, B, C): d.ready()
        tA, uA = token(creds["A"]); tB, uB = token(creds["B"]); tC, uC = token(creds["C"]); tD, uD = token(creds["D"])
        st, nm = rest("GET", f"users/{uA}/name", tA)
        ok(G, "profile saved under users/{own uid} and readable by its owner", st == 200 and nm, (st, nm))

        # ---------- GAME CREATION ----------
        G = "HOST"
        code = host_game(A, "501", [creds["A"]["name"], creds["B"]["name"], "Guest Three"], legs=3)
        ok(G, "host creates an online 501 game (code shown)", bool(code), A.said())
        st, meta = rest("GET", f"games/{code}/meta", tA)
        st2, state = rest("GET", f"games/{code}/state", tA)
        ok(G, "v2 game layout: meta.owner = host, meta.v = 2, state.rev ≥ 1", st == 200 and meta and meta.get("owner") == uA and meta.get("v") == 2
           and st2 == 200 and state and state.get("rev", 0) >= 1, (st, meta, st2, (state or {}).get("rev")))
        st, sec = rest("GET", f"games/{code}/secret", tA)
        ok(G, "owner can read the invitation keys", st == 200 and sec and set(sec) == {"playerKey", "spectatorKey"}, st)

        # ---------- JOIN ----------
        G = "JOIN"
        B.click(".home-online"); B.pg.fill("#joincode", f" {code.lower()} "); B.click('[data-act="join"]')
        req = until(lambda: B.pg.locator('.ov [data-act="confirmJoin"]').count(), 20)
        ok(G, "guest: typed code (lower case, spaces) opens 'Ask to join'", req, B.said())
        B.click('[data-act="confirmJoin"]')
        ok(G, "host sees the join request", until(lambda: A.pg.locator('.reqbar [data-req="allow"]').count(), 20))
        A.E(f"answerRequest('{uB}', true)")
        ok(G, "after Allow the guest sees the seat dialog", until(lambda: B.pg.locator('.ov [data-claim="1"]').is_visible(), 20))
        B.click('[data-claim="1"]'); B.click('[data-act="confirmJoin"]')
        ok(G, "guest claims seat 2 (claim stored)", until(lambda: B.E("myClaims().join()") == "1", 20) and (rest("GET", f"games/{code}/claims/1", tB)[1] or {}).get("uid") == uB)
        A.E("loadInviteKeys()"); until(lambda: A.E("!!inviteKeys"), 15); slink = A.E("inviteLink('spectator')")
        C.click(".home-online"); C.pg.evaluate("""(v)=>{ const el=document.querySelector('#joincode'); el.focus(); el.value=v; el.dispatchEvent(new InputEvent('input',{bubbles:true,inputType:'insertFromPaste',data:v})); }""", f"Watch my darts game: {slink}")
        C.click('[data-act="join"]')
        ok(G, "spectator: pasted spectator link joins as a watcher straight away (no host tap)", until(lambda: C.E("online && myRole==='spectator' && screen==='game'"), 25), C.said())

        # ---------- SCORING + SYNC ----------
        G = "SYNC"; devs = [A, B, C]
        A.E("submitScore(100)"); synced(devs)
        ok(G, "host scores 100 → guest and spectator show 401", B.E("match.leg.p[0].score") == 401 and C.E("match.leg.p[0].score") == 401)
        B.E("gameTap({score:'140'})"); until(lambda: not B.E("gOut.length"), 20); synced(devs)
        ok(G, "guest phone scores 140 → scoreboard and spectator show 361; all devices identical",
           A.E("match.leg.p[1].score") == 361 and A.norm() == B.norm() == C.norm(), (A.E("match.leg.p[1].score"), B.said()[-120:]))
        A.E("submitScore(60)"); synced(devs)          # third player (unclaimed seat) is scored by the scoreboard
        A.E("submitScore(85)"); synced(devs)
        before = B.E("match.leg.p[1].score")
        for ch in str(before - 45): B.E(f"gameTap({{digit:'{ch}'}})")
        B.E("gameTap({remainder:'1'})"); until(lambda: not B.E("gOut.length"), 20); synced(devs)
        ok(G, "guest Tap-to-Set (types new remaining) scores 45 on the scoreboard", A.E("match.leg.p[1].score") == before - 45 and A.norm() == B.norm())
        B.E("gameTap({act:'undo'})"); until(lambda: not B.E("gOut.length"), 20); synced(devs)
        ok(G, "guest undoes their own last turn → back on every device", A.E("match.leg.p[1].score") == before and A.norm() == B.norm() == C.norm())
        B.E("gameTap({score:'45'})"); until(lambda: not B.E("gOut.length"), 20); synced(devs)
        A.E("submitScore(26)"); synced(devs); A.E("undo()"); synced(devs)
        ok(G, "scoreboard undo syncs to all devices", A.E("match.leg.p[2].score") == 441 and A.norm() == B.norm() == C.norm(), A.E("match.leg.p[2].score"))
        st, un = rest("GET", f"games/{code}/undo", tA)
        ok(G, "persistent undo steps are stored online (owner-readable)", st == 200 and un, st)
        # checkout from the guest phone with the guest's own 'darts used' answer
        A.E("submitScore(60)"); synced(devs)
        A.E("match.leg.p[1].score = 40; save(); render()"); synced(devs)
        while A.E("match.cur") != 1: A.E("submitScore(20)"); synced(devs)
        B.E("prefs.finAsk=true; prefs.ddAsk=false; savePrefs()"); A.E("prefs.finAsk=false; savePrefs()")
        B.E("gameTap({score:'40'})")
        if until(lambda: B.E("!!pending"), 5): B.E("gameTap({fin:'2'})")
        until(lambda: not B.E("gOut.length"), 20); synced(devs)
        last = json.loads(A.E("JSON.stringify(match.tlog.filter(e=>e.k==='01'&&e.co).slice(-1)[0]||null)") or "null")
        ok(G, "guest checkout with the phone's own 'darts used' answer wins the leg; devices identical", last and last.get("darts") == 2 and A.norm() == B.norm() == C.norm(), last)
        A.E("if(match.over && match.over.type!=='match'){ nextLeg(); save(); render(); }"); synced(devs)
        ok(G, "next leg starts on every device", not A.E("!!match.over") and A.norm() == B.norm() == C.norm())
        ns = json.loads(A.E("JSON.stringify(window.dartsNetStats)")); nb = json.loads(B.E("JSON.stringify(window.dartsNetStats)"))
        med = lambda a: sorted(a)[len(a) // 2] if a else None
        lat = {"board_saves_median_ms": med(ns["save"]), "board_saves_max_ms": max(ns["save"] or [0]), "phone_moves_median_ms": med(nb["move"]), "phone_moves_max_ms": max(nb["move"] or [0]), "samples": (len(ns["save"]), len(nb["move"]))}
        print("LATENCY", json.dumps(lat), flush=True)
        ok(G, f"latency from this test machine: saves median {lat['board_saves_median_ms']} ms, phone moves median {lat['phone_moves_median_ms']} ms (guide: < 500 / < 1000)",
           lat["board_saves_median_ms"] is not None and lat["board_saves_median_ms"] < 500 and lat["phone_moves_median_ms"] is not None and lat["phone_moves_median_ms"] < 1000, lat)

        # ---------- OFFLINE / RECONNECT ----------
        G = "NET"
        while A.E("match.cur") != 1 and not A.E("!!match.over"): A.E("submitScore(20)"); synced(devs)
        B.offline(); until(lambda: "Offline" in (B.pg.evaluate("()=>{const e=document.getElementById('netbar');return e&&!e.hidden?e.textContent:''}") or ""), 15)
        B.E("gameTap({score:'26'})"); time.sleep(1)
        bar = B.pg.evaluate("()=>{const e=document.getElementById('netbar');return e&&!e.hidden?e.textContent:''}")
        ok(G, "guest offline: the move is shown as NOT saved yet", "NOT saved yet" in bar, bar)
        B.offline(False); until(lambda: not B.E("gOut.length"), 30); synced(devs)
        ok(G, "guest back online: the move arrives once, 'All moves are saved online', devices identical",
           "All moves are saved online" in B.said() and A.norm() == B.norm() == C.norm(), B.said()[-150:])
        A.offline(); time.sleep(1); A.E("submitScore(41)"); time.sleep(1)
        bar = A.pg.evaluate("()=>{const e=document.getElementById('netbar');return e&&!e.hidden?e.textContent:''}")
        ok(G, "scoreboard offline: its move is shown as NOT saved online yet", "NOT saved online yet" in bar, bar)
        A.offline(False); synced(devs, 45)
        ok(G, "scoreboard back online: saved, devices identical", A.norm() == B.norm() == C.norm())
        B.pg.reload(); B.pg.wait_for_selector(".home-online", timeout=45000); B.ready(); B.click(".home-online")
        if B.pg.locator('[data-act="rejoin"]').count(): B.click('[data-act="rejoin"]')
        ok(G, "guest reloads and rejoins: seat kept, same game", until(lambda: B.E("online && screen==='game' && myClaims().join()==='1'"), 30) and synced(devs) and A.norm() == B.norm())

        # ---------- TAKEOVER ----------
        G = "TAKEOVER"
        A2 = Dev(br, "A2").open(); A2.login(creds["A"]); A2.ready()
        A2.click(".home-online"); A2.pg.fill("#joincode", code); A2.click('[data-act="join"]')
        tk = until(lambda: A2.pg.locator('.ov [data-act="takeOver"]').is_visible(), 25)
        if tk:
            sc_before = A.norm(); A2.E("takeOverScoreboard()")
            moved = until(lambda: A2.E("online && online.host") and not A.E("online && online.host"), 40)
            synced([A, A2, B, C], 45)
            ok(G, "same account on a second device takes over the scoreboard; old one becomes a viewer; all identical",
               moved and A2.norm() == A.norm() == B.norm() == C.norm() == sc_before)
            A2.E("submitScore(20)"); synced([A, A2, B, C]); A2.E("undo()"); synced([A, A2, B, C])
            ok(G, "new scoreboard scores and undoes exactly one step", A2.norm() == sc_before == B.norm())
        else: ok(G, "takeover offered to the same account on a second device", False, A2.said())

        # ---------- CAMERA ----------
        G = "CAMERA"
        Hn = A2 if tk else A
        Hn.E("camLink()"); cc = until(lambda: Hn.E("cam && cam.code"), 20)
        ok(G, "scoreboard creates a camera link (cams/CODE owned by this account)", bool(cc) and (rest("GET", f"cams/{cc}/owner", tA)[1] == uA))
        cp = Hn.ctx.new_page(); cerrs = []; cp.on("pageerror", lambda e: cerrs.append(str(e)[:200]))
        cp.goto(f"{ORIG}/exact/camera.html")
        ready = cp.wait_for_function("typeof user!=='undefined' && user && fb", timeout=45000)
        cp.evaluate(f"linkTo('{cc}')"); time.sleep(2)
        ok(G, "camera page (exact staging build, fake camera) signs in with the same account and links by code", cp.evaluate("!!(cfg.link && cfg.link.code)") , cerrs)
        while Hn.E("match.cur") != 0 and not Hn.E("!!match.over"): Hn.E("submitScore(20)"); synced([A, A2, B, C] if tk else devs)
        s0 = Hn.E("match.leg.p[0].score")
        cp.evaluate("sendDone({seq:1,turn:1,darts:[{n:20,m:3},{n:20,m:3},{n:20,m:1}]})")
        ok(G, "camera visit T20 T20 S20 is applied by the scoreboard (140) and reaches the phones",
           until(lambda: Hn.E("match.leg.p[0].score") == s0 - 140, 20) and synced([A, A2, B, C] if tk else devs) and B.E("match.leg.p[0].score") == s0 - 140, (s0, Hn.E("match.leg.p[0].score")))
        st, _ = rest("GET", f"cams/{cc}", tB); st2, _ = rest("PUT", f"cams/{cc}/turns/x", tB, {"darts": [{"n": 20, "m": 3}]})
        ok(G, "another account can't read or write that camera link (401/401)", (st, st2) == (401, 401), (st, st2))
        ok(G, "camera page: no JavaScript errors", not cerrs, cerrs)
        # guest's own camera (darts become the guest's moves)
        allv = [A, A2, B, C] if tk else devs
        while Hn.E("match.cur") != 1 and not Hn.E("!!match.over"): Hn.E("submitScore(20)"); synced(allv)
        s1 = Hn.E("match.leg.p[1].score")
        B.E("camApply([{n:19,m:3},{n:19,m:3},{n:19,m:1}])"); until(lambda: not B.E("gOut.length"), 20); synced(allv)
        ok(G, "camera darts on the guest's own phone are sent as that phone's moves (T19 T19 S19 = 133)", Hn.E("match.leg.p[1].score") == s1 - 133 and Hn.norm() == B.norm(), (s1, Hn.E("match.leg.p[1].score")))
        cp.close()
        skip(G, "real camera detection on a dartboard", "needs a phone camera pointed at a real board (manual)")

        # ---------- SECURITY PROBES (REST with each account's own token) ----------
        G = "RULES"
        def probe(name, method, path, tok, body=None, want=401):
            st, _ = rest(method, path, tok, body); ok(G, f"{name} → {want}", st == want, st)
        probe("outsider reads meta (allowed by exact code)", "GET", f"games/{code}/meta", tD, want=200)
        probe("outsider reads lobby (allowed by exact code)", "GET", f"games/{code}/lobby", tD, want=200)
        for part in ("state", "secret", "members", "claims", "undo", "intents", "prompts", "arc", "session", "presence"):
            probe(f"outsider reads {part}", "GET", f"games/{code}/{part}", tD)
        probe("outsider lists all games", "GET", "games", tD)
        probe("outsider writes state/rev", "PUT", f"games/{code}/state/rev", tD, 999)
        probe("outsider takes over ownership (meta/owner)", "PUT", f"games/{code}/meta/owner", tD, uD)
        probe("outsider makes itself a player member without a key", "PUT", f"games/{code}/members/{uD}", tD, {"role": "player", "name": "x"})
        probe("outsider joins with a wrong invitation key", "PATCH", f"games/{code}", tD, {f"joins/{uD}": {"k": "A" * 24, "role": "player", "t": 1}, f"members/{uD}": {"role": "player", "name": "x"}})
        probe("outsider claims a seat", "PUT", f"games/{code}/claims/2", tD, {"uid": uD, "dev": "x"})
        probe("outsider deletes the game", "DELETE", f"games/{code}", tD)
        probe("outsider writes a legacy field into a v2 game (state/hist)", "PUT", f"games/{code}/state/hist", tD, "[]")
        probe("guest reads state (member)", "GET", f"games/{code}/state", tB, want=200)
        for part in ("secret", "undo", "intents", "prompts", "requests", "blocked"):
            probe(f"guest reads {part} (owner only)", "GET", f"games/{code}/{part}", tB)
        probe("guest writes state directly (host-authoritative)", "PUT", f"games/{code}/state/rev", tB, 999)
        probe("guest sends an intent for the host's seat", "POST", f"games/{code}/intents", tB, {"uid": uB, "side": 0, "baseRev": 1, "calls": "[]", "t": {".sv": "timestamp"}})
        probe("guest reads the host's results", "GET", f"games/{code}/results/{uA}", tB)
        probe("guest deletes the game", "DELETE", f"games/{code}", tB)
        probe("guest changes meta", "PUT", f"games/{code}/meta/owner", tB, uB)
        probe("spectator reads state", "GET", f"games/{code}/state", tC, want=200)
        probe("spectator claims a seat", "PUT", f"games/{code}/claims/2", tC, {"uid": uC, "dev": "x"})
        probe("spectator sends an intent", "POST", f"games/{code}/intents", tC, {"uid": uC, "side": 2, "baseRev": 1, "calls": "[]", "t": {".sv": "timestamp"}})
        probe("guest reads another user's profile", "GET", f"users/{uA}", tB)
        probe("guest writes another user's name", "PUT", f"users/{uA}/name", tB, "x")
        probe("guest lists all users", "GET", "users", tB)
        probe("guest writes the retired top-level players node", "PUT", f"players/{uB}", tB, {"name": "x"})
        probe("owner reads own profile", "GET", f"users/{uA}", tA, want=200)
        ok(G, "game still intact after all refused writes (owner, rev, devices identical)",
           (rest("GET", f"games/{code}/meta/owner", tA)[1] == uA) and Hn.norm() == B.norm())

        errs = A.errs + B.errs + C.errs + (A2.errs if tk else [])
        ok("APP", "no JavaScript errors on any device during the online tests", not errs, errs[:3])
        for d in (A, B, C) + ((A2,) if tk else ()): d.ctx.close()

        # ---------- PERMANENT STAGING CLIENT (legacy protocol) under transitional rules ----------
        G = "LEGACY"
        def mk(role):
            d = Dev(br, role, "perm").open(); d.signup(creds[role]); d.pg.add_style_tag(content=HIDE); return d
        try:
            H, Gs = mk("L1"), mk("L2")
            H.click(".home-online"); time.sleep(0.3); H.click('[data-act="onlineHostSetup"]'); time.sleep(0.3)
            H.E(f"settings.game='501'; settings.legs=1; settings.sets=1; settings.players={json.dumps([creds['L1']['name'], creds['L2']['name']])}; settings.bot=0; settings.teams='0'; settings.firstThrow='0'; setupStep=3; render()")
            H.click('[data-act="host"]'); lcode = until(lambda: H.E("online && online.code"), 25)
            tL, _ = token(creds["L1"])
            st, lst = rest("GET", f"games/{lcode}/state", tL)
            ok(G, "permanent staging client hosts an old-format game (no meta) under the transitional rules", bool(lcode) and st == 200 and lst and "match" in lst, (lcode, st))
            if H.pg.locator('.ov [data-act="closeDlg"]').count(): H.click('.ov [data-act="closeDlg"]')
            Gs.click(".home-online"); Gs.pg.fill("#joincode", lcode); Gs.click('[data-act="join"]'); time.sleep(2)
            Gs.click('[data-claim="1"]'); Gs.click('[data-act="confirmJoin"]')
            ok(G, "permanent client: guest joins and claims seat 2", until(lambda: Gs.E("screen") == "game" and Gs.E("myClaims().join()") == "1", 25))
            H.click('[data-score="100"]')
            ok(G, "permanent client: host score syncs to the guest", until(lambda: Gs.E("match.leg.p[0].score") == 401, 20))
            Gs.click('[data-score="140"]')
            ok(G, "permanent client: guest score syncs to the host", until(lambda: H.E("match.leg.p[1].score") == 361, 20))
            tB2, _ = token(creds["B"])
            st, _ = rest("PUT", f"games/{lcode}/meta", tB2, {"owner": "x", "v": 2, "created": 1})
            ok(G, "a v2 'meta' can't be added to someone else's legacy game", st == 401, st)
            ok(G, "permanent client: no JavaScript errors", not (H.errs or Gs.errs), H.errs + Gs.errs)
            H.ctx.close(); Gs.ctx.close()
        except Exception as e:
            ok(G, "permanent staging client flow completed", False, repr(e)[:300])
        # live permanent site itself (unchanged hosting) loads and is the same client
        Z = br.new_context(service_workers="block").new_page(); Z.goto("https://darts-scorer-staging.web.app/"); time.sleep(3)
        body = Z.content()
        ok(G, "live permanent site https://darts-scorer-staging.web.app still serves the graphical build (unchanged hosting)",
           "darts-scorer-staging" in body and "STAGING" in Z.title(), Z.title())
        br.close()

    skip("DEVICE", "physical devices: Fold cover/unfolded, Tab S4, TWA, touch, rotation, TalkBack, OS reduced motion, mobile data", "manual (SECURITY-V1-RELEASE.md §3)")
    skip("AUTH", "Google sign-in on the preview URL", "needs a real Google account and the channel domain in Authorized domains (manual)")
    skip("PREVIEW", "the preview channel URL itself", "URL not shared with this session; the same bytes were served here (checksum-verified)")
    n = {s: sum(1 for r in R if r[1] == s) for s in ("PASS", "FAIL", "SKIP")}
    json.dump({"run": RUN, "results": R}, open(os.path.join(WORK, f"phase_a_results_{RUN}.json"), "w"), indent=1)
    print(f"TOTAL PASS {n['PASS']} FAIL {n['FAIL']} SKIP {n['SKIP']}")

if __name__ == "__main__":
    main()
