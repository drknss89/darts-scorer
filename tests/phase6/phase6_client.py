#!/usr/bin/env python3
"""Security Hardening V1, Phase 6 QA (emulators only): unsaved moves clearly labelled, different question
settings on each device, takeover while the old scoreboard is still writing, Tap-to-Set and camera darts
from a player's own device, IndexedDB quota failure, reduced motion.

  cd tests && npx firebase emulators:exec --config firebase.json --project demo-darts \
      --only database,auth "python3 phase6/phase6_client.py"
P6_ONLY=<part>[,<part>] runs some parts.
"""
import json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
for d in ("phase2", "phase3", "phase4", "phase4b", "phase5"): sys.path.insert(0, os.path.join(HERE, "..", d))
import phase2_client as h, phase3_client as p3, phase4b_client as t4, phase5_client as t5
from playwright.sync_api import sync_playwright

OUT = os.path.join(h.ROOT, "tests", "phase6", "out"); os.makedirs(OUT, exist_ok=True)
ok, until, admin, Dev = h.ok, h.until, h.admin, h.Dev
NS = t4.NS = t5.NS = "demo-darts-p6"
dev, said, bar, offline, norm, synced, state, rev = t5.dev, t5.said, t5.bar, t5.offline, t5.norm, t5.synced, t5.state, t5.rev
RAW = "()=>T('JSON.stringify(match)')"

def two(br, tag, game="501", players=("Ann Host", "Bob Guest"), legs=3, link=False):
    A = dev(br, "A", f"{tag}-a@example.com", players[0]); B = dev(br, "B", f"{tag}-b@example.com", players[1])
    code = t4.host(A, game, list(players), 1, legs); t4.join(B, A, code, 1, link=link)
    return A, B, code

def to_b(A, devs, code):
    for _ in range(3):
        if A.E("match.cur") == 1: break
        A.E("submitScore(20)") if A.E("is01(match.game)") else A.E("throwDart(20,1); endCricketTurn(); save(); render()")
        synced(devs, code)

def pending(br):
    G = "PENDING"
    A, B, code = two(br, "pd"); devs = [A, B]
    offline(A); until(lambda: "Offline" in bar(A), 10)
    A.E("submitScore(26)"); A.E("submitScore(26)")
    t = bar(A)
    ok(G, "scoreboard offline: the bar says exactly how many moves are NOT saved online yet", "2 moves entered here are NOT saved online yet" in t, t)
    offline(A, False); synced(devs, code)
    until(lambda: "All moves are saved online" in said(A), 15)
    ok(G, "…back online: the moves are saved, the bar clears and it says 'All moves are saved online'", not bar(A) and "All moves are saved online" in said(A), (bar(A), said(A)[-80:]))
    to_b(A, devs, code)
    offline(B); until(lambda: "Offline" in bar(B), 10)
    B.E("gameTap({score:'26'})"); time.sleep(0.5)
    t = bar(B)
    ok(G, "guest offline: its move is shown as NOT saved yet", "1 move on your screen is NOT saved yet" in t and B.E("document.getElementById('netbar').classList.contains('pending')"), t)
    offline(B, False); synced(devs, code); until(lambda: "All moves are saved online" in said(B), 15)
    ok(G, "…back online: 'All moves are saved online', devices identical", not bar(B) and norm(A) == norm(B), bar(B))
    errs = A.errs + B.errs; ok(G, "no JavaScript errors", not errs, errs[:3])
    for d in devs: d.ctx.close()

def prefs_mismatch(br):
    G = "PREFS"
    for host_fa, guest_fa in ((False, True), (True, False)):
        A, B, code = two(br, f"pm{int(host_fa)}"); devs = [A, B]
        A.E(f"prefs.finAsk={'true' if host_fa else 'false'}; prefs.ddAsk={'true' if host_fa else 'false'}; savePrefs()")
        B.E(f"prefs.finAsk={'true' if guest_fa else 'false'}; prefs.ddAsk={'true' if guest_fa else 'false'}; savePrefs()")
        A.E("match.leg.p[1].score = 40; save(); render()"); synced(devs, code); to_b(A, devs, code)
        B.E("gameTap({score:'40'})")
        if B.E("!!pending"): B.E("gameTap({fin:'2'})")
        if B.E("!!ddAsk"): B.E("gameTap({dd:'1'})")
        until(lambda: not B.E("gOut.length"), 15); synced(devs, code)
        last = A.E("JSON.stringify(match.tlog.filter(e=>e.k==='01' && e.co).slice(-1)[0]||null)")
        want = 2 if guest_fa else 3
        ok(G, f"scoreboard asks {'yes' if host_fa else 'no'}, phone asks {'yes' if guest_fa else 'no'}: the phone's checkout is applied once, with the phone's answer ({want} darts), devices identical",
           last and json.loads(last)["darts"] == want and norm(A) == norm(B) and "didn't accept" not in said(B), (last, said(B)[-120:]))
        errs = A.errs + B.errs; ok(G, "no JavaScript errors", not errs, errs[:3])
        for d in devs: d.ctx.close()

