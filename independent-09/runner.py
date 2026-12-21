import ast, collections, hashlib, importlib.util, itertools, json, os, pathlib, re, shutil, subprocess, sys, tempfile
P=pathlib.Path; root=P(sys.argv[1]).resolve(); out=root/'out'; inp=root/'input'; src=root/'source'/'acceptance'; work=root/'run'
def sha(p): return hashlib.sha256(P(p).read_bytes()).hexdigest()
def write(name,d): (out/name).write_text(json.dumps(d,indent=2,sort_keys=True)+'\n')
def step(msg): print(msg,flush=True); (out/'progress.log').open('a').write(msg+'\n')
def require(v,msg):
    if not v: raise RuntimeError(msg)
pre=json.loads((inp/'predecl/predeclaration-rev33.json').read_text())
oracle=json.loads((inp/'predecl/oracle-rev6i-204.json').read_text())
pinhashes={'rev6i':'e55c144e8cfdca21d9bfad10ee142a537924419a9f121c7608f50d4bb9004be0','rev31':'5b4c0fca2a355c7731ac25538fe68b3c50d0910616fb8c520a78098984fbb282','rev32':'6c997492c3147acdbf2c5058b79b6a8cd2d63216398b4e105db131efeee956ed'}
names=['r31_probe.py','test_r31.py','r31_netlink.py','r31_fetch.py']
files={n:sha(src/n) for n in names}
require(sha(inp/'predecl/predeclaration-rev33.json')=='2035062a9265f2ebc03e9e555d0aa39a9928ad0a60ba1f80b73c2b30dd8614ca','predecl sha')
require(sha(inp/'predecl/oracle-rev6i-204.json')==pre['oracle_file_sha256'],'oracle sha')
for k,v in pinhashes.items(): require(sha(inp/'pinned'/f'{k}-r31_probe.py')==v,'pinned '+k)
for n,h in pre['candidate'].items(): require(files[n]==h,'candidate '+n)
for n,h in pre['tools'].items(): require(sha(inp/'tools'/n)==h,'tool '+n)
require(files['r31_fetch.py']=='ec593d6cf8083760fa89fde4ff946f8aea723b1f50bccc187342469056f3df64' and files['r31_netlink.py']=='5fe01b0cae8b35a8b2f1475cb8fd40312e195d268100879dc9d1a239dac186ef','unchanged helpers')
def isolation():
    status={l.split(':',1)[0]:l.split(':',1)[1].strip() for l in P('/proc/self/status').read_text().splitlines() if ':' in l}
    net=os.readlink('/proc/self/ns/net'); dev=P('/proc/net/dev').read_text(); route=P('/proc/net/route').read_text()
    fds={str(fd):os.readlink(f'/proc/self/fd/{fd}') for fd in (0,1,2)}
    a={'uid':os.getuid(),'gid':os.getgid(),'net_namespace':net,'parent_net_namespace':sys.argv[2],'capabilities':{k:status[k] for k in ['CapEff','CapPrm','CapInh','CapAmb','CapBnd','NoNewPrivs']},'interfaces':dev,'ipv4_routes':route,'ipv6_routes':P('/proc/net/ipv6_route').read_text(),'fds':fds,'python':sys.version,'environment_keys':sorted(os.environ),'platform':os.uname().sysname+' '+os.uname().release}
    require(os.getuid()!=0 and net!=sys.argv[2] and all(int(status[k],16)==0 for k in ['CapEff','CapPrm','CapInh','CapAmb']) and status['NoNewPrivs']=='1','namespace/capabilities')
    require([x.split(':')[0].strip() for x in dev.splitlines()[2:]]==['lo'] and len(route.splitlines())<=1,'non-loopback or routes present')
    require(all(not x.startswith('socket:') for x in fds.values()),'inherited socket')
    return a
write('isolation-pre.json',isolation())
defs={(c.name,t.name) for c in ast.parse((src/'test_r31.py').read_text()).body if isinstance(c,ast.ClassDef) for t in c.body if isinstance(t,ast.FunctionDef) and t.name.startswith('test_')}
old={x for x in defs if not x[0].startswith('D06A_')}; diag=defs-old
require(len(defs)==247 and len(old)==190 and len(diag)==57,'inventory')
def short(x): return x[0].split('_')[1]+'.'+x[1].split('_')[1]
diagmap={short(x):x for x in diag}
require(len(diagmap)==57,'diag names')
mut=next(ast.literal_eval(n.value) for n in ast.parse((inp/'tools/controls33.py').read_text()).body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='MUT' for t in n.targets))
muthashes=json.loads((inp/'predecl/mutant-hashes.json').read_text()); require(muthashes==pre['mutations']['mutant_sha256'],'mutant manifest')
def mutate(name):
    t=(src/'r31_probe.py').read_text()
    for a,b in mut[name]:
        require(t.count(a)==1,'mutation substitution '+name); t=t.replace(a,b)
    data=t.encode(); require(hashlib.sha256(data).hexdigest()==muthashes[name],'mutant hash '+name)
    return data
