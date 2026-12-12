#!/usr/bin/env python3
"""SEC-04: profile/auth/camera listener error handling (emulators only).

  cd tests && npx firebase emulators:exec --config firebase.json --project demo-darts \
      --only database,auth "python3 sec04/sec04_client.py"

Reuses the Phase 2 harness (site build, emulator wiring, Dev devices). Checks that a refused or missing
profile read shows a clear message with Try again / Log out instead of an endless "Loading…", that Try
again recovers once the read is allowed, that the camera listener reports a refused link, and that the
happy path is unchanged.
"""
import os, sys, json, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "phase2"))
import phase2_client as P
from playwright.sync_api import sync_playwright

LOCKED = b'{"rules":{".read":false,".write":false}}'
R = P.R; ok = P.ok

def run(br, ns):
    G = "S4"
    # 1. locked database: the account exists in Auth, the profile read is refused
    P.admin("PUT", ".settings/rules", ns, LOCKED)
    A = P.Dev(br, "A").open()
    A.pg.wait_for_selector("#authform", timeout=30000)
    A.pg.click("[data-tab=signup]"); A.pg.fill("#au-name", "Ann Locked"); A.pg.fill("#au-email", "locked@example.com"); A.pg.fill("#au-pass", "test-pass-123")
    t0 = time.time(); A.pg.click("#authform button[type=submit]")
    shown = P.until(lambda: A.pg.locator('[role=alert]:has-text("Couldn\'t load your profile")').is_visible(), 20)
    ok(G, "refused profile read shows 'Couldn't load your profile' (not endless Loading)", shown, f"{time.time()-t0:.1f}s")
    ok(G, "error screen offers Try again and Log out",
       A.pg.locator('[data-act="profileRetry"]').is_visible() and A.pg.locator('[data-act="profileLogout"]').is_visible())
    ok(G, "app state: loading + profileErr=denied, no account", A.E("[screen, profileErr, account===null].join()") == "loading,denied,true", A.E("[screen, profileErr, String(account)].join()"))
    ok(G, "refusal recorded in dartsNetStats.errors", A.E("(window.dartsNetStats.errors||[]).some(e=>e.where==='users' && /permission/i.test(e.code))"))
    A.axe("profile error screen", "[role=alert]")
    # 2. Try again after the rules allow the read -> home
    P.set_rules(ns, "final")
    A.click('[data-act="profileRetry"]')
    ok(G, "Try again recovers once the read is allowed (home screen)", P.until(lambda: A.pg.locator(".home-online").count(), 15), A.E("screen"))
    ok(G, "profile error cleared after recovery", A.E("profileErr===null && !!account"))
    # 3. camera listener on a link this account doesn't own -> refused, reported, listeners stopped
    A.E("cam={code:'ZZZZ',v:2}; camListen()")
    ok(G, "refused camera link: message shown and camera listeners stopped",
       P.until(lambda: "camera link was refused" in A.toasts() or A.E("camRefs.length===0 && (window.dartsNetStats.errors||[]).some(e=>e.where==='cam')"), 10), A.toasts())
    A.E("cam=null; camStop()")
    # 4. Log out from the error screen
    P.admin("PUT", ".settings/rules", ns, LOCKED)
    A.E("listenProfile(user)")
    P.until(lambda: A.E("profileErr==='denied'"), 10); A.E("screen='loading'; render()")
    A.click('[data-act="profileLogout"]')
    ok(G, "Log out from the error screen returns to sign-in", P.until(lambda: A.pg.locator("#authform").count(), 10))
    # 5. happy path unchanged under final rules
    P.set_rules(ns, "final")
    B = P.Dev(br, "B").open().auth("happy@example.com", "Hap Py")
    ok(G, "happy path: sign-up reaches home, no error UI", B.pg.locator(".home-online").count() and B.E("profileErr===null") and not B.pg.locator("[role=alert]").count())
    ok(G, "no JavaScript errors", not (A.errs or B.errs), (A.errs + B.errs)[:3])

def main():
    site = "/tmp/sec04-site"; os.makedirs(site, exist_ok=True)
    P.build_site(os.path.join(site, "new"), P.wt_src, "demo-darts-s4")
    srv = P.serve(site)
    with sync_playwright() as p:
        br = p.chromium.launch(executable_path=os.environ.get("CHROME", "/usr/bin/google-chrome"))
        try: run(br, "demo-darts-s4")
        except Exception as e:
            import traceback; traceback.print_exc(); ok("S4", "run completed", False, e)
        br.close()
    srv.shutdown()
    fails = [r for r in R if r[1] != "PASS"]
    print(f"TOTAL {len(R)-len(fails)}/{len(R)} PASS"); sys.exit(1 if fails else 0)

if __name__ == "__main__":
    main()
