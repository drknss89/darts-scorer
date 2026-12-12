#!/usr/bin/env python3
"""SEC-04: profile/auth/camera/game listener error handling (emulators only).

  cd tests && npx firebase emulators:exec --config firebase.json --project demo-darts \
      --only database,auth "python3 sec04/sec04_client.py"

Reuses the Phase 2 harness (site build, emulator wiring, Dev devices). Checks:
- a refused profile read shows a clear message with Try again / Log out (no endless "Loading…"); Try again
  recovers once the read is allowed; Log out works from a real first sign-in under refused rules;
- the stall watchdog (deterministic: the profile read is held back, wait shortened) and Try again;
- a failed log out is reported;
- a refused camera link shows the message AND stops the camera listeners AND is recorded;
- revoked membership: the removed player leaves the game, while a spectator and the owner stay in it with no
  permission errors (role-aware); an error from a listener of another game never ends the current one;
- the happy path is unchanged.
"""
import os, sys, json, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "phase2"))
import phase2_client as P
from playwright.sync_api import sync_playwright

LOCKED = b'{"rules":{".read":false,".write":false}}'
R = P.R; ok = P.ok
ALERT = '[role=alert]:has-text("%s")'

def denied_signup(br, label, email, name):
    D = P.Dev(br, label).open()
    D.pg.wait_for_selector("#authform", timeout=30000)
    D.pg.click("[data-tab=signup]"); D.pg.fill("#au-name", name); D.pg.fill("#au-email", email); D.pg.fill("#au-pass", "test-pass-123")
    t0 = time.time(); D.pg.click("#authform button[type=submit]")
    shown = P.until(lambda: D.pg.locator(ALERT % "Couldn't load your profile").is_visible(), 20)
    return D, shown, time.time() - t0

