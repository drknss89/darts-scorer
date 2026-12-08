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
