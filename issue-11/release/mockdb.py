import json, threading, time, http.server, functools, copy, urllib.parse
class DB:
    def __init__(self): self.tree={}; self.log=[]; self.lock=threading.Lock()
    def _walk(self, path, create=False):
        parts=[p for p in path.strip("/").split("/") if p]; node=self.tree
        for p in parts[:-1]:
            if not isinstance(node,dict) or p not in node:
                if not create: return None, None
                node.setdefault(p,{}) if isinstance(node,dict) else None
            node=node[p]
        return node, (parts[-1] if parts else None)
    def get(self, path):
        parts=[p for p in path.strip("/").split("/") if p]; node=self.tree
        for p in parts:
            if not isinstance(node,dict) or p not in node: return None
            node=node[p]
        return node
    def _sv(self, v):
        if isinstance(v,dict):
            if v=={".sv":"timestamp"}: return int(time.time()*1000)
            return {k:self._sv(x) for k,x in v.items() if x is not None}
        return v
    def _clean(self, node):
        if isinstance(node,dict):
            for k in list(node):
                if isinstance(node[k],dict): self._clean(node[k])
                if node[k] is None or node[k]=={}: del node[k]
    def set(self, path, v):
        v=self._sv(v); parts=[p for p in path.strip("/").split("/") if p]
        if not parts: self.tree = v or {}; return
        node=self.tree
        for p in parts[:-1]:
            if not isinstance(node.get(p),dict): node[p]={}
            node=node[p]
        if v is None: node.pop(parts[-1],None)
        else: node[parts[-1]]=copy.deepcopy(v)
        self._clean(self.tree)
    def op(self, who, kind, path, v=None):
        with self.lock:
            self.log.append((who, kind, path, json.dumps(v, sort_keys=True) if v is not None else None))
            if kind=="set": self.set(path, v)
            elif kind=="update":
                for k,x in (v or {}).items(): self.set(path.rstrip("/")+"/"+k, x)
            elif kind=="remove": self.set(path, None)
            return self.get(path)
def serve(db):
    class H(http.server.BaseHTTPRequestHandler):
        def _h(self):
            self.send_header("Access-Control-Allow-Origin","*"); self.send_header("Access-Control-Allow-Headers","*"); self.send_header("Content-Type","application/json")
        def do_OPTIONS(self): self.send_response(204); self._h(); self.end_headers()
        def do_GET(self):
            q=urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query); p=q.get("p",[""])[0]
            with db.lock: v=db.get(p)
            b=json.dumps(v).encode(); self.send_response(200); self._h(); self.end_headers(); self.wfile.write(b)
        def do_POST(self):
            n=int(self.headers.get("Content-Length",0)); d=json.loads(self.rfile.read(n))
            v=db.op(d["who"], d["op"], d["p"], d.get("v")); b=json.dumps(v).encode()
            self.send_response(200); self._h(); self.end_headers(); self.wfile.write(b)
        def log_message(self,*a): pass
    s=http.server.ThreadingHTTPServer(("127.0.0.1",0),H); threading.Thread(target=s.serve_forever,daemon=True).start(); return s
