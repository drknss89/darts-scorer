import sys; sys.path.insert(0,"/tmp/live")
from common import *
from playwright.sync_api import sync_playwright
import secrets
acc={"name":"QA R","email":f"qa-claude-{secrets.token_hex(3)}-r@example.com","pw":secrets.token_urlsafe(14)}
r=requests.post(f"https://identitytoolkit.googleapis.com/v1/accounts:signUp?key={API}",json={"email":acc["email"],"password":acc["pw"],"returnSecureToken":True}).json()
tok,uid=r["idToken"],r["localId"]
R.clear()
try:
 with sync_playwright() as p:
  b=p.chromium.launch(executable_path="/usr/bin/google-chrome"); ctx=b.new_context(service_workers="allow",viewport={"width":412,"height":915}); pg=ctx.new_page(); ws=[]
  pg.on("websocket",lambda w: ws.append(w.url.split('/')[2]))
  pg.goto(ORIG+"/"); pg.wait_for_selector("#authform",timeout=45000)
  pg.fill("#au-email",acc["email"]); pg.fill("#au-pass",acc["pw"]); pg.click("#authform button[type=submit]"); pg.wait_for_selector(".home-online",timeout=45000)
  for n in range(3):
    t0=time.time(); pg.reload(); pg.wait_for_selector(".home-online",timeout=45000); ok("L9",f"reload {n+1} reaches home (shard host allowed, no workaround)",True,f"{time.time()-t0:.1f}s")
  ctx.set_offline(True); pg.reload(); pg.wait_for_timeout(3000); ok("L9","offline relaunch shows cached staging shell",pg.title()=="Darts Scorer STAGING")
  ctx.set_offline(False); t0=time.time(); pg.goto(ORIG+"/")
  got=False
  for i in range(45):
    pg.wait_for_timeout(1000)
    if pg.locator(".home-online").count(): got=True; break
  ok("L9","back online: app recovers to signed-in home",got,f"{time.time()-t0:.1f}s")
  print("ws hosts",sorted(set(ws)))
  b.close()
finally:
  s,_=db("DELETE",f"users/{uid}",tok); r2=requests.post(f"https://identitytoolkit.googleapis.com/v1/accounts:delete?key={API}",json={"idToken":tok})
  ok("CLEAN","disposable account + users/{uid} deleted",s==200 and r2.status_code==200)
save("p5")