def takeover_midwrite(br):
    G = "TAKEOVER"
    A = dev(br, "A", "tk-a@example.com", "Ann Host"); S = dev(br, "S", "tk-s@example.com", "Sue Watch")
    code = t4.host(A, "501", ["Ann Host", "Cal"], 1, 3); t4.join(S, A, code, watch=True)
    seen = []
    for v in (20, 19, 18, 17, 16, 15, 14, 13, 12, 11):
        seen.append(A.pg.evaluate(RAW)); A.E(f"submitScore({v})")                  # no waiting: writes still in flight
    seen.append(A.pg.evaluate(RAW))
    A2 = t4.wire(Dev(br, "A2")); A2.open().auth("tk-a@example.com"); A2.E("prefs.anim=false; savePrefs()"); A2.pg.evaluate(t5.HOOK)
    A2.click(".home-online"); A2.pg.fill("#joincode", code); A2.click('[data-act="join"]')
    until(lambda: A2.pg.locator('.ov [data-act="takeOver"]').is_visible(), 20); A2.E("takeOverScoreboard()")
    until(lambda: A2.E("online && online.host") and not A.E("online.host"), 30); synced([A, A2, S], code, 60); time.sleep(1.5)
    final = A2.pg.evaluate(RAW)
    idx = seen.index(final) if final in seen else -1
    ok(G, "takeover while the old scoreboard is still writing: one scoreboard, every device identical, nothing duplicated",
       A2.E("online.host") and not A.E("online.host") and norm(A) == norm(A2) == norm(S) and idx >= 0, (idx, len(seen)))
    A2.E("undo()"); until(lambda: rev(code) and A2.E("online && !commitsOut"), 10); synced([A, A2, S], code)
    ok(G, "…the new scoreboard's undo matches the score shown (goes back exactly one step)", idx > 0 and A2.pg.evaluate(RAW) == seen[idx - 1] and norm(A) == norm(S), idx)
    errs = A.errs + A2.errs + S.errs; ok(G, "no JavaScript errors", not errs, errs[:3])
    for d in (A, A2, S): d.ctx.close()

def tap_to_set(br):
    G = "TAPSET"
    A, B, code = two(br, "ts"); devs = [A, B]; to_b(A, devs, code)
    before = B.E("match.leg.p[1].score")
    for ch in str(before - 46): B.E(f"gameTap({{digit:'{ch}'}})")
    B.E("gameTap({remainder:'1'})"); until(lambda: not B.E("gOut.length"), 15); synced(devs, code)
    ok(G, "Tap-to-Set from a guest phone: typing the new remaining score and tapping it scores 46 on the scoreboard; identical",
       A.E("match.leg.p[1].score") == before - 46 and A.E("match.tlog[match.tlog.length-1].v") == 46 and norm(A) == norm(B))
    ns = (A.E("JSON.stringify(window.dartsNetStats)"), B.E("JSON.stringify(window.dartsNetStats)"))
    ok(G, "connection timings are measured (scoreboard saves, phone moves) for the staging banner",
       json.loads(ns[0])["save"] and json.loads(ns[1])["move"] and all(0 <= v < 30000 for v in json.loads(ns[0])["save"] + json.loads(ns[1])["move"]), ns)
    to_b(A, devs, code); r0 = rev(code)
    for ch in "999": B.E(f"gameTap({{digit:'{ch}'}})")
    B.E("gameTap({remainder:'1'})"); time.sleep(1.5)
    ok(G, "…an impossible new score is refused on the phone with a message, nothing sent", rev(code) == r0 and "Invalid new score" in said(B) and not B.E("gOut.length"))
    errs = A.errs + B.errs; ok(G, "no JavaScript errors", not errs, errs[:3])
    for d in devs: d.ctx.close()