def profile_part(br, ns):
    G = "S4"
    P.admin("PUT", ".settings/rules", ns, LOCKED)
    A, shown, dt = denied_signup(br, "A", "locked@example.com", "Ann Locked")
    ok(G, "refused profile read shows 'Couldn't load your profile' (not endless Loading)", shown, f"{dt:.1f}s")
    ok(G, "error screen offers Try again and Log out", A.pg.locator('[data-act="profileRetry"]').is_visible() and A.pg.locator('[data-act="profileLogout"]').is_visible())
    ok(G, "app state: loading + profileErr=denied, no account", A.E("[screen, profileErr, account===null].join()") == "loading,denied,true")
    ok(G, "refusal recorded in dartsNetStats.errors", A.E("(window.dartsNetStats.errors||[]).some(e=>e.where==='users' && /permission/i.test(e.code))"))
    A.axe("profile error screen", "[role=alert]")
    # Log out from a REAL first sign-in under refused rules (second device)
    C, shown_c, _ = denied_signup(br, "C", "locked2@example.com", "Cal Locked")
    C.click('[data-act="profileLogout"]')
    ok(G, "Log out from the real error screen returns to sign-in", shown_c and P.until(lambda: C.pg.locator("#authform").count() and C.E("user===null && profileErr===null"), 10))
    globals()["_C"] = C
    # Try again after the rules allow the read -> home
    P.set_rules(ns, "final")
    A.click('[data-act="profileRetry"]')
    ok(G, "Try again recovers once the read is allowed (home screen)", P.until(lambda: A.pg.locator(".home-online").count(), 15), A.E("screen"))
    ok(G, "profile error cleared after recovery", A.E("profileErr===null && !!account"))
    # stall watchdog: hold the profile read back, shorten the wait, then Try again with the real database
    A.E("window.__ref=fb.ref.bind(fb); fb.ref=p=>String(p).startsWith('users/') ? {on(){}, off(){}, child(){ return {set(){ return Promise.resolve() }} }} : window.__ref(p);"
        "PROFILE_WAIT_MS=300; account=null; screen='loading'; listenProfile(user); render()")
    ok(G, "watchdog: a stalled profile read shows 'Still loading your profile' with Try again", P.until(lambda: A.pg.locator(ALERT % "Still loading your profile").is_visible(), 5) and A.E("profileErr==='slow'"))
    A.E("fb.ref=window.__ref; PROFILE_WAIT_MS=15000")
    A.click('[data-act="profileRetry"]')
    ok(G, "watchdog: Try again recovers (home screen)", P.until(lambda: A.pg.locator(".home-online").count() and A.E("profileErr===null && !!account"), 10))
    # same-user retry: callbacks of the replaced (earlier) profile listener never act
    A.E("window.__ref=fb.ref.bind(fb); window.__cb=[]; fb.ref=p=>String(p).startsWith('users/') ? {on(ev,ok,err){ window.__cb.push([ok,err]) }, off(){}, child(){ return {set(){ return Promise.resolve() }} }} : window.__ref(p);"
        "account=null; screen='loading'; listenProfile(user); listenProfile(user); render()")
    A.E("window.__cb[0][1]({code:'PERMISSION_DENIED'}); window.__cb[0][0]({val:()=>({name:'Old'})})")
    ok(G, "same-user retry: the earlier listener's error and data are ignored", A.E("profileErr===null && account===null && screen==='loading'"), A.E("JSON.stringify([profileErr, account, screen])"))
    A.E("window.__cb[1][0]({val:()=>({name:'Ann Locked'})})")
    ok(G, "same-user retry: the current listener's data is used", P.until(lambda: A.E("!!account && account.name==='Ann Locked' && screen==='home'"), 5))
    A.E("fb.ref=window.__ref; account=null; listenProfile(user)"); P.until(lambda: A.E("!!account && screen==='home'"), 10); time.sleep(1)
    # failed log out: reported, and the error screen stays usable (Try again recovers)
    A.E("window.__so=firebase.auth().signOut; firebase.auth().signOut=()=>Promise.reject(new Error('offline')); account=null; profileErr='net'; screen='loading'; render()")
    A.click('[data-act="profileLogout"]')
    ok(G, "a failed log out is reported", P.until(lambda: "Couldn't log out" in A.pg.evaluate("()=>[...document.querySelectorAll('.toast')].map(t=>t.textContent).join(' / ')"), 5))
    ok(G, "after a failed log out the error screen stays (Try again and Log out still there, still signed in)",
       A.pg.locator('[data-act="profileRetry"]').is_visible() and A.pg.locator('[data-act="profileLogout"]').is_visible() and A.E("profileErr==='net' && !!user"))
    A.E("firebase.auth().signOut=window.__so")
    A.click('[data-act="profileRetry"]')
    ok(G, "after a failed log out, Try again recovers (home)", P.until(lambda: A.pg.locator(".home-online").count() and A.E("profileErr===null && !!account"), 10))
    # camera: refused link -> message AND listeners stopped AND recorded
    A.E("cam={code:'ZZZZ',v:2}; camListen()")
    ok(G, "refused camera link: message AND listeners stopped AND recorded",
       P.until(lambda: "camera link was refused" in A.pg.evaluate("()=>[...document.querySelectorAll('.toast')].map(t=>t.textContent).join(' / ')")
               and A.E("camRefs.length===0 && (window.dartsNetStats.errors||[]).some(e=>e.where==='cam' && /permission/i.test(e.code))"), 10))
    A.E("cam=null; camStop()")
    return A, globals().pop("_C")

