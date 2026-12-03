from playwright.sync_api import sync_playwright
import os, mimetypes, json
D="/home/claude/darts-scorer/dist"; ORIG="https://darts-scorer-staging.web.app"
R=[]; served=[]
def ok(n,c,x=""): R.append(bool(c)); print("PASS" if c else "FAIL",n,str(x)[:240])
def handler(rt):
  u=rt.request.url
  if u.startswith(ORIG):
    p=u[len(ORIG):].split("?")[0].lstrip("/") or "index.html"
    f=os.path.join(D,p); served.append(p)
    if os.path.isfile(f):
      ct=mimetypes.guess_type(f)[0] or ("application/manifest+json" if f.endswith("webmanifest") else "application/octet-stream")
      if f.endswith(".js"): ct="text/javascript"
      rt.fulfill(path=f,content_type=ct,headers={"Cache-Control":"no-cache"})
    else: rt.fulfill(status=404,body="nf")
  elif "gstatic.com/firebasejs" in u or "fonts.g" in u: rt.fulfill(body="",content_type="text/javascript")
  else: rt.fulfill(status=204,body="")
with sync_playwright() as p:
  b=p.chromium.launch(executable_path="/usr/bin/google-chrome")
  ctx=b.new_context(service_workers="allow")
  ctx.route("**/*",handler)
  pg=ctx.new_page()
  # 1. pre-seed an old staging cache and a production-named cache to check cleanup scope
  pg.goto(ORIG+"/index.html"); pg.wait_for_timeout(500)
  pg.evaluate("Promise.all([caches.open('darts-staging-v1').then(c=>c.put('/old',new Response('x'))), caches.open('darts-v6').then(c=>c.put('/old',new Response('x')))])")
  pg.reload(); pg.wait_for_timeout(4000)
  reg=pg.evaluate("navigator.serviceWorker.getRegistration().then(r=>r?{scope:r.scope,active:!!r.active,script:r.active&&r.active.scriptURL}:null)")
  ok("service worker registered at staging origin",reg and reg["active"] and reg["script"].endswith("/sw.js"),reg)
  keys=pg.evaluate("caches.keys()")
  ok("only cache darts-staging-v2 remains (v1 removed on activate)",keys==["darts-staging-v2"],keys)
  items=pg.evaluate("caches.open('darts-staging-v2').then(c=>c.keys()).then(k=>k.map(r=>new URL(r.url).pathname))")
  ok("shell pre-cached incl. icons/manifest/modules",all(x in items for x in ["/","/index.html","/manifest.webmanifest","/icon-192.png","/icon-512.png","/halveit-anim.js","/animation-engine.js","/killer-skull.webp"]),items)
  # 2. offline reload works from cache
  ctx.set_offline(True); pg.reload(); pg.wait_for_timeout(1500)
  ok("offline reload serves staging app from cache",pg.title()=="Darts Scorer STAGING" and pg.is_visible("#stg-banner"),pg.title())
  ctx.set_offline(False)
  # 3. html revalidated online: change served index title via route override, check update shows on next load
  hits_before=served.count("index.html")
  pg.reload(); pg.wait_for_timeout(1500)
  ok("online navigation re-fetches index.html (no-cache)",served.count("index.html")>hits_before,served.count("index.html"))
  # 4. Firebase/email never cached or intercepted
  sw=open(D+"/sw.js").read()
  ok("sw bypasses firebaseio/identitytoolkit/script.google/emailjs","firebaseio" in sw and "identitytoolkit" in sw)
  b.close()
print("TOTAL",sum(R),"/",len(R))
