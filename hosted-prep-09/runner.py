import pathlib,hashlib,json,os,sys,subprocess,re,difflib
import yaml
P=pathlib.Path
root=P(sys.argv[1]).resolve(); out=root/'out'
def sha(p):return hashlib.sha256(P(p).read_bytes()).hexdigest()
def write(name,data):(out/name).write_text(json.dumps(data,indent=2,sort_keys=True)+'\n')
def require(ok,msg):
 if not ok:raise RuntimeError(msg)
pre=json.loads((out/'predeclaration.json').read_text())
require(sha(out/'predeclaration.json')=='4365df454697be2316195878e67ed6c270f5e5bce252b03ac6ae7cc4e8e41cac','predecl SHA')
require(sha(__file__)==(out/'runner.sha256').read_text().split()[0],'runner SHA')
wpath='.github/workflows/qa-r31-probe.yml'
a=root/'base'; b=root/'prep'
old=(a/wpath).read_bytes(); new=(b/wpath).read_bytes()
OLD=b'qa/acceptance/r31-probe'; NEW=b'qa/acceptance/r31-probe-d06a-rev3.3-hosted-a'
require(sha(a/wpath)==pre['baseline_workflow_sha'] and sha(b/wpath)==pre['workflow_sha'],'source hash')
def isolation():
 status={l.split(':',1)[0]:l.split(':',1)[1].strip() for l in P('/proc/self/status').read_text().splitlines() if ':' in l}
 dev=P('/proc/net/dev').read_text(); route=P('/proc/net/route').read_text(); ipv6=P('/proc/net/ipv6_route').read_text()
 net=os.readlink('/proc/self/ns/net'); fds={str(i):os.readlink(f'/proc/self/fd/{i}') for i in (0,1,2)}
 caps={k:status[k] for k in ('CapEff','CapPrm','CapInh','CapAmb','CapBnd','NoNewPrivs')}
 require(os.getuid()==1000 and os.geteuid()==1000 and net!=sys.argv[2] and all(int(status[k],16)==0 for k in ('CapEff','CapPrm','CapInh','CapAmb')) and status['NoNewPrivs']=='1','unprivileged net namespace')
 require([x.split(':')[0].strip() for x in dev.splitlines()[2:]]==['lo'] and (not route.splitlines() or (len(route.splitlines())==1 and route.startswith('Iface'))) and all(row.split()[-1]=='lo' for row in ipv6.splitlines()),'external interface/route')
 require(all(not x.startswith('socket:') for x in fds.values()),'inherited socket')
 require(set(os.environ)=={'PATH','HOME','LC_ALL','TMPDIR'},'environment keys')
 require(all(not (p.stat().st_mode & 0o222) for d in (a,b,root/'main-pins') for p in [d,*d.rglob('*')]),'scratch source permissions')
 return {'uid':os.getuid(),'gid':os.getgid(),'network_namespace':net,'parent_network_namespace':sys.argv[2],'caps':caps,'interfaces':dev,'ipv4_routes':route,'ipv6_routes':ipv6,'fds':fds,'env_keys':sorted(os.environ),'python':sys.version,'yaml':yaml.__version__,'source_readonly_permissions':True}
write('isolation-pre.json',isolation())
records=[]
def test(id,ok,details):
 require(id not in {r['id'] for r in records},'duplicate '+id)
 records.append({'id':id,'status':'PASS' if ok else 'FAIL','details':details})
 write('control-results.json',records)
 print(id,'PASS' if ok else 'FAIL',flush=True)
 require(ok,'unexpected control '+id)
def gitblob(data):return hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
def tree_id(d):
 items=[]
 for p in sorted((x for x in d.iterdir() if x.name!='.git'),key=lambda p:p.name+('/' if p.is_dir() else '')):
  if p.is_dir():mode='40000'; oid=tree_id(p)
  else:
   require(p.is_file() and not p.is_symlink(),'nonregular file');mode='100644';oid=gitblob(p.read_bytes())
  items.append(mode.encode()+b' '+p.name.encode()+b'\0'+bytes.fromhex(oid))
 data=b''.join(items);return hashlib.sha1(b'tree '+str(len(data)).encode()+b'\0'+data).hexdigest()
