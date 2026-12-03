import json, os, re, secrets, requests, time
ORIG="https://darts-scorer-staging.web.app"; DB="https://darts-scorer-staging-default-rtdb.firebaseio.com"
HTML=requests.get(ORIG+"/index.html").text
API=re.search(r'apiKey: "([^"]+)"',HTML).group(1)
CF="/tmp/live/creds.json"
def creds():
  if os.path.exists(CF): return json.load(open(CF))
  run=secrets.token_hex(3); c={"run":run,"acc":{k:{"name":f"QA {k.upper()} {run}","email":f"qa-claude-{run}-{k}@example.com","pw":secrets.token_urlsafe(14)} for k in "abc"}}
  json.dump(c,open(CF,"w")); os.chmod(CF,0o600); return c
def token(acc):
  r=requests.post(f"https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key={API}",json={"email":acc["email"],"password":acc["pw"],"returnSecureToken":True}).json()
  return r.get("idToken"), r.get("localId"), r
def db(method,path,tok=None,**kw):
  url=f"{DB}/{path}.json"+(f"?auth={tok}" if tok else "")
  if "params" in kw:
    q="&".join(f"{k}={v}" for k,v in kw.pop("params").items()); url+=("&" if tok else "?")+q
  r=requests.request(method,url,**kw); return r.status_code, (r.json() if r.text else None)
R=[]
def ok(cat,n,c,x=""):
  R.append((cat,"PASS" if c else "FAIL",n,str(x)[:300])); print(cat,"PASS" if c else "FAIL",n,str(x)[:300],flush=True)
def blocked(cat,n,x=""):
  R.append((cat,"BLOCKED",n,str(x)[:300])); print(cat,"BLOCKED",n,x,flush=True)
def save(name): json.dump(R,open(f"/tmp/live/{name}.json","w"),indent=1)
INJECT_MARK='})();\n</script>'
def instrumented_ctx(browser,**kw):
  ctx=browser.new_context(service_workers="block",**kw); ctx.add_init_script(SHARD_FIX)
  def h(rt):
    resp=rt.fetch(); body=resp.text(); i=body.rfind(INJECT_MARK)
    body=body[:i]+'window.T=(c)=>eval(c);\n'+body[i:]; rt.fulfill(response=resp,body=body)
  ctx.route(re.compile(r"^https://darts-scorer-staging\.web\.app/(index\.html)?(\?.*)?$"),h)
  return ctx
PROD_PAT=re.compile(r"c9db4|script\.google|emailjs|github\.io|drknss89")

SHARD_FIX="(()=>{try{for(const k of Object.keys(localStorage)) if(k.startsWith('firebase:host:')) localStorage.removeItem(k);}catch(e){}})();"
