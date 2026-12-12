#!/usr/bin/env python3
"""Online presence, leaving and forfeits (issue #33 part B). Emulators only.

  cd tests && npx firebase emulators:exec --config firebase.json --project demo-darts \
      --only database,auth "python3 forfeit/forfeit_client.py"

Reuses the Phase 2 harness. Checks: a seated guest marks itself online / away / gone; the scoreboard is told
(stepped away, lost connection, left) with a countdown, then can take the win in a 2-player game; a player can
forfeit from the menu; the result is a forfeit everywhere (screen, session record, career kept apart);
guests are told when the scoreboard is gone and can leave after the wait; nothing happens for players never seen online.
"""
import os, sys, json, time, subprocess
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "phase2"))
import phase2_client as P
from playwright.sync_api import sync_playwright

ok = P.ok; NS = "demo-darts-ff"; G = "FF"; DEVS = []
BAR = "#presbar:not([hidden])"

def bar(d): return d.pg.evaluate("()=>{const b=document.getElementById('presbar'); return b && !b.hidden ? b.textContent : ''}")

def setup(br, rules="final", opath="new", bpath="new", tag=""):
    if rules is None: pass                      # keep the rules and the games already there (two games at once)
    elif rules == "final": P.set_rules(NS, "final")
    else: P.admin("PUT", ".settings/rules", NS, rules); P.admin("PUT", "", NS, b"null")
    O = P.Dev(br, "O" + tag, path=opath, perms=True).open().auth(f"owner{tag}@example.com", "Ola Owner")
    B = P.Dev(br, "B" + tag, path=bpath).open().auth(f"player{tag}@example.com", "Ben Player")
    DEVS.extend([O, B])
    O.click(".home-online"); O.click('[data-act="onlineHostSetup"]')
    O.E("settings.game='501'; settings.legs=1; settings.sets=1; settings.players=['Ola Owner','Ben Player']; settings.bot=0; settings.teams='0'; settings.firstThrow='0'; setupStep=3; render()")
    O.click('[data-act="host"]'); code = P.until(lambda: O.E("online && !online.creating && online.code"), 15)
    P.until(lambda: P.admin("GET", f"games/{code}/presence/host", NS), 8)
    if O.pg.locator('.ov [data-act="closeDlg"]').count(): O.click('.ov [data-act="closeDlg"]')
    B.click(".home-online"); B.pg.fill("#joincode", code); B.click('[data-act="join"]'); P.until(lambda: B.E("dialog") == "join", 8)
    B.click('[data-act="confirmJoin"]'); P.until(lambda: O.pg.locator(".reqbar").count(), 8); O.click('.reqbar [data-req="allow"]')
    P.until(lambda: B.pg.locator('.ov [data-claim="1"]').is_visible(), 10); B.click('[data-claim="1"]'); B.click('[data-act="confirmJoin"]')
    buid = B.E("user.uid")
    ok(G, f"setup{tag}: player joined seat 2", P.until(lambda: (P.admin("GET", f"games/{code}/claims/1", NS) or {}).get("uid") == buid, 8))
    for d in (O, B):
        try: d.E("PRES_WAIT=2500")
        except Exception: pass
    return O, B, code, buid

def rematch(O, B):
    O.click('[data-act="rematch"]')
    if O.pg.locator('.ov [data-act="rematchGo"]').count(): O.click('.ov [data-act="rematchGo"]')
    def go():   # a guest on this version is asked first ("Play again")
        if O.E("!match.over") and B.E("!match.over && screen==='game'"): return True
        try:
            if B.pg.locator('.ov [data-act="again"]').is_visible(): B.click('.ov [data-act="again"]')
        except Exception: pass
        return False
    return P.until(go, 15)

