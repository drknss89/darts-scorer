// Run: node .github/feature-tests/retain-player-lineup.cjs
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync(require('node:path').join(__dirname, '../../index.html'), 'utf8');
const helper = source.match(/function seedInitialPlayer\(\)\{[\s\S]*?\n\}/)[0];
for (const [label, settings, match, key, expected] of [
  ['fresh', {players:['Home','Away']}, null, 'u:owner', true],
  ['signed out', {players:['Home','Away']}, null, null, false],
  ['all untracked', {players:['A','B'],links:[null,null]}, null, 'u:owner', false],
  ['explicit default names untracked', {players:['Home','Away'],links:[null,null]}, null, 'u:owner', false],
  ['mixed', {players:['A','B'],links:[null,'g:owner:guest']}, null, 'u:owner', false],
  ['legacy custom names', {players:['A','B']}, null, 'u:owner', false],
  ['previous match', {players:['Home','Away']}, {over:{}}, 'u:owner', false],
  ['three players', {players:['A','B','C'],links:[null,null,null]}, null, 'u:owner', false],
  ['empty links', {players:['Home','Away'],links:[]}, null, 'u:owner', false]
]) {
  const before = JSON.stringify(settings);
  const calls = [];
  vm.runInNewContext(helper+'\nseedInitialPlayer();', {settings,match,meKey:()=>key,setLink:(...args)=>calls.push(args)});
  assert.deepEqual(calls, expected ? [[0,key]] : [], label);
  assert.equal(JSON.stringify(settings), before, label);
}
for (const action of ['modeLocal','onlineHostSetup']) {
  const line = source.split('\n').find(s=>s.includes('case "'+action+'":'));
  assert.ok(line.includes('seedInitialPlayer();'), action);
}
console.log('11 lineup checks passed');

const restore = source.match(/function restoreRematchLineup\(pv\)\{[\s\S]*?\n\}/)[0];
const localKey = source.match(/function localProfileKey\(k\)\{[^\n]*\}/)[0];
const ownsKey = k => k === 'u:o' || String(k).startsWith('g:o:');
const personByKey = k => ownsKey(k) && k !== 'g:o:deleted' ? {key:k} : null;
const scenarios = [
  { label:'foreign account and guest', settings:{players:['A','B','C'],links:['u:o','u:friend','g:friend:x']}, pv:{players:[{name:'A',pid:'u:o'},{name:'B',pid:'u:friend'},{name:'C',pid:'g:friend:x'}]}, names:['A','B','C'], links:['u:o',null,null], teams:'0', teamOf:[], bot:0 },
  { label:'deleted guest', settings:{players:['A'],links:['g:o:deleted']}, pv:{players:[{name:'A',pid:'g:o:deleted'}]}, names:['A'], links:[null], teams:'0', teamOf:[], bot:0 },
  { label:'inactive team and bot preferences', settings:{players:['A','B','C','D'],links:[null,null,null,null],teams:'2',teamOf:[1,0,0,1],bot:75}, pv:{players:[{name:'A'},{name:'B'},{name:'C'},{name:'D'}]}, names:['A','B','C','D'], links:[null,null,null,null], teams:'2', teamOf:[1,0,0,1], bot:75 },
  { label:'normalized names', settings:{players:['A ','','C','D'],links:[null,null,null,null],teams:'2',teamOf:[0,1,0,1]}, pv:{teams:true,players:[{members:[{name:'A'},{name:'C'}]},{members:[{name:'Player 2'},{name:'D'}]}]}, names:['A','Player 2','C','D'], links:[null,null,null,null], teams:'2', teamOf:[0,1,0,1], bot:0 },

  { label:'duplicate names reversed teams', settings:{players:['Alex','Alex','B','C'],links:[null,null,null,null],teams:'2',teamOf:[1,0,0,1]}, pv:{teams:true,players:[{members:[{name:'Alex'},{name:'B'}]},{members:[{name:'Alex'},{name:'C'}]}]}, names:['Alex','Alex','B','C'], links:[null,null,null,null], teams:'2', teamOf:[1,0,0,1], bot:0 },
  { label:'duplicate names default teams', settings:{players:['Alex','Alex','B','C'],links:[null,null,null,null],teams:'2'}, pv:{teams:true,players:[{members:[{name:'Alex'},{name:'B'}]},{members:[{name:'Alex'},{name:'C'}]}]}, names:['Alex','Alex','B','C'], links:[null,null,null,null], teams:'2', teamOf:[0,1,0,1], bot:0 },
  { label:'mixed stats', settings:{players:['A','B'],links:[null,'g:o:b']}, pv:{players:[{name:'A'},{name:'B',pid:'g:o:b'}]}, names:['A','B'], links:[null,'g:o:b'], teams:'0', teamOf:[], bot:0 },
  { label:'interleaved teams', settings:{players:['A','B','C','D'],links:['u:o',null,'g:o:c','g:o:d']}, pv:{teams:true,players:[{members:[{name:'A',pid:'u:o'},{name:'C',pid:'g:o:c'}]},{members:[{name:'B'},{name:'D',pid:'g:o:d'}]}]}, names:['A','B','C','D'], links:['u:o',null,'g:o:c','g:o:d'], teams:'2', teamOf:[0,1,0,1], bot:0 },
  { label:'stale links', settings:{players:['A','B'],links:['u:o',null]}, pv:{players:[{name:'A'},{name:'B',pid:'g:o:b'}]}, names:['A','B'], links:[null,'g:o:b'], teams:'0', teamOf:[], bot:0 },
  { label:'bot', settings:{players:['A'],links:[null]}, pv:{players:[{name:'A'},{name:'Bot (60)',bot:60}]}, names:['A'], links:[null], teams:'0', teamOf:[], bot:60 },
  { label:'shared ladder', settings:{players:['A','B'],links:[null,'g:o:b']}, pv:{teams:true,players:[{members:[{name:'B',pid:'g:o:b'},{name:'A'}]}]}, names:['A','B'], links:[null,'g:o:b'], teams:'0', teamOf:[], bot:0 }
];
for(const c of scenarios){
  Object.assign(c.settings,{teams:c.settings.teams||'0',teamOf:c.settings.teamOf||[],bot:c.settings.bot||0});
  vm.runInNewContext(localKey+'\n'+restore+'\nrestoreRematchLineup(pv);',{settings:c.settings,pv:c.pv,ownsKey,personByKey});
  const actual=JSON.parse(JSON.stringify(c.settings));
  assert.deepEqual(actual.players,c.names,c.label);
  assert.deepEqual(actual.links,c.links,c.label);
  assert.deepEqual(actual.pids,c.links,c.label);
  assert.equal(actual.teams,c.teams,c.label);
  assert.deepEqual(actual.teamOf,c.teamOf,c.label);
  assert.equal(actual.bot,c.bot,c.label);
}
assert.ok(source.includes('restoreRematchLineup(pv);'));
console.log('12 rematch checks passed');

const prepare = source.match(/function preparePids\(\)\{[\s\S]*?\n\}/)[0];
const settings = {players:['A','B','C','D','E'],links:['u:o','u:friend','g:friend:x','g:o:b','g:o:deleted']};
vm.runInNewContext(localKey+'\n'+prepare+'\npreparePids();',{settings,ownsKey,personByKey,profilesOn:()=>true});
assert.deepEqual(JSON.parse(JSON.stringify(settings.links)),['u:o',null,null,'g:o:b',null]);
assert.deepEqual(JSON.parse(JSON.stringify(settings.pids)),['u:o',null,null,'g:o:b',null]);
console.log('1 profile preparation check passed');
