import json,pathlib,sys
out=pathlib.Path(sys.argv[1])
target='qa/acceptance/r31-probe-d06a-rev3.3-hosted-a'
prep='0d0cb4b1a2158eeff532d334627d694d2542703a'
msg='RUN R31 PROBE ddf4f8f'
paths=['.github/workflows/qa-r31-probe.yml','acceptance/RUN.txt','acceptance/r31_fetch.py','acceptance/r31_netlink.py','acceptance/r31_probe.py','acceptance/test_r31.py']
valid={'branch':target,'repository_id':1447799420,'actor':'drknss89','triggering_actor':'drknss89','attempt':1,'message':msg,'parents':[prep],'before':prep,'diff':'A\tacceptance/RUN.txt','tree':['100644 blob '+p for p in paths],'marker':prep}
F=[('1','1'),('2','2'),('1','2'),('2','1'),('',''),(None,None),(None,'1'),('1',None),('','1'),('1',''),('01','1'),('1','01'),(' 1','1'),('1 ','1'),('1\n','1'),('1','1\n'),('true','true'),('0','0')]
f=[{'id':f'F{i:02d}','RA':a,'GITHUB_RUN_ATTEMPT':b,'expected_rc':0 if i==1 else 3,'expected_stdout':'REACHED\n' if i==1 else f'ABORT: re-runs are not allowed (attempt {b or "unset"})\n','expected_stderr':''} for i,(a,b) in enumerate(F,1)]
g=[]
def group(number,cases):
 g.append({'id':f'G{number:02d}','subcases':[{'overrides':o,'expected_gate':gate} for o,gate in cases]})
group(1,[({},'admissible-model-only')])
for i,b in enumerate(['qa/acceptance/r31-probe','qa/acceptance/r31-probe-d06a-rev3.3-hosted-prep','qa/acceptance/r31-probe-d06a-rev3.3','qa/unrelated'],2):group(i,[({'branch':b},'event_branch')])
group(6,[({'repository_id':1447799421},'repository')])
group(7,[({'actor':'other'},'actor')])
group(8,[({'triggering_actor':'other'},'triggering_actor')])
group(9,[({'attempt':2},'attempt')])
group(10,[({'message':'Hosted-A transport prep: no marker'},'prefix')])
group(11,[({'message':'RUN R31 PROBE wrong'},'exact_first_line')])
group(12,[({'parents':[]},'parent_count'),({'parents':[prep,'1'*40]},'parent_count')])
group(13,[({'before':'1'*40},'before')])
group(14,[({'diff':''},'sole_add'),({'diff':'A\tacceptance/RUN.txt\nM\tacceptance/test_r31.py'},'sole_add'),({'diff':'M\tacceptance/RUN.txt'},'sole_add'),({'diff':'A\tacceptance/other.txt'},'sole_add')])
group(15,[({'tree':['100755 blob '+paths[0]]+valid['tree'][1:]},'exact_tree'),({'tree':valid['tree']+['100644 blob acceptance/other.txt']},'exact_tree'),({'tree':valid['tree'][:-1]},'exact_tree')])
group(16,[({'marker':'1'*40},'marker_parent'),({'marker':None},'marker_parent')])
group(17,[({'message':'Hosted-A transport prep: retarget workflow, no marker','diff':'','marker':None},'prefix')])
pre={'approval':'#42 7922015381 + 7921894269; owner #42 7922161998/#27 7922157221; 08 source PASS #27 7926299283','candidate':'66a8019dde339cf5e36a5942529dcbc14e30eae7','prep':prep,'base_tree':'3f7c3720b6005a09d9f7cb1bbd5c6c912d9159f6','prep_tree':'fe8f224156b2d5f82084ec05e14721f4e63e085f','workflow_sha':'6d6f7a25d67f43bc4657d808ad8c08d671007f45252eb1c9e908e7508d169afb','workflow_blob':'043539b8fa3b7454f0abbb57781d599b4d78ef7b','baseline_workflow_sha':'f4c98bca45f91ae3973a131d8cd005a5ca67b0d4df1080e7d26d4fd55d041769','D':[f'D{i:02d}' for i in range(1,6)],'Y':[f'Y{i:02d}' for i in range(1,14)],'P':[f'P{i:02d}' for i in range(1,7)],'F':f,'G':g,'model_positive':valid,'all_named_expectation':'PASS; stop on first unexpected result; not an actual dispatch','shell_scope':'exact hash-checked strict mode + first-attempt guard + echo REACHED ONLY','counts':{'inherited':42,'supplemental':17}}
(out/'predeclaration.json').write_text(json.dumps(pre,indent=2,sort_keys=True)+'\n')