for n in mut: mutate(n)
write('execution-predecl.json',{'source_tree':'3f7c3720b6005a09d9f7cb1bbd5c6c912d9159f6','candidate':'66a8019dde339cf5e36a5942529dcbc14e30eae7','runner_sha':sha(__file__),'candidate_sha256':files,'pinned':pinhashes,'predecl_sha256':sha(inp/'predecl/predeclaration-rev33.json'),'oracle_sha256':pre['oracle_file_sha256'],'mutant_hashes':muthashes,'baseline_expectations':pre['baselines_57'],'mutations':pre['mutations'],'D':pre['timed_D'],'edge_expectations':pre['edges'],'named_original':sorted('.'.join(x) for x in old),'named_candidate':sorted('.'.join(x) for x in defs),'stop_rule':'stop on any unexpected outcome; no rerun or repair','order':['regenerate-204-oracle','original190','full247','baselines','mutations','612-comparisons','edges']})
def snapshot(label,probe=None,mutated=None):
    d=P(tempfile.mkdtemp(prefix=label+'-',dir=work))
    for n in names: shutil.copyfile(src/n,d/n)
    if probe: shutil.copyfile(inp/'pinned'/f'{probe}-r31_probe.py',d/'r31_probe.py')
    if mutated: (d/'r31_probe.py').write_bytes(mutate(mutated))
    return d
def load(d,label):
    sys.dont_write_bytecode=True
    for n in ['r31_probe','r31_netlink','r31_fetch']:sys.modules.pop(n,None)
    spec=importlib.util.spec_from_file_location(label,d/'test_r31.py'); T=importlib.util.module_from_spec(spec)
    oldpath=list(sys.path); sys.path.insert(0,str(d))
    try:spec.loader.exec_module(T)
    finally:sys.path[:]=oldpath
    M=sys.modules['r31_probe']; require(P(M.__file__).resolve()==d/'r31_probe.py','module origin')
    return T,M
def parse(s):
    r={}; cur=None
    for l in s.splitlines():
        m=re.match(r'^(test_\w+) \(__main__\.(\w+)\.\1\)',l)
        if m:cur=(m[2],m[1])
        m=re.search(r'\.\.\. (ok|FAIL|ERROR)$',l)
        if m and cur:r[cur]={'ok':'PASS'}.get(m[1],m[1])
    for m in re.finditer(r'^(FAIL|ERROR): (test_\w+) \(__main__\.(\w+)\.\2\)',s,re.M):
        k=(m[3],m[2]);r[k]='ERROR' if r.get(k)=='ERROR' else m[1]
    return r
def run(label,expected,probe=None,mutated=None,full=False):
    step('START '+label); d=snapshot(label,probe,mutated)
    testargs=[] if full else sorted({c for c,t in expected}) if all({x for x in defs if x[0]==c}<=expected for c,t in expected) else sorted(c+'.'+t for c,t in expected)
    try:
        p=subprocess.run([sys.executable,'-I','-W','error::ResourceWarning',str(d/'test_r31.py'),'-v',*testargs],stdin=subprocess.DEVNULL,capture_output=True,timeout=600,cwd=work)
        (out/(label+'.stdout')).write_bytes(p.stdout); (out/(label+'.stderr')).write_bytes(p.stderr)
        s=(p.stdout+p.stderr).decode('utf-8',errors='replace'); r=parse(s)
        write(label+'.json',{'returncode':p.returncode,'results':{'.'.join(k):v for k,v in sorted(r.items())},'stdout_sha256':sha(out/(label+'.stdout')),'stderr_sha256':sha(out/(label+'.stderr')),'probe_sha256':sha(d/'r31_probe.py')})
        require(set(r)==expected,label+' named inventory mismatch '+str(set(r)^expected))
        require(p.returncode==(0 if all(v=='PASS' for v in r.values()) else 1),label+' returncode mismatch')
        require(bool(re.search(r'^Ran '+str(len(expected))+r' tests? in ',s,re.M)),label+' test count summary')
        require(not re.search(r'(?m)^Exception ignored in:',s),label+' incidental exception')
        step('RESULT '+label+' '+str(dict(collections.Counter(r.values())))); return r,s
    finally:shutil.rmtree(d)
def pass_all(label,inventory,full=False):
    r,s=run(label,inventory,full=full); require(set(r.values())=={'PASS'},label+' failed')
