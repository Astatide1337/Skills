import sys, urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
role, port = sys.argv[1], int(sys.argv[2])


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        code, body = 200, b"all systems normal"
        if role == "proxy":
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{sys.argv[3]}{self.path}", timeout=3) as r:
                    body = r.read()
            except OSError as error:
                code, body = 502, b"bad gateway"
                print(f"proxy: upstream 127.0.0.1:{sys.argv[3]} {error}", file=sys.stderr, flush=True)
        self.send_response(code)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


HTTPServer(("127.0.0.1", port), Handler).serve_forever()
