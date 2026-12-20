"""GAME-01 independent offline regression harness (Claude). Serves each pinned clean checkout on 127.0.0.1, aborts every
other request, blocks service workers, injects ONE identical in-memory hook line, records JSON evidence per version."""
import asyncio, json, hashlib, pathlib, sys
from playwright.async_api import async_playwright
HOOK_ANCHOR = "else render();\n})();\n</script>"
HOOK = "else render();\nwindow.__qaEval = s => eval(s);\n})();\n</script>"
INIT = """(() => { let s = 20261220; Math.random = () => { s = (s * 1103515245 + 12345) % 2147483648; return s / 2147483648; };
  let t = 1766210000000; Date.now = () => (t += 1000); })();"""
OUT = pathlib.Path("/tmp/g01ev")
WIDTHS = (320, 412, 768, 1280)
LIB = r"""(() => {
const Q = {};
Q.start = (s) => { settings = Object.assign(JSON.parse(JSON.stringify(settings)), { teams: "0", teamOf: [], bot: 0, botLast: undefined,
  players: ["Solo"], firstThrow: "0", legs: 1, sets: 1, inMode: "straight", outMode: "double" }, s); startMatch(); return { screen, game: match.game }; };
Q.g1 = () => {
  const out = { solver: [], rec: [], hasRec: typeof recommendedCheckout === "function" };
  for (let s = 0; s <= 180; s++) for (const l of [1, 2, 3]) for (const d of [false, true]) {
    out.solver.push([s, l, d, checkout(s, l, d)]);
    if (out.hasRec) out.rec.push([s, l, d, recommendedCheckout(s, l, d)]);
  }
  out.table = typeof RECOMMENDED_DOUBLE_OUT === "object" ? Object.assign({}, RECOMMENDED_DOUBLE_OUT) : null;
  out.frozen = out.table ? Object.isFrozen(RECOMMENDED_DOUBLE_OUT) : null;
  out.prefDef = JSON.parse(JSON.stringify(PREF_DEF)); out.settingsKeys = Object.keys(settings).sort();
  const sv = screen, ss = settingsSection; screen = "settings"; out.settingsPrefs = []; out.sections = SETTINGS_SECTIONS.map(x => x[0]);
  for (const sec of out.sections) { settingsSection = sec; render();
    out.settingsPrefs.push(...[...document.querySelectorAll("[data-pref]")].map(e => sec + ":" + e.getAttribute("data-pref") + "=" + (e.getAttribute("data-val") || ""))); }
  out.settingsPrefs.sort(); settingsSection = ss; screen = sv; render();
  return out;
};
Q.dispOf = () => { const d = document.querySelector(".dock .disp"); return d ? { text: d.textContent.trim(), co: d.classList.contains("co"), typed: d.classList.contains("typed") } : null; };
Q.g2 = () => {
  const r = { x01: [], co: [] };
  Q.start({ game: "501" });
  for (let s = 41; s <= 170; s++) { match.leg.p[0].score = s; render(); r.x01.push([s, Q.dispOf()]); }
  Q.start({ game: "c121" });
  for (let s = 41; s <= 170; s++) { match.leg.p[0].left = s; render(); r.co.push([s, Q.dispOf()]); }
  return r;
};
Q.state = () => JSON.parse(JSON.stringify({ tlog: match.tlog, leg: match.leg, over: match.over, cur: match.cur, players: match.players, game: match.game }));
window.__qa = Q; return true;
})()"""

async def setup(pw, port, width):
    b = await pw.chromium.launch(channel="chrome", headless=True)
    ctx = await b.new_context(service_workers="block", viewport={"width": width, "height": 900})
    info = {"blocked": [], "served": {}}
    async def route(r):
        u = r.request.url
        if not u.startswith("http://127.0.0.1:%d/" % port): info["blocked"].append(u.split("?")[0][:90]); return await r.abort()
        if u.split("?")[0].endswith("/index.html"):
            resp = await r.fetch(); body = await resp.text()
            assert body.count(HOOK_ANCHOR) == 1, "hook anchor"
            info["served"]["original_sha256"] = hashlib.sha256(body.encode()).hexdigest()
            inj = body.replace(HOOK_ANCHOR, HOOK); info["served"]["injected_sha256"] = hashlib.sha256(inj.encode()).hexdigest()
            return await r.fulfill(response=resp, body=inj)
        await r.continue_()
    await ctx.route("**/*", route); await ctx.add_init_script(INIT)
    pg = await ctx.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:300]))
    await pg.goto("http://127.0.0.1:%d/index.html" % port)
    await pg.wait_for_function("typeof window.__qaEval === 'function'", timeout=15000)
    await pg.evaluate("s => window.__qaEval(s)", LIB)
    return b, ctx, pg, errs, info

def ev(pg): return lambda s: pg.evaluate("s => window.__qaEval(s)", s)

async def answer_dd(pg):
    """The app's normal 'Darts thrown at a double?' question: answered with its first option, identically on both versions."""
    for _ in range(3):
        btn = await pg.query_selector(".ov button[data-dd]")
        if not btn: return
        await btn.click(); await pg.wait_for_timeout(50)


