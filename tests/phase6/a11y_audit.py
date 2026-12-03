#!/usr/bin/env python3
"""Phase 6: responsive layout, touch-target and axe-core accessibility audit on the main screens at phone,
Fold cover, Fold unfolded and tablet sizes; production and branch side by side. Usage: a11y.py <url> <label>"""
import json, sys
from playwright.sync_api import sync_playwright
URL, LABEL = sys.argv[1], sys.argv[2]
import os; AXE = open(os.environ.get("AXE", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "node_modules", "axe-core", "axe.min.js"))).read()
SIZES = [(344, 882, "fold-cover"), (412, 915, "phone"), (884, 1104, "fold-open"), (711, 1066, "tab-portrait"), (1138, 639, "tab-landscape")]
SCREENS = [
  ("home", "dialog=null; match=null; screen=profilesOn()?'home':'setup'; setupStep=1; render()"),
  ("setup2", "dialog=null; screen='setup'; settings.game='501'; setupStep=2; render()"),
  ("setup3", "dialog=null; screen='setup'; settings.players=['Ann','Bob','Cat','Dan']; setupStep=3; render()"),
  ("settings", "dialog=null; screen='settings'; render()"),
]
for g, n in [("501", 2), ("501", 4), ("cricket", 2), ("cricket", 4), ("killer", 4), ("halveit", 3), ("shanghai", 2), ("bobs", 2), ("countup", 2), ("c121", 1), ("catch40", 2), ("medley", 2), ("cutthroat", 3), ("hammer", 2), ("atc", 2), ("golf", 2), ("baseball", 2), ("jdc", 2)]:
    SCREENS.append((f"{g}-{n}p", "dialog=null; Object.assign(settings,{game:'%s',players:%s,teams:'0',bot:0,firstThrow:'0',links:[]}); startMatch(); screen='game'; render()" % (g, json.dumps(["Ann", "Bob", "Cat", "Dan"][:n]))))
SCREENS.append(("menu", "dialog='quit'; render()"))
TARGETS = r"""()=>{
  const out = { overflowX: document.documentElement.scrollWidth > innerWidth + 1, small: [], under44: 0, total: 0, clipped: [] };
  for(const e of document.querySelectorAll('button,a[href],input,select,[role=button],[data-act],[data-score],[data-digit]')){
    if(e.closest('#stg-banner')) continue;
    const cs = getComputedStyle(e); if(cs.visibility==='hidden' || cs.display==='none') continue;
    const r = e.getBoundingClientRect(); if(r.width<1 || r.height<1) continue;
    if(e.disabled) continue;
    out.total++;
    if(Math.min(r.width, r.height) < 44) out.under44++;
    if((r.width < 24 || r.height < 24) && !(e.tagName==='A' && cs.display==='inline')) out.small.push([e.tagName.toLowerCase()+'.'+String(e.className).split(' ')[0], (e.textContent||e.getAttribute('aria-label')||'').trim().slice(0,14), Math.round(r.width), Math.round(r.height)]);
    if(r.right > innerWidth + 1 || r.left < -1) out.clipped.push([String(e.className).split(' ')[0], (e.textContent||'').trim().slice(0,14)]);
  }
  return out;
}"""
res = {}
with sync_playwright() as p:
    b = p.chromium.launch(executable_path="/usr/bin/google-chrome")
    for w, h, tag in SIZES:
        ctx = b.new_context(viewport={"width": w, "height": h}, reduced_motion="reduce")
        pg = ctx.new_page(); pg.goto(URL); pg.wait_for_timeout(300); pg.add_script_tag(content=AXE)
        pg.evaluate("()=>T(`prefs.anim=false; applyPrefs()`)")
        for name, js in SCREENS:
            try: pg.evaluate("c=>T(c)", js)
            except Exception as e: res[f"{tag}|{name}"] = {"error": str(e)[:120]}; continue
            pg.wait_for_timeout(30)
            t = pg.evaluate(TARGETS)
            ax = pg.evaluate("""async()=>{ const r = await axe.run(document, { runOnly:{ type:'tag', values:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa'] }, rules:{ 'color-contrast':{ enabled:false } } });
              return r.violations.map(v=>({ id:v.id, impact:v.impact, n:v.nodes.length, ex:v.nodes.slice(0,2).map(n=>n.target.join(' ')) })); }""")
            res[f"{tag}|{name}"] = dict(t, axe=ax)
        ctx.close()
    b.close()
os.makedirs(os.path.join(os.path.dirname(os.path.abspath(__file__)), "out"), exist_ok=True); json.dump(res, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", f"a11y_{LABEL}.json"), "w"), indent=0)
ov = [k for k, v in res.items() if v.get("overflowX")]; sm = {k: v["small"] for k, v in res.items() if v.get("small")}; cl = {k: v["clipped"] for k, v in res.items() if v.get("clipped")}
axs = {}
for k, v in res.items():
    for a in v.get("axe", []): axs.setdefault(a["id"], []).append((k, a["n"], a["impact"], a["ex"]))
print(LABEL, "screens:", len(res), "horizontal overflow:", ov[:8])
print("targets < 24px:", sum(len(v) for v in sm.values()), list(sm.items())[:6])
print("clipped:", list(cl.items())[:5])
print("under 44px (share):", round(sum(v.get("under44", 0) for v in res.values()) / max(1, sum(v.get("total", 0) for v in res.values())), 3))
for k, v in axs.items(): print("AXE", k, v[0][2], len(v), "screens; e.g.", v[0][0], v[0][3])