def camera_guest(br):
    G = "CAMERA"
    for game, darts, check in [
        ("501", [{"n": 20, "m": 3}, {"n": 20, "m": 3}, {"n": 20, "m": 1}], "match.tlog.filter(e=>e.k==='01').slice(-1)[0].v===140"),
        ("cricket", [{"n": 20, "m": 3}, {"n": 19, "m": 2}, {"n": 5, "m": 1}], "match.leg.p[1].marks[20]===3 && match.leg.p[1].marks[19]===2 && match.cur===0"),
        ("shanghai", [{"n": 1, "m": 3}, {"n": 1, "m": 1}, {"n": 7, "m": 1}], "match.cur===0 && match.leg.p[1].total===4"),
        ("halveit", [{"n": 20, "m": 1}, {"n": 20, "m": 2}, {"n": 3, "m": 1}], "match.cur===0 && match.leg.p[1].total===60"),
        ("catch40", [{"n": 17, "m": 3}, {"n": 5, "m": 2}], "(e=>e.k==='co' && e.p===1 && e.co && e.darts===2 && e.start===61)(match.tlog[match.tlog.length-1])"),
        ("catch40", [{"n": 20, "m": 3}, {"n": 1, "m": 1}], "(e=>e.k==='co' && e.p===1 && e.bust && e.start===61)(match.tlog[match.tlog.length-1])"),
        ("catch40", [{"n": 20, "m": 1}, {"n": 5, "m": 1}, {"n": 0, "m": 0}], "(e=>e.k==='co' && e.p===1 && !e.bust && e.v===25 && e.left===36)(match.tlog[match.tlog.length-1])"),
    ]:
        A, B, code = two(br, f"cam{game}{len(darts)}{darts[-1]['m']}", game); devs = [A, B]
        if A.E("match.cur") != 1:
            A.E("dialog=null; match.cur=1; save(); render()"); synced(devs, code)
        r0 = rev(code)
        B.E(f"screen='game'; camApply({json.dumps(darts)})"); until(lambda: not B.E("gOut.length"), 15); synced(devs, code)
        ok(G, f"camera darts on a guest's own device ({game}): sent as taps, applied by the scoreboard, devices identical",
           rev(code) > r0 and A.E(check) and norm(A) == norm(B), (rev(code) - r0, A.E("JSON.stringify(match.leg.p[1])")[:200]))
        errs = A.errs + B.errs; ok(G, f"no JavaScript errors ({game})", not errs, errs[:3])
        for d in devs: d.ctx.close()

def idb_quota(br):
    G = "IDBQUOTA"
    L = dev(br, "L", "iq-a@example.com", "Ann")
    L.pg.evaluate(t5.LOCAL_BUILD, {"game": "cricket", "players": ["Ann", "Bob"]})
    # the browser's own IndexedDB refuses every write, as a full device does
    L.E("IDBObjectStore.prototype.put = function(){ throw new DOMException('The quota has been exceeded.', 'QuotaExceededError'); }")
    r = drive(L, quiet=False, legs=8, every=200, pause=0)
    time.sleep(0.5); L.E("save()")
    txt, b = said(L), bar(L)
    ok(G, f"IndexedDB full (simulated): one clear 'nearly full' warning and a lasting note; scoring carries on ({r['acts']} moves)",
       "storage is nearly full" in txt and "still being saved" in txt and "Storage nearly full" in b and r["legs"] == 8 and txt.count("nearly full") == 1, (txt[-160:], b))
    before = L.pg.evaluate(RAW); larc = L.E("JSON.parse(localStorage.getItem(KEY3)).larc")
    L.pg.reload(); until(lambda: L.E("typeof localLoading!=='undefined' && !localLoading && !!match && !!user && screen!=='loading'"), 30)
    ok(G, "…the saved game never points at blocks IndexedDB didn't confirm: reload brings back the whole match byte-identical",
       L.pg.evaluate(RAW) == before and not larc, larc)
    errs = L.errs; ok(G, "no JavaScript errors", not errs, errs[:3])
    L.ctx.close()

def drive(d, **cfg): return t4.drive(d, **cfg)