paths=[wpath,'acceptance/r31_fetch.py','acceptance/r31_netlink.py','acceptance/r31_probe.py','acceptance/test_r31.py']
pin_paths=paths[1:]+['.github/ci/fetch_binaries.py','.github/ci-tests/targets.json']
pins=['ec593d6cf8083760fa89fde4ff946f8aea723b1f50bccc187342469056f3df64','5fe01b0cae8b35a8b2f1475cb8fd40312e195d268100879dc9d1a239dac186ef','8c42e6d35a0788a5f435c72588820f657d6db741deb15fb053b7e20744d387d4','d22dee8d9cf280dd2774f8de67aedc338d9719c897db426e4d2f04527945dd60','2ca6dd2fa0282400e512e9ab77a408ce82b9eb1416e348ab3a61ddf3ba6c3801','52a7d3ca3938f5404f83b24b937083b2c05179d69704fa01885570b33782589b']
try:
 ol=old.splitlines(keepends=True); nl=new.splitlines(keepends=True); changed=[i for i,(x,y) in enumerate(zip(ol,nl),1) if x!=y]
 ds=list(difflib.unified_diff(old.decode().splitlines(),new.decode().splitlines(),n=0))
 removed=[x[1:] for x in ds if x.startswith('-') and not x.startswith('---')]; added=[x[1:] for x in ds if x.startswith('+') and not x.startswith('+++')]
 test('D01',len(ol)==len(nl) and changed==[2,21,48] and removed==[ol[i-1].decode().rstrip('\n') for i in changed],{'changed_lines':changed,'removed':removed})
 test('D02',len(added)==3 and added==[x.replace(OLD.decode(),NEW.decode()) for x in removed] and all(nl[i-1]==ol[i-1].replace(OLD,NEW) for i in changed),{'added':added})
 test('D03',old.count(OLD)==3 and new.count(NEW)==3 and old.replace(OLD,NEW)==new and new.replace(NEW,OLD)==old,'exact reversible 3 substitutions')
 delta=json.loads((out/'preflight-refs.json').read_text())[-2]['delta']
 def tracked(d,label):
  files={str(p.relative_to(d)) for p in d.rglob('*') if p.is_file() and '.git' not in p.relative_to(d).parts}
  raw=(out/(label+'-tree-list.txt')).read_text().splitlines()
  return files==set(paths) and len(raw)==5 and all(l.startswith('100644 blob ') for l in raw) and {l.split('\t')[1] for l in raw}==set(paths) and not (d/'acceptance/RUN.txt').exists()
 test('D04',delta['ahead_by']==1 and delta['behind_by']==0 and len(delta['files'])==1 and delta['files'][0]['filename']==wpath and delta['files'][0]['additions']==3 and delta['files'][0]['deletions']==3 and tracked(a,'base') and tracked(b,'prep') and all((a/p).read_bytes()==(b/p).read_bytes() for p in paths[1:]),'sole workflow path; four immutable acceptance files; both five regular paths')
 test('D05',tree_id(a)==pre['base_tree'] and tree_id(b)==pre['prep_tree'] and gitblob(new)==pre['workflow_blob'] and sha(a/wpath)==pre['baseline_workflow_sha'] and sha(b/wpath)==pre['workflow_sha'],{'base_tree':tree_id(a),'prep_tree':tree_id(b),'blob':gitblob(new)})
 n,o=yaml.safe_load(new),yaml.safe_load(old)
 target=NEW.decode(); event=n.get(True,n.get('on')); oldevent=o.get(True,o.get('on'))
 j=n['jobs']['probe']; k=o['jobs']['probe']; s=j['steps'][0]; t=k['steps'][0]
 test('Y01',event=={'push':{'branches':[target]}} and oldevent=={'push':{'branches':[OLD.decode()]}},event)
 test('Y02',n['permissions']==o['permissions']=={} and n['concurrency']==o['concurrency']=={'group':'qa-r31-probe','cancel-in-progress':False},n['concurrency'])
 test('Y03',list(n['jobs'])==list(o['jobs'])==['probe'] and j['runs-on']==k['runs-on']=='ubuntu-24.04' and j['timeout-minutes']==k['timeout-minutes']==30,'probe Ubuntu24.04 timeout30')
 terms=["github.repository_id == 1447799420","github.actor == 'drknss89'","github.triggering_actor == 'drknss89'","startsWith(github.event.head_commit.message, 'RUN R31 PROBE')","github.run_attempt == 1"]
 exact_if=chr(36)+'{{ '+' && '.join(terms)+' }}'
 for i,term in enumerate(terms,4):test(f'Y{i:02d}',j['if']==k['if']==exact_if and term in j['if'],term)
 test('Y09',len(j['steps'])==len(k['steps'])==1 and set(j)=={'if','runs-on','timeout-minutes','steps'} and set(s)=={'name','env','run'} and set(n)=={'name',True,'permissions','concurrency','jobs'} and s['name']==t['name'],'single shell step; no actions/secrets/job environment')
 expectedenv={x:chr(36)+'{{ '+y+' }}' for x,y in [('WSHA','github.sha'),('BEFORE','github.event.before'),('MSG','github.event.head_commit.message'),('RA','github.run_attempt')]}
 test('Y10',s['env']==t['env']==expectedenv,s['env'])
 guard='[ "@{RA:-}" = "1" ] && [ "@{GITHUB_RUN_ATTEMPT:-}" = "1" ] || { echo "ABORT: re-runs are not allowed (attempt @{GITHUB_RUN_ATTEMPT:-unset})"; exit 3; }'.replace('@','$')
 lines=s['run'].splitlines(); prev=t['run'].splitlines()
 test('Y11',len(lines)>2 and lines[:2]==prev[:2]==['set -euo pipefail',guard],lines[:2])
 positions={q:next(i for i,line in enumerate(lines) if q in line) for q in ('MSG%%','clone','python3','fetch_binaries','sudo')}
 test('Y12',all(i>1 for i in positions.values()),positions)
 # Match inspected source guards; never execute them.
 matchmsg=r'''[ "@{MSG%%@'\n'*}" = "RUN R31 PROBE ddf4f8f" ] || { echo "ABORT: first line of the commit message must be exactly 'RUN R31 PROBE ddf4f8f'"; exit 3; }'''.replace('@','$')
 source_checks=[matchmsg,
 '''[ "$(echo "$parents" | wc -w)" = 2 ] || { echo "ABORT: trigger commit must have exactly one parent"; exit 3; }''',
 '''[ "$P" = "$BEFORE" ] || { echo "ABORT: parent is not the push's previous head"; exit 3; }''',
 r'''[ "$(git -C "$D/p" diff --no-renames --name-status "$P" "$WSHA")" = "$(printf 'A\tacceptance/RUN.txt')" ] || { echo "ABORT: the trigger must only ADD acceptance/RUN.txt"; exit 3; }''',
 '''[ "$(git -C "$D/p" show "$WSHA:acceptance/RUN.txt" | tr -d '[:space:]')" = "$P" ] || { echo "ABORT: RUN.txt must contain the reviewed commit SHA ($P)"; exit 3; }''']
 tree_line=next(l for l in lines if l.startswith('[ "$(git -C "$D/p" ls-tree -r --full-tree'))
 expected_tree=['100644 blob '+p for p in [wpath,'acceptance/RUN.txt',*paths[1:]]]
 want=next(l for l in lines if l.startswith('WANT_TREE='))
 wanted_from_source=re.findall(r'"(100644 blob [^"]+)"',want)
 relevant=[q for q in source_checks if q in lines]
 test('Y13',s['run']==t['run'].replace(OLD.decode(),target) and sum(1 for x,y in zip(prev,lines) if x!=y)==1 and 'clone -q --no-checkout --single-branch --branch '+target+' ' in s['run'] and len(relevant)==len(source_checks) and wanted_from_source==expected_tree and ' = "$WANT_TREE" ] || { echo "ABORT: tracked tree is not exactly the reviewed file set"; exit 3; }' in tree_line and 'MAIN=ddf4f8f25136ffce5a8b5922bf92cb500cdb2766' in lines and '(cd "$A" && env -i PATH=/usr/bin:/bin python3 -I test_r31.py)' in lines and lines[-1]=='exit $rc',{'exact_only_clone_change':True,'guards':relevant+[tree_line],'tree':wanted_from_source})
 for i,(path,pin) in enumerate(zip(pin_paths,pins),1):
  actual=sha(b/path) if i<=4 else sha(root/'main-pins'/path)
  test(f'P{i:02d}',actual==pin and new.count(pin.encode())==old.count(pin.encode())==1 and (i>4 or sha(a/path)==pin),{'path':path,'sha256':actual})
 fragment=lines[0]+'\n'+lines[1]+'\necho REACHED\n'
 (out/'fragment.txt').write_text(fragment)
 for v in pre['F']:
  env={'PATH':'/usr/bin:/bin','LC_ALL':'C'}
  for key in ('RA','GITHUB_RUN_ATTEMPT'):
   if v[key] is not None:env[key]=v[key]
  x=subprocess.run(['/bin/bash','--noprofile','--norc','-c',fragment],env=env,cwd=root/'run',stdin=subprocess.DEVNULL,capture_output=True,timeout=10)
  stdout=x.stdout.decode('utf-8');stderr=x.stderr.decode('utf-8')
  test(v['id'],(x.returncode,stdout,stderr)==(v['expected_rc'],v['expected_stdout'],v['expected_stderr']),{'RA':v['RA'],'GITHUB_RUN_ATTEMPT':v['GITHUB_RUN_ATTEMPT'],'rc':x.returncode,'stdout':stdout,'stderr':stderr})
 def model(v):
  if v['branch'] not in event['push']['branches']:return 'event_branch'
  if v['repository_id']!=1447799420:return 'repository'
  if v['actor']!='drknss89':return 'actor'
  if v['triggering_actor']!='drknss89':return 'triggering_actor'
  if v['attempt']!=1:return 'attempt'
  if not v['message'].lower().startswith('run r31 probe'):return 'prefix'
  if v['message'].split('\n',1)[0]!='RUN R31 PROBE ddf4f8f':return 'exact_first_line'
  if len(v['parents'])!=1:return 'parent_count'
  if v['parents'][0]!=v['before']:return 'before'
  if v['diff']!='A\tacceptance/RUN.txt':return 'sole_add'
  if v['tree']!=wanted_from_source:return 'exact_tree'
  if v['marker'] is None or re.sub(r'[ \t\r\n\v\f]','',v['marker'])!=v['parents'][0]:return 'marker_parent'
  return 'admissible-model-only'
 for g in pre['G']:
  rows=[]
  for c in g['subcases']:
   v={**pre['model_positive'],**c['overrides']};got=model(v)
   rows.append({'overrides':c['overrides'],'expected_gate':c['expected_gate'],'actual_gate':got})
  test(g['id'],all(x['expected_gate']==x['actual_gate'] for x in rows),rows)
 require([v['id'] for v in records]==pre['D']+pre['Y']+pre['P']+[v['id'] for v in pre['F']]+[v['id'] for v in pre['G']],'exact named inventory')
 require(not list((root/'run').iterdir()),'scratch residue')
 write('isolation-post.json',isolation())
 write('result.json',{'status':'PASS','inherited':42,'supplemental_static_model':17,'positive_sentinel':1,'negative_exit3':17,'unexpected':0,'runner_sha':sha(__file__),'predecl_sha':sha(out/'predeclaration.json')})
 print('PASS 42 inherited +17 separately counted static/model; no workflow execution',flush=True)
except BaseException as e:
 write('result.json',{'status':'STOP','reason':repr(e),'completed':len(records),'runner_sha':sha(__file__)})
 raise

