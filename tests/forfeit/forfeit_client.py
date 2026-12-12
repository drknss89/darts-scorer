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

def run(br):
    O, B, code, buid = setup(br)
    pres = lambda: P.admin("GET", f"games/{code}/presence/p/{buid}", NS)
    ok(G, "a seated guest marks itself online", P.until(lambda: (pres() or {}).get("st") == "on", 8), pres())
    ok(G, "the scoreboard never writes a player-presence entry for itself", not P.admin("GET", f"games/{code}/presence/p/{O.E('user.uid')}", NS))
    time.sleep(1)
    ok(G, "all here: no notice on either device", not bar(O) and not bar(B), (bar(O), bar(B)))
    # --- step away (Leave match, resume later) ---
    B.click('[data-act="quit"]'); B.click('[data-act="toSetup"]')
    ok(G, "Leave (resume later) marks the guest 'away'", P.until(lambda: (pres() or {}).get("st") == "away", 8), pres())
    ok(G, "scoreboard: 'stepped away · waiting' with a countdown", P.until(lambda: "stepped away · waiting" in bar(O), 6), bar(O))
    ok(G, "no Take the win during the countdown", not O.pg.locator('#presbar [data-pact="claim"]').count())
    ok(G, "after the wait: Take the win and Keep waiting", P.until(lambda: O.pg.locator('#presbar [data-pact="claim"]').is_visible(), 8) and O.pg.locator('#presbar [data-pact="wait"]').is_visible(), bar(O))
    O.axe("presence notice", "#presbar")
    O.click('#presbar [data-pact="wait"]')
    ok(G, "Keep waiting hides the notice", P.until(lambda: not bar(O), 4), bar(O))
    # --- back again ---
    B.E(f"enterGame({code!r}, 'player')")
    ok(G, "rejoining marks the guest online again", P.until(lambda: (pres() or {}).get("st") == "on" and B.E("screen") == "game", 10), (pres(), B.E("screen")))
    time.sleep(1)
    ok(G, "back again: no notice", not bar(O), bar(O))
    # --- dropped connection ---
    B.E("firebase.database().goOffline()")
    ok(G, "a dropped connection removes the entry (server side)", P.until(lambda: pres() is None, 8), pres())
    ok(G, "scoreboard: 'lost connection · waiting'", P.until(lambda: "lost connection · waiting" in bar(O), 6), bar(O))
    ok(G, "after the wait: Take the win", P.until(lambda: O.pg.locator('#presbar [data-pact="claim"]').is_visible(), 8), bar(O))
    O.click('#presbar [data-pact="claim"]'); O.click('.ov [data-act="doConfirm"]')
    ov = lambda d: d.E("JSON.stringify(match.over && {t:match.over.type, w:match.over.winner, f:match.over.forfeit})")
    ok(G, "Take the win: the match ends, a win by forfeit (lost connection)", P.until(lambda: json.loads(ov(O) or "null") == {"t": "match", "w": 0, "f": {"p": 1, "why": "disconnect"}}, 8), ov(O))
    ok(G, "the result screen says so", P.until(lambda: "wins by forfeit" in O.pg.locator(".ov").inner_text() and "lost connection" in O.pg.locator(".ov").inner_text(), 5))
    sg = lambda: P.admin("GET", f"games/{code}/session/games", NS) or {}
    rec = P.until(lambda: next((json.loads(v) if isinstance(v, str) else v for v in sg().values()), None), 8)
    ok(G, "session record: result names the forfeit; every player's raw marked forfeit",
       bool(rec) and rec.get("forfeit", {}).get("why") == "disconnect" and "won by forfeit" in rec.get("result", "") and all(p["raw"].get("forfeit") for p in rec["players"]),
       rec and (rec.get("result"), rec.get("forfeit")))
    B.E("firebase.database().goOnline()")
    ok(G, "the guest, back online, sees the same result", P.until(lambda: ov(B) == ov(O), 10), (ov(B), ov(O)))
    # --- forfeit from the menu (guest) ---
    O.click('[data-act="rematch"]')
    if O.pg.locator('.ov [data-act="rematchGo"]').count(): O.click('.ov [data-act="rematchGo"]')
    P.until(lambda: O.E("!match.over") and B.E("!match.over"), 10)
    B.click('[data-act="quit"]')
    ok(G, "menu offers 'Forfeit this match' to a seated player", B.pg.locator('.ov [data-act="forfeitAsk"]').is_visible())
    B.click('[data-act="forfeitAsk"]'); B.click('.ov [data-act="doConfirm"]')
    ok(G, "guest forfeit: the scoreboard ends the match, the other side wins", P.until(lambda: json.loads(ov(O) or "null") == {"t": "match", "w": 0, "f": {"p": 1, "why": "forfeit"}}, 10), ov(O))
    ok(G, "guest forfeit: the guest sees the same", P.until(lambda: ov(B) == ov(O), 8))
    # a forged forfeit for someone else's side is refused by the scoreboard
    O.click('[data-act="rematch"]')
    if O.pg.locator('.ov [data-act="rematchGo"]').count(): O.click('.ov [data-act="rematchGo"]')
    P.until(lambda: O.E("!match.over") and B.E("!match.over"), 10)
    r0 = P.admin("GET", f"games/{code}/state/rev", NS)
    B.E("gBuf=[{act:'forfeit', i:'0'}]; sendIntent(1)"); time.sleep(2)
    ok(G, "a guest can't forfeit the other player's side (refused, nothing written)", O.E("!match.over") and P.admin("GET", f"games/{code}/state/rev", NS) == r0)
    # --- career keeps forfeits apart ---
    c = json.loads(O.E("JSON.stringify(mergeCareer(null,[{game:'501',won:true,forfeit:true},{game:'501',won:false,forfeit:true},{game:'501',won:true}]))"))
    ok(G, "career: forfeits counted apart from matches and wins", c.get("matches") == 1 and c.get("wins") == 1 and c.get("ffWins") == 1 and c.get("ffLosses") == 1 and c["games"]["501"].get("played") == 1, c)
    ok(G, "career rows show 'Forfeits 1 won · 1 lost'", O.E("JSON.stringify(careerRows(mergeCareer(null,[{game:'501',won:true,forfeit:true},{game:'501',won:false,forfeit:true}])))").count("Forfeits") == 1)
    # --- the scoreboard is gone (guest view) ---
    O.E("firebase.database().goOffline()")
    ok(G, "guest: 'The scoreboard lost connection · waiting'", P.until(lambda: "scoreboard lost connection" in bar(B), 8), bar(B))
    ok(G, "guest: after the wait, Leave game (no Take the win)", P.until(lambda: B.pg.locator('#presbar [data-pact="leave"]').is_visible(), 8) and not B.pg.locator('#presbar [data-pact="claim"]').count(), bar(B))
    O.E("firebase.database().goOnline()")
    ok(G, "scoreboard back: the guest's notice clears", P.until(lambda: not bar(B), 10), bar(B))
    # --- a player never seen online (older app / older rules) triggers nothing ---
    O.E("seatWatch={}; playerPres={}; updateSeatWatch(); render()"); time.sleep(0.8)
    P.admin("DELETE", f"games/{code}/presence/p/{buid}", NS); time.sleep(1.5)
    O.E("seatWatch={}; playerPres={}; updateSeatWatch(); render()"); time.sleep(0.8)
    ok(G, "a seat never seen online gets no notice", not bar(O), bar(O))
    # --- full leave: claim released -> 'left the match', Take the win straight away ---
    B.E(f"enterGame({code!r}, 'player')"); P.until(lambda: (pres() or {}).get("st") == "on", 10); time.sleep(1)
    B.E(f"leaveNow({code!r}, 0)")
    ok(G, "a player who leaves the game: 'left the match' with Take the win straight away",
       P.until(lambda: "left the match" in bar(O) and O.pg.locator('#presbar [data-pact="claim"]').is_visible(), 8), bar(O))
    ok(G, "leaving removes the player's presence entry", P.until(lambda: pres() is None, 6), pres())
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