def reduced_motion(br):
    G = "MOTION"
    res = {}
    for rm in ("reduce", "no-preference"):
        D = dev(br, "M" + rm[:2], f"rm-{rm[:2]}@example.com", "Ann"); D.pg.emulate_media(reduced_motion=rm)
        D.E("prefs.anim=true; prefs.deaths=true; prefs.halveFx=true; prefs.animReduced=false; applyPrefs(); dialog=null; Object.assign(settings,{game:'killer',players:['Ann','Bob'],teams:'0',bot:0,firstThrow:'0',links:[],lives:3}); startMatch(); screen='game'; render()")
        D.E("pickNumber(20); render()"); D.E("pickNumber(19); render()")
        n0 = D.E("document.querySelectorAll('.rpov').length")
        for _ in range(40):
            if D.E("!!(match.leg.p[1].out || match.over)"): break
            if D.E("match.cur")==0:
                killer = D.E("match.leg.p[0].lives >= (match.opts.lives||3)")
                D.E("killerDart(19,3)" if killer else "killerDart(20,1)"); D.E("killerDart(19,3)" if killer else "killerDart(20,1)")
            D.E("if(match && !match.over) cricketRest(); render()")
        D.pg.wait_for_timeout(500)
        res[rm] = dict(death=D.E("document.querySelectorAll('.rpov').length") > n0, bob_out=D.E("!!(match.leg.p[1].out || match.over)"))
        D.E("dialog=null; Object.assign(settings,{game:'halveit',players:['Ann','Bob'],teams:'0',bot:0,firstThrow:'0',links:[]}); startMatch(); screen='game'; render()")
        D.E("match.leg.p[0].total = 40; save(); render(); cricketRest(); render()"); D.pg.wait_for_timeout(250)
        res[rm]["halve"] = D.E("!!document.getElementById('halveblock') || halveBusy")
        res[rm]["errs"] = D.errs
        D.ctx.close()
    ok(G, "OS reduced motion: no Killer death animation and no Halve-It halving animation (both play without it)",
       not res["reduce"]["death"] and not res["reduce"]["halve"] and res["no-preference"]["death"] and res["no-preference"]["halve"] and res["reduce"]["bob_out"], res)
    ok(G, "no JavaScript errors", not res["reduce"]["errs"] and not res["no-preference"]["errs"], res)

def rollback(br):
    """local saves across a rollback and a roll-forward (same browser, production client and this branch)"""
    G = "ROLLBACK"
    d = Dev(br, "R"); d.open(); d.pg.wait_for_selector("#authform", timeout=30000)
    d.E("prefs.anim=false; savePrefs(); dialog=null; Object.assign(settings,{game:'cricket',players:['Ann','Bob'],teams:'0',bot:0,firstThrow:'0',links:[],legs:15,sets:1}); startMatch(); screen='game'; render()")
    t4.drive(d, quiet=False, legs=4, every=500, pause=0); d.E("save()")
    new_settings = d.E("JSON.stringify(settings)")
    d.pg.goto(f"{h.ORIG}/old/index.html"); d.pg.wait_for_timeout(1500)
    old_ok = d.pg.evaluate("()=>typeof T==='function' ? T('JSON.stringify({m: match ? match.id : null, s: settings.game, p: settings.players})') : null")
    ok(G, "rollback: the production app opens on a device that used this version (no crash, no half-read game, settings kept)",
       old_ok and json.loads(old_ok)["m"] is None and json.loads(old_ok)["s"] == "cricket" and not d.errs, (old_ok, d.errs[:2]))
    d.E("dialog=null; Object.assign(settings,{game:'501',players:['Ann','Bob'],teams:'0',bot:0,firstThrow:'0',links:[]}); startMatch(); screen='game'; submitScore(60); submitScore(45); save()")
    old_match = d.pg.evaluate("()=>T('JSON.stringify(match)')")
    d.pg.goto(f"{h.ORIG}/new/index.html"); d.pg.wait_for_timeout(1500)
    ok(G, "roll-forward: a game saved by the production app is picked up by this version, with its undo steps",
       d.pg.evaluate("()=>T('JSON.stringify(match)')") == old_match and d.E("hist.length") == 2 and not d.errs, d.errs[:2])
    d.ctx.close()

PASTE = """([sel, v]) => { const el = document.querySelector(sel); el.focus(); el.value = v;
  el.dispatchEvent(new InputEvent('input', { bubbles:true, inputType:'insertFromPaste', data:v })); return el.value; }"""
