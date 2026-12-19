from pathlib import Path
import re, json, hashlib
b=Path('baseline.html').read_bytes()
c=Path('chart.md').read_text()
rows={}
for score,route,darts in re.findall(r'^\| (\d+) \| ([^|]+) \| ([23]) \|$',c,re.M):
    s=int(score)
    assert s not in rows
    tokens=route.strip().split(' + ')
    assert len(tokens)==int(darts)
    rows[s]=' '.join(tokens)
assert list(rows)==sorted(rows) and len(rows)==123
assert set(range(41,171))-set(rows)=={159,162,163,165,166,168,169}
lines=['/* Display-only owner-approved GAME-01 checkout recommendations. The checkout solver is unchanged. */','const RECOMMENDED_DOUBLE_OUT = Object.freeze({']
for s,route in rows.items():
    lines.append(f'  {s}: {json.dumps(route)},')
lines+=['});','function recommendedCheckout(s, left, dbl){','  if(dbl && left===3 && Number.isInteger(s) && s>=41 && s<=170){','    const route = RECOMMENDED_DOUBLE_OUT[s];','    return route ? route.split(" ") : null;','  }','  return checkout(s, left, dbl);','}','']
new=('\n'.join(lines)+'\n').encode()
marker=b'/* ---------- match engine ---------- */'
old1=b'const co = !match.over && prefs.hints ? checkout(P.left,3,true) : null;'
new1=b'const co = !match.over && prefs.hints ? recommendedCheckout(P.left,3,true) : null;'
old2=b'const co = checkout(p.score, 3, dbl);'
new2=b'const co = recommendedCheckout(p.score, 3, dbl);'
assert all(b.count(x)==1 for x in (marker,old1,old2))
candidate=b.replace(marker,new+marker).replace(old1,new1).replace(old2,new2)
assert candidate.replace(new,b'').replace(new1,old1).replace(new2,old2)==b
Path('candidate.html').write_bytes(candidate)
Path('expected.json').write_text(json.dumps(rows,sort_keys=True,indent=2)+'\n')
print('TABLE_ROWS',len(rows),'CANDIDATE_SHA256',hashlib.sha256(candidate).hexdigest())
print('BASELINE_BYTES',len(b),'CANDIDATE_BYTES',len(candidate),'ONLY_3_APPROVED_REGIONS PASS')
