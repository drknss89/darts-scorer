#!/usr/bin/env python3
"""Online presence, leaving and forfeits (issue #33 part B). Emulators only.

  cd tests && npx firebase emulators:exec --config firebase.json --project demo-darts \
      --only database,auth "python3 forfeit/forfeit_client.py"

Reuses the Phase 2 harness. Checks: a seated guest marks itself online / away / gone; the scoreboard is told
(stepped away, lost connection, left) with a countdown, then can take the win in a 2-player game; a player can
forfeit from the menu; the result is a forfeit everywhere (screen, session record, career kept apart);
guests are told when the scoreboard is gone and can leave after the wait; nothing happens for players never seen online.
"""
import os, sys, json, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "phase2"))
import phase2_client as P
from playwright.sync_api import sync_playwright

ok = P.ok; NS = "demo-darts-ff"; G = "FF"
BAR = "#presbar:not([hidden])"

def bar(d): return d.pg.evaluate("()=>{const b=document.getElementById('presbar'); return b && !b.hidden ? b.textContent : ''}")

def setup(br):
    P.set_rules(NS, "final")
    O = P.Dev(br, "O", perms=True).open().auth("owner@example.com", "Ola Owner")
    B = P.Dev(br, "B").open().auth("player@example.com", "Ben Player")
    O.click(".home-online"); O.click('[data-act="onlineHostSetup"]')
    O.E("settings.game='501'; settings.legs=1; settings.sets=1; settings.players=['Ola Owner','Ben Player']; settings.bot=0; settings.teams='0'; settings.firstThrow='0'; setupStep=3; render()")
    O.click('[data-act="host"]'); code = P.until(lambda: O.E("online && !online.creating && online.code"), 15)
    P.until(lambda: P.admin("GET", f"games/{code}/presence/host", NS), 8)
    if O.pg.locator('.ov [data-act="closeDlg"]').count(): O.click('.ov [data-act="closeDlg"]')
    B.click(".home-online"); B.pg.fill("#joincode", code); B.click('[data-act="join"]'); P.until(lambda: B.E("dialog") == "join", 8)
    B.click('[data-act="confirmJoin"]'); P.until(lambda: O.pg.locator(".reqbar").count(), 8); O.click('.reqbar [data-req="allow"]')
    P.until(lambda: B.pg.locator('.ov [data-claim="1"]').is_visible(), 10); B.click('[data-claim="1"]'); B.click('[data-act="confirmJoin"]')
    buid = B.E("user.uid")
    ok(G, "setup: player joined seat 2", P.until(lambda: (P.admin("GET", f"games/{code}/claims/1", NS) or {}).get("uid") == buid, 8))
    for d in (O, B): d.E("PRES_WAIT=2500")
    return O, B, code, buid

def rematch(O, B):
    O.click('[data-act="rematch"]')
    if O.pg.locator('.ov [data-act="rematchGo"]').count(): O.click('.ov [data-act="rematchGo"]')
    return P.until(lambda: O.E("!match.over") and B.E("!match.over && screen==='game'"), 12)