def membership_part(br, ns):
    G = "S4"
    P.set_rules(ns, "final")
    O = P.Dev(br, "O", perms=True).open().auth("owner@example.com", "Ola Owner")
    B = P.Dev(br, "B").open().auth("player@example.com", "Ben Player")
    O.click(".home-online"); O.click('[data-act="onlineHostSetup"]')
    O.E("settings.game='501'; settings.legs=1; settings.sets=1; settings.players=['Ola Owner','Ben Player']; settings.bot=0; settings.teams='0'; settings.firstThrow='0'; setupStep=3; render()")
    O.click('[data-act="host"]'); code = P.until(lambda: O.E("online && !online.creating && online.code"), 15)
    P.until(lambda: P.admin("GET", f"games/{code}/presence/host", ns), 8)
    if O.pg.locator('.ov [data-act="closeDlg"]').count(): O.click('.ov [data-act="closeDlg"]')
    B.click(".home-online"); B.pg.fill("#joincode", code); B.click('[data-act="join"]'); P.until(lambda: B.E("dialog") == "join", 8)
    B.click('[data-act="confirmJoin"]'); P.until(lambda: O.pg.locator(".reqbar").count(), 8); O.click('.reqbar [data-req="allow"]')
    P.until(lambda: B.pg.locator('.ov [data-claim="1"]').is_visible(), 10); B.click('[data-claim="1"]'); B.click('[data-act="confirmJoin"]')
    buid = B.E("user.uid")
    ok(G, "setup: player joined seat 2", P.until(lambda: (P.admin("GET", f"games/{code}/claims/1", ns) or {}).get("uid") == buid, 8),
       (B.E("JSON.stringify([screen, dialog, !!online, joinState && joinState.mode])"), B.toasts(), O.pg.locator(".reqbar").count(), P.admin("GET", f"games/{code}/requests", ns), P.admin("GET", f"games/{code}/members", ns)))
    O.click('[data-act="share"]'); P.until(lambda: O.E("!!inviteKeys"), 8)
    O.click('[data-act="copyWatch"]'); slink = O.pg.evaluate("()=>navigator.clipboard.readText()").split(": ", 1)[1]
    O.click('.ov [data-act="closeDlg"]')
    F = P.Dev(br, "F").open(slink).auth("watch@example.com", "Fay Watch")
    ok(G, "setup: spectator watching", P.until(lambda: F.E("online && myRole==='spectator' && screen==='game'"), 10))
    O.click('[data-score="60"]'); time.sleep(1.5)
    ok(G, "spectator and owner: no permission errors during normal play",
       not F.E("(window.dartsNetStats.errors||[]).filter(e=>/permission/i.test(e.code)).map(e=>e.where)") and not O.E("(window.dartsNetStats.errors||[]).filter(e=>/permission/i.test(e.code)).map(e=>e.where)"),
       (F.E("JSON.stringify(window.dartsNetStats.errors||[])"), O.E("JSON.stringify(window.dartsNetStats.errors||[])")))
    # revoke the player's membership (as the rules see it)
    P.admin("DELETE", f"games/{code}/members/{buid}", ns)
    ok(G, "revoked membership: the player leaves the game with a message", P.until(lambda: B.E("!online") and f"no longer in game {code}" in B.toasts(), 10), B.toasts())
    time.sleep(1.5)
    ok(G, "revoked membership: spectator and owner stay in the game", F.E("!!online && online.code===%r && screen==='game'" % code) and O.E("!!online && online.code===%r" % code))
    # role-aware routing: a permission error of THIS game's listener ends it; one of another game never does
    F.E("gameListenErr('QQQQ','claims')({code:'PERMISSION_DENIED'})")
    ok(G, "a permission error from another game's listener is only recorded", F.E("!!online && online.code===%r" % code) and F.E("(window.dartsNetStats.errors||[]).some(e=>e.where==='claims')"))
    # same-game re-attach: an error callback of the previous attachment (older generation) never acts
    F.E("window.__old = gameListenErr(online.code,'claims',(()=>{ const g=listenGen; return ()=>g===listenGen })()); listen()")
    F.E("window.__old({code:'PERMISSION_DENIED'})"); time.sleep(0.5)
    ok(G, "same-game re-attach: an error from the previous attachment does not leave the game", F.E("!!online && online.code===%r && screen==='game'" % code))
    F.E("gameListenErr(online.code,'session/ended')({code:'PERMISSION_DENIED'})")
    ok(G, "a permission error from the current game's listener leaves it (error path, not only the members data path)", P.until(lambda: F.E("!online"), 5) and f"no longer in game {code}" in F.toasts())
    return O, B, F

def main():
    site = "/tmp/sec04-site"; os.makedirs(site, exist_ok=True)
    P.build_site(os.path.join(site, "new"), P.wt_src, "demo-darts-s4")
    srv = P.serve(site)
    devs = []
    with sync_playwright() as p:
        br = p.chromium.launch(executable_path=os.environ.get("CHROME", "/usr/bin/google-chrome"))
        try:
            devs += list(profile_part(br, "demo-darts-s4"))
            devs += list(membership_part(br, "demo-darts-s4"))
            P.set_rules("demo-darts-s4", "final")
            H = P.Dev(br, "H").open().auth("happy@example.com", "Hap Py"); devs.append(H)
            ok("S4", "happy path: sign-up reaches home, no error UI", H.pg.locator(".home-online").count() and H.E("profileErr===null") and not H.pg.locator("[role=alert]").count())
            errs = [e for d in devs for e in d.errs]
            ok("S4", "no JavaScript errors on any device", not errs, errs[:3])
        except Exception as e:
            import traceback; traceback.print_exc(); ok("S4", "run completed", False, e)
        br.close()
    srv.shutdown()
    fails = [r for r in R if r[1] != "PASS"]
    print(f"TOTAL {len(R)-len(fails)}/{len(R)} PASS"); sys.exit(1 if fails else 0)

if __name__ == "__main__":
    main()