def run(br):
    O, B, code, buid = setup(br)
    ouid = O.E("user.uid")
    dev = lambda d: d.pg.evaluate("()=>localStorage.getItem('dartsScorer.device')")
    bdev, odev = dev(B), dev(O)
    pres = lambda u=None: P.admin("GET", f"games/{code}/presence/p/{u or buid}/{odev if u == ouid else bdev}", NS)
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
    ok(G, "home after leaving: one 'Resume online match' card, no offline 'Resume match'",
       B.pg.locator('[data-act="rejoin"]', has_text="Resume online match").is_visible() and not B.pg.locator('[data-act="resume"]').count(),
       B.pg.locator(".home-continue").inner_text() if B.pg.locator(".home-continue").count() else "")
    B.click('[data-act="rejoin"]')
    ok(G, "rejoining: online again and the notice clears", P.until(lambda: (pres() or {}).get("st") == "on" and not bar(O), 10), (pres(), bar(O)))
    ok(G, "the game carried on (no forfeit)", O.E("!match.over"))
    # --- airplane mode: the connection stays 'open' but the device goes silent; the heartbeat going stale counts as lost ---
    ok(G, "this version marks its presence as refreshing (hb)", (pres() or {}).get("hb") is True, pres())
    B.E("clearInterval(myBeat)"); p1 = pres()
    P.admin("PUT", f"games/{code}/presence/p/{buid}/{bdev}", NS, json.dumps({"st": "on", "t": p1["t"] - 65000, "hb": True}).encode()); time.sleep(5)
    ok(G, "a beat held back ~1 minute (hidden-tab throttling) is not counted as lost", not bar(O), bar(O))
    P.admin("PUT", f"games/{code}/presence/p/{buid}/{bdev}", NS, json.dumps({"st": "on", "t": p1["t"] - 600000}).encode()); time.sleep(5)
    ok(G, "a stale 'on' without hb (older app, writes once) is never counted as lost", not bar(O), bar(O))
    P.admin("PUT", f"games/{code}/presence/p/{buid}/{bdev}", NS, json.dumps({"st": "on", "t": p1["t"] - 90000, "hb": True}).encode())
    ok(G, "silent device (hb, heartbeat stale, still 'on'): counted as lost connection within a few seconds", P.until(lambda: "lost connection" in bar(O) or "disconnected for" in bar(O), 10), bar(O))
    B.E("Object.defineProperty(document,'hidden',{configurable:true,get:()=>false}); document.dispatchEvent(new Event('visibilitychange'))")
    ok(G, "back to the tab: presence refreshed at once (no wait for the next beat), the notice clears", P.until(lambda: not bar(O) and (pres() or {}).get("t", 0) > p1["t"], 8), (bar(O), pres()))
    B.E("stopMyPresence('remove'); startMyPresence()")
    ok(G, "heartbeat back: the notice clears", P.until(lambda: not bar(O), 10), bar(O))
    P.until(lambda: (pres() or {}).get("st") == "on", 8)
    B.E("clearInterval(myBeat)"); time.sleep(1); t_on = pres()["t"]   # no beat in between: the last-seen time is known exactly
    # --- guest loses connection: no buttons until the wait is over, never automatic ---
    B.E("firebase.database().goOffline()")
    ok(G, "a dropped connection: the server marks the guest 'lost', keeping exactly the last-seen time", P.until(lambda: (pres() or {}).get("st") == "lost", 8) and pres()["t"] == t_on and pres().get("hb") is True, (pres(), t_on))
    ok(G, "lost connection: countdown, no buttons yet", P.until(lambda: "lost connection · waiting" in bar(O), 6) and not claim(O).count(), bar(O))
    ok(G, "after the wait: Take the win / Keep waiting", P.until(lambda: claim(O).is_visible(), 8), bar(O))
    time.sleep(1.5)
    ok(G, "lost connection is never taken automatically", O.E("!match.over"))
    O.click('#presbar [data-pact="wait"]')
    ok(G, "Keep waiting: buttons go until the next wait is over", not claim(O).count() and "lost connection · waiting" in bar(O), bar(O))
    P.until(lambda: claim(O).is_visible(), 8); O.click('#presbar [data-pact="claim"]'); O.click('.ov [data-act="doConfirm"]')
    ok(G, "Take the win: a win by forfeit (lost connection)", P.until(lambda: isff(O, 0, 1, "disconnect"), 8), ov(O))
    rrow = O.E("(()=>{const r=buildRecord(match), d=document.createElement('div'); d.innerHTML=reportHtml([r], null, null); const rows=[...d.querySelectorAll('tr[bgcolor=\"#fff5f5\"]')].map(t=>[...t.cells].map(c=>c.textContent.trim())); return JSON.stringify({rows, result:r.result});})()")
    rrow = json.loads(rrow)
    ok(G, "match report: exactly one red 'Forfeit' row, with the exact result", rrow["rows"] == [["1", "Forfeit", rrow["result"]]] and rrow["result"] == "Ola Owner won by forfeit (Ben Player lost connection)", rrow)
    ok(G, "the result screen says so", P.until(lambda: "wins by forfeit" in O.pg.locator(".ov").inner_text() and "lost connection" in O.pg.locator(".ov").inner_text(), 5))
    sg = lambda: P.admin("GET", f"games/{code}/session/games", NS) or {}
    rec = P.until(lambda: next((json.loads(v) if isinstance(v, str) else v for v in sg().values()), None), 8)
    ok(G, "session record: result names the forfeit; every player's raw marked forfeit",
       bool(rec) and rec.get("forfeit", {}).get("why") == "disconnect" and "won by forfeit" in rec.get("result", "") and all(p["raw"].get("forfeit") for p in rec["players"]),
       rec and (rec.get("result"), rec.get("forfeit")))
    B.E("firebase.database().goOnline()")
    ok(G, "the guest, back online, sees the same result", P.until(lambda: ov(B) == ov(O), 10), (ov(B), ov(O)))
    ok(G, "reconnect: presence 'on' again with hb and a fresh last-seen time", P.until(lambda: (pres() or {}).get("st") == "on" and pres().get("hb") is True and pres()["t"] > t_on, 8), pres())
    ok(G, "guest's end screen after the scoreboard took the win: no Undo it can't use", P.until(lambda: B.pg.locator('.ov [data-act="leaveSafe"]').is_visible(), 6) and not B.pg.locator('.ov [data-act="undo"]').count())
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
    ok(G, "guest's end-of-match screen: Play again and Leave game, no Rematch",
       P.until(lambda: B.pg.locator('.ov [data-act="leaveSafe"]').is_visible() and B.pg.locator('.ov [data-act="again"]').is_visible(), 6) and not B.pg.locator('.ov [data-act="rematch"]').count(), B.pg.locator('.ov').inner_text() if B.pg.locator('.ov').count() else "")
    ok(G, "scoreboard's end-of-match screen still has Rematch", O.pg.locator('.ov [data-act="rematch"]').is_visible())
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
    p0 = pres(ouid); P.admin("PUT", f"games/{code}/presence/p/{ouid}/{odev}", NS, json.dumps({"st": "lost", "t": p0["t"] - 130000}).encode())
    ok(G, "after 2 minutes of server time: Take the win", P.until(lambda: claim(B).is_visible(), 10), bar(B))
    B.click('#presbar [data-pact="claim"]'); B.click('.ov [data-act="doConfirm"]')
    ok(G, "guest takes the win (lost connection)", P.until(lambda: isff(B, 1, 0, "disconnect") and (P.admin("GET", f"games/{code}/ffclaim", NS) or {}).get("why") == "disconnect", 8), ov(B))
    O.E("firebase.database().goOnline()")
    ok(G, "the scoreboard reconnects and records it", P.until(lambda: isff(O, 1, 0, "disconnect") and P.admin("GET", f"games/{code}/ffclaim", NS) is None, 12), ov(O))
    # --- the scoreboard's claim is cleared in the same write as the state that records it ---
    ok(G, "no claim left behind after the scoreboard recorded it", P.admin("GET", f"games/{code}/ffclaim", NS) is None)
    # --- a second device of the same account dropping never makes the seat 'lost' ---
    rematch(O, B)
    P.admin("PUT", f"games/{code}/presence/p/{buid}/otherphone", NS, json.dumps({"st": "lost", "t": int(time.time()*1000) - 999999}).encode()); time.sleep(1.5)
    ok(G, "same account, other device 'lost': no notice (only the device holding the seat counts)", not bar(O), bar(O))
    # --- confirmation, then the player comes back before the tap: nothing happens ---
    B.click('[data-act="quit"]'); B.click('[data-act="toSetup"]')
    P.until(lambda: claim(O).is_visible(), 8); O.E("PRES_WAIT=600000")
    O.click('#presbar [data-pact="claim"]')
    B.E(f"enterGame({code!r}, 'player')"); P.until(lambda: (pres() or {}).get("st") == "on", 10); time.sleep(1)
    O.click('.ov [data-act="doConfirm"]'); time.sleep(1)
    ok(G, "absence is checked again after the confirmation: player back, no forfeit", O.E("!match.over"), (ov(O), O.toasts()))
    O.E("PRES_WAIT=2500")
    # --- the owner leaving the game keeps its seat: the guest sees 'stepped away' ---
    O.E(f"leaveNow({code!r}, 0)")
    ok(G, "owner leaves the game: seat kept, marked away", P.until(lambda: (pres(ouid) or {}).get("st") == "away" and (P.admin("GET", f"games/{code}/claims/0", NS) or {}).get("uid") == ouid, 8), (pres(ouid), P.admin("GET", f"games/{code}/claims/0", NS)))
    ok(G, "guest: stepped away, then the win is taken automatically", P.until(lambda: isff(B, 1, 0, "away"), 12), (ov(B), bar(B)))
    ok(G, "the claimed win is saved to the guest's history under a fixed key", P.until(lambda: len([k for k in hist() if "-ff-" in k]) == 3, 10), list(hist()))
    O.E(f"rejoinCode({code!r})"); P.until(lambda: O.E("!!online && online.host") and isff(O, 1, 0, "away"), 12)
    # --- canonical per-match key: the claimed save and the session save write the same place (no read, no race) ---
    B.E("localStorage.clear()")
    ng = len(sg()); nff = sum(1 for v in sg().values() if (json.loads(v) if isinstance(v, str) else v).get("forfeit"))
    B.E(f"saveClaimedWin({code!r}, buildRecord(match), true); leaveSafe({code!r})")   # both at once
    ff = lambda: {k: v for k, v in hist().items() if "-ff-" in k}
    P.until(lambda: B.E("!online"), 15); time.sleep(2)
    ok(G, "every forfeited match has exactly one history entry (one game each), the rest share the session entry",
       len(ff()) == nff and all(len(v.get("games", [])) == 1 for v in ff().values())
       and sum(len(v.get("games", [])) for k, v in hist().items() if "-ff-" not in k) == ng - nff, (ng, nff, len(ff()), list(hist())))
    # --- career keeps forfeits apart ---
    c = json.loads(O.E("JSON.stringify(mergeCareer(null,[{game:'501',won:true,forfeit:true},{game:'501',won:false,forfeit:true},{game:'501',won:true}]))"))
    ok(G, "career: forfeits counted apart from matches and wins", c.get("matches") == 1 and c.get("wins") == 1 and c.get("ffWins") == 1 and c.get("ffLosses") == 1 and c["games"]["501"].get("played") == 1, c)
    ok(G, "career rows show 'Forfeits 1 won · 1 lost'", O.E("JSON.stringify(careerRows(mergeCareer(null,[{game:'501',won:true,forfeit:true},{game:'501',won:false,forfeit:true}])))").count("Forfeits") == 1)
    O2, B2, code2, buid2 = setup(br, tag="2")
    pres2 = lambda: P.admin("GET", f"games/{code2}/presence/p/{buid2}/{dev(B2)}", NS)
    P.until(lambda: (pres2() or {}).get("st") == "on", 8)
    O2.E("seatWatch={}"); P.admin("DELETE", f"games/{code2}/presence/p/{buid2}", NS); time.sleep(1.5)
    ok(G, "a seat never seen online gets no notice", not bar(O2), bar(O2))
    B2.E("stopMyPresence('remove'); startMyPresence()"); P.until(lambda: (pres2() or {}).get("st") == "on", 8); time.sleep(1)
    # presence: a late 'connected' callback after stopping never marks the device online again
    B2.E("stopMyPresence('remove'); startMyPresence(); stopMyPresence('away')"); time.sleep(2)
    ok(G, "stop right after start: stays 'away' (no late 'on')", (pres2() or {}).get("st") == "away", pres2())
    B2.E("startMyPresence()"); P.until(lambda: (pres2() or {}).get("st") == "on", 8)
    P.until(lambda: not bar(O2), 6)
    # a pending clear for another room never travels with this room's state
    ok(G, "a pending claim-clear for another room is not used here", O2.E("ffClearPending={code:'ZZZZ',mid:match.id,uid:'x'}; const r=ffPendingFor(); ffClearPending=null; r") is False)
    # strict save: nothing to save for this account = an error, not a silent success
    ok(G, "strict save with no profile of this account fails loudly",
       B2.pg.evaluate("()=>T(`deliver([{id:'q',date:1,title:'t',forfeit:{p:0,why:'away'},players:[{pid:'nobody',raw:{won:true}}]}], null, 'x', {strict:true, code:'QQQQ', email:false}).then(()=>'ok', e=>e.message)`)") == "nothing saved")
    # pending claimed wins belong to one account: another account never sends them
    B2.E("localStorage.setItem('dartsScorer.ffPending', JSON.stringify([{uid:'someone-else', code:'QQQQ', rec:{id:'zz', date:1, title:'t', forfeit:{p:0}, players:[{pid:'nobody', raw:{won:true}}]}}])); ffRetried.clear(); retryClaimedWins()")
    time.sleep(1.5)
    ok(G, "another account's pending win is kept, not sent", B2.E("JSON.parse(localStorage.getItem('dartsScorer.ffPending')||'[]').length") == 1)
    B2.E("localStorage.removeItem('dartsScorer.ffPending')")
    # the scoreboard's first write after coming back fails: the claim stays and is applied/cleared by the next one
    O2.click('[data-act="quit"]'); O2.click('[data-act="toSetup"]')
    P.until(lambda: claim(B2).is_visible(), 8); B2.click('#presbar [data-pact="claim"]'); B2.click('.ov [data-act="doConfirm"]')
    P.until(lambda: P.admin("GET", f"games/{code2}/ffclaim", NS), 8)
    O2.E("(()=>{const R=firebase.database.Reference.prototype, o=R.update; let n=1; R.update=function(v){ if(n>0 && v && ('ffclaim' in v)){ n--; return Promise.reject(Object.assign(new Error('network'),{code:'network'})); } return o.apply(this, arguments); };})()")
    O2.E(f"rejoinCode({code2!r})")
    ok(G, "failed atomic write: the claim is still there afterwards, then the next write records the forfeit and clears it",
       P.until(lambda: P.admin("GET", f"games/{code2}/ffclaim", NS) is None and P.admin("GET", f"games/{code2}/state/phase", NS) == "over", 20)
       and O2.E("JSON.parse(T('JSON.stringify(match.over.forfeit)')).why") == "away", (P.admin("GET", f"games/{code2}/ffclaim", NS), P.admin("GET", f"games/{code2}/state/phase", NS)))
    rematch(O2, B2)
    # the same account moves its seat to another device: only the new device counts
    B2b = P.Dev(br, "B2b").open().auth("player2@example.com"); DEVS.append(B2b)
    B2b.E(f"rejoinCode({code2!r})")
    ok(G, "rejoin on another device moves the seat there", P.until(lambda: (P.admin("GET", f"games/{code2}/claims/1", NS) or {}).get("dev") == dev(B2b), 10))
    P.until(lambda: (P.admin("GET", f"games/{code2}/presence/p/{buid2}/{dev(B2b)}", NS) or {}).get("st") == "on", 10)
    B2.E("firebase.database().goOffline()"); time.sleep(3)
    ok(G, "the old device dropping afterwards: no notice (seat identity includes the device)", not bar(O2), bar(O2))
    B2 = B2b; pres2 = lambda: P.admin("GET", f"games/{code2}/presence/p/{buid2}/{dev(B2b)}", NS)
    B2.E(f"leaveNow({code2!r}, 0)")
    ok(G, "a guest who leaves the game: 'left the match · you win by forfeit in' with Take the win now",
       P.until(lambda: "left the match · you win by forfeit in" in bar(O2) and claim(O2).is_visible(), 8), bar(O2))
    ok(G, "…and at 0 the win is taken automatically", P.until(lambda: isff(O2, 0, 1, "left"), 10), ov(O2))
    ok(G, "leaving removes the guest's presence entry", P.until(lambda: pres2() is None, 6), pres2())
    again(br)
    again_seat(br)
    resume(br)
    lifecycle(br)
    attach(br)
    again_cap(br)
    reliability(br)
    old_rules(br)
    live_rules(br)
    mixed(br)
    errs = [e for d in DEVS for e in d.errs]
    ok(G, "no JavaScript errors", not errs, errs[:3])

