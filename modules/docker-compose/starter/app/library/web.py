"""A tiny web server: http://localhost:8000/books lists the books as JSON."""

import json
import signal
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from library import db

PORT = 8000


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/books":
            try:
                conn = db.connect()
            except db.SetupError as exc:
                self.reply(503, {"error": str(exc)})
                return
            with conn:
                self.reply(200, db.all_books(conn))
        elif self.path == "/":
            self.reply(200, {"message": "This is the library app. The books are at /books."})
        else:
            self.reply(404, {"error": f"nothing at {self.path}. Try /books."})

    def reply(self, status, data):
        body = (json.dumps(data, indent=2) + "\n").encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def serve():
    # docker compose down / stop sends SIGTERM: stop at once instead of being killed 10 s later.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    print(f"Library app ready on port {PORT}", flush=True)
    server.serve_forever()
