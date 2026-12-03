from playwright.sync_api import sync_playwright
JS = r"""()=>T(`(()=>{
  prefs.anim=false; prefs.finAsk=true; prefs.ddAsk=true; dialog=null; match=null; entry='';
  const res = {};
  for(const g of ['501','cricket','killer','medley','halveit','shanghai','c121','atc']){
    Object.assign(settings,{game:g,players:['A','B','C'],firstThrow:'0',teams:'0',bot:0,sets:1,legs:3,links:[]}); settings.pids=[];
    try{ startMatch(); }catch(e){ res[g]='start '+e; continue; }
    screen='game'; hist=[];
    const exp=[]; let steps=0, guard=0;
    while(steps<120 && HS().length<390 && guard++<2000 && !(match.over&&match.over.type==='match')){
      const h0 = HS().length, pre = JSON.stringify(match);
      try{
        if(match.cork){ corkWinner(0); }
        else if(pending){ finish(3); } else if(ddAsk){ answerDD(1); }
        else if(match.over){ nextLeg(); }
        else if(is01(match.game)){ submitScore(Math.min(45, Math.max(0, match.leg.p[match.cur].score-40))||1); }
        else if(isCricket(match.game)){ throwDart(20,3); throwDart(19,1); endCricketTurn(); }
        else { const b=[...app.querySelectorAll('.dock button:not([disabled])')]; if(!b.length) break; b[Math.floor(Math.random()*b.length)].click(); }
      }catch(e){ res[g]='err '+e; break; }
      if(HS().length===h0+1){ steps++; exp.push(pre); } else if(HS().length!==h0){ exp.length=0; for(const x of HS().slice()) exp.push(x); }
    }
    const full = HS().slice();
    // undo everything and compare byte-identical with the snapshots the history held
    let ok = true; const n = HS().length;
    if(n!==exp.length) ok='count '+exp.length; for(let k=n-1;k>=0 && ok===true;k--){ const s = HS().pop(); if(s!==exp[k]){ ok='at '+k; } }
    res[g] = (res[g]||'') + ' steps '+n+' identical '+ok+' len '+JSON.stringify(HS().toJSON()).length;
  }
  return JSON.stringify(res);
})()`)"""
with sync_playwright() as p:
    b = p.chromium.launch(executable_path="/usr/bin/google-chrome"); pg = b.new_page(); errs=[]
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto("http://localhost:8765/test.html"); pg.wait_for_timeout(400)
    print(pg.evaluate(JS)); print(errs[:3]); b.close()
