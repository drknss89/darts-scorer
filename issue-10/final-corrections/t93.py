# Cricket target tap areas (effective, via elementFromPoint) and layout identical to production
import json, sys
from playwright.sync_api import sync_playwright
R=[]
def ok(n,c,x=""): R.append(c); print("PASS" if c else "FAIL",n,str(x)[:400],flush=True)
SZ=[(344,882,"foldcover"),(360,780,"cover"),(412,915,"phone"),(884,1104,"fold"),(711,1066,"tabp"),(1138,639,"tabl")]
M="""()=>{const t=[...document.querySelectorAll('.cg .cnum,.cg .cmod')];
 const rects=t.map(x=>{const r=x.getBoundingClientRect();return [r.x,r.y,r.width,r.height]});
 let minHit=999, minVis=999, wrong=0;
 for(const x of t){ const r=x.getBoundingClientRect(); minVis=Math.min(minVis,r.height); const cx=r.left+r.width/2; let n=0;
   for(let y=Math.floor(r.top-12); y<=Math.ceil(r.bottom+12); y++){ const e=document.elementFromPoint(cx,y); if(e===x) n++; else if(e&&e!==x&&y>=r.top+1&&y<=r.bottom-1) wrong++; }
   minHit=Math.min(minHit,n); }
 const cg=document.querySelector('.cg'), rows=[...new Set(rects.map(r=>Math.round(r[1])))].sort((a,b)=>a-b);
 return {minHit, minVis:Math.round(minVis*10)/10, wrong, rects:JSON.stringify(t.filter(x=>x.classList.contains('cnum')).map(x=>{const r=x.getBoundingClientRect();return [Math.round(r.x),Math.round(r.y),Math.round(r.width),Math.round(r.height)]})),
  dock:JSON.stringify([...document.querySelectorAll('.dock button')].map(x=>{const r=x.getBoundingClientRect();return [Math.round(r.x),Math.round(r.y),Math.round(r.width),Math.round(r.height)]})),
  scroll:document.getElementById('board').scrollWidth>document.getElementById('board').clientWidth+1}}"""
with sync_playwright() as p:
  b=p.chromium.launch(executable_path="/usr/bin/google-chrome")
  short=[]; moved=[]; wrong=[]; base={}; worst={}
  for w,h,tag in SZ:
    for url in ["testmain2.html","test.html"]:
      pg=b.new_context(viewport={"width":w,"height":h}).new_page(); pg.goto(f"http://localhost:8765/{url}"); pg.wait_for_timeout(150)
      for st in ["classic","metallic","arcade","tournament"]:
        for ts in ["normal","large","xl"]:
          for np in [2,3,4]:
            pg.evaluate("a=>T(`prefs.keypadStyle='${a[0]}'; prefs.textSize='${a[1]}'; prefs.anim=false; applyPrefs(); dialog=null; match=null; Object.assign(settings,{game:'cricket',players:${a[2]},firstThrow:'0',teams:'0',bot:0}); startMatch(); screen='game'; render()`)",[st,ts,json.dumps(["Ann","Bob","Cy","Di"][:np])])
            m=pg.evaluate(M); k=(tag,st,ts,np)
            if url=="testmain2.html": base[k]=m; continue
            if m["minHit"]<44: short.append((k,m["minHit"]))
            if m["wrong"]>base[k]["wrong"]: wrong.append((k,m["wrong"],base[k]["wrong"]))
            if m["rects"]!=base[k]["rects"] or m["dock"]!=base[k]["dock"] or m["scroll"]: moved.append(k)
            worst[k]=(base[k]["minHit"],m["minHit"],base[k]["minVis"],m["minVis"])
      pg.close()
  ok("every Cricket target's tap area is at least 44 px tall (all sizes, styles, text sizes, 2–4 players)", not short, short[:8])
  ok("no more mis-taps inside a button than production (production has 1px row overlaps at XL text on the Fold cover)", not wrong, wrong[:5])
  ok("number buttons and keypad exactly where production has them (no movement), no sideways scroll", not moved, moved[:8])
  small=[(k,v) for k,v in worst.items() if v[0]<44]
  print("production → branch tap height, visible height (configs under 44 in production):", len(small)); [print(" ",k,v) for k,v in small[:12]]
  sys.exit(0 if all(R) else 1)