def run(br):
    O, B, code, buid = setup(br)
    ouid = O.E("user.uid")
    pres = lambda u=None: P.admin("GET", f"games/{code}/presence/p/{u or buid}", NS)
    ov = lambda d: d.E("JSON.stringify(match.over && {t:match.over.type, w:match.over.winner, f:match.over.forfeit})")
    isff = lambda d, w, p, why: json.loads(d.E("JSON.stringify(match.over && {t:match.over.type, w:match.over.winner, f:match.over.forfeit})") or "null") == {"t": "match", "w": w, "f": {"p": p, "why": why}}
    claim = lambda d: d.pg.locator('#presbar [data-pact="claim"]')
    ok(G, "a seated guest marks itself online", P.until(lambda: (pres() or {}).get("st") == "on", 8), pres())
    ok(G, "the scoreboard's owner marks itself online too", P.until(lambda: (pres(ouid) or {}).get("st") == "on", 8), pres(ouid))
    time.sleep(1)
    ok(G, "all here: no notice on either device", not bar(O) and not bar(B), (bar(O), bar(B)))
    # --- guest steps away: buttons straight away, then automatic ---
    B.click('[data-act="quit"]'); B.click('[data-act="toSetup"]')
    ok(G, "Leave (resume later) marks the guest 'away'", P.until(lambda: (pres() or {}).get("st") == "away", 8), pres())
    ok(G, "stepped away: countdown to a forfeit win with Take the win now / Keep waiting straight away",
       P.until(lambda: "stepped away · you win by forfeit in" in bar(O) and claim(O).is_visible() and O.pg.locator('#presbar [data-pact="wait"]').is_visible(), 6), bar(O))
    O.axe("presence notice", "#presbar")
    time.sleep(1.2); O.click('#presbar [data-pact="wait"]')
    ok(G, "Keep waiting restarts the countdown (no win yet)", "0:03" in bar(O) or "0:02" in bar(O), bar(O))
    B.E(f"enterGame({code!r}, 'player')")
    ok(G, "rejoining: online again and the notice clears", P.until(lambda: (pres() or {}).get("st") == "on" and not bar(O), 10), (pres(), bar(O)))
    ok(G, "the game carried on (no forfeit)", O.E("!match.over"))
    # --- guest loses connection: no buttons until the wait is over, never automatic ---
    B.E("firebase.database().goOffline()")
    ok(G, "a dropped connection: the server marks the guest 'lost'", P.until(lambda: (pres() or {}).get("st") == "lost", 8), pres())
    ok(G, "lost connection: countdown, no buttons yet", P.until(lambda: "lost connection · waiting" in bar(O), 6) and not claim(O).count(), bar(O))
    ok(G, "after the wait: Take the win / Keep waiting", P.until(lambda: claim(O).is_visible(), 8), bar(O))
    time.sleep(1.5)
    ok(G, "lost connection is never taken automatically", O.E("!match.over"))
    O.click('#presbar [data-pact="wait"]')
    ok(G, "Keep waiting: buttons go until the next wait is over", not claim(O).count() and "lost connection · waiting" in bar(O), bar(O))
    P.until(lambda: claim(O).is_visible(), 8); O.click('#presbar [data-pact="claim"]'); O.click('.ov [data-act="doConfirm"]')
    ok(G, "Take the win: a win by forfeit (lost connection)", P.until(lambda: isff(O, 0, 1, "disconnect"), 8), ov(O))
    ok(G, "the result screen says so", P.until(lambda: "wins by forfeit" in O.pg.locator(".ov").inner_text() and "lost connection" in O.pg.locator(".ov").inner_text(), 5))
    sg = lambda: P.admin("GET", f"games/{code}/session/games", NS) or {}
    rec = P.until(lambda: next((json.loads(v) if isinstance(v, str) else v for v in sg().values()), None), 8)
    ok(G, "session record: result names the forfeit; every player's raw marked forfeit",
       bool(rec) and rec.get("forfeit", {}).get("why") == "disconnect" and "won by forfeit" in rec.get("result", "") and all(p["raw"].get("forfeit") for p in rec["players"]),
       rec and (rec.get("result"), rec.get("forfeit")))
    B.E("firebase.database().goOnline()")
    ok(G, "the guest, back online, sees the same result", P.until(lambda: ov(B) == ov(O), 10), (ov(B), ov(O)))
    # --- stepped away and never came back: automatic win ---
    rematch(O, B)
    B.click('[data-act="quit"]'); B.click('[data-act="toSetup"]')
    ok(G, "stepped away until 0: the win is taken automatically", P.until(lambda: isff(O, 0, 1, "away"), 10), (ov(O), bar(O)))
    B.E(f"enterGame({code!r}, 'player')"); P.until(lambda: B.E("screen") == "game", 10)
    # --- forfeit from the menu (guest) ---
    rematch(O, B)
    B.click('[data-act="quit"]')
    ok(G, "menu offers 'Forfeit this match' to a seated player", B.pg.locator('.ov [data-act="forfeitAsk"]').is_visible())
    B.click('[data-act="forfeitAsk"]'); B.click('.ov [data-act="doConfirm"]')
    ok(G, "guest forfeit: the scoreboard ends the match, the other side wins", P.until(lambda: isff(O, 0, 1, "forfeit"), 10), ov(O))
    ok(G, "guest forfeit: the guest sees the same", P.until(lambda: ov(B) == ov(O), 8))
    rematch(O, B)
    r0 = P.admin("GET", f"games/{code}/state/rev", NS)
    B.E("gBuf=[{act:'forfeit', i:'0'}]; sendIntent(1)"); time.sleep(2)
    ok(G, "a guest can't forfeit the other player's side (refused, nothing written)", O.E("!match.over") and P.admin("GET", f"games/{code}/state/rev", NS) == r0)
    # --- the HOST steps away: the guest can take the win too ---
    O.click('[data-act="quit"]'); O.click('[data-act="toSetup"]')
    ok(G, "host steps away: marked 'away'", P.until(lambda: (pres(ouid) or {}).get("st") == "away", 8), pres(ouid))
    ok(G, "guest: 'Ola stepped away · you win by forfeit in' with Take the win now", P.until(lambda: "stepped away · you win by forfeit in" in bar(B) and claim(B).is_visible(), 8), bar(B))
    B.click('#presbar [data-pact="claim"]'); B.click('.ov [data-act="doConfirm"]')
    ok(G, "guest takes the win: claim stored for the scoreboard", P.until(lambda: (P.admin("GET", f"games/{code}/ffclaim", NS) or {}).get("uid") == buid, 8), P.admin("GET", f"games/{code}/ffclaim", NS))
    ok(G, "guest sees the win by forfeit at once", P.until(lambda: isff(B, 1, 0, "away"), 6), ov(B))
    hist = lambda: P.admin("GET", f"users/{buid}/history", NS) or {}
    ok(G, "the guest's own stats are saved now (the scoreboard may never come back)", P.until(lambda: any("-ff-" in k for k in hist()), 10), list(hist()))
    O.E(f"rejoinCode({code!r})")
    ok(G, "the scoreboard comes back and records the forfeit; the claim is cleared",
       P.until(lambda: O.E("!!online && online.host") and isff(O, 1, 0, "away") and P.admin("GET", f"games/{code}/ffclaim", NS) is None, 12), (ov(O), P.admin("GET", f"games/{code}/ffclaim", NS)))
    # --- the host loses connection: the guest waits 2 minutes (server time), then can take the win ---
    rematch(O, B)
    O.E("firebase.database().goOffline()")
    ok(G, "host drops: marked 'lost' by the server", P.until(lambda: (pres(ouid) or {}).get("st") == "lost", 8), pres(ouid))
    ok(G, "guest: 'lost connection · waiting', no buttons", P.until(lambda: "lost connection · waiting" in bar(B), 8) and not claim(B).count(), bar(B))
    B.E("updateSeatWatch()"); time.sleep(4)
    ok(G, "guest can't claim before 2 minutes of server time (rules)", B.E("PRES_WAIT=0, 1") and P.until(lambda: claim(B).is_visible(), 6) and True, bar(B))
    B.click('#presbar [data-pact="claim"]'); B.click('.ov [data-act="doConfirm"]'); time.sleep(1.5)
    ok(G, "…the early claim is refused and the match carries on", P.admin("GET", f"games/{code}/ffclaim", NS) is None and B.E("!match.over"), (P.admin("GET", f"games/{code}/ffclaim", NS), ov(B)))
    B.E("PRES_WAIT=2500")
    p0 = pres(ouid); P.admin("PUT", f"games/{code}/presence/p/{ouid}", NS, json.dumps({"st": "lost", "t": p0["t"] - 130000}).encode())
    ok(G, "after 2 minutes of server time: Take the win", P.until(lambda: claim(B).is_visible(), 10), bar(B))
    B.click('#presbar [data-pact="claim"]'); B.click('.ov [data-act="doConfirm"]')
    ok(G, "guest takes the win (lost connection)", P.until(lambda: isff(B, 1, 0, "disconnect") and (P.admin("GET", f"games/{code}/ffclaim", NS) or {}).get("why") == "disconnect", 8), ov(B))
    O.E("firebase.database().goOnline()")
    ok(G, "the scoreboard reconnects and records it", P.until(lambda: isff(O, 1, 0, "disconnect") and P.admin("GET", f"games/{code}/ffclaim", NS) is None, 12), ov(O))
    # --- career keeps forfeits apart ---
    c = json.loads(O.E("JSON.stringify(mergeCareer(null,[{game:'501',won:true,forfeit:true},{game:'501',won:false,forfeit:true},{game:'501',won:true}]))"))
    ok(G, "career: forfeits counted apart from matches and wins", c.get("matches") == 1 and c.get("wins") == 1 and c.get("ffWins") == 1 and c.get("ffLosses") == 1 and c["games"]["501"].get("played") == 1, c)
    ok(G, "career rows show 'Forfeits 1 won · 1 lost'", O.E("JSON.stringify(careerRows(mergeCareer(null,[{game:'501',won:true,forfeit:true},{game:'501',won:false,forfeit:true}])))").count("Forfeits") == 1)
    # --- a player never seen online (older app / older rules) triggers nothing ---
    rematch(O, B)
    O.E("seatWatch={}"); P.admin("DELETE", f"games/{code}/presence/p/{buid}", NS); time.sleep(1.5)
    ok(G, "a seat never seen online gets no notice", not bar(O), bar(O))
    B.E("stopMyPresence('remove'); startMyPresence()"); P.until(lambda: (pres() or {}).get("st") == "on", 8); time.sleep(1)
    # --- full leave: 'left the match', automatic at 0 ---
    B.E(f"leaveNow({code!r}, 0)")
    ok(G, "a guest who leaves the game: 'left the match · you win by forfeit in' with Take the win now",
       P.until(lambda: "left the match · you win by forfeit in" in bar(O) and claim(O).is_visible(), 8), bar(O))
    ok(G, "…and at 0 the win is taken automatically", P.until(lambda: isff(O, 0, 1, "left"), 10), ov(O))
    errs = [e for d in (O, B) for e in d.errs]
    ok(G, "no JavaScript errors", not errs, errs[:3])

def main():
    site = "/tmp/ff-site"; os.makedirs(site, exist_ok=True)
    P.build_site(os.path.join(site, "new"), P.wt_src, NS)
    srv = P.serve(site)
    with sync_playwright() as p:
        br = p.chromium.launch(executable_path=os.environ.get("CHROME", "/usr/bin/google-chrome"))
        try: run(br)
        finally: br.close(); srv.shutdown()
    fails = [r for r in P.R if r[1] != "PASS"]
    print(f"TOTAL {len(P.R)-len(fails)}/{len(P.R)} PASS"); sys.exit(1 if fails else 0)

if __name__ == "__main__":
    main()