DELAY_FF = """(()=>{const R=firebase.database.Reference.prototype, o=R.set; window.ffDelay=%d;
  R.set=function(v){ const r=this, a=arguments; if(window.ffDelay && /-ff-/.test(r.toString())) return new Promise(res=>setTimeout(res, window.ffDelay)).then(()=>o.apply(r, a)); return o.apply(r, a); };})()"""

def reliability(br):
    """session saves vs claimed saves, account switch, pending queue, reattach, permanent failure backoff"""
    O, B, code, buid = setup(br, tag="6")
    ouid = O.E("user.uid")
    hist = lambda u=buid: P.admin("GET", f"users/{u}/history", NS) or {}
    sg = lambda: P.admin("GET", f"games/{code}/session/games", NS) or {}
    # an ordinary finished game in the session, plus a forfeit the guest claims (scoreboard away)
    O.E("forfeitSide(1,'forfeit')"); P.until(lambda: len(sg()) == 1, 8)
    k, v = next(iter(sg().items())); r = json.loads(v) if isinstance(v, str) else v
    r.pop("forfeit", None); r["id"] = r["id"] + "n"; r["result"] = "Ola Owner won"
    for p in r["players"]: p["raw"].pop("forfeit", None)
    P.admin("PUT", f"games/{code}/session/games/{k}n", NS, json.dumps(json.dumps(r)).encode())
    rematch(O, B)
    O.click('[data-act="quit"]'); O.click('[data-act="toSetup"]')
    P.until(lambda: B.pg.locator('#presbar [data-pact="claim"]').is_visible(), 8)
    B.E(DELAY_FF % 4000)                                   # the claimed save is slow…
    B.click('#presbar [data-pact="claim"]'); B.click('.ov [data-act="doConfirm"]')
    P.until(lambda: B.E("!!(match.over && match.over.forfeit)"), 8)
    O.E(f"rejoinCode({code!r})"); P.until(lambda: P.admin("GET", f"games/{code}/ffclaim", NS) is None and len(sg()) == 3, 12)
    rec = B.E("JSON.stringify(Object.assign(JSON.parse(JSON.stringify(buildRecord(match))), {id:'swapmatch'}))")
    t0 = time.time()
    B.E(f"leaveSafe({code!r})")                            # …and the session save starts while it is still running
    ok(G, "session save during a slow claimed save: waits for it (no empty success), then saves everything",
       P.until(lambda: B.E("!online") and len([x for x in hist() if "-ff-" in x]) == 2 and any("-ff-" not in x for x in hist()), 20) and time.time() - t0 >= 3,
       (list(hist()), round(time.time() - t0, 1), B.toasts()))
    sess = next((v for x, v in hist().items() if "-ff-" not in x), {})
    ok(G, "…the ordinary game is in the session entry, each forfeit in its own entry", len(sess.get("games", [])) == 1 and all(len(v["games"]) == 1 for x, v in hist().items() if "-ff-" in x), list(hist()))
    # account switch while a claimed save is in flight: nothing goes to the other account; kept for the first and retried at its next sign-in
    B.E(DELAY_FF % 2500); B.E(f"(saveClaimedWin('SWAP', JSON.parse({rec!r}), true), 1)"); time.sleep(0.5)
    B.pg.evaluate("()=>T(`firebase.auth().signInWithEmailAndPassword('owner6@example.com','test-pass-123')`)"); time.sleep(6)
    ok(G, "account switched mid-save: nothing written to the other account", not any("SWAP" in x for x in hist(ouid)), list(hist(ouid)))
    ok(G, "…kept as pending for the account that claimed it", B.E(f"ffPending().some(x=>x.uid==={buid!r} && x.code==='SWAP')"), (B.E("user && user.uid"), buid, B.E("JSON.stringify(ffPending().map(x=>[x.uid,x.code]))"), list(hist())))
    B.E("window.ffDelay=0"); B.pg.evaluate("()=>T(`firebase.auth().signInWithEmailAndPassword('player6@example.com','test-pass-123')`)")
    ok(G, "…and saved when that account signs in again", P.until(lambda: any("SWAP-ff-swapmatch" == x for x in hist()), 15) and B.E("!ffPending().length"), (list(hist()), B.E("JSON.stringify(ffPending())")))
    # pending queue: bounded, but the signed-in account's items are never evicted
    B.E(f"(()=>{{const a=[]; for(let i=0;i<55;i++) a.push({{uid:'other',code:'C'+i,rec:{{id:'r'+i}}}}); for(let i=0;i<5;i++) a.push({{uid:{buid!r},code:'M'+i,rec:{{id:'m'+i}}}}); ffPendingSet(a);}})()")
    ok(G, "pending wins are never evicted, whichever account they belong to (60 kept)",
       B.E("ffPending().length") == 60 and B.E(f"ffPending().filter(x=>x.uid==={buid!r}).length") == 5 and B.E("ffPending().filter(x=>x.uid==='other').length") == 55)
    # account checked again after every await: a switch during the stats step stops before the sent flag / email / success
    B.E("window.flagSet=false; window._cf=careerFor; careerFor=async k=>{ await firebase.auth().signInWithEmailAndPassword('owner6@example.com','test-pass-123'); return null; }")
    res = B.pg.evaluate("rec=>T(`deliver([JSON.parse(${JSON.stringify(rec)})], {child:()=>({get:async()=>({exists:()=>false}), set:async()=>{window.flagSet=true}})}, 'acct-x', {email:false}).then(()=>'ok', e=>e.message)`)", rec)
    ok(G, "account switched mid-save: stops with 'account changed' before the sent flag", res == "account changed" and B.E("window.flagSet") is False, (res, B.E("window.flagSet")))
    B.E("careerFor=window._cf"); B.pg.evaluate("()=>T(`firebase.auth().signInWithEmailAndPassword('player6@example.com','test-pass-123')`)"); P.until(lambda: B.E("!!user && !!account"), 10)
    B.E("localStorage.removeItem('dartsScorer.ffPending')")
    # same room, new attachment: an old pending clear is not used
    ok(G, "a pending clear from an earlier attachment to the same room is not used",
       O.E("ffClearPending={code:online.code, mid:match.id, uid:'x', gen:listenGen-1}; const r=ffPendingFor(); ffClearPending=null; r") is False)
    # session end: the account is checked before anything is torn down or saved, and the way back stays for its account
    O.E(f"localStorage.setItem('dartsScorer.online', JSON.stringify({{code:{code!r}, v:2, uid:{ouid!r}}}))")
    before = set(hist().keys())
    O.E("window._rf=recordFull; recordFull=async (c,g)=>{ if(!window._sw){ window._sw=1; await firebase.auth().signInWithEmailAndPassword('player6@example.com','test-pass-123'); } return window._rf(c,g); }")
    O.pg.evaluate(f"()=>T(`onlineSessionEnded({code!r})`)"); time.sleep(2)
    ok(G, "session end with the account switched meanwhile: stops, nothing saved to the other account",
       set(hist().keys()) == before and "Couldn't finish" in O.toasts(), (sorted(set(hist().keys()) - before), O.toasts()))
    O.E("recordFull=window._rf")
    O.pg.evaluate("()=>T(`firebase.auth().signInWithEmailAndPassword('owner6@example.com','test-pass-123')`)"); P.until(lambda: O.E("!!user && !!account && user.uid") == ouid, 10)
    # a session ending for a room this device has left doesn't replace the room it is playing now
    O.E("window._prev={online, screen}; online={code:'ZZZZ', host:false, v:2}; screen='game'")
    O.pg.evaluate(f"()=>T(`onlineSessionEnded({code!r})`)")
    ok(G, "another room in play: no summary over it, its screen and connection kept", O.E("online && online.code") == "ZZZZ" and O.E("screen") == "game" and O.E("dialog") != "summary", (O.E("online && online.code"), O.E("screen"), O.E("dialog")))
    O.E("online=null; screen='home'; dialog=null; render()")
    O.E(f"localStorage.setItem('dartsScorer.online', JSON.stringify({{code:'ZZZZ', v:2, uid:{ouid!r}}}))")
    O.pg.evaluate(f"()=>T(`onlineSessionEnded({code!r})`)")
    ok(G, "session end leaves another room's way-back marker alone", O.E("JSON.parse(localStorage.getItem('dartsScorer.online')||'null')?.code") == "ZZZZ")
    O.E(f"localStorage.setItem('dartsScorer.online', JSON.stringify({{code:{code!r}, v:2, uid:'someone-else'}}))")
    O.pg.evaluate(f"()=>T(`onlineSessionEnded({code!r})`)")
    ok(G, "…and another account's marker for the same room", O.E("JSON.parse(localStorage.getItem('dartsScorer.online')||'null')?.uid") == "someone-else")
    O.E(f"localStorage.setItem('dartsScorer.online', JSON.stringify({{code:{code!r}, v:2, uid:{ouid!r}}}))")
    O.pg.evaluate(f"()=>T(`onlineSessionEnded({code!r})`)")
    ok(G, "…but clears its own once the session is saved", O.E("localStorage.getItem('dartsScorer.online')") is None)
    # permanent refusal of the write that clears a claim: retried with a growing wait, not on every screen update
    O2, B2, code2, buid2 = setup(br, tag="7")
    O2.click('[data-act="quit"]'); O2.click('[data-act="toSetup"]')
    P.until(lambda: B2.pg.locator('#presbar [data-pact="claim"]').is_visible(), 8); B2.click('#presbar [data-pact="claim"]'); B2.click('.ov [data-act="doConfirm"]')
    P.until(lambda: P.admin("GET", f"games/{code2}/ffclaim", NS), 8)
    O2.E("(()=>{const R=firebase.database.Reference.prototype, o=R.update; window.ffTries=0; window.ffDeny=true; R.update=function(v){ if(v && ('ffclaim' in v)){ window.ffTries++; if(window.ffDeny) return Promise.reject(Object.assign(new Error('PERMISSION_DENIED'),{code:'PERMISSION_DENIED'})); } return o.apply(this, arguments); };})()")
    O2.E(f"rejoinCode({code2!r})"); P.until(lambda: O2.E("!!online && online.host"), 10)
    for _ in range(40): O2.E("render()"); time.sleep(0.15)
    tries = O2.E("window.ffTries")
    ok(G, "refused clear: a handful of tries in 6 s, not one per screen update", 1 <= tries <= 3, tries)
    O2.E("window.ffDeny=false")
    ok(G, "…and once writes work again the forfeit is recorded and the claim cleared",
       P.until(lambda: P.admin("GET", f"games/{code2}/ffclaim", NS) is None and P.admin("GET", f"games/{code2}/state/phase", NS) == "over", 70), (O2.E("window.ffTries"), P.admin("GET", f"games/{code2}/ffclaim", NS)))
    # a late failure from an earlier attachment changes nothing for the current one
    rematch(O2, B2)
    O2.click('[data-act="quit"]'); O2.click('[data-act="toSetup"]')
    P.until(lambda: B2.pg.locator('#presbar [data-pact="claim"]').is_visible(), 8); B2.click('#presbar [data-pact="claim"]'); B2.click('.ov [data-act="doConfirm"]')
    P.until(lambda: P.admin("GET", f"games/{code2}/ffclaim", NS), 8)
    O2.E("window.ffSlowFail=1")
    O2.E("(()=>{const R=firebase.database.Reference.prototype, o=R.update; R.update=function(v){ if(v && ('ffclaim' in v) && window.ffSlowFail>0){ window.ffSlowFail--; return new Promise((_,rej)=>setTimeout(()=>rej(Object.assign(new Error('network'),{code:'network'})), 3000)); } return o.apply(this, arguments); };})()")
    O2.E(f"rejoinCode({code2!r})"); P.until(lambda: O2.E("window.ffSlowFail===0"), 10)
    O2.E(f"rejoinCode({code2!r})"); g_new = P.until(lambda: O2.E("!!online && online.host && listenGen"), 10); time.sleep(4)
    ok(G, "stale failure from the earlier attachment: no backoff or pending clear for the current one",
       not (O2.E("ffBack.gen===listenGen && ffBack.fails>0")) and O2.E("!ffClearPending || ffClearPending.gen===listenGen"), (O2.E("JSON.stringify(ffBack)"), O2.E("listenGen")))
    ok(G, "…and the current attachment records the forfeit and clears the claim",
       P.until(lambda: P.admin("GET", f"games/{code2}/ffclaim", NS) is None and P.admin("GET", f"games/{code2}/state/phase", NS) == "over", 30), P.admin("GET", f"games/{code2}/ffclaim", NS))
    # an older attachment's write finishing late doesn't touch the new attachment's write count
    rematch(O2, B2)
    O2.E("(()=>{const R=firebase.database.Reference.prototype, o=R.update; window.slow=[]; R.update=function(v){ const d=window.slow.shift(); if(d && v && ('state' in v)) return new Promise(r=>setTimeout(r,d)).then(()=>o.apply(this, arguments)); return o.apply(this, arguments); };})()")
    O2.E("window.slow=[3000]"); O2.click('[data-score="60"]'); time.sleep(0.3)
    ok(G, "a slow write is out", O2.E("commitsOut") == 1)
    O2.E(f"rejoinCode({code2!r})"); P.until(lambda: O2.E("!!online && online.host && screen==='game'"), 10)
    O2.E("window.slow=[4000]; pushState()"); time.sleep(0.2)
    n_new = O2.E("commitsOut")
    time.sleep(3.2)
    ok(G, "the older write finishing late leaves the new write counted (and nothing reloaded)", n_new == 1 and O2.E("commitsOut") == 1 and O2.E("!commitFail"), (n_new, O2.E("commitsOut")))
    P.until(lambda: O2.E("commitsOut") == 0, 8)
    # a failed write's recovery waits 1.5 s: re-attaching to the same room meanwhile cancels it
    O2.E("window.slow=[]; window.reloads=0; window._rs=reloadSaved; reloadSaved=(...a)=>{ window.reloads++; return window._rs(...a); }")
    O2.E("(()=>{const R=firebase.database.Reference.prototype, o=R.update; let n=1; R.update=function(v){ if(n>0 && v && ('state' in v)){ n--; return Promise.reject(Object.assign(new Error('network'),{code:'network'})); } return o.apply(this, arguments); };})()")
    O2.E("pushState()"); time.sleep(0.4)
    O2.E(f"rejoinCode({code2!r})"); time.sleep(3)
    ok(G, "failed write, then re-attaching to the same room within the wait: the old recovery doesn't run", O2.E("window.reloads") == 0 and O2.E("!!online && online.host"), O2.E("window.reloads"))
    O2.E("reloadSaved=window._rs")
    # out of storage and the claimed save failing: the win is still saved, through the scoreboard and the session
    P.until(lambda: B2.E("isMyTurn()"), 8); B2.click('[data-score="45"]'); P.until(lambda: O2.E("isMyTurn()"), 8)
    O2.click('[data-act="quit"]'); O2.click('[data-act="toSetup"]')
    P.until(lambda: B2.pg.locator('#presbar [data-pact="claim"]').is_visible(), 8)
    B2.E("(()=>{const ls=Storage.prototype.setItem; Storage.prototype.setItem=function(k,v){ if(k==='dartsScorer.ffPending') throw new DOMException('full','QuotaExceededError'); return ls.apply(this, arguments); }; const R=firebase.database.Reference.prototype, o=R.set; window.ffFail=true; R.set=function(v){ if(window.ffFail && /-ff-/.test(this.toString())) return Promise.reject(new Error('network')); return o.apply(this, arguments); };})()")
    mid = B2.E("match.id")
    B2.click('#presbar [data-pact="claim"]'); B2.click('.ov [data-act="doConfirm"]')
    ok(G, "storage full and the save failing: the player is told", P.until(lambda: "out of space" in B2.toasts() or "out of space" in B2.E("document.body.innerText"), 15), B2.toasts())
    B2.E("window.ffFail=false")
    O2.E("window.slow=[]"); O2.E(f"rejoinCode({code2!r})")
    P.until(lambda: P.admin("GET", f"games/{code2}/ffclaim", NS) is None and P.admin("GET", f"games/{code2}/state/phase", NS) == "over", 20)
    B2.E(f"leaveSafe({code2!r})")
    ok(G, "…and the win reaches the player's stats with the session (scoreboard recovery)",
       P.until(lambda: f"{code2}-ff-{mid}" in (P.admin("GET", f"users/{buid2}/history", NS) or {}), 20), list(P.admin("GET", f"users/{buid2}/history", NS) or {}))

