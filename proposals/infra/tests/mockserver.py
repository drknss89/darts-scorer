"""Tiny local HTTP mock (127.0.0.1 only) for the CI tool tests. Routes: {(METHOD, regex): handler(m, body, query)}"""
import http.server, json, re, threading, urllib.parse

class Mock:
    def __init__(self):
        self.routes = []; self.log = []
        mock = self
        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def _go(self, method):
                n = int(self.headers.get("Content-Length") or 0); body = self.rfile.read(n) if n else b""
                u = urllib.parse.urlsplit(self.path); q = urllib.parse.parse_qs(u.query)
                mock.log.append((method, self.path, dict(self.headers), body))
                for meth, rx, fn in mock.routes:
                    m = re.fullmatch(rx, u.path)
                    if meth == method and m:
                        code, out = fn(m, body, q)
                        data = out if isinstance(out, bytes) else json.dumps(out).encode()
                        self.send_response(code); self.end_headers(); self.wfile.write(data); return
                self.send_response(404); self.end_headers()
            def do_GET(self): self._go("GET")
            def do_POST(self): self._go("POST")
            def do_PUT(self): self._go("PUT")
            def do_PATCH(self): self._go("PATCH")
        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.base = "http://127.0.0.1:%d" % self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
    def on(self, method, rx, fn): self.routes.insert(0, (method, rx, fn)); return self
    def close(self): self.srv.shutdown()
    def calls(self, method=None, contains=""):
        return [c for c in self.log if (method is None or c[0] == method) and contains in c[1]]
