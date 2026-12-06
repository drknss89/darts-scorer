import json, re, sys
a=json.load(open(sys.argv[1])); b=json.load(open(sys.argv[2])); allok=True
def norm(ops):
    devs=set()
    for w,k,p,v in ops:
        if v and re.match(r'^"[a-z0-9]{6,10}"$', v) and ("claims" in p or "host" in p): devs.add(v.strip('"'))
    out=[]
    for w,k,p,v in ops:
        s=json.dumps([w,k,p,v])
        s=re.sub(r'mx[a-z0-9]{8,12}', 'MATCHID', s)
        for d in devs: s=s.replace(d,'DEVICE')
        s=re.sub(r'\b1\d{12}\b','T',s)
        s=re.sub(r'\\\\?"(started|updated|t|at|time|ts|date|end|ended)\\\\?":\s*\d+', r'"\1":T', s)
        out.append(s)
    return out
for g in a:
    na, nb = norm(a[g]["ops"]), norm(b[g]["ops"])
    same = na==nb; allok &= same and a[g]["state"]==b[g]["state"]
    print(f"{g}: {len(na)} DB writes each; identical after normalising ids/timestamps: {same}; final state identical: {a[g]['state']==b[g]['state']}")
    if not same:
        for x,y in zip(na,nb):
            if x!=y: print("  main:", x[:300]); print("  new: ", y[:300]); break
print("ALL IDENTICAL" if allok else "DIFFERENCES")