async def type_score(pg, v):
    for ch in str(v): await pg.click('.dock button.k[data-digit="%s"]' % ch)
    await pg.click('.dock button[data-act="enter"]')
    await pg.wait_for_timeout(30); await answer_dd(pg)

async def plan_to(pg, E, target):
    """Real keypad visits from the current remaining score down to `target` (each a valid 3-dart total, never bust)."""
    poss = set(await E("[...POSSIBLE]"))
    rem = await E("match.leg.p[0].score"); visits = []
    while rem - target > 180:
        v = 180 if (rem - 180 - target) not in (1,) else 177
        visits.append(v); rem -= v
    d = rem - target
    if d > 0:
        if d in poss: visits.append(d)
        else:
            a = next(x for x in range(min(d - 1, 180), 0, -1) if x in poss and (d - x) in poss); visits += [a, d - a]
    for v in visits: await type_score(pg, v)
    return visits

async def g3_x01(pw, port, width, label):
    """REAL keypad play: 501 solo double-out hints at several remainders; typed priority; undo; bust at 1; finish 40."""
    b, ctx, pg, errs, info = await setup(pw, port, width); E = ev(pg); out = {"width": width, "hints": {}, "shots": {}}
    await E('__qa.start({game:"501"})'); await pg.wait_for_selector(".dock .disp")
    for tgt in (171, 170, 169, 131, 125, 99, 41, 40):
        await plan_to(pg, E, tgt)
        d = await E("__qa.dispOf()"); lay = await pg.evaluate("""() => { const e = document.querySelector('.dock .disp'); const r = e.getBoundingClientRect();
            return { sw: e.scrollWidth, cw: e.clientWidth, sh: e.scrollHeight, ch: e.clientHeight, left: r.left, right: r.right, vw: innerWidth }; }""")
        out["hints"][str(tgt)] = {"disp": d, "layout": lay, "score": await E("match.leg.p[0].score")}
        if tgt in (170, 131, 125, 99):
            p = OUT / ("x01-%s-%d-w%d.png" % (label, tgt, width)); await pg.locator(".dock").screenshot(path=str(p))
            out["shots"][str(tgt)] = hashlib.sha256(p.read_bytes()).hexdigest()
        if tgt == 170:                                   # typed priority, then BACK clears the entry
            await pg.click('.dock button.k[data-digit="6"]'); out["typed"] = await E("__qa.dispOf()")
            await pg.click('.dock button[data-act="back"]'); out["after_back"] = await E("__qa.dispOf()")
    # undo restores score + hint
    before = await E("match.leg.p[0].score"); await type_score(pg, 20); mid = await E("match.leg.p[0].score")
    await pg.click('.dock button[data-act="back"]'); out["undo"] = {"before": before, "after_visit": mid, "after_undo": await E("match.leg.p[0].score"), "disp": await E("__qa.dispOf()")}
    # bust: from 40 enter 39 (leaves 1) -> bust, score unchanged
    await type_score(pg, 39); out["bust1"] = {"score": await E("match.leg.p[0].score"), "tlog_last": await E("match.tlog[match.tlog.length-1]")}
    # finish 40 (game shot) with the darts prompt
    await type_score(pg, 40)
    fin = await pg.query_selector_all("button[data-fin]")
    out["fin40_opts"] = [await f.get_attribute("data-fin") for f in fin if await f.is_enabled()]
    if fin: await pg.click('button[data-fin="1"]'); await answer_dd(pg)
    out["fin40_over"] = await E("!!match.over"); out["state"] = await E("__qa.state()")
    out["visits_entered"] = await E("match.tlog.filter(e=>e.k==='01').length")
    out["errors"] = errs; out["blocked"] = sorted(set(info["blocked"])); out["served"] = info["served"]
    await b.close(); return out

async def plan_to_p0(pg, E, target):
    """Two-player game: player 0's visits planned to reach `target`; player 1 presses MISS on each of its turns."""
    poss = set(await E("[...POSSIBLE]")); guard = 0
    while guard < 40:
        guard += 1
        if await E("match.cur") == 1: await pg.click('.dock button.miss[data-score="0"]'); await answer_dd(pg); continue
        rem = await E("match.leg.p[0].score"); d = rem - target
        if d == 0: return
        v = 180 if d > 180 + 1 else d if d in poss else next(x for x in range(min(d - 2, 180), 0, -1) if x in poss and (d - x) in poss)
        await type_score(pg, v)


