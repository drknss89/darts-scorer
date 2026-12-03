import time
from playwright.sync_api import sync_playwright
JS = r"""(L)=>T(`(()=>{
  prefs.anim=false; prefs.finAsk=false; prefs.ddAsk=false; dialog=null; match=null; entry='';
  Object.assign(settings,{game:'cricket',players:['A','B','C','D','E','F','G','H'],firstThrow:'0',teams:'0',bot:0,sets:15,legs:15,legStart:'alt',links:[]}); settings.pids=[];
  startMatch(); screen='game';
  const r0=render,s0=save,n0=snapshot; render=()=>{}; save=()=>{}; snapshot=()=>{};
  let legs=0, g=0;
  while(legs<${L} && g++<5000000 && !(match.over&&match.over.type==='match')){
    if(match.over){ nextLeg(); legs++; continue; }
    const i=match.cur, win=(match.legNo-1+match.setNo-1)%8===i, P=match.leg.p[i];
    const u=[20,19,18,17,16,15,25].find(n=>P.marks[n]<3)||20; throwDart(u, win ? (u===25?2:3) : 1);
    if(!match.over) endCricketTurn();
  }
  render=r0; save=s0; snapshot=n0;
  let t=performance.now(); const rec = buildRecord(Object.assign(JSON.parse(JSON.stringify(match)),{over:{type:'match',winner:0}})); const tb=performance.now()-t;
  t=performance.now(); const html = reportHtml([rec], null, null); const tr=performance.now()-t;
  return JSON.stringify({legs, tlog:match.tlog.length, buildRecordMs:Math.round(tb), recapMs:Math.round(tr), recapBytes:html.length, short: html.includes('Shortened')});
})()`)"""
with sync_playwright() as p:
    b = p.chromium.launch(executable_path="/usr/bin/google-chrome"); pg = b.new_page(); pg.goto("http://localhost:8765/test.html"); pg.wait_for_timeout(400)
    for L in (100, 3240):
        try: print(pg.evaluate(JS, L))
        except Exception as e: print(str(e)[:1500])
    b.close()
