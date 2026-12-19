// Evaluated INSIDE the app closure via the harness hook (same text on both versions).
(() => {
const Q = {};
Q.games = () => CATS.map(c => c[2]).flat();
Q.snap = () => JSON.parse(JSON.stringify({ game: match.game, players: match.players, leg: match.leg, over: match.over, tlog: match.tlog, cur: match.cur, coAsk }));
Q.start = (s) => { settings = Object.assign(JSON.parse(JSON.stringify(settings)), { teams: "0", teamOf: [], bot: undefined, botLast: undefined }, s); startMatch(); return true; };
Q.variants = () => {
  const V = [];
  const base = { inMode: "straight", outMode: "double", points: true, lives: 3, hammerMode: "open", shRounds: 7, cuRounds: 8, legs: 3, sets: 1 };
  for (const g of Q.games()) {
    const vs = [base];
    if (["101","301","501","601","medley"].includes(g)) for (const i of ["straight","double"]) for (const o of ["straight","double"]) vs.push(Object.assign({}, base, { inMode: i, outMode: o }));
    if (g === "medley") vs.push(Object.assign({}, base, { sets: 3, legs: 5 }), Object.assign({}, base, { points: false }));
    if (g === "killer") vs.push(Object.assign({}, base, { lives: 5 }));
    if (g === "hammer") vs.push(Object.assign({}, base, { hammerMode: "masters" }));
    if (g === "shanghai") vs.push(Object.assign({}, base, { shRounds: 20 }));
    if (g === "countup") vs.push(Object.assign({}, base, { cuRounds: 10 }));
    for (const o of vs) V.push([g, o]);
  }
  return V;
};
Q.rules = () => Q.variants().map(([g, o]) => { let r, err = null; try { r = rulesFor(g, o); } catch (e) { err = String(e); } return { g, o, r, err }; });
Q.articles = () => {
  const out = {};
  for (const g of Object.keys(instructionArticles)) {
    instructionGame = g; instructionQuery = ""; instructionCategory = "all"; let html = null, err = null;
    try { renderInstructions(); html = app.innerHTML; } catch (e) { err = String(e); }
    out[g] = { art: instructionArticles[g], err, htmlHasName: !!html && html.includes(instructionArticles[g].name.replace(/&/g, "&amp;").replace(/'/g, "&#39;")) || (!!html && html.includes(instructionArticles[g].name)),
      htmlSections: html ? instructionArticles[g].sections.filter(s => html.includes(s[0])).length : 0 };
  }
  instructionGame = "";
  return out;
};
Q.search = () => {
  const cats = CATS.map(c => c[0]), res = {};
  const run = (cat, q) => { instructionCategory = cat; instructionQuery = q;
    return CATS.flatMap(c => c[2].filter(g => instructionArticles[g] && instructionMatches(g, c))); };
  for (const g of Object.keys(instructionArticles)) {
    res["name:" + g] = run("all", instructionArticles[g].name);
    if (instructionAliases[g]) for (const a of instructionAliases[g].split(" ")) res["alias:" + g + ":" + a] = run("all", a);
  }
  for (const c of cats) res["cat:" + c] = run(c, "");
  res["none"] = run("all", "zzqqxx-no-game"); res["all"] = run("all", ""); res["upper"] = run("all", "CATCH 40"); res["spaces"] = run("all", "  catch 40  ");
  instructionCategory = "all"; instructionQuery = "";
  return { res, aliases: instructionAliases, cats };
};
// ---------- parity scenarios ----------
const T = [];
const step = (f) => { T.push(f); };
Q.scen = {};
Q.scen.killer3 = () => {
  Q.start({ game: "killer", lives: 3, players: ["A", "B", "C"], firstThrow: "0" });
  pickNumber(7); pickNumber(25); pickNumber(12);
  const D = (n, m) => killerDart(n, m), E = () => killerEndTurn();
  D(7,1); D(7,2); E();                          // A: 3 = killer
  D(7,1); D(25,2); D(25,1); E();                // B: attack on A rejected (not killer); bull 2+1 = 3 killer
  D(12,3); E();                                 // C: 3 killer
  D(25,2); D(25,1); D(12,3); E();               // A: B 3->1->0 (alive at 0), C 3->0
  D(7,1); E();                                  // B (0 lives, not killer): attack on A rejected
  D(0,1); E();                                  // C misses
  D(25,1); D(12,1); E();                        // A: B -1 out, C -1 out -> A wins
  return Q.snap();
};
Q.scen.killer5 = () => {
  Q.start({ game: "killer", lives: 5, players: ["A", "B"], firstThrow: "0" });
  pickNumber(20); pickNumber(3);
  const D = (n, m) => killerDart(n, m), E = () => killerEndTurn();
  D(3,1); D(20,3); D(20,2); E();                // A: attack before B's first turn rejected; 3+2 = 5 killer
  D(3,3); D(3,3); E();                          // B: 3 then 6 > 5 -> out
  return Q.snap();
};
Q.scen.killerOwn = () => {
  Q.start({ game: "killer", lives: 3, players: ["A", "B"], firstThrow: "0" });
  pickNumber(5); pickNumber(6);
  killerDart(5,3); killerEndTurn(); killerDart(6,1); killerEndTurn(); killerDart(5,1);   // A killer hits own -> out
  return Q.snap();
};
const atc = (g) => {
  Q.start({ game: g, players: ["Solo"], firstThrow: "0" });
  const seq = []; for (let t = 1; t <= 20; t++) seq.push(t); seq.push(25);
  let k = 0, darts = 0;
  for (const t of seq) {
    if (t === 7) { rgDart(0, 1); darts++; if (++k % 3 === 0) rgEndTurn(); }      // one miss: 22 darts total
    if (match.over) break;
    rgDart(t, 1); darts++; if (match.over) break; if (++k % 3 === 0) rgEndTurn();
  }
  return Object.assign(Q.snap(), { qaDarts: darts });
};
Q.scen.atc = () => atc("atc"); Q.scen.atcd = () => atc("atcd"); Q.scen.atct = () => atc("atct");
Q.scen.bobsTie = () => { Q.start({ game: "bobs", players: ["A", "B"], firstThrow: "0" }); let n = 0; while (!match.over && n++ < 100) bobsHits(0); return Q.snap(); };
Q.scen.bobsMax = () => { Q.start({ game: "bobs", players: ["A"], firstThrow: "0" }); let n = 0; while (!match.over && n++ < 100) bobsHits(3); return Q.snap(); };
const coDo = (v, pick) => { coVisit(v); if (coAsk) coFinish(pick === "max" ? coAsk.opts[coAsk.opts.length - 1] : pick === "min" ? coAsk.opts[0] : pick); };
Q.scen.ladder = () => {
  Q.start({ game: "c121", players: ["Solo"], firstThrow: "0", coAttempts: 10 });
  const P = () => match.leg.p[0], trace = [];
  let g = 0;
  while (P().target <= 130 && g++ < 50) { coDo(P().target, "min"); }                    // <=3-dart finishes: banker climbs to 130
  trace.push(["after130", P().target, P().banker]);
  while (P().target < 160 && g++ < 200) { coVisit(60); coDo(P().left, "max"); }        // 6-dart-class finishes: banker stays 130
  trace.push(["at160", P().target, P().banker]);
  for (let k = 0; k < 3; k++) coVisit(0);                                               // fail 160 -> 158 (skips 159)
  trace.push(["fail160", P().target, P().banker]);
  let f = 0; while (P().target > 130 && f++ < 60) { for (let k = 0; k < 3; k++) coVisit(0); }
  trace.push(["down", P().target, P().banker]);
  for (let r = 0; r < 2; r++) for (let k = 0; k < 3; k++) coVisit(0);                  // repeated failures at the banker
  trace.push(["floor", P().target, P().banker]);
  coVisit(60); coDo(P().left, "max");                                                   // 130 in >3 darts: advance, banker unchanged
  trace.push(["sixdart", P().target, P().banker]);
  return Object.assign(Q.snap(), { qaTrace: trace });
};
Q.scen.ladderShared = () => {
  Q.start({ game: "c121", players: ["A", "B"], firstThrow: "1", coAttempts: 10 });
  const P = () => match.leg.p[0], trace = [];
  coDo(121, "min"); coDo(P().target, "min"); coVisit(0); coVisit(0); coVisit(0); coVisit(60); coDo(P().left, "max");
  trace.push(["shared", P().target, P().banker, match.players[0].members.map(m => m.name)]);
  return Object.assign(Q.snap(), { qaTrace: trace });
};
Q.scen.catch40_3 = () => {
  Q.start({ game: "catch40", players: ["Solo"], firstThrow: "0" });
  const P = () => match.leg.p[0], trace = [];
  let g = 0; while (P().target < 99 && g++ < 60) coDo(P().target, "min");
  trace.push(["at99", P().target, checkout(99, 2, true), checkout(99, 3, true)]);
  coVisit(99); trace.push(["99visit", coAsk ? coAsk.opts : null, match.tlog[match.tlog.length - 1]]);
  if (coAsk) trace.push(["UNEXPECTED_PROMPT"]);
  g = 0; while (!match.over && !P().out && g++ < 10) coDo(P().target, "min");
  trace.push(["end", P().pts, P().out, !!match.over]);
  return Object.assign(Q.snap(), { qaTrace: trace });
};
Q.scen.catch40_4 = () => {
  Q.start({ game: "catch40", players: ["Solo"], firstThrow: "0" });
  const P = () => match.leg.p[0], trace = [];
  let g = 0; while (P().target < 99 && g++ < 60) coDo(P().target, "max");
  const before = P().pts; coVisit(59); trace.push(["99after59", P().left]); coVisit(40); trace.push(["prompt40", coAsk ? coAsk.opts : null]);
  coFinish(1); trace.push(["99in4", P().pts - before, match.tlog[match.tlog.length - 1].total]);
  return Object.assign(Q.snap(), { qaTrace: trace });
};
Q.prompt = (target) => {
  Q.start({ game: "catch40", players: ["Solo"], firstThrow: "0" });
  const P = () => match.leg.p[0];
  let g = 0; while (P().target < target && g++ < 60) coDo(P().target, "min");
  if (target === 99) { coVisit(57); coVisit(42); } else coVisit(target);
  render();
  const sh = document.querySelector(".ov .sheet");
  return { target: P().target, opts: coAsk && coAsk.opts, h2: sh && sh.querySelector("h2").textContent, hint: sh && sh.querySelector(".hint").textContent };
};
window.__qa = Q;
return Object.keys(Q.scen).length;
})()
