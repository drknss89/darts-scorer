from playwright.sync_api import sync_playwright
import json
FAKE=open("/tmp/w/fakefb.js").read()
STUB="""(()=>{const F=window.__fakeFirebase;window.__cfgs=[];
window.firebase={apps:[],initializeApp(c){window.__cfgs.push(c);return{}},database:Object.assign(()=>F.database(),F.database),
auth:Object.assign(()=>({onAuthStateChanged(cb){setTimeout(()=>cb({uid:'stg1',email:'t@example.com',displayName:'Tester',updateProfile:async()=>{}}),window.__AUTHDELAY||100);return()=>{}},signOut:async()=>{},currentUser:null}),{GoogleAuthProvider:function(){}})};})();"""
R=[]
def ok(n,c,x=""): R.append(c); print("PASS" if c else "FAIL",n,str(x)[:220])
with sync_playwright() as p:
  b=p.chromium.launch(executable_path="/usr/bin/google-chrome")
  for path in ["index.html","camera.html"]:
    pg=b.new_page(viewport={"width":412,"height":915}); hosts=set(); errs=[]
    pg.add_init_script("window.__PAGE_ID='s';"+FAKE)
    pg.on("request",lambda r: hosts.add(r.url.split("/")[2]))
    pg.on("pageerror",lambda e: errs.append(str(e)))
    def route(rt):
      u=rt.request.url
      if "firebase-app-compat" in u: rt.fulfill(body=STUB,content_type="text/javascript")
      elif "gstatic.com/firebasejs" in u: rt.fulfill(body="",content_type="text/javascript")
      elif "localhost" in u: rt.continue_()
      else: rt.fulfill(body="",status=200)
    pg.route("**/*",route)
    if path=="index.html": pg.add_init_script("window.__AUTHDELAY=1800")
    pg.goto(f"http://localhost:8790/{path}")
    if path=="index.html":
      pg.wait_for_timeout(700); pg.screenshot(path="/tmp/w/STG_loading.png")
      L=pg.evaluate("(()=>{const i=document.querySelector('.gp-loading img');return i?[i.getAttribute('src'),i.naturalWidth,i.complete]:null})()")
      ok("loading screen shows icon-192.png (loaded)",L and L[0]=="icon-192.png" and L[1]==192,L)
      ok("loading label STAGING",pg.is_visible("text=STAGING >> nth=0") and "STAGING" in pg.inner_text(".gp-loading"))
      for href,size in [("icon-192.png",192),("icon-512.png",512),("icon-maskable-512.png",512),("apple-touch-icon.png",180)]:
        r=pg.evaluate(f"fetch('{href}').then(r=>r.blob()).then(b=>createImageBitmap(b)).then(i=>[i.width,i.height])")
        ok(f"served {href} {size}px",r==[size,size],r)
      links=pg.evaluate("[...document.querySelectorAll('link[rel=icon],link[rel=apple-touch-icon],link[rel=manifest]')].map(l=>l.rel+':'+l.getAttribute('href'))")
      ok("head links: manifest/icon/apple-touch",links==['manifest:manifest.webmanifest','icon:icon-192.png','apple-touch-icon:apple-touch-icon.png'],links)
    pg.wait_for_timeout(2500)
    if path=="index.html":
      cfg=pg.evaluate("window.__cfgs")
      ok("index: Firebase initialised with staging project only",len(cfg)>=1 and all(c["projectId"]=="darts-scorer-staging" and "staging" in c["databaseURL"] for c in cfg),[c["projectId"] for c in cfg])
      src=open("/home/claude/darts-scorer/dist/index.html").read(); ok("index: MAILER and EMAILJS null in served file",src.count("const MAILER = null;")==1 and src.count("const EMAILJS = null;")==1 and "script.google.com/macros" not in src)
      ok("index: title / banner / loading label",pg.evaluate("document.title")=="Darts Scorer STAGING" and pg.is_visible("#stg-banner"),pg.inner_text("#stg-banner"))
      t=pg.inner_text("#app"); ok("index: reached signed-in home",("Play" in t) and "Sign in" not in t,t[:120].replace("\n"," | "))
      pg.screenshot(path="/tmp/w/STG_home.png")
      # play a quick local 501 via T-less path: use globals
      sw=open("/home/claude/darts-scorer/dist/sw.js").read(); ok("sw cache name distinct",'"darts-staging-v2"' in sw)
      mf=json.load(open("/home/claude/darts-scorer/dist/manifest.webmanifest")); ok("manifest distinct + icons",mf["name"]=="Darts Scorer STAGING" and [(i["src"],i["sizes"],i.get("purpose","any")) for i in mf["icons"]]==[("icon-192.png","192x192","any"),("icon-512.png","512x512","any"),("icon-maskable-512.png","512x512","maskable")],mf["icons"])
    else:
      ok("camera: staging config",pg.evaluate("FIREBASE_CONFIG.projectId")=="darts-scorer-staging" and pg.evaluate("document.title").startswith("STAGING"))
    ok(f"{path}: no requests to production/email hosts",not any(h for h in hosts if any(x in h for x in ["c9db4","script.google","emailjs","github.io"])),sorted(hosts))
    ok(f"{path}: no JS errors",not errs,errs)
  b.close()
print("TOTAL",sum(R),"/",len(R))
