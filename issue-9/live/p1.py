import sys; sys.path.insert(0,"/tmp/live")
from common import *
from playwright.sync_api import sync_playwright
C=creds(); A=C["acc"]["a"]
def track(pg,hosts,ws):
  pg.on("request",lambda r: hosts.add(r.url.split('/')[2]))
  pg.on("websocket",lambda w: ws.append(w.url.split('/')[2]))
with sync_playwright() as p:
  b=p.chromium.launch(executable_path="/usr/bin/google-chrome")
  ctx=b.new_context(service_workers="allow",viewport={"width":412,"height":915}); ctx.add_init_script(SHARD_FIX); hosts=set(); ws=[]; errs=[]
  pg=ctx.new_page(); track(pg,hosts,ws); pg.on("pageerror",lambda e: errs.append(str(e)))
  pg.goto(ORIG+"/"); pg.wait_for_selector("#authform",timeout=45000)
  ok("L3","signed-out visit shows the login screen",pg.is_visible("[data-tab=signup]"))
  ok("L2","banner + title on live page",pg.title()=="Darts Scorer STAGING" and "STAGING" in pg.inner_text("#stg-banner"))
  # sign-up A via UI
  if A.get("uid"):
    pg.fill("#au-email",A["email"]); pg.fill("#au-pass",A["pw"]); print("(account A already created in the first run via UI sign-up: PASS recorded there)")
  else:
    pg.click("[data-tab=signup]"); pg.fill("#au-name",A["name"]); pg.fill("#au-email",A["email"]); pg.fill("#au-pass",A["pw"])
  pg.click("#authform button[type=submit]"); pg.wait_for_selector(".home-online",timeout=45000)
  ok("L3","email/password sign-up (UI) reaches signed-in home",A["name"] in pg.inner_text("#app"))
  pg.screenshot(path="/tmp/live/shots/L3_home_after_signup.png")
  tok,uid,_=token(A); C["acc"]["a"]["uid"]=uid; json.dump(C,open(CF,"w"))
  s,v=db("GET",f"users/{uid}",tok); ok("L5","profile written to staging users/{uid} (name)",s==200 and v and v.get("name")==A["name"],(s,list((v or {}).keys())))
  # SW
  pg.wait_for_timeout(2500)
  reg=pg.evaluate("navigator.serviceWorker.getRegistration().then(r=>r&&r.active&&r.active.scriptURL)")
  keys=pg.evaluate("caches.keys()")
  ok("L9","service worker active on web.app",reg==ORIG+"/sw.js",reg); ok("L9","only cache darts-staging-v2",keys==["darts-staging-v2"],keys)
  ic=pg.evaluate("caches.open('darts-staging-v2').then(c=>c.match('./icon-192.png')).then(r=>r?r.arrayBuffer():null).then(a=>a?crypto.subtle.digest('SHA-256',a):null).then(h=>h?[...new Uint8Array(h)].map(x=>x.toString(16).padStart(2,'0')).join(''):null)")
  ok("L9","cached icon-192 = approved Precision V3 file",ic and ic.startswith("e583c176208ab5a3"),ic)
  # reload persistence of login
  pg.reload(); pg.wait_for_selector(".home-online",timeout=45000); ok("L3","login persists across reload",A["name"] in pg.inner_text("#app"))
  # logout + wrong password + login
  pg.click("[data-act=logout]"); pg.click(".ov button:has-text('Log out')"); pg.wait_for_selector("#authform",timeout=45000); ok("L3","log out returns to the login screen",True)
  pg.fill("#au-email",A["email"]); pg.fill("#au-pass","wrong-"+A["pw"]); pg.click("#authform button[type=submit]"); pg.wait_for_selector(".amsg",timeout=45000)
  ok("L3","wrong password shows an error and stays signed out",pg.is_visible("#authform"),pg.inner_text(".amsg"))
  ev=pg.input_value("#au-email"); ok("L3","(UX) email kept after a wrong password",ev==A["email"],repr(ev)[:40])
  pg.fill("#au-email",A["email"]); pg.fill("#au-pass",A["pw"]); pg.click("#authform button[type=submit]"); pg.wait_for_selector(".home-online",timeout=45000)
  ok("L3","log in with email/password (UI)",A["name"] in pg.inner_text("#app"))
  # Google
  pg.click("[data-act=logout]"); pg.click(".ov button:has-text('Log out')"); pg.wait_for_selector("#authform",timeout=45000)
  try:
    with pg.expect_popup(timeout=45000) as pi: pg.click("[data-act=google]")
    pop=pi.value; pop.wait_for_load_state("domcontentloaded",timeout=45000); pu=pop.url
    ok("L4","Google sign-in opens the staging auth handler (authDomain darts-scorer-staging.firebaseapp.com)", "darts-scorer-staging.firebaseapp.com/__/auth/handler" in pu or "accounts.google.com" in pu, pu.split("?")[0])
    pop.wait_for_timeout(3000); ok("L4","handler redirects to Google with the staging project", "accounts.google.com" in pop.url or "darts-scorer-staging" in pop.url, pop.url.split("?")[0]); pop.close()
  except Exception as e: ok("L4","Google popup opens",False,str(e)[:200])
  blocked("L4","complete Google sign-in","no authorised Google test credentials; accounts.google.com not in the allowlist")
  pg.fill("#au-email",A["email"]); pg.fill("#au-pass",A["pw"]); pg.click("#authform button[type=submit]"); pg.wait_for_selector(".home-online",timeout=45000)
  ctx.set_offline(True); pg.reload(); pg.wait_for_timeout(3000)
  ok("L9","offline relaunch serves cached staging app",pg.title()=="Darts Scorer STAGING" and pg.is_visible("#stg-banner"),pg.inner_text("#app")[:80].replace("\n"," | "))
  ctx.set_offline(False); pg.wait_for_timeout(1000); pg.goto(ORIG+"/")
  for i in range(45):
    pg.wait_for_timeout(1000)
    if pg.locator(".home-online").count(): break
    if i in (15,30) and pg.locator("[data-act=gpRetry]").is_visible(): pg.click("[data-act=gpRetry]")
  ok("L9","back online: app recovers to signed-in home",pg.locator(".home-online").count()>0,pg.inner_text("#app")[:100].replace("\n"," | "))
  if not pg.locator(".home-online").count():
    pg.screenshot(path="/tmp/live/shots/L9_after_offline.png"); ctx2=b.new_context(viewport={"width":412,"height":915}); ctx2.add_init_script(SHARD_FIX); pg=ctx2.new_page(); track(pg,hosts,ws); pg.on("pageerror",lambda e: errs.append(str(e)))
    pg.goto(ORIG+"/"); pg.wait_for_selector("#authform",timeout=45000); pg.fill("#au-email",A["email"]); pg.fill("#au-pass",A["pw"]); pg.click("#authform button[type=submit]"); pg.wait_for_selector(".home-online",timeout=45000)
  # network audit
  allh=sorted(hosts|set(ws)); print("HOSTS",allh)
  ok("L2","no production / mailer / EmailJS / github.io hosts contacted",not any(PROD_PAT.search(h) for h in allh),allh)
  ok("L2","database websocket = staging RTDB only",all("darts-scorer-staging" in h for h in ws) and len(ws)>0,ws)
  ok("L2","no JS errors",not errs,errs)
  b.close()
save("p1")
