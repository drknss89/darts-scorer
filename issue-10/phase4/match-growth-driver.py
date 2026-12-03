import json
from playwright.sync_api import sync_playwright
DRIVE = r"""(cfg)=>T(`(()=>{
  prefs.anim=false; prefs.finAsk=true; prefs.ddAsk=true; dialog=null; match=null; entry='';
  Object.assign(settings,{game:'${cfg.game}',players:${JSON.stringify(cfg.players)},firstThrow:'0',teams:'0',bot:0,sets:${cfg.sets},legs:${cfg.legs},links:[]}); settings.pids=[];
  startMatch(); screen='game'; replaying={dev:'m',uid:null,side:0};
  const out=[]; let legsDone=0, actions=0, maxDiff=0, diffs=[];
  const meas=()=>{ const m=JSON.stringify(match).length; return m; };
  let guard=0;
  while(legsDone<${cfg.legsToPlay} && guard++<20000){
    if(match.over && match.over.type==='match') break;
    if(match.over){ nextLeg(); legsDone++; out.push([legsDone, actions, meas()]); continue; }
    if(match.cork){ corkWinner(0); continue; }
    if(pending){ finish((pending.opts&&pending.opts[0])||3); actions++; continue; }
    if(ddAsk){ answerDD(Math.max(ddAsk.min,1)); continue; }
    const before = hist.length;
    if(is01(match.game)){
      const p=match.leg.p[match.cur], r=p.score;
      const V=${cfg.vis||60}, L=${cfg.coMax||170}; const v = r<=L && checkout(r,3,true) ? r : r>V+40 ? V : r>40 ? r-32 : 1;
      submitScore(v); actions++;
    } else if(isCricket(match.game)){
      const P=match.leg.p[match.cur]; const order=[20,19,18,17,16,15,25];
      for(let k=0;k<3;k++){ const t=order.find(n=>P.marks[n]<3) || 20; if(k<${cfg.hits||3}) throwDart(t, ${cfg.mult||3}===3 && t===25 ? 1 : ${cfg.mult||3}); if(match.over) break; }
      if(!match.over) endCricketTurn(); actions++;
    }
    if(hist.length>60) hist.splice(0,hist.length-60);
    if(hist.length>=2){ const a=JSON.parse(hist[hist.length-1]), d=JSON.stringify(jdiff(match, a)).length; if(d>maxDiff) maxDiff=d; diffs.push(d); }
  }
  const rec = JSON.stringify(buildRecord(Object.assign(JSON.parse(JSON.stringify(match)),{over:{type:'match',winner:0}}))).length;
  diffs.sort((a,b)=>a-b);
  replaying=null; return JSON.stringify({ legs:legsDone, actions, size:meas(), tlog:match.tlog.length, perLeg:out, maxDiff, p95Diff:diffs[Math.floor(diffs.length*0.95)]||0, medDiff:diffs[Math.floor(diffs.length/2)]||0, record:rec });
})()`)"""
res = {}
with sync_playwright() as p:
    b = p.chromium.launch(executable_path="/usr/bin/google-chrome")
    for game, extra in [("501",{}),("cricket",{}),("501",{"vis":45,"coMax":40}),("cricket",{"hits":1,"mult":1})]:
        for np in (2, 8):
            pg = b.new_page(); pg.goto("http://localhost:8765/test.html"); pg.wait_for_timeout(300)
            cfg = {"game": game, "players": [f"Player {i+1}" for i in range(np)], "sets": 15, "legs": 15, "legsToPlay": 12, **extra}
            r = json.loads(pg.evaluate(DRIVE, cfg)); res[f"{game}/{np}p/{extra}"] = r
            pl = r["perLeg"]; per_leg = (pl[-1][2] - pl[4][2]) / (pl[-1][0] - pl[4][0]) if len(pl) > 6 else None
            per_act = (pl[-1][2] - pl[4][2]) / (pl[-1][1] - pl[4][1]) if len(pl) > 6 else None
            r["bytesPerLeg"] = per_leg; r["bytesPerAction"] = per_act; r["actionsPerLeg"] = (pl[-1][1] - pl[4][1]) / (pl[-1][0] - pl[4][0]) if len(pl) > 6 else None
            print(game, extra, np, "legs", r["legs"], "size", r["size"], "B/leg", round(per_leg or 0), "B/action", round(per_act or 0, 1), "actions/leg", round(r["actionsPerLeg"] or 0, 1), "diff med/p95/max", r["medDiff"], r["p95Diff"], r["maxDiff"], "record", r["record"])
            pg.close()
    b.close()
json.dump(res, open("/tmp/p4/size_x01_cricket.json", "w"), indent=1)