OLD = "a4a47b2"   # SECURITY before PR #34 (rules f10c7e3a…)
LIVE = "204f2f2"  # SECURITY now (PR #34: presence written once, no heartbeat; rules a1953dec…)
def old_src(path, ref=None): return subprocess.check_output(["git", "-C", P.ROOT, "show", f"{ref or OLD}:{path}"])
def live_src(path): return old_src(path, LIVE)

def ovtext(d): return d.pg.locator(".ov").inner_text() if d.pg.locator(".ov").count() else ""

def again(br):
    """'Play again' after an online match: nobody is put into a rematch they didn't agree to"""
    O, B, code, buid = setup(br, tag="8")
    hist = lambda: P.admin("GET", f"users/{buid}/history", NS) or {}
    def endm():
        O.E("forfeitSide(1,'forfeit')")
        return P.until(lambda: B.E("!!(match.over && match.over.type==='match')") and B.pg.locator('.ov [data-act="again"]').is_visible(), 10)
    ok(G, "again: the guest's end screen has Play again and Leave game", endm() and not B.pg.locator('.ov [data-act="rematch"]').count(), ovtext(B))
    # the host asks first
    O.click('[data-act="rematch"]'); O.click('.ov [data-act="rematchGo"][data-ft="0"]')
    ok(G, "host asks first: the host waits ('Waiting for Ben Player to say yes'), no rematch yet",
       P.until(lambda: "Waiting for Ben Player to say yes" in ovtext(O), 6) and O.E("!!match.over") and P.admin("GET", f"games/{code}/state/phase", NS) == "over", ovtext(O))
    ok(G, "…the guest is asked: 'Ola Owner wants a rematch' with Play again / Leave game",
       P.until(lambda: "Ola Owner wants a rematch" in ovtext(B) and B.pg.locator('.ov [data-act="again"]').is_visible() and B.pg.locator('.ov [data-act="leaveSafe"]').is_visible(), 8), ovtext(B))
    B.click('.ov [data-act="again"]')
    ok(G, "…the guest says yes: the rematch starts on both, the chosen player throws first",
       P.until(lambda: O.E("!match.over") and B.E("!match.over && screen==='game'"), 10) and O.E("match.cur") == 0, (ovtext(O), ovtext(B)))
    # the guest asks first
    endm(); B.click('.ov [data-act="again"]')
    ok(G, "guest asks first: the guest waits for the host", P.until(lambda: "You want to play again" in ovtext(B), 8) and not B.pg.locator('.ov [data-act="again"]').count(), ovtext(B))
    ok(G, "…the host sees 'Ben Player wants to play again' and a Play again button; nothing starts by itself",
       P.until(lambda: "Ben Player wants to play again" in ovtext(O), 8) and O.pg.locator('.ov [data-act="rematch"]', has_text="Play again").is_visible() and O.E("!!match.over"), ovtext(O))
    O.click('[data-act="rematch"]'); O.click('.ov [data-act="rematchGo"][data-ft="1"]')
    ok(G, "…the host says yes: the rematch starts at once (no second question)", P.until(lambda: O.E("!match.over") and B.E("!match.over"), 8) and O.E("match.cur") == 1)
    # a guest can't say yes twice, or before the match is over
    r0 = P.admin("GET", f"games/{code}/state/rev", NS)
    B.E("gBuf=[{act:'again'}]; sendIntent(1)"); time.sleep(2)
    ok(G, "'Play again' during a match is refused (nothing written)", P.admin("GET", f"games/{code}/state/rev", NS) == r0 and O.E("!match.over"))
    # the host cancels
    endm(); O.click('[data-act="rematch"]'); O.click('.ov [data-act="rematchGo"][data-ft="0"]')
    P.until(lambda: "Ola Owner wants a rematch" in ovtext(B), 8)
    O.click('.ov [data-act="againCancel"]')
    ok(G, "host cancels: back to Play again; the guest is no longer asked",
       P.until(lambda: O.pg.locator('.ov [data-act="rematch"]').is_visible() and "wants a rematch" not in ovtext(B) and B.pg.locator('.ov [data-act="again"]').is_visible(), 8), (ovtext(O), ovtext(B)))
    # the host waits, the guest taps Leave game (real click): saved, out, and the rematch never starts without it
    O.click('[data-act="rematch"]'); O.click('.ov [data-act="rematchGo"][data-ft="0"]')
    P.until(lambda: "Ola Owner wants a rematch" in ovtext(B), 8)
    n0 = len(P.admin("GET", f"games/{code}/session/games", NS) or {})
    B.click('.ov [data-act="leaveSafe"]')
    ok(G, "guest taps Leave game: leaves the game and lands on home", P.until(lambda: B.E("!online && screen==='home'"), 20), (B.E("screen"), B.toasts()))
    ok(G, "…its finished games are saved to its stats", P.until(lambda: sum(len(v.get("games", [])) for v in hist().values()) == n0, 10), (n0, list(hist())))
    ok(G, "…its seat, presence and way back are gone, no online card", P.admin("GET", f"games/{code}/claims/1", NS) is None and B.E("localStorage.getItem('dartsScorer.online')") is None and not B.pg.locator('[data-act="rejoin"]').count())
    ok(G, "…the host is told it left and the rematch doesn't start", P.until(lambda: "Ben Player left the game" in ovtext(O), 8) and O.E("!!match.over"), ovtext(O))