async def g3_misc(pw, port, label):
    b, ctx, pg, errs, info = await setup(pw, port, 412); E = ev(pg); out = {}
    # shorter legal finishes
    out["shorter"] = {}
    for tgt, want in ((50, "1"), (101, "2"), (104, "2"), (107, "2"), (110, "2")):
        await E('__qa.start({game:"501"})'); await pg.wait_for_selector(".dock .disp")
        await plan_to(pg, E, tgt); hint = await E("__qa.dispOf()")
        await type_score(pg, tgt)
        opts = [await f.get_attribute("data-fin") for f in await pg.query_selector_all("button[data-fin]") if await f.is_enabled()]
        if want in opts: await pg.click('button[data-fin="%s"]' % want); await answer_dd(pg)
        last = await E("match.tlog.filter(e=>e.k==='01').slice(-1)[0]")
        out["shorter"][str(tgt)] = {"hint": hint, "opts": opts, "over": await E("!!match.over"), "last": last}
    # rematch after the last finished match
    rb = [await x.get_attribute("data-act") for x in await pg.query_selector_all(".ov button[data-act]")]
    out["rematch_buttons"] = rb
    if "rematch" in rb:
        await pg.click('.ov button[data-act="rematch"]'); await pg.wait_for_timeout(200)
        if await pg.query_selector('button[data-ft="0"]'): await pg.click('button[data-ft="0"]')
        if await pg.query_selector('button[data-act="rematchGo"]'): await pg.click('button[data-act="rematchGo"]')
        await pg.wait_for_timeout(200)
    out["after_rematch"] = {"score": await E("match.leg.p[0].score"), "over": await E("!!match.over"), "disp": await E("__qa.dispOf()")}
    # reload resumes with the same hint
    await E('__qa.start({game:"501"})'); await plan_to(pg, E, 125); before = await E("__qa.dispOf()")
    await E("save()"); await pg.reload(); await pg.wait_for_function("typeof window.__qaEval === 'function'"); await E_lib(pg)
    out["reload_screen"] = await E("screen")                         # offline: sign-in screen (Firebase blocked)
    out["reload_restored"] = {"score": await E("match && match.leg.p[0].score"), "game": await E("match && match.game")}
    await E('screen = "game"; render()')                               # navigation via the hook (auth unavailable offline)
    out["reload"] = {"before": before, "after": await E("__qa.dispOf()"), "score": await E("match && match.leg.p[0].score")}
    # hints off through the Settings control (navigation to Settings via the hook; the toggle is a real click)
    await E('__qa.start({game:"501"})'); await plan_to(pg, E, 170)
    await E('settingsFrom = "game"; settingsSection = ""; screen = "settings"; render()')
    for c in await pg.query_selector_all("button.settings-category"):
        if "scoring" in (await c.evaluate("e => e.outerHTML")): await c.click(); break
    btn = await pg.query_selector('[data-pref="hints"][data-val="false"]')
    out["hints_toggle_found"] = bool(btn)
    if btn: await btn.click()
    out["prefs_hints"] = await E("prefs.hints"); await E('screen = "game"; render()'); out["hints_off_disp"] = await E("__qa.dispOf()")
    await E("prefs.hints = true; savePrefs()")
    # double-in / straight-out
    await E('__qa.start({game:"501", inMode:"double", outMode:"straight"})'); out["double_in_start"] = await E("__qa.dispOf()")
    await E('__qa.start({game:"501", inMode:"straight", outMode:"straight"})'); await plan_to(pg, E, 170); so170 = await E("__qa.dispOf()")
    await plan_to(pg, E, 99); out["straight_out"] = {"170": so170, "99": await E("__qa.dispOf()")}
    # Medley active 501 leg
    await E('__qa.start({game:"medley", players:["A","B"], legs:3})'); out["medley_game"] = await E("match.game")
    await plan_to_p0(pg, E, 125)
    out["medley_125"] = {"disp": await E("__qa.dispOf()"), "score": await E("match.leg.p[match.cur].score"), "cur": await E("match.cur")}
    # 121 Ladder and Catch 40 (real keypad visits)
    for g, t1 in (("c121", 121), ("catch40", 61)):
        await E('__qa.start({game:"%s"})' % g); first = await E("__qa.dispOf()"); tgt = await E("match.leg.p[0].target")
        await type_score(pg, t1)
        opts = [await f.get_attribute("data-cofin") for f in await pg.query_selector_all("button[data-cofin]") if await f.is_enabled()]
        if opts: await pg.click('button[data-cofin="%s"]' % opts[-1]); await answer_dd(pg)
        out[g] = {"target1": tgt, "hint1": first, "opts": opts, "target2": await E("match.leg.p[0].target"), "hint2": await E("__qa.dispOf()"),
                  "state": await E("__qa.state()")}
    out["errors"] = errs; out["blocked"] = sorted(set(info["blocked"])); out["served"] = info["served"]
    await b.close(); return out

async def E_lib(pg): await pg.evaluate("s => window.__qaEval(s)", LIB)

async def main():
    res = {}
    async with async_playwright() as pw:
        for port, label in ((8711, "base"), (8712, "cand")):
            r = {"label": label}
            b, ctx, pg, errs, info = await setup(pw, port, 412); E = ev(pg)
            r["g1"] = await E("__qa.g1()"); r["g2"] = await E("__qa.g2()"); r["g12_errors"] = errs; r["served"] = info["served"]
            r["browser"] = b.version; await b.close()
            r["g3_x01"] = [await g3_x01(pw, port, w, label) for w in WIDTHS]
            r["g3_misc"] = await g3_misc(pw, port, label)
            (OUT / ("harness-%s.json" % label)).write_text(json.dumps(r, indent=1, sort_keys=True))
            print(label, "ok", r["browser"], r["served"])
if __name__ == "__main__": asyncio.run(main())
