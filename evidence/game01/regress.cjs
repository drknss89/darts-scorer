const fs=require('fs'),vm=require('vm'),assert=require('assert/strict');
const old=fs.readFileSync('baseline.html','utf8'), cand=fs.readFileSync('candidate.html','utf8');
const rows=JSON.parse(fs.readFileSync('expected.json','utf8'));
const bogeys=new Set([159,162,163,165,166,168,169]);
const checks={}; function check(group,cond,msg){assert.ok(cond,msg);checks[group]=(checks[group]||0)+1;}
function eq(group,a,b,msg){check(group,JSON.stringify(a)===JSON.stringify(b),msg+' actual='+JSON.stringify(a)+' expected='+JSON.stringify(b))}
const between=(s,start,end)=>{const a=s.indexOf(start),b=s.indexOf(end,a+start.length);assert(a>=0&&b>a);return s.slice(a,b)};
const solver=s=>between(s,'/* ---------- checkout suggestions ---------- */','/* ---------- match engine ---------- */');
const core=s=>s.split('/* Display-only owner-approved GAME-01')[0].trimEnd();
eq('scope',core(solver(old)),core(solver(cand)),'solver exact');
const added=between(cand,'/* Display-only owner-approved GAME-01','/* ---------- match engine ---------- */');
const undone=cand.replace(added,'').replace('const co = !match.over && prefs.hints ? recommendedCheckout(P.left,3,true) : null;','const co = !match.over && prefs.hints ? checkout(P.left,3,true) : null;').replace('const co = recommendedCheckout(p.score, 3, dbl);','const co = checkout(p.score, 3, dbl);');
eq('scope',undone,old,'reverse patch exact');
eq('scope',(cand.match(/recommendedCheckout\(/g)||[]).length,3,'two callers + definition');
for(const [label,s] of [['baseline',old],['candidate',cand]]){const scripts=[...s.matchAll(/<script(?:\s[^>]*)?>([\s\S]*?)<\/script>/g)];eq('syntax',scripts.length,3,label+' inline count');scripts.forEach((x,i)=>{new vm.Script(x[1],{filename:label+'-'+i});checks.syntax++})}
const stubs=`let match,entry='',prefs={hints:true,finAsk:true},pending=null,coAsk=null,events=[];
const esc=x=>String(x),whoName=()=>'Player',calcLine=()=>'',calcText=x=>x,isCalc=()=>false,qs=i=>i,calcRows=()=>'',reverseReady=()=>false,coMaxDarts=g=>9;
const msg=x=>events.push(x),render=()=>{},finish=d=>events.push(['finish',d]),coFinish=d=>events.push(['finish',d]),isCO=g=>g==='c121'||g==='catch40',POSSIBLE=new Set(Array.from({length:181},(_,i)=>i));`;
function context(s){
 const code=solver(s)+stubs+between(s,'function renderCODock(){','/* Every label the middle column')+between(s,'function render01Dock(){','function renderCricketDock(){')+between(s,'function coVisit(v){','function coFinish(d){')+between(s,'function submitScore(v){','function finish(darts){');
 const ctx=vm.createContext({});vm.runInContext(code,ctx,{timeout:1000});
 return {run:(source)=>vm.runInContext(source,ctx,{timeout:1000})};
}
const A=context(old),B=context(cand);
const run=(ctx,x)=>ctx.run(x), plain=x=>JSON.parse(JSON.stringify(x));
for(let score=0;score<=180;score++)for(const darts of [1,2,3])for(const dbl of [false,true]){
 const q=`checkout(${score},${darts},${dbl})`;
 eq('solverParity',plain(run(A,q)),plain(run(B,q)),q);
 const r=`recommendedCheckout(${score},${darts},${dbl})`;
 const want=dbl&&darts===3&&score>=41&&score<=170 ? (rows[score]?.split(' ')||null) : plain(run(A,q));
 eq('lookup',plain(run(B,r)),want,r);
}
function show(ctx,score,{hint=true,kind='501',dbl=true,inGame=true,typed='',over=false}={}){
 const input={game:kind,over,cur:0,opts:{inMode:inGame?'straight':'double',outMode:dbl?'double':'straight'},leg:{p:[{score,left:score,used:0,isIn:inGame,turns:1}]}};
 return run(ctx,`match=${JSON.stringify(input)};entry=${JSON.stringify(typed)};prefs.hints=${hint};${kind==='c121'||kind==='catch40'?'renderCODock()':'render01Dock()'}`);
}
function disp(html){let m=html.match(/<div class="disp ([^"]*)"[^>]*>([\s\S]*?)<\/div>/);assert(m);return{cls:m[1],text:m[2]}}
for(const [score,route] of Object.entries(rows)){
 const s=+score,want=route.split(' ').join(' · ');
 for(const kind of ['501','c121','catch40']){const h=disp(show(B,s,{kind}));eq('renderChart',h,{cls:'co',text:want},kind+' '+score)}
}
for(const s of bogeys)for(const kind of ['501','c121','catch40'])eq('renderBogey',disp(show(B,s,{kind})),disp(show(A,s,{kind})),kind+' bogey '+s);
for(const score of [0,1,2,40,41,50,99,100,101,104,107,110,170,171,180]){
 eq('straightOut',disp(show(B,score,{dbl:false})),disp(show(A,score,{dbl:false})),'straight '+score);
 for(const kind of ['501','c121','catch40']){
  eq('hintsOff',disp(show(B,score,{hint:false,kind})),disp(show(A,score,{hint:false,kind})),kind+' off '+score);
  eq('typedPriority',disp(show(B,score,{typed:'27',kind})),disp(show(A,score,{typed:'27',kind})),kind+' typed '+score);
 }
 eq('doubleIn',disp(show(B,score,{inGame:false})),disp(show(A,score,{inGame:false})),'double-in '+score)
}
for(const score of [50,101,104,107,110]){
 for(const kind of ['501','c121','catch40']){
 const fixture={game:kind,over:false,cur:0,opts:{outMode:'double'},leg:{p:[{score,left:score,isIn:true,used:0}]}};
 const q=`match=${JSON.stringify(fixture)};prefs.finAsk=true;pending=null;coAsk=null;events=[];submitScore(${score});({pending,coAsk,events})`;
 const a=plain(run(A,q)), b=plain(run(B,q));
 eq('shorterFinishPromptParity',b,a,kind+' '+score);
 const route=b.pending||b.coAsk;check('shorterFinishAvailable',route.opts.includes(score===50?1:2),kind+' '+score);
 }
}
console.log(JSON.stringify(checks,null,2));console.log('TOTAL_ASSERTIONS',Object.values(checks).reduce((a,b)=>a+b,0));console.log('GAME01 EXTRACTED SOURCE REGRESSION PASS');
