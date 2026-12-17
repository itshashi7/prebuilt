"""Serve site/ for previews and phone testing, telling browsers to always re-check files
(so a phone never mixes an old page with new scripts or styles).

python tools/serve.py [port] [bind]      e.g. python tools/serve.py 5180 0.0.0.0
"""
import functools, http.server, os, sys

port = int(sys.argv[1]) if len(sys.argv) > 1 else 5173
bind = sys.argv[2] if len(sys.argv) > 2 else "127.0.0.1"
root = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "site")


class NoCache(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-cache, must-revalidate")
        super().end_headers()


http.server.ThreadingHTTPServer((bind, port), functools.partial(NoCache, directory=root)).serve_forever()