def join_seat(br, O, code, label, email, name, seat, pre=None):
    """another account joins the room and takes a free seat"""
    C = P.Dev(br, label).open().auth(email, name); DEVS.append(C)
    if pre: C.E(pre)
    C.click(".home-online"); C.pg.fill("#joincode", code); C.click('[data-act="join"]'); P.until(lambda: C.E("dialog") == "join", 8)
    C.click('[data-act="confirmJoin"]'); P.until(lambda: O.pg.locator(".reqbar").count(), 8)
    O.E(f"answerRequest({C.E('user.uid')!r}, true, false)")    # (the end-of-match screen covers the request bar)
    P.until(lambda: C.pg.locator(f'.ov [data-claim="{seat}"]').is_visible(), 10); C.click(f'[data-claim="{seat}"]'); C.click('[data-act="confirmJoin"]')
    P.until(lambda: (P.admin("GET", f"games/{code}/claims/{seat}", NS) or {}).get("uid") == C.E("user.uid"), 10)
    return C

def again_seat(br):
    """a 'yes' belongs to the account and device that said it: whoever takes the seat afterwards is asked again"""
    O, B, code, buid = setup(br, tag="13")
    O.E("forfeitSide(1,'forfeit')"); P.until(lambda: B.pg.locator('.ov [data-act="again"]').is_visible(), 10)
    B.click('.ov [data-act="again"]'); P.until(lambda: "Ben Player wants to play again" in ovtext(O), 8)
    yes = (P.admin("GET", f"games/{code}/state", NS) or {})
    ok(G, "a yes is stored with who said it (account and device)", '"again":{"1":{"u":"' + buid + '","d":"' in json.dumps(json.loads(yes["match"]) if isinstance(yes.get("match"), str) else yes.get("match"), separators=(",", ":")) if yes.get("match") else False)
    # Ben gives up the seat (still in the room as a member), Cara takes it before the host accepts
    B.E(f"gref({code!r},'claims/1').remove()"); P.until(lambda: P.admin("GET", f"games/{code}/claims/1", NS) is None, 8)
    C = join_seat(br, O, code, "C13", "cara13@example.com", "Cara Third", 1)
    P.until(lambda: C.E("!!online && screen==='game'"), 10); P.until(lambda: (P.admin("GET", f"games/{code}/presence/p/{C.E('user.uid')}", NS) or {}), 10)
    ok(G, "replacement after a yes: the host no longer shows the old yes", P.until(lambda: "wants to play again" not in ovtext(O), 8), ovtext(O))
    O.click('[data-act="rematch"]'); O.click('.ov [data-act="rematchGo"][data-ft="0"]')
    ok(G, "…the host asks: no rematch yet, the new player is asked", P.until(lambda: "to say yes" in ovtext(O) and O.E("!!match.over") and C.pg.locator('.ov [data-act="again"]').is_visible(), 10), (ovtext(O), ovtext(C)))
    C.click('.ov [data-act="again"]')
    ok(G, "…the new player says yes: the rematch starts", P.until(lambda: O.E("!match.over") and C.E("!match.over"), 10))
    # the host asked, and the seat changes hands before the answer: the newcomer is asked, the rematch waits for them
    O.E("forfeitSide(1,'forfeit')"); P.until(lambda: C.E("!!(match.over && match.over.type==='match')"), 10)
    O.click('[data-act="rematch"]'); O.click('.ov [data-act="rematchGo"][data-ft="0"]')
    P.until(lambda: C.pg.locator('.ov [data-act="again"]').is_visible(), 8)
    C.E(f"gref({code!r},'claims/1').remove()"); P.until(lambda: P.admin("GET", f"games/{code}/claims/1", NS) is None, 8)
    ok(G, "seat emptied while the host waits: 'left the game', no rematch", P.until(lambda: "left the game" in ovtext(O), 8) and O.E("!!match.over"), ovtext(O))
    B.E(f"gref({code!r},'claims/1').set({{uid:user.uid, dev:deviceId}})"); P.until(lambda: (P.admin("GET", f"games/{code}/claims/1", NS) or {}).get("uid") == buid, 8)
    ok(G, "…someone takes it before the answer: the host waits for them (needed identity updated), still no rematch",
       P.until(lambda: "to say yes" in ovtext(O) and O.E(f"match.over.againNeed.some(x=>x.u==={buid!r})"), 8) and O.E("!!match.over") and O.E(f"match.over.againNeed.some(x=>x.u==={buid!r})"), (ovtext(O), O.E("JSON.stringify(match.over.againNeed)")))
    P.until(lambda: B.pg.locator('.ov [data-act="again"]').is_visible(), 8); B.click('.ov [data-act="again"]')
    ok(G, "…they say yes: the rematch starts", P.until(lambda: O.E("!match.over") and B.E("!match.over"), 10))

