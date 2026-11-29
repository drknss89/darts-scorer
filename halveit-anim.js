/* Halve-It halving animation (Ryan's design, "HalveIt V3").
   Reusable component: animateHalveIt(scoreElement, originalScore, { stage, onCommit })
   - plays the zoom-to-centre, white burst, red/white sword slash, split + debris, reveal of ceil(score/2), shrink back
   - visual only: the game has already halved the score; onCommit(newScore) is called at the end
   - ignores calls while an animation is running (no overlaps)
   Update this file on its own to change the animation; index.html loads it with import("./halveit-anim.js"). */
// Browser JavaScript visual component. Game state remains owned by the caller.
let busy = false;
export async function animateHalveIt(score, originalScore, {stage=document.body, onCommit=()=>{}}={}) {
 if(busy) return; if(!Number.isSafeInteger(originalScore)||originalScore<0) throw new Error('Invalid score');
 const n=originalScore,h=Math.ceil(n/2); busy=true;
 const visibility=score.style.visibility; const fx=document.createElement('div');
 const wait=ms=>new Promise(r=>setTimeout(r,ms));
 const anim=(el,frames,duration,easing='ease-out')=>el.animate(frames,{duration,easing,fill:'forwards'}).finished;
 function layer(css,txt=''){const e=document.createElement('div');Object.assign(e.style,{position:'absolute',...css});e.textContent=txt;fx.appendChild(e);return e;}
 try {
 const r=score.getBoundingClientRect(),b=stage===document.body?{left:0,top:0,width:innerWidth,height:innerHeight}:stage.getBoundingClientRect();
 Object.assign(fx.style,{position:'fixed',left:b.left+'px',top:b.top+'px',width:b.width+'px',height:b.height+'px',pointerEvents:'none',overflow:'hidden',zIndex:'2147483646'});document.body.append(fx);
 const sx=r.left-b.left+r.width/2,sy=r.top-b.top+r.height/2,cx=b.width/2,cy=b.height*.47,dx=cx-sx,dy=cy-sy;
 const style=getComputedStyle(score),zoom=score.offsetHeight?r.height/score.offsetHeight:1,fs=(parseFloat(style.fontSize)||64)*zoom,large=Math.min(180,b.width/(String(n).length*.72));
 const dim=layer({inset:'0',background:'rgba(0,0,0,.72)',opacity:'0'});
 const burst=layer({left:'0',top:(cy-b.width*.38)+'px',width:'100%',height:b.width*.76+'px',background:'repeating-conic-gradient(from 8deg at 50% 50%,#fff 0deg 8deg,#d6d6d6 9deg 12deg,#f7f7f7 13deg 21deg)',opacity:'0',maskImage:'radial-gradient(ellipse,black 30%,transparent 74%)'});
 const base={left:sx+'px',top:sy+'px',fontSize:fs+'px',fontFamily:style.fontFamily,fontWeight:style.fontWeight,lineHeight:'1',color:'#111',whiteSpace:'nowrap',transform:'translate(-50%,-50%)'};
 const old=layer(base,n),start='translate(-50%,-50%)',end=`translate(calc(-50% + ${dx}px),calc(-50% + ${dy}px)) scale(${large/fs})`;
 score.style.visibility='hidden';
 anim(dim,[{opacity:0},{opacity:1}],480);anim(burst,[{opacity:0,transform:'scale(.2)'},{opacity:1,transform:'scale(1)'}],480);
 await anim(old,[{transform:start},{transform:end}],500,'cubic-bezier(.16,1,.3,1)');await wait(160);
 const slash=layer({left:'0',top:(cy-b.width*.29)+'px',width:'100%',height:b.width*.58+'px',zIndex:'20',filter:'drop-shadow(0 0 4px #ff1010) drop-shadow(0 0 10px #ff2020)'});
 slash.innerHTML=`<svg viewBox="0 0 400 230" width="100%" height="100%" preserveAspectRatio="none"><path d="M5 220 L100 158 L89 176 L173 123 L164 139 L253 82 L242 97 L395 8 L312 76 L323 58 L228 124 L238 107 L146 167 L155 150 Z" fill="#ff2424"/><path d="M5 220 L108 161 L98 175 L180 125 L173 137 L260 84 L252 96 L395 8 L306 76 L315 64 L225 119 L232 109 L142 161 L150 152 Z" fill="#fff"/><path d="M65 199 L130 150 L122 165 M245 103 L297 55 L288 72 M165 150 L183 145 L206 125" stroke="#ff7d7d" stroke-width="1.6" fill="none"/></svg>`;
 await anim(slash,[{clipPath:'polygon(0 100%,0 100%,0 100%,0 100%)'},{clipPath:'polygon(0 100%,0 0,100% 0,100% 100%)'}],140,'ease-in');
 const flash=layer({inset:'0',background:'#fff',opacity:'0',zIndex:'25'});anim(flash,[{opacity:.55},{opacity:0}],160);
 const fresh=layer({...base,transform:end,opacity:'0'},h);
 const top=layer({...base,transform:end,clipPath:'polygon(0 0,100% 0,100% 15%,76% 35%,80% 25%,46% 58%,50% 45%,0 85%)',zIndex:'10'},n);
 const bottom=layer({...base,transform:end,clipPath:'polygon(0 85%,50% 45%,46% 58%,80% 25%,76% 35%,100% 15%,100% 100%,0 100%)',zIndex:'10'},n);old.remove();
 anim(top,[{transform:end,opacity:1},{transform:end+' translate(-22px,-30px) rotate(-12deg)',opacity:0}],450);
 anim(bottom,[{transform:end,opacity:1},{transform:end+' translate(24px,32px) rotate(12deg)',opacity:0}],450);
 for(let i=0;i<30;i++){const angle=i*2.399,dist=45+(i%7)*14,p=layer({left:(cx+(i%7-3)*12)+'px',top:(cy-(i%7-3)*7)+'px',width:(3+i%6)+'px',height:(2+i%5)+'px',background:i%3===0?'#ff3939':'#111',clipPath:'polygon(0 20%,100% 0,70% 100%)',boxShadow:i%3===0?'0 0 8px red':'none',zIndex:'15'});anim(p,[{opacity:1,transform:'translate(0,0)'},{opacity:0,transform:`translate(${Math.cos(angle)*dist}px,${Math.sin(angle)*dist}px) rotate(${i*53}deg)`}],500);}
 anim(slash,[{opacity:1},{opacity:.85,offset:.25},{opacity:0}],500);
 await anim(fresh,[{opacity:0,transform:end+' scale(.75)'},{opacity:1,transform:end+' scale(1.1)'},{opacity:1,transform:end}],420);await wait(420);
 anim(dim,[{opacity:1},{opacity:0}],560);anim(burst,[{opacity:1,transform:'scale(1)'},{opacity:0,transform:'scale(.3)'}],500);
 await anim(fresh,[{transform:end,filter:'blur(0px)'},{offset:.55,filter:'blur(2px)'},{transform:start,filter:'blur(0px)'}],560,'cubic-bezier(.65,0,.35,1)');
 await onCommit(h);return h;
 } finally {fx.remove();score.style.visibility=visibility;busy=false;}
}
