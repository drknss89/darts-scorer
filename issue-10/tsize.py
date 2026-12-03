import json, random, sys
from playwright.sync_api import sync_playwright
sys.path.insert(0,"/tmp/w"); 
src=open("/tmp/w/t87s.py").read()
exec(src[src.index('GAMES='):src.index('def run(')])
MEAS="""()=>T(`(()=>{ if(!match) return null; const st={match:JSON.stringify(match),hist:JSON.stringify(hist.slice(-ONLINE_HIST)),rev:1,by:'x',updated:0}; return [JSON.stringify(st).length, JSON.stringify(match).length, (match.tlog||[]).length, !!(match.over&&match.over.type==='match'), hist.length] })()`)"""
out={}
with sync_playwright() as p:
  b=p.chromium.launch(executable_path="/usr/bin/google-chrome")
  for np,sets,legs,steps in [(8,3,3,1600),(2,4,5,1600)]:
    for game in GAMES:
      pg=b.new_context(viewport={"width":412,"height":915}).new_page(); pg.add_init_script("(()=>{let s=777;Math.random=()=>((s=(s*16807)%2147483647)/2147483647)})()")
      pg.goto("http://localhost:8765/test.html"); pg.wait_for_timeout(150); pg.add_style_tag(content=".toast{display:none!important}")
      pls=json.dumps([f"Player{i+1}" for i in range(np)])
      pg.evaluate(f"()=>T(`prefs.anim=false; prefs.finAsk=true; prefs.ddAsk=true; dialog=null; match=null; entry=''; Object.assign(settings,{{game:'{game}',players:{pls},firstThrow:'0',teams:'0',bot:0,sets:{sets},legs:{legs},lives:3,coAttempts:10,cuRounds:10,shRounds:7}}); startMatch(); screen='game'; render()`)")
      rng=random.Random(5); mx=[0,0,0,False,0]; done=False
      for k in range(steps):
        c=pg.evaluate(CANDS)
        if not c: break
        pg.evaluate(CLICK,rng.randrange(len(c)))
        if k%20==0 or k==steps-1:
          m=pg.evaluate(MEAS)
          if m and m[0]>mx[0]: mx=m
          if m and m[3]: done=True; break
      out[f"{game}/{np}p/bo{sets}s{legs}l"]=mx+[done,k]
      print(game,np,"maxState",mx[0],"match",mx[1],"tlog",mx[2],"over",done,"steps",k,flush=True)
      pg.context.close()
json.dump(out,open("/tmp/w/a9/sizes.json","w"),indent=1)
