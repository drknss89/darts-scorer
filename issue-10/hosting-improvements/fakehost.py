import http.server, functools, sys
class H(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        p=self.path
        if p.endswith((".html",".js",".webmanifest")) or (p=="/" and len(sys.argv)<5): self.send_header("Cache-Control","no-cache")
        if p.endswith((".png",".webp")): self.send_header("Cache-Control","public, max-age=3600")
        self.send_header("X-Robots-Tag", sys.argv[2]); super().end_headers()
    def log_message(self,*a): pass
http.server.ThreadingHTTPServer(("127.0.0.1",int(sys.argv[1])), functools.partial(H, directory=sys.argv[3])).serve_forever()