def lifecycle(br):
    """a rejoin that ends late never touches a newer room or another account; the presence fallback ends with its game"""
    O, B, code, buid = setup(br, tag="14")
    mk = lambda: json.loads(B.E("localStorage.getItem('dartsScorer.online')") or "null")
    DELAY_GET = """(()=>{const R=firebase.database.Reference.prototype; if(!window._g0) window._g0=R.get; window.slowGet=new RegExp(%s); window.slowMs=%d;
      R.get=function(){ const r=this, a=arguments; if(window.slowGet && window.slowGet.test(r.toString())) return new Promise(res=>setTimeout(res, window.slowMs)).then(()=>window._g0.apply(r, a)); return window._g0.apply(r, a); };})()"""
    # 1. a slow failure (game gone) after moving to another room: the newer room and its way back stay
    B.click('[data-act="quit"]'); B.click('[data-act="toSetup"]'); P.until(lambda: B.E("screen") == "home", 6)
    B.E(DELAY_GET % (json.dumps("/GONE14/"), 3000))
    B.E("(rejoinCode('GONE14'), 1)"); time.sleep(0.3)
    B.click('[data-act="rejoin"]'); P.until(lambda: B.E("!!online && online.code") == code, 10)
    time.sleep(4)
    ok(G, "slow failed rejoin, meanwhile back in the other room: still in it, its way back kept", B.E("!!online && online.code") == code and B.E("screen") == "game" and (mk() or {}).get("code") == code, (B.E("online && online.code"), mk(), B.toasts()))
    # 2. a slow success after the room changed: it doesn't take over (the room in play stays attached)
    O2, B2, code2, _ = setup(br, rules=None, tag="15")
    B.E(DELAY_GET % (json.dumps(f"/{code2}/"), 3000))
    lg = B.E("listenGen")
    B.E(f"(rejoinCode({code2!r}), 1)"); time.sleep(0.3)
    B.E("goOffline(); screen='home'; render()"); B.click('[data-act="rejoin"]'); P.until(lambda: B.E("!!online && online.code") == code, 10)
    time.sleep(4)
    ok(G, "slow rejoin finishing after another room was opened: it doesn't attach, the room in play stays", B.E("online && online.code") == code and B.E("screen") == "game", (B.E("online && online.code"), B.toasts()))
    # 3. a slow failure after the account changed: the first account's way back isn't deleted
    B.click('[data-act="quit"]'); B.click('[data-act="toSetup"]'); P.until(lambda: B.E("screen") == "home", 6)
    B.E(f"localStorage.setItem('dartsScorer.online', JSON.stringify({{code:'GONE14', v:2, uid:{buid!r}, mid:'mx'}}))")
    B.E(DELAY_GET % (json.dumps("/GONE14/"), 3000)); B.E("(rejoinCode('GONE14'), 1)"); time.sleep(0.3)
    B.pg.evaluate("()=>T(`firebase.auth().signOut()`)"); P.until(lambda: B.E("screen") == "auth", 10)
    B.auth("other14@example.com", "Olly Other"); time.sleep(4)
    ok(G, "slow failed rejoin, account switched meanwhile: the first account's way back is kept", (mk() or {}).get("uid") == buid, mk())
    # 4. a slow success after the account changed: not attached for the new account
    B.E(f"localStorage.setItem('dartsScorer.online', JSON.stringify({{code:{code!r}, v:2, uid:{buid!r}}}))")
    B.pg.evaluate("()=>T(`firebase.auth().signOut()`)"); P.until(lambda: B.E("screen") == "auth", 10)
    B.click('[data-tab="login"]'); B.auth("player14@example.com"); P.until(lambda: B.E("screen") == "home", 10)
    B.E(DELAY_GET % (json.dumps(f"/{code}/state"), 3000)); B.E(f"(rejoinCode({code!r}), 1)"); time.sleep(0.5)
    B.pg.evaluate("()=>T(`firebase.auth().signInWithEmailAndPassword('other14@example.com','test-pass-123')`)"); time.sleep(5)
    ok(G, "slow rejoin finishing after the account changed: nothing attached for the new account", B.E("!online") and B.E("user && user.uid") != buid, (B.E("online && online.code"), B.E("user && user.uid")))
    B.E("window.slowGet=null")
    # 5. markers: only the exact one is dropped
    B.E(f"localStorage.setItem('dartsScorer.online', JSON.stringify({{code:{code!r}, v:2, uid:'someone-else', mid:'m1'}}))")
    B.E(f"dropOnlineCopy({code!r}, {{code:{code!r}, v:2, uid:{buid!r}, mid:'m1'}})")
    ok(G, "another account's marker for the same room is not dropped", (mk() or {}).get("uid") == "someone-else", mk())
    B.E(f"dropOnlineCopy({code!r}, {{code:{code!r}, v:2, uid:'someone-else', mid:'m0'}})")
    ok(G, "…nor a newer marker of the same room (another match)", (mk() or {}).get("mid") == "m1", mk())
    # 6. legacy marker (no account, no match): rejoin refused for this account keeps it; the game being gone drops it
    B.E(f"localStorage.setItem('dartsScorer.online', JSON.stringify({{code:{code!r}, v:2}}))")
    B.E(f"rejoinCode({code!r})"); time.sleep(2)
    ok(G, "a marker saved before accounts were kept: refused for this account, kept (it may be another account's)", (mk() or {}).get("code") == code and "uid" not in mk() and B.E("!online"), (mk(), B.toasts()))
    B.E("localStorage.setItem('dartsScorer.online', JSON.stringify({code:'GONE14', v:2}))"); B.E("rejoinCode('GONE14')"); time.sleep(2)
    ok(G, "…and dropped once its game is gone", mk() is None, mk())
    # 7. one way back per device: joining another room replaces it (and its copy)
    B.pg.evaluate("()=>T(`firebase.auth().signInWithEmailAndPassword('player14@example.com','test-pass-123')`)"); P.until(lambda: B.E("!!user && !!account && screen==='home'"), 10)
    B.E(f"localStorage.setItem('dartsScorer.online', JSON.stringify({{code:{code!r}, v:2, uid:{buid!r}}}))"); B.E("render()")
    B.click('[data-act="rejoin"]'); P.until(lambda: B.E("!!online && online.code") == code and B.E("screen") == "game", 10)
    B.E("dialog='quit'; render()"); B.click('.ov [data-act="toSetup"]'); P.until(lambda: B.E("screen") == "home", 6)
    B.E("goOffline()"); P.admin("DELETE", f"games/{code2}/claims/1", NS)      # a free seat in the other room
    B.click(".home-online"); B.pg.fill("#joincode", code2); B.click('[data-act="join"]'); P.until(lambda: B.E("dialog") == "join", 8)
    B.click('[data-act="confirmJoin"]'); P.until(lambda: O2.pg.locator(".reqbar").count(), 8); O2.E(f"answerRequest({buid!r}, true, false)")
    P.until(lambda: B.pg.locator('.ov [data-claim="1"]').is_visible(), 10); B.click('[data-claim="1"]'); B.click('[data-act="confirmJoin"]')
    P.until(lambda: B.E("!!online && online.code") == code2 and B.E("screen") == "game", 10)
    B.E("dialog='quit'; render()"); B.click('.ov [data-act="toSetup"]'); P.until(lambda: B.E("screen") == "home", 6)
    ok(G, "joining another room replaces the way back: one card (the new room), no offline copy of the old one",
       (mk() or {}).get("code") == code2 and B.pg.locator('[data-act="rejoin"]').count() <= 1 and not B.pg.locator('[data-act="resume"]').count(), (mk(), B.pg.locator(".home-continue").inner_text() if B.pg.locator(".home-continue").count() else ""))
    # 8. presence fallback: a refusal arriving after leaving writes nothing and doesn't carry over
    P.admin("PUT", ".settings/rules", NS, live_src("rules/database.rules.final.json"))
    O3, B3, code3, buid3 = None, None, None, None
    O.E(f"rejoinCode({code!r})"); P.until(lambda: O.E("!!online && online.host"), 10)
    B.E("goOffline(); screen='home'; render()")
    B.E(f"localStorage.setItem('dartsScorer.online', JSON.stringify({{code:{code!r}, v:2, uid:{buid!r}}}))")
    bdev = B.pg.evaluate("()=>localStorage.getItem('dartsScorer.device')")
    pres = lambda: P.admin("GET", f"games/{code}/presence/p/{buid}/{bdev}", NS)
    B.E("(()=>{const R=firebase.database.Reference.prototype; if(!window._s0) window._s0=R.set; window.slowSet=true; window.lateSets=0; R.set=function(v){ const r=this, a=arguments; if(window.slowSet && /presence\/p\//.test(r.toString()) && v && v.st==='on'){ window.lateSets++; return new Promise(res=>setTimeout(res, 2500)).then(()=>window._s0.apply(r, a)); } return window._s0.apply(r, a); };})()")
    B.click('[data-act="rejoin"]'); P.until(lambda: B.E("!!online && online.code") == code and B.E("screen") == "game", 10); time.sleep(0.3)
    B.E("dialog='quit'; render()"); B.click('.ov [data-act="toSetup"]'); time.sleep(4)
    ok(G, "refusal (older rules) arriving after leaving: no late 'on' written, the entry stays 'away'", (pres() or {}).get("st") == "away" and B.E("window.lateSets") == 1, (pres(), B.E("window.lateSets")))
    B.E("window.slowSet=false")
    P.set_rules(NS, "final") if False else P.admin("PUT", ".settings/rules", NS, open(os.path.join(P.ROOT, "rules", "database.rules.final.json"), "rb").read())
    B.click('[data-act="rejoin"]')
    ok(G, "…the next game tries the flag again (the fallback didn't stick)", P.until(lambda: (pres() or {}).get("st") == "on" and pres().get("hb") is True, 10), pres())

SLOW = """(()=>{const R=firebase.database.Reference.prototype, F=%r; if(!window['_o'+F]) window['_o'+F]=R[F]; window['slow'+F]=new RegExp(%s); window['ms'+F]=%d; window['hits'+F]=0;
  R[F]=function(){ const r=this, a=arguments, o=window['_o'+F]; if(window['slow'+F] && window['slow'+F].test(r.toString())){ window['hits'+F]++; return new Promise(res=>setTimeout(res, window['ms'+F])).then(()=>o.apply(r, a)); } return o.apply(r, a); };})()"""

def attach(br):
    """every wait inside a rejoin is checked against the exact attachment and account before anything changes"""
    O, B, code, buid = setup(br, tag="16")
    ouid = O.E("user.uid")
    # 1. seat transfer (same account, new device) slow, account switched meanwhile: nothing changed for the new account
    X = P.Dev(br, "X16").open().auth("player16@example.com"); DEVS.append(X)
    X.E(SLOW % ("update", json.dumps(f"/{code}$"), 3000))
    X.E(f"(rejoinCode({code!r}), 1)"); P.until(lambda: X.E("window.hitsupdate") == 1, 10)
    X.pg.evaluate("()=>T(`firebase.auth().signOut().then(()=>firebase.auth().signInWithEmailAndPassword('owner16@example.com','test-pass-123'))`)")
    time.sleep(4)
    ok(G, "slow seat transfer, account switched meanwhile: not attached, no seats recorded for the new account",
       X.E("!online") and X.E("JSON.stringify(remoteClaims)") == "{}" and X.E("user && user.uid") == ouid, (X.E("online && online.code"), X.E("JSON.stringify(remoteClaims)")))
    X.E("window.slowupdate=null")
    # 2. same room, new attachment while an older rejoin waits: the older one never detaches it
    X.pg.evaluate("()=>T(`firebase.auth().signOut().then(()=>firebase.auth().signInWithEmailAndPassword('player16@example.com','test-pass-123'))`)"); P.until(lambda: X.E("!!user && !!account && user.uid") == buid, 10)
    X.E(SLOW % ("get", json.dumps(f"/{code}/prompts/"), 3000))
    X.E(f"(rejoinCode({code!r}), 1)"); P.until(lambda: X.E("window.hitsget") >= 1, 10)
    X.E("window.slowget=null")
    X.E(f"(()=>{{ const o=online; goOffline(); enterGame({code!r}, 'player'); }})()"); P.until(lambda: X.E("!!online && online.code") == code and X.E("screen") == "game", 10)
    lg = X.E("listenGen"); att = X.E("window._att = online, 1")
    time.sleep(4)
    ok(G, "same room re-entered while an older rejoin waited: the new attachment stays (not detached, still listening)",
       X.E("online===window._att") and X.E("listenGen") == lg and X.E("screen") == "game", (X.E("online && online.code"), X.E("listenGen"), lg))
    # 3. slow scoreboard restore, account switched meanwhile: no undo history or questions restored, not attached
    O.E("dialog='quit'; render()"); O.click('.ov [data-act="toSetup"]'); P.until(lambda: O.E("screen") == "home", 6)
    O.E(SLOW % ("get", json.dumps(f"/{code}/undo"), 3000))
    O.E(f"(rejoinCode({code!r}), 1)"); P.until(lambda: O.E("window.hitsget") >= 1, 10)
    O.pg.evaluate("()=>T(`firebase.auth().signOut().then(()=>firebase.auth().signInWithEmailAndPassword('player16@example.com','test-pass-123'))`)")
    time.sleep(4)
    ok(G, "slow scoreboard restore, account switched meanwhile: nothing restored, not attached",
       O.E("!online") and O.E("!hist || !hist.o") and O.E("user && user.uid") == buid, (O.E("online && online.code"), O.E("JSON.stringify(hist && hist.o ? 'restored' : null)")))
    O.E("window.slowget=null")
    # 4. slow guest prompt restore, then the attachment changes: no question reopened on the new one
    X.E("dialog='quit'; render()"); X.click('.ov [data-act="toSetup"]'); P.until(lambda: X.E("screen") == "home", 6)
    X.E(SLOW % ("get", json.dumps(f"/{code}/prompts/"), 3000))
    X.E(f"localStorage.setItem('dartsScorer.online', JSON.stringify({{code:{code!r}, v:2, uid:{buid!r}}}))")
    X.E(f"(rejoinCode({code!r}), 1)"); P.until(lambda: X.E("window.hitsget") >= 1, 10)
    X.pg.evaluate("()=>T(`firebase.auth().signOut().then(()=>firebase.auth().signInWithEmailAndPassword('owner16@example.com','test-pass-123'))`)")
    time.sleep(4)
    ok(G, "slow prompt restore, account switched meanwhile: the attempt detaches only itself, nothing reopened",
       X.E("!online") and X.E("!pending && !ddAsk && !coAsk"), (X.E("online && online.code"),))
    X.E("window.slowget=null")
    # 5. Resume online match while signing in as someone else: the tap is dropped
    X.pg.evaluate("()=>T(`firebase.auth().signOut().then(()=>firebase.auth().signInWithEmailAndPassword('player16@example.com','test-pass-123'))`)"); P.until(lambda: X.E("!!user && !!account && user.uid") == buid, 10)
    X.E(f"localStorage.setItem('dartsScorer.online', JSON.stringify({{code:{code!r}, v:2, uid:{buid!r}}}))")
    X.E("window._fi=fbInit; fbInit=()=>new Promise(r=>setTimeout(r, 2500)).then(()=>window._fi())")
    X.E("(rejoinOnline(), 1)"); time.sleep(0.3)
    X.pg.evaluate("()=>T(`firebase.auth().signInWithEmailAndPassword('owner16@example.com','test-pass-123')`)"); time.sleep(4)
    ok(G, "account changed while connecting for Resume online match: nothing rejoined", X.E("!online"), X.E("online && online.code"))
    X.E("fbInit=window._fi")
    # 6. a stopped rejoin of another game leaves the room in play following its own blocks
    ok(G, "the room in play still follows its own turn-log blocks", B.E("!arcRef || arcRef._code===online.code"))