def join_code(br):
    G = "JOINCODE"
    A = dev(br, "A", "jc-a@example.com", "Ann Host"); B = dev(br, "B", "jc-b@example.com", "Bob Guest"); C = dev(br, "C", "jc-c@example.com", "Cal Link")
    code = t4.host(A, "501", ["Ann Host", "Bob Guest", "Cal Link"], 1, 3)
    B.click(".home-online"); B.pg.fill("#joincode", f" {code[:2].lower()} {code[2:].lower()} ")
    typed = B.E("document.getElementById('joincode').value")
    B.E("document.getElementById('joincode').value=''")
    pasted = B.pg.evaluate(PASTE, ["#joincode", f"  {code[:2]}-{code[2:].lower()} \n"])
    B.click('[data-act="join"]')
    ok(G, "room code typed or pasted with spaces, a dash, lower case or a new line is read as the code and joins",
       typed == code and pasted == code and until(lambda: B.pg.locator('.ov [data-act="confirmJoin"]').count(), 8), (typed, pasted, said(B)[-80:]))
    until(lambda: A.E("!!(online && online.host)"), 5); A.E("loadInviteKeys()"); until(lambda: A.E("!!inviteKeys"), 8)
    link = A.E("inviteLink('player')")
    C.click(".home-online"); C.pg.evaluate(PASTE, ["#joincode", f"Join my darts game: {link}"]); C.click('[data-act="join"]')
    claim = until(lambda: C.pg.locator('.ov [data-claim="2"]').is_visible(), 10)
    mem = admin("GET", f"games/{code}/members/{C.E('user.uid')}", NS) or {}
    ok(G, "a whole player invitation link pasted into the code box joins through the link (member straight away, seat dialog)",
       claim and mem.get("role") == "player", (mem, C.E("JSON.stringify(joinState && joinState.mode)")))
    errs = A.errs + B.errs + C.errs; ok(G, "no JavaScript errors", not errs, errs[:3])
    for d in (A, B, C): d.ctx.close()

def rules_order(br):
    """If the new app goes live while the database still has today's production rules (or the rules are rolled back
    to them), online play still works: those rules let any signed-in user read/write games."""
    G = "RULESORDER"
    h.admin("PUT", ".settings/rules", NS, open(os.path.join(h.ROOT, "rules", "previous", "production.observed.json"), "rb").read())
    try:
        A, B, code = two(br, "ro"); devs = [A, B]
        A.E("submitScore(60)"); synced(devs, code); to_b(A, devs, code)
        B.E("gameTap({score:'45'})"); until(lambda: not B.E("gOut.length"), 15); synced(devs, code)
        A.E("undo()"); until(lambda: A.E("online && !commitsOut"), 10); synced(devs, code)
        ok(G, "new app under today's production rules: host, guest score, undo all work; devices identical",
           norm(A) == norm(B) and A.E("match.tlog.length") >= 1, (said(A)[-100:], said(B)[-100:]))
        errs = A.errs + B.errs; ok(G, "no JavaScript errors", not errs, errs[:3])
        for d in devs: d.ctx.close()
    finally:
        h.set_rules(NS, "transitional")

def main():
    site = os.path.join(OUT, "site")
    h.build_site(os.path.join(site, "new"), h.wt_src, NS); h.build_site(os.path.join(site, "old"), h.git_src, NS); h.set_rules(NS, "transitional")
    srv = h.serve(site)
    only = os.environ.get("P6_ONLY")
    with sync_playwright() as p:
        h.Dev.__init__.__defaults__ = ("new", True)
        for name, fn in (("pending", pending), ("prefs", prefs_mismatch), ("takeover", takeover_midwrite), ("tapset", tap_to_set),
                         ("camera", camera_guest), ("idbquota", idb_quota), ("motion", reduced_motion), ("rollback", rollback), ("rulesorder", rules_order), ("joincode", join_code)):
            if only and name not in only.split(","): continue
            br = p.chromium.launch(executable_path=os.environ.get("CHROME", "/usr/bin/google-chrome"))
            try: fn(br)
            except Exception as e:
                import traceback; traceback.print_exc(); ok(name, f"{name} completed", False, e)
            br.close()
    srv.shutdown()
    json.dump({"results": h.R}, open(os.path.join(OUT, "phase6_results.json"), "w"), indent=1, default=str)
    fails = [r for r in h.R if r[1] != "PASS"]
    print(f"TOTAL {len(h.R)-len(fails)}/{len(h.R)} PASS"); sys.exit(1 if fails else 0)

if __name__ == "__main__":
    main()