def baseline(name):
    r,s=run('baseline-'+name,diag,probe=name); want=next(v for k,v in pre['baselines_57'].items() if k.startswith(name+' ')); r={short(k):v for k,v in r.items()}
    for k,v in r.items():
        if v==want[k]['expect']:continue
        if name=='rev31' and k=='TA1.01' and v=='PASS':continue
        if name=='rev32' and k in ('TA1.01','TA1.02') and v=='FAIL':
            c,t=diagmap[k]; mm=re.search(r'^FAIL: '+t+r' \(__main__\.'+c+r'\.'+t+r'\)([^\n]*\n.*?)(?=^={5,}|\Z)',s,re.M|re.S)
            if mm and 'check_pending' in mm[1] and re.search(r'AssertionError: 0 != ([1-9]\d*)',mm[1]):continue
        raise RuntimeError('unexpected baseline '+name+' '+k+' '+v)
def schedule_oracle():
    step('START pinned Rev6i oracle'); d=snapshot('oracle',probe='rev6i')
    try:
        T,M=load(d,'oracle_test'); require(sha(d/'r31_probe.py')==pinhashes['rev6i'],'oracle origin sha')
        rows=[{'id':f'F{i:03d}','exit':x,'stdout':o,'close':c,'rev6i':list(T._simulate(M,x,o,c,'none')[:4])} for i,(x,o,c) in enumerate(T._schedules())]
        write('regenerated-oracle.json',rows)
        require(len(rows)==204 and len({(r['exit'],r['stdout'],r['close']) for r in rows})==204 and rows==oracle['fixtures'],'oracle mismatch')
        edges={str(k):list(T._simulate(M,6-k*.032,'ok','exit','flood')[:4]) for k in [0.,.5,1.,2.,4.]}
        write('rev6i-edges.json',edges)
        for k,v in edges.items():require(v==pre['edges'][k]['rev6i'],'Rev6i edge '+k)
        step('RESULT pinned Rev6i oracle 204/204; Rev6i edges 5/5');return rows,edges
    finally:shutil.rmtree(d)
def compare(rows,oldedges):
    step('START candidate schedules'); d=snapshot('comparison')
    try:
        T,M=load(d,'candidate_test'); D={x['id']:x['allowed'] for x in pre['timed_D']}
        require(set(D)=={x['id'] for x in rows if x['exit'] is not None and 5.868<x['exit']<=6 and x['stdout'] in ('ok','bad','none') and x['rev6i'][0] in ('parsed','unparsed')},'D mismatch')
        result=[]
        for x in rows:
            for mode,e,cost in [('quiet','none',0),('flood','flood',0),('timed_flood','flood',.002)]:
                got=list(T._simulate(M,x['exit'],x['stdout'],x['close'],e,read_cost=cost)[:4])
                exp=x['rev6i']; row={'id':x['id'],'set':mode,'oracle':exp,'candidate':got,'allowed':got in (D[x['id']] if mode=='timed_flood' and x['id'] in D else [exp])}
                result.append(row)
                if not row['allowed']:write('comparisons.json',result); raise RuntimeError('unexpected comparison '+str(row))
        write('comparisons.json',result); require(len(result)==612,'comparison count')
        step('RESULT 612 comparisons '+str(dict(collections.Counter(r['set'] for r in result if r['candidate']!=r['oracle']))))
        require(M.DIAG_PUMP_READS==16,'pump count')
        edges=[]
        for k in [0.,.5,1.,2.,4.]:
            got=list(T._simulate(M,6-k*.032,'ok','exit','flood',read_cost=.002)[:4]); edges.append({'k':k,'candidate':got,'rev6i':oldedges[str(k)]})
            if got!=pre['edges'][str(k)]['candidate']:write('edges.json',edges); raise RuntimeError('edge '+str(k))
        write('edges.json',edges); step('RESULT paired edges 5/5')
    finally:shutil.rmtree(d)
try:
    rows,edges=schedule_oracle()
    pass_all('original190',old)
    pass_all('full247',defs,True)
    for name in ['rev6i','rev31','rev32']:baseline(name)
    for n in sorted(mut,key=lambda s:int(s[1:])):
        wanted=set(pre['mutations']['named'][n]); inventory=diag if n in pre['mutations']['full_runs'] else {diagmap[k] for k in wanted}
        r,s=run('mutation-'+n,inventory,mutated=n); r={short(k):v for k,v in r.items()}; fail={k for k,v in r.items() if v=='FAIL'}
        require(not any(v=='ERROR' for v in r.values()) and wanted<=fail,'mutation target/error '+n)
        if n in pre['mutations']['exactness_required']:require(fail==set(pre['mutations'][n+'_exact']),'mutation exact set '+n)
    compare(rows,edges)
    require(not list(work.iterdir()),'leftover temp paths '+str(list(work.iterdir())))
    write('isolation-post.json',isolation());write('result.json',{'status':'PASS','runner_sha':sha(__file__)})
    step('PASS all independent offline regression gates')
except BaseException as e:
    write('result.json',{'status':'STOP','reason':repr(e),'runner_sha':sha(__file__),'leftovers':[str(x.name) for x in work.iterdir()]})
    step('STOP '+repr(e)); raise
