import os
import sys
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
from threading import Thread
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright

NAME = "pinned Chromium offline application render"
root = Path(os.environ["QA_ROOT"]).resolve()
class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

def run():
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=str(root))) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        origin = "http://127.0.0.1:" + str(server.server_port)
        errors = []
        unexpected = []
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(executable_path=os.environ["CHROME"], headless=True)
                try:
                    context = browser.new_context(service_workers="block")
                    def route_request(route):
                        url = urlsplit(route.request.url)
                        if url.scheme == "http" and url.netloc == origin.split("://", 1)[1] and route.request.method in ("GET", "HEAD"):
                            route.continue_()
                        elif url.scheme == "https" and url.hostname in ("fonts.googleapis.com", "fonts.gstatic.com", "www.gstatic.com") and route.request.method == "GET":
                            route.abort()
                        else:
                            unexpected.append("unexpected request")
                            route.abort()
                    context.route("**/*", route_request)
                    page = context.new_page()
                    page.on("pageerror", lambda error: errors.append("uncaught JavaScript error"))
                    def console(message):
                        if message.type == "error":
                            location = urlsplit(message.location.get("url", ""))
                            if not (location.scheme == "https" and location.hostname in ("fonts.googleapis.com", "fonts.gstatic.com", "www.gstatic.com") and message.text.startswith("Failed to load resource:")):
                                errors.append("unexpected console error")
                    page.on("console", console)
                    response = page.goto(origin + "/index.html", wait_until="load", timeout=30000)
                    if response is None or response.status != 200:
                        raise RuntimeError("local document response")
                    if page.title() != "Darts Scorer":
                        raise RuntimeError("document title")
                    page.locator("#app h1").first.wait_for(state="visible", timeout=15000)
                    page.wait_for_function("!document.querySelector('#app').innerText.includes('Loading…')", timeout=15000)
                    if not page.locator("#app").inner_text().strip():
                        raise RuntimeError("empty app root")
                    if errors or unexpected:
                        raise RuntimeError("unexpected browser error or request")
                    context.close()
                finally:
                    browser.close()
        finally:
            server.shutdown()
            thread.join(timeout=5)

try:
    run()
except Exception as error:
    print("FAIL " + NAME, flush=True)
    print("Diagnostic class: " + type(error).__name__, flush=True)
    sys.exit(1)
print("PASS " + NAME, flush=True)
print("TOTAL 1/1 PASS", flush=True)