def again_cap(br):
    """a newcomer whose first check-in hasn't arrived is waited for; a known older app isn't"""
    O, B, code, buid = setup(br, tag="17")
    O.E("forfeitSide(1,'forfeit')"); P.until(lambda: B.pg.locator('.ov [data-act="again"]').is_visible(), 10)
    O.click('[data-act="rematch"]'); O.click('.ov [data-act="rematchGo"][data-ft="0"]')
    P.until(lambda: "Ola Owner wants a rematch" in ovtext(B), 8)
    B.E(f"gref({code!r},'claims/1').remove()"); P.until(lambda: P.admin("GET", f"games/{code}/claims/1", NS) is None, 8)
    O.E("CAP_WAIT=600000")
    # Dee's first check-in is held back 8 s
    D = join_seat(br, O, code, "D17", "dee17@example.com", "Dee Fourth", 1, pre=SLOW % ("set", json.dumps("/presence/p/"), 8000))
    duid = D.E("user.uid")
    time.sleep(2)
    ok(G, "replacement before its first check-in: still waiting (capability unknown), no rematch",
       O.E("!!match.over") and "to say yes" in ovtext(O) and O.E(f"match.over.againNeed.some(x=>x.u==={duid!r})") and not P.admin("GET", f"games/{code}/presence/p/{duid}", NS), (ovtext(O), O.E("JSON.stringify(match.over.againNeed)")))
    ok(G, "…once it checks in, it is asked", P.until(lambda: D.pg.locator('.ov [data-act="again"]').is_visible() and (P.admin("GET", f"games/{code}/presence/p/{duid}", NS) or {}), 15) and O.E("!!match.over"), ovtext(D))
    D.click('.ov [data-act="again"]')
    ok(G, "…says yes: the rematch starts", P.until(lambda: O.E("!match.over") and D.E("!match.over"), 10))
    # a known older app (presence without hb) taking the seat: not waited for
    O.E("forfeitSide(1,'forfeit')"); P.until(lambda: D.E("!!(match.over && match.over.type==='match')"), 10)
    ddev = D.pg.evaluate("()=>localStorage.getItem('dartsScorer.device')")
    D.E("stopMyPresence('remove'); window.slowset=null; myPresRef=null")
    D.E("(()=>{const R=firebase.database.Reference.prototype, o=window._oset||R.set; R.set=function(v){ if(/presence\/p\//.test(this.toString())) return Promise.resolve(); return o.apply(this, arguments); };})()")   # behave like an older app from now on
    P.admin("PUT", f"games/{code}/presence/p/{duid}/{ddev}", NS, json.dumps({"st": "on", "t": int(time.time()*1000)}).encode()); time.sleep(1)
    O.click('[data-act="rematch"]'); O.click('.ov [data-act="rematchGo"][data-ft="0"]')
    ok(G, "a known older app in the seat (presence without hb): the rematch starts at once", P.until(lambda: O.E("!match.over"), 8), ovtext(O))
    # an app without presence at all: waited for only CAP_WAIT, then treated as older
    O.E("forfeitSide(1,'forfeit')"); P.until(lambda: D.E("!!(match.over && match.over.type==='match')"), 10)
    P.admin("DELETE", f"games/{code}/presence/p/{duid}", NS); O.E("for(const k in capSeen) delete capSeen[k]; CAP_WAIT=6000"); time.sleep(1)
    O.click('[data-act="rematch"]'); O.click('.ov [data-act="rematchGo"][data-ft="0"]')
    time.sleep(2)
    ok(G, "no check-in at all: waits at first", O.E("!!match.over"), ovtext(O))
    ok(G, "…then, after the wait, treats it as an older app and starts", P.until(lambda: O.E("!match.over"), 15), ovtext(O))

def resume(br):
    """the way back into an online game belongs to one game and one account"""
    O, B, code, buid = setup(br, tag="9")
    home = lambda: B.pg.locator(".home-continue").inner_text() if B.pg.locator(".home-continue").count() else ""
    B.click('[data-act="quit"]'); B.click('[data-act="toSetup"]')
    mk = json.loads(B.E("localStorage.getItem('dartsScorer.online')") or "null")
    ok(G, "resume: the way back names the game, account and match", mk and mk.get("code") == code and mk.get("uid") == buid and mk.get("mid") == B.E("String(match.id)"), mk)
    B.pg.reload(); P.until(lambda: B.E("!!user && !!account && screen==='home'"), 15)
    ok(G, "after a reload: one 'Resume online match' card, no offline copy", B.pg.locator('[data-act="rejoin"]', has_text="Resume online match").is_visible() and not B.pg.locator('[data-act="resume"]').count(), home())
    B.click('[data-act="modeLocal"]'); B.click('[data-act="home"]') if B.pg.locator('[data-act="home"]').count() else None
    P.until(lambda: B.E("screen") == "home", 6)
    ok(G, "Play local and back: the way back is kept", B.pg.locator('[data-act="rejoin"]').is_visible(), home())
    # an unrelated local match next to it: both cards, Resume match continues the local one
    B.E("settings.game='501'; settings.players=['Ann','Bob']; settings.legs=1; settings.sets=1; settings.teams='0'; settings.bot=0; settings.firstThrow='0'; startMatch(); screen='home'; render()")
    lid = B.E("String(match.id)")
    ok(G, "an unrelated local match is offered too (Resume match + Resume online match)", B.pg.locator('[data-act="resume"]').is_visible() and B.pg.locator('[data-act="rejoin"]').is_visible(), home())
    B.click('[data-act="resume"]')
    ok(G, "…Resume match continues the local one offline", P.until(lambda: B.E("screen") == "game", 6) and B.E("!online && String(match.id)") == lid)
    B.click('[data-act="quit"]'); B.click('[data-act="toSetup"]'); P.until(lambda: B.E("screen") == "home", 6)
    # rejoin brings back the online game (the local one is replaced on this device, as before)
    B.click('[data-act="rejoin"]'); P.until(lambda: B.E("!!online && screen==='game'"), 12)
    B.click('[data-act="quit"]'); B.click('[data-act="toSetup"]'); P.until(lambda: B.E("screen") == "home", 6)
    # another account on this device: no card for the first account's game and no offline copy of it
    B.pg.evaluate("()=>T(`firebase.auth().signOut()`)"); P.until(lambda: B.E("screen") == "auth", 10)
    B.auth("other9@example.com", "Otto Other"); P.until(lambda: B.E("screen") == "home", 10)
    ok(G, "another account signed in: no card for that game, and no offline copy of it", not B.pg.locator('[data-act="rejoin"]').count() and not B.pg.locator('[data-act="resume"]').count(), home())
    B.E("rejoinOnline()"); time.sleep(1.5)
    ok(G, "…and it can't rejoin it either", B.E("!online"))
    B.pg.evaluate("()=>T(`firebase.auth().signOut()`)"); P.until(lambda: B.E("screen") == "auth", 10)
    B.pg.wait_for_selector("#authform"); B.click('[data-tab="login"]'); B.auth("player9@example.com"); P.until(lambda: B.E("screen") == "home", 10)
    ok(G, "…the first account signs back in: its card is back", P.until(lambda: B.pg.locator('[data-act="rejoin"]').is_visible(), 8), (home(), B.E("localStorage.getItem('dartsScorer.online')"), B.E("user && user.uid"), B.E("screen")))
    # a rejoin that fails for a network reason keeps everything
    B.E("firebase.database().goOffline()")
    B.E("window._get=firebase.database.Reference.prototype.get; firebase.database.Reference.prototype.get=function(){ return Promise.reject(Object.assign(new Error('network'),{code:'network'})); }")
    B.click('[data-act="rejoin"]'); time.sleep(1.5)
    ok(G, "failed rejoin (network): card and way back kept, no offline copy offered", B.E("!online") and B.pg.locator('[data-act="rejoin"]').is_visible() and not B.pg.locator('[data-act="resume"]').count() and B.E("!!localStorage.getItem('dartsScorer.online')"), home())
    B.E("firebase.database.Reference.prototype.get=window._get; firebase.database().goOnline()")
    P.until(lambda: B.E("netUp!==false"), 10)
    # Forget it: the way back and its offline copy are both gone (nothing stale left to resume)
    B.click('[data-act="forget"]')
    ok(G, "Forget it: no online card and no stale offline copy", P.until(lambda: B.E("screen") == "home" and not B.pg.locator('[data-act="rejoin"]').count(), 15) and not B.pg.locator('[data-act="resume"]').count() and B.E("!match"), (home(), B.toasts()))
    ok(G, "…the seat is given up", P.until(lambda: P.admin("GET", f"games/{code}/claims/1", NS) is None, 8))
    # a rejoin that fails because the game is gone: the way back and its copy are dropped
    B.E("settings.game='501'; settings.players=['Ann','Bob']; settings.legs=1; settings.sets=1; settings.teams='0'; settings.bot=0; settings.firstThrow='0'; startMatch(); saveLocal()")
    B.E(f"localStorage.setItem('dartsScorer.online', JSON.stringify({{code:'GONE99', v:2, uid:{buid!r}, mid:String(match.id)}})); screen='home'; render()")
    ok(G, "a copy of a game that is gone: only the online card", B.pg.locator('[data-act="rejoin"]').is_visible() and not B.pg.locator('[data-act="resume"]').count(), home())
    B.click('[data-act="rejoin"]')
    ok(G, "…rejoin finds the game gone: the card and the copy are dropped", P.until(lambda: B.E("localStorage.getItem('dartsScorer.online')") is None and B.E("!match"), 10) and not B.pg.locator('[data-act="resume"]').count(), (home(), B.toasts()))

