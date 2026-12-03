from playwright.sync_api import sync_playwright
import shutil
O="https://localhost:8443"; SITE="/tmp/w/a9/https/site"
with sync_playwright() as p:
  b=p.chromium.launch(executable_path="/usr/bin/google-chrome",args=["--ignore-certificate-errors"])
  ctx=b.new_context(ignore_https_errors=True,service_workers="allow")
  ctx.route("**/*",lambda rt: rt.continue_() if "localhost:8443" in rt.request.url else rt.fulfill(body="",content_type="text/javascript"))
  pg=ctx.new_page(); pg.goto(O+"/"); pg.wait_for_timeout(4000)
  k1=pg.evaluate("caches.keys()"); print("after v1 install:",k1)
  shutil.copy("/home/claude/darts-scorer/dist/sw.js",SITE+"/sw.js")
  pg.evaluate("navigator.serviceWorker.getRegistration().then(r=>r.update())"); pg.wait_for_timeout(4000); pg.reload(); pg.wait_for_timeout(2500)
  k=pg.evaluate("caches.keys()")
  print(("PASS" if k1==["darts-staging-v1"] and k==["darts-staging-v2"] else "FAIL"),"cache update v1→v2 (old removed, skipWaiting+claim)",k)
  ic=pg.evaluate("caches.open('darts-staging-v2').then(c=>c.match('./icon-192.png')).then(r=>r.arrayBuffer()).then(a=>crypto.subtle.digest('SHA-256',a)).then(h=>[...new Uint8Array(h)].map(x=>x.toString(16).padStart(2,'0')).join(''))")
  print(("PASS" if ic.startswith("e583c176208ab5a3") else "FAIL"),"cached icon-192.png = approved file",ic[:16])
  ctx.set_offline(True); pg.reload(); pg.wait_for_timeout(1500); print(("PASS" if pg.title()=="Darts Scorer STAGING" else "FAIL"),"offline launch from staging cache",pg.title()); ctx.set_offline(False)
  b.close()
