#!/usr/bin/env python3
"""Phase 6 contrast audit: every visible text element on the main screens, for all presets and light custom
colours, in all four keypad styles. Text against its effective background, including every colour stop of
a gradient background. WCAG AA: 4.5:1, or 3:1 for large text (>= 24px, or >= 18.66px bold). Disabled
controls are exempt (WCAG). Usage: contrast.py <url> [label]"""
import json, sys
from playwright.sync_api import sync_playwright
URL = sys.argv[1]; LABEL = sys.argv[2] if len(sys.argv) > 2 else URL
AUDIT = r"""()=>{
  const parse = s => { const m = String(s).match(/rgba?\(([^)]+)\)/); if(!m) return null; const p = m[1].split(/[ ,\/]+/).filter(Boolean).map(Number); return { r:p[0], g:p[1], b:p[2], a: p.length>3 ? p[3] : 1 }; };
  const lum = c => { const f = v => { v/=255; return v<=.03928 ? v/12.92 : Math.pow((v+.055)/1.055, 2.4); }; return .2126*f(c.r)+.7152*f(c.g)+.0722*f(c.b); };
  const cr = (a,b) => { const x = lum(a), y = lum(b); return (Math.max(x,y)+.05)/(Math.min(x,y)+.05); };
  const over = (top, bot) => ({ r: top.r*top.a + bot.r*(1-top.a), g: top.g*top.a + bot.g*(1-top.a), b: top.b*top.a + bot.b*(1-top.a), a:1 });
  const bgsOf = el => {           // candidate background colours behind el (gradient stops included), composited
    const layers = [];
    for(let e = el; e; e = e.parentElement){
      const cs = getComputedStyle(e);
      const img = cs.backgroundImage, stops = img && img!=="none" ? (img.match(/rgba?\([^)]+\)/g) || []).map(parse) : [];
      const bc = parse(cs.backgroundColor);
      if(stops.length){ layers.push(stops); if(stops.every(s=>s.a>=.99)) break; }
      if(bc && bc.a>0){ layers.push([bc]); if(bc.a>=.99) break; }
    }
    let out = [{ r:0, g:0, b:0, a:1 }];      // the page canvas is dark
    for(let i=layers.length-1;i>=0;i--){ const next = []; for(const t of layers[i]) for(const b of out) next.push(over(t, b)); out = next.slice(0, 12); }
    return out;
  };
  const res = [];
  const els = [...document.querySelectorAll("body *")].filter(e=>{
    if(!e.offsetParent && getComputedStyle(e).position!=="fixed") return false;
    if(e.closest("[aria-hidden=true],svg,canvas,.sr-only,#stg-banner")) return false;
    if(e.matches(":disabled") || e.closest(":disabled,[aria-disabled=true]")) return false;
    return [...e.childNodes].some(n=>n.nodeType===3 && n.textContent.trim());
  });
  for(const e of els){
    const cs = getComputedStyle(e); if(cs.visibility==="hidden" || +cs.opacity===0) continue;
    const r = e.getBoundingClientRect(); if(r.width<2 || r.height<2) continue;
    const fg = parse(cs.color); if(!fg) continue;
    const size = parseFloat(cs.fontSize), bold = +cs.fontWeight>=700, large = size>=24 || (bold && size>=18.66);
    const bgs = bgsOf(e), worst = Math.min(...bgs.map(b=>cr(over(fg,b), b)));
    const need = large ? 3 : 4.5;
    if(worst < need) res.push({ sel: e.tagName.toLowerCase() + (e.className && typeof e.className==="string" ? "." + e.className.trim().split(/\s+/).slice(0,2).join(".") : ""), text: e.textContent.trim().slice(0,18), ratio: Math.round(worst*100)/100, need });
  }
  return res;
}"""
THEMES = [{"preset": p} for p in ["icon", "classic", "pub", "ocean", "sunset", "pink", "gold", "steel"]] + \
         [{"preset": "custom", "custom": {"accent": a, "hl": h, "bg": "#0b0b0c"}} for a, h in
          [("#ffeb3b", "#ffffff"), ("#ffffff", "#ffd60a"), ("#b3e5fc", "#ffffff"), ("#c8e6c9", "#f0d4a4"), ("#ffcdd2", "#8be6ff"), ("#f0f0f0", "#ffffff"), ("#9ccc65", "#ffeb3b"), ("#000000", "#ffffff"), ("#3a0ca3", "#4361ee")]]
SCREENS = [
  ("home", "dialog=null; match=null; screen=profilesOn()?'home':'setup'; render()"),
  ("setup1", "dialog=null; screen='setup'; setupStep=1; render()"),
  ("setup2", "dialog=null; screen='setup'; settings.game='501'; setupStep=2; render()"),
  ("setup3", "dialog=null; screen='setup'; setupStep=3; render()"),
  ("settings", "dialog=null; screen='settings'; render()"),
  ("501", "dialog=null; Object.assign(settings,{game:'501',players:['Ann','Bob'],teams:'0',bot:0,firstThrow:'0',links:[]}); startMatch(); screen='game'; render()"),
  ("501typing", "calcKey('6'); render()"),
  ("cricket", "dialog=null; Object.assign(settings,{game:'cricket',players:['Ann','Bob','Cat'],teams:'0',bot:0,firstThrow:'0',links:[]}); startMatch(); screen='game'; render()"),
  ("killer", "dialog=null; Object.assign(settings,{game:'killer',players:['Ann','Bob','Cat'],teams:'0',bot:0,firstThrow:'0',links:[]}); startMatch(); screen='game'; render()"),
  ("halveit", "dialog=null; Object.assign(settings,{game:'halveit',players:['Ann','Bob'],teams:'0',bot:0,firstThrow:'0',links:[]}); startMatch(); screen='game'; render()"),
  ("shanghai", "dialog=null; Object.assign(settings,{game:'shanghai',players:['Ann','Bob'],teams:'0',bot:0,firstThrow:'0',links:[]}); startMatch(); screen='game'; render()"),
  ("c121", "dialog=null; Object.assign(settings,{game:'c121',players:['Ann'],teams:'0',bot:0,firstThrow:'0',links:[]}); startMatch(); screen='game'; render()"),
  ("menu", "dialog='quit'; render()"),
]
out = {}
with sync_playwright() as p:
    b = p.chromium.launch(executable_path="/usr/bin/google-chrome")
    pg = b.new_context(viewport={"width": 884, "height": 1104}).new_page(); pg.goto(URL); pg.wait_for_timeout(300)
    for th in THEMES:
        for style in ["classic", "metallic", "arcade", "tournament"]:
            pg.evaluate("a=>T(`theme=${JSON.stringify(a[0])}; applyTheme(); prefs.keypadStyle='${a[1]}'; prefs.anim=false; applyPrefs()`)", [th, style])
            for name, js in SCREENS:
                if style != "classic" and name in ("home", "setup1", "setup2", "setup3", "settings"): continue
                try: pg.evaluate("c=>T(c)", js)
                except Exception as e: continue
                pg.wait_for_timeout(20)
                for f in pg.evaluate(AUDIT):
                    key = f"{th.get('preset')}{'' if th.get('preset')!='custom' else ':'+th['custom']['accent']}|{style}|{name}|{f['sel']}"
                    out.setdefault(key, f)
    b.close()
import os; os.makedirs(os.path.join(os.path.dirname(os.path.abspath(__file__)), "out"), exist_ok=True); json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", f"contrast_{LABEL}.json"), "w"), indent=0)
print(LABEL, "low-contrast element kinds:", len(out))