MOCK_JS = r"""(function(){ if(window.firebase) return;
const B=window.__dbBase, WHO=window.__who||"?";
const j=(o)=>JSON.parse(JSON.stringify(o===undefined?null:o));
let q=Promise.resolve();   /* writes from one client are applied in order, as in Firebase */
const post=(op,p,v)=>{ const body=JSON.stringify({who:WHO,op,p,v:v===undefined?null:j(v)}); const r=q.then(()=>fetch(B,{method:"POST",body}).then(x=>x.json())); q=r.catch(()=>{}); return r; };
const getv=(p)=>fetch(B+"?p="+encodeURIComponent(p)).then(r=>r.json());
const snap=(p,v,ref)=>({key:p.split("/").filter(Boolean).pop()||null,ref,val:()=>j(v),exists:()=>v!==null&&v!==undefined,
  child:(c)=>snap(p+"/"+c, v&&typeof v==="object"?v[c]:null, ref.child(c)),forEach:(f)=>{ if(v&&typeof v==="object") for(const k of Object.keys(v)) if(f(snap(p+"/"+k,v[k],ref.child(k)))===true) return true; return false; }});
let auto=0; const pushId=()=>"-M"+Date.now().toString(36)+(auto++).toString(36)+Math.random().toString(36).slice(2,6);
const listeners=new Set();
function ref(path){ path=(path||"").replace(/\/+$/,"");
  const r={ key:path.split("/").filter(Boolean).pop()||null, toString:()=>path,
    child:(c)=>ref(path+"/"+c), get:()=>getv(path).then(v=>snap(path,v,r)), once:(ev)=>getv(path).then(v=>snap(path,v,r)),
    set:(v)=>post("set",path,v).then(()=>undefined), update:(o)=>post("update",path,o).then(()=>undefined), remove:()=>post("remove",path).then(()=>undefined),
    push:(v)=>{ const k=pushId(), c=ref(path+"/"+k); const p=v===undefined?Promise.resolve():c.set(v); c.then=p.then.bind(p); c.catch=p.catch.bind(p); return c; },
    transaction:async(fn)=>{ const cur=await getv(path); const nv=fn(j(cur)); if(nv===undefined) return {committed:false,snapshot:snap(path,cur,r)}; await post("set",path,nv); return {committed:true,snapshot:snap(path,nv,r)}; },
    onDisconnect:()=>({set:()=>Promise.resolve(),remove:()=>Promise.resolve(),cancel:()=>Promise.resolve(),update:()=>Promise.resolve()}),
    on:(ev,cb)=>{ const L={path,ev,cb,last:undefined,seen:new Set(),t:null};
      const tick=async()=>{ let v; try{ v=await getv(path); }catch(e){ return; }
        if(ev==="value"){ const s=JSON.stringify(v); if(s!==L.last){ L.last=s; cb(snap(path,v,r)); } }
        else if(ev==="child_added"&&v&&typeof v==="object"){ for(const k of Object.keys(v)) if(!L.seen.has(k)){ L.seen.add(k); cb(snap(path+"/"+k,v[k],ref(path+"/"+k))); } } };
      L.t=setInterval(tick,60); tick(); listeners.add(L); return cb; },
    off:(ev,cb)=>{ for(const L of [...listeners]) if(L.path===path&&(!ev||L.ev===ev)&&(!cb||L.cb===cb)){ clearInterval(L.t); listeners.delete(L); } },
  }; return r; }
const user={uid:window.__uid, email:window.__uid+"@example.com", displayName:window.__uid, updateProfile:()=>Promise.resolve(), getIdToken:()=>Promise.resolve("t")};
const authObj={ currentUser:user, onAuthStateChanged:(cb)=>{ setTimeout(()=>cb(user),0); return ()=>{}; }, signOut:()=>Promise.resolve(),
  signInWithEmailAndPassword:()=>Promise.resolve({user}), createUserWithEmailAndPassword:()=>Promise.resolve({user}), sendPasswordResetEmail:()=>Promise.resolve(),
  signInWithPopup:()=>Promise.resolve({user}), signInWithRedirect:()=>Promise.resolve(), getRedirectResult:()=>Promise.resolve({user:null}), setPersistence:()=>Promise.resolve() };
const db={ ref:(p)=>ref(p||""), goOffline(){}, goOnline(){} };
window.firebase={ initializeApp:()=>({}), apps:[1], database:Object.assign(()=>db,{ServerValue:{TIMESTAMP:{".sv":"timestamp"}}}), auth:Object.assign(()=>authObj,{GoogleAuthProvider:function(){ this.setCustomParameters=()=>{}; },Auth:{Persistence:{LOCAL:"local"}}}) };
})();"""