def old_rules(br):
    """old rules (published now) + new app: no notices, nobody removed, forfeit from the menu still works"""
    O, B, code, buid = setup(br, rules=old_src("rules/database.rules.final.json"), tag="3")
    time.sleep(2)
    ok(G, "old rules: presence writes refused quietly, no notice", not bar(O) and not bar(B) and not P.admin("GET", f"games/{code}/presence/p", NS))
    O.click('[data-score="60"]'); P.until(lambda: B.E("isMyTurn()"), 8); B.click('[data-score="45"]'); time.sleep(1)
    ok(G, "old rules: play carries on, both still in the game", O.E("!!online && screen==='game'") and B.E("!!online && screen==='game'") and P.admin("GET", f"games/{code}/state/rev", NS) >= 3)
    ok(G, "old rules: refused reads are recorded in diagnostics (not fatal)", B.E("(window.dartsNetStats.errors||[]).some(e=>e.where==='ffclaim')"), B.E("JSON.stringify(window.dartsNetStats.errors||[])"))
    B.click('[data-act="quit"]'); B.click('[data-act="toSetup"]'); time.sleep(2.5)
    ok(G, "old rules: a guest stepping away shows nothing (never seen online)", not bar(O), bar(O))
    B.E(f"enterGame({code!r}, 'player')"); P.until(lambda: B.E("screen") == "game", 10)
    B.click('[data-act="quit"]'); B.click('[data-act="forfeitAsk"]'); B.click('.ov [data-act="doConfirm"]')
    ok(G, "old rules: Forfeit this match still works", P.until(lambda: O.E("!!(match.over && match.over.forfeit && match.over.forfeit.why==='forfeit')"), 10))

def live_rules(br):
    """the rules live on SECURITY now (a1953dec…, no hb field) + this app: presence still works (written without hb),
    nobody is shown as lost while playing, and the rematch starts straight away (no answer can be given)"""
    O, B, code, buid = setup(br, rules=live_src("rules/database.rules.final.json"), tag="10")
    bdev = B.pg.evaluate("()=>localStorage.getItem('dartsScorer.device')")
    pres = lambda: P.admin("GET", f"games/{code}/presence/p/{buid}/{bdev}", NS)
    ok(G, "live rules: presence written without hb (the extra field is refused, so it falls back)", P.until(lambda: (pres() or {}).get("st") == "on", 10) and "hb" not in pres(), pres())
    B.click('[data-act="quit"]'); B.click('[data-act="toSetup"]')
    ok(G, "live rules: stepped away still shown", P.until(lambda: "stepped away" in bar(O), 8), bar(O))
    B.click('[data-act="rejoin"]'); P.until(lambda: not bar(O), 10)
    P.admin("PUT", f"games/{code}/presence/p/{buid}/{bdev}", NS, json.dumps({"st": "on", "t": int(time.time()*1000) - 600000}).encode()); time.sleep(5)
    ok(G, "live rules: an old 'on' (no hb) is never counted as lost", not bar(O), bar(O))
    O.E("forfeitSide(1,'forfeit')"); P.until(lambda: B.E("!!(match.over && match.over.type==='match')"), 10)
    ok(G, "live rules: the guest isn't offered Play again (the host couldn't tell), it waits as before", P.until(lambda: "Waiting for the host" in ovtext(B), 6) and not B.pg.locator('.ov [data-act="again"]').count(), ovtext(B))
    O.click('[data-act="rematch"]'); O.click('.ov [data-act="rematchGo"][data-ft="0"]')
    ok(G, "live rules: the host's rematch starts straight away", P.until(lambda: O.E("!match.over") and B.E("!match.over"), 10))

def mixed_live(br):
    """this app next to the app live on SECURITY now (PR #34: writes 'on' once, no heartbeat), under the new rules,
    both directions, actively scoring for more than 2 minutes: nobody is shown lost and no win can be claimed"""
    live = "/tmp/ff-site/live"
    if not os.path.exists(os.path.join(live, "index.html")): P.build_site(live, live_src, NS)
    O, B, code, buid = setup(br, opath="live", tag="11")     # live app hosts, this app is the guest
    O2, B2, code2, buid2 = setup(br, rules=None, bpath="live", tag="12")  # this app hosts, live app is the guest (same database)
    ouid = O.E("user.uid"); odev = O.pg.evaluate("()=>localStorage.getItem('dartsScorer.device')")
    t_end = time.time() + float(os.environ.get("FF_MIX_S", "130")); turns = 0; errs = []
    while time.time() < t_end:
        for (h, g) in ((O, B), (O2, B2)):
            try:
                if h.E("!match.over && isMyTurn()"): h.click('[data-score="26"]'); turns += 1
                elif g.E("!match.over && isMyTurn()"): g.click('[data-score="26"]'); turns += 1
            except Exception as e: errs.append(str(e)[:200])
        time.sleep(6)
    op = P.admin("GET", f"games/{code}/presence/p/{ouid}/{odev}", NS) or {}
    ok(G, "mixed (live app): played for over 2 minutes; the live app's 'on' is older than 2 minutes and has no hb", turns >= 15 and op.get("st") == "on" and "hb" not in op and time.time()*1000 - op.get("t", 0) > 120000, (turns, op))
    ok(G, "mixed (live app hosting): the new guest shows no notice and no Take the win", not bar(B) and not B.pg.locator('#presbar [data-pact="claim"]').count(), bar(B))
    side = B.E("myClaims()[0]"); mid = B.E("match.id")
    B.E(f"gref({code!r},'ffclaim').set({{uid:user.uid, side:{side}, mid:{mid!r}, why:'disconnect', t:TS()}}).then(()=>window.ffw='ok', e=>window.ffw=String(e.code||e.message))")
    ok(G, "mixed (live app hosting): rules refuse a 'disconnect' claim against an active older scoreboard", P.until(lambda: B.E("window.ffw||''"), 6) not in ("", "ok") and P.admin("GET", f"games/{code}/ffclaim", NS) is None, B.E("window.ffw"))
    ok(G, "mixed (live app as guest): the new scoreboard shows no notice for it", not bar(O2), bar(O2))
    ok(G, "mixed: both games are still being played", O.E("!match.over") and O2.E("!match.over"))
    O.E("forfeitSide(1,'forfeit')"); P.until(lambda: B.E("!!(match.over && match.over.type==='match')"), 10)
    ok(G, "mixed (live app hosting): the new guest isn't offered Play again (the live scoreboard couldn't tell), waits as before", P.until(lambda: "Waiting for the host" in ovtext(B), 6) and not B.pg.locator('.ov [data-act="again"]').count(), ovtext(B))
    O2.E("forfeitSide(1,'forfeit')"); P.until(lambda: B2.E("!!(match.over && match.over.type==='match')"), 10)
    O2.click('[data-act="rematch"]'); O2.click('.ov [data-act="rematchGo"][data-ft="0"]')
    ok(G, "mixed (live app as guest): the rematch starts straight away (it can't be asked)", P.until(lambda: O2.E("!match.over") and B2.E("!match.over"), 10))

def mixed(br):
    """new rules + the previous app (rollback of the app): plays normally next to the new one"""
    old = "/tmp/ff-site/old"
    if not os.path.exists(os.path.join(old, "index.html")): P.build_site(old, old_src, NS)
    O, B, code, buid = setup(br, bpath="old", tag="4")
    O.click('[data-score="100"]'); P.until(lambda: B.E("isMyTurn()"), 8); B.click('[data-score="81"]')
    ok(G, "mixed: previous app as guest plays under the new rules", P.until(lambda: O.E("match.leg.p[1].score") == 420, 8), O.E("match.leg.p[1].score"))
    time.sleep(2)
    ok(G, "mixed: no notice for a player on the previous app (never seen online)", not bar(O), bar(O))
    O.E("forfeitSide(1,'forfeit')")
    ok(G, "mixed: the previous app shows the scoreboard's result", P.until(lambda: B.E("!!(match.over && match.over.type==='match')"), 10))
    O2, B2, code2, _ = setup(br, opath="old", tag="5")
    O2.click('[data-score="100"]'); P.until(lambda: B2.E("isMyTurn()"), 8); B2.click('[data-score="81"]')
    ok(G, "mixed: previous app as scoreboard, new app as guest", P.until(lambda: O2.E("match.leg.p[1].score") == 420, 8))
    time.sleep(1.5)
    ok(G, "mixed: the new guest shows no notice for an old scoreboard that is present", not bar(B2), bar(B2))
    mixed_live(br)

def main():
    site = "/tmp/ff-site"; os.makedirs(site, exist_ok=True)
    P.build_site(os.path.join(site, "new"), P.wt_src, NS)
    srv = P.serve(site)
    with sync_playwright() as p:
        br = p.chromium.launch(executable_path=os.environ.get("CHROME", "/usr/bin/google-chrome"))
        try:
            only = os.environ.get("FF_ONLY")
            if only:
                for f in only.split(","): globals()[f](br)
            else: run(br)
        finally: br.close(); srv.shutdown()
    fails = [r for r in P.R if r[1] != "PASS"]
    print(f"TOTAL {len(P.R)-len(fails)}/{len(P.R)} PASS"); sys.exit(1 if fails else 0)

if __name__ == "__main__":
    main()
